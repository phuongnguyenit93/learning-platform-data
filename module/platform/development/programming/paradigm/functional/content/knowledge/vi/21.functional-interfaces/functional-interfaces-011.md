# Comparator và hợp thành tiêu chí sắp xếp

Một danh sách nhân viên có thể được sắp xếp theo **phòng ban tăng dần**, sau đó **thâm niên giảm dần**, tiếp theo **tên tăng dần** và cuối cùng là **mã nhân viên tăng dần** để hai người có cùng các tiêu chí trước vẫn có thứ tự xác định. Nếu viết một khối `if/else` khổng lồ cho tất cả quy tắc, việc thêm, bớt hoặc đổi ưu tiên sẽ khó kiểm tra. Java cung cấp một giải pháp gần với tư duy lập trình hàm: xem quy tắc so sánh là **một giá trị hàm** và hợp thành từ những tiêu chí nhỏ.

~~~java
import java.util.Comparator;

record Employee(String id, String department, String name, int years) {}

Comparator<Employee> order =
    Comparator.comparing(Employee::department)
        .thenComparing(
            Comparator.comparingInt(Employee::years).reversed()
        )
        .thenComparing(Employee::name)
        .thenComparing(Employee::id);
~~~

Ta không cần tự viết logic “nếu phòng ban bằng nhau thì so thâm niên, rồi tên, rồi mã”: phương thức `thenComparing` đã biểu diễn **thứ tự từ điển (lexicographic ordering)**. Lambda và method reference như `Employee::department` là những hàm lấy khóa; `Comparator.comparing` biến chúng thành tiêu chí có thể hợp thành.

Bài thuộc chương **Giao diện hàm Java** của module **FUNCTIONAL_PROGRAMMING**. Từ một API quen thuộc, ta sẽ luyện cách tư duy về **hàm bậc cao, hợp thành, luật đại số, hàm thuần, dữ liệu bất biến, tác dụng phụ và các đánh đổi khi tối ưu hóa**. Đây cũng là nền để đánh giá những phép biến đổi `map`, `filter`, `fold`/`reduce`, Functor hay Monad: biểu thức hàm có thể gọn, nhưng ngữ nghĩa vẫn phụ thuộc các luật của thao tác cụ thể.

Sau bài học, bạn có thể:

- Đọc và viết đúng `Comparator<T>`, `compare`, `comparing`, `comparingInt`, `comparingLong`, `comparingDouble`, `thenComparing` và `reversed`.
- Thiết kế thứ tự **nhiều tiêu chí**, **khác chiều**, có xử lý `null` và khóa phá hòa (*tie-breaker*) rõ ràng.
- Giải thích hợp đồng của `Comparator`: dấu kết quả, tính phản đối xứng theo dấu, bắc cầu, tính nhất quán khi so sánh bằng 0 và quan hệ với `equals`.
- Phân biệt sắp xếp danh sách ổn định với hành vi khóa của `TreeSet`/`TreeMap`.
- Tránh comparator có tác dụng phụ, phụ thuộc thời gian, đọc dữ liệu thay đổi hoặc tính khóa quá đắt.
- Viết kiểm thử hành vi và những thuộc tính quan trọng thay vì phụ thuộc chi tiết thuật toán sort.

## 1. Comparator là gì trong mô hình hàm?

Trong Java, `Comparator<T>` là **functional interface** biểu diễn quan hệ thứ tự giữa hai giá trị kiểu `T`.

~~~java
@FunctionalInterface
public interface Comparator<T> {
    int compare(T left, T right);
    // Ngoài compare, interface còn có các phương thức hỗ trợ khác.
}
~~~

Đây là chữ ký rút gọn để học; `Comparator` thật còn có các phương thức như `equals`, `reversed` và các phương thức static/default tạo comparator.

Về mặt kiểu:

\[
\operatorname{compare}:T\times T\longrightarrow \mathbb{Z}.
\]

Nhưng **độ lớn cụ thể của số nguyên trả về không quan trọng bằng dấu**:

| `compare(a, b)` | Ý nghĩa |
| --- | --- |
| **Âm** | `a` đứng **trước** `b` |
| **0** | `a` và `b` **tương đương về thứ tự của comparator** |
| **Dương** | `a` đứng **sau** `b` |

~~~java
import java.util.Comparator;

Comparator<Integer> ascending = Integer::compare;

System.out.println(ascending.compare(2, 5) < 0); // true
System.out.println(ascending.compare(5, 2) > 0); // true
System.out.println(ascending.compare(5, 5) == 0); // true
~~~

**Không được** giả định `compare(a,b)` luôn trả đúng `-1`, `0`, `1`: Java chỉ yêu cầu **dấu** phù hợp. Kiểm tra `compare(a,b) < 0` thay vì `compare(a,b) == -1`.

### 1.1. Vì sao đây là functional interface?

Ta có thể truyền một lambda vào mọi API yêu cầu `Comparator<T>`:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

List<String> names = new ArrayList<>(List.of("Lan", "An", "Minh"));
names.sort((left, right) -> left.compareTo(right));

System.out.println(names); // [An, Lan, Minh]
~~~

Phương thức `List.sort` nhận comparator như một **đối số hàm**. Nó quyết định thuật toán sắp xếp; comparator quyết định **ý nghĩa của việc đứng trước/đứng sau**. Đây là ví dụ điển hình về **hàm bậc cao**: thuật toán tổng quát nhận hành vi do người gọi cung cấp.

Comparator không cần biết dữ liệu đến từ REST API, database hay một pipeline Stream. Nó chỉ nhận hai giá trị theo hợp đồng đã định nghĩa.

## 2. Cách viết comparator trực tiếp và lỗi trừ số để so sánh

Một phép so sánh nguyên đơn giản:

~~~java
Comparator<Integer> good = (a, b) -> Integer.compare(a, b);
~~~

Nhưng nhiều người viết:

~~~java
Comparator<Integer> dangerous = (a, b) -> a - b;
~~~

Biểu thức `a - b` **có thể tràn số nguyên**. Trong Java, phép trừ `int` có ngữ nghĩa tràn vòng, nên dấu kết quả có thể sai:

~~~java
int a = 2_000_000_000;
int b = -2_000_000_000;

System.out.println(a > b);                  // true
System.out.println(a - b);                  //  -294967296 (tràn int)
System.out.println(Integer.compare(a, b));  // 1
~~~

Theo thứ tự tăng dần, `a` phải **đứng sau** `b`, nhưng phép trừ cho số âm làm comparator báo ngược.

**Quy tắc:** dùng `Integer.compare`, `Long.compare`, `Double.compare` hoặc các phương thức `Comparator.comparingInt/comparingLong/comparingDouble`; không lấy hiệu hai giá trị tùy ý rồi dùng dấu để so sánh.

~~~java
Comparator<Long> byLong = Long::compare;
Comparator<Double> byDouble = Double::compare;
~~~

Đối với số nguyên kiểu `BigInteger` hoặc `BigDecimal`, dùng phương thức `compareTo` của kiểu tương ứng thay vì chuyển về `int` hoặc `double`.

## 3. `Comparator.comparing`: tách hàm lấy khóa khỏi cách so sánh

Thay vì so sánh trực tiếp hai object trong callback, ta thường cần **lấy một khóa**:

~~~java
record Product(String sku, String name, long priceCents) {}
~~~

So tên tăng dần:

~~~java
Comparator<Product> byName =
    Comparator.comparing(Product::name);
~~~

Đọc theo ba bước:

1. `Product::name` là **hàm lấy khóa** kiểu gần với `Function<Product,String>`.
2. `Comparator.comparing` nhận hàm ấy, rồi tạo **comparator trên Product**.
3. Khi cần so hai `Product`, comparator lấy tên hai object và so tên theo **thứ tự tự nhiên** của `String`.

~~~java
Product a = new Product("A", "Bút", 15_000);
Product b = new Product("B", "Sách", 40_000);

System.out.println(byName.compare(a, b) < 0); // true
~~~

Chữ ký khái niệm của overload phổ biến:

~~~java
static <T, U extends Comparable<? super U>>
Comparator<T> comparing(Function<? super T, ? extends U> keyExtractor)
~~~

`U` là kiểu khóa phải có **thứ tự tự nhiên** (*natural ordering*) thông qua `Comparable`. Đây là ràng buộc kiểu quan trọng: không phải mọi object đều có thứ tự tự nhiên.

### 3.1. Cung cấp comparator riêng cho khóa

Nếu khóa không nên dùng thứ tự tự nhiên mặc định, có overload nhận comparator của khóa:

~~~java
Comparator<Product> byNameIgnoreCase =
    Comparator.comparing(
        Product::name,
        String.CASE_INSENSITIVE_ORDER
    );
~~~

Điều này minh họa hợp thành của **hai hành vi**:

~~~text
Product --name()--> String --CASE_INSENSITIVE_ORDER--> thứ tự
~~~

`CASE_INSENSITIVE_ORDER` không tự xử lý sắp xếp đúng ngôn ngữ, dấu hay quy tắc tên riêng cho mọi locale. Khi cần thứ tự ngôn ngữ tự nhiên, phải chọn chính sách collation phù hợp; phần sau sẽ làm rõ.

### 3.2. So khóa primitive tránh boxing không cần thiết

Java có các hàm lấy khóa chuyên biệt:

~~~java
Comparator<Product> byPrice =
    Comparator.comparingLong(Product::priceCents);

Comparator<Product> byNameLength =
    Comparator.comparingInt(p -> p.name().length());
~~~

`comparingInt` nhận `ToIntFunction<T>`, `comparingLong` nhận `ToLongFunction<T>`, `comparingDouble` nhận `ToDoubleFunction<T>`. Chúng giúp tránh **boxing** khóa primitive thành `Integer`, `Long`, `Double` ở mỗi phép so.

Về ý nghĩa, đó vẫn là **comparator lấy khóa**. Chỉ khác việc khai thác các interface chuyên biệt dành cho primitive.

## 4. `thenComparing`: hợp thành theo thứ tự từ điển

Giả sử nhân viên cần xếp theo phòng ban, rồi tên:

~~~java
record Employee(String id, String department, String name, int years) {}

Comparator<Employee> order =
    Comparator.comparing(Employee::department)
        .thenComparing(Employee::name);
~~~

Quy tắc:

~~~text
So department(a) với department(b):
    nếu khác 0 -> trả ngay kết quả đó
    nếu bằng 0 -> so name(a) với name(b)
~~~

Chữ ký khái niệm:

~~~java
Comparator<T> thenComparing(Comparator<? super T> other)
~~~

`thenComparing` **không thay thế** comparator đầu. Nó tạo một comparator mới dùng `other` làm **bộ phân xử khi tiêu chí trước trả 0**.

### 4.1. Mô hình hàm thuần

~~~java
Comparator<Employee> byDepartment =
    Comparator.comparing(Employee::department);

Comparator<Employee> byName =
    Comparator.comparing(Employee::name);

Comparator<Employee> combined =
    byDepartment.thenComparing(byName);
~~~

Về mặt ý tưởng:

\[
(c_1\diamond c_2)(a,b)=
\begin{cases}
c_1(a,b), & c_1(a,b)\ne0,\\
c_2(a,b), & c_1(a,b)=0.
\end{cases}
\]

Ký hiệu \(\diamond\) biểu diễn **ghép comparator theo ưu tiên**. Không phải phép cộng số học: ta không cộng hai kết quả `compare`.

Một comparator thực hiện việc phân xử theo thứ tự:

~~~java
Comparator<Employee> explicit =
    (left, right) -> {
        int first = left.department().compareTo(right.department());
        if (first != 0) {
            return first;
        }
        return left.name().compareTo(right.name());
    };
~~~

`thenComparing` diễn đạt cùng cấu trúc mà không lặp logic.

### 4.2. Thứ tự tiêu chí có ý nghĩa

~~~java
Comparator<Employee> departmentThenName =
    Comparator.comparing(Employee::department)
        .thenComparing(Employee::name);

Comparator<Employee> nameThenDepartment =
    Comparator.comparing(Employee::name)
        .thenComparing(Employee::department);
~~~

Hai comparator trên **không tương đương nói chung**. Trong biểu thức thứ nhất, phòng ban có ưu tiên cao nhất; trong biểu thức thứ hai, tên có ưu tiên cao nhất.

**Hợp thành comparator có tính ưu tiên**, không phải một phép nối tùy ý có thể hoán vị.

## 5. Sắp xếp nhiều tiêu chí theo các chiều khác nhau

Một yêu cầu phổ biến:

1. `department` **A → Z**.
2. `years` **giảm dần**.
3. `name` **A → Z**.
4. `id` **A → Z** để phá hòa.

~~~java
Comparator<Employee> byDepartment =
    Comparator.comparing(Employee::department);

Comparator<Employee> byYearsDescending =
    Comparator.comparingInt(Employee::years).reversed();

Comparator<Employee> order =
    byDepartment
        .thenComparing(byYearsDescending)
        .thenComparing(Employee::name)
        .thenComparing(Employee::id);
~~~

Đây là cách viết dễ đọc: **mỗi tiêu chí có chiều được định nghĩa tại chỗ**, rồi ghép theo thứ tự ưu tiên.

### 5.1. Bẫy: `.reversed()` đảo toàn bộ comparator trước đó

~~~java
Comparator<Employee> wrongForRequirement =
    Comparator.comparing(Employee::department)
        .thenComparingInt(Employee::years)
        .reversed();
~~~

Khi gọi `reversed()` ở **cuối chuỗi**, Java đảo thứ tự **toàn bộ comparator ghép**: cả `department` lẫn `years` đều bị đảo. Đó **không phải** “phòng ban tăng, thâm niên giảm”.

Hãy đảo **chỉ comparator của trường cần giảm**:

~~~java
Comparator<Employee> intended =
    Comparator.comparing(Employee::department)
        .thenComparing(
            Comparator.comparingInt(Employee::years).reversed()
        );
~~~

Hoặc dùng comparator trên khóa tại chính tiêu chí:

~~~java
Comparator<Employee> departmentsDescending =
    Comparator.comparing(
        Employee::department,
        Comparator.reverseOrder()
    );
~~~

`Comparator.reverseOrder()` là comparator đảo **thứ tự tự nhiên của khóa** và phù hợp cho kiểu khóa `Comparable`. Đừng nhầm với `.reversed()` trên một comparator đã hợp thành nhiều tiêu chí.

### 5.2. Không viết `-value` hoặc `-compare(...)` vô điều kiện

~~~java
// Tránh:
// Comparator<Employee> byYearsDesc = Comparator.comparingInt(e -> -e.years());
~~~

Nếu khóa có thể bằng `Integer.MIN_VALUE`, phép đổi dấu `-value` tràn số và không cho thứ tự mong muốn. Tương tự, dùng `-other.compare(a,b)` có thể tràn nếu kết quả là `Integer.MIN_VALUE`.

**Dùng `.reversed()`** hoặc so thứ tự đối số bằng API phù hợp; các phương thức thư viện diễn đạt đúng ý định mà không phụ thuộc độ lớn một kết quả `compare`.

## 6. Phá hòa (*tie-breaking*) và tính quyết định của thứ tự

Nếu chỉ sắp xếp theo phòng ban và thâm niên, hai nhân viên cùng phòng ban, cùng năm công tác sẽ được comparator đánh giá **bằng nhau về thứ tự**:

~~~java
Comparator<Employee> coarseOrder =
    Comparator.comparing(Employee::department)
        .thenComparingInt(Employee::years);
~~~

`coarseOrder.compare(a,b) == 0` **không chứng minh `a.equals(b)`**. Nó chỉ có nghĩa comparator không phân biệt được hai object theo **những khóa đã chọn**.

Khi UI cần kết quả có thứ tự nhất quán qua các lần lấy dữ liệu, nên thêm khóa phá hòa có ý nghĩa và ổn định:

~~~java
Comparator<Employee> completeOrder =
    Comparator.comparing(Employee::department)
        .thenComparingInt(Employee::years)
        .thenComparing(Employee::name)
        .thenComparing(Employee::id);
~~~

**Lưu ý:** Thêm `id` chỉ khiến thứ tự trở nên phân biệt hoàn toàn **nếu ID thực sự duy nhất và những trường khóa không bất ngờ thay đổi**. Một `id` không duy nhất hoặc có `null` vẫn có thể tạo các cặp comparator bằng 0.

### 6.1. Vì sao ổn định kết quả quan trọng?

Một truy vấn API có thể trả dữ liệu theo thứ tự không xác định trước. Nếu comparator có nhiều nhóm hòa, **các phần tử trong mỗi nhóm có thể xuất hiện theo thứ tự đầu vào**, vốn có thể khác giữa các lần lấy dữ liệu.

Sắp xếp **ổn định** giữ lại thứ tự tương đối của phần tử có `compare == 0`. Nó **không tạo một thứ tự xác định độc lập với input**. Một tie-breaker bằng ID duy nhất mới là công cụ tốt hơn nếu cần thứ tự theo nội dung dữ liệu.

Điều này đặc biệt quan trọng khi phân trang, xuất báo cáo, đồng bộ giao diện và so sánh snapshot.

## 7. `null`: phân biệt null object và null khóa

Java cho phép tham chiếu là `null`; nhiều comparator mặc định **không chấp nhận** điều đó.

~~~java
Comparator<Employee> byName =
    Comparator.comparing(Employee::name);

// byName.compare(null, someEmployee) thường ném NullPointerException.
// Nếu someEmployee.name() == null, so String cũng có thể lỗi.
~~~

Hai loại `null` cần chính sách riêng:

1. **Phần tử `Employee` là `null`.**
2. **Phần tử không null nhưng trường khóa `name` là `null`.**

### 7.1. Cho phép phần tử `null`

~~~java
Comparator<Employee> normal =
    Comparator.comparing(Employee::name);

Comparator<Employee> nullEmployeesLast =
    Comparator.nullsLast(normal);
~~~

`Comparator.nullsLast` đặt **phần tử `null` sau phần tử không null**. Với hai phần tử `null`, nó trả 0 mà không gọi `normal`.

**Bẫy khi nối sau lớp bao null:**

~~~java
// Tránh nếu danh sách có thể chứa hai null:
Comparator<Employee> unsafe =
    Comparator.nullsLast(Comparator.comparing(Employee::name))
        .thenComparing(Employee::id);
~~~

Hai phần tử `null` sẽ hòa ở comparator thứ nhất; `thenComparing(Employee::id)` có thể chạy trên `null`, gây `NullPointerException`.

**Nên ghép toàn bộ tiêu chí trước rồi mới bọc xử lý null của phần tử:**

~~~java
Comparator<Employee> safe =
    Comparator.nullsLast(
        Comparator.comparing(Employee::name)
            .thenComparing(Employee::id)
    );
~~~

Khi ấy **hai phần tử `null`** được xử lý ở lớp ngoài và không đi vào comparator bên trong.

### 7.2. Cho phép trường khóa `null`

Giả sử tên có thể vắng mặt, còn object luôn khác `null`:

~~~java
Comparator<Employee> byNullableName =
    Comparator.comparing(
        Employee::name,
        Comparator.nullsLast(Comparator.naturalOrder())
    );
~~~

`Comparator.nullsLast(...)` ở đây xử lý **khóa `String`** mà `Employee::name` trả ra. Nó **không** tự cho phép phần tử `Employee` là `null`.

### 7.3. Khóa giảm dần nhưng vẫn muốn null nằm cuối

~~~java
record Candidate(String id, Integer score) {}

Comparator<Candidate> descendingScoreNullLast =
    Comparator.comparing(
        Candidate::score,
        Comparator.nullsLast(Comparator.reverseOrder())
    ).thenComparing(Candidate::id);
~~~

Ở đây:

- Những điểm số **không null** được sắp giảm dần.
- `null` vẫn nằm **cuối**, bất kể chiều điểm số.
- `id` phá hòa nếu hai điểm số giống nhau hoặc cả hai đều `null`.

Nếu viết `Comparator.comparing(..., Comparator.nullsFirst(...)).reversed()`, bạn sẽ **đảo luôn vị trí null**; chỉ nên làm vậy khi đó là yêu cầu thực sự.

### 7.4. Không phải dữ liệu nào cũng nên cho phép null

Trong thiết kế theo Functional Programming, có thể **validate đầu vào trước** và biểu diễn giá trị thiếu bằng `Optional` hoặc kiểu miền rõ ràng, thay vì cho phép mọi comparator tự xử lý `null`. `nullsFirst/nullsLast` có ích ở ranh giới dữ liệu, nhưng không thay thế việc định nghĩa hợp đồng về **trạng thái thiếu dữ liệu**.

## 8. Chuỗi, chữ hoa/thường và thứ tự ngôn ngữ

Với `Comparator.comparing(Employee::name)`, Java dùng `String.compareTo` nếu tên là `String`. Đây là **thứ tự từ điển theo các đơn vị UTF-16**, **không phải** tự động sắp đúng theo quy tắc ngôn ngữ tự nhiên của tiếng Việt.

~~~java
Comparator<String> natural = Comparator.naturalOrder();
Comparator<String> insensitive = String.CASE_INSENSITIVE_ORDER;
~~~

`String.CASE_INSENSITIVE_ORDER` phù hợp cho một số nhu cầu kỹ thuật, nhưng không nên gọi nó là phép **collation đa ngôn ngữ hoàn chỉnh**.

### 8.1. Dùng `Collator` nếu nghiệp vụ cần collation theo locale

~~~java
import java.text.Collator;
import java.util.Comparator;
import java.util.Locale;

Collator collator = Collator.getInstance(
    Locale.forLanguageTag("vi-VN")
);

Comparator<String> vietnameseNames =
    (left, right) -> collator.compare(left, right);
~~~

`Collator` so sánh theo quy tắc locale và cấu hình của đối tượng collation, hữu ích cho tên hiển thị. Cần lưu ý:

- Collation có thể phụ thuộc **locale, phiên bản dữ liệu ngôn ngữ và cấu hình độ mạnh**.
- Hai chuỗi khác nhau có thể được coi là tương đương ở một mức collation; nếu cần thứ tự phân biệt hoàn toàn, thêm khóa phá hòa phù hợp.
- `Collator` là đối tượng có cấu hình có thể thay đổi; không nên sửa nó trong khi đang sắp xếp, và không mặc định chia sẻ cùng instance cho nhiều luồng khi chưa xác nhận chính sách thread safety.
- Nếu kết quả phải tái lập giữa các hệ thống, cần kiểm soát phiên bản/đặc tả collation.

Ví dụ dùng comparator tên trong nhân viên:

~~~java
Comparator<Employee> byVietnameseName =
    Comparator.comparing(
        Employee::name,
        (left, right) -> collator.compare(left, right)
    ).thenComparing(Employee::id);
~~~

**Không nên dùng `toLowerCase()` không có locale rồi nghĩ đã giải quyết mọi bài toán sắp xếp Unicode**. Chuyển chữ hoa/thường và sắp xếp theo tiếng nói tự nhiên là hai yêu cầu có thể khác nhau.

### 8.2. Case-insensitive order và TreeSet

~~~java
import java.util.Set;
import java.util.TreeSet;

Set<String> codes = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
System.out.println(codes.add("Ab")); // true
System.out.println(codes.add("aB")); // false
System.out.println(codes.size());    // 1
~~~

Comparator xem `"Ab"` và `"aB"` bằng nhau về thứ tự. **`TreeSet` dựa vào kết quả so sánh bằng 0 để quyết định trùng phần tử**, dù `"Ab".equals("aB")` là `false`. Đây là ví dụ quan trọng của việc Comparator **không nhất thiết nhất quán với equals**.

## 9. Hợp đồng của Comparator: không phải callback int bất kỳ

Java yêu cầu `Comparator` thỏa những tính chất để sắp xếp và cấu trúc dữ liệu có thứ tự hoạt động nhất quán.

Gọi \(c(x,y)\) là `compare(x,y)`, và \(\operatorname{sgn}\) là hàm lấy dấu âm/0/dương. Những điều kiện cốt lõi:

### 9.1. Phản đối xứng theo dấu

\[
\operatorname{sgn}(c(x,y))=-\operatorname{sgn}(c(y,x)).
\]

Nếu `x` đứng trước `y`, thì `y` phải đứng sau `x`. Không yêu cầu **giá trị số nguyên** trả ra là hai số đối nhau; chỉ yêu cầu **dấu** tương ứng.

### 9.2. Tính bắc cầu

Nếu \(c(x,y)>0\) và \(c(y,z)>0\), thì \(c(x,z)>0\). Tương tự với chiều âm theo tính phản đối xứng và bắc cầu.

Một comparator khiến `a < b`, `b < c` nhưng `c < a` không cung cấp thứ tự hợp lệ để thuật toán sort dựa vào.

### 9.3. Tính nhất quán khi trả 0

Nếu \(c(x,y)=0\), thì với mọi `z` trong miền hợp lệ:

\[
\operatorname{sgn}(c(x,z))=\operatorname{sgn}(c(y,z)).
\]

Nói cách khác, hai phần tử comparator coi là bằng nhau về thứ tự phải có **cùng quan hệ thứ tự** với các phần tử khác. Tính chất này bảo đảm các lớp tương đương theo comparator có thứ tự nhất quán.

### 9.4. Nhất quán với `equals`: nên có khi cần Set/Map

**Nhất quán với equals** nghĩa là:

\[
c(x,y)=0 \Longleftrightarrow x.equals(y).
\]

Đây là điều **được khuyến nghị mạnh** khi comparator dùng trong sorted set/map, nhưng **không phải mọi Comparator buộc phải thỏa**. Ví dụ comparator chỉ dựa trên tên có thể hợp lệ về thứ tự dù hai nhân viên khác ID có cùng tên; tuy nhiên, nó có thể tạo hành vi bất ngờ trong `TreeSet`.

**Điểm cốt lõi:** hợp đồng sắp xếp yêu cầu các tính chất **thứ tự**, còn khái niệm **đồng nhất dữ liệu miền** của `equals` có thể khác. Nếu có khác biệt, phải hiểu và ghi rõ hậu quả.

## 10. Comparator sai luật có thể làm sort thất bại

Một ví dụ vòng tròn trên các giá trị 0, 1, 2:

~~~java
Comparator<Integer> cyclic = (a, b) -> {
    if (a.equals(b)) return 0;
    return ((a + 1) % 3 == b) ? -1 : 1;
};
~~~

Theo comparator này:

~~~text
0 < 1
1 < 2
2 < 0
~~~

Nó **không bắc cầu**, vì `0 < 1`, `1 < 2` mà `0 > 2`. Đây **không phải Comparator hợp lệ** theo hợp đồng của Java.

Với comparator vi phạm hợp đồng, một số thuật toán sort của JDK **có thể ném** `IllegalArgumentException` với thông báo về việc phương thức so sánh vi phạm hợp đồng tổng quát. Nhưng **không được dựa vào việc ngoại lệ chắc chắn xuất hiện**: trường hợp nhỏ có thể sắp xếp xong mà không phát hiện sự không nhất quán, hoặc trả kết quả không có ý nghĩa ổn định.

Vì vậy, **không nên chỉ kiểm tra “đã gọi `sort` mà không lỗi”** để kết luận comparator đúng. Hãy kiểm tra các tính chất của quan hệ thứ tự bằng test và dữ liệu biên.

## 11. Sắp xếp danh sách: tác dụng phụ hay giá trị mới?

Java có nhiều API:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

List<Integer> source = new ArrayList<>(List.of(3, 1, 2));
source.sort(Comparator.naturalOrder());

System.out.println(source); // [1, 2, 3]
~~~

`List.sort` **sửa thứ tự phần tử trên chính danh sách**. Đây là tác dụng thay đổi dữ liệu mà người có tham chiếu tới danh sách có thể quan sát.

Nếu muốn giữ input không đổi:

~~~java
List<Integer> input = List.of(3, 1, 2);

List<Integer> sortedCopy = input.stream()
    .sorted(Comparator.naturalOrder())
    .toList();

System.out.println(input);      // [3, 1, 2]
System.out.println(sortedCopy); // [1, 2, 3]
~~~

`Stream.sorted` là **phép trung gian có trạng thái** (*stateful intermediate operation*); nó mô tả sắp xếp và thường thực hiện khi pipeline có terminal operation như `toList`. `Stream.toList()` (Java 16+) trả danh sách không cho phép sửa bằng các phương thức mutating; **không đồng nghĩa các object phần tử bên trong tự động bất biến**.

### 11.1. Sort có ổn định hay không?

Trong Java, `List.sort` được quy định **ổn định** (*stable*): nếu comparator trả 0 cho hai phần tử, thứ tự tương đối của chúng trong danh sách không bị đảo.

`Stream.sorted` cũng có bảo đảm ổn định **đối với stream có encounter order (ordered streams)**. Với stream **unordered**, tính ổn định không được đảm bảo.

~~~java
record Task(String id, int priority) {}

List<Task> tasks = List.of(
    new Task("A", 1),
    new Task("B", 2),
    new Task("C", 1)
);

List<Task> sorted = tasks.stream()
    .sorted(Comparator.comparingInt(Task::priority))
    .toList();

// Trong stream có encounter order này, A vẫn đứng trước C.
~~~

Sự ổn định **chỉ bảo toàn thứ tự đầu vào trong nhóm hòa**, không thay thế khóa phá hòa nếu input được lấy từ một nguồn có thứ tự không xác định.

### 11.2. `Collections.sort` và copy

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<Integer> input = List.of(4, 1, 3);
List<Integer> copy = new ArrayList<>(input);
Collections.sort(copy);

System.out.println(input); // [4, 1, 3]
System.out.println(copy);  // [1, 3, 4]
~~~

`Collections.sort` thay đổi list được cung cấp; việc **copy trước** giúp tách khỏi dữ liệu đầu vào. Chọn `List.sort`, `Collections.sort` hay Stream dựa trên hợp đồng API, tính bất biến mong muốn và nhu cầu hiệu năng, không chỉ dựa vào độ ngắn cú pháp.

## 12. TreeSet/TreeMap: `compare == 0` ảnh hưởng tới dữ liệu

Với `TreeSet` và `TreeMap`, comparator **không chỉ phục vụ trình bày thứ tự**. Nó là một phần quan trọng của cơ chế định danh khóa trong cấu trúc có thứ tự.

~~~java
import java.util.Comparator;
import java.util.TreeSet;

record Person(String id, String name) {}

Comparator<Person> byName = Comparator.comparing(Person::name);

TreeSet<Person> people = new TreeSet<>(byName);
System.out.println(people.add(new Person("P01", "Lan"))); // true
System.out.println(people.add(new Person("P02", "Lan"))); // false
System.out.println(people.size());                        // 1
~~~

Hai bản ghi khác nhau về ID, và `record` có `equals` theo cả ID lẫn tên. Nhưng comparator chỉ so tên và cho **0**, nên `TreeSet` coi chúng là **tương đương theo khóa thứ tự**, không giữ cả hai.

### 12.1. Khi dùng `TreeMap`

~~~java
import java.util.Comparator;
import java.util.TreeMap;

TreeMap<String, Integer> map =
    new TreeMap<>(String.CASE_INSENSITIVE_ORDER);

map.put("id", 1);
map.put("ID", 2);

System.out.println(map.size());    // 1
System.out.println(map.get("Id")); // 2
~~~

Comparator xem ba cách viết này bằng nhau về thứ tự, nên chúng được xử lý như **cùng khóa** trong `TreeMap`. Điều này có thể là tính năng mong muốn cho mã không phân biệt hoa/thường, nhưng phải được thiết kế có chủ đích.

### 12.2. Cách chọn comparator cho sorted collections

- Nếu muốn **không mất bản ghi khác ID**, thêm ID vào comparator ở nơi thích hợp.
- Nếu muốn **khóa không phân biệt hoa/thường**, dùng comparator phù hợp và hiểu rõ việc các chuỗi khác nhau có thể được coi là một khóa.
- Nếu domain dùng `equals` theo ID nhưng comparator theo tên, nên cân nhắc thiết kế **hai cấu trúc khác nhau**: `Map<ID,Person>` để định danh, và `List<Person>` được sort để hiển thị.
- Không thay đổi trường làm khóa sort của một object **sau khi** đưa vào `TreeSet` hoặc làm key trong `TreeMap` mà không quản lý lại cấu trúc. Thứ tự nội bộ có thể không còn tương thích với comparator.

**Không có một comparator duy nhất phù hợp cho mọi mục đích.** Sort UI và định danh khóa trong sorted set/map có hợp đồng khác nhau.

## 13. So sánh số dấu phẩy động: `NaN` và `-0.0`

Với kiểu `double`, so sánh không chỉ đơn giản là dấu `<` hoặc `>`:

~~~java
import java.util.Comparator;

Comparator<Double> numeric = Double::compare;

System.out.println(Double.compare(Double.NaN, Double.POSITIVE_INFINITY) > 0);
// true

System.out.println(Double.compare(-0.0, +0.0) < 0);
// true
~~~

`Double.compare` có một thứ tự dùng được cho sorting:

- `-0.0` được phân biệt với `+0.0`, với `-0.0` đứng trước.
- `NaN` được coi là lớn hơn các giá trị double khác, kể cả `+Infinity`, theo quy tắc của phương thức.
- Các giá trị `NaN` được coi là bằng nhau bởi `Double.compare` cho mục đích so sánh này.

~~~java
record Measure(String id, double value) {}

Comparator<Measure> byValue =
    Comparator.comparingDouble(Measure::value);
~~~

Trong báo cáo đo lường, `NaN` thường có ý nghĩa **dữ liệu đo không hợp lệ hoặc không xác định**, chứ không phải một giá trị cần tự động đứng cuối cùng như con số lớn nhất. Nếu hợp đồng nghiệp vụ không cho phép `NaN`/Infinity, nên **validate dữ liệu trước khi sort**.

### 13.1. Không tự viết comparator bằng toán tử `==` và `<`

~~~java
// Sai hợp đồng khi gặp NaN:
Comparator<Double> wrong = (a, b) -> {
    if (a < b) return -1;
    if (a > b) return 1;
    return 0;
};
~~~

Với `NaN`, cả `<` và `>` đều false; comparator trên có thể trả 0 giữa `NaN` và các số khác, trong khi các số đó lại có quan hệ khác nhau với nhau. Điều này phá tính **nhất quán của nhóm so sánh bằng 0**.

Sử dụng `Double.compare`/`comparingDouble` hoặc một chính sách miền được thiết kế rõ, rồi kiểm thử các giá trị biên.

## 14. Comparator phải ổn định, không gây tác dụng phụ

Comparator có thể được gọi **nhiều lần, theo thứ tự không thuận tiện để dự đoán**, tùy thuật toán và bộ dữ liệu. Nó **không phải callback có số lượt gọi xác định**.

Ví dụ nguy hiểm:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.Comparator;

AtomicInteger counter = new AtomicInteger();

Comparator<String> unstable = (a, b) -> {
    int call = counter.incrementAndGet();
    return (call % 2 == 0) ? a.compareTo(b) : b.compareTo(a);
};
~~~

Cùng cặp `a`, `b` có thể được sắp tăng ở lần này nhưng giảm ở lần khác. Comparator vi phạm các tính chất thứ tự, làm kết quả khó dự đoán và có thể khiến thuật toán sort báo lỗi.

### 14.1. Không đọc đồng hồ, random hoặc trạng thái thay đổi trong compare

~~~java
// Không nên:
// Comparator<Task> byDeadline = (a, b) ->
//     Long.compare(a.timeLeft(System.currentTimeMillis()),
//                  b.timeLeft(System.currentTimeMillis()));
~~~

Không chỉ comparator tốn chi phí; đồng hồ thay đổi trong quá trình sort, tạo khả năng kết quả so sánh cùng cặp không nhất quán.

**Giải pháp:** đọc một **snapshot thời gian** một lần ở ranh giới, rồi so một khóa được tính theo snapshot ấy.

~~~java
record Task(String id, long deadlineEpochMillis) {}

long nowMillis = System.currentTimeMillis(); // lấy một lần ở biên

Comparator<Task> byTimeRemaining =
    Comparator.comparingLong(
        task -> task.deadlineEpochMillis() - nowMillis
    );
~~~

Ví dụ minh họa cách cố định thời gian. Nếu hai timestamp cực trị có thể gây tràn khi trừ, nên **so trực tiếp deadline** hoặc dùng biểu diễn số học phù hợp; khi cùng trừ một `nowMillis` cố định mà không tràn, thứ tự bằng với thứ tự deadline.

~~~java
Comparator<Task> saferByDeadline =
    Comparator.comparingLong(Task::deadlineEpochMillis);
~~~

Đây là một trường hợp thú vị: **tối ưu thiết kế tốt nhất có thể là loại bỏ hoàn toàn phép tính hiệu** vì nó không cần để xác định thứ tự.

### 14.2. Không gọi database trong comparator

~~~text
sort(items, (a,b) -> compare(repository.loadScore(a),
                             repository.loadScore(b)))
~~~

Một comparator có I/O khiến sorting phụ thuộc mạng, thứ tự gọi, lỗi tạm thời và thay đổi dữ liệu giữa các lần đọc. Số lần đọc có thể lớn vì thuật toán cần nhiều phép so.

Thay thế:

1. Nạp **snapshot khóa cần thiết** trước khi sort.
2. Validate khóa/giải quyết chính sách thiếu dữ liệu.
3. Dùng comparator **thuần trên dữ liệu đã nạp**.
4. Chỉ thực hiện I/O xuất kết quả ở ranh giới ứng dụng.

Đây là mẫu **functional core, imperative shell**: phần xử lý thứ tự không chịu tác dụng phụ ẩn.

## 15. Comparator và dữ liệu bất biến

Giả sử một `TreeSet` chứa object có trường `priority` có thể sửa:

~~~java
final class MutableTask {
    final String id;
    int priority;

    MutableTask(String id, int priority) {
        this.id = id;
        this.priority = priority;
    }
}
~~~

Nếu comparator dùng `priority` và code thay đổi `priority` của object **đang nằm trong TreeSet**, cây có thể không còn được tổ chức phù hợp với thứ tự mới. Kết quả `contains`, `remove` hoặc duyệt có thể gây bất ngờ.

~~~java
import java.util.Comparator;
import java.util.TreeSet;

Comparator<MutableTask> order =
    Comparator.comparingInt(task -> task.priority);

TreeSet<MutableTask> set = new TreeSet<>(order);
MutableTask a = new MutableTask("A", 10);
MutableTask b = new MutableTask("B", 20);
set.add(a);
set.add(b);

// Không nên sửa khóa sắp xếp khi phần tử còn trong set.
a.priority = 30;
~~~

Một phương án là dùng **`record` hoặc class bất biến** và **tạo giá trị mới** khi trạng thái đổi:

~~~java
record TaskSnapshot(String id, int priority) {}

TaskSnapshot before = new TaskSnapshot("A", 10);
TaskSnapshot after = new TaskSnapshot(before.id(), 30);
~~~

Khi cần thay khóa trong sorted set, gỡ phần tử cũ và thêm phần tử mới theo chính sách phù hợp. Dữ liệu bất biến giúp comparator quan sát các khóa ổn định trong suốt quá trình sort; tuy nhiên, nếu comparator đọc một trạng thái ngoài có thể thay đổi, **bất biến của phần tử thôi vẫn chưa đủ**.

## 16. Chi phí lấy khóa và tối ưu hóa có kiểm soát

Sorting thường cần số phép so sánh cỡ \(O(n\log n)\) trong các thuật toán tổng quát thông dụng. Với `Comparator.comparing`, **hàm lấy khóa có thể được gọi nhiều lần** cho cùng phần tử.

~~~java
Comparator<Document> byScore =
    Comparator.comparingInt(Document::calculateExpensiveScore);
~~~

Ở đây `Document` là kiểu giả định có hàm `calculateExpensiveScore`. Nếu tính score đắt, gọi lặp lại có thể chi phối tổng thời gian.

**Giải pháp:** tính khóa **một lần** ở bước chuẩn bị, rồi sort theo khóa lưu trong một object bất biến.

~~~java
import java.util.Comparator;
import java.util.List;

record Document(String id, String content) {}
record Ranked(Document document, int score) {}

static int score(Document d) {
    return d.content().length();
}

static List<Document> sortedByScore(List<Document> input) {
    return input.stream()
        .map(doc -> new Ranked(doc, score(doc)))
        .sorted(
            Comparator.comparingInt(Ranked::score)
                .thenComparing(r -> r.document().id())
        )
        .map(Ranked::document)
        .toList();
}
~~~

Mẫu này thường được gọi là **decorate–sort–undecorate**:

~~~text
Document -> (Document, Key) -> sắp xếp theo Key -> Document
             tính một lần       chỉ đọc Key
~~~

**Đánh đổi:** cần thêm bộ nhớ để giữ các khóa và object trung gian; với khóa rất rẻ, cách này có thể chậm hơn do cấp phát. Hãy đo trên dữ liệu thực tế, không tối ưu theo phỏng đoán.

### 16.1. Ghi nhớ chiều so sánh khóa primitive

Nếu phải so nhiều trường `long`, `int`, `double`, sử dụng `thenComparingLong`, `thenComparingInt`, `thenComparingDouble` khi cùng chiều tăng dần; khi muốn một trường giảm dần, truyền comparator phụ được `.reversed()`:

~~~java
Comparator<Employee> order =
    Comparator.comparing(Employee::department)
        .thenComparing(
            Comparator.comparingInt(Employee::years).reversed()
        );
~~~

Điều này thường dễ hiểu và khó nhầm chiều hơn việc thao tác số âm thủ công.

## 17. Đừng nhầm sort, filter, grouping và aggregation

Comparator trả lời **“hai phần tử nào đứng trước?”**, không trả lời **“phần tử nào được giữ?”** hoặc **“các phần tử thuộc nhóm nào?”**

~~~java
import java.util.List;
import java.util.Comparator;

record Order(String id, String department, int quantity) {}

List<Order> orders = List.of(
    new Order("O1", "A", 3),
    new Order("O2", "B", 1),
    new Order("O3", "A", 2)
);

List<Order> filteredAndSorted = orders.stream()
    .filter(order -> order.quantity() >= 2)
    .sorted(
        Comparator.comparing(Order::department)
            .thenComparing(Order::id)
    )
    .toList();
~~~

Trong pipeline:

- `filter` nhận `Predicate<Order>` để **chọn phần tử**.
- `sorted` nhận `Comparator<Order>` để **xác định thứ tự**.
- `map` nhận hàm đổi dữ liệu `Function<A,B>`.
- `collect`/`reduce` dùng để **tổng hợp** theo một phép toán thích hợp.

Các thao tác này có thể hợp thành nhờ kiểu rõ ràng. Nhưng **không thể thay tùy ý** một bước bằng bước khác: sort thay đổi thứ tự quan sát; filter thay đổi tập dữ liệu; reduce có thể cần luật kết hợp khi tối ưu hay xử lý song song.

### 17.1. Sort rồi lấy top K

~~~java
List<Order> topTwo = orders.stream()
    .sorted(
        Comparator.comparingInt(Order::quantity).reversed()
            .thenComparing(Order::id)
    )
    .limit(2)
    .toList();
~~~

Ở đây sắp giảm theo quantity rồi chọn hai phần tử đầu. Tie-breaker bằng ID giúp **kết quả top K xác định theo dữ liệu** khi các số lượng bằng nhau.

Với tập dữ liệu cực lớn và K rất nhỏ, việc sort toàn bộ có thể không phải phương án hiệu năng tối ưu; có thể dùng heap hoặc thuật toán chọn top K phù hợp, nhưng vẫn phải định nghĩa comparator và chính sách hòa nhất quán.

## 18. Case study hoàn chỉnh: thứ tự nhân viên có thể giải thích

Đặt yêu cầu cho một báo cáo nhân sự nội bộ:

1. Phòng ban **tăng dần**.
2. Trong cùng phòng ban, người nhiều năm công tác hơn đứng **trước**.
3. Trong cùng số năm, tên **tăng dần**.
4. Nếu vẫn hòa, dùng **ID tăng dần**.

Ví dụ Java 17 độc lập:

~~~java
import java.util.Comparator;
import java.util.List;

public final class EmployeeSortingDemo {
    record Employee(
        String id,
        String department,
        String name,
        int years
    ) {}

    private static final Comparator<Employee> BY_DEPARTMENT =
        Comparator.comparing(Employee::department);

    private static final Comparator<Employee> BY_YEARS_DESC =
        Comparator.comparingInt(Employee::years).reversed();

    private static final Comparator<Employee> DISPLAY_ORDER =
        BY_DEPARTMENT
            .thenComparing(BY_YEARS_DESC)
            .thenComparing(Employee::name)
            .thenComparing(Employee::id);

    public static void main(String[] args) {
        List<Employee> employees = List.of(
            new Employee("E01", "Tech", "An", 5),
            new Employee("E02", "Sales", "Binh", 4),
            new Employee("E03", "Tech", "Linh", 3),
            new Employee("E04", "Tech", "Mai", 5),
            new Employee("E05", "Sales", "Hoa", 4)
        );

        List<Employee> sorted = employees.stream()
            .sorted(DISPLAY_ORDER)
            .toList();

        sorted.forEach(employee ->
            System.out.println(employee.id())
        );

        System.out.println("Original first: " + employees.get(0).id());
    }
}
~~~

Kết quả:

~~~text
E02
E05
E01
E04
E03
Original first: E01
~~~

Diễn giải:

- `Sales` đứng trước `Tech` trong thứ tự tự nhiên của các chuỗi ASCII ở ví dụ.
- Hai nhân viên Sales cùng `years=4`, nên tên `Binh` đứng trước `Hoa`.
- Trong Tech, người có 5 năm đứng trước người có 3 năm.
- `An` đứng trước `Mai` trong nhóm Tech cùng 5 năm.
- `id` không thay đổi thứ tự của tập mẫu này, nhưng là **khóa phá hòa cuối** khi các khóa trước trùng.
- Danh sách `employees` ban đầu vẫn có phần tử đầu `E01`, vì ví dụ dùng `stream().sorted().toList()` thay vì sửa list đầu vào.

### 18.1. Thiết kế comparator như một đặc tả nghiệp vụ nhỏ

Một comparator nhiều tầng có thể được xem là một **đặc tả thứ tự**:

~~~text
OrderSpec:
  department ASC
  years DESC
  name ASC
  id ASC
~~~

Đặc tả có thể được xây từ các comparator nhỏ có tên mô tả nghiệp vụ. Khi yêu cầu đổi thành phòng ban giảm dần nhưng thâm niên vẫn giảm dần, chỉ cần thay đúng comparator cho phòng ban, không đặt `.reversed()` lên toàn chuỗi một cách vô tình.

Nếu thứ tự được chọn bằng cấu hình từ client, cần **giới hạn danh sách trường và chiều được phép**. Không cho đầu vào từ mạng tùy ý chỉ định phương thức reflection hoặc đoạn code được thực thi trong comparator.

## 19. Kiểm thử comparator theo ví dụ và theo luật

Một bài kiểm thử tốt không nên chỉ kiểm tra **một danh sách mẫu đã sort**, mà còn xét hợp đồng của quan hệ so sánh.

### 19.1. Test kết quả ưu tiên khóa

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Comparator;

class EmployeeOrderTest {
    record Employee(String id, String department, String name, int years) {}

    static final Comparator<Employee> ORDER =
        Comparator.comparing(Employee::department)
            .thenComparing(
                Comparator.comparingInt(Employee::years).reversed()
            )
            .thenComparing(Employee::name)
            .thenComparing(Employee::id);

    @org.junit.jupiter.api.Test
    void ordersDepartmentBeforeYears() {
        Employee sales = new Employee("S1", "Sales", "Lan", 1);
        Employee tech = new Employee("T1", "Tech", "An", 20);

        assertTrue(ORDER.compare(sales, tech) < 0);
    }

    @org.junit.jupiter.api.Test
    void ordersYearsDescendingWithinDepartment() {
        Employee more = new Employee("A", "Tech", "An", 10);
        Employee less = new Employee("B", "Tech", "An", 2);

        assertTrue(ORDER.compare(more, less) < 0);
    }

    @org.junit.jupiter.api.Test
    void usesIdAsFinalTieBreaker() {
        Employee first = new Employee("E01", "Tech", "An", 3);
        Employee second = new Employee("E02", "Tech", "An", 3);

        assertTrue(ORDER.compare(first, second) < 0);
    }
}
~~~

Mã minh họa JUnit Jupiter và cần dependency JUnit nếu chạy trong dự án thật. Test theo **ý nghĩa nghiệp vụ** làm lỗi đặt sai `.reversed()` xuất hiện sớm.

### 19.2. Kiểm tra luật cho tập dữ liệu mẫu

Với mỗi cặp `x`, `y`:

~~~text
sgn(compare(x,y)) == -sgn(compare(y,x))
compare(x,x) == 0
~~~

Với mỗi bộ ba `x`, `y`, `z`, kiểm tra:

~~~text
Nếu compare(x,y) > 0 và compare(y,z) > 0
thì compare(x,z) > 0.

Nếu compare(x,y) == 0
thì sgn(compare(x,z)) == sgn(compare(y,z)).
~~~

Đây là những tiêu chí rất thích hợp cho **property-based testing** trên dữ liệu sinh ra từ miền hợp lệ. Việc kiểm tra trên một số hữu hạn đầu vào **không phải chứng minh tổng quát**, nhưng có thể phát hiện lỗi tràn số, sai thứ tự và comparator dựa trên trạng thái.

### 19.3. Kiểm thử với trường hợp biên

- `Integer.MIN_VALUE` và `Integer.MAX_VALUE` để phát hiện sai lầm dùng `a-b`.
- Hai bản ghi **trùng các khóa trước** nhưng khác ID.
- Khóa `null` và phần tử `null` nếu hợp đồng cho phép.
- `Double.NaN`, `-0.0`, `+0.0`, `Infinity` nếu sort `double`.
- Giá trị Unicode có dấu, tên gần giống nhau, chữ hoa/thường.
- Danh sách rỗng, một phần tử, tất cả khóa bằng nhau.
- Dữ liệu cùng nội dung nhưng **thứ tự đầu vào khác nhau**, nếu yêu cầu đầu ra xác định độc lập với input.

**Không cần kiểm thử tên lớp runtime của lambda hoặc cấu trúc `Comparator` được JDK sinh ra**. Điều quan trọng là kết quả quan sát và luật thứ tự.

## 20. Đánh đổi khi hợp thành Comparator trong hệ thống thực tế

Việc ghép tiêu chí bằng `thenComparing` rất thuận tiện, nhưng không thay thế các quyết định thiết kế:

| Bối cảnh | Lựa chọn hợp lý | Đánh đổi/giới hạn |
| --- | --- | --- |
| Danh sách nhỏ trong UI | `stream().sorted(comparator).toList()` | Dễ đọc, nhưng cần bộ nhớ cho kết quả |
| Danh sách mutable cần sort tại chỗ | `list.sort(comparator)` | Sửa thứ tự input; bên giữ tham chiếu quan sát thay đổi |
| Dữ liệu có nhiều khóa nullable | `comparing(..., nullsFirst/nullsLast)` | Phải định nghĩa null element khác null key |
| Báo cáo đa ngôn ngữ | `Collator` cấu hình locale | Chi phí so sánh, khả năng khác theo cấu hình/phiên bản |
| Dữ liệu rất lớn | Tính trước key hoặc sort ở database | Cần đo hiệu năng, thống nhất semantics với hệ dữ liệu |
| Truy vấn phân trang | Thứ tự có tie-breaker duy nhất | Nếu dữ liệu đổi giữa các trang vẫn cần chiến lược cursor/snapshot |
| Sorted Set/Map | Comparator phù hợp quan hệ đồng nhất khóa | `compare == 0` có thể loại/gộp giá trị khác nhau |
| Sort song song | Comparator thuần, khóa bất biến, không chia sẻ mutable Collator | Không tự bảo đảm kết quả giống nhau nếu comparator không đúng luật |

### 20.1. Sắp xếp trong database và Java có thể khác

Một câu `ORDER BY department ASC, years DESC` ở database **không mặc định tương đương hoàn toàn** với Java comparator:

- Database có thể dùng **collation** khác cho chuỗi.
- Chính sách `NULLS FIRST/LAST` có thể khác, tùy hệ quản trị.
- Kiểu số và phép so sánh có ngữ nghĩa khác ở những trường hợp biên.
- Các hàng hòa có thể được trả **không theo một thứ tự cố định** nếu thiếu khóa phá hòa.

Nếu ứng dụng phân trang bằng SQL nhưng sort bổ sung trong Java, hai lớp phải có **hợp đồng thứ tự thống nhất**; không nên giả định Java `String.compareTo` giống collation database.

### 20.2. Khi cần gom nhóm, đừng giả làm sort

Nếu mục tiêu là tổng doanh thu theo phòng ban, một `groupingBy` kết hợp `reducing` hoặc tổng hợp phù hợp thường đúng nghĩa hơn sort rồi đi tìm các đoạn liên tiếp. Sắp xếp là **xác định thứ tự**, không phải bản thân phép **tính tổng**.

Một phép cộng trong `reduce` có thể có vấn đề tính kết hợp với số dấu phẩy động; đó là một giả thiết riêng, không được “sửa” chỉ bằng dùng Comparator đúng luật.

## 21. Các ngộ nhận dễ gây lỗi

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`compare` phải trả -1, 0 hoặc 1.” | Hợp đồng dựa trên **dấu** âm/0/dương; không yêu cầu độ lớn cố định. |
| “So số nguyên bằng `a-b` luôn đúng.” | Có thể tràn `int`; dùng `Integer.compare`/`comparingInt`. |
| “`thenComparing` là cộng hai tiêu chí.” | Nó chỉ gọi tiêu chí sau khi tiêu chí trước trả 0. |
| “`.reversed()` ở cuối chỉ đảo trường vừa thêm.” | Nó đảo **toàn bộ comparator ghép** đến thời điểm gọi. |
| “Đảo chiều bằng `-key` luôn an toàn.” | Có thể tràn khi key là số nguyên nhỏ nhất. |
| “`compare(a,b)==0` nghĩa là `a.equals(b)`.” | Comparator có thể xem hai object khác nhau là tương đương về thứ tự. |
| “Sort ổn định tạo thứ tự xác định bất kể input.” | Nó giữ thứ tự input của nhóm hòa; cần tie-breaker để ổn định độc lập với nguồn. |
| “`nullsLast` của khóa sẽ xử lý luôn null object.” | Null phần tử và null khóa cần được bọc ở **hai cấp khác nhau**. |
| “Bọc `nullsLast` trước rồi `thenComparing` vẫn an toàn với hai null.” | Comparator phụ có thể bị gọi với null; ghép tiêu chí trước, bọc null ngoài. |
| “`TreeSet` dùng `equals` để quyết định trùng phần tử.” | Với cấu trúc có thứ tự, comparator trả 0 quyết định tương đương khóa. |
| “Comparator không bắc cầu sẽ luôn ném exception.” | Lỗi có thể bị phát hiện hoặc không; không có bảo đảm phát hiện đầy đủ. |
| “Comparator lấy khóa bằng cách gọi I/O sẽ cho kết quả như lấy snapshot.” | Dữ liệu có thể thay đổi giữa các phép so và gây hiệu ứng, độ trễ. |
| “`String.compareTo` là thứ tự ngôn ngữ tiếng Việt.” | Nó dựa trên thứ tự `String` trong Java, không phải collation locale. |
| “`stream().sorted()` sửa danh sách đầu vào.” | Nó tạo luồng sắp xếp cho kết quả, không sắp tại chỗ danh sách nguồn. |
| “Comparator đúng luật là đương nhiên hàm thuần.” | Hợp đồng thứ tự cần ổn định; callback vẫn có thể chứa tác dụng phụ nếu viết sai. |

## 22. Bài tập thực hành có lời giải

### Bài 1 — So sánh số nguyên không tràn

Viết một comparator tăng dần cho `Integer` mà không dùng `a-b`.

**Lời giải:**

~~~java
Comparator<Integer> byNumber = Integer::compare;
~~~

Hoặc dùng `Comparator.naturalOrder()` khi kiểu và ngữ cảnh suy luận phù hợp. Cả hai diễn đạt thứ tự tăng của số nguyên mà không tràn do phép trừ thủ công.

### Bài 2 — Thứ tự hai khóa

Cho:

~~~java
record Product(String code, long price) {}
~~~

Hãy sắp sản phẩm theo **giá tăng**, rồi **mã tăng**.

**Lời giải:**

~~~java
Comparator<Product> order =
    Comparator.comparingLong(Product::price)
        .thenComparing(Product::code);
~~~

Khi hai giá bằng nhau, comparator mới dùng mã để phân xử.

### Bài 3 — Chỉ đảo tiêu chí thứ hai

Cho `Employee(id, department, name, years)`. Viết thứ tự: **phòng ban tăng, thâm niên giảm**. Chỉ ra lỗi của `.thenComparingInt(Employee::years).reversed()`.

**Lời giải:**

~~~java
Comparator<Employee> order =
    Comparator.comparing(Employee::department)
        .thenComparing(
            Comparator.comparingInt(Employee::years).reversed()
        );
~~~

`.reversed()` ở cuối toàn chuỗi sẽ đảo **cả phòng ban**, không đúng yêu cầu.

### Bài 4 — Hai null trong danh sách

Vì sao comparator sau có nguy cơ gây lỗi khi so **hai phần tử null**?

~~~java
Comparator<Employee> c =
    Comparator.nullsLast(Comparator.comparing(Employee::name))
        .thenComparing(Employee::id);
~~~

**Lời giải:** `nullsLast` trả 0 khi cả hai phần tử null; `thenComparing` sau đó gọi `Employee::id` trên hai giá trị null. Ghép tiêu chí trước rồi bọc:

~~~java
Comparator<Employee> safe =
    Comparator.nullsLast(
        Comparator.comparing(Employee::name)
            .thenComparing(Employee::id)
    );
~~~

### Bài 5 — Null khóa và chiều giảm

Cho:

~~~java
record Candidate(String id, Integer score) {}
~~~

Viết thứ tự **điểm giảm**, điểm `null` **cuối**, rồi ID tăng.

**Lời giải:**

~~~java
Comparator<Candidate> order =
    Comparator.comparing(
        Candidate::score,
        Comparator.nullsLast(Comparator.reverseOrder())
    ).thenComparing(Candidate::id);
~~~

Đừng đảo toàn bộ comparator bằng `.reversed()`, vì điều đó có thể đưa `null` lên trước.

### Bài 6 — TreeSet làm “mất” dữ liệu

~~~java
TreeSet<Person> people =
    new TreeSet<>(Comparator.comparing(Person::name));

people.add(new Person("P01", "Lan"));
people.add(new Person("P02", "Lan"));
~~~

Giả sử `Person` là record gồm ID và tên. Có bao nhiêu phần tử?

**Lời giải:** **1**, vì comparator chỉ so tên và xem hai record tương đương (`compare == 0`). Nếu muốn giữ cả hai theo ID, thêm `.thenComparing(Person::id)` hoặc dùng cấu trúc định danh bằng ID riêng.

### Bài 7 — Sort ổn định và tie-breaker

Danh sách đầu vào `[A(priority=2), B(priority=1), C(priority=2)]` được sắp bằng `List.sort(Comparator.comparingInt(Task::priority))`. Thứ tự dự kiến là gì, và có bảo đảm nếu đầu vào đổi thành `[C,B,A]` thì nhóm priority=2 vẫn có A trước C không?

**Lời giải:** với input đầu, kết quả là `[B,A,C]`. Nếu input đổi thành `[C,B,A]`, kết quả stable sort là `[B,C,A]`. Tính ổn định giữ **thứ tự tương đối từ đầu vào**, không ấn định A trước C. Thêm `.thenComparing(Task::id)` nếu cần thứ tự theo ID.

### Bài 8 — Comparator vòng tròn

Một quy tắc cho rằng `0<1`, `1<2`, `2<0`. Nó vi phạm luật nào và có thể dùng cho `List.sort` không?

**Lời giải:** vi phạm **tính bắc cầu**. Đây không phải quan hệ thứ tự hợp lệ để `Comparator` phục vụ sort. Thuật toán có thể ném lỗi hoặc không, nhưng không thể dựa vào kết quả để biểu diễn thứ tự đúng.

### Bài 9 — Đọc đồng hồ trong comparator

Một comparator mỗi lần so lại lấy `System.currentTimeMillis()` và biến đổi thời gian còn lại của hai task. Vì sao không nên làm vậy?

**Lời giải:** dữ liệu phụ thuộc thời điểm có thể thay đổi giữa nhiều lần gọi comparator, làm thứ tự không ổn định. Hãy đọc **một snapshot thời gian** trước khi sort hoặc so deadline cố định trực tiếp. Comparator nên là hàm thuần trên dữ liệu ổn định.

### Bài 10 — Đọc kết quả sắp xếp nhiều trường

Cho danh sách:

~~~text
E01, Tech, An,   5 năm
E02, Sales,Binh, 4 năm
E03, Tech, Linh, 3 năm
E04, Tech, Mai,  5 năm
E05, Sales,Hoa,  4 năm
~~~

Sắp theo phòng ban tăng, thâm niên giảm, tên tăng, ID tăng. Thứ tự ID là gì?

**Lời giải:** `E02, E05, E01, E04, E03`. Sales trước Tech; trong Tech người 5 năm đứng trước 3 năm; `An` trước `Mai`.

### Bài 11 — Dùng trường thay đổi làm khóa TreeSet

Một `TreeSet` sắp object theo `priority`, nhưng object đã thêm vào có thể đổi `priority`. Có thể sửa trường rồi cho rằng cây sẽ tự tổ chức lại không?

**Lời giải:** không. Cấu trúc cây không tự biết trường của object đã đổi. Nên dùng object bất biến và thay phần tử theo chính sách gỡ/thêm, hoặc chọn một cấu trúc khác tương ứng với cách cập nhật dữ liệu.

### Bài 12 — Tối ưu khóa đắt

Một comparator gọi hàm phân tích văn bản mất nhiều thời gian để tính score ở mỗi lần so. Đề xuất cách tối ưu giữ hàm so sánh thuần.

**Gợi ý lời giải:** tính score **một lần cho mỗi bản ghi** ở bước chuẩn bị, tạo record bất biến `(document, score)`; sort theo `score`, rồi lấy `document`. Đánh đổi là bộ nhớ và cấp phát bổ sung; hãy đo chi phí trước/sau.

## 23. Checklist khi thiết kế quy tắc sắp xếp

Trước khi tạo comparator cho một ứng dụng, hãy tự hỏi:

1. **Thứ tự có ý nghĩa nghiệp vụ gì?** Các tiêu chí ưu tiên theo thứ tự nào?
2. **Chiều từng tiêu chí là gì?** ASC/DESC có được đặt ở đúng comparator con không?
3. **Có khóa phá hòa không?** Kết quả có cần xác định độc lập với thứ tự input?
4. **Đối tượng và trường khóa có cho phép `null` không?** Đã xử lý đúng cấp?
5. **Kiểu khóa là gì?** `int`/`long`/`double`/chuỗi/decimal/enum; có nguy cơ overflow hay giá trị đặc biệt?
6. **Comparator có giữ luật thứ tự không?** Phản đối xứng theo dấu, bắc cầu, nhất quán khi trả 0.
7. **`compare == 0` có phù hợp với `equals` không?** Nếu không, ảnh hưởng tới `TreeSet/TreeMap` như thế nào?
8. **Hàm lấy khóa có thuần và dữ liệu ổn định không?** Không đọc I/O, thời gian thay đổi hoặc mutable state trong khi sort.
9. **Nhu cầu bất biến là gì?** `List.sort` sửa input; Stream trả kết quả riêng.
10. **Chuỗi có cần collation theo locale không?** `String.compareTo` có phù hợp người dùng và ngôn ngữ không?
11. **Khóa lấy ra có đắt không?** Có cần decorate–sort–undecorate, cache snapshot hoặc sort ở database?
12. **Có ranh giới phân trang hay phân tán không?** Thứ tự Java/SQL và chính sách null/collation có nhất quán?
13. **Đã thử dữ liệu biên chưa?** Min/max int, null, NaN, khóa giống nhau, Unicode, input đảo thứ tự.

**`Comparator` là một ví dụ thực tế của tư duy lập trình hàm trong Java: biến quan hệ thứ tự thành giá trị có thể truyền và hợp thành.** `comparing` định nghĩa khóa, `thenComparing` ghép quy tắc theo ưu tiên, `reversed` chọn chiều, còn `nullsFirst/nullsLast` mô tả chính sách vắng mặt. Tuy nhiên, sự gọn gàng của lambda không thay thế những luật đúng đắn: comparator phải nhất quán, bắc cầu và ổn định trong lúc dùng; `compare == 0` có hậu quả đặc biệt trong sorted collections. Khi thiết kế tiêu chí rõ ràng, dùng dữ liệu bất biến, tách I/O khỏi phép so và kiểm thử đúng hợp đồng, hệ thống sắp xếp sẽ vừa dễ mở rộng vừa đáng tin cậy.
