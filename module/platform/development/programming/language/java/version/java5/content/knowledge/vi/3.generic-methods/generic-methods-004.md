# Suy luận đối số kiểu từ lời gọi phương thức trong Java

## 1. Suy luận đối số kiểu là gì?

Trong Java, **phương thức generic** (generic method) khai báo một hoặc nhiều tham số kiểu riêng, ví dụ `<T>`, `<K, V>`, `<T, R>`. Khi gọi phương thức, lập trình viên thường không cần cung cấp đối số kiểu bằng tay: **trình biên dịch suy luận** kiểu phù hợp từ các biểu thức đối số, kiểu kết quả mà ngữ cảnh yêu cầu và các giới hạn đã khai báo.

```java
public class FirstInference {
    static <T> T identity(T value) {
        return value;
    }

    public static void main(String[] args) {
        String label = identity("Java");
        Integer count = identity(5);

        System.out.println(label); // Java
        System.out.println(count); // 5
    }
}
```

Với `identity("Java")`, trình biên dịch biết đối số `"Java"` có kiểu `String` và kiểm tra lời gọi với một kiểu `T` phù hợp. Với `identity(5)`, giá trị `int` được boxing sang `Integer` trước khi tham gia cơ chế generic. Nhờ vậy, phương thức trả về giá trị với kiểu phù hợp mà không phải ép kiểu từ `Object`.

**Suy luận kiểu generic xảy ra khi biên dịch**, không phải thao tác dò kiểu dữ liệu lúc chạy. Cơ chế đã có từ Java 5 và tiếp tục là nền tảng của Collections, các API tiện ích, Stream, `Optional` và nhiều thư viện Java ngày nay. Bài học này chỉ tập trung vào hành vi còn hữu ích trong Java hiện đại.

## 2. Phân biệt tham số kiểu, đối số kiểu và suy luận

Xem khai báo và hai cách gọi:

```java
static <T> T identity(T value) {
    return value;
}

String a = identity("Hello");
String b = GenericMethodInference.<String>identity("Hello");
```

Ở khai báo, `T` là **tham số kiểu** (type parameter) của phương thức. Trong lời gọi `GenericMethodInference.<String>identity("Hello")`, `String` là **đối số kiểu được viết tường minh** (explicit type argument), còn `"Hello"` là **đối số giá trị** (value argument) truyền cho tham số `value`. Ở `identity("Hello")`, danh sách đối số kiểu được bỏ qua; trình biên dịch tự xác định ràng buộc phù hợp cho `T`.

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Khai báo tham số kiểu | `static <T> T identity(T value)` | Mở ra một biến kiểu tên `T`, dùng trong đầu vào và kiểu trả về. |
| Đối số giá trị | `identity("Hello")` | Cung cấp một biểu thức có kiểu đã biết hoặc có thể suy luận. |
| Đối số kiểu tường minh | `GenericMethodInference.<String>identity("Hello")` | Yêu cầu sử dụng `String` cho tham số kiểu `T`. |
| Đối số kiểu suy luận | `identity("Hello")` | Trình biên dịch tìm đối số kiểu thỏa các ràng buộc của lời gọi. |

Các tham số kiểu của phương thức phải đặt **trước kiểu trả về**; chẳng hạn `static <T> T identity(...)`. Một phương thức generic có thể thuộc lớp thông thường, không cần lớp bao ngoài cũng generic:

```java
final class TextTools {
    static <T> T first(T first, T second) {
        return first;
    }
}

String selected = TextTools.first("A", "B");
```

Ở đây, `first` là phương thức generic dù `TextTools` không có tham số kiểu.

## 3. Trình biên dịch lấy thông tin từ đâu?

Khi gặp lời gọi generic, trình biên dịch giải một tập các **ràng buộc kiểu**. Cách nhìn thực dụng là:

1. Tìm các phương thức có thể được gọi dựa trên tên, số lượng và kiểu đối số; đồng thời xét các quy tắc chọn overload.
2. Dùng kiểu của đối số giá trị để đặt điều kiện cho các biến kiểu (`T`, `R`, ...).
3. Dùng giới hạn khai báo như `T extends Number` hoặc `T extends Comparable<? super T>` để loại kiểu không hợp lệ.
4. Khi biểu thức nằm trong một ngữ cảnh có kiểu mong đợi, dùng thêm thông tin đó nếu quy tắc suy luận của Java cho phép (đặc biệt với lời gọi *poly expression* từ Java 8).
5. Chọn kiểu phù hợp và kiểm tra toàn bộ lời gọi. Nếu các điều kiện không thể đồng thời thỏa mãn, mã không biên dịch.

Đây là mô hình khái niệm; đặc tả Java có thuật toán suy luận chi tiết hơn. **Không nên hiểu suy luận kiểu là phép thay mọi `T` bằng kiểu runtime của một đối tượng**, và cũng không nhất thiết có đúng một cách gán kiểu duy nhất có thể diễn đạt đơn giản thành một lớp.

### 3.1. Từ một đối số đầu vào

```java
static <T> T echo(T value) {
    return value;
}

String name = echo("Linh");
Long id = echo(100L);
```

Mối quan hệ giữa kiểu đối số và `T` giúp trình biên dịch xử lý lời gọi. `100L` là primitive `long`, được boxing sang `Long`.

### 3.2. Từ nhiều đối số đầu vào

```java
static <T> T chooseFirst(T left, T right) {
    return left;
}

String first = chooseFirst("An", "Bình");
Number number = chooseFirst(10, 2.5);
```

Ở dòng cuối, `10` và `2.5` tương ứng với `Integer` và `Double` khi boxing. Trình biên dịch tìm một kiểu phù hợp với cả hai đối số và ngữ cảnh kết quả `Number`. Kết quả lời gọi là giá trị bên trái, có kiểu runtime `Integer`, dù biến `number` có kiểu khai báo `Number`.

**Không nên kết luận rằng khi đối số khác lớp, `T` luôn được suy thành `Object`.** Kiểu chung thích hợp có thể là một lớp cha, interface hoặc kiểu giao (*intersection type*), tùy ràng buộc và ngữ cảnh.

### 3.3. Từ nhiều tham số kiểu độc lập

```java
static <K, V> String describe(K key, V value) {
    return key + " = " + value;
}

String result = describe("retries", 3);
// "retries = 3"
```

`K` và `V` có thể nhận các đối số kiểu khác nhau; không bắt buộc cùng một lớp. Việc khai báo nhiều tham số kiểu có ích khi phương thức phải giữ quan hệ giữa nhiều vị trí đầu vào hoặc đầu ra.

## 4. Suy luận từ kiểu kết quả mong đợi (target typing)

Không phải phương thức generic nào cũng có đối số giá trị đủ để xác định kiểu. Nhiều phương thức được thiết kế để tận dụng **kiểu mong đợi của nơi gọi**.

```java
import java.util.Collections;
import java.util.List;

public class TargetTypingDemo {
    static void showNames(List<String> names) {
        System.out.println(names.size());
    }

    public static void main(String[] args) {
        List<String> names = Collections.emptyList();
        List<Integer> codes = Collections.emptyList();

        showNames(Collections.emptyList());

        List<Number> numbers = Collections.singletonList(42);
        System.out.println(numbers.get(0)); // 42
    }
}
```

`Collections.emptyList()` khai báo phương thức generic trả về `List<T>` mà không nhận đối số giá trị. Kiểu biến `List<String>` hoặc `List<Integer>` cung cấp thông tin để chọn `T` phù hợp. Trong `showNames(Collections.emptyList())`, tham số `List<String>` của phương thức bao ngoài cung cấp **ngữ cảnh đích** cho lời gọi nằm bên trong. Trong `List<Number> numbers = Collections.singletonList(42)`, `T` có thể được suy luận là `Number` vì `Integer` là phần tử hợp lệ của `List<Number>`.

Lưu ý: `Collections.emptyList()` trả về danh sách rỗng không thể chỉnh sửa; `Collections.singletonList(...)` trả về danh sách một phần tử không thể chỉnh sửa. Những đặc tính này là hợp đồng của Collections, không do suy luận kiểu tạo ra.

### Phần được cải thiện ở Java 8

Java 5 đã có suy luận đối số kiểu cho phương thức generic. Java 8 mở rộng đáng kể khả năng sử dụng **ngữ cảnh đích**, nhất là đối với lời gọi phương thức lồng nhau, lambda, method reference và các biểu thức *poly*. Vì vậy, khi đọc mã Java hiện đại, một lời gọi generic không có đối số kiểu tường minh vẫn có thể nhận được thông tin kiểu từ vị trí xa hơn biểu thức đối số trực tiếp.

```java
static void consume(List<String> input) {
    System.out.println(input.size());
}

consume(Collections.emptyList()); // Biên dịch trong Java hiện đại.
```

Không nên quy mọi trường hợp suy luận từ kết quả cho riêng Java 8: một số ngữ cảnh kết quả đã tham gia suy luận từ các phiên bản trước. Điểm cần nhớ là **quy tắc target typing của Java 8+ phong phú hơn**.

## 5. Suy luận phải tôn trọng giới hạn kiểu (bounds)

Khai báo `<T extends ...>` thu hẹp các đối số kiểu mà trình biên dịch được phép chọn:

```java
public class BoundedInference {
    static <T extends Number> double twice(T number) {
        return number.doubleValue() * 2;
    }

    static <T extends Comparable<? super T>> T max(T a, T b) {
        return a.compareTo(b) >= 0 ? a : b;
    }

    public static void main(String[] args) {
        System.out.println(twice(7));        // 14.0
        System.out.println(twice(2.5));      // 5.0
        System.out.println(max("An", "Bình")); // Bình
        System.out.println(max(4, 9));       // 9

        // twice("7"); // Lỗi: String không thỏa T extends Number.
    }
}
```

- Với `twice(7)`, boxing tạo đối số kiểu tham chiếu phù hợp là `Integer`, một lớp con của `Number`.
- Với `max("An", "Bình")`, `String` thỏa `Comparable<? super String>`; kết quả có thể gán cho `String`.
- Việc phương thức nhận `T extends Number` không làm `String` hợp lệ chỉ vì biểu diễn chữ của nó trông giống một con số.

`<T extends Comparable<? super T>>` là một mẫu còn được dùng rộng rãi để diễn tả giá trị có thứ tự tự nhiên. Dấu `? super T` cho phép cách khai báo `Comparable` linh hoạt với các kiểu cha thích hợp.

## 6. Khi một kiểu `T` xuất hiện ở nhiều vị trí

Xét phương thức sao chép dữ liệu:

```java
static <T> void copyStrict(List<T> destination, List<T> source) {
    destination.addAll(source);
}
```

Với hai danh sách cùng kiểu, lời gọi hoạt động:

```java
List<String> source = Arrays.asList("A", "B");
List<String> destination = new ArrayList<>();
copyStrict(destination, source);
```

Nhưng cặp sau **không tương thích**:

```java
List<Number> numbers = new ArrayList<>();
List<Integer> integers = Arrays.asList(1, 2);

// copyStrict(numbers, integers); // Lỗi biên dịch.
```

Ở kiểu `List<T>`, cả hai đối số đều áp đặt ràng buộc chặt lên cùng biến kiểu `T`. `List<Integer>` **không phải** kiểu con của `List<Number>`, dù `Integer` là kiểu con của `Number`; generic của Java thường có tính **bất biến** (*invariance*).

Nếu yêu cầu nghiệp vụ là đọc dữ liệu kiểu `T` từ nguồn và thêm vào nơi có khả năng nhận `T`, chữ ký linh hoạt hơn là:

```java
static <T> void copyFlexible(
        List<? super T> destination,
        List<? extends T> source) {
    destination.addAll(source);
}

List<Number> numbers = new ArrayList<>();
List<Integer> integers = Arrays.asList(1, 2);

copyFlexible(numbers, integers); // Hợp lệ.
System.out.println(numbers);     // [1, 2]
```

Trong `copyFlexible`, `? super T` biểu thị một nơi nhận được `T`, còn `? extends T` biểu thị một nguồn cung cấp các giá trị có thể đọc như `T`. Trình biên dịch suy luận `T` sao cho cả hai điều kiện được thỏa mãn. Đây là ứng dụng thiết thực của nguyên tắc **PECS** (*Producer Extends, Consumer Super*).

Đoạn mã rời ở mục này cần các import: `java.util.List`, `java.util.Arrays` và `java.util.ArrayList`.

## 7. Tác động của overload đến suy luận kiểu

Khi tồn tại các overload, trình biên dịch vừa xét khả năng gọi phương thức, vừa áp dụng các quy tắc chọn overload. Không nên hiểu rằng cứ thấy phương thức generic thì Java luôn ưu tiên nó.

```java
public class OverloadDemo {
    static String format(String value) {
        return "String: " + value;
    }

    static <T> String format(T value) {
        return "Generic: " + value;
    }

    public static void main(String[] args) {
        System.out.println(format("Java")); // String: Java
        System.out.println(format(42));     // Generic: 42
    }
}
```

Với `format("Java")`, overload nhận `String` là lựa chọn cụ thể hơn so với phương thức generic có thể nhận `String`. Với `format(42)`, overload nhận `String` không phù hợp nên phương thức generic được chọn. Trình biên dịch thực hiện những quyết định này **khi biên dịch**.

Khi thiết kế API có nhiều overload gần giống nhau, đặc biệt có cả generic và varargs, hãy xem việc người dùng có hiểu được phương thức nào sẽ được gọi hay không. Sự rõ ràng của chữ ký thường quan trọng hơn việc khai báo quá nhiều overload.

## 8. Khi nào viết đối số kiểu tường minh?

Thông thường, nên để trình biên dịch suy luận. Khi cần diễn đạt ý định rõ ràng hoặc thiếu ngữ cảnh, Java hỗ trợ **explicit type witness**:

```java
import java.util.Collections;
import java.util.List;

public class ExplicitTypeArgsDemo {
    static <T> T identity(T value) {
        return value;
    }

    public static void main(String[] args) {
        List<String> names = Collections.<String>emptyList();
        String name = ExplicitTypeArgsDemo.<String>identity("Java");

        System.out.println(names.size()); // 0
        System.out.println(name);         // Java

        // ExplicitTypeArgsDemo.<Integer>identity("Java");
        // Lỗi biên dịch: "Java" không thể dùng như Integer.
    }
}
```

Cú pháp tổng quát cho phương thức `static` là `TênLớp.<Kiểu1, Kiểu2>tênPhươngThức(...)`. Với phương thức của một đối tượng, có thể viết `đốiTượng.<Kiểu>tênPhươngThức(...)`. Danh sách đối số kiểu của phương thức nằm ngay trước tên phương thức, **khác với** `new ArrayList<String>()`, nơi `String` là đối số kiểu của lớp.

Một tình huống thực tế là khai báo biến cục bộ với `var` (Java 10+):

```java
var inferred = Collections.emptyList();
// Kiểu suy luận của inferred là List<Object> vì không có target cụ thể hơn.

var specified = Collections.<String>emptyList();
// Kiểu của specified là List<String>.
```

Khi dùng `var`, trình biên dịch suy luận kiểu của biến từ biểu thức khởi tạo; tên biến không cung cấp thêm kiểu đích cho `Collections.emptyList()`. Nếu muốn `List<String>`, có thể khai báo `List<String> specified = Collections.emptyList()` hoặc dùng đối số kiểu tường minh như trên.

**Không dùng ép kiểu unchecked** chỉ để làm im lỗi generic. Thay vào đó, làm rõ quan hệ kiểu của phương thức hoặc của biến nhận kết quả.

## 9. Tương tác với lambda và method reference (Java 8+)

Suy luận kiểu của phương thức generic đặc biệt hữu ích với API nhận hàm chuyển đổi. Ví dụ dưới đây dùng `Function`; cả kiểu phần tử đầu vào `T` lẫn kiểu kết quả `R` đều được xác định qua lời gọi:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;

public class GenericMapDemo {
    static <T, R> List<R> map(
            List<T> input,
            Function<? super T, ? extends R> converter) {
        List<R> result = new ArrayList<>();
        for (T item : input) {
            result.add(converter.apply(item));
        }
        return result;
    }

    public static void main(String[] args) {
        List<Integer> numbers = Arrays.asList(2, 4, 6);

        List<String> labels = map(numbers, n -> "ID-" + n);
        List<Double> halves = map(numbers, n -> n / 2.0);

        System.out.println(labels); // [ID-2, ID-4, ID-6]
        System.out.println(halves); // [1.0, 2.0, 3.0]

        List<String> labelsByReference = map(numbers, Object::toString);
        System.out.println(labelsByReference); // [2, 4, 6]
    }
}
```

Tại `map(numbers, n -> "ID-" + n)`:

- `numbers` là `List<Integer>` nên cung cấp ràng buộc cho `T`.
- Tham số `n` của lambda được kiểm tra trong ngữ cảnh hàm nhận giá trị phù hợp với `T`.
- Biểu thức lambda tạo `String`, hỗ trợ suy luận kiểu `R`; biến `labels` mong đợi `List<String>`.
- Tương tự, ở lời gọi thứ hai, kiểu kết quả là `Double`. `Object::toString` minh họa method reference như đối số hàm có kiểu.

Trong các trường hợp phức tạp, trình biên dịch phối hợp việc chọn overload, suy luận generic và kiểm tra lambda/method reference. Lời gọi nhiều tầng có thể khó đọc; khi cần, hãy khai báo biến trung gian có kiểu rõ ràng để giúp người đọc và trình biên dịch.

## 10. Suy luận với phương thức varargs và factory

`Arrays.asList` là ví dụ phương thức generic nhận varargs:

```java
import java.util.Arrays;
import java.util.List;

List<String> words = Arrays.asList("Java", "Generics");
List<Integer> numbers = Arrays.asList(1, 2, 3);
List<Number> mixed = Arrays.<Number>asList(1, 2.5);
```

Trong `mixed`, explicit type witness `<Number>` diễn đạt rõ ý định nhận cả `Integer` và `Double` như các phần tử `Number`. Với các đối số có kiểu khác nhau, việc suy luận kiểu chung có thể phức tạp hơn một kiểu lớp đơn giản; nên đặt kiểu phần tử đích rõ ràng nếu API cần nó.

Đừng nhầm **mảng primitive** với các phần tử wrapper:

```java
List<Integer> many = Arrays.asList(1, 2, 3);       // 3 Integer.
List<int[]> one = Arrays.asList(new int[] {1, 2, 3}); // 1 phần tử int[].

System.out.println(many.size()); // 3
System.out.println(one.size());  // 1
```

Khi truyền một mảng `int[]`, đối số kiểu có thể là chính kiểu mảng `int[]` (một kiểu tham chiếu hợp lệ); Java không tự biến các phần tử của mảng primitive thành từng `Integer` trong một `List<Integer>`.

Một factory hiện đại khác là `List.of` (Java 9+):

```java
List<String> tags = List.of("java", "types");
List<Integer> ids = List.of(10, 20);
```

`List.of` dùng kiểu phần tử suy luận qua lời gọi và trả về danh sách không thể chỉnh sửa. Phương thức factory này là API hiện đại; cơ chế suy luận generic cốt lõi bắt nguồn từ Java 5.

## 11. Những lỗi dễ gặp khi đọc hoặc viết mã

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `String s = identity(123);` | Kiểu đối số và kiểu kết quả mong đợi không có nghiệm phù hợp. | Sửa đầu vào hoặc kiểu biến theo dữ liệu thực. |
| `twice("3");` với `T extends Number` | `String` không thỏa bound. | Chuyển đổi chuỗi thành `Number` phù hợp trước khi gọi. |
| `copyStrict(List<Number>, List<Integer>)` | Các kiểu tham số hóa bất biến; `T` ở hai vị trí bị ràng buộc chặt. | Dùng wildcard `? super T` / `? extends T` đúng nhu cầu. |
| `var list = Collections.emptyList();` tạo `List<Object>` | Không có ngữ cảnh phần tử cụ thể. | Khai báo `List<String> list` hoặc `Collections.<String>emptyList()`. |
| `Arrays.asList(new int[]{1, 2})` có một phần tử | Đối số varargs được hiểu là phần tử kiểu `int[]`. | Dùng `Arrays.asList(1, 2)` nếu cần `List<Integer>`. |
| Lời gọi generic trùng tên một overload chuyên biệt | Quy tắc chọn overload xét mức độ cụ thể và khả năng áp dụng. | Kiểm tra các chữ ký; dùng tên phương thức rõ ràng nếu API gây hiểu nhầm. |
| Ép kiểu `(List<String>)` từ raw `List` | Bỏ qua kiểm tra kiểu, có thể gây `ClassCastException` khi dùng dữ liệu. | Khai báo đúng generic từ nguồn và kiểm tra dữ liệu ngoài tại ranh giới. |

### Một số điều suy luận kiểu không làm

- **Không tự chuyển đổi giá trị sai kiểu:** `String` không tự biến thành `Integer` chỉ vì kiểu đích yêu cầu `Integer`.
- **Không đảo ngược tính bất biến:** `List<Integer>` vẫn không phải `List<Number>`.
- **Không kiểm chứng phần tử lúc chạy:** generic chịu cơ chế *type erasure*; suy luận khi biên dịch không tự xác thực dữ liệu runtime đến từ raw type hoặc nguồn ngoài.
- **Không tạo đối số kiểu primitive:** `T` trong một cách tham số hóa generic tương ứng với kiểu tham chiếu; boxing hỗ trợ `int` đến `Integer` khi phù hợp.
- **Không yêu cầu luôn phải có target:** nhiều lời gọi như `identity("Java")` đã đủ thông tin chỉ từ đối số đầu vào.

## 12. Ví dụ tổng hợp có thể chạy

Đây là chương trình Java 8+ hoàn chỉnh kết hợp suy luận từ đầu vào, kiểu đích, bounds, wildcard và lambda:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.function.Function;

public class InferenceDemo {
    static <T> T identity(T value) {
        return value;
    }

    static <T extends Comparable<? super T>> T max(T a, T b) {
        return a.compareTo(b) >= 0 ? a : b;
    }

    static <T> void copy(
            List<? super T> destination,
            List<? extends T> source) {
        destination.addAll(source);
    }

    static <T, R> List<R> map(
            List<T> source,
            Function<? super T, ? extends R> converter) {
        List<R> result = new ArrayList<>();
        for (T item : source) {
            result.add(converter.apply(item));
        }
        return result;
    }

    public static void main(String[] args) {
        String name = identity("Mai");
        Integer count = identity(3);

        List<String> emptyNames = Collections.emptyList();
        String greater = max("An", "Binh");

        List<Integer> ids = Arrays.asList(10, 20);
        List<Number> storedIds = new ArrayList<>();
        copy(storedIds, ids);

        List<String> labels = map(ids, id -> "ID-" + id);

        System.out.println(name + ": " + count);
        System.out.println(emptyNames);
        System.out.println(greater);
        System.out.println(storedIds);
        System.out.println(labels);
    }
}
```

Kết quả:

```text
Mai: 3
[]
Binh
[10, 20]
[ID-10, ID-20]
```

Lưu tệp dưới tên `InferenceDemo.java`, biên dịch với JDK hỗ trợ Java 8+:

```bash
javac InferenceDemo.java
java InferenceDemo
```

Trong chương trình, các lời gọi `identity(...)`, `max(...)`, `copy(...)` và `map(...)` đều không viết đối số kiểu tường minh. Trình biên dịch vẫn xác định được quan hệ kiểu đủ chặt để kiểm tra mã, trong khi các biến `name`, `storedIds`, `labels` duy trì hợp đồng kiểu rõ ràng cho phần còn lại của ứng dụng.

## 13. Phân biệt với các cơ chế suy luận khác của Java hiện đại

| Cơ chế | Ví dụ | Xuất hiện từ | Điều được suy luận |
| --- | --- | --- | --- |
| **Suy luận đối số kiểu của phương thức generic** | `identity("Java")` | Java 5 | Đối số kiểu tương ứng với `<T>` của phương thức. |
| **Diamond operator** | `new ArrayList<String>()` → `new ArrayList<>()` | Java 7 | Đối số kiểu của lớp generic ở biểu thức khởi tạo. |
| **Suy luận theo ngữ cảnh đích mở rộng, lambda** | `map(ids, id -> "ID-" + id)` | Java 8 | Ràng buộc generic kết hợp với kiểu của lambda, method reference và biểu thức poly. |
| **Suy luận kiểu biến cục bộ** | `var count = 3;` | Java 10 | Kiểu khai báo của biến cục bộ từ biểu thức khởi tạo. |

Các cơ chế có liên quan, nhưng không đồng nhất. `var` không phải tham số kiểu của phương thức; `<>` khi `new ArrayList<>()` cũng không phải danh sách đối số kiểu của `identity(...)`.

## 14. Tự kiểm tra

**Câu 1.** Với phương thức `static <T> T first(T a, T b)`, tại sao `first("A", "B")` không cần `<String>`?  
**Gợi ý:** Hai đối số giá trị cung cấp ràng buộc cho cùng biến kiểu `T`.

**Câu 2.** Tại sao `List<String> names = Collections.emptyList()` hợp lệ dù `emptyList()` không nhận đối số giá trị?  
**Gợi ý:** Kiểu kết quả mong đợi `List<String>` tạo ngữ cảnh để suy luận.

**Câu 3.** Vì sao `copyStrict(numbers, integers)` bị từ chối với `List<Number>` và `List<Integer>`, trong khi `copyFlexible(numbers, integers)` lại hợp lệ?  
**Gợi ý:** So sánh `List<T>` với `List<? super T>` và `List<? extends T>`.

**Câu 4.** Khi nào nên viết `Collections.<String>emptyList()`?  
**Gợi ý:** Cần chỉ định `String` rõ ràng, đặc biệt khi không có ngữ cảnh đích như trong một số biểu thức khởi tạo biến `var`.

## Ghi nhớ

1. Phương thức generic khai báo `<T>`, `<T, R>`, ...; lời gọi có thể **bỏ qua đối số kiểu** để trình biên dịch suy luận từ các đối số giá trị và ngữ cảnh.
2. Suy luận là bài toán thỏa **ràng buộc kiểu tại thời điểm biên dịch**, có xét bounds, overload và quan hệ generic; nó không đồng nghĩa với kiểm tra kiểu runtime.
3. Kiểu kết quả mong đợi giúp suy luận cho nhiều phương thức factory như `Collections.emptyList()`. Java 8 mở rộng target typing, đặc biệt với lambda và lời gọi lồng nhau.
4. Nếu API cần nhận nhiều kiểu tham số hóa liên quan, thiết kế chữ ký `? extends T` và `? super T` theo chiều đọc/ghi để trình biên dịch có ràng buộc phù hợp.
5. Chỉ cung cấp đối số kiểu tường minh khi cần làm rõ ý định, ví dụ `Collections.<String>emptyList()`. Ưu tiên chữ ký phương thức và kiểu biến rõ ràng để mã dễ bảo trì.

### Tài liệu tham khảo

- [Java Language Specification — Type Inference, chương 18](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html)
- [Java Language Specification — Method Invocation Expressions, mục 15.12](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12)
- [Oracle Java Tutorials — Generic Methods](https://docs.oracle.com/javase/tutorial/java/generics/methods.html)
- [Oracle Java Tutorials — Type Inference](https://docs.oracle.com/javase/tutorial/java/generics/genTypeInference.html)
