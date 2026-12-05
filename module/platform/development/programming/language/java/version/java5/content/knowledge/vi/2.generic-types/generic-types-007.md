# Tham số kiểu trong trường, hàm tạo và phương thức

Trong Java, **generics** cho phép một lớp hoặc một phương thức biểu diễn quan hệ giữa nhiều vị trí sử dụng kiểu mà không phải cố định sẵn kiểu cụ thể. Tính năng này được giới thiệu từ **Java 5** và vẫn là nền tảng của `List<E>`, `Map<K, V>`, `Optional<T>`, `Future<T>` cùng nhiều API hiện đại.

Trong một lớp generic, tham số kiểu có thể xuất hiện ở ba vị trí đặc biệt quan trọng:

1. **Trường (field):** xác định kiểu của dữ liệu mà đối tượng lưu giữ.
2. **Hàm tạo (constructor):** nhận dữ liệu theo kiểu được khai báo cho đối tượng; ngoài ra, hàm tạo có thể tự khai báo tham số kiểu riêng.
3. **Phương thức (method):** nhận hoặc trả về dữ liệu theo tham số kiểu của lớp, hoặc khai báo tham số kiểu riêng để hoạt động độc lập hay tạo ra kiểu kết quả mới.

Bài học chỉ sử dụng các cơ chế còn hữu ích trong Java hiện đại. Những cú pháp được giới thiệu sau Java 5 sẽ được ghi rõ phiên bản để tránh nhầm lẫn.

## 1. Phạm vi của tham số kiểu

Trước khi xem từng thành phần, cần phân biệt **tham số kiểu** (*type parameter*) và **đối số kiểu** (*type argument*):

```java
class Box<T> {                  // T: tham số kiểu của lớp
    private T value;            // Trường sử dụng T

    Box(T value) {              // Hàm tạo sử dụng T
        this.value = value;
    }

    T getValue() {              // Phương thức trả về T
        return value;
    }
}

Box<String> text = new Box<String>("Java"); // String: đối số kiểu
Box<Integer> number = new Box<Integer>(5);  // Integer: đối số kiểu
```

`T` là một tên đại diện cho kiểu chưa được xác định khi viết lớp. Khi lập trình viên dùng `Box<String>`, trình biên dịch kiểm tra các thao tác trên đối tượng như thể những vị trí sử dụng `T` tương ứng với `String`. Tương tự, `Box<Integer>` dùng `Integer` cho những vị trí đó.

| Vị trí khai báo | Ví dụ | Phạm vi sử dụng |
| --- | --- | --- |
| Lớp hoặc giao diện | `class Box<T>` | Các trường và phương thức thể hiện (*instance*), hàm tạo, kiểu lồng phù hợp và các vị trí hợp lệ khác trong lớp. |
| Phương thức generic | `static <U> U identity(U value)` | Chỉ trong khai báo phương thức đó. |
| Hàm tạo generic | `<U> Box(U source, Mapper<U, T> mapper)` | Chỉ trong khai báo hàm tạo đó. |

Trong một lớp generic, tham số kiểu `T` của lớp **không sử dụng được trong thành phần `static`** trực tiếp. Ngược lại, mỗi phương thức `static` có thể khai báo tham số kiểu riêng như `<U>`.

**Lưu ý:** `String` và `Integer` ở trên là kiểu tham chiếu. Không thể viết `Box<int>` vì đối số kiểu của generics không được là kiểu nguyên thủy; hãy dùng `Box<Integer>`. Khi truyền giá trị `int`, autoboxing có thể chuyển nó thành `Integer`.

## 2. Tham số kiểu trong trường (field)

Một trường có thể dùng trực tiếp tham số kiểu của lớp hoặc sử dụng nó bên trong kiểu phức hợp:

```java
import java.util.ArrayList;
import java.util.List;

final class Shelf<T> {
    private T featuredItem;
    private final List<T> items = new ArrayList<T>();

    Shelf(T featuredItem) {
        this.featuredItem = featuredItem;
    }

    void add(T item) {
        items.add(item);
    }

    T getFeaturedItem() {
        return featuredItem;
    }

    List<T> getItemsCopy() {
        return new ArrayList<T>(items);
    }
}
```

Ở đây, `featuredItem` có kiểu `T`, còn `items` có kiểu `List<T>`. Vì cả hai cùng tham chiếu tới **tham số kiểu của lớp**, một `Shelf<String>` lưu các chuỗi, trong khi `Shelf<Integer>` lưu các đối tượng số nguyên. Việc trả về bản sao của danh sách trong `getItemsCopy()` giúp tránh để mã bên ngoài trực tiếp thay đổi danh sách nội bộ.

Khai báo sử dụng:

```java
Shelf<String> books = new Shelf<String>("Effective Java");
books.add("Java Concurrency in Practice");
String featured = books.getFeaturedItem();
// books.add(123); // Lỗi biên dịch: 123 không phải String
```

Generics cung cấp **kiểm tra kiểu tại thời điểm biên dịch**, chứ không tự làm đối tượng bất biến. Ví dụ, `private final List<T> items` cấm gán lại biến tham chiếu `items`, nhưng vẫn cho phép gọi `items.add(...)`.

### 2.1. Trường có kiểu cụ thể, kiểu tham số hóa và wildcard

Lớp generic vẫn có thể khai báo những trường không phụ thuộc `T`:

```java
class Catalog<T> {
    private String title;            // Kiểu cố định
    private List<T> products;        // Phụ thuộc T của lớp
    private List<String> tags;       // Kiểu phần tử cố định
    private List<? extends Number> ratings; // Một kiểu con nào đó của Number
}
```

Trong trường `ratings`, `? extends Number` mô tả một kiểu phần tử chưa xác định nhưng là `Number` hoặc kiểu con của `Number`. Có thể đọc phần tử dưới dạng `Number`, song không được tự ý thêm `Integer` hay `Double` vào collection đó vì kiểu thực tế của collection chưa chắc phù hợp.

**Java không có cú pháp khai báo tham số kiểu riêng cho một trường** kiểu `<U> U value;`. Nếu một trường cần kiểu `U` có thể thay đổi theo từng đối tượng, hãy đưa `U` vào khai báo lớp, chẳng hạn `class Pair<T, U>`. Nếu chỉ một phương thức cần `U`, khai báo `U` ở phương thức.

### 2.2. Vì sao trường `static` không được dùng `T` của lớp?

```java
class Counter<T> {
    private T current;                 // Hợp lệ: thuộc từng đối tượng
    // private static T shared;         // Không hợp lệ
    private static int createdCount;    // Hợp lệ: không phụ thuộc T

    Counter(T value) {
        current = value;
        createdCount++;
    }
}
```

Trường `static` tồn tại ở **mức lớp**, dùng chung cho mọi đối tượng `Counter<String>`, `Counter<Integer>`, v.v. Trong khi đó, `T` có ý nghĩa ở ngữ cảnh một kiểu tham số hóa cụ thể, nên không thể dùng `T` của lớp để khai báo trường `static`. Nếu cần dữ liệu toàn cục độc lập với `T`, hãy dùng một kiểu cố định và cân nhắc vấn đề đồng bộ khi có nhiều luồng.

## 3. Tham số kiểu của lớp trong hàm tạo

Hàm tạo thông thường của lớp generic **sử dụng** tham số kiểu đã khai báo trên lớp; nó không phải khai báo lại tham số đó:

```java
final class Pair<K, V> {
    private final K key;
    private final V value;

    public Pair(K key, V value) {
        this.key = key;
        this.value = value;
    }

    public K getKey() {
        return key;
    }

    public V getValue() {
        return value;
    }
}

Pair<String, Integer> entry = new Pair<String, Integer>("apples", 12);
String key = entry.getKey();
Integer quantity = entry.getValue();
```

`K` và `V` trong tham số của `Pair(K key, V value)` chính là tham số kiểu của lớp `Pair<K, V>`. Khi tạo `Pair<String, Integer>`, lời gọi hàm tạo phải đưa đối số tương thích với `String` và `Integer` theo thứ tự.

Điểm cần phân biệt:

- `public Pair(K key, V value)` **không khai báo thêm** tham số kiểu mới; nó chỉ dùng `K` và `V` của lớp.
- Tên hàm tạo luôn khớp tên lớp `Pair`, không viết `Pair<K, V>(...)` để khai báo hàm tạo.
- `new Pair<String, Integer>(...)` dùng được trong Java 5. Cú pháp rút gọn `new Pair<>(...)` (*diamond*) xuất hiện từ **Java 7**.
- Trong Java hiện đại, việc suy luận kiểu giúp viết gọn, nhưng hợp đồng kiểu của trường và hàm tạo vẫn giống nhau.

Hàm tạo cũng là vị trí tốt để xác định **bất biến của đối tượng**. Ví dụ, nếu `value` không được phép bằng `null`, có thể kiểm tra trước khi gán:

```java
public Pair(K key, V value) {
    if (key == null || value == null) {
        throw new IllegalArgumentException("key and value must be non-null");
    }
    this.key = key;
    this.value = value;
}
```

Generics **không tự cấm `null`**. Những kiểm tra giá trị hợp lệ vẫn là trách nhiệm của lớp.

## 4. Hàm tạo có tham số kiểu riêng (generic constructor)

Một hàm tạo có thể tự khai báo **tham số kiểu của hàm tạo**, ngay cả khi lớp đã có tham số kiểu của riêng mình. Cú pháp đặt danh sách `<S>` **trước tên hàm tạo**:

```java
interface Mapper<I, O> {
    O map(I input);
}

final class Envelope<T> {
    private final T content;

    // Hàm tạo dùng T của lớp
    Envelope(T content) {
        this.content = content;
    }

    // Hàm tạo generic: S là tham số kiểu riêng
    public <S> Envelope(S input, Mapper<? super S, ? extends T> mapper) {
        this.content = mapper.map(input);
    }

    T getContent() {
        return content;
    }
}
```

Hàm tạo thứ hai nhận dữ liệu đầu vào kiểu `S`, rồi dùng `Mapper` để chuyển thành giá trị tương thích với kiểu `T` của đối tượng. `S` không bắt buộc giống `T`; đây là lý do thực tế để khai báo tham số kiểu ở hàm tạo.

```java
Mapper<String, Integer> parser = new Mapper<String, Integer>() {
    public Integer map(String input) {
        return Integer.valueOf(input);
    }
};

Envelope<Integer> parsed = new Envelope<Integer>("123", parser);
Integer result = parsed.getContent(); // 123
```

Trong lời gọi này, `T` của đối tượng là `Integer`, còn `S` của hàm tạo được suy luận là `String`. Wildcard `? super S` cho phép bộ chuyển đổi chấp nhận `S` hoặc kiểu cha của nó; `? extends T` cho phép bộ chuyển đổi trả về `T` hoặc kiểu con của `T`.

**Không phải hàm tạo nào cũng cần tham số kiểu riêng.** Nếu chỉ đơn giản nhận và lưu `T`, hãy dùng `Envelope(T content)`. Chỉ khai báo `<S>` khi cần biểu diễn một quan hệ kiểu thực sự giữa nguồn dữ liệu, bộ chuyển đổi hoặc các tham số đầu vào.

## 5. Phương thức sử dụng tham số kiểu của lớp

Các phương thức thông thường của lớp generic có thể dùng `T` ở kiểu tham số, kiểu trả về hoặc cả hai:

```java
final class Cell<T> {
    private T value;

    public Cell(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }

    public void set(T value) {
        this.value = value;
    }

    public boolean hasValue() {
        return value != null;
    }
}

Cell<String> cell = new Cell<String>("ready");
cell.set("done");
String text = cell.get();
// cell.set(42); // Lỗi biên dịch
```

`get()` và `set(T value)` **không phải generic method theo nghĩa tự khai báo tham số kiểu của phương thức**; chúng sử dụng tham số kiểu `T` được khai báo trên `Cell<T>`. Đối với `Cell<String>`, bộ kiểm tra kiểu biết `set` nhận `String` và `get` trả về `String`.

Phân biệt phạm vi này là điều quan trọng nhất của chủ đề: **tham số kiểu của lớp liên kết các thành phần của cùng đối tượng**, còn tham số kiểu riêng của phương thức có thể được xác định lại ở mỗi lần gọi.

## 6. Phương thức khai báo tham số kiểu riêng (generic method)

Một phương thức generic giới thiệu tham số kiểu của chính nó bằng cách đặt `<U>` **trước kiểu trả về**:

```java
final class GenericMethods {
    public static <U> U identity(U value) {
        return value;
    }

    public static <E> java.util.List<E> singleton(E item) {
        java.util.List<E> result = new java.util.ArrayList<E>();
        result.add(item);
        return result;
    }
}

String word = GenericMethods.identity("Java");
Integer count = GenericMethods.identity(10);
java.util.List<String> words = GenericMethods.singleton("generics");
```

Trong hai lần gọi `identity`, `U` có thể là `String` hoặc `Integer`. Nó **không phụ thuộc vào tham số kiểu của bất kỳ đối tượng nào**, vì đây là phương thức `static` trong một lớp không generic.

| Khai báo | Có khai báo tham số kiểu của phương thức? | Ý nghĩa |
| --- | --- | --- |
| `class Box<T>` | Không áp dụng | Khai báo `T` cho lớp. |
| `T get()` bên trong `Box<T>` | Không | Dùng `T` có sẵn của lớp. |
| `void set(T value)` bên trong `Box<T>` | Không | Dùng `T` có sẵn của lớp. |
| `<U> U convert(T item, Mapper<T, U> mapper)` | Có, `U` | Dùng `T` của lớp và `U` riêng của phương thức. |
| `static <U> U identity(U value)` | Có, `U` | Phương thức `static` có tham số kiểu độc lập. |

Một phương thức `static` không được dùng trực tiếp `T` của lớp:

```java
class Box<T> {
    // static T broken(T value) { return value; } // Không hợp lệ

    static <U> U valid(U value) {         // Hợp lệ
        return value;
    }
}
```

### 6.1. Một phương thức sử dụng đồng thời `T` của lớp và `R` của chính nó

Điều này đặc biệt có ích khi muốn **chuyển đổi giá trị từ kiểu đầu vào sang kiểu đầu ra khác**:

```java
interface Converter<I, O> {
    O convert(I input);
}

final class Container<T> {
    private final T value;

    Container(T value) {
        this.value = value;
    }

    public <R> Container<R> map(Converter<? super T, ? extends R> converter) {
        R mapped = converter.convert(value);
        return new Container<R>(mapped);
    }

    public T get() {
        return value;
    }
}

Container<String> source = new Container<String>("Java");
Container<Integer> length = source.map(new Converter<String, Integer>() {
    public Integer convert(String input) {
        return input.length(); // int được autobox thành Integer
    }
});

System.out.println(length.get()); // 4
```

Hãy lần theo các kiểu:

1. `source` có kiểu `Container<String>`, nên `T = String`.
2. `Converter<String, Integer>` nhận chuỗi và trả về `Integer`.
3. Trình biên dịch suy luận `R = Integer` ở lời gọi `map(...)`.
4. Kết quả là `Container<Integer>`, **không thay đổi kiểu** của `source`.

Họ phương thức này là một mẫu thiết kế vẫn gặp ở những API hiện đại, chẳng hạn `Optional.map` và `CompletableFuture.thenApply`. Các API đó được bổ sung từ **Java 8**, trong khi nền tảng generic method của ví dụ đã có từ Java 5.

### 6.2. Suy luận kiểu và chỉ định đối số kiểu tường minh

Trình biên dịch thường suy luận tham số kiểu của phương thức từ đối số và ngữ cảnh:

```java
String s = GenericMethods.identity("abc"); // Suy luận U là String
Integer n = GenericMethods.<Integer>identity(42); // Viết U tường minh
```

`GenericMethods.<Integer>identity(42)` sử dụng cú pháp **type witness**, có ích khi việc suy luận không cho ra kiểu mong muốn. Khả năng suy luận kiểu được phát triển qua các phiên bản Java; **Java 8** mở rộng suy luận dựa trên ngữ cảnh đích (*target typing*). Không nên mặc định mọi biểu thức suy luận được trong Java mới cũng biên dịch được với Java 5.

Đối số kiểu của phương thức không làm thay đổi tham số kiểu của lớp. Một `Container<String>` có thể gọi `map(...)` để tạo `Container<Integer>` trong khi đối tượng ban đầu vẫn chứa `String`.

## 7. Giới hạn tham số kiểu bằng `extends`

Nếu một phương thức hoặc lớp cần thao tác được bảo đảm tồn tại trên kiểu `T`, hãy khai báo **cận trên** (*upper bound*):

```java
final class NumericCell<T extends Number> {
    private final T value;

    NumericCell(T value) {
        this.value = value;
    }

    double asDouble() {
        return value.doubleValue();
    }
}

NumericCell<Integer> a = new NumericCell<Integer>(10);
NumericCell<Double> b = new NumericCell<Double>(2.5);
// NumericCell<String> invalid = ...; // Lỗi biên dịch
```

`T extends Number` bảo đảm có thể gọi các phương thức được `Number` công bố, chẳng hạn `doubleValue()`. Trong Java generics, từ khóa `extends` ở cận trên áp dụng cả **lớp** lẫn **giao diện**.

Phương thức generic cũng có thể đặt cận trên:

```java
public static <N extends Number> double sumTwo(N left, N right) {
    return left.doubleValue() + right.doubleValue();
}
```

Nếu chỉ nhận hai số rồi tính, đôi khi khai báo tham số kiểu `Number` là đủ và đơn giản hơn. Cận kiểu `<N extends Number>` hữu ích khi cần **giữ quan hệ giữa các vị trí** cùng mang kiểu `N`. Hãy dùng generics khi có quan hệ kiểu cần biểu đạt, không chỉ để thay tên kiểu cụ thể bằng một chữ cái.

Một tham số kiểu có thể có nhiều cận:

```java
public static <T extends CharSequence & Comparable<T>>
T earlier(T first, T second) {
    return first.compareTo(second) <= 0 ? first : second;
}
```

Nếu có cận là **lớp**, nó phải đứng trước các cận giao diện; các cận còn lại nối bằng `&`. Trong ví dụ trên, cả hai cận đều là giao diện, và kiểu `T` phải đáp ứng đồng thời hai yêu cầu. Với API yêu cầu thứ tự so sánh linh hoạt hơn, dạng `Comparable<? super T>` thường đáng cân nhắc.

## 8. Lưu ý về phạm vi tên và che khuất tham số kiểu

Đặt cùng tên `T` cho tham số kiểu của lớp và phương thức **có thể tạo ra một kiểu `T` hoàn toàn mới ở phương thức**, gây hiểu nhầm:

```java
class Confusing<T> {
    private T stored;

    // <T> dưới đây khai báo một T MỚI của phương thức,
    // không phải T của lớp!
    public <T> void printAny(T input) {
        System.out.println(input);
    }
}
```

Ví dụ, một `Confusing<String>` vẫn có thể gọi `printAny(123)` vì `T` ở phương thức được suy luận độc lập thành `Integer`.

Để tránh nhầm lẫn, hãy dùng tên khác như `<U>`, `<R>` hoặc một tên diễn đạt ý nghĩa kiểu:

```java
class Clear<T> {
    private T stored;

    public void replace(T input) { // Bắt buộc tương thích với T của lớp
        stored = input;
    }

    public <U> void printAny(U input) { // U là kiểu riêng của lời gọi
        System.out.println(input);
    }
}
```

Quy ước tên `T` (Type), `E` (Element), `K` (Key), `V` (Value), `R` (Result) giúp đọc API dễ hơn, nhưng chỉ là **quy ước**, không phải từ khóa đặc biệt của ngôn ngữ.

## 9. Type erasure: ý nghĩa thực tế đối với trường, hàm tạo và phương thức

Java triển khai generics chủ yếu bằng **type erasure**: tham số kiểu được kiểm tra lúc biên dịch và phần lớn thông tin kiểu cụ thể bị xóa khi biểu diễn mã thực thi. Khi không có cận trên, `T` thường bị xóa về `Object`; nếu có cận trên là lớp, nó bị xóa về cận đầu tiên thích hợp.

Ví dụ:

```java
class Holder<T> {
    private T value;
    Holder(T value) { this.value = value; }
    T get() { return value; }
}
```

Về mặt khái niệm, sau erasure, các vị trí `T` không bị ràng buộc của lớp này có biểu diễn gần với `Object`. Trình biên dịch bổ sung kiểm tra/ép kiểu thích hợp tại nơi dùng; đây **không phải** lời khuyên viết thủ công lớp bằng `Object`, vì làm như vậy sẽ đánh mất tính an toàn kiểu ở mã nguồn.

Hệ quả cần nhớ:

- Không thể viết `new T()`, `new T[10]` hoặc `T.class` vì kiểu cụ thể của `T` không được lưu như một kiểu runtime có thể khởi tạo trực tiếp.
- Không thể kiểm tra `value instanceof T` hoặc `value instanceof List<String>`. Có thể kiểm tra `value instanceof List<?>` vì `List<?>` là dạng phù hợp cho phép kiểm tra kiểu tại runtime.
- Không thể nạp chồng hai phương thức chỉ khác đối số kiểu, ví dụ `process(List<String>)` và `process(List<Integer>)`, do chúng có cùng erasure. Hãy dùng tên khác hoặc thiết kế một phương thức generic phù hợp.
- `List<String>` và `List<Integer>` thường là các thể hiện của cùng một lớp runtime; generics không tạo hai lớp `ArrayList` runtime riêng.
- Không nên dùng **raw type** như `List list` trong mã mới: khi trộn raw type với generic type, kiểm tra kiểu có thể bị suy yếu và có thể dẫn tới `ClassCastException` khi đọc dữ liệu.

Nếu một đối tượng **thực sự cần biết kiểu `T` tại runtime**, có thể truyền thông tin kiểu tường minh bằng `Class<T>`:

```java
final class TypedFactory<T> {
    private final Class<T> type;

    TypedFactory(Class<T> type) {
        this.type = type;
    }

    boolean accepts(Object value) {
        return type.isInstance(value);
    }

    T cast(Object value) {
        return type.cast(value);
    }
}

TypedFactory<String> strings = new TypedFactory<String>(String.class);
System.out.println(strings.accepts("Java")); // true
System.out.println(strings.accepts(10));     // false
```

`Class<T>` biểu diễn một lớp runtime cụ thể như `String.class`. Nó **không biểu diễn đầy đủ** các kiểu tham số hóa như `List<String>`; muốn mô hình kiểu lồng phức tạp khi chạy cần những giải pháp bổ sung.

## 10. Ví dụ đầy đủ: trường, hàm tạo và phương thức cùng chia sẻ hợp đồng kiểu

Ví dụ dưới đây dùng cú pháp Java 5 cơ bản, có thể lưu thành tệp `GenericLesson.java` để biên dịch và chạy. Nó có:

- Trường `T current` lưu giá trị theo kiểu của đối tượng.
- Hàm tạo `Snapshot(T initial)` nhận giá trị cùng kiểu `T`.
- Phương thức `get()` trả về `T`.
- Phương thức generic `<R> Snapshot<R> convert(...)` tạo kết quả thuộc kiểu khác.
- Phương thức `static <E> Snapshot<E> of(E value)` giới thiệu tham số kiểu riêng.

```java
public class GenericLesson {
    interface Converter<I, O> {
        O convert(I input);
    }

    static final class Snapshot<T> {
        private final T current;

        Snapshot(T initial) {
            this.current = initial;
        }

        T get() {
            return current;
        }

        <R> Snapshot<R> convert(Converter<? super T, ? extends R> mapper) {
            R converted = mapper.convert(current);
            return new Snapshot<R>(converted);
        }

        static <E> Snapshot<E> of(E value) {
            return new Snapshot<E>(value);
        }
    }

    public static void main(String[] args) {
        Snapshot<String> name = new Snapshot<String>("Java 5");

        Snapshot<Integer> length =
                name.convert(new Converter<String, Integer>() {
                    public Integer convert(String input) {
                        return input.length();
                    }
                });

        Snapshot<Double> price = Snapshot.of(19.5);

        System.out.println(name.get());   // Java 5
        System.out.println(length.get()); // 6
        System.out.println(price.get());  // 19.5
    }
}
```

**Diễn giải:**

1. Khi tạo `Snapshot<String>`, trường `current` và tham số của hàm tạo đều chịu ràng buộc `String`.
2. `convert` dùng `T = String` của đối tượng nguồn nhưng khai báo thêm `R` cho kiểu kết quả. Với `Converter<String, Integer>`, `R` được suy luận là `Integer`.
3. `Snapshot.of(19.5)` là lời gọi **phương thức static generic**. Tham số `E` được suy luận là `Double` do boxing từ hằng `double`, nên `price` có kiểu `Snapshot<Double>`.
4. `Snapshot<String>` ban đầu vẫn giữ chuỗi `"Java 5"`; lời gọi `convert` tạo một đối tượng mới thay vì đổi kiểu của đối tượng cũ.

Trong Java hiện đại có thể thay mã dài bằng cú pháp diamond (Java 7+) và lambda (Java 8+), nhưng các quan hệ kiểu giữa trường, hàm tạo và phương thức **không thay đổi**.

## 11. Những lỗi thường gặp và cách tránh

| Trường hợp | Vấn đề | Cách đúng |
| --- | --- | --- |
| `class Box<T> { static T last; }` | `static` không được dùng tham số kiểu của lớp. | Dùng kiểu cố định hoặc thiết kế thành trường thể hiện; phương thức `static` có thể có `<U>` riêng. |
| `class Box<T> { <T> T echo(T item) { return item; } }` | `<T>` của phương thức che khuất `T` của lớp, làm mất quan hệ kiểu mong muốn. | Viết `T get()` nếu trả giá trị theo kiểu của lớp. |
| `class Box<T> { <U> U value; }` | Java không hỗ trợ tham số kiểu riêng cho field. | Khai báo `U` trên lớp hoặc chuyển quan hệ kiểu sang phương thức. |
| `new Box<int>(5)` | Generics không nhận đối số kiểu nguyên thủy. | `new Box<Integer>(5)`. |
| `static U identity(U x)` mà không có `<U>` | `U` chưa được khai báo trong phạm vi. | `static <U> U identity(U x)`. |
| `<R> Container<R> map(...)` nhưng trả lại chính `this` kiểu `Container<T>` | Kiểu kết quả có thể khác `T`, nên không thể xem `this` như `Container<R>`. | Tạo đối tượng `Container<R>` mới hoặc thiết kế lại API. |
| `new T()` hay `T.class` | Không có đối tượng `Class` tường minh cho tham số kiểu đã bị erasure. | Truyền `Class<T>`, factory, hoặc đối tượng tạo dữ liệu vào constructor. |
| Hai phương thức `accept(List<String>)` và `accept(List<Integer>)` | Chữ ký trùng nhau sau erasure. | Dùng tên phương thức khác hoặc một phương thức generic. |
| `Holder<String>` nhưng truyền dữ liệu qua raw type | Có thể gây cảnh báo unchecked và lỗi kiểu khi runtime đọc lại. | Giữ kiểu tham số hóa đầy đủ qua toàn bộ luồng dữ liệu. |
| Áp dụng generic chỉ để thay `Number` bằng `<N extends Number>` mà không cần quan hệ kiểu | API dài và khó đọc nhưng không thêm bảo đảm hữu ích. | Dùng kiểu cụ thể hoặc kiểu cha phù hợp khi không cần giữ quan hệ kiểu. |

## 12. Tự kiểm tra

**Bài 1 — Xác định phạm vi:** Trong đoạn mã sau, hãy phân biệt `T` và `U`:

```java
class Sample<T> {
    private T value;

    Sample(T value) { this.value = value; }

    T read() { return value; }

    <U> U echo(U other) { return other; }
}
```

**Giải thích:** `T` được khai báo bởi `Sample<T>`; trường, hàm tạo và `read()` sử dụng cùng tham số kiểu đó. `U` được khai báo riêng bởi `echo`, nên mỗi lần gọi `echo` có thể dùng một kiểu khác mà không thay đổi kiểu của `Sample<T>`.

**Bài 2 — Phát hiện lỗi:** Phương thức nào sau đây hợp lệ trong lớp `Storage<T>`?

```java
class Storage<T> {
    // static T first(T value) { return value; }

    static <U> U second(U value) {
        return value;
    }

    T third(T value) {
        return value;
    }
}
```

**Giải thích:** `second` hợp lệ vì tham số kiểu `U` do phương thức `static` tự khai báo. `third` hợp lệ vì là phương thức thể hiện sử dụng `T` của lớp. `first` (đang chú thích) sẽ không biên dịch vì thành phần `static` không có quyền tham chiếu `T` của lớp.

**Bài 3 — Thiết kế API:** Cần viết một hàm nhận `List<String>` hoặc `List<Integer>` rồi trả về phần tử đầu tiên theo đúng kiểu đầu vào. Phương thức nào phù hợp?

```java
public static <E> E first(java.util.List<E> items) {
    if (items.isEmpty()) {
        throw new java.util.NoSuchElementException();
    }
    return items.get(0);
}
```

**Giải thích:** `E` ở tham số `List<E>` và kiểu trả về `E` liên kết trực tiếp với nhau. Hàm nhận `List<String>` thì trả về `String`, nhận `List<Integer>` thì trả về `Integer` mà không cần ép kiểu ở nơi gọi.

## 13. Ghi nhớ để áp dụng

Khi thiết kế một API generic, hãy bắt đầu bằng cách hỏi **kiểu nào phải được giữ nhất quán trong suốt vòng đời đối tượng**. Khai báo kiểu đó trên **lớp** và sử dụng nó ở **trường, hàm tạo, phương thức thể hiện**. Tiếp theo, hỏi **kiểu nào chỉ phát sinh trong một thao tác hoặc có thể khác nhau ở mỗi lần gọi**. Khai báo kiểu đó bằng `<U>` hoặc `<R>` trên **phương thức** hoặc **hàm tạo generic**.

Các nguyên tắc này bắt nguồn từ Java 5 và vẫn đúng trong Java hiện đại, dù cú pháp đã gọn hơn và nhiều API mới đã được bổ sung. Kết hợp với type erasure, wildcard và kiểm tra `null` đúng chỗ, chúng giúp tạo các lớp và phương thức có hợp đồng kiểu rõ ràng, tái sử dụng tốt và an toàn hơn ngay từ thời điểm biên dịch.
