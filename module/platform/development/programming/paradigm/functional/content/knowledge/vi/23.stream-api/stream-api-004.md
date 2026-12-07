# map, filter và tách hành vi biến đổi khỏi dữ liệu nguồn

Khi viết chương trình Java, ta thường phải **chọn những phần tử cần xử lý** rồi **biến chúng thành một dạng dữ liệu khác**: lọc đơn hàng đã thanh toán để xuất báo cáo, chọn sản phẩm còn bán và chuyển sang dữ liệu hiển thị, hoặc lấy các giao dịch hợp lệ để tính tổng. Cách viết mệnh lệnh thông thường đặt cả việc duyệt, điều kiện và phép biến đổi vào một vòng lặp. Cách này không sai, nhưng khi nhiều nơi cần dùng những quy tắc tương tự, dữ liệu nguồn, điều kiện lọc và hành vi biến đổi dễ bị trộn lẫn.

**Stream API** của Java cung cấp một cách diễn đạt khác:

```text
Nguồn dữ liệu
    |
    v
filter: giữ phần tử thỏa điều kiện
    |
    v
map: chuyển mỗi phần tử thành giá trị mới
    |
    v
terminal operation: tạo danh sách, tính tổng, tìm kiếm, ...
```

Điểm quan trọng không chỉ là viết ít dòng hơn. `filter` nhận một **quy tắc chọn** dưới dạng `Predicate<T>`; `map` nhận một **quy tắc biến đổi** dưới dạng `Function<T,R>`. Ta có thể định nghĩa, kiểm thử, ghép và tái sử dụng hai quy tắc đó **độc lập với nơi lưu trữ hoặc cách cung cấp các phần tử**.

Trong module **FUNCTIONAL_PROGRAMMING**, bài này thuộc chương **Stream API** và làm rõ ba ý tưởng liên quan: **hàm bậc cao** để truyền hành vi, **hàm thuần khiết** để biến đổi dữ liệu dễ suy luận và **hạn chế tác dụng phụ** để không làm hỏng nguồn dữ liệu. Tuy nhiên, dùng `map` hoặc `filter` **không tự khiến callback thuần khiết**, không đồng nghĩa xử lý song song, và cũng không thay thế kiểm tra lỗi hay tính đúng của nghiệp vụ.

Các ví dụ dùng **Java 17**; một số phương thức như `Stream.toList()` cần Java 16 trở lên. Những đoạn code được đánh dấu là ví dụ độc lập; khi đưa vào dự án, cần tổ chức chúng trong các file, package và phương thức phù hợp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc và viết pipeline `stream().filter(...).map(...).toList()`; phân biệt kiểu và vai trò của từng bước.
2. Hiểu `filter` giữ hay loại phần tử, còn `map` đổi giá trị/phần kiểu; phân biệt chúng với `forEach`, `peek` và `flatMap`.
3. Tách dữ liệu nguồn khỏi `Predicate`/`Function` và khỏi thao tác I/O, tạo quy tắc dùng lại được ở nhiều tập dữ liệu.
4. Giải thích **intermediate operation**, **terminal operation**, **đánh giá lười** (*lazy evaluation*) và khả năng dừng sớm.
5. Quyết định nên đặt `filter` trước hay sau `map` dựa trên kiểu dữ liệu và ý nghĩa nghiệp vụ, không chỉ dựa trên hình thức.
6. Phân biệt **nguồn không bị sửa** với **mọi đối tượng đều bất biến sâu**, và nhận diện callback có hiệu ứng ngoài.
7. Hiểu yêu cầu *non-interfering*, *stateless* và những giới hạn khi chạy Stream song song.
8. Xử lý phù hợp giá trị `null`, đầu vào sai, ngoại lệ trong mapper, tràn số, kết quả rỗng và phép tổng hợp.
9. Kiểm thử riêng phép lọc, phép biến đổi và pipeline hoàn chỉnh, đồng thời nhận diện đánh đổi về hiệu năng, độ rõ ràng và khả năng bảo trì.

## 1. Hai phép toán cốt lõi: `filter` chọn, `map` biến đổi

### 1.1. `filter`: giữ những phần tử thỏa điều kiện

Về mặt ý tưởng, phép `filter` có kiểu:

\[
\mathrm{filter}: \mathrm{Stream}(T)\times (T\to \mathrm{boolean})
\to \mathrm{Stream}(T).
\]

Hàm điều kiện nhận một phần tử `T`, trả `true` nếu muốn giữ lại, `false` nếu muốn loại. Vì phần tử **không được biến thành kiểu khác**, kết quả `filter` vẫn là `Stream<T>`.

```java
import java.util.List;

class FilterExample {
    public static void main(String[] args) {
        List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);

        List<Integer> even = numbers.stream()
            .filter(number -> number % 2 == 0)
            .toList();

        System.out.println(even);    // [2, 4, 6]
        System.out.println(numbers); // [1, 2, 3, 4, 5, 6]
    }
}
```

`filter` không thay đổi giá trị `2` thành một giá trị mới; nó chỉ cho phép `2` đi qua pipeline. Nếu dữ liệu nguồn chứa tham chiếu đến các đối tượng mutable, **tham chiếu được giữ lại** chứ không được sao chép sâu.

### 1.2. `map`: chuyển từng phần tử sang một kết quả

Về mặt ý tưởng:

\[
\mathrm{map}: \mathrm{Stream}(T)\times (T\to R)
\to \mathrm{Stream}(R).
\]

`map` nhận một `Function<? super T, ? extends R>`. Đầu ra `R` **có thể khác** đầu vào `T`.

```java
import java.util.List;

class MapExample {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Bình", "Chi");

        List<Integer> lengths = names.stream()
            .map(String::length)
            .toList();

        System.out.println(lengths); // [2, 4, 3]
        System.out.println(names);   // [An, Bình, Chi]
    }
}
```

Đầu vào là `Stream<String>`, sau `map(String::length)` thành `Stream<Integer>`, cuối cùng `toList()` tạo `List<Integer>`.

Nếu `map` trả về cùng kiểu, nó vẫn là phép `map`:

```java
List<String> normalized = names.stream()
    .map(String::strip)
    .toList();
```

`map` không có nghĩa “phải đổi loại kiểu”; nó có nghĩa **áp dụng một hàm cho mỗi phần tử được xử lý và đưa kết quả vào luồng mới**.

### 1.3. Phân biệt nhanh

| Tiêu chí | `filter` | `map` |
| --- | --- | --- |
| Hàm nhận vào | `Predicate<T>` | `Function<T,R>` |
| Hàm trả về | `boolean` | Giá trị `R` |
| Kiểu luồng kết quả | `Stream<T>` | `Stream<R>` |
| Công việc | Chọn/loại phần tử | Biến đổi giá trị |
| Số phần tử với luồng hữu hạn | Có thể ít hơn | Một kết quả cho mỗi phần tử thực sự đi qua phép `map` |
| Ví dụ | Chỉ lấy người đủ 18 tuổi | Chuyển `Person` thành `PersonView` |

Phát biểu về số phần tử ở hàng `map` mô tả phép biến đổi **khi các phần tử được đánh giá**. Vì Stream thường lười và terminal có thể dừng sớm hoặc tối ưu bỏ qua việc duyệt, không nên suy rằng mapper luôn được gọi đúng số lần bằng số phần tử nguồn.

## 2. Nguồn dữ liệu, hành vi và kết quả là ba vai trò khác nhau

Stream pipeline có thể được nhìn qua ba trách nhiệm:

1. **Nguồn** (*source*): tập phần tử ban đầu, ví dụ `List`, mảng, `Files.lines` hoặc một nguồn do thư viện cung cấp.
2. **Hành vi** (*behavior*): các quy tắc `Predicate` và `Function`, chẳng hạn “đơn đã thanh toán” hoặc “tạo bản tóm tắt”.
3. **Kết quả** (*result*): danh sách, số tổng hợp, giá trị tùy chọn hoặc hiệu ứng được yêu cầu bởi terminal operation.

```text
              Predicate<Order>           Function<Order, OrderView>
                     |                              |
                     v                              v
List<Order> --> stream() --> filter(...) --> map(...) --> toList()
     ^                                                  |
     |                                                  v
Dữ liệu nguồn                                  List<OrderView>
```

Không cần đặt SQL, HTTP hay thao tác ghi file vào trong `Predicate`/`Function`. Một lớp ngoài có thể **đọc dữ liệu trước**, truyền dữ liệu đã có cho pipeline thuần khiết, rồi **ghi kết quả sau**:

```text
Repository.loadOrders()     <-- I/O
         |
         v
      List<Order>
         |
         v
OrderRules.selectAndMap()   <-- biến đổi bằng dữ liệu đã có
         |
         v
    List<OrderView>
         |
         v
Repository.saveReport()     <-- I/O
```

Đây là một ứng dụng nhỏ của **functional core / imperative shell**: giữ phần quyết định và chuyển đổi ở lõi, còn lớp điều phối chịu trách nhiệm tác dụng phụ. Việc áp dụng Stream không bắt buộc phải có cả một framework kiến trúc; điều quan trọng là **ranh giới dữ liệu và hiệu ứng rõ ràng**.

## 3. Ví dụ chạy được: chọn đơn hàng rồi tạo dòng báo cáo

Giả sử dữ liệu nguồn đã được kiểm tra tại biên nhận dữ liệu: đơn giá không âm, số lượng dương, mã và tên người mua không rỗng. Ta muốn tạo báo cáo từ **đơn đã thanh toán, chưa hủy**; chỉ những đơn ấy mới được tính tiền và chuyển sang dạng hiển thị.

### 3.1. Dữ liệu nguồn và dữ liệu kết quả

```java
record Order(
    String id,
    String buyer,
    long unitPriceCents,
    int quantity,
    boolean paid,
    boolean cancelled
) {}

record OrderView(
    String id,
    String buyer,
    long totalCents
) {}
```

`Order` là dữ liệu của hệ thống; `OrderView` là dữ liệu báo cáo. Chúng có mục đích khác nhau dù cùng chứa `id` và `buyer`. Vì các thành phần trong ví dụ là primitive và `String`, record này không có đối tượng component mutable cần sao chép sâu. Tuy nhiên, **`record` không tự xác thực giá trị miền**; ví dụ cố ý giả định dữ liệu đầu vào đã được kiểm tra. Trong hệ thống thật, nên đặt invariant vào constructor hoặc decoder/factory phù hợp.

### 3.2. Quy tắc chọn và biến đổi được đặt tên

```java
final class OrderRules {
    private OrderRules() {}

    static boolean eligible(Order order) {
        return order.paid() && !order.cancelled();
    }

    static OrderView toView(Order order) {
        long total = Math.multiplyExact(
            order.unitPriceCents(),
            (long) order.quantity()
        );

        return new OrderView(
            order.id(),
            order.buyer().strip(),
            total
        );
    }
}
```

`eligible` là phép kiểm tra **thuần khiết**: chỉ đọc các thành phần của `order`, không thay đổi chúng. `toView` trả một record **mới** và không sửa `order`. `Math.multiplyExact` được dùng để **phát hiện tràn `long`** thay vì âm thầm tạo số tiền sai; nó có thể ném `ArithmeticException` khi tổng không còn biểu diễn được.

### 3.3. Pipeline kết hợp hai hành vi

```java
import java.util.List;

class ReportExample {
    static List<OrderView> buildReport(List<Order> orders) {
        return orders.stream()
            .filter(OrderRules::eligible)
            .map(OrderRules::toView)
            .toList();
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("O-1", " An ", 3500L, 2, true, false),
            new Order("O-2", "Bình", 2000L, 1, true, true),
            new Order("O-3", "Chi", 500L, 10, false, false),
            new Order("O-4", "Dung", 4000L, 1, true, false)
        );

        List<OrderView> report = buildReport(orders);
        report.forEach(System.out::println);

        // OrderView[id=O-1, buyer=An, totalCents=7000]
        // OrderView[id=O-4, buyer=Dung, totalCents=4000]
        System.out.println(orders.size()); // 4: nguồn không bị xóa phần tử.
    }
}
```

Để chạy ví dụ đầy đủ, đặt hai `record`, lớp `OrderRules` và `ReportExample` trong cùng package/file Java phù hợp; ở Java 17, các lớp top-level không `public` có thể cùng nằm trong một file phù hợp với quy tắc đặt tên file của lớp `public`.

Điều đáng chú ý:

- Nguồn có **4 đơn**, nhưng báo cáo có **2 dòng** vì `filter` loại đơn hủy/chưa thanh toán.
- `map` chỉ nhận các đơn đi qua `filter`, nên không cần tính `totalCents` cho hai đơn bị loại trong pipeline này.
- `toView` tạo `OrderView` mới, không ghi đè hay thay đổi `Order`.
- Nếu thay đổi nguồn dữ liệu thành `Set<Order>`, file hoặc database, các **quy tắc thuần khiết** vẫn có thể tái sử dụng khi đã có `Order` đúng hợp đồng.
- Với dữ liệu đầu vào sai, ví dụ `unitPriceCents` âm, không được coi kết quả `map` là đã xác thực; validation là một trách nhiệm cần được bảo vệ riêng.

## 4. Hành vi có thể được truyền như dữ liệu: `Predicate` và `Function`

Một lợi ích quan trọng của `map` và `filter` là chúng **nhận hàm làm tham số**. Ta không cần hard-code từng điều kiện vào một vòng lặp lớn.

```java
import java.util.List;
import java.util.function.Function;
import java.util.function.Predicate;

final class Pipeline {
    private Pipeline() {}

    static <A, B> List<B> selectAndMap(
        List<A> source,
        Predicate<? super A> condition,
        Function<? super A, ? extends B> transform
    ) {
        return source.stream()
            .filter(condition)
            .map(transform)
            .toList();
    }
}
```

Giờ có thể dùng một **quy tắc bất kỳ** với một nguồn:

```java
List<String> names = List.of("An", "", "Bình", "  ", "Chi");

List<Integer> lengths = Pipeline.selectAndMap(
    names,
    text -> !text.isBlank(),
    String::length
);

System.out.println(lengths); // [2, 4, 3]
```

Đoạn này là một ví dụ về **hàm bậc cao** (*higher-order function*): `selectAndMap` nhận hai hàm để quyết định hành vi duyệt. Dữ liệu nguồn vẫn nằm ở `source`, không bị biến thành nơi chứa quy tắc. `Predicate` và `Function` là các *functional interface* của Java, có thể truyền bằng lambda hoặc method reference.

Tuy nhiên, không nhất thiết phải tự xây một `Pipeline` tổng quát cho mọi đoạn Stream. Nếu nó chỉ bọc `source.stream().filter(...).map(...).toList()` và không thêm ý nghĩa dự án, việc dùng Stream trực tiếp có thể **dễ đọc hơn**. Chỉ tạo abstraction khi nó gom được quy tắc chung, tên miền hoặc kiểm soát hành vi thực sự cần.

### 4.1. Lưu quy tắc để dùng lại

```java
import java.util.function.Function;
import java.util.function.Predicate;

Predicate<Order> isPaid = Order::paid;
Predicate<Order> notCancelled = order -> !order.cancelled();
Predicate<Order> billable = isPaid.and(notCancelled);

Function<Order, OrderView> toView = OrderRules::toView;

List<OrderView> report = orders.stream()
    .filter(billable)
    .map(toView)
    .toList();
```

`Predicate.and` được đánh giá kiểu **short-circuit**: nếu predicate đầu trả `false`, predicate thứ hai không cần được gọi. `Predicate.or` và `negate` hỗ trợ các phép kết hợp điều kiện khác. Với các predicate thuần khiết, điều này giúp biểu diễn chính sách rõ ràng; với predicate có hiệu ứng, thứ tự và số lần gọi callback có thể trở thành vấn đề.

### 4.2. Hợp thành phép biến đổi độc lập với dữ liệu

```java
import java.util.function.Function;
import java.util.Locale;

Function<String, String> trim = String::strip;
Function<String, String> upper =
    text -> text.toUpperCase(Locale.ROOT);

Function<String, String> normalize = trim.andThen(upper);

System.out.println(normalize.apply("  java ")); // JAVA
```

`trim.andThen(upper)` có nghĩa **chạy trim trước, uppercase sau**. Ta có thể dùng `normalize` cho một giá trị, một danh sách hay một pipeline khác:

```java
List<String> normalizedNames = names.stream()
    .map(normalize)
    .toList();
```

Luật hợp thành hàm giúp tái sử dụng hành vi dễ hơn khi các hàm **thuần khiết**. Không nên mặc nhiên đảo thứ tự những hàm chuẩn hóa khác nhau; ví dụ chuẩn hóa khoảng trắng trước hay sau kiểm tra độ dài có thể thay đổi quy tắc nghiệp vụ.

## 5. Nguồn không bị sửa không đồng nghĩa mọi thứ bất biến sâu

`stream()` tạo một luồng phần tử dựa trên nguồn; `filter` và `map` tạo những **giai đoạn xử lý**. Bản thân chúng **không gọi `remove` hoặc `set` lên danh sách nguồn**.

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(
    List.of("  An ", " Bình ", " Chi  ")
);

List<String> result = source.stream()
    .map(String::strip)
    .filter(text -> text.length() >= 3)
    .toList();

System.out.println(result); // [Bình, Chi]
System.out.println(source); // [  An ,  Bình ,  Chi  ]
```

`map(String::strip)` **trả chuỗi đã biến đổi**, không sửa các `String` trong `source`. Vì `String` bất biến, đây là ví dụ rất trực quan của việc tách phép biến đổi khỏi dữ liệu gốc.

Nhưng với **đối tượng mutable**, callback vẫn có thể sửa chính đối tượng nguồn:

```java
import java.util.ArrayList;
import java.util.List;

class MutableItem {
    String label;

    MutableItem(String label) {
        this.label = label;
    }
}

List<MutableItem> source = new ArrayList<>(
    List.of(new MutableItem(" original "))
);

List<MutableItem> sameObjects = source.stream()
    .map(item -> {
        item.label = item.label.strip(); // Tác dụng phụ!
        return item;
    })
    .toList();
```

Danh sách nguồn không bị thay phần tử, nhưng **đối tượng bên trong nguồn đã bị sửa**. `sameObjects.get(0)` và `source.get(0)` trỏ tới cùng `MutableItem`. Vì thế không thể nói “dùng `map` thì dữ liệu nguồn luôn bất biến”.

### 5.1. Cách chuyển sang đối tượng kết quả mới

```java
record Item(String label) {}
record ItemView(String normalizedLabel) {}

List<Item> source = List.of(new Item(" original "));

List<ItemView> views = source.stream()
    .map(item -> new ItemView(item.label().strip()))
    .toList();
```

`ItemView` là dữ liệu mới, không cần sửa `Item`. Đây là một cách tiếp cận **dễ suy luận về đầu vào–đầu ra**, đặc biệt khi cần so sánh kết quả, caching hoặc xử lý đồng thời.

### 5.2. `Stream.toList()` không sửa nguồn, nhưng cũng có hợp đồng riêng

`Stream.toList()` (Java 16+) trả một danh sách **không cho sửa thông qua API của danh sách**:

```java
List<String> result = List.of("a", "b").stream()
    .map(String::toUpperCase)
    .toList();

// result.add("C"); // UnsupportedOperationException ở runtime.
```

Danh sách kết quả này **không bắt buộc** có cùng implementation hoặc danh tính như một `ArrayList`; không nên dựa vào class cụ thể. Và “danh sách không sửa được” **không có nghĩa** các đối tượng phần tử mutable tự biến thành immutable. Một kết quả `List<MutableItem>` vẫn có thể chứa những `MutableItem` đang thay đổi.

Nếu cần danh sách có thể sửa để dùng ở bước khác, hãy tạo nó có chủ đích:

```java
List<String> editable = new ArrayList<>(
    source.stream().map(String::strip).toList()
);
```

`Collectors.toList()` là API khác: hợp đồng của nó **không bảo đảm** loại, khả năng sửa, tính thread-safe hay serializability của danh sách kết quả. Không nên thay `toList()` bằng `collect(Collectors.toList())` chỉ dựa trên giả định rằng implementation hiện tại của một JDK trả về `ArrayList`.

## 6. Stream được xây dựng lười: `map` và `filter` chưa chắc chạy ngay

`map` và `filter` là **intermediate operations**. Chúng mô tả cách xử lý nhưng thông thường **không tự đi qua toàn bộ nguồn ngay khi gọi**. Việc thực thi xảy ra khi một **terminal operation** yêu cầu kết quả.

```java
import java.util.List;
import java.util.stream.Stream;

class LazyPipeline {
    public static void main(String[] args) {
        Stream<Integer> pipeline = List.of(1, 2, 3).stream()
            .map(number -> {
                System.out.println("mapping " + number);
                return number * 10;
            });

        System.out.println("Pipeline created");
        List<Integer> result = pipeline.toList();

        // Pipeline created
        // mapping 1
        // mapping 2
        // mapping 3
        System.out.println(result); // [10, 20, 30]
    }
}
```

`System.out.println` trong mapper chỉ dùng để **minh họa thời điểm đánh giá**, không phải mẫu pipeline có thể tái cấu trúc tùy ý. Việc kiểm soát log nghiệp vụ nên ở lớp điều phối, vì Stream có thể tối ưu hoặc dừng sớm tùy terminal operation.

### 6.1. Terminal operation quyết định mục tiêu

| Terminal operation | Mục tiêu | Kiểu kết quả điển hình |
| --- | --- | --- |
| `toList()` | Thu gom phần tử còn lại thành danh sách | `List<T>` |
| `count()` | Đếm phần tử | `long` |
| `findFirst()` | Tìm phần tử đầu theo encounter order nếu có | `Optional<T>` |
| `findAny()` | Tìm một phần tử bất kỳ | `Optional<T>` |
| `anyMatch(predicate)` | Có phần tử thỏa điều kiện không? | `boolean` |
| `allMatch(predicate)` | Mọi phần tử có thỏa không? | `boolean` |
| `reduce(...)` | Gộp phần tử thành kết quả | Tùy overload |
| `forEach(action)` | Thực hiện hành động trên từng phần tử | `void` |

Khi chỉ cần đếm đơn đã thanh toán:

```java
long paidCount = orders.stream()
    .filter(Order::paid)
    .count();
```

Ta không cần tạo một `List<Order>` trung gian để rồi gọi `size()`, trừ khi ứng dụng còn cần sử dụng danh sách đó. Tuy nhiên, không nên suy ra rằng mọi pipeline `count` luôn gọi mapper: trình triển khai có thể bỏ những giai đoạn trung gian không ảnh hưởng đến số phần tử, nếu ngữ nghĩa Stream cho phép. **Tác dụng phụ trong `map` không phải cam kết sẽ chạy**.

### 6.2. Đánh giá lười có thể dừng sớm

```java
import java.util.List;
import java.util.Optional;

Optional<Integer> firstEven = List.of(1, 3, 4, 6, 8)
    .stream()
    .filter(number -> number % 2 == 0)
    .findFirst();

System.out.println(firstEven); // Optional[4]
```

`findFirst` không cần xử lý hết mọi phần tử khi đã xác định được kết quả trong một luồng tuần tự có thứ tự. Tương tự, `anyMatch` có thể dừng ngay sau khi tìm thấy phần tử phù hợp. **Không được dựa vào mapper để gửi email hoặc ghi audit cho mọi phần tử** trong pipeline có thể dừng sớm.

### 6.3. Stream là phép xử lý một lần, không phải danh sách dùng lặp

```java
import java.util.List;
import java.util.stream.Stream;

Stream<String> stream = List.of("A", "B").stream();
System.out.println(stream.count()); // 2

// stream.toList(); // IllegalStateException: stream đã được sử dụng.
```

Một Stream nên được sử dụng **một lần** với terminal operation, không cố truy cập lại một pipeline đã hoàn tất/đóng. Muốn tính kết quả khác, tạo Stream mới từ nguồn:

```java
List<String> source = List.of("A", "B");

long count = source.stream().count();
List<String> values = source.stream().toList();
```

Nếu nguồn không thể đọc lại hoặc có I/O, phải cân nhắc chiến lược **buffer/cache** có chủ đích, không mặc nhiên xây dựng Stream nhiều lần từ một nguồn chỉ dùng được một lần.

## 7. Thứ tự `filter` và `map` ảnh hưởng kiểu, ý nghĩa và chi phí

Nhiều người học thuộc khẩu quyết “hãy filter trước map cho nhanh”. Điều đó **có thể đúng khi predicate chỉ cần dữ liệu nguồn**, nhưng không phải luật luôn áp dụng được.

### 7.1. Lọc bằng dữ liệu gốc rồi mới chuyển

```java
List<OrderView> report = orders.stream()
    .filter(OrderRules::eligible)
    .map(OrderRules::toView)
    .toList();
```

Trong pipeline này, `eligible` nhận `Order`, còn `toView` có thể cần tính tiền hoặc tạo đối tượng mới. Lọc trước giúp **không cần biến đổi những đơn bị loại**. Với điều kiện thuần khiết, đây là thứ tự tự nhiên về cả ngữ nghĩa và chi phí.

### 7.2. Có khi phải chuẩn hóa trước khi lọc

Giả sử muốn **loại tên rỗng sau khi đã bỏ khoảng trắng**:

```java
import java.util.List;

List<String> raw = List.of(" An ", "  ", "Bình");

List<String> validNames = raw.stream()
    .map(String::strip)
    .filter(text -> !text.isEmpty())
    .toList();

System.out.println(validNames); // [An, Bình]
```

Nếu chỉ dùng `filter(text -> !text.isEmpty())` **trước** `map(String::strip)`, chuỗi `"  "` có độ dài lớn hơn 0 và sẽ đi qua bộ lọc, rồi biến thành chuỗi rỗng ở kết quả. Muốn lọc trước vẫn đúng, phải viết predicate dùng **cùng quy tắc chuẩn hóa**:

```java
List<String> validNames = raw.stream()
    .filter(text -> !text.isBlank())
    .map(String::strip)
    .toList();
```

Hai phiên bản trên cho cùng kết quả với dữ liệu mẫu, nhưng không nên suy rằng `String.isBlank` và mọi phép chuẩn hóa có thể hoán đổi tùy ý trong các chính sách khác nhau. Với dữ liệu Unicode, quy tắc định dạng hoặc miền nghiệp vụ phức tạp, cần xác định rõ hành vi mong muốn.

### 7.3. Thứ tự pipeline có thể đổi kiểu của predicate

```java
List<OrderView> report = orders.stream()
    .map(OrderRules::toView)
    .filter(view -> view.totalCents() >= 10_000L)
    .toList();
```

`filter` ở đây **cần `totalCents` trên `OrderView`**. Muốn lọc trước `map`, ta phải định nghĩa một predicate khác trên `Order` tính tổng theo cùng quy tắc, đồng thời giữ hợp đồng overflow. Đó không đơn thuần là đổi vị trí hai lời gọi.

**Quy tắc đọc pipeline:** ở mỗi giai đoạn, hỏi “kiểu dữ liệu hiện tại là gì, dữ liệu nào đã được tính, và điều kiện dựa vào giá trị trước hay sau biến đổi?”. Đặc biệt khi `map` đổi kiểu, một phép `filter` trước và sau nó có thể **không dùng chung predicate**.

### 7.4. Có thể tối ưu nhưng phải bảo toàn ngữ nghĩa

Khi `filter` và `map` thuần khiết, ta thường có thể chuyển điều kiện lên trước hoặc kết hợp các mapper nếu đảm bảo **tập kết quả và thứ tự còn giống nhau**, đồng thời không thay đổi hành vi lỗi mà ứng dụng quan sát.

Nếu mapper có tác dụng phụ, ví dụ ghi log hoặc tăng bộ đếm, thì thay `map(f).filter(p)` bằng `filter(...).map(f)` có thể làm **số lần thực hiện hiệu ứng khác nhau**. Đây là một lý do quan trọng để giữ các callback Stream **stateless và non-interfering**.

## 8. Stateless và non-interfering: yêu cầu quan trọng của callback Stream

Tài liệu Java Stream nói đến hai đặc tính của nhiều callback hành vi:

- **Non-interfering:** không can thiệp vào **nguồn** Stream trong lúc pipeline đang xử lý, trừ những trường hợp đặc biệt mà nguồn được thiết kế hỗ trợ concurrent modification theo hợp đồng riêng.
- **Stateless:** kết quả callback không phụ thuộc vào **trạng thái mutable có thể thay đổi trong quá trình thực thi pipeline**.

Hai đặc tính này gắn chặt với tư duy pure function, nhưng không hoàn toàn đồng nghĩa với mọi định nghĩa lý thuyết về tính thuần khiết.

### 8.1. Predicate thuần khiết, không đổi nguồn

```java
import java.util.List;

List<Integer> source = List.of(1, 2, 3, 4, 5);
int threshold = 3;

List<Integer> high = source.stream()
    .filter(number -> number > threshold)
    .toList();
```

`threshold` là biến cục bộ `effectively final`, được lambda capture hợp lệ. Predicate không sửa nguồn và cùng đầu vào luôn cho cùng kết quả nếu giá trị cấu hình đã cố định.

### 8.2. Sai ý định: sửa chính nguồn đang duyệt

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<>(List.of("An", "Bình"));

// Phản mẫu: sửa source ngay trong quá trình Stream đang duyệt.
// names.stream().filter(name -> {
//     names.add("Chi");
//     return true;
// }).toList();
```

Việc can thiệp vào nguồn có thể dẫn đến `ConcurrentModificationException`, kết quả không xác định theo ý định hoặc vi phạm hợp đồng duyệt; không thể kỳ vọng Stream sẽ “tự quản lý” mọi dạng mutation. Cách an toàn hơn là **tạo danh sách kết quả mới**, rồi thực hiện cập nhật nguồn ở một bước riêng nếu nghiệp vụ thật sự yêu cầu.

### 8.3. Phản mẫu: predicate đọc bộ đếm mutable

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger sequence = new AtomicInteger();

List<Integer> selected = List.of(10, 20, 30, 40).stream()
    .filter(value -> sequence.incrementAndGet() % 2 == 0)
    .toList();
```

Đoạn này **biên dịch được** vì biến tham chiếu `sequence` là *effectively final*. Nhưng predicate có trạng thái và kết quả lựa chọn phụ thuộc **thứ tự/số lần đánh giá**. Nếu thay terminal operation, giới hạn số phần tử, đổi chế độ song song hoặc thêm một giai đoạn khác, hành vi có thể thay đổi theo cách người viết không dự định.

`AtomicInteger` cung cấp thao tác tăng nguyên tử cho một đối tượng, **không biến predicate thành thuần khiết hoặc stateless**. Nếu muốn chọn phần tử theo **vị trí**, hãy mô hình hóa chỉ số theo nguồn hoặc dùng vòng lặp/thuật toán thích hợp, thay vì dựa vào side effect của predicate.

### 8.4. Phân biệt capture dữ liệu và capture trạng thái biến đổi

```java
int minimum = 3;
List<Integer> a = numbers.stream()
    .filter(value -> value >= minimum)
    .toList(); // Capture cấu hình cố định.
```

So với:

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger minimum = new AtomicInteger(3);
List<Integer> b = numbers.stream()
    .filter(value -> value >= minimum.get())
    .toList(); // Đọc trạng thái mutable được capture.
```

Ở cách thứ hai, tham chiếu `minimum` vẫn *effectively final*, nhưng giá trị bên trong có thể đổi trong lúc duyệt. Chương trình cần một hợp đồng thời gian và đồng bộ rõ ràng nếu thật sự yêu cầu cấu hình thay đổi động; nếu muốn kết quả ổn định, hãy **chốt cấu hình trước khi tạo pipeline**.

## 9. `map` không phải `forEach`; `peek` không phải cơ chế nghiệp vụ

### 9.1. `map` tạo luồng giá trị mới

```java
List<String> names = List.of("An", "Bình");

List<Integer> lengths = names.stream()
    .map(String::length)
    .toList();
```

Đây là một phép tính **trả dữ liệu**, không yêu cầu ghi thay đổi ra bên ngoài.

### 9.2. `forEach` thường là ranh giới hiệu ứng

```java
names.stream()
    .forEach(System.out::println);
```

`forEach` là terminal operation, mục đích là thực hiện một `Consumer` trên các phần tử. Khi dùng để ghi log, gửi thông báo hoặc cập nhật tài nguyên, nên đặt nó ở **lớp điều phối** và nêu rõ chính sách lỗi/thứ tự. Nếu nguồn có thứ tự và cần thứ tự encounter, `forEachOrdered` có hợp đồng phù hợp hơn trong những tình huống có parallel stream, dù hiệu năng và khả năng chồng lấp có thể bị ảnh hưởng.

Đừng lạm dụng:

```java
List<String> result = new ArrayList<>();

names.stream().forEach(name -> result.add(name.strip()));
```

Với tác vụ thuần khiết “tạo danh sách đã chuẩn hóa”, viết rõ ràng hơn là:

```java
List<String> result = names.stream()
    .map(String::strip)
    .toList();
```

Trong đoạn `forEach` đầu, `result` là một accumulator mutable bên ngoài callback; nếu đổi sang `parallelStream()` và dùng `ArrayList` không đồng bộ, việc ghi song song còn có thể gây race condition.

### 9.3. `peek` chủ yếu hỗ trợ quan sát khi debug

```java
List<String> result = names.stream()
    .peek(name -> System.out.println("before: " + name))
    .map(String::strip)
    .toList();
```

`peek` là intermediate operation; nó thường hữu ích để xem phần tử đi qua một giai đoạn **khi giai đoạn ấy được thực thi**. Nhưng không được dùng `peek` như một cơ chế gửi audit/email hoặc làm thay đổi tính đúng nghiệp vụ: do tính lười, dừng sớm và tối ưu của Stream, action trong `peek` có thể **không chạy với mọi phần tử nguồn**.

**Ranh giới thực tế:** tạo dữ liệu đầu ra bằng `map`/`filter`, rồi thực hiện I/O có chủ đích với tập dữ liệu đã xác định và hợp đồng xử lý lỗi rõ ràng.

## 10. Dữ liệu sai, `null` và ngoại lệ phải được xử lý ở đúng ranh giới

### 10.1. `filter` không tự biến dữ liệu sai thành đúng

```java
List<String> raw = java.util.Arrays.asList("10", "bad", "20");

// Không thể giả định mọi phần tử đều là số:
// raw.stream().map(Integer::parseInt).toList();
// NumberFormatException khi gặp "bad".
```

Một cách giải quyết nếu hợp đồng nghiệp vụ thực sự muốn **bỏ qua các giá trị không parse được** là dùng phép kiểm tra riêng hoặc một kiểu kết quả có cấu trúc. Tuy nhiên, “bỏ qua” **không phải quyết định mặc định**: nếu mỗi dòng dữ liệu cần báo lỗi, chuyển dữ liệu sai thành sự vắng mặt sẽ làm mất thông tin.

Với nguồn JSON, CSV hoặc HTTP, bước hợp lý thường là **decode và xác thực** rồi mới chuyển vào phần lõi Stream:

```text
Raw input --> decode/validate --> List<ValidRow>
                                      |
                                      v
                             filter + map + collect
```

Đừng cố viết một `map` bắt mọi `RuntimeException` rồi trả `null`: cách đó trộn dữ liệu thiếu, sai schema, lỗi lập trình và lỗi hạ tầng.

### 10.2. Xử lý `null` phải dựa trên hợp đồng

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

List<String> possiblyNull = Arrays.asList("An", null, "Bình");

List<Integer> lengths = possiblyNull.stream()
    .filter(Objects::nonNull)
    .map(String::length)
    .toList();

System.out.println(lengths); // [2, 4]
```

`filter(Objects::nonNull)` là đúng **chỉ nếu `null` có nghĩa “không có phần tử, có thể bỏ qua”**. Nếu `null` báo lỗi dữ liệu đầu vào bắt buộc, pipeline phải trả/báo lỗi, không âm thầm loại nó.

Một chi tiết: `Stream.toList()` có thể chứa phần tử `null` nếu upstream phát ra `null`, còn `List.copyOf` từ chối `null`. Dù vậy, callback như `String::length` sẽ ném `NullPointerException` khi nhận `null`, nên hợp đồng dữ liệu cần rõ trước khi ánh xạ.

### 10.3. Lỗi từ mapper không tự được xử lý bởi Stream

```java
List<Integer> parsed = List.of("12", "abc", "30").stream()
    .map(Integer::parseInt)
    .toList(); // NumberFormatException: "abc".
```

`Stream.map` không cung cấp kênh lỗi `Result<E,R>` tự động. Nếu nghiệp vụ cần thu thập các lỗi đầu vào, hãy biểu diễn **kết quả kiểm tra** thành dữ liệu:

```java
sealed interface ParseResult
    permits ParseResult.Valid, ParseResult.Invalid {

    record Valid(int value) implements ParseResult {}
    record Invalid(String input) implements ParseResult {}
}

class NumberParser {
    static ParseResult parse(String raw) {
        if (raw == null) {
            return new ParseResult.Invalid(null);
        }

        try {
            return new ParseResult.Valid(Integer.parseInt(raw));
        } catch (NumberFormatException error) {
            return new ParseResult.Invalid(raw);
        }
    }
}
```

`NumberParser.parse` là phép biến đổi thuần theo đầu vào: nó không thực hiện I/O, và biểu diễn các trường hợp sai số dưới dạng `Invalid`. Việc dùng ngoại lệ từ API parse của JDK nằm trong thân hàm; ranh giới ngoài chỉ nhìn thấy **giá trị có kiểu**.

```java
List<ParseResult> outcomes = List.of("12", "abc", "30")
    .stream()
    .map(NumberParser::parse)
    .toList();

long errors = outcomes.stream()
    .filter(item -> item instanceof ParseResult.Invalid)
    .count();

System.out.println(errors); // 1
```

Với cách này, thông tin giá trị sai vẫn được giữ lại để báo lỗi thay vì bị xóa. Nếu muốn tạo `List<Integer>` khi **và chỉ khi tất cả giá trị hợp lệ**, cần một phép tổng hợp/traverse có chính sách fail-fast hoặc tích lũy lỗi; `filter` bỏ những phần tử sai **không tự đáp ứng** yêu cầu đó.

## 11. Bảo toàn thứ tự, dừng sớm và cách chọn terminal operation

Một nguồn có thể có **encounter order** (thứ tự gặp phần tử), ví dụ một `List`. Các phép `map` và `filter` thông thường bảo toàn thứ tự tương đối của những phần tử còn lại khi kết quả được tiêu thụ bằng terminal operation bảo toàn thứ tự. Nhưng điều đó không đồng nghĩa **mọi callback luôn chạy tuần tự theo thứ tự ấy**, đặc biệt khi thay đổi cách thực thi.

### 11.1. Kết quả của nguồn có thứ tự

```java
import java.util.List;

List<String> source = List.of("A", "B", "C", "D");

List<String> chosen = source.stream()
    .filter(value -> !value.equals("B"))
    .map(value -> value + "!")
    .toList();

System.out.println(chosen); // [A!, C!, D!]
```

Nguồn `List` có thứ tự. `filter` loại `B` nhưng không tự sắp xếp lại `A`, `C`, `D`; `map` tạo giá trị tương ứng. Nếu nguồn vốn **không có encounter order**, chẳng hạn một `HashSet`, không nên suy ra thứ tự cố định của kết quả từ `toList()`.

### 11.2. `findFirst` và `findAny` mang cam kết khác nhau

```java
import java.util.List;
import java.util.Optional;

List<Integer> numbers = List.of(5, 8, 12, 14, 17);

Optional<Integer> first = numbers.stream()
    .filter(number -> number % 2 == 0)
    .findFirst();

System.out.println(first); // Optional[8]
```

`findFirst` quan tâm đến **phần tử đầu tiên theo encounter order**, nếu có. `findAny` chỉ yêu cầu **một phần tử bất kỳ** phù hợp; khi dùng parallel stream, lựa chọn có thể thay đổi. Nếu nghiệp vụ đòi “đơn hàng cũ nhất” hoặc “ứng viên đầu tiên theo ưu tiên”, phải xác định rõ thứ tự nguồn và sử dụng phép chọn có hợp đồng phù hợp.

### 11.3. `limit` và `anyMatch` có thể giảm công việc

```java
import java.util.List;

List<Integer> firstThreeSquares = List.of(1, 2, 3, 4, 5)
    .stream()
    .map(number -> number * number)
    .limit(3)
    .toList();

System.out.println(firstThreeSquares); // [1, 4, 9]

boolean hasNegative = List.of(1, 2, -4, 8).stream()
    .anyMatch(value -> value < 0);

System.out.println(hasNegative); // true
```

Với pipeline tuần tự có thứ tự, `limit(3)` không cần yêu cầu thêm phần tử sau ba kết quả đầu; `anyMatch` có thể kết thúc khi tìm thấy `-4`. Nhưng ở một pipeline phức tạp, đặc biệt khi có `sorted`, `distinct`, xử lý song song hoặc nguồn không có thứ tự, số thao tác trung gian và chiến lược thực thi có thể khác.

**Hệ quả thiết kế:** dùng Stream để **diễn đạt giá trị cần tạo ra**, không dùng số lần chạy callback làm căn cứ thanh toán, kiểm toán hoặc gửi thông báo. Nếu cần thực hiện hiệu ứng chắc chắn với mọi mục tiêu, hãy tách thành một bước có hợp đồng rõ sau khi xác định tập kết quả.

## 12. `mapToInt`, `mapToLong` và tính tổng sau khi lọc

Trong nhiều ca sử dụng, ta muốn chuyển dữ liệu nguồn thành **số đo** rồi tổng hợp: đếm, tổng tiền, tổng số lượng hoặc thống kê.

```java
import java.util.List;

List<String> names = List.of("An", "Bình", "Chi");

int totalCharacters = names.stream()
    .filter(name -> name.length() >= 3)
    .mapToInt(String::length)
    .sum();

System.out.println(totalCharacters); // 7: Bình (4) + Chi (3).
```

`mapToInt` chuyển từ `Stream<T>` sang `IntStream`, hạn chế việc boxing/unboxing `Integer` trong các phép toán trên `int`. Java cũng có `mapToLong` và `mapToDouble` cho `long` và `double`.

### 12.1. Chọn phép tổng hợp đúng miền số

```java
long totalCents = report.stream()
    .mapToLong(OrderView::totalCents)
    .reduce(0L, Math::addExact);
```

Đoạn này dùng `Math.addExact` để phát hiện tràn `long`. Ta đang giả định các giá trị `totalCents` là **không âm và hợp lệ**, nên phép cộng có thể được gộp theo nhiều nhóm mà không xảy ra tình huống tổng trung gian vượt miền trong khi tổng cuối hợp lệ. Nếu có cả số dương và số âm rất lớn, phép cộng có kiểm tra tràn có thể phụ thuộc cách nhóm phép cộng; khi đó cần thiết kế số học và thứ tự cộng phù hợp, có thể dùng `BigInteger` hoặc `BigDecimal`.

Không nên nghĩ `LongStream.sum()` tự động thông báo mọi trường hợp tràn. Nếu hợp đồng tiền yêu cầu phát hiện overflow, hãy chọn phép tính/cấu trúc dữ liệu tương ứng.

### 12.2. Đếm khác thu gom danh sách

```java
long count = orders.stream()
    .filter(OrderRules::eligible)
    .count();

List<Order> selected = orders.stream()
    .filter(OrderRules::eligible)
    .toList();
```

Hai phép tính đều có thể trả cùng **số lượng phần tử được chọn** khi nguồn và predicate thuần khiết, nhưng mục tiêu khác nhau. Nếu chỉ cần số lượng, không cần xây dựng danh sách trung gian. Nếu còn cần duyệt kết quả nhiều lần, việc tạo danh sách có thể hợp lý.

### 12.3. `reduce` nên dùng phép kết hợp có luật phù hợp

```java
int total = List.of(2, 3, 5).stream()
    .reduce(0, Integer::sum);
```

Với cộng số nguyên trong miền không tràn, `0` là phần tử đơn vị và phép cộng có tính kết hợp. Điều này giúp phép giảm có ý nghĩa rõ ràng. Không nên dùng một phép kết hợp phụ thuộc trạng thái ngoài hoặc không phù hợp với quy luật gộp mà runtime yêu cầu, đặc biệt khi xét chạy song song.

Ví dụ không phù hợp nếu mong phép tổng hợp không phụ thuộc thứ tự:

```java
// Phép trừ không kết hợp theo luật cần cho reduce song song:
int value = List.of(10, 3, 2).stream()
    .reduce(0, (a, b) -> a - b);
```

Với `reduce`, điều kiện về **identity**, tính kết hợp và khả năng tương thích giữa accumulator/combiner (nếu có) quan trọng hơn việc callback có tên `BinaryOperator` hay không. Không nên dựa vào việc một phép giảm tình cờ cho kết quả mong muốn trên một danh sách nhỏ để suy ra có thể chạy song song an toàn.

## 13. `map` và `flatMap`: đổi phần tử hay mở rộng cấu trúc lồng nhau?

`map` biến **mỗi phần tử được duyệt** thành một giá trị `R`. Nếu mapper tự trả một danh sách, kết quả sẽ là một luồng **các danh sách**:

```java
import java.util.List;

List<List<String>> groups = List.of(
    List.of("An", "Bình"),
    List.of("Chi")
);

List<List<String>> copied = groups.stream()
    .map(group -> group)
    .toList();

System.out.println(copied);
// [[An, Bình], [Chi]]
```

Nếu mục tiêu là biến nhiều nhóm thành **một luồng các phần tử** thì dùng `flatMap`:

```java
List<String> flattened = groups.stream()
    .flatMap(List::stream)
    .toList();

System.out.println(flattened); // [An, Bình, Chi]
```

Khác biệt:

```text
map:
  Stream<List<T>> -> Stream<List<T>>
  Mỗi nhóm vẫn là một phần tử của luồng.

flatMap:
  Stream<List<T>> -> Stream<T>
  Mỗi nhóm mở ra một luồng con; các luồng con được ghép thành một luồng.
```

`flatMap` hữu ích khi một phần tử nguồn có thể sinh **0, 1 hoặc nhiều** kết quả. Ví dụ một đơn hàng có nhiều dòng hàng:

```java
import java.util.List;

record Cart(String id, List<String> skuList) {}

List<Cart> carts = List.of(
    new Cart("C-1", List.of("P1", "P2")),
    new Cart("C-2", List.of()),
    new Cart("C-3", List.of("P3"))
);

List<String> skus = carts.stream()
    .flatMap(cart -> cart.skuList().stream())
    .filter(sku -> sku.startsWith("P"))
    .toList();

System.out.println(skus); // [P1, P2, P3]
```

Ở đây `filter` vẫn chỉ **chọn**, `flatMap` mở các danh sách lồng nhau. Đừng dùng `flatMap` thay `map` khi đầu ra của phép biến đổi thật sự là **một** giá trị cho mỗi đầu vào; chọn thao tác theo mô hình dữ liệu.

### `mapMulti` là một lựa chọn khác trong Java 16+

`Stream.mapMulti` cho phép mapper phát **0 hoặc nhiều kết quả** vào một consumer mà không cần tạo Stream con riêng cho từng đầu vào:

```java
import java.util.List;

List<Integer> values = List.of("1", "skip", "2").stream()
    .<Integer>mapMulti((text, downstream) -> {
        try {
            downstream.accept(Integer.parseInt(text));
        } catch (NumberFormatException ignored) {
            // Ví dụ giả định chính sách nghiệp vụ cho phép bỏ chuỗi sai.
        }
    })
    .toList();

System.out.println(values); // [1, 2]
```

Đây chỉ là **minh họa API**, không phải khuyến nghị nuốt lỗi parse. Khi cần báo lỗi đầu vào, nên giữ thông tin `Invalid` như mục 10. `mapMulti` hữu ích ở những trường hợp cần phát nhiều kết quả và muốn tránh một số cấp phát luồng con; hãy ưu tiên tính rõ nghĩa trước khi tối ưu.

## 14. `parallelStream` không biến callback thành an toàn đồng thời

Khi dữ liệu đủ lớn và phép xử lý có tính chất phù hợp, Java có thể đánh giá Stream song song:

```java
List<OrderView> report = orders.parallelStream()
    .filter(OrderRules::eligible)
    .map(OrderRules::toView)
    .toList();
```

Với nguồn có thứ tự như `List` và terminal `toList`, **thứ tự kết quả** theo encounter order được giữ, nhưng **thứ tự và luồng chạy callback** có thể khác với pipeline tuần tự. Điều kiện quan trọng là callback không can thiệp nguồn, không phụ thuộc vào trạng thái dùng chung thay đổi theo lịch thực thi và tuân thủ hợp đồng của Stream.

### 14.1. Không gom kết quả bằng `ArrayList` dùng chung

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = List.of("A", "B", "C");
List<String> shared = new ArrayList<>();

// Sai ý định, có nguy cơ race khi chạy song song:
// source.parallelStream().forEach(shared::add);
```

`ArrayList` không hỗ trợ các lời gọi ghi `add` đồng thời không được đồng bộ một cách an toàn. Nếu mục tiêu là tạo một danh sách, dùng phép thu gom:

```java
List<String> result = source.parallelStream()
    .map(String::toLowerCase)
    .toList();
```

Runtime/Stream quản lý việc thu thập kết quả theo hợp đồng thay vì callback tự ghi vào danh sách chung.

### 14.2. Tính thuần khiết và performance là hai câu hỏi khác nhau

Một mapper thuần khiết có thể làm việc CPU rất nhẹ, ví dụ `String::length` trên mười chuỗi. Trong trường hợp ấy, chi phí điều phối song song có thể **lớn hơn lợi ích**.

| Điều kiện | Ảnh hưởng đến quyết định xử lý song song |
| --- | --- |
| Dữ liệu lớn, mỗi phép map tốn CPU đáng kể | Có thể có lợi; cần benchmark |
| Dữ liệu nhỏ, mapper rất nhanh | Overhead song song có thể làm chậm |
| Callback đọc/ghi đối tượng mutable dùng chung | Rủi ro race, visibility và hành vi không ổn định |
| Pipeline có `limit`, `findFirst` và yêu cầu thứ tự | Có thể hạn chế hiệu quả song song |
| I/O chặn lâu trong callback | Parallel Stream không tự cung cấp giới hạn tải, backpressure hay chính sách tài nguyên phù hợp |
| Source không có encounter order | Có thể không có thứ tự kết quả cố định để bảo toàn |

**Không dùng `parallelStream` chỉ vì “lập trình hàm nghĩa là song song”.** Tính độc lập về dữ liệu là điều kiện có ích để tối ưu, nhưng tốc độ phụ thuộc cách triển khai, kích thước dữ liệu, nguồn, độ nặng callback và môi trường thực thi.

### 14.3. Thứ tự hiệu ứng không giống thứ tự kết quả

```java
List<Integer> values = List.of(1, 2, 3, 4);

values.parallelStream()
    .map(value -> {
        System.out.println("mapping " + value);
        return value * 10;
    })
    .toList();
```

Danh sách thu được có thể là `[10, 20, 30, 40]` theo encounter order, nhưng log có thể xuất hiện theo **thứ tự khác**. Đừng dùng thứ tự in log của mapper như một hợp đồng đồng bộ hay kiểm toán.

## 15. Nguồn dữ liệu có I/O: tạo và đóng Stream đúng cách

Không phải mọi nguồn Stream đều là một `List` đã có trong bộ nhớ. Ví dụ `Files.lines` tạo một Stream đọc file theo nhu cầu, và Stream đó giữ **tài nguyên I/O cần đóng**.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

class FileNames {
    static List<String> nonBlankNames(Path file) throws IOException {
        try (Stream<String> lines = Files.lines(file, StandardCharsets.UTF_8)) {
            return lines
                .map(String::strip)
                .filter(text -> !text.isEmpty())
                .toList();
        }
    }
}
```

`try-with-resources` đảm bảo nguồn file được đóng sau khi terminal operation hoàn tất hoặc khi thoát do lỗi theo cơ chế Java. Một lỗi I/O lúc mở file có thể là `IOException`; lỗi trong quá trình duyệt lười có thể xuất hiện dưới dạng ngoại lệ runtime phù hợp, chẳng hạn `UncheckedIOException`. Không nên bắt mọi ngoại lệ rồi trả danh sách rỗng, bởi “file không đọc được” khác với “file rỗng”.

### 15.1. Có thể tách pure transformations khỏi nguồn file

Nếu chương trình muốn kiểm thử luật chuẩn hóa mà không cần file thật:

```java
import java.util.List;

final class NameRules {
    private NameRules() {}

    static List<String> normalizeNonBlank(List<String> source) {
        return source.stream()
            .map(String::strip)
            .filter(text -> !text.isEmpty())
            .toList();
    }
}
```

Giờ có hai lựa chọn thiết kế:

1. Đọc hết dòng từ file thành danh sách rồi gọi `NameRules.normalizeNonBlank`. Dễ tách I/O và kiểm thử nhưng dùng thêm bộ nhớ theo kích thước file.
2. Dùng các hàm riêng như `String::strip` và `String::isEmpty` trực tiếp trong Stream đọc file để xử lý lười. Tiết kiệm bộ nhớ hơn với file lớn, nhưng lớp điều phối I/O vẫn phải quản lý lifetime và lỗi.

Hai cách không mâu thuẫn. **Tách hành vi** không bắt buộc phải nạp cả nguồn vào RAM; có thể tách **hàm dùng làm callback** khỏi việc tạo và đóng Stream.

### 15.2. Chú ý quyền sở hữu nguồn

Một phương thức nhận `Stream<T>` do nơi khác tạo phải xác định **ai chịu trách nhiệm đóng Stream**, nhất là khi Stream chứa file/socket/database cursor. Với nguồn `List.stream()` thuần bộ nhớ, không có tài nguyên tương tự cần đóng, nhưng việc tái sử dụng Stream vẫn bị giới hạn một lần.

Khi thiết kế API công khai, nhận `List<T>`, `Iterable<T>`, `Supplier<Stream<T>>` hay `Stream<T>` là **lựa chọn có ý nghĩa về vòng đời và số lần đọc**. Đừng ẩn khả năng một Stream đã được dùng hoặc bị đóng trong một hàm mapper.

## 16. Thiết kế một ca sử dụng: lấy dữ liệu, biến đổi, xuất kết quả

Ta quay lại ví dụ báo cáo đơn hàng. Một giao diện dữ liệu cho lớp điều phối có thể là:

```java
import java.io.IOException;
import java.util.List;

interface OrderRepository {
    List<Order> loadOrders() throws IOException;
}

interface ReportPublisher {
    void publish(List<OrderView> rows) throws IOException;
}
```

Phần **quyết định và biến đổi** là:

```java
import java.util.List;

final class OrderReport {
    private OrderReport() {}

    static List<OrderView> selectAndMap(List<Order> orders) {
        return orders.stream()
            .filter(OrderRules::eligible)
            .map(OrderRules::toView)
            .toList();
    }
}
```

Lớp điều phối đặt I/O ở hai đầu:

```java
import java.io.IOException;
import java.util.List;

final class ReportService {
    private ReportService() {}

    static void generate(
        OrderRepository repository,
        ReportPublisher publisher
    ) throws IOException {
        List<Order> orders = repository.loadOrders();
        List<OrderView> rows = OrderReport.selectAndMap(orders);
        publisher.publish(rows);
    }
}
```

Mô hình:

```text
OrderRepository.loadOrders()
          |
          v
     List<Order>
          |
          v
OrderReport.selectAndMap()
   |      |
   |      +-- map(OrderRules::toView)
   +--------- filter(OrderRules::eligible)
          |
          v
     List<OrderView>
          |
          v
ReportPublisher.publish()
```

Điểm phân biệt:

- `OrderReport.selectAndMap` nhận **dữ liệu đã có** và tạo **danh sách kết quả**; không biết database, API, file đích.
- `ReportService.generate` biết **trình tự hiệu ứng**, nên nó có trách nhiệm phân loại và xử lý lỗi thực tế theo yêu cầu ứng dụng.
- Hai callback `eligible` và `toView` có thể kiểm thử độc lập mà không cần fake database hoặc SMTP.
- Nếu `publish` thất bại, không được suy ra “không có đơn hàng” hay “báo cáo thành công”; cần trả/truyền lỗi theo hợp đồng.
- Nếu `toView` gặp tràn số, ngoại lệ tính toán phải được phân loại phù hợp, không âm thầm làm cho `rows` thiếu mất đơn.

**Điều kiện tiên quyết:** `loadOrders` phải trả danh sách không `null` và các `Order` đã thỏa hợp đồng dữ liệu mà `OrderRules` sử dụng. Trong ứng dụng thật, ranh giới repository/decoder phải đảm bảo điều đó hoặc trả lỗi có kiểu khi dữ liệu không hợp lệ. Không nên xem pipeline là lớp xác thực cuối cùng chỉ vì nó dùng hàm thuần khiết.

### 16.1. Nếu cần nguồn dữ liệu phát trực tiếp?

Với hệ thống đọc hàng triệu bản ghi, có thể thích thiết kế theo **cursor/streaming** để không lưu toàn bộ `List<Order>` trong bộ nhớ. Khi ấy phải mô hình hóa:

- Ai sở hữu transaction, database connection và việc đóng cursor?
- Callback có chạy trong khi transaction đang mở không?
- Lỗi giữa chừng có làm báo cáo chỉ được ghi một phần không?
- Có cần xử lý theo lô (*batch*) và **idempotency** khi ghi không?
- Thứ tự đầu ra có được cam kết hay cần sắp xếp tường minh?

Tách quy tắc `Predicate<Order>` và `Function<Order,OrderView>` vẫn mang lại lợi ích, nhưng **quản lý hiệu ứng và tài nguyên** cần được thiết kế riêng, không tự xuất hiện chỉ vì dùng Stream API.

## 17. Kiểm thử riêng điều kiện lọc, mapper và pipeline

### 17.1. Kiểm thử `Predicate` thuần khiết

```java
class OrderRulesChecks {
    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static void testEligibility() {
        Order valid = new Order(
            "O-1", "An", 100L, 2, true, false
        );
        Order cancelled = new Order(
            "O-2", "Bình", 100L, 2, true, true
        );
        Order unpaid = new Order(
            "O-3", "Chi", 100L, 2, false, false
        );

        check(OrderRules.eligible(valid), "Paid active order must pass");
        check(!OrderRules.eligible(cancelled), "Cancelled order must fail");
        check(!OrderRules.eligible(unpaid), "Unpaid order must fail");
    }
}
```

Những phép kiểm tra này không cần Stream, chỉ kiểm tra **quy tắc**. Điều đó giúp tách lỗi trong predicate khỏi lỗi trong cách duyệt.

### 17.2. Kiểm thử mapper theo đầu vào–đầu ra

```java
Order input = new Order(
    "O-7", " An ", 1250L, 3, true, false
);

OrderView output = OrderRules.toView(input);

if (!output.equals(new OrderView("O-7", "An", 3750L))) {
    throw new AssertionError("Unexpected mapping result");
}

if (!input.buyer().equals(" An ")) {
    throw new AssertionError("Mapper changed source");
}
```

Đầu vào và đầu ra là record với các component primitive/`String`, nên kiểm tra `equals` theo giá trị có ý nghĩa. Mapper không sửa `input`; nếu đối tượng chứa cấu trúc mutable, test cần kiểm tra cả các tham chiếu chia sẻ tương ứng.

### 17.3. Kiểm thử pipeline hoàn chỉnh và nguồn không đổi

```java
import java.util.List;

List<Order> input = List.of(
    new Order("O-1", " An ", 100L, 2, true, false),
    new Order("O-2", "Bình", 50L, 5, false, false),
    new Order("O-3", "Chi", 20L, 1, true, false)
);

List<Order> before = List.copyOf(input);
List<OrderView> result = OrderReport.selectAndMap(input);

List<OrderView> expected = List.of(
    new OrderView("O-1", "An", 200L),
    new OrderView("O-3", "Chi", 20L)
);

if (!result.equals(expected)) {
    throw new AssertionError("Wrong report rows");
}
if (!input.equals(before)) {
    throw new AssertionError("Source changed");
}
```

Đây là phép kiểm tra **đầu vào–đầu ra** cho phần lõi. Nếu đổi nguồn `List.of` thành danh sách mutable, cũng nên kiểm tra rằng nội dung không bị sửa sau khi chạy. Với nguồn chứa phần tử mutable, một phép so sánh danh sách nông có thể **không phát hiện** biến đổi bên trong nếu `before` và `input` cùng trỏ đến đối tượng đã thay đổi; cần snapshot sâu hoặc thiết kế dữ liệu bất biến để test có ý nghĩa.

### 17.4. Ma trận kiểm thử quan trọng

| Tình huống | Kết quả cần bảo đảm |
| --- | --- |
| Nguồn rỗng | `toList()` trả danh sách rỗng, không phát sinh dữ liệu giả |
| Tất cả đơn bị hủy/chưa thanh toán | Kết quả rỗng; không gọi mapper cho phần tử bị loại trong pipeline tuần tự minh họa |
| Đơn hợp lệ đủ điều kiện | Xuất `OrderView` với tổng tiền, tên đã strip và ID đúng |
| Đầu vào sai schema hoặc có `null` | Từ chối/chuẩn hóa ở ranh giới; không âm thầm tạo báo cáo sai |
| Đơn giá hoặc số lượng làm tràn phép nhân | `Math.multiplyExact` báo tràn; lớp ngoài có chính sách xử lý lỗi |
| Mapper có tác dụng phụ | Test không nên chỉ xác nhận danh sách cuối mà bỏ qua trạng thái ngoài |
| Stream tiêu thụ hai lần | Không dùng lại stream sau terminal; tạo stream mới khi hợp đồng nguồn cho phép |
| Kết quả từ `toList()` | Danh sách không cho sửa bằng các phương thức thay đổi |
| Nguồn có thứ tự | Kiểm tra thứ tự kết quả theo hợp đồng terminal |
| Nguồn I/O bị lỗi giữa chừng | Không trả báo cáo thành công một cách sai lệch; bảo đảm đóng tài nguyên |

Trong dự án thật, dùng JUnit hoặc framework phù hợp để tổ chức unit test và integration test. Không cần kiểm tra performance bằng một test “chạy nhanh hơn trên máy tôi”; với tối ưu Stream, dùng benchmark thích hợp và workload đại diện.

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Hiểu đúng |
| --- | --- |
| “`filter` thay đổi giá trị phần tử.” | `filter` chỉ giữ/loại; kiểu phần tử giữ nguyên. |
| “`map` nhất thiết đổi kiểu `T` thành kiểu khác.” | `R` có thể bằng `T`, miễn là mapper trả một giá trị. |
| “`map` luôn được gọi đúng một lần cho mỗi phần tử nguồn.” | Tính lười, dừng sớm và tối ưu terminal có thể làm số lần gọi khác. |
| “Chỉ cần gọi `map` là dữ liệu nguồn bất biến.” | Callback vẫn có thể sửa đối tượng được tham chiếu hoặc trạng thái ngoài. |
| “`Stream.toList()` tạo một `ArrayList` có thể sửa.” | Java 16+ trả danh sách không cho sửa; không cam kết implementation cụ thể. |
| “Một danh sách không sửa được khiến phần tử bên trong bất biến sâu.” | Nếu phần tử mutable, trạng thái phần tử vẫn có thể thay đổi. |
| “`filter` trước `map` luôn đúng và nhanh nhất.” | Cần xét predicate dựa vào dữ liệu gốc hay kết quả đã biến đổi. |
| “`forEach` và `map` là hai cách viết tương đương.” | `map` tạo luồng dữ liệu mới; `forEach` là terminal operation để thực hiện action. |
| “`peek` bảo đảm action chạy cho mọi phần tử.” | Stream có thể bỏ qua action khi tối ưu hoặc dừng sớm. |
| “`AtomicInteger` giúp predicate trở thành stateless.” | Atomicity của bộ đếm không làm mất phụ thuộc trạng thái và side effect. |
| “Parallel Stream tự động nhanh hơn tuần tự.” | Overhead, dữ liệu, nguồn và mức độ độc lập quyết định hiệu năng thực. |
| “Có `parallelStream` thì callback được thực hiện đúng thứ tự nguồn.” | Có thể giữ thứ tự kết quả nhưng thời điểm/thứ tự callback không được bảo đảm như vậy. |
| “`mapToLong(...).sum()` luôn an toàn cho tổng tiền.” | Cần xét giới hạn số nguyên, overflow và đơn vị tiền. |
| “`Optional.empty` hoặc `filter` loại phần tử sai luôn là xử lý lỗi tốt.” | Chỉ phù hợp nếu hợp đồng cho phép bỏ; không được che lỗi nghiệp vụ. |
| “Nguồn Stream nào cũng không cần đóng.” | File/cursor/socket có thể giữ tài nguyên, cần quản lý vòng đời. |
| “Một Stream có thể gọi `toList()` rồi `count()`.” | Một Stream chỉ nên có một lần tiêu thụ; tạo Stream mới nếu cần. |
| “Dùng Stream là đã đạt pure function.” | Tính thuần khiết phụ thuộc callback, dữ liệu và ranh giới I/O, không phải cú pháp. |

## 19. Bài tập thực hành

### Bài 1 — chọn và biến đổi

Cho:

```java
List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);
```

Hãy tạo danh sách **bình phương các số chẵn** và dự đoán kết quả.

**Đáp án:**

```java
List<Integer> result = numbers.stream()
    .filter(number -> number % 2 == 0)
    .map(number -> number * number)
    .toList();

// [4, 16, 36]
```

`filter` giữ `2, 4, 6`, sau đó `map` bình phương từng số. Danh sách nguồn không đổi. Với dữ liệu lớn, cần xét tràn `int` nếu bình phương số vượt miền.

### Bài 2 — đọc kiểu sau từng giai đoạn

```java
List<String> words = List.of("Java", "FP", "Stream");

var result = words.stream()
    .filter(text -> text.length() >= 4)
    .map(String::length)
    .toList();
```

Hãy xác định kiểu của nguồn Stream, sau `filter`, sau `map`, của `result` và giá trị `result`.

**Đáp án:** `Stream<String>` → `Stream<String>` → `Stream<Integer>` → `List<Integer>`; giá trị là `[4, 6]`.

### Bài 3 — đảo thứ tự có làm đổi kết quả?

```java
List<String> values = List.of(" A ", "   ", "BC");
```

So sánh:

```java
List<String> a = values.stream()
    .filter(text -> !text.isEmpty())
    .map(String::strip)
    .toList();

List<String> b = values.stream()
    .map(String::strip)
    .filter(text -> !text.isEmpty())
    .toList();
```

**Đáp án:** `a` chứa `["A", "", "BC"]` còn `b` chứa `["A", "BC"]`. Điều kiện trước `map` được áp dụng trên chuỗi chưa strip, vì thế chuỗi ba dấu cách chưa rỗng.

### Bài 4 — phát hiện tác dụng phụ trong mapper

```java
List<MutableItem> items = new ArrayList<>();
List<MutableItem> mapped = items.stream()
    .map(item -> {
        item.label = item.label.strip();
        return item;
    })
    .toList();
```

**Câu hỏi:** tại sao `mapped` không bảo đảm dữ liệu nguồn được giữ nguyên?

**Đáp án:** callback sửa trực tiếp đối tượng `MutableItem` trong nguồn, rồi trả lại cùng tham chiếu. `map` không tự clone item. Có thể tạo một `record ItemView` mới cho từng item thay vì cập nhật `item.label`.

### Bài 5 — thiết kế quy tắc có thể kiểm thử độc lập

Đơn hàng có `paid`, `cancelled` và `quantity`. Hãy viết một predicate tên `eligible` chỉ nhận `Order` và trả `boolean` khi đã thanh toán, chưa hủy và số lượng dương.

**Gợi ý đáp án:**

```java
static boolean eligible(Order order) {
    return order.paid()
        && !order.cancelled()
        && order.quantity() > 0;
}
```

Hãy kiểm thử trực tiếp hàm này trước khi dùng `orders.stream().filter(OrderRules::eligible)`. Nếu `Order` đã bảo đảm `quantity > 0` từ constructor thì kiểm tra cuối có thể là quy tắc dư, nhưng phải kiểm tra thật sự có invariant đó.

### Bài 6 — đánh giá lười và dừng sớm

```java
List<Integer> values = List.of(1, 2, 3, 4, 5);

boolean found = values.stream()
    .map(value -> value * 2)
    .anyMatch(value -> value >= 6);
```

**Đáp án:** `found = true`. Với pipeline tuần tự ví dụ này, `anyMatch` có thể kết thúc khi gặp giá trị `6`, nên không cần ánh xạ mọi phần tử còn lại. Vì thế không dùng mapper để đảm bảo một tác dụng phụ xảy ra năm lần.

### Bài 7 — kết quả rỗng và lỗi dữ liệu

Một nguồn API trả danh sách đơn hàng. Hãy phân biệt hai tình huống: API trả thành công `[]` và API bị lỗi mạng. Có nên trả `List.of()` cho cả hai để pipeline `filter/map` dễ chạy?

**Đáp án:** không. `[]` sau khi tải thành công mang nghĩa không có đơn hàng; lỗi mạng nghĩa là **không xác định được danh sách thật**. Lớp I/O cần báo lỗi/trả kết quả có kiểu, không dùng nguồn rỗng để che giấu thất bại.

### Bài 8 — `map` hay `flatMap`?

Cho `List<List<String>> groups`, muốn có một danh sách `String` chứa từng phần tử của tất cả nhóm, nên dùng:

```java
groups.stream().map(List::stream).toList();
```

hay:

```java
groups.stream().flatMap(List::stream).toList();
```

**Đáp án:** `flatMap`. `map(List::stream)` tạo `List<Stream<String>>`, còn `flatMap(List::stream)` tạo `List<String>`.

### Bài 9 — nguồn song song và accumulator

```java
List<String> result = new ArrayList<>();
names.parallelStream().forEach(result::add);
```

**Câu hỏi:** có gì đáng lo? Cách đơn giản hơn để tạo danh sách mới là gì?

**Đáp án:** `ArrayList` là đối tượng mutable dùng chung; ghi đồng thời có thể gây race hoặc kết quả sai. Nếu chỉ chuyển dữ liệu, dùng `names.parallelStream().map(...).toList()` hoặc `names.stream().map(...).toList()`; chỉ chọn parallel khi có lý do và kiểm tra hiệu năng.

### Bài 10 — phép tính tổng có kiểm tra overflow

Cho `List<OrderView> report` với `totalCents` không âm. Viết phép tổng tiền cần báo lỗi khi tràn `long`.

**Gợi ý đáp án:**

```java
long total = report.stream()
    .mapToLong(OrderView::totalCents)
    .reduce(0L, Math::addExact);
```

Nên để lớp ngoài phân loại `ArithmeticException` thành lỗi tính toán phù hợp, không âm thầm dùng `0` hoặc bỏ dòng gây tràn. Nếu giá trị có thể rất lớn, cân nhắc kiểu số chính xác hơn.

### Bài 11 — xử lý tài nguyên file

Bạn dùng `Files.lines(path)` để lọc các dòng không rỗng. Vì sao phải dùng `try-with-resources` dù `filter` và `map` đều là intermediate operations?

**Đáp án:** nguồn Stream từ file giữ tài nguyên cần đóng. Terminal operation đọc dữ liệu theo nhu cầu; sau khi xong hoặc có lỗi, tài nguyên phải được đóng bằng `try-with-resources`. Việc dùng phép biến đổi kiểu hàm không tự quản lý vòng đời file thay cho người gọi.

### Bài 12 — thiết kế lại một vòng lặp

Đoạn ban đầu:

```java
List<String> output = new ArrayList<>();
for (String name : names) {
    if (name != null && !name.isBlank()) {
        output.add(name.strip().toUpperCase(java.util.Locale.ROOT));
    }
}
```

Hãy chuyển thành Stream mà vẫn giữ đúng điều kiện lọc.

**Đáp án:**

```java
List<String> output = names.stream()
    .filter(java.util.Objects::nonNull)
    .filter(name -> !name.isBlank())
    .map(String::strip)
    .map(name -> name.toUpperCase(java.util.Locale.ROOT))
    .toList();
```

**Lưu ý:** hai phiên bản chỉ có cùng ý nghĩa khi hợp đồng thực sự cho phép bỏ `null` và tên rỗng. Khác biệt thêm là danh sách từ `toList()` không cho sửa, trong khi `ArrayList` ban đầu có thể sửa; nếu bên gọi cần mutation, phải cân nhắc hợp đồng đầu ra.

## 20. Checklist khi dùng `map` và `filter` trong Java

1. **Xác định kiểu đầu vào:** mỗi phần tử là `T` nào, đã được decode/validate chưa, có thể `null` không?
2. **Xác định điều kiện chọn:** `Predicate<T>` dựa vào dữ liệu gốc hay cần giá trị đã được chuẩn hóa?
3. **Xác định kiểu đầu ra:** `Function<T,R>` tạo ra `R` nào; có nên đặt tên bằng một record/view rõ ý nghĩa?
4. **Đặt quy tắc ở hàm riêng khi có giá trị:** predicate/mapper có ý nghĩa nghiệp vụ và cần kiểm thử, tái sử dụng không?
5. **Kiểm tra thứ tự pipeline:** `filter` trước/sau `map` có đúng với kiểu dữ liệu và miền quy tắc không?
6. **Đảm bảo callback không can thiệp nguồn:** tránh thêm/xóa phần tử của collection đang được Stream xử lý.
7. **Xem xét trạng thái mutable được capture:** `effectively final` chỉ nói về liên kết biến cục bộ, không bảo đảm predicate stateless.
8. **Không dùng `map`/`peek` để thực hiện hiệu ứng bắt buộc:** callback có thể bị bỏ qua do lazy evaluation, short-circuit hoặc tối ưu.
9. **Chọn terminal operation đúng mục tiêu:** `toList` để lấy dữ liệu, `count` để đếm, `findFirst` để tìm đầu tiên, `reduce` để tổng hợp theo luật.
10. **Không tái sử dụng Stream đã tiêu thụ:** tạo stream mới từ nguồn nếu phép đọc lại được phép.
11. **Kiểm tra thứ tự kết quả và lịch thực thi:** encounter order không đồng nghĩa thứ tự gọi callback, đặc biệt với parallel stream.
12. **Đừng coi `parallelStream` là tối ưu mặc định:** đo hiệu năng, kiểm tra chi phí và các trạng thái dùng chung.
13. **Xác định chính sách lỗi:** mapper có thể ném ngoại lệ; không âm thầm chuyển dữ liệu hỏng thành nguồn rỗng/`null`.
14. **Kiểm tra số học:** nếu tính tiền hoặc số lượng lớn, xử lý overflow, độ chính xác và đơn vị đo.
15. **Bảo vệ bất biến của kết quả:** `Stream.toList()` tạo danh sách không cho sửa nhưng không làm bất biến sâu phần tử mutable.
16. **Quản lý nguồn I/O:** nếu Stream sở hữu tài nguyên như file/cursor, phải đóng tài nguyên và xử lý lỗi giữa chừng.
17. **Tách core và shell:** đọc dữ liệu ở lớp I/O, chọn/biến đổi bằng hàm không hiệu ứng nếu có thể, rồi xuất kết quả ở ranh giới.
18. **Kiểm thử độc lập:** predicate, mapper và pipeline với đầu vào rỗng, biên, dữ liệu sai, thứ tự và khả năng sửa nguồn.

**Kết luận:** `filter` giúp mô tả **phần tử nào được chọn**, `map` giúp mô tả **mỗi phần tử được biến thành gì**, còn Stream điều phối quá trình duyệt khi một terminal operation cần kết quả. Khi tách `Predicate` và `Function` khỏi dữ liệu nguồn, ta có thể **tái sử dụng, hợp thành và kiểm thử quy tắc như những giá trị**. Nhưng lợi ích lập trình hàm chỉ thực sự phát huy khi callback không can thiệp nguồn hoặc phụ thuộc trạng thái mutable khó kiểm soát, và khi lỗi, I/O, thứ tự, tài nguyên và đồng thời được đặt vào đúng ranh giới của thiết kế phần mềm.
