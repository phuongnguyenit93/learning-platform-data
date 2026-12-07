# Supplier, accumulator, combiner và finisher

## Mục tiêu học tập

Trong Java Stream API, các thao tác trung gian như `map`, `filter` và `flatMap` mô tả **cách biến đổi từng phần tử**. Khi đã có một luồng dữ liệu, chúng ta còn phải quyết định **tổng hợp luồng thành kết quả gì**: danh sách, tập hợp, bản đồ, thống kê, chuỗi văn bản hoặc một cấu trúc nghiệp vụ. Đó là vai trò của **`Collector`**, một mô tả có cấu trúc về quy trình thu thập dữ liệu.

Một `Collector<T, A, R>` có bốn thành phần cốt lõi:

1. **`supplier`**: tạo vùng chứa tích lũy mới.
2. **`accumulator`**: đưa một phần tử đầu vào vào vùng chứa.
3. **`combiner`**: hợp nhất hai vùng chứa đã tích lũy, đặc biệt cần khi luồng được chia phần.
4. **`finisher`**: chuyển vùng chứa nội bộ thành kết quả cuối cùng.

Hiểu bốn thành phần này giúp giải thích cả `Collectors.toList()`, `Collectors.groupingBy(...)` lẫn cách viết collector tùy biến. Quan trọng hơn, nó cho phép suy luận về **phép kết hợp, tính bất biến ở ranh giới, việc chia dữ liệu để xử lý song song và các quy luật đại số** — những chủ đề trung tâm của Functional Programming.

Sau bài học, người học có thể:

- Đọc đúng ba tham số kiểu `T`, `A`, `R` và chữ ký bốn thành phần của `Collector`.
- Viết collector tùy chỉnh bằng `Collector.of(...)` với hoặc không có finisher tường minh.
- Phân biệt **đột biến cục bộ của vùng chứa** với tác dụng phụ làm rò rỉ trạng thái ra ngoài.
- Giải thích và kiểm tra các hợp đồng **identity**, **associativity**, **non-interference** và **thread confinement** trong quy trình collect.
- Hiểu vì sao `combiner` cần thiết ngay cả khi code thường chạy tuần tự, cũng như giới hạn của `CONCURRENT`, `UNORDERED` và `IDENTITY_FINISH`.
- Nhận diện lỗi collector do dùng chung vùng chứa, bỏ dữ liệu của một nhánh, kết hợp sai thứ tự hoặc finisher làm lộ object mutable.
- So sánh `collect` với `reduce`, dùng collector có sẵn và viết test cho collector tùy biến.

> **Phiên bản:** Ví dụ nền tảng `Collector.of` và `Stream.collect` dùng được từ Java 8; các ví dụ dùng `record`, `List.copyOf` hoặc `Stream.toList()` có yêu cầu phiên bản cao hơn. Chương trình tổng hợp ở cuối bài hướng tới **JDK 17+**. Các ví dụ độc lập ở từng mục không nhất thiết ghép nguyên xi thành một tệp; ví dụ hoàn chỉnh sẽ cung cấp tất cả kiểu và import cần thiết.

## 1. Vì sao một Stream cần cơ chế thu thập?

Giả sử có các giá trị số nguyên:

```java
List<Integer> values = List.of(2, 4, 6, 8);
```

Một pipeline có thể chọn số chia hết cho bốn:

```java
Stream<Integer> selected = values.stream()
    .filter(n -> n % 4 == 0);
```

Nhưng `selected` vẫn là một **Stream pipeline**, không phải `List`, `Set` hay một báo cáo nghiệp vụ hoàn chỉnh. Nếu muốn một danh sách, ta có thể gọi:

```java
List<Integer> result = values.stream()
    .filter(n -> n % 4 == 0)
    .collect(Collectors.toList());

// [4, 8]
```

`collect` là **terminal operation**. Nó tiêu thụ luồng để tạo ra kết quả; sau khi đã tiêu thụ, Stream đó không được dùng tiếp cho một terminal operation khác.

Đối số `Collectors.toList()` chính là một `Collector`. Nó mô tả cách thu thập nhiều phần tử thành một `List`, gồm cách khởi tạo vùng chứa, cách thêm phần tử, cách gộp vùng chứa khi cần và cách trả kết quả.

### 1.1. Một Collector không nhất thiết tạo List

```java
Set<Integer> unique = Stream.of(1, 2, 2, 3)
    .collect(Collectors.toSet());

long count = Stream.of("A", "B", "C")
    .collect(Collectors.counting());

String text = Stream.of("An", "Bình", "Chi")
    .collect(Collectors.joining(", "));
```

Cùng một phương thức `collect` có thể tạo các kiểu kết quả khác nhau. Bởi vậy, **Collector là chiến lược tổng hợp có kiểu**, không phải tên gọi khác của danh sách.

### 1.2. Thu thập là một phép giảm có cấu trúc

Ta có thể hình dung:

```text
Stream<T>
   ↓ supplier()               → A ban đầu
   ↓ accumulator(A, T)        → A sau từng phần tử
   ↓ combiner(A, A)           → A sau khi hợp phần
   ↓ finisher(A)              → R cuối cùng
```

Trong pipeline tuần tự đơn giản, không nhất thiết có lời gọi `combiner` nào. Trong pipeline song song, implementation có thể tạo nhiều vùng chứa độc lập, tích lũy từng phần và dùng combiner để gộp. **Không được suy ra số lần gọi chính xác** của supplier, accumulator, combiner hoặc finisher chỉ từ một ví dụ chạy cụ thể.

## 2. Đọc chữ ký `Collector<T, A, R>`

Java định nghĩa interface tổng quát:

```java
interface Collector<T, A, R> {
    Supplier<A> supplier();
    BiConsumer<A, T> accumulator();
    BinaryOperator<A> combiner();
    Function<A, R> finisher();
    Set<Collector.Characteristics> characteristics();
}
```

Đây là **chữ ký minh họa phần API quan trọng**, không phải bản sao đầy đủ của khai báo JDK.

Ba tham số kiểu có vai trò riêng:

| Tham số | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `T` | Kiểu **phần tử đầu vào** của Stream | `Integer` |
| `A` | Kiểu **vùng chứa tích lũy trung gian** (*mutable accumulation type*) | `ArrayList<Integer>` hoặc `MutableStats` |
| `R` | Kiểu **kết quả cuối cùng** trả từ `collect` | `List<Integer>` hoặc `Stats` |

Một collector có thể có `A = R`, nhưng **không bắt buộc**. Ví dụ thu thập các số vào `MutableStats` rồi trả một record `Stats` bất biến: `T = Integer`, `A = MutableStats`, `R = Stats`.

### 2.1. Mô hình bằng kiểu hàm

```text
supplier    : ()       → A
accumulator : (A, T)   → void
combiner    : (A, A)   → A
finisher    : A        → R
```

Vì sao accumulator trả `void` còn combiner trả `A`?

- **Accumulator** được phép cập nhật vùng chứa `A` đã được cấp sẵn. Hợp đồng của nó là **đưa một phần tử vào vùng chứa đó**, không phải trả vùng chứa mới mỗi lần.
- **Combiner** phải chỉ ra vùng chứa `A` dùng để đại diện cho **kết quả hợp nhất hai phần**. Nó có thể sửa vùng chứa bên trái rồi trả lại bên trái, hoặc tạo vùng chứa mới theo hợp đồng thích hợp.
- **Finisher** tạo kết quả `R`; nó có thể là phép đồng nhất nếu vùng chứa trung gian đã chính là kiểu kết quả mong muốn.

Trong Java, cơ chế này thường kết hợp **mutation được giới hạn** với **giao diện hàm**. Đó là đánh đổi thực tế giữa khả năng suy luận và hiệu năng của việc tích lũy dữ liệu.

### 2.2. Sơ đồ dòng dữ liệu

```mermaid
flowchart LR
    A["Stream<T>"] --> P["Chia các phần dữ liệu"]
    P --> S1["supplier() → A₁"]
    P --> S2["supplier() → A₂"]
    S1 --> C1["accumulator(A₁, T)"]
    S2 --> C2["accumulator(A₂, T)"]
    C1 --> M["combiner(A₁, A₂) → A"]
    C2 --> M
    M --> F["finisher(A) → R"]
```

Sơ đồ mô tả **một khả năng tổ chức song song**, không phải quy trình bắt buộc phải tạo đúng hai vùng chứa. Số phần và cách chia do implementation Stream quyết định.

## 3. Supplier: tạo vùng chứa tích lũy mới

`supplier` có kiểu `Supplier<A>` và phương thức SAM `A get()`. Khi collector cần vùng chứa mới, supplier được gọi để tạo nó.

Một ví dụ minh họa:

```java
Supplier<ArrayList<String>> supplier =
    ArrayList::new;

ArrayList<String> first = supplier.get();
ArrayList<String> second = supplier.get();

System.out.println(first == second); // false
```

Mỗi lần `get()` tạo một vùng chứa **độc lập**. Đây là yêu cầu quan trọng: nếu các phần tính toán cùng dùng một object mutable, combiner không còn có thể gộp các phần độc lập đúng cách.

### 3.1. Sai lầm: supplier trả vùng chứa dùng chung

```java
List<String> shared = new ArrayList<>();

Supplier<List<String>> brokenSupplier = () -> shared;

List<String> a = brokenSupplier.get();
List<String> b = brokenSupplier.get();

System.out.println(a == b); // true: cùng một object.
```

Với luồng song song, hai phần xử lý có thể tích lũy vào cùng list mà không có đồng bộ. Ngay cả khi không xảy ra race, combiner có thể vô tình gộp một list **với chính nó**, làm trùng dữ liệu.

Một supplier cho collector thông thường nên tạo vùng chứa **mới và rỗng** mỗi lần gọi:

```java
Supplier<List<String>> correctSupplier =
    ArrayList::new;
```

Không nên nhầm “supplier phải tạo object mới cho collector” với “mọi `Supplier` trong Java buộc phải tạo object mới”. Đây là **hợp đồng của hoạt động tích lũy**, không phải quy tắc chung cho mọi supplier.

### 3.2. Vùng chứa trung gian không nhất thiết là List

```java
final class MutableStats {
    long count;
    long sum;
}

Supplier<MutableStats> makeStats =
    MutableStats::new;
```

Vùng chứa này có thể chỉ là một **object nội bộ** dùng để giữ số lượng và tổng. Người dùng cuối không cần nhìn thấy nó.

### 3.3. Supplier không được phụ thuộc trạng thái bên ngoài một cách phá hợp đồng

Nếu supplier lấy một object mutable đang được chia sẻ toàn cục, mỗi lượt gọi có thể không độc lập. Nếu supplier tự khởi tạo từ các giá trị ngẫu nhiên hoặc thời gian không liên quan, tính xác định của kết quả cũng có thể bị ảnh hưởng. Hãy ưu tiên **khởi tạo trung tính**, nơi chưa có phần tử đầu vào nào được tích lũy.

## 4. Accumulator: thêm từng phần tử vào vùng chứa

`accumulator` là `BiConsumer<A, T>`, nhận vùng chứa `A` và một phần tử nguồn `T`, rồi đưa thông tin của phần tử đó vào vùng chứa.

Ví dụ thu thập chuỗi vào list:

```java
BiConsumer<List<String>, String> accumulator =
    List::add;

List<String> target = new ArrayList<>();

accumulator.accept(target, "An");
accumulator.accept(target, "Bình");

System.out.println(target); // [An, Bình]
```

Dù `List.add` trả `boolean`, phương thức có thể được dùng trong ngữ cảnh `BiConsumer` khi **kết quả trả về bị bỏ qua** theo quy tắc tương thích của method reference Java.

### 4.1. Accumulator cho thống kê

```java
final class MutableStats {
    long count;
    long sum;
}

BiConsumer<MutableStats, Integer> addNumber =
    (stats, value) -> {
        stats.count++;
        stats.sum += value;
    };

MutableStats stats = new MutableStats();
addNumber.accept(stats, 2);
addNumber.accept(stats, 4);

// stats.count = 2
// stats.sum   = 6
```

Các trường `count` và `sum` bị thay đổi, nhưng chỉ trong một **vùng chứa thuộc quyền quản lý của phép collect**. Ở ranh giới trả kết quả, có thể chuyển sang record bất biến để caller không chỉnh sửa trạng thái trung gian.

### 4.2. Accumulator phải mô tả một quy tắc nhất quán

Với đầu vào `[2, 4, 6]`, tích lũy vào một container từ supplier cần cho kết quả cùng ý nghĩa với chia `[2]` và `[4, 6]`, tích lũy hai container rồi gộp chúng. Vì vậy accumulator **không được phụ thuộc tùy tiện** vào số phần, số thread hoặc một bộ đếm ngoài khiến kết quả thay đổi theo cách chia.

Ví dụ không phù hợp:

```java
AtomicInteger globalCounter = new AtomicInteger();

BiConsumer<List<String>, String> unstable =
    (list, value) -> {
        int number = globalCounter.incrementAndGet();
        list.add(number + ":" + value);
    };
```

Khi đổi cách chia hoặc thứ tự thực thi, số đánh dấu có thể không còn đi cùng cùng phần tử. Dù `AtomicInteger` tránh race trên bộ đếm, nó **không làm quy tắc tích lũy trở thành stateless** theo yêu cầu suy luận của Stream.

### 4.3. Accumulator của Collector khác Collector hoàn chỉnh

Một `BiConsumer` chỉ biết **thêm một phần tử**. Nó không tự cho biết cách tạo container mới, gộp nhiều container hoặc chuyển thành kết quả cuối. Đó là lý do không thể coi một accumulator đơn lẻ là collector đủ nghĩa.

## 5. Combiner: hợp nhất hai vùng chứa

`combiner` là `BinaryOperator<A>`, nhận hai trạng thái tích lũy `A` và trả trạng thái biểu diễn **toàn bộ dữ liệu của cả hai**.

Đối với danh sách giữ thứ tự:

```java
BinaryOperator<List<String>> mergeLists =
    (left, right) -> {
        left.addAll(right);
        return left;
    };
```

Ví dụ:

```java
List<String> left = new ArrayList<>(List.of("A", "B"));
List<String> right = new ArrayList<>(List.of("C"));

List<String> merged = mergeLists.apply(left, right);

// merged = [A, B, C].
```

Bên trái bị thay đổi và được trả về; đây là **một cách triển khai hợp lệ** nếu không có các tham chiếu ngoài can thiệp vào quá trình collect và không dùng lại vùng chứa như thể nó chưa bị gộp.

### 5.1. Vì sao combiner cần thiết khi xử lý song song?

Giả sử luồng được chia thành:

```text
Nguồn: [A, B, C, D]

Phần 1: [A, B]  → container_1
Phần 2: [C, D]  → container_2

combiner(container_1, container_2)
                 → [A, B, C, D]
```

Nếu combiner chỉ trả `left` và bỏ `right`, các phần tử của phần 2 bị mất. Nếu combiner ghép `right` trước `left`, một collector cần bảo toàn thứ tự có thể tạo đầu ra sai.

### 5.2. Combiner sai: chỉ giữ một phía

```java
BinaryOperator<List<String>> brokenMerge =
    (left, right) -> left;

// Nếu dữ liệu có trong right, chúng bị mất.
```

Trên pipeline tuần tự, ví dụ dùng collector sai này **có thể vẫn trả đúng** nếu implementation không gọi combiner. Nhưng khi dùng parallel stream, đầu ra có thể thiếu nhiều phần tử.

Vì vậy, **một collector chạy đúng ở chế độ tuần tự không đủ chứng minh combiner đúng**.

### 5.3. Combiner cho thống kê

```java
final class MutableStats {
    long count;
    long sum;
}

BinaryOperator<MutableStats> mergeStats =
    (left, right) -> {
        left.count += right.count;
        left.sum += right.sum;
        return left;
    };
```

Gộp thống kê không cần giữ toàn bộ phần tử gốc: để tính số lượng và tổng, chỉ cần hợp nhất **hai giá trị trung gian** `count` và `sum`. Đây là ví dụ về việc chọn đúng kiểu `A` giúp tiết kiệm bộ nhớ.

### 5.4. Không yêu cầu combiner “phải” dùng mutation

Một combiner có thể tạo object mới từ hai container cũ nếu hợp đồng và chi phí phù hợp. Tuy nhiên, collector thông thường thường ưu tiên **mutation có kiểm soát trên một container** để tránh tạo nhiều object trung gian. Điều bắt buộc là **kết quả hợp nhất đúng và tuân thủ các luật**, không phải một kiểu code cụ thể.

## 6. Finisher: từ vùng chứa nội bộ sang kết quả bên ngoài

`finisher` là `Function<A, R>`. Nó xử lý vùng chứa đã tích lũy xong để tạo kết quả mà caller nhận được.

### 6.1. Khi A và R khác nhau

Giả sử vùng chứa `MutableStats` có hai trường mutable:

```java
final class MutableStats {
    long count;
    long sum;
}

record Stats(long count, long sum, double average) {}

Function<MutableStats, Stats> finish =
    acc -> new Stats(
        acc.count,
        acc.sum,
        acc.count == 0 ? 0.0 : (double) acc.sum / acc.count
    );
```

Kiểu của phép biến đổi:

```text
MutableStats → Stats
       A           R
```

`Stats` là một record chỉ mang dữ liệu kết quả và không để lộ object tích lũy. Người dùng có thể đọc `count`, `sum`, `average` nhưng không được trực tiếp sửa `acc.count` của quá trình thu thập.

### 6.2. Khi A và R trùng nhau: identity finisher

Nếu muốn trả trực tiếp vùng chứa đã được tích lũy, finisher có thể là `Function.identity()`.

```java
Function<List<String>, List<String>> identityFinisher =
    Function.identity();
```

Lúc này:

```text
A = List<String>
R = List<String>

finisher(a) = a
```

Tính chất này liên quan đến `Collector.Characteristics.IDENTITY_FINISH`, nhưng cần **chính xác hơn**: chỉ được gắn đặc tính đó khi việc bỏ qua finisher để dùng trực tiếp `A` làm `R` thật sự hợp lệ, không chỉ vì hai kiểu ngẫu nhiên có tên giống nhau.

### 6.3. Finisher làm cho kết quả bất biến ở ranh giới

```java
Function<List<String>, List<String>> immutableFinish =
    List::copyOf;
```

`List.copyOf` (Java 10+) tạo hoặc trả một danh sách không thể chỉnh sửa qua các thao tác cập nhật thông thường và không chấp nhận phần tử `null`. Nó không sao chép sâu các object mutable bên trong list.

**Không được khai báo `IDENTITY_FINISH`** nếu finisher phải gọi `List.copyOf`: bỏ qua finisher sẽ làm mất bảo đảm về kết quả không thể chỉnh sửa.

### 6.4. Không nên để finisher phụ thuộc vào state ngoài

Nếu finisher gọi `Date.now()` hoặc đọc một map mutable dùng chung để quyết định kết quả, phép collect có thể trả khác nhau dù toàn bộ phần tử giống nhau. Khi cần thời gian hoặc cấu hình, tốt hơn là đưa giá trị đó vào **ngữ cảnh tính toán đã được kiểm soát** hoặc chuyển sang lớp ngoài sau collect.

## 7. Tạo collector bằng `Collector.of`

Đối với collector tùy biến, `Collector.of` cho phép truyền bốn thành phần theo đúng thứ tự:

```java
Collector.of(
    supplier,
    accumulator,
    combiner,
    finisher
);
```

Chữ ký ý tưởng:

```text
Collector.of(
    Supplier<A>,
    BiConsumer<A,T>,
    BinaryOperator<A>,
    Function<A,R>,
    Characteristics...
) → Collector<T,A,R>
```

Java cũng cung cấp overload **không có finisher tường minh**:

```java
Collector.of(
    supplier,
    accumulator,
    combiner
);
```

Overload này dùng dạng **identity finish**, nên `A` và `R` là cùng loại kết quả theo hợp đồng.

### 7.1. Ví dụ đơn giản: collector tự tạo List

```java
Collector<String, ArrayList<String>, ArrayList<String>> listCollector =
    Collector.of(
        ArrayList::new,
        ArrayList::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );

ArrayList<String> names = Stream.of("An", "Bình", "Chi")
    .collect(listCollector);

// [An, Bình, Chi]
```

Ở đây:

| Thành phần | Lambda / method reference | Ý nghĩa |
| --- | --- | --- |
| `supplier` | `ArrayList::new` | Tạo danh sách rỗng mới |
| `accumulator` | `ArrayList::add` | Thêm một String vào danh sách |
| `combiner` | `left.addAll(right); return left` | Nối hai phần kết quả |
| `finisher` | Identity ngầm định | Trả danh sách đã được tích lũy |

Đây chủ yếu là ví dụ để học cơ chế. Trong code thật, nếu chỉ cần danh sách, `Collectors.toList()` hoặc `Collectors.toCollection(ArrayList::new)` thường **rõ ràng và ít lỗi hơn**.

### 7.2. Ví dụ có finisher tạo kết quả không thể chỉnh sửa

```java
Collector<String, ArrayList<String>, List<String>> immutableListCollector =
    Collector.of(
        ArrayList::new,
        ArrayList::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        },
        List::copyOf
    );

List<String> names = Stream.of("An", "Bình")
    .collect(immutableListCollector);

// names.add("Chi"); // UnsupportedOperationException.
```

Ở đây `A = ArrayList<String>` nhưng `R = List<String>`. Quan trọng hơn, **finisher khác identity** vì nó bảo đảm kết quả không thể chỉnh sửa. Do đó collector này **không được mang đặc tính `IDENTITY_FINISH`**.

### 7.3. Một phương thức tự viết không nhất thiết tốt hơn collector có sẵn

Java có sẵn:

```java
List<String> names = Stream.of("An", "Bình")
    .collect(Collectors.toUnmodifiableList());
```

`Collectors.toUnmodifiableList()` có từ Java 10 và không chấp nhận phần tử null. Đừng viết collector tùy biến chỉ để thay thế những phép toán thư viện đã cung cấp, trừ khi cần hợp đồng riêng hoặc mục đích giảng dạy.

## 8. Ví dụ tổng hợp: đếm, cộng và tính trung bình

Đây là trường hợp hữu ích để thấy đầy đủ `T`, `A` và `R`:

```text
T = Integer       (mỗi giá trị đầu vào)
A = MutableStats  (vùng chứa nội bộ)
R = Stats         (bản kết quả)
```

### 8.1. Định nghĩa vùng chứa và kết quả

```java
final class MutableStats {
    long count;
    long sum;

    void add(Integer value) {
        count += 1;
        sum += value;
    }

    MutableStats merge(MutableStats other) {
        count += other.count;
        sum += other.sum;
        return this;
    }
}

record Stats(long count, long sum, double average) {}
```

Đối với `Integer` đầu vào, `sum` là `long` để giảm nguy cơ tràn so với `int`; với khối lượng rất lớn, `long` vẫn có thể tràn. Việc làm tròn `double` của trung bình cũng cần được xét nếu miền yêu cầu độ chính xác tuyệt đối.

### 8.2. Tạo Collector

```java
Collector<Integer, MutableStats, Stats> statsCollector =
    Collector.of(
        MutableStats::new,       // Supplier<A>
        MutableStats::add,       // BiConsumer<A, Integer>
        MutableStats::merge,     // BinaryOperator<A>
        acc -> new Stats(
            acc.count,
            acc.sum,
            acc.count == 0 ? 0.0 :
                (double) acc.sum / acc.count
        )                       // Function<A, Stats>
    );
```

Các method reference thuộc hai dạng:

- `MutableStats::add` là **unbound instance method reference**: đối số đầu của SAM là receiver `MutableStats`, đối số sau là `Integer`.
- `MutableStats::merge` cũng là unbound instance method reference, nhưng SAM của combiner trả lại vùng chứa `MutableStats`.
- `MutableStats::new` là constructor reference tạo vùng chứa mới.
- Finisher là lambda chuyển thành record `Stats`.

### 8.3. Thu thập dữ liệu tuần tự

```java
Stats result = Stream.of(2, 4, 6, 8)
    .collect(statsCollector);

// result.count()   = 4
// result.sum()     = 20
// result.average() = 5.0
```

Từng đầu vào được đưa vào `MutableStats` theo quy tắc `add`. Cuối cùng, `finisher` tạo `Stats`.

### 8.4. Thu thập dữ liệu song song

```java
Stats result = IntStream.rangeClosed(1, 1_000)
    .parallel()
    .boxed()
    .collect(statsCollector);

// count = 1000
// sum = 500500
// average = 500.5
```

Collector này **không khai báo CONCURRENT**: mỗi vùng chứa tích lũy trung gian được quản lý tách biệt, rồi `merge` hợp phần. Vì `count` và `sum` có phép cộng kết hợp trong miền số nguyên không tràn (và cách gộp phù hợp), kết quả nhất quán khi chia thành nhiều phần.

Không có gì yêu cầu callback `add` phải thread-safe khi **một vùng chứa không bị cập nhật đồng thời bởi nhiều thread**. Nếu gắn nhầm `CONCURRENT` và Stream dùng cùng một container ở nhiều thread, các phép `count++` và `sum += value` không còn an toàn.

### 8.5. Tại sao không tính trung bình mỗi lần thêm?

Một cách sai là lưu `average` rồi cập nhật bằng trung bình đơn giản của trung bình cũ và giá trị mới:

```text
Sai:
newAverage = (oldAverage + nextValue) / 2
```

Với dữ liệu `[2, 4, 6]`, cách này có thể cho kết quả không tương đương trung bình số học của cả ba phần tử. Khi kết hợp hai vùng chứa, trung bình của hai trung bình **không** được lấy đều nếu hai phần có số phần tử khác nhau.

Giữ `count` và `sum` trong vùng chứa giúp việc kết hợp dễ đúng hơn, sau đó finisher mới tính `sum / count`. Đây là lý do lựa chọn **kiểu A** quyết định khả năng song song hóa đúng.

## 9. Quy luật identity của Collector

Collector phải tuân thủ các điều kiện để kết quả không phụ thuộc tùy tiện vào việc Stream chia dữ liệu.

Luật **identity** nói rằng một vùng chứa đã tích lũy `a` kết hợp với một vùng chứa **mới, rỗng** từ supplier phải tương đương với `a`:

```text
combiner(a, supplier()) ≈ a
```

Ký hiệu `≈` nghĩa là **tương đương về kết quả quan sát được** của collector, không bắt buộc hai object có cùng địa chỉ bộ nhớ.

### 9.1. Ví dụ với danh sách

```java
List<String> a = new ArrayList<>(List.of("A", "B"));
List<String> empty = new ArrayList<>();

a.addAll(empty);

// a vẫn chứa ["A", "B"].
```

Việc thêm vùng chứa rỗng không thay đổi dữ liệu. Đây là tính chất mong muốn của combiner dùng `addAll`.

### 9.2. Vi phạm identity do supplier không trung tính

```java
Supplier<List<String>> wrong = () ->
    new ArrayList<>(List.of("DEFAULT"));
```

Nếu mỗi phần của một parallel stream bắt đầu với `["DEFAULT"]`, giá trị mặc định có thể xuất hiện **nhiều lần**, tùy cách chia nguồn.

Một supplier của collector tích lũy danh sách thường phải trả **danh sách rỗng**, còn việc thêm giá trị mặc định (nếu đúng nghiệp vụ) nên xảy ra theo một bước **tường minh, không phụ thuộc số lượng container**.

### 9.3. Khi identity có ý nghĩa khác “0”

- Với tổng số: phần tử trung tính là `0`.
- Với phép nhân: phần tử trung tính là `1`.
- Với nối chuỗi: phần tử trung tính là chuỗi rỗng.
- Với ghép tập hợp: phần tử trung tính là tập hợp rỗng.
- Với thống kê `(count, sum)`: phần tử trung tính là `(0, 0)`.

Supplier phải tạo trạng thái trung tính **đối với phép gộp đã thiết kế**, không nhất thiết lúc nào cũng là số `0`.

## 10. Quy luật associativity và phép hợp dữ liệu từng phần

Luật **associativity** mô tả rằng cùng các phần tử, việc nhóm lại các phần rồi gộp phải giữ kết quả theo hợp đồng.

Giả sử đầu vào `t1, t2`:

```text
Cách tuần tự:
a = supplier()
accumulator(a, t1)
accumulator(a, t2)

Cách chia:
b = supplier()
accumulator(b, t1)

c = supplier()
accumulator(c, t2)

d = combiner(b, c)

Kỳ vọng:
finisher(a) ≈ finisher(d)
```

Với nhiều nhóm, combiner cần có tính kết hợp theo cách so sánh kết quả:

```text
combine(combine(a, b), c)
    ≈
combine(a, combine(b, c))
```

### 10.1. Gộp danh sách có tính kết hợp nhưng không giao hoán

```text
([A] ++ [B]) ++ [C] = [A, B, C]

[A] ++ ([B] ++ [C]) = [A, B, C]
```

Nối danh sách **kết hợp** được nhưng **không giao hoán**:

```text
[A] ++ [B] = [A, B]
[B] ++ [A] = [B, A]
```

Nếu collector cần giữ encounter order, combiner phải bảo toàn thứ tự dữ liệu theo quy tắc của Stream. **Đổi chỗ hai container** chỉ vì phép gộp “có vẻ hợp thành được” là sai khi kết quả có thứ tự.

### 10.2. Gộp bằng phép trừ là phản ví dụ

Nếu collector dùng:

```text
combine(a, b) = a - b
```

thì:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Kết quả thay đổi theo cách nhóm. Một combiner dựa trên phép trừ như vậy **không thỏa associativity**; code có thể sai khi song song hóa.

### 10.3. Dấu phẩy động và tính kết hợp

Trong số học thực, phép cộng kết hợp. Nhưng `double` của Java dùng biểu diễn hữu hạn, nên phép cộng có thể khác do làm tròn:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

// (a + b) + c thường là 1.0.
// a + (b + c) có thể là 0.0 do làm tròn.
```

Các collector tính tổng/trung bình bằng số thực có thể có sai khác nhỏ giữa cách thực thi tuần tự và song song. Nếu ứng dụng cần độ chính xác chặt chẽ, cân nhắc `BigDecimal`, thứ tự tổng hợp hoặc thuật toán tổng có bù sai số, cùng chính sách làm tròn rõ ràng.

Không nên nhầm **hợp đồng được thiết kế để gộp đúng** với cam kết rằng mọi phép tính số thực có kết quả bit-for-bit như nhau trong mọi cách nhóm.

## 11. Mutable reduction và ranh giới của tính thuần

Nhiều người mới học FP ngạc nhiên khi collector dùng `ArrayList.add` hoặc cập nhật trường `count`. Có phải dùng mutable accumulator là **không thể lập trình hàm**?

Câu trả lời phụ thuộc vào **ranh giới quan sát**.

- Trong phần lõi, ta có thể xem kết quả là một hàm tổng hợp dữ liệu.
- Trong implementation, collector có thể dùng **mutation cục bộ** để giảm cấp phát.
- Nếu vùng chứa được tạo riêng, không rò rỉ ra ngoài và kết quả cuối không phụ thuộc vào lịch chạy, caller có thể suy luận ở mức phép biến đổi đầu vào → đầu ra.
- Nếu vùng chứa mutable bị chia sẻ hoặc callback đọc/ghi state ngoài, khả năng suy luận giảm mạnh.

### 11.1. Mutation cục bộ khác mutation toàn cục

```java
List<String> names = Stream.of("A", "B")
    .collect(Collectors.toCollection(ArrayList::new));
```

Collector có thể thay đổi list nội bộ khi tích lũy. Điều đó khác với:

```java
List<String> external = new ArrayList<>();

Stream.of("A", "B").forEach(external::add);
```

Ở ví dụ thứ hai, danh sách `external` thuộc phạm vi bên ngoài pipeline. Khi chuyển sang parallel stream, `external::add` có thể gây race và kết quả không nhất quán.

**Tập trung hiệu ứng trong một vùng chứa được quản lý** là chiến lược thiết kế, không phải lý do để bỏ qua quy tắc thread-safety hoặc quản lý sở hữu dữ liệu.

### 11.2. Finisher có thể tạo kết quả bất biến

```java
List<String> safe = Stream.of("A", "B")
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        List::copyOf
    ));
```

Vùng chứa `A` có thể mutable trong quá trình collect, nhưng `R` là danh sách không thể chỉnh sửa qua API chuẩn.

Tuy nhiên, nếu các phần tử là object mutable, `List.copyOf` **không khóa mọi trạng thái nằm sâu bên trong**. Bất biến sâu cần chính sách dữ liệu riêng.

### 11.3. Collector không tự bảo đảm callback thuần

Nếu accumulator còn ghi log, ghi DB hoặc tạo sự kiện bất đồng bộ, việc chia dữ liệu, dừng sớm hoặc đổi cách thực thi có thể làm số lần/timing hiệu ứng khác đi. Giữ **quy tắc tích lũy dữ liệu** trong collector; đưa I/O ra lớp ngoài khi có thể.

## 12. Collector Characteristics: ba đặc tính phải hiểu đúng

`Collector.Characteristics` cung cấp thông tin bổ sung để implementation Stream có thể chọn chiến lược xử lý.

Ba đặc tính chính:

| Đặc tính | Ý nghĩa | Điều kiện cần chú ý |
| --- | --- | --- |
| `IDENTITY_FINISH` | Finisher tương đương phép đồng nhất và có thể bị bỏ qua | `A` phải dùng được như `R` theo hợp đồng |
| `UNORDERED` | Kết quả không phụ thuộc encounter order của phần tử | Không dùng khi kết quả là danh sách cần thứ tự |
| `CONCURRENT` | Accumulator được thiết kế để nhiều thread cập nhật **cùng một container** | Container và các phép cập nhật phải thực sự thread-safe |

### 12.1. IDENTITY_FINISH

Ví dụ collector trả chính `ArrayList` nội bộ có thể có `IDENTITY_FINISH`. Khi dùng overload `Collector.of(supplier, accumulator, combiner)`, JDK tạo một collector có identity finish.

Không được gắn `IDENTITY_FINISH` cho collector có finisher phải chuyển `MutableStats → Stats` hoặc `ArrayList → List.copyOf(...)`.

Nếu khai báo sai, implementation có thể bỏ qua finisher và tạo **lỗi kiểu hoặc kết quả sai**.

### 12.2. UNORDERED

Collector đếm số lượng hoặc tổng các số thường không quan tâm thứ tự phần tử. Ngược lại, collector nối chuỗi thành `"A,B,C"` hoặc thu vào list có thứ tự sẽ bị thay đổi nghĩa nếu đảo thứ tự.

`UNORDERED` không đồng nghĩa “kết quả là Set”. Một collector có thể trả Map, List hoặc thống kê nhưng được phép bỏ encounter order **nếu hợp đồng dữ liệu thật sự không quan tâm thứ tự**.

### 12.3. CONCURRENT

Nếu một collector có `CONCURRENT`, implementation có thể cho nhiều thread gọi accumulator trên **cùng một vùng chứa `A`**. Chỉ khai báo khi cấu trúc và cập nhật bảo đảm an toàn.

Với một collector `CONCURRENT`, concurrent reduction vào cùng một vùng chứa thường được áp dụng khi **nguồn không có thứ tự** hoặc collector cũng đánh dấu `UNORDERED`. Nếu nguồn có encounter order và collector không `UNORDERED`, implementation không được tùy tiện hy sinh yêu cầu thứ tự.

Collector `MutableStats` với `long count; long sum;` và `count++` ở phần trước **không an toàn nếu gắn CONCURRENT**. Nó vẫn dùng được với parallel stream khi **không** khai báo đặc tính đó, vì các vùng chứa riêng được gộp đúng cách.

### 12.4. Một ví dụ concurrent collector đơn giản

```java
Collector<Integer, LongAdder, Long> concurrentSum =
    Collector.of(
        LongAdder::new,
        (adder, value) -> adder.add(value),
        (left, right) -> {
            left.add(right.sum());
            return left;
        },
        LongAdder::sum,
        Collector.Characteristics.CONCURRENT,
        Collector.Characteristics.UNORDERED
    );

long total = IntStream.rangeClosed(1, 1_000)
    .parallel()
    .boxed()
    .collect(concurrentSum);

// 500500
```

`LongAdder` cho phép nhiều thread cộng dồn an toàn trên cùng instance. Collector này không có `IDENTITY_FINISH` vì finisher chuyển `LongAdder` thành `Long`.

Tính kết hợp và chính sách độ tràn số vẫn cần được xét; `LongAdder` không tự giải quyết yêu cầu độ chính xác vượt phạm vi `long`. Nếu chưa thực sự cần tối ưu luồng song song, collector không concurrent với vùng chứa riêng thường dễ kiểm tra hơn.

## 13. So sánh collect và reduce

Java có hai cách tổng hợp quan trọng:

- `reduce`: kết hợp các **giá trị kết quả** theo một phép giảm thường được thiết kế theo phong cách bất biến.
- `collect`: dùng một **vùng chứa tích lũy mutable** theo hợp đồng Collector.

### 13.1. reduce cho tổng số đơn giản

```java
int total = Stream.of(2, 4, 6)
    .reduce(0, Integer::sum);

// 12
```

`0` là phần tử đơn vị của phép cộng; `Integer::sum` kết hợp hai `Integer`. Mẫu này rõ nghĩa cho phép giảm trên một giá trị số.

### 13.2. collect cho cấu trúc tích lũy

```java
List<Integer> values = Stream.of(2, 4, 6)
    .collect(Collectors.toList());
```

Tạo list bằng một collector giúp Stream quản lý **nhiều container trung gian** và combiner phù hợp khi cần.

### 13.3. Sai lầm: dùng reduce để mutate list dùng chung

```java
List<Integer> identity = new ArrayList<>();

// KHÔNG NÊN:
// List<Integer> result = Stream.of(1, 2, 3)
//     .parallel()
//     .reduce(
//         identity,
//         (list, value) -> {
//             list.add(value);
//             return list;
//         },
//         (left, right) -> {
//             left.addAll(right);
//             return left;
//         }
//     );
```

`identity` ở đây là **một object mutable duy nhất** có thể được dùng ở nhiều nhánh khi reduce song song. Kết quả có nguy cơ race hoặc trùng dữ liệu, vi phạm giả định về identity và tính kết hợp.

Thay bằng:

```java
List<Integer> result = Stream.of(1, 2, 3)
    .parallel()
    .collect(Collectors.toList());
```

Không nên hiểu “reduce thuần còn collect không thuần” theo nghĩa tuyệt đối; điều cốt lõi là dùng phép toán **đúng hợp đồng** cho kiểu dữ liệu và hình thức tích lũy.

## 14. Collector có sẵn: cùng bốn vai trò trong nhiều bài toán

Hiểu bốn thành phần giúp đọc collector chuẩn của `java.util.stream.Collectors` mà không nhất thiết tự viết tất cả.

### 14.1. toList, toSet và toCollection

```java
List<String> list = Stream.of("A", "B", "A")
    .collect(Collectors.toList());

Set<String> set = Stream.of("A", "B", "A")
    .collect(Collectors.toSet());

ArrayList<String> arrayList = Stream.of("A", "B")
    .collect(Collectors.toCollection(ArrayList::new));
```

Lưu ý:

- `Collectors.toList()` **không bảo đảm cụ thể loại list, tính mutable hoặc thread-safety** của kết quả theo hợp đồng chung.
- `Collectors.toSet()` không cam kết thứ tự lặp qua phần tử của set.
- `toCollection(ArrayList::new)` diễn đạt rõ loại container cần tạo khi ứng dụng thật sự cần `ArrayList`.
- `Stream.toList()` (Java 16+) trả danh sách không thể chỉnh sửa; không đồng nghĩa với `Collectors.toList()`.

### 14.2. joining: accumulator và combiner cho chuỗi

```java
String csv = Stream.of("An", "Bình", "Chi")
    .collect(Collectors.joining(", "));

// "An, Bình, Chi"
```

Về mặt ý tưởng, vùng chứa có thể là một đối tượng chuyên nối chuỗi như `StringJoiner`: accumulator thêm một đoạn, combiner ghép các đoạn đã có và finisher trả `String`.

Có thể viết collector tùy chỉnh để nhìn rõ cơ chế:

```java
Collector<String, StringJoiner, String> joiner =
    Collector.of(
        () -> new StringJoiner(", "),
        StringJoiner::add,
        StringJoiner::merge,
        StringJoiner::toString
    );

String joined = Stream.of("A", "B", "C")
    .collect(joiner);

// "A, B, C"
```

Không nên thay `StringJoiner::merge` bằng nối chuỗi thiếu quy ước dấu phân tách; khi gộp từng phần, kết quả sẽ sai.

### 14.3. groupingBy và downstream collector

```java
record Person(String name, String city) {}

List<Person> people = List.of(
    new Person("An", "Hà Nội"),
    new Person("Bình", "Huế"),
    new Person("Chi", "Hà Nội")
);

Map<String, Long> countByCity = people.stream()
    .collect(Collectors.groupingBy(
        Person::city,
        Collectors.counting()
    ));

// "Hà Nội" -> 2, "Huế" -> 1.
```

`groupingBy` tổ chức nhiều vùng chứa con theo khóa, còn collector `counting()` mô tả **cách tổng hợp các phần tử trong mỗi nhóm**. Đây là một ví dụ về **hợp thành Collector**: không cần triển khai thủ công tất cả supplier/accumulator/combiner cho từng tình huống.

### 14.4. mapping và collectingAndThen

```java
Map<String, List<String>> namesByCity = people.stream()
    .collect(Collectors.groupingBy(
        Person::city,
        Collectors.mapping(
            Person::name,
            Collectors.toList()
        )
    ));
```

`mapping` biến đổi mỗi phần tử trước khi đưa vào downstream collector. `collectingAndThen` thêm một bước hoàn tất sau collector khác:

```java
List<String> immutableNames = people.stream()
    .map(Person::name)
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        List::copyOf
    ));
```

Finisher `List::copyOf` diễn đạt rõ hợp đồng bất biến của kết quả ngoài, thay vì yêu cầu caller biết container trung gian bên trong.

### 14.5. teeing: hai phép thu thập trên cùng luồng

Từ Java 12, `Collectors.teeing` cho phép chạy hai collector downstream và dùng một hàm kết hợp kết quả:

```java
record CountAndSum(long count, long sum) {}

CountAndSum stats = Stream.of(2, 4, 6)
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Integer::longValue),
        CountAndSum::new
    ));

// stats = CountAndSum[count=3, sum=12].
```

Đây là một lựa chọn khi không cần tự thiết kế mutable accumulator. Kết quả `CountAndSum` là record có hai phần, được tạo bằng **hàm hoàn tất cấp cao** kết hợp hai kết quả downstream.

Không phải mọi trường hợp dùng `teeing` đều hiệu quả hơn collector tùy biến; khi xử lý lượng dữ liệu lớn, chi phí và tính dễ đọc cần được cân nhắc trên bài toán thực tế.

## 15. Những lỗi dễ gặp khi tự viết Collector

### 15.1. Lỗi supplier dùng chung object

```java
List<Integer> shared = new ArrayList<>();

Collector<Integer, List<Integer>, List<Integer>> broken =
    Collector.of(
        () -> shared,
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
```

Hai container “khác nhau” có thể thật ra cùng trỏ vào `shared`. Điều này không phù hợp với mô hình tích lũy độc lập khi phân mảnh.

### 15.2. Lỗi combiner làm mất một phía

```java
BinaryOperator<List<Integer>> broken =
    (left, right) -> left;
```

Kiểm thử một luồng tuần tự ngắn chưa chắc phát hiện. Bài test cần **tự tạo hai container đã tích lũy** rồi kiểm tra gộp, hoặc dùng parallel stream trên tập đủ lớn kết hợp với khẳng định toàn bộ dữ liệu — nhưng test song song không thay thế việc kiểm tra luật.

### 15.3. Lỗi combiner tạo thứ tự sai

```java
BinaryOperator<List<String>> backwards =
    (left, right) -> {
        right.addAll(left);
        return right;
    };
```

Với kết quả cần encounter order, combiner này có thể đảo thứ tự các phần. Tính kết hợp không có nghĩa được phép **đổi chỗ** các nhánh.

### 15.4. Lỗi đánh dấu IDENTITY_FINISH sai

```java
// Đừng gắn IDENTITY_FINISH nếu finisher trả Stats
// từ MutableStats hoặc trả List.copyOf(accumulator).
```

Implementation có quyền bỏ finisher dựa trên đặc tính đó; khai báo sai có thể dẫn tới kết quả không đúng kiểu hoặc không đúng hợp đồng.

### 15.5. Lỗi khai báo CONCURRENT khi container không thread-safe

```java
// Không được đánh dấu CONCURRENT cho List::add vào ArrayList
// hoặc count++ trên một accumulator dùng chung.
```

Có thể chạy đúng hàng nghìn lần rồi thất bại ở môi trường tải cao. Cần xem hợp đồng thread-safety của **toàn bộ thao tác tích lũy**, không chỉ loại container.

### 15.6. Lỗi giữ tham chiếu tới accumulator sau khi kết thúc

Nếu finisher trả một object mutable bị chia sẻ với phần nội bộ khác hoặc giữ một tham chiếu đến vùng chứa mà worker bên ngoài có thể tiếp tục sửa, kết quả có thể thay đổi ngoài ý muốn. Khi cần snapshot, tạo kết quả bất biến hoặc bản sao có chính sách sở hữu rõ.

### 15.7. Lỗi mặc định danh sách có thứ tự là UNORDERED

Collector tạo `List` có thể được định nghĩa theo nhiều ý nghĩa, nhưng nếu người dùng mong phần tử giữ thứ tự nguồn, không được tùy tiện gắn `UNORDERED` vì nó cho phép implementation bỏ cam kết encounter order của phép collect.

## 16. Kiểm thử Collector qua bốn thành phần và các luật

Kiểm thử một collector không nên chỉ gọi `collect` với một danh sách nhỏ rồi thấy kết quả đúng. Cần kiểm tra cả **khởi tạo, tích lũy, gộp từng phần và hoàn tất**.

### 16.1. Kiểm tra trực tiếp bốn thành phần

Giả sử đã có:

```java
Collector<Integer, MutableStats, Stats> collector =
    statsCollector;
```

Tạo hai vùng chứa rồi tích lũy:

```java
MutableStats left = collector.supplier().get();
MutableStats right = collector.supplier().get();

collector.accumulator().accept(left, 2);
collector.accumulator().accept(left, 4);
collector.accumulator().accept(right, 6);
collector.accumulator().accept(right, 8);

MutableStats merged =
    collector.combiner().apply(left, right);

Stats result = collector.finisher().apply(merged);

// count=4, sum=20, average=5.0.
```

Đây là cách **buộc combiner được thực thi** trong bài test, thay vì hy vọng parallel stream sẽ gọi đúng nhánh cần kiểm tra.

### 16.2. Kiểm tra identity với vùng chứa rỗng

```java
MutableStats accumulated = collector.supplier().get();
collector.accumulator().accept(accumulated, 10);

MutableStats empty = collector.supplier().get();
MutableStats combined =
    collector.combiner().apply(accumulated, empty);

Stats result = collector.finisher().apply(combined);

// Kỳ vọng count=1, sum=10, average=10.0.
```

Nếu supplier khởi tạo trạng thái không trung tính, test này có thể phát hiện.

### 16.3. Kiểm tra kết hợp ba phần

Ta có thể thu thập ba dãy riêng, rồi so sánh hai kiểu nhóm:

```text
combine(combine(A, B), C)

và

combine(A, combine(B, C))
```

**Lưu ý khi test mutable container:** hai biểu thức trên không nên dùng chung một instance `A`, `B`, `C`, vì combiner có thể sửa container. Hãy tạo **các bộ container độc lập**, rồi so sánh kết quả đã finish của chúng.

### 16.4. Kiểm tra cả tuần tự và song song

```java
List<Integer> input = IntStream.rangeClosed(1, 1_000)
    .boxed()
    .toList();

Stats sequential = input.stream().collect(statsCollector);
Stats parallel = input.parallelStream().collect(statsCollector);

if (!sequential.equals(parallel)) {
    throw new AssertionError("Kết quả thống kê khác nhau");
}
```

Bài test giúp phát hiện một số sai sót, nhưng không chứng minh đúng với mọi cách chia dữ liệu hay mọi lịch chạy. Kết hợp test với việc suy luận **identity, associativity, thread confinement và xử lý overflow**.

### 16.5. Những trường hợp biên cần có

| Tình huống | Điều cần xác minh |
| --- | --- |
| Stream rỗng | Kết quả từ supplier và finisher có nghĩa đúng |
| Một phần tử | Accumulator hoạt động chính xác |
| Nhiều phần tử, thứ tự khác nhau | Kết quả phụ thuộc/không phụ thuộc thứ tự đúng hợp đồng |
| Nhiều phân vùng | Combiner không mất hoặc lặp dữ liệu |
| Giá trị null (nếu được phép) | Callback và finisher xử lý nhất quán |
| Số rất lớn | Không tràn hoặc có chính sách khi tràn |
| Parallel | Không có race trong mô hình sử dụng được phép |
| R = giá trị bất biến | Không thể sửa trực tiếp kết quả cuối qua API công khai |

## 17. Chương trình Java 17+ hoàn chỉnh: Collector thống kê

Đặt mã sau vào tệp `CollectorComponentsDemo.java`. Đoạn chương trình độc lập này định nghĩa đủ kiểu, import và kiểm tra bốn thành phần; nó không cần cơ sở dữ liệu hoặc framework ngoài.

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Collector;
import java.util.stream.IntStream;

public class CollectorComponentsDemo {

    static final class MutableStats {
        long count;
        long sum;

        void add(Integer number) {
            Objects.requireNonNull(number, "number");
            count++;
            sum += number;
        }

        MutableStats merge(MutableStats other) {
            count += other.count;
            sum += other.sum;
            return this;
        }
    }

    record Stats(long count, long sum, double average) {}

    static Collector<Integer, MutableStats, Stats> collector() {
        return Collector.of(
            MutableStats::new,
            MutableStats::add,
            MutableStats::merge,
            a -> new Stats(
                a.count,
                a.sum,
                a.count == 0
                    ? 0.0
                    : (double) a.sum / a.count
            )
        );
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Collector<Integer, MutableStats, Stats> c =
            collector();

        Stats sequential = List.of(2, 4, 6, 8).stream()
            .collect(c);

        check(
            sequential.equals(new Stats(4, 20, 5.0)),
            "Thống kê tuần tự sai"
        );

        Stats parallel = IntStream.rangeClosed(1, 1_000)
            .parallel()
            .boxed()
            .collect(c);

        check(parallel.count() == 1_000, "Sai count");
        check(parallel.sum() == 500_500, "Sai sum");
        check(parallel.average() == 500.5, "Sai average");

        // Buộc combiner chạy với hai phần dữ liệu.
        MutableStats left = c.supplier().get();
        MutableStats right = c.supplier().get();

        c.accumulator().accept(left, 2);
        c.accumulator().accept(left, 4);
        c.accumulator().accept(right, 6);
        c.accumulator().accept(right, 8);

        MutableStats merged = c.combiner().apply(left, right);
        Stats manual = c.finisher().apply(merged);

        check(manual.equals(sequential), "Sai combiner");

        // Supplier khởi tạo trạng thái trung tính.
        Stats empty = List.<Integer>of().stream().collect(c);
        check(
            empty.equals(new Stats(0, 0, 0.0)),
            "Sai trường hợp rỗng"
        );

        System.out.println(sequential);
        System.out.println(parallel);
        System.out.println(empty);
    }
}
```

Đầu ra đại diện:

```text
Stats[count=4, sum=20, average=5.0]
Stats[count=1000, sum=500500, average=500.5]
Stats[count=0, sum=0, average=0.0]
```

### 17.1. Vì sao chương trình phù hợp với Functional Programming?

- Quy tắc tổng hợp được biểu diễn bằng **một Collector có kiểu rõ ràng**.
- MutableStats là **chi tiết triển khai trung gian**, không bị trả ra ngoài.
- Kết quả cuối là record `Stats`; việc tính toán trung bình nằm trong finisher.
- Không có I/O trong accumulator và combiner; `System.out.println` chỉ xuất hiện ở lớp ngoài `main`.
- Có thể phân vùng dữ liệu rồi gộp vì phép cộng `count/sum` đáp ứng luật trong miền dữ liệu minh họa.
- Phép kiểm thử không cần thay đổi thời gian hoặc nguồn ngẫu nhiên của hệ thống.

### 17.2. Điều ví dụ chưa giải quyết

- Chưa chọn chính sách khi tổng `long` tràn.
- Chưa biểu diễn lỗi null thành kiểu `Result`; callback ném `NullPointerException` khi nhận null.
- Chưa xử lý dữ liệu `double` hoặc độ chính xác số thập phân trong tính toán tài chính.
- Chưa đánh giá hiệu năng trước/ sau khi thay bằng `Collectors.summarizingInt` hoặc `teeing`.
- Chưa chạy QA chuyên môn/kiểm thử tích hợp với workload thực tế.

Một bài thực hành tốt là so sánh collector tự viết với `Collectors.summarizingInt(Integer::intValue)` để hiểu API chuẩn đã cung cấp những gì.

## 18. Lựa chọn thiết kế khi dùng Collector trong phần mềm thực tế

Khi cần tổng hợp dữ liệu, hãy xem xét theo thứ tự:

1. **Có collector chuẩn phù hợp không?** Thử `toList`, `toSet`, `joining`, `groupingBy`, `partitioningBy`, `summarizingInt`, `mapping`, `collectingAndThen` hoặc `teeing`.
2. **Kết quả cuối cần kiểu gì?** Nếu cần record bất biến hoặc báo cáo có kiểu, quyết định `R` trước rồi thiết kế `A`.
3. **Có thể gộp các kết quả từng phần không?** Hãy tìm một phép gộp có **identity** và **associativity**.
4. **Supplier có tạo vùng chứa độc lập và trung tính không?** Không dùng object mutable chia sẻ.
5. **Accumulator có chỉ sửa trạng thái nội bộ không?** Tránh I/O và mutation từ các tham chiếu bên ngoài.
6. **Combiner có giữ toàn bộ thông tin và thứ tự cần thiết không?** Test bằng cách chia dữ liệu thủ công.
7. **Finisher cần chạy thật không?** Nếu tạo immutable copy hoặc đổi kiểu, đừng đánh dấu `IDENTITY_FINISH`.
8. **Cần concurrent reduction không?** Chỉ dùng `CONCURRENT` khi container và mọi phép cập nhật thật sự hỗ trợ; parallel không đồng nghĩa cần concurrent collector.
9. **Có dữ liệu rỗng, null, duplicate key hoặc tràn số không?** Xác định hợp đồng cho từng trường hợp.
10. **Đã đo hiệu năng chưa?** Một collector tự viết có thể phức tạp hoặc chậm hơn collector chuẩn trong JDK.

### 18.1. Bảng chọn nhanh

| Nhu cầu | Gợi ý |
| --- | --- |
| Thu thập phần tử thành list | `Collectors.toList()` hoặc `Stream.toList()` tùy hợp đồng mutable |
| Cần đúng loại collection | `Collectors.toCollection(factory)` |
| Kết quả list không thể chỉnh sửa | `Collectors.toUnmodifiableList()` / `collectingAndThen` |
| Tạo map theo khóa, có thể trùng khóa | `Collectors.toMap` với merge function rõ ràng |
| Gom theo khóa và tính số lượng | `groupingBy(key, counting())` |
| Nối chuỗi có dấu phân cách | `joining(delimiter)` |
| Thống kê số | `summarizingInt/Long/Double` |
| Hai tổng hợp cùng dữ liệu | `teeing` (Java 12+) |
| Kết quả miền đặc thù | `Collector.of`, kiểm tra đầy đủ bốn thành phần |

### 18.2. Cẩn trọng với duplicate key và null

`Collectors.toMap(keyMapper, valueMapper)` có thể ném `IllegalStateException` khi hai phần tử sinh cùng khóa theo overload không có merge function. Nếu trùng khóa là tình huống nghiệp vụ bình thường, truyền một **merge function** có chính sách rõ (giữ cũ, giữ mới, cộng dồn hoặc trả lỗi ở ranh giới).

Các collector khác có quy định riêng về null. Ví dụ `Collectors.toUnmodifiableList` không cho phép phần tử null. Đừng giả định mọi collector đều nhận null hoặc xử lý duplicate key giống nhau.

## 19. Những hiểu nhầm phổ biến

1. **“Collector chỉ là một List.”** Sai: `Collector<T,A,R>` là mô tả tổng hợp, có thể trả nhiều loại `R`.
2. **“T, A và R luôn là cùng kiểu.”** Sai. `Integer → MutableStats → Stats` là phản ví dụ.
3. **“Supplier chạy đúng một lần cho mọi phép collect.”** Không có bảo đảm như vậy khi phân vùng hoặc xử lý song song.
4. **“Supplier có thể trả một singleton list mutable dùng chung.”** Sai với collector cần các vùng chứa độc lập.
5. **“Accumulator phải trả A để phép tính dùng được.”** Sai: SAM của accumulator là `void accept(A,T)`.
6. **“Combiner chỉ là tối ưu nên có thể viết tùy ý.”** Sai. Nó phải gộp đúng các phần và thỏa luật.
7. **“Nếu chạy tuần tự đúng thì collector chắc chắn chạy song song đúng.”** Sai: combiner có thể chưa từng được kiểm tra.
8. **“Combiner phải giao hoán.”** Không nhất thiết. Nối list phải giữ thứ tự, dù phép nối có tính kết hợp.
9. **“Combiner có thể chỉ trả left vì right sẽ tự được xử lý.”** Sai: dữ liệu của right bị mất.
10. **“Finisher luôn được gọi và luôn là identity.”** Sai: có thể chuyển `A → R`, còn `IDENTITY_FINISH` cho phép bỏ qua finisher.
11. **“Đánh dấu IDENTITY_FINISH khi có List.copyOf là ổn.”** Sai: làm mất hợp đồng kết quả bất biến.
12. **“Parallel Stream bắt buộc collector phải CONCURRENT.”** Sai: collector không concurrent vẫn có thể được chia thành các container riêng rồi gộp.
13. **“CONCURRENT chỉ cần thấy ArrayList dùng trong parallel stream.”** Sai: `ArrayList.add` không an toàn khi nhiều thread cập nhật cùng instance.
14. **“UNORDERED có nghĩa mọi kết quả bị đảo thứ tự.”** Không: nó có nghĩa collector không cam kết phụ thuộc encounter order.
15. **“Mutation trong accumulator buộc toàn bộ pipeline không thể suy luận.”** Không nhất thiết: mutation cục bộ được giới hạn có thể là chi tiết triển khai an toàn theo hợp đồng.
16. **“Collectors.toList luôn trả ArrayList mutable.”** API không bảo đảm điều đó.
17. **“Stream.toList và Collectors.toList có cùng hợp đồng.”** Không: `Stream.toList()` trả list không thể chỉnh sửa.
18. **“Có thể dùng reduce với cùng một mutable identity trong parallel stream.”** Thường sai hợp đồng vì các phần có thể chia sẻ identity object.
19. **“Cộng double luôn kết hợp chính xác như số thực.”** Sai do sai số làm tròn.
20. **“Một kết quả test song song giống tuần tự là đủ chứng minh collector đúng.”** Không đủ: cần kiểm tra các luật và nhiều trường hợp biên.

## 20. Bài tập thực hành

**Bài 1 — Ba kiểu.** Với `Collector<Integer, MutableStats, Stats>`, giải thích `T`, `A`, `R`. Vì sao `MutableStats` không nên bị trả trực tiếp cho caller nếu mục tiêu là kết quả bất biến?

**Bài 2 — Supplier.** Tạo `Supplier<List<String>>` đúng cho collector. Nêu lỗi nếu supplier luôn trả cùng một `ArrayList`.

**Bài 3 — Accumulator.** Viết `BiConsumer<List<String>, String>` thêm một chuỗi vào list. Vì sao nó có kiểu trả về `void` dù `List.add` trả boolean?

**Bài 4 — Combiner.** Viết `BinaryOperator<List<Integer>>` nối hai list theo thứ tự left trước right. Nêu một input mà `(left,right) -> left` làm mất dữ liệu.

**Bài 5 — Finisher.** Thiết kế `MutableStats(count,sum) → Stats(count,sum,average)`, xử lý trường hợp `count = 0`. Có được đánh dấu `IDENTITY_FINISH` không?

**Bài 6 — Collector.of.** Viết `Collector<String, ArrayList<String>, List<String>>` bằng `Collector.of`: tạo list mới, thêm chuỗi, gộp list và trả kết quả qua `List.copyOf`.

**Bài 7 — Luật identity.** Giải thích vì sao supplier trả `new ArrayList<>(List.of("DEFAULT"))` có thể tạo nhiều `"DEFAULT"` nếu Stream chia nhiều phần.

**Bài 8 — Associativity.** Cho phép gộp `a - b`. Chứng minh bằng ba số rằng nó không kết hợp; vì sao không nên dùng để gộp kết quả từng phần?

**Bài 9 — Thứ tự.** Dùng nối list để minh họa tại sao `A ++ B` khác `B ++ A` dù phép nối có tính kết hợp.

**Bài 10 — Parallel.** Một collector có `count++` trên MutableStats nhưng không đánh dấu `CONCURRENT`. Vì sao nó có thể dùng với parallel stream khi supplier/combiner đúng? Nếu gắn `CONCURRENT`, rủi ro nào xuất hiện?

**Bài 11 — Đặc tính.** Phân biệt `CONCURRENT`, `UNORDERED`, `IDENTITY_FINISH`. Với collector trả `List.copyOf`, đặc tính nào chắc chắn không được dùng?

**Bài 12 — Reduce hay collect.** So sánh `reduce(0,Integer::sum)` với `collect(Collectors.toList())`. Vì sao dùng mutable list làm identity của `reduce` song song là nguy hiểm?

**Bài 13 — Collector có sẵn.** Có `Stream<Person>` với `name` và `city`. Viết phép thu thập `Map<String,Long>` đếm số người theo thành phố bằng collector có sẵn.

**Bài 14 — teeing.** Với `Stream<Integer>`, dùng `Collectors.teeing(counting(), summingLong(...), ...)` để tạo record gồm `count` và `sum`.

**Bài 15 — Kiểm thử.** Viết test tích lũy riêng hai container chứa lần lượt `[2,4]` và `[6,8]`, gọi combiner rồi finisher, so với collect trực tiếp `[2,4,6,8]`.

**Bài 16 — Ranh giới hiệu ứng.** Vì sao accumulator ghi database cho từng phần tử có thể gây khó suy luận khi đổi chế độ parallel? Đề xuất cách tổ chức functional core – imperative shell.

### Gợi ý đáp án

- **Bài 1:** `T=Integer` là phần tử nguồn; `A=MutableStats` là trạng thái tích lũy; `R=Stats` là kết quả cuối; trả record giúp tránh lộ mutable state.
- **Bài 2:** `ArrayList::new` hoặc `() -> new ArrayList<>()`. Singleton mutable làm các phần chia sẻ dữ liệu.
- **Bài 3:** `(list,s) -> list.add(s)` hoặc `List::add`. `BiConsumer` bỏ giá trị trả về của lời gọi thêm.
- **Bài 4:** `(left,right) -> {left.addAll(right); return left;}`; với `left=[1]`, `right=[2]`, nếu chỉ trả left sẽ mất `2`.
- **Bài 5:** `count == 0 ? 0.0 : (double) sum/count`; không dùng `IDENTITY_FINISH` vì đổi `A → R`.
- **Bài 6:** `Collector.of(ArrayList::new, ArrayList::add, (l,r) -> {l.addAll(r);return l;}, List::copyOf)` với type target thích hợp.
- **Bài 7:** Mỗi container mới bắt đầu có một phần tử mặc định, nên kết quả phụ thuộc số container.
- **Bài 8:** `(10-3)-2=5` khác `10-(3-2)=9`, vi phạm associativity.
- **Bài 9:** `[A]++[B]=[A,B]` nhưng `[B]++[A]=[B,A]`; cần bảo toàn encounter order.
- **Bài 10:** Không CONCURRENT, các container có thể được xử lý riêng rồi gộp; gắn CONCURRENT có thể cho nhiều thread cùng `count++` và mất cập nhật.
- **Bài 11:** `CONCURRENT` nói về cập nhật cùng container; `UNORDERED` nói về encounter order; `IDENTITY_FINISH` nói về việc có thể bỏ qua finisher. Với `List.copyOf` không dùng `IDENTITY_FINISH`.
- **Bài 12:** `reduce` thích hợp cho kết hợp giá trị với identity/associative operator; `collect` tích lũy vào container mới. Một mutable identity dùng chung có thể gây race, trùng hoặc mất dữ liệu.
- **Bài 13:** `people.collect(groupingBy(Person::city, counting()))` với các import `Collectors` phù hợp.
- **Bài 14:** `Collectors.teeing(Collectors.counting(), Collectors.summingLong(Integer::longValue), CountAndSum::new)`.
- **Bài 15:** Hai container độc lập, gộp theo thứ tự rồi finish, kết quả `Stats(4,20,5.0)` như collect trực tiếp.
- **Bài 16:** Số lần, thời điểm và thứ tự cập nhật DB có thể phụ thuộc cách chia/xử lý nguồn. Tách phép tính kết quả khỏi thao tác ghi I/O, thực hiện commit ở tầng ngoài với chính sách transaction/retry rõ ràng.

## Kết luận

**`Supplier` tạo vùng chứa trung tính, `accumulator` đưa từng phần tử vào vùng chứa, `combiner` hợp nhất các kết quả từng phần và `finisher` tạo giá trị cuối cùng.** Bốn thành phần ấy tạo nên cơ chế của `Collector<T,A,R>` và giải thích tại sao các collector có sẵn có thể tổng hợp dữ liệu tuần tự lẫn song song theo một hợp đồng chung.

Trong tư duy Functional Programming, điều quan trọng không chỉ là viết `Collector.of` cho ngắn, mà là **thiết kế kiểu trung gian đủ thông tin**, bảo đảm **identity và associativity**, cô lập **mutation trong vùng chứa do collector sở hữu**, khai báo đúng **Characteristics** và xác định khi nào cần một **kết quả bất biến** qua finisher. Khi hiểu những nguyên tắc này, ta có thể chọn collector chuẩn phù hợp hoặc viết collector tùy biến đáng tin cậy, dễ kiểm thử và dễ bảo trì.
