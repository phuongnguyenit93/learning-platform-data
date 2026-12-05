# Giới hạn đệ quy với `Comparable<T>`

## 1. Giới thiệu: một kiểu được ràng buộc bởi chính nó

Trong Java, **phương thức generic** cho phép viết một thuật toán dùng được với nhiều kiểu tham chiếu, đồng thời trình biên dịch vẫn kiểm tra mối quan hệ giữa các kiểu. Tuy nhiên, nếu thuật toán cần so sánh hai giá trị theo thứ tự, khai báo `<T>` thông thường chưa đủ: không phải đối tượng Java nào cũng có phương thức `compareTo`.

Từ Java 5, generics hỗ trợ **giới hạn đệ quy** (*recursive type bound*, thường được gọi là *F-bounded polymorphism*): tham số kiểu xuất hiện ngay trong giới hạn của chính nó.

```java
<T extends Comparable<T>>
```

Đọc là: **`T` phải là kiểu có khả năng so sánh với một giá trị kiểu `T`**. Đây vẫn là kỹ thuật hữu ích trong Java hiện đại, đặc biệt với thuật toán tìm giá trị lớn nhất/nhỏ nhất, sắp xếp, xử lý tập hợp và thiết kế API quy định thứ tự tự nhiên.

Ví dụ, `String` triển khai `Comparable<String>` và `Integer` triển khai `Comparable<Integer>` nên cùng có thể dùng với phương thức generic được ràng buộc theo cách trên.

Mục tiêu bài học:

- Hiểu ý nghĩa từng phần của `<T extends Comparable<T>>` và vì sao cần giới hạn này.
- Tự viết phương thức generic so sánh các giá trị cùng kiểu.
- Tạo lớp miền nghiệp vụ triển khai `Comparable<ChínhNó>` với hợp đồng `compareTo` đúng.
- Nhận biết khi nào `<T extends Comparable<T>>` quá chặt và chuyển sang `<T extends Comparable<? super T>>`.
- Phân biệt thứ tự tự nhiên qua `Comparable` với quy tắc so sánh truyền từ bên ngoài qua `Comparator`.

## 2. Hiểu chính xác cú pháp `Comparable<T>` và giới hạn đệ quy

Giao diện chuẩn `java.lang.Comparable<T>` mô tả **thứ tự tự nhiên** (*natural ordering*) của một kiểu. Có thể hình dung phần thiết yếu của nó như sau:

```java
public interface Comparable<T> {
    int compareTo(T other);
}
```

Đây là mô hình rút gọn để học; khi lập trình, ta sử dụng giao diện có sẵn trong Java. Phương thức `compareTo` trả về:

| Kết quả | Ý nghĩa của `a.compareTo(b)` |
| --- | --- |
| Số âm | `a` đứng trước `b` theo thứ tự tự nhiên. |
| `0` | `a` và `b` có cùng thứ tự so sánh. |
| Số dương | `a` đứng sau `b` theo thứ tự tự nhiên. |

**Không được giả định** kết quả bắt buộc là `-1`, `0` hoặc `1`. Chỉ dấu âm, bằng không và dấu dương có ý nghĩa trong hợp đồng `compareTo`.

So sánh các khai báo:

```java
// Không giới hạn: không được gọi a.compareTo(b).
static <T> T larger(T a, T b) {
    // return a.compareTo(b) >= 0 ? a : b; // Lỗi biên dịch
    return a;
}

// Ràng buộc T có thể so sánh với T.
static <T extends Comparable<T>> T largerComparable(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

Trong `<T extends Comparable<T>>`:

1. `<T>` khai báo **tham số kiểu** của phương thức.
2. `extends` giới hạn những kiểu được phép thay cho `T`. Từ khóa này cũng dùng được với giao diện, không chỉ với lớp.
3. `Comparable<T>` yêu cầu có phương thức `compareTo` nhận một đối tượng kiểu `T`.
4. Việc `T` xuất hiện **bên trong giới hạn của chính `T`** tạo thành giới hạn đệ quy.

Từ “đệ quy” ở đây chỉ cấu trúc khai báo kiểu; **không phải đệ quy hàm**, không tự gọi phương thức nhiều lần và không tạo vòng lặp khi chạy.

## 3. Phương thức tìm giá trị lớn hơn với giới hạn đệ quy

```java
public static <T extends Comparable<T>> T largerOf(T left, T right) {
    if (left == null || right == null) {
        throw new IllegalArgumentException("Không chấp nhận null");
    }
    return left.compareTo(right) >= 0 ? left : right;
}
```

Các lời gọi hợp lệ:

```java
Integer maxScore = largerOf(12, 8);
String lastName = largerOf("An", "Bình");

System.out.println(maxScore); // 12
System.out.println(lastName); // Bình (theo thứ tự từ điển của String)
```

Trình biên dịch suy luận `T = Integer` và `T = String` ở hai lời gọi tương ứng. `Integer` và `String` đều đáp ứng ràng buộc vì có thể so sánh với chính kiểu của mình.

Ngược lại, một lớp chỉ kế thừa `Object` và không triển khai `Comparable` không thể dùng trực tiếp:

```java
class Ticket {
    final int priority;
    Ticket(int priority) { this.priority = priority; }
}

// Ticket chosen = largerOf(new Ticket(2), new Ticket(4));
// Lỗi biên dịch: Ticket không thỏa mãn Comparable<Ticket>.
```

Đây là lợi ích cốt lõi của giới hạn kiểu: **lỗi thiếu khả năng so sánh được phát hiện khi biên dịch**, thay vì buộc người viết thuật toán ép kiểu hoặc dò tìm phương thức lúc chạy.

### Vì sao không dùng `T extends Comparable`?

`Comparable` không có đối số kiểu là một *raw type*. Khai báo như vậy làm mất thông tin chính xác về kiểu đối tượng mà `compareTo` nhận và có thể dẫn đến cảnh báo `unchecked` hoặc lỗi ép kiểu trong thời gian chạy.

```java
// Không khuyến nghị: giới hạn raw type.
// static <T extends Comparable> T largerRaw(T a, T b) { ... }

// Khuyến nghị khi so sánh các giá trị theo đúng kiểu của chúng.
static <T extends Comparable<T>> T largerTyped(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

Không phải mọi giá trị thuộc cùng một lớp đều có thứ tự tự nhiên hợp lý. Chỉ yêu cầu `Comparable` khi thứ tự đó thực sự thuộc về mô hình dữ liệu.

## 4. Tự triển khai `Comparable<T>` cho một lớp nghiệp vụ

Giả sử ứng dụng quản lý phiên bản phần mềm gồm ba thành phần `major`, `minor`, `patch`. Thứ tự mong muốn là ưu tiên `major`, rồi `minor`, cuối cùng `patch`. Ta có thể mô tả thứ tự tự nhiên bằng `Comparable<Version>`:

```java
import java.util.Objects;

public final class Version implements Comparable<Version> {
    private final int major;
    private final int minor;
    private final int patch;

    public Version(int major, int minor, int patch) {
        if (major < 0 || minor < 0 || patch < 0) {
            throw new IllegalArgumentException("Thành phần phiên bản phải không âm");
        }
        this.major = major;
        this.minor = minor;
        this.patch = patch;
    }

    @Override
    public int compareTo(Version other) {
        Objects.requireNonNull(other, "other");

        int c = Integer.compare(major, other.major);
        if (c != 0) return c;

        c = Integer.compare(minor, other.minor);
        if (c != 0) return c;

        return Integer.compare(patch, other.patch);
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof Version)) return false;
        Version that = (Version) obj;
        return major == that.major
                && minor == that.minor
                && patch == that.patch;
    }

    @Override
    public int hashCode() {
        return Objects.hash(major, minor, patch);
    }

    @Override
    public String toString() {
        return major + "." + minor + "." + patch;
    }
}
```

Đối số kiểu của `Comparable` là chính `Version`, nên `Version` đáp ứng `<T extends Comparable<T>>`:

```java
Version a = new Version(2, 9, 0);
Version b = new Version(2, 10, 0);

Version newer = largerOf(a, b);
System.out.println(newer); // 2.10.0
```

Sử dụng `Integer.compare(x, y)` giúp tránh phép trừ `x - y` có thể tràn số khi so sánh các số nguyên có độ lớn cực hạn. Phương thức `Integer.compare` và `Objects.hash` có từ Java 7; đây đều là API còn phù hợp trong Java hiện đại. Nếu lớp đã có thứ tự tự nhiên, mọi thuật toán generic theo `Comparable` có thể dùng lại mà không cần viết riêng một hàm tìm phiên bản mới nhất.

## 5. Dùng giới hạn đệ quy với một danh sách

Để tìm phần tử lớn nhất trong danh sách, thuật toán cần so sánh nhiều đối tượng cùng kiểu. Một chữ ký cơ bản là:

```java
import java.util.List;
import java.util.NoSuchElementException;

public static <T extends Comparable<T>> T maximum(List<T> items) {
    if (items.isEmpty()) {
        throw new NoSuchElementException("Danh sách trống");
    }

    T best = items.get(0);
    for (int i = 1; i < items.size(); i++) {
        T candidate = items.get(i);
        if (candidate.compareTo(best) > 0) {
            best = candidate;
        }
    }
    return best;
}
```

Ví dụ:

```java
List<Integer> numbers = List.of(7, 11, 3);
List<String> words = List.of("beta", "alpha", "gamma");

System.out.println(maximum(numbers)); // 11
System.out.println(maximum(words));   // gamma
```

`List.of` có từ Java 9; nếu xây dựng chương trình cho một phiên bản cũ hơn thì có thể dùng `Arrays.asList(...)`. Phần quan trọng của ví dụ là **một thuật toán và một chữ ký generic** phục vụ nhiều kiểu có khả năng tự so sánh.

Hợp đồng của phương thức trên:

- Độ phức tạp thời gian **O(n)** cho `n` phần tử; cần tối đa `n - 1` phép so sánh nếu danh sách không rỗng.
- Không thay đổi danh sách nguồn và trả về **một phần tử đã có** trong danh sách.
- Danh sách rỗng được xử lý rõ bằng ngoại lệ.
- Các phần tử `null` không được xử lý đặc biệt; nếu gặp `null` khi so sánh có thể phát sinh `NullPointerException`. API thực tế nên quy định rõ có chấp nhận `null` hay không.

**Không nên thay bằng `<T>` không giới hạn rồi ép kiểu sang `Comparable<T>` trong thân hàm**. Giới hạn kiểu ở chữ ký giúp trình biên dịch bảo đảm trước khả năng so sánh và cho người dùng API thấy rõ điều kiện đầu vào.

## 6. Giới hạn linh hoạt hơn: `Comparable<? super T>`

`<T extends Comparable<T>>` dễ hiểu nhưng có trường hợp **quá chặt**. Một kiểu con có thể kế thừa cách so sánh do kiểu cha định nghĩa mà không tự triển khai `Comparable<KiểuCon>`.

Xét mô hình sau:

```java
class Product implements Comparable<Product> {
    private final int price;

    Product(int price) {
        this.price = price;
    }

    @Override
    public int compareTo(Product other) {
        return Integer.compare(this.price, other.price);
    }
}

final class Book extends Product {
    Book(int price) {
        super(price);
    }
}
```

`Book` kế thừa `compareTo(Product)` thông qua `Product`, tức có khả năng so sánh với một `Product` (và vì `Book` là `Product`, cũng có thể so sánh với `Book`). Nhưng `Book` **không phải** kiểu triển khai `Comparable<Book>`; nó mang giao diện `Comparable<Product>` từ lớp cha.

Vì vậy, giới hạn:

```java
// <T extends Comparable<T>>
```

không phù hợp khi suy luận `T = Book`. Để chấp nhận kiểu được so sánh qua một kiểu cha, dùng:

```java
<T extends Comparable<? super T>>
```

`? super T` là wildcard có giới hạn dưới: chấp nhận một đối số kiểu là `T` **hoặc một kiểu cha của `T`**. `Book` đáp ứng giới hạn này vì `Comparable<Product>` có thể so sánh mọi `Book` thông qua kiểu `Product`.

Viết lại phương thức tìm phần tử lớn nhất:

```java
public static <T extends Comparable<? super T>> T maxNatural(
        List<? extends T> items) {
    if (items.isEmpty()) {
        throw new IllegalArgumentException("Danh sách trống");
    }

    T best = items.get(0);
    for (T candidate : items) {
        if (candidate.compareTo(best) > 0) {
            best = candidate;
        }
    }
    return best;
}
```

Lúc này:

```java
List<Book> books = List.of(new Book(120), new Book(180));
Book mostExpensive = maxNatural(books); // Hợp lệ với Comparable<? super Book>

List<Integer> values = List.of(3, 9, 5);
Integer maxValue = maxNatural(values);  // Vẫn hợp lệ
```

Chữ ký `List<? extends T>` giúp phương thức đọc từ danh sách phần tử kiểu `T` hoặc kiểu con của `T`. Nó không yêu cầu ghi thêm phần tử vào danh sách, nên dùng wildcard trên tham số đầu vào là phù hợp.

### So sánh hai dạng giới hạn

| Khai báo | Yêu cầu khi `T = X` | Khi nào phù hợp |
| --- | --- | --- |
| `<T extends Comparable<T>>` | `X` triển khai `Comparable<X>` | Giải thích nguyên lý, API giới hạn đúng kiểu tự so sánh. |
| `<T extends Comparable<? super T>>` | `X` có thể so sánh với `X` hoặc một kiểu cha của `X` | Thuật toán theo thứ tự tự nhiên cần hỗ trợ kế thừa linh hoạt. |

Trong các tiện ích generic của ứng dụng, dạng `Comparable<? super T>` thường **linh hoạt và thực tế hơn**. Ví dụ, các API sắp xếp/tìm cực trị theo thứ tự tự nhiên của Java Collections cũng hỗ trợ trường hợp so sánh với kiểu cha.

**Lưu ý về suy luận kiểu:** Nếu đặt kết quả vào biến kiểu cha, trình biên dịch đôi khi có thể suy luận một `T` rộng hơn kiểu phần tử thực. Để thấy rõ sự khác nhau của hai giới hạn, hãy xét chữ ký với `List<Book>` và kết quả mong muốn là `Book`: `Comparable<Book>` không thỏa, trong khi `Comparable<? super Book>` thỏa.

## 7. Khi nào nên sử dụng `Comparator` thay vì ràng buộc `Comparable`?

`Comparable<T>` mô tả **một thứ tự tự nhiên vốn thuộc kiểu dữ liệu**. Tuy nhiên, nhiều bài toán cần nhiều thứ tự khác nhau: sản phẩm theo giá, theo tên hoặc theo ngày tạo. Khi đó, không nên buộc một lớp triển khai nhiều lần `Comparable` (một lớp không thể đồng thời triển khai `Comparable<A>` và `Comparable<B>` với các đối số khác nhau do type erasure), mà nên **truyền một `Comparator`** vào thuật toán.

```java
import java.util.Comparator;
import java.util.List;

public static <T> T maxBy(
        List<? extends T> items,
        Comparator<? super T> comparator) {
    if (items.isEmpty()) {
        throw new IllegalArgumentException("Danh sách trống");
    }
    T best = items.get(0);
    for (T candidate : items) {
        if (comparator.compare(candidate, best) > 0) {
            best = candidate;
        }
    }
    return best;
}
```

Ở đây `<T>` **không cần** ràng buộc `Comparable` vì khả năng so sánh đến từ đối tượng `Comparator<? super T>` được truyền vào. Ví dụ với lớp `Employee` không triển khai `Comparable`:

```java
record Employee(String name, int yearsOfExperience) {}

List<Employee> team = List.of(
        new Employee("An", 3),
        new Employee("Bình", 7),
        new Employee("Chi", 5)
);

Employee senior = maxBy(
        team,
        Comparator.comparingInt(Employee::yearsOfExperience)
);

Employee lastAlphabetically = maxBy(
        team,
        Comparator.comparing(Employee::name)
);

System.out.println(senior.name());             // Bình
System.out.println(lastAlphabetically.name()); // Chi
```

`record` có từ Java 16, còn lambda, method reference và `Comparator.comparing...` được đưa vào từ Java 8. Các công cụ này vẫn thường dùng trong Java hiện đại. Nếu muốn đoạn ví dụ tương thích với Java 5, có thể thay `record` bằng một lớp thông thường và truyền một `Comparator<Employee>` tự cài đặt; **quy tắc generic vẫn giữ nguyên**.

| Tiêu chí | `Comparable<T>` | `Comparator<T>` |
| --- | --- | --- |
| Quy tắc so sánh đặt ở đâu? | Trong lớp sở hữu dữ liệu. | Trong một đối tượng so sánh được truyền vào. |
| Số thứ tự có thể chọn trong một lời gọi | Thường là một thứ tự tự nhiên. | Linh hoạt: theo tên, tuổi, giá, nhiều tiêu chí. |
| Chữ ký generic minh họa | `<T extends Comparable<? super T>>` | `<T>` kèm `Comparator<? super T>`. |
| Phù hợp với lớp không thể sửa? | Chỉ khi lớp đã hỗ trợ Comparable. | Có thể áp dụng mà không sửa lớp. |

## 8. Hợp đồng của `compareTo`: đúng kiểu vẫn có thể sai thứ tự

Generics bảo đảm **có thể gọi** `compareTo` với đúng kiểu tham số; nó **không tự chứng minh** rằng phép so sánh được lập trình đúng. Để các thuật toán sắp xếp, tìm cực trị, `TreeSet` và `TreeMap` hoạt động nhất quán, cách triển khai cần tôn trọng các tính chất của thứ tự.

### 8.1. Những thuộc tính phải đảm bảo

Với các giá trị `x`, `y`, `z` không phải `null` và có thể so sánh:

- **Tính phản đối xứng về dấu:** `sgn(x.compareTo(y)) == -sgn(y.compareTo(x))` (và phải thống nhất trường hợp ném ngoại lệ).
- **Tính bắc cầu:** nếu `x > y` và `y > z` thì `x > z`.
- **Tính nhất quán khi bằng nhau theo so sánh:** nếu `x.compareTo(y) == 0`, thì dấu của `x.compareTo(z)` và `y.compareTo(z)` phải giống nhau đối với mọi `z` thích hợp.

Không dùng phép trừ trực tiếp để tính kết quả khi có nguy cơ tràn:

```java
// Dễ sai khi a, b ở gần giới hạn int:
// return a - b;

return Integer.compare(a, b); // Tránh tràn khi so sánh int
```

Mã trên là minh họa cho phần thân một phương thức so sánh có sẵn `a`, `b` kiểu `int`.

### 8.2. Quan hệ giữa `compareTo`, `equals` và collection có thứ tự

Java **khuyến nghị mạnh** thứ tự tự nhiên phải nhất quán với `equals`: `a.compareTo(b) == 0` nên tương đương `a.equals(b)`. Đây là khuyến nghị, không phải ràng buộc của hệ thống kiểu; một số lớp chuẩn có chủ ý không tuân theo.

Ví dụ nổi tiếng là `BigDecimal`:

```java
import java.math.BigDecimal;

BigDecimal x = new BigDecimal("2.0");
BigDecimal y = new BigDecimal("2.00");

System.out.println(x.compareTo(y) == 0); // true
System.out.println(x.equals(y));         // false
```

`BigDecimal.compareTo` so sánh **giá trị số**, còn `BigDecimal.equals` còn xét **scale**. Vì `TreeSet`/`TreeMap` xác định sự trùng khóa theo phép so sánh được dùng, hai giá trị có `compareTo == 0` có thể được xem là một phần tử/khóa, dù `equals` trả `false`.

```java
java.util.Set<BigDecimal> values = new java.util.TreeSet<>();
values.add(new BigDecimal("2.0"));
values.add(new BigDecimal("2.00"));
System.out.println(values.size()); // 1
```

Khi thiết kế kiểu dữ liệu có thứ tự tự nhiên, hãy xác định rõ **hai giá trị khi nào được coi là bằng nhau theo thứ tự**; nếu có thể, đồng bộ quy tắc này với `equals` và `hashCode`.

### 8.3. Xử lý `null` rõ ràng

`compareTo(null)` thông thường ném `NullPointerException`. Một thuật toán generic có bound `Comparable` không có nghĩa tự nhận được phần tử `null` một cách an toàn. Nếu bài toán cần xếp `null` lên trước/sau, hãy đưa chính sách đó vào `Comparator`:

```java
List<Integer> ages = new java.util.ArrayList<>();
ages.add(20);
ages.add(null);
ages.add(18);

ages.sort(java.util.Comparator.nullsLast(Integer::compareTo));
System.out.println(ages); // [18, 20, null]
```

`List.sort` và `Comparator.nullsLast` có từ Java 8. Ví dụ thể hiện việc chính sách xử lý `null` thuộc về **quy tắc so sánh cụ thể**, không tự sinh ra từ ràng buộc kiểu generic.

## 9. Giới hạn đệ quy với nhiều ràng buộc và trong API chuẩn

Một tham số kiểu có thể có nhiều giới hạn bằng ký hiệu `&`. Giới hạn lớp (nếu có) phải nằm trước các giới hạn giao diện:

```java
// T vừa là Number (hoặc kiểu con), vừa so sánh được theo T.
static <T extends Number & Comparable<T>> T higherNumber(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}

Integer n = higherNumber(3, 7);
Double d = higherNumber(2.5, 1.5);
```

`Integer` và `Double` là lớp con của `Number`, đồng thời triển khai `Comparable<Integer>` và `Comparable<Double>` tương ứng. Nhưng `Number` nói chung **không** triển khai `Comparable<Number>`. Do đó, không được suy ra rằng bất cứ hai kiểu con số nào cũng có thể so sánh chéo một cách tự nhiên.

Một ví dụ lớn trong JDK là kiểu generic của `Enum`:

```java
// Trích phần giới hạn kiểu mang tính minh họa:
abstract class Enum<E extends Enum<E>> implements Comparable<E> {
    // Các thành viên thực tế do JDK định nghĩa.
}
```

Khai báo minh họa này cho thấy **tham số kiểu `E` được giới hạn bởi một kiểu `Enum<E>`**. Trong JDK, enum được xây dựng trên `java.lang.Enum<E extends Enum<E>>` và có thứ tự tự nhiên theo vị trí khai báo hằng enum. Đừng tự khai báo hoặc kế thừa trực tiếp lớp `Enum` như ví dụ rút gọn; hãy dùng cú pháp `enum` của Java:

```java
enum Priority { LOW, MEDIUM, HIGH }

Priority first = Priority.LOW;
Priority second = Priority.HIGH;
System.out.println(first.compareTo(second) < 0); // true
```

Đây là một ứng dụng lâu dài của ý tưởng giới hạn đệ quy: dùng hệ thống kiểu để diễn đạt quan hệ **“một kiểu được mô tả bằng chính kiểu của nó”** mà vẫn kiểm tra được lúc biên dịch.

## 10. Type erasure và giới hạn của kiểm tra kiểu

`<T extends Comparable<T>>` là ràng buộc được trình biên dịch kiểm tra. Nó không tạo ra một bản sao thuật toán riêng cho từng lớp so sánh được. Với **type erasure**, `T` thường bị xóa về `Comparable` do đó là giới hạn đầu tiên của `T` trong ví dụ này.

```java
static <T extends Comparable<T>> T choose(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
```

Về mặt khái niệm, sau khi xóa kiểu, phần chữ ký liên quan có thể được xem gần như:

```java
// Minh họa ý tưởng sau erasure, không phải mã cần tự viết:
static Comparable choose(Comparable a, Comparable b) { /* ... */ }
```

Thông tin `T` ở nguồn được dùng để phát hiện lỗi trước khi chạy; trong bytecode, trình biên dịch có thể chèn cast để giữ kiểu trả về kỳ vọng. Vì vậy không thể dựa vào `instanceof Comparable<String>` để kiểm tra đối số generic của một đối tượng lúc chạy:

```java
Object value = "abc";
System.out.println(value instanceof Comparable<?>); // true

// value instanceof Comparable<String> // Không hợp lệ
```

Điều đó không làm giảm giá trị của giới hạn đệ quy: nó cung cấp **hợp đồng kiểu rõ ràng tại thời điểm biên dịch**, đúng với mục đích của generic methods.

## 11. Ví dụ hoàn chỉnh có thể chạy trên Java hiện đại

Chương trình sau đưa hai chiến lược vào cùng một nơi: tìm lớn nhất theo thứ tự tự nhiên bằng `Comparable<? super T>` và tìm lớn nhất theo quy tắc tùy chọn bằng `Comparator<? super T>`.

```java
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public class RecursiveBoundDemo {
    public static <T extends Comparable<? super T>> T maxNatural(
            List<? extends T> items) {
        if (items.isEmpty()) {
            throw new IllegalArgumentException("Danh sách trống");
        }
        T best = Objects.requireNonNull(items.get(0));
        for (T value : items) {
            Objects.requireNonNull(value);
            if (value.compareTo(best) > 0) {
                best = value;
            }
        }
        return best;
    }

    public static <T> T maxBy(
            List<? extends T> items,
            Comparator<? super T> comparator) {
        if (items.isEmpty()) {
            throw new IllegalArgumentException("Danh sách trống");
        }
        Objects.requireNonNull(comparator);
        T best = items.get(0);
        for (T value : items) {
            if (comparator.compare(value, best) > 0) {
                best = value;
            }
        }
        return best;
    }

    record Package(String name, int weight) { }

    public static void main(String[] args) {
        List<String> names = List.of("An", "Bình", "Chi");
        System.out.println(maxNatural(names)); // Chi

        List<Package> parcels = List.of(
                new Package("A", 4),
                new Package("B", 9),
                new Package("C", 6)
        );

        Package heaviest = maxBy(
                parcels,
                Comparator.comparingInt(Package::weight)
        );
        System.out.println(heaviest.name()); // B
    }
}
```

Ví dụ dùng `record` (Java 16+) và `List.of` (Java 9+) cho ngắn gọn; nội dung về `Comparable`, `Comparator` và recursive bounds vẫn là các nguyên tắc có giá trị từ Java 5 đến Java hiện đại.

Điểm cần nhận ra: `Package` không triển khai `Comparable`, nhưng vẫn dùng được `maxBy` vì phương thức nhận `Comparator`. Ngược lại, `String` đã có thứ tự tự nhiên nên chỉ cần `maxNatural`.

## 12. Những lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `<T>` rồi gọi `compareTo` trực tiếp | Không biên dịch vì `T` không bảo đảm có `compareTo`. | Dùng `<T extends Comparable<T>>` hoặc truyền `Comparator`. |
| Viết `<T extends Comparable>` với raw type | Mất kiểm tra kiểu đối số so sánh; dễ xuất hiện cảnh báo và lỗi lúc chạy. | Dùng kiểu tham số hóa `Comparable<T>` hoặc `Comparable<? super T>`. |
| Cho rằng `Comparable<T>` hỗ trợ tất cả lớp con của `T` | Một lớp con có thể chỉ kế thừa `Comparable<LớpCha>`. | Dùng bound `Comparable<? super T>` khi cần tính linh hoạt. |
| Dùng `a - b` để so sánh số nguyên | Có thể tràn `int`, làm đảo thứ tự. | Dùng `Integer.compare(a, b)` hoặc comparator tương ứng. |
| Coi `compareTo == 0` đương nhiên bằng `equals` | `TreeSet`/`TreeMap` có thể xử lý khóa khác kỳ vọng. | Thiết kế quan hệ so sánh nhất quán với `equals` nếu có thể; tài liệu hóa ngoại lệ. |
| Dùng một thứ tự tự nhiên cho mọi quy tắc nghiệp vụ | Khó thay đổi, không biểu diễn được nhiều tiêu chí. | Truyền `Comparator` vào phương thức. |
| Bỏ qua trường hợp rỗng và `null` | Dễ gặp `IndexOutOfBoundsException` hoặc `NullPointerException`. | Nêu rõ hợp đồng, kiểm tra đầu vào hoặc dùng comparator có chính sách `null`. |

### Câu hỏi tự kiểm tra

**1. Vì sao `<T extends Comparable<T>>` được gọi là giới hạn đệ quy?**

Vì tham số `T` được nhắc lại trong chính giới hạn của `T`: `Comparable<T>`. Đây là đệ quy ở khai báo kiểu, không phải lời gọi hàm đệ quy.

**2. Vì sao `static <T> T max(T a, T b)` không thể gọi `a.compareTo(b)`?**

Vì `T` không ràng buộc chỉ bảo đảm những thao tác có trên `Object`; trình biên dịch không biết `T` hỗ trợ `Comparable`.

**3. Lớp `Book extends Product` có dùng được với `<T extends Comparable<T>>` nếu `Product implements Comparable<Product>`?**

Không khi cần suy luận `T = Book`, vì `Book` mang `Comparable<Product>`, không phải `Comparable<Book>`. Với `<T extends Comparable<? super T>>`, `T = Book` hợp lệ.

**4. Khi người dùng muốn sắp xếp nhân viên lúc theo tuổi, lúc theo tên, nên dùng gì?**

Truyền `Comparator<Employee>` (hoặc `Comparator<? super Employee>` trong API) phù hợp từng trường hợp, thay vì buộc một thứ tự tự nhiên duy nhất trong `Employee`.

**5. Vì sao `BigDecimal("2.0")` và `BigDecimal("2.00")` có thể được `TreeSet` xem như cùng phần tử?**

Vì `compareTo` của `BigDecimal` trả `0` cho hai giá trị số bằng nhau, dù `equals` có thể trả `false` do khác `scale`. `TreeSet` dùng quan hệ so sánh để xác định hai phần tử trùng nhau.

## Ghi nhớ

`<T extends Comparable<T>>` diễn đạt rằng kiểu `T` có thể so sánh với chính `T`, cho phép thuật toán generic gọi `compareTo` an toàn tại thời điểm biên dịch. Khi phải hỗ trợ các kiểu con kế thừa cách so sánh từ lớp cha, `<T extends Comparable<? super T>>` là lựa chọn linh hoạt hơn. Khi thứ tự phụ thuộc từng tình huống nghiệp vụ, truyền `Comparator<? super T>` để tách quy tắc so sánh ra khỏi kiểu dữ liệu. Cả ba cách đều phù hợp với việc xây dựng API Java rõ ràng, an toàn kiểu và có thể tái sử dụng lâu dài.
