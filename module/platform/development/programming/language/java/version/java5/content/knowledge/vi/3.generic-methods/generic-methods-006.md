# Giới hạn trên bằng `extends` cho tham số kiểu

> **Chương:** Phương thức generic · **Module:** `JAVA_VERSION_JAVA5`  
> **Chủ đề:** Dùng **upper bound** để quy định những kiểu được phép truyền cho tham số kiểu của phương thức, từ đó viết thuật toán dùng chung mà vẫn gọi được những hành vi bắt buộc của dữ liệu. Đây là cơ chế cốt lõi xuất hiện từ Java 5, vẫn thiết thực trong Java hiện đại. Các ví dụ chỉ dùng các ý tưởng và API còn phù hợp hiện nay; cú pháp hoặc API đến từ phiên bản mới hơn được ghi chú rõ khi xuất hiện.

## 1. Học xong bài này, bạn cần làm được gì?

- Đọc đúng cú pháp `<T extends Bound>` trong **khai báo phương thức**, phân biệt `T` với `Bound` và kiểu thực tế được truyền vào.
- Hiểu vì sao bound cho phép gọi phương thức của `Number`, `CharSequence` hoặc `Comparable` trên biến có kiểu `T`.
- Phân biệt **giới hạn trên của type parameter** với **wildcard có giới hạn trên** `? extends Bound`.
- Biết đặt **nhiều bound** bằng dấu `&` và dùng `Comparable<? super T>` trong API tổng quát.
- Hiểu cách compiler suy luận kiểu, cách kiểu trả về giữ được thông tin kiểu và những giới hạn do **type erasure**.
- Chọn chữ ký vừa an toàn vừa dễ sử dụng trong tình huống thực tế.

Ví dụ trung tâm:

```java
public static <T extends Number> double sum(List<T> numbers) {
    double result = 0.0;
    for (T number : numbers) {
        result += number.doubleValue();
    }
    return result;
}
```

Trong chữ ký này, trình biên dịch biết mọi `T` được phép đều là một subtype của `Number`, nên `number.doubleValue()` hợp lệ. Nếu không có `extends Number`, compiler chỉ biết những thành viên chung của `Object` và không cho gọi `doubleValue()`.

## 2. Từ generic method thông thường đến phương thức có upper bound

### 2.1. Generic method không có bound tường minh

```java
public static <T> T identity(T value) {
    return value;
}
```

`<T>` là **khai báo tham số kiểu của riêng phương thức**, đặt **trước kiểu trả về** `T`. Phương thức trên chấp nhận nhiều kiểu tham chiếu và trả về cùng kiểu đã suy luận:

```java
String name = identity("Java");
Integer count = identity(5);
```

Một tham số kiểu không giới hạn tường minh có giới hạn trên ngầm định là `Object`. Vì vậy, trong thân phương thức, compiler chỉ bảo đảm các thành viên có thể gọi trên `Object`:

```java
public static <T> int lengthOf(T value) {
    // return value.length(); // LỖI BIÊN DỊCH: Object không có length()
    return value.toString().length();
}
```

Đoạn minh họa này cần `value != null` để tránh `NullPointerException` khi chạy. Điều quan trọng là `length()` không được bảo đảm với mọi kiểu `T`.

### 2.2. Thêm giới hạn trên

Nếu thuật toán thực sự cần `length()` của chuỗi hoặc đối tượng kiểu chuỗi, khai báo:

```java
public static <T extends CharSequence> int lengthOf(T value) {
    return value.length();
}
```

`CharSequence` là một **interface**. Một `T` hợp lệ phải là subtype của `CharSequence`, nên compiler cho phép gọi `length()`:

```java
int a = lengthOf("Java");                   // String, a = 4
int b = lengthOf(new StringBuilder("Hi"));  // StringBuilder, b = 2

// lengthOf(42); // LỖI BIÊN DỊCH: Integer không là CharSequence
```

Ở đây, **`extends` được dùng cho cả class lẫn interface** trong cú pháp generic bound. Không viết `<T implements CharSequence>`.

### 2.3. Ba thành phần của cú pháp

```text
<T extends Number>  double  sum(List<T> values)
 |    |     |        |           |
 |    |     |        |           +-- Kiểu tham số sử dụng T
 |    |     |        +-------------- Kiểu trả về của phương thức
 |    |     +----------------------- Upper bound
 |    +----------------------------- Từ khóa giới hạn kiểu
 +---------------------------------- T là type parameter của phương thức
```

| Thành phần | Vai trò |
| --- | --- |
| `T` trong `<T extends Number>` | Tham số kiểu, sẽ được suy luận hoặc truyền tường minh tại lời gọi |
| `Number` | Giới hạn trên: `T` phải là `Number` hoặc một subtype của `Number` |
| `List<T>` | Tham số phương thức dùng cùng `T` để giữ mối quan hệ kiểu |
| `double` | Kiểu kết quả; không bắt buộc bản thân kiểu trả về phải là `T` |

`extends Number` nói về **quan hệ subtype**, không phải khoảng giới hạn giá trị số. Nó không bảo đảm một số dương, số nhỏ hơn 100 hoặc kết quả tính toán chính xác tuyệt đối.

## 3. Ví dụ đầu tiên: tính tổng trên các kiểu `Number`

Một phương thức không có bound khó gọi được API số học trên giá trị generic:

```java
// Ví dụ không biên dịch:
static <T> double sumWrong(List<T> values) {
    double sum = 0;
    for (T value : values) {
        // sum += value.doubleValue(); // Không biết T có doubleValue()
    }
    return sum;
}
```

Bổ sung `extends Number`:

```java
import java.util.List;

public final class NumberUtils {
    private NumberUtils() {}

    public static <T extends Number> double sum(List<T> values) {
        double total = 0.0;
        for (T value : values) {
            total += value.doubleValue();
        }
        return total;
    }
}
```

Các lời gọi hợp lệ:

```java
double a = NumberUtils.sum(List.of(3, 5, 8));       // 16.0
double b = NumberUtils.sum(List.of(1.5, 2.25));      // 3.75
double c = NumberUtils.sum(List.of(10L, 20L));       // 30.0

// NumberUtils.sum(List.of("3", "5")); // LỖI BIÊN DỊCH
```

`List.of` có từ Java 9; upper bound của generic method có từ Java 5. Các kiểu `Integer`, `Double` và `Long` là các subtype của `Number`, còn `String` không đáp ứng điều kiện.

**Giới hạn quan trọng:** Chuyển `Number` sang `double` là một lựa chọn của thuật toán, có thể làm mất độ chính xác với một số giá trị lớn hoặc số thập phân yêu cầu độ chính xác cao. Với tính toán tiền tệ, thường cần `BigDecimal` và quy tắc làm tròn được định nghĩa riêng. Bound `Number` **không** tự cấp phép các toán tử như `value1 + value2` cho `T`; Java không hỗ trợ cộng trực tiếp hai biến generic chỉ vì chúng cùng `extends Number`.

## 4. Giới hạn kiểu giúp giữ đúng kiểu trả về

Upper bound còn hữu ích khi phương thức phải **trả về chính loại dữ liệu đầu vào**, không phải một kiểu cha rộng hơn.

```java
public static <T extends Number> T first(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được rỗng");
    }
    return values.get(0);
}
```

`T` ở kiểu trả về và ở `List<T>` liên kết với nhau:

```java
Integer firstCount = first(List.of(3, 7, 9));
Double firstRate = first(List.of(0.5, 0.8));

// String invalid = first(List.of(1, 2)); // LỖI BIÊN DỊCH
```

So với cách trả về `Number`:

```java
public static Number firstAsNumber(List<? extends Number> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được rỗng");
    }
    return values.get(0);
}
```

Cả hai cách đều có thể dùng đúng. Nhưng `first(...)` trả về kiểu cụ thể (`Integer`, `Double`), còn `firstAsNumber(...)` chỉ hứa trả `Number`. **Hãy giữ `T` khi quan hệ kiểu giữa tham số và kết quả là một phần hữu ích của hợp đồng API.**

Đặt `<T extends ...>` trước **kiểu trả về**:

```java
static <T extends Number> T first(List<T> values) { /* ... */ }

// static T <T extends Number> first(List<T> values) { /* ... */ }
// SAI CÚ PHÁP: khai báo type parameter đặt sai vị trí.
```

Trong `static` generic method, thứ tự là `static <T extends ...> ReturnType name(...)`. Một phương thức generic `static` có type parameter riêng, độc lập với type parameter của lớp bao ngoài.

## 5. Một hoặc nhiều giới hạn trên bằng `&`

Đôi khi thuật toán cần nhiều khả năng cùng lúc. Ví dụ muốn một giá trị vừa là số (`Number`), vừa so sánh được (`Comparable`):

```java
public static <T extends Number & Comparable<T>> T larger(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

`<T extends Number & Comparable<T>>` nghĩa là **T phải thỏa cả hai điều kiện**:

- T là subtype của lớp `Number`.
- T đồng thời thực hiện hợp đồng `Comparable<T>`.

`Integer` và `BigDecimal` đáp ứng hai điều kiện; `AtomicInteger` (mặc dù kế thừa `Number`) không triển khai `Comparable<AtomicInteger>`, nên không phù hợp.

```java
Integer x = larger(8, 12);     // 12
Double y = larger(2.0, 3.5);   // 3.5

// larger(new AtomicInteger(1), new AtomicInteger(2));
// LỖI BIÊN DỊCH: AtomicInteger không đáp ứng Comparable<AtomicInteger>
```

### 5.1. Quy tắc thứ tự bound

Cú pháp một phương thức generic có nhiều bound:

```java
static <T extends SomeClass & FirstInterface & SecondInterface>
T process(T value) {
    return value;
}
```

Quy tắc:

1. Có tối đa **một class** là bound tường minh và **nếu có** phải đứng đầu danh sách.
2. Có thể có nhiều interface bounds, nối bằng `&`.
3. Các bound phải tạo thành tổ hợp hợp lệ, không mâu thuẫn về hợp đồng kiểu.
4. **Không** được viết `T extends SomeClass, FirstInterface` trong khai báo giới hạn; dấu phẩy dùng để tách **các tham số kiểu**, còn `&` dùng để ghép **các bound** của cùng một tham số kiểu.

Ví dụ chỉ gồm các interface:

```java
public static <T extends CharSequence & Comparable<T>>
T laterLexicographically(T first, T second) {
    return first.compareTo(second) >= 0 ? first : second;
}

String result = laterLexicographically("Alpha", "Beta"); // "Beta"
```

`String` triển khai `CharSequence` và `Comparable<String>`; một kiểu chỉ triển khai một trong hai interface sẽ không thỏa ràng buộc.

### 5.2. Nhiều tham số kiểu, mỗi tham số có bound riêng

```java
public static <K extends CharSequence, V extends Number>
String formatPair(K key, V value) {
    return key + "=" + value;
}
```

Dấu phẩy tách khai báo hai type parameters `K` và `V`, lần lượt có bound `CharSequence` và `Number`:

```java
String entry = formatPair(new StringBuilder("attempts"), 3);
// "attempts=3"

// formatPair(99, "three"); // LỖI: cả hai đối số đều vi phạm bound
```

Một tham số kiểu có thể được khai báo bằng nhiều bound (`T extends A & B`), và một phương thức có thể có nhiều tham số kiểu (`<K extends A, V extends B>`). Hai kỹ thuật này phục vụ mục đích khác nhau.

## 6. Bound `Comparable<? super T>` và cách viết API tổng quát hơn

Để tìm giá trị lớn nhất trong danh sách, cần khả năng so sánh:

```java
public static <T extends Comparable<T>> T max(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được rỗng");
    }

    T best = values.get(0);
    for (T value : values) {
        if (value.compareTo(best) > 0) {
            best = value;
        }
    }
    return best;
}
```

Phiên bản này làm việc được với `Integer` hoặc `String`:

```java
Integer highest = max(List.of(5, 10, 8));     // 10
String last = max(List.of("An", "Bình"));      // Theo compareTo của String
```

Nhưng `Comparable<T>` đôi khi **quá chặt**: một lớp con có thể thừa hưởng cơ chế so sánh theo kiểu cha. Chẳng hạn:

```java
class BaseRank implements Comparable<BaseRank> {
    final int rank;

    BaseRank(int rank) {
        this.rank = rank;
    }

    @Override
    public int compareTo(BaseRank other) {
        return Integer.compare(rank, other.rank);
    }
}

class RankedItem extends BaseRank {
    RankedItem(int rank) {
        super(rank);
    }
}
```

`RankedItem` là `Comparable<BaseRank>` qua kế thừa; nó không phải `Comparable<RankedItem>` theo nghĩa tham số kiểu chính xác. Vì vậy, phiên bản linh hoạt hơn dùng **`Comparable<? super T>`**:

```java
public static <T extends Comparable<? super T>> T maxFlexible(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được rỗng");
    }

    T best = values.get(0);
    for (T value : values) {
        if (value.compareTo(best) > 0) {
            best = value;
        }
    }
    return best;
}

RankedItem selected = maxFlexible(List.of(
    new RankedItem(5), new RankedItem(9)
));
```

**Phân tích chính xác hai loại bound đang xuất hiện:**

- `T extends Comparable<? super T>` là **giới hạn trên của tham số kiểu T**: `T` phải triển khai hoặc kế thừa hợp đồng so sánh thích hợp.
- `? super T` nằm **bên trong đối số kiểu của `Comparable`**, cho phép một kiểu so sánh với `T` hoặc kiểu cha của `T`.
- `? super T` không biến `T` thành “tham số kiểu có giới hạn dưới”. Java **không có** cú pháp khai báo type parameter kiểu `<T super Number>`.

Đối với các tiện ích so sánh, `Comparable<? super T>` thường cho khả năng tái sử dụng tốt hơn `Comparable<T>` mà vẫn an toàn kiểu. Tuy nhiên, nếu domain cần thứ tự khác với `compareTo` tự nhiên, nên cân nhắc nhận thêm một `Comparator<? super T>`:

```java
public static <T> T maxBy(
        List<T> values,
        java.util.Comparator<? super T> comparator) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được rỗng");
    }

    T best = values.get(0);
    for (T value : values) {
        if (comparator.compare(value, best) > 0) {
            best = value;
        }
    }
    return best;
}
```

Phiên bản dùng `Comparator` không bắt buộc `T` phải triển khai `Comparable`, vì cách so sánh đã được truyền vào. Ví dụ `Comparator.comparingInt(String::length)` sử dụng method reference (Java 8+) để sắp theo độ dài chuỗi.

## 7. Suy luận kiểu: compiler chọn `T` như thế nào?

Trong phần lớn trường hợp, khi gọi generic method, Java có thể tự suy luận `T` từ các đối số và ngữ cảnh:

```java
static <T extends Number> T echo(T value) {
    return value;
}

Integer i = echo(12);       // T = Integer
Double d = echo(12.5);      // T = Double
Number n = echo(7L);        // T = Long, gán được cho Number

// String s = echo("hello"); // Không thể thỏa T extends Number
```

Cũng có thể chỉ định type argument tường minh bằng cú pháp `ClassName.<Type>method(...)`:

```java
Integer exact = GenericBoundsDemo.<Integer>echo(42);

// GenericBoundsDemo.<String>echo("42"); // LỖI: String không extends Number
```

Trong code thông thường, ưu tiên để compiler suy luận khi kết quả rõ ràng. Chỉ định tường minh hữu ích khi cần diễn giải tình huống suy luận hoặc giải quyết lời gọi khó hiểu.

### 7.1. Không suy luận `T` từ mọi giá trị theo “một kiểu giống nhau”

Giả sử:

```java
static <T extends Number> T choose(boolean flag, T left, T right) {
    return flag ? left : right;
}
```

Nếu truyền `Integer` và `Double`, compiler có thể tìm một kiểu chung thỏa bound cho `T`. Kiểu kết quả **không** mặc nhiên là `Integer` hoặc `Double` mà người gọi mong muốn:

```java
Number selected = choose(true, 10, 2.5);

// Integer wrong = choose(true, 10, 2.5);
// Không thể bảo đảm kết quả là Integer.
```

Việc suy luận type parameter dựa trên **toàn bộ ràng buộc của lời gọi** (kiểu đối số và cả ngữ cảnh cần thiết). Đừng suy đoán chính xác kiểu được compiler chọn trong trường hợp phức tạp nếu chưa đọc chữ ký và các ràng buộc.

### 7.2. Tham số kiểu chỉ tồn tại trong phạm vi được khai báo

```java
class Container<T> {
    private final T value;

    Container(T value) {
        this.value = value;
    }

    public T get() { // T ở đây thuộc lớp Container
        return value;
    }

    public <U extends Number> double doubleValueOf(U number) {
        return number.doubleValue(); // U riêng của phương thức
    }
}
```

`T` của lớp và `U` của phương thức là hai type parameter độc lập. `Container<String>` vẫn được gọi `doubleValueOf(12)` vì `U` không phụ thuộc vào `T`.

Với phương thức `static`, muốn dùng type parameter phải khai báo ở **chính phương thức** hoặc vị trí tĩnh phù hợp; không được tham chiếu trực tiếp `T` của lớp generic:

```java
class Holder<T> {
    // static T invalid(T value) { return value; }
    // SAI: static không dùng được T thuộc lớp.

    static <N extends Number> double twice(N value) {
        return value.doubleValue() * 2;
    }
}
```

## 8. Phân biệt `<T extends Number>` với `List<? extends Number>`

Hai cú pháp đều chứa từ `extends` nhưng ý nghĩa API khác nhau:

| Cú pháp | Đối tượng bị giới hạn | Điểm mạnh |
| --- | --- | --- |
| `<T extends Number>` | **Tham số kiểu có tên** `T` của phương thức | Liên kết kiểu nhiều tham số và kiểu trả về |
| `List<? extends Number>` | **Đối số kiểu wildcard** của `List` | Cho phép nhận danh sách chứa một subtype nào đó của `Number` mà không cần đặt tên kiểu đó |
| `<T extends Number> List<T>` | Vừa có `T` giới hạn, vừa dùng `T` trong kiểu danh sách | Giữ quan hệ kiểu cụ thể khi cần |

Đối với thuật toán **chỉ đọc** danh sách để tính tổng, chữ ký đơn giản hơn có thể là:

```java
public static double sum(List<? extends Number> numbers) {
    double total = 0;
    for (Number number : numbers) {
        total += number.doubleValue();
    }
    return total;
}
```

Vì không trả về `T` và không cần đồng nhất kiểu giữa các tham số, phương thức này không nhất thiết phải khai báo type parameter.

Ngược lại, nếu **kiểu trả về phụ thuộc kiểu danh sách đầu vào**, type parameter có tên thể hiện mối liên hệ rõ ràng:

```java
public static <T extends Number> T first(List<T> numbers) {
    if (numbers.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được rỗng");
    }
    return numbers.get(0);
}
```

Khi chỉ cần đọc `Number` từ danh sách, `? extends Number` tuân theo nguyên tắc **PECS** (*Producer Extends*). Trình biên dịch không cho phép tùy tiện `add` một `Number` cụ thể vào `List<? extends Number>` vì danh sách có thể thực tế là `List<Integer>` hoặc `List<Double>`:

```java
void inspect(List<? extends Number> numbers) {
    Number first = numbers.get(0);

    // numbers.add(3); // LỖI: không biết kiểu phần tử cụ thể
}
```

Cả `List<T>` với `T extends Number` lẫn `List<? extends Number>` đều **không** tự làm `List<Integer>` trở thành subtype của `List<Number>`. Generic types trong Java vẫn có tính **bất biến** (*invariance*).

## 9. Dùng upper bound để mô tả hợp đồng thuật toán

Upper bound là lời hứa về hành vi mà thuật toán cần. Chọn bound **đủ hẹp theo nghĩa khả năng bắt buộc**, không nhất thiết là lớp cha cụ thể nhất mà bạn đang có.

| Bài toán | Bound thường phù hợp | Vì sao |
| --- | --- | --- |
| Đo độ dài chuỗi hoặc đối tượng giống chuỗi | `T extends CharSequence` | Có `length()`, `charAt()` |
| Chuyển số thành giá trị double để thống kê xấp xỉ | `T extends Number` | Có `doubleValue()` |
| Chọn phần tử lớn nhất theo thứ tự tự nhiên | `T extends Comparable<? super T>` | Có `compareTo(...)` đủ tổng quát |
| Cần vừa là số vừa so sánh theo thứ tự tự nhiên | `T extends Number & Comparable<? super T>` | Buộc cả hai năng lực |
| So sánh theo quy tắc tùy chọn | Không cần bound của `T`; nhận `Comparator<? super T>` | Đưa thuật toán so sánh thành phụ thuộc bên ngoài |

Ví dụ API đo độ dài một phần tử bất kỳ tuân `CharSequence`:

```java
static <T extends CharSequence> boolean hasAtLeast(T value, int minLength) {
    return value.length() >= minLength;
}

boolean ok1 = hasAtLeast("generics", 5);
boolean ok2 = hasAtLeast(new StringBuilder("java"), 4);
```

Vì chỉ cần sử dụng `length()` và không cần bảo toàn `T` ở đầu ra, phiên bản `static boolean hasAtLeast(CharSequence value, int minLength)` cũng là một lựa chọn đơn giản và hợp lý. **Không cần dùng generic method cho mọi phương thức chấp nhận một interface.** Generic bound phát huy giá trị rõ nhất khi tham số kiểu xuất hiện nhiều chỗ và cần giữ quan hệ kiểu.

## 10. Kiểu trả về, tham số và ngoại lệ: bound không thay thế kiểm tra dữ liệu

Một bound bảo đảm **khả năng truy cập thành viên theo kiểu**, không bảo đảm mọi đối tượng đầu vào đều hợp lệ về nghiệp vụ:

```java
static <T extends Number> double average(List<T> values) {
    if (values == null || values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách không được null hoặc rỗng");
    }

    double total = 0.0;
    for (T value : values) {
        if (value == null) {
            throw new IllegalArgumentException("Danh sách chứa null");
        }
        total += value.doubleValue();
    }
    return total / values.size();
}
```

Những việc `<T extends Number>` **không** bảo đảm:

1. Danh sách không `null`, không rỗng hoặc không chứa phần tử `null`.
2. Kết quả số học không bị tràn, không có `NaN`/`Infinity` và đủ độ chính xác.
3. Các kiểu số đều có cùng hệ đơn vị (giây, mét, tiền tệ) hoặc cùng ngữ nghĩa nghiệp vụ.
4. Các thread có thể chia sẻ danh sách mà không cần đồng bộ thích hợp.

Ranh giới **kiểu** và ranh giới **giá trị/trạng thái** cần được xử lý riêng. Trong Java hiện đại, hãy cân nhắc thiết kế kiểu dữ liệu miền nghiệp vụ rõ ràng khi thuật toán không chỉ đơn thuần cần `Number`.

## 11. Type erasure ảnh hưởng thế nào đến upper bound?

Java generics chủ yếu kiểm tra kiểu lúc biên dịch, rồi áp dụng **type erasure**. Với tham số kiểu có bound là một class, erasure của `T` dùng bound đầu tiên đó (và nếu không có bound tường minh thì là `Object`).

Chẳng hạn:

```java
static <T extends Number> double asDouble(T value) {
    return value.doubleValue();
}
```

Về ý tưởng, mã thực thi có thể hiểu theo kiểu đã bị xóa:

```java
static double asDouble(Number value) {
    return value.doubleValue();
}
```

Đây chỉ là minh họa cho **kiểu sau erasure**, không phải đề nghị khai báo đồng thời cả hai phương thức. Nếu viết cả hai chữ ký cùng tên trong một lớp, chúng có thể bị trùng *erased signature* và gây lỗi biên dịch:

```java
class ErasureConflict {
    static <T extends Number> void print(T value) { }

    // static void print(Number value) { }
    // LỖI BIÊN DỊCH: name clash, cùng erasure với print(T).
}
```

Với nhiều bound, erasure dùng **bound đứng đầu**, nên thứ tự class bound là vấn đề có ý nghĩa trong hợp đồng ngôn ngữ.

Không thể kiểm tra `instanceof T` hoặc khởi tạo `new T()` chỉ vì đã viết `T extends Number`:

```java
static <T extends Number> boolean isNumber(T value) {
    return value instanceof Number; // Hợp lệ nhưng dư thừa (nếu value != null)
}

// Tạo new T() là KHÔNG HỢP LỆ, vì không biết constructor của T.
```

Nếu cần tạo `T` mới, hãy nhận một factory hoặc `Supplier<T>` từ phía người gọi; nếu cần đối tượng `Class<T>` để phản chiếu, hãy yêu cầu truyền riêng `Class<T>`. Bound không tái tạo thông tin đối số kiểu của **từng instance** ở runtime.

## 12. Những lỗi cú pháp và suy luận thường gặp

| Tình huống | Vì sao sai hoặc không phù hợp | Cách sửa |
| --- | --- | --- |
| `static T first(List<T> x)` khi `T` chưa khai báo | `T` không nằm trong phạm vi phương thức | `static <T> T first(List<T> x)` |
| `static <T implements Number> ...` | Bound generic dùng `extends` cho cả interface/class | `<T extends Number>` |
| `static <T super Number> ...` | Không có cú pháp type parameter với lower bound | Tùy yêu cầu, dùng `<T extends Number>` hoặc wildcard `? super Number` |
| `<T extends Runnable, AutoCloseable>` | Dùng dấu phẩy sai để ghép bound | `<T extends Runnable & AutoCloseable>` |
| `<T extends Runnable & Number>` | Class bound `Number` phải đứng đầu | `<T extends Number & Runnable>` |
| Gọi `doubleValue()` trong `<T>` | Compiler chưa biết `T` là Number | Thêm bound `<T extends Number>` |
| `List<Number> x = List.of(1, 2)` khi đã có một `List<Integer>` được truyền qua biến | `List<Integer>` không là subtype của `List<Number>` | Dùng `List<? extends Number>` nếu chỉ đọc |
| Kỳ vọng `<T extends Number>` bảo đảm `T + T` | Generic bound không tạo toán tử `+` cho object | Dùng phương thức chuyển đổi phù hợp hoặc thiết kế abstraction khác |
| Dùng `Comparable<T>` khi kiểu chỉ so sánh qua kiểu cha | Bound chính xác quá hẹp | Cân nhắc `Comparable<? super T>` |
| Thêm generic parameter dù nó chỉ xuất hiện một lần | API khó đọc mà không giữ thêm quan hệ kiểu | Dùng `Number`/`CharSequence`/`? extends Number` nếu đủ |

Lưu ý: Khi compiler không thể suy luận type argument hợp lệ, thông báo lỗi có thể nhắc đến *inference variable has incompatible bounds* hoặc *no suitable method*. Hãy kiểm tra cả **bound** lẫn **mối liên hệ** giữa các vị trí sử dụng `T`.

## 13. Ví dụ hoàn chỉnh có thể biên dịch, chạy

Tệp `GenericBoundsDemo.java` bên dưới dùng Java 9+ vì có `List.of`; các cú pháp generic và upper bounds vẫn là nền tảng từ Java 5.

```java
import java.util.Comparator;
import java.util.List;

public final class GenericBoundsDemo {
    private GenericBoundsDemo() {}

    static <T extends Number> double sum(List<T> values) {
        double total = 0.0;
        for (T value : values) {
            total += value.doubleValue();
        }
        return total;
    }

    static <T extends Number> T echo(T value) {
        return value;
    }

    static <T extends CharSequence> int lengthOf(T value) {
        return value.length();
    }

    static <T extends Comparable<? super T>> T max(List<T> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("Danh sách không được rỗng");
        }

        T best = values.get(0);
        for (T value : values) {
            if (value.compareTo(best) > 0) {
                best = value;
            }
        }
        return best;
    }

    static <T extends Number & Comparable<? super T>>
    T largerNumber(T first, T second) {
        return first.compareTo(second) >= 0 ? first : second;
    }

    static <T> T maxBy(List<T> values, Comparator<? super T> order) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("Danh sách không được rỗng");
        }

        T best = values.get(0);
        for (T value : values) {
            if (order.compare(value, best) > 0) {
                best = value;
            }
        }
        return best;
    }

    public static void main(String[] args) {
        double total = sum(List.of(4, 6, 8));
        System.out.println("sum = " + total); // sum = 18.0

        Integer count = echo(7);
        System.out.println("echo = " + count); // echo = 7

        int length = lengthOf(new StringBuilder("Java"));
        System.out.println("length = " + length); // length = 4

        Integer largest = max(List.of(3, 9, 5));
        System.out.println("max = " + largest); // max = 9

        Integer larger = largerNumber(11, 4);
        System.out.println("larger = " + larger); // larger = 11

        String longest = maxBy(
            List.of("Java", "Generics", "API"),
            Comparator.comparingInt(String::length)
        );
        System.out.println("longest = " + longest); // longest = Generics
    }
}
```

Biên dịch và chạy:

```bash
javac GenericBoundsDemo.java
java GenericBoundsDemo
```

Kết quả dự kiến:

```text
sum = 18.0
echo = 7
length = 4
max = 9
larger = 11
longest = Generics
```

Giải thích lựa chọn chữ ký:

- `sum` cần khả năng `Number.doubleValue()`; dùng `T extends Number`.
- `echo` dùng bound `Number` để từ chối những kiểu khác và vẫn trả về đúng `T`.
- `lengthOf` yêu cầu một `CharSequence`, không ép mọi đầu vào thành `String`.
- `max` cần so sánh tự nhiên, nên dùng `Comparable<? super T>`.
- `largerNumber` đồng thời cần tính chất của `Number` và khả năng so sánh.
- `maxBy` nhận `Comparator`, do đó không cần bound `Comparable` trên `T`.

## 14. Tình huống thiết kế thực tế

### Tình huống A: tính một thống kê trên nhiều loại số

Bạn có `List<Integer>` số yêu cầu, `List<Long>` byte truyền và `List<Double>` thời gian đo được. Thuật toán chỉ cần chuyển từng giá trị sang `double` để tính toán xấp xỉ. Chữ ký `sum(List<? extends Number>)` thường ngắn gọn nhất. Nếu thư viện cần lưu giữ hoặc trả về **đúng loại phần tử `T`** cùng danh sách đầu vào, lúc đó nên dùng `<T extends Number>`.

### Tình huống B: chọn một phần tử theo thứ tự tự nhiên

Khi giá trị có `compareTo`, `<T extends Comparable<? super T>>` cho phép trả về đúng `T`. Nếu cách sắp xếp là yêu cầu của từng màn hình (ví dụ theo tên, giá, hoặc thời gian cập nhật), nhận `Comparator<? super T>` thay vì yêu cầu mọi object tự cài đặt `Comparable`.

### Tình huống C: cần hai năng lực độc lập

Giả sử một thuật toán vừa muốn biết `doubleValue()` vừa muốn chọn số lớn hơn theo `compareTo`. Chữ ký `<T extends Number & Comparable<? super T>>` mô tả đúng hai yêu cầu. Tuy nhiên, chỉ thêm bound thứ hai khi thân thuật toán **thật sự dùng** khả năng so sánh; bound thừa sẽ loại bỏ các kiểu hợp lệ mà API không cần cấm.

## 15. Bài tập tự kiểm tra

**Bài 1 — Phân tích bound.** Xét:

```java
static <T extends CharSequence> T keepIfLong(T text, int limit) {
    if (text.length() > limit) {
        return text;
    }
    throw new IllegalArgumentException("Chuỗi quá ngắn");
}
```

Hỏi: Vì sao gọi được `text.length()`? Nếu truyền `StringBuilder`, kiểu kết quả là gì?

**Đáp án:** `T extends CharSequence` đảm bảo `length()` có mặt. Khi truyền `StringBuilder`, trình biên dịch có thể suy luận `T = StringBuilder` và kết quả có kiểu `StringBuilder`.

**Bài 2 — Phân biệt hai cách viết.** Hãy viết chữ ký phù hợp nhất cho hàm chỉ **đọc** phần tử trong `List<Integer>` hoặc `List<Double>` để tính tổng `double` mà **không** cần trả về kiểu phần tử.

**Đáp án gợi ý:**

```java
static double sum(List<? extends Number> numbers) { /* ... */ return 0; }
```

Ở đây wildcard diễn đạt đủ yêu cầu. `<T extends Number>` vẫn hợp lệ nhưng không cần để lưu quan hệ kiểu vì `T` chỉ xuất hiện một chỗ.

**Bài 3 — Sửa lỗi bound.**

```java
// Sai:
static <T extends Comparable<T> & Number> T larger(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

**Đáp án:** Bound class `Number` phải đứng trước interface `Comparable`. Có thể viết:

```java
static <T extends Number & Comparable<? super T>> T larger(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

**Bài 4 — Lựa chọn bound cho phương thức chung.** Bạn muốn tìm phần tử lớn nhất trong `List<RankedItem>`, nhưng `RankedItem` chỉ kế thừa `Comparable<BaseRank>` từ `BaseRank`. Nên khai báo `<T extends Comparable<T>>` hay `<T extends Comparable<? super T>>`?

**Đáp án:** `<T extends Comparable<? super T>>`. Nó chấp nhận cả cơ chế so sánh theo kiểu cha mà `RankedItem` được kế thừa.

**Bài 5 — Nhận diện giới hạn của bound.** `<T extends Number>` có đảm bảo `T` không nhận `null` hoặc `doubleValue()` trả về giá trị chính xác tuyệt đối không?

**Đáp án:** Không. Bound bảo đảm quan hệ kiểu lúc biên dịch; tính hợp lệ của giá trị, khả năng có `null` và độ chính xác phép tính là những vấn đề khác.

## Tài liệu chuẩn để đọc thêm

- [Java Language Specification — Type Parameters (§4.4)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.4): bound và type parameter, kể cả giao nhiều bound.
- [Java Language Specification — Generic Methods (§8.4.4)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4): cú pháp khai báo phương thức generic.
- [Java Language Specification — Type Inference (§18)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-18.html): quy tắc suy luận đối số kiểu.
- [Java Language Specification — Type Erasure (§4.6)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): cách bound quyết định erasure.
- [Oracle Java Tutorials — Bounded Type Parameters](https://docs.oracle.com/javase/tutorial/java/generics/bounded.html): ví dụ về upper bound và nhiều bound.
- [Oracle Java Tutorials — Generic Methods](https://docs.oracle.com/javase/tutorial/java/generics/methods.html): khai báo và gọi phương thức generic.

**Ghi nhớ:** `<T extends Bound>` đặt **giới hạn trên** cho type parameter của phương thức. Nó yêu cầu `T` là subtype của `Bound`, giúp thân phương thức gọi được API được bound bảo đảm và giữ quan hệ kiểu khi `T` xuất hiện ở nhiều vị trí. Dùng `&` khi cần nhiều khả năng, dùng `Comparable<? super T>` cho so sánh linh hoạt, và ưu tiên wildcard hoặc một interface trực tiếp nếu không cần đặt tên `T`.
