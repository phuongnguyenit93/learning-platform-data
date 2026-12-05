# Phương thức generic static và phương thức của lớp generic

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **tham số kiểu của lớp** (class-level type parameter) với **tham số kiểu của phương thức** (method-level type parameter).
- Khai báo và gọi **phương thức generic `static`**, kể cả khi phương thức nằm trong một lớp generic.
- Viết **phương thức instance của lớp generic** sử dụng kiểu `T` của đối tượng, và khai báo thêm kiểu `R` riêng khi cần.
- Hiểu cách suy luận kiểu khi gọi phương thức, cách đặt ràng buộc `extends` và cách sử dụng wildcard cho dữ liệu đầu vào/đầu ra.
- Nhận biết các lỗi thực tế: dùng `T` của lớp trong ngữ cảnh `static`, che khuất tên tham số kiểu, dùng raw type và nhầm lẫn với type erasure.

**Bối cảnh:** generic class và generic method được đưa vào từ **Java 5**, vẫn là nền tảng của Java hiện đại. Những ví dụ có `Function`, lambda hoặc method reference sử dụng cú pháp/API từ **Java 8 trở lên**; chúng được dùng để minh họa ứng dụng hiện nay, không ngụ ý các tính năng ấy đã có trong Java 5. Bài học tập trung vào cơ chế còn được hỗ trợ và được dùng trong mã Java mới.

## 1. Hai cấp phạm vi của tham số kiểu

Xét lớp generic:

```java
public class Box<T> {
    private T value;

    public Box(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }

    public void set(T value) {
        this.value = value;
    }
}
```

Khi viết `Box<String> label = new Box<>("Java");`, tham số kiểu **cấp lớp** `T` được gắn với cách sử dụng `Box<String>`. Hai phương thức `get()` và `set(T)` **không phải generic method theo nghĩa khai báo tham số kiểu riêng**: chúng sử dụng lại `T` đã được khai báo ở `class Box<T>`.

Đối chiếu với một phương thức khai báo tham số kiểu của chính nó:

```java
public static <E> E identity(E value) {
    return value;
}
```

Cặp dấu `<E>` **đứng trước kiểu trả về `E`** là phần khai báo tham số kiểu cấp phương thức. Giá trị của `E` được suy luận hoặc được chỉ định **cho mỗi lời gọi**; không phụ thuộc vào bất kỳ đối tượng `Box<T>` nào.

| Cấu trúc | Nơi khai báo kiểu | Ví dụ | Kiểu được xác định khi nào? |
| --- | --- | --- | --- |
| Lớp generic | `class Box<T>` | `Box<String>` | Khi sử dụng kiểu lớp/khởi tạo hoặc truyền đối tượng |
| Phương thức instance dùng kiểu của lớp | `public T get()` | `box.get()` | Theo `T` của đối tượng nhận lời gọi |
| Phương thức instance generic riêng | `public <R> R map(...)` | `box.map(...)` | `T` theo đối tượng; `R` theo lời gọi phương thức |
| Phương thức static generic | `public static <E> Box<E> of(E e)` | `Box.of(123)` | `E` theo từng lời gọi, độc lập `T` của lớp |
| Phương thức static không generic | `public static int size()` | `SomeClass.size()` | Không có tham số kiểu riêng |

**Điểm cốt lõi:** dấu `<T>` ở khai báo lớp không tự động biến tất cả phương thức của lớp thành generic method. Ngược lại, một lớp bình thường (không generic) vẫn có thể chứa generic method.

## 2. Cú pháp của phương thức generic static

Dạng tổng quát:

```java
[access] static <T> ReturnType methodName(T parameter) {
    // ...
}
```

Trong đó:

- `<T>` khai báo **tham số kiểu của chính phương thức**.
- `ReturnType` có thể là `T`, `List<T>`, `boolean`, `void` hoặc kiểu khác.
- Các tham số kiểu bổ sung được phân tách bằng dấu phẩy: `<K, V>`, `<T, R>`.
- Khai báo `<T>` đặt **sau** các modifier như `public static` và **trước** kiểu trả về. Có thể kèm ràng buộc: `<T extends Comparable<? super T>>`.

Ví dụ đơn giản trong một lớp không generic:

```java
public final class GenericUtils {
    private GenericUtils() {} // Utility class, không cần khởi tạo

    public static <T> T identity(T value) {
        return value;
    }

    public static <K, V> java.util.Map<K, V> oneEntry(K key, V value) {
        java.util.Map<K, V> result = new java.util.HashMap<>();
        result.put(key, value);
        return result;
    }
}
```

Cách gọi:

```java
String name = GenericUtils.identity("Java");
Integer number = GenericUtils.identity(42);

java.util.Map<String, Integer> scores =
        GenericUtils.oneEntry("An", 10);

// Chỉ rõ type argument nếu muốn:
String explicit = GenericUtils.<String>identity("Java");
```

Trình biên dịch thường suy luận đủ `T`, `K`, `V` từ đối số và ngữ cảnh. Cú pháp `GenericUtils.<String>identity(...)` gọi là **explicit type witness**, hữu ích khi cần xác định kiểu rõ ràng; trong mã thông thường nên để trình biên dịch suy luận khi kết quả dễ đọc và đúng kiểu.

Không phải lúc nào tên `T` cũng bắt buộc: `<E>`, `<K, V>`, `<R>` đều hợp lệ. Các tên này chỉ là **biến kiểu**, không phải lớp có sẵn. Sử dụng ký hiệu nhất quán giúp code dễ hiểu: `T` (type), `E` (element), `K` (key), `V` (value), `R` (result).

### Khi nào nên dùng phương thức static generic?

Phương thức `static` thuộc **lớp**, thích hợp với thao tác không phụ thuộc trạng thái của một đối tượng cụ thể, ví dụ:

- Tạo đối tượng generic bằng **factory method**: `Box.of(value)`.
- Xử lý độc lập trên đối số nhận vào: `identity(value)`, `oneEntry(key, value)`.
- Thuật toán chung có quan hệ kiểu giữa các tham số và kiểu trả về: chọn phần tử lớn nhất, sao chép từ nguồn sang đích.

Chọn `static` theo ý nghĩa của thao tác; không biến một phương thức thành `static` chỉ vì thấy nó có `<T>`.

## 3. Vì sao static không dùng trực tiếp tham số kiểu của lớp?

Xem khai báo sau:

```java
class Container<T> {
    // SAI: T ở mức lớp chỉ thuộc ngữ cảnh instance
    // private static T defaultValue;

    // SAI: phương thức static không thể trả về T của lớp
    // public static T emptyValue() { return null; }

    // ĐÚNG: E được khai báo ở mức phương thức static
    public static <E> Container<E> of(E value) {
        return new Container<>(value);
    }

    private final T value;

    private Container(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }
}
```

`Container<String>` và `Container<Integer>` đều dùng **cùng một lớp runtime `Container`**; Java không tạo ra bản sao riêng của static members cho từng tham số kiểu. Do vậy, `static T defaultValue` không có ý nghĩa hợp lệ: không thể chọn `T` nào khi truy cập thành viên `static`.

Thay vào đó, phương thức factory khai báo tham số kiểu riêng `<E>`:

```java
Container<String> text = Container.of("hello");
Container<Integer> count = Container.of(10);

System.out.println(text.get());   // hello
System.out.println(count.get());  // 10
```

Tại hai lần gọi, `E` lần lượt được suy luận là `String` và `Integer`. Hai lần suy luận không ảnh hưởng lẫn nhau.

**Lưu ý:** Viết `public static <T> Container<T> of(T value)` cũng **hợp lệ**, ngay cả trong `class Container<T>`. Tuy nhiên `T` sau `static` là tham số kiểu **mới của phương thức**, che khuất (shadow) `T` của lớp ở trong phương thức. Nên dùng tên `E` để tránh hiểu sai phạm vi:

```java
class Container<T> {
    // ...
    public static <E> Container<E> from(E value) {
        return new Container<>(value);
    }
}
```

Tóm lại, **phương thức static trong lớp generic vẫn có thể là generic method**; nó phải tự khai báo các biến kiểu mà nó cần dùng.

## 4. Phương thức instance của lớp generic

Một lớp generic có thể chứa **hai kiểu phương thức instance** khác nhau.

### 4.1. Dùng trực tiếp tham số kiểu cấp lớp

```java
class Repository<T> {
    private T item;

    public void save(T item) {
        this.item = item;
    }

    public T find() {
        return item;
    }
}
```

`save(T)` và `find()` sử dụng `T` của `Repository<T>`. Với `Repository<String>`, compiler cho phép `save("abc")` và từ chối `save(123)`.

```java
Repository<String> repo = new Repository<>();
repo.save("Java");
String result = repo.find();

// repo.save(123); // Lỗi biên dịch: Integer không phải String
```

Đây là cơ chế an toàn kiểu chủ đạo của generic class. Không cần viết `public <T> T find()`, vì cách viết đó khai báo **một `T` mới**, không còn là kiểu của lớp.

### 4.2. Khai báo thêm tham số kiểu cấp phương thức

Một phương thức instance cũng có thể đưa ra kiểu mới, thường dùng cho kiểu kết quả sau chuyển đổi:

```java
import java.util.function.Function;

class ValueBox<T> {
    private final T value;

    ValueBox(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }

    public <R> ValueBox<R> map(Function<? super T, ? extends R> converter) {
        return new ValueBox<>(converter.apply(value));
    }
}
```

Cách gọi trên Java 8+:

```java
ValueBox<String> word = new ValueBox<>("generics");
ValueBox<Integer> length = word.map(String::length);

System.out.println(word.get());    // generics
System.out.println(length.get());  // 8
```

- `T` của đối tượng `word` là `String`.
- `<R>` được khai báo **riêng ở `map`**; với `String::length`, `R` được suy luận thành `Integer` (kết quả primitive `int` được boxing khi cần).
- `Function<? super T, ? extends R>` cho phép hàm nhận `T` hoặc một kiểu cha của `T` và trả về `R` hoặc kiểu con của `R`. Đây là cách viết linh hoạt vẫn hữu ích trong API hiện đại.

**Phân biệt phạm vi:** `T` không được khai báo lại trong `map`; `R` không tồn tại ngoài phương thức `map`. Khi chuyển đổi từ `ValueBox<String>` sang `ValueBox<Integer>`, kiểu `T` của hộp ban đầu không thay đổi.

## 5. Ví dụ hoàn chỉnh: cùng một lớp có static generic và instance generic

Ví dụ dưới đây biên dịch trên **Java 17+**. Các phần generic/enum/boxing là nền tảng từ Java 5; phần `Function` và method reference là tiện ích từ Java 8.

```java
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;

public class GenericMethodDemo {

    public static final class Box<T> {
        private T value;

        private Box(T value) {
            this.value = value;
        }

        // Static generic: E thuộc về mỗi lần gọi Box.of(...)
        public static <E> Box<E> of(E value) {
            return new Box<>(value);
        }

        // Instance method: dùng T thuộc về Box<T>
        public T get() {
            return value;
        }

        public void set(T value) {
            this.value = value;
        }

        // Instance generic: R được suy luận cho mỗi lời gọi map(...)
        public <R> Box<R> map(Function<? super T, ? extends R> fn) {
            return Box.of(fn.apply(value));
        }

        // Static generic có ràng buộc: chỉ nhận kiểu so sánh được
        public static <E extends Comparable<? super E>>
        E max(List<? extends E> items) {
            if (items.isEmpty()) {
                throw new IllegalArgumentException("items must not be empty");
            }
            E best = items.get(0);
            for (E current : items) {
                if (current.compareTo(best) > 0) {
                    best = current;
                }
            }
            return best;
        }
    }

    public static void main(String[] args) {
        Box<String> title = Box.of("Java");
        Box<Integer> titleLength = title.map(String::length);
        title.set("Generics");

        System.out.println(title.get());        // Generics
        System.out.println(titleLength.get());  // 4

        Integer biggest = Box.max(Arrays.asList(3, 9, 5));
        System.out.println(biggest);             // 9

        Box<String> nullable = Box.<String>of(null);
        System.out.println(nullable.get() == null); // true
    }
}
```

Lưu file dưới tên `GenericMethodDemo.java`, sau đó chạy:

```sh
javac --release 17 -Xlint:unchecked,rawtypes GenericMethodDemo.java
java GenericMethodDemo
```

Đầu ra kỳ vọng:

```text
Generics
4
9
true
```

Giải thích từng trường hợp:

1. `Box.of("Java")` là **static generic method**: `E = String`, trả về `Box<String>`.
2. `title.get()` và `title.set(...)` dùng **tham số kiểu cấp lớp** `T = String`, không có `<...>` khai báo ở cấp phương thức.
3. `title.map(String::length)` dùng **cả hai cấp kiểu**: `T = String` từ `title`; `R = Integer` do suy luận kiểu của lời gọi `map`.
4. `Box.max(Arrays.asList(3, 9, 5))` là **static generic method có bound**: `E = Integer` và `Integer` triển khai `Comparable<Integer>`.
5. `Box.<String>of(null)` **chỉ rõ type argument**. Nếu không có ngữ cảnh kiểu đủ rõ, việc truyền `null` có thể khiến trình biên dịch suy luận kiểu rộng hơn mong muốn; type witness giúp biểu đạt ý định.

Trong ứng dụng thực tế, cần quyết định hợp đồng xử lý `null`: ví dụ `max` trên chỉ kiểm tra danh sách rỗng, **không hỗ trợ phần tử `null`**, vì so sánh `current.compareTo(...)` có thể ném `NullPointerException`.

## 6. Ràng buộc kiểu của phương thức: `extends`

Generic method thường cần một khả năng cụ thể của tham số kiểu. Không thể gọi tùy ý `compareTo` trên `T` nếu chưa khai báo ràng buộc.

Ví dụ:

```java
public static <T extends Comparable<? super T>> T larger(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

- `T extends ...` là **upper bound**: `T` phải là kiểu đáp ứng giao diện được yêu cầu.
- `Comparable<? super T>` chấp nhận trường hợp kiểu `T` so sánh thông qua một kiểu cha, linh hoạt hơn `Comparable<T>` trong API dùng kế thừa.
- Trình biên dịch chỉ cho phép gọi `compareTo` vì bound chứng minh phương thức đó tồn tại.

Ví dụ:

```java
Integer n = larger(10, 20); // 20
String word = larger("A", "B"); // B

// larger(new Object(), new Object());
// Không hợp lệ: Object không thỏa Comparable<? super Object>.
```

Có thể khai báo nhiều bound:

```java
interface Named {
    String name();
}

public static <T extends Number & Comparable<T>>
T chooseGreater(T first, T second) {
    return first.compareTo(second) >= 0 ? first : second;
}
```

Ở ví dụ này, chỉ dùng `Number` và `Comparable<T>`; nếu dùng dấu `&` với nhiều bound thì **bound là lớp** (nếu có) phải đứng đầu, các bound còn lại là interface. `Named` phía trên minh họa một giao diện nghiệp vụ có thể bổ sung vào một generic bound trong dự án, chẳng hạn `<T extends Number & Comparable<T> & Named>` khi kiểu thực sự cần đáp ứng cả ba. Đừng gắn ràng buộc thừa nếu phương thức không sử dụng khả năng đó.

Bound của phương thức **độc lập** bound của lớp. Ví dụ `class Catalog<T extends Entity>` vẫn có thể khai báo `public static <N extends Number> N normalize(N n)` mà không dùng tham số `T` của lớp.

## 7. Type inference và explicit type argument

Với Java hiện đại, trình biên dịch suy luận kiểu dựa trên **đối số, đối tượng nhận lời gọi, ràng buộc và đôi khi cả ngữ cảnh kiểu đích**. Khả năng suy luận đã được cải thiện qua các phiên bản Java sau Java 5, nhưng nguyên tắc phạm vi generic method vẫn giữ nguyên.

```java
static <T> T firstOrFallback(T first, T fallback) {
    return first != null ? first : fallback;
}

String label = firstOrFallback("ready", "pending");
Number metric = firstOrFallback(10, 2.5);
```

Trong ví dụ thứ hai, `Integer` và `Double` đều là kiểu con của `Number`; kiểu đích `Number` là hợp lệ. **Không nên khẳng định trình biên dịch luôn chọn một kiểu cụ thể duy nhất chỉ từ hai đối số**: kết quả suy luận còn phụ thuộc ngữ cảnh và bound.

Khi cần cố định kiểu:

```java
Number metric = GenericMethodDemo.Box.<Number>of(10).get();
```

Cú pháp lời gọi static generic là `TênLớp.<Kiểu>tênPhươngThức(...)`. Lưu ý cách viết trên hợp lệ vì `Box.of` nhận `Number` làm `E` dù đối số `10` có kiểu primitive `int`, được boxing thành `Integer`.

### Một lỗi về type inference thường gặp

```java
import java.util.Collections;
import java.util.List;

List<String> words = Collections.emptyList();       // Suy luận String
List<String> words2 = Collections.<String>emptyList(); // Chỉ rõ String
```

`Collections.emptyList()` là **static generic method** trong thư viện chuẩn (có từ Java 5 và vẫn dùng tốt). Giá trị trả về bất biến và rỗng; type argument có thể được suy luận từ vế trái.

Phương thức `Collections.emptyList()` dùng chung một cách an toàn mà không tạo danh sách mới cho mỗi kiểu tham số: generics chủ yếu cung cấp **kiểm tra kiểu ở thời điểm biên dịch**, không tạo `List<String>` hay `List<Integer>` thành những lớp runtime khác nhau.

## 8. Khi nào dùng `<T>`, khi nào dùng wildcard?

Một phương thức chỉ cần **đọc** phần tử mà không yêu cầu liên kết kiểu giữa nhiều vị trí thường không cần khai báo `<T>`.

Ví dụ:

```java
public static void printAll(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

`List<?>` đủ diễn đạt “danh sách chứa phần tử của kiểu nào đó”. Thêm `<T>` như `static <T> void printAll(List<T> values)` không mang lại quan hệ kiểu cần thiết trong trường hợp này.

Trái lại, khi cần đảm bảo **kiểu phần tử của nguồn tương thích kiểu đích**, generic method có ích:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class ListCopies {
    public static <T> void appendAll(
            List<? super T> destination,
            List<? extends T> source) {
        destination.addAll(source);
    }

    public static void main(String[] args) {
        List<Integer> source = Arrays.asList(1, 2, 3);
        List<Number> destination = new ArrayList<>();

        appendAll(destination, source);
        System.out.println(destination); // [1, 2, 3]
    }
}
```

Đọc theo quy tắc thường gọi là **PECS (Producer Extends, Consumer Super)**:

- `List<? extends T> source`: **nguồn cung cấp** các phần tử có thể đọc như `T`.
- `List<? super T> destination`: **đích nhận** có thể thêm các giá trị thuộc `T`.
- `<T>` liên kết hai vị trí: nguồn và đích phải tương thích về kiểu phần tử.

Nhờ đó, ta có thể sao chép từ `List<Integer>` sang `List<Number>`. Không thể xem `List<Integer>` là một `List<Number>` vì generic trong Java **invariant**; wildcard giúp mô tả quan hệ sử dụng dữ liệu một cách an toàn.

Đối chiếu nhanh:

| Nhu cầu | Lựa chọn thường phù hợp |
| --- | --- |
| Phương thức đọc phần tử rồi xử lý như `Object` | `List<?>` |
| Phương thức đọc phần tử cần API của kiểu cha `Number` | `List<? extends Number>` |
| Phương thức thêm các `Integer` vào danh sách do bên ngoài quản lý | `List<? super Integer>` |
| Giữ quan hệ giữa kiểu nguồn, kiểu đích hoặc kiểu trả về | `<T>` và wildcard thích hợp |
| Đổi từ một `T` sang một `R` ở instance generic class | `<R>` cùng `Function<? super T, ? extends R>` |

**Tránh generic chỉ để trang trí.** Một tham số kiểu có ý nghĩa khi nó mô tả một quan hệ kiểu hoặc ràng buộc mà trình biên dịch cần kiểm tra.

## 9. Phương thức generic với varargs

Varargs (tham số số lượng biến đổi) được đưa vào từ Java 5 và thường kết hợp với generic method:

```java
public static <T> java.util.List<T> listOf(T... elements) {
    java.util.List<T> result = new java.util.ArrayList<>();
    for (T element : elements) {
        result.add(element);
    }
    return result;
}
```

Tuy nhiên, `T...` tương đương với việc nhận một mảng `T[]` trong quá trình xử lý. Vì generic type thường bị **type erasure**, một số cách kết hợp generic với mảng/varargs có thể dẫn đến **heap pollution** và cảnh báo biên dịch.

Với phương thức thật sự an toàn, có thể dùng `@SafeVarargs` để xác nhận không thực hiện thao tác nguy hiểm trên mảng varargs:

```java
import java.util.ArrayList;
import java.util.List;

public class Combine {
    @SafeVarargs
    public static <T> List<T> combine(List<? extends T>... parts) {
        List<T> result = new ArrayList<>();
        for (List<? extends T> part : parts) {
            result.addAll(part);
        }
        return result;
    }
}
```

Khai báo này chỉ đọc từng danh sách và thêm phần tử vào một `ArrayList<T>` mới; nó không ghi một phần tử sai kiểu vào mảng varargs và không làm lộ mảng đó.

**Ghi nhớ:**

- `@SafeVarargs` có từ **Java 7** và vẫn hữu ích; áp dụng cho constructor, phương thức `static`, phương thức `final` và từ **Java 9** còn áp dụng cho phương thức instance `private`.
- Chỉ đặt annotation sau khi đã kiểm tra tính an toàn; annotation là **cam kết của người viết API**, không làm mọi thao tác với generic array trở nên an toàn.
- Tránh tạo generic array như `new T[10]`; lệnh này không hợp lệ vì `T` thường không có thông tin kiểu đầy đủ tại runtime.

Nếu API không cần varargs, nhận `Collection<? extends T>` hoặc `List<? extends T>` thường giảm các rủi ro liên quan mảng.

## 10. Những lỗi thường gặp và cách sửa

### Lỗi 1 — Quên khai báo tham số kiểu cấp phương thức

```java
class Util {
    // SAI: T chưa được khai báo
    // public static T echo(T value) { return value; }

    // ĐÚNG:
    public static <T> T echo(T value) {
        return value;
    }
}
```

Khi compiler báo `cannot find symbol: T` hoặc “non-static type variable T cannot be referenced from a static context”, hãy kiểm tra **`T` thuộc về lớp hay phương thức**.

### Lỗi 2 — Vô tình khai báo lại `<T>` trong instance method

```java
class Bag<T> {
    private T value;

    // ĐÚNG: dùng kiểu T của Bag<T>
    public void put(T value) {
        this.value = value;
    }

    // Dễ hiểu nhầm: <T> bên dưới là kiểu MỚI của phương thức
    public <T> T repeat(T input) {
        return input;
    }
}
```

`repeat(...)` là generic method độc lập; không ép đối số phải tương thích với kiểu của `Bag<T>`. Cách viết này hợp lệ nhưng tên `T` gây nhầm lẫn. Nếu muốn một kiểu độc lập, nên đổi thành `<U> U repeat(U input)`. Nếu muốn bắt buộc dùng kiểu của túi, chỉ viết `T repeat(T input)` và **bỏ** `<T>` ở đầu.

### Lỗi 3 — Cho rằng generic cho phép overload chỉ khác type argument

```java
class OverloadMistake {
    // Không thể cùng khai báo hai phương thức bên dưới:
    // static void print(List<String> a) {}
    // static void print(List<Integer> a) {}
}
```

Hai chữ ký trên có **cùng erasure** về `print(List)`. Trình biên dịch không thể phân biệt chúng như hai overload hợp lệ. Giải pháp là dùng một generic method, tên phương thức khác nhau hoặc tham số thật sự khác nhau theo ngữ nghĩa nghiệp vụ.

### Lỗi 4 — Dùng raw type khiến mất kiểm tra kiểu

```java
Box raw = Box.of("text"); // Raw type: nên tránh trong code mới
```

Ở code dùng kiểu generic, khai báo `Box<String>` hoặc `Box<?>` tùy nhu cầu. Dùng raw type có thể sinh cảnh báo `rawtypes`, `unchecked` và lỗi runtime khó phát hiện sớm. Kiểm tra bằng:

```sh
javac --release 17 -Xlint:rawtypes,unchecked GenericMethodDemo.java
```

### Lỗi 5 — Nhầm tính generic ở compile time với giữ đầy đủ kiểu runtime

```java
Box<String> words = Box.of("a");
Box<Integer> counts = Box.of(1);

System.out.println(words.getClass() == counts.getClass()); // true
```

Java thường triển khai generics bằng **type erasure**. Vì vậy, `Box<String>` và `Box<Integer>` dùng cùng class runtime. Đừng kỳ vọng có thể phân biệt chúng bằng `instanceof Box<String>` (cú pháp này không hợp lệ cho kiểm tra kiểu tham số cụ thể tại runtime). Khi cần biết kiểu trong xử lý runtime, phải thiết kế API mang theo thông tin kiểu một cách tường minh, chẳng hạn `Class<T>` nếu phù hợp.

> Lưu ý: ví dụ `Box` này nói về cùng **lớp runtime** của hai instance. Nó không có nghĩa compiler bỏ qua kiểm tra generic; kiểm tra kiểu vẫn được thực hiện ở nơi ngôn ngữ có thể đảm bảo.

### Lỗi 6 — Quá ràng buộc generic method

```java
// Không cần generic nếu chỉ tính tổng các Number:
public static double total(List<? extends Number> values) {
    double sum = 0.0;
    for (Number value : values) {
        sum += value.doubleValue();
    }
    return sum;
}
```

Viết `<T extends Number>` cũng có thể hợp lệ, nhưng không cung cấp thêm lợi ích nếu phương thức **không cần bảo toàn kiểu `T` ở vị trí khác**. API đơn giản thường dễ đọc và dễ dùng hơn.

## 11. Checklist khi thiết kế API generic

Trước khi công bố hoặc thay đổi một phương thức, hãy tự kiểm tra:

1. Phương thức có phụ thuộc **trạng thái của đối tượng** hay không? Nếu có, thường là instance method; nếu không, cân nhắc `static`.
2. Kiểu cần dùng đã được khai báo ở **lớp generic** chưa? Nếu là instance method, ưu tiên dùng lại đúng kiểu đó.
3. Phương thức có cần một kiểu **độc lập theo mỗi lời gọi** không? Khi đó khai báo `<T>`, `<R>` hoặc `<K, V>` trước kiểu trả về.
4. Nếu khai báo `<T>`, nó có tạo liên hệ hữu ích giữa **đầu vào, đầu ra hoặc nhiều tham số** không? Nếu không, xem xét wildcard.
5. Nếu cần gọi API cụ thể trên `T`, đã khai báo **bound** phù hợp chưa?
6. Nếu có `T...` hay `List<T>...`, đã đánh giá heap pollution và điều kiện dùng `@SafeVarargs` chưa?
7. Đã biên dịch với `--release` đúng phiên bản Java tối thiểu và bật các cảnh báo generic chưa?

## 12. Bài tập thực hành

### Bài 1 — Nhận diện phạm vi kiểu

Cho khai báo:

```java
class Pair<A, B> {
    A first;
    B second;

    public A left() { return first; }

    public <R> R convert(java.util.function.Function<? super B, ? extends R> f) {
        return f.apply(second);
    }

    public static <X, Y> Pair<X, Y> of(X left, Y right) {
        Pair<X, Y> result = new Pair<>();
        result.first = left;
        result.second = right;
        return result;
    }
}
```

Hãy trả lời: `A` và `B` được khai báo ở đâu? `R` ở đâu? Tại sao `of(...)` khai báo `<X, Y>`? Với `Pair<String, Integer> pair = Pair.of("total", 42);`, kiểu của `pair.convert(Object::toString)` được suy luận thành gì?

**Đáp án gợi ý:** `A` và `B` là kiểu cấp lớp; `R` là kiểu cấp phương thức instance; `X` và `Y` là kiểu cấp static method; `Object::toString` trả về `String` nên `R = String`.

### Bài 2 — Viết generic method dùng chung

Viết `public static <T> T requireNonNull(T value, String message)`, trả lại cùng đối tượng nếu không `null`, còn nếu `null` thì ném `NullPointerException` kèm `message`.

**Đáp án tham khảo:**

```java
public static <T> T requireNonNull(T value, String message) {
    if (value == null) {
        throw new NullPointerException(message);
    }
    return value;
}
```

Thực tế Java đã có `java.util.Objects.requireNonNull(...)`, nên có thể **dùng API chuẩn** thay vì tự viết. Mục đích bài tập là luyện khai báo generic method và liên kết giữa kiểu đầu vào/đầu ra.

### Bài 3 — Chọn chữ ký linh hoạt

Cho yêu cầu “thêm các phần tử từ `List<Integer>` vào `List<Number>`”. Hãy giải thích vì sao `void append(List<Number> dst, List<Number> src)` không chấp nhận `List<Integer>`. Sau đó viết lại theo mẫu `<T> void append(List<? super T> dst, List<? extends T> src)`.

**Tiêu chí tự đánh giá:** chữ ký phải biên dịch cho `append(numberList, integerList)`; không cần cast và không dùng raw type.

## 13. Tài liệu tra cứu chính thức

- [Java Language Specification — Java SE 25, §8.4.4 Generic Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4): khai báo tham số kiểu cấp phương thức, phạm vi và bound.
- [Java Language Specification — Java SE 25, §8.1.2 Generic Classes and Type Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.2): tham số kiểu của lớp, các ràng buộc về thành viên trong ngữ cảnh static.
- [Java Language Specification — Java SE 25, §18 Type Inference](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html): nền tảng của suy luận kiểu trong lời gọi phương thức.
- [Java Language Specification — Java SE 25, §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): giải thích vì sao generic không tạo các lớp runtime riêng theo từng type argument.
- [Java SE 25 API Documentation — `Collections.emptyList()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#emptyList()): ví dụ static generic method trong thư viện chuẩn.
- [Java SE 25 API Documentation — `@SafeVarargs`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/SafeVarargs.html): phạm vi sử dụng annotation và cam kết an toàn của tác giả API.
- [Java SE 25 API Documentation — `Function<T,R>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Function.html): kiểu hàm dùng để thiết kế instance generic method chuyển đổi dữ liệu.

Khi áp dụng cho dự án thực tế, thay tài liệu Java SE 25 bằng **phiên bản JDK mục tiêu** của ứng dụng và kiểm tra từng API/thành viên theo phiên bản đó. Các quy tắc cốt lõi về generic method, static method, phạm vi tham số kiểu và type erasure vẫn có giá trị trong Java hiện đại.
