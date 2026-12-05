# Chỉ định đối số kiểu tường minh khi gọi phương thức

Khi gọi một **phương thức generic** trong Java, trình biên dịch thường có thể tự suy luận tham số kiểu từ đối số truyền vào và kiểu mong đợi. Tuy nhiên, lập trình viên cũng có thể **chỉ định đối số kiểu tường minh** (*explicit type arguments*, thường gọi là *type witness*) tại vị trí gọi. Đây là một phần của generics được giới thiệu từ **Java 5** và vẫn có ích trong các thư viện Java hiện đại.

Ví dụ, hai lời gọi sau cùng sử dụng phương thức generic `Collections.emptyList()`:

```java
import java.util.Collections;
import java.util.List;

List<String> a = Collections.emptyList();          // Trình biên dịch suy luận String
List<String> b = Collections.<String>emptyList();  // Chỉ định String tường minh
```

Trong lời gọi thứ hai, `<String>` xuất hiện **sau dấu chấm và trước tên phương thức**. Nó cho trình biên dịch biết rằng đối số kiểu dành cho tham số kiểu `T` của phương thức `emptyList` là `String`. Không có đối tượng hay lớp runtime mới được tạo chỉ vì ta thêm `<String>`.

Bài học tập trung vào cú pháp, cơ chế kiểm tra kiểu, trường hợp nên sử dụng và những giới hạn còn áp dụng trong Java ngày nay. Một số ví dụ dùng API bổ sung ở Java 8 trở lên sẽ được ghi rõ phiên bản.

## 1. Tham số kiểu khi khai báo khác với đối số kiểu khi gọi

Giả sử ta tự định nghĩa một phương thức generic:

```java
public final class GenericTools {
    private GenericTools() {}

    public static <T> T identity(T input) {
        return input;
    }
}
```

Ở dòng khai báo `public static <T> T identity(T input)`:

- `<T>` **khai báo tham số kiểu** của phương thức.
- Kiểu trả về `T` và kiểu tham số `T input` được liên kết bằng cùng một tham số kiểu.
- Mỗi lời gọi có thể xác định `T` khác nhau.

Ở nơi gọi:

```java
String text = GenericTools.identity("Java");             // Suy luận T = String
String explicit = GenericTools.<String>identity("Java"); // Chỉ định T = String
Integer amount = GenericTools.<Integer>identity(42);    // T = Integer
```

Trong ba dòng trên, `String` và `Integer` là **đối số kiểu** (*type arguments*), còn `T` là tên **tham số kiểu** (*type parameter*) trong khai báo. `42` có kiểu nguyên thủy `int` và có thể được autobox thành `Integer` để phù hợp với lời gọi.

Sơ đồ luồng kiểu:

```text
Khai báo:       static <T> T identity(T input)
                        │         │
                        └────┬────┘
                             │ cùng một T
Lời gọi:  GenericTools.<String>identity("Java")
                             │
                             ▼
Kiểm tra:      String identity(String input)
               (cách nhìn khái niệm tại biên dịch)
```

Đây là **mô hình kiểm tra kiểu ở mức mã nguồn**, không có nghĩa Java sinh ra một phiên bản phương thức runtime riêng `identity(String)`.

## 2. Cú pháp chỉ định đối số kiểu tường minh

Với phương thức có `n` tham số kiểu, cú pháp lời gọi thông dụng là:

```java
ClassName.<ActualType>staticGenericMethod(arguments);
objectReference.<ActualType>instanceGenericMethod(arguments);
```

Đối số kiểu nằm **ngay trước tên phương thức, sau dấu chấm**. Tên lớp hoặc biểu thức đối tượng đóng vai trò xác định nơi gọi.

### 2.1. Phương thức `static`

```java
import java.util.Collections;
import java.util.List;

List<String> names = Collections.<String>emptyList();
List<Integer> one = Collections.<Integer>singletonList(10);
```

Trong thư viện Java, `Collections.emptyList()` có dạng khai báo gần với:

```java
public static <T> List<T> emptyList()
```

Lời gọi `Collections.<String>emptyList()` chọn `T = String`, nên kiểu biểu thức là `List<String>`. Danh sách rỗng do `Collections.emptyList()` trả về không hỗ trợ thao tác thêm phần tử; việc chỉ định `<String>` không thay đổi đặc tính đó.

### 2.2. Phương thức của đối tượng

```java
final class Picker {
    public <T> T choose(T first, T second) {
        return first;
    }
}

Picker picker = new Picker();
String selected = picker.<String>choose("đỏ", "xanh");
Integer count = picker.<Integer>choose(3, 5);
```

Ở đây `Picker` không cần là lớp generic: chính phương thức `choose` đã khai báo `<T>`. Lời gọi dùng `picker.<String>choose(...)` là cú pháp hợp lệ cho phương thức thể hiện (*instance method*).

Trong nội bộ lớp, có thể sử dụng cách gọi qua `this` cho phương thức thể hiện:

```java
class Caller {
    <T> T echo(T value) {
        return value;
    }

    String example() {
        return this.<String>echo("xin chào");
    }
}
```

### 2.3. Phương thức có nhiều tham số kiểu

Khi phương thức khai báo `<K, V>`, nếu chỉ định tường minh, cần cung cấp **đúng số lượng và đúng thứ tự** đối số kiểu:

```java
import java.util.LinkedHashMap;
import java.util.Map;

final class Maps {
    static <K, V> Map<K, V> oneEntry(K key, V value) {
        Map<K, V> result = new LinkedHashMap<K, V>();
        result.put(key, value);
        return result;
    }
}

Map<String, Integer> stock =
        Maps.<String, Integer>oneEntry("notebook", 12);
```

`K = String` và `V = Integer`. Nếu viết `Maps.<Integer, String>oneEntry("notebook", 12)` thì lỗi biên dịch vì các giá trị truyền vào không tương thích với hai kiểu đã chọn.

| Cách viết | Ý nghĩa | Hợp lệ? |
| --- | --- | --- |
| `GenericTools.identity("A")` | Để trình biên dịch suy luận `T`. | Có |
| `GenericTools.<String>identity("A")` | Chọn tường minh `T = String`. | Có |
| `picker.<Integer>choose(1, 2)` | Chọn `T = Integer` cho phương thức thể hiện. | Có |
| `Maps.<String, Integer>oneEntry("A", 1)` | Chọn `K = String`, `V = Integer`. | Có |
| `Maps.<String>oneEntry("A", 1)` | Thiếu đối số kiểu `V` khi đã chọn cách ghi tường minh. | Không |
| `GenericTools.<int>identity(1)` | `int` là kiểu nguyên thủy, không làm đối số kiểu generic. | Không |
| `GenericTools.<?>identity("A")` | Wildcard không hợp lệ làm đối số kiểu tường minh cho lời gọi phương thức. | Không |

**Phân biệt ba vị trí dấu ngoặc nhọn:** `<T>` trong **khai báo phương thức** tạo tham số kiểu; `.<String>method(...)` trong **lời gọi phương thức** chọn đối số kiểu; `new ArrayList<String>()` trong **biểu thức tạo đối tượng** xác định đối số kiểu của lớp. Ba thao tác có liên hệ nhưng không cùng cú pháp hay cùng mục đích.

## 3. Khi nào trình biên dịch tự suy luận được?

Trong phần lớn mã Java hiện đại, có thể bỏ đối số kiểu tường minh vì **type inference** đủ thông tin từ:

1. **Đối số thực tế** truyền cho phương thức generic.
2. **Kiểu đích** của biểu thức trong những ngữ cảnh mà Java hỗ trợ suy luận từ kết quả, chẳng hạn phép gán.
3. **Các ràng buộc kiểu** từ tham số, kiểu trả về, cận trên của tham số kiểu và ngữ cảnh gọi.

Ví dụ:

```java
String name = GenericTools.identity("Linh");
Integer count = GenericTools.identity(100);

List<String> emptyNames = Collections.emptyList();
List<Integer> emptyCounts = Collections.emptyList();
```

Lời gọi `identity("Linh")` có đối số kiểu `String` nên thông thường `T` được suy luận trực tiếp. Với `Collections.emptyList()` không có tham số đầu vào, trình biên dịch có thể dùng kiểu đích `List<String>` của phép gán để xác định `T`.

Những khả năng suy luận này đã có từ Java 5 nhưng được hoàn thiện qua các phiên bản, đặc biệt là thay đổi **target typing** trong **Java 8**. Cùng một biểu thức phức tạp có thể cần viết tường minh ở phiên bản cũ, trong khi biên dịch được với cú pháp ngắn gọn ở phiên bản mới.

**Không nên viết `<T>` ở mọi lời gọi.** Với `String name = GenericTools.identity("Linh")`, thêm `<String>` thường chỉ làm mã dài hơn. Sử dụng tường minh khi cần giúp trình biên dịch có kiểu chính xác hoặc giúp người đọc hiểu rõ hợp đồng kiểu.

## 4. Khi lời gọi lồng nhau thiếu ngữ cảnh kiểu

Một tình huống thực tế là **kết quả của phương thức generic được dùng ngay để gọi phương thức khác**. Kiểu của biểu thức nhận (*receiver*) thường phải được xác định trước khi kiểm tra phương thức tiếp theo.

Ví dụ sau dùng một lớp generic tùy biến chỉ với cú pháp có từ Java 5:

```java
final class Slot<T> {
    private final T value;

    private Slot(T value) {
        this.value = value;
    }

    static <T> Slot<T> empty() {
        return new Slot<T>(null);
    }

    T orElse(T fallback) {
        return value != null ? value : fallback;
    }
}

String guest = Slot.<String>empty().orElse("Khách");
System.out.println(guest); // Khách
```

Lời gọi `Slot.<String>empty()` tạo ra kiểu biểu thức `Slot<String>`. Vì vậy `orElse(...)` trả về `String`, và kết quả gán được trực tiếp vào biến `guest`.

Ngược lại, nếu viết:

```java
// String guest = Slot.empty().orElse("Khách"); // Lỗi kiểu: Object không thành String
Object guestObject = Slot.empty().orElse("Khách"); // Hợp lệ
```

Trong chuỗi lời gọi này, `Slot.empty()` là biểu thức nhận của `orElse` nên không được xác định là `Slot<String>` chỉ nhờ phép gán ngoài cùng; khi không có đủ ràng buộc, `T` được suy luận là `Object`. Vì thế `orElse(...)` trả về `Object`. Cách khắc phục là ghi rõ `Slot.<String>empty()` hoặc đưa kết quả vào biến có kiểu:

```java
Slot<String> slot = Slot.empty();
String guest2 = slot.orElse("Khách");
```

Đây là trường hợp **type witness giúp giải quyết một vấn đề kiểu thực sự**, đặc biệt hữu ích khi làm việc với API factory và các chuỗi lời gọi.

### Ví dụ trong Java 8+: `Optional.empty()`

`Optional<T>` xuất hiện từ **Java 8**. Một cách sử dụng type witness tương tự là:

```java
import java.util.Optional;

String displayName = Optional.<String>empty().orElse("Chưa có tên");
```

`Optional.<String>empty()` trả về `Optional<String>` để `orElse(...)` có kiểu `String`. Chỉ định kiểu tại lời gọi factory có thể làm ý định rõ hơn khi gọi liên tiếp nhiều phương thức.

Khi đã có biến đích cho lời gọi factory, có thể để Java suy luận:

```java
Optional<String> optionalName = Optional.empty();
String displayName2 = optionalName.orElse("Chưa có tên");
```

**Mốc phiên bản:** type witness là tính năng của Java 5; `Optional` là API Java 8. Đừng nhầm một cú pháp tồn tại từ lâu với thời điểm xuất hiện của lớp thư viện đang sử dụng cú pháp đó.

## 5. Chỉ định kiểu để giữ quan hệ kiểu mong muốn

Type witness có thể hữu ích khi một lời gọi kết hợp **nhiều kiểu đối số có quan hệ kế thừa**. Ta có thể chọn kiểu cha phù hợp để phương thức nhìn nhận các giá trị theo cùng một hợp đồng kiểu:

```java
final class Choices {
    static <T> T first(T left, T right) {
        return left;
    }
}

Number selected = Choices.<Number>first(10, 2.5);
System.out.println(selected); // 10
```

Ở đây `T` được chỉ định là `Number`. `10` được boxing thành `Integer` và `2.5` được boxing thành `Double`; cả hai đều là đối tượng thuộc các kiểu con của `Number`, do đó có thể truyền cho tham số `T` đã chọn.

Nếu cố định `T = Integer` thì đối số `Double` không còn phù hợp:

```java
// Integer invalid = Choices.<Integer>first(10, 2.5);
// Lỗi biên dịch: không thể dùng đối số double/Double làm Integer.
```

Một ví dụ tương tự với phương thức generic của Java Collections:

```java
import java.util.Arrays;
import java.util.List;

List<Number> numericValues = Arrays.<Number>asList(1, 2.5, 3L);
```

Ở đây `asList` có tham số kiểu `<T>` và tham số mảng biến độ dài `T...`. Việc chỉ định `<Number>` giúp biểu diễn rõ ràng rằng danh sách sẽ được xem là `List<Number>`; các giá trị lần lượt được boxing thành `Integer`, `Double` và `Long`. `Arrays.asList` tạo danh sách có kích thước cố định gắn với mảng nội bộ; không thể gọi `add` hay `remove` để đổi số phần tử.

**Lưu ý:** Trong các trường hợp đơn giản, trình biên dịch hiện đại thường cũng suy luận được kiểu phù hợp mà không cần `<Number>`. Chỉ định tường minh là công cụ để thể hiện và kiểm soát ràng buộc, không phải bắt buộc mỗi khi các đối số có kiểu khác nhau.

## 6. Ràng buộc kiểu vẫn được kiểm tra đầy đủ

Chỉ định tường minh **không vô hiệu hóa** các ràng buộc ở khai báo generic. Hãy xem phương thức có cận trên:

```java
final class NumberTools {
    static <N extends Number> double twice(N value) {
        return value.doubleValue() * 2;
    }
}

double a = NumberTools.<Integer>twice(7); // 14.0
double b = NumberTools.<Double>twice(1.5); // 3.0
```

`N extends Number` bảo đảm rằng `N` là `Number` hoặc kiểu con của `Number`; nhờ đó phương thức có thể gọi `doubleValue()`. Lời gọi sau vẫn bị từ chối:

```java
// NumberTools.<String>twice("7"); // Lỗi biên dịch: String không extends Number
```

Ngay cả khi dùng type witness `<Integer>`, trình biên dịch vẫn kiểm tra **toàn bộ đối số truyền vào** có tương thích với `Integer`:

```java
// NumberTools.<Integer>twice("7"); // Lỗi biên dịch: String không tương thích Integer
```

Với nhiều cận, kiểu được chọn phải thỏa tất cả:

```java
final class Ordered {
    static <T extends Number & Comparable<T>> T smaller(T a, T b) {
        return a.compareTo(b) <= 0 ? a : b;
    }
}

Integer smallest = Ordered.<Integer>smaller(7, 3);
// Ordered.<String>smaller("a", "b"); // Lỗi: String không extends Number
```

Nếu một phương thức yêu cầu nhiều tham số kiểu, số lượng và thứ tự cũng phải đúng. Trình biên dịch sẽ không chấp nhận một danh sách type witness chỉ mới đáp ứng một phần khai báo.

## 7. Những điều type witness không làm được

### 7.1. Không thay thế phép chuyển đổi kiểu tùy ý

```java
String text = GenericTools.<String>identity("hello");

// String bad = GenericTools.<String>identity(42); // Không biên dịch
```

Viết `<String>` không biến `Integer` thành `String`. Nó chỉ yêu cầu trình biên dịch áp dụng hợp đồng `T = String`, từ đó phát hiện đối số không phù hợp.

### 7.2. Không cho phép kiểu nguyên thủy hoặc wildcard

```java
// GenericTools.<int>identity(1);       // Sai: int là primitive
Integer x = GenericTools.<Integer>identity(1);

// GenericTools.<?>identity("hello");   // Sai: không dùng ? làm type witness
```

Generics yêu cầu đối số kiểu là một **kiểu tham chiếu cụ thể** (có thể là kiểu tham số hóa như `List<String>`), không phải `int`, `double` hay `? extends Number`.

Khi cần chấp nhận một tập hợp kiểu thông qua wildcard, hãy khai báo wildcard tại vị trí tham số của **API**, ví dụ `List<? extends Number>`, thay vì cố viết wildcard vào danh sách đối số kiểu tường minh lúc gọi.

### 7.3. Không giữ lại đối số kiểu cụ thể tại runtime

Java generics hoạt động chủ yếu thông qua **type erasure**. Hai lời gọi:

```java
String s = GenericTools.<String>identity("text");
Integer n = GenericTools.<Integer>identity(5);
```

không dẫn đến hai bản sao phương thức `identity` ở runtime. Type witness là thông tin để **trình biên dịch kiểm tra kiểu và chọn chữ ký hợp lệ**, không phải cơ chế lưu lại kiểu `T` cho `instanceof T` hay `new T()`.

Nếu cần biết kiểu runtime thật, API có thể nhận thêm đối tượng `Class<T>`:

```java
final class Casting {
    static <T> T checkedCast(Class<T> type, Object value) {
        return type.cast(value);
    }
}

String name = Casting.<String>checkedCast(String.class, "Java");
// Casting.<String>checkedCast(String.class, 42) sẽ ném ClassCastException khi chạy.
```

`Class.cast` thực hiện kiểm tra runtime. Nó không biến đối tượng số nguyên thành chuỗi chỉ vì `T` được đặt bằng `String`.

### 7.4. Không chữa được lỗi overload hoặc suy luận do API thiết kế kém

Việc chọn phương thức trong một tập hợp **overload** vẫn phải tuân theo các quy tắc kiểm tra tính áp dụng và phân giải overload của Java. Type witness có thể ảnh hưởng ràng buộc kiểu của các phương thức generic, nhưng **không bảo đảm chọn đúng overload theo ý muốn** và không thể vượt qua xung đột chữ ký sau erasure. Nếu API có overload khó phân biệt, nên dùng kiểu đối số rõ ràng, tên phương thức khác hoặc điều chỉnh thiết kế API.

Đặc biệt, không thể khai báo đồng thời:

```java
// void process(List<String> values) { }
// void process(List<Integer> values) { }
```

trong cùng một lớp chỉ để phân biệt theo tham số kiểu: hai chữ ký bị trùng nhau sau type erasure. Không có cách dùng type witness nào làm hai khai báo đó trở nên hợp lệ.

## 8. Type witness trong API Java hiện đại

Một số factory method thông dụng vẫn hỗ trợ cú pháp này:

| API và thời điểm xuất hiện | Ví dụ | Công dụng |
| --- | --- | --- |
| `Collections.emptyList()` — từ Java 5 | `Collections.<String>emptyList()` | Chọn kiểu phần tử của danh sách rỗng. |
| `Collections.singletonList(...)` — từ trước Java 5, hỗ trợ generics từ Java 5 | `Collections.<Integer>singletonList(3)` | Danh sách một phần tử với kiểu rõ ràng. |
| `Arrays.asList(...)` — phương thức có từ trước Java 5, dùng generics từ Java 5 | `Arrays.<Number>asList(1, 2.0)` | Chọn kiểu chung của các phần tử. |
| `Optional.empty()` — Java 8 | `Optional.<String>empty()` | Tạo `Optional<String>` rỗng. |
| `Stream.empty()` — Java 8 | `Stream.<String>empty()` | Tạo stream rỗng có kiểu phần tử `String`. |
| `CompletableFuture.completedFuture(...)` — Java 8 | `CompletableFuture.<String>completedFuture("ok")` | Tạo future đã hoàn thành với kiểu kết quả được chỉ định. |

Các dạng factory trong Java 9 trở lên như `List.of(...)` cũng sử dụng suy luận kiểu; chỉ định kiểu tường minh khi cần vẫn là kỹ thuật chung của generic method. Khi làm việc trên một dự án, hãy ưu tiên cú pháp và API phù hợp với **phiên bản Java được dự án hỗ trợ**.

### Khi nào nên để suy luận tự động, khi nào ghi tường minh?

| Tình huống | Cách thường nên chọn | Lý do |
| --- | --- | --- |
| Đối số rõ kiểu, kết quả khớp ngữ cảnh | `GenericTools.identity("A")` | Suy luận đủ, mã ngắn gọn. |
| Factory rỗng ở phép gán có kiểu đích | `List<String> xs = Collections.emptyList()` | Kiểu đích thể hiện đầy đủ ý định. |
| Factory được gọi nối chuỗi và kiểu suy luận trở thành `Object` | `Slot.<String>empty().orElse("A")` | Cung cấp kiểu cho bước tiếp theo. |
| Muốn buộc một kiểu cha trong lời gọi trộn kiểu số | `Choices.<Number>first(1, 2.5)` | Thể hiện hợp đồng kiểu chung. |
| Cần chọn cả khóa và giá trị trong phương thức hai tham số kiểu | `Maps.<String, Integer>oneEntry("A", 1)` | Rõ thứ tự hai tham số kiểu. |
| Kiểu tường minh làm lời gọi dài nhưng không thay đổi kết quả kiểm tra kiểu | Bỏ type witness | Dễ đọc và dễ bảo trì hơn. |

## 9. Ví dụ hoàn chỉnh chạy được với cú pháp Java 5

Đoạn mã sau gói ba cách sử dụng quan trọng vào một tệp `ExplicitTypeArgumentsDemo.java`. Ví dụ chỉ dùng các cú pháp và lớp tương thích với Java 5.

```java
import java.util.LinkedHashMap;
import java.util.Map;

public class ExplicitTypeArgumentsDemo {
    private ExplicitTypeArgumentsDemo() {
    }

    static <T> T first(T left, T right) {
        return left;
    }

    static <K, V> Map<K, V> oneEntry(K key, V value) {
        Map<K, V> result = new LinkedHashMap<K, V>();
        result.put(key, value);
        return result;
    }

    static final class Slot<T> {
        private final T value;

        private Slot(T value) {
            this.value = value;
        }

        static <T> Slot<T> empty() {
            return new Slot<T>(null);
        }

        T orElse(T fallback) {
            return value == null ? fallback : value;
        }
    }

    public static void main(String[] args) {
        // 1. Chỉ định một đối số kiểu.
        String chosen = ExplicitTypeArgumentsDemo.<String>first("An", "Bình");

        // 2. Chỉ định kiểu chung cho các đối số số học khác kiểu.
        Number mixed = ExplicitTypeArgumentsDemo.<Number>first(10, 2.5);

        // 3. Chỉ định hai đối số kiểu theo thứ tự K, V.
        Map<String, Integer> quantities =
                ExplicitTypeArgumentsDemo.<String, Integer>oneEntry("bút", 4);

        // 4. Chọn kiểu trước khi gọi tiếp phương thức thể hiện.
        String fallback = Slot.<String>empty().orElse("Không có dữ liệu");

        System.out.println(chosen);                    // An
        System.out.println(mixed);                     // 10
        System.out.println(quantities.get("bút"));      // 4
        System.out.println(fallback);                  // Không có dữ liệu
    }
}
```

Hãy phân tích luồng kiểu:

1. `<String>first(...)` cố định `T = String`, nên giá trị trả về có kiểu `String`.
2. `<Number>first(10, 2.5)` yêu cầu cả hai số sau boxing đều tương thích với `Number`; kết quả có kiểu tĩnh `Number`, dù giá trị cụ thể được trả về là một `Integer`.
3. `<String, Integer>oneEntry(...)` liên kết lần lượt khóa `K` với `String` và giá trị `V` với `Integer`.
4. `Slot.<String>empty()` đặt kiểu phần tử của `Slot` là `String` **trước** khi gọi `orElse`, nên giá trị nhận được từ chuỗi lời gọi có kiểu `String`.

Không có thao tác ép kiểu thô (*unchecked cast*) nào trong mã của ứng dụng. Điều này là lợi ích quan trọng khi thiết kế API generic rõ ràng.

## 10. Các lỗi thường gặp

| Mã hoặc tình huống | Vấn đề | Cách sửa |
| --- | --- | --- |
| `GenericTools.<String>identity(12)` | Giá trị `int`/`Integer` không tương thích với `T = String`. | Truyền chuỗi hoặc chọn tham số kiểu phù hợp. |
| `GenericTools.<int>identity(1)` | Không dùng kiểu nguyên thủy làm đối số kiểu generics. | Dùng `<Integer>`. |
| `Maps.<String>oneEntry("a", 1)` | Phương thức có hai tham số kiểu nhưng chỉ truyền một. | Dùng `<String, Integer>` hoặc để suy luận cả hai. |
| `Collections.<String, Integer>emptyList()` | Phương thức chỉ khai báo một tham số kiểu. | Dùng `<String>`. |
| `GenericTools.<?>identity("a")` | Wildcard không hợp lệ trong type witness của lời gọi phương thức. | Dùng kiểu cụ thể hoặc để trình biên dịch suy luận. |
| `NumberTools.<String>twice("1")` | `String` không thỏa `<N extends Number>`. | Dùng một kiểu số phù hợp và kiểm tra dữ liệu đầu vào riêng. |
| `String x = Slot.empty().orElse("a")` | Lời gọi factory trong vị trí receiver bị suy luận thành `Slot<Object>`. | Viết `Slot.<String>empty().orElse("a")` hoặc gán factory vào `Slot<String>` trước. |
| Dùng `<String>` để kỳ vọng phương thức tự chuyển số thành chuỗi | Type witness chỉ kiểm tra ràng buộc kiểu, không tự chuyển đổi dữ liệu tùy ý. | Sử dụng phép chuyển đổi cụ thể như `String.valueOf(...)`. |
| Viết type witness quá nhiều nơi có thể suy luận rõ | Mã dài, không tăng tính an toàn kiểu thực tế. | Ưu tiên suy luận tự động, chỉ viết tường minh khi cần. |
| Nhầm `new ArrayList<String>()` với lời gọi generic method | Đây là đối số kiểu của lớp trong biểu thức tạo đối tượng. | Phân biệt `ClassName.<T>method(...)` với `new ClassName<T>(...)`. |

## 11. Tự kiểm tra

### Bài 1: Xác định kiểu

Cho phương thức:

```java
static <T> T second(T a, T b) {
    return b;
}
```

Lời gọi nào hợp lệ và kiểu tĩnh của kết quả là gì?

```java
String a = Demo.<String>second("x", "y");
Number b = Demo.<Number>second(3, 4.5);
// Integer c = Demo.<Integer>second(3, 4.5);
```

**Đáp án:** Hai dòng đầu hợp lệ, với kiểu trả về lần lượt là `String` và `Number`. Dòng cuối không hợp lệ vì `4.5` không thể làm đối số kiểu `Integer` cho tham số `T` đã cố định. Giả sử `Demo` là lớp chứa phương thức `static second`.

### Bài 2: Giải thích lời gọi nối chuỗi

Vì sao đoạn mã này phù hợp?

```java
String result = Slot.<String>empty().orElse("mặc định");
```

**Đáp án:** `<String>` quy định `Slot.empty()` trả về `Slot<String>`, làm cho `orElse` nhận và trả về `String`. Đây là trường hợp ngữ cảnh ngoài cùng không nhất thiết truyền ngược kiểu đích vào lời gọi factory ở vị trí receiver.

### Bài 3: Chỉ ra lỗi cú pháp

```java
// GenericTools<String>.identity("A");
// GenericTools.<String>identity("A");
```

**Đáp án:** Dòng thứ hai có cú pháp đúng. Cú pháp chọn đối số kiểu của phương thức là `TênLớp.<Kiểu>tênPhươngThức(...)`. Viết `GenericTools<String>` trong ví dụ là đặt kiểu lên tên lớp không generic, vừa sai ý nghĩa vừa không hợp lệ.

### Bài 4: Khi nào bỏ type witness?

```java
List<String> titles = Collections.<String>emptyList();
```

**Đáp án:** Có thể viết gọn thành `List<String> titles = Collections.emptyList();` vì phép gán đã cung cấp kiểu đích rõ ràng. Hai cách đều tạo danh sách rỗng không hỗ trợ thêm phần tử; `<String>` ở đây không làm thay đổi hành vi runtime.

## 12. Ghi nhớ để áp dụng

Khi gặp `TypeName.<ActualType>method(...)`, hãy đọc theo trình tự: **phương thức khai báo tham số kiểu nào**, **đối số kiểu được chỉ định là gì**, **những tham số/kiểu trả về nào phụ thuộc vào tham số đó**, và **kiểu có thỏa cận trên cũng như kiểu đối số thực tế hay không**. Cách đọc này giúp phân biệt đúng việc chọn type witness với ép kiểu hay chuyển đổi dữ liệu.

Trong Java hiện đại, phần lớn lời gọi generic method nên để trình biên dịch tự suy luận. Viết đối số kiểu tường minh đặc biệt hữu ích với factory method không nhận đối số, chuỗi lời gọi làm mất ngữ cảnh kiểu, hoặc trường hợp muốn nêu rõ kiểu chung của các đối số. Kỹ thuật này đã có từ Java 5 và tiếp tục hoạt động cùng các API bổ sung sau đó, như `Optional`, `Stream` và `CompletableFuture`.
