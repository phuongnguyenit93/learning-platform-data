# Escape analysis và khả năng loại bỏ cấp phát tạm thời

Hãy tưởng tượng một dịch vụ xử lý hàng triệu vị trí của thực thể trong một vòng lặp. Để giữ mã dễ đọc, người lập trình tạo một object `Vector2` trung gian khi cộng hai vector:

```java
record Vector2(double x, double y) {}

static double squaredLength(
        double x, double y, double dx, double dy
) {
    Vector2 original = new Vector2(x, y);
    Vector2 delta = new Vector2(dx, dy);
    Vector2 next = new Vector2(
            original.x() + delta.x(),
            original.y() + delta.y()
    );

    return next.x() * next.x()
            + next.y() * next.y();
}
```

Nhìn ở cấp mã nguồn, mỗi lần gọi có ba biểu thức `new`. Nhưng có nhất thiết JVM phải tạo ba object thật trên heap, rồi giao chúng cho garbage collector không?

**Không nhất thiết.** Trong một số điều kiện, trình biên dịch tối ưu của JVM có thể chứng minh các object này không cần tồn tại như những object độc lập có thể quan sát được. Khi ấy, các trường `x` và `y` có thể được thay thế bằng những giá trị scalar trong biểu diễn trung gian hoặc thanh ghi, và **allocation bị loại bỏ**. Một kỹ thuật nền tảng là **escape analysis** (*phân tích sự thoát của đối tượng*), thường đi cùng **scalar replacement**.

Tuy nhiên, khả năng ấy **không phải lời hứa cho mọi `new`**, không có nghĩa Java luôn “cấp phát object lên stack”, và cũng không đồng nghĩa nên tạo object tùy ý trong một hot loop. Mức tối ưu phụ thuộc JVM, phiên bản JDK, JIT, khả năng inline, đường chạy thực tế và việc object có thể được quan sát hoặc chia sẻ hay không.

Bài thuộc chương **Java và JVM** trong module **DATA_ORIENTED_PROGRAMMING**. Chúng ta sẽ phân tích escape analysis, vòng đời object, tác động đến tính cục bộ và GC, những giới hạn của tối ưu JIT và cách đo trước khi quyết định chuyển từ object-oriented representation sang mảng primitive, SoA, batch hoặc ECS.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **allocation trên heap**, **TLAB**, **escape analysis**, **scalar replacement** và **allocation elimination** bằng các khái niệm riêng biệt.
2. Phân biệt object không thoát khỏi phạm vi xử lý với object được trả về, lưu vào field, collection hoặc công bố cho thread khác.
3. Hiểu vì sao **method inlining** có thể làm một object nhìn như “thoát khỏi method” nhưng vẫn được loại bỏ sau tối ưu xuyên ranh giới lời gọi.
4. Nhận diện các trường hợp có thể hạn chế tối ưu: aliasing, identity, callback, dynamic dispatch, publication và control flow phức tạp.
5. Hiểu quan hệ giữa escape analysis, loại bỏ lock và mô hình đồng thời, đồng thời tránh hiểu nhầm rằng JIT có thể bỏ đồng bộ hóa cần thiết.
6. Viết Java 17 với object tạm và đối chiếu một biến thể dùng giá trị primitive để giải thích tiềm năng tối ưu.
7. Thiết kế phép đo bằng **JMH**, **JFR** và metric GC mà không nhầm benchmark với bằng chứng chắc chắn về mã máy.
8. Đánh giá khi nào mảng primitive/SoA/ECS có lợi dù JVM đã loại bỏ một số allocation tạm.
9. Tránh object pooling hoặc chuyển cấu trúc dữ liệu phức tạp chỉ dựa trên dự đoán chủ quan.
10. Đặt quyết định tối ưu trong tổng chi phí **CPU, memory bandwidth, cache, allocation, GC và độ dễ hiểu của code**.

## 2. Allocation trên JVM không đồng nghĩa với thao tác chậm

Một biểu thức:

```java
Point p = new Point(3.0, 4.0);
```

có ngữ nghĩa tạo một instance `Point` mới. Nhưng chi phí thực thi có thể thay đổi tùy tình huống:

- Object có thể được cấp phát rất nhanh trong vùng heap dành cho thread.
- Object ngắn hạn có thể được thu gom hiệu quả trong thế hệ trẻ.
- JIT có thể tối ưu việc đọc/ghi các trường.
- Nếu chứng minh được object không cần tồn tại dưới dạng instance, JIT có thể **loại bỏ cấp phát**.
- Nếu object cần được giữ lại sau method hoặc được dùng qua ranh giới hệ thống, allocation thực có thể vẫn cần thiết.

Không nên gán một chi phí cố định lớn cho mọi lệnh `new`. Ngược lại, nếu vòng lặp tạo hàng triệu object có thể quan sát được, chúng vẫn gây áp lực lên bộ nhớ, cache và GC.

### 2.1. TLAB là gì?

**Thread-local allocation buffer (TLAB)** là một vùng cấp phát trong **heap** được thread sử dụng để cấp phát object nhanh trong nhiều JVM/collector.

Sơ đồ khái niệm:

```text
JVM managed heap
    |
    +-- vùng TLAB cho thread A
    |       +-- object A1
    |       +-- object A2
    |
    +-- vùng TLAB cho thread B
    |       +-- object B1
    |
    +-- các vùng heap khác
```

Trong các trường hợp thuận lợi, allocation có thể gần với việc kiểm tra và dịch con trỏ trong TLAB. Điều này **không** làm nó miễn phí: object vẫn chiếm bộ nhớ, có thể cần khởi tạo, và ảnh hưởng GC nếu thực sự được tạo.

**TLAB không phải stack.** Object nằm trong TLAB vẫn là object thuộc heap. Nhầm lẫn hai khái niệm này dễ dẫn tới kết luận sai về escape analysis.

### 2.2. Chi phí phải đo ở mức tổng thể

Một hot path có thể chịu chi phí:

```text
Total =
    CPU tính toán
  + truy cập bộ nhớ/cache
  + allocation và khởi tạo
  + GC và memory management
  + đồng bộ hóa / thread contention
  + I/O hoặc các hệ thống downstream
```

Ngay cả nếu một biến thể code giảm số object cấp phát, nó vẫn có thể chậm hơn do thêm phép tra cứu, nhánh, copy mảng hoặc làm mất khả năng inline.

## 3. Escape analysis trả lời câu hỏi nào?

Escape analysis là một nhóm kỹ thuật phân tích **một object có thể bị quan sát hoặc sử dụng ngoài phạm vi mà compiler đang tối ưu hay không**.

Trực giác:

- Object chỉ được dùng cục bộ để tính một giá trị rồi không ai giữ tham chiếu đến nó: có cơ hội không cần materialize thành object.
- Object được lưu vào field của object sống lâu, collection được trả về, hoặc công bố qua một tham chiếu dùng chung: nó có thể phải tồn tại để bên khác truy cập.
- Object được trả về từ một method: nó “thoát khỏi method” theo góc nhìn source, nhưng **chưa chắc thoát khỏi cả đoạn mã đã được inline**.
- Object được truyền vào một method khác: phải biết method ấy có giữ tham chiếu, trả về hoặc đưa object ra ngoài không.

Khái niệm **escape** nói về **đường đi của tham chiếu và khả năng quan sát**, không đơn giản là việc method có từ khóa `return` hay không.

### 3.1. Ví dụ object chỉ được sử dụng cục bộ

```java
record Pair(int left, int right) {}

static long compute(int x, int y) {
    Pair p = new Pair(x, y);
    return (long) p.left() * p.right();
}
```

Nếu JIT biết constructor và accessor làm gì, đồng thời không có hành vi quan sát identity hoặc lưu tham chiếu, nó có thể xử lý logic tương đương:

```java
static long computeOptimizedForm(int x, int y) {
    return (long) x * y;
}
```

Đây là **mô hình minh họa kết quả tối ưu có thể đạt được**, không phải tuyên bố rằng JVM luôn viết lại mã theo đúng hình dạng này.

### 3.2. Ví dụ tham chiếu thoát qua field

```java
final class Holder {
    private Pair value;

    void remember(int x, int y) {
        value = new Pair(x, y);
    }

    Pair current() {
        return value;
    }
}
```

`Pair` được lưu trong `Holder.value`. Nếu `Holder` tiếp tục sống hoặc có thể được quan sát từ nơi khác, instance `Pair` thường phải có một dạng biểu diễn tồn tại lâu hơn lời gọi `remember`.

JIT vẫn có thể tối ưu rộng hơn nếu cả `Holder` và `Pair` không thoát khỏi một vùng mã lớn hơn sau khi inline; **đừng đánh giá escape dựa trên đúng một method mà không xét caller**.

### 3.3. Ví dụ công bố cho nơi khác

```java
static volatile Object published;

static void publish(int x, int y) {
    published = new Pair(x, y);
}
```

Tham chiếu được ghi vào một field `volatile` có thể được thread khác đọc. Object có **identity và vòng đời có thể quan sát**; việc giữ nguyên semantics của publication là bắt buộc.

Ở đây không thể chỉ nhìn thấy object được tạo cục bộ rồi giả định nó sẽ bị loại bỏ. Escape analysis phải tôn trọng các đường quan sát hợp lệ.

### 3.4. Ví dụ trả object về caller

```java
static Pair makePair(int x, int y) {
    return new Pair(x, y);
}

static long usePair(int x, int y) {
    Pair p = makePair(x, y);
    return p.left() + (long) p.right();
}
```

Ở cấp `makePair`, instance được **return**. Nhưng nếu JIT inline `makePair` vào `usePair`, nó có thể chứng minh `p` không thoát khỏi `usePair` và loại bỏ allocation.

Nếu `makePair` được gọi từ một API mà caller lưu Pair lâu dài, kết luận có thể khác. **Cùng một method có thể được tối ưu khác nhau ở các call site khác nhau.**

## 4. Ba mức escape để hình dung vấn đề

Trong tài liệu và mô hình compiler, ta thường gặp cách phân loại đại khái:

| Mức trực giác | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Không escape khỏi vùng tối ưu** | Chỉ dùng để tính kết quả cục bộ | Pair chỉ được đọc trường rồi bỏ |
| **Escape theo argument/caller** | Được truyền qua một ranh giới lời gọi | Object truyền vào helper chưa inline |
| **Global/thread escape** | Được giữ ở nơi có thể quan sát ngoài vùng xử lý | Lưu vào static/field dùng chung |

Đây là **cách diễn giải để học**, không phải một API công khai có kết quả ổn định trên mọi JVM. Các implementation có thể có hệ phân loại và thuật toán riêng.

Một object có thể:

- Không escape về **mặt ngữ nghĩa** nhưng compiler không chứng minh được.
- Escape khỏi **một method** nhưng không escape khỏi **một chuỗi method đã được inline**.
- Không escape khỏi **thread** nhưng vẫn cần tồn tại để nhiều method trong thread dùng về sau.

**Không escape là điều kiện thuận lợi, không tự động là bằng chứng allocation đã bị loại bỏ.**

## 5. Escape analysis nằm ở đâu trong pipeline JVM?

Java source được biên dịch thành bytecode:

```text
Java source
     |
     v
javac -> bytecode .class
     |
     v
JVM interpreter / compilation tiers
     |
     v
Profile runtime và nhận diện hot methods
     |
     v
JIT compile và inline các lời gọi phù hợp
     |
     v
Phân tích luồng tham chiếu, tối ưu object và scalar
     |
     v
Machine code tối ưu (khi điều kiện cho phép)
```

Mô hình trên mang tính khái quát. **Thứ tự pass và cơ chế triển khai thực tế không phải một chuỗi cố định cho mọi JDK hoặc JVM**.

### 5.1. C2, C1 và các runtime khác

Trên nhiều bản **HotSpot Server VM** hiện đại, compiler tối ưu cao cấp **C2** thực hiện những tối ưu liên quan escape analysis, scalar replacement và lock elimination. Trong quá trình khởi động, mã có thể chạy qua interpreter và các tier JIT khác nhau, nên cùng đoạn mã có thể có hành vi hiệu năng thay đổi sau warmup.

Không nên giả định:

- JIT đã tối ưu ngay ở lần gọi đầu.
- Mọi JVM đều có cùng thuật toán escape analysis.
- Mọi phiên bản JDK đều loại bỏ cùng một tập allocation.
- Dùng `record` hay `final` là tín hiệu chắc chắn khiến object biến mất.
- Bật một cờ JVM là đủ để mọi allocation không escape đều bị loại bỏ.

Nếu dùng một JVM khác như một runtime dựa trên compiler khác, cần đo riêng theo environment.

### 5.2. Profiling và speculative optimization

JIT có thể dựa trên thông tin runtime để inline những call site phổ biến. Nếu giả định đó không còn đúng, JVM có thể **deoptimize** và quay về một dạng thực thi bảo thủ hơn.

Vì vậy allocation rate trong một workload ổn định sau warmup có thể khác:

- Lần chạy đầu khi application khởi động.
- Đường gọi hiếm.
- Khi xuất hiện kiểu object mới ở một call site đa hình.
- Sau các pha deoptimization/recompilation.

**Một benchmark ngắn chưa đủ để mô tả toàn bộ vòng đời ứng dụng.**

## 6. Inlining và escape analysis thường đi cùng nhau

Cơ hội loại bỏ object tạm thường xuất hiện sau khi compiler nhìn được **cả nơi tạo object và nơi dùng nó**.

Ví dụ:

```java
record Vec2(double x, double y) {
    Vec2 add(Vec2 other) {
        return new Vec2(
                x + other.x(),
                y + other.y()
        );
    }

    double lengthSquared() {
        return x * x + y * y;
    }
}
```

Caller:

```java
static double step(
        double x, double y, double dx, double dy
) {
    Vec2 base = new Vec2(x, y);
    Vec2 change = new Vec2(dx, dy);
    Vec2 moved = base.add(change);
    return moved.lengthSquared();
}
```

Khi constructor, `add` và accessor được inline, compiler có thể thấy các trường primitive và những object nào không được lưu/return để người ngoài quan sát.

Một biểu diễn tối ưu có thể tương tự:

```java
double nx = x + dx;
double ny = y + dy;
return nx * nx + ny * ny;
```

**Điều này không chứng minh code đã chạy dưới dạng scalar.** Chỉ disassembly/JIT diagnostics phù hợp hoặc quan sát thực nghiệm đáng tin mới cung cấp bằng chứng mạnh hơn.

### 6.1. Khi inlining bị hạn chế

Những yếu tố có thể hạn chế cơ hội:

- Method quá lớn hoặc có nhiều nhánh phức tạp.
- Lời gọi **đa hình** với nhiều implementation khác nhau.
- Callback/lambda qua nhiều lớp abstraction khó phân tích.
- Dữ liệu được truyền vào method native hoặc thư viện không thể inline/phân tích đủ.
- Recursion hoặc đồ thị object phức tạp.
- Object được giữ trong collection có vòng đời dài.
- Ranh giới exception, synchronization hoặc object identity làm giảm tự do tối ưu.
- Giới hạn ngân sách biên dịch của JIT.

Đó là **các yếu tố rủi ro**, không phải bảng cấm tuyệt đối: runtime có thể tối ưu được vài mẫu và không tối ưu được mẫu khác.

## 7. Scalar replacement là gì?

**Scalar replacement** là ý tưởng thay một object bằng các trường/giá trị thành phần khi compiler chứng minh object không cần được quan sát như một entity có identity độc lập.

Mã logic:

```java
record Pixel(int red, int green, int blue) {}

static int brightness(int r, int g, int b) {
    Pixel pixel = new Pixel(r, g, b);
    return pixel.red()
            + pixel.green()
            + pixel.blue();
}
```

Compiler có thể biểu diễn nội bộ gần như:

```text
pixel.red   -> r
pixel.green -> g
pixel.blue  -> b

brightness = r + g + b
```

Khi đó một allocation có thể **không phát sinh trên hot path**.

### 7.1. Scalar replacement không phải “stack allocation”

Hai phát biểu khác nhau:

**Sai hoặc dễ gây hiểu nhầm:**

> “JVM thấy object không escape nên chuyển object lên stack.”

**Chính xác hơn:**

> “JIT có thể chứng minh object không cần materialize, thay các trường của nó bằng giá trị scalar và loại bỏ allocation.”

Giữa hai phương án có khác biệt lớn:

- **Stack allocation:** vẫn có một object/vùng lưu được cấp phát với một layout nào đó trên stack.
- **Allocation elimination:** object không cần tồn tại vật lý theo nghĩa một instance được tạo ở hot path; các giá trị có thể nằm trong thanh ghi, stack slot cho scalar hoặc bị constant-fold hoàn toàn.

Không nên hứa rằng mọi object non-escaping của Java được chuyển lên stack. Với HotSpot hiện đại, **scalar replacement và allocation elimination** là cách giải thích thực dụng hơn cho nhiều ví dụ.

### 7.2. Khi phải materialize

Nếu có đường thực thi khiến object cần xuất hiện để giữ semantics, JIT phải có cách bảo toàn hành vi. Một số tối ưu speculative có thể cần **materialization khi deoptimization** hoặc không áp dụng tối ưu cho object ấy.

Người lập trình không được dựa vào việc object “đã biến mất” để thay đổi logic xử lý exception, identity hay đồng bộ.

## 8. Allocation elimination và dead-code elimination khác nhau

Hai dạng tối ưu có thể tạo hiện tượng “không thấy object được cấp phát”.

### 8.1. Object được dùng nhưng có thể scalarize

```java
static int used(int x) {
    Box box = new Box(x);
    return box.value() * 2;
}
```

Object logic được dùng để lấy một giá trị; scalar replacement có thể giữ kết quả mà bỏ allocation.

### 8.2. Toàn bộ phép tính không còn tác dụng

```java
static void unused() {
    Box box = new Box(123);
}
```

Nếu constructor không có tác động phụ và object không thể quan sát, compiler có thể bỏ **toàn bộ** biểu thức tạo object. Đây có thể là **dead-code elimination**, không nhất thiết phải dùng escape analysis phức tạp.

Nếu đo benchmark mà chỉ tạo object rồi không dùng kết quả, JIT có thể loại bỏ **cả công việc cần đo**, khiến bạn đo gần bằng không.

### 8.3. Constructor có tác động phụ

```java
static long createdCount;

record LoggedItem(int value) {
    LoggedItem {
        createdCount++;
    }
}
```

Mẫu trên là một minh họa ý tưởng, nhưng nếu thật sự dùng state static mutable thì còn phải quan tâm thread safety. Quan trọng hơn: compiler **không được loại bỏ tác động quan sát được** như cập nhật counter chỉ vì object không escape. Nó có thể loại bỏ allocation trong khi vẫn phải bảo toàn những side effect mà chương trình yêu cầu.

Tối ưu bỏ object không đồng nghĩa bỏ mọi lệnh trong constructor.

## 9. Khi nào object phải có identity hoặc vòng đời quan sát được?

Một số hành vi khiến compiler khó hoặc không thể thay object bằng các scalar đơn giản:

### 9.1. Object được giữ trong collection dài hạn

```java
List<Vec2> positions = new ArrayList<>();

for (int i = 0; i < count; i++) {
    positions.add(new Vec2(i, i * 2.0));
}
```

Nếu list tiếp tục được dùng/return và từng phần tử cần identity/giá trị tồn tại, JVM thường phải lưu một dạng biểu diễn cho các phần tử ấy. Đừng coi những object trong một graph được giữ lâu là “temporary” chỉ vì chúng được tạo trong một loop.

### 9.2. Object identity

```java
Object object = new Object();
int hash = System.identityHashCode(object);
```

Yêu cầu về identity, monitor hoặc các thao tác tương tự có thể hạn chế scalar replacement. Không nên tuyên bố **mọi** lời gọi `identityHashCode` đều ngăn escape analysis trong mọi JDK; compiler có thể có tối ưu đặc thù. Nhưng nó làm việc chứng minh “object này hoàn toàn không cần identity” khó hơn đáng kể.

### 9.3. Object được công bố tới thread khác

```java
private static volatile Vec2 latest;

static void publish(Vec2 value) {
    latest = value;
}
```

Reader khác có thể giữ tham chiếu và đọc object về sau. Compiler phải giữ semantics của publication, memory visibility và object graph.

### 9.4. Native, reflection, dynamic API

Nếu object đi qua một API mà compiler không nhìn rõ các side effect, nó có thể phải xử lý bảo thủ. Reflection, JNI/native và một số callback là những ví dụ cần xem xét.

**Kết luận:** không thoát khỏi method theo mắt người đọc là **chưa đủ**; phải xét đường quan sát ở cấp chương trình.

## 10. Escape analysis và lock elimination

Java cho phép đồng bộ hóa trên monitor của object:

```java
final class LocalCounter {
    private int value;

    synchronized void addOne() {
        value++;
    }

    synchronized int value() {
        return value;
    }
}
```

Nếu mỗi lần gọi chỉ tạo một `LocalCounter` cục bộ và không bao giờ đưa tham chiếu ra ngoài:

```java
static int countLocally(int times) {
    LocalCounter counter = new LocalCounter();

    for (int i = 0; i < times; i++) {
        counter.addOne();
    }
    return counter.value();
}
```

JIT **có thể** chứng minh monitor của instance này không có tranh chấp từ thread khác và loại bỏ những thao tác lock không cần thiết, đồng thời scalarize object nếu điều kiện phù hợp.

### 10.1. Lock elimination không được phá Java Memory Model

Nếu object được chia sẻ thật giữa nhiều thread, việc loại bỏ lock cần giữ đúng các quan hệ đồng bộ và hành vi quan sát được. JIT không được “tối ưu” bằng cách làm mất một ràng buộc happens-before bắt buộc.

**Không dùng escape analysis thay cho thiết kế đồng thời an toàn.**

### 10.2. Đừng thêm `synchronized` chỉ vì nghĩ JIT sẽ bỏ

Ngay cả với object cục bộ, compiler không bảo đảm lock elimination. Hãy dùng đồng bộ hóa khi hợp đồng cần, và bỏ khi bằng chứng ownership cho thấy không cần, chứ không dựa vào hy vọng JIT sẽ cứu mã thiết kế sai.

## 11. Java 17 hoàn chỉnh: non-escaping, returning và publishing

Chương trình sau có nhiều pattern với kết quả dễ kiểm tra:

- `localTemporary` tạo các `Vec2` chỉ dùng để tính một số.
- `returnVector` trả object, có thể escape theo lời gọi.
- `consumeReturned` dùng ngay object được trả; sau inlining vẫn **có cơ hội** scalar replacement.
- `sumWithTemporaryPair` tạo một `IndexedValue` mỗi phần tử rồi chỉ đọc hai field.
- `retainVectors` lưu `Vec2` vào list, khiến các giá trị phải còn tồn tại sau vòng lặp.
- `publishVector` công bố một object qua field `volatile`.
- `localCounter` minh họa monitor của instance chỉ dùng cục bộ.

**Đây là ví dụ về semantics và vị trí có thể tối ưu, không phải đo/khẳng định máy đã loại bỏ allocation.** Chương trình chạy được trên Java 17 tiêu chuẩn, không yêu cầu các cờ JIT đặc biệt.

Lưu thành `EscapeAnalysisDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class EscapeAnalysisDemo {
    private EscapeAnalysisDemo() {}

    public record Vec2(double x, double y) {
        public Vec2 add(Vec2 other) {
            Objects.requireNonNull(other, "other");

            return new Vec2(
                    x + other.x(),
                    y + other.y()
            );
        }

        public double squaredLength() {
            return x * x + y * y;
        }
    }

    public record IndexedValue(int index, int value) {}

    public static final class LocalCounter {
        private int value;

        public synchronized void increment() {
            value++;
        }

        public synchronized int get() {
            return value;
        }
    }

    // Công bố cho reader khác qua field dùng chung.
    private static volatile Vec2 published;

    public static double localTemporary(
            double x, double y,
            double dx, double dy
    ) {
        Vec2 base = new Vec2(x, y);
        Vec2 change = new Vec2(dx, dy);
        Vec2 next = base.add(change);
        return next.squaredLength();
    }

    public static Vec2 returnVector(
            double x, double y
    ) {
        return new Vec2(x, y);
    }

    public static double consumeReturned(
            double x, double y
    ) {
        Vec2 value = returnVector(x, y);
        return value.squaredLength();
    }

    public static long sumWithTemporaryPair(
            int[] values
    ) {
        long total = 0L;

        for (int i = 0; i < values.length; i++) {
            IndexedValue pair =
                    new IndexedValue(i, values[i]);

            total += ((long) pair.index() + 1L)
                    * pair.value();
        }

        return total;
    }

    public static long sumWithPrimitives(
            int[] values
    ) {
        long total = 0L;

        for (int i = 0; i < values.length; i++) {
            total += ((long) i + 1L) * values[i];
        }
        return total;
    }

    public static List<Vec2> retainVectors(
            int count
    ) {
        if (count < 0) {
            throw new IllegalArgumentException(
                    "count phải không âm"
            );
        }

        List<Vec2> result = new ArrayList<>(count);

        for (int i = 0; i < count; i++) {
            result.add(new Vec2(i, i * 2.0));
        }

        return List.copyOf(result);
    }

    public static void publishVector(
            double x, double y
    ) {
        published = new Vec2(x, y);
    }

    public static Vec2 latestPublished() {
        return published;
    }

    public static int localCounter(int count) {
        if (count < 0) {
            throw new IllegalArgumentException(
                    "count phải không âm"
            );
        }

        LocalCounter counter = new LocalCounter();
        for (int i = 0; i < count; i++) {
            counter.increment();
        }
        return counter.get();
    }

    public static void main(String[] args) {
        double local = localTemporary(
                3.0, 4.0, 1.0, 2.0
        ); // (4,6): squared length = 52

        double consumed = consumeReturned(
                3.0, 4.0
        ); // squared length = 25

        int[] values = {3, 5, -2};
        long objectTotal = sumWithTemporaryPair(values);
        long primitiveTotal = sumWithPrimitives(values);
        // 1*3 + 2*5 + 3*(-2) = 7

        List<Vec2> stored = retainVectors(3);
        // [Vec2(0,0), Vec2(1,2), Vec2(2,4)]

        publishVector(10.0, 20.0);
        Vec2 publishedResult = latestPublished();

        int counterValue = localCounter(5);

        if (local != 52.0
                || consumed != 25.0
                || objectTotal != 7L
                || objectTotal != primitiveTotal
                || stored.size() != 3
                || stored.get(2).y() != 4.0
                || publishedResult == null
                || publishedResult.x() != 10.0
                || publishedResult.y() != 20.0
                || counterValue != 5) {
            throw new AssertionError(
                    "Sai kết quả của ví dụ"
            );
        }

        System.out.println(
                "localTemporary = " + local
        );
        System.out.println(
                "consumeReturned = " + consumed
        );
        System.out.println(
                "both sums = " + objectTotal
        );
        System.out.println(
                "retained vectors = " + stored.size()
        );
        System.out.println(
                "published = " + publishedResult
        );
        System.out.println(
                "local counter = " + counterValue
        );
    }
}
```

Cách chạy:

```bash
javac EscapeAnalysisDemo.java
java EscapeAnalysisDemo
```

Đầu ra dự kiến:

```text
localTemporary = 52.0
consumeReturned = 25.0
both sums = 7
retained vectors = 3
published = Vec2[x=10.0, y=20.0]
local counter = 5
```

### 11.1. Đọc bảng cơ hội tối ưu

| Method | Đường tham chiếu | Điều có thể xảy ra |
| --- | --- | --- |
| `localTemporary` | Các Vec2 chỉ dùng trong phép tính | Có thể scalar-replace sau inlining |
| `returnVector` | Trả Vec2 | Có thể cần object tùy caller |
| `consumeReturned` | Đọc ngay Vec2 rồi trả số | Có thể loại bỏ qua inlining |
| `sumWithTemporaryPair` | Pair chỉ đọc field trong loop | Có cơ hội loại bỏ nhiều allocation |
| `sumWithPrimitives` | Không có Pair ở source | Không cần dựa vào EA cho Pair |
| `retainVectors` | Lưu Vec2 trong List trả về | Các giá trị cần tồn tại để được đọc |
| `publishVector` | Ghi tham chiếu vào volatile field | Object có thể được đọc ngoài method |
| `localCounter` | Counter chỉ sống trong method | Có thể scalarize/elide lock nếu compiler chứng minh được |

**Không biến bảng thành cam kết về số allocation.** Đây là phân tích escape ở cấp ý tưởng; kết quả cụ thể cần đo theo JVM/version/workload.

### 11.2. Vì sao ví dụ không đo bằng `main`?

Lời gọi trong `main` quá ít để khẳng định JIT đã tối ưu đường nóng. Nếu chỉ chạy một lần, phần lớn method có thể chưa được biên dịch ở tier tối ưu cao. Dùng `main` để **kiểm tra semantics**, rồi dùng JMH/JFR cho hiệu năng.

### 11.3. Lưu ý về số thực trong ví dụ

`Vec2` dùng `double`. Đối với một phép tính độc lập trên từng phần tử, giữ nguyên thứ tự các phép cộng/nhân thường giữ cùng semantics. Nhưng nếu đổi thành FMA, vector reduction hoặc sắp lại thứ tự cộng giữa các entity, kết quả có thể khác vì floating-point không có tính kết hợp tuyệt đối.

**Escape analysis không cho phép tự ý thay đổi các kết quả quan sát được của Java.** Các phép tối ưu phải tôn trọng ngữ nghĩa ngôn ngữ; việc chính người lập trình đổi thuật toán là vấn đề khác.

## 12. `record` không có nghĩa là value type không cấp phát

Java `record` rất hữu ích để biểu diễn một **hợp đồng dữ liệu gọn và dễ đọc**:

```java
record Position(double x, double y) {}
```

Nó tạo class với thành phần, accessor, constructor và các hành vi đã định của record. Nhưng:

- `record` vẫn là **class tham chiếu** trong Java 17.
- `new Position(...)` có semantics tạo một instance.
- Record có thể được lưu trong collection, được return hoặc được publish.
- JIT **có thể** scalarize một record non-escaping, nhưng không bảo đảm.
- Record chỉ **bất biến nông** nếu thành phần là tham chiếu đến object mutable.

Ví dụ:

```java
record Snapshot(int[] values) {}

int[] values = {1, 2};
Snapshot snapshot = new Snapshot(values);

values[0] = 99;
// snapshot.values()[0] hiện là 99.
```

Thiết kế DOP nên phân biệt **giá trị theo ý nghĩa nghiệp vụ** với **hình thức thực thi của một reference object**. Dùng record có thể làm API rõ ràng; chọn SoA cho hot path là quyết định độc lập dựa trên workload.

### 12.1. `final` cũng không đủ

Một class `final` giúp compiler biết không có subclass, nhưng không chứng minh instance không escape. Ngược lại, một object của class không `final` vẫn có thể được tối ưu nếu call site/kiểu thực tế được xác định đủ tốt.

**Đừng cố “mở khóa EA” bằng cách thay mọi class thành `final` nếu điều đó không có ý nghĩa thiết kế.**

## 13. Boxing và object tạm không hiển nhiên

Các wrapper và collection có thể tạo object:

```java
List<Integer> numbers = new ArrayList<>();

for (int i = 0; i < count; i++) {
    numbers.add(i);
}
```

`Integer` là reference type; autoboxing thường tương đương với `Integer.valueOf(i)`. Một số giá trị wrapper có thể được cache theo chính sách của API/runtime, nên **không phải mỗi phần tử luôn tạo một Integer mới**.

Nhưng khi list được giữ lại, mỗi element vẫn là **tham chiếu**, không phải một cột `int` liên tiếp. Với một hot numeric scan, `int[]` hoặc cấu trúc chuyên biệt có thể tránh overhead của boxing và indirection.

### 13.1. `Optional`, Stream và lambda

Các lớp abstraction như `Optional`, Stream pipelines và lambda giúp code biểu đạt ý nghĩa. Một số temporary object có thể được JIT loại bỏ qua inlining và escape analysis. Tuy nhiên:

- Không phải mọi Stream operation đều được fuse hoặc scalarize trong mọi JDK.
- Một pipeline có thể tạo intermediate state, iterator/spliterator hoặc lambda object.
- Các terminal operations có hiệu năng khác nhau.
- Allocation cuối cùng cần đo ở runtime.

**Không có quy tắc “Streams luôn cấp phát nhiều và chậm” hoặc “JIT luôn loại bỏ hết overhead của Streams”.**

### 13.2. Hidden allocation và capture

Ví dụ:

```java
int threshold = 10;
Predicate<Integer> predicate =
        value -> value > threshold;
```

Một lambda có capture có thể cần giữ `threshold` trong một object triển khai hành vi hàm, tùy cách runtime tạo/giữ lambda. Nhưng JIT có thể inline và loại bỏ khi nó chỉ dùng cục bộ.

Nếu lambda được lưu vào field/collection sống lâu hoặc truyền ra ngoài, nó có thể cần tồn tại như một reference. Đừng suy chính xác số allocation từ cú pháp `->` mà không đo.

## 14. Escape analysis không thay thế tối ưu layout

Giả sử vòng xử lý một triệu thực thể:

```java
List<Entity> entities;
for (Entity entity : entities) {
    result += entity.position().x()
            * entity.velocity().x();
}
```

Nếu `entities`, `Position` và `Velocity` là object đã tồn tại và được giữ trong collection, vấn đề chính có thể là **layout và locality**:

- Nhiều tham chiếu phải được lần theo.
- Object có thể phân tán trong heap.
- CPU có thể phải tải những cache line chứa field không dùng.
- Bộ nhớ cho header và alignment có thể đáng kể.
- JIT **không thể giả định xóa toàn bộ các object thực sự cần tồn tại và được quan sát từ API khác**.

Trong khi đó, SoA:

```java
double[] posX;
double[] velX;

double total = 0.0;
for (int i = 0; i < count; i++) {
    total += posX[i] * velX[i];
}
```

cho dữ liệu số ở các mảng primitive liên tiếp, có thể thuận lợi hơn cho cache và SIMD.

**Hai loại tối ưu khác nhau:**

- Escape analysis: loại bỏ **object trung gian không cần tồn tại**.
- SoA/layout: cải thiện cách **dữ liệu thực sự phải tồn tại** được lưu và truy cập.

Ngay cả khi EA loại bỏ mọi `new Pair` trong hot loop, các object entity được giữ lâu vẫn có thể gây chi phí truy cập ngẫu nhiên.

## 15. AoS vs SoA: khi nào EA giúp, khi nào không?

**Array of Structures (AoS)** ở cấp Java:

```text
Entity(101, Position(...), Velocity(...))
Entity(102, Position(...), Velocity(...))
Entity(103, Position(...), Velocity(...))
```

**Structure of Arrays (SoA):**

```text
ids[]       [101, 102, 103, ...]
posX[]      [1.0, 2.0, 3.0, ...]
posY[]      [...]
velX[]      [...]
velY[]      [...]
```

Bảng quyết định:

| Mẫu dữ liệu | Escape analysis có thể giúp? | Vấn đề layout còn lại? |
| --- | --- | --- |
| Object tính toán tạm, không escape | Có thể lớn | Có thể không đáng kể |
| Object return rồi caller chỉ đọc field | Có thể sau inlining | Phụ thuộc toàn call chain |
| `List<Entity>` giữ hàng triệu entity | Ít khả năng xóa toàn graph | Có, pointer chasing/cache |
| `List<Integer>` cho scan số | Không bảo đảm xóa boxing được giữ | Có, wrapper và references |
| Mảng `double[]` lớn | Không có object per-element | Có, bandwidth/cache |
| DTO trả ra API | DTO cần được quan sát | Chi phí serialize và thiết kế API |

**Tránh đánh đồng:** “EA tốt” không có nghĩa có thể quên SoA; “SoA tốt” cũng không có nghĩa phải loại bỏ mọi record ở các ranh giới API.

### 15.1. Bố trí dữ liệu theo consumer

Trong Data Oriented Programming, một cách thiết kế là:

- Dùng record/DTO ở **ranh giới nhập-xuất** để hợp đồng rõ ràng.
- Chuyển sang mảng primitive/SoA cho **đường xử lý theo lô nóng** nếu benchmark cho thấy lợi ích.
- Tránh tạo lại record cho từng item trong mỗi vòng nếu không cần.
- Chỉ dựng object chi tiết khi consumer thực sự cần.
- Đo chi phí convert sang/ra SoA, không chỉ đo kernel.

Nếu một API phục vụ ít request nhưng cần toàn bộ dữ liệu, một record đầy đủ có thể hợp lý hơn SoA có nhiều lookup.

## 16. ECS và temporary component wrappers

Trong **Entity–Component–System (ECS)**, một system vật lý có thể quét các cột Position và Velocity.

Một API dễ đọc:

```java
Position p = storage.position(entityId);
Velocity v = storage.velocity(entityId);
Position next = update(p, v, dt);
storage.setPosition(entityId, next);
```

Nếu `position()` và `velocity()` dựng các record tạm, còn `setPosition()` chỉ ghi các số nguyên thủy vào một SoA store, JIT **có thể** loại bỏ một phần wrapper sau inlining, tùy code và runtime.

Nhưng nếu mỗi record được giữ lại, gửi message, debug capture hoặc đặt trong collection sống lâu, allocation có thể trở nên quan sát được.

### 16.1. Trường hợp hot loop nên truy cập cột trực tiếp

```java
for (int i = 0; i < count; i++) {
    posX[i] += velX[i] * dt;
    posY[i] += velY[i] * dt;
}
```

Vòng này không cần dựa vào EA để loại bỏ wrapper theo entity. Nhưng nó làm tăng trách nhiệm của code:

- Mọi cột phải cùng index của entity.
- Nếu compact/swap-remove, cập nhật ID-to-index và các cột liên quan.
- Nếu đa luồng, phải bảo vệ mutation và phase boundary.
- Nếu thay thứ tự tính toán, kiểm tra floating-point tolerance.

**Không đánh đổi correctness của ECS chỉ để tránh vài object tạm mà JVM có thể đã loại bỏ.**

### 16.2. ECS archetype và batching

Khi component được bố trí theo archetype/chunk, các system có thể xử lý nhiều entity đồng dạng. Chi phí được tối ưu lúc này thường là **layout, cache và scheduling**, không chỉ cấp phát Java object.

Nếu một system gói từng component thành object tạm rồi gửi qua một queue, đối tượng đã escape qua ranh giới queue nên EA khó loại bỏ. Cân nhắc truyền ID, chỉ số hợp lệ theo phase hoặc buffer dữ liệu đã sở hữu đúng cách.

## 17. Object pooling không phải câu trả lời mặc định

Khi thấy nhiều object ngắn hạn, một ý tưởng phổ biến là tạo **object pool**:

```text
Pool -> acquire object -> dùng -> reset -> release
```

Object pooling có thể hữu ích cho resource thực sự đắt hoặc bị giới hạn, chẳng hạn connection, thread hoặc một buffer lớn cần tái sử dụng có kiểm soát. Nhưng pooling những object nhỏ, bất biến và ngắn hạn có thể gây vấn đề:

- Thêm mutation và rủi ro quên reset state.
- Tăng contention khi nhiều thread dùng cùng pool.
- Object sống lâu hơn, tăng áp lực lên vùng heap lâu đời.
- Tăng pointer chasing và phá locality.
- Yêu cầu ownership/lease rõ ràng để không dùng object sau khi release.
- Ngăn một số cơ hội allocation elimination vì object giờ có identity và vòng đời quan sát được.

So sánh:

```text
new Record(x,y) tạm -> JIT có thể scalarize
pool.acquire()      -> object được chia sẻ/quản lý vòng đời
```

Pool có thể **khiến compiler khó loại bỏ object hơn**, dù giảm số lần tạo object theo source.

### 17.1. Buffer reuse cần quyền sở hữu

Tái sử dụng `byte[]`, `double[]` hoặc direct buffer cho batch có thể đáng thử. Nhưng nếu producer sửa buffer trong lúc consumer còn đang đọc, sẽ phát sinh lỗi dữ liệu.

Cần protocol:

1. Acquire một buffer chưa ai dùng.
2. Producer ghi.
3. Publish kèm ownership transfer.
4. Consumer xử lý.
5. Chỉ release/reuse sau khi consumer hoàn tất.

**Không dùng pooling như cách né yêu cầu đồng bộ và vòng đời dữ liệu.**

## 18. Escape analysis và GC: cái gì được giảm?

Nếu allocation bị loại bỏ, object tạm không cần được tạo trên heap trong đường chạy ấy, nên có thể giảm:

- Byte allocation rate.
- Tần suất cần cấp phát TLAB hoặc slow-path allocation.
- Số object mà GC phải theo dõi/thu gom.
- Một phần memory traffic và object header overhead.
- Áp lực lên young generation, tùy workload.

Nhưng điều này **không tự bảo đảm**:

- GC pause luôn giảm đáng kể.
- Throughput tăng một tỷ lệ cố định.
- Peak RSS/heap sẽ giảm cùng tỷ lệ.
- CPU cache miss giảm.
- Mọi allocation ở method đã biến mất.

Nếu ứng dụng chủ yếu nghẽn database hoặc một thuật toán `O(n^2)`, giảm vài wrapper object có thể không thay đổi trải nghiệm người dùng.

### 18.1. Young-gen allocation có thể rẻ

Nhiều garbage collector tối ưu cho vòng đời object ngắn. Một số workload tạo object tạm vẫn có hiệu năng tốt mà không cần biến toàn bộ code thành thao tác trên mảng primitive.

**Chi phí cần tối ưu là chi phí đo được**, không chỉ số lượng từ khóa `new` trong source.

### 18.2. GC log không chứng minh đúng một allocation đã bị loại

Giảm allocation rate toàn process có thể xuất phát từ:

- Escape analysis/scalar replacement.
- Dead-code elimination.
- Ít lời gọi hơn.
- Thay đổi kích thước hoặc tuổi đời object.
- Caching, batching hoặc workload khác.
- Một tối ưu JIT không trực tiếp là EA.

Muốn kết luận nguyên nhân, cần so sánh nhiều nguồn bằng chứng và giữ workload đủ tương đồng.

## 19. Đo bằng JMH: tránh benchmark “đẹp giả”

Một microbenchmark sai dễ dẫn tới kết luận rằng một object không mất chi phí:

```java
@Benchmark
public void wrong() {
    new Vec2(3.0, 4.0);
}
```

Nếu object không được dùng và constructor không có side effect, toàn bộ công việc có thể bị JIT loại bỏ. Không thể từ đây suy ra rằng **mọi** object Vec2 đều miễn phí.

### 19.1. Giữ phép tính có thể quan sát được

Một benchmark phù hợp hơn so sánh hai phiên bản **cùng trả về kết quả**:

```java
@Benchmark
public double withTemporaryObject() {
    double total = 0.0;

    for (int i = 0; i < xs.length; i++) {
        Vec2 value = new Vec2(xs[i], ys[i]);
        total += value.squaredLength();
    }

    return total;
}
```

So với:

```java
@Benchmark
public double withPrimitives() {
    double total = 0.0;

    for (int i = 0; i < xs.length; i++) {
        total += xs[i] * xs[i] + ys[i] * ys[i];
    }

    return total;
}
```

Cả hai đều dùng dữ liệu thay đổi theo index và trả kết quả. Tuy nhiên, một bộ input nhỏ và các công thức được compiler tối ưu mạnh vẫn có thể khiến hai method rất giống nhau ở mã máy.

**Đây là điều cần khám phá, không phải kết quả phải chứng minh bằng mọi giá.**

## 20. JMH benchmark đầy đủ ở cấp ví dụ

JMH là công cụ tiêu chuẩn phổ biến cho microbenchmark JVM, chạy với harness kiểm soát warmup và đo lặp. Nó là **thư viện phụ thuộc ngoài JDK**: để chạy ví dụ này cần một dự án đã cấu hình JMH và annotation processor phù hợp. Không nhầm file mã JMH với một file Java 17 có thể chạy chỉ bằng `javac` không có dependency.

Ví dụ `EscapeAnalysisBenchmark.java`:

```java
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
@Fork(3)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
public class EscapeAnalysisBenchmark {
    @Param({"256", "4096", "16384"})
    public int size;

    private double[] xs;
    private double[] ys;

    public record Vec2(double x, double y) {
        public double squaredLength() {
            return x * x + y * y;
        }
    }

    @Setup(Level.Trial)
    public void setup() {
        xs = new double[size];
        ys = new double[size];

        for (int i = 0; i < size; i++) {
            xs[i] = (i % 97) * 0.25 + 0.1;
            ys[i] = (i % 89) * 0.5 + 0.3;
        }
    }

    @Benchmark
    public double withTemporaryObject() {
        double total = 0.0;

        for (int i = 0; i < size; i++) {
            Vec2 value = new Vec2(xs[i], ys[i]);
            total += value.squaredLength();
        }

        return total;
    }

    @Benchmark
    public double withPrimitives() {
        double total = 0.0;

        for (int i = 0; i < size; i++) {
            double x = xs[i];
            double y = ys[i];
            total += x * x + y * y;
        }

        return total;
    }
}
```

### 20.1. Diễn giải benchmark

Hai method thực hiện **cùng công thức và cùng thứ tự tích lũy**, nên khác biệt chủ yếu ở biểu diễn source và những tối ưu JIT có thể áp dụng.

Nếu kết quả thời gian và allocation rate gần nhau, có nhiều khả năng:

- Object tạm đã được loại bỏ.
- Overhead của chúng nhỏ so với phép toán/memory.
- JIT đã tạo mã có chi phí tương tự bằng kỹ thuật khác.
- Noise benchmark che mất một khác biệt nhỏ.

**Không kết luận chắc chắn “EA đã chạy thành công” chỉ vì hai số gần nhau.** Muốn xác nhận mã máy/IR cần công cụ JIT diagnostic phù hợp.

Nếu phiên bản dùng object tạm chậm hơn, cần tìm nguyên nhân: allocation thực, inlining không thành công, register pressure, mã máy khác, hoặc điều kiện của benchmark.

### 20.2. Đo phân bổ đối tượng

Khi dự án tạo được file chạy JMH dạng executable jar, có thể sử dụng GC profiler của JMH, ví dụ:

```bash
java -jar target/benchmarks.jar EscapeAnalysisBenchmark -prof gc
```

Đường dẫn jar phụ thuộc cấu hình build, không phải artifact mặc định có sẵn trong mọi dự án.

Các metric như `gc.alloc.rate.norm` thể hiện lượng byte phân bổ **chuẩn hóa theo operation** dưới cách đo của JMH. Trong ví dụ, một *operation* là **một lần chạy hết vòng lặp với `size` phần tử**, không phải một phần tử.

Vì vậy:

```text
bytes per element
    ≈ gc.alloc.rate.norm / size
```

chỉ là một ước tính hữu ích nếu các allocation gắn với operation và cách chuẩn hóa phù hợp. Không được đọc số `B/op` của JMH thành `B/item` khi benchmark xử lý cả lô.

### 20.3. Thay đổi thông số và nhiều kịch bản

Nên thử:

- `size=256`, `4096`, `16384`, và các kích thước đại diện workload.
- JDK đang chạy trong production.
- Những JDK khác nhau nếu hệ dự kiến nâng cấp.
- GC phù hợp với application.
- Số thread khác nhau khi có xử lý đồng thời.
- Các call site monomorphic và polymorphic nếu hệ sử dụng interface.
- Những object tạm được giữ/return/publish khác với object non-escaping.

Đo từ nhiều fork và tránh để benchmark khác chạy song song gây nhiễu.

## 21. JFR và JIT diagnostics: quan sát thế nào?

**JDK Flight Recorder (JFR)** có thể thu thập thông tin runtime như allocation, GC, CPU và nhiều sự kiện khác với mức overhead tùy cấu hình.

Ví dụ bật recording khi chạy một chương trình thực tế:

```bash
java -XX:StartFlightRecording=filename=allocation.jfr,settings=profile \
     -jar app.jar
```

Sau đó có thể xem trong **JDK Mission Control** hoặc công cụ đọc recording tương ứng. Đây là ví dụ cú pháp trên shell hỗ trợ dấu `\` tiếp dòng; trên Windows PowerShell cần đặt command **trên một dòng** hoặc dùng cú pháp xuống dòng của shell đó.

### 21.1. Điều JFR cho thấy và không cho thấy

JFR có thể giúp nhận diện:

- Những allocation site tạo nhiều object/byte.
- Áp lực allocation theo thời gian.
- GC pause/heap behavior.
- Thời điểm workload bùng nổ.
- Profile hotspot liên quan đến hot methods.

Nhưng nhiều sự kiện allocation được **sampled** hoặc phụ thuộc cấu hình recording; không xuất hiện một allocation trong report **không phải bằng chứng chắc chắn** rằng không có allocation nào từng xảy ra ở site ấy.

Một số event liên quan allocation trong các JDK/config có thể có tên như `jdk.ObjectAllocationSample`, `jdk.ObjectAllocationInNewTLAB` và `jdk.ObjectAllocationOutsideTLAB`; sự tồn tại, tần suất và cách kích hoạt cần kiểm tra trên JDK đang sử dụng.

### 21.2. Inlining diagnostics

Trên những bản HotSpot có hỗ trợ, có thể bật các diagnostic flag để xem thông tin JIT/inlining, ví dụ:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+PrintInlining \
     EscapeAnalysisDemo
```

Đầu ra có thể rất lớn, khó hiểu và khác giữa JVM/JDK; một số tùy chọn chỉ hỗ trợ trong cấu hình nhất định. Không dùng chỉ để “in log thật nhiều” rồi suy rằng mọi method đều được inline hoặc mọi object đã được loại bỏ.

Những cờ chuyên sâu như `PrintEscapeAnalysis` hay `PrintEliminateAllocations` **không phải tùy chọn đáng tin là luôn có trên bản HotSpot product phổ thông**; nhiều bản yêu cầu build JVM đặc biệt. Không xây quy trình production dựa trên việc chúng nhất định tồn tại.

### 21.3. Dùng cờ tắt escape analysis để so sánh?

Trên một số cấu hình HotSpot, có thể chạy **thí nghiệm riêng** với:

```bash
java -XX:-DoEscapeAnalysis EscapeAnalysisDemo
```

Nếu runtime chấp nhận tùy chọn, bạn có thể dùng nó như **một phép đối chiếu thăm dò** dưới cùng workload. Tuy nhiên:

- Tắt EA có thể thay đổi nhiều tối ưu liên quan.
- JIT compilation, register allocation hoặc inlining cũng có thể chịu ảnh hưởng gián tiếp.
- Chênh lệch hiệu năng không chứng minh chính xác object cụ thể nào bị scalar-replace.
- Không nên áp dụng cờ thử nghiệm này trong production chỉ để benchmark.
- Không phải mọi JVM/runtime đều cung cấp cùng tùy chọn.

Để có bằng chứng mạnh, kết hợp measurement với disassembly/JIT IR hoặc diagnostics hợp lệ cho môi trường, và hiểu giới hạn quan sát của từng công cụ.

## 22. Escape analysis, exception và deoptimization

Một đoạn mã có đường chạy thông thường rất đơn giản nhưng đôi khi ném exception:

```java
static int compute(int value) {
    Box box = new Box(value);

    if (value < 0) {
        throw new IllegalArgumentException(
                "value phải không âm"
        );
    }

    return box.value() * 2;
}
```

JIT có thể tập trung tối ưu **đường chạy nóng**, nhưng exception path và các trạng thái cần deoptimize vẫn phải có semantics đúng. Nó không được bỏ validation hoặc thay hành vi exception chỉ vì object tạm thường không escape.

### 22.1. Uncommon paths

Một đường branch rất hiếm có thể được xử lý bởi cơ chế khác đường hot. Điều này có thể ảnh hưởng:

- Tốc độ ở lần xuất hiện exception đầu.
- Deoptimization/recompilation.
- Allocation đặc biệt khi phải tạo object để phục vụ đường quan sát.
- Độ trễ P99 trong những giai đoạn hiếm.

Không nên chỉ đo average throughput rồi bỏ qua đường lỗi nếu latency cao là yêu cầu sản phẩm.

### 22.2. Tối ưu chỉ phải giữ hành vi quan sát được

Compiler được phép loại bỏ representation nội bộ không cần thiết, **không được phép** bỏ những hiệu ứng quan sát theo hợp đồng Java, chẳng hạn:

- Ném exception bắt buộc.
- Kết quả số học phải theo semantics Java.
- Ghi ra field observable.
- Đồng bộ hóa cần thiết cho concurrency.
- Hành vi có thể nhận biết qua identity trong ngữ cảnh yêu cầu.

Đó là lý do escape analysis về cơ bản là **bài toán chứng minh tính tương đương quan sát**, không chỉ đếm số tham chiếu trong source.

## 23. Lựa chọn giữa object tạm và cấu trúc dữ liệu nguyên thủy

Một bảng quyết định có thể dùng trong thiết kế:

| Tình huống | Hướng tiếp cận | Vì sao |
| --- | --- | --- |
| Helper nhỏ tạo record chỉ để tính số | Viết code rõ trước; đo JIT | Có thể được scalarize |
| DTO phải tồn tại sau API call | Chấp nhận allocation hoặc tối ưu ở ranh giới | Object có mục đích tồn tại |
| Hot scan hàng triệu entity | Cân nhắc primitive arrays/SoA | Locality và băng thông bộ nhớ |
| `List<Integer>` cho phép tính số | Cân nhắc `int[]`/primitive collections | Boxing và indirection |
| Buffer lớn dùng lại nhiều lần | Cân nhắc reuse với ownership rõ | Giảm cấp phát/copy lớn |
| Object nhỏ trong vòng tính, không escape | Tránh pooling mặc định | JIT/young GC có thể xử lý tốt |
| Nhiều consumer cần layout khác nhau | Projection theo nhu cầu truy cập | Tối ưu tổng workload |
| ECS components theo archetype | Quét chunk/batch, giữ ID alignment | Locality và semantics |

### 23.1. Tính cục bộ và allocation là hai mục tiêu khác

Giả sử một vòng có một triệu `Vec2` objects **được giữ trong List** và thêm một `Vec2` tạm cho mỗi phép tính.

EA có thể loại bỏ những object tạm. Nhưng một triệu `Vec2` đang được giữ lại vẫn tiêu thụ bộ nhớ và có thể gây pointer chasing. Vì vậy:

```text
Allocation elimination giúp:
  tránh tạo object tạm của phép tính.

SoA giúp:
  cải thiện layout của dữ liệu sống lâu,
  được quét nhiều lần.
```

Một hệ có thể cần **cả hai**, hoặc chỉ một trong hai, tùy bottleneck thật.

### 23.2. Đừng để abstraction làm lệch ownership

Nếu API trả `Position` mới mỗi lần:

```java
Position positionOf(long entityId);
```

thì tính bất biến/dễ hiểu có thể tốt, nhưng nếu caller giữ toàn bộ Positions, chúng đã escape về mặt API. Nếu hệ muốn tránh allocation trong hot path, có thể cung cấp một API nội bộ xử lý batch trực tiếp trên cột số.

Đừng đồng thời cung cấp quyền mutate mảng SoA cho mọi consumer mà không có hợp đồng ownership; điều đó có thể gây race và làm mất tính xác định.

## 24. Các lỗi hiểu nhầm và tối ưu quá sớm

**Lỗi 1 — “Mọi `new` đều gây allocation heap tốn kém”.** JIT có thể loại bỏ một số allocation và TLAB có thể khiến allocation còn lại khá rẻ.

**Lỗi 2 — “EA chuyển mọi object cục bộ lên stack”.** Scalar replacement có thể loại bỏ object; không bảo đảm stack allocation theo ngữ nghĩa này.

**Lỗi 3 — “Object không escape thì chắc chắn allocation biến mất”.** Compiler có thể không chứng minh được hoặc giới hạn tối ưu không cho phép.

**Lỗi 4 — “Trả object khỏi method là hết cơ hội EA”.** Caller có thể inline callee và tiêu thụ object cục bộ.

**Lỗi 5 — “`record` là value type không tạo object”.** Java 17 record là reference class; có thể cần allocation thật.

**Lỗi 6 — “`final` là đủ để scalar-replace”.** Tính không thể kế thừa khác khả năng tham chiếu escape.

**Lỗi 7 — “Không thấy allocation trong JFR nghĩa là zero allocation”.** Sampling và cấu hình có giới hạn.

**Lỗi 8 — “Hai benchmark nhanh như nhau chứng minh EA đã xảy ra”.** Có thể do chi phí allocation nhỏ, noise hoặc tối ưu khác.

**Lỗi 9 — Benchmark chỉ `new Object()` rồi bỏ đi.** Dead-code elimination có thể loại bỏ toàn bộ công việc.

**Lỗi 10 — Đo code chưa warmup.** Interpreter và các tier JIT có hành vi khác nhau.

**Lỗi 11 — Dùng object pool cho mọi record tạm.** Thêm mutation, contention, lifetime dài và ngăn tối ưu.

**Lỗi 12 — Dùng `ConcurrentHashMap` hoặc `volatile` rồi giả định ownership không còn quan trọng.** Thread safety vẫn cần phân tích cả object graph và mutation.

**Lỗi 13 — Cho rằng mọi temporary của Stream/Optional đều được loại bỏ.** Phụ thuộc mã, call site và runtime.

**Lỗi 14 — Tối ưu giảm allocation nhưng tăng số lần lookup/cache miss.** Có thể làm tổng hệ chậm hơn.

**Lỗi 15 — Chỉ theo dõi average throughput.** Phải xem P95/P99, GC pauses và đường lỗi.

**Lỗi 16 — Coi byte allocation rate của process là bằng số object được tạo trong một method.** Có các nguồn allocation và tối ưu khác.

**Lỗi 17 — Thay AoS bằng SoA nhưng không bảo toàn ID-to-slot.** Lỗi gán nhầm entity, không phải vấn đề GC.

**Lỗi 18 — Giả định một JVM diagnostic flag luôn tồn tại.** Phải kiểm tra theo distribution/build và phiên bản thực.

**Lỗi 19 — Tạo hàng triệu DTO rồi mong escape analysis xóa hết trong khi DTO được giữ/publish.** Object có vòng đời thực và tính quan sát cần được tôn trọng.

**Lỗi 20 — Đổi tất cả code sang mảng primitive trước khi đo.** Có thể làm code khó bảo trì trong khi lợi ích không đáng kể.

## 25. Bài tập thực hành

### 25.1. Bài 1 — Phân loại escape

Với các mẫu:

```java
record Pair(int a, int b) {}

static int local(int x) {
    Pair p = new Pair(x, x + 1);
    return p.a() + p.b();
}

static Pair returned(int x) {
    return new Pair(x, x + 1);
}

static void store(List<Pair> list, int x) {
    list.add(new Pair(x, x + 1));
}
```

Hãy trả lời:

1. Object nào có **cơ hội scalar replacement** lớn nhất?
2. Vì sao `returned` chưa chắc luôn phải cấp phát trong mọi caller?
3. Vì sao `store` có thể làm object sống lâu hơn call?
4. Nếu `list` là một object cục bộ không escape và được tiêu thụ sau inlining, kết luận có thể thay đổi không?
5. Những yếu tố nào khiến không thể khẳng định kết quả JIT chỉ từ source?

### 25.2. Bài 2 — TLAB khác stack

Giải thích sự khác nhau giữa:

- Cấp phát object trong **TLAB** thuộc heap.
- Lưu giá trị scalar trong thanh ghi hoặc stack slot.
- Scalar replacement làm object không cần materialize.
- Một object heap được giữ lại bởi collection.
- GC thu gom một object ngắn hạn.

**Gợi ý:** hỏi “instance có thật được tạo và giữ một địa chỉ heap quan sát được không?” trước khi mô tả chi phí.

### 25.3. Bài 3 — Phân tích phương thức trả record

Cho:

```java
record Speed(double value) {}

static Speed makeSpeed(double x) {
    return new Speed(x * 2);
}

static double run(double x) {
    Speed speed = makeSpeed(x);
    return speed.value() + 1;
}
```

1. Vẽ đồ thị tham chiếu qua hai method.
2. Khi compiler không inline, cơ hội phân tích khác thế nào?
3. Nếu inline `makeSpeed`, biểu thức scalar tương đương là gì?
4. Nếu `run` trả `Speed` thay vì `double`, điều gì thay đổi?
5. Nếu record được giữ trong static map, dự đoán ra sao?

### 25.4. Bài 4 — Chạy ví dụ Java 17

Từ `EscapeAnalysisDemo`:

1. Chạy `main`, xác nhận các phép tính bằng nhau.
2. Thêm một method trả `List<IndexedValue>` cho nhiều phần tử.
3. Giải thích vì sao các Pair được giữ trong list có vòng đời khác Pair chỉ dùng tạm.
4. Thêm một lambda chỉ tính giá trị từ Pair cục bộ.
5. Đánh giá liệu có đủ bằng chứng để nói compiler đã xóa allocation chưa.
6. Nếu muốn đo, bạn sẽ chọn JMH/JFR như thế nào?

### 25.5. Bài 5 — Benchmark record và primitive

Dùng `EscapeAnalysisBenchmark`:

1. Chạy các kích thước `256`, `4096`, `16384`.
2. Ghi mean time và `gc.alloc.rate.norm` của hai phương án.
3. Quy đổi `B/op` sang ước lượng `B/item` khi phù hợp.
4. Kiểm tra xem kết quả trả từ hai method có tương đương.
5. Nêu ít nhất ba lý do kết quả gần nhau **chưa chứng minh EA**.
6. Nêu cách tăng mức tin cậy của thí nghiệm.

### 25.6. Bài 6 — Object pooling có thực sự giúp?

Một nhóm đề xuất tạo pool cho `Point(int x,int y)` dùng tạm trong mỗi lần tính tọa độ.

Hãy liệt kê:

- Chi phí pool acquire/release.
- Reset và tính đúng khi dùng lại.
- Thread contention.
- Khả năng JIT vốn đã scalarize Point.
- Thời gian sống object và GC.
- Tính đơn giản của code và nguy cơ aliasing.

Đề xuất benchmark so **new Point**, **primitive expression**, **pool**, và giải thích vì sao không nên chọn dựa trên số từ khóa `new`.

### 25.7. Bài 7 — SoA và retained object

Một simulation có 500.000 `Particle` với Position/Velocity object được lưu trong `List<Particle>` và quét 60 lần/giây.

1. Nếu mỗi vòng tạo một Pair tạm, EA có thể giúp phần nào?
2. Vì sao những retained `Particle` vẫn có chi phí layout?
3. Tính kích thước **dữ liệu giá trị** của bốn cột `double[]` (`x,y,vx,vy`) theo byte.
4. Chưa có số liệu object header/index thì có thể khẳng định tiết kiệm RAM bao nhiêu không?
5. Thiết kế phép đo end-to-end bao gồm cả chi phí chuyển đổi AoS → SoA.

**Gợi ý:** bốn cột double chứa `500.000 × 4 × 8 = 16.000.000` byte giá trị nguyên thủy, chưa tính header và cấu trúc khác.

### 25.8. Bài 8 — ECS ownership và snapshot

Một ECS gọi:

```java
Position p = store.position(id);
Position next = update(p, velocity, dt);
store.setPosition(id, next);
```

1. Khi nào `Position` có thể được scalarize?
2. Nếu `next` được gửi vào queue cho worker khác, kết luận có thể đổi không?
3. Nếu dùng SoA và nhiều worker cùng cập nhật, cần bảo vệ gì?
4. Nếu store swap-remove entity giữa hai lời gọi, `id` và cached slot có còn hợp lệ?
5. Khi nào nên dùng API batch trực tiếp để giảm wrapper creation?

### 25.9. Bài 9 — Quan sát JFR

Đề xuất quy trình:

1. Chạy warmup phù hợp.
2. Thu recording JFR của một workload đại diện.
3. Xem allocation hot spots và GC behavior.
4. So sánh trước/sau khi thay implementation.
5. Nêu giới hạn do allocation sampling.
6. Nêu cách phân biệt giảm allocation vì EA với giảm do đã loại bỏ một phép tính không cần thiết.

### 25.10. Bài 10 — Cải thiện một API mà không phá hợp đồng

Giả sử một API trả:

```java
List<CourseView> listCourses();
```

và một dashboard chỉ cần hai số để tính tổng.

1. Có nên thay toàn bộ API thành mảng primitive không?
2. Có thể thêm `countCompletedByCourse()` hoặc một projection gọn không?
3. Những object nào bắt buộc tồn tại ở ranh giới API?
4. Đâu là hot loop thực sự và đâu là điểm serialization?
5. Làm sao đo lợi ích mà không làm sai quyền truy cập/consistency?

## 26. Câu hỏi tự kiểm tra

1. Escape analysis là gì?
2. Vì sao có lệnh `new` không có nghĩa chắc chắn có allocation thực ở runtime tối ưu?
3. TLAB nằm trên heap hay stack?
4. Scalar replacement khác stack allocation như thế nào?
5. Một object được return có luôn ngăn allocation elimination không?
6. Inlining hỗ trợ EA bằng cơ chế gì?
7. Object được lưu vào field hoặc collection dài hạn có cơ hội escape như thế nào?
8. Object được publish qua `volatile` có yêu cầu quan sát gì?
9. `record` của Java 17 có phải primitive value type không?
10. `final class` có tự bảo đảm non-escaping không?
11. `Map.copyOf` có deep-copy value mutable không?
12. Dead-code elimination khác scalar replacement ở đâu?
13. Vì sao constructor có side effect làm bài toán tối ưu phức tạp?
14. Lock elimination có được bỏ một quan hệ đồng bộ hóa cần thiết không?
15. C1/C2 và warmup ảnh hưởng cách quan sát hiệu năng thế nào?
16. Vì sao JMH cần tiêu thụ output của phép đo?
17. `gc.alloc.rate.norm` là byte trên item hay byte trên operation?
18. Vì sao JFR không hiện allocation không đồng nghĩa allocation chắc chắn bằng 0?
19. Vì sao không nên phụ thuộc vào các cờ non-product của JVM?
20. Một `List<Integer>` khác `int[]` về layout và boxing ra sao?
21. EA có thể xóa những object đã được giữ lâu trong một API observable không?
22. Vì sao retained AoS vẫn có thể gây cache miss dù temporary Pair đã được scalarize?
23. Object pooling có thể làm EA khó áp dụng hơn vì sao?
24. Trường hợp nào nên chọn mảng primitive/SoA thay vì nhiều object?
25. Khi dùng ECS, quyền sở hữu và ID-to-index liên quan correctness thế nào?
26. Vì sao phải đo allocation, GC và throughput cùng lúc?
27. Một phương án nhanh hơn 3% nhưng khó bảo trì gấp nhiều lần có luôn đáng chọn không?
28. Bài kiểm tra nào sẽ chứng minh bạn đang tối ưu **đúng bottleneck**?

## 27. Tổng kết

**Escape analysis** giúp compiler nhận diện những object **không cần tồn tại dưới dạng một instance quan sát được** ở một vùng mã. Cùng với **method inlining, scalar replacement và allocation elimination**, JVM có thể giảm hoặc loại bỏ allocation của một số object tạm, đồng thời có khả năng tối ưu những lock không cần thiết. Nhưng điều đó **không phải cam kết cho mọi lệnh `new`**, không có nghĩa object tự động “lên stack”, và phụ thuộc mạnh vào JIT/runtime/call site.

Với **Data Oriented Programming**, bài học có hai chiều bổ sung: hãy dùng những cấu trúc dữ liệu rõ ràng như `record` cho hợp đồng và logic dễ đọc, **không né object tạm chỉ vì định kiến về GC**; đồng thời hãy nhận diện những dữ liệu thực sự phải tồn tại lâu dài và được quét nhiều lần, vì chúng có thể hưởng lợi từ **SoA, cache locality, batch và ECS** bất kể EA có hoạt động tốt với các wrapper tạm hay không.

Quy trình đáng tin là: **đúng dữ liệu và quyền sở hữu → xác định hot path → đo JMH/JFR/GC → thử tối ưu có kiểm soát → kiểm chứng cả hiệu năng lẫn correctness**. Một thay đổi tốt không chỉ giảm số lệnh `new`, mà phải giảm **chi phí thực trên workload** mà không đánh đổi hợp đồng, tính xác định hay độ dễ bảo trì.
