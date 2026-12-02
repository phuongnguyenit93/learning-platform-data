# Kết hợp mapping, filtering và flatMapping

Trong module **DATA_PROCESSING**, một pipeline thường đọc dữ liệu, chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp thành các kết quả phục vụ báo cáo hoặc xử lý tiếp. Với Java Collections và Stream API, ta thường viết các stage `map`, `filter` và `flatMap` trước `collect`. Nhưng khi cần **lọc, biến đổi hoặc trải phẳng ngay trong từng nhóm**, Java còn cung cấp ba *collector adapter* tương ứng: **`Collectors.mapping`, `Collectors.filtering` và `Collectors.flatMapping`**.

Bài học thuộc chương **Collector** này hướng dẫn cách kết hợp ba adapter thành các **downstream collector**, đặc biệt bên trong `groupingBy`, `partitioningBy` hoặc một collector lồng nhau. Trọng tâm là **đặt thao tác đúng vị trí**, vì lọc trước khi nhóm và lọc **bên trong** nhóm có thể tạo kết quả khác nhau; tương tự, trải phẳng một đơn hàng thành nhiều dòng hàng khác với chuyển đổi một-đối-một. Nội dung áp dụng Java 17, đồng thời bàn về nguồn dữ liệu, bộ nhớ, song song, batch, streaming phân tán, lỗi và kiểm chứng kết quả.

**Ý chính cần nhớ:** ba adapter không phải terminal operation độc lập. Chúng **nhận một collector ở tầng sau (downstream)**, biến đổi cách đưa phần tử vào collector đó, rồi tạo thành **một collector mới**. Khi đặt sau `groupingBy`, việc **tạo nhóm** diễn ra ở tầng ngoài; `mapping`, `filtering` và `flatMapping` chỉ quyết định phần tử nào được chuyển vào kết quả của **nhóm đã được tạo**.

## 1. Bài toán: một đơn hàng có nhiều dòng sản phẩm

Giả sử mỗi đơn hàng có vùng, trạng thái thanh toán và danh sách dòng hàng:

| Đơn | Vùng | Đã thanh toán? | Dòng hàng |
|---|---|---|---|
| O1 | VN | Có | A: 120, B: 30 (không hợp lệ) |
| O2 | VN | Không | C: 90 |
| O3 | SG | Có | D: 200, A: 120 |
| O4 | TH | Không | Không có dòng hàng |
| O5 | SG | Có | E: 50 (không hợp lệ) |

Bộ phận phân tích cần nhiều kết quả khác nhau:

- Mọi **mã đơn** theo vùng.
- Chỉ **mã đơn đã thanh toán** theo vùng, nhưng vẫn hiển thị vùng có đơn mà không có đơn đạt yêu cầu.
- Mọi **mã SKU hợp lệ** từ các dòng hàng theo vùng, loại trùng.
- SKU hợp lệ **của những đơn đã thanh toán** theo vùng.
- Tổng tiền hợp lệ **từ những đơn đã thanh toán** theo vùng.

Nếu chỉ viết `orders.stream().filter(...).collect(groupingBy(...))`, một vùng chỉ có đơn không đạt điều kiện **có thể biến mất** khỏi Map kết quả. Nếu viết `flatMap(order -> order.lines().stream())` trước khi nhóm, ta phải mang theo vùng của đơn để phân nhóm các dòng hàng. Ba downstream adapters giúp biểu đạt những nhu cầu này chính xác và dễ tổ hợp hơn.

## 2. Collector và downstream collector là gì?

Một terminal operation phổ biến:

~~~java
Map<String, List<Order>> byRegion = orders.stream()
        .collect(Collectors.groupingBy(Order::region));
~~~

`groupingBy` phân loại mỗi `Order` bằng `Order::region` rồi thu những phần tử cùng vùng vào một `List`. Có thể thay collector mặc định bằng collector khác:

~~~java
Map<String, Long> countByRegion = orders.stream()
        .collect(Collectors.groupingBy(
                Order::region,
                Collectors.counting()));
~~~

Ở đây `counting()` là **downstream collector**: mỗi nhóm được đếm thay vì lưu danh sách toàn bộ đơn.

Ký hiệu khái niệm:

~~~text
Stream<Order>
      |
      v
collect( groupingBy(Order::region,
          downstreamCollector) )
      |
      +-- VN -> downstream result
      +-- SG -> downstream result
      +-- TH -> downstream result
~~~

Nếu downstream là `mapping`, `filtering` hoặc `flatMapping`, ta còn có một bước chuyển đổi/trung chuyển phần tử **bên trong** quá trình thu thập của từng vùng.

### Vì sao nên biết cách nhìn theo kiểu dữ liệu?

Ví dụ:

~~~java
Collector<Order, ?, List<String>> ids =
        Collectors.mapping(
                Order::id,
                Collectors.toList());
~~~

Collector này **nhận `Order`**, nhưng tạo ra `List<String>`; mapper chuyển `Order → String` và downstream `toList` lưu những chuỗi được chuyển đổi.

Dấu `?` là kiểu accumulator trung gian do thư viện quản lý; người dùng không cần tự định nghĩa tên lớp accumulator để dùng collector adapter.

### Các khái niệm không được nhầm

| Khái niệm | Ý nghĩa |
|---|---|
| **Stream source** | Tập phần tử được duyệt, ví dụ `List<Order>` |
| **Intermediate operation** | `map/filter/flatMap` trên `Stream`, tạo pipeline mới |
| **Terminal operation** | `collect(...)` bắt đầu duyệt và tạo kết quả |
| **Collector** | Hợp đồng tích lũy, gộp kết quả và hoàn thiện kết quả |
| **Downstream collector** | Collector nhận phần tử sau bước phân loại/biến đổi/lọc |
| **Collector adapter** | Hàm tạo collector mới từ một downstream collector |

`Collectors.mapping(...)`, `Collectors.filtering(...)` và `Collectors.flatMapping(...)` **không tự duyệt dữ liệu tại thời điểm được khai báo**. Lambda tương ứng được gọi khi terminal `collect` thực sự xử lý các phần tử, theo chiến lược thực thi của pipeline.

## 3. Ba adapter và phiên bản Java

| Adapter | Chuyển đổi trước downstream | Cardinality mỗi phần tử nguồn | Từ Java |
|---|---|---|---|
| `Collectors.mapping(mapper, downstream)` | Ánh xạ một phần tử sang một giá trị | Thường **1 → 1** | Java 8 |
| `Collectors.filtering(predicate, downstream)` | Chỉ chuyển phần tử thỏa điều kiện | **1 → 0 hoặc 1** | Java 9 |
| `Collectors.flatMapping(mapper, downstream)` | Chuyển một phần tử thành `Stream` và chuyển mọi phần tử trong stream con | **1 → 0..N** | Java 9 |

Bài sử dụng **Java 17**, nên cả ba adapter đều có sẵn. Với project chỉ hỗ trợ Java 8, `Collectors.filtering` và `Collectors.flatMapping` chưa tồn tại trong API chuẩn; không thể sao chép ví dụ này nguyên trạng rồi biên dịch với `--release 8`.

### Cấu trúc tổng quát

~~~java
Collectors.mapping(mapper, downstream)
Collectors.filtering(predicate, downstream)
Collectors.flatMapping(streamMapper, downstream)
~~~

Phần tử gửi **vào** mỗi adapter có thể khác kiểu với phần tử gửi **đến downstream**:

~~~text
mapping:
    Order -> String -> toList()

filtering:
    Order -> (giữ hoặc loại) -> toList()

flatMapping:
    Order -> Stream<LineItem> -> toSet()
~~~

Các adapter có thể **lồng nhau**:

~~~java
Collectors.filtering(
        Order::paid,
        Collectors.flatMapping(
                order -> order.lines().stream(),
                Collectors.mapping(
                        LineItem::sku,
                        Collectors.toSet())))
~~~

Đọc từ ngoài vào trong: giữ **đơn đã thanh toán** → trải mỗi đơn thành **các dòng hàng** → lấy **SKU** → thu vào **Set**. Nếu cần loại dòng hàng không hợp lệ, có thể đặt thêm một `filtering(LineItem::valid, ...)` sau `flatMapping`.

## 4. `Collectors.mapping`: biến đổi phần tử trong collector

Ví dụ chỉ muốn mã đơn theo vùng:

~~~java
Map<String, List<String>> idsByRegion =
        orders.stream().collect(
                Collectors.groupingBy(
                        Order::region,
                        Collectors.mapping(
                                Order::id,
                                Collectors.toList())));
~~~

Diễn giải:

1. `orders.stream()` tạo pipeline trên các đơn.
2. `groupingBy(Order::region, ...)` quyết định vùng nhận từng đơn.
3. `mapping(Order::id, ...)` lấy ID từ mỗi đơn **sau khi đã có vùng**.
4. `toList()` lưu các ID của vùng đó.

Kết quả có thể hiển thị (theo thứ tự region được sắp lúc xuất):

~~~text
SG -> [O3, O5]
TH -> [O4]
VN -> [O1, O2]
~~~

**Chú ý Map order:** `groupingBy` mặc định **không cam kết Map key iteration order**. Bảng phía trên sắp theo vùng để đọc; không lấy `map.toString()` làm định dạng serialized ổn định nếu chưa đặt Map supplier hoặc sort key.

### Biến đổi ở Stream trước `groupingBy` có khác không?

Thử:

~~~java
orders.stream()
        .map(Order::id)
        .collect(Collectors.groupingBy(/* làm sao lấy region? */));
~~~

Sau `map(Order::id)`, pipeline chỉ còn `String`, không thể gọi `Order::region` nếu không còn metadata vùng. Có thể tạo một DTO chứa `(region,id)` rồi nhóm, nhưng `mapping` downstream giúp **giữ đối tượng gốc ở tầng classifier** và chỉ biến đổi phần tử gửi vào collector của từng nhóm.

Đây là lý do điển hình để chọn `mapping` thay vì map trước toàn bộ pipeline.

### `mapping` không tự tạo ra nhiều kết quả

Nếu mapper trả một `List<String>`:

~~~java
Collectors.mapping(
        Order::skuList,
        Collectors.toList())
~~~

thì downstream nhận **mỗi phần tử là một List** và kết quả có dạng `List<List<String>>`, không phải danh sách SKU đã trải phẳng. Nếu muốn lấy từng SKU, cần `flatMapping`.

## 5. `Collectors.filtering`: lọc bên trong nhóm

Bài toán: vùng TH có O4 nhưng O4 chưa thanh toán; vẫn muốn vùng TH xuất hiện với một danh sách rỗng.

~~~java
Map<String, List<String>> paidIdsByRegion =
        orders.stream().collect(
                Collectors.groupingBy(
                        Order::region,
                        Collectors.filtering(
                                Order::paid,
                                Collectors.mapping(
                                        Order::id,
                                        Collectors.toList()))));
~~~

Kết quả khi sắp Map key để hiển thị:

~~~text
SG -> [O3, O5]
TH -> []
VN -> [O1]
~~~

Tại tầng ngoài, **mọi Order đều được classifier `region` xử lý**. Khi phân loại tới TH, nhóm TH được tạo, dù predicate downstream không chuyển O4 vào danh sách kết quả.

### Khác biệt quan trọng: lọc trước khi grouping

~~~java
Map<String, List<String>> preFiltered =
        orders.stream()
                .filter(Order::paid)
                .collect(Collectors.groupingBy(
                        Order::region,
                        Collectors.mapping(
                                Order::id,
                                Collectors.toList())));
~~~

Kết quả:

~~~text
SG -> [O3, O5]
VN -> [O1]
~~~

Vùng TH **không tồn tại**, vì O4 đã bị loại **trước khi classifier nhìn thấy**. Đây là sự khác biệt **về hợp đồng kết quả**, không phải chuyện viết cú pháp tương đương.

| Vị trí filter | Nhóm chỉ có bản ghi bị loại | Ý nghĩa |
|---|---|---|
| `stream.filter(...).collect(groupingBy(...))` | Nhóm có thể **không được tạo** | “Nhóm nào có record đạt điều kiện?” |
| `collect(groupingBy(..., filtering(...)))` | Nhóm được tạo từ record đầu vào; downstream có thể **rỗng** | “Với mỗi nhóm xuất hiện trong nguồn, record nào đạt điều kiện?” |

Nếu nguồn **không có bất kỳ record TH nào**, cả hai cách **không tự tạo TH**. `filtering` downstream chỉ giữ lại những **nhóm thực sự được classifier nhìn thấy**, chứ không sinh mọi vùng trong danh mục.

### Lọc ở hai cấp khác nhau

~~~java
orders.stream()
        .filter(order -> order.isInRequestedPeriod())
        .collect(Collectors.groupingBy(
                Order::region,
                Collectors.filtering(
                        Order::paid,
                        Collectors.counting())));
~~~

Ở đây filter trước grouping định nghĩa **phạm vi kỳ báo cáo**, còn downstream filtering định nghĩa **số đơn đã thanh toán trong mỗi vùng có dữ liệu thuộc kỳ báo cáo**. Muốn hiển thị cả vùng không có đơn trong kỳ, cần một **dimension table/danh mục vùng** hoặc bước điền nhóm mặc định bên ngoài, không chỉ một collector.

## 6. `Collectors.flatMapping`: trải một phần tử thành 0..N phần tử cho downstream

Một đơn có nhiều dòng hàng. Thay vì tự trải toàn bộ đơn ra thành nguồn mới, có thể giữ phép phân nhóm theo vùng rồi trải phần dòng hàng **trong từng nhóm**:

~~~java
Map<String, List<LineItem>> linesByRegion =
        orders.stream().collect(
                Collectors.groupingBy(
                        Order::region,
                        Collectors.flatMapping(
                                order -> order.lines().stream(),
                                Collectors.toList())));
~~~

Định nghĩa:

~~~text
Order O1 / VN -> [Line A, Line B]
Order O2 / VN -> [Line C]
Order O3 / SG -> [Line D, Line A]
Order O4 / TH -> []
Order O5 / SG -> [Line E]
~~~

`flatMapping` không tạo `List<List<LineItem>>`. Nó chuyển lần lượt **các phần tử của stream con** tới downstream `toList()`:

~~~text
VN -> [Line A, Line B, Line C]
SG -> [Line D, Line A, Line E]
TH -> []
~~~

Một điểm quan trọng: **TH vẫn có nhóm**, dù O4 không có dòng hàng. Tầng ngoài `groupingBy` vẫn thấy O4; downstream `flatMapping` không gửi phần tử nào vào `toList` của nhóm TH.

### So sánh với `flatMap` trước grouping

Nếu xử lý trước:

~~~java
orders.stream()
        .flatMap(order -> order.lines().stream())
        .collect(Collectors.groupingBy(
                LineItem::region)); // Không có region nếu LineItem không chứa
~~~

Tại thời điểm đã trải thành `LineItem`, dữ liệu dòng hàng có thể không còn trường `region`. Ta phải tạo một record `(region,line)` hoặc mang metadata bằng cách khác. `flatMapping` giữ `Order` cho classifier ở ngoài và chỉ trải các dòng **ở trong nhóm**.

### Lifecycle của stream con

`Collectors.flatMapping` lấy `Stream` từ mapper; theo hợp đồng Java API, **mỗi stream con được đóng sau khi các phần tử của nó đã được đưa đến downstream collector**. Điều này hữu ích với stream con có close handler hoặc tài nguyên, nhưng **không có nghĩa** mọi file/network lookup nên mở tùy tiện trong từng record.

Dùng `order.lines().stream()` là ví dụ dễ hiểu, không giữ tài nguyên bên ngoài. Với file-backed stream, vẫn phải cân nhắc chi phí mở file nhiều lần, lỗi I/O, quyền sở hữu resource và cách khôi phục khi collector thất bại.

## 7. Ghép `flatMapping` với `mapping` và `filtering`

Yêu cầu: theo vùng, chỉ lấy **SKU hợp lệ** từ các dòng hàng của đơn đã thanh toán, và loại trùng SKU.

~~~java
Map<String, Set<String>> validPaidSkus =
        orders.stream().collect(
                Collectors.groupingBy(
                        Order::region,
                        Collectors.filtering(
                                Order::paid,
                                Collectors.flatMapping(
                                        order -> order.lines().stream(),
                                        Collectors.filtering(
                                                LineItem::valid,
                                                Collectors.mapping(
                                                        LineItem::sku,
                                                        Collectors.toSet()))))));
~~~

Đọc biểu thức theo dòng chảy:

~~~text
Order
  -> classifier: region (tạo nhóm)
  -> filtering: paid orders
  -> flatMapping: Order -> Stream<LineItem>
  -> filtering: valid line items
  -> mapping: LineItem -> sku
  -> toSet(): loại trùng SKU trong từng vùng
~~~

Kết quả logic:

~~~text
SG -> {A, D}
TH -> {}
VN -> {A}
~~~

Ký hiệu ngoặc nhọn là **Set**, không phải một danh sách có thứ tự. Nếu xuất bản báo cáo/CSV theo thứ tự xác định, dùng `toCollection(TreeSet::new)` hoặc sort lúc serialize.

### Phải đặt filter đúng cấp phần tử

`Order::paid` nhận `Order` nên được đặt **trước `flatMapping`**.

`LineItem::valid` nhận `LineItem` nên đặt **sau `flatMapping`**.

Nếu nhầm:

~~~java
Collectors.flatMapping(
        order -> order.lines().stream(),
        Collectors.filtering(Order::paid,
                Collectors.toSet()))
~~~

thì kiểu đầu vào của downstream là `LineItem`, không phải `Order`; phương thức `Order::paid` sai kiểu và **không biên dịch**. Lỗi kiểu này là tín hiệu hữu ích về việc đặt operation sai mức dữ liệu.

## 8. Kết quả với nhóm rỗng, tập rỗng và không có nhóm

Các cách thu thập khác nhau tạo các trạng thái cần phân biệt:

| Input/điều kiện | `groupingBy + filtering` | `groupingBy + flatMapping` |
|---|---|---|
| Một vùng có order nhưng tất cả không đạt predicate | Có key, downstream có thể là `[]`, `0`, `0.00` | Tùy mapper có sinh dòng không |
| Một vùng có order nhưng không có line item | Có thể có key, nếu predicate tùy cấp | Có key, downstream từ stream rỗng |
| Không hề có order thuộc vùng | **Không tự sinh key** | **Không tự sinh key** |
| Source orders rỗng hoàn toàn | Map rỗng | Map rỗng |
| Outer group được tạo, mapper trả Stream rỗng | Kết quả downstream identity/empty | Giữ key, không có giá trị trải vào |

**Không đồng nhất “key không tồn tại” và “key có downstream rỗng”.** Trong sản phẩm dữ liệu:

- `TH -> []` có thể diễn đạt “TH có đơn trong kỳ, nhưng không có đơn đạt điều kiện”.
- Không có `TH` có thể diễn đạt “không quan sát thấy record TH trong nguồn được xét”.
- `TH -> 0` cần định nghĩa xem số 0 là **thống kê đã kiểm chứng**, hay là **giá trị mặc định do lấp dữ liệu thiếu**.

Nếu contract phải hiển thị toàn bộ vùng từ dimension table, tạo tập vùng từ catalog rồi điền kết quả đã tính với trạng thái missing/zero rõ ràng. Không mong `groupingBy` sinh tự động một key mà không hề thấy trong source.


## 9. Java 17: chương trình chạy độc lập kết hợp cả ba adapter

Chương trình sau dùng đúng bộ dữ liệu xuyên suốt của bài, có những trường hợp **đơn chưa thanh toán**, **dòng hàng không hợp lệ**, **vùng chỉ có đơn bị lọc**, **đơn có danh sách dòng trống** và **SKU trùng**. Nó đối chiếu lọc ngoài stream với lọc ở downstream, sau đó dùng collector lồng nhau để tạo tập SKU và tổng tiền.

Lưu toàn bộ nội dung thành `CollectorAdaptersDemo.java`:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Collectors;

public final class CollectorAdaptersDemo {

    record LineItem(
            String sku, BigDecimal amount, boolean valid) {
        LineItem {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(amount, "amount");
            if (sku.isBlank() || amount.signum() < 0) {
                throw new IllegalArgumentException(
                        "Invalid line item");
            }
        }
    }

    record Order(
            String id, String region,
            boolean paid, List<LineItem> lines) {
        Order {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(lines, "lines");
            if (id.isBlank() || region.isBlank()) {
                throw new IllegalArgumentException(
                        "Missing order identity/region");
            }
            lines = List.copyOf(lines);
        }
    }

    static LineItem line(
            String sku, String amount, boolean valid) {
        return new LineItem(
                sku, new BigDecimal(amount), valid);
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("O1", "VN", true, List.of(
                        line("A", "120.00", true),
                        line("B", "30.00", false))),
                new Order("O2", "VN", false, List.of(
                        line("C", "90.00", true))),
                new Order("O3", "SG", true, List.of(
                        line("D", "200.00", true),
                        line("A", "120.00", true))),
                new Order("O4", "TH", false, List.of()),
                new Order("O5", "SG", true, List.of(
                        line("E", "50.00", false))));

        // mapping: Order -> String ID.
        var allIds = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        Collectors.mapping(
                                Order::id,
                                Collectors.toList())));

        // filtering ở downstream: TH vẫn được tạo.
        var paidIds = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        Collectors.filtering(
                                Order::paid,
                                Collectors.mapping(
                                        Order::id,
                                        Collectors.toList()))));

        // Stream.filter trước grouping: không có TH.
        var filteredFirst = orders.stream()
                .filter(Order::paid)
                .collect(Collectors.groupingBy(
                        Order::region,
                        Collectors.mapping(
                                Order::id,
                                Collectors.toList())));

        // flatMapping: Order -> Stream<LineItem>.
        // Sau đó filtering valid -> mapping sku -> TreeSet.
        var allValidSkus = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        Collectors.flatMapping(
                                order -> order.lines().stream(),
                                Collectors.filtering(
                                        LineItem::valid,
                                        Collectors.mapping(
                                                LineItem::sku,
                                                Collectors.toCollection(
                                                        TreeSet::new))))));

        // Lọc ở hai tầng: Order phải PAID, LineItem phải VALID.
        var paidValidSkus = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        Collectors.filtering(
                                Order::paid,
                                Collectors.flatMapping(
                                        order -> order.lines().stream(),
                                        Collectors.filtering(
                                                LineItem::valid,
                                                Collectors.mapping(
                                                        LineItem::sku,
                                                        Collectors.toCollection(
                                                                TreeSet::new)))))));

        // Mỗi nhóm có tổng bằng identity 0 nếu không
        // có dòng nào vượt qua các downstream predicates.
        var paidValidTotal = orders.stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        Collectors.filtering(
                                Order::paid,
                                Collectors.flatMapping(
                                        order -> order.lines().stream(),
                                        Collectors.filtering(
                                                LineItem::valid,
                                                Collectors.mapping(
                                                        LineItem::amount,
                                                        Collectors.reducing(
                                                                BigDecimal.ZERO,
                                                                BigDecimal::add)))))));

        var paidPartition = orders.stream()
                .collect(Collectors.partitioningBy(
                        Order::paid,
                        Collectors.counting()));

        // TreeMap chỉ phục vụ hiển thị kết quả có thứ tự key.
        System.out.println(
                "ALL_IDS=" + new TreeMap<>(allIds));
        System.out.println(
                "PAID_DOWNSTREAM=" + new TreeMap<>(paidIds));
        System.out.println(
                "PAID_UPSTREAM=" + new TreeMap<>(filteredFirst));
        System.out.println(
                "ALL_VALID_SKUS=" + new TreeMap<>(allValidSkus));
        System.out.println(
                "PAID_VALID_SKUS=" + new TreeMap<>(paidValidSkus));
        System.out.println(
                "PAID_VALID_TOTAL=" + new TreeMap<>(paidValidTotal));
        System.out.println(
                "PAID_PARTITION=" + new TreeMap<>(paidPartition));
    }
}
~~~

Chạy theo Java 17 khi lưu đúng tên file:

~~~text
javac --release 17 CollectorAdaptersDemo.java
java CollectorAdaptersDemo
~~~

Output logic mong đợi:

~~~text
ALL_IDS={SG=[O3, O5], TH=[O4], VN=[O1, O2]}
PAID_DOWNSTREAM={SG=[O3, O5], TH=[], VN=[O1]}
PAID_UPSTREAM={SG=[O3, O5], VN=[O1]}
ALL_VALID_SKUS={SG=[A, D], TH=[], VN=[A, C]}
PAID_VALID_SKUS={SG=[A, D], TH=[], VN=[A]}
PAID_VALID_TOTAL={SG=320.00, TH=0, VN=120.00}
PAID_PARTITION={false=2, true=3}
~~~

### Đọc kết quả theo hợp đồng

- `TH=[]` tồn tại trong `PAID_DOWNSTREAM` nhưng **không có key TH** trong `PAID_UPSTREAM`: đây chính là khác biệt giữa filter ngoài và downstream.
- `ALL_VALID_SKUS` của VN chứa **C** từ O2, dù O2 chưa thanh toán, vì collector này chỉ lọc **dòng hàng hợp lệ**, không lọc đơn đã trả tiền.
- `PAID_VALID_SKUS` của VN không có C vì đã lọc `Order::paid` ở tầng trước `flatMapping`.
- `SG=[A,D]` là một **`TreeSet` đã sắp xếp SKU**; List/Set không hàm ý thứ tự xử lý hay thứ tự doanh thu.
- `PAID_VALID_TOTAL` có TH bằng `BigDecimal.ZERO` (hiển thị `0`, không phải `0.00`). Nếu report yêu cầu hai chữ số thập phân, phải áp scale/rounding policy khi xuất bản.
- `PAID_PARTITION` có hai nhánh `true` và `false`. Trong ví dụ, ba order đã thanh toán và hai order chưa thanh toán.
- Mỗi lời gọi `orders.stream()` tạo **Stream mới**. Không tái sử dụng một Stream đã được `collect` tiêu thụ.
- `List.copyOf` chốt danh sách dòng hàng không chỉnh sửa được qua tham chiếu đó; các `record` trong ví dụ chứa giá trị bất biến. Hệ thật phải cẩn trọng nếu elements là objects mutable.

### Mã này bảo đảm và không bảo đảm gì?

Ví dụ minh họa **ngữ nghĩa Collector và kết quả trong một JVM**. Nó không tự đọc message broker, commit checkpoint, ghi output transaction hoặc tạo audit trails. Dữ liệu được lập bằng `List.of` nên dùng nhiều stream mới là hợp lệ. Với nguồn live thay đổi, “tạo stream mới” không bảo đảm đầu vào vẫn giống trước.

## 10. Một chương trình Java 17 nữa: grouping lồng nhau theo tenant và loại sự kiện

Một pipeline thực tế thường nhóm qua nhiều tầng. Giả sử event có `tenant`, `eventType`, `valid` và tập tags. Mục tiêu: trong **mỗi tenant và mỗi loại sự kiện có quan sát trong nguồn**, thu **tags từ các event hợp lệ**, chuẩn hóa uppercase, loại trùng và sắp xếp.

Chương trình `NestedCollectorAdaptersDemo.java`:

~~~java
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Collectors;

public final class NestedCollectorAdaptersDemo {

    record Event(
            String tenant,
            String type,
            boolean valid,
            List<String> tags) {
        Event {
            Objects.requireNonNull(tenant, "tenant");
            Objects.requireNonNull(type, "type");
            Objects.requireNonNull(tags, "tags");
            tags = List.copyOf(tags);
            if (tenant.isBlank() || type.isBlank()) {
                throw new IllegalArgumentException(
                        "Missing tenant/type");
            }
        }
    }

    public static void main(String[] args) {
        List<Event> events = List.of(
                new Event("T1", "CLICK",
                        true, List.of("a", "b")),
                new Event("T1", "CLICK",
                        false, List.of("z")),
                new Event("T1", "VIEW",
                        false, List.of("x")),
                new Event("T2", "CLICK",
                        true, List.of()),
                new Event("T2", "VIEW",
                        true, List.of("b", "b")));

        var tags = events.stream().collect(
                Collectors.groupingBy(
                        Event::tenant,
                        TreeMap::new,
                        Collectors.groupingBy(
                                Event::type,
                                TreeMap::new,
                                Collectors.filtering(
                                        Event::valid,
                                        Collectors.flatMapping(
                                                event -> event.tags().stream(),
                                                Collectors.mapping(
                                                        tag -> tag.toUpperCase(
                                                                Locale.ROOT),
                                                        Collectors.toCollection(
                                                                TreeSet::new)))))));

        System.out.println(tags);
    }
}
~~~

Output:

~~~text
{T1={CLICK=[A, B], VIEW=[]}, T2={CLICK=[], VIEW=[B]}}
~~~

Những chi tiết quan trọng:

1. `groupingBy(Event::tenant, TreeMap::new, ...)` tạo Map tenant có thứ tự khóa.
2. `groupingBy(Event::type, TreeMap::new, ...)` tạo Map loại event có thứ tự trong từng tenant.
3. `filtering(Event::valid, ...)` giữ cặp `T1/VIEW` dù event VIEW duy nhất không hợp lệ.
4. `flatMapping(event -> event.tags().stream(), ...)` không xóa cặp `T2/CLICK` dù event có danh sách tags rỗng.
5. `mapping(tag -> tag.toUpperCase(Locale.ROOT), ...)` chuẩn hóa tag thành chữ hoa không phụ thuộc locale mặc định của máy.
6. `toCollection(TreeSet::new)` loại tags trùng và xuất theo comparator của String.
7. Vì khóa tenant/type đã được group trước, không phải gắn tenant/type vào từng tag tạm thời để nhóm lại.
8. Kết quả **không** tự chứng minh source sự kiện đầy đủ hoặc mọi tag đều hợp lệ về nghiệp vụ; các thuộc tính đó cần contract riêng.

## 11. Sơ đồ kiểu dữ liệu giúp đọc Collector lồng nhau

Các collector adapters thay đổi kiểu phần tử ở mỗi tầng; ký hiệu `T -> R` ở đây chỉ là **ý nghĩa dữ liệu**, không phải đầy đủ generic signatures của Java API.

~~~text
Stream<Order>
    |
    +-- groupingBy(Order::region)
          key: String
          downstream input: Order
                |
                +-- filtering(Order::paid)
                      downstream input: Order (hoặc không có)
                            |
                            +-- flatMapping(Order -> Stream<LineItem>)
                                  downstream input: LineItem
                                        |
                                        +-- filtering(LineItem::valid)
                                              downstream input: LineItem
                                                    |
                                                    +-- mapping(LineItem::sku)
                                                          downstream input: String
                                                                |
                                                                +-- toCollection(TreeSet::new)
                                                                      result: TreeSet<String>

Kết quả cuối:
Map<String, TreeSet<String>> (được suy luận bởi compiler)
~~~

### Cách phân tích một lỗi compiler về lambda

Nếu IDE báo kiểu dữ liệu không khớp khi dùng `Order::paid` bên trong `filtering` sau `flatMapping`, đừng ép kiểu để “qua lỗi”. Hãy hỏi **collector tại vị trí đó nhận `Order` hay `LineItem`?**. Cách tiếp cận an toàn là vẽ lại dạng dữ liệu đi qua từng adapter.

### Khi nào tách collector ra biến?

Một biểu thức dài nhiều tầng có thể khó đọc:

~~~java
var validSkus = Collectors.filtering(
        Order::paid,
        Collectors.flatMapping(
                order -> order.lines().stream(),
                Collectors.filtering(
                        LineItem::valid,
                        Collectors.mapping(
                                LineItem::sku,
                                Collectors.toSet()))));
~~~

Vì inference generic của Java cần đủ ngữ cảnh, tách ở chỗ có kiểu tường minh có thể giúp code rõ hơn:

~~~java
Collector<LineItem, ?, Set<String>> skuCollector =
        Collectors.filtering(
                LineItem::valid,
                Collectors.mapping(
                        LineItem::sku,
                        Collectors.toSet()));

Collector<Order, ?, Set<String>> orderCollector =
        Collectors.filtering(
                Order::paid,
                Collectors.flatMapping(
                        order -> order.lines().stream(),
                        skuCollector));
~~~

Ở đây downstream `skuCollector` nhận `LineItem`; outer `orderCollector` nhận `Order`. Với `java.util.stream.Collector`, `java.util.Set` và `java.util.stream.Collectors` đã import, cả hai có thể được truyền vào `groupingBy(Order::region, orderCollector)`. Cách này giúp đặt tên một bước nghiệp vụ như “valid SKU collector” mà không phải đọc 10 dấu ngoặc liền nhau.

## 12. Giữ group rỗng là lựa chọn nghiệp vụ, không chỉ là chi tiết API

Tại sao phải quan tâm một `TH=[]`?

- Báo cáo vận hành có thể cần **mọi vùng có phát sinh đơn**, kể cả chưa có đơn thanh toán.
- Hệ kiểm chứng có thể phân biệt “không có dữ liệu vùng TH” với “có đơn TH nhưng không đạt điều kiện”.
- Mô hình phân quyền hoặc data quality cần báo **số nhóm quan sát được** khác với **số nhóm có kết quả hợp lệ**.
- Giao diện người dùng có thể yêu cầu hiển thị hàng `TH | 0` hoặc `TH | Không đủ điều kiện`.
- Bộ đo chất lượng có thể kiểm tra “tỷ lệ nhóm chỉ có failures” nếu group keys vẫn tồn tại.

**Nhưng** giữ group với `0` cũng có thể gây hiểu nhầm nếu không ghi rõ rằng kết quả được tính từ tập các record đã lọc, không chứng minh toàn nguồn không có record nào khác. Thêm metadata `inputCount`, `acceptedCount`, `rejectedCount` hoặc status theo từng nhóm có thể làm kết quả dễ giải thích hơn.

### Giới hạn của việc giữ nhóm rỗng

`Collectors.filtering` chỉ tạo downstream result **sau khi tầng grouping ngoài đã chạm đến ít nhất một phần tử thuộc nhóm**. Nó không sinh các key không xuất hiện trong dữ liệu, không khôi phục source rows bị thiếu, không tự phát hiện group có dữ liệu bị xóa do upstream filter.

Nếu business contract yêu cầu mọi vùng trong catalog `{SG,TH,VN,MY}` nhưng input chỉ có VN/SG/TH, cần bước đối chiếu catalog rồi thêm MY với trạng thái **NO_SOURCE_RECORDS**, không lén đánh đồng MY với TH có đơn nhưng không thanh toán.

## 13. `partitioningBy` và kết quả luôn có hai nhánh boolean

Một ứng dụng khác của `filtering` và `mapping` downstream là phân nhóm theo true/false:

~~~java
Map<Boolean, List<String>> byPayment =
        orders.stream().collect(
                Collectors.partitioningBy(
                        Order::paid,
                        Collectors.mapping(
                                Order::id,
                                Collectors.toList())));
~~~

`Collectors.partitioningBy` cung cấp cả hai nhánh boolean, với các kết quả downstream tương ứng kể cả khi một nhánh không có record. Đây là khác biệt với `groupingBy` theo một key tùy ý không xuất hiện ở nguồn.

Có thể thêm `filtering` trong từng nhánh để tính một điều kiện khác, nhưng cần hỏi xem việc lọc **trước hay sau partition** có thay ý nghĩa hay không.

Ví dụ chỉ đếm đơn có ít nhất một dòng hợp lệ theo trạng thái thanh toán:

~~~java
Map<Boolean, Long> counts =
        orders.stream().collect(
                Collectors.partitioningBy(
                        Order::paid,
                        Collectors.filtering(
                                o -> o.lines().stream()
                                        .anyMatch(LineItem::valid),
                                Collectors.counting())));
~~~

Ý nghĩa: với mỗi trạng thái `paid`, đếm số **Order** có ít nhất một dòng hợp lệ, không phải số **LineItem** hợp lệ. `anyMatch` tạo và tiêu thụ một stream con mới từ List của từng order. Với payload lớn, tránh duyệt list nhiều lần nếu còn cần chính các dòng hợp lệ; có thể chọn một phép aggregate kết hợp hoặc materialize kết quả.


## 14. Kiểu đầu ra của downstream và cách lựa chọn `toList`, `toSet`, `toCollection`

Cùng một chuỗi adapters có thể tạo những kiểu kết quả khác nhau:

~~~java
Collectors.mapping(
        LineItem::sku,
        Collectors.toList())

Collectors.mapping(
        LineItem::sku,
        Collectors.toSet())

Collectors.mapping(
        LineItem::sku,
        Collectors.toCollection(TreeSet::new))
~~~

| Downstream cuối | Kết quả | Tác động tới nghiệp vụ |
|---|---|---|
| `toList()` | Danh sách phần tử; có thể giữ SKU trùng | Phù hợp khi cần từng occurrence và thứ tự encounter |
| `toSet()` | Tập không trùng theo `equals/hashCode` | Không dùng số phần tử làm **số dòng gốc** |
| `toCollection(TreeSet::new)` | `TreeSet` có thứ tự comparator | Vừa loại trùng theo comparator, vừa sắp khóa |
| `counting()` | `Long` | Đếm phần tử đã vượt qua các adapter, không đếm input khác cấp |
| `summingInt(... )` | Số nguyên tổng | Phải kiểm tra overflow và đơn vị |
| `reducing(identity, op)` | Kết quả gộp | Cần phép gộp phù hợp khi chạy song song |
| `collectingAndThen(...)` | Kết quả sau finisher | Thích hợp đóng băng/sắp xếp định dạng output |

**Chọn đúng grain.** `mapping(Order::id, counting())` đếm **đơn**; `flatMapping(Order::lines, counting())` đếm **dòng hàng**; `mapping(LineItem::sku, toSet())` đếm **SKU phân biệt** nếu sau đó lấy `size()`. Các con số khác nhau đều có thể đúng nhưng không thể thay thế nhau.

### Tập hợp kết quả có thứ tự

`Collectors.toSet()` không cam kết kiểu Set cụ thể hoặc encounter order. Nếu cần deterministic serialized output, dùng `toCollection(TreeSet::new)` với comparator rõ, hoặc sort ở ranh giới xuất bản. Lưu ý comparator ảnh hưởng **đồng nhất phần tử** của `TreeSet`:

- `Comparator.naturalOrder()` với SKU là String phân biệt `"a"` và `"A"`.
- Comparator case-insensitive có thể coi hai SKU khác chữ hoa/thường là cùng một phần tử.
- Nếu business key có quy tắc normalization, chuẩn hóa có version trước khi dedup; không để comparator vô tình thay thế identity contract.

### List không sửa được là hợp đồng riêng

`Stream.toList()` trong Java 17 tạo List không thể sửa trực tiếp; còn `Collectors.toList()` **không có cam kết** về implementation, mutability hay thread-safety của List trả về. Nếu cần List có thể sửa, chọn `toCollection(ArrayList::new)`. Nếu muốn collection kết quả không sửa được, cân nhắc `toUnmodifiableList()`/`collectingAndThen(..., List::copyOf)` với chính sách `null` và sao chép rõ ràng.

## 15. `null`, dữ liệu thiếu và các điều kiện lọc cần được định nghĩa

Null có thể phát sinh ở **nhiều tầng**:

1. `Order.region == null`: `groupingBy` không chấp nhận classifier trả null làm key; có thể ném `NullPointerException`.
2. `Order.lines == null`: `order.lines().stream()` ném lỗi khi mapper được gọi.
3. Trong `List<LineItem>` chứa phần tử null: `LineItem::valid` ném lỗi.
4. `LineItem.sku == null`: mapper có thể gửi null vào downstream; một số collector cho phép, một số từ chối.
5. Predicate `valid` bỏ qua record lỗi mà không có reason: số lượng downstream giảm nhưng không còn chứng cứ.

### Khác nhau giữa `null` và empty stream

Với `Collectors.flatMapping`, đặc tả quy định nếu mapper trả **`null` stream**, nó được xử lý như stream rỗng. Tuy vậy, việc trả `Stream.empty()` một cách rõ ràng thường dễ hiểu và dễ kiểm tra hơn:

~~~java
Collectors.flatMapping(
        order -> order.lines() == null
                ? Stream.empty()
                : order.lines().stream(),
        Collectors.toList())
~~~

Ví dụ trên chỉ phù hợp nếu business contract **cho phép coi danh sách null như không có dòng hàng**. Nếu `null` nghĩa là nguồn bị hỏng hoặc parser bỏ mất dữ liệu, việc đổi null thành empty sẽ âm thầm biến **lỗi dữ liệu** thành **đơn hợp lệ không có dòng**. Khi đó nên validate/quarantine trước collector.

### Không dùng `filtering(Objects::nonNull, ...)` như một chính sách âm thầm

~~~java
Collectors.filtering(
        Objects::nonNull,
        Collectors.toList())
~~~

Cách này bỏ mọi phần tử null. Nó có thể phù hợp với dữ liệu tùy chọn, nhưng nếu null là record lỗi bắt buộc được kiểm toán, hãy tạo `ValidationResult` chứa reason hoặc failure envelope rồi phân nhánh/đối soát. Không tự tuyên bố input đầy đủ chỉ vì collector không ném exception.

### `mapping` có thể trả null

Một mapper `LineItem::sku` có thể trả null khi dữ liệu thiếu. Downstream `toUnmodifiableList()` và `toUnmodifiableSet()` từ chối phần tử null. Với những downstream khác, vẫn cần contract null rõ ràng; không dựa vào chi tiết implementation của collector để quyết định nghĩa nghiệp vụ.

## 16. Ngữ nghĩa `flatMapping` khi source stream rỗng hoặc có tài nguyên

Một `Order` có thể có `lines = List.of()`. `flatMapping(order -> order.lines().stream(), ...)` sẽ chuyển **0 phần tử** tới downstream, song outer `groupingBy` vẫn thấy order đó.

Một mapper tạo stream có tài nguyên:

~~~java
Collectors.flatMapping(
        order -> openLinesForOrder(order), // trả Stream<LineItem>
        Collectors.toList())
~~~

Với `flatMapping`, stream con được đóng khi các phần tử của nó được đưa vào downstream theo hợp đồng API. Nhưng thiết kế này đặt ra các câu hỏi khác:

- Một Order có mở một kết nối/file riêng không? Nếu hàng triệu Order, overhead rất lớn.
- Có giới hạn số file handles/kết nối đồng thời khi parallel không?
- Nếu stream con bị lỗi đọc giữa chừng, output partial đã ghi ngoài collector chưa?
- Có bảo đảm file/object version, schema và quyền đọc đúng để replay không?
- Mapper có hiệu ứng ngoài như ghi log, gửi request hay checkpoint không?

**Collector adapter không thay thế cơ chế sở hữu tài nguyên và xử lý lỗi cấp pipeline.** Nếu cần đóng file khi outer pipeline kết thúc, dùng API/tầng bao ngoài quản trị tài nguyên; tránh giữ một stream file-backed rời khỏi scope sở hữu nó.

### Không nên làm I/O bên trong mapper nếu không có ngân sách rõ

~~~java
Collectors.flatMapping(
        order -> remoteApi.fetchLines(order.id()).stream(),
        Collectors.toList())
~~~

Đoạn giả định này có thể gây **N+1 API requests**, áp lực retry, timeout, quota và tính bất định khi nguồn tham chiếu thay đổi giữa các lần chạy. Với xử lý dữ liệu lớn, cân nhắc bulk fetch, join reference snapshot, prefetch bounded hoặc materialize đầu vào theo manifest. Nếu vẫn làm I/O, cần version/provenance, timeout, backpressure và lỗi được đưa vào luồng xử lý có kiểm toán.

## 17. Thứ tự adapters thay đổi nghĩa phép tính

Xét hai cách tổ hợp:

~~~java
// A: chỉ lấy dòng hàng thuộc Order đã PAID.
Collectors.filtering(
        Order::paid,
        Collectors.flatMapping(
                order -> order.lines().stream(),
                Collectors.toList()))
~~~

~~~java
// B: lấy mọi dòng hàng, sau đó chỉ giữ LineItem hợp lệ.
Collectors.flatMapping(
        order -> order.lines().stream(),
        Collectors.filtering(
                LineItem::valid,
                Collectors.toList()))
~~~

**A và B không tương đương**: một cái lọc theo thuộc tính **Order**, một cái lọc theo thuộc tính **LineItem**. Khi cần cả hai phải tổ hợp đủ hai lần filtering.

### Kiểu đối tượng tại mỗi tầng

| Trước adapter | Kiểu input | Sau adapter | Kiểu downstream |
|---|---|---|---|
| `filtering(Order::paid, ...)` | `Order` | Giữ/loại cùng Order | `Order` |
| `flatMapping(o -> o.lines().stream(), ...)` | `Order` | Trải line items | `LineItem` |
| `filtering(LineItem::valid, ...)` | `LineItem` | Giữ/loại line item | `LineItem` |
| `mapping(LineItem::sku, ...)` | `LineItem` | Lấy SKU | `String` |
| `toSet()` | `String` | Gộp vào tập | `Set<String>` |

### Mapping rồi filtering có thể dùng được nhưng khác mục tiêu

Nếu ánh xạ trước:

~~~java
Collectors.mapping(
        LineItem::sku,
        Collectors.filtering(
                sku -> sku.startsWith("A"),
                Collectors.toList()))
~~~

predicate hoạt động trên **String SKU đã biến đổi**. Nếu lọc trước:

~~~java
Collectors.filtering(
        line -> line.amount().signum() > 0,
        Collectors.mapping(
                LineItem::sku,
                Collectors.toList()))
~~~

predicate hoạt động trên **LineItem gốc**. Chọn thứ tự dựa trên field cần kiểm tra; có thể hợp nhất các bước khi được chứng minh tương đương nhưng không đổi meaning chỉ để rút ngắn code.

### Một phép tính giá sau khi map

~~~java
Collectors.mapping(
        LineItem::amount,
        Collectors.reducing(
                BigDecimal.ZERO,
                BigDecimal::add))
~~~

Downstream nhìn thấy `BigDecimal`, không còn `sku` hay `valid`. Nếu cần filter theo `LineItem::valid`, đặt filter **trước** mapping; nếu cần filter số tiền không âm, có thể đặt filtering **sau** mapping với predicate trên `BigDecimal`.

## 18. Collectors cho xử lý nhiều tầng không phải thư viện “join” tự động

Một pattern:

~~~java
orders.stream().collect(
        Collectors.groupingBy(
                Order::region,
                Collectors.flatMapping(
                        order -> order.lines().stream(),
                        Collectors.mapping(
                                LineItem::sku,
                                Collectors.toSet()))))
~~~

đã có sẵn mối quan hệ `Order → List<LineItem>` ở **bên trong object graph**. `flatMapping` trải quan hệ đó để gom SKU theo region. Đây **không phải** relational join giữa hai tập độc lập chưa có khóa.

Nếu cần làm giàu với bảng giá:

~~~text
Orders + Lines
   |
   +-- lookup SKU -> PriceVersion at event time
   |
   +-- Validated EnrichedLine
   |
   +-- groupingBy(region,
         filtering(eligible,
           mapping(revenue, reducing(...))))
~~~

Cần chỉ định:

- Join key đầy đủ (tenant + SKU/price version).
- Cardinality 1–1, 1–N hay missing match.
- Chính sách as-of theo event time, valid time/knowledge cutoff.
- Xử lý giá thiếu, duplicate temporal intervals và bản sửa hồi tố.
- Cách không nhân đôi contribution khi một reference có nhiều bản trùng.

Chỉ đặt `flatMapping` quanh một remote lookup không giải quyết các vấn đề join semantics hoặc historical consistency.

## 19. Parallel Stream và đặc tính collector

Khi dùng:

~~~java
var result = orders.parallelStream()
        .collect(Collectors.groupingBy(
                Order::region,
                Collectors.filtering(
                        Order::paid,
                        Collectors.mapping(
                                Order::id,
                                Collectors.toList()))));
~~~

Java có thể tạo nhiều **partial accumulators**, rồi **kết hợp** chúng bằng combiner của collector. Để kết quả đúng:

- Mapper/predicate nên **stateless, non-interfering và deterministic** trong ngữ nghĩa cần thiết.
- Không ghi vào một `ArrayList` dùng chung bên ngoài collector trong lambda.
- Downstream collector phải có combiner phù hợp; một `Collector.of` tự viết cần thỏa associativity và identity/finisher contracts.
- `groupingBy` không có nghĩa cùng một mutable Map được mọi worker chỉnh an toàn thiếu đồng bộ; framework quản trị accumulator/merge theo collector protocol.
- Encounter order của result List có thể được giữ khi source ordered và collector không đánh dấu UNORDERED, nhưng đừng dựa vào thứ tự **thực thi side effects** của lambdas.
- `groupingByConcurrent` có những đặc tính và tradeoffs khác; không dùng nó chỉ để “chạy nhanh” nếu cần order/group value semantics nhất định.

### `groupingByConcurrent` không đồng nghĩa downstream nào cũng concurrent

Một collector có `CONCURRENT` cho phép triển khai tích lũy song song vào result container theo điều kiện của đặc tính. Điều đó **không** cho phép người dùng tự thay downstream bằng một shared mutable accumulator thiếu bảo vệ bên ngoài collector contract.

### Rủi ro thứ tự và tính chính xác

Một pipeline parallel có thể tính tổng `double` theo thứ tự gộp khác với sequential. Phép cộng floating point có sai số theo thứ tự. Với dữ liệu tiền tệ nên dùng `BigDecimal` hoặc minor units cùng quy tắc scale/overflow và merge phù hợp. `forEachOrdered` không làm phép `reduce` tự trở thành bitwise deterministic.

### Stateful downstream và memory pressure

`groupingBy + toList()` giữ mọi phần tử đã chuyển vào mỗi nhóm: RAM có thể tăng O(N). `toSet()` có thể giữ O(distinct keys), `toCollection(TreeSet::new)` còn có chi phí cấu trúc cây và phép so sánh. `flatMapping` tạo fanout, có thể làm số phần tử downstream **lớn hơn** rất nhiều số Order ban đầu.

## 20. Chi phí và độ phức tạp: một câu lệnh ngắn vẫn có thể rất nặng

Giả sử:

- `N`: số đơn;
- `L`: tổng số dòng hàng trên mọi đơn;
- `G`: số vùng hoặc nhóm;
- `U`: số SKU phân biệt trong toàn bộ kết quả;
- `K`: số phần tử giữ trong output List.

Một pipeline `groupingBy(region, flatMapping(lines, filtering(valid, mapping(sku, toSet()))))` thường cần xét `N` đơn và `L` dòng hàng, chưa kể chi phí hashing/equality, allocation, boxing và output serialization:

~~~text
Time:  O(N + L) expected, nếu các phép hash/mapper/predicate trung bình O(1).
State: O(G + U) cho các Set SKU theo nhóm, cộng overhead Map/collector.
~~~

**Không phải upper bound tuyệt đối**: hash collision, chi phí so comparator, hot key, source I/O hoặc mapper phức tạp có thể làm khác. Nếu lưu `toList()` tất cả dòng hàng, state có thể O(L); nếu dùng `TreeSet`, insertion mang chi phí so sánh O(log U_group) theo quy mô set của nhóm.

### Bounded memory không có nghĩa là dùng Collector bất kỳ

`Collectors.reducing` có thể giữ accumulator nhỏ cho mỗi nhóm khi phép gộp thích hợp, nhưng `groupingBy` vẫn cần giữ mỗi key khác nhau; nếu `G` lớn như số record, memory có thể tăng rất lớn. `flatMapping` không tự cấp spill-to-disk hoặc streaming checkpoint.

### Khi số lượng lớn

- Giảm input từ sớm khi semantics cho phép, ví dụ filter record chắc chắn không cần trước grouping.
- Dùng downstream `counting/reducing` thay vì `toList` nếu chỉ cần số.
- Thực hiện local aggregation theo chunk rồi merge với phép kết hợp đúng.
- Dùng engine external group/sort, shuffle/spill hoặc batch partition khi RAM không đủ.
- Giới hạn fanout của một input, phát hiện một order có danh sách hàng trăm nghìn dòng.
- Đo per-group cardinality và hot key; `VN` lớn bất thường có thể chiếm phần lớn state.

## 21. Bài toán dedup và tính đúng của việc đếm

Kết quả `toSet(SKU)` loại trùng SKU nhưng không tương đương dedup business event:

~~~text
Order O1 có LineItem SKU=A, amount=120
Order O3 có LineItem SKU=A, amount=120
~~~

Nếu muốn **tập SKU khác nhau**, kết quả `{A}` là hợp lệ. Nhưng nếu muốn **doanh thu từ hai dòng hợp lệ**, tổng là `240`, không phải `120`. Dedupe theo SKU cho tổng doanh thu sẽ **bỏ sai các giao dịch hợp lệ**.

Các khóa có thể khác:

| Mục đích | Đơn vị/khóa |
|---|---|
| SKU phân biệt | `(tenantId, sku)` hay SKU toàn hệ theo catalog |
| Order phân biệt | `(tenantId, orderId)` |
| Dòng hàng phân biệt | `(tenantId, orderId, lineId)` |
| Event replay idempotency | `(sourceId, partition, offset)` hoặc stable event ID |
| Contribution của báo cáo | `(reportId, ruleRevision, eventId, lineId)` |
| Latest version của entity | `(tenantId, entityId, entityVersion)` và conflict policy |

`Set`/`distinct` dùng `equals/hashCode` hoặc comparator, nhưng **business identity** cần được xác định từ mô hình dữ liệu. Không bỏ bản ghi trùng chỉ bằng cách lấy `toSet()` khi nghiệp vụ cần đếm các occurrences.


## 22. Batch processing: Collector là phép tính trong một đơn vị công việc, không phải giao thức công bố

Trong một batch job, có thể:

~~~text
Immutable input snapshot
    -> read / parse / validate
    -> normalize / dedup
    -> group by region
         |
         +-- filtering paid Orders
         +-- flatMapping valid LineItems
         +-- mapping amount
         +-- reducing total
    -> reconcile / stage result
    -> publish result snapshot
~~~

Một Collector rất tiện cho **local aggregation**, nhưng nó không tự bảo đảm:

- Source snapshot đã đầy đủ hay chưa.
- Các chunk/partition có được xử lý đúng một lần logic.
- Reference version của join có nhất quán trong toàn batch.
- Output đã được ghi bền vững chưa.
- Retry của task có tạo trùng partial result hay không.
- Có thể phục hồi từ checkpoint sau khi job crash hay không.

### Ví dụ kết hợp partial results

Giả sử mỗi chunk dùng collector để trả **tổng tiền theo region**:

~~~text
C0: VN=120, SG=200
C1: VN=50,  SG=120
C2: TH=0
~~~

Nếu phép merge là cộng đúng các đóng góp độc lập, global result:

~~~text
VN=170, SG=320, TH=0
~~~

Nhưng nếu C1 attempt 1 và attempt 2 đều được merge như hai chunk khác nhau, tổng bị đếm đôi. Coordinator cần stable `chunkId`, committed attempt identity và barrier “mọi chunk bắt buộc đã sẵn sàng” trước công bố.

### Kết quả 0 khi không có phần tử qua filter

`reducing(BigDecimal.ZERO, BigDecimal::add)` dùng giá trị `BigDecimal.ZERO` cho downstream không nhận phần tử. Đây là **identity của phép tổng hợp**; nó không nhất thiết xác nhận business total bằng 0 khi có dữ liệu chưa đọc hoặc bị lỗi. Khi báo cáo cần độ đầy đủ, kết hợp total với `inputCount`, `acceptedCount` và `errorCount` hoặc provenance ngoài collector.

### Atomic publication nằm ngoài Stream API

Một cách công bố:

1. Tính kết quả từng chunk trong staging có `runId/chunkId/attemptId`.
2. Merge đúng một committed partial cho mỗi chunk.
3. Đối soát input counts, totals và required side outputs.
4. Serialize Map theo thứ tự key, kiểu số và schema có version.
5. Ghi immutable output objects, kiểm tra checksum/row count.
6. Chuyển published manifest/alias atomically có điều kiện nếu storage hỗ trợ.

Việc `collect(...)` trả một Map **không** có nghĩa bước 5–6 đã hoàn thành.

## 23. Streaming và window: downstream collector không có watermark hay checkpoint

Cùng một công thức grouping/filtering/flatMapping có thể được áp dụng cho **một micro-batch hữu hạn** đã lấy từ broker:

~~~java
Map<String, Long> validCountByRegion =
        microBatch.stream().collect(
                Collectors.groupingBy(
                        Event::region,
                        Collectors.filtering(
                                Event::valid,
                                Collectors.counting())));
~~~

Tuy nhiên **Java Stream API** không tự cung cấp:

- Event-time windows, session windows hay allowed lateness.
- Watermarks và idle-partition handling.
- Trạng thái bền vững giữa các micro-batches.
- Offset vector theo topic/partition, commit protocol và replay log.
- Exactly-once sink effects sau crash.
- Keyed-state checkpoint và restore.
- Retraction/update của kết quả cửa sổ đã publish.

### Ví dụ vấn đề tính 0 trong một cửa sổ

Một window `[10:00,10:05)` có một event của vùng VN nhưng `valid=false`:

~~~text
Input window: VN -> [E1 invalid]
groupingBy(region, filtering(valid, counting()))
  -> VN=0
~~~

Nếu chưa hề nhận event của vùng SG trong window, map không có SG. Nhưng một SG event có `eventTime=10:02` đến muộn ở 10:10 có thể cần được bổ sung/correct theo policy. **Không có key SG tại lúc này** không có nghĩa SG không bao giờ có event trong window.

### Trải phẳng event và tác động tới grain

Một order event chứa ba line items. `flatMapping` có thể biến **1 event thành 3 contributions** trong một window. Khi replay cùng event do retry:

- Phải xác định stable event ID và line ID;
- không áp lại cả ba contributions nếu đã commit;
- cập nhật/retract đúng khi event được sửa;
- giữ source time/window assignment bất biến theo policy;
- đối soát input event count **khác** output line count.

### Phân biệt Stream API với event stream

`Collectors.flatMapping` xử lý **Stream con hữu hạn trong một phép collect** theo dữ liệu có sẵn ở source. Nó không phải operator `flatMap` của một engine phân tán có state/checkpoint/shuffle; các khái niệm giống về chuyển đổi cardinality nhưng **khác phạm vi bảo đảm vận hành**.

## 24. Xử lý phân tán: groupingBy local và shuffle toàn cục

Nếu dữ liệu nằm trên nhiều worker:

~~~text
Worker A: region=VN, amount=100
Worker B: region=VN, amount=120
Worker C: region=SG, amount=90
~~~

Mỗi worker có thể dùng Java Collector để tính local result:

~~~text
A -> VN=100
B -> VN=120
C -> SG=90
~~~

Để có global report, phải **gộp các partials theo key** bằng một giao thức phân tán hoặc reducer:

~~~text
VN=220
SG=90
~~~

Chạy `groupingBy` trong từng JVM **không tự thực hiện network shuffle**. Nếu mỗi worker output một Map và không có bước merge toàn cục, báo cáo có thể có nhiều kết quả VN rời rạc mà vẫn trông “đúng” ở từng task.

### Khi phân phối tải theo group key

Nếu 90% đơn thuộc một vùng, một key nóng có thể tập trung phần lớn state/CPU. Có thể cần partial aggregation, salting hoặc partitioning nâng cao; nhưng phải bảo đảm phép merge đúng theo business contract.

- Sum/count có thể merge partials.
- Average cần merge `sum + count`, không average of averages khi chunks khác kích thước.
- Exact distinct SKU cần merge các tập hoặc cấu trúc có đủ chứng cứ, không cộng local distinct counts.
- Min/max có thể merge cực trị từ partials, nhưng correction/retraction có thể cần state bổ sung.
- Sorted output cần sort ở bước final, không chỉ sort từng partition.
- Dedupe source event ID cần phạm vi global/partition theo identity, không chỉ trong worker.

**Collector adapters định nghĩa phép tính bên trong một unit of work.** Network partitioning, shuffle, state ownership, checkpoint và sink publication thuộc tầng engine/kiến trúc ngoài.

## 25. Lỗi và khôi phục: collector thất bại giữa chừng thì sao?

Một lambda có thể ném exception khi terminal `collect` bắt đầu duyệt:

~~~java
Map<String, List<String>> result =
        orders.stream().collect(
                Collectors.groupingBy(
                        Order::region,
                        Collectors.mapping(
                                order -> parseAndNormalize(order),
                                Collectors.toList())));
~~~

Nếu `parseAndNormalize` gặp dữ liệu sai, `collect` có thể thất bại sau khi đã tích lũy một phần dữ liệu vào accumulator **trong RAM**.

- Không coi collector đã trả kết quả thành công nếu terminal ném exception.
- Không được tái sử dụng Stream đã thất bại; muốn thử lại phải có nguồn còn đọc được.
- Nếu mapper từng ghi ra API/DB bên ngoài, những side effects **có thể đã xảy ra** trước exception.
- Khi chạy parallel, một số tasks có thể đang thực hiện hoặc đã hoàn tất; không giả định “tất cả hoặc không gì” ở bên ngoài JVM.
- Nếu dùng nguồn file-backed hoặc stream con có tài nguyên, quản lý close/cleanup theo scope và API contract.
- Không cho một lỗi parser khiến pipeline biến record không hợp lệ thành `null`/`0` âm thầm.

### Khuyến nghị: phân loại lỗi thành dữ liệu có hợp đồng

~~~java
record ValidationResult<T>(
        T value, String errorCode) {
    boolean success() {
        return errorCode == null;
    }
}
~~~

Có thể parse thành `ValidationResult<Order>`, rồi thu accepted/errors theo một collector phù hợp và **đối soát số record**. Nếu lỗi cần chuyển tới DLQ, ghi durable failure envelope với source identity, schema/rule version và checkpoint/ACK trước khi coi source record đã được chuyển tuyến an toàn.

### Không dùng `peek`/mapper như nơi commit nghiệp vụ

Collector thực thi mapper/predicate khi tiêu thụ stream. Không nên viết:

~~~java
Collectors.mapping(
        order -> {
            billingApi.charge(order.id()); // tác động ngoài
            return order.id();
        },
        Collectors.toList())
~~~

Một lần retry, parallel execution hoặc duplicate source event có thể phát sinh charge lặp. Tính toán nên là **hàm thuần** trong collector; side effects quan trọng đặt ở sink layer có idempotency key, transaction/receipt và audit.

## 26. Kiểm chứng tính đúng: số input, số đơn và số dòng hàng không giống nhau

Với dataset minh họa:

~~~text
source orders = 5
paid orders = 3
all line items = 6
valid line items across all orders = 4
valid line items from paid orders = 3
distinct valid paid SKUs per region:
    VN -> {A}
    SG -> {A,D}
    TH -> {}
sum valid paid amount:
    VN -> 120
    SG -> 320
    TH -> 0
~~~

Kiểm tra lại chi tiết:

- O1: A 120 hợp lệ, B 30 không hợp lệ; paid.
- O2: C 90 hợp lệ nhưng order chưa paid.
- O3: D 200 và A 120 hợp lệ; paid.
- O4: không dòng, chưa paid.
- O5: E 50 không hợp lệ; paid.

Tổng **dòng hàng**: O1=2, O2=1, O3=2, O4=0, O5=1 ⇒ **6**.

Tổng dòng hợp lệ toàn nguồn: A(O1), C(O2), D(O3), A(O3) ⇒ **4**.

Tổng dòng hợp lệ thuộc đơn đã paid: A(O1), D(O3), A(O3) ⇒ **3**.

Tổng tiền hợp lệ đã paid: 120 + 200 + 120 = **440**. Tổng theo vùng VN=120, SG=320, TH=0.

### Bất biến theo phạm vi

~~~text
sourceOrders = paidOrders + unpaidOrders
5 = 3 + 2

totalLineItems = validLineItems + invalidLineItems
6 = 4 + 2

paidValidLineItems = 3
unpaidValidLineItems = 1

sum(regionalValidPaidTotals) = 440
sum(VN=120, SG=320, TH=0) = 440
~~~

**Không** suy `paidIdsByRegion` có tổng phần tử bằng `allValidSkusByRegion`: một cái đếm **Order**, cái kia là **SKU phân biệt**, hoàn toàn khác grain.

**Đếm số nhóm có key không phải số dòng kết quả không rỗng.** Ví dụ có 3 vùng trong `paidValidSkus` nhưng chỉ 2 vùng có SKU hợp lệ.

## 27. Ma trận kiểm thử kết hợp adapters

| Tình huống | Thao tác | Kỳ vọng |
|---|---|---|
| Mapping cơ bản | `groupingBy(region, mapping(id,toList()))` | SG 2 ID, TH 1, VN 2 |
| Filtering downstream | `groupingBy(region,filtering(paid,mapping(id,toList())))` | TH tồn tại và `[]` |
| Filtering upstream | `stream.filter(paid).collect(groupingBy(...))` | TH không có key |
| FlatMapping đơn có 0 dòng | O4 thuộc TH, lines rỗng | TH có key, downstream rỗng |
| FlatMapping nhiều dòng | O1 có A/B | Hai LineItem đi vào downstream trước lọc |
| Filtering ở cấp dòng | `LineItem::valid` sau flatMapping | B/E bị loại, A/C/D còn |
| Filtering ở cấp đơn | `Order::paid` trước flatMapping | O2/C bị loại khỏi paid result |
| Mapping SKU | `mapping(LineItem::sku,toSet())` | Các SKU trùng được loại theo identity |
| Cùng SKU ở hai order | O1/A và O3/A | Region SG/VN mỗi bên vẫn có A, không dedup xuyên nhóm |
| Total revenue | `mapping(amount,reducing(ZERO,add))` | VN=120, SG=320, TH=0 |
| Count các Order paid | `filtering(paid,counting())` | VN=1, SG=2, TH=0 |
| Count valid lines | `flatMapping(lines,filtering(valid,counting()))` | VN=2, SG=2, TH=0 |
| Count valid lines from paid | Hai filtering ở hai cấp | VN=1, SG=2, TH=0 |
| Source rỗng | `List.of().stream().collect(groupingBy(...))` | Map rỗng, không tự thêm vùng |
| Missing catalog region | MY không có Order | Không có MY trong Map |
| Catalog join | Catalog thêm MY sau tính | MY có trạng thái NO_SOURCE_RECORDS, không tự gán verified zero |
| PartitioningBy | `partitioningBy(paid,counting())` | true=3, false=2 |
| Partitioning empty branch | Tất cả Order paid | `false=0` vẫn có key |
| Nested tenant/type | Event T1/VIEW invalid | `T1/VIEW=[]` tồn tại |
| Empty tags | T2/CLICK hợp lệ nhưng tags rỗng | `T2/CLICK=[]` |
| Duplicate tags | T2/VIEW có ["b","b"] | Sau TreeSet chỉ [B] |
| Case normalization | Tags a/b | Uppercase A/B với `Locale.ROOT` |
| Key region null | Order::region trả null | Fail/validate, không silently tạo null group |
| Lines null | order.lines()==null | Fail hoặc explicit missing policy |
| Mapper stream null | flatMapping mapper trả null | Được xem như stream rỗng theo API, nhưng cần contract |
| Mapped SKU null | Downstream `toUnmodifiableList` | Không hợp lệ, reject/validate |
| TreeSet comparator khác equals | Case-insensitive comparator | Dedup semantics có thể đổi, cần test |
| Java 8 compile | `Collectors.filtering` | Không tồn tại trước Java 9 |
| Java 17 compile | Cả ba adapters | Hợp lệ về API version |
| Short-circuit ở mapper | `anyMatch` trên Order.lines | Không cần duyệt hết lines khi tìm được |
| Large cardinality | Nhiều region/SKU | Đo RAM/latency, không giả O(1) |
| Parallel source | `orders.parallelStream().collect(...)` | Semantic multiset/total đúng; không phụ thuộc mapper order |
| groupingByConcurrent | Concurrent collector | Không dựa vào group-list encounter order |
| Retry input | E1 xuất hiện lại | Business dedup/identity chặn double count trước tổng |
| Remote lookup thay đổi | Mapping gọi latest API | Kết quả có thể không tái hiện; pin ref snapshot |
| Collector lambda ném lỗi | Parser gặp invalid data | Terminal fail, không coi partial result là committed |
| Sink ghi sau collector | Staging chưa publish | Không báo durable completion |
| Java CollectorAdaptersDemo | Chạy bộ 5 orders | Đúng 7 dòng output minh họa |
| Java NestedCollectorAdaptersDemo | T1/T2 types | Giữ hai cặp group downstream rỗng |

### Property-based/invariant tests

Với input snapshot bất biến và rule thuần, có thể kiểm chứng:

~~~text
GroupKeys(groupingBy(classifier,
                      filtering(predicate, downstream)))
   = distinct classifier keys of ALL INPUT records
   (với downstream có identity/empty result hợp lệ)

GroupKeys(stream.filter(predicate)
                .collect(groupingBy(classifier)))
   = distinct classifier keys of FILTERED records

For region R:
  SKUs(R) = distinct valid SKU of accepted line items
  Total(R) = sum amounts of accepted line items
  Count(R) = count accepted line items
~~~

Các thuộc tính phải được điều chỉnh nếu một collector tùy biến có lỗi, classifier ném exception, upstream filter cố ý thay phạm vi, hoặc input bao gồm dữ liệu thiếu không có contract. Với việc tính tổng tiền, dùng số học và chính sách scale/rounding đã chốt.


## 28. Những sai lầm phổ biến khi kết hợp mapping, filtering và flatMapping

1. **Cho rằng `Collectors.mapping` tự chạy ngay lúc khai báo.** Nó chỉ mô tả collector adapter, terminal `collect` mới tiêu thụ input.
2. **Nhầm `map` với `Collectors.mapping` ở mọi vị trí.** Map trước grouping có thể làm mất metadata cần cho classifier.
3. **Nhầm `filter` trước grouping với `Collectors.filtering` ở downstream.** Trường hợp sau có thể giữ group với kết quả rỗng.
4. **Mong downstream filtering tạo ra mọi group trong danh mục.** Nó chỉ thấy group đã được outer classifier tạo.
5. **Biến `List<LineItem>` bằng mapping rồi mong ra `List<LineItem>` phẳng.** `mapping` giữ nested collection; cần `flatMapping`.
6. **Đặt predicate Order sau khi đã flatMapping thành LineItem.** Sai kiểu hoặc sai nghĩa; xác định type từng tầng.
7. **Chỉ lọc LineItem hợp lệ mà quên lọc Order chưa thanh toán.** Tổng từ O2 có thể bị tính sai.
8. **Chỉ lọc Order đã thanh toán mà quên dòng hàng lỗi.** Doanh thu có thể chứa LineItem không hợp lệ.
9. **Dùng `toSet(SKU)` rồi coi kết quả là số giao dịch.** SKU phân biệt không phải số occurrences/order lines.
10. **Dedupe theo SKU trước khi cộng tiền.** Hai đơn hợp lệ có cùng SKU không được tự bỏ một đóng góp.
11. **Tin `groupingBy` tự sắp Map theo key.** Không có thứ tự Map được cam kết mặc định.
12. **Tin `toSet` trả TreeSet theo thứ tự.** Không có contract đó; dùng `toCollection(TreeSet::new)` nếu cần.
13. **Không định nghĩa comparator/normalization của SKU.** Có thể nhập hai SKU khác nhau hoặc giữ hai giá trị mà nghiệp vụ coi trùng.
14. **Coi `List.copyOf` là deep-copy dữ liệu.** Các phần tử bên trong vẫn có thể mutable nếu model không bất biến.
15. **Quên `Collectors.filtering/flatMapping` chỉ có từ Java 9.** Project target Java 8 sẽ không biên dịch.
16. **Biến `null` thành `Stream.empty()` vô điều kiện.** Có thể che parser bug hoặc nguồn thiếu.
17. **Dùng `groupingBy` với classifier trả null mà không validate.** Có thể ném lỗi, không tự có null-key group.
18. **Coi `BigDecimal.ZERO` là bằng chứng không có doanh thu.** Nó chỉ là identity của reduction với những phần tử đã được chuyển tới downstream.
19. **Không phân biệt count Order, count LineItem và count SKU distinct.** Đối soát sai grain.
20. **Tạo stream từ collection live thay đổi trong lúc collect.** Kết quả không có snapshot nhất quán.
21. **Chia sẻ mutable accumulator bên ngoài collector với parallel Stream.** Có nguy cơ race và sai kết quả.
22. **Giả sử parallel luôn nhanh.** Group hot key, nhiều TreeSet, memory allocation và combiner có thể chậm.
23. **Tin `groupingByConcurrent` giữ order List trong từng group.** Không nên dựa vào encounter order đó.
24. **Không tính fanout của flatMapping.** Một Order có thể sinh hàng nghìn LineItem, tăng RAM và tải downstream.
25. **Chạy remote lookup trong mapper cho mọi record không giới hạn.** Gây N+1 requests, timeout, backpressure và kết quả thiếu tính tái hiện.
26. **Gửi side effects/ACK từ mapper hoặc predicate.** Khi lỗi/retry/parallel, hành vi không có transaction end-to-end.
27. **Coi `collect` thành công là sink đã commit.** Kết quả có thể mới ở RAM.
28. **Chỉ gom nhóm local ở mỗi worker rồi coi là global report.** Cần shuffle/merge theo key ở hệ phân tán.
29. **Cộng local averages để lấy global average.** Phải merge sum + count hoặc weighted statistics.
30. **Cộng local distinct counts của các phân vùng có SKU trùng.** Exact distinct cần merge sets hoặc phương pháp khác có chứng cứ.
31. **Quên required side outputs khi filter invalid.** Bản ghi bị loại có thể cần DLQ/quarantine/audit và checkpoint.
32. **Cho rằng empty group có nghĩa không bao giờ có record tương lai.** Trong streaming, late event và correction có thể thay kết quả.
33. **Tái dùng Stream đã collect để tính chỉ số thứ hai.** Stream one-shot; tạo stream mới hoặc một collector đủ số liệu.
34. **Không xác định source/rule/reference version khi replay.** Hai lần chạy lại có thể cho kết quả khác dù code pipeline giống nhau.
35. **Chỉ so tổng toàn hệ, không đối soát từng vùng.** Một vùng thiếu và vùng khác thừa có thể bù trừ, che lỗi.
36. **Không phân biệt “không có key” với “key có empty downstream result”.** Dễ làm sai API/data contract.

## 29. Checklist trước khi dùng các collector adapters trong DATA_PROCESSING

- [ ] Đã xác định **đề bài nghiệp vụ, grain của input và output**.
- [ ] Biết target Java hỗ trợ `mapping` (Java 8) và `filtering/flatMapping` (Java 9+).
- [ ] Có sơ đồ type của từng tầng `Order → LineItem → SKU/amount`.
- [ ] Classifier của `groupingBy` cần những metadata nào trước khi mapping?
- [ ] Đã quyết định filter **trước grouping** hay **ở downstream** theo yêu cầu giữ/loại nhóm.
- [ ] Nếu phải hiển thị tất cả dimension keys, có bước join catalog hoặc fill missing rõ ràng.
- [ ] `mapping` dùng cho **1→1**, không dùng thay thế flatMapping của List lồng nhau.
- [ ] `flatMapping` dùng cho **0..N** và nguồn stream con có lifecycle/resource rõ.
- [ ] Các predicate cấp Order đặt trước `flatMapping`; predicate cấp LineItem đặt sau.
- [ ] Nếu cần cả hai, đã kết hợp **hai tầng filtering** đúng nghĩa.
- [ ] Downstream cuối đúng kiểu: `toList`, `toSet`, `TreeSet`, `counting` hay `reducing`.
- [ ] Đã định nghĩa null/missing/invalid handling, không im lặng bỏ lỗi bắt buộc phải kiểm toán.
- [ ] Có source identity và business dedup key; không dùng SKU distinct thay cho event dedup.
- [ ] Nếu dùng comparator/normalizer, định nghĩa version và thử các cặp giá trị tương đương.
- [ ] Map key, Set key và output serialization có thứ tự deterministic khi cần xuất report.
- [ ] Đã kiểm tra empty source, group có record bị lọc hết, group có empty nested list.
- [ ] Có tests chứng minh khác biệt giữa `stream.filter` và `Collectors.filtering`.
- [ ] Có tests cho `flatMapping` một Order sinh 0, 1 và nhiều dòng.
- [ ] Có tests cho duplicate SKU nhưng các line amounts vẫn phải được cộng nếu hợp lệ.
- [ ] Có kiểm tra kiểu số, scale/rounding/overflow và identity của reducer.
- [ ] Source/input snapshot, rule và reference versions được chốt nếu cần replay.
- [ ] Mapper/predicate không làm side effects nghiệp vụ và có tính thuần khi cần.
- [ ] Parallel collectors tuân thủ accumulator/combiner semantics; không ghi shared mutable state sai cách.
- [ ] Có ngân sách RAM cho grouping, Set/TreeSet, List và fanout của flatMapping.
- [ ] Nếu pipeline có I/O, có hạn mức in-flight/timeout/backpressure và chính sách retry rõ.
- [ ] Đã phân biệt collector local trong JVM với global distributed grouping/shuffle/merge.
- [ ] Với batch, chỉ publish khi đủ chunk/side outputs và kết quả đã commit.
- [ ] Với streaming, có event time, window, checkpoint, late/correction policy riêng ngoài Java Collector.
- [ ] Có data quality counts theo các cấp: orders, lines, valid lines, distinct SKU và output groups.
- [ ] Có validation/reconciliation theo từng region/tenant, không chỉ global total.
- [ ] Java 17 example và các trường hợp đầu vào rỗng/null/duplicate/invalid đều có expected outcomes rõ.
- [ ] Không đánh dấu pipeline hoàn tất chỉ vì collector đã tạo một Map trong RAM.

## 30. Bản đồ lựa chọn nhanh và tổng kết

Khi gặp một yêu cầu mới, có thể chọn theo câu hỏi sau:

| Câu hỏi | Hướng giải quyết |
|---|---|
| “Tôi muốn lấy trường `id` thay vì cả Order trong mỗi group.” | `groupingBy(region, mapping(Order::id, toList()))` |
| “Tôi muốn lọc Order trước khi có bất kỳ group nào.” | `stream.filter(predicate).collect(groupingBy(...))` |
| “Tôi muốn các group có Order nhưng không đạt điều kiện vẫn xuất hiện rỗng.” | `groupingBy(region, filtering(predicate, downstream))` |
| “Mỗi Order có nhiều LineItem; tôi muốn gộp LineItem trực tiếp.” | `groupingBy(region, flatMapping(o -> o.lines().stream(), downstream))` |
| “Chỉ lấy LineItem hợp lệ của Order đã thanh toán.” | `filtering(Order::paid, flatMapping(..., filtering(LineItem::valid, ...)))` |
| “Tôi cần một Set SKU có thứ tự theo mỗi vùng.” | `flatMapping(..., mapping(LineItem::sku, toCollection(TreeSet::new)))` |
| “Tôi cần tổng tiền theo vùng, không cần giữ từng line item.” | `filtering + flatMapping + mapping(amount, reducing(ZERO, add))` |
| “Tôi cần mọi vùng kể cả không xuất hiện trong nguồn.” | Tính bằng collector rồi **join/fill từ dimension catalog**, không chỉ groupingBy |
| “Tôi cần đếm dòng hợp lệ và đếm đơn riêng.” | Dùng các downstream tương ứng hoặc một collector tích lũy nhiều metrics theo đúng grain |
| “Tôi cần kết quả toàn cluster và exactly-once sau crash.” | Collector **không đủ**; thêm partition/shuffle, checkpoint, state, idempotent sink và publication |
| “Tôi cần truy ra vì sao record bị loại.” | Validate thành kết quả có reason, durable side output/audit và đối soát |
| “Tôi muốn replay cùng báo cáo.” | Chốt source snapshot, schema/rule/reference versions và result manifest |

Một cách đọc dễ nhớ:

~~~text
NƠI TẠO NHÓM?
  groupingBy(...) / partitioningBy(...)

GIỮ PHẦN TỬ NÀO?
  filtering(predicate, downstream)

MỖI PHẦN TỬ SINH BAO NHIÊU PHẦN TỬ?
  mapping     -> 1
  flatMapping -> 0..N

LẤY GIÁ TRỊ GÌ?
  mapping(valueExtractor, downstream)

TÍCH LŨY BẰNG GÌ?
  toList / toSet / toCollection / counting / reducing

CÔNG BỐ VÀ KHÔI PHỤC THẾ NÀO?
  source snapshot + validation + durable sink + idempotency
  + checkpoint/commit + output version (ngoài Collector)
~~~

**Ghi nhớ:** `Collectors.mapping` giúp **biến đổi** giá trị ở tầng downstream, `Collectors.filtering` giúp **lọc trong một nhóm đã được nhận diện**, và `Collectors.flatMapping` giúp **trải một phần tử thành nhiều giá trị** trước khi tích lũy. Sức mạnh của chúng nằm ở **tổ hợp theo đúng cấp dữ liệu**: nhóm theo Order, lọc Order, trải thành LineItem, lọc LineItem, lấy SKU hoặc amount rồi gom theo business contract. Trong **DATA_PROCESSING**, hãy luôn nối cách viết Collector với **định danh sự kiện, trạng thái rỗng/thiếu, tài nguyên, khả năng replay, tính kết hợp của aggregate và điều kiện công bố kết quả**. Viết ngắn bằng Stream API là hữu ích, nhưng **tính đúng của dữ liệu và khả năng kiểm chứng** mới là điều quyết định.




