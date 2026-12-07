# groupingBy và bộ thu thập phía sau (downstream collector)

Trong Java Stream API, `Collectors.groupingBy` giúp chia các phần tử thành nhiều nhóm theo một **khóa phân loại** (*classifier*). Nhưng trong hệ thống thực tế, “nhóm dữ liệu” thường chưa phải kết quả cuối cùng: ta còn muốn **đếm phần tử**, **tính tổng doanh thu**, **lấy danh sách mã**, **chọn phần tử lớn nhất** hoặc **tạo báo cáo riêng cho mỗi nhóm**. Đó là vai trò của **downstream collector** — bộ thu thập được chạy trên các phần tử của **từng nhóm**.

Bài này thuộc chương **Collector** của module **`FUNCTIONAL_PROGRAMMING`**. Ta sẽ liên hệ `groupingBy` với hàm bậc cao, phép hợp thành, dữ liệu bất biến, tính thuần của callback và những đánh đổi khi chuyển từ vòng lặp cập nhật `Map` sang cách khai báo phép tổng hợp bằng Stream.

Sau bài học, bạn có thể:

- Đọc và giải thích ba dạng chính của `Collectors.groupingBy`.
- Phân biệt **classifier** (quyết định khóa nhóm) với **downstream** (quyết định kết quả trong từng nhóm).
- Dùng `counting`, `summingLong`, `mapping`, `filtering`, `flatMapping`, `maxBy`, `collectingAndThen`, `teeing` và `groupingBy` lồng nhau.
- Hiểu khi nào lọc **trước** `groupingBy` khác với lọc **trong downstream**.
- Chọn cách kiểm soát thứ tự khóa, tính bất biến và hành vi của collector khi dùng parallel stream.
- Tránh các lỗi về khóa `null`, trạng thái dùng chung, tràn số, làm tròn và những bảo đảm mà API không cung cấp.

## 1. Bài toán: nhóm đơn hàng theo danh mục

Giả sử mỗi đơn hàng có mã, danh mục, trạng thái và số tiền. Ta muốn báo cáo theo danh mục sản phẩm.

```java
enum Status {
    PAID, PENDING, CANCELLED
}

record Order(
        String id,
        String category,
        Status status,
        long amountVnd
) {}

List<Order> orders = List.of(
        new Order("O1", "BOOK", Status.PAID,      150_000),
        new Order("O2", "BOOK", Status.PAID,      100_000),
        new Order("O3", "BOOK", Status.PENDING,    50_000),
        new Order("O4", "TECH", Status.PAID,      400_000),
        new Order("O5", "TECH", Status.CANCELLED,  20_000),
        new Order("O6", "FOOD", Status.PENDING,    80_000),
        new Order("O7", "FOOD", Status.PAID,      120_000),
        new Order("O8", "TOYS", Status.PENDING,    70_000)
);
```

Đầu tiên, chỉ cần gom các đơn có cùng danh mục:

```java
import java.util.Map;
import java.util.List;
import java.util.stream.Collectors;

Map<String, List<Order>> ordersByCategory = orders.stream()
        .collect(Collectors.groupingBy(Order::category));
```

Về mặt nội dung, kết quả chứa:

| Khóa danh mục | Danh sách đơn |
| --- | --- |
| `BOOK` | `O1, O2, O3` |
| `FOOD` | `O6, O7` |
| `TECH` | `O4, O5` |
| `TOYS` | `O8` |

**Chú ý:** bảng hiển thị khóa theo thứ tự để dễ đọc; dạng `groupingBy(classifier)` **không cam kết thứ tự duyệt các khóa của `Map`**. Đừng suy ra từ một lần in console rằng khóa luôn theo thứ tự chèn hoặc theo alphabet.

Khi cần đếm đơn thay vì giữ danh sách `Order`, không nhất thiết phải nhóm xong rồi duyệt từng danh sách. Ta chỉ cần thay **bộ thu thập bên trong mỗi nhóm**.

## 2. Mô hình tư duy: classifier ở ngoài, downstream ở trong

Có thể hình dung `groupingBy` gồm hai câu hỏi:

1. **Phần tử thuộc nhóm nào?** Do hàm classifier kiểu `Function<? super T, ? extends K>` quyết định.
2. **Các phần tử trong nhóm được gom thành gì?** Do downstream collector quyết định.

```mermaid
flowchart TD
    A["Stream<Order>"] --> B["classifier: Order::category"]
    B --> C["Nhóm BOOK"]
    B --> D["Nhóm FOOD"]
    B --> E["Nhóm TECH"]
    B --> F["Nhóm TOYS"]
    C --> G["downstream riêng cho BOOK"]
    D --> H["downstream riêng cho FOOD"]
    E --> I["downstream riêng cho TECH"]
    F --> J["downstream riêng cho TOYS"]
    G --> K["Map<Category, Result>"]
    H --> K
    I --> K
    J --> K
```

Dạng khái niệm:

```text
Stream<T>
   → classifier: T → K
   → chia phần tử theo K
   → downstream: nhiều T trong mỗi K → D
   → Map<K, D>
```

Ở đây `D` **không nhất thiết là `List<T>`**. Nó có thể là `Long`, `Set<String>`, `Optional<Order>`, một bản ghi báo cáo hoặc `Map` lồng nhau.

Ví dụ:

```java
Map<String, Long> countsByCategory = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.counting()
        ));
```

Kiểu kết quả đã chuyển từ `Map<String, List<Order>>` sang `Map<String, Long>`:

```text
BOOK → 3
FOOD → 2
TECH → 2
TOYS → 1
```

Hàm `Order::category` vẫn chỉ làm nhiệm vụ **xác định nhóm**. `Collectors.counting()` xác định **cách tổng hợp từng nhóm**. Tách hai trách nhiệm này là giá trị quan trọng của downstream collector.

## 3. Ba overload chính của groupingBy

`Collectors.groupingBy` có ba cách dùng phổ biến:

| Cách gọi | Mục đích | Kết quả |
| --- | --- | --- |
| `groupingBy(classifier)` | Nhóm vào danh sách mặc định | `Map<K, List<T>>` |
| `groupingBy(classifier, downstream)` | Chọn phép thu thập cho mỗi nhóm | `Map<K, D>` |
| `groupingBy(classifier, mapFactory, downstream)` | Chọn loại `Map` và phép thu thập | `M extends Map<K, D>` |

Ký hiệu generic rút gọn để dễ hiểu:

```java
// Dạng 1: List<T> cho mỗi nhóm.
groupingBy(Function<? super T, ? extends K> classifier)

// Dạng 2: downstream quyết định kiểu D.
groupingBy(
    Function<? super T, ? extends K> classifier,
    Collector<? super T, A, D> downstream
)

// Dạng 3: chỉ định cách tạo Map chứa các nhóm.
groupingBy(
    Function<? super T, ? extends K> classifier,
    Supplier<M> mapFactory,
    Collector<? super T, A, D> downstream
)
```

Đây là **chữ ký minh họa đã bỏ bớt các tham số generic ở cấp method**, không phải đoạn khai báo Java có thể biên dịch nguyên văn. Trong JDK, collector định nghĩa cách tạo trạng thái tích lũy, nhận phần tử, gộp trạng thái và tạo kết quả.

### 3.1. Dạng mặc định tương đương với downstream toList

Trong trường hợp thông thường:

```java
Collectors.groupingBy(Order::category)
```

về ý nghĩa tương ứng với:

```java
Collectors.groupingBy(
        Order::category,
        Collectors.toList()
)
```

Cả hai gom đơn của mỗi danh mục thành danh sách. Nhưng **`Collectors.toList()` không cam kết lớp cụ thể, độ mutable hoặc thread-safety của list kết quả**. Không nên dựa vào việc một JDK cụ thể trả `ArrayList` để lập hợp đồng nghiệp vụ.

### 3.2. Chọn thứ tự duyệt khóa bằng mapFactory

Nếu báo cáo cần khóa danh mục theo alphabet:

```java
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

Map<String, Long> sortedCounts = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                TreeMap::new,
                Collectors.counting()
        ));

System.out.println(sortedCounts);
// {BOOK=3, FOOD=2, TECH=2, TOYS=1}
```

`TreeMap::new` chỉ định cấu trúc map có thứ tự theo khóa. Nếu muốn **thứ tự chèn khóa** trong quá trình thu thập tuần tự, có thể cân nhắc `LinkedHashMap::new`; nhưng thứ tự khóa lần đầu được gặp không nhất thiết là một quy tắc nghiệp vụ ổn định nếu nguồn hoặc cách xử lý thay đổi. Khi thứ tự quan trọng, hãy xác định tiêu chí một cách rõ ràng.

`mapFactory` chỉ quyết định **loại cấu trúc map**. Nó không tự bảo đảm các phần tử trong mỗi nhóm được sắp theo một thuộc tính; muốn làm điều đó, downstream hoặc bước xử lý tiếp theo phải quy định cách sắp xếp.

## 4. counting: đếm phần tử trong từng nhóm

`counting()` là một downstream đơn giản:

```java
Map<String, Long> numberOfOrders = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.counting()
        ));

System.out.println(numberOfOrders.get("BOOK")); // 3
System.out.println(numberOfOrders.get("TOYS")); // 1
```

Phân biệt:

- `orders.stream().count()` đếm **toàn bộ Stream**, trả một `long`.
- `groupingBy(Order::category, counting())` đếm **trong từng nhóm**, trả `Map<String, Long>`.

`Long` xuất hiện vì `counting()` trả giá trị tổng hợp kiểu `Long` (được boxing từ `long`).

Không nên diễn đạt yêu cầu “số đơn theo danh mục” bằng cách tạo các danh sách rồi gọi `size()` cho từng danh sách nếu ngay từ đầu chỉ cần số lượng. Dùng `counting` giúp hợp đồng đầu ra thể hiện ý định rõ hơn và tránh giữ toàn bộ tham chiếu phần tử trong các list nhóm.

## 5. summingLong và các collector thống kê

Cần tính tổng số tiền trong từng danh mục:

```java
Map<String, Long> totalAmountByCategory = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.summingLong(Order::amountVnd)
        ));
```

Tổng **mọi trạng thái**:

| Danh mục | Tổng tiền của mọi đơn (VND) |
| --- | ---: |
| BOOK | 300.000 |
| FOOD | 200.000 |
| TECH | 420.000 |
| TOYS | 70.000 |

Lưu ý đây là **tổng giá trị dữ liệu đơn hàng**, không phải **doanh thu đã thu**. Nếu chỉ trạng thái `PAID` mới tính doanh thu, cần thêm điều kiện lọc phù hợp.

Ngoài `summingLong`, còn có:

```java
import java.util.LongSummaryStatistics;

Map<String, LongSummaryStatistics> stats = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.summarizingLong(Order::amountVnd)
        ));

LongSummaryStatistics bookStats = stats.get("BOOK");

System.out.println(bookStats.getCount()); // 3
System.out.println(bookStats.getSum());   // 300000
System.out.println(bookStats.getMin());   // 50000
System.out.println(bookStats.getMax());   // 150000
```

`summarizingLong` gom `count`, `sum`, `min`, `max`, `average`. Đối tượng `LongSummaryStatistics` có trạng thái tích lũy, nên không phải bản ghi bất biến sâu. Nếu API cần công bố một snapshot bất biến, hãy chuyển kết quả thành một kiểu giá trị của miền nghiệp vụ.

**Giới hạn:** `summingLong` và thống kê dùng kiểu `long`; tổng có thể tràn số nếu miền dữ liệu vượt giới hạn biểu diễn. Với tiền, lãi suất hoặc thuế phức tạp, cần định nghĩa đơn vị và cách làm tròn, có thể dùng `BigDecimal` và collector phù hợp thay vì mặc định dùng `double`.

## 6. mapping: đổi kiểu phần tử bên trong từng nhóm

Giả sử ta không muốn lưu cả `Order` mà chỉ cần danh sách **mã đơn hàng** cho từng danh mục.

```java
Map<String, List<String>> idsByCategory = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.mapping(
                        Order::id,
                        Collectors.toList()
                )
        ));
```

Đọc từ ngoài vào trong:

1. `Order::category` phân loại `Order` thành danh mục.
2. Trong mỗi danh mục, `Order::id` chuyển một `Order` thành `String`.
3. `toList()` thu các `String` của danh mục thành danh sách.

Giá trị tương đương theo ý nghĩa:

```text
BOOK → [O1, O2, O3]
FOOD → [O6, O7]
TECH → [O4, O5]
TOYS → [O8]
```

Một biến thể lấy mã không trùng:

```java
import java.util.Set;

Map<String, Set<String>> distinctIds = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.mapping(
                        Order::id,
                        Collectors.toSet()
                )
        ));
```

`toSet()` không cam kết thứ tự duyệt hoặc lớp cài đặt cụ thể. Nếu cần giữ encounter order trong một pipeline tuần tự có thứ tự, có thể chọn `toCollection(LinkedHashSet::new)`; nếu cần danh sách đầu ra theo thứ tự nghiệp vụ, hãy sắp xếp theo tiêu chí cần thiết thay vì dựa vào thứ tự của `Set`.

**Cần phân biệt `Stream.map` và downstream `mapping`:**

```java
// map ở ngoài: đổi cả Stream trước khi phân nhóm.
// Sau bước này đã mất category nếu chỉ giữ String ID.
// orders.stream().map(Order::id).collect(groupingBy(...))

// mapping trong nhóm: classifier vẫn đọc được Order.
orders.stream().collect(
        Collectors.groupingBy(
                Order::category,
                Collectors.mapping(Order::id, Collectors.toList())
        )
);
```

Đặt `mapping` làm downstream đặc biệt hữu ích khi khóa nhóm được xác định từ dữ liệu gốc, nhưng kết quả của mỗi nhóm cần một biểu diễn **khác kiểu**.

## 7. filtering: lọc trong từng nhóm khác lọc trước khi nhóm

Đây là điểm cần hiểu kỹ.

Chúng ta cần danh sách mã đơn **đã thanh toán** theo từng danh mục.

### 7.1. Lọc trước groupingBy

```java
Map<String, List<String>> paidOnlyCategories = orders.stream()
        .filter(order -> order.status() == Status.PAID)
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.mapping(
                        Order::id,
                        Collectors.toList()
                )
        ));
```

Ở đây, phần tử không phải `PAID` bị loại **trước khi nhóm**. Danh mục `TOYS` chỉ có đơn `PENDING` nên **không xuất hiện trong map**.

### 7.2. Lọc bằng downstream filtering

```java
Map<String, List<String>> paidIdsIncludingEmptyGroups =
        orders.stream().collect(Collectors.groupingBy(
                Order::category,
                Collectors.filtering(
                        order -> order.status() == Status.PAID,
                        Collectors.mapping(
                                Order::id,
                                Collectors.toList()
                        )
                )
        ));
```

Khi đó:

| Danh mục | Mã đơn đã thanh toán |
| --- | --- |
| BOOK | `[O1, O2]` |
| FOOD | `[O7]` |
| TECH | `[O4]` |
| TOYS | `[]` |

Vì **classifier vẫn gặp O8 và tạo nhóm TOYS trước khi downstream lọc**, nhóm này còn trong map dù không có phần tử nào vượt qua `filtering`.

Sự khác biệt:

| Lọc trước khi nhóm | `filtering` trong downstream |
| --- | --- |
| Không tạo nhóm nếu mọi phần tử nhóm đó bị loại trước | Giữ nhóm đã được classifier gặp; downstream có thể trả kết quả rỗng |
| Thích hợp khi chỉ cần nhóm có phần tử phù hợp | Thích hợp khi báo cáo phải giữ mọi danh mục đã xuất hiện trong nguồn |
| Ít dữ liệu đi qua `groupingBy` hơn | Mỗi phần tử vẫn cần được phân loại trước khi lọc downstream |

**Giới hạn quan trọng:** `filtering` downstream không tự tạo nhóm cho một danh mục **hoàn toàn vắng mặt trong nguồn**. Nếu cần báo cáo luôn chứa tất cả danh mục được cấu hình trước, phải bổ sung các khóa còn thiếu sau khi thu thập hoặc thiết kế nguồn danh mục riêng.

## 8. flatMapping: trải phẳng các phần tử phụ trong từng nhóm

Mỗi sản phẩm có thể có nhiều nhãn. Ta muốn gom tất cả nhãn theo danh mục:

```java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

record Product(
        String category,
        List<String> tags
) {}

List<Product> products = List.of(
        new Product("BOOK", List.of("learning", "java")),
        new Product("BOOK", List.of("java", "beginner")),
        new Product("TECH", List.of("hardware"))
);

Map<String, Set<String>> tagsByCategory = products.stream()
        .collect(Collectors.groupingBy(
                Product::category,
                Collectors.flatMapping(
                        product -> product.tags().stream(),
                        Collectors.toSet()
                )
        ));
```

Kết quả về mặt tập hợp:

```text
BOOK → {learning, java, beginner}
TECH → {hardware}
```

Không nên hiểu thứ tự hiển thị của `Set` là một bảo đảm. `flatMapping` nhận một hàm ánh xạ **một phần tử thành một Stream con**, rồi đưa từng giá trị từ Stream con vào downstream tiếp theo.

Phân biệt hai trường hợp:

- `mapping(Product::tags, toList())` tạo `List<List<String>>` trong mỗi danh mục.
- `flatMapping(p -> p.tags().stream(), toSet())` tạo `Set<String>` không lồng lớp danh sách.

Nếu phương thức tạo Stream con mở tài nguyên I/O, cần xét vòng đời tài nguyên. Ví dụ ở trên chỉ dùng `List.stream()` nên không có tài nguyên ngoài cần đóng.

## 9. groupingBy lồng nhau: hai cấp phân loại

Đôi khi cần báo cáo **theo danh mục rồi theo trạng thái**. Đây là phép nhóm nhiều chiều:

```java
Map<String, Map<Status, Long>> byCategoryAndStatus =
        orders.stream().collect(Collectors.groupingBy(
                Order::category,
                Collectors.groupingBy(
                        Order::status,
                        Collectors.counting()
                )
        ));
```

Ví dụ một phần kết quả:

```text
BOOK → {PAID=2, PENDING=1}
FOOD → {PAID=1, PENDING=1}
TECH → {PAID=1, CANCELLED=1}
TOYS → {PENDING=1}
```

Đọc từ ngoài vào trong:

1. Bên ngoài tạo nhóm theo `category`.
2. Với từng nhóm category, downstream lại nhóm theo `status`.
3. Với từng cặp khóa (`category`, `status`), downstream trong cùng đếm số đơn.

Lưu ý **không có khóa `CANCELLED` trong nhóm BOOK** nếu không có đơn tương ứng; `groupingBy` không tự tạo nhóm cho những giá trị enum chưa từng xuất hiện.

Nếu cần mọi trạng thái đều có giá trị đếm kể cả khi bằng `0`, có thể xây một báo cáo cuối cùng từ các giá trị `Status.values()` và điền `getOrDefault` hoặc thiết kế cấu trúc kết quả thích hợp.

`groupingBy` lồng nhau làm kiểu `Map<K1, Map<K2, D>>` dài hơn nhưng diễn đạt đúng bài toán nhiều chiều. Với nhu cầu trình bày hoặc API phức tạp, có thể chuyển map lồng nhau thành một kiểu bản ghi báo cáo thay vì để mọi tầng phụ thuộc vào cấu trúc map.

## 10. maxBy/minBy: chọn phần tử đại diện cho từng nhóm

Một báo cáo muốn lấy **đơn hàng có số tiền lớn nhất** trong mỗi danh mục:

```java
import java.util.Comparator;
import java.util.Optional;

Map<String, Optional<Order>> largestOrderByCategory =
        orders.stream().collect(Collectors.groupingBy(
                Order::category,
                Collectors.maxBy(
                        Comparator.comparingLong(Order::amountVnd)
                )
        ));
```

`maxBy` trả `Optional<Order>` cho mỗi nhóm theo hợp đồng downstream. Trong trường hợp `groupingBy` mặc định, nhóm được tạo khi có phần tử, nên nhóm được gặp thường không rỗng. Nhưng **kiểu `Optional` vẫn cần được xử lý**; đặc biệt nếu kết hợp `filtering` khiến nhóm trở thành rỗng, `maxBy` có thể trả `Optional.empty()`.

Nếu hai đơn có cùng tiền, nên bổ sung tiêu chí phá hòa khi nghiệp vụ yêu cầu kết quả xác định:

```java
Comparator<Order> byAmountThenId =
        Comparator.comparingLong(Order::amountVnd)
                  .thenComparing(Order::id);

Map<String, Optional<Order>> chosen = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.maxBy(byAmountThenId)
        ));
```

`maxBy` chọn đơn theo comparator, không tự hiểu “đơn tốt nhất” là gì. Tiêu chí lựa chọn là một **quy tắc nghiệp vụ** cần được đặt tên và kiểm thử nếu có ý nghĩa quan trọng.

## 11. collectingAndThen: hoàn thiện kết quả downstream

Đôi khi kết quả của downstream cần được **chuyển đổi sau khi hoàn thành**. `collectingAndThen(downstream, finisher)` làm việc đó:

```java
Map<String, List<String>> immutableIdsByCategory =
        orders.stream().collect(Collectors.groupingBy(
                Order::category,
                Collectors.collectingAndThen(
                        Collectors.mapping(
                                Order::id,
                                Collectors.toList()
                        ),
                        List::copyOf
                )
        ));
```

Ở đây:

1. `mapping` lấy mã từ các đơn trong nhóm.
2. `toList` gom mã thành danh sách.
3. `List.copyOf` tạo danh sách **không cho phép sửa** từ kết quả của nhóm.

Những danh sách cuối là snapshot của các tham chiếu `String` bất biến; vì vậy phù hợp với cách thiết kế dữ liệu theo kiểu giá trị. `List.copyOf` không sao chép sâu những đối tượng mutable nếu thay `String` bằng kiểu khác.

**Bản thân `Map` bên ngoài vẫn chưa được bảo đảm bất biến** chỉ vì value là list không sửa được. Nếu cần snapshot toàn bộ báo cáo, có thể áp dụng `Map.copyOf(immutableIdsByCategory)` ở ranh giới bên ngoài, miễn là không cần giữ thứ tự duyệt khóa đặc biệt. `Map.copyOf` không cam kết giữ thứ tự duyệt từ `TreeMap` hoặc `LinkedHashMap`.

Ngoài ra, `List.copyOf` từ chối phần tử `null`. Trong ví dụ, mã đơn được giả định không null sau khi kiểm tra dữ liệu đầu vào.

## 12. teeing: tạo báo cáo nhiều chỉ số trong một lần thu thập

Với báo cáo nghiệp vụ, ta có thể muốn **cả số lượng đơn và doanh thu của các đơn đã thanh toán** cho từng danh mục.

Java 12+ cung cấp `Collectors.teeing` để truyền cùng dòng phần tử vào **hai downstream collector**, sau đó ghép hai kết quả bằng một hàm:

```java
record CategorySummary(
        long orderCount,
        long paidRevenueVnd
) {}
```

Sơ đồ:

```mermaid
flowchart TD
    A["Các Order của một danh mục"] --> B["teeing"]
    B --> C["counting: tất cả đơn"]
    B --> D["filtering PAID → summingLong"]
    C --> E["CategorySummary"]
    D --> E
```

Cách hợp thành:

```java
Map<String, CategorySummary> summaryByCategory =
        orders.stream().collect(Collectors.groupingBy(
                Order::category,
                Collectors.teeing(
                        Collectors.counting(),
                        Collectors.filtering(
                                order -> order.status() == Status.PAID,
                                Collectors.summingLong(Order::amountVnd)
                        ),
                        CategorySummary::new
                )
        ));
```

Dữ liệu tạo ra:

| Danh mục | Số đơn (mọi trạng thái) | Doanh thu từ đơn PAID (VND) |
| --- | ---: | ---: |
| BOOK | 3 | 250.000 |
| FOOD | 2 | 120.000 |
| TECH | 2 | 400.000 |
| TOYS | 1 | 0 |

Đặc biệt, nhóm TOYS vẫn có `orderCount = 1` dù không có đơn đã thanh toán; downstream `filtering` đưa `0` vào kết quả `summingLong` cho nhóm ấy.

`teeing` hữu ích khi cần **hai phép tổng hợp độc lập trên cùng phần tử nhóm**, rồi gom thành một đối tượng có nghĩa. Khi số chỉ số tăng nhiều, không nên lồng `teeing` vô hạn nếu cấu trúc bắt đầu khó đọc. Có thể cân nhắc collector riêng hoặc một accumulator nghiệp vụ với các bất biến, hợp đồng và kiểm thử rõ ràng.

**Lưu ý:** Trong ví dụ, tên `paidRevenueVnd` giả định trạng thái `PAID` tương ứng với doanh thu có thể ghi nhận. Quy tắc kế toán thật có thể đòi hỏi trừ hoàn tiền, thuế, phí hoặc thời điểm ghi nhận khác; phải thiết kế theo yêu cầu thực tế.

## 13. Chương trình Java 17 hoàn chỉnh

Đoạn dưới đây tổng hợp các kỹ thuật đã học bằng một chương trình độc lập. Lưu thành `GroupingByDownstreamDemo.java` và chạy trong môi trường Java 17+.

```java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class GroupingByDownstreamDemo {

    enum Status { PAID, PENDING, CANCELLED }

    record Order(
            String id,
            String category,
            Status status,
            long amountVnd
    ) {}

    record CategorySummary(
            long orderCount,
            long paidRevenueVnd
    ) {}

    static boolean isPaid(Order order) {
        return order.status() == Status.PAID;
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("O1", "BOOK", Status.PAID,      150_000),
                new Order("O2", "BOOK", Status.PAID,      100_000),
                new Order("O3", "BOOK", Status.PENDING,    50_000),
                new Order("O4", "TECH", Status.PAID,      400_000),
                new Order("O5", "TECH", Status.CANCELLED,  20_000),
                new Order("O6", "FOOD", Status.PENDING,    80_000),
                new Order("O7", "FOOD", Status.PAID,      120_000),
                new Order("O8", "TOYS", Status.PENDING,    70_000)
        );

        // 1. Đếm tất cả đơn theo từng danh mục.
        Map<String, Long> counts = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::category,
                        TreeMap::new,
                        Collectors.counting()
                ));

        // 2. Giữ mọi danh mục, nhưng chỉ gom ID đơn PAID.
        Map<String, List<String>> paidIds = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::category,
                        TreeMap::new,
                        Collectors.filtering(
                                GroupingByDownstreamDemo::isPaid,
                                Collectors.mapping(
                                        Order::id,
                                        Collectors.toList()
                                )
                        )
                ));

        // 3. Hai chỉ số cho mỗi nhóm, rồi tạo record bất biến.
        Map<String, CategorySummary> summaries = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::category,
                        TreeMap::new,
                        Collectors.teeing(
                                Collectors.counting(),
                                Collectors.filtering(
                                        GroupingByDownstreamDemo::isPaid,
                                        Collectors.summingLong(
                                                Order::amountVnd
                                        )
                                ),
                                CategorySummary::new
                        )
                ));

        System.out.println("Counts = " + counts);
        System.out.println("Paid IDs = " + paidIds);
        System.out.println("TOYS = " + summaries.get("TOYS"));
        System.out.println("BOOK = " + summaries.get("BOOK"));
    }
}
```

Đầu ra dự kiến:

```text
Counts = {BOOK=3, FOOD=2, TECH=2, TOYS=1}
Paid IDs = {BOOK=[O1, O2], FOOD=[O7], TECH=[O4], TOYS=[]}
TOYS = CategorySummary[orderCount=1, paidRevenueVnd=0]
BOOK = CategorySummary[orderCount=3, paidRevenueVnd=250000]
```

Đây là **ba phép tính độc lập** trên cùng `List<Order>`; mỗi lần gọi `orders.stream()` tạo một Stream mới. Không dùng lại một Stream đã được tiêu thụ.

Trong mã, `TreeMap::new` làm thứ tự duyệt khóa có thể dự đoán theo alphabet. Các danh sách mã ở ví dụ có nguồn tuần tự theo thứ tự `List`; nếu chuyển sang song song hoặc thay loại collector, hãy luôn dựa vào hợp đồng encounter order thích hợp thay vì dựa vào log ngẫu nhiên.

## 14. groupingBy khác partitioningBy như thế nào?

`partitioningBy(Predicate<T>, downstream)` chia dữ liệu thành **hai nhóm boolean** dựa trên điều kiện:

```java
Map<Boolean, Long> byPaymentState = orders.stream()
        .collect(Collectors.partitioningBy(
                order -> order.status() == Status.PAID,
                Collectors.counting()
        ));

System.out.println(byPaymentState.get(true));  // 4
System.out.println(byPaymentState.get(false)); // 4
```

Sự khác biệt chính:

| `groupingBy` | `partitioningBy` |
| --- | --- |
| Khóa do classifier quyết định, có thể là nhiều giá trị | Khóa có kiểu `Boolean`: `true` và `false` |
| Chỉ tạo nhóm khi có phần tử mang khóa đó | Kết quả luôn có cả hai khóa `true` và `false`, ngay cả khi một bên rỗng |
| Phù hợp phân loại theo danh mục, trạng thái, khu vực | Phù hợp chia theo một điều kiện đúng/sai |
| Có thể lồng nhiều chiều | Có thể dùng downstream để tổng hợp hai phía |

Nếu chỉ cần tách “đơn đã thanh toán” và “đơn chưa thanh toán”, `partitioningBy` diễn đạt trực tiếp mục đích. Nếu cần nhóm theo ba trạng thái `PAID`, `PENDING`, `CANCELLED`, `groupingBy(Order::status, downstream)` phù hợp hơn.

## 15. Tính thuần, mutable accumulator và parallel stream

Collector có thể dùng **trạng thái mutable nội bộ** để tích lũy dữ liệu. Điều đó không mâu thuẫn với tư duy thiết kế theo hàm nếu trạng thái được quản lý theo hợp đồng collector và không rò rỉ ra callback của người dùng. Ta nên giữ **classifier** và các hàm mapper/predicate thuần, tránh sửa nguồn hoặc trạng thái dùng chung.

Đoạn cần tránh:

```java
import java.util.HashMap;

Map<String, Long> externalCounts = new HashMap<>();

// Không an toàn khi chạy song song, còn trộn side effect vào pipeline.
orders.parallelStream().forEach(order ->
        externalCounts.merge(order.category(), 1L, Long::sum)
);
```

`HashMap` không bảo đảm an toàn khi nhiều luồng cùng ghi. Dù thay bằng `ConcurrentHashMap`, logic nghiệp vụ vẫn đang phụ thuộc vào **một biến kết quả mutable bên ngoài**, khiến khả năng hợp thành và kiểm thử khó hơn.

Cách biểu đạt mong muốn:

```java
Map<String, Long> safeCounts = orders.parallelStream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.counting()
        ));
```

Collector phối hợp cơ chế tích lũy và gộp các phần kết quả theo hợp đồng. `groupingBy` thông thường **không phải concurrent collector**: khi chạy song song, nó có thể cần gộp các map trung gian, khiến chi phí cao nếu nhiều nhóm.

Nếu bài toán phù hợp với gom nhóm song song không cần encounter order, cân nhắc:

```java
import java.util.concurrent.ConcurrentMap;

ConcurrentMap<String, Long> concurrentCounts =
        orders.parallelStream()
              .collect(Collectors.groupingByConcurrent(
                      Order::category,
                      Collectors.counting()
              ));
```

`groupingByConcurrent` là collector concurrent, unordered và trả `ConcurrentMap`. Điều đó không có nghĩa kết quả `Map` sẽ có thứ tự khóa ổn định, hay danh sách phần tử trong mỗi nhóm sẽ bảo toàn encounter order khi dùng downstream `toList`.

**Quan trọng:** Đừng tự chia sẻ một `ArrayList` hoặc `HashMap` mutable giữa callback song song rồi kỳ vọng `groupingByConcurrent` sửa lỗi giúp. Hãy dùng các collector phù hợp và tránh tác dụng phụ từ classifier/downstream mapper/predicate.

### 15.1. Không có mặc định “song song nhanh hơn”

Hiệu năng phụ thuộc số lượng phần tử, phân bố khóa, chi phí classifier, số nhóm, đặc tính downstream và chi phí gộp map. Với dữ liệu nhỏ hoặc chỉ vài nhóm đông phần tử, chi phí điều phối đồng thời có thể vượt lợi ích.

Khi cần tối ưu, hãy xác định xem có thật sự cần bảo toàn thứ tự và sự phụ thuộc tuần tự hay không, rồi **đo bằng dữ liệu đại diện**. Không bật `parallelStream` chỉ vì Stream API hỗ trợ nó.

## 16. Các ranh giới lỗi và bất biến dữ liệu

### 16.1. Classifier không được trả null

Trong triển khai chuẩn của `Collectors.groupingBy`, một khóa trả về `null` sẽ bị từ chối bằng `NullPointerException`. Đừng cho rằng vì `HashMap` cho phép khóa null thì `groupingBy` cũng phải chấp nhận.

```java
// Tránh nếu Order.category() có thể null:
// groupingBy(Order::category)
```

Nếu nghiệp vụ cho phép phân loại thiếu danh mục, cần xác định chính sách rõ:

```java
Map<String, Long> withUnknownCategory = orders.stream()
        .collect(Collectors.groupingBy(
                order -> order.category() == null
                        ? "UNKNOWN"
                        : order.category(),
                Collectors.counting()
        ));
```

Chọn `"UNKNOWN"` chỉ là ví dụ; trong ứng dụng thật phải bảo đảm giá trị này không xung đột với danh mục hợp lệ, hoặc dùng một kiểu khóa như enum/record để biểu diễn vắng mặt.

### 16.2. Downstream không tự xác thực dữ liệu

`summingLong(Order::amountVnd)` không kiểm tra số tiền âm, overflow, trạng thái thanh toán hoặc kiểu tiền. Các bất biến đó phải được bảo vệ ở ranh giới tạo dữ liệu hoặc trong phép tổng hợp có hợp đồng phù hợp.

Nếu `status`, `id` hoặc `category` đến từ JSON chưa được kiểm tra, cần parse và validate trước khi gom nhóm. `record` Java bảo đảm trường không bị gán lại sau constructor, nhưng không tự kiểm tra nghiệp vụ hoặc bất biến sâu của mọi thành phần.

### 16.3. Đừng sửa khóa nhóm trong khi thu thập

Nếu classifier đọc thuộc tính mutable mà luồng khác có thể thay đổi trong quá trình xử lý, một phần tử có thể được phân vào nhóm không như mong muốn. Hãy ưu tiên **snapshot bất biến** trước khi chạy pipeline hoặc phối hợp quyền sở hữu dữ liệu rõ ràng.

### 16.4. Nhóm rỗng và không tồn tại là hai trạng thái khác nhau

Map không chứa `"TOYS"` khác với map chứa `"TOYS" → []` hoặc `"TOYS" → 0L`. Sự khác biệt này quan trọng với báo cáo:

- Không có khóa có thể nghĩa là **nguồn chưa từng xuất hiện danh mục đó**.
- Khóa có danh sách rỗng có thể nghĩa là **danh mục đã xuất hiện nhưng không có đơn đáp ứng bộ lọc downstream**.
- Khóa có tổng `0` có thể nghĩa là **có nhóm nhưng giá trị tổng hợp bằng 0**.

Đừng dùng `getOrDefault` để che giấu ba trường hợp nếu nghiệp vụ cần phân biệt chúng.

## 17. Những lỗi thường gặp

**“groupingBy luôn trả Map<K, List<T>>.”** Chỉ overload không truyền downstream trả danh sách mặc định. Có downstream, value có thể là `Long`, `Set`, `Optional`, `Map` hoặc kiểu báo cáo.

**“mapping ở downstream và map ở đầu pipeline luôn giống nhau.”** Không hẳn. Mapper phía ngoài có thể làm mất dữ liệu cần cho classifier; downstream mapping chạy trong nhóm và giữ classifier trên phần tử gốc.

**“Lọc trước groupingBy giống filtering downstream.”** Khác nhau ở việc nhóm có toàn phần tử bị loại **biến mất** hay **còn tồn tại với kết quả rỗng**.

**“Collectors.toList() luôn trả ArrayList có thể sửa.”** API không cam kết kiểu list hay độ mutable. Nếu cần đặc tính cụ thể, hãy chọn collector hoặc finisher thể hiện rõ ý định.

**“Map mặc định luôn theo thứ tự danh mục.”** Không có bảo đảm thứ tự khóa. Dùng mapFactory như `TreeMap::new` nếu cần thứ tự khóa xác định.

**“List.copyOf trong downstream làm toàn bộ Map bất biến.”** Nó chỉ tạo list không sửa được trong mỗi value; map bên ngoài vẫn cần ranh giới bất biến riêng nếu được công bố.

**“groupingBy tự tạo đủ mọi trạng thái hoặc danh mục.”** Không. Nó chỉ tạo nhóm cho những khóa classifier gặp. Muốn các khóa mặc định, phải thêm quy tắc khởi tạo/điền dữ liệu.

**“groupingBy cho phép khóa null vì HashMap cho phép.”** Không nên giả định điều đó. Hãy chủ động xử lý khóa thiếu hoặc đầu vào không hợp lệ.

**“groupingByConcurrent tự bảo toàn thứ tự List khi song song.”** Không. Collector concurrent là unordered; chỉ dùng khi thứ tự không thuộc yêu cầu nghiệp vụ.

**“Downstream có thể ghi trực tiếp vào trạng thái ngoài khi chạy song song.”** Không nên. Hãy để collector quản lý trạng thái tích lũy, giữ callback thuần hoặc có hợp đồng đồng thời rõ ràng.

**“summingLong luôn an toàn cho số tiền.”** Không. Có thể tràn `long` và không tự xử lý quy tắc làm tròn, hoàn tiền hoặc thuế.

## 18. Bài tập vận dụng

### Bài 1 — Đọc kiểu kết quả

Cho:

```java
Map<String, Long> a = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.counting()
        ));

Map<String, List<String>> b = orders.stream()
        .collect(Collectors.groupingBy(
                Order::category,
                Collectors.mapping(Order::id, Collectors.toList())
        ));
```

Hãy giải thích vì sao hai phép `groupingBy` dùng **cùng classifier** nhưng có **hai kiểu value khác nhau**. Đề xuất tên biến thể hiện ý nghĩa của từng kết quả.

### Bài 2 — Lọc trước hay lọc sau?

Từ bộ dữ liệu đơn hàng ở đầu bài, hãy tạo:

1. Map chỉ chứa các danh mục có **ít nhất một đơn PAID**.
2. Map chứa **mọi danh mục đã xuất hiện**, mỗi value là danh sách mã đơn PAID, kể cả danh sách rỗng.

**Gợi ý đáp án:** (1) dùng `filter` của Stream trước `groupingBy`; (2) dùng `Collectors.filtering` lồng trong `groupingBy`. Danh mục `TOYS` không có trong (1) nhưng có value `[]` ở (2).

### Bài 3 — Báo cáo hai chiều

Hãy viết một collector trả `Map<String, Map<Status, Long>>` để đếm đơn theo danh mục rồi theo trạng thái. Dự đoán kết quả nhóm BOOK. Giải thích vì sao trạng thái không xuất hiện không có khóa `0` tự động.

**Gợi ý:** `groupingBy(Order::category, groupingBy(Order::status, counting()))`. BOOK có `PAID=2` và `PENDING=1`.

### Bài 4 — Chọn danh sách mã có thứ tự

Yêu cầu: trả danh sách mã đơn cho từng danh mục, **các khóa theo thứ tự alphabet** và **mã trong nhóm theo thứ tự alphabet**, bất kể thứ tự đơn nhập vào. Bạn sẽ dùng `TreeMap::new` ở đâu và sắp xếp các mã bằng cách nào? Có thể dùng `collectingAndThen(mapping(..., toList()), list -> list.stream().sorted().toList())`, hoặc thiết kế downstream với một cấu trúc sắp thứ tự phù hợp.

### Bài 5 — Tạo báo cáo bất biến

Từ `groupingBy(Order::category, mapping(Order::id, toList()))`, tạo một snapshot báo cáo mà bên gọi không thể sửa map hoặc các danh sách mã. Nêu sự khác biệt giữa `List.copyOf` cho value và `Map.copyOf` cho map ngoài. Nếu yêu cầu giữ thứ tự khóa alphabet, hãy đề xuất thêm cách đóng băng một `TreeMap` thông qua bản sao và view không cho sửa.

### Bài 6 — Chọn downstream theo nhu cầu

Bạn cần các báo cáo sau: số đơn theo danh mục, doanh thu đơn PAID, mã không trùng, đơn lớn nhất và thống kê `count/sum/min/max`. Hãy ghép đúng downstream trong `counting`, `filtering` + `summingLong`, `mapping` + `toSet`, `maxBy`, `summarizingLong`. Nêu các kiểu Java trả về tương ứng.

### Bài 7 — Kiểm tra giới hạn song song

Một nhóm đề xuất thay mọi `groupingBy` bằng `groupingByConcurrent` vì “Stream song song luôn nhanh hơn”. Hãy phân tích điều kiện có thể chấp nhận: không cần thứ tự, classifier thuần, callback không sửa trạng thái chia sẻ, dữ liệu đủ lớn và đã đo đạc. Nêu một yêu cầu nghiệp vụ mà **không nên** từ bỏ encounter order.

### Câu hỏi tự kiểm tra

**Nếu dùng `groupingBy(classifier, filtering(predicate, toList()))` và mọi phần tử của một khóa đều không thỏa predicate, khóa đó có tồn tại không?**

**Có**, nếu classifier đã gặp ít nhất một phần tử của khóa đó: downstream cho nhóm ấy tạo danh sách rỗng. Nhưng nếu khóa hoàn toàn không xuất hiện trong nguồn, `groupingBy` **không tự thêm** khóa ấy.

## 19. Tổng kết

`Collectors.groupingBy` giải quyết phần **“phân loại theo khóa nào?”**; downstream collector giải quyết phần **“tính gì từ các phần tử của mỗi nhóm?”**. Hai thành phần này có thể được hợp thành để đếm, tính tổng, chọn phần tử, biến đổi dữ liệu, lọc trong nhóm hoặc xây dựng báo cáo nhiều cấp mà không phải tự viết vòng lặp cập nhật `Map`.

Để áp dụng đúng theo tư duy lập trình hàm, hãy giữ classifier và các callback rõ nghĩa, ưu tiên dữ liệu đầu vào có bất biến, hiểu khác biệt giữa **nhóm rỗng** và **nhóm không tồn tại**, và chọn collector phù hợp với nhu cầu thứ tự, tính bất biến và hiệu năng. Downstream collector giúp diễn đạt **cấu trúc của phép tổng hợp**, còn sự đúng đắn của các chính sách nghiệp vụ và tác dụng phụ vẫn cần được thiết kế ở ranh giới thích hợp.
