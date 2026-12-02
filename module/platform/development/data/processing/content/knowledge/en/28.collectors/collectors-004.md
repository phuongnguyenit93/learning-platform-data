# Nhóm bằng `groupingBy` và collector phía sau

## 1. Bài toán và mục tiêu

Trong module **DATA_PROCESSING**, pipeline dữ liệu thường bắt đầu bằng chuẩn hóa, lọc và biến đổi, sau đó **gom nhóm** để tổng hợp kết quả. Với Java Collections và Stream API, `Collectors.groupingBy(...)` giải quyết bài toán kiểu: “Với mỗi khu vực, có bao nhiêu đơn hàng?”, “Mỗi loại sản phẩm mang lại bao nhiêu doanh thu?” hoặc “Mỗi nhóm có những mã đơn nào?”.

Điểm quan trọng là **`groupingBy` quyết định phần tử thuộc nhóm nào**, còn **collector phía sau** (*downstream collector*) quyết định **mỗi nhóm tích lũy và trả về kết quả gì**. Hiểu được hai vai trò này sẽ giúp thiết kế một pipeline gọn, có kiểu dữ liệu rõ ràng và tránh việc tạo nhiều danh sách trung gian.

Sau bài học, bạn có thể:

- Giải thích vai trò của *classifier* và *downstream collector* trong `groupingBy`.
- Phân biệt `groupingBy(classifier)` với `groupingBy(classifier, downstream)` và biến thể có `mapFactory`.
- Kết hợp `counting`, `mapping`, `summingLong`, `summarizingLong`, `maxBy`, `filtering`, `flatMapping` và `groupingBy` lồng nhau.
- Chọn kết quả `Map<K, D>` phù hợp về bộ nhớ, thứ tự, tính đúng đắn và khả năng kiểm chứng.

## 2. Từ nhóm phần tử đến nhóm kết quả

Cho một luồng đơn hàng. Nếu chỉ truyền hàm phân loại, `groupingBy` mặc định gom **danh sách các phần tử** theo khóa:

```java
Map<String, List<Order>> ordersByRegion = orders.stream()
        .collect(Collectors.groupingBy(order -> order.region));
```

Nếu chỉ cần **số đơn theo khu vực**, thu thập toàn bộ `List<Order>` cho từng nhóm là không cần thiết:

```java
Map<String, Long> countByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                order -> order.region,
                Collectors.counting()
        ));
```

Trong ví dụ thứ hai:

- `order -> order.region` là **classifier**: tính khóa nhóm `String` cho mỗi đơn.
- `Collectors.counting()` là **downstream collector**: cộng số phần tử bên trong từng nhóm.
- Kết quả là `Map<String, Long>`, khác với `Map<String, List<Order>>` của ví dụ đầu.

```mermaid
flowchart LR
    A["Stream<Order>"] --> B["classifier: order.region"]
    B --> HN["Nhóm HN"]
    B --> HCM["Nhóm HCM"]
    B --> DN["Nhóm DN"]
    HN --> C1["downstream: counting()"]
    HCM --> C2["downstream: counting()"]
    DN --> C3["downstream: counting()"]
    C1 --> R["Map<String, Long>"]
    C2 --> R
    C3 --> R
```

### Ba overload cần nhớ

| Cách gọi | Ý nghĩa | Kiểu kết quả thường gặp |
| --- | --- | --- |
| `groupingBy(classifier)` | Phân nhóm; downstream mặc định tương đương `toList()` | `Map<K, List<T>>` |
| `groupingBy(classifier, downstream)` | Phân nhóm rồi tổng hợp mỗi nhóm theo downstream | `Map<K, D>` |
| `groupingBy(classifier, mapFactory, downstream)` | Chỉ định cách tạo `Map` chứa các nhóm | `M extends Map<K, D>` |

Trong đó `T` là kiểu phần tử đầu vào, `K` là kiểu khóa nhóm và `D` là kiểu kết quả của downstream. Chẳng hạn, với `counting()` thì `D = Long`; với `mapping(..., toSet())` thì `D = Set<U>`.

**Lưu ý:** từ “collector phía sau” nói về collector **lồng bên trong `groupingBy`**, không phải một lần gọi `collect()` thứ hai sau khi Stream đã kết thúc.

## 3. Dữ liệu ví dụ chạy được với Java 8

Các đoạn mã kế tiếp dùng mô hình đơn hàng sau. Toàn bộ lớp minh họa bên dưới có thể biên dịch từ **Java 8**; các API xuất hiện từ Java 9 trở đi sẽ được ghi rõ ở phần tương ứng.

```java
import java.util.*;
import java.util.stream.Collectors;

public class GroupingByDemo {
    static final class Order {
        final String id;
        final String region;
        final String category;
        final long amountVnd;
        final boolean paid;
        final List<String> tags;

        Order(String id, String region, String category,
              long amountVnd, boolean paid, List<String> tags) {
            this.id = id;
            this.region = region;
            this.category = category;
            this.amountVnd = amountVnd;
            this.paid = paid;
            this.tags = tags;
        }
    }

    public static void main(String[] args) {
        List<Order> orders = Arrays.asList(
                new Order("A1", "HN",  "BOOK", 120_000, true,  Arrays.asList("sale", "vip")),
                new Order("A2", "HCM", "TECH", 400_000, false, Arrays.asList("new")),
                new Order("A3", "HN",  "TECH", 250_000, true,  Arrays.asList("vip")),
                new Order("A4", "HCM", "BOOK",  80_000, true,  Arrays.asList("sale")),
                new Order("A5", "HN",  "BOOK",  50_000, false, Arrays.asList("new")),
                new Order("A6", "DN",  "BOOK",  45_000, false, Arrays.asList("new"))
        );

        Map<String, Long> countByRegion = orders.stream()
                .collect(Collectors.groupingBy(
                        o -> o.region,
                        Collectors.counting()
                ));
        System.out.println(countByRegion); // Ví dụ: {HCM=2, DN=1, HN=3}
    }
}
```

Những đoạn mã ngắn ở các phần dưới giả định được đặt **bên trong `main`**, sau khi đã khởi tạo biến `orders` của lớp trên. Khi thêm đoạn dùng `Stream`, `Optional` hay `LongSummaryStatistics`, hãy sử dụng import tương ứng; `java.util.*` đã bao gồm các kiểu collection và thống kê cần thiết.

Từ dữ liệu mẫu, kết quả đúng để đối chiếu là:

| Khu vực | Số đơn | Tổng giá trị tất cả đơn (VND) | Số đơn đã thanh toán | Tổng giá trị đã thanh toán (VND) |
| --- | ---: | ---: | ---: | ---: |
| `HN` | 3 | 420.000 | 2 | 370.000 |
| `HCM` | 2 | 480.000 | 1 | 80.000 |
| `DN` | 1 | 45.000 | 0 | 0 |

Thứ tự in khóa của `HashMap` mặc định **không được bảo đảm**. Khi kiểm chứng kết quả, nên so sánh theo khóa và giá trị, không dựa vào thứ tự chuỗi của `Map.toString()`.

## 4. Chọn collector phía sau theo mục tiêu tổng hợp

### 4.1. Đếm phần tử bằng `counting()`

```java
Map<String, Long> counts = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.counting()
        ));

System.out.println(counts.get("HN"));  // 3
System.out.println(counts.get("HCM")); // 2
System.out.println(counts.get("DN"));  // 1
```

`counting()` trả về `Long`, vì vậy kiểu map là `Map<String, Long>`. Nếu chỉ cần số lượng từng nhóm, cách này tiết kiệm bộ nhớ hơn `groupingBy(classifier)` rồi gọi `size()` trên từng danh sách.

### 4.2. Lấy một thuộc tính của mỗi phần tử bằng `mapping()`

Thay vì giữ toàn bộ đơn hàng, chỉ lấy mã đơn:

```java
Map<String, List<String>> idsByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.mapping(o -> o.id, Collectors.toList())
        ));

// HN -> [A1, A3, A5]; HCM -> [A2, A4]; DN -> [A6]
```

Hàm `mapping(mapper, downstream)` **biến đổi phần tử trong từng nhóm rồi chuyển tiếp** cho collector phía sau. Để thu thập các loại sản phẩm theo thứ tự chữ cái, không trùng nhau:

```java
Map<String, Set<String>> categoriesByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.mapping(
                        o -> o.category,
                        Collectors.toCollection(TreeSet::new)
                )
        ));

// HN -> [BOOK, TECH]; HCM -> [BOOK, TECH]; DN -> [BOOK]
```

`toCollection(TreeSet::new)` bảo đảm **các giá trị trong từng nhóm** được sắp xếp theo thứ tự tự nhiên; còn thứ tự **khóa nhóm** vẫn phụ thuộc kiểu `Map` ở bên ngoài.

### 4.3. Tính tổng và thống kê bằng `summingLong()`, `summarizingLong()`

```java
Map<String, Long> totalAmountByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.summingLong(o -> o.amountVnd)
        ));

System.out.println(totalAmountByRegion.get("HN")); // 420000
```

Khi cần nhiều thống kê cùng lúc, `summarizingLong()` trả về đối tượng `LongSummaryStatistics` chứa `count`, `sum`, `min`, `max` và `average`:

```java
Map<String, LongSummaryStatistics> statsByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.summarizingLong(o -> o.amountVnd)
        ));

LongSummaryStatistics hn = statsByRegion.get("HN");
System.out.println(hn.getCount());   // 3
System.out.println(hn.getSum());     // 420000
System.out.println(hn.getMin());     // 50000
System.out.println(hn.getMax());     // 250000
System.out.println(hn.getAverage()); // 140000.0
```

Ở đây `amountVnd` là số nguyên VND để minh họa. Trong hệ thống tài chính, cần lựa chọn cách biểu diễn tiền phù hợp (ví dụ, `BigDecimal` đối với giá trị thập phân) và kiểm soát nguy cơ tràn số khi cộng `long`.

### 4.4. Chọn phần tử có giá trị lớn nhất bằng `maxBy()`

```java
Map<String, Optional<Order>> highestOrderByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.maxBy(Comparator.comparingLong(o -> o.amountVnd))
        ));

highestOrderByRegion.get("HN")
        .ifPresent(order -> System.out.println(order.id)); // A3
```

Giá trị mỗi nhóm là `Optional<Order>` vì `maxBy` có khả năng thu thập từ tập rỗng. Với `groupingBy` thông thường, mỗi khóa được tạo ra bởi ít nhất một phần tử; tuy nhiên khi kết hợp thêm `filtering` phía sau, kết quả downstream của một nhóm có thể rỗng. Tránh gọi `get()` trên `Optional` mà chưa kiểm tra.

## 5. Hai cấp nhóm bằng `groupingBy` lồng nhau

Yêu cầu “Đếm số đơn theo **khu vực**, rồi theo **loại sản phẩm**” cần hai classifier:

```java
Map<String, Map<String, Long>> countByRegionAndCategory =
        orders.stream().collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.groupingBy(
                        o -> o.category,
                        Collectors.counting()
                )
        ));

System.out.println(countByRegionAndCategory.get("HN").get("BOOK")); // 2
System.out.println(countByRegionAndCategory.get("HN").get("TECH")); // 1
```

Kết quả có cấu trúc:

```text
HN
  BOOK -> 2
  TECH -> 1
HCM
  BOOK -> 1
  TECH -> 1
DN
  BOOK -> 1
```

Luồng được nhóm theo `region` ở tầng ngoài; bên trong mỗi khu vực, downstream tiếp tục nhóm theo `category` và đếm. Nếu tiếp tục lồng quá nhiều cấp, `Map<K1, Map<K2, ...>>` dễ khó đọc; nên cân nhắc một khóa tổng hợp có kiểu rõ ràng hoặc một lớp DTO kết quả khi xử lý báo cáo phức tạp.

## 6. Lọc bên ngoài và lọc trong downstream: khác nhau về khóa

Giả sử chỉ muốn đếm đơn **đã thanh toán**. Có hai cách đúng, nhưng ý nghĩa của kết quả khác nhau.

**Cách A — Lọc trước khi nhóm (Java 8+):**

```java
Map<String, Long> paidOnly = orders.stream()
        .filter(o -> o.paid)
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.counting()
        ));

// HN=2, HCM=1; không có khóa DN
```

Nhóm `DN` biến mất hoàn toàn vì không có đơn thỏa điều kiện `paid`.

**Cách B — Phân nhóm tất cả, lọc bên trong nhóm (Java 9+):**

```java
Map<String, Long> paidCountForEveryRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.filtering(
                        o -> o.paid,
                        Collectors.counting()
                )
        ));

// HN=2, HCM=1, DN=0
```

Với `Collectors.filtering(predicate, downstream)`, classifier bên ngoài nhìn thấy **mọi** đơn và tạo các nhóm; predicate chỉ quyết định phần tử nào được chuyển vào collector phía sau. Do đó `DN` vẫn tồn tại với `0L`.

| Mục tiêu | Lựa chọn |
| --- | --- |
| Chỉ cần khu vực có đơn đã thanh toán | `stream.filter(...).collect(groupingBy(...))` |
| Báo cáo mọi khu vực đã xuất hiện, kể cả số đơn thanh toán bằng 0 | `groupingBy(..., filtering(...))` |

Tương tự, nếu cần doanh thu đã thanh toán **nhưng vẫn hiển thị mọi khu vực**, kết hợp:

```java
Map<String, Long> paidAmountForEveryRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.filtering(
                        o -> o.paid,
                        Collectors.summingLong(o -> o.amountVnd)
                )
        ));

// HN=370000, HCM=80000, DN=0
```

## 7. Gom các giá trị nhiều phần tử bằng `flatMapping()` (Java 9+)

Một đơn hàng có danh sách thẻ `tags`. Nếu dùng `mapping(o -> o.tags, toList())`, mỗi nhóm sẽ nhận `List<List<String>>`. Nếu cần **hợp nhất toàn bộ thẻ** và loại bỏ trùng lặp, dùng `flatMapping`:

```java
Map<String, Set<String>> tagsByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.flatMapping(
                        o -> o.tags.stream(),
                        Collectors.toCollection(TreeSet::new)
                )
        ));

// HN  -> [new, sale, vip]
// HCM -> [new, sale]
// DN  -> [new]
```

`flatMapping(mapper, downstream)` nhận một mapper trả về `Stream<U>`, lấy các phần tử `U` bên trong, rồi đưa chúng vào downstream. Stream con do mapper trả về sẽ được `flatMapping` đóng sau khi xử lý. Nếu mapper cần mở nguồn I/O, vẫn phải thiết kế quyền sở hữu và xử lý lỗi đọc nguồn cho phù hợp.

Khác biệt:

- `mapping`: mỗi `Order` thành **một giá trị** (ví dụ một mã đơn).
- `flatMapping`: mỗi `Order` thành **nhiều giá trị** (ví dụ danh sách thẻ của đơn).

## 8. Tùy chỉnh map chứa nhóm bằng `mapFactory`

Mặc định, `groupingBy` **không bảo đảm kiểu cụ thể hoặc thứ tự duyệt khóa** của `Map` kết quả. Khi cần thứ tự có chủ đích, dùng overload ba tham số:

```java
Map<String, Long> byFirstAppearance = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                LinkedHashMap::new,
                Collectors.counting()
        ));
// Với luồng tuần tự mẫu: khóa xuất hiện theo HN, HCM, DN

Map<String, Long> byAlphabeticalRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                TreeMap::new,
                Collectors.counting()
        ));
// Khóa sắp xếp theo thứ tự tự nhiên: DN, HCM, HN
```

`mapFactory` điều khiển **cấu trúc của map ngoài**. Nếu cần sắp xếp **giá trị bên trong mỗi nhóm**, phải chọn downstream phù hợp như `toCollection(TreeSet::new)`, hoặc sắp xếp sau khi thu thập. `TreeMap` mặc định yêu cầu khóa có thể so sánh; với khóa tùy biến, có thể truyền comparator thích hợp khi tạo map.

## 9. Kết hợp downstream nâng cao và tạo kết quả chỉ đọc

`Collectors.collectingAndThen(downstream, finisher)` chạy một bước hoàn thiện kết quả **sau khi** downstream của từng nhóm đã thu thập xong.

Ví dụ danh sách mã đơn theo khu vực mà mã gọi không thể thêm, bớt phần tử:

```java
Map<String, List<String>> immutableIdsByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> o.region,
                Collectors.collectingAndThen(
                        Collectors.mapping(o -> o.id, Collectors.toList()),
                        Collections::unmodifiableList
                )
        ));

// immutableIdsByRegion.get("HN").add("A7");
// -> UnsupportedOperationException
```

Lưu ý: `Collections.unmodifiableList(...)` tạo **góc nhìn không cho sửa** trên danh sách; ví dụ này an toàn về mặt thêm/bớt phần tử vì danh sách được tạo mới và không lộ ra nơi khác. Nếu phần tử là đối tượng thay đổi được, bản thân phần tử không tự trở thành bất biến.

Bạn cũng có thể dùng `Collectors.reducing(...)` hoặc `Collectors.teeing(...)` (Java 12+) cho phép tổng hợp nhiều kết quả trong một lần thu thập. Tuy nhiên, khi đã có `counting`, `summingLong` hoặc `summarizingLong` đáp ứng nhu cầu, chúng thường dễ hiểu hơn một downstream tùy chỉnh.

## 10. Lựa chọn collector và độ phức tạp

| Bài toán | Downstream đề xuất | Giá trị `D` trong `Map<K, D>` |
| --- | --- | --- |
| Giữ toàn bộ phần tử nhóm | `toList()` | `List<T>` |
| Đếm phần tử | `counting()` | `Long` |
| Tính tổng số nguyên dài | `summingLong(mapper)` | `Long` |
| Đếm, tổng, min, max, trung bình | `summarizingLong(mapper)` | `LongSummaryStatistics` |
| Lấy một trường | `mapping(mapper, toList())` | `List<U>` |
| Giá trị không trùng lặp | `mapping(mapper, toSet())` | `Set<U>` |
| Lấy phần tử lớn nhất | `maxBy(comparator)` | `Optional<T>` |
| Đếm sau khi lọc trong nhóm | `filtering(predicate, counting())` | `Long` |
| Trải phẳng một danh sách của mỗi phần tử | `flatMapping(mapper, toSet())` | `Set<U>` |
| Nhóm tiếp theo một tiêu chí khác | `groupingBy(otherClassifier, counting())` | `Map<K2, Long>` |

Với `n` phần tử và `k` khóa nhóm khác nhau, nếu classifier và phép tích lũy có chi phí hằng số, việc duyệt một pipeline tuần tự bằng cấu trúc băm thường có thời gian kỳ vọng gần `O(n)`:

- `groupingBy(..., counting())` giữ thống kê khoảng `O(k)`.
- `groupingBy(..., toList())` phải giữ tham chiếu tới toàn bộ phần tử đã gom, khoảng `O(n + k)`.
- Nếu mỗi nhóm lưu tập hợp các giá trị khác nhau hoặc nhóm nhiều cấp, bộ nhớ còn phụ thuộc số giá trị/khóa phân biệt.

Đây là ước lượng để chọn thiết kế, không phải cam kết tốc độ của API. Một khóa có số lượng giá trị phân biệt rất lớn (*high cardinality*) có thể khiến map tổng hợp trở nên lớn ngay cả khi chỉ dùng `counting()`.

Với xử lý **batch**, việc thu thập tất cả nhóm trong bộ nhớ phải phù hợp với dữ liệu đầu vào. Java Stream API không tự biến phép `groupingBy` thành phép tổng hợp có cửa sổ thời gian, quản lý trạng thái dài hạn hoặc phân tán nhiều máy. Các bài toán **streaming thời gian thực** hoặc xử lý phân tán cần thiết kế riêng về cửa sổ, trạng thái, điều tiết tải, phân vùng dữ liệu và lỗi.

## 11. Những sai lầm thường gặp

### 11.1. Đòi hỏi classifier trả về khóa `null`

`Collectors.groupingBy(...)` không chấp nhận classifier tạo khóa `null`; việc này có thể ném `NullPointerException`. Hãy chuẩn hóa khóa trước khi nhóm:

```java
Map<String, Long> countByNormalizedRegion = orders.stream()
        .collect(Collectors.groupingBy(
                o -> (o.region == null || o.region.trim().isEmpty())
                        ? "UNKNOWN"
                        : o.region.trim().toUpperCase(Locale.ROOT),
                Collectors.counting()
        ));
```

Việc chuẩn hóa cũng tránh tách `"HN"`, `" hn "` và `"hn"` thành ba nhóm trong dữ liệu thực tế.

### 11.2. Hiểu sai ý nghĩa của giá trị `0` và khóa không có

Với `filter` trước khi nhóm, một nhóm không có phần tử hợp lệ sẽ **không có khóa** trong map. Với `filtering` làm downstream, khóa có thể tồn tại nhưng thống kê là `0`. Tùy yêu cầu báo cáo, hai trường hợp có thể mang ý nghĩa khác nhau. Khi lấy giá trị từ `Map`, `map.get(key)` có thể trả về `null`; `map.getOrDefault(key, 0L)` chỉ giúp sử dụng giá trị mặc định, không làm khóa đó tồn tại.

### 11.3. Tưởng rằng kết quả luôn có thứ tự cố định

Không dựa vào thứ tự của `Map` mặc định, cũng không dựa vào `toSet()` để giữ thứ tự phần tử. Dùng `LinkedHashMap`, `TreeMap`, `TreeSet` hay cấu trúc khác khi yêu cầu kết quả có thứ tự cụ thể.

### 11.4. Đột biến trạng thái bên ngoài trong classifier hoặc mapper

Classifier nên là hàm **ổn định và không gây tác dụng phụ**. Ví dụ tăng biến đếm bên ngoài hoặc sửa `Order` trong `o -> o.region` khiến pipeline khó kiểm chứng và có thể sai khi chuyển sang xử lý song song. Hãy dùng downstream để tích lũy thay vì tự cập nhật một `HashMap` dùng chung trong `forEach`.

### 11.5. Cho rằng `parallelStream()` luôn nhanh hơn

`groupingBy` có thể chạy với Stream song song nhưng quá trình kết hợp các map con có chi phí. `groupingByConcurrent` là một lựa chọn khác cho trường hợp phù hợp với tích lũy đồng thời, nhưng có **đặc tính không bảo toàn thứ tự** (*unordered*) và không nên dùng khi phải giữ thứ tự phần tử của từng nhóm. Cần đo đạc với dữ liệu thực, kiểm tra collector và kết quả trước khi tối ưu hóa song song.

### 11.6. Nhầm `groupingBy` với `toMap` và `partitioningBy`

- `groupingBy`: nhiều phần tử được phép có **cùng khóa**; downstream tích lũy chúng thành một kết quả nhóm.
- `toMap`: chuyển phần tử thành cặp khóa–giá trị; nếu trùng khóa thì overload không có hàm gộp sẽ ném ngoại lệ.
- `partitioningBy(predicate, downstream)`: chia theo đúng **hai nhóm boolean** `true` / `false`; thường thuận tiện hơn `groupingBy(o -> o.paid)` khi chỉ xét một điều kiện đúng/sai. Map của `partitioningBy` có cả hai khóa kể cả khi một phía không có phần tử.

## 12. Quy trình áp dụng cho pipeline dữ liệu

Giả sử cần tạo báo cáo cuối ngày: doanh thu đã thanh toán theo khu vực, dữ liệu có thể chứa khu vực viết hoa/thường lẫn lộn.

```java
Map<String, Long> paidRevenueByRegion = orders.stream()
        .filter(o -> o.paid)
        .collect(Collectors.groupingBy(
                o -> (o.region == null || o.region.trim().isEmpty())
                        ? "UNKNOWN"
                        : o.region.trim().toUpperCase(Locale.ROOT),
                Collectors.summingLong(o -> o.amountVnd)
        ));

System.out.println(paidRevenueByRegion.get("HN"));  // 370000
System.out.println(paidRevenueByRegion.get("HCM")); // 80000
System.out.println(paidRevenueByRegion.containsKey("DN")); // false
```

Pipeline này thực hiện đủ các bước: **lọc** đơn đã thanh toán → **chuẩn hóa khóa nhóm** → **gom nhóm** theo khu vực → **tổng hợp** doanh thu. Nếu báo cáo yêu cầu giữ mọi khu vực và hiển thị doanh thu `0`, hãy chuyển điều kiện thanh toán vào `Collectors.filtering(...)` như phần 6.

Khi thiết kế một phép tổng hợp thực tế, hãy trả lời lần lượt:

1. **Khóa nhóm là gì?** Xác định classifier, quy tắc chuẩn hóa và cách xử lý dữ liệu thiếu.
2. **Mỗi nhóm cần trả về gì?** Chọn `List`, số lượng, tổng, thống kê, tập hợp, phần tử lớn nhất hay map lồng nhau.
3. **Lọc trước hay trong nhóm?** Quyết định nhóm trống có cần xuất hiện với giá trị mặc định hay không.
4. **Cần thứ tự nào?** Chọn `mapFactory` cho khóa và downstream thích hợp cho giá trị.
5. **Dữ liệu có vừa bộ nhớ không?** Chọn thống kê tổng hợp thay cho lưu mọi phần tử khi có thể.
6. **Kiểm chứng ra sao?** Đối chiếu kết quả theo từng khóa, kể cả nhóm có `0`, dữ liệu `null`, khóa trùng và tổng số lớn.

**Ghi nhớ:** `groupingBy` trả lời **“phần tử thuộc nhóm nào?”**; downstream collector trả lời **“mỗi nhóm tạo ra kết quả gì?”**. Kết hợp đúng hai phần giúp biểu đạt những phép tổng hợp dữ liệu phức tạp bằng Java Stream API một cách dễ đọc và kiểm chứng.
