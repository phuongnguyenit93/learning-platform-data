# Stream là pipeline xử lý dữ liệu và khác Collection ở điểm nào?

Trong Java, `Collection` và `Stream` có thể xuất hiện cạnh nhau trong cùng một dòng mã, nhưng chúng trả lời **hai câu hỏi khác nhau**. Một `Collection` chủ yếu biểu diễn **một tập hợp phần tử có thể lưu trữ, truy cập và duyệt lại**. Một `Stream` biểu diễn **một luồng phép tính trên các phần tử**: lấy dữ liệu từ nguồn, áp dụng các phép biến đổi/lọc, rồi tạo kết quả hoặc hiệu ứng ở thao tác kết thúc.

Đây là kiến thức nền tảng của chương **Stream API** thuộc module **`FUNCTIONAL_PROGRAMMING`**. Nó giúp chuyển từ suy nghĩ “lặp qua tập hợp và sửa biến tích lũy” sang “mô tả phép biến đổi dữ liệu bằng các hàm nhỏ”, từ đó kết nối với **pure function**, **dữ liệu bất biến**, **hàm bậc cao**, **hợp thành** và cách suy luận về **tác dụng phụ**.

Sau bài học, bạn có thể:

- Nói rõ `Stream` khác `Collection` về **vai trò, lưu trữ, cách sử dụng và vòng đời**.
- Nhận diện ba phần của một pipeline: **nguồn dữ liệu → thao tác trung gian → thao tác kết thúc**.
- Giải thích **lazy evaluation**, cơ chế tiêu thụ một lần và những trường hợp dừng sớm (*short-circuit*).
- Dùng `filter`, `map`, `flatMap`, `sorted`, `toList`, `reduce` và `findFirst` đúng mục đích.
- Viết mã Java 17 dễ kiểm thử bằng các phép biến đổi thuần và nhận biết những giới hạn về tác dụng phụ, bộ nhớ và song song hóa.

## 1. Nhìn từ một nhu cầu nghiệp vụ

Giả sử một ứng dụng cần lấy **mã những đơn hàng đã thanh toán và có giá trị từ 100.000 đồng**, sau đó chuẩn hóa mã thành chữ hoa.

Với vòng lặp thông thường:

```java
import java.util.ArrayList;
import java.util.List;

record Order(String code, boolean paid, long amountVnd) {}

List<Order> orders = List.of(
        new Order("a01", true, 150_000),
        new Order("b02", false, 220_000),
        new Order("c03", true, 80_000),
        new Order("d04", true, 310_000)
);

List<String> selected = new ArrayList<>();

for (Order order : orders) {
    if (order.paid() && order.amountVnd() >= 100_000) {
        selected.add(order.code().toUpperCase());
    }
}

System.out.println(selected); // [A01, D04]
```

Vòng lặp nêu rõ từng bước “duyệt, kiểm tra, thêm vào danh sách”. Đây là cách viết hợp lệ và đôi khi là lựa chọn tốt nhất, nhất là khi xử lý có nhiều trạng thái hoặc nhánh điều khiển phức tạp.

Cùng yêu cầu trên, `Stream API` giúp mô tả **ý định xử lý** bằng các phép biến đổi:

```java
List<String> selected = orders.stream()
        .filter(order -> order.paid())
        .filter(order -> order.amountVnd() >= 100_000)
        .map(order -> order.code().toUpperCase())
        .toList();

System.out.println(selected); // [A01, D04]
```

Có thể đọc pipeline như một câu:

> Từ các đơn hàng, **giữ lại** đơn đã thanh toán, **giữ lại** đơn đạt ngưỡng, **biến đổi** thành mã chữ hoa, rồi **thu thập kết quả** thành danh sách.

Khác biệt cốt lõi không phải “Stream luôn chạy nhanh hơn vòng lặp”. Điều đáng chú ý là ta diễn đạt **cái gì cần tính** qua những hàm được hợp thành, thay vì tự thao tác với danh sách kết quả đang thay đổi trong từng vòng lặp.

## 2. Collection là dữ liệu; Stream là một phép tính trên dữ liệu

`Collection<E>` là một giao diện trong Java Collections Framework, bao gồm các loại tập hợp như `List`, `Set` và `Queue`. `Map` thuộc Collections Framework nhưng **không** là kiểu con của `Collection`; có thể tạo stream từ `map.entrySet()`, `map.keySet()` hoặc `map.values()`.

`Stream<T>` là một giao diện trong `java.util.stream` dùng để biểu diễn **chuỗi thao tác** trên các phần tử kiểu `T`. Nó không phải một cấu trúc chứa phần tử độc lập như `ArrayList`.

| Khía cạnh | `Collection<E>` | `Stream<T>` |
| --- | --- | --- |
| Vai trò chính | Biểu diễn/tổ chức **tập hợp dữ liệu** | Biểu diễn **pipeline tính toán** trên nguồn dữ liệu |
| Có lưu các phần tử riêng không? | Cấu trúc collection quản lý các phần tử của nó | Không phải bộ lưu trữ; lấy phần tử từ nguồn khi thực thi |
| Duyệt lại | Thường có thể duyệt nhiều lần nếu tập hợp còn tồn tại | **Chỉ nên tiêu thụ một lần**; muốn chạy lại thì tạo stream mới |
| Lọc/biến đổi | Có thể duyệt bằng vòng lặp hoặc gọi `stream()` | Có các thao tác trung gian `filter`, `map`, `flatMap`, ... |
| Khi nào xử lý xảy ra? | Lời gọi như `add`/`remove` tác động theo hợp đồng collection | Phần lớn thao tác trung gian **lazy**; terminal operation khởi động việc tiêu thụ |
| Kết quả | Có thể tồn tại lâu, cho phép lưu/dùng lại | Có thể trả giá trị, `Optional`, collection, số thống kê hoặc tạo hiệu ứng |
| Khả năng song song | Cần tự tổ chức hoặc dùng công cụ khác | Có `parallel()`/`parallelStream()` nhưng không mặc nhiên nhanh hay an toàn hơn |
| Tác dụng phụ | Tùy các thao tác hoặc phần tử được lưu | Tùy các lambda/callback và terminal operation; **không tự động thuần** |

**Một stream có thể lấy dữ liệu từ một collection**, nhưng hai đối tượng ấy không đồng nghĩa. Ví dụ:

```java
List<Integer> numbers = List.of(1, 2, 3);

var stream = numbers.stream();   // Tạo đối tượng mô tả luồng xử lý.
var doubled = stream.map(n -> n * 2).toList();

System.out.println(numbers); // [1, 2, 3]
System.out.println(doubled); // [2, 4, 6]
```

`numbers` là dữ liệu nguồn vẫn có thể truy cập sau khi stream kết thúc; `stream` là luồng đã được tiêu thụ. Danh sách kết quả `doubled` là một **collection mới** được tạo bởi terminal operation `toList()`.

`Stream` trong bài này không phải `java.io.InputStream` đọc byte, cũng không mặc nhiên là “reactive stream” có cơ chế bất đồng bộ hoặc *backpressure*. Java Stream API thông thường là mô hình xử lý đồng bộ theo yêu cầu của terminal operation; nó có thể chạy song song, nhưng bản thân không phải API I/O bất đồng bộ.

## 3. Một pipeline gồm những thành phần nào?

Một pipeline Stream thường có:

1. **Source (nguồn):** collection, mảng, hàm sinh giá trị hoặc nguồn dữ liệu khác.
2. **Intermediate operations (thao tác trung gian):** như `filter`, `map`, `flatMap`, `sorted`, `distinct`, `limit`. Các bước này thường trả về một stream mới về mặt API để tiếp tục ghép pipeline.
3. **Terminal operation (thao tác kết thúc):** như `toList`, `collect`, `reduce`, `count`, `findFirst`, `anyMatch` hoặc `forEach`. Thao tác này yêu cầu thực thi pipeline để tạo kết quả cuối.

Sơ đồ:

```mermaid
flowchart LR
    A["Nguồn: List<Order>"] --> B["filter: đã thanh toán"]
    B --> C["filter: đạt ngưỡng"]
    C --> D["map: lấy mã"]
    D --> E["toList: terminal"]
    E --> F["Kết quả: List<String>"]
```

Trong ví dụ:

```java
orders.stream()                             // Source
      .filter(Order::paid)                   // Intermediate
      .filter(o -> o.amountVnd() >= 100_000) // Intermediate
      .map(Order::code)                      // Intermediate
      .toList();                             // Terminal
```

Phương thức `stream()` tạo luồng tuần tự từ danh sách; `filter` và `map` mô tả các bước; `toList()` tiêu thụ stream và tạo danh sách.

Hãy chú ý **kiểu đầu ra của mỗi bước**:

```text
List<Order>
    ↓ .stream()
Stream<Order>
    ↓ .filter(...)
Stream<Order>
    ↓ .map(Order::code)
Stream<String>
    ↓ .toList()
List<String>
```

`map` đổi **kiểu phần tử** từ `Order` sang `String` mà không cần tự tạo và quản lý danh sách đích. Đó là một lợi thế của các hàm bậc cao: `map` biết cách duyệt dữ liệu, còn hàm truyền vào quyết định **một phần tử sẽ biến đổi thành gì**.

## 4. Lazy evaluation: mô tả trước, chạy khi cần

Các thao tác trung gian Stream phần lớn **không thực hiện ngay công việc trên từng phần tử**. Chúng xây dựng một pipeline. Khi có terminal operation, pipeline mới được tiêu thụ.

Ví dụ minh họa bằng vết in để thấy thời điểm chạy; các câu lệnh in được đặt có chủ đích để quan sát, **không phải** mẫu thiết kế cho mọi pipeline:

```java
import java.util.List;
import java.util.stream.Stream;

public class LazyStreamDemo {
    public static void main(String[] args) {
        Stream<Integer> pipeline = List.of(1, 2, 3).stream()
                .map(n -> {
                    System.out.println("Transform " + n);
                    return n * 10;
                });

        System.out.println("Pipeline đã được tạo");
        List<Integer> result = pipeline.toList();

        System.out.println(result);
    }
}
```

Với pipeline tuần tự này, kết quả minh họa:

```text
Pipeline đã được tạo
Transform 1
Transform 2
Transform 3
[10, 20, 30]
```

Dòng “Pipeline đã được tạo” xuất hiện trước các phép `map`, vì chỉ có `toList` mới yêu cầu lấy các phần tử để tạo danh sách.

**Lazy không có nghĩa là mọi thao tác được thực thi đúng một lần trên mọi phần tử trong mọi pipeline.** Một số terminal operation có thể **dừng sớm**; một số cách tối ưu có thể **bỏ qua việc chạy callback trung gian** nếu không cần chúng để tính kết quả. Vì thế không nên đặt tác dụng phụ quan trọng vào `map`, `filter` hoặc `peek` rồi giả định nó chắc chắn xảy ra.

Ví dụ `count()` đôi khi có thể suy ra số phần tử từ nguồn và cấu trúc pipeline mà không cần duyệt qua các callback chỉ biến đổi giá trị. Nếu ứng dụng cần gửi email hoặc lưu DB, phải tổ chức hiệu ứng ở ranh giới rõ ràng, không “giấu” chúng trong một phép `map` chỉ nhằm lấy lại giá trị.

### 4.1. Thực thi kiểu pipeline, không phải danh sách trung gian bắt buộc

Một cách hình dung thường gặp là:

```text
filter tất cả phần tử
    ↓
tạo danh sách tạm
    ↓
map tất cả phần tử
    ↓
tạo danh sách tạm
    ↓
collect
```

Nhưng **Stream không buộc tạo danh sách tạm sau mỗi bước**. Với nhiều pipeline tuần tự gồm thao tác không có trạng thái (*stateless*), các bước có thể được kết hợp để xử lý một phần tử qua nhiều phép biến đổi trước khi chuyển sang phần tử tiếp theo. Những thao tác có trạng thái như `sorted` hoặc `distinct` có thể cần lưu thông tin trung gian.

Điều này giải thích vì sao pipeline có thể giảm phần mã quản lý cấu trúc tạm và đôi khi giảm phân bổ bộ nhớ. Tuy vậy, hiệu năng thực tế phụ thuộc kiểu thao tác, nguồn dữ liệu, boxing, JIT và cách xử lý; không thể suy ra “Stream luôn nhanh hơn”.

## 5. Stream được tiêu thụ một lần

Một stream không được dùng như collection để chạy nhiều terminal operation liên tiếp:

```java
import java.util.List;
import java.util.stream.Stream;

Stream<Integer> numbers = List.of(1, 2, 3).stream();

long size = numbers.count(); // 3

// Sai: stream đã bị tiêu thụ.
// List<Integer> again = numbers.toList();
```

Lần tiêu thụ thứ hai thường ném `IllegalStateException`. Quy tắc an toàn là **một stream dùng cho một pipeline tiêu thụ**; không nên dùng lại một stream sau khi đã qua terminal operation hoặc cố phân nhánh cùng một stream để tạo nhiều chuỗi xử lý.

Nếu muốn thực hiện hai phép tính độc lập trên **cùng collection**, tạo hai stream:

```java
List<Integer> source = List.of(1, 2, 3);

long count = source.stream().count();
int sum = source.stream().mapToInt(Integer::intValue).sum();

System.out.println(count); // 3
System.out.println(sum);   // 6
```

Collection `source` vẫn có thể dùng lại. Nếu nguồn stream được tạo động, có thể dùng một `Supplier<Stream<T>>` để tạo stream **mới mỗi lần**:

```java
import java.util.function.Supplier;
import java.util.stream.Stream;

Supplier<Stream<Integer>> newStream =
        () -> List.of(1, 2, 3).stream();

System.out.println(newStream.get().count());  // 3
System.out.println(newStream.get().toList()); // [1, 2, 3]
```

Giải pháp này chỉ thực sự tạo một stream có thể chạy lại nếu **nguồn** cũng hỗ trợ tạo mới hoặc đọc lại. Một nguồn I/O chỉ dùng một lần không trở thành “tua lại được” chỉ nhờ bọc nó trong `Supplier`.

## 6. Các phép biến đổi cốt lõi: filter, map, flatMap

### 6.1. `filter` giữ phần tử thỏa điều kiện

`filter(Predicate<T>)` giữ lại những phần tử mà hàm điều kiện trả `true`:

```java
List<Integer> evenNumbers = List.of(1, 2, 3, 4, 5, 6)
        .stream()
        .filter(n -> n % 2 == 0)
        .toList();

System.out.println(evenNumbers); // [2, 4, 6]
```

`Predicate<T>` là một **functional interface**: `boolean test(T value)`. Hàm bậc cao `filter` xử lý việc duyệt, còn predicate quyết định ý nghĩa của điều kiện.

### 6.2. `map` đổi mỗi phần tử thành một giá trị khác

`map(Function<? super T, ? extends R>)` biến từng phần tử kiểu `T` thành phần tử kiểu `R`:

```java
List<String> names = List.of("  Lan ", " MINH  ", " An ");

List<String> normalized = names.stream()
        .map(String::strip)
        .map(s -> s.toLowerCase(java.util.Locale.ROOT))
        .toList();

System.out.println(normalized); // [lan, minh, an]
```

Không có yêu cầu `T` và `R` phải giống nhau:

```java
List<Integer> lengths = names.stream()
        .map(String::strip)
        .map(String::length)
        .toList();

System.out.println(lengths); // [3, 4, 2]
```

Hàm `String::strip` trả `String`, còn `String::length` trả `int` được boxing thành `Integer` khi làm việc với `Stream<Integer>`.

### 6.3. `flatMap` biến một phần tử thành nhiều phần tử rồi trải phẳng

Giả sử mỗi nhóm có nhiều thẻ:

```java
record Team(String name, List<String> skills) {}

List<Team> teams = List.of(
        new Team("A", List.of("Java", "SQL")),
        new Team("B", List.of("Go", "Java"))
);
```

Nếu dùng `map(Team::skills)`:

```java
List<List<String>> nested = teams.stream()
        .map(Team::skills)
        .toList();

// [[Java, SQL], [Go, Java]]
```

Nếu mục tiêu là **một danh sách phẳng** các kỹ năng:

```java
List<String> skills = teams.stream()
        .flatMap(team -> team.skills().stream())
        .distinct()
        .toList();

System.out.println(skills); // [Java, SQL, Go]
```

`flatMap` khác `map` ở chỗ hàm ánh xạ trả về **một stream** cho mỗi phần tử đầu vào; các stream con được nối thành một stream kết quả. Đây là cách biểu diễn thao tác “một thành nhiều” mà không phải quản lý vòng lặp lồng nhau bằng tay.

`distinct` loại phần tử trùng theo `equals`. Nếu dùng đối tượng nghiệp vụ, cần có hợp đồng `equals`/`hashCode` phù hợp; `record` hỗ trợ ngữ nghĩa giá trị cho các thành phần được lựa chọn đúng cách.

## 7. Thao tác kết thúc tạo ra loại kết quả nào?

Không phải mọi pipeline đều kết thúc bằng danh sách.

| Terminal operation | Đầu ra chính | Gợi ý |
| --- | --- | --- |
| `toList()` | `List<T>` | Tạo danh sách kết quả không cho phép sửa cấu trúc trong Java 16+ |
| `collect(...)` | Theo `Collector` | Gom nhóm, tạo map, thu thập theo cấu trúc mong muốn |
| `count()` | `long` | Đếm số phần tử |
| `reduce(...)` | `T` hoặc `Optional<T>` tùy overload | Gộp nhiều phần tử qua toán tử |
| `findFirst()` | `Optional<T>` | Lấy phần tử đầu tiên theo encounter order nếu có |
| `findAny()` | `Optional<T>` | Lấy một phần tử bất kỳ, hữu ích khi không cần thứ tự |
| `anyMatch(...)` | `boolean` | Có ít nhất một phần tử thỏa điều kiện? |
| `allMatch(...)` | `boolean` | Mọi phần tử có thỏa điều kiện? |
| `noneMatch(...)` | `boolean` | Không phần tử nào thỏa điều kiện? |
| `forEach(...)` | `void` | Thực hiện hành động; cần cân nhắc hiệu ứng và thứ tự |

`Stream.toList()` trả về danh sách **không cho phép sửa**; `Collectors.toList()` không cam kết cụ thể về tính mutable, kiểu hiện thực hoặc khả năng tuần tự hóa. Nếu thật sự cần một `ArrayList` có thể sửa, hãy thể hiện yêu cầu bằng collector:

```java
import java.util.ArrayList;
import java.util.stream.Collectors;

ArrayList<Integer> mutableCopy = List.of(1, 2, 3)
        .stream()
        .collect(Collectors.toCollection(ArrayList::new));

mutableCopy.add(4);
System.out.println(mutableCopy); // [1, 2, 3, 4]
```

Không nên chọn `Collectors.toList()` chỉ vì đang kỳ vọng nó trả về `ArrayList` ở một bản JDK cụ thể. Hãy dựa trên hợp đồng API.

### 7.1. `Optional` biểu diễn trường hợp không có phần tử

`findFirst` không thể giả định nguồn có dữ liệu:

```java
import java.util.Optional;

Optional<Integer> firstGreaterThanTen = List.of(2, 5, 8)
        .stream()
        .filter(n -> n > 10)
        .findFirst();

System.out.println(firstGreaterThanTen.isPresent()); // false
System.out.println(firstGreaterThanTen.orElse(-1));   // -1
```

`Optional<T>` làm rõ rằng phần tử có thể **vắng mặt**, thay vì buộc người đọc suy đoán ý nghĩa của `null`. Tuy nhiên, `orElse(-1)` chỉ là giá trị mặc định phù hợp với ví dụ; trong nghiệp vụ cần xác định rõ “không tìm thấy” là tình huống bình thường, lỗi hay một quy tắc khác.

## 8. Short-circuit: không phải lúc nào duyệt hết nguồn

Một số thao tác có thể dừng khi đã đủ dữ liệu:

```java
boolean exists = List.of(2, 5, 8, 11, 14)
        .stream()
        .anyMatch(n -> n > 10);

System.out.println(exists); // true
```

`anyMatch` có thể kết thúc khi gặp `11`; không cần tiếp tục kiểm tra `14` để biết đã có ít nhất một phần tử phù hợp.

Tương tự:

```java
List<Integer> firstTwoEven = List.of(1, 2, 3, 4, 5, 6)
        .stream()
        .filter(n -> n % 2 == 0)
        .limit(2)
        .toList();

System.out.println(firstTwoEven); // [2, 4]
```

Chỉ cần lấy đủ hai số chẵn trong một pipeline tuần tự như trên. Tuy vậy, **không nên dựa vào số lần gọi callback hay log của callback** làm hợp đồng, đặc biệt khi pipeline bị tối ưu hoặc chạy song song.

Các thao tác như `sorted` cần xem xét nhiều phần tử để xác định thứ tự, nên có thể làm mất lợi ích dừng sớm của `limit` trong một số pipeline. Ví dụ tìm “hai phần tử nhỏ nhất” bằng `sorted().limit(2)` khác việc “lấy hai phần tử đầu tiên” bằng `limit(2)`.

## 9. Dòng xử lý hoàn chỉnh với Java 17: báo cáo đơn hàng

Ta viết một chương trình độc lập, từ nguồn `List<Order>` đến danh sách kết quả và số liệu tổng hợp. Dữ liệu là `record` để rõ tính giá trị; các bước dùng predicate và method reference có tên.

Chính sách minh họa:

- Chỉ tính đơn hàng có trạng thái `PAID`.
- Chỉ báo cáo những đơn có tiền hàng từ **100.000 đồng** trở lên.
- Chuyển thành đối tượng báo cáo `OrderSummary`.
- Sắp xếp số tiền **giảm dần**, rồi theo mã đơn tăng dần nếu bằng nhau.
- Tính tổng tiền của các đơn phù hợp.

```java
import java.util.Comparator;
import java.util.List;
import java.util.function.Predicate;

public class OrderStreamReport {

    enum Status { PAID, PENDING, CANCELLED }

    record Order(String id, Status status, long amountVnd) {}

    record OrderSummary(String id, long amountVnd) {}

    static final Predicate<Order> IS_PAID =
            order -> order.status() == Status.PAID;

    static final Predicate<Order> REACHES_MINIMUM =
            order -> order.amountVnd() >= 100_000;

    static OrderSummary toSummary(Order order) {
        return new OrderSummary(order.id(), order.amountVnd());
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("O-01", Status.PAID, 150_000),
                new Order("O-02", Status.PENDING, 400_000),
                new Order("O-03", Status.PAID, 80_000),
                new Order("O-04", Status.PAID, 300_000),
                new Order("O-05", Status.PAID, 150_000)
        );

        Comparator<OrderSummary> byAmountDescendingThenId =
                Comparator.comparingLong(OrderSummary::amountVnd)
                        .reversed()
                        .thenComparing(OrderSummary::id);

        List<OrderSummary> report = orders.stream()
                .filter(IS_PAID)
                .filter(REACHES_MINIMUM)
                .map(OrderStreamReport::toSummary)
                .sorted(byAmountDescendingThenId)
                .toList();

        long totalVnd = orders.stream()
                .filter(IS_PAID)
                .filter(REACHES_MINIMUM)
                .mapToLong(Order::amountVnd)
                .sum();

        System.out.println(report);
        System.out.println("Total VND = " + totalVnd);
    }
}
```

Kết quả dự kiến:

```text
[OrderSummary[id=O-04, amountVnd=300000], OrderSummary[id=O-01, amountVnd=150000], OrderSummary[id=O-05, amountVnd=150000]]
Total VND = 600000
```

### Vì sao đây là một thiết kế theo phong cách hàm?

- `IS_PAID` và `REACHES_MINIMUM` nêu tên các **điều kiện nghiệp vụ**, không tự quản lý vòng lặp.
- `toSummary` nhận một `Order` và trả `OrderSummary` mới; không chỉnh sửa đơn hàng gốc.
- `sorted` nhận một comparator tường minh; thứ tự khi bằng tiền được cố định theo mã đơn.
- `toList` tạo collection kết quả từ phép tính; bản thân `orders` không bị thay đổi.
- Mỗi mục tiêu (báo cáo và tổng tiền) có **một stream riêng**, vì stream đã tiêu thụ không dùng lại được.

Dùng `mapToLong` giúp xử lý `long` bằng `LongStream` thay vì boxing mỗi giá trị qua `Stream<Long>`. Đối với tiền, việc dùng `long` là mô hình minh họa theo đơn vị VND; sản phẩm thực tế cần quy tắc overflow, làm tròn và các bất biến tài chính. Phép `sum()` trên `long` có thể tràn số nếu tổng vượt miền biểu diễn.

Đoạn ví dụ chọn cấu trúc dễ đọc, không nhất thiết là cách tối ưu nhất nếu cần hàng chục báo cáo trên một nguồn rất lớn. Khi hiệu năng quan trọng, có thể khảo sát việc lọc một lần rồi gom các số liệu cần thiết bằng collector hoặc thiết kế tổng hợp theo yêu cầu, sau đó đo đạc cụ thể.

## 10. Stream và Collection không có quan hệ thay thế hoàn toàn

Một nhầm lẫn là nghĩ sau khi học Stream API thì không cần `List` hoặc `Set` nữa. Thực tế:

- **Collection** phù hợp để giữ dữ liệu, cho phép truy cập, tra cứu, lặp lại hoặc quản lý trạng thái tập hợp.
- **Stream** phù hợp để diễn đạt một **phép tính** trên nguồn dữ liệu.
- **Terminal operation** thường tạo lại collection nếu bên gọi cần kết quả lưu trữ để sử dụng tiếp.

Ví dụ `orders` có thể được truyền nhiều nơi như một danh sách; `orders.stream()` chỉ đại diện cho một lần tiêu thụ:

```java
List<String> paidIds = orders.stream()
        .filter(Order::paid)
        .map(Order::id)
        .toList();
```

Ở đây `Order` là một kiểu minh họa có accessor `paid()` và `id()`; nó không nhất thiết trùng với `Order` trong ví dụ Java 17 ở mục 9, nơi `paid` được biểu diễn bằng `Status`. Khi áp dụng vào dự án, hãy chọn **một mô hình dữ liệu nhất quán**.

Nếu cần tra cứu một mã nhiều lần theo khóa, một `Map` có thể phù hợp hơn việc mỗi lần lại duyệt toàn bộ stream. Nếu cần thêm/bớt phần tử theo thời gian, một collection mutable có chính sách sở hữu rõ ràng có thể thực dụng hơn. Nếu chỉ cần thực hiện một phép tổng hợp, việc tạo toàn bộ danh sách trung gian có thể không cần thiết.

## 11. Stream không nhất thiết bắt đầu từ Collection

Nguồn dữ liệu của stream có thể là:

```java
import java.util.Arrays;
import java.util.stream.IntStream;
import java.util.stream.Stream;

// Từ collection:
Stream<String> fromList = List.of("A", "B").stream();

// Từ mảng đối tượng:
Stream<String> fromArray = Arrays.stream(new String[] {"A", "B"});

// Từ danh sách giá trị trực tiếp:
Stream<Integer> fromValues = Stream.of(1, 2, 3);

// Từ một dãy số nguyên:
IntStream fromRange = IntStream.range(1, 5); // 1, 2, 3, 4
```

Một stream còn có thể được **sinh theo quy tắc**, không cần collection chứa sẵn tất cả phần tử:

```java
import java.util.List;
import java.util.stream.Stream;

List<Integer> powersOfTwo = Stream.iterate(
        1,
        n -> n <= 16,
        n -> n * 2
).toList();

System.out.println(powersOfTwo); // [1, 2, 4, 8, 16]
```

`Stream.iterate(seed, hasNext, next)` là dạng có điều kiện dừng (Java 9+). `Stream.generate(supplier)` và một số cách gọi `iterate` khác có thể tạo **stream vô hạn**. Với nguồn vô hạn, phải dùng thao tác giới hạn hoặc terminal operation phù hợp để tránh thực thi không kết thúc:

```java
List<Integer> firstFour = Stream.iterate(1, n -> n + 1)
        .limit(4)
        .toList();

System.out.println(firstFour); // [1, 2, 3, 4]
```

Một stream vô hạn kết hợp `sorted()` hoặc một thao tác cần xem hết nguồn có thể không bao giờ hoàn tất. Thiết kế pipeline phải xét **độ hữu hạn của nguồn** và **nhu cầu bộ nhớ của từng bước**.

## 12. Stateless và stateful operations: ảnh hưởng đến bộ nhớ

Không phải mọi intermediate operation đều có cùng đặc tính.

| Nhóm | Ví dụ | Đặc điểm |
| --- | --- | --- |
| **Không trạng thái** (*stateless*) | `map`, `filter` | Xử lý một phần tử có thể không cần nhớ những phần tử trước |
| **Có trạng thái** (*stateful*) | `distinct`, `sorted` | Có thể phải nhớ dữ liệu đã thấy hoặc tập hợp nhiều phần tử |
| **Giới hạn/bỏ qua** | `limit`, `skip` | Hành vi phụ thuộc vị trí/ số phần tử đã đi qua; có thể ảnh hưởng cách chạy song song |

`sorted()` thường cần bộ đệm các phần tử của đoạn stream cần sắp xếp trước khi phát kết quả đã sắp xếp. `distinct()` cần theo dõi các giá trị đã gặp để loại trùng, và với stream có thứ tự nó phải đáp ứng ràng buộc giữ lần xuất hiện đầu tiên.

Vì vậy, nói “Stream luôn tiêu thụ O(1) bộ nhớ” là sai. Một pipeline `filter → map → sum` trên nguồn hữu hạn có thể xử lý dần với ít cấu trúc tạm, nhưng `sorted().toList()` phải giữ kết quả và dữ liệu phục vụ sắp xếp. `toList` cũng phải tạo một danh sách chứa toàn bộ kết quả.

Hãy chọn các phép biến đổi dựa trên yêu cầu nghiệp vụ và dữ liệu thực tế, sau đó dùng công cụ đo đạc nếu cần tối ưu.

## 13. Tác dụng phụ: điều cần tránh khi dùng Stream

Một trong những nguyên tắc quan trọng của lập trình hàm là **ưu tiên hàm thuần** trong pipeline. Một hàm thuần với cùng đầu vào sẽ cho cùng đầu ra và không làm thay đổi trạng thái bên ngoài.

Ví dụ có tác dụng phụ dễ gây lỗi:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> output = new ArrayList<>();

List.of(1, 2, 3).stream()
        .map(n -> {
            output.add(n * 2); // Sửa trạng thái bên ngoài.
            return n;
        })
        .count();

System.out.println(output);
```

**Không được dựa vào `output` chứa `[2, 4, 6]`**. Với nguồn `List` biết kích thước và pipeline chỉ có `map`, `count()` có thể suy ra số phần tử mà không cần chạy mapper. Đây không phải cách triển khai đáng tin cậy để ghi dữ liệu.

Cách thể hiện đúng mục đích biến đổi là:

```java
List<Integer> output = List.of(1, 2, 3).stream()
        .map(n -> n * 2)
        .toList();

System.out.println(output); // [2, 4, 6]
```

Nếu mục tiêu thực sự là một **hiệu ứng** (in, lưu, gửi), hãy gọi nó một cách có chủ đích tại ranh giới thích hợp và suy xét thứ tự:

```java
List<String> messages = List.of("Ready", "Running", "Done");

// Có tác dụng phụ I/O chủ đích.
messages.forEach(System.out::println);
```

`forEach` là terminal operation có ý nghĩa hành động. Tuy nhiên, trong stream song song, `forEach` không bảo đảm thứ tự như khi duyệt tuần tự. Nếu cần thứ tự trên một stream có encounter order, có thể dùng `forEachOrdered`, song vẫn phải cân nhắc chi phí và hợp đồng I/O.

`peek` thường được dùng để hỗ trợ quan sát khi gỡ lỗi, nhưng không thích hợp để chứa nghiệp vụ quan trọng: như các thao tác trung gian khác, thời điểm và số lần callback được chạy không nên là cơ sở cho tính đúng của chương trình.

### 13.1. Không sửa nguồn trong khi pipeline đang tiêu thụ

Không nên thay đổi `ArrayList` nguồn từ trong callback của stream đang duyệt danh sách đó:

```java
List<Integer> source = new ArrayList<>(List.of(1, 2, 3));

// Nguy hiểm: thay đổi cấu trúc nguồn trong quá trình duyệt.
// source.stream().forEach(n -> source.add(n));
```

Tùy nguồn và cách thực thi, hành vi có thể dẫn đến `ConcurrentModificationException` hoặc kết quả không được bảo đảm. Thay vì biến đổi tại chỗ, hãy tạo một collection mới hoặc thực hiện cập nhật có chủ đích sau khi pipeline đã hoàn tất.

### 13.2. Biến ngoài có thể bị bắt bởi lambda

Java yêu cầu các biến cục bộ được lambda bắt giữ phải là `final` hoặc **effectively final**. Vì vậy đoạn sau không biên dịch:

```java
int sum = 0;

// Không hợp lệ: không thể gán lại biến cục bộ sum bên trong lambda.
// List.of(1, 2, 3).forEach(n -> sum += n);
```

Có thể dùng một đối tượng mutable bao ngoài để “lách” giới hạn này, nhưng cách đó khiến suy luận và song song hóa phức tạp hơn. Với phép tính tổng, dùng `mapToInt(...).sum()` hoặc `reduce` rõ nghĩa hơn.

## 14. Reduce và quy tắc kết hợp

`reduce` gom nhiều phần tử thành một kết quả:

```java
int sum = List.of(2, 3, 4).stream()
        .reduce(0, Integer::sum);

System.out.println(sum); // 9
```

Ở đây `0` là **phần tử đơn vị** của phép cộng, và phép cộng số nguyên trong miền không tràn số có **tính kết hợp**:

```text
(a + b) + c = a + (b + c)
0 + a = a + 0 = a
```

Tính kết hợp cho phép nhóm các phần tử theo nhiều cách mà vẫn giữ kết quả, đặc biệt quan trọng khi chạy song song. Phép trừ không có tính kết hợp:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Do đó dùng `(a, b) -> a - b` trong một phép reduce mong muốn chạy song song là không phù hợp nếu cần kết quả không phụ thuộc cách nhóm. Cũng không nên thay phép cộng thuần bằng lambda ghi log hoặc sửa biến đếm dùng chung.

**Tính kết hợp khác giao hoán**. Phép nối chuỗi có tính kết hợp nhưng `"a" + "b"` khác `"b" + "a"`; không được tự suy ra rằng có thể đảo thứ tự phần tử khi xử lý.

`reduce(BinaryOperator<T>)` không có giá trị khởi đầu sẽ trả `Optional<T>` vì stream có thể rỗng:

```java
var maximum = List.of(4, 9, 2).stream()
        .reduce(Integer::max);

System.out.println(maximum.orElseThrow()); // 9
```

Chọn `reduce` khi có một phép kết hợp phù hợp. Nếu muốn kết hợp vào container có thể thay đổi, `collect` với collector đúng hợp đồng thường là lựa chọn phù hợp hơn việc dùng reduce để sửa một `ArrayList` dùng chung.

## 15. Parallel Stream: có công cụ nhưng không phải mặc định

`parallelStream()` hoặc `parallel()` cho phép runtime thực thi pipeline theo hướng song song:

```java
long count = List.of(1, 2, 3, 4, 5, 6)
        .parallelStream()
        .filter(n -> n % 2 == 0)
        .count();

System.out.println(count); // 3
```

Điều này **không có nghĩa mọi callback đều chạy đúng theo thứ tự phần tử**, cũng không bảo đảm hiệu năng cao hơn. Với dữ liệu nhỏ, chi phí điều phối có thể lấn át lợi ích. Với callback có side effect hoặc trạng thái chia sẻ, khả năng sai hoặc khó dự đoán tăng lên.

Để cân nhắc song song, cần kiểm tra:

- Các hàm `map`, `filter`, `reduce` có **stateless, non-interfering** với nguồn và tránh trạng thái mutable dùng chung không?
- Phép gộp có **tính kết hợp** và identity đúng hợp đồng không?
- Có ràng buộc **encounter order** hoặc thao tác stateful như `sorted`/`distinct` gây chi phí đồng bộ không?
- Khối lượng dữ liệu và chi phí tính toán mỗi phần tử có đủ lớn để bù chi phí chia việc không?
- Hệ thống có dùng I/O, khóa, thread pool hoặc tài nguyên hạn chế khiến parallel stream không phù hợp không?

Một nguồn là `List` thường có encounter order. `forEach` trên parallel stream **không bảo đảm** giữ thứ tự đó; `forEachOrdered` có thể dùng nếu cần tuần tự hóa việc quan sát theo encounter order, nhưng có đánh đổi hiệu năng.

Trong bài này, hãy ưu tiên **pipeline tuần tự, thuần và rõ nghĩa**; chuyển sang song song khi có yêu cầu hiệu năng thực tế và đã xác minh ràng buộc đúng đắn.

## 16. Nguồn I/O và vòng đời tài nguyên

Một stream lấy từ collection không cần đóng theo kiểu “giải phóng dữ liệu danh sách” sau khi gọi `toList`. Nhưng một số stream từ I/O **nắm giữ tài nguyên** cần đóng. Ví dụ `Files.lines` trả một stream đọc từ tệp:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

public class FileLinesExample {
    public static List<String> readNonBlankLines(Path path)
            throws IOException {
        try (Stream<String> lines = Files.lines(path)) {
            return lines
                    .map(String::strip)
                    .filter(s -> !s.isEmpty())
                    .toList();
        }
    }
}
```

`try-with-resources` bảo đảm gọi `close()` khi thoát khối, kể cả khi xảy ra ngoại lệ. Terminal operation **không tự đóng mọi stream**; stream tài nguyên cần được quản lý vòng đời theo hợp đồng nguồn. Các lời gọi I/O có thể ném `IOException`, nên việc đọc tệp là **tác dụng phụ ở ranh giới** chứ không phải hàm thuần.

Một lựa chọn thực dụng là đọc dữ liệu tại tầng adapter, chuyển sang các giá trị miền bất biến rồi áp dụng pipeline thuần cho những phép tính nghiệp vụ. Với nguồn dữ liệu rất lớn, có thể xử lý trực tiếp trong phạm vi tài nguyên mở, nhưng vẫn phải kiểm soát vòng đời và lỗi I/O.

## 17. Lỗi thường gặp khi học Stream API

**“Stream là một collection kiểu mới.”** Không đúng. Stream là pipeline xử lý trên nguồn, không phải kho lưu trữ và không dùng lại như một danh sách.

**“Gọi `map` là dữ liệu đã được biến đổi ngay.”** Không đúng trong pipeline thông thường: `map` là thao tác trung gian lazy; cần terminal operation để tiêu thụ dữ liệu.

**“Stream luôn nhanh và tiết kiệm bộ nhớ hơn loop.”** Không có bảo đảm đó. `sorted`, `distinct`, `toList`, boxing và chi phí thiết lập pipeline có thể ảnh hưởng lớn; cần đo khi tối ưu.

**“Có thể chạy terminal operation hai lần trên cùng stream.”** Không. Tạo stream mới từ nguồn khi muốn tính lần thứ hai.

**“`peek` là nơi đáng tin cậy để gửi email hoặc ghi DB.”** Không. Callback trung gian có thể không chạy như số lần bạn hình dung; hãy đặt hiệu ứng tại ranh giới rõ ràng.

**“Chỉ cần dùng lambda là code thuần.”** Không. Lambda có thể đọc/ghi trạng thái mutable và thực hiện I/O. Tính thuần đến từ hành vi của hàm, không phải cú pháp.

**“`Stream.toList()` giống `Collectors.toList()` về mọi hợp đồng.”** Không. `Stream.toList()` trả list không cho sửa; `Collectors.toList()` không cam kết cụ thể về độ mutable và lớp cài đặt.

**“`parallelStream()` tự làm phép reduce đúng và chạy nhanh.”** Không. Operator phải kết hợp phù hợp, callback tránh trạng thái chia sẻ, chi phí song song phải đáng kể và thứ tự cần được xem xét.

**“Stream có thể tự hủy và xử lý lỗi bất đồng bộ.”** Java Stream API không mặc nhiên có semantics của reactive streams, async pipelines hay cơ chế hủy I/O. Những nhu cầu đó phải được thiết kế bằng công cụ phù hợp.

**“Dùng `List.copyOf` hoặc `toList` là mọi phần tử đều bất biến sâu.”** Không. List không cho sửa chỉ chặn thay đổi cấu trúc qua tham chiếu; nếu phần tử mutable, trạng thái phần tử vẫn có thể bị đổi.

## 18. Bài tập vận dụng

### Bài 1 — Tách ba thành phần pipeline

Với đoạn:

```java
List<String> result = List.of("  Java  ", "Go", "  FP ")
        .stream()
        .map(String::strip)
        .filter(s -> s.length() >= 3)
        .toList();
```

Hãy chỉ ra **source**, **intermediate operations** và **terminal operation**. Dự đoán kết quả, giải thích vì sao `List.of(...)` vẫn tồn tại độc lập với stream.

**Đáp án gợi ý:** Nguồn là `List.of(...)`; hai thao tác trung gian là `map` và `filter`; thao tác kết thúc là `toList`. Kết quả là `[Java]` vì `"FP"` và `"Go"` chỉ có 2 ký tự sau khi bỏ khoảng trắng.

### Bài 2 — Lazy và short-circuit

Dự đoán số phần tử cần được kiểm tra trong pipeline tuần tự sau, giả sử chỉ quan sát kết quả, không chèn side effect để “đếm callback”:

```java
boolean found = List.of(1, 2, 3, 4, 5)
        .stream()
        .filter(n -> n % 2 == 0)
        .anyMatch(n -> n > 2);
```

**Gợi ý:** kết quả là `true` khi gặp `4`. Với đường duyệt tuần tự thông thường, không cần xét `5`. Giải thích vì sao ứng dụng không nên dựa vào việc callback chạy đúng số lần khi thay đổi cách thực thi hoặc tối ưu.

### Bài 3 — Chọn giữa map và flatMap

Danh sách:

```java
List<List<String>> groups = List.of(
        List.of("A", "B"),
        List.of("C")
);
```

Hãy viết hai pipeline: một pipeline giữ cấu trúc `List<List<String>>`, một pipeline tạo `List<String>` là `[A, B, C]`. Dùng `map` và `flatMap` sao cho kiểu đầu ra thể hiện đúng mục đích.

**Gợi ý đáp án:**

```java
List<List<String>> nested = groups.stream()
        .map(List::copyOf)
        .toList();

List<String> flattened = groups.stream()
        .flatMap(List::stream)
        .toList();
```

### Bài 4 — Dùng lại nguồn, không dùng lại stream

Một chương trình cần vừa đếm đơn hàng vừa tìm đơn lớn nhất. Vì sao không nên giữ một biến `Stream<Order> stream = orders.stream()` rồi gọi `count` và `max` liên tiếp? Hãy đưa ra cách dùng hai stream khác nhau hoặc một collector phù hợp, và nêu đánh đổi khi số lượng dữ liệu rất lớn.

### Bài 5 — Chọn ranh giới tác dụng phụ

Cho pipeline:

```java
List<String> ids = orders.stream()
        .map(order -> {
            externalAuditService.send(order.id());
            return order.id();
        })
        .toList();
```

Tại sao việc gửi audit trong `map` dễ gây nhầm lẫn về mục đích và rủi ro khi chuyển sang parallel stream? Hãy tách **tính danh sách ID thuần** khỏi **việc gửi audit có chủ đích**, và mô tả chính sách lỗi/thứ tự cần có nếu gửi audit là bắt buộc.

### Bài 6 — Ràng buộc reduce

Phân tích hai phép gộp:

```java
BinaryOperator<Integer> sum = Integer::sum;
BinaryOperator<Integer> subtract = (a, b) -> a - b;
```

Phép nào phù hợp hơn để tính tổng trên parallel stream với identity `0`? Chứng minh bằng tính kết hợp và phần tử đơn vị. Nêu thêm giới hạn tràn số của `Integer` nếu dùng trên miền dữ liệu quá lớn.

### Bài 7 — Chọn công cụ phù hợp

Một ứng dụng cần (a) giữ danh sách sản phẩm trong bộ nhớ để tra cứu nhiều lần, (b) lọc sản phẩm đang bán để hiển thị, (c) đọc tệp CSV rất lớn từng dòng, (d) gửi email cho một triệu người dùng với retry và kiểm soát tốc độ. Hãy chọn giữa collection, Stream API, công cụ I/O và nền tảng xử lý tác vụ bất đồng bộ/điều phối phù hợp; giải thích **vì sao Stream không phải đáp án cho mọi vấn đề**.

### Câu hỏi tự kiểm tra

**Nếu gọi `orders.stream().filter(...).map(...)` mà không có terminal operation, dữ liệu đã được xử lý hết chưa?**

**Chưa.** Các thao tác trung gian thường chỉ xây dựng pipeline; phép tính trên phần tử được yêu cầu khi gọi terminal operation. Với source có tài nguyên hoặc hành vi đặc biệt, vẫn phải tôn trọng hợp đồng đánh giá nguồn và vòng đời tài nguyên, nên không suy diễn rằng mọi thứ trong chương trình đều “chưa chạy”.

## 19. Tổng kết

**Collection lưu và tổ chức dữ liệu; Stream mô tả cách xử lý dữ liệu.** Một collection có thể cung cấp nguồn cho nhiều stream độc lập; mỗi stream là một pipeline tiêu thụ một lần với những thao tác trung gian thường lazy và một thao tác kết thúc tạo kết quả.

Khi áp dụng Stream API theo tư duy lập trình hàm, hãy ưu tiên lambda thuần, dữ liệu bất biến khi có thể và hợp thành những bước có tên nghiệp vụ rõ ràng. Hiểu lazy evaluation, vòng đời stream, short-circuit, các phép toán có trạng thái, tính kết hợp của reduce và ảnh hưởng của tác dụng phụ sẽ giúp bạn chọn **đúng lúc dùng Stream** — thay vì dùng Stream chỉ để thay hình thức của vòng lặp.
