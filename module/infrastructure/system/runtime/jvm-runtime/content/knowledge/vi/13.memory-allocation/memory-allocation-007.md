# Escape analysis, scalar replacement và điều kiện loại bỏ cấp phát

## Mục tiêu bài học

Trong Java, biểu thức `new` thường được hiểu là tạo một object trên heap. Tuy nhiên, khi chương trình chạy, JIT compiler có thể phân tích cách object được sử dụng và chứng minh rằng object không thoát khỏi phạm vi cần quan sát. Khi đó compiler có thể loại bỏ allocation bằng cách thay object bằng các giá trị riêng lẻ trong register hoặc stack slot. Kỹ thuật này gọi là **scalar replacement**, thường được hỗ trợ bởi **escape analysis**.

Tối ưu này có thể giảm allocation rate, áp lực garbage collection và chi phí đồng bộ hóa. Nhưng nó phụ thuộc vào mã đã được JIT biên dịch, profile runtime, khả năng inline và các phép sử dụng object. Việc nhìn thấy `new` trong source hoặc bytecode không đủ để kết luận object chắc chắn được cấp phát vật lý trong mỗi lần gọi.

Sau bài học, bạn có thể:

- Giải thích escape analysis và các mức độ escape của object.
- Phân biệt object không thoát, thoát qua lời gọi và thoát ra phạm vi toàn cục/thread.
- Mô tả scalar replacement và vì sao nó khác với stack allocation.
- Nhận diện các điều kiện giúp JIT loại bỏ allocation.
- Hiểu vai trò của inlining, deoptimization và materialization.
- Phân tích các trường hợp khiến object không thể được scalar-replace.
- Đo tác động bằng JMH, JFR, GC/allocation metrics và công cụ HotSpot.

## 1. Escape analysis giải quyết vấn đề gì?

Escape analysis là kỹ thuật phân tích tĩnh được thực hiện trong quá trình biên dịch nhằm xác định object có thể được truy cập từ đâu và có thoát khỏi phạm vi đang được phân tích hay không. Trong HotSpot, JIT compiler sử dụng thông tin này để quyết định có thể loại bỏ allocation hoặc đồng bộ hóa nào mà không làm thay đổi ngữ nghĩa chương trình.

Xét ví dụ:

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int distanceLikeValue(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
```

Object `point` chỉ được tạo, đọc hai trường và sau đó không còn được sử dụng. Nó không được trả về, không lưu vào field sống lâu, không đưa vào collection và không được chia sẻ với thread khác. Nếu JIT có đủ thông tin để chứng minh điều này, nó có thể thay hai field bằng hai giá trị số và tính biểu thức trực tiếp.

Về mặt khái niệm, mã tối ưu có thể tương đương:

```java
static int distanceLikeValueOptimized(int x, int y) {
    int pointX = x;
    int pointY = y;
    return pointX * pointX + pointY * pointY;
}
```

Đây chỉ là cách minh họa kết quả tối ưu. JIT không nhất thiết tạo ra một phương thức Java mới như trên; nó có thể giữ các giá trị trong register, loại bỏ object header, allocation và các phép truy cập field.

### 1.1. Escape nghĩa là gì?

Một object được xem là escape khỏi phạm vi phân tích nếu một tham chiếu đến object có thể được sử dụng bên ngoài phạm vi đó. Ví dụ thường gặp:

- Trả object về caller.
- Ghi object vào static field hoặc một object sống lâu hơn.
- Ghi object vào field của một object khác có thể escape.
- Đưa object vào collection hoặc registry được giữ bên ngoài phạm vi hiện tại.
- Truyền object cho lời gọi mà compiler không thể xác định cách tham số được sử dụng.
- Chia sẻ object với thread khác.

Không phải mọi lời gọi phương thức đều làm object escape. Nếu JIT có thể inline callee và phân tích tiếp cách callee sử dụng tham số, object vẫn có thể được chứng minh là không escape khỏi toàn bộ vùng mã đang được tối ưu.

### 1.2. Phạm vi phân tích không nhất thiết trùng với một phương thức nguồn

Escape analysis được áp dụng trên đồ thị mã mà compiler phân tích. Inlining có thể mở rộng phạm vi phân tích qua ranh giới phương thức. Vì vậy, một object được trả về từ một helper method vẫn có thể được scalar-replace nếu caller được inline và object chỉ được dùng cục bộ trong phần mã hợp nhất.

Ngược lại, một object không được trả về trong source vẫn có thể escape nếu nó được lưu vào static field, truyền cho một API giữ tham chiếu hoặc được capture bởi task chạy lâu hơn.

## 2. Các mức độ escape

Trong HotSpot, escape analysis phân loại object theo mức độ thoát. Tên và cách biểu diễn nội bộ có thể thay đổi theo phiên bản, nhưng mô hình khái niệm thường được mô tả bằng ba mức:

| Mức độ | Ý nghĩa khái quát | Ví dụ |
|---|---|---|
| `NoEscape` | Object không thoát khỏi phương thức hoặc phạm vi biên dịch đang xét | Tạo object, đọc field rồi trả về một giá trị primitive |
| `ArgEscape` | Object được truyền qua đối số của lời gọi phương thức; khả năng thoát phụ thuộc việc compiler hiểu được callee và đường truyền tham chiếu | Truyền object cho helper method hoặc API được phân tích/inlined |
| `GlobalEscape` | Object có thể thoát ra ngoài phạm vi/thread hiện tại hoặc được lưu ở nơi sống lâu | Ghi vào static field, trả ra ngoài vùng phân tích, chia sẻ với thread khác |

Đây là mô hình mô tả hành vi của HotSpot, không phải API Java mà ứng dụng có thể truy vấn trên từng object. Ranh giới chính xác phụ thuộc đồ thị call và các tối ưu mà compiler thực hiện.

### 2.1. Object không escape

```java
static int sum(Point point) {
    return point.x + point.y;
}

static int calculate(int x, int y) {
    Point point = new Point(x, y);
    return sum(point);
}
```

Nếu `sum()` được inline vào `calculate()`, compiler có thể thấy `point` chỉ được dùng để đọc hai field. Object không cần tồn tại như một object heap riêng trong mã máy tối ưu.

### 2.2. Object escape qua kết quả trả về

```java
static Point createPoint(int x, int y) {
    return new Point(x, y);
}
```

Nếu object được trả về qua ranh giới thực thi và caller giữ nó để sử dụng sau đó, object phải có biểu diễn quan sát được phù hợp. Trong trường hợp thông thường, allocation sẽ được giữ lại.

Tuy nhiên, nếu lời gọi `createPoint()` được inline vào caller và caller chỉ đọc field rồi bỏ object, JIT có thể loại bỏ allocation. Vì vậy, “trả về từ một phương thức” không phải lúc nào cũng đồng nghĩa object chắc chắn escape khỏi toàn bộ vùng mã tối ưu.

### 2.3. Object escape qua static field

```java
final class PointRegistry {
    static Point latest;
}

static void publish(int x, int y) {
    PointRegistry.latest = new Point(x, y);
}
```

Static field có thể được truy cập từ những phần khác của chương trình và sống cùng class. Object được publish vào đó không còn là giá trị tạm chỉ dùng trong phương thức. Đây là dạng escape rõ ràng; JIT không thể đơn giản loại bỏ object nếu hành vi quan sát được yêu cầu field phải chứa reference đó.

### 2.4. Object escape qua thread khác

```java
import java.util.concurrent.Executor;

static void processAsync(Executor executor, int x, int y) {
    Point point = new Point(x, y);
    executor.execute(() -> consume(point));
}

static void consume(Point point) {
    System.out.println(point.x + point.y);
}
```

Task có thể chạy sau khi `processAsync()` đã kết thúc và trên thread khác. Closure giữ `point`, vì vậy object vượt qua vòng đời phương thức. Nếu executor hoặc task có thể quan sát object, allocation không thể được loại bỏ theo cách scalar replacement thông thường.

## 3. Scalar replacement là gì?

Scalar replacement là tối ưu hóa trong đó compiler thay một object không escape bằng các giá trị riêng lẻ đại diện cho field của object. Thay vì cấp phát một object có header và các field trên heap, JIT có thể giữ từng giá trị ở register hoặc stack slot trong mã máy.

Ví dụ:

```java
final class Rectangle {
    final int width;
    final int height;

    Rectangle(int width, int height) {
        this.width = width;
        this.height = height;
    }

    int area() {
        return width * height;
    }
}

static int areaOf(int width, int height) {
    Rectangle rectangle = new Rectangle(width, height);
    return rectangle.area();
}
```

Nếu constructor và `area()` được inline, JIT có thể thay các field bằng `width` và `height` đang có sẵn, rồi tính phép nhân trực tiếp. Trong đường mã tối ưu đó có thể không còn allocation `Rectangle`.

### 3.1. Object được tách thành các scalar

Giả sử object có ba field:

```java
final class Measurement {
    final int count;
    final long total;
    final boolean valid;

    Measurement(int count, long total, boolean valid) {
        this.count = count;
        this.total = total;
        this.valid = valid;
    }
}
```

Nếu object không escape và mọi thao tác có thể được phân tích, compiler có thể biểu diễn trạng thái của nó bằng các giá trị `count`, `total` và `valid` riêng. Object header, pointer đến object và việc đọc field qua reference có thể biến mất.

Điều này không có nghĩa JVM tạo một object rồi đặt nó trên Java stack. Trong HotSpot, tối ưu phổ biến là **loại bỏ object allocation hoàn toàn và giữ các field như scalar**. Nếu object thực sự cần tồn tại và được quan sát như một object, JVM vẫn cần một biểu diễn object hợp lệ.

### 3.2. Scalar replacement khác stack allocation

Hai ý tưởng thường bị nhầm:

| Kỹ thuật | Điều xảy ra |
|---|---|
| Stack allocation | Object vẫn tồn tại như một object hoàn chỉnh nhưng vùng nhớ của nó nằm trên stack |
| Scalar replacement | Object không cần tồn tại như object hoàn chỉnh; các field được thay bằng giá trị riêng lẻ |

HotSpot thường được mô tả là dùng escape analysis để hỗ trợ scalar replacement và loại bỏ allocation, chứ không đơn giản chuyển object heap sang Java thread stack. Không nên giải thích mọi object không escape là “được cấp phát trên stack”.

### 3.3. Có thể tối ưu cả array trong một số trường hợp

Một số compiler có thể scalar-replace array nhỏ khi kích thước và cách truy cập được xác định, nhưng khả năng này phụ thuộc implementation và dạng mã. Không nên giả định mọi array local đều được loại bỏ. Array lớn, kích thước động hoặc được truyền qua lời gọi không thể phân tích thường khó tối ưu theo cách này.

## 4. Điều kiện giúp JIT loại bỏ allocation

Escape analysis chỉ cung cấp thông tin. Để loại bỏ allocation, compiler còn cần chứng minh các thao tác trên object có thể được thay bằng scalar mà không thay đổi hành vi Java.

Các điều kiện thường thuận lợi:

1. Object không escape khỏi vùng mã compiler đang phân tích.
2. Các constructor và phương thức sử dụng object có thể được inline hoặc phân tích đủ sâu.
3. Các field được đọc/ghi theo cách compiler có thể theo dõi.
4. Không có phép sử dụng identity buộc object phải tồn tại như một thực thể quan sát được trong đường chạy đó.
5. Các nhánh điều khiển và trạng thái object có thể được biểu diễn chính xác.
6. Phương thức đạt đến mức JIT compiler thực hiện tối ưu tương ứng.

Các điều kiện trên là mô tả thực hành, không phải danh sách bảo đảm từ đặc tả Java. Quyết định cuối cùng phụ thuộc compiler, phiên bản JDK, kiến trúc CPU, profile và cấu hình runtime.

### 4.1. Inlining thường là yếu tố quyết định

Ví dụ:

```java
static int calculate(int value) {
    Point point = new Point(value, value + 1);
    return helper(point);
}

static int helper(Point point) {
    return point.x + point.y;
}
```

Nếu `helper()` được inline, compiler nhìn thấy toàn bộ cách `point` được sử dụng. Nếu lời gọi không được inline và compiler không có thông tin đủ mạnh về callee, object có thể bị xem là thoát qua đối số và allocation được giữ lại.

Inlining có giới hạn về kích thước phương thức, tần suất gọi, độ phức tạp và ngân sách compiler. Một helper quá lớn, quá đa hình hoặc không ổn định có thể không được inline. Khi đó scalar replacement có thể không xảy ra dù mã nguồn trông đơn giản.

### 4.2. Constructor có thể được inline

Constructor Java cũng là một lời gọi phương thức đặc biệt. Nếu constructor nhỏ và có thể inline, compiler có thể thấy các field được khởi tạo với giá trị nào. Điều này giúp scalar replacement theo dõi chính xác trạng thái object.

Constructor có side effect quan sát được, chẳng hạn ghi `this` vào static registry, đăng ký listener hoặc gọi API bên ngoài giữ reference, có thể làm object escape. Constructor phức tạp hoặc không inline được cũng có thể làm giảm cơ hội tối ưu.

### 4.3. Object identity có thể ngăn scalar replacement

Scalar replacement thay object bằng các giá trị field. Nếu chương trình quan sát identity của object, compiler phải bảo toàn hành vi đó.

Ví dụ:

```java
static boolean sameIdentity(int x) {
    Point first = new Point(x, x);
    Point second = new Point(x, x);
    return first == second;
}
```

Kết quả phải là `false` vì hai lần `new` tạo hai object khác nhau. Compiler có thể tối ưu biểu thức thành hằng `false` nếu chứng minh được, nhưng không thể tùy tiện hợp nhất hai object thành một nếu điều đó làm thay đổi identity quan sát được.

Các thao tác như `System.identityHashCode(object)`, lưu reference vào cấu trúc có thể quan sát, so sánh `==` hoặc đưa object vào API giữ identity có thể làm scalar replacement khó hơn hoặc yêu cầu compiler giữ/materialize object. Kết quả cụ thể tùy đường mã và tối ưu.

## 5. Lock elimination và các tối ưu liên quan

Escape analysis không chỉ có thể giúp loại bỏ allocation. Nó còn cung cấp thông tin để loại bỏ một số thao tác đồng bộ hóa không cần thiết.

Ví dụ:

```java
static int readValue(int x) {
    StringBuilder builder = new StringBuilder();
    synchronized (builder) {
        builder.append(x);
        return builder.length();
    }
}
```

Nếu `builder` không escape và không thread nào khác có thể lấy reference đến nó, monitor lock không thể tạo ra đồng bộ hóa hữu ích giữa các thread. JIT có thể loại bỏ thao tác lock/unlock trong đường mã tối ưu. Đây là **lock elimination**.

Lock elimination là tối ưu liên quan nhưng không đồng nghĩa scalar replacement. Compiler có thể loại bỏ lock mà object vẫn cần được cấp phát; ngược lại, object được scalar-replace thường không cần monitor vật lý cho các thao tác đã loại bỏ.

**Lock coarsening** là kỹ thuật khác: nhiều vùng khóa liền kề có thể được gộp thành một vùng khóa lớn hơn để giảm chi phí lock/unlock. Không nên nhầm lock coarsening với escape analysis hay scalar replacement.

## 6. Những trường hợp thường cản trở scalar replacement

Không phải mọi object local đều được loại bỏ. Một số mẫu mã khiến compiler khó chứng minh object không escape hoặc phải bảo toàn identity:

| Mẫu sử dụng | Vì sao có thể cản trở |
|---|---|
| Trả object ra khỏi vùng mã được phân tích | Caller có thể giữ hoặc chia sẻ reference |
| Ghi vào static field hoặc field của object sống lâu | Object có thể được truy cập sau khi phương thức kết thúc |
| Đưa vào collection/cache/registry | Cấu trúc chứa có thể giữ object lâu hơn |
| Truyền cho native/JNI hoặc API không thể phân tích | Compiler không biết đầy đủ cách reference được giữ/sử dụng |
| Truyền qua lời gọi không inline hoặc lời gọi đa hình khó phân tích | Không thấy toàn bộ cách callee sử dụng object |
| Capture trong lambda/task chạy bất đồng bộ | Task có thể giữ object sau khi phương thức tạo kết thúc |
| Chia sẻ với thread khác | Object phải có identity và trạng thái quan sát được giữa các thread |
| Dùng identity hash hoặc thao tác identity nhạy cảm | Compiler có thể cần object header/identity ổn định |
| Reflection hoặc API động làm lộ object | Khó chứng minh object chỉ được dùng qua các field đã biết |
| Cấu trúc điều khiển quá phức tạp | Phân tích có thể không chứng minh được mọi đường đi |

Các mẫu trên không phải lệnh cấm tuyệt đối. JIT có thể tối ưu một số trường hợp nếu inlining và phân tích đủ mạnh. Ngược lại, một đoạn mã ngắn vẫn có thể không được tối ưu nếu có một lời gọi không thể phân tích hoặc profile không thuận lợi.

## 7. Deoptimization và materialization

Một câu hỏi tự nhiên là: nếu JIT đã loại bỏ object, điều gì xảy ra khi JVM cần quay lại interpreter hoặc cần tái dựng stack frame Java?

HotSpot lưu thông tin debug/scope để có thể tái dựng trạng thái Java tại các điểm deoptimization. Nếu object đã được scalar-replace nhưng sau đó cần xuất hiện như một object thật để tiếp tục thực thi theo ngữ nghĩa Java, JVM có thể **materialize** object từ các giá trị scalar đang được giữ.

Ví dụ, mã tối ưu có thể giữ:

```text
point.x = 10
point.y = 20
```

thay vì một reference `point`. Khi deoptimization cần khôi phục frame Java, runtime có thể cấp phát object tương ứng, ghi các field rồi tiếp tục thực thi ở interpreter hoặc phiên bản mã khác.

Điều này cho phép JIT tối ưu mạnh mà vẫn bảo toàn khả năng deoptimization và ngữ nghĩa quan sát của chương trình. Nó cũng giải thích vì sao một object có thể không được cấp phát trên đường chạy tối ưu bình thường nhưng vẫn được tạo trong một tình huống deoptimization.

Deoptimization không nhất thiết xảy ra mỗi khi có exception hoặc GC. Nó thường liên quan đến việc một giả định tối ưu không còn đúng, chẳng hạn kiểu receiver khác profile, dependency bị invalidated hoặc một điều kiện guard thất bại.

## 8. Escape analysis là tối ưu của JIT, không phải quy tắc ngôn ngữ Java

Đặc tả Java không yêu cầu JVM phải thực hiện escape analysis hay scalar replacement. Hai chương trình có cùng ngữ nghĩa Java có thể có hành vi allocation khác nhau tùy JVM, compiler, phiên bản JDK, mức biên dịch và workload.

Điều này dẫn đến một số hệ quả:

- Bytecode vẫn có thể chứa `new`, `dup` và `invokespecial` dù JIT sau đó loại bỏ allocation.
- `javap -c` cho thấy bytecode compiler Java tạo ra, không chứng minh object có được cấp phát trong mã máy JIT hay không.
- Một chương trình chạy ngắn có thể kết thúc trước khi phương thức đủ nóng để được tối ưu.
- Interpreter và các mức biên dịch thấp có thể chưa áp dụng cùng tối ưu như C2.
- Trên HotSpot, escape analysis và scalar replacement thường gắn với C2 optimizing compiler; khả năng của C1, Graal hoặc JVM khác phụ thuộc implementation và phiên bản.

Vì vậy, khi phân tích hiệu năng, hãy đo trên đúng JDK và workload production-like. Không dựa vào một sơ đồ bytecode hoặc một ví dụ chạy một lần để kết luận allocation đã biến mất.

## 9. Quan sát escape analysis và allocation trên HotSpot

### 9.1. Kiểm tra cờ JVM

Trên HotSpot, escape analysis thường được bật mặc định trong cấu hình server compiler hiện đại. Có thể kiểm tra cờ runtime:

```bash
jcmd <pid> VM.flags -all
```

Tìm các cờ như:

- `DoEscapeAnalysis`: bật/tắt escape analysis.
- `EliminateAllocations`: điều khiển tối ưu loại bỏ allocation trên các bản hỗ trợ.
- `EliminateLocks`: điều khiển lock elimination trên các bản hỗ trợ.
- `TieredCompilation`: bật/tắt tiered compilation.

Tên, khả năng thay đổi và mặc định phụ thuộc JDK/HotSpot. Có thể xem cờ trước khi chạy bằng:

```bash
java -XX:+PrintFlagsFinal -version
```

Không phải JVM implementation nào cũng có các cờ này. Không áp dụng cờ HotSpot cho OpenJ9, GraalVM Native Image hoặc runtime khác nếu chưa kiểm tra tài liệu của implementation tương ứng.

### 9.2. So sánh có và không có escape analysis

Trong môi trường thử nghiệm HotSpot, có thể chạy cùng workload với cấu hình mặc định và cấu hình tắt escape analysis:

```bash
java -XX:+DoEscapeAnalysis -jar benchmark.jar
java -XX:-DoEscapeAnalysis -jar benchmark.jar
```

Đây là phép so sánh chẩn đoán, không phải khuyến nghị tắt EA trong production. Kết quả cần được diễn giải cẩn thận vì tắt EA có thể ảnh hưởng các tối ưu liên quan, compilation decisions và lock elimination. Hãy giữ nguyên JDK, heap, CPU, workload, warmup và measurement giữa hai lần chạy.

Nếu cờ không được runtime hỗ trợ hoặc không thể thay đổi trong môi trường đó, kiểm tra bằng `PrintFlagsFinal`/`VM.flags -all` và dùng công cụ phù hợp với bản JDK.

### 9.3. Diagnostic flags không phải lúc nào cũng có trong bản JDK production

Một số bản HotSpot debug hoặc fastdebug có thể hỗ trợ cờ nội bộ như `PrintEscapeAnalysis` hoặc `PrintEliminateAllocations`. Các cờ này thường không có trong bản product build phổ biến và có thể bị từ chối khi chạy JDK phân phối thông thường.

Nếu muốn thử cờ chẩn đoán, trước tiên kiểm tra:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintFlagsFinal -version
```

Không mặc định rằng `-XX:+PrintEscapeAnalysis` hoặc `-XX:+PrintEliminateAllocations` dùng được trên mọi JDK. Không để cờ debug nội bộ trở thành phụ thuộc vận hành của ứng dụng.

### 9.4. Compilation log và inlining

Trên HotSpot có thể bật:

```bash
java -XX:+PrintCompilation -XX:+PrintInlining -jar app.jar
```

Các log này giúp xác định phương thức có được biên dịch và helper/constructor có được inline hay không. Output thay đổi theo phiên bản và có thể rất lớn. Việc thấy một phương thức được compile không chứng minh allocation cụ thể đã bị loại bỏ; cần kết hợp với đo allocation và/hoặc công cụ compiler chuyên sâu.

## 10. Đo allocation bằng JFR và GC metrics

### 10.1. Java Flight Recorder

JFR có thể ghi sự kiện allocation như object allocation trong TLAB hoặc ngoài TLAB, cùng stack trace và thông tin lớp khi cấu hình event phù hợp. Tên event và mức ghi phụ thuộc JDK, recording profile và sampling settings.

Bắt recording cho tiến trình đang chạy:

```bash
jcmd <pid> JFR.start name=allocation-study settings=profile duration=120s filename=allocation-study.jfr
```

Đọc tổng quan và metadata:

```bash
jfr summary allocation-study.jfr
jfr metadata allocation-study.jfr
```

Nếu recording có event allocation phù hợp, có thể xem:

```bash
jfr print --events jdk.ObjectAllocationInNewTLAB,jdk.ObjectAllocationOutsideTLAB allocation-study.jfr
```

Một số phiên bản JDK có event hoặc cách lấy mẫu allocation khác. Hãy kiểm tra metadata của recording. Allocation event có thể được lấy mẫu hoặc có ngưỡng, nên không phải mọi object đều xuất hiện trong file JFR. Không thấy một allocation event không đủ để chứng minh object đã được scalar-replace.

### 10.2. Allocation rate và GC

Escape analysis có thể giảm số object được cấp phát thực tế, từ đó giảm allocation rate và tần suất GC. Hãy theo dõi:

- Allocation bytes per second hoặc bytes per operation.
- Số lượng object và kích thước allocation theo stack trace.
- Tần suất young GC và lượng dữ liệu sống sau GC.
- CPU time dành cho compiler và GC.
- Throughput và latency của workload.

Nếu allocation rate giảm nhưng throughput không cải thiện, bottleneck có thể nằm ở CPU, I/O, lock khác hoặc chi phí JIT. Nếu GC giảm nhưng latency tăng, cần kiểm tra compilation/deoptimization và các thay đổi khác trong workload.

### 10.3. JFR không trực tiếp hiển thị mọi quyết định scalar replacement

JFR chủ yếu cho thấy các allocation thực sự được ghi nhận và các sự kiện runtime liên quan. Nó thường không đưa ra một dòng “object X đã được scalar-replace” cho từng object. Để đánh giá, so sánh allocation profile của workload, kiểm tra inlining/compilation và dùng compiler diagnostics nếu bản JDK hỗ trợ.

## 11. Viết benchmark đúng để kiểm tra scalar replacement

Microbenchmark rất dễ đưa ra kết luận sai nếu compiler tối ưu cả phép tính, hoặc nếu benchmark vô tình làm object escape.

Ví dụ với JMH:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Scope;

@State(Scope.Thread)
public class EscapeAnalysisBenchmark {
    static final class Pair {
        final int left;
        final int right;

        Pair(int left, int right) {
            this.left = left;
            this.right = right;
        }
    }

    private int input = 17;

    @Benchmark
    public int localPair() {
        Pair pair = new Pair(input, input + 1);
        return pair.left + pair.right;
    }

    @Benchmark
    public Pair returnedPair() {
        return new Pair(input, input + 1);
    }
}
```

`localPair()` chỉ trả về primitive được tính từ field, nên có cơ hội để JIT scalar-replace `Pair` nếu phương thức đủ nóng và compiler thực hiện tối ưu. `returnedPair()` trả object ra harness JMH, do đó object phải tồn tại để harness nhận kết quả và thường không thể bị loại bỏ theo cách tương tự.

Ví dụ này chỉ minh họa thiết kế benchmark; kết quả phải được đo với JMH, warmup và measurement phù hợp. JMH tiêu thụ kết quả benchmark để hạn chế dead-code elimination, nhưng cách trả object vẫn làm thay đổi escape behavior. Đừng so sánh hai benchmark rồi kết luận chênh lệch chỉ đến từ scalar replacement nếu workload và kết quả trả về không tương đương.

### 11.1. Các lỗi benchmark phổ biến

- **Không có warmup:** phương thức chưa được JIT biên dịch hoặc chưa đạt mức tối ưu ổn định.
- **Dead-code elimination:** kết quả không được dùng khiến compiler loại bỏ cả phép tính.
- **Constant folding:** compiler tính trước biểu thức nếu đầu vào không thay đổi.
- **Object vô tình escape:** lưu object vào field static, trả về hoặc truyền cho consumer làm thay đổi điều kiện EA.
- **Đo một lần:** nhiễu từ OS, CPU frequency, GC và JIT làm kết quả không ổn định.
- **Tắt EA bằng cờ rồi so với một run khác:** nếu không giữ môi trường và warmup giống nhau, kết quả không có giá trị so sánh.

Nên chạy nhiều fork, dùng warmup/measurement rõ ràng, đo allocation bằng profiler phù hợp và kiểm tra kết quả bằng nhiều tín hiệu độc lập.

## 12. Ví dụ tổng hợp: object local, object được trả về và object được publish

```java
public final class EscapeCases {
    static final class Pair {
        final int left;
        final int right;

        Pair(int left, int right) {
            this.left = left;
            this.right = right;
        }

        int sum() {
            return left + right;
        }
    }

    private static Pair published;

    // Object chỉ được dùng cục bộ.
    static int local(int x) {
        Pair pair = new Pair(x, x + 1);
        return pair.sum();
    }

    // Object được trả ra caller.
    static Pair returned(int x) {
        return new Pair(x, x + 1);
    }

    // Object được ghi vào static field.
    static void publish(int x) {
        published = new Pair(x, x + 1);
    }

    public static void main(String[] args) {
        System.out.println(local(10));
        Pair pair = returned(20);
        System.out.println(pair.sum());
        publish(30);
        System.out.println(published.sum());
    }
}
```

Phân tích:

| Phương thức | Mức độ escape theo source | Khả năng tối ưu |
|---|---|---|
| `local` | Không escape nếu helper được phân tích cùng vùng mã | Có cơ hội scalar replacement |
| `returned` | Trả reference cho caller | Thường phải giữ object nếu caller quan sát/giữ nó; có thể được tối ưu nếu call site inline và object chỉ dùng cục bộ sau đó |
| `publish` | Lưu vào static field | Object escape rõ ràng; allocation thường phải được giữ |

Hãy chạy benchmark hoặc workload dài hạn thay vì chỉ chạy `main` một lần. JIT có thể không tối ưu phương thức nếu nó chưa đủ nóng.

## 13. Quy trình điều tra allocation không như mong đợi

Khi một object nhỏ được tạo rất nhiều lần và bạn nghi ngờ EA không hoạt động:

1. **Xác định allocation thực tế.** Dùng JFR hoặc allocation profiler để tìm lớp, stack trace và bytes/op.
2. **Xác định phương thức nóng.** Kiểm tra compilation log và biết phương thức có được JIT compile ở level phù hợp hay không.
3. **Kiểm tra inlining.** Xem constructor, helper method và accessor có được inline không.
4. **Theo dõi mọi đường escape.** Tìm return, static/instance field, collection, callback, task, thread, native call và lời gọi không phân tích được.
5. **Kiểm tra identity.** Xem có `==`, `identityHashCode`, monitor hoặc API giữ object identity không.
6. **Kiểm tra nhánh và profile.** Workload đa hình hoặc nhánh phức tạp có thể khiến compiler không tối ưu như dự kiến.
7. **Tạo benchmark cô lập.** Dùng JMH với kết quả được tiêu thụ, warmup và nhiều fork.
8. **So sánh có kiểm soát.** Nếu runtime hỗ trợ, so sánh cấu hình EA mặc định với cấu hình tắt EA trong môi trường thử nghiệm.
9. **Đo lại trên workload thực.** Xác nhận allocation rate, GC, CPU và latency thay đổi như kỳ vọng.

Không viết lại code chỉ để “ép” scalar replacement khi chưa có số liệu. Allocation nhỏ trên TLAB thường có chi phí thấp; đôi khi thiết kế rõ ràng và dễ bảo trì quan trọng hơn việc cố loại bỏ một object không nằm trên hot path.

## 14. Các ngộ nhận cần tránh

- **“Mọi object local đều nằm trên stack.”** HotSpot thường loại bỏ allocation bằng scalar replacement; không mặc định chuyển object hoàn chỉnh sang stack.
- **“Thấy `new` trong javap nghĩa là luôn có heap allocation.”** JIT có thể loại bỏ allocation sau khi phân tích bytecode.
- **“Không trả object nghĩa là object không escape.”** Static field, collection, callback, task hoặc lời gọi khác vẫn có thể giữ object.
- **“Truyền object qua phương thức luôn làm nó escape.”** Inlining và phân tích callee có thể chứng minh object vẫn không escape.
- **“Escape analysis luôn loại bỏ allocation.”** Compiler cần đủ thông tin và có thể bỏ qua tối ưu vì giới hạn phân tích hoặc ngân sách.
- **“Scalar replacement và lock elimination là một.”** Chúng là các tối ưu khác nhau, dù có thể cùng dựa vào thông tin escape.
- **“JFR không có allocation event nghĩa là object đã bị scalar-replace.”** Event có thể bị sampling hoặc cấu hình recording không ghi nhận.
- **“Tắt EA là cách sửa production khi thấy allocation cao.”** Đây chỉ là phép thử chẩn đoán; tắt EA có thể làm tăng allocation và lock overhead.
- **“Deoptimization làm chương trình sai khi object đã bị loại bỏ.”** JVM có thể materialize object từ scalar state để khôi phục ngữ nghĩa Java.

## Ghi nhớ

Escape analysis xác định object có thể thoát khỏi phạm vi mã đang được JIT phân tích hay không. Khi object không escape và cách sử dụng có thể theo dõi, compiler có thể scalar-replace nó: thay object bằng các giá trị field riêng lẻ và loại bỏ allocation. Đây không đồng nghĩa object được chuyển lên Java stack. Inlining constructor/helper thường mở rộng khả năng phân tích; static field, return ra ngoài vùng tối ưu, task bất đồng bộ, thread khác, native call và identity-sensitive operation có thể ngăn tối ưu. Deoptimization có thể materialize object khi cần khôi phục frame Java. Hãy đo allocation bằng JFR/profiler và benchmark JMH có warmup; `javap` chỉ cho thấy bytecode, không chứng minh allocation cuối cùng trong mã máy JIT.
