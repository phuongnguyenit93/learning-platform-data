# Ràng buộc Comparable và Comparator trong thuật toán generic

> **Chương:** Thiết kế API generic  
> **Module:** `JAVA_VERSION_JAVA5` — nền tảng ngôn ngữ và thư viện được hình thành từ Java 5, hiện vẫn được dùng trong Java hiện đại.  
> **Phạm vi:** Thiết kế thuật toán generic cần **so sánh, tìm giá trị cực trị và sắp xếp** bằng `Comparable`, `Comparator`, bounded type parameter và wildcard. Các ví dụ ưu tiên cú pháp và API vẫn thiết thực; chỗ dùng tính năng xuất hiện sau Java 5 sẽ được chỉ rõ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thứ tự tự nhiên** (`Comparable<T>`) và **thứ tự được cung cấp từ bên ngoài** (`Comparator<T>`).
2. Đọc và sử dụng chính xác chữ ký `<T extends Comparable<? super T>>` trong thuật toán generic.
3. Giải thích vì sao `Comparator<? super T>` linh hoạt và an toàn hơn `Comparator<T>` trong nhiều API.
4. Thiết kế phương thức tìm giá trị lớn nhất/nhỏ nhất và sắp xếp dữ liệu theo quy tắc PECS.
5. Viết comparator nhiều tiêu chí bằng các API chuẩn, xử lý giá trị `null` khi hợp đồng cho phép và tránh lỗi tràn số khi so sánh.
6. Hiểu những bảo đảm và giới hạn của `Collections.sort`, `List.sort`, `TreeSet` và `TreeMap` khi làm việc với thứ tự.
7. Áp dụng kiến thức vào dữ liệu nghiệp vụ mà không phụ thuộc vào raw type hay ép kiểu unchecked.

## 2. Vì sao thuật toán generic cần một hợp đồng so sánh?

Một thuật toán “tìm phần tử lớn nhất” không thể tự biết `String` nào lớn hơn, `BigDecimal` nào lớn hơn hoặc tác vụ nào được ưu tiên. Với một `T` chưa biết, các toán tử `<`, `>` không dùng để so sánh hai đối tượng kiểu `T`:

~~~java
// Ý tưởng chưa hợp lệ:
static <T> T larger(T left, T right) {
    // return left > right ? left : right;
    return left; // Chỉ để minh họa thiếu hợp đồng so sánh.
}
~~~

Để thuật toán có thể so sánh hai giá trị kiểu `T`, ta cần một trong hai nguồn thông tin:

- **Giá trị tự biết cách so sánh:** `T` triển khai `Comparable` phù hợp và cung cấp `compareTo`.
- **Thuật toán được truyền cách so sánh:** nhận một `Comparator` phù hợp và gọi `compare`.

Đây là ranh giới thiết kế quan trọng: thuật toán generic chỉ nên yêu cầu **những khả năng tối thiểu mà thuật toán cần**.

| Câu hỏi | `Comparable<T>` | `Comparator<T>` |
|---|---|---|
| Đặt quy tắc ở đâu? | Trong lớp của đối tượng được so sánh | Trong đối tượng comparator bên ngoài |
| Phương thức chính | `int compareTo(T other)` | `int compare(T left, T right)` |
| Mục đích thông thường | Thứ tự tự nhiên hoặc mặc định của một kiểu | Một hoặc nhiều thứ tự tùy tình huống |
| Có phải sửa lớp dữ liệu không? | Thông thường có, vì lớp phải triển khai interface | Không cần sửa lớp dữ liệu |
| Có thể có nhiều tiêu chí độc lập không? | Một triển khai `compareTo` cho mỗi kiểu tại một thời điểm | Có thể tạo nhiều comparator cho cùng kiểu |
| Dùng trong generic API | `T extends Comparable<? super T>` | `Comparator<? super T>` |

Cả hai interface đều nằm trong `java.lang`/`java.util`, được tham số hóa bằng generics từ Java 5 và vẫn là nền tảng của collections và thuật toán trong Java hiện đại.

**Quy ước kết quả so sánh:** giá trị âm nghĩa là đối số thứ nhất nhỏ hơn đối số thứ hai, số 0 nghĩa là tương đương theo thứ tự, số dương nghĩa là lớn hơn. Không được giả định kết quả chỉ có thể là `-1`, `0` hoặc `1`.

## 3. `Comparable<T>`: thứ tự tự nhiên của một kiểu

### 3.1. Cài đặt `compareTo` rõ ràng

Giả sử một ứng dụng quản lý yêu cầu bằng mã định danh. Nếu định danh là một tiêu chí ổn định và có ý nghĩa mặc định, có thể dùng nó làm thứ tự tự nhiên:

~~~java
import java.util.Objects;

final class Ticket implements Comparable<Ticket> {
    private final String id;
    private final int severity;

    Ticket(String id, int severity) {
        this.id = Objects.requireNonNull(id, "id");
        this.severity = severity;
    }

    String id() {
        return id;
    }

    int severity() {
        return severity;
    }

    @Override
    public int compareTo(Ticket other) {
        Objects.requireNonNull(other, "other");
        return this.id.compareTo(other.id);
    }

    @Override
    public String toString() {
        return id + "(severity=" + severity + ")";
    }
}
~~~

Sử dụng:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<Ticket> tickets = new ArrayList<>(Arrays.asList(
        new Ticket("T-003", 5),
        new Ticket("T-001", 3),
        new Ticket("T-002", 9)
));

Collections.sort(tickets);
System.out.println(tickets);
// [T-001(severity=3), T-002(severity=9), T-003(severity=5)]
~~~

`Collections.sort(List<T>)` gọi thứ tự tự nhiên của phần tử; với `Ticket`, đó là thứ tự theo `id`. Trường `severity` không ảnh hưởng vì `compareTo` không dùng nó.

**Lựa chọn miền nghiệp vụ:** chỉ triển khai `Comparable<Ticket>` nếu một thứ tự tự nhiên có ý nghĩa và được duy trì nhất quán. Nếu ứng dụng thay đổi liên tục giữa “theo mã”, “theo mức độ” và “theo thời điểm”, dùng `Comparator<Ticket>` cho từng trường hợp sẽ dễ diễn đạt hơn.

### 3.2. Vì sao nên gọi `compareTo` thay vì `==`?

`==` trên hai tham chiếu đối tượng kiểm tra xem chúng có cùng đối tượng hay không. Nó không đo thứ tự, cũng không thay thế `compareTo`.

~~~java
Ticket a = new Ticket("T-001", 3);
Ticket b = new Ticket("T-002", 3);

int order = a.compareTo(b); // Âm: "T-001" đứng trước "T-002".
boolean sameReference = (a == b); // false
~~~

`equals` lại là hợp đồng kiểm tra bằng nhau ở mức đối tượng. Việc `compareTo(a, b) == 0` có nên tương đương `a.equals(b)` hay không là một quyết định thiết kế quan trọng, đặc biệt với sorted set/map. Phần sau sẽ phân tích.

## 4. Ràng buộc cơ bản: `<T extends Comparable<T>>`

Một phương thức generic chỉ có thể gọi `compareTo` nếu kiểu `T` được ràng buộc có khả năng so sánh.

~~~java
static <T extends Comparable<T>> T greater(T left, T right) {
    return left.compareTo(right) >= 0 ? left : right;
}
~~~

Cách đọc:

- `<T ...>` khai báo một tham số kiểu của phương thức.
- `extends Comparable<T>` buộc `T` triển khai hợp đồng `Comparable<T>`.
- `left.compareTo(right)` hợp lệ vì compiler biết `left` có phương thức nhận `T`.
- Kết quả trả về là **một giá trị kiểu `T`**, giữ nguyên hợp đồng của caller.

~~~java
String later = greater("A", "B"); // "B"
Integer bigger = greater(12, 7); // 12
~~~

Ở ví dụ trên, `String` và `Integer` đều có thứ tự tự nhiên.

Giới hạn này hoàn toàn hợp lệ, nhưng có thể **quá chặt** khi một lớp con thừa hưởng cách so sánh được khai báo cho lớp cha. Trong API tổng quát, mẫu dưới đây thường phù hợp hơn:

~~~java
<T extends Comparable<? super T>>
~~~

Mẫu này xuất hiện rộng rãi trong các thuật toán generic của thư viện Java và vẫn được áp dụng hiện nay.

## 5. Vì sao `Comparable<? super T>` linh hoạt hơn `Comparable<T>`?

### 5.1. Tình huống: lớp con thừa hưởng thứ tự từ lớp cha

Xem mô hình `Person` và `Employee`:

~~~java
import java.util.Objects;

class Person implements Comparable<Person> {
    private final String name;

    Person(String name) {
        this.name = Objects.requireNonNull(name, "name");
    }

    String name() {
        return name;
    }

    @Override
    public int compareTo(Person other) {
        return name.compareTo(other.name);
    }

    @Override
    public String toString() {
        return name;
    }
}

final class Employee extends Person {
    Employee(String name) {
        super(name);
    }
}
~~~

`Employee` không triển khai `Comparable<Employee>`. Nó kế thừa `Comparable<Person>` qua lớp `Person`. Tuy vậy, một `Employee` vẫn hoàn toàn có thể so sánh với một `Employee` khác vì mỗi `Employee` đều là `Person`.

~~~java
Employee an = new Employee("An");
Employee binh = new Employee("Binh");

int result = an.compareTo(binh); // Hợp lệ: compareTo(Person).
~~~

Nếu thuật toán yêu cầu `T extends Comparable<T>` và `T = Employee`, ràng buộc sẽ đòi `Employee` triển khai `Comparable<Employee>`. Điều này không đúng với lớp trên.

### 5.2. Dùng giới hạn nhận một kiểu cha

~~~java
static <T extends Comparable<? super T>> T greater(
        T left,
        T right) {
    return left.compareTo(right) >= 0 ? left : right;
}
~~~

Với `T = Employee`, wildcard `? super Employee` có thể đại diện cho `Person`. `Employee` đã có khả năng so sánh theo hợp đồng `Comparable<Person>`, nên lời gọi hợp lệ:

~~~java
Employee chosen = greater(new Employee("An"), new Employee("Binh"));
System.out.println(chosen.name()); // Binh
~~~

Sự khác nhau:

| Giới hạn | Ràng buộc với `T = Employee` | Có nhận được `Employee` của ví dụ? |
|---|---|---|
| `T extends Comparable<T>` | Cần `Comparable<Employee>` | Không |
| `T extends Comparable<? super T>` | Có thể dùng `Comparable<Employee>` hoặc `Comparable<Person>` | Có |

**Lập luận theo hướng dữ liệu:** một `Comparable<Person>` có thể **tiêu thụ** (nhận để so sánh) giá trị `Person`; nó cũng nhận được `Employee` vì `Employee` là kiểu con của `Person`. Đây là ứng dụng của **Consumer Super** trong nguyên tắc PECS.

Không cần sửa lớp `Employee` hoặc tạo `compareTo(Employee)` riêng. Giới hạn generic phản ánh đúng khả năng mà kiểu đã có.

## 6. Đọc kỹ ràng buộc `T extends Comparable<? super T>`

Đọc từ trái sang phải:

~~~java
<T extends Comparable<? super T>>
~~~

1. `T` là kiểu phần tử mà thuật toán thao tác và thường cũng là kiểu kết quả.
2. `Comparable<X>` cung cấp khả năng so sánh một giá trị với đối số kiểu `X`.
3. `? super T` nói rằng `X` có thể là `T` hoặc một kiểu cha phù hợp của `T`.
4. Vì vậy một giá trị kiểu `T` có thể được đưa vào `compareTo` mà không phá vỡ hợp đồng.
5. Thuật toán vẫn có thể trả đúng kiểu `T`, không buộc phải nâng kết quả lên kiểu cha.

Hai vị trí có vai trò khác nhau: `T` ở **kiểu trả về** cần giữ chính xác cho caller; wildcard ở **đối số mà Comparable nhận** giúp chấp nhận kiểu rộng hơn.

Đây là ràng buộc với **khả năng so sánh**, không phải lời khẳng định rằng `Comparable` là một lớp cha của `T` trong một cây kế thừa đơn giản. `Comparable` là một **interface**; ký hiệu `extends` trong generic bound được dùng cho cả interface.

### 6.1. Bounded type parameter khác wildcard ở tham số phương thức

Phân biệt hai chữ ký:

~~~java
// Ràng buộc bản thân T: thuật toán có thể gọi compareTo.
static <T extends Comparable<? super T>> T maxNatural(
        Iterable<? extends T> values) {
    // ...
    throw new UnsupportedOperationException("Minh họa chữ ký");
}

// Không ràng buộc T phải Comparable:
// thứ tự được cung cấp từ bên ngoài.
static <T> T maxBy(
        Iterable<? extends T> values,
        java.util.Comparator<? super T> comparator) {
    // ...
    throw new UnsupportedOperationException("Minh họa chữ ký");
}
~~~

Ở phương thức thứ nhất, `extends Comparable<? super T>` là **giới hạn của biến kiểu `T`**. `Iterable<? extends T>` lại là **wildcard ở vị trí tham số**, cho phép nguồn cung cấp phần tử của một subtype `T`.

Ở phương thức thứ hai, `T` không cần triển khai `Comparable`, vì thuật toán được cung cấp một `Comparator` độc lập. Đây là thiết kế hữu ích khi kiểu dữ liệu có nhiều thứ tự hoặc không thuộc quyền sửa đổi của ứng dụng.

## 7. Xây dựng thuật toán generic tìm giá trị lớn nhất

### 7.1. Bản dùng thứ tự tự nhiên

Dưới đây là một thuật toán thực thi đầy đủ, có thể dùng cho `String`, `Integer`, `Person`, `Employee` và các kiểu khác phù hợp với giới hạn:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class GenericMaximum {
    private GenericMaximum() {
    }

    public static <T extends Comparable<? super T>> T maxNatural(
            Iterable<? extends T> values) {

        Iterator<? extends T> iterator = values.iterator();
        if (!iterator.hasNext()) {
            throw new NoSuchElementException("Nguồn dữ liệu rỗng");
        }

        T best = iterator.next();

        while (iterator.hasNext()) {
            T candidate = iterator.next();
            if (candidate.compareTo(best) > 0) {
                best = candidate;
            }
        }

        return best;
    }
}
~~~

Các điểm thiết kế:

- `<T extends Comparable<? super T>>` cho phép gọi `candidate.compareTo(best)` an toàn.
- `Iterable<? extends T>` chấp nhận nguồn chỉ đọc, bao gồm cả kiểu phần tử là subtype của `T`.
- `T` ở kiểu trả về giữ kết quả đủ cụ thể; ví dụ nhận `List<Employee>` có thể nhận lại một `Employee`.
- Không cần sắp xếp toàn bộ danh sách chỉ để tìm một giá trị lớn nhất.
- Thuật toán duyệt đúng một lần, dùng **O(n)** phép so sánh và **O(1)** bộ nhớ phụ.
- Nếu có nhiều phần tử cùng giá trị lớn nhất, hàm giữ phần tử được gặp trước tiên trong thứ tự duyệt.
- Nguồn rỗng làm phát sinh `NoSuchElementException`; đây là một lựa chọn hợp đồng rõ ràng, tương tự các API tìm cực trị chuẩn.

Giả định ở đây là phần tử không phải `null`, việc so sánh tuân thủ hợp đồng và nguồn `Iterable` có thể duyệt bình thường. Nếu thuật toán cần chấp nhận `null`, hãy thiết kế chính sách minh bạch thay vì dựa vào hành vi tình cờ.

### 7.2. Kiểm thử bằng những kiểu khác nhau

~~~java
import java.util.Arrays;
import java.util.List;

List<Integer> numbers = Arrays.asList(5, 17, 2, 17);
Integer maxNumber = GenericMaximum.maxNatural(numbers);
System.out.println(maxNumber); // 17

List<String> labels = Arrays.asList("alpha", "omega", "beta");
String maxLabel = GenericMaximum.maxNatural(labels);
System.out.println(maxLabel); // omega

List<Employee> employees = Arrays.asList(
        new Employee("An"),
        new Employee("Binh"),
        new Employee("Chi")
);
Employee lastByName = GenericMaximum.maxNatural(employees);
System.out.println(lastByName.name()); // Chi
~~~

Đoạn ví dụ sử dụng lại `Person`/`Employee` đã định nghĩa ở phần trước. Điểm đáng chú ý nhất là `List<Employee>` **được chấp nhận** vì `Employee` kế thừa `Comparable<Person>`.

## 8. `Comparator<? super T>`: truyền thứ tự như một phụ thuộc

### 8.1. Thuật toán không cần `T` triển khai `Comparable`

Nếu kiểu dữ liệu không có thứ tự tự nhiên, hoặc bài toán cần so sánh theo tiêu chí riêng, ta đưa comparator vào chữ ký:

~~~java
import java.util.Comparator;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class ComparatorMaximum {
    private ComparatorMaximum() {
    }

    public static <T> T maxBy(
            Iterable<? extends T> values,
            Comparator<? super T> comparator) {

        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(comparator, "comparator");

        Iterator<? extends T> iterator = values.iterator();
        if (!iterator.hasNext()) {
            throw new NoSuchElementException("Nguồn dữ liệu rỗng");
        }

        T best = iterator.next();

        while (iterator.hasNext()) {
            T candidate = iterator.next();
            if (comparator.compare(candidate, best) > 0) {
                best = candidate;
            }
        }

        return best;
    }
}
~~~

**Không có bound `T extends Comparable...`** ở đây. `T` có thể là bất kỳ kiểu tham chiếu nào; ràng buộc là **phải cung cấp một comparator có thể nhận hai giá trị `T`**.

Tại sao lại là `Comparator<? super T>`, thay vì `Comparator<T>`?

Vì một `Comparator<Person>` có thể nhận hai đối tượng `Employee`. Nếu thuật toán đang tìm một `Employee` lớn nhất theo một tiêu chí của `Person`, nó không cần tạo `Comparator<Employee>` riêng.

~~~java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

List<Employee> team = Arrays.asList(
        new Employee("Chi"),
        new Employee("An"),
        new Employee("Binh")
);

// Comparator<Person> có thể so sánh mọi Employee.
Comparator<Person> byName =
        Comparator.comparing(Person::name);

Employee last = ComparatorMaximum.maxBy(team, byName);
System.out.println(last.name()); // Chi
~~~

`Comparator.comparing` và method reference (`Person::name`) được đưa vào ở Java 8. `Comparator<T>`, wildcard và giới hạn generic đã có từ Java 5; các API Java 8 là cách sử dụng tiện lợi hơn trên nền tảng ấy.

### 8.2. Vì sao đây là Consumer Super?

`Comparator<X>` **nhận** hai giá trị `X` để tính thứ tự. Nó là một *consumer* đối với giá trị được so sánh:

~~~java
int compare(X left, X right);
~~~

Do đó `Comparator<? super T>` cho phép cung cấp một comparator của chính `T` hoặc của kiểu cha `T`.

Tương tự, `Comparable<? super T>` biểu diễn một đối tượng có thể nhận `T` làm đối số `compareTo`. Hai mẫu này đều hợp lý theo hướng **tiêu thụ dữ liệu**:

| API | Vai trò | Chữ ký hữu ích |
|---|---|---|
| Một phần tử có thứ tự tự nhiên | Tự so sánh với giá trị có kiểu rộng đủ nhận `T` | `T extends Comparable<? super T>` |
| Thứ tự được truyền từ ngoài | Nhận hai giá trị `T` để so sánh | `Comparator<? super T>` |
| Nguồn phần tử | Tạo ra các giá trị đọc được dưới kiểu `T` | `Iterable<? extends T>` |

Quy tắc PECS — **Producer Extends, Consumer Super** — không chỉ áp dụng cho việc thêm/xóa phần tử trong collection mà còn giúp thiết kế nhiều loại API nhận hàm, callback và comparator.

## 9. Khi nào chọn `Comparable`, khi nào chọn `Comparator`?

Một câu hỏi thực tế: **thứ tự có thuộc bản chất của kiểu dữ liệu, hay là yêu cầu riêng của một chức năng?**

- Chọn **`Comparable<T>`** khi kiểu có một thứ tự tự nhiên rõ ràng, ổn định và được dùng rộng rãi. Chẳng hạn `String` sắp xếp theo thứ tự từ điển dựa trên giá trị ký tự, `Integer` theo giá trị số.
- Chọn **`Comparator<T>`** khi có nhiều tiêu chí (mã, tên, thời hạn, độ ưu tiên), khi tiêu chí có thể thay đổi theo giao diện hoặc khi không thể/không muốn sửa lớp dữ liệu.
- Cho phép **cả hai** nếu kiểu có một thứ tự mặc định hợp lý nhưng một số màn hình hoặc thuật toán cần thứ tự khác.
- Nếu không có thứ tự tự nhiên rõ ràng, **đừng ép kiểu nghiệp vụ triển khai `Comparable` chỉ để có thể gọi `Collections.sort(list)`**. Một comparator rõ ràng thường biểu đạt ý định tốt hơn.

| Bài toán | Gợi ý |
|---|---|
| Sắp xếp danh sách mã định danh vốn có thứ tự chuẩn | `Comparable` hoặc comparator tự nhiên đã có |
| Sắp xếp ticket theo mức độ ưu tiên giảm dần | `Comparator<Ticket>` |
| Sắp xếp theo ưu tiên rồi theo mã | Comparator ghép nhiều tiêu chí |
| Tìm giá trị lớn nhất của tập dữ liệu có thứ tự tự nhiên | Bounded generic `<T extends Comparable<? super T>>` |
| Tìm giá trị lớn nhất theo thứ tự do caller quyết định | Phương thức nhận `Comparator<? super T>` |
| Tìm cực trị của đối tượng từ thư viện không triển khai `Comparable` | Truyền comparator |

Trong giao diện công khai, tránh thiết kế hai nguồn thứ tự “mặc định” mơ hồ. Chữ ký có comparator nên mô tả rõ thứ tự được áp dụng là gì.

## 10. Sắp xếp bằng `Comparator` trong Java hiện đại

### 10.1. Tách dữ liệu và tiêu chí sắp xếp

Giả sử lớp `Ticket` ở trên có thứ tự tự nhiên theo mã, nhưng một danh sách xử lý sự cố cần ưu tiên mức độ nghiêm trọng:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

List<Ticket> queue = new ArrayList<>(Arrays.asList(
        new Ticket("T-003", 2),
        new Ticket("T-001", 9),
        new Ticket("T-002", 9),
        new Ticket("T-004", 3)
));

// Mức độ nghiêm trọng cao đứng trước.
// Nếu bằng nhau, sắp theo mã tăng dần.
Comparator<Ticket> bySeverityThenId =
        Comparator.comparingInt(Ticket::severity)
                .reversed()
                .thenComparing(Ticket::id);

queue.sort(bySeverityThenId);

System.out.println(queue);
// [T-001(severity=9), T-002(severity=9),
//  T-004(severity=3), T-003(severity=2)]
~~~

Các API cần hiểu:

- `Comparator.comparingInt` tạo comparator từ một khóa số nguyên `int`, tránh boxing khóa so với nhiều cách viết dựa trên `Integer`.
- `reversed()` đảo hướng **comparator hiện tại**.
- `thenComparing` chỉ sử dụng tiêu chí phụ khi tiêu chí trước trả về `0`.
- `List.sort` (Java 8+) sắp xếp danh sách **tại chỗ**, theo comparator được truyền.
- Các API `comparingInt`, `reversed`, `thenComparing` và method reference đều xuất hiện ở Java 8, xây dựng trên interface `Comparator<T>` và generics có từ Java 5.

**Cẩn thận thứ tự ghép:** `comparingInt(...).reversed().thenComparing(Ticket::id)` nghĩa là ưu tiên **giảm** rồi mã **tăng**. Nếu gọi `reversed()` sau khi đã ghép toàn bộ comparator, cả tiêu chí phụ cũng bị đảo.

### 10.2. `Collections.sort` vẫn hợp lệ

~~~java
java.util.Collections.sort(queue, bySeverityThenId);
~~~

`Collections.sort` là API chuẩn vẫn hữu ích. `List.sort` bổ sung cách gọi trực tiếp từ Java 8. Cả hai đều sắp xếp danh sách mutable tại chỗ, và các phương pháp sắp xếp được quy định **ổn định (stable)**: những phần tử mà comparator đánh giá ngang nhau vẫn giữ thứ tự tương đối ban đầu.

Để giữ nguyên đầu vào, sao chép trước:

~~~java
List<Ticket> sorted = new ArrayList<>(queue);
sorted.sort(bySeverityThenId);
~~~

Tránh giả định mọi `List` đều cho phép sửa. Các danh sách không hỗ trợ cập nhật phần tử có thể ném `UnsupportedOperationException` khi được yêu cầu sắp xếp.

## 11. Chữ ký trong thư viện chuẩn phản ánh đúng quan hệ kiểu

Các ví dụ tiêu biểu:

~~~java
// Dạng chữ ký có tính minh họa, tập trung vào quan hệ kiểu:

static <T extends Comparable<? super T>> void sort(List<T> list);

static <T> void sort(
        List<T> list,
        Comparator<? super T> comparator);

// Java 8+:
void List.sort(Comparator<? super E> comparator);
~~~

Cách đọc ba API:

1. **Sắp theo natural order:** mọi phần tử kiểu `T` phải có khả năng so sánh với một `T` khác thông qua `Comparable<? super T>`.
2. **Sắp theo comparator:** kiểu `T` không cần có natural order; caller cung cấp `Comparator<? super T>`.
3. **Sắp trực tiếp trên list (Java 8+):** list đã xác định kiểu phần tử `E` và chấp nhận comparator của `E` hoặc của một kiểu cha phù hợp.

`Collections.max` và `Collections.min` cũng hỗ trợ cả lựa chọn natural ordering lẫn comparator. Một số chữ ký trong JDK có thêm bound `Object & Comparable<? super T>` nhằm duy trì tương thích erasure/binary với API lịch sử; phần quyết định về so sánh tự nhiên vẫn là **`Comparable<? super T>`**. Vì vậy, nếu thấy thêm `Object &` trong Javadoc hoặc metadata của một API, đừng hiểu sai thành nhu cầu nghiệp vụ phải tự khai báo `Object` như một khả năng mới.

### 11.1. Ví dụ dùng phương thức có sẵn

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;

List<Integer> numbers = Arrays.asList(4, 8, 3);

int naturalMax = Collections.max(numbers); // 8

Comparator<Number> byDoubleValue =
        (a, b) -> Double.compare(a.doubleValue(), b.doubleValue());

// Comparator<Number> có thể so sánh Integer.
int comparatorMax = Collections.max(numbers, byDoubleValue);
System.out.println(comparatorMax); // 8
~~~

Dùng các hàm chuẩn khi chúng đã đáp ứng hợp đồng: những phương thức `maxNatural`/`maxBy` được viết trong bài chủ yếu để giải thích **cách thiết kế chữ ký**.

## 12. Bounded type parameter với nhiều giới hạn

Đôi khi thuật toán cần **vừa so sánh, vừa dùng khả năng khác** của kiểu:

~~~java
static <T extends Number & Comparable<? super T>>
double biggerAsDouble(T left, T right) {
    T bigger = left.compareTo(right) >= 0 ? left : right;
    return bigger.doubleValue();
}
~~~

Ở đây `T` phải thỏa cả hai điều kiện:

- Là `Number` để gọi `doubleValue()`.
- Có thể so sánh với kiểu tương thích qua `Comparable<? super T>`.

~~~java
double result1 = biggerAsDouble(8, 3);   // 8.0
double result2 = biggerAsDouble(1.5, 2.5); // 2.5
~~~

Trong bound giao nhau `<T extends Number & Comparable<? super T>>`, `Number` là giới hạn lớp, đứng đầu; giới hạn còn lại là interface. Java không hỗ trợ đặt nhiều lớp độc lập làm những bound lớp riêng.

**Không thêm bound chỉ để “cho chặt”.** Nếu thuật toán chỉ so sánh, không gọi phương thức nào của `Number`, thì bound `Number` sẽ loại bỏ `String`, `LocalDate` và nhiều kiểu so sánh được khác một cách không cần thiết.

## 13. Hợp đồng so sánh: đúng kiểu vẫn có thể sai thuật toán

Generics chứng minh **có thể gọi phương thức so sánh**. Nó không tự chứng minh kết quả của mọi lời gọi tạo ra một thứ tự hợp lệ.

Với một `Comparator<T>`, cần bảo đảm các quy tắc chính:

1. **Đối xứng dấu:** dấu của `compare(a, b)` phải là đối của dấu `compare(b, a)`.
2. **Bắc cầu:** nếu `a > b` và `b > c` thì `a > c`.
3. **Nhất quán với quan hệ bằng theo comparator:** nếu `compare(a, b) == 0` thì khi so với một `c` bất kỳ, dấu của `compare(a, c)` và `compare(b, c)` phải nhất quán.
4. **Đối xử nhất quán với dữ liệu:** đừng để những trường dùng để so sánh thay đổi trong quá trình thuật toán sắp xếp hoặc khi phần tử đang ở trong sorted set/map.

Một cách nhìn ngắn gọn: comparator phải tạo ra thứ tự có thể sử dụng một cách lặp lại. So sánh ngẫu nhiên hoặc dựa trên trạng thái thay đổi trong lúc sắp xếp có thể khiến thuật toán cho kết quả không đúng, thậm chí ném ngoại lệ.

### 13.1. Không dùng phép trừ để so sánh số nguyên tùy ý

~~~java
import java.util.Comparator;

// Có rủi ro tràn số nguyên:
Comparator<Integer> risky = (a, b) -> a - b;

// Nên dùng:
Comparator<Integer> safe = Integer::compare;
~~~

Ví dụ giá trị `Integer.MAX_VALUE` trừ `-1` có thể bị tràn sang âm, dẫn tới kết quả sai dấu. Với kiểu `long`, dùng `Long.compare`; với `double`, dùng `Double.compare` thay vì tự trừ rồi ép sang `int`.

Trong lớp có nhiều khóa số, `Comparator.comparingInt`/`comparingLong`/`comparingDouble` cũng giúp thể hiện đúng kiểu giá trị cần so sánh.

### 13.2. Không dựa vào độ lớn tuyệt đối của kết quả so sánh

~~~java
int order = "apple".compareTo("pear");

// Cách dùng đúng:
if (order < 0) {
    System.out.println("apple đứng trước pear");
}
~~~

Kết quả âm/0/dương mới là hợp đồng; không được phụ thuộc vào việc phương thức trả chính xác `-1` hay `1`.

### 13.3. Xử lý `null` có chủ đích

Nhiều natural ordering không chấp nhận phần tử `null`. Nếu nghiệp vụ cho phép `null` trong danh sách, hãy định nghĩa thứ tự:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

List<String> names = new ArrayList<>(
        Arrays.asList("Binh", null, "An")
);

Comparator<String> nullsLast =
        Comparator.nullsLast(Comparator.naturalOrder());

names.sort(nullsLast);
System.out.println(names); // [An, Binh, null]
~~~

`Comparator.nullsLast` và `Comparator.naturalOrder` xuất hiện ở Java 8. Chúng vẫn hữu ích vì diễn đạt rõ quy tắc với `null`.

Nếu không muốn có `null`, tốt hơn là kiểm tra dữ liệu đầu vào và từ chối `null` theo hợp đồng API, thay vì tùy tiện gán một thứ tự cho nó.

## 14. Quan hệ giữa `compareTo`/`compare` và `equals`

Hai đối tượng có thể được comparator xếp **bằng nhau theo tiêu chí sắp xếp** mà vẫn **không bằng nhau theo `equals`**.

Ví dụ:

~~~java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.compareTo(b)); // 0
System.out.println(a.equals(b));    // false
~~~

`BigDecimal.compareTo` so sánh theo **giá trị số**; `equals` còn xét đến scale. Đây là một hành vi có chủ đích và là ví dụ rõ ràng của việc thứ tự tự nhiên không nhất quán hoàn toàn với `equals`.

### 14.1. Vì sao điều này ảnh hưởng đến `TreeSet` và `TreeMap`?

~~~java
import java.math.BigDecimal;
import java.util.Set;
import java.util.TreeSet;

Set<BigDecimal> amounts = new TreeSet<>();
amounts.add(new BigDecimal("2.0"));
amounts.add(new BigDecimal("2.00"));

System.out.println(amounts.size()); // 1
~~~

`TreeSet` sử dụng `compareTo` hoặc comparator được truyền vào để quyết định hai phần tử có **trùng theo thứ tự** hay không. Khi so sánh trả về `0`, `TreeSet` xem hai phần tử tương đương để lưu tập hợp, ngay cả khi `equals` trả `false`.

Điều này cũng áp dụng cho `TreeMap` khi xác định khóa tương đương. Vì thế, nếu sử dụng comparator trong cấu trúc sorted set/map:

- Hãy chọn tiêu chí thực sự phù hợp với khái niệm **khóa duy nhất** hoặc **phần tử duy nhất** của nghiệp vụ.
- Nếu cần phân biệt các đối tượng có cùng tiêu chí chính, hãy thêm khóa phụ để phá hòa (*tie-breaker*).
- Nếu comparator không nhất quán với `equals`, cần hiểu rõ hệ quả đối với các thao tác tập hợp và map.

### 14.2. Thêm tiêu chí phụ để tránh vô tình gộp phần tử

~~~java
import java.util.Comparator;
import java.util.TreeSet;

// Hai ticket cùng severity nhưng khác mã phải vẫn là hai ticket.
Comparator<Ticket> bySeverityThenId =
        Comparator.comparingInt(Ticket::severity)
                .thenComparing(Ticket::id);

TreeSet<Ticket> tickets = new TreeSet<>(bySeverityThenId);

tickets.add(new Ticket("T-1", 9));
tickets.add(new Ticket("T-2", 9));

System.out.println(tickets.size()); // 2
~~~

Ở đây, `thenComparing(Ticket::id)` giúp hai ticket cùng mức độ được phân biệt bằng mã. Tuy nhiên, nếu hai ticket trùng cả `severity` và `id`, comparator vẫn coi chúng tương đương. Đó có thể là đúng hoặc sai tùy quy tắc định danh của hệ thống. Thiết kế comparator phải xuất phát từ khái niệm bằng nhau/duy nhất mà ứng dụng cần.

## 15. Khi cần sắp xếp theo giá trị không phải primitive

`Comparator.comparing` tạo comparator từ một khóa có thể so sánh tự nhiên:

~~~java
Comparator<Ticket> byId =
        Comparator.comparing(Ticket::id);
~~~

Về mặt ý tưởng, chữ ký quan trọng của factory này là:

~~~java
// Diễn giải rút gọn chữ ký generic của Comparator.comparing:
<T, U extends Comparable<? super U>> Comparator<T> comparing(
        java.util.function.Function<? super T, ? extends U> keyExtractor)
~~~

Điều đó có nghĩa:

- `T` là kiểu đối tượng gốc (ở đây là `Ticket`).
- `U` là kiểu khóa được trích xuất (ở đây là `String`).
- `U` phải tự so sánh được theo `Comparable<? super U>`.
- `Function<? super T, ? extends U>` nhận một `T` hoặc subtype và trả một khóa đọc được như `U`.

Nếu khóa không có natural ordering hoặc cần chính sách riêng, `Comparator.comparing(keyExtractor, keyComparator)` cho phép truyền comparator của khóa:

~~~java
import java.util.Comparator;

// id có thể null theo giả định của ví dụ này:
Comparator<Ticket> byNullableId =
        Comparator.comparing(
                Ticket::id,
                Comparator.nullsFirst(Comparator.naturalOrder())
        );
~~~

Lớp `Ticket` định nghĩa ở bài này đang từ chối `id == null`, vì vậy ví dụ thứ hai minh họa **cách thiết kế comparator** khi một mô hình dữ liệu khác cho phép khóa null. Với `Ticket` hiện tại, `Comparator.comparing(Ticket::id)` đã đủ.

### 15.1. Lựa chọn thứ tự phù hợp với dữ liệu thực tế

`String.compareTo` so sánh theo thứ tự từ điển dựa trên các đơn vị ký tự, không nhất thiết theo cách sắp xếp ngôn ngữ tự nhiên của người dùng. Nếu ứng dụng hiển thị tên tiếng Việt hoặc danh mục theo quy tắc locale, có thể cân nhắc `java.text.Collator` hoặc giải pháp collation được hệ thống xác định rõ.

Ví dụ ngắn:

~~~java
import java.text.Collator;
import java.util.Comparator;
import java.util.Locale;

Collator vietnamese = Collator.getInstance(new Locale("vi", "VN"));

Comparator<String> byVietnameseCollation =
        vietnamese::compare;
~~~

`Collator` là API Java vẫn có giá trị sử dụng; khi áp dụng cần kiểm thử quy tắc collation, dấu, chữ hoa/chữ thường và phiên bản môi trường vì kết quả so sánh có thể phụ thuộc dữ liệu locale. Không dùng chung một instance mutable của `Collator` giữa các luồng nếu có thay đổi cấu hình đồng thời mà không đồng bộ hóa phù hợp.

## 16. Thiết kế API nhận nguồn và comparator

Một API thư viện tốt thường **không buộc caller sao chép dữ liệu hoặc mất kiểu kết quả** nếu thuật toán chỉ cần đọc.

Xét chữ ký:

~~~java
static <T> T maxBy(
        Iterable<? extends T> values,
        Comparator<? super T> order)
~~~

Mỗi phần đều có mục đích:

| Thành phần | Vai trò | Tác dụng |
|---|---|---|
| `<T>` | Kiểu phần tử logic của thuật toán | Liên kết nguồn, comparator và kết quả |
| `Iterable<? extends T>` | Producer | Chấp nhận dữ liệu của `T` hoặc subtype |
| `Comparator<? super T>` | Consumer | Chấp nhận comparator nhận được `T` |
| `T` ở kiểu trả về | Kết quả | Giữ kiểu cụ thể cho caller |

Đặc biệt, `Iterable` là một interface tương đối nhỏ: nếu thuật toán chỉ cần duyệt tuần tự, nhận `Iterable` thay vì `List` hoặc `ArrayList` tránh ràng buộc API với cấu trúc dữ liệu không cần thiết.

**Ngoại lệ thực dụng:** nếu thuật toán cần truy cập chỉ số, kích thước nhanh hoặc các thao tác đặc biệt, hãy chọn `List` hay `Collection` phù hợp. Không nhất thiết phải chọn interface nhỏ nhất trong mọi tình huống, mà là interface mô tả đúng các thao tác cần có.

## 17. Ví dụ mở rộng: lấy K phần tử lớn nhất theo comparator

Khi muốn lấy `k` phần tử lớn nhất nhưng không cần sắp xếp toàn bộ dữ liệu, có thể dùng `PriorityQueue<T>`. Đây là API đã có từ Java 5 và vẫn hữu ích.

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;

public final class TopK {
    private TopK() {
    }

    // order: comparator theo thứ tự tăng dần (nhỏ -> lớn).
    public static <T> List<T> largest(
            Iterable<? extends T> source,
            int k,
            Comparator<? super T> order) {

        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(order, "order");

        if (k < 0) {
            throw new IllegalArgumentException("k phải không âm");
        }
        if (k == 0) {
            return new ArrayList<>();
        }

        PriorityQueue<T> minHeap = new PriorityQueue<>(k, order);

        for (T value : source) {
            Objects.requireNonNull(value, "Phần tử không được null");

            if (minHeap.size() < k) {
                minHeap.offer(value);
            } else if (order.compare(value, minHeap.peek()) > 0) {
                minHeap.poll();
                minHeap.offer(value);
            }
        }

        List<T> result = new ArrayList<>(minHeap);
        result.sort(order.reversed()); // Java 8+
        return result;
    }
}
~~~

Dùng với `Ticket`:

~~~java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

List<Ticket> tickets = Arrays.asList(
        new Ticket("T-01", 8),
        new Ticket("T-02", 2),
        new Ticket("T-03", 9),
        new Ticket("T-04", 5)
);

Comparator<Ticket> severityThenId =
        Comparator.comparingInt(Ticket::severity)
                .thenComparing(Ticket::id);

List<Ticket> top2 = TopK.largest(tickets, 2, severityThenId);
System.out.println(top2);
// [T-03(severity=9), T-01(severity=8)]
~~~

Giải thích:

1. `minHeap` giữ tối đa `k` giá trị tốt nhất đã gặp, với phần tử **nhỏ nhất trong nhóm** nằm ở đầu.
2. Khi có phần tử mới lớn hơn đầu heap, phần tử nhỏ nhất hiện tại được thay thế.
3. Sau khi duyệt nguồn, heap chứa tối đa `k` giá trị lớn nhất theo comparator.
4. `new ArrayList<>(minHeap)` không tự đảm bảo thứ tự; `result.sort(order.reversed())` đưa kết quả về thứ tự từ lớn đến nhỏ.
5. Chữ ký `Iterable<? extends T>` và `Comparator<? super T>` cho phép sử dụng nguồn subtype với comparator của supertype.

**Độ phức tạp:** nếu có `n` phần tử, thao tác heap có độ phức tạp xấp xỉ **O(n log k)**, thêm chi phí sắp xếp kết quả **O(k log k)** và bộ nhớ phụ **O(k)** khi `k` không vượt quá số phần tử; với `k > n`, kích thước thực của heap chỉ là `n`. Trường hợp `k = 0` được xử lý riêng.

**Chính sách tie:** nếu comparator trả `0` cho nhiều phần tử, thuật toán không bảo đảm chọn hay giữ theo thứ tự ban đầu giữa các phần tử tương đương. Nếu nghiệp vụ yêu cầu kết quả xác định, hãy thêm tiêu chí phụ như ID duy nhất.

**Thận trọng với dữ liệu:** phiên bản này không cho `null`. Nó giả định comparator ổn định, phù hợp với mọi phần tử và không có thay đổi trạng thái gây thay đổi thứ tự trong quá trình duyệt.

## 18. Tránh nhầm “thứ tự” với “an toàn luồng”

`Comparable` và `Comparator` chỉ mô tả **cách so sánh**. Chúng không bảo đảm:

- `List.sort` an toàn khi nhiều luồng cùng sửa danh sách.
- `TreeSet`/`TreeMap` mặc nhiên thread-safe.
- Comparator có thể được dùng song song nếu nó phụ thuộc trạng thái mutable không được đồng bộ.
- Đối tượng dùng làm phần tử trong sorted set luôn có vị trí đúng sau khi trường tham gia so sánh bị đổi.

Ví dụ, nếu `Ticket.severity` có thể thay đổi sau khi ticket đã được đưa vào `TreeSet` sắp theo severity, cấu trúc cây có thể không còn phản ánh đúng thứ tự của phần tử. Hãy ưu tiên dữ liệu bất biến cho khóa được sắp xếp hoặc quản lý việc xóa–cập nhật–thêm lại theo hợp đồng collection.

Nếu triển khai thuật toán song song trong `ExecutorService`/`Future`, cần giải quyết riêng quyền sở hữu dữ liệu, đồng bộ hóa và xử lý ngoại lệ. Java Memory Model và thư viện concurrent vẫn quyết định tính đúng đắn khi nhiều luồng cùng truy cập trạng thái; bound generic không thay thế những cơ chế đó.

## 19. Những lỗi thiết kế phổ biến

### 19.1. Yêu cầu quá nhiều từ `T`

~~~java
// Quá hẹp khi không có nhu cầu Number:
static <T extends Number & Comparable<? super T>> T select(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}

// Rõ hơn cho thuật toán chỉ so sánh:
static <T extends Comparable<? super T>> T selectNatural(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
~~~

Thêm `Number` loại các kiểu có thứ tự tự nhiên như `String` mà không mang lại lợi ích cho thuật toán.

### 19.2. Buộc `Comparable<T>` thay vì `Comparable<? super T>`

Nếu không có lý do yêu cầu kiểu chính xác ở `Comparable`, dùng `<? super T>` để hỗ trợ subtype thừa hưởng thứ tự từ supertype. Đây là điều kiện hợp lý trong API dùng lâu dài và thư viện tổng quát.

### 19.3. Chỉ nhận `Comparator<T>`

~~~java
// Ít linh hoạt:
static <T> void sortCopy(List<T> values, Comparator<T> comparator) {
    // ...
}

// Linh hoạt hơn nếu comparator có thể so sánh T:
static <T> void sortCopyFlexible(
        List<T> values,
        Comparator<? super T> comparator) {
    // ...
}
~~~

Phương thức thứ hai có thể nhận `Comparator<Person>` khi danh sách chứa `Employee`. Đây là một lựa chọn API quan trọng, không chỉ là cải thiện cú pháp.

### 19.4. Trộn natural ordering và thứ tự tùy biến mà không nói rõ

Một phương thức tên `findHighestPriority` nên chỉ ra **ưu tiên được định nghĩa thế nào**. Nếu không có thứ tự tự nhiên rõ ràng, nhận `Comparator<? super T>` hoặc dùng comparator theo miền nghiệp vụ. Tránh để một kiểu có `compareTo` theo ID nhưng caller tưởng đó là so sánh theo mức độ nghiêm trọng.

### 19.5. Comparator thiếu quy tắc tie-breaker

Nếu dùng mỗi `severity` làm comparator cho `TreeSet<Ticket>`, hai ticket cùng severity có thể bị coi là cùng một phần tử. Nếu điều đó không đúng nghiệp vụ, thêm ID làm tiêu chí phụ.

### 19.6. Dùng phép trừ hoặc đánh đổi an toàn kiểu

Không viết `return a.priority() - b.priority();` cho mọi `int` vì tràn số. Không dùng raw `Comparable` hay ép kiểu unchecked để vượt qua lỗi bound. Chọn đúng comparator, bound và kiểu dữ liệu của API.

### 19.7. Thay đổi trường so sánh sau khi đưa vào sorted collection

Một phần tử có thể được cập nhật trong ứng dụng, nhưng thay đổi trường ảnh hưởng tới so sánh khi phần tử vẫn ở trong `TreeSet` hoặc `TreeMap` sẽ làm hỏng các giả định về vị trí của cấu trúc. Cân nhắc dùng khóa bất biến hoặc cập nhật thông qua thao tác remove/add theo quy tắc đúng.

## 20. Bảng chọn chữ ký cho thuật toán generic

| Mục tiêu | Chữ ký gợi ý | Lý do |
|---|---|---|
| Tìm cực trị theo thứ tự tự nhiên | `<T extends Comparable<? super T>> T maxNatural(Iterable<? extends T>)` | Chỉ nhận kiểu thực sự so sánh được |
| Tìm cực trị theo tiêu chí do caller chọn | `<T> T maxBy(Iterable<? extends T>, Comparator<? super T>)` | Không cần `T` triển khai `Comparable` |
| Sắp xếp tại chỗ | `<T> void sort(List<T>, Comparator<? super T>)` | Comparator là consumer của `T` |
| Tạo bản sắp xếp mới | `<T> List<T> sortedCopy(Collection<? extends T>, Comparator<? super T>)` | Nguồn chỉ cung cấp, comparator chỉ so sánh |
| Lấy top K | `<T> List<T> topK(Iterable<? extends T>, int, Comparator<? super T>)` | Dùng heap và quy tắc so sánh bên ngoài |
| Chỉ xử lý kiểu số có thứ tự tự nhiên | `<T extends Number & Comparable<? super T>>` | Cần cả khả năng số học và so sánh |
| Tạo comparator theo khóa tự nhiên | `Comparator.comparing(Function<? super T, ? extends U>)`, với `U extends Comparable<? super U>` | Ràng buộc kiểu khóa có thể so sánh |
| Dùng comparator đã có của kiểu cha | `Comparator<? super Child>` | Chấp nhận `Comparator<Parent>` |

Chữ ký chỉ là một phần của hợp đồng. Một API tốt còn nêu rõ cách xử lý nguồn rỗng, `null`, tie, dữ liệu mutable, hướng thứ tự, lỗi comparator và việc có sửa đổi đầu vào hay không.

## 21. Bài tập vận dụng

### Bài tập 1 — Đọc giới hạn

Cho:

~~~java
static <T extends Comparable<? super T>> T maximum(T a, T b) {
    return a.compareTo(b) >= 0 ? a : b;
}
~~~

Hãy giải thích vai trò của từng `T`, `Comparable` và `? super T`. Vì sao `? super T` khiến phương thức nhận được một lớp con thừa hưởng `Comparable` của lớp cha?

### Bài tập 2 — Natural ordering của lớp con

Tạo `BaseRecord implements Comparable<BaseRecord>` so sánh theo một khóa bất biến. Tạo `AuditRecord extends BaseRecord`. Kiểm tra `List<AuditRecord>` với `Collections.sort` và thuật toán `maxNatural`. Thử thay ràng buộc thành `<T extends Comparable<T>>` và giải thích vì sao lớp con không còn thỏa.

### Bài tập 3 — Comparator theo nhiều tiêu chí

Tạo lớp `Job` chứa mã `String`, mức ưu tiên `int` và số lần thử `int`. Sắp xếp:

1. Ưu tiên giảm dần.
2. Nếu bằng nhau, số lần thử tăng dần.
3. Nếu vẫn bằng nhau, mã tăng dần.

Sử dụng `Comparator.comparingInt`, `reversed` và `thenComparing`. Xác minh rằng đảo toàn bộ comparator cuối cùng khác với chỉ đảo tiêu chí ưu tiên.

### Bài tập 4 — Comparator của kiểu cha

Tạo `Comparator<Person>` so sánh theo tên và truyền nó vào phương thức `maxBy` với `List<Employee>`. Đọc lại chữ ký `Comparator<? super T>` và giải thích vì sao lời gọi được chấp nhận.

### Bài tập 5 — Trường hợp có `null`

Sắp xếp `List<String>` chứa cả `null` và giá trị thường theo thứ tự tăng dần, với `null` đứng cuối. Giải thích vì sao `Comparator.naturalOrder()` một mình không đủ nếu dữ liệu có `null`.

### Bài tập 6 — Sorted set và bình đẳng

Dùng `TreeSet<BigDecimal>` để thêm `new BigDecimal("2.0")` và `new BigDecimal("2.00")`. Giải thích vì sao chỉ còn một phần tử, trong khi `equals` của hai đối tượng là `false`. Liên hệ với thiết kế khóa của `TreeMap`.

### Bài tập 7 — Top K

Dùng `TopK.largest` để tìm ba ticket có severity cao nhất. Bổ sung tiêu chí ID để kết quả xác định khi severity bằng nhau. Ước lượng độ phức tạp nếu nguồn có một triệu phần tử nhưng chỉ cần ba kết quả.

### Bài tập 8 — Thiết kế hợp đồng API

Viết hai phương thức:

~~~java
static <T extends Comparable<? super T>> T minNatural(
        Iterable<? extends T> source) {
    throw new UnsupportedOperationException("Hãy tự cài đặt");
}

static <T> T minBy(
        Iterable<? extends T> source,
        java.util.Comparator<? super T> order) {
    throw new UnsupportedOperationException("Hãy tự cài đặt");
}
~~~

Cài đặt duyệt một lần, không sửa nguồn. Quyết định chính sách đối với nguồn rỗng và phần tử `null`, sau đó ghi vào tài liệu sử dụng của phương thức.

## 22. Câu hỏi tự kiểm tra

1. `Comparable<T>` khác `Comparator<T>` ở vị trí đặt quy tắc và số lượng thứ tự có thể biểu diễn như thế nào?
2. Vì sao `T extends Comparable<T>` có thể loại bỏ lớp con thừa hưởng `Comparable<Parent>`?
3. Trong `T extends Comparable<? super T>`, wildcard `super` phục vụ vai trò producer hay consumer?
4. Vì sao `Comparator<Person>` có thể được dùng ở nơi nhận `Comparator<? super Employee>`?
5. Khi nào nên dùng phiên bản tìm `max` nhận comparator thay vì yêu cầu `Comparable`?
6. `Comparator.compare(a, b)` trả về `-7` có hợp lệ không? Điều gì quyết định thứ tự?
7. Tại sao `return a - b` có thể là một cách cài đặt comparator sai?
8. `Collections.sort` và `List.sort` tác động lên dữ liệu gốc thế nào?
9. Khi `compare(a, b) == 0` nhưng `!a.equals(b)`, `TreeSet` xử lý hai phần tử ra sao?
10. Vì sao thay đổi trường quyết định thứ tự của khóa trong `TreeMap` có thể gây hành vi không mong muốn?
11. Bounded type parameter giúp kiểm tra được gì, và điều gì vẫn cần do lập trình viên đảm bảo ở runtime?
12. Với dữ liệu nhiều triệu phần tử mà chỉ cần top K nhỏ, khi nào `PriorityQueue` phù hợp hơn việc sắp xếp toàn bộ?

## 23. Ghi nhớ

Ba chữ ký cần nắm vững khi thiết kế thuật toán generic có thứ tự:

~~~java
// Kiểu T có thứ tự tự nhiên:
<T extends Comparable<? super T>>

// Thuật toán được truyền thứ tự, không cần natural ordering:
Comparator<? super T>

// Nguồn dữ liệu chỉ cung cấp phần tử kiểu T hoặc subtype:
Iterable<? extends T>
~~~

`Comparable` đặt thứ tự trong kiểu dữ liệu; `Comparator` tách thứ tự khỏi dữ liệu để caller có thể thay đổi tiêu chí. `? super T` ở hai hợp đồng so sánh mở rộng khả năng nhận lớp con vì comparator/compareTo **nhận** đối số kiểu `T`. `? extends T` ở nguồn cho phép thuật toán **đọc** các subtype mà không đánh mất kiểu kết quả.

Trong Java hiện đại, các thuật toán chuẩn như `Collections.sort`/`max`, `List.sort`, `Comparator.comparing`, `PriorityQueue` và các sorted collections vẫn dựa trên những nguyên tắc này. Hãy dùng bound tối thiểu cần thiết, chọn tiêu chí phù hợp với nghiệp vụ và giữ hợp đồng so sánh nhất quán để code vừa tổng quát vừa đúng.
