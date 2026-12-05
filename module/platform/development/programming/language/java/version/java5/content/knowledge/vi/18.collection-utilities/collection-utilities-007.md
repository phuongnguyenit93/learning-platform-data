# Collections.frequency để đếm phần tử theo equals

## 1. Đếm phần tử theo ý nghĩa bằng nhau

Khi xử lý dữ liệu trong Java, một collection có thể chứa nhiều phần tử biểu diễn cùng một giá trị logic. Ví dụ, danh sách mã sản phẩm có thể chứa nhiều đối tượng khác nhau nhưng cùng mã; danh sách nhãn có thể lặp lại cùng chuỗi; một tập kết quả có thể cần biết một trạng thái xuất hiện bao nhiêu lần.

`Collections.frequency(collection, target)` là tiện ích chuẩn của `java.util.Collections` để **đếm số phần tử trong collection được xem là bằng đối tượng cần tìm theo `equals`**. Phương thức duyệt collection và đếm từng phần tử phù hợp. Nó không cần collection phải là `List`, cũng không sử dụng thứ tự sắp xếp của `Comparator` để quyết định phần tử nào được tính.

Đây là API được giới thiệu từ Java 5 và vẫn áp dụng trong Java hiện đại. Trong module `JAVA_VERSION_JAVA5`, bài học kết nối `Collections` với hợp đồng `equals/hashCode`, các triển khai collection, hiệu năng và những trường hợp dễ nhầm giữa “cùng giá trị”, “cùng đối tượng” và “đứng cùng vị trí trong thứ tự sắp xếp”.

Sau bài học, bạn có thể:

- Sử dụng đúng chữ ký `Collections.frequency(Collection<?> c, Object o)`.
- Giải thích chính xác cách `equals` quyết định phần tử được đếm.
- Đếm cả phần tử `null` và hiểu giới hạn do từng collection đặt ra.
- Phân biệt kết quả của `frequency` với `contains`, `Set`, `Comparator` và thao tác stream.
- Ước lượng độ phức tạp và chọn cách đếm phù hợp khi có nhiều truy vấn.
- Tránh lỗi do `equals` không đúng hợp đồng, phần tử mutable hoặc collection bị thay đổi đồng thời.

## 2. Cú pháp và hành vi cơ bản

Chữ ký API:

~~~java
public static int frequency(Collection<?> c, Object o)
~~~

- `c` là collection cần duyệt.
- `o` là đối tượng cần đếm.
- Kết quả là số phần tử trong `c` được xem là bằng `o` theo `equals`.
- Phương thức trả về `int`; không sửa collection và không sắp xếp lại phần tử.

Ví dụ với chuỗi:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

public final class FrequencyStringsDemo {
    public static void main(String[] args) {
        List<String> languages =
                Arrays.asList("Java", "Kotlin", "Java", "Go", "Java");

        int javaCount = Collections.frequency(languages, "Java");
        int goCount = Collections.frequency(languages, "Go");
        int rustCount = Collections.frequency(languages, "Rust");

        System.out.println(javaCount); // 3
        System.out.println(goCount);   // 1
        System.out.println(rustCount); // 0
    }
}
~~~

Phương thức chỉ đếm các phần tử bằng đối tượng đích. Nó không trả về vị trí, không xóa phần tử và không gộp các phần tử trùng nhau.

| Collection | Đối tượng đích | Kết quả |
| --- | --- | ---: |
| `["Java", "Go", "Java"]` | `"Java"` | 2 |
| `["Java", "Go", "Java"]` | `"Go"` | 1 |
| `["Java", "Go", "Java"]` | `"Rust"` | 0 |
| `[]` | Bất kỳ giá trị nào | 0 |

Thứ tự tham số cần nhớ là **collection trước, đối tượng cần đếm sau**: `Collections.frequency(languages, "Java")`. Đây là phương thức static, nên không gọi theo dạng `languages.frequency("Java")`.

## 3. `equals` mới là tiêu chí quyết định

Về hành vi, phương thức đếm mỗi phần tử `e` theo logic tương đương:

~~~java
target == null ? element == null : target.equals(element)
~~~

Nếu đối tượng đích không `null`, `equals` của đối tượng đích được dùng để so sánh với từng phần tử. Nếu đối tượng đích là `null`, chỉ những phần tử `null` mới được tính.

Vì vậy, kết quả không dựa trên:

- Cùng tham chiếu bộ nhớ (`==`).
- Cùng vị trí trong danh sách.
- Cùng kết quả của một comparator bất kỳ.
- Cùng `hashCode()`.
- Cùng chuỗi hiển thị từ `toString()`.

### 3.1. Đối tượng khác nhau nhưng bằng nhau theo giá trị

Với lớp tự định nghĩa, nếu muốn hai đối tượng khác instance nhưng cùng mã được tính là bằng nhau, cần cài đặt `equals` theo giá trị:

~~~java
import java.util.Objects;

final class ProductCode {
    private final String value;

    ProductCode(String value) {
        this.value = Objects.requireNonNull(value, "value");
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof ProductCode)) {
            return false;
        }
        ProductCode that = (ProductCode) other;
        return value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }
}
~~~

Dùng lớp này để đếm:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public final class FrequencyObjectDemo {
    public static void main(String[] args) {
        List<ProductCode> codes = new ArrayList<>();
        codes.add(new ProductCode("P-100"));
        codes.add(new ProductCode("P-200"));
        codes.add(new ProductCode("P-100"));

        ProductCode search = new ProductCode("P-100");

        System.out.println(codes.get(0) == search); // false
        System.out.println(codes.get(0).equals(search)); // true
        System.out.println(Collections.frequency(codes, search)); // 2
    }
}
~~~

Hai đối tượng `ProductCode("P-100")` không phải cùng một instance, nhưng `equals` cho biết chúng biểu diễn cùng mã. Do đó cả hai đều được đếm.

### 3.2. Nếu không override `equals` thì sao?

Mọi lớp Java đều kế thừa `Object.equals`. Mặc định, phương thức này so sánh định danh đối tượng (tương đương kiểm tra cùng tham chiếu). Nếu lớp `ProductCode` không ghi đè `equals`, hai đối tượng được tạo riêng với cùng `value` sẽ không được xem là bằng nhau.

Khi đó, `Collections.frequency(codes, new ProductCode("P-100"))` có thể trả `0` dù collection chứa đối tượng có trường `value` giống hệt. Đây không phải lỗi của `frequency`; collection đang tuân theo hợp đồng `equals` mà lớp đã cung cấp.

### 3.3. Vì sao vẫn cần `hashCode`?

`Collections.frequency` duyệt collection và so sánh bằng `equals`; nó **không dùng `hashCode` để đếm**. Tuy nhiên, nếu lớp định nghĩa equality theo giá trị, vẫn phải tuân thủ hợp đồng chung:

> Nếu hai đối tượng bằng nhau theo `equals` thì chúng phải có cùng `hashCode`.

Điều này cần thiết cho `HashSet`, `HashMap` và các cấu trúc dựa trên hash. Cài đặt `equals` mà bỏ qua `hashCode` có thể khiến những API khác xử lý đối tượng sai, dù một lần gọi `frequency` trên `List` vẫn cho kết quả như mong muốn.

Một triển khai `equals` đúng còn phải có tính phản xạ, đối xứng, bắc cầu, nhất quán và trả `false` khi so với `null`. Nếu hợp đồng này bị phá vỡ, kết quả đếm có thể phụ thuộc vào hướng so sánh và không còn đáng tin cậy.

## 4. Đếm phần tử `null`

`Collections.frequency` hỗ trợ đối tượng đích `null`. Khi gọi:

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<String> values = Arrays.asList("A", null, "B", null, "A");

int nullCount = Collections.frequency(values, null); // 2
int aCount = Collections.frequency(values, "A");     // 2
~~~

Phương thức đếm các phần tử `null` trong collection, không gọi `equals` trên `null`.

Tuy nhiên, khả năng **lưu `null`** phụ thuộc vào collection:

| Collection | Có cho phép thêm `null`? | Hệ quả khi đếm |
| --- | --- | --- |
| `ArrayList` | Có | Có thể đếm các phần tử `null` |
| `LinkedList` | Có | Có thể đếm các phần tử `null` |
| `HashSet` | Cho phép một `null` | Kết quả tối đa 1 nếu phần tử null tồn tại |
| `TreeSet` tự nhiên với kiểu không hỗ trợ null | Thường từ chối `null` | Không thể thêm null theo thứ tự tự nhiên thông thường |
| `List.of(...)` | Không cho phép `null` | Tạo list với null sẽ ném `NullPointerException` |

Không nên nhầm `Collections.frequency(collection, null)` với việc collection chắc chắn có thể chứa null. Đối tượng đích null được hỗ trợ; collection vẫn tuân theo quy tắc riêng của nó.

Nếu truyền chính collection là `null`, phương thức không thể duyệt và sẽ ném `NullPointerException`. Trong API ứng dụng, nên xác định rõ collection đầu vào có bắt buộc khác null hay không.

## 5. Phần tử trùng trong List, Set và các collection khác

`frequency` áp dụng cho interface `Collection`, nên có thể dùng với nhiều triển khai. Nhưng số lượng phần tử được đếm phụ thuộc vào **những phần tử thực sự được collection lưu giữ**.

### 5.1. List có thể chứa nhiều phần tử bằng nhau

~~~java
List<String> names = Arrays.asList("An", "Bình", "An", "An");
int count = Collections.frequency(names, "An"); // 3
~~~

`List` cho phép phần tử lặp, nên kết quả có thể lớn hơn 1. `frequency` duyệt mọi lần xuất hiện và cộng từng phần tử phù hợp.

### 5.2. Set đã loại trùng theo hợp đồng của nó

~~~java
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

Set<String> roles = new HashSet<>(Arrays.asList(
        "ADMIN", "USER", "ADMIN"));

int count = Collections.frequency(roles, "ADMIN"); // 1
~~~

`HashSet` không lưu nhiều phần tử bằng nhau theo `equals`/`hashCode`. Do đó, một giá trị chỉ có thể xuất hiện tối đa một lần trong tập hợp hợp lệ theo hợp đồng `Set`. Nếu mục tiêu chỉ là biết có hay không, `roles.contains("ADMIN")` thể hiện ý định rõ hơn và thường hiệu quả hơn so với quét bằng `frequency`.

### 5.3. Comparator có thể không tương đương `equals`

Một tình huống tinh tế xuất hiện với `SortedSet` hoặc `TreeSet`: cấu trúc sắp xếp dùng `compareTo`/`Comparator.compare` để xác định hai phần tử có cùng vị trí thứ tự hay không. `Collections.frequency` vẫn đếm theo `equals`.

Ví dụ với `BigDecimal`:

~~~java
import java.math.BigDecimal;
import java.util.Collections;
import java.util.TreeSet;

TreeSet<BigDecimal> amounts = new TreeSet<>();
amounts.add(new BigDecimal("1.0"));

boolean contains = amounts.contains(new BigDecimal("1.00")); // true
int frequency = Collections.frequency(
        amounts, new BigDecimal("1.00"));                    // 0
~~~

`BigDecimal.compareTo` xem `1.0` và `1.00` có cùng giá trị số, nên `TreeSet` coi chúng là tương đương theo thứ tự và không thêm một phần tử thứ hai. Nhưng `BigDecimal.equals` còn xét scale, nên `new BigDecimal("1.00").equals(new BigDecimal("1.0"))` là `false`. Khi `frequency` duyệt phần tử đã lưu `1.0`, nó dùng `equals` theo đối tượng đích và trả 0.

Đây là ví dụ của comparator **không nhất quán với equals**. Tài liệu `TreeSet` khuyến nghị thứ tự phải nhất quán với `equals` nếu muốn tập hợp tuân thủ đầy đủ hợp đồng chung của `Set`. Khi gặp collection được sắp theo comparator riêng, cần biết chính xác tiêu chí mà mỗi API sử dụng; đừng suy luận kết quả `frequency` từ `contains`.

## 6. `frequency` khác gì `contains` và stream?

Ba cách dưới đây giải quyết những nhu cầu khác nhau:

| API | Kết quả | Mục đích |
| --- | --- | --- |
| `Collections.frequency(c, o)` | Số lần xuất hiện kiểu `int` | Đếm tất cả phần tử bằng `o` theo `equals` |
| `c.contains(o)` | `boolean` | Kiểm tra có ít nhất một phần tử phù hợp |
| `c.stream().filter(...).count()` | Số lượng kiểu `long` | Đếm theo predicate tùy chỉnh |

Ví dụ:

~~~java
List<String> states = List.of("READY", "RUNNING", "READY");

boolean exists = states.contains("READY"); // true
int count = Collections.frequency(states, "READY"); // 2

long longCount = states.stream()
        .filter("READY"::equals)
        .count(); // 2
~~~

Dùng `contains` khi chỉ cần câu trả lời có/không; dùng `frequency` khi muốn số lượng theo `equals`; dùng stream khi tiêu chí đếm phức tạp hơn, chẳng hạn đếm chuỗi không phân biệt chữ hoa/thường hoặc đối tượng thỏa nhiều điều kiện.

Với đối tượng đích có thể null, predicate nên xử lý rõ:

~~~java
long countIncludingNull = states.stream()
        .filter(value -> java.util.Objects.equals(null, value))
        .count();
~~~

Stream `count()` trả `long`, trong khi `frequency` trả `int`. Với một collection thông thường, số phần tử cũng được biểu diễn qua `size()` kiểu `int`; nếu cần xử lý luồng dữ liệu rất lớn hoặc nguồn không phải collection, API stream có thể phù hợp hơn.

## 7. Độ phức tạp và khi nào nên dùng

`Collections.frequency` phải duyệt các phần tử để biết số lần xuất hiện, nên độ phức tạp thời gian thông thường là **`O(n)`**, với `n` là số phần tử được duyệt. Nó dùng thêm bộ nhớ phụ không đáng kể, về cơ bản là **`O(1)`** ngoài iterator và chi tiết của collection.

| Nhu cầu | Cách phù hợp |
| --- | --- |
| Đếm một giá trị trong một collection vừa phải | `Collections.frequency` |
| Chỉ kiểm tra có tồn tại hay không | `contains` |
| Đếm theo điều kiện tùy chỉnh | `stream().filter(...).count()` |
| Đếm nhiều giá trị khác nhau trên cùng dữ liệu | Xây dựng bảng tần suất bằng `Map<E, Long>` hoặc collector phù hợp |
| Đếm trong dữ liệu lớn/chảy liên tục | Xử lý theo batch/streaming và lưu bộ đếm theo khóa |

Không nên gọi `Collections.frequency` lặp lại cho hàng nghìn giá trị khác nhau trên cùng một collection lớn nếu có thể duyệt một lần để xây dựng bảng tần suất. Ví dụ:

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

List<String> events = List.of("LOGIN", "READ", "LOGIN", "WRITE", "READ", "LOGIN");
Map<String, Long> counts = new HashMap<>();

for (String event : events) {
    counts.merge(event, 1L, Long::sum);
}

System.out.println(counts.get("LOGIN")); // 3
System.out.println(counts.get("READ"));  // 2
~~~

Cách này duyệt dữ liệu một lần trung bình `O(n)`, rồi tra cứu từng số đếm trung bình `O(1)` với `HashMap` khi hash phân bố tốt. Đổi lại, nó cần bộ nhớ cho các giá trị phân biệt. `Map` cũng dựa vào `equals`/`hashCode` của khóa; với khóa mutable hoặc triển khai equality sai, bảng tần suất sẽ không đáng tin cậy.

Nếu chỉ có một hoặc vài giá trị cần đếm, `frequency` đơn giản và dễ đọc hơn. Chọn theo quy mô và số lượng truy vấn thực tế, không tối ưu quá sớm.

## 8. Collection view và wrapper: đếm trên dữ liệu nào?

Tham số của `frequency` là một `Collection`, nên có thể truyền các view do collection hoặc map cung cấp:

~~~java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

Map<String, String> owners = new HashMap<>();
owners.put("service-a", "team-x");
owners.put("service-b", "team-y");
owners.put("service-c", "team-x");

int teamXCount = Collections.frequency(owners.values(), "team-x"); // 2
int keyCount = Collections.frequency(owners.keySet(), "service-a"); // 1
~~~

`Map.values()` là collection view của các giá trị; nhiều khóa có thể ánh xạ đến cùng một giá trị nên số đếm có thể lớn hơn 1. `Map.keySet()` là view của khóa, mỗi khóa chỉ xuất hiện một lần theo hợp đồng map.

Một số collection view khác:

- `list.subList(from, to)` cho phép đếm trong một đoạn của danh sách, không phải toàn bộ danh sách.
- `Collections.unmodifiableCollection(c)` cho view không sửa được; `frequency` vẫn có thể đọc và đếm.
- `Collections.synchronizedCollection(c)` cung cấp wrapper đồng bộ cho các thao tác riêng lẻ, nhưng việc duyệt cần tuân theo hướng dẫn đồng bộ của wrapper.

Ví dụ đếm trong synchronized collection:

~~~java
List<String> synchronizedNames =
        Collections.synchronizedList(new java.util.ArrayList<>());

synchronized (synchronizedNames) {
    int count = Collections.frequency(synchronizedNames, "alice");
    System.out.println(count);
}
~~~

Cần giữ khóa trên chính wrapper trong suốt thao tác duyệt. Chỉ gọi `frequency` mà không đồng bộ bên ngoài không biến quá trình duyệt nhiều bước thành một thao tác nguyên tử.

## 9. Mutable object và thay đổi collection trong khi đếm

`frequency` so sánh trạng thái `equals` tại thời điểm duyệt từng phần tử. Nếu những trường tham gia `equals` thay đổi trong khi đếm, kết quả có thể không còn đại diện cho một trạng thái logic duy nhất.

Ví dụ, một đối tượng `CustomerKey` có `equals` dựa trên trường `code`. Nếu code bị sửa giữa hai lần so sánh, cùng một collection có thể cho kết quả khác nhau dù không có phần tử nào được thêm/xóa. Vì vậy:

- Ưu tiên đối tượng bất biến cho khóa hoặc giá trị dùng trong collection.
- Không sửa trường equality của phần tử khi đang duyệt/đếm.
- Với collection có cấu trúc dựa trên hash hoặc thứ tự, thay đổi trường tham gia `hashCode`/`compareTo` khi phần tử đang nằm trong đó còn có thể phá vỡ các thao tác khác.
- Không dựa vào kết quả `frequency` như một snapshot giao dịch nếu dữ liệu có thể thay đổi đồng thời.

### 9.1. Collection không thread-safe

`ArrayList` và `HashSet` không hỗ trợ thao tác cấu trúc đồng thời tùy tiện. Nếu thread khác thêm hoặc xóa phần tử trong lúc `frequency` duyệt, có thể xuất hiện `ConcurrentModificationException` hoặc hành vi không đáp ứng mong đợi. Fail-fast chỉ là cơ chế phát hiện best-effort, không phải khóa đồng bộ.

Hãy dùng khóa chung hoặc một cấu trúc concurrent phù hợp nếu cần đọc trong lúc ghi. Đối với `Collections.synchronizedList`, đồng bộ ngoài quanh cả vòng duyệt như phần trước.

### 9.2. Concurrent collection không hứa snapshot nguyên tử

Với collection concurrent, iterator có thể có ngữ nghĩa weakly consistent hoặc snapshot tùy implementation. `Collections.frequency` chỉ duyệt qua iterator được cung cấp; nó không thêm bảo đảm snapshot hay khóa toàn collection. Ví dụ, view `ConcurrentHashMap.values()` có iterator weakly consistent: kết quả có thể phản ánh một phần thay đổi diễn ra trong khi duyệt.

Nếu nghiệp vụ yêu cầu con số chính xác tại một thời điểm chốt, cần cơ chế snapshot, khóa hoặc giao thức đồng bộ phù hợp với nguồn dữ liệu. Đừng xem một lần gọi `frequency` là phép đọc thống nhất theo thời gian chỉ vì collection có hỗ trợ concurrent.

## 10. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| `frequency` so sánh bằng `==` | Nó đếm theo `equals`, với trường hợp `null` được xử lý riêng |
| Hai object có cùng trường dữ liệu chắc chắn được đếm chung | Chỉ khi `equals` của lớp định nghĩa chúng bằng nhau |
| `hashCode` quyết định số lần đếm | `frequency` không dùng hash để đếm; `hashCode` vẫn cần nhất quán với `equals` cho hash collection |
| Comparator trả `0` thì `frequency` cũng xem là bằng | Không; `frequency` dùng `equals`, không dùng comparator |
| `Set` luôn có thể trả tần suất lớn hơn 1 | Set hợp lệ không giữ nhiều phần tử bằng nhau theo hợp đồng của nó |
| `contains` và `frequency` tương đương | Một bên trả boolean, bên kia đếm toàn bộ phần tử |
| Iterator của PriorityQueue là thứ tự ưu tiên | Iterator không đảm bảo thứ tự ưu tiên; `frequency` chỉ đếm nên không cần giả định thứ tự |
| `frequency` nhanh như `HashSet.contains` | `frequency` phải duyệt toàn bộ collection, thường `O(n)` |
| Có thể sửa phần tử tùy ý khi đếm | Equality mutable có thể làm kết quả không nhất quán; cấu trúc collection cũng có thể bị ảnh hưởng |
| Dùng concurrent collection thì kết quả luôn là snapshot | Iterator concurrent có ngữ nghĩa riêng; `frequency` không tạo snapshot nguyên tử |

## 11. Bài tập thực hành

Một hệ thống quản lý quyền dùng danh sách:

~~~java
List<String> permissions = Arrays.asList(
        "READ", "WRITE", "READ", "ADMIN", null, "READ", null);
~~~

Hãy dự đoán kết quả:

1. `Collections.frequency(permissions, "READ")`
2. `Collections.frequency(permissions, "ADMIN")`
3. `Collections.frequency(permissions, "DELETE")`
4. `Collections.frequency(permissions, null)`

Tiếp theo, xét lớp `ProductCode` ở phần 3.1. Tạo hai đối tượng `p1` và `p2` với cùng value, rồi đặt cả hai vào một `ArrayList`. Đếm bằng một đối tượng thứ ba `p3` có cùng value. Sau đó thử bỏ `equals` và `hashCode` để quan sát khác biệt.

### Đáp án định hướng

- `READ` xuất hiện 3 lần.
- `ADMIN` xuất hiện 1 lần.
- `DELETE` không xuất hiện nên kết quả 0.
- `null` xuất hiện 2 lần.
- Với `ProductCode` triển khai `equals` theo value, đối tượng thứ ba vẫn đếm được cả hai phần tử dù không cùng tham chiếu.
- Khi bỏ `equals`, mặc định `Object.equals` so sánh định danh; đối tượng thứ ba không bằng hai instance đã lưu nên kết quả 0. Khi dùng `HashSet`/`HashMap`, việc bỏ hoặc triển khai sai `hashCode` còn gây vấn đề cho cấu trúc dựa trên hash.

## 12. Checklist sử dụng trong dự án

Trước khi dùng `Collections.frequency`, hãy xác định:

1. **Collection nào cần đếm?** Toàn bộ collection, một subList, view của map hay wrapper?
2. **Đối tượng đích được so sánh bằng gì?** Kiểm tra `equals` của lớp và chiều so sánh của đối tượng đích.
3. **Có phần tử null không?** Collection có cho phép null hay không, và null mang ý nghĩa gì?
4. **Collection có phần tử trùng không?** List có thể có nhiều; Set thường chỉ có một theo equality contract.
5. **Comparator có khác equals không?** Đặc biệt với SortedSet/TreeSet và các kiểu như BigDecimal.
6. **Chỉ cần có/không hay cần số lượng?** Dùng `contains` nếu chỉ cần boolean.
7. **Có nhiều truy vấn đếm không?** Cân nhắc xây dựng bảng tần suất một lần bằng Map.
8. **Dữ liệu có thay đổi đồng thời không?** Chọn khóa hoặc snapshot phù hợp; đừng giả định frequency là atomic.
9. **Đối tượng có mutable equality không?** Ưu tiên key bất biến và tuân thủ equals/hashCode.
10. **Có yêu cầu kiểu đếm lớn hơn int không?** `frequency` trả int; cân nhắc luồng dữ liệu/stream và kiểu long khi hợp đồng yêu cầu.

`Collections.frequency` là một API nhỏ nhưng diễn đạt rõ ý định: đếm mọi phần tử bằng đối tượng đích theo `equals`. Khi hiểu đúng hợp đồng equality, cách collection lưu phần tử, giới hạn comparator và chi phí duyệt tuyến tính, ta có thể sử dụng nó an toàn cho các bài toán thống kê và kiểm tra dữ liệu trong Java hiện đại.
