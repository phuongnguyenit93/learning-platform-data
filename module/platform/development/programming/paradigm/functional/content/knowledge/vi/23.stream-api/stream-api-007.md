# `sorted`, `distinct` và chi phí của phép toán có trạng thái

Một ưu điểm lớn của **Java Stream API** là khả năng mô tả luồng xử lý dữ liệu bằng các phép biến đổi nhỏ, có thể hợp thành: `filter`, `map`, `distinct`, `sorted`, `limit` và cuối cùng là một thao tác kết thúc (*terminal operation*). Tuy vậy, **không phải phép biến đổi nào cũng có thể xử lý từng phần tử độc lập**. Muốn **sắp xếp toàn bộ** các phần tử, chương trình thường phải nhìn thấy nhiều phần tử trước khi quyết định phần tử nào đứng đầu. Muốn **loại bỏ trùng lặp**, chương trình thường phải ghi nhớ những giá trị đã gặp.

`sorted` và `distinct` là hai **stateful intermediate operations** (*thao tác trung gian có trạng thái*) tiêu biểu. Chúng vẫn tham gia một pipeline Stream **lười khởi động**, nhưng khi thực thi có thể phải giữ bộ đệm, xây cấu trúc tra cứu, thay đổi thứ tự quan sát và tác động đáng kể đến thời gian, bộ nhớ, khả năng dừng sớm và hiệu quả của parallel stream.

Bài thuộc chương **Stream API** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là suy luận về các phép biến đổi dữ liệu theo tư duy lập trình hàm: hiểu **phụ thuộc dữ liệu**, cách giữ đầu vào bất biến, giá trị của hàm thuần trong `Comparator`/`equals`, sự khác nhau giữa **lazy evaluation** và **không cần trạng thái**, và những đánh đổi khi biểu diễn pipeline bằng các hàm bậc cao.

**Phiên bản:** Những ví dụ chính dùng **Java 8+**, bao gồm `java.util.stream.Stream`, `Collectors`, `Comparator` và `IntStream`. Khi nhắc các API có từ phiên bản mới hơn như `Stream.toList()` (Java 16+), bài sẽ phân biệt rõ. Các ví dụ độc lập có thể đặt trong lớp Java chứa `main` hoặc một phương thức tĩnh; những đoạn có kiểu và import riêng sẽ được ghi rõ.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **stateless intermediate operation** (`map`, `filter`) với **stateful intermediate operation** (`sorted`, `distinct`).
2. Sử dụng đúng `sorted()` và `sorted(Comparator)`, hiểu **natural order**, **comparator**, **stability** và **encounter order**.
3. Giải thích `distinct()` dùng quan hệ bằng nhau theo `Object.equals` và yêu cầu tương thích `hashCode`, không dựa trên comparator của `sorted`.
4. Dự đoán được cách `sorted`, `distinct`, `limit`, `findFirst`, `findAny` và các terminal operations tương tác về kết quả và lượng dữ liệu cần xem xét.
5. Phân tích chi phí thời gian/bộ nhớ **theo giả định**: sắp xếp thông thường khoảng `O(n log n)`, khử trùng lặp dựa trên băm kỳ vọng khoảng `O(n)`, cả hai có thể cần `O(n)` bộ nhớ bổ sung.
6. Phân biệt kết quả của `distinct().sorted(...)` và `sorted(...).distinct()` khi **đối tượng bằng nhau theo `equals` nhưng khác khóa sắp xếp**.
7. Lựa chọn pipeline tuần tự hoặc song song trên cơ sở yêu cầu thứ tự, bộ nhớ, chi phí và tác dụng phụ.
8. Thiết kế phương án khử trùng lặp **theo khóa nghiệp vụ** thay vì lạm dụng predicate có trạng thái.
9. Kiểm thử các đặc tính giữ thứ tự, không trùng, kết quả sắp xếp và trường hợp nguồn dữ liệu vô hạn.

## 1. Ôn lại mô hình pipeline của Stream

Một Stream thường gồm **nguồn**, chuỗi **thao tác trung gian** và một **thao tác kết thúc**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class BasicPipeline {
    static void demo() {
        List<Integer> input = Arrays.asList(5, 3, 5, 1, 2);

        List<Integer> result = input.stream()
            .filter(n -> n > 1)
            .distinct()
            .sorted()
            .collect(Collectors.toList());

        System.out.println(result); // [2, 3, 5]
    }
}
```

Ý nghĩa từng bước:

```text
Nguồn:        [5, 3, 5, 1, 2]
filter > 1:   [5, 3, 5, 2]
distinct:     [5, 3, 2]
sorted:       [2, 3, 5]
collect:      List<Integer>
```

Sơ đồ:

```mermaid
flowchart LR
    A["Nguồn List"] --> B["filter"]
    B --> C["distinct"]
    C --> D["sorted"]
    D --> E["collect"]
    E --> F["Danh sách kết quả"]
```

Trong Java Stream API:

- **Nguồn** có thể là collection, mảng, tệp, generator hoặc một cấu trúc khác cung cấp phần tử.
- **Intermediate operation** trả về một Stream mới, cho phép tiếp tục mô tả pipeline.
- **Terminal operation** như `collect`, `count`, `forEach`, `findFirst` hoặc `toArray` thường **kích hoạt quá trình xử lý**.
- Một Stream thông thường **chỉ nên được tiêu thụ một lần**. Muốn dùng lại nguồn collection, tạo Stream mới.

Việc gọi `.sorted()` hoặc `.distinct()` **không ngay lập tức tạo danh sách kết quả ở nơi gọi**. Nhưng lúc có terminal operation, chúng có thể phải giữ trạng thái lớn để hoàn tất nhiệm vụ.

**Quan trọng:** *Lazy* ở đây nói về **thời điểm thực thi pipeline**, không khẳng định mọi giai đoạn đều có thể phát phần tử đầu ra ngay khi nhận phần tử đầu vào đầu tiên.

## 2. Stateless và stateful: trạng thái của cả phép biến đổi

Một thao tác **stateless** có thể xử lý một phần tử mà không cần nhớ các phần tử khác đã đi qua, giả sử callback của người dùng cũng không tự lưu trạng thái ngoài.

```java
stream.map(n -> n * 2);
stream.filter(n -> n > 0);
```

Với `map`, giá trị kết quả của một phần tử phụ thuộc chính phần tử đó; với `filter`, quyết định giữ/bỏ một phần tử có thể thực hiện ngay từ nội dung của nó.

Ngược lại:

```java
stream.distinct();
stream.sorted();
```

- `distinct` phải biết một giá trị **đã từng xuất hiện chưa**, theo quan hệ bằng nhau của dữ liệu.
- `sorted` phải xác định **vị trí tương đối** của phần tử trong thứ tự chung, thường không thể quyết định toàn cục chỉ từ phần tử đang xét.

| Thao tác | Nhóm thường gặp | Trạng thái cần giữ | Ảnh hưởng |
| --- | --- | --- | --- |
| `map(f)` | Stateless | Không cần bộ nhớ lịch sử phần tử để quyết định | Có thể xử lý lần lượt |
| `filter(p)` | Stateless | Không cần bộ nhớ lịch sử phần tử để quyết định | Có thể bỏ phần tử ngay |
| `peek(action)` | Stateless theo API | Không cần ghi nhớ lịch sử; callback có thể có hiệu ứng | Không dùng làm nền tảng bảo đảm side effect |
| `distinct()` | **Stateful** | Những khóa/giá trị đã gặp hoặc cấu trúc tương đương | Tốn bộ nhớ, giữ thứ tự nếu Stream có encounter order |
| `sorted()` | **Stateful** | Thông tin để sắp xếp các phần tử | Thường phải đệm toàn bộ dữ liệu hữu hạn |
| `limit(k)` | Stateful theo phân loại Stream | Số phần tử đã đi qua; có thể hữu hạn | Thường có thể dừng sớm nếu đặt đúng nơi |
| `skip(k)` | Stateful theo phân loại Stream | Số phần tử đã bỏ qua | Chi phí phụ thuộc thứ tự và nguồn |

**Đừng nhầm với lambda có biến mutable.** Một `map` có callback tăng một biến đếm bên ngoài có **tác dụng phụ**, nhưng `map` vẫn thuộc nhóm thao tác **stateless của Stream API**. Ngược lại, `distinct` là stateful ngay cả khi dữ liệu và callback hoàn toàn bất biến.

## 3. `sorted()` với thứ tự tự nhiên

`Stream<T>.sorted()` không nhận đối số; nó sắp phần tử theo **natural order**, tức thứ tự được định nghĩa bởi `Comparable`.

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class NaturalSort {
    static void demo() {
        List<Integer> values = Arrays.asList(8, 2, 5, 1);

        List<Integer> ascending = values.stream()
            .sorted()
            .collect(Collectors.toList());

        System.out.println(ascending); // [1, 2, 5, 8]
    }
}
```

Với `String`, natural order là so sánh chuỗi theo quy tắc `String.compareTo`, **không mặc định là thứ tự bảng chữ cái theo ngôn ngữ địa phương**.

```java
List<String> words =
    Arrays.asList("zebra", "Apple", "banana");

System.out.println(
    words.stream()
        .sorted()
        .collect(Collectors.toList())
);
// [Apple, banana, zebra]
```

### Điều kiện để gọi `sorted()` hợp lệ

Với stream đối tượng thông thường, các phần tử phải **so sánh tương thích được** theo natural ordering. Nếu chứa các đối tượng không hỗ trợ natural ordering phù hợp, phép sắp xếp có thể ném `ClassCastException` khi pipeline được thực thi.

```java
import java.util.Arrays;

class NotComparable {
    static final class Item {
        final int id;

        Item(int id) {
            this.id = id;
        }
    }

    static void demo() {
        // Biên dịch nhưng có thể ném ClassCastException lúc terminal:
        // Arrays.asList(new Item(2), new Item(1))
        //     .stream().sorted().count();
    }
}
```

Trong ví dụ cố ý không dùng một terminal cụ thể để gây lỗi: **một số terminal operation như `count()` có thể tối ưu bỏ qua việc sắp xếp** nếu có thể tính kết quả mà không cần duyệt nội dung. Nếu thực sự cần quan sát so sánh/sắp xếp, dùng `collect` hoặc `toArray`:

```java
// Nếu bỏ comment, với 2 Item không Comparable,
// việc sắp xếp để tạo List có thể ném ClassCastException:
// List<Item> items = Arrays.asList(new Item(2), new Item(1))
//     .stream().sorted().collect(Collectors.toList());
```

**Bài học:** `sorted()` không tạo lỗi chỉ vì được *khai báo* trong pipeline. Lỗi liên quan so sánh thường xuất hiện khi **thao tác kết thúc yêu cầu đánh giá việc sắp xếp**.

### `null` và natural order

`sorted()` natural ordering **không có quy ước chung để so sánh `null`**; với dữ liệu trộn `null` và giá trị cần so sánh, thường gặp `NullPointerException`. Nên loại `null` hoặc dùng comparator định nghĩa rõ chính sách null.

## 4. `sorted(Comparator)`: sắp xếp theo chính sách

Với dữ liệu nghiệp vụ, natural order thường không đủ. `sorted(Comparator<? super T>)` cho phép cung cấp **hàm so sánh riêng**.

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;

class CustomSort {
    static void demo() {
        List<String> names =
            Arrays.asList("Binh", "An", "Chi");

        List<String> byLength = names.stream()
            .sorted(Comparator.comparingInt(String::length))
            .collect(Collectors.toList());

        System.out.println(byLength);
        // [An, Chi, Binh]
    }
}
```

`Comparator` nhận hai phần tử và trả số nguyên âm, bằng 0 hoặc dương để xác định thứ tự:

```java
Comparator<String> byLength = (left, right) ->
    Integer.compare(left.length(), right.length());
```

Nên dùng `Integer.compare(a,b)` thay vì `a - b` vì phép trừ `int` có thể **tràn số** và cho thứ tự sai.

### Chọn khóa chính và khóa phụ

```java
Comparator<String> byLengthThenName =
    Comparator.comparingInt(String::length)
        .thenComparing(Comparator.naturalOrder());
```

Khóa phụ giúp tạo một thứ tự **xác định hơn** khi nhiều phần tử có cùng khóa chính.

```java
List<String> names =
    Arrays.asList("Mai", "An", "Binh", "Chi");

List<String> result = names.stream()
    .sorted(byLengthThenName)
    .collect(Collectors.toList());

// [An, Chi, Mai, Binh] nếu cùng độ dài so theo tên.
```

Với `Comparator.reversed()`, `Comparator.reverseOrder()` và `Comparator.comparing`, ta có thể diễn đạt chính sách mà không sửa đối tượng nguồn.

**Điểm FP:** comparator nên ưu tiên **thuần**, chỉ phụ thuộc hai đối số và dữ liệu ổn định. Nếu nó đọc thời gian, thay đổi một danh sách hoặc phụ thuộc biến mutable, thuật toán sort có thể nhận các kết quả so sánh không nhất quán.

## 5. `distinct()`: khác biệt giữa `equals` và `hashCode`

`Stream.distinct()` giữ những phần tử **không trùng lặp theo `Object.equals`**. Đối với các implementation thông dụng, khử trùng lặp dùng một dạng cấu trúc tra cứu theo khóa băm; vì thế hợp đồng **`equals`/`hashCode` nhất quán** là rất quan trọng.

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class DistinctNumbers {
    static void demo() {
        List<Integer> values =
            Arrays.asList(3, 2, 3, 1, 2, 4);

        List<Integer> unique = values.stream()
            .distinct()
            .collect(Collectors.toList());

        System.out.println(unique); // [3, 2, 1, 4]
    }
}
```

Ở stream tuần tự có **encounter order** như nguồn `List`, `distinct` ổn định (*stable*): với các giá trị trùng theo `equals`, phần tử được gặp **đầu tiên** được giữ lại.

### `equals` và `hashCode` của đối tượng tự định nghĩa

```java
import java.util.Objects;

final class ProductKey {
    private final String sku;

    ProductKey(String sku) {
        this.sku = sku;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof ProductKey)) return false;
        ProductKey that = (ProductKey) other;
        return Objects.equals(this.sku, that.sku);
    }

    @Override
    public int hashCode() {
        return Objects.hash(sku);
    }

    @Override
    public String toString() {
        return sku;
    }
}
```

Ví dụ:

```java
import java.util.Arrays;
import java.util.stream.Collectors;

System.out.println(
    Arrays.asList(
        new ProductKey("P-01"),
        new ProductKey("P-02"),
        new ProductKey("P-01")
    ).stream().distinct().collect(Collectors.toList())
);
// [P-01, P-02]
```

Hai object khác **tham chiếu** vẫn có thể được coi là trùng nếu `equals` trả `true` và `hashCode` tuân hợp đồng.

### Ba điều cần giữ nhất quán

1. Nếu `a.equals(b)` đúng thì `a.hashCode() == b.hashCode()` **phải đúng**.
2. Nếu hai hash code trùng, **không** suy ra hai object bằng nhau; cấu trúc băm còn cần dùng `equals`.
3. Những trường tham gia `equals`/`hashCode` nên **không bị thay đổi** trong lúc đối tượng đang dùng làm khóa tập hợp/tra cứu. Mutation có thể tạo hành vi khó lường.

Nếu class không override `equals`, mặc định của `Object` chủ yếu so sánh **identity**. Hai `new Product(...)` có cùng trường dữ liệu chưa chắc bị `distinct()` loại bỏ.

## 6. `sorted` và `distinct` dùng **hai quan hệ khác nhau**

Đây là một bẫy thiết kế rất phổ biến:

- `sorted(comparator)` xếp thứ tự theo **`Comparator.compare(a,b)`**.
- `distinct()` xác định trùng theo **`a.equals(b)`**.

Do đó:

```java
List<String> values =
    Arrays.asList("Java", "java", "JAVA");

List<String> result = values.stream()
    .sorted(String.CASE_INSENSITIVE_ORDER)
    .distinct()
    .collect(Collectors.toList());
```

Kết quả vẫn chứa **ba chuỗi** khác nhau theo `String.equals`:

```text
[Java, java, JAVA]
```

Comparator không phân biệt hoa/thường có thể trả `0` khi so `"Java"` với `"java"`, nhưng `String.equals` vẫn phân biệt. Vì thế **sort theo một comparator không làm `distinct` đổi sang quan hệ bằng nhau của comparator**.

Ngược lại, một `TreeSet` sử dụng comparator để quyết định quan hệ trùng theo việc `compare(a,b) == 0` đối với cấu trúc tập có thứ tự, nên có thể **giữ ít giá trị hơn**:

```java
import java.util.Arrays;
import java.util.TreeSet;

TreeSet<String> names =
    new TreeSet<>(String.CASE_INSENSITIVE_ORDER);

names.addAll(Arrays.asList("Java", "java", "JAVA"));

// names chỉ chứa một phần tử theo comparator.
```

`TreeSet` không phải phép thay thế “không đổi ngữ nghĩa” của `Stream.distinct()` khi comparator không nhất quán với `equals`.

**Chọn rõ hợp đồng trùng:** trùng theo **toàn bộ đối tượng**, **ID nghiệp vụ**, **chuỗi không phân biệt hoa/thường**, hay **một tổ hợp trường**? `distinct()` chỉ đáp ứng trực tiếp nếu `equals`/`hashCode` của phần tử **đúng quan hệ trùng muốn dùng**.

## 7. Encounter order: thứ tự gặp phần tử là gì?

**Encounter order** là thứ tự phần tử mà nguồn Stream hoặc các thao tác trung gian có thể xác định, không phải thứ tự bộ nhớ hay một thứ tự ngẫu nhiên tùy ý.

Ví dụ:

- `ArrayList.stream()` thường có encounter order đúng thứ tự phần tử trong list.
- `HashSet.stream()` thường **không có encounter order được bảo đảm**.
- `LinkedHashSet.stream()` có encounter order theo thứ tự duyệt của tập.
- `sorted(comparator)` tạo một thứ tự theo comparator ở kết quả khi thực thi.
- `unordered()` bỏ yêu cầu phải duy trì encounter order, có thể tạo cơ hội tối ưu trong vài trường hợp.

Với Stream **có encounter order**:

```java
List<String> values =
    Arrays.asList("A", "B", "A", "C");

List<String> unique = values.stream()
    .distinct()
    .collect(Collectors.toList());

// [A, B, C]; lần xuất hiện đầu tiên của A được giữ.
```

Khi nguồn **không có encounter order**, `distinct()` chỉ bảo đảm loại trùng theo ngữ nghĩa tập giá trị; **không có bảo đảm giữ phần tử xuất hiện đầu** vì khái niệm “đầu” không được cam kết.

Nếu các object bằng nhau theo `equals` nhưng mang các trường khác nhau không tham gia `equals`, đối tượng cụ thể được giữ lại **có thể quan trọng**. Trong Stream có thứ tự, giữ bản ghi gặp đầu. Trong Stream không thứ tự hoặc khi xóa ràng buộc thứ tự bằng `unordered()`, kết quả đại diện có thể không xác định.

### Sắp xếp ổn định (*stable sort*)

Với Stream **có encounter order**, `sorted` được bảo đảm **ổn định**: những phần tử được comparator coi là bằng nhau (`compare(a,b) == 0`) giữ thứ tự tương đối ban đầu.

Với Stream **không có encounter order**, Java không bảo đảm stability tương tự; thứ tự của các phần tử comparator coi là bằng nhau có thể khác.

**Stable** ở đây nói về **thứ tự trong nhóm comparator bằng nhau**, không nói rằng `equals` nhất thiết đúng giữa các phần tử đó.

## 8. Chi phí thời gian và bộ nhớ của `sorted`

Giả sử có `n` phần tử hữu hạn, cần sắp xếp bằng comparator tuân hợp đồng và không có cấu trúc đã được đánh dấu sắp xếp sẵn.

Với các thuật toán sort so sánh phổ biến, chi phí thường ở mức:

\[
T_{\text{sorted}}(n)\approx O(n\log n)
\]

Chi phí giữ phần tử trung gian có thể lên tới:

\[
S_{\text{sorted}}(n)=O(n)
\]

Giải thích:

- Để biết phần tử nhỏ nhất, không thể nhìn vài phần tử đầu rồi khẳng định là nhỏ nhất nếu còn dữ liệu chưa duyệt.
- Sắp xếp toàn bộ thường cần **xem hết nguồn hữu hạn** và một dạng **bộ đệm** trước khi phát kết quả đã sắp.
- Với Stream chạy song song, còn có chi phí phân chia công việc, phối hợp, ghép/sắp xếp dữ liệu và đồng bộ bộ nhớ.

**Đây là phân tích thông thường, không phải bảo đảm cứng của mọi implementation.** Một số nguồn vốn đã có đặc tính `SORTED`, một terminal operation không cần thứ tự, hoặc các tối ưu của thư viện có thể làm việc thực tế khác đi. Không nên suy kết luận chi phí từ một biểu thức API mà bỏ qua đặc tính nguồn, terminal và JDK.

| Quy mô dữ liệu | Điều thường thấy khi `sorted` | Hệ quả |
| --- | --- | --- |
| Vài chục phần tử | Chi phí thường không đáng kể | Ưu tiên code rõ ràng |
| Hàng chục nghìn phần tử | Sắp xếp và cấp phát bắt đầu đáng chú ý | Đặt filter thích hợp trước, đo hiệu năng |
| Hàng triệu phần tử | Bộ đệm có thể lớn, comparator được gọi nhiều | Cân nhắc truy vấn có index/top-K/chia lô |
| Stream không bị chặn | Không thể hoàn tất global sort trước khi đã thấy toàn bộ | Phải giới hạn nguồn hoặc thay thuật toán |

Đừng dùng `peek` hoặc side effect để đo “mỗi phần tử chắc chắn được chạm đúng một lần”: Stream có quyền tối ưu pipeline theo những quy tắc API. Khi cần hiệu năng thực tế, dùng đo lường phù hợp và dữ liệu đại diện.

## 9. Chi phí thời gian và bộ nhớ của `distinct`

Để loại trùng, một phương án phổ biến là ghi nhớ những giá trị đã thấy trong tập băm. Nếu `equals`/`hashCode` ổn định, phân bố băm và kích thước dữ liệu phù hợp, thời gian **kỳ vọng** thường gần tuyến tính:

\[
T_{\text{distinct}}(n)\approx O(n)
\]

Bộ nhớ bổ sung thường tỷ lệ với số lượng giá trị **khác nhau** `u`:

\[
S_{\text{distinct}}(u)=O(u),\quad u\le n
\]

Điều đó không phải bảo đảm xấu nhất tuyệt đối:

- Hash code kém hoặc chi phí `equals` lớn có thể tăng thời gian.
- Nếu tất cả `n` giá trị đều khác nhau, `u = n`, nên bộ nhớ có thể gần `O(n)`.
- Với nguồn dữ liệu song song có encounter order, việc giữ **đại diện xuất hiện đầu** và ghép kết quả có thể tạo **barrier hoặc buffering** tốn kém.
- Dữ liệu lớn, object nặng và các chuỗi khóa dài có thể làm chi phí GC tăng.

| Đặc điểm dữ liệu | Ảnh hưởng đến `distinct` |
| --- | --- |
| Nhiều giá trị trùng | Số khóa khác nhau ít, tập tra cứu có thể nhỏ hơn |
| Gần như không trùng | Phải ghi nhớ gần như toàn bộ giá trị |
| `hashCode` tốn kém | Thời gian tính khóa băm tăng |
| `equals` không nhất quán | Kết quả khử trùng lặp có thể sai ý định |
| Phần tử mutable | Có nguy cơ vi phạm hợp đồng tập hợp |
| Stream song song có thứ tự | Có thể tốn chi phí duy trì đại diện đầu tiên |

**Khác biệt với `sorted`:** một pipeline `distinct` tuần tự có thể phát phần tử đầu tiên ngay khi nhận nó, rồi ghi nhớ phần tử ấy; không nhất thiết đợi đọc hết nguồn. `sorted` thường không thể phát phần tử nhỏ nhất toàn cục trước khi xem hết nguồn. Nhưng cả hai đều được xếp vào **stateful operations** vì phụ thuộc nhiều phần tử.

## 10. Lazy pipeline nhưng vẫn phải đệm: xem thời điểm thực thi

Dựng pipeline không đồng nghĩa đã chạy mapper hay comparator:

```java
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;

class Laziness {
    static void demo() {
        List<Integer> source = Arrays.asList(5, 1, 4, 2, 3);

        Stream<Integer> pipeline = source.stream()
            .peek(n -> System.out.println("Đọc " + n))
            .sorted(Comparator.naturalOrder());

        System.out.println("Đã dựng pipeline");
        // Chưa in dòng "Đọc ...".

        Integer first = pipeline.findFirst().orElse(null);
        // Cần xét toàn bộ nguồn để xác định số nhỏ nhất theo thứ tự.
        System.out.println(first); // 1
    }
}
```

Thứ tự quan trọng:

1. Lúc gọi `.sorted(...)` trên Stream, ta **dựng một phép xử lý**.
2. Lúc gọi `findFirst`, pipeline được thực thi.
3. Để xác định phần tử đầu của **thứ tự đã sắp**, chương trình nói chung phải xem hết nguồn hữu hạn.
4. `sorted` có thể tốn bộ nhớ dù terminal chỉ cần **một kết quả**.

Dòng `peek` chỉ minh họa quan sát trong một pipeline phù hợp; **không nên dựa vào `peek` để thực hiện side effect nghiệp vụ** hoặc coi số lần gọi nó là bất biến của mọi tối ưu Stream. Quy tắc đáng tin là semantics của kết quả chứ không phải số dòng log.

### `distinct` có thể phát kết quả dần

```java
List<Integer> source = Arrays.asList(5, 5, 2, 3);

Integer firstUnique = source.stream()
    .distinct()
    .findFirst()
    .orElse(null);

// 5
```

Với Stream tuần tự có thứ tự, `distinct` có thể phát phần tử đầu ngay; không cần chứng minh mọi phần tử khác có trùng hay không để biết **phần tử duy nhất đầu tiên**.

**Đừng suy rằng `distinct` luôn đợi hết dữ liệu**, cũng đừng suy rằng nó không tốn bộ nhớ khi yêu cầu nhiều giá trị duy nhất.

## 11. `limit` đặt trước hay sau `sorted`?

Với cùng dữ liệu:

```java
List<Integer> values = Arrays.asList(9, 1, 7, 2, 8);
```

Sắp **toàn bộ** rồi lấy hai số nhỏ nhất:

```java
List<Integer> smallestTwo = values.stream()
    .sorted()
    .limit(2)
    .collect(Collectors.toList());

// [1, 2]
```

Lấy **hai phần tử gặp đầu tiên** rồi chỉ sắp chúng:

```java
List<Integer> sortedFirstTwo = values.stream()
    .limit(2)
    .sorted()
    .collect(Collectors.toList());

// [1, 9]
```

Hai pipeline **khác nghĩa nghiệp vụ**:

```text
sorted().limit(2) : lấy 2 giá trị nhỏ nhất toàn bộ nguồn

limit(2).sorted() : lấy 2 phần tử đầu của nguồn rồi sắp chúng
```

Sơ đồ:

```mermaid
flowchart TD
    S["Nguồn [9,1,7,2,8]"] --> A["sorted toàn bộ"]
    A --> AL["limit 2"]
    AL --> AR["[1,2]"]
    S --> B["limit 2"]
    B --> BS["sorted 2 phần tử"]
    BS --> BR["[1,9]"]
```

**Đừng đổi vị trí `limit` chỉ để tối ưu nếu kết quả nghiệp vụ yêu cầu top-K toàn cục.** Với nguồn lớn, nếu chỉ cần K phần tử nhỏ nhất, thuật toán **heap ưu tiên kích thước K** hoặc truy vấn `ORDER BY ... LIMIT K` tại nguồn dữ liệu có thể hiệu quả hơn một global sort, tùy nguồn và hạ tầng.

Tuy nhiên, chỉ thêm `.limit(k)` sau `.sorted()` **không bảo đảm** Stream API sẽ sử dụng một thuật toán top-K tối ưu; phải đo hoặc chọn abstraction tương ứng.

## 12. `limit` đặt trước hay sau `distinct`?

Một ví dụ khác:

```java
List<Integer> values = Arrays.asList(1, 1, 2, 3, 3);
```

Lấy **hai giá trị phân biệt đầu tiên**:

```java
List<Integer> firstTwoUnique = values.stream()
    .distinct()
    .limit(2)
    .collect(Collectors.toList());

// [1, 2]
```

Lấy **hai vị trí đầu tiên** rồi khử trùng lặp:

```java
List<Integer> uniqueAmongFirstTwo = values.stream()
    .limit(2)
    .distinct()
    .collect(Collectors.toList());

// [1]
```

Diễn giải:

```text
distinct → limit: cần tìm đủ 2 giá trị khác nhau
limit → distinct: chỉ xem 2 phần tử đầu, nên có thể còn 1 giá trị
```

Còn với `distinct().findFirst()` trên nguồn đã có thứ tự, kết quả thường trùng với `findFirst()` vì phần tử đầu chưa thể bị lặp trước đó. Nhưng không nên biến nhận xét ấy thành quy tắc tùy tiện cho các terminal khác hoặc nguồn không có encounter order.

### Khi nào `distinct().limit(k)` có thể chạy lâu?

Nếu nguồn có nhiều phần tử trùng, phải đọc qua nhiều phần tử mới tìm đủ `k` giá trị khác nhau. Trường hợp đặc biệt với nguồn vô hạn chỉ sinh một giá trị, pipeline yêu cầu **hai** giá trị khác nhau sẽ không hoàn tất.

```java
import java.util.stream.Stream;

// KHÔNG NÊN CHẠY: không có giá trị duy nhất thứ hai.
// Stream.generate(() -> 1)
//     .distinct()
//     .limit(2)
//     .collect(Collectors.toList());
```

**`limit` không phải lá chắn chắc chắn cho mọi nguồn vô hạn** khi được đặt **sau** một phép stateful phải chờ điều kiện không bao giờ đạt.

## 13. Nguồn vô hạn: `sorted` là một ranh giới nguy hiểm

Một Stream được sinh ra vô hạn có thể hoạt động với một số thao tác stateless kết hợp dừng sớm:

```java
import java.util.stream.Stream;
import java.util.stream.Collectors;

List<Integer> firstFive = Stream.iterate(1, n -> n + 1)
    .limit(5)
    .collect(Collectors.toList());

// [1, 2, 3, 4, 5]
```

Nhưng việc sắp xếp **toàn bộ một tập vô hạn** để phát ra kết quả đầu tiên nói chung không khả thi:

```java
// KHÔNG NÊN CHẠY: sorted cần xem toàn bộ nguồn không bị chặn.
// Stream.iterate(1, n -> n + 1)
//     .sorted()
//     .findFirst();
```

Mặc dù nguồn đã tăng dần về mặt toán học, một pipeline tổng quát không nên dựa vào giả định rằng `sorted()` có thể suy ra tính đã sắp của `Stream.iterate` từ lambda bất kỳ.

Cách đúng nếu yêu cầu là “lấy năm giá trị rồi sắp”:

```java
List<Integer> sortedFive = Stream.iterate(5, n -> n - 1)
    .limit(5)
    .sorted()
    .collect(Collectors.toList());

// [1, 2, 3, 4, 5]
```

Với nguồn vô hạn và muốn **top-K** theo toàn bộ nguồn, phải định nghĩa một **phạm vi hữu hạn**, thời gian cửa sổ hoặc giả định có thể chứng minh về dữ liệu; không tồn tại phép sắp xếp toàn cục hữu hạn cho một nguồn vô hạn tùy ý.

## 14. `distinct().sorted()` và `sorted().distinct()` không luôn tương đương

Nếu đầu vào là số nguyên và cả quan hệ bằng nhau lẫn thứ tự đều chuẩn, hai cách thường tạo **cùng tập giá trị đã sắp**:

```java
List<Integer> input = Arrays.asList(3, 1, 3, 2);

List<Integer> a = input.stream()
    .distinct()
    .sorted()
    .collect(Collectors.toList());

List<Integer> b = input.stream()
    .sorted()
    .distinct()
    .collect(Collectors.toList());

// a và b đều là [1, 2, 3].
```

Ở trường hợp này, **khử trùng lặp trước** có thể giảm số phần tử cần sort, có lợi nếu có nhiều giá trị trùng.

Nhưng đó **không phải luật tổng quát**. Giả sử `equals` chỉ dựa trên **ID**, còn comparator sắp theo **điểm ưu tiên**. Hai bản ghi cùng ID vẫn có thể khác điểm ưu tiên:

```java
import java.util.Objects;

final class Entry {
    final int id;
    final int priority;

    Entry(int id, int priority) {
        this.id = id;
        this.priority = priority;
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof Entry)) return false;
        return this.id == ((Entry) obj).id;
    }

    @Override
    public int hashCode() {
        return Objects.hash(id);
    }

    @Override
    public String toString() {
        return id + ":" + priority;
    }
}
```

Nguồn có thứ tự:

```java
List<Entry> input = Arrays.asList(
    new Entry(1, 9),
    new Entry(2, 2),
    new Entry(1, 1)
);

Comparator<Entry> byPriority =
    Comparator.comparingInt(e -> e.priority);
```

**Khử trùng lặp trước:**

```java
List<Entry> a = input.stream()
    .distinct()
    .sorted(byPriority)
    .collect(Collectors.toList());

// distinct giữ id=1 với priority=9 (gặp trước).
// Sau sorted: [2:2, 1:9]
```

**Sắp xếp trước rồi khử trùng lặp:**

```java
List<Entry> b = input.stream()
    .sorted(byPriority)
    .distinct()
    .collect(Collectors.toList());

// sorted: [1:1, 2:2, 1:9]
// distinct giữ id=1 với priority=1 (gặp trước sau sort).
// Kết quả: [1:1, 2:2]
```

Đây là **hai quyết định nghiệp vụ khác nhau**:

- `distinct().sorted(...)`: giữ **bản ghi đầu tiên theo encounter order ban đầu**, rồi sắp các đại diện ấy.
- `sorted(...).distinct()`: chọn **bản ghi ưu tiên nhất trong từng nhóm bằng nhau theo `equals`**, nếu comparator và thứ tự nguồn được thiết kế đủ rõ, rồi loại các bản còn lại.

Trong ví dụ, comparator không nhất quán với `equals` (hai object có cùng `id` nhưng comparator trả khác 0), nên thứ tự đặt các phép toán **thay đổi chính đối tượng được giữ**, không chỉ chi phí.

**Không thể đề xuất hoán đổi `sorted` và `distinct` một cách vô điều kiện.** Chỉ tối ưu khi đã xác nhận quan hệ bằng nhau, tiêu chí chọn đại diện và yêu cầu thứ tự.

## 15. Thực hiện `distinct` theo khóa nghiệp vụ

Một nhu cầu thực tế là “mỗi `sku` chỉ giữ một sản phẩm” hoặc “mỗi `userId` chỉ giữ một sự kiện”. Nhưng `distinct()` **không nhận một key extractor** giống `Comparator.comparing(...)`.

```java
// KHÔNG TỒN TẠI trong Stream API chuẩn Java 8:
// stream.distinct(Product::sku)
```

Nếu chỉ cần **tập các khóa**, có thể ánh xạ trước:

```java
List<String> uniqueSkus = products.stream()
    .map(Product::sku)
    .distinct()
    .collect(Collectors.toList());
```

Đoạn trên giả định có class `Product` và method `sku` phù hợp; kiểu phần tử **đã đổi thành `String`**, không còn là chính `Product`.

Nếu cần **giữ sản phẩm** theo một key, phải quyết định:

- Giữ **bản đầu tiên**?
- Giữ **bản mới nhất**?
- Giữ **bản có giá thấp nhất/cao nhất**?
- Nếu hai bản cùng độ ưu tiên, chọn bản nào?

`distinct()` chỉ giải quyết trực tiếp khi **chính `equals` của Product** biểu diễn quan hệ trùng mà nghiệp vụ muốn và cách giữ đại diện đầu phù hợp.

### Một phương án rõ nghĩa: `Collectors.toMap` có merge function

Ví dụ giữ bản ghi `Product` có **phiên bản lớn nhất** cho mỗi SKU:

```java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

Map<String, Product> latestBySku = products.stream()
    .collect(Collectors.toMap(
        Product::sku,
        Function.identity(),
        (left, right) ->
            left.version() >= right.version() ? left : right
    ));
```

Đoạn này giả định `Product` là kiểu nghiệp vụ có `sku()` và `version()`. Đây là phương án phù hợp hơn `distinct` nếu **khóa trùng chỉ là SKU** và cần quy tắc chọn **phiên bản mới nhất**.

**Lưu ý về tính xác định:** khi `left.version() == right.version()`, merge ở ví dụ chọn bên trái. Nếu yêu cầu ổn định tuyệt đối khi xử lý song song hoặc nguồn không có thứ tự, hãy định nghĩa **tiêu chí phụ** bất biến như `updatedAt`, `sequence` hoặc ID để có lựa chọn nhất quán, thay vì dựa vào bản ghi nào “đến trước”.

**Lưu ý quan trọng về `null`:** `Collectors.toMap` có những ràng buộc về khóa/giá trị và đặc biệt không nên dùng với **giá trị ánh xạ `null`** mà không kiểm tra; ví dụ giả định các trường hợp lệ. Đầu vào từ DB/API cần được xác thực trước.

## 16. Vì sao predicate có trạng thái để “distinct theo key” dễ nguy hiểm?

Trên mạng có thể gặp mẹo:

```java
import java.util.Set;
import java.util.HashSet;
import java.util.function.Predicate;
import java.util.function.Function;

static <T> Predicate<T> distinctByKey(Function<T, ?> key) {
    Set<Object> seen = new HashSet<>();
    return item -> seen.add(key.apply(item));
}
```

Dùng:

```java
stream.filter(distinctByKey(Product::sku));
```

Đoạn trên có thể cho kết quả kỳ vọng trong **một lần chạy tuần tự** với dữ liệu và khóa ổn định, nhưng có những giới hạn nghiêm trọng:

1. Predicate giữ **trạng thái mutable** ngoài phần tử hiện tại; nó **không thuần**, không stateless.
2. `HashSet` không an toàn khi dùng chung giữa các thread mà không có đồng bộ, nên **không phù hợp để tùy tiện sử dụng với parallel stream**.
3. Nếu tái sử dụng chính predicate giữa các pipeline, các khóa từ lần chạy trước vẫn được giữ.
4. Nếu pipeline kết thúc sớm hoặc ném lỗi, tập `seen` có thể chỉ chứa một phần dữ liệu.
5. Hiệu ứng trên tập `seen` có thể phụ thuộc thứ tự đánh giá; những tối ưu Stream có thể làm cách nghĩ “mỗi phần tử luôn được gọi một lần theo thứ tự” không còn phù hợp.

Thay `HashSet` bằng `ConcurrentHashMap.newKeySet()` có thể giúp an toàn hơn về truy cập đồng thời cho bộ nhớ tập, nhưng **không tự khôi phục encounter order hay bảo đảm giữ đúng bản đầu tiên** trong parallel stream. Dùng cấu trúc concurrent cũng không khiến predicate trở thành hàm thuần.

Khi cần khử trùng lặp theo key, hãy ưu tiên **collector hoặc cấu trúc chuyên biệt có merge policy**. Khi cần đúng bản đầu tiên theo thứ tự, thiết kế và kiểm thử quy tắc thứ tự một cách tường minh.

## 17. `Collectors.toSet`, `LinkedHashSet` và `TreeSet` không đồng nghĩa `distinct`

Một số lời gọi có mục đích tương tự nhưng không nhất thiết cho **cùng loại kết quả hoặc thứ tự**.

```java
List<String> words =
    Arrays.asList("b", "a", "b", "c");
```

**`distinct()` rồi thu về list:**

```java
List<String> uniqueList = words.stream()
    .distinct()
    .collect(Collectors.toList());

// [b, a, c] với nguồn List có encounter order.
```

**Thu thẳng về set mặc định của collector:**

```java
Set<String> uniqueSet = words.stream()
    .collect(Collectors.toSet());

// Tập chứa {a, b, c}; thứ tự lặp không được bảo đảm.
```

**Thu về `LinkedHashSet` khi muốn giữ thứ tự duyệt:**

```java
Set<String> orderedSet = words.stream()
    .collect(Collectors.toCollection(
        java.util.LinkedHashSet::new
    ));

// Thứ tự duyệt thường là b, a, c với nguồn đã có thứ tự.
```

**Thu về `TreeSet` khi muốn thứ tự và tính duy nhất theo comparator:**

```java
Set<String> sortedSet = words.stream()
    .collect(Collectors.toCollection(
        java.util.TreeSet::new
    ));

// Thứ tự duyệt theo natural order: a, b, c.
```

Nếu dùng `TreeSet` với custom comparator, quan hệ trùng của set dựa trên `compare == 0`, có thể **khác `equals`** như phần 6.

| Cách làm | Loại kết quả | Trùng theo gì? | Thứ tự |
| --- | --- | --- | --- |
| `.distinct().collect(toList())` | `List<T>` | `equals` | Giữ thứ tự gặp với ordered stream |
| `.collect(toSet())` | `Set<T>` | `equals`/`hashCode` của set thông thường | Không có thứ tự duyệt cam kết |
| `.collect(toCollection(LinkedHashSet::new))` | `LinkedHashSet<T>` | `equals`/`hashCode` | Theo thứ tự chèn |
| `.collect(toCollection(TreeSet::new))` | `TreeSet<T>` | Natural order / comparator | Theo thứ tự comparator |

**Khác biệt API:** `Stream.toList()` chỉ có từ **Java 16**, và danh sách trả về của phương thức này **không cho sửa**. `Collectors.toList()` tồn tại từ Java 8 nhưng **không cam kết cụ thể loại list hoặc tính mutable** của kết quả. Đừng trộn lẫn hai API nếu yêu cầu tương thích JDK hoặc tính bất biến quan trọng.

## 18. `IntStream.sorted()` và `IntStream.distinct()`

Khi dữ liệu là kiểu nguyên thủy `int`, có thể dùng `IntStream`:

```java
import java.util.Arrays;

class PrimitiveStreams {
    static void demo() {
        int[] input = {4, 2, 4, 1, 3, 2};

        int[] output = Arrays.stream(input)
            .distinct()
            .sorted()
            .toArray();

        System.out.println(Arrays.toString(output));
        // [1, 2, 3, 4]
    }
}
```

`IntStream.sorted()` sắp theo **thứ tự tự nhiên của `int`**, không có overload nhận comparator tùy ý giống `Stream<T>.sorted(Comparator)`.

Nếu cần tiêu chí riêng, có thể chuyển sang stream đối tượng:

```java
import java.util.Comparator;

List<Integer> descending = Arrays.stream(input)
    .boxed()
    .sorted(Comparator.reverseOrder())
    .collect(Collectors.toList());

// [4, 4, 3, 2, 2, 1]
```

Đổi sang `.boxed()` có thể tạo **boxing** và thêm chi phí bộ nhớ, tùy tối ưu runtime. Đồng thời, một số implementation của `IntStream.distinct` cũng có thể có chiến lược nội bộ liên quan boxing; **đừng khẳng định primitive stream luôn không có chi phí boxing trong mọi thao tác**.

Khi workload lớn, so sánh phương án chuyên biệt (`IntStream`, mảng primitive, thuật toán in-place nếu được phép) với Stream object dựa trên benchmark thực tế.

## 19. Comparator tốt phải nhất quán và ổn định về ngữ nghĩa

Một comparator dùng với `sorted` nên tuân **hợp đồng quan hệ thứ tự**:

- Dấu của `compare(a,b)` phải đối xứng ngược với dấu của `compare(b,a)`.
- Quan hệ thứ tự phải có **tính bắc cầu**.
- Nếu `compare(a,b) == 0`, các so sánh liên quan đến phần tử thứ ba phải phù hợp với hợp đồng comparator.
- Kết quả phải **ổn định** trong thời gian sort nếu dữ liệu không đổi.

### Phản ví dụ: comparator dùng trạng thái thay đổi

```java
import java.util.Random;
import java.util.Comparator;

Random random = new Random();

Comparator<Integer> broken = (a, b) ->
    random.nextBoolean() ? -1 : 1;
```

Comparator trên không tạo thứ tự nhất quán. Một thuật toán sort có thể cho kết quả khó lường hoặc ném `IllegalArgumentException` khi phát hiện vi phạm hợp đồng trong một số tình huống. **Không dựa vào việc nó “đã chạy xong lần thử đầu” để coi là đúng.**

### Phản ví dụ: phép trừ làm comparator

```java
Comparator<Integer> risky = (a, b) -> a - b;
```

Nếu `a` và `b` chênh nhau vượt miền `int`, phép trừ có thể tràn số. Nên dùng:

```java
Comparator<Integer> safe = Integer::compare;
```

### `null` và comparator tường minh

```java
import java.util.Comparator;

Comparator<String> nullsLast =
    Comparator.nullsLast(Comparator.naturalOrder());

List<String> result = Arrays.asList("B", null, "A")
    .stream()
    .sorted(nullsLast)
    .collect(Collectors.toList());

// [A, B, null]
```

Đưa `null` ra cuối là **chính sách được chọn**, không phải ngữ nghĩa duy nhất. Một ứng dụng khác có thể dùng `filter(Objects::nonNull)` để bỏ hẳn `null`, hoặc báo lỗi đầu vào.

**Bài học FP:** comparator nên được xây từ **giá trị bất biến và một quan hệ thứ tự có thể kiểm thử**, không dựa vào đồng hồ hay biến mutable.

## 20. Pipeline thực tế: chọn bản ghi mới nhất rồi xếp hạng

Giả sử ứng dụng nhận nhiều snapshot cho cùng SKU. Yêu cầu:

1. **Chỉ giữ bản ghi phiên bản mới nhất** của mỗi SKU.
2. Sắp tăng theo giá.
3. Nếu giá bằng nhau, sắp theo SKU để kết quả xác định.
4. Lấy nhiều nhất ba sản phẩm đầu.

Đây **không phải** trường hợp nên tự gọi `distinct()` để “tìm bản mới nhất”. Ta cần **quy tắc chọn đại diện có chủ đích**.

Định nghĩa dữ liệu Java 8:

```java
final class Product {
    private final String sku;
    private final long version;
    private final long priceCents;

    Product(String sku, long version, long priceCents) {
        this.sku = sku;
        this.version = version;
        this.priceCents = priceCents;
    }

    String sku() { return sku; }
    long version() { return version; }
    long priceCents() { return priceCents; }

    @Override
    public String toString() {
        return sku + ":" + version + ":" + priceCents;
    }
}
```

Dữ liệu mẫu:

```java
List<Product> products = Arrays.asList(
    new Product("P-01", 1, 1500),
    new Product("P-02", 2, 900),
    new Product("P-01", 3, 1200),
    new Product("P-03", 1, 1200),
    new Product("P-04", 1, 2000)
);
```

Chọn bản mới nhất bằng collector:

```java
Map<String, Product> latest = products.stream()
    .collect(Collectors.toMap(
        Product::sku,
        Function.identity(),
        (a, b) -> a.version() >= b.version() ? a : b
    ));
```

Đến đây `latest.values()` chứa bốn SKU, với `P-01` ở phiên bản 3.

Sắp xếp kết quả và lấy ba:

```java
List<Product> cheapestThree = latest.values().stream()
    .sorted(
        Comparator.comparingLong(Product::priceCents)
            .thenComparing(Product::sku)
    )
    .limit(3)
    .collect(Collectors.toList());

System.out.println(cheapestThree);
// [P-02:2:900, P-01:3:1200, P-03:1:1200]
```

**Tại sao tách hai giai đoạn?**

- “Giữ bản mới nhất” là **quy tắc nghiệp vụ khi chọn đại diện của một SKU**.
- “Sắp theo giá” là **quy tắc xếp hạng kết quả**.
- “Lấy ba” là **quy tắc giới hạn số kết quả**.

Chúng không thể tùy ý hoán đổi. Ví dụ nếu gọi `sorted(price).distinct()` trên một kiểu `Product` chỉ định nghĩa `equals` theo SKU, ta có thể giữ **bản rẻ hơn**, không phải **bản có version lớn hơn**.

**Giả định quan trọng:** dữ liệu đã hợp lệ, `sku` không null và `version` có trật tự rõ. Nếu có nhiều bản cùng `version` nhưng giá khác, cần bổ sung chính sách tie-breaker như timestamp, mã sự kiện hoặc sequence, tránh phụ thuộc vào thứ tự kết hợp tình cờ khi nguồn song song.

## 21. Parallel stream: có trạng thái, thứ tự và rào cản phối hợp

Với stream song song:

```java
List<Integer> result = values.parallelStream()
    .distinct()
    .sorted()
    .collect(Collectors.toList());
```

Các thao tác có trạng thái có thể khiến hệ thống cần **phối hợp giữa nhiều luồng**, gom dữ liệu, đợi hoàn thành một giai đoạn trước khi tiến tiếp, hoặc giữ bộ nhớ bổ sung. Chi phí **không tự biến mất** chỉ vì có nhiều lõi CPU.

### `distinct` có encounter order trên parallel stream

Với nguồn có thứ tự, `distinct` phải bảo toàn **phần tử đầu tiên** trong mỗi nhóm `equals`. Trong môi trường song song, việc xác định “đầu tiên” có thể đắt hơn và tạo nhu cầu đệm hoặc barrier.

`unordered()` có thể gỡ bỏ yêu cầu giữ encounter order:

```java
List<Integer> unique = values.parallelStream()
    .unordered()
    .distinct()
    .collect(Collectors.toList());
```

Nếu nghiệp vụ chỉ cần **tập các giá trị không trùng** và không quan tâm đại diện đầu hay thứ tự kết quả, lựa chọn đó có thể cho phép xử lý hiệu quả hơn. Nhưng không bảo đảm nhanh hơn trên mọi dữ liệu hoặc JDK.

**Không thêm `.unordered()`** nếu cần:

- Kết quả giữ thứ tự đầu vào.
- Đại diện đầu tiên của nhiều object bằng nhau theo `equals`.
- Logic `findFirst()` hoặc `limit(k)` có ý nghĩa dựa vào thứ tự.
- Kết quả ổn định để hiển thị/đối soát.

### `sorted` và stability

`sorted` trên stream **đã có thứ tự** phải giữ sự ổn định cho các phần tử comparator coi là bằng nhau. Trên nguồn không thứ tự, tính ổn định **không được bảo đảm**.

Vì vậy `parallelStream().unordered().sorted(comparator)` có thể trả kết quả đúng **theo khóa comparator**, nhưng thứ tự giữa các phần tử cùng khóa không nên được coi là xác định nếu comparator không có khóa phụ.

### Không dùng side effect để dự đoán thứ tự

Trong parallel stream, `peek`, `map` hoặc `filter` có callback ghi vào `ArrayList` chung là một nguồn race condition. Ngay cả khi dùng cấu trúc thread-safe, **thứ tự log hoặc số lần gọi cụ thể** không nên là hợp đồng của một pipeline tối ưu được.

**Khuyến nghị:** trước hết làm đúng ở chế độ tuần tự với hàm thuần và dữ liệu bất biến, sau đó thử song song khi có số đo hiệu năng, hiểu encounter order và đã kiểm tra tính độc lập của phép tính.

## 22. Tối ưu pipeline nhưng đừng thay đổi ngữ nghĩa

Có một số nguyên tắc thường hữu ích khi làm việc với `sorted` và `distinct`:

**Giảm dữ liệu trước phép toàn cục khi điều đó đúng về nghiệp vụ.**

```java
List<Integer> result = values.stream()
    .filter(n -> n > 0)
    .distinct()
    .sorted()
    .collect(Collectors.toList());
```

Với phép lọc thuần theo từng giá trị, đưa `filter` trước có thể giảm số phần tử đi qua `distinct` và `sorted`.

Nhưng đừng mặc định mọi thao tác đều có thể đổi chỗ. Nếu `equals` bỏ qua một số trường mà `filter` lại đọc trường ấy, `filter` trước/sau `distinct` có thể quyết định **đại diện nào được giữ**. Tương tự, `limit`, `skip` và một số phép dựa vào thứ tự có thể đổi kết quả rõ rệt khi hoán đổi.

### Bảng định hướng

| Pipeline | Ý nghĩa | Rủi ro khi đổi thứ tự |
| --- | --- | --- |
| `filter(p).sorted(c)` | Chỉ sort những phần tử qua lọc | `sorted(c).filter(p)` có thể sort nhiều hơn; với hiệu ứng thì khác thêm |
| `distinct().sorted(c)` | Chọn đại diện theo encounter order rồi sort | `sorted(c).distinct()` có thể chọn đại diện khác |
| `sorted(c).limit(k)` | Top-K toàn cục theo comparator | `limit(k).sorted(c)` chỉ sort k phần tử đầu |
| `distinct().limit(k)` | K giá trị phân biệt đầu | `limit(k).distinct()` có thể cho ít hơn k kết quả |
| `map(f).distinct()` | Khử trùng lặp trên **giá trị sau map** | `distinct().map(f)` khử trùng lặp trên đầu vào, có thể giữ nhiều kết quả trùng |
| `unordered().distinct()` | Bỏ bảo đảm về đại diện đầu trên nguồn không bắt buộc thứ tự | Có thể mất tính xác định quan trọng |

**Một ví dụ về `map` và `distinct`:**

```java
List<String> codes =
    Arrays.asList("A", "a", "B");

List<String> afterMap = codes.stream()
    .map(String::toLowerCase)
    .distinct()
    .collect(Collectors.toList());
// [a, b]

List<String> beforeMap = codes.stream()
    .distinct()
    .map(String::toLowerCase)
    .collect(Collectors.toList());
// [a, a, b]
```

Sự khác nhau là **đối tượng bị so bằng `equals` nằm ở bước nào**, không phải một tối ưu implementation nhỏ.

## 23. Kiểm thử tính chất và trường hợp biên

Với những hàm thuần và dữ liệu bất biến, ta có thể kiểm tra pipeline bằng các ví dụ:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

class StreamAssertions {
    static void demo() {
        List<Integer> input =
            Arrays.asList(3, 1, 3, 2, 1);

        List<Integer> unique = input.stream()
            .distinct()
            .collect(Collectors.toList());

        if (!unique.equals(Arrays.asList(3, 1, 2))) {
            throw new AssertionError("Distinct and encounter order");
        }

        List<Integer> sorted = input.stream()
            .sorted()
            .collect(Collectors.toList());

        if (!sorted.equals(Arrays.asList(1, 1, 2, 3, 3))) {
            throw new AssertionError("Sorting");
        }

        List<Integer> firstTwoUnique = input.stream()
            .distinct()
            .limit(2)
            .collect(Collectors.toList());

        if (!firstTwoUnique.equals(Arrays.asList(3, 1))) {
            throw new AssertionError("Distinct then limit");
        }
    }
}
```

### Những tính chất đáng kiểm tra

1. **`distinct` không tạo giá trị mới**: mỗi kết quả phải đại diện cho một giá trị có trong nguồn.
2. **Không có hai phần tử kết quả bằng nhau theo `equals`**, với dữ liệu hợp lệ.
3. **Đúng first encounter** nếu nguồn có thứ tự và cần giữ phần tử đầu trong mỗi nhóm trùng.
4. **`sorted` cho thứ tự không giảm** theo comparator: `compare(result[i], result[i+1]) <= 0`.
5. **`sorted` không tự mất phần tử**: đa tập kết quả bằng đa tập đầu vào, khi không có phép lọc/khử trùng lặp.
6. **Stable sort** với các phần tử `compare==0` khi nguồn có encounter order.
7. **Các pipeline đổi thứ tự** đã được kiểm tra trường hợp trùng/khóa sắp xếp không đồng nhất.
8. **Nguồn vô hạn** được giới hạn trước khi cần global sort.
9. **Parallel** không dựa vào thứ tự không được cam kết.
10. **Đầu vào `null`, `equals`/`hashCode`, comparator và key extractor** có hợp đồng rõ.

Đây là các **mẫu kiểm thử**, không phải chương trình tự chứng minh mọi trường hợp. Với property-based testing, có thể sinh danh sách và phần tử đa dạng, nhưng phải chọn comparator hợp lệ và đối tượng có `equals`/`hashCode` đúng hợp đồng.

## 24. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Mọi intermediate operation đều stateless.” | Không. `sorted`, `distinct`, `limit`, `skip` có trạng thái ở mức thao tác. |
| “Lazy nghĩa là không tốn bộ nhớ để xử lý.” | Không. `sorted` có thể đệm toàn bộ dữ liệu khi terminal chạy. |
| “`sorted()` luôn chạy ngay khi gọi.” | Không. Stream trung gian thường lười khởi động. |
| “`distinct` dùng comparator đã truyền cho `sorted`.” | Không. `distinct` dựa vào `Object.equals`, không dùng comparator ấy. |
| “Hai object có cùng dữ liệu chắc chắn bị distinct loại một.” | Chỉ nếu quan hệ `equals` thực sự coi chúng bằng nhau. |
| “Hash code trùng nghĩa là hai object bằng nhau.” | Sai. Còn phải kiểm tra `equals`. |
| “`sorted` ổn định ngay cả với nguồn unordered.” | Không có bảo đảm stability cho nguồn unordered. |
| “`distinct` luôn giữ phần tử xuất hiện đầu.” | Chỉ có bảo đảm này với stream có encounter order. |
| “`distinct().sorted()` luôn giống `sorted().distinct()`.” | Có thể khác đại diện khi `equals` không nhất quán với comparator. |
| “`sorted().limit(3)` chỉ cần sắp ba phần tử đầu.” | Sai về ngữ nghĩa; cần chọn ba giá trị nhỏ nhất từ toàn bộ nguồn. |
| “`limit(3).distinct()` luôn trả đủ ba phần tử.” | Không nếu ba phần tử đầu trùng nhau. |
| “Nguồn vô hạn vẫn sắp toàn cục được vì Stream lazy.” | Sai. Global sort không thể hoàn tất với nguồn vô hạn tùy ý. |
| “Cứ dùng parallel là distinct/sorted nhanh hơn.” | Không; có thể thêm buffering và coordination. |
| “`unordered()` không làm đổi thứ gì người dùng quan tâm.” | Có thể mất first encounter và làm kết quả không xác định. |
| “`Collectors.toSet()` bảo đảm thứ tự đầu vào.” | Không. Dùng collection có thứ tự nếu cần. |
| “Một predicate `filter` lưu `HashSet` là cách distinct theo key an toàn mọi nơi.” | Không; mutable state, parallel và reuse dễ gây lỗi. |
| “`Stream.toList()` và `Collectors.toList()` y hệt nhau.” | Khác phiên bản và cam kết về khả năng sửa list. |
| “Callback của Stream chắc chắn chạy đúng một lần và đúng thứ tự.” | Không nên dựa vào side effect; Stream có cơ chế tối ưu và parallel. |
| “Tính bất biến không quan trọng khi dùng distinct.” | Nếu trường tham gia equals/hashCode thay đổi, kết quả tập có thể khó đoán. |

## 25. Bài tập và lời giải mẫu

### Bài 1. Phân loại stateful/stateless

Phân loại `map`, `filter`, `sorted`, `distinct` theo việc phép toán **cần ghi nhớ lịch sử hoặc giữ dữ liệu**.

**Đáp án:** `map` và `filter` là stateless intermediate operations theo API; `sorted` và `distinct` là stateful. Callback trong `map`/`filter` vẫn có thể gây tác dụng phụ, nhưng đó là một khía cạnh khác.

### Bài 2. Dự đoán kết quả

```java
List<Integer> source = Arrays.asList(4, 2, 4, 1, 3);

List<Integer> a = source.stream()
    .distinct().sorted()
    .collect(Collectors.toList());
```

**Đáp án:** `[1, 2, 3, 4]`.

### Bài 3. `sorted().limit` hay `limit().sorted`?

Với `[9,1,7,2]`, hai pipeline sau trả gì?

```java
source.stream().sorted().limit(2);
source.stream().limit(2).sorted();
```

**Đáp án:** Pipeline đầu có kết quả `[1,2]`, pipeline sau `[1,9]` khi thu về list.

### Bài 4. Khử trùng lặp trước hay sau `limit`?

Với `[1,1,2,3]`, dự đoán:

```java
source.stream().distinct().limit(2);
source.stream().limit(2).distinct();
```

**Đáp án:** `[1,2]` và `[1]` theo thứ tự.

### Bài 5. Comparator không phân biệt hoa/thường

```java
List<String> names =
    Arrays.asList("Java", "java", "JAVA");

names.stream()
    .sorted(String.CASE_INSENSITIVE_ORDER)
    .distinct();
```

**Hỏi:** Còn bao nhiêu chuỗi sau terminal `collect`?

**Đáp án:** Vẫn còn **ba** vì `String.equals` phân biệt hoa/thường. `sorted` không thay đổi quan hệ bằng nhau của `distinct`.

### Bài 6. Vì sao bản ghi được giữ có thể đổi?

Một `Entry` có `equals` theo `id`, comparator theo `priority`. Vì sao `distinct().sorted(...)` có thể khác `sorted(...).distinct()`?

**Đáp án:** Pipeline đầu giữ đại diện **gặp đầu trong nguồn** cho mỗi ID, rồi sắp. Pipeline sau sắp theo `priority` trước, nên bản ghi được giữ cho mỗi ID có thể là một đại diện khác. Điều này thay đổi dữ liệu đầu ra, không chỉ thay đổi tốc độ.

### Bài 7. Nguồn vô hạn

Điều gì xảy ra nếu chạy:

```java
Stream.generate(() -> 1)
    .distinct()
    .limit(2)
    .collect(Collectors.toList());
```

**Đáp án:** Nguồn chỉ tạo số `1`, nên không bao giờ có **hai giá trị khác nhau**. Pipeline không thể hoàn tất bình thường bằng cách tìm đủ hai giá trị; không nên chạy ví dụ thực tế.

### Bài 8. Sắp nguồn vô hạn

Có nên gọi:

```java
Stream.iterate(0, n -> n + 1)
    .sorted()
    .findFirst();
```

**Đáp án:** Không. Việc sort toàn bộ nguồn vô hạn không thể hoàn tất theo ngữ nghĩa tổng quát của global sort. Nếu chỉ muốn vài phần tử đầu, dùng `limit(k)` **trước** khi sort, nhưng hiểu rằng đó là sort **mẫu hữu hạn**, không phải top-K toàn bộ nguồn.

### Bài 9. `HashSet` và `LinkedHashSet`

Khi cần bộ giá trị duy nhất **theo thứ tự xuất hiện** từ `List`, nên dùng `Collectors.toSet()` hay `Collectors.toCollection(LinkedHashSet::new)`?

**Đáp án:** Dùng `LinkedHashSet` nếu cần collection kiểu set **có thứ tự chèn**. `Collectors.toSet()` không bảo đảm thứ tự duyệt. Nếu muốn kết quả kiểu List, `stream.distinct().collect(Collectors.toList())` là cách rõ ràng.

### Bài 10. `IntStream` và comparator giảm dần

`Arrays.stream(int[])` có hỗ trợ trực tiếp `.sorted(Comparator.reverseOrder())` không?

**Đáp án:** Không; `IntStream.sorted()` chỉ có natural ascending order. Có thể `.boxed().sorted(Comparator.reverseOrder())` nếu cần comparator trên object, với đánh đổi boxing.

### Bài 11. Chọn bản mới nhất theo SKU

Một nguồn có ba sản phẩm cùng SKU với các version `1,3,2`. `distinct()` có tự chọn version `3` không?

**Đáp án:** Không. `distinct` không có chính sách “version lớn nhất”; nó dựa trên `equals` và first encounter khi có thứ tự. Hãy chọn theo key với merge rule, ví dụ `Collectors.toMap(Product::sku, identity(), BinaryOperator.maxBy(comparingLong(Product::version)))`, rồi mới sort/limit theo mục tiêu.

### Bài 12. Parallel stream có bảo toàn first encounter không?

Nếu gọi `orderedList.parallelStream().distinct()`, Java có phải giữ đại diện gặp đầu theo encounter order không?

**Đáp án:** **Có**, khi stream có encounter order, `distinct` ổn định theo hợp đồng, kể cả khi việc giữ ổn định ở parallel có thể tốn chi phí. Nhưng thêm `.unordered()` thì bỏ ràng buộc giữ đại diện đầu tiên.

### Bài 13. Thứ tự nào nên đặt trước?

Muốn lọc sản phẩm **còn hàng**, lấy bản mới nhất theo SKU rồi sort theo giá tăng và lấy 10 sản phẩm, hãy đề xuất chuỗi xử lý có nghĩa.

**Gợi ý đáp án:** Trước hết xác thực dữ liệu và quyết định “còn hàng” theo snapshot/điều kiện nghiệp vụ. Nhưng nếu một SKU có **nhiều phiên bản với tồn kho khác nhau**, lọc hết hàng **trước** khi chọn bản mới nhất có thể giữ một phiên bản cũ còn hàng dù phiên bản mới đã hết. Khi nghiệp vụ yêu cầu trạng thái của **bản mới nhất**, hãy **chọn bản mới nhất theo SKU trước**, rồi lọc `available > 0`, sort theo giá, cuối cùng `limit(10)`. Tránh tự đổi thứ tự dựa vào giả định hiệu năng.

## 26. Checklist thiết kế pipeline với `sorted` và `distinct`

1. **Nguồn có encounter order không?** `List`, `HashSet`, `LinkedHashSet`, stream đã `unordered()` hay đã `sorted()`?
2. **“Trùng” được định nghĩa thế nào?** Theo `equals` của object, ID nghiệp vụ hay comparator?
3. **`equals`/`hashCode` có hợp đồng đúng không?** Các trường tham gia có thể thay đổi trong lúc stream đang chạy không?
4. **Điều gì quyết định thứ tự?** Natural ordering, comparator, khóa phụ và chính sách `null`?
5. **Đối tượng được giữ là bản nào?** First encounter, phiên bản mới nhất, giá thấp nhất hay một tiêu chí khác?
6. **Có phép stateful nào toàn cục không?** `sorted`, `distinct`, `limit`, `skip`; chúng có cần buffer/barrier không?
7. **Nguồn có hữu hạn không?** Nếu không, có ranh giới `limit`, cửa sổ hoặc một thuật toán thay thế thích hợp?
8. **`limit` đặt ở đâu?** Có đang thay đổi top-K toàn cục thành top-K của prefix không?
9. **Có đổi chỗ thao tác không?** `map`, `filter`, `sorted`, `distinct` có đang cùng một ngữ nghĩa sau thay đổi không?
10. **Dữ liệu lớn tới mức nào?** Có cần `O(n log n)` sort và bộ nhớ gần `O(n)` cho một lần xử lý?
11. **Có thể chuyển công việc xuống nguồn dữ liệu không?** Index, `ORDER BY`, `DISTINCT`, giới hạn K hoặc truy vấn nhóm có phù hợp không? Cần xét ngữ nghĩa SQL khác Stream.
12. **Có cần `parallel()` không?** Thử sau khi có benchmark và hiểu chi phí giữ thứ tự/barrier.
13. **Có side effect trong mapper, comparator, predicate không?** Nên tách chúng khỏi quyết định thuần và tránh phụ thuộc số lần gọi.
14. **Cần loại collection nào?** `List` có thứ tự, `LinkedHashSet`, `TreeSet`, `Map` theo key hay collector với merge rule?
15. **Đã kiểm thử các trường hợp khác quan hệ chưa?** Đầu vào rỗng, tất cả trùng, tất cả khác nhau, comparator ties, null, nguồn không thứ tự.
16. **Phiên bản Java nào?** Dùng `Collectors.toList()` với Java 8, và hiểu khác biệt khi chuyển sang `Stream.toList()` của Java 16+.

**Kết luận:** `sorted` và `distinct` cho phép viết các pipeline Stream rất súc tích, nhưng chúng **không phải những phép biến đổi độc lập từng phần tử**. `sorted` thường cần biết toàn bộ đầu vào hữu hạn để xác định thứ tự, còn `distinct` cần nhớ các giá trị đã gặp theo `equals`/`hashCode`. Chúng có thể tạo chi phí thời gian, bộ nhớ, đồng bộ trong parallel stream và tương tác tinh vi với `limit`, `findFirst` cũng như thứ tự gặp phần tử. Khi giữ đúng **ngữ nghĩa nghiệp vụ của phép chọn đại diện, thứ tự và phạm vi dữ liệu**, ta có thể dùng Stream API theo phong cách lập trình hàm một cách rõ ràng mà không đánh đổi tính đúng chỉ để làm pipeline ngắn hơn.
