# Khử trùng, sắp xếp và ảnh hưởng của quy tắc bằng nhau

Trong xử lý tập hợp, hai yêu cầu tưởng chừng đơn giản — **loại phần tử trùng** và **sắp xếp phần tử** — lại phụ thuộc vào một câu hỏi nền tảng: **«Hai phần tử được xem là cùng một khi nào?»**. Với danh sách sản phẩm, «cùng mã sản phẩm» có thể là trùng; với đơn hàng, hai đơn cùng số tiền chưa chắc là một đơn; với hai chuỗi Unicode, cách viết nhìn giống nhau chưa chắc có cùng dãy ký tự; với số thập phân, `1.0` và `1.00` có thể bằng nhau về số học nhưng khác nhau về biểu diễn.

Java cung cấp nhiều công cụ: `Stream.distinct()`, `HashSet`, `LinkedHashSet`, `TreeSet`, `List.sort`, `Stream.sorted`, `Comparator`, `Collectors.toMap` và `groupingBy`. Chúng **không nhất thiết dùng cùng một quy tắc nhận diện phần tử trùng**, cũng không có cùng cam kết về **thứ tự** hay **tính bất biến**. Nếu không nắm rõ hợp đồng, một pipeline có thể biên dịch và chạy nhưng âm thầm làm mất bản ghi, gộp sai khách hàng hoặc trả đầu ra không ổn định.

Bài thuộc chương **Biến đổi tập hợp**, module **FUNCTIONAL_PROGRAMMING**. Ta tiếp cận biến đổi tập hợp như những phép trên **giá trị**, ưu tiên hàm thuần và dữ liệu bất biến ở functional core, đồng thời phân tích hợp đồng `equals`/`hashCode`, tính tương thích của comparator, tính ổn định khi sắp xếp và những đánh đổi về bộ nhớ, hiệu năng, lazy evaluation và xử lý song song.

> **Phạm vi:** Ví dụ dùng Java 17 trở lên. Quy tắc mã khách hàng, SKU và thứ tự ưu tiên trong case study là các **quy tắc minh họa được chỉ định rõ**, không phải chuẩn phổ quát cho mọi hệ thống. Nhiều đoạn code được trình bày riêng để giải thích một ý; phần thực hành tổng hợp có một lớp Java 17 độc lập. Chưa thực hiện vòng Content QA chuyên môn ở STEP 4.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **equality theo giá trị**, **identity tham chiếu**, **equality theo khóa nghiệp vụ** và **equivalence do comparator**.
2. Dự đoán kết quả `distinct()`, `HashSet`, `LinkedHashSet` và `TreeSet` trên cùng dữ liệu.
3. Giải thích yêu cầu `equals`/`hashCode` và hậu quả khi dùng khóa mutable.
4. Viết comparator hợp đồng nhất quán: phản đối xứng về dấu, bắc cầu và quy tắc cùng lớp so sánh.
5. Biết khi nào comparator **không nhất quán với equals** và tại sao điều này nguy hiểm cho sorted sets/maps.
6. Phân biệt **khử trùng theo cả đối tượng** với **khử trùng theo ID hoặc khóa được chiếu ra**.
7. Hiểu vai trò của **encounter order**, sort ổn định và thứ tự xuất hiện đầu tiên.
8. Tạo kết quả bất biến khi cần, không nhầm `Stream.toList()` với mọi collector.
9. Tổ chức xử lý dữ liệu theo `filter → normalize → deduplicate → sort` đúng hợp đồng.
10. Xử lý duplicate keys ở `Collectors.toMap` với merge policy tường minh.
11. Phân biệt `groupingBy` (giữ nhóm) với `distinct` (loại bớt bản ghi).
12. Đánh giá ảnh hưởng của Unicode normalization, locale, case folding, `BigDecimal` và `double` tới equality.
13. Nhận ra tác dụng phụ, dữ liệu mutable và parallel stream có thể phá tính tái lập.
14. Kiểm thử các luật, trường hợp biên và tính đúng nghiệp vụ của quy tắc khử trùng/sắp xếp.

## 2. «Trùng» không phải một thuộc tính tự nhiên duy nhất

Giả sử có ba giao dịch:

~~~text
Transaction A: txId=T-001, customer=C-07, amount=100
Transaction B: txId=T-002, customer=C-07, amount=100
Transaction C: txId=T-001, customer=C-07, amount=100
~~~

Tùy ý nghĩa:

- **Trùng cùng transaction ID:** A và C trùng; B khác.
- **Trùng cùng customer ID:** cả A, B, C cùng nhóm khách hàng.
- **Trùng cùng amount:** cả ba có cùng số tiền, nhưng không nên xóa chúng khi thống kê doanh thu.
- **Trùng toàn bộ snapshot:** A và C bằng nhau nếu mọi component giống nhau; A và B khác ở txId.

Một chữ `distinct` đơn độc không nói được **định nghĩa trùng theo miền**. Phải chọn **quan hệ tương đương** mong muốn trước, rồi chọn API phù hợp.

## 3. Ba quan hệ dễ bị nhầm

| Quan hệ | Cách biểu đạt | Dùng khi nào? |
|---|---|---|
| **Reference identity** | `a == b` trên object | Muốn biết có cùng object instance |
| **Object value equality** | `a.equals(b)` | So nội dung theo hợp đồng của kiểu |
| **Domain-key equality** | `key(a).equals(key(b))` | Cùng ID/khóa nghiệp vụ, dù snapshot khác |
| **Comparator equivalence** | `compare(a,b) == 0` | Cùng lớp thứ tự theo comparator |

Ví dụ:

~~~java
record Order(String id, long totalCents) {}

Order first = new Order("ORD-7", 100);
Order sameState = new Order("ORD-7", 100);
Order nextRevision = new Order("ORD-7", 200);

System.out.println(first == sameState);       // false
System.out.println(first.equals(sameState));   // true
System.out.println(first.equals(nextRevision)); // false
System.out.println(first.id().equals(nextRevision.id())); // true
~~~

**Kết luận:** hai snapshot khác state có thể thuộc **cùng entity theo ID**. Xóa «bản ghi trùng» theo `equals` và xóa theo `Order.id` là **hai thao tác khác nhau**.

## 4. Java equals phải là một quan hệ tương đương

Theo hợp đồng chung của `Object.equals`, trên các đối tượng khác null trong miền hợp lệ, phép so cần:

- **Phản xạ:** `x.equals(x)` là true.
- **Đối xứng:** `x.equals(y) == y.equals(x)`.
- **Bắc cầu:** nếu `x.equals(y)` và `y.equals(z)` thì `x.equals(z)`.
- **Nhất quán:** kết quả không thay đổi nếu thông tin dùng cho equality không thay đổi.
- **So với null:** `x.equals(null)` trả false.

Đây không chỉ là lý thuyết: `HashSet`, `HashMap` và `Stream.distinct()` dựa vào việc equality có nghĩa nhất quán.

~~~java
record Point(int x, int y) {}

Point a = new Point(1, 2);
Point b = new Point(1, 2);

System.out.println(a.equals(b)); // true
~~~

`record` sinh `equals` và `hashCode` dựa trên các component. Nhưng nếu component là mutable reference, **giá trị tham gia equality có thể đổi sau khi đưa record vào một collection**, gây lỗi.

## 5. HashCode phải tương thích với equals

Quy tắc không thể bỏ:

\[
a.equals(b)\Rightarrow a.hashCode()=b.hashCode().
\]

**Điều ngược lại không đúng:** hai giá trị có cùng hash code vẫn có thể **khác nhau**. Hash collision là khả năng bình thường; cấu trúc hash phải dùng equality để phân biệt các phần tử cùng bucket.

~~~java
record UserId(String value) {}

UserId x = new UserId("U-1");
UserId y = new UserId("U-1");
UserId z = new UserId("U-2");

System.out.println(x.equals(y)); // true
System.out.println(x.hashCode() == y.hashCode()); // true
System.out.println(x.equals(z)); // false
~~~

Nếu override `equals` trong class thường mà quên override `hashCode` tương thích, thao tác thêm/tra cứu trong `HashSet` hoặc `HashMap` có thể hoạt động sai kỳ vọng.

## 6. HashSet: tập hợp không cho phần tử bằng nhau

~~~java
import java.util.HashSet;
import java.util.Set;

Set<String> names = new HashSet<>();
names.add("An");
names.add("Bình");
names.add("An");

System.out.println(names.size()); // 2
~~~

`HashSet` dùng hash và equality để không giữ hai phần tử được xem là bằng nhau. **Không nên suy ra thứ tự duyệt từ thứ tự thêm**:

~~~java
// Không có hợp đồng rằng:
// new HashSet<>(List.of("B","A")).iterator()
// sẽ luôn cho "B" rồi "A".
~~~

Thứ tự phần tử có thể thay đổi do hashing, dung lượng, implementation và các thao tác cập nhật. **Không dùng thứ tự `HashSet` làm giao thức đầu ra**.

## 7. LinkedHashSet: khử trùng và giữ thứ tự gặp đầu tiên

~~~java
import java.util.LinkedHashSet;
import java.util.List;

List<String> input =
    List.of("B", "A", "B", "C", "A");

List<String> uniqueInOrder =
    List.copyOf(new LinkedHashSet<>(input));

System.out.println(uniqueInOrder); // [B, A, C]
~~~

Trong tình huống xây `LinkedHashSet` mới từ input và không xóa/đưa lại phần tử, ta giữ **thứ tự xuất hiện đầu tiên của mỗi giá trị**. Điều này hữu ích cho pipeline:

~~~text
Input: B, A, B, C, A
        |  |     |
        v  v     v
Unique: B, A, C
~~~

**Lưu ý:** một `LinkedHashSet` mặc định duy trì insertion order, nhưng việc «giữ phần tử đầu tiên» về dữ liệu *khi nhiều object khác nhau có cùng key* cần chọn chính sách riêng — `LinkedHashSet` chỉ nhìn `equals` của object, không tự nhận `CustomerId` trong snapshot.

## 8. Stream.distinct: quy tắc theo equals của phần tử

~~~java
import java.util.List;

List<String> input =
    List.of("B", "A", "B", "C", "A");

List<String> unique = input.stream()
    .distinct()
    .toList();

System.out.println(unique); // [B, A, C]
~~~

`Stream.distinct()` là phép trung gian, **stateful**, sử dụng `Object.equals` của phần tử (phối hợp với hashing phù hợp trong implementation).

Với stream có **encounter order**, `distinct` giữ **phần tử xuất hiện đầu tiên** trong mỗi nhóm bằng nhau. Với stream **không có thứ tự gặp xác định** (*unordered*), không được yêu cầu phần tử đại diện nào thắng hoặc thứ tự kết quả theo «đầu tiên».

~~~java
List<Order> orders = List.of(
    new Order("ORD-7", 100),
    new Order("ORD-7", 200)
);

System.out.println(
    orders.stream().distinct().count()
); // 2, vì hai record khác totalCents.
~~~

**Muốn khử trùng theo `Order.id` phải làm rõ khóa nghiệp vụ**, không mặc định `distinct()` trên record snapshot sẽ thực hiện điều đó.

## 9. Tại sao distinct không có tham số keyExtractor?

Java `Stream.distinct()` không có overload `distinct(Function<T,K>)` trong API Stream chuẩn.

~~~java
// KHÔNG BIÊN DỊCH:
// orders.stream().distinct(Order::id)
~~~

Những cách đúng thường là:

1. Dựng `Map<K,T>` với merge policy rõ.
2. Nhóm `groupingBy(key)` rồi xử lý từng nhóm.
3. Sử dụng `Set<K> seen` để lọc theo khóa, nhưng phải xét mutation, parallelism và encounter order.
4. Biến đổi sang một kiểu domain mà equality thật sự phù hợp, **chỉ khi đó là semantics của kiểu**, không tùy tiện override `equals` theo mục tiêu của riêng một báo cáo.

**Đừng sửa `Order.equals` để chỉ so ID chỉ nhằm làm một lần `distinct` dễ viết hơn**, nếu code khác vẫn cần so nội dung record snapshot.

## 10. Sắp xếp là một vấn đề khác khử trùng

~~~java
List<Integer> numbers = List.of(9, 3, 3, 1);

List<Integer> sorted = numbers.stream()
    .sorted()
    .toList();

System.out.println(sorted); // [1, 3, 3, 9]
~~~

`sorted()` giữ hai phần tử `3` vì **sắp xếp không tự khử trùng**.

Ngược lại:

~~~java
List<Integer> unique = numbers.stream()
    .distinct()
    .toList();

System.out.println(unique); // [9, 3, 1]
~~~

`distinct()` không tự sắp tăng dần; với nguồn `List` có encounter order, nó giữ thứ tự phần tử đầu tiên.

Muốn cả hai:

~~~java
List<Integer> uniqueSorted = numbers.stream()
    .distinct()
    .sorted()
    .toList(); // [1, 3, 9]
~~~

Hai mục tiêu phải được **kết hợp có chủ đích**, không giả định một API giải quyết cả hai.

## 11. Comparator xác định một thứ tự

`Comparator<T>` định nghĩa:

~~~java
int compare(T left, T right);
~~~

Giá trị trả về có ý nghĩa theo **dấu**:

- **Âm:** left đứng trước right.
- **0:** hai giá trị thuộc cùng lớp **equivalence theo thứ tự** của comparator.
- **Dương:** left đứng sau right.

**Không bắt buộc** trả chính xác `-1`, `0`, `1`.

~~~java
import java.util.Comparator;

Comparator<String> byLength =
    Comparator.comparingInt(String::length);

System.out.println(byLength.compare("AB", "CD")); // 0
System.out.println("AB".equals("CD"));            // false
~~~

Comparator so độ dài coi `"AB"` và `"CD"` **ngang thứ tự**, nhưng hai chuỗi **không bằng nhau** theo `String.equals`. Đây là nguồn của nhiều bẫy với `TreeSet`.

## 12. Hợp đồng comparator quan trọng hơn cú pháp lambda

Một comparator dùng như thứ tự tổng phải thỏa những yêu cầu như:

1. **Phản đối xứng về dấu:** dấu của `compare(a,b)` trái dấu của `compare(b,a)`.
2. **Bắc cầu:** nếu `a>b` và `b>c`, thì `a>c`.
3. **Nhất quán đối với lớp compare=0:** nếu `compare(a,b)==0`, dấu so sánh của a và b với c phải giống nhau.
4. **Tính ổn định khi phần tử nằm trong cấu trúc:** key dùng cho so sánh không được âm thầm thay đổi.

Một comparator có thể không nhất quán với `equals` mà vẫn là **một thứ tự hợp lệ** theo nghĩa toán học. Nhưng khi đưa nó vào sorted sets/maps, **lớp compare=0** thường quyết định tính duy nhất, nên ta phải hiểu tác động.

### Ví dụ phép trừ có thể phá comparator

~~~java
Comparator<Integer> unsafe =
    (a, b) -> a - b; // Có thể overflow.

Comparator<Integer> safe = Integer::compare;
~~~

Khi `a=Integer.MAX_VALUE` và `b=-1`, phép `a-b` tràn `int`, làm dấu kết quả sai. Dùng `Integer.compare` hoặc `Comparator.comparingInt` giúp giữ luật.

## 13. Sắp xếp theo nhiều khóa với thenComparing

~~~java
record Employee(String name, int age, String team) {}

Comparator<Employee> byTeamAgeName =
    Comparator.comparing(Employee::team)
        .thenComparingInt(Employee::age)
        .thenComparing(Employee::name);
~~~

Thứ tự:

1. So `team`.
2. Nếu bằng nhau theo comparator của team, so `age`.
3. Nếu vẫn bằng nhau, so `name`.

~~~java
List<Employee> employees = List.of(
    new Employee("Chi", 30, "Platform"),
    new Employee("An", 25, "Data"),
    new Employee("Bình", 25, "Platform")
);

List<Employee> sorted = employees.stream()
    .sorted(byTeamAgeName)
    .toList();
~~~

Đây là cách tạo **tie-breaker**. Không phải mọi comparator đều cần tie-breaker: nếu yêu cầu cố ý phân nhóm theo tuổi, comparator chỉ theo tuổi có thể đúng cho việc **sắp thứ tự ổn định**, nhưng **không phù hợp làm quy tắc định danh duy nhất** trong `TreeSet`.

## 14. Sort ổn định và tính xác định

Một phép sắp xếp **ổn định** giữ thứ tự tương đối của các phần tử mà comparator đánh giá bằng nhau.

Java `Stream.sorted` bảo đảm stability cho **ordered streams**. `List.sort` cũng có hợp đồng sắp xếp ổn định.

~~~java
record Event(String id, int priority) {}

List<Event> events = List.of(
    new Event("A", 2),
    new Event("B", 1),
    new Event("C", 2)
);

List<Event> sorted = events.stream()
    .sorted(Comparator.comparingInt(Event::priority))
    .toList();

System.out.println(sorted);
// [Event[id=B, priority=1],
//  Event[id=A, priority=2],
//  Event[id=C, priority=2]]
~~~

Vì A và C có cùng priority, **A đứng trước C** như trong danh sách đầu vào. Điều này không có nghĩa comparator nói A và C **equals**; nó chỉ coi chúng ngang thứ tự.

Với một **unordered stream**, `Stream.sorted` không hứa giữ «thứ tự ban đầu» giữa các phần tử compare=0, vì không có encounter order để giữ.

## 15. TreeSet khử trùng bằng compare == 0

`TreeSet` là một **sorted set**. Nó dùng natural ordering hoặc comparator để tổ chức thứ tự và xác định **hai phần tử có cùng vị trí logic trong set hay không**.

~~~java
import java.util.Comparator;
import java.util.Set;
import java.util.TreeSet;

Set<String> values =
    new TreeSet<>(Comparator.comparingInt(String::length));

values.add("AB");
values.add("CD");
values.add("XYZ");

System.out.println(values.size()); // 2
~~~

`"AB"` và `"CD"` khác nhau theo `equals`, nhưng comparator chỉ so độ dài và trả 0. Vì vậy `TreeSet` giữ **một đại diện** của nhóm độ dài 2.

Nếu xử lý dữ liệu khách hàng:

~~~java
record Customer(String id, String name) {}

Comparator<Customer> onlyByName =
    Comparator.comparing(Customer::name);
~~~

Hai khách hàng **khác ID nhưng cùng tên** sẽ bị coi là trùng trong `TreeSet<>(onlyByName)`. Điều này có thể gây **mất bản ghi nghiệp vụ**.

**Cảnh báo:** `TreeSet` không phải cách «sắp xếp rồi giữ mọi phần tử» nếu comparator có nhiều phần tử compare=0. Nếu cần giữ mọi phần tử, dùng `List` + `sorted` hoặc thêm tie-breaker phù hợp.

## 16. Comparator nhất quán với equals nghĩa là gì?

Một comparator được gọi là **consistent with equals** khi:

\[
compare(a,b)=0\quad\Longleftrightarrow\quad a.equals(b)
\]

trên những giá trị liên quan.

Với `record Customer(String id,String name)`, equality mặc định xét cả `id` và `name`. Comparator chỉ theo `name` không nhất quán với equality.

~~~java
record Customer(String id, String name) {}

Customer a = new Customer("C-1", "An");
Customer b = new Customer("C-2", "An");

Comparator<Customer> byName =
    Comparator.comparing(Customer::name);

System.out.println(a.equals(b)); // false
System.out.println(byName.compare(a, b) == 0); // true
~~~

Hợp đồng `SortedSet`/`SortedMap` theo `Comparator` vẫn điều khiển chúng, nhưng **hành vi tập hợp/map có thể không tương thích trực giác của `Set`/`Map` chung nếu comparator không nhất quán với equals**.

### Đừng chỉ thêm id rồi tưởng chắc chắn nhất quán với equals

~~~java
Comparator<Customer> byNameThenId =
    Comparator.comparing(Customer::name)
        .thenComparing(Customer::id);
~~~

Với record hiện tại chứa đúng hai field `id`, `name` không null, comparator này so đủ cả hai thành phần nên compare=0 tương ứng state equality của record. Nhưng nếu sau này thêm field `region` vào record mà comparator không cập nhật, tính nhất quán có thể lại mất.

**Giữ comparator đồng bộ với định nghĩa equality mà API cần**, chứ không dựa vào một tie-breaker như phương thuốc phổ quát.

## 17. TreeMap cũng dùng comparator để gộp khóa

~~~java
import java.util.Comparator;
import java.util.Map;
import java.util.TreeMap;

Map<String, Integer> quantities =
    new TreeMap<>(String.CASE_INSENSITIVE_ORDER);

quantities.put("sku-a", 1);
quantities.put("SKU-A", 2);

System.out.println(quantities.size()); // 1
System.out.println(quantities.get("sku-a")); // 2
~~~

`TreeMap` xem `"sku-a"` và `"SKU-A"` cùng một khóa theo comparator (trong khi `String.equals` phân biệt chữ hoa và chữ thường), nên `put` lần sau thay value của entry cùng lớp so sánh.

**Điểm cần lưu ý:** key object được giữ có thể là key đầu tiên, không mặc định biến thành chuỗi canonical của key mới. Khi cần mã chuẩn `SKU-A`, hãy **normalize trước khi đưa vào map**, không trông chờ comparator thay đổi representation.

## 18. TreeSet và HashSet có thể cho size khác nhau

~~~java
import java.util.HashSet;
import java.util.TreeSet;

record Ticket(String id, int priority) {}

Ticket a = new Ticket("T-1", 5);
Ticket b = new Ticket("T-2", 5);

HashSet<Ticket> hash = new HashSet<>();
hash.add(a);
hash.add(b);

TreeSet<Ticket> tree = new TreeSet<>(
    Comparator.comparingInt(Ticket::priority)
);
tree.add(a);
tree.add(b);

System.out.println(hash.size()); // 2
System.out.println(tree.size()); // 1
~~~

Không có lỗi runtime ở đây: cả hai cấu trúc đang thực hiện đúng **quan hệ bằng nhau theo hợp đồng riêng** của chúng.

**Lỗi nằm ở thiết kế nếu người gọi tưởng rằng hai cấu trúc có cùng semantics về «trùng ticket».** Trong hệ thống thực, priority thường là thuộc tính thay đổi được và không nên là khóa duy nhất của ticket.

## 19. Sorted set không phải list được sort

| API | Có giữ duplicate theo equality? | Quy tắc sắp xếp | Dùng khi |
|---|---|---|---|
| `List.sort(c)` | Có, giữ nguyên số phần tử | Comparator | Sắp xếp danh sách mutable |
| `Stream.sorted(c)` | Có | Comparator, stable nếu ordered | Tạo pipeline không sửa nguồn |
| `TreeSet(c)` | Không, gộp compare=0 | Comparator | Cần tập phần tử duy nhất theo thứ tự đó |
| `HashSet` | Không, gộp equals | Không bảo đảm order | Membership theo equality |
| `LinkedHashSet` | Không, gộp equals | Insertion order | Unique và thứ tự lần đầu |

Một bảng biểu diễn report có 5 dòng cùng priority cần **5 dòng sau khi sắp xếp**, không phải một `TreeSet` giữ một đại diện priority.

~~~java
List<Ticket> sortedTickets =
    List.of(a, b).stream()
        .sorted(Comparator.comparingInt(Ticket::priority))
        .toList();

System.out.println(sortedTickets.size()); // 2
~~~

## 20. Khử trùng theo khóa nghiệp vụ là một phép biến đổi khác

Giả sử:

~~~java
record OrderVersion(
    String orderId,
    long revision,
    String status
) {}
~~~

Danh sách:

~~~text
ORD-7 / rev=1 / DRAFT
ORD-8 / rev=1 / DRAFT
ORD-7 / rev=2 / APPROVED
~~~

Đây là **ba snapshot**, nhưng **hai entity order** nếu dùng `orderId` làm domain key.

~~~java
List<OrderVersion> versions = List.of(
    new OrderVersion("ORD-7", 1, "DRAFT"),
    new OrderVersion("ORD-8", 1, "DRAFT"),
    new OrderVersion("ORD-7", 2, "APPROVED")
);

System.out.println(
    versions.stream().distinct().count()
); // 3
~~~

Muốn chỉ còn một snapshot cho `ORD-7`, ta phải trả lời trước: **giữ bản đầu, giữ bản cuối, giữ revision lớn nhất hay báo lỗi trùng?**

## 21. Khử trùng theo key: giữ phần tử đầu tiên

Một helper theo vòng lặp:

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Function;

static <T, K> List<T> distinctByKeyFirst(
    List<T> input,
    Function<? super T, ? extends K> keyOf
) {
    Set<K> seen = new HashSet<>();
    List<T> output = new ArrayList<>();

    for (T item : input) {
        K key = keyOf.apply(item);
        if (seen.add(key)) {
            output.add(item);
        }
    }
    return List.copyOf(output);
}
~~~

~~~java
List<OrderVersion> firstSnapshots =
    distinctByKeyFirst(versions, OrderVersion::orderId);

System.out.println(firstSnapshots);
// ORD-7 rev1; ORD-8 rev1.
~~~

**Hợp đồng của helper:**

- Duyệt `List` từ đầu đến cuối.
- Mỗi key mới xuất hiện được thêm một lần.
- Giữ **object đầu tiên** của từng key.
- Output giữ encounter order của các key lần đầu.
- Với code minh họa, `HashSet` hỗ trợ null key nhưng `List.copyOf` không chấp nhận null elements; trong production nên định nghĩa đầu vào non-null rõ.

**Điểm quan trọng:** mutable `seen` và `output` là **state cục bộ** của mỗi lời gọi helper, không phải biến static/shared.

## 22. Tại sao không dùng một Predicate có state trong parallelStream?

Một mẹo thường được thấy:

~~~java
// Phản mẫu trong pipeline song song:
// Set<String> seen = new HashSet<>();
// versions.parallelStream()
//     .filter(v -> seen.add(v.orderId()))
//     .toList();
~~~

Vấn đề:

1. `HashSet` **không thread-safe** cho ghi đồng thời.
2. Với set thread-safe, **phần tử đại diện nào thắng** vẫn có thể phụ thuộc lịch thực thi, không bảo đảm «bản đầu» theo encounter order.
3. `filter` có side effect làm pipeline khó suy luận và kiểm thử.
4. Những thay đổi như short-circuit/reordering/parallelism có thể thay đổi thứ tự/số lần callback.

**Cách đúng:** nếu cần quy tắc *first by encounter order*, có thể dùng một vòng lặp tuần tự đơn giản hoặc `LinkedHashMap` có merge policy. Nếu cần parallel reduction, thiết kế collector với đặc tính kết hợp đúng và chính sách chọn đại diện không phụ thuộc lịch chạy.

## 23. LinkedHashMap và merge policy giữ đầu tiên

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, OrderVersion> firstById =
    new LinkedHashMap<>();

for (OrderVersion item : versions) {
    firstById.putIfAbsent(item.orderId(), item);
}

List<OrderVersion> unique =
    List.copyOf(firstById.values());
~~~

`LinkedHashMap` có insertion order theo mặc định. `putIfAbsent` giữ value đang có khi key đã xuất hiện (giả định không lưu null value). Do đó `unique` có đại diện đầu tiên và order theo key gặp lần đầu.

**Không cần Stream bằng mọi giá.** Một vòng lặp 5 dòng có thể thể hiện quy tắc dedup và order rõ hơn collector generic sâu.

## 24. Giữ bản mới nhất theo revision

Nếu yêu cầu là **mỗi order giữ snapshot có revision cao nhất**, `putIfAbsent` sai nghiệp vụ. Ta cần một merge rule:

~~~java
static OrderVersion newer(
    OrderVersion a,
    OrderVersion b
) {
    return a.revision() >= b.revision() ? a : b;
}
~~~

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, OrderVersion> latestById =
    new HashMap<>();

for (OrderVersion item : versions) {
    latestById.merge(
        item.orderId(), item, (a, b) -> newer(a, b)
    );
}
~~~

Hàm `newer` là helper ở mục trên và phải nằm cùng lớp hoặc trong phạm vi truy cập. Lambda `(a,b) -> newer(a,b)` có thể được thay bằng method reference `TenLop::newer` khi tổ chức mã thành một utility class thực tế.

**Quy tắc tie cần được chọn:** với cùng `orderId` và cùng `revision` nhưng state khác nhau, ví dụ trên giữ bản đang có. Nếu đây là dữ liệu từ DB hoặc event log, cùng revision khác state có thể báo hiệu **mâu thuẫn dữ liệu** và phải báo lỗi, không được tùy tiện chọn một bản.

## 25. Định nghĩa merge tốt trước khi song song hóa

Một phép merge cho cùng key có thể được gọi theo thứ tự khác nhau khi collector hoạt động song song.

Để kết quả **không phụ thuộc thứ tự gom**, rule nên có các luật phù hợp:

- **Associative:** `merge(merge(a,b),c)` tương đương `merge(a,merge(b,c))`.
- **Commutative** khi thứ tự nguồn không có nghĩa: `merge(a,b)` tương đương `merge(b,a)`.
- **Idempotent** nếu duplicate cùng bản không nên làm thay đổi kết quả: `merge(a,a)=a`.

Chọn **revision lớn nhất** có thể associative và commutative nếu mọi revision gắn đúng một snapshot hoặc tie được giải quyết bằng một **quy tắc tổng xác định** (ví dụ tie-breaker có ý nghĩa miền).

Ngược lại, `(a,b)->a` (giữ first) **không commutative**, nên muốn giữ «first» phải bảo vệ encounter order, không tuyên bố thuật toán chạy song song tùy lịch cũng sẽ cho đại diện đầu tiên.

## 26. Collectors.toMap cần chiến lược duplicate key

~~~java
import java.util.function.Function;
import java.util.stream.Collectors;

Map<String, OrderVersion> map = versions.stream()
    .collect(Collectors.toMap(
        OrderVersion::orderId,
        Function.identity(),
        (existing, incoming) -> newer(existing, incoming)
    ));
~~~

Ba tham số lần lượt là:

1. Hàm lấy **key**.
2. Hàm lấy **value**.
3. **Merge function** khi hai phần tử cùng key.

Nếu bỏ merge function:

~~~java
// Với ORD-7 xuất hiện hai lần sẽ ném IllegalStateException:
// versions.stream().collect(
//     Collectors.toMap(OrderVersion::orderId,
//                      Function.identity())
// );
~~~

**Không mặc định duplicate key là lỗi** hay **không mặc định nó có thể được bỏ qua**: việc chọn overload `toMap` phải xuất phát từ hợp đồng miền.

## 27. toMap không bảo đảm thứ tự nếu không chọn map supplier

~~~java
Map<String, OrderVersion> latestInKeyOrder =
    versions.stream().collect(Collectors.toMap(
        OrderVersion::orderId,
        Function.identity(),
        (existing, incoming) -> newer(existing, incoming),
        LinkedHashMap::new
    ));
~~~

Với ordered sequential stream, `LinkedHashMap` đưa những key đầu tiên vào thứ tự insertion order. Cần phân biệt:

- **Order của key** trong map.
- **Đại diện value** được merge thành phiên bản nào.
- **Order của input** khi phép toán song song/không có encounter order.

`HashMap` không cho phép khẳng định thứ tự output; `LinkedHashMap` có hợp đồng insertion order. Nếu cần **thứ tự sort theo business keys**, thường làm explicit sorting sau khi merge.

## 28. GroupingBy: giữ thông tin trước khi chọn

~~~java
Map<String, List<OrderVersion>> versionsById =
    versions.stream().collect(
        Collectors.groupingBy(OrderVersion::orderId)
    );
~~~

`groupingBy` cho phép giữ **tất cả các bản trong từng nhóm**. Nó phù hợp khi cần:

- Kiểm duplicate có mâu thuẫn không.
- So các phiên bản lịch sử.
- Tính count, sum, min/max, percentile theo nhóm.
- Chọn latest sau khi đã kiểm invariant.

**Khác distinct/toMap:** `groupingBy` không vứt bản ghi ngay ở bước gom; vì thế tránh mất thông tin khi yêu cầu chưa xác định cách xử lý duplicates.

### Đừng nhầm groupingBy và distinct

~~~text
Input: ORD-7 rev1, ORD-8 rev1, ORD-7 rev2

groupingBy(orderId):
 ORD-7 -> [rev1, rev2]
 ORD-8 -> [rev1]

distinctByKeyFirst(orderId):
 [ORD-7 rev1, ORD-8 rev1]

latestById(orderId):
 ORD-7 -> rev2
 ORD-8 -> rev1
~~~

Đây là **ba kết quả nghiệp vụ khác nhau**.

## 29. BigDecimal: bằng số học nhưng không bằng equals

~~~java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.equals(b));        // false
System.out.println(a.compareTo(b) == 0); // true
~~~

`BigDecimal.equals` xét cả **giá trị và scale**; `compareTo` so **giá trị số học**.

Điều này có hệ quả:

~~~java
List<BigDecimal> values = List.of(a, b);

System.out.println(
    values.stream().distinct().count()
); // 2

System.out.println(
    new java.util.HashSet<>(values).size()
); // 2

System.out.println(
    new java.util.TreeSet<>(values).size()
); // 1
~~~

Vì `BigDecimal` natural ordering bằng `compareTo` **không consistent with equals**. Không phải một trong ba API «sai»; chúng đang áp dụng **hai quan hệ tương đương khác nhau**.

## 30. Nên chuẩn hóa BigDecimal theo hợp đồng nào?

Nếu nghiệp vụ xem `1.0` và `1.00` là cùng giá trị tiền tệ, có thể tạo một domain VO áp chính sách canonicalization.

~~~java
record DecimalMeasure(BigDecimal value) {
    DecimalMeasure {
        java.util.Objects.requireNonNull(value, "value");
        value = value.stripTrailingZeros();
    }
}
~~~

~~~java
DecimalMeasure m1 =
    new DecimalMeasure(new BigDecimal("1.0"));
DecimalMeasure m2 =
    new DecimalMeasure(new BigDecimal("1.00"));

System.out.println(m1.equals(m2)); // true
~~~

Tuy nhiên `stripTrailingZeros` có thể thay **scale**, dạng scientific notation khi hiển thị qua `toString`, và representation của số 0. Không áp dụng nó mù quáng cho những dữ liệu mà **số chữ số thập phân có ý nghĩa** (giá niêm yết, độ chính xác phép đo, yêu cầu trình bày).

**Một hệ thống tiền tệ** nên chọn đơn vị nhỏ nhất hoặc một chính sách decimal scale/currency rõ ràng, không sửa equals theo kiểu «dùng compareTo cho mọi Money» mà quên hợp đồng hash.

## 31. Double: NaN, signed zero và không nên dùng epsilon trong equals

~~~java
double x = 0.1 + 0.2;
double y = 0.3;

System.out.println(x == y); // false
~~~

Với NaN:

~~~java
double nan = Double.NaN;
System.out.println(nan == nan); // false
System.out.println(Double.valueOf(nan).equals(nan)); // true
~~~

Và signed zero:

~~~java
System.out.println(0.0 == -0.0); // true
System.out.println(
    Double.valueOf(0.0).equals(Double.valueOf(-0.0))
); // false
~~~

**Sự khác biệt quan trọng:** cách so primitive `==`, wrapper `Double.equals` và natural ordering có thể khác nhau ở các giá trị đặc biệt.

Một cách «fix» tưởng đơn giản:

~~~java
// Phản mẫu cho equals/hashCode:
// boolean equalsApprox(double a, double b) {
//     return Math.abs(a - b) < 0.1;
// }
~~~

Quan hệ «gần bằng» theo epsilon **thường không bắc cầu**. Chẳng hạn:

~~~text
a = 0.00
b = 0.06
c = 0.12

|a-b| < 0.1 : true
|b-c| < 0.1 : true
|a-c| < 0.1 : false
~~~

Nó không phù hợp làm `equals` trên hash keys hoặc equivalence cho `distinct`.

**Đúng hơn:** để `equals` có định nghĩa ổn định và dùng method khác như `approximatelyEqual(a,b,tolerance)` trong ngữ cảnh tính toán số học.

## 32. Chuỗi Unicode: nhìn giống nhau chưa chắc equals

Ví dụ ký tự có dấu có thể được biểu diễn bằng:

~~~java
String composed = "\u00E9";  // é - một code point.
String decomposed = "e\u0301"; // e + combining acute.

System.out.println(composed.equals(decomposed)); // false
~~~

Đối với mắt người, hai chuỗi đều có thể hiển thị như chữ «é», nhưng **dãy code unit khác nhau**.

~~~java
import java.text.Normalizer;

String a = Normalizer.normalize(
    composed, Normalizer.Form.NFC
);
String b = Normalizer.normalize(
    decomposed, Normalizer.Form.NFC
);

System.out.println(a.equals(b)); // true
~~~

**NFC** là một chính sách Unicode normalization phổ biến, nhưng cần chọn **đúng ranh giới**:

- Với tên người, việc gộp các biểu diễn canonical tương đương có thể hữu ích.
- Với identifier kỹ thuật, mật khẩu, chữ ký số, URL hoặc dữ liệu có yêu cầu byte-exact, normalize không có chỉ định có thể làm thay đổi ý nghĩa hoặc hỏng xác thực.
- Không nhầm NFC với loại dấu, bỏ khoảng trắng hay lower-case; đó là những **quy tắc khác**, không tự phát sinh từ NFC.

## 33. Case-insensitive equality không chỉ là toLowerCase

~~~java
String a = "SKU-A";
String b = "sku-a";
System.out.println(a.equals(b)); // false
~~~

Nếu SKU được định nghĩa **không phân biệt hoa/thường** trên tập chữ ASCII:

~~~java
static String canonicalSku(String raw) {
    String canonical = java.util.Objects.requireNonNull(raw)
        .strip()
        .toUpperCase(java.util.Locale.ROOT);

    if (!canonical.matches("SKU-[A-Z0-9]+")) {
        throw new IllegalArgumentException("invalid SKU");
    }
    return canonical;
}
~~~

`Locale.ROOT` tránh việc xử lý chữ hoa/thường phụ thuộc default locale của máy. Nhưng uppercase/case folding cho Unicode nói chung có nhiều trường hợp đặc biệt, có thể thay độ dài chuỗi hoặc không phù hợp luật định danh.

**Quy tắc đúng:** định nghĩa *tập ký tự hợp lệ, chuẩn hóa và uniqueness scope* của chính **miền SKU**, thay vì gọi `toLowerCase()` theo default locale ở vài nơi rồi kỳ vọng equality nhất quán.

## 34. Collator: sắp theo ngôn ngữ, không đồng nghĩa trùng bản ghi

~~~java
import java.text.Collator;
import java.util.Locale;

Collator collator = Collator.getInstance(
    Locale.forLanguageTag("vi-VN")
);

List<String> names = List.of("An", "Ánh", "Ân", "Bình");
List<String> sortedNames = names.stream()
    .sorted(collator::compare)
    .toList();
~~~

`Collator` cho phép sắp xếp theo **collation rules** của locale và cấu hình strength/decomposition. Tuy nhiên:

- Kết quả phụ thuộc locale, configuration và quy tắc collation của runtime.
- Với một strength bỏ qua một số khác biệt, comparator có thể trả **0 cho hai chuỗi khác `String.equals`**.
- `TreeSet<>(collator)` có thể loại một số tên khác nhau vì compare=0, dù người dùng chỉ muốn **sắp theo tiếng Việt**.

**Cách phân tầng hợp lý:** dùng **ID/canonical key** để xác định duplicate; dùng **collator** để quyết định thứ tự hiển thị. Tách hai chính sách này trừ khi yêu cầu nghiệp vụ thật sự nói hai chuỗi collation-equivalent là cùng thực thể.

## 35. Normalize trước hay sau dedup/sort?

Cho:

~~~text
  sku-a
SKU-A
sku-b
~~~

Nếu quy tắc miền là trim + uppercase rồi so SKU, pipeline mong muốn:

~~~text
raw input
   |
   v
validate + canonicalize
   |
   v
deduplicate by canonical key
   |
   v
sort by business display order
~~~

Nếu dedup **trước** normalize, `" sku-a "` và `"SKU-A"` khác nhau theo `String.equals`, dẫn tới duplicate không bị gộp. Nếu normalize **sau** rồi đưa vào map có key khác nhau, phải khử trùng lại.

### Nhưng normalize không phải lúc nào cũng an toàn

Với case-sensitive ID do hệ thống ngoài cấp:

~~~text
abc-1
ABC-1
~~~

có thể là **hai ID khác nhau**. Uppercase chúng rồi gộp là lỗi nghiệp vụ nghiêm trọng.

**Hãy đặt tên quy tắc canonicalization theo miền**, chẳng hạn `canonicalSku`, thay vì tạo helper `normalizeAllStrings` dùng toàn hệ thống.

## 36. Đừng normalize làm mất thông tin kiểm toán

Một record nhập:

~~~text
rawSku = " sku-a "
canonicalSku = "SKU-A"
~~~

Tùy sản phẩm, nên giữ:

~~~java
record ImportedSku(
    String originalText,
    String canonicalSku
) {}
~~~

Hai vai trò khác nhau:

- `originalText` phục vụ giải thích input, audit, điều tra lỗi parser.
- `canonicalSku` phục vụ membership/dedup theo hợp đồng miền.

Đối với xử lý dữ liệu nhạy cảm, việc giữ raw input cũng phải theo **chính sách lưu trữ và bảo mật phù hợp**. Không nên lưu nguyên văn mọi dữ liệu nhập chỉ vì dễ debug.

## 37. Mutable key làm HashSet, TreeSet và Map trở nên nguy hiểm

~~~java
import java.util.HashSet;
import java.util.Set;

final class MutableCode {
    String code;

    MutableCode(String code) {
        this.code = code;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableCode that
            && java.util.Objects.equals(code, that.code);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hashCode(code);
    }
}

MutableCode key = new MutableCode("A");
Set<MutableCode> set = new HashSet<>();
set.add(key);
key.code = "B";
~~~

Sau khi sửa field dùng cho hash/equality, `set.contains(key)` **có thể trả false** dù object reference vẫn ở trong cấu trúc: nó được lưu theo hash cũ và tra bằng hash mới.

Với `TreeSet`, thay giá trị dùng cho comparator sau khi insert cũng có thể khiến thứ tự nội bộ sai, lookup/remove cho kết quả khó dự đoán.

**Phòng tránh:** dùng immutable value objects/record với các component ổn định. `record` chỉ bất biến **nông**, nên component như `List` mutable vẫn làm equality/hash thay đổi nếu không copy phòng vệ.

## 38. Record chứa List mutable cũng có thể là khóa không ổn định

~~~java
record GroupKey(List<String> labels) {}

List<String> source = new java.util.ArrayList<>(
    List.of("A")
);

GroupKey bad = new GroupKey(source);
source.add("B");
~~~

`GroupKey.hashCode` phụ thuộc danh sách và có thể đổi sau mutation.

~~~java
record SafeGroupKey(List<String> labels) {
    SafeGroupKey {
        labels = List.copyOf(labels);
    }
}
~~~

Với phần tử `String` bất biến, `SafeGroupKey` có hash/equality ổn định theo danh sách đã snapshot. Nếu phần tử mutable (ví dụ DTO chứa mảng), cần **defensive copy sâu hơn**.

**Luật thực hành:** không dùng object có trường tham gia `equals`/`hashCode` hoặc `Comparator` mà có thể đổi trong khi nó nằm trong set/map.

## 39. Mutable state trong comparator: thứ tự có thể không còn là thứ tự

Phản mẫu:

~~~java
java.util.concurrent.atomic.AtomicInteger calls =
    new java.util.concurrent.atomic.AtomicInteger();

Comparator<String> unstable =
    (a, b) -> {
        int n = calls.incrementAndGet();
        return n % 2 == 0
            ? a.compareTo(b)
            : b.compareTo(a);
    };
~~~

Kết quả so sánh của cùng hai giá trị có thể đổi theo **số lần comparator được gọi**. Điều này phá hợp đồng nhất quán và có thể khiến sort trả thứ tự sai hoặc ném lỗi về comparator contract.

Một comparator nên là **hàm xác định** đối với trạng thái dữ liệu ổn định mà nó được dùng để so. Đừng đọc đồng hồ, random, thay đổi database hoặc mutate phần tử trong comparator.

## 40. Tính ổn định của thứ tự và tính bất biến của đầu ra

~~~java
List<String> mutable = new java.util.ArrayList<>(
    List.of("C", "A", "B")
);

mutable.sort(Comparator.naturalOrder());
System.out.println(mutable); // [A, B, C]
~~~

`List.sort` **sửa danh sách receiver**. Nó là một thao tác có side effect trên collection đó, dù comparator thuần.

~~~java
List<String> original = List.of("C", "A", "B");
List<String> sortedCopy = original.stream()
    .sorted()
    .toList();

System.out.println(original);   // [C, A, B]
System.out.println(sortedCopy); // [A, B, C]
~~~

`Stream.toList()` (Java 16+) trả danh sách **unmodifiable**. Nhưng «unmodifiable list» không đồng nghĩa **bất biến sâu** nếu phần tử bên trong là object mutable.

### Collectors.toList thì sao?

`Collectors.toList()` **không hứa** một kiểu collection cụ thể hoặc mutability cố định trong hợp đồng. Nếu cần kết quả bất biến ở ranh giới, dùng `Stream.toList()` hoặc `Collectors.toUnmodifiableList()` phù hợp, đồng thời kiểm chính sách null và component mutability.

## 41. Null làm thay đổi chính sách collection

Các API không xử lý null giống nhau:

~~~java
List<String> mixed =
    new java.util.ArrayList<>();
mixed.add("A");
mixed.add(null);
~~~

Một số điểm:

- `HashSet` và `LinkedHashSet` có thể chứa **một null**.
- `TreeSet` với natural ordering thường không chấp nhận null, vì không có so sánh tự nhiên cho null.
- `Stream.toList()` có thể chứa null trong kết quả; `List.copyOf` và `Collectors.toUnmodifiableList` từ chối null.
- `Collectors.toMap` cần kiểm null keys/values theo collector và map supplier; không dựa vào hành vi ngầm nếu dữ liệu ngoài có null.

Khi cần sort với null:

~~~java
Comparator<String> nullFirst =
    Comparator.nullsFirst(Comparator.naturalOrder());

List<String> sorted = mixed.stream()
    .sorted(nullFirst)
    .toList();
~~~

**Không nên coi null là một SKU/ID hợp lệ chỉ để collection không ném lỗi.** Việc thiếu hoặc invalid ID cần được xử lý ở bước parse/validation đúng nghĩa.

## 42. Sort theo String và sort theo số có thể khác

~~~java
List<String> rawIds =
    List.of("2", "10", "1");

System.out.println(
    rawIds.stream().sorted().toList()
); // [1, 10, 2] (lexicographic)
~~~

Nếu các chuỗi thực sự đại diện số nguyên:

~~~java
List<String> numericOrder = rawIds.stream()
    .sorted(Comparator.comparingInt(
        (String raw) -> Integer.parseInt(raw)
    ))
    .toList();

System.out.println(numericOrder); // [1, 2, 10]
~~~

**Lưu ý:** comparator trên gọi `Integer.parseInt` nhiều lần theo số lượt so sánh, có thể ném `NumberFormatException` giữa sort. Với input lớn hoặc có dữ liệu xấu, **parse/validate một lần thành typed value** rồi sort bằng field số, thay vì parse lặp lại trong comparator.

## 43. Comparator từ phép tính tốn kém nên dùng decorated values

Giả sử lấy khóa sort phải phân tích một chuỗi hoặc tính một phép toán đắt:

~~~java
record Decorated<T, K>(T original, K sortKey) {}
~~~

Một cách:

~~~java
List<Decorated<String, Integer>> decorated =
    rawIds.stream()
        .map(id -> new Decorated<>(
            id, Integer.parseInt(id)
        ))
        .toList();

List<String> result = decorated.stream()
    .sorted(Comparator.comparingInt(
        (Decorated<String, Integer> entry) -> entry.sortKey()
    ))
    .map(Decorated::original)
    .toList();
~~~

Đây là mô hình **decorate → sort → undecorate**. Nó:

- Tính mỗi sort key **một lần**.
- Giữ nguyên giá trị gốc khi cần hiển thị.
- Cho phép validate và báo lỗi trước sort.

**Đánh đổi:** cấp phát object trung gian. Với workload lớn, benchmark xem việc giảm chi phí key extraction có vượt chi phí allocation không.

## 44. Khử trùng và sắp xếp không giao hoán trong mọi tình huống

Cho:

~~~text
A: id=X, score=20
B: id=Y, score=30
C: id=X, score=50
~~~

Nếu `distinctByKeyFirst(id)` trước `sorted(score descending)`:

~~~text
Dedup first: [A(X,20), B(Y,30)]
Sort desc:   [B(Y,30), A(X,20)]
~~~

Nếu sort descending **trước**, rồi dedup-first:

~~~text
Sort desc:   [C(X,50), B(Y,30), A(X,20)]
Dedup first: [C(X,50), B(Y,30)]
~~~

Kết quả khác nhau vì **đại diện được chọn của ID X thay đổi**. Các phép biến đổi collection không thể tùy tiện hoán đổi nếu kết quả của chúng phụ thuộc thứ tự/selection rule.

### Khi nào có thể đổi thứ tự?

Nếu có một merge function chọn **revision lớn nhất** theo luật độc lập encounter order, sau đó sort theo tên, việc dedup và sort có thể sắp đặt lại phù hợp trong một số trường hợp. Nhưng vẫn phải kiểm:

- Quy tắc tie.
- Comparator có ảnh hưởng tới đại diện được chọn không.
- Có side effect/null/exception không.
- Yêu cầu encounter order của output là gì.

**Không suy từ việc đều là HOF rằng các phép biến đổi tự động giao hoán.**

## 45. Case study: chuẩn hóa catalog và chọn snapshot sản phẩm mới nhất

Một nguồn import gửi các snapshot sản phẩm:

~~~text
SKU-A  revision=1   name="Búa"      price=1200 priority=2
sku-b  revision=2   name="Kìm"      price= 900 priority=1
sku-a  revision=3   name="Búa mới"  price=1500 priority=2
SKU-C  revision=1   name="Cưa"      price=2000 priority=1
SKU-B  revision=1   name="Kìm cũ"   price= 850 priority=1
sku-c  revision=1   name="Cưa"      price=2000 priority=1
~~~

Ta cần tạo **catalog hiện hành**:

1. **Chuẩn hóa `ProductId`**: trim và uppercase theo luật SKU minh họa.
2. **Không coi bản có cùng ID khác revision là trùng snapshot**, nhưng chọn một **bản hiện hành** theo revision lớn nhất.
3. Nếu **cùng ID + cùng revision + khác nội dung**, **báo conflict**; không tự bỏ một bản bất kỳ.
4. Nếu **cùng ID + cùng revision + cùng nội dung**, coi là retransmission hợp lệ và giữ một.
5. Sắp theo **priority tăng dần**, rồi theo `ProductId` để đầu ra có thứ tự xác định.
6. Không mutate nguồn; trả một danh sách **unmodifiable** của immutable snapshots.

Output mong đợi:

~~~text
SKU-B revision=2 priority=1
SKU-C revision=1 priority=1
SKU-A revision=3 priority=2
~~~

Đây là **khử trùng theo identity `ProductId`**, không phải theo giá, tên hay priority. Hai sản phẩm cùng priority vẫn phải được giữ.

## 46. Thiết kế value object trước khi xử lý collection

~~~java
import java.util.Locale;
import java.util.Objects;

record ProductId(String value) {
    ProductId {
        Objects.requireNonNull(value, "value");
        value = value.strip().toUpperCase(Locale.ROOT);
        if (!value.matches("SKU-[A-Z0-9]{1,8}")) {
            throw new IllegalArgumentException(
                "Invalid ProductId: " + value
            );
        }
    }
}
~~~

Với cấu trúc này:

~~~java
new ProductId(" sku-a ")
    .equals(new ProductId("SKU-A")); // true
~~~

`ProductId` là value object biểu diễn khóa nghiệp vụ đã canonicalize. Mỗi snapshot có một ID và một revision:

~~~java
record ProductSnapshot(
    ProductId id,
    long revision,
    String displayName,
    long priceCents,
    int priority
) {}
~~~

**Lưu ý:** code trên mới giới thiệu shape. Chương trình hoàn chỉnh thêm constructor kiểm null, revision, giá và priority. `ProductId` là khóa nhận diện sản phẩm; `revision` là thuộc tính **phiên bản của snapshot**, không phải identity mới.

## 47. Quy tắc merge không thể thiếu tiền điều kiện

~~~java
static ProductSnapshot selectLatest(
    ProductSnapshot left,
    ProductSnapshot right
) {
    if (!left.id().equals(right.id())) {
        throw new IllegalArgumentException("Different IDs");
    }
    if (left.revision() > right.revision()) {
        return left;
    }
    if (left.revision() < right.revision()) {
        return right;
    }
    if (left.equals(right)) {
        return left;
    }
    throw new IllegalStateException(
        "Conflicting snapshots at same revision"
    );
}
~~~

Hợp đồng:

- Hai inputs phải có **cùng ProductId**.
- Revision lớn hơn thắng.
- Revision bằng và content bằng: giữ một đại diện.
- Revision bằng nhưng content khác: **conflict**.

Với **tập dữ liệu nhất quán** (mỗi ID/revision có một state duy nhất), phép chọn latest có semantics xác định, không phụ thuộc input order. Với dữ liệu mâu thuẫn, nó ném lỗi để người vận hành/quy trình ingest xử lý.

### Tại sao không tự chọn bản sau khi conflict?

Nếu revision được dùng cho optimistic locking hoặc versioned events, hai trạng thái khác nhau cùng revision có thể là **sai lệch dữ liệu upstream**. Chọn bừa «bản cuối» làm che mất lỗi. Nếu nghiệp vụ có nguồn ưu tiên/timestamp đáng tin để giải quyết conflict, hãy đưa policy đó thành **quy tắc có tên và có test**.

## 48. Mã Java 17 hoàn chỉnh: CollectionEqualityLab

Có thể đặt vào file `CollectionEqualityLab.java` khi thực hành. Đây là chương trình Java 17 độc lập mô tả một pipeline **không sửa input**, có validation và các phép kiểm kết quả.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class CollectionEqualityLab {
    private CollectionEqualityLab() {}

    record ProductId(String value) {
        ProductId {
            Objects.requireNonNull(value, "value");
            value = value.strip().toUpperCase(Locale.ROOT);
            if (!value.matches("SKU-[A-Z0-9]{1,8}")) {
                throw new IllegalArgumentException(
                    "Invalid ProductId: " + value
                );
            }
        }
    }

    record ProductSnapshot(
        ProductId id,
        long revision,
        String displayName,
        long priceCents,
        int priority
    ) {
        ProductSnapshot {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(displayName, "displayName");
            if (displayName.isBlank()
                    || revision < 0
                    || priceCents < 0
                    || priority < 0) {
                throw new IllegalArgumentException(
                    "Invalid ProductSnapshot"
                );
            }
        }
    }

    // Comparator này phục vụ SORT danh sách, không định nghĩa
    // equality của toàn bộ snapshot hay khóa unique cho TreeSet.
    static final Comparator<ProductSnapshot> DISPLAY_ORDER =
        Comparator.comparingInt(ProductSnapshot::priority)
            .thenComparing(p -> p.id().value());

    static ProductSnapshot selectLatest(
        ProductSnapshot a,
        ProductSnapshot b
    ) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        if (!a.id().equals(b.id())) {
            throw new IllegalArgumentException(
                "Cannot merge different ProductIds"
            );
        }
        if (a.revision() > b.revision()) {
            return a;
        }
        if (a.revision() < b.revision()) {
            return b;
        }
        if (a.equals(b)) {
            return a;
        }
        throw new IllegalStateException(
            "Conflicting snapshots for "
                + a.id() + " revision " + a.revision()
        );
    }

    static List<ProductSnapshot> catalog(
        List<ProductSnapshot> source
    ) {
        Objects.requireNonNull(source, "source");

        Map<ProductId, ProductSnapshot> byId =
            new LinkedHashMap<>();

        for (ProductSnapshot snapshot : source) {
            Objects.requireNonNull(snapshot, "snapshot");
            byId.merge(
                snapshot.id(),
                snapshot,
                CollectionEqualityLab::selectLatest
            );
        }

        // Lấy snapshot trên danh sách mới, không mutate source.
        List<ProductSnapshot> sorted =
            new ArrayList<>(byId.values());
        sorted.sort(DISPLAY_ORDER);
        return List.copyOf(sorted);
    }

    static void check(
        String context,
        Object expected,
        Object actual
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                context + ": expected=" + expected
                    + "; actual=" + actual
            );
        }
    }

    static List<ProductSnapshot> sample() {
        return List.of(
            new ProductSnapshot(
                new ProductId("SKU-A"), 1,
                "Búa", 1200, 2
            ),
            new ProductSnapshot(
                new ProductId("sku-b"), 2,
                "Kìm", 900, 1
            ),
            new ProductSnapshot(
                new ProductId("sku-a"), 3,
                "Búa mới", 1500, 2
            ),
            new ProductSnapshot(
                new ProductId("SKU-C"), 1,
                "Cưa", 2000, 1
            ),
            new ProductSnapshot(
                new ProductId("SKU-B"), 1,
                "Kìm cũ", 850, 1
            ),
            new ProductSnapshot(
                new ProductId("sku-c"), 1,
                "Cưa", 2000, 1
            )
        );
    }

    static void testCorePipeline() {
        List<ProductSnapshot> input = sample();
        List<ProductSnapshot> result = catalog(input);

        check("output count", 3, result.size());
        check("first ID", new ProductId("SKU-B"),
            result.get(0).id());
        check("first revision", 2L,
            result.get(0).revision());
        check("second ID", new ProductId("SKU-C"),
            result.get(1).id());
        check("third ID", new ProductId("SKU-A"),
            result.get(2).id());
        check("third revision", 3L,
            result.get(2).revision());

        check("source remains unchanged", 6, input.size());
        check("determinism", result, catalog(input));

        try {
            result.add(input.get(0));
            throw new AssertionError(
                "Output must be unmodifiable"
            );
        } catch (UnsupportedOperationException expected) {
            // Expected: List.copyOf produces an unmodifiable list.
        }
    }

    static void testConflictDetection() {
        ProductSnapshot a = new ProductSnapshot(
            new ProductId("SKU-A"), 4, "Name A", 100, 1
        );
        ProductSnapshot b = new ProductSnapshot(
            new ProductId("sku-a"), 4, "Name B", 100, 1
        );

        try {
            catalog(List.of(a, b));
            throw new AssertionError("Conflict was ignored");
        } catch (IllegalStateException expected) {
            // Same ID + same revision + different state is invalid.
        }
    }

    static void testEqualityVsComparator() {
        record Ticket(String id, int priority) {}

        Ticket a = new Ticket("T-1", 5);
        Ticket b = new Ticket("T-2", 5);

        Set<Ticket> hash = new HashSet<>();
        hash.add(a);
        hash.add(b);

        Set<Ticket> tree = new TreeSet<>(
            Comparator.comparingInt(Ticket::priority)
        );
        tree.add(a);
        tree.add(b);

        check("HashSet uses equals", 2, hash.size());
        check("TreeSet uses compare=0", 1, tree.size());
        check("sorted List keeps both", 2,
            List.of(a, b).stream()
                .sorted(Comparator.comparingInt(
                    Ticket::priority
                ))
                .toList().size());
    }

    static void testBigDecimal() {
        BigDecimal a = new BigDecimal("1.0");
        BigDecimal b = new BigDecimal("1.00");

        check("BigDecimal equals", false, a.equals(b));
        check("BigDecimal comparison", 0, a.compareTo(b));
        check("distinct by equals", 2,
            List.of(a, b).stream().distinct().toList().size());
        check("TreeSet by compareTo", 1,
            new TreeSet<>(List.of(a, b)).size());
    }

    public static void main(String[] args) {
        testCorePipeline();
        testConflictDetection();
        testEqualityVsComparator();
        testBigDecimal();

        for (ProductSnapshot product : catalog(sample())) {
            System.out.println(
                product.id().value()
                    + " rev=" + product.revision()
                    + " priority=" + product.priority()
            );
        }
        System.out.println("All collection checks passed");
    }
}
~~~

### Dự kiến đầu ra chính

~~~text
SKU-B rev=2 priority=1
SKU-C rev=1 priority=1
SKU-A rev=3 priority=2
All collection checks passed
~~~

**Đặc tính thiết kế:**

- `ProductId` chuẩn hóa giá trị đầu vào, nên `"sku-a"` và `"SKU-A"` có cùng domain identity.
- `ProductSnapshot` là immutable record; equality của toàn snapshot xét **mọi component**.
- `LinkedHashMap` gom theo `ProductId`, không dựa trên giá, tên hoặc priority.
- `selectLatest` bảo toàn revision mới nhất, **không nuốt conflict**.
- `DISPLAY_ORDER` dùng cho **List.sort**, không dùng làm tiêu chí duy nhất trong `TreeSet`.
- `catalog` trả list không thể sửa cấu trúc; nguồn ban đầu không bị mutate.

**Giới hạn:** nguồn ở đây được giả định đã parse thành các record hợp lệ. Một hệ thống ingest thật phải xử lý các dòng lỗi định dạng, currency, transaction, authorization, duplicate ID cross-tenant và dữ liệu ngoài trước khi gọi functional core.

## 49. Vì sao sorted snapshots vẫn giữ thông tin identity?

Trong `CollectionEqualityLab`:

~~~java
static final Comparator<ProductSnapshot> DISPLAY_ORDER =
    Comparator.comparingInt(ProductSnapshot::priority)
        .thenComparing(p -> p.id().value());
~~~

Comparator này tạo **thứ tự hiển thị quyết định** cho catalog đã khử trùng theo ID. Có hai điểm:

1. Sau merge, **chỉ có một snapshot trên mỗi ProductId**, nên `priority + ProductId` là đủ sắp xếp đầu ra quyết định.
2. Nếu áp comparator trên một **danh sách còn nhiều revision cùng ID**, hai snapshot cùng priority và ID có thể compare=0 trong khi `record.equals` khác nhau. `List.sort` vẫn giữ cả hai; `TreeSet` sẽ loại một, gây mất lịch sử.

**Quy tắc tốt:** xác định **đơn vị kết quả** trước. Nếu cần «mỗi sản phẩm một hàng», merge theo ID trước rồi sort. Nếu cần «mọi revision», đừng merge; dùng comparator có `revision` để diễn đạt thứ tự version.

## 50. Chứng minh đúng của selectLatest theo group

Với một `ProductId` có các snapshot hợp lệ và không xung đột cùng revision, đặt:

\[
r^\*=\max(r_1,r_2,\ldots,r_n).
\]

`selectLatest` giữ snapshot có revision lớn hơn khi so từng cặp. Bằng quy nạp:

- Với một snapshot, nó chính là max của một phần tử.
- Giả sử sau \(k\) snapshot, accumulator có revision lớn nhất của nhóm đầu.
- Khi gặp snapshot thứ \(k+1\), hàm chọn revision lớn hơn, nên accumulator mới giữ max của \(k+1\) phần tử.

Vì vậy, sau khi duyệt hết nhóm, output có revision \(r^\*\).

**Điều kiện:** nếu hai snapshot có cùng ID + revision nhưng khác payload, định nghĩa cho rằng dữ liệu invalid, nên **ném conflict** thay vì chọn đại diện. Nếu downstream muốn **giữ cả hai để điều tra**, phải chọn `groupingBy`/quarantine, không ép `selectLatest` tạo một kết quả duy nhất.

## 51. Tính ổn định không đồng nghĩa bất biến đối tượng

Ví dụ:

~~~java
record RequestRecord(
    String id,
    List<String> tags
) {}
~~~

`record` giữ reference cuối cùng tới `tags`, nhưng caller có thể mutate list bên ngoài, làm `equals`/`hashCode` đổi và khiến `distinct` nhận diện khác nhau giữa hai lần chạy.

~~~java
record StableRequest(
    String id,
    List<String> tags
) {
    StableRequest {
        java.util.Objects.requireNonNull(id, "id");
        tags = List.copyOf(tags);
    }
}
~~~

Khi phần tử tag là `String` bất biến, snapshot này có equality ổn định theo cả `id` và `tags`. **Chỉ định nghĩa immutable key** không đủ nếu phần tử của key còn là một object mutable.

## 52. Kiểm thử pipeline theo hai kiểu oracle

Các bài test khác nhau trả lời những câu hỏi khác:

**Oracle theo tập ID:**

~~~text
Input IDs: A, B, A, C, B
Unique IDs expected: {A, B, C}
~~~

**Oracle theo bản đại diện:**

~~~text
A rev1, A rev3, B rev2, B rev1
Expected snapshots: A rev3, B rev2
~~~

Nếu chỉ kiểm số lượng kết quả là 2, một thuật toán chọn A rev1 thay vì A rev3 vẫn qua test. Cần kiểm **đúng bản đại diện**, revision, tie policy và thứ tự hiển thị.

**Đối chiếu thuật toán:** một reference theo nhóm và một implementation theo merge có thể được so trên input nhỏ có kiểm soát, nhưng nếu cả hai dùng chung merge policy sai, vẫn cần ví dụ tính tay độc lập.

## 53. Kiểm thử luật equals và hashCode

Với một value object như `ProductId`, có thể kiểm:

~~~java
static void verifyProductIdLaws() {
    ProductId a = new ProductId("sku-a");
    ProductId b = new ProductId("SKU-A");
    ProductId c = new ProductId(" sku-a ");
    ProductId d = new ProductId("SKU-B");

    if (!a.equals(a)) {
        throw new AssertionError("reflexivity");
    }
    if (!a.equals(b) || !b.equals(a)) {
        throw new AssertionError("symmetry");
    }
    if (!(a.equals(b) && b.equals(c) && a.equals(c))) {
        throw new AssertionError("transitivity");
    }
    if (a.hashCode() != b.hashCode()) {
        throw new AssertionError("hash consistency");
    }
    if (a.equals(d) || a.equals(null)) {
        throw new AssertionError("wrong identity equality");
    }
}
~~~

Đoạn này được viết để đặt **trong `CollectionEqualityLab`**, nơi `ProductId` là nested record. Nó không khẳng định test vài giá trị **chứng minh** hợp đồng mọi input; property-based testing với nhiều giá trị hợp lệ/không hợp lệ sẽ tăng độ tin cậy.

### Không kiểm luật sai

Đừng bắt:

~~~java
// SAI: Không có luật hai object khác nhau phải có hash khác.
// assert !a.equals(b) => a.hashCode() != b.hashCode();
~~~

Hash collision hợp lệ. Chỉ hướng **equals ⇒ cùng hash** là bắt buộc.

## 54. Kiểm thử comparator trên nhiều bộ ba

Với comparator `c`, test tối thiểu:

~~~java
static <T> void verifyComparator(
    Comparator<? super T> comparator,
    List<T> values
) {
    for (T a : values) {
        for (T b : values) {
            int ab = Integer.signum(comparator.compare(a, b));
            int ba = Integer.signum(comparator.compare(b, a));
            if (ab != -ba) {
                throw new AssertionError("sign symmetry");
            }

            for (T c : values) {
                int bc = comparator.compare(b, c);
                int ac = comparator.compare(a, c);
                if (ab > 0 && bc > 0 && ac <= 0) {
                    throw new AssertionError("transitivity");
                }
                if (ab == 0) {
                    int s1 = Integer.signum(ac);
                    int s2 = Integer.signum(
                        comparator.compare(b, c)
                    );
                    if (s1 != s2) {
                        throw new AssertionError(
                            "zero-equivalence consistency"
                        );
                    }
                }
            }
        }
    }
}
~~~

Test này có chi phí \(O(n^3)\), phù hợp cho **một tập dữ liệu test nhỏ**. Với comparator gọi I/O hoặc thay state, test cũng có thể phát hiện sự thiếu ổn định qua các lời gọi, nhưng không thể bảo đảm bắt mọi lỗi trạng thái.

### Dấu so sánh chứ không phải -1/0/1

Một comparator có thể trả `-200`, `0`, `100` mà vẫn hợp đồng dấu đúng. Khi kiểm, dùng `Integer.signum`, không bắt kết quả chính xác là `-1` hoặc `1`.

## 55. Property-based testing cho phép khử trùng

Với `distinctByKeyFirst` trên một danh sách có ordered encounter order, những tính chất quan trọng:

1. **Không còn hai phần tử cùng key** trong output.
2. **Mọi key đầu vào** đều có mặt ở output.
3. **Đại diện** của mỗi key là phần tử đầu tiên theo input.
4. **Thứ tự các key** trong output là thứ tự xuất hiện đầu tiên.
5. **Không sửa input** và không giữ một `seen` static dùng chung.
6. **Idempotence** với cùng key extractor ổn định: áp dụng lại dedup không đổi kết quả.

Ký hiệu:

\[
D_k(D_k(xs))=D_k(xs)
\]

trong đó \(D_k\) là phép khử trùng theo khóa \(k\) với chính sách giữ bản đầu tiên.

### Ví dụ test

~~~java
record Row(String id, int score) {}

List<Row> input = List.of(
    new Row("X", 2),
    new Row("Y", 3),
    new Row("X", 9)
);

List<Row> once = distinctByKeyFirst(input, Row::id);
List<Row> twice = distinctByKeyFirst(once, Row::id);

System.out.println(once.equals(twice)); // true
System.out.println(once);
// [Row[id=X, score=2], Row[id=Y, score=3]]
~~~

Điều kiện là khóa **ổn định** trong khoảng xử lý. Nếu key extractor đọc thời gian hoặc đọc dữ liệu mutable, luật idempotence có thể không còn đúng.

## 56. Kiểm thử sort ổn định và phần tử bằng comparator

~~~java
record WorkItem(String id, int priority) {}

List<WorkItem> input = List.of(
    new WorkItem("A", 2),
    new WorkItem("B", 1),
    new WorkItem("C", 2),
    new WorkItem("D", 1)
);

List<WorkItem> output = input.stream()
    .sorted(Comparator.comparingInt(WorkItem::priority))
    .toList();
~~~

Kết quả:

~~~text
B(priority=1), D(priority=1),
A(priority=2), C(priority=2)
~~~

Vì input là `List` có encounter order, sort ổn định bảo toàn **B trước D** và **A trước C**.

Một test khác cần dùng `TreeSet` với comparator chỉ theo `priority` và xác nhận rằng nó chỉ giữ **một đại diện mỗi priority**. Đây không phải để khuyên dùng `TreeSet` theo priority, mà để chứng minh **sorted set không giống stable sort của list**.

## 57. Kiểm thử hoán vị nguồn với merge xác định

Với `selectLatest` trên dữ liệu **nhất quán**, catalog đầu ra sau bước sort nên không thay đổi nếu input bị hoán vị:

~~~text
Input A:
  SKU-A rev1, SKU-B rev2, SKU-A rev3

Input B:
  SKU-A rev3, SKU-A rev1, SKU-B rev2

Expected catalog:
  SKU-B rev2, SKU-A rev3
  (theo display priority/id của dữ liệu thử)
~~~

Khi chọn revision lớn nhất và sau đó sort theo một comparator có tie-breaker xác định, **thứ tự input không còn quyết định đại diện**.

### Hạn chế quan trọng

Nếu có **hai snapshot cùng revision nhưng khác nội dung**, `catalog` phải báo conflict ở mọi hoán vị nơi cả hai xuất hiện, không nên đưa ra một catalog tùy «bản đến trước».

Nếu merge rule giữ **first**, tính bất biến theo hoán vị **không đúng**; đó là lựa chọn semantics khác. Không viết property test vượt quá hợp đồng.

## 58. Kiểm thử dữ liệu trùng theo nhiều mức

Nên phân biệt ít nhất năm tình huống:

| Tình huống | Kết quả phù hợp với case study |
|---|---|
| ID khác, giá và priority giống | Giữ **hai sản phẩm** |
| ID giống, revision khác | Giữ **revision lớn nhất** |
| ID giống, revision giống, state giống | Gộp retransmission hợp lệ |
| ID giống, revision giống, state khác | Báo **conflict** |
| ID khác chữ hoa/thường nhưng chuẩn hóa thành cùng SKU | Cùng `ProductId` |

Thêm:

- Input list rỗng → kết quả rỗng.
- Singleton → giữ chính bản ấy.
- ID sai regex → constructor từ chối.
- Giá âm hoặc revision âm → constructor từ chối.
- Input chứa null → chính sách validation rõ.
- ProductId theo tenant khác nếu cần → **không** gộp cross-tenant.

**Nhiệm vụ của test là phân biệt rõ «trùng bản ghi» với «trùng identity»**, không chỉ kiểm số phần tử sau lọc.

## 59. Sắp xếp và khử trùng trên dữ liệu lớn

Với \(n\) phần tử, những chi phí thường gặp:

| Phép biến đổi | Thời gian kỳ vọng/thường gặp | Bộ nhớ bổ sung |
|---|---|---|
| `HashSet` membership/dedup | Khoảng \(O(n)\) trung bình với hash tốt | \(O(u)\) với \(u\) khóa duy nhất |
| `LinkedHashMap` chọn bản đại diện | Khoảng \(O(n)\) trung bình | \(O(u)\) |
| `TreeSet` từng lần insert | Khoảng \(O(n\log u)\) | \(O(u)\) |
| `List.sort`/`Stream.sorted` | Thường \(O(n\log n)\), tùy đầu vào/implementation | Phụ thuộc thuật toán sort/buffer |
| `groupingBy` | Khoảng \(O(n)\) trung bình với hash | Có thể giữ \(O(n)\) phần tử theo nhóm |
| Comparator đắt | Nhân theo số lượt compare | Có thể đáng decorate key |

Không hiểu sai:

- Hash-based complexity **phụ thuộc hash/equality và phân phối collision**; không có bảo đảm mọi input đều đạt \(O(1)\) cho từng thao tác.
- Sorted stream cần xem xét kích thước dữ liệu và bộ đệm; nó là **stateful intermediate operation**, không nhất thiết phát phần tử ngay.
- Một list chứa triệu object có chi phí GC và reference đáng kể.
- Parallel stream **không tự làm giảm tổng bộ nhớ**; stateful operations có thể phải phối hợp nhiều nhánh.

**Đo workload thật** bằng profiling/JMH hoặc benchmark phù hợp sau khi correctness được bảo đảm; đừng đổi `equals` hay chính sách giữ bản chỉ để tăng tốc trước khi hiểu nghĩa miền.

## 60. Stream.distinct và parallel stream

`distinct` trên **ordered parallel streams** phải tôn trọng **stability**: giữ phần tử xuất hiện đầu tiên trong encounter order đối với nhóm equals. Duy trì tính ổn định này có thể đòi hỏi buffering/coordination đáng kể.

Nếu nguồn/semantics cho phép bỏ encounter order:

~~~java
List<String> unique = input.parallelStream()
    .unordered()
    .distinct()
    .toList();
~~~

ta có thể giảm một số ràng buộc sắp thứ tự trong pipeline, nhưng **không được dựa vào phần tử đại diện «đầu tiên» hoặc thứ tự output**. Một số pipeline vẫn có hành vi hiệu năng khác tùy nguồn và runtime.

**Không thêm `unordered()` chỉ để chạy nhanh** nếu output có ý nghĩa theo thứ tự (ví dụ các bản ghi audit, lịch sử hoặc «giữ bản đầu theo request»).

## 61. Khi nào parallel dedup thực sự phù hợp?

Ví dụ thống kê **tập các ProductId duy nhất**:

~~~java
Set<ProductId> distinctIds = snapshots.parallelStream()
    .map(ProductSnapshot::id)
    .collect(java.util.stream.Collectors.toSet());
~~~

Nếu chỉ cần **membership/count**, không cần thứ tự hoặc bản đại diện theo lần gặp, đây có thể là một cách sử dụng parallel collector phù hợp (tùy kích thước input và overhead).

Nhưng để chọn **snapshot mới nhất và phát hiện conflict** trong các batch phân tán:

- Merge function phải có semantics kết hợp đúng cho dữ liệu nhất quán.
- Cần xử lý cùng revision với payload khác bằng lỗi rõ.
- Cần quyết định hành vi khi một nhánh đã phát hiện lỗi nhưng nhánh khác vẫn đang chạy.
- Cần bộ nhớ cho partial maps và combiner.
- Không dùng shared `HashMap` không đồng bộ trong callback.

**Đánh đổi cốt lõi:** hiệu năng không được thay đổi quan hệ tương đương, lựa chọn đại diện hoặc khả năng phát hiện dữ liệu lỗi.

## 62. Những phản mẫu phổ biến

| Phản mẫu | Vấn đề | Cách sửa |
|---|---|---|
| Dùng `TreeSet` chỉ theo score để giữ mọi bản ghi | Mất phần tử compare=0 | Stable sort list hoặc tie-breaker đúng |
| Gọi `distinct()` và nghĩ nó dùng domain ID | Record có thể khác state | Dedup theo key có policy |
| Override `Order.equals` theo ID chỉ để lọc báo cáo | Có thể phá value equality khác | Khử trùng tại pipeline |
| Chỉ override `equals` không override `hashCode` | Hash collections sai | Bảo vệ cả hai hợp đồng |
| Dùng `a-b` trong comparator | Overflow làm sai thứ tự | `Integer.compare` |
| Comparator gọi random/clock | Không nhất quán giữa các lần so | Hàm thuần trên dữ liệu ổn định |
| Thêm object mutable vào `HashSet` rồi mutate key | Hash đổi, lookup lỗi | Immutable key, defensive copy |
| Cho `TreeSet` chứa record có sort fields mutable | Cây mất trật tự logic | Không mutate key trong set |
| Gộp `BigDecimal` như primitive number mà quên scale | HashSet/TreeSet khác kết quả | Chọn canonical semantics |
| Dùng epsilon trong `equals` | Có thể mất bắc cầu | Dùng approximate comparison riêng |
| Khử trùng Unicode trước NFC khi domain yêu cầu canonical | Bỏ sót duplicate | Normalize tại biên |
| Uppercase mọi ID bất kể miền | Gộp nhầm case-sensitive ID | Chọn canonicalization theo domain |
| Dùng `toLowerCase()` mặc định locale | Kết quả phụ thuộc cấu hình máy | `Locale.ROOT` nếu quy tắc miền phù hợp |
| Sort bằng collation rồi dùng `TreeSet` để giữ tất cả tên | compare=0 có thể làm mất tên | Stable sort `List` |
| Dùng `toMap` không merge khi dữ liệu có key trùng | Ném lỗi duplicate key | Chọn conflict/first/latest rõ |
| Dùng merge `(a,b)->a` rồi nói đã giữ latest | Đang giữ first | So revision và xử lý tie |
| Lọc bằng mutable `seen` ở parallel Stream | Race/selection nondeterminism | Local sequential loop/collector đúng |
| Sort rồi dedup và nghĩ giống dedup rồi sort | Có thể chọn bản đại diện khác | Đặt thứ tự operations theo policy |
| Thấy `List.sort` và nghĩ nó thuần | Mutate receiver | Copy/Stream.sorted |
| Nghĩ `Collectors.toList()` luôn bất biến | Mutability không được hứa | `Stream.toList`, `List.copyOf` khi phù hợp |
| Tin rằng khác hash là khác object duy nhất | Hash collision có thể có | Dùng `equals`, không chỉ hash |
| Chỉ test số lượng unique | Có thể giữ sai revision/ID | Test representative và tie |
| Đánh dấu duplicate trước khi xác thực payload | Có thể che conflict dữ liệu | Validate/merge với chính sách |

## 63. Quy trình kiểm tra pipeline trên một tập dữ liệu mới

Trước khi chọn `distinct`, `TreeSet` hay `toMap`, hãy viết ra một đặc tả ví dụ:

~~~text
Input:
  Row(id=A, revision=1, priority=2)
  Row(id=B, revision=1, priority=1)
  Row(id=A, revision=3, priority=2)
  Row(id=C, revision=1, priority=1)

Identity key:
  id (đã canonicalize)

Representative selection:
  max revision; tie same content => accept;
  tie different content => conflict

Display order:
  priority ASC; id ASC

Output:
  B rev1 priority1
  C rev1 priority1
  A rev3 priority2
~~~

Sau đó kiểm lần lượt:

1. Dữ liệu thô đã **parse, validate và canonicalize** đúng chưa?
2. «Trùng» theo **object.equals**, comparator equivalence, ID hay compound key?
3. Bản đại diện nào được giữ? **First, last, latest, max score, lỗi trùng**?
4. Nếu có tie, dữ liệu có mâu thuẫn không? Có cần tie-breaker không?
5. Có cần giữ **thứ tự nguồn**, hay sort theo khóa hiển thị?
6. Output có cần **unmodifiable** và snapshot các phần tử không?
7. Input có thể chứa null, nhiều locale, nhiều tenant hay mutable objects không?
8. Có cần xử lý song song không; merge có đáp ứng luật đại số phù hợp không?
9. Có kiểm **đại diện đúng** ngoài số lượng kết quả chưa?
10. Nếu sort và dedup đổi vị trí, semantics có bị đổi không?

### Tách các phép biến đổi thành tên có nghĩa

Thay vì:

~~~java
// Khó hiểu nếu không biết policy trong từng callback:
// input.stream().map(...).filter(...).collect(...)
~~~

hãy đặt tên:

~~~java
// Chữ ký mô hình:
// List<RawProduct> raw = readAtBoundary();
// List<ProductSnapshot> validated = parseProducts(raw);
// List<ProductSnapshot> latest = chooseLatestByProductId(validated);
// List<ProductSnapshot> displayed = sortForCatalog(latest);
~~~

Những tên này giúp code review xác nhận **chính sách nghiệp vụ** ở mỗi giai đoạn. HOF/Stream là công cụ, không thay thế khả năng diễn đạt hợp đồng.

## 64. Bài tập vận dụng

**Bài 1 — Phân biệt bốn phép so.** Với hai `Order(id="A",total=10)` và `Order(id="A",total=20)`, kết quả `==`, `record.equals`, so `id` và comparator chỉ theo total khác nhau như thế nào?

**Bài 2 — Hợp đồng equals.** Nêu các tính chất phản xạ, đối xứng, bắc cầu, nhất quán và quan hệ với null. Vì sao «gần bằng trong epsilon» thường không phù hợp để override equals?

**Bài 3 — Hash code.** Phát biểu điều kiện bắt buộc giữa `equals` và `hashCode`. Có bắt buộc hai object khác nhau luôn có hash khác nhau không?

**Bài 4 — HashSet.** Với `["B","A","B","C","A"]`, `HashSet` có bao nhiêu phần tử? Có thể dựa vào thứ tự iterator để tạo file xuất không?

**Bài 5 — LinkedHashSet.** Dùng một `LinkedHashSet` mới để khử trùng `["B","A","B","C","A"]`. Thứ tự kết quả là gì?

**Bài 6 — Stream.distinct.** Với hai record `Order("A",10)` và `Order("A",20)`, `stream.distinct()` giữ mấy phần tử? Vì sao?

**Bài 7 — distinct theo key.** Vì sao Java `Stream.distinct()` không nhận `keyExtractor` như `Order::id`? Viết một cách khử trùng theo ID giữ bản đầu.

**Bài 8 — Sort khác distinct.** Cho `[9,3,3,1]`. So `sorted()`, `distinct()` và `distinct().sorted()`.

**Bài 9 — Comparator.** Với `Comparator.comparingInt(String::length)`, `compare("AB","CD")` bằng 0 hay khác 0? `"AB".equals("CD")` thế nào?

**Bài 10 — Comparator overflow.** Tại sao comparator `(a,b)->a-b` trên `Integer` có thể sai? Thay bằng API nào?

**Bài 11 — Multi-key sort.** Viết comparator cho `Employee(name,team,age)` theo team, rồi tuổi tăng, rồi tên. Thứ tự của các tie được giải quyết ra sao?

**Bài 12 — Stable sort.** Với `Event(A,priority=2), Event(B,1), Event(C,2)`, sort theo priority cho thứ tự nào trên ordered stream?

**Bài 13 — TreeSet.** Với `"AB"` và `"CD"`, cho vào `TreeSet` comparator chỉ theo độ dài. Kết quả size? Vì sao?

**Bài 14 — TreeMap.** Với `TreeMap<>(String.CASE_INSENSITIVE_ORDER)`, lần lượt `put("sku-a",1)`, `put("SKU-A",2)`. Map có bao nhiêu entry, value tra bằng `"sku-a"` là gì?

**Bài 15 — HashSet khác TreeSet.** Cho `Ticket("T1",5)` và `Ticket("T2",5)`. So size của `HashSet<Ticket>` và `TreeSet<Ticket>` dùng comparator theo priority.

**Bài 16 — Consistent with equals.** Phát biểu `compare(a,b)==0 ⇔ a.equals(b)`. Nêu lý do comparator chỉ theo tên có thể không nhất quán với `record Customer(id,name)`.

**Bài 17 — Comparator tie-breaker.** Khi dùng `Comparator.comparing(Employee::team).thenComparing(Employee::name)`, thêm tie-breaker ID có làm comparator luôn consistent với mọi `Employee.equals` không?

**Bài 18 — Domain key.** Với `ORD-7 rev1`, `ORD-8 rev1` và `ORD-7 rev2`, nêu đầu ra của distinct theo toàn record, giữ first theo ID và chọn latest theo revision.

**Bài 19 — Latest và conflict.** Hai snapshot cùng ID, cùng revision 5 nhưng khác giá. Vì sao rule «giữ bản cuối» có thể nguy hiểm? Nêu rule an toàn của case study.

**Bài 20 — toMap.** Điều gì xảy ra khi `Collectors.toMap(Order::id,Function.identity())` gặp key trùng? Thêm gì để lựa chọn bản đại diện?

**Bài 21 — groupingBy.** Khi nào dùng `groupingBy(Order::id)` tốt hơn việc xóa duplicate ngay? Nêu ba loại phân tích có thể thực hiện sau khi nhóm.

**Bài 22 — Merge algebra.** Phân biệt associative, commutative, idempotent. Vì sao `(a,b)->a` không commutative?

**Bài 23 — BigDecimal.** Với `new BigDecimal("1.0")` và `new BigDecimal("1.00")`, `equals` và `compareTo` cho kết quả gì? `HashSet`, `distinct` và `TreeSet` giữ mấy phần tử?

**Bài 24 — Canonical decimal.** Khi nào có thể dùng `stripTrailingZeros()` để chuẩn hóa? Nêu một tình huống không nên bỏ scale.

**Bài 25 — Double.** Vì sao `0.1+0.2==0.3` sai? `Double.NaN == Double.NaN` và `Double.valueOf(0.0).equals(-0.0)` ra sao?

**Bài 26 — Epsilon.** Dùng a=0.00, b=0.06, c=0.12 và epsilon=0.1 để minh họa vì sao so gần bằng không bắc cầu.

**Bài 27 — Unicode.** Cho `"\u00E9"` và `"e\u0301"`. `String.equals` ban đầu ra sao? Làm sao để coi chúng tương đương canonical khi nghiệp vụ cho phép?

**Bài 28 — Locale.** Vì sao uppercase SKU theo default locale có thể gây lỗi? `Locale.ROOT` giải quyết được tất cả case folding của mọi domain ID không?

**Bài 29 — Collator.** Có nên dùng `TreeSet<>(Collator)` để vừa sắp tên theo tiếng Việt vừa giữ mọi tên khác nhau không? Vì sao?

**Bài 30 — Mutable key.** Một object làm key trong `HashMap` được sửa field dùng cho hash. Vấn đề gì có thể xảy ra khi `get`? Cách sửa?

**Bài 31 — Record/List.** Vì sao `record GroupKey(List<String> labels)` chưa chắc có hash ổn định? Viết compact constructor phù hợp nếu phần tử String bất biến.

**Bài 32 — Null.** Phân biệt cách `HashSet`, `List.copyOf` và `Stream.toList()` đối xử với null; khi cần sort chuỗi chứa null có thể dùng gì?

**Bài 33 — Numeric string sort.** Vì sao sort `["2","10","1"]` theo `String` ra `["1","10","2"]`? Khi nào nên parse trước khi sort?

**Bài 34 — Decorate.** Nếu sort key phải parse giá trị hoặc gọi phép tính tốn kém, trình bày mẫu `decorate → sort → undecorate` và lợi ích/chi phí.

**Bài 35 — Thứ tự pipeline.** Với A(id=X,score=20), B(id=Y,score=30), C(id=X,score=50), dedup-first rồi sort giảm dần khác sort giảm dần rồi dedup-first thế nào?

**Bài 36 — Case study.** Với catalog đầu bài, giải thích vì sao SKU-B rev2, SKU-C rev1 và SKU-A rev3 thắng, rồi nêu thứ tự output.

**Bài 37 — Snapshot equality.** Vì sao `ProductSnapshot` cùng ID nhưng revision khác không nên được gộp bằng `record.equals`? Khi nào giữ cả hai?

**Bài 38 — Sorting comparator trong case study.** Vì sao `DISPLAY_ORDER` theo priority + ProductId phù hợp cho `List.sort` của catalog đã dedup nhưng có thể không phù hợp với `TreeSet` giữ mọi revision?

**Bài 39 — Idempotence.** Phát biểu luật `D(D(xs))=D(xs)` với khử trùng giữ first và key extractor ổn định. Nếu key phụ thuộc clock thì sao?

**Bài 40 — Comparator properties.** Nêu ba nhóm luật cần kiểm khi test comparator, và vì sao test chỉ ba giá trị cố định chưa phải chứng minh tổng quát.

**Bài 41 — Parallel stream.** Vì sao `parallelStream().filter(item -> sharedHashSet.add(key))` không bảo đảm giữ bản đầu tiên, ngay cả khi thay bằng concurrent set?

**Bài 42 — Encounter order.** Khi nào có thể dùng `unordered().distinct()`? Tại sao không dùng nếu yêu cầu là giữ bản nhập đầu tiên?

**Bài 43 — Complexity.** So chi phí trung bình thường gặp của hash dedup, sort và groupingBy; thuật toán nào có thể giữ toàn bộ nhóm dữ liệu?

**Bài 44 — Đánh giá kiến trúc.** Hệ thống nhập đơn hàng theo nhiều tenant, có revision, tên khách và amount. Thiết kế một pipeline chọn một snapshot latest cho mỗi `(TenantId,OrderId)` rồi sort theo thời gian hiển thị, nêu ít nhất năm invariant và test cần có.

### Gợi ý đáp án

1. Nếu là hai instance khác nhau, `==` false; record state khác nên `equals` false; `id` bằng nhau; comparator chỉ theo total trả khác 0 vì 10 và 20 khác.
2. `x.equals(x)` true; đối xứng; bắc cầu; nhất quán khi state không đổi; `x.equals(null)` false. Epsilon có thể làm a≈b, b≈c nhưng a không ≈c, nên không phải quan hệ tương đương.
3. `a.equals(b) ⇒ a.hashCode()==b.hashCode()`. Không bắt buộc chiều ngược; collision được phép.
4. Có 3 giá trị khác nhau. `HashSet` không bảo đảm iteration order, nên không dùng thứ tự iterator làm định dạng export.
5. `[B,A,C]`: phần tử xuất hiện lần đầu được giữ theo insertion order.
6. Giữ 2 vì record khác `total` nên `equals` false dù `id` giống.
7. `Stream.distinct()` không có overload key extractor trong Java chuẩn. Dùng `LinkedHashMap.putIfAbsent(id,row)` hoặc vòng lặp `Set<K> seen` cục bộ theo thứ tự nguồn.
8. `sorted: [1,3,3,9]`; `distinct: [9,3,1]`; `distinct().sorted(): [1,3,9]`.
9. `compare==0` do cùng length=2; `String.equals` false vì nội dung khác.
10. Phép trừ có thể overflow và làm dấu sai. Dùng `Integer::compare` hoặc `Comparator.comparingInt`.
11. `Comparator.comparing(Employee::team).thenComparingInt(Employee::age).thenComparing(Employee::name)`. Khi team bằng mới so age, khi age bằng mới so name.
12. `B,A,C` vì sort theo priority ổn định trên ordered source: A/C cùng priority giữ thứ tự gốc.
13. Size 1 vì compare=0, chỉ giữ một đại diện lớp độ dài 2.
14. Một entry; value `2` do comparator case-insensitive coi hai key tương đương và lần put sau thay value.
15. `HashSet` size 2 theo record.equals; `TreeSet` size 1 theo priority comparator compare=0.
16. Khi compare=0 đúng khi và chỉ khi equals true. Hai khách hàng cùng name nhưng khác id là unequal theo record, trong khi comparator chỉ tên trả 0.
17. Không tự động. Chỉ nhất quán nếu comparator bao phủ đầy đủ dữ liệu tham gia equality theo định nghĩa cụ thể của kiểu, kể cả khi kiểu tiến hóa.
18. `record.distinct` giữ cả 3; first theo ID giữ `ORD-7 rev1` và `ORD-8 rev1`; latest giữ `ORD-7 rev2` và `ORD-8 rev1`.
19. Cùng ID+revision mà payload khác là conflict, «bản cuối» làm mất bằng chứng bất nhất. `selectLatest` ném lỗi khi tie revision khác state.
20. Overload hai tham số ném `IllegalStateException` khi duplicate key. Dùng overload có merge function theo rule **first/latest/conflict**.
21. Khi cần lịch sử, kiểm trùng/mâu thuẫn, phân tích số lần xuất hiện, thống kê min/max revision và tổng theo nhóm trước khi chọn đại diện.
22. Associative: cách nhóm không đổi kết quả; commutative: đổi thứ tự không đổi kết quả; idempotent: gộp một giá trị với nó không đổi. `(a,b)->a` khác `(b,a)->b` khi a≠b.
23. `equals=false`; `compareTo=0`. `HashSet` và `distinct` giữ 2, `TreeSet` giữ 1 vì natural ordering dùng compareTo.
24. Khi miền coi các scale khác nhau là cùng giá trị số học. Không bỏ scale nếu số chữ số thập phân là dữ liệu có ý nghĩa về độ chính xác/hiển thị hợp đồng.
25. Floating point biểu diễn nhị phân có sai số; `NaN==NaN` false; `Double.valueOf(0.0).equals(Double.valueOf(-0.0))` false.
26. `|0.00-0.06|<0.1` và `|0.06-0.12|<0.1`, nhưng `|0.00-0.12|>=0.1`; quan hệ không bắc cầu.
27. `equals` false vì code points/code units khác. Dùng `Normalizer.normalize(value, Normalizer.Form.NFC)` trên hai đầu nếu nghiệp vụ cho phép canonical equivalence.
28. Default locale có thể đổi quy tắc case conversion. `Locale.ROOT` loại phụ thuộc default locale, nhưng không thay việc quy định Unicode/case folding riêng của mỗi loại ID.
29. Không nên nếu muốn giữ mọi tên khác nhau: ở một cấu hình collation, compare=0 có thể gộp các tên khác theo `String.equals`. Dùng `List.sort`/`Stream.sorted` với Collator.
30. Hash mới có thể khác hash khi insert, khiến lookup không tìm key. Giữ key bất biến, defensive copy mọi component liên quan equality/hash.
31. List có thể mutate qua alias. Dùng `GroupKey { labels = List.copyOf(labels); }` với component String bất biến.
32. `HashSet` có thể chứa một null, `List.copyOf` từ chối null, `Stream.toList()` cho phép null; sort dùng `Comparator.nullsFirst(...)` hoặc `nullsLast(...)` theo hợp đồng.
33. String sort là lexicographic, nên "10" đứng trước "2". Khi dữ liệu thực sự là số, parse/validate thành kiểu số rồi sort, tránh parse nhiều lần trong comparator.
34. Tạo `Decorated(original,key)`, sort theo key rồi map về original; key được tính một lần. Đánh đổi là object/allocation trung gian.
35. Dedup first → `[A(X,20),B(Y,30)]` rồi sort desc → `[B,A]`. Sort desc trước → `[C(X,50),B(Y,30),A]` rồi dedup-first → `[C,B]`; đại diện X khác.
36. A revision lớn nhất là 3, B revision lớn nhất là 2, C có retransmission cùng rev1/state nên giữ một. Sort priority tăng rồi ID cho `B,C,A`.
37. Record snapshot khác revision khác value equality; nếu làm audit/history cần giữ cả hai. Nếu tạo catalog hiện hành, merge theo ID và chọn latest.
38. Sau khi mỗi ID chỉ còn một bản, priority+ID tạo thứ tự xác định. Khi nhiều revision cùng ID/priority, comparator compare=0 giữa các snapshot khác nhau và `TreeSet` có thể làm mất lịch sử.
39. Với key ổn định và first-wins, dedup lần hai không thay đổi output. Với key extractor phụ thuộc clock/mutable state, lớp key có thể đổi giữa hai lần và luật mất hiệu lực.
40. Kiểm dấu đối xứng, bắc cầu, consistency khi compare=0 (và stability với state). Test hữu hạn không chứng minh toàn bộ miền đầu vào; tăng độ tin cậy bằng property-based generator.
41. `HashSet` shared không thread-safe; concurrent set chỉ tránh race cấu trúc chứ không bảo đảm đại diện thắng là phần tử đầu theo encounter order.
42. Chỉ khi không cần encounter order hoặc đại diện first. Nếu order có nghĩa nghiệp vụ, `unordered` có thể thay đổi output/representative nên không phù hợp.
43. Hash dedup thường gần \(O(n)\) trung bình và giữ \(O(u)\) key; sort thường \(O(n\log n)\); `groupingBy` có thể giữ tất cả \(n\) phần tử trong các danh sách nhóm.
44. Parse và validate `TenantId`/`OrderId`; khóa ghép `(tenant,id)`; chọn max revision; tie revision khác state báo conflict; sort theo timestamp rồi tie-breaker `tenant/id`; kiểm tenant isolation, ID normalization, revision, same-revision conflict, timestamp tie, immutable output, null, parallel merge và optimistic locking nếu có ghi.

## 65. Checklist thiết kế khử trùng và sắp xếp

1. **Mục tiêu:** Muốn giữ mọi bản ghi theo thứ tự hay chỉ một đại diện mỗi khóa?
2. **Quan hệ bằng nhau:** `equals`, ID, compound key hay comparator equivalence?
3. **Domain identity:** Cùng tên/số tiền có thật sự là cùng entity?
4. **Hash contract:** `equals ⇒ cùng hashCode` được bảo vệ?
5. **Comparator laws:** Dấu đối xứng, bắc cầu và consistency compare=0?
6. **Comparator vs equals:** Có nhất quán khi dùng với `TreeSet`/`TreeMap`?
7. **Tie-breakers:** Có đủ để output sort xác định theo yêu cầu?
8. **Sort stability:** Có cần giữ thứ tự nguồn giữa những phần tử compare=0?
9. **Encounter order:** Nguồn có ordered hay unordered?
10. **HashSet:** Có vô tình phụ thuộc iteration order không?
11. **LinkedHashSet:** Có chỉ dùng khi equals đúng semantics của duplicate?
12. **TreeSet:** Có nguy cơ mất bản ghi compare=0 nhưng equals khác?
13. **TreeMap:** Có nguy cơ ghi đè value do comparator coi key khác nhau là cùng?
14. **Distinct:** Có hiểu `distinct()` theo equals của phần tử, không phải key?
15. **Key extractor:** Có khai báo khóa nghiệp vụ rõ ràng, ổn định?
16. **Representative:** First, last, latest, max hay conflict được chỉ định?
17. **Revision:** Có chọn đúng bản mới nhất và xử lý tie?
18. **Grouping:** Có cần giữ toàn bộ nhóm để kiểm lỗi trước khi loại?
19. **toMap:** Có duplicate-key merge function phù hợp?
20. **Map order:** Nếu cần thứ tự, đã chọn `LinkedHashMap`/sort rõ?
21. **Canonicalization:** Có normalize trước dedup đúng quy tắc miền?
22. **Unicode:** Có cần NFC hoặc quy tắc equivalence khác?
23. **Locale:** Có phân biệt sort theo người dùng và equality của ID?
24. **BigDecimal:** Có quyết định scale có tham gia equality không?
25. **Floating point:** Có tránh epsilon-based equals không bắc cầu?
26. **Mutable keys:** Key/hash/sort fields có giữ nguyên trong collection?
27. **Defensive copy:** Record chứa list/map/array có bảo vệ alias?
28. **Null:** Source và collector có chính sách null thống nhất?
29. **Output:** Cần unmodifiable list hay mutable list có chủ đích?
30. **Purity:** Có tránh shared `seen` hoặc I/O trong comparator/callback?
31. **Parallel:** Có giữ semantics đại diện và encounter order khi song song?
32. **Merge algebra:** Phép merge có associative/commutative phù hợp không?
33. **Complexity:** Hash, sort và nhóm có phù hợp giới hạn dữ liệu?
34. **Testing:** Đã kiểm equality, comparator, key uniqueness, tie, representative?
35. **Oracle:** Có ví dụ nghiệp vụ tính độc lập, không chỉ so số lượng?
36. **Pipeline order:** Sort/dedup có bị đảo gây đổi đại diện?
37. **Security/scope:** Dedup có gộp nhầm ID giữa tenants/namespaces?
38. **Maintenance:** Tên hàm như `selectLatestById`/`sortForDisplay` có nói đúng ý định?

## 66. Tổng kết

**Khử trùng** không chỉ là gọi `distinct()`, và **sắp xếp** không chỉ là gọi `sorted()`. Mỗi API xác lập một hợp đồng riêng về **điều kiện hai phần tử được xem là trùng**, **thứ tự phần tử** và **cách dữ liệu được giữ hoặc bị loại**. `HashSet`, `LinkedHashSet` và `Stream.distinct()` dùng quan hệ `equals`/`hashCode` của phần tử; `TreeSet` và `TreeMap` dùng quan hệ `compare(a,b)==0` của comparator để xác định lớp khóa tương đương; `List.sort`/`Stream.sorted` sắp thứ tự nhưng không tự xóa duplicate.

**Equality theo giá trị không luôn là identity nghiệp vụ.** Hai snapshot cùng ID có thể khác revision/state; hai khách hàng cùng tên vẫn là hai người khác nhau; hai số `BigDecimal` bằng nhau theo `compareTo` có thể khác nhau theo `equals`; hai chuỗi Unicode nhìn giống nhau có thể cần canonicalization, nhưng normalization sai miền cũng có thể gộp nhầm định danh. Vì vậy, việc chọn khóa và **merge policy** (first/latest/conflict) phải xuất phát từ đặc tả dữ liệu, không phải từ mẹo Stream.

Phép **sắp xếp ổn định** giữ thứ tự tương đối của phần tử compare=0 trên nguồn ordered, trong khi **TreeSet** có thể bỏ bớt các phần tử ấy. Việc đặt `sorted` trước hay sau dedup có thể thay đổi **đại diện được chọn**. Comparator phải thỏa các luật về thứ tự, không overflow hoặc phụ thuộc shared mutable state; key của hash/sorted collections phải giữ giá trị ổn định. Khi dùng parallel Stream, chỉ bỏ encounter order nếu business contract cho phép, và phải bảo vệ luật merge đúng.

Trong tinh thần **FUNCTIONAL_PROGRAMMING**, một pipeline tốt có **dữ liệu đầu vào hợp lệ và được chuẩn hóa đúng**, **quan hệ bằng nhau và tiêu chí sort được đặt tên**, **một chính sách xử lý duplicates tường minh**, cùng **kết quả dễ kiểm thử và không bị mutation ngoài ý muốn**. Case study catalog minh họa cách khử trùng theo typed ID, chọn revision lớn nhất, phát hiện conflict và sắp thứ tự hiển thị mà không làm mất thông tin nghiệp vụ. Mục tiêu không phải viết nhiều phép HOF nhất, mà là **bảo toàn chính xác ý nghĩa của «cùng một», «trùng lặp» và «đứng trước» trong từng miền dữ liệu**.
