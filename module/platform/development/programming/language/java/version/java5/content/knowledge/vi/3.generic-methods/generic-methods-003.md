# Hàm tạo generic và phạm vi tham số kiểu riêng

## 1. Mục tiêu bài học

**Generic constructor (hàm tạo generic)** là hàm tạo tự khai báo một hoặc nhiều **tham số kiểu riêng**, được trình biên dịch suy luận hoặc kiểm tra mỗi khi tạo đối tượng. Cơ chế này có từ Java 5 và vẫn hữu ích trong Java hiện đại, đặc biệt khi dữ liệu đầu vào có kiểu khác kiểu mà đối tượng cần lưu.

Bài học thuộc chương **Phương thức generic** của module `JAVA_VERSION_JAVA5`. Khác với phương thức thông thường, hàm tạo không có kiểu trả về và có tên trùng với tên lớp; tuy vậy, nó vẫn có thể khai báo tham số kiểu độc lập theo cùng nguyên tắc của phương thức generic.

Sau bài học, bạn sẽ biết:

- Viết đúng cú pháp `<S> TenLop(S input)` và sử dụng ràng buộc kiểu cho hàm tạo.
- Phân biệt tham số kiểu **của lớp** với tham số kiểu **của riêng hàm tạo**, kể cả khi lớp không generic.
- Hiểu phạm vi nhìn thấy, cách suy luận kiểu khi gọi `new` và vấn đề che khuất tên tham số kiểu (*shadowing*).
- Biết khi nào nên chọn hàm tạo generic, khi nào nên dùng lớp generic hoặc phương thức factory generic.
- Nhận diện các giới hạn thực tế của generic do *type erasure* và cách tránh raw type.

## 2. Cú pháp và ý nghĩa

Một hàm tạo thông thường:

~~~java
final class TextValue {
    private final String text;

    TextValue(String text) {
        this.text = text;
    }
}
~~~

Một **hàm tạo generic** đặt danh sách tham số kiểu **trước tên hàm tạo**:

~~~java
final class DisplayText {
    private final String text;

    public <S> DisplayText(S source) {
        this.text = String.valueOf(source);
    }

    public String text() {
        return text;
    }
}

DisplayText a = new DisplayText(123);
DisplayText b = new DisplayText("Java");
System.out.println(a.text()); // 123
System.out.println(b.text()); // Java
~~~

Ở đây:

- `DisplayText` là lớp **không generic**: không khai báo `<T>` sau tên lớp.
- `<S>` sau từ khóa `public` là **khai báo tham số kiểu của hàm tạo**. Nó tồn tại để mô tả kiểu của `source` trong lần gọi đó.
- `new DisplayText(123)` khiến trình biên dịch suy luận `S` từ đối số (trong trường hợp này là `Integer` do boxing); `new DisplayText("Java")` suy luận `S` là `String`.
- Đối tượng tạo ra luôn mang kiểu `DisplayText`. Việc hàm tạo có tham số kiểu không biến lớp thành `DisplayText<Integer>` hay `DisplayText<String>`.

**Đúng cú pháp:**

~~~java
// <S> đứng trước tên hàm tạo, không có kiểu trả về.
public <S> DisplayText(S source) { /* ... */ }
~~~

**Sai cú pháp nếu muốn khai báo hàm tạo:**

~~~java
// public DisplayText<S>(S source) { } // Vị trí <S> sai.
// public <S> void DisplayText(S source) { } // Đây là phương thức, không phải constructor.
~~~

Hàm tạo generic cũng có thể khai báo nhiều tham số kiểu:

~~~java
final class PairDescription {
    private final String description;

    public <A, B> PairDescription(A first, B second) {
        this.description = first + " | " + second;
    }

    public String description() {
        return description;
    }
}

PairDescription pair = new PairDescription(100, "đơn hàng");
~~~

Khi cần lưu cả hai giá trị và trả lại với **kiểu chính xác**, nên khai báo chính lớp là `Pair<A, B>`. Ví dụ `PairDescription` chỉ cần dùng kiểu tổng quát để tạo ra chuỗi.

## 3. Hàm tạo generic trong lớp generic: hai phạm vi kiểu độc lập

Lớp generic khai báo tham số kiểu sau tên lớp; hàm tạo generic khai báo tham số kiểu trước tên hàm tạo. Hai danh sách này **không đồng nhất**.

Ví dụ sau lưu một giá trị kiểu `T`, nhưng cho phép dựng giá trị đó từ nguồn đầu vào kiểu `S`:

~~~java
import java.util.Objects;
import java.util.function.Function;

final class Box<T> {
    private final T value;

    // Constructor thông thường: sử dụng T của lớp, không khai báo T mới.
    public Box(T value) {
        this.value = Objects.requireNonNull(value, "value");
    }

    // Constructor generic: khai báo S độc lập với T của lớp.
    public <S> Box(S source, Function<? super S, ? extends T> converter) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(converter, "converter");
        this.value = Objects.requireNonNull(
                converter.apply(source), "converted value");
    }

    public T get() {
        return value;
    }
}

public class GenericConstructorDemo {
    public static void main(String[] args) {
        Box<String> direct = new Box<>("nội dung");

        // S = String; T = Long.
        Box<Long> parsed = new Box<>("42", Long::valueOf);

        // S = Integer; T = String.
        Box<String> formatted = new Box<>(2026, Object::toString);

        String text = direct.get();
        Long number = parsed.get();
        String output = formatted.get();

        System.out.println(text);   // nội dung
        System.out.println(number); // 42
        System.out.println(output); // 2026
    }
}
~~~

Bạn có thể lưu toàn bộ đoạn trên vào `GenericConstructorDemo.java` rồi chạy:

~~~bash
javac GenericConstructorDemo.java
java GenericConstructorDemo
~~~

**Phân tích kiểu:**

1. Trong `class Box<T>`, `T` thuộc về **kiểu đối tượng**: `Box<Long>` lưu và trả về `Long`, `Box<String>` lưu và trả về `String`.
2. `public Box(T value)` **không phải hàm tạo generic**. Nó chỉ dùng tham số kiểu `T` đã khai báo ở lớp.
3. `public <S> Box(S source, Function<? super S, ? extends T> converter)` **là hàm tạo generic**. `S` chỉ mô tả dữ liệu nhập vào của lần gọi `new`.
4. `Function<? super S, ? extends T>` có thể nhận `S` và cung cấp kết quả phù hợp với `T`. Hai wildcard giúp chấp nhận hàm chuyển đổi có kiểu tham số tổng quát hơn hoặc kiểu trả về chuyên biệt hơn.
5. Hàm `get()` trả về `T` vì `T` thuộc phạm vi lớp. Nó không thể tự trả về `S` của constructor: `S` không tồn tại trong chữ ký của phương thức này.

Trong ví dụ, `Long::valueOf` và `Object::toString` là *method reference* có từ Java 8. Toán tử diamond `<>` có từ Java 7. Hai tiện ích này vẫn được dùng rộng rãi hiện nay; nền tảng tham số kiểu của hàm tạo đã có từ Java 5.

> **Điểm cốt lõi:** Kiểu đầu vào `S` và kiểu lưu trữ `T` có thể khác nhau. Nhưng hàm tạo phải thực sự chuyển đổi được từ `S` sang `T`; generic không tự thực hiện phép chuyển đổi.

## 4. Phạm vi (scope) của tham số kiểu hàm tạo

Tham số kiểu của hàm tạo có hiệu lực trong **phần khai báo tham số kiểu, chữ ký và thân hàm tạo đó**. Nó không được khai báo cho toàn bộ lớp, và không thể được dùng làm kiểu của field hoặc phương thức khác trong lớp.

~~~java
final class InputSummary {
    private final String description;

    // U chỉ được khai báo trong phạm vi constructor này.
    public <U> InputSummary(U input) {
        this.description = String.valueOf(input);
    }

    public String description() {
        return description;
    }

    // private U previousInput; // Sai: U không nằm trong phạm vi field.
    // public U read() { ... }    // Sai: U không nằm trong phạm vi method.
}
~~~

Nếu một phương thức khác cũng cần tham số kiểu, hãy **tự khai báo kiểu cho phương thức**:

~~~java
final class Utilities {
    public <S> Utilities(S initialValue) {
        System.out.println(initialValue);
    }

    public <R> R passthrough(R value) {
        return value;
    }
}
~~~

`S` thuộc constructor, `R` thuộc phương thức `passthrough`. Không có quan hệ kiểu ràng buộc nào giữa chúng dù cùng ở trong một lớp.

### Tránh đặt trùng tên tham số kiểu với lớp

Java cho phép tham số kiểu của hàm tạo **che khuất** tham số kiểu cùng tên của lớp (*shadowing*). Điều này thường làm mã khó hiểu và có thể khiến chương trình không biên dịch:

~~~java
final class ConfusingBox<T> {
    private T value; // T của lớp.

    // Không nên: T ở đây là T MỚI của constructor.
    public <T> ConfusingBox(T input) {
        // this.value = input;
        // Lỗi biên dịch: T của constructor khác T của lớp.
    }
}
~~~

Có thể hiểu chúng như hai tham số kiểu khác nhau: `T_class` và `T_constructor`. Tên giống nhau không khiến chúng là cùng một kiểu.

**Cách viết rõ ràng hơn:**

~~~java
// S là nguồn, T là kiểu được lưu.
public <S> Box(S source, Function<? super S, ? extends T> converter) {
    this.value = converter.apply(source);
}
~~~

Khi dữ liệu đầu vào đã đúng kiểu `T`, chỉ cần constructor thường `Box(T value)`. Đừng khai báo thêm một tham số kiểu chỉ để lặp lại tên của `T`.

## 5. Ràng buộc kiểu (bounded type parameter) cho hàm tạo

Không phải hàm tạo generic nào cũng chấp nhận mọi kiểu tham chiếu. Có thể thêm ràng buộc với `extends` để yêu cầu kiểu đầu vào hỗ trợ một số thao tác:

~~~java
import java.util.Objects;

final class OrderedRangeDescription {
    private final String text;

    public <N extends Number & Comparable<? super N>>
            OrderedRangeDescription(N lower, N upper) {
        Objects.requireNonNull(lower, "lower");
        Objects.requireNonNull(upper, "upper");
        if (lower.compareTo(upper) > 0) {
            throw new IllegalArgumentException("lower phải <= upper");
        }
        this.text = lower + " đến " + upper;
    }

    public String text() {
        return text;
    }
}

OrderedRangeDescription valid = new OrderedRangeDescription(1, 10);
// new OrderedRangeDescription("a", "z"); // Sai: String không extends Number.
~~~

Ràng buộc `N extends Number & Comparable<? super N>` cho phép sử dụng cả `Number` lẫn `compareTo` trên `N`. Khi viết nhiều giới hạn, **giới hạn lớp** (nếu có) phải đứng trước các interface. Dấu `&` ở đây nối các ràng buộc kiểu, không phải phép toán AND trên đối tượng.

Lưu ý: đoạn mã trên yêu cầu hai đối số tương thích với **cùng một** `N` đáp ứng các ràng buộc. Việc so sánh chỉ có nghĩa khi chúng có ngữ nghĩa thứ tự phù hợp; không nên suy ra quy tắc so sánh số của mọi hệ thống từ một constructor minh họa.

Với một ràng buộc đơn giản:

~~~java
public <C extends CharSequence> DisplayText(C source) {
    this.text = source.toString();
}
~~~

`String` và `StringBuilder` đều đáp ứng `CharSequence`. Tuy nhiên, đây là **một phương án thay thế** cho constructor `<S> DisplayText(S source)` đã minh họa ở mục 2; nếu đặt cả hai trong cùng lớp, cần cân nhắc tập overload và hành vi mong muốn.

## 6. Trình biên dịch suy luận kiểu khi gọi constructor

Thông thường không cần chỉ định tham số kiểu constructor. Java suy luận dựa trên đối số, ràng buộc kiểu và ngữ cảnh gọi:

~~~java
DisplayText first = new DisplayText(42);     // S = Integer.
DisplayText second = new DisplayText("abc"); // S = String.

Box<Long> parsed = new Box<>("900", Long::valueOf);
// T = Long do Box<Long>; S = String do "900".
~~~

Nếu cần, Java cho phép chỉ định tường minh tham số kiểu của constructor **ngay sau `new`**:

~~~java
DisplayText text = new <Integer> DisplayText(42);
// new <Integer> DisplayText("42"); // Sai: String không phải Integer.
~~~

Phân biệt hai vị trí:

| Cú pháp | Ý nghĩa |
| --- | --- |
| `class Box<T>` | `T` là tham số kiểu của **lớp** |
| `public <S> Box(S source, ...)` | `S` là tham số kiểu của **constructor** |
| `new Box<String>(...)` | Chỉ rõ `T = String` của lớp |
| `new Box<>(...)` | Nhờ trình biên dịch suy luận `T` của lớp (*diamond*) |
| `new <Integer> DisplayText(42)` | Chỉ rõ `S = Integer` của constructor |

Kiểu của constructor có thể được suy luận khác nhau ở các lần gọi; **kiểu tham số của lớp đã chọn vẫn nhất quán trên đối tượng tạo ra**. Khi suy luận kiểu gặp lỗi, hãy xem thông báo trình biên dịch rồi bổ sung kiểu cho biến, dùng lambda có kiểu rõ ràng hoặc chọn phương thức chuyển đổi phù hợp; không nên che lỗi bằng raw type hay ép kiểu thiếu kiểm chứng.

## 7. Hàm tạo generic và factory method generic

Hàm tạo generic thường phù hợp khi nhiệm vụ của nó là **biến một đầu vào thành trạng thái khởi tạo hợp lệ**. Factory method generic lại hữu ích nếu bạn cần đặt tên cho thao tác, kiểm soát kết quả trả về hoặc tổ chức API dễ đọc hơn.

Ví dụ phương thức factory bên trong `Box<T>`:

~~~java
// Đặt bên trong class Box<T> của mục 3.
public static <S, R> Box<R> from(
        S source, java.util.function.Function<? super S, ? extends R> converter) {
    java.util.Objects.requireNonNull(converter, "converter");
    return new Box<>(converter.apply(source));
}
~~~

Cách dùng:

~~~java
Box<Long> parsed = Box.from("42", Long::valueOf);
~~~

Vì `from` là **static**, nó không thể dùng trực tiếp `T` của `Box<T>`; nó tự khai báo `<S, R>`. Kiểu kết quả `Box<R>` hiện rõ trong chữ ký phương thức, khiến lời gọi thuận tiện khi nhà phát triển muốn diễn đạt phép chuyển đổi bằng tên.

| Tiêu chí | Constructor generic | Factory method generic |
| --- | --- | --- |
| Khai báo | `<S> Box(S source, ...)` | `static <S, R> Box<R> from(...)` |
| Giá trị trả về | Tạo đối tượng của chính lớp chứa constructor | Có kiểu trả về được khai báo tường minh |
| Cách gọi | `new Box<>(...)` | `Box.from(...)` |
| Nên cân nhắc khi | Cách khởi tạo tự nhiên và ngắn gọn | Muốn tên thể hiện ý nghĩa phép tạo/chuyển đổi |

Đừng dùng generic constructor chỉ vì muốn một API trông tổng quát. Nếu hàm tạo cần chính xác một `String` hoặc `Long`, hãy khai báo đúng kiểu ấy: mã sẽ dễ đọc và báo lỗi rõ hơn.

## 8. Những giới hạn và lỗi hay gặp

### 8.1. Type erasure vẫn áp dụng cho constructor

Generic của Java được kiểm tra chủ yếu tại thời điểm biên dịch. Các tham số kiểu không phải một đối tượng `Class` riêng được tự động lưu cùng mỗi instance.

~~~java
final class TypeName {
    // S chỉ dùng tại compile time trong constructor này.
    public <S> TypeName(S value) {
        // S created = new S();    // Sai: không thể new tham số kiểu.
        // S[] values = new S[3]; // Sai: không thể tạo generic array như vậy.
        // if (value instanceof S) { } // Sai: không kiểm tra S theo cách này.
    }
}
~~~

Nếu thật sự cần biết kiểu tại runtime (ví dụ để tạo đối tượng qua reflection hoặc kiểm tra `Class#isInstance`), API có thể nhận tường minh một `Class<S>` hoặc một mô tả kiểu đầy đủ phù hợp. Constructor không tự bảo toàn tham số kiểu `S` sau khi chạy.

### 8.2. Overload có cùng chữ ký sau khi xóa kiểu

Hai constructor dưới đây không thể cùng tồn tại:

~~~java
// Ví dụ KHÔNG hợp lệ:
// final class InvalidOverloads {
//     <S> InvalidOverloads(S input) {}
//     InvalidOverloads(Object input) {}
// }
~~~

Do `S` không có bound nên bị xóa thành `Object`; cả hai constructor có chữ ký giống nhau sau erasure. Nếu muốn hai hành vi khác nhau, dùng tên factory khác nhau hoặc thiết kế các tham số thực sự khác biệt.

### 8.3. Đừng nhầm tham số constructor với kiểu của đối tượng

~~~java
DisplayText value = new DisplayText(123); // Đúng.
// DisplayText<Integer> wrong = new DisplayText(123);
// Sai: DisplayText không phải lớp generic.
~~~

Kể cả khi constructor nhận `Integer`, điều đó không làm `DisplayText` thành lớp generic. Nếu người dùng API cần lấy lại giá trị với kiểu được bảo đảm bởi trình biên dịch, hãy dùng lớp generic như `Box<T>`.

### 8.4. Kiểu nguyên thủy và null

Tham số kiểu của Java phải là **kiểu tham chiếu**. Khi gọi `new DisplayText(123)`, Java dùng boxing để `S` có thể là `Integer`; không tồn tại kiểu tham số `S = int`. Với `null`, suy luận kiểu có thể thiếu thông tin và một số overload có thể mơ hồ. Hãy quy định rõ chính sách `null`, ví dụ kiểm tra `Objects.requireNonNull` khi đầu vào bắt buộc có giá trị.

### 8.5. Raw type và unchecked conversion

Nếu lớp cũng generic, tránh khai báo biến như `Box raw = ...`. Raw type làm mất một phần kiểm tra kiểu; ép kiểu unchecked có thể tạo lỗi `ClassCastException` về sau. Giữ `Box<Long>`, `Box<String>` hoặc wildcard phù hợp và để trình biên dịch hướng dẫn.

## 9. Quy tắc thiết kế thực tế

1. **Chỉ khai báo tham số kiểu constructor khi có quan hệ kiểu cần thể hiện.** Nếu constructor chỉ định dạng đầu vào bất kỳ thành chuỗi, `<S>` có thể hợp lý; nếu chỉ cần gọi `String.valueOf` và không liên hệ kiểu với tham số nào khác, một tham số `Object` cũng có thể đơn giản hơn.
2. **Phân biệt kiểu nguồn và kiểu lưu.** Dùng tên `S` (source) và `T` (target) để dễ theo dõi; tránh shadowing `<T>` của lớp.
3. **Giữ an toàn kiểu qua phép chuyển đổi.** Chữ ký `Function<? super S, ? extends T>` yêu cầu đầu ra phù hợp với `T` mà không cần ép kiểu unchecked.
4. **Dùng bound khi cần gọi hành vi cụ thể.** `<N extends Number & Comparable<? super N>>` cho phép gọi các phương thức từ những giới hạn ấy.
5. **Ưu tiên API dễ đọc.** Constructor generic, constructor thông thường và factory method đều là lựa chọn hợp lệ; chọn cách diễn đạt đúng hợp đồng công khai của kiểu.
6. **Tận dụng công cụ Java hiện đại.** Diamond, lambda, method reference và `Objects.requireNonNull` làm cách sử dụng generic được phát triển từ Java 5 gọn và dễ kiểm tra hơn.

## 10. Bài tập tự luyện có định hướng

**Bài 1 — Nhận diện phạm vi:** Cho lớp:

~~~java
final class Holder<T> {
    private final T item;

    Holder(T item) {
        this.item = item;
    }

    <U> Holder(U source, java.util.function.Function<? super U, ? extends T> mapping) {
        this.item = mapping.apply(source);
    }
}
~~~

Xác định `T`, `U` thuộc phạm vi nào. Vì sao trong constructor thứ hai, `mapping.apply(source)` có thể gán cho field `item`? **Gợi ý:** `mapping` được khai báo trả về kiểu phù hợp với `T`.

**Bài 2 — Dự đoán kiểu:** Với `Box<T>` ở mục 3:

~~~java
Box<Integer> a = new Box<>("123", Integer::valueOf);
Box<String> b = new Box<>(true, Object::toString);
// Box<Integer> c = new Box<>("abc", Object::toString);
~~~

Hãy chỉ ra `T` và `S` trong từng lời gọi. Hai dòng đầu hợp lệ; dòng `c` không biên dịch vì hàm chuyển đổi trả về `String` nhưng đối tượng phải lưu `Integer`.

**Bài 3 — Thiết kế:** Viết lớp `CanonicalCode` không generic, lưu `String code` bất biến. Tạo constructor generic `<S extends CharSequence> CanonicalCode(S source)` có nhiệm vụ `trim()` chuỗi đầu vào và loại bỏ mã rỗng. Kiểm thử với `String` và `StringBuilder`. Suy nghĩ xem việc chỉ dùng `CharSequence` thay cho constructor generic có làm hợp đồng đơn giản hơn không.

**Bài 4 — Chọn mô hình:** Cần API tạo `Result<T>` từ dữ liệu đầu vào `S` thông qua `Function<S, T>` và trả lại kết quả kiểu `T`. So sánh cách dùng constructor `<S> Result(S source, Function<? super S, ? extends T> mapper)` với factory `static <S, T> Result<T> from(...)`. Lựa chọn nào khiến mã gọi dễ hiểu hơn trong dự án của bạn?

**Ghi nhớ:** Một constructor có thể generic ngay cả khi lớp chứa nó không generic. Tham số kiểu khai báo trước tên constructor chỉ có phạm vi trong constructor đó; kiểu của lớp chỉ được quyết định bởi khai báo lớp và cách tham số hóa lớp. Khi cần diễn đạt chuyển đổi từ kiểu nguồn sang kiểu đích, phối hợp hai phạm vi một cách tường minh sẽ đem lại API an toàn kiểu, dễ duy trì trên Java hiện đại.
