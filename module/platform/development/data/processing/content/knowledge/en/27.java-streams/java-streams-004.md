# Làm phẳng bằng flatMap hoặc mapMulti

> **Chương:** Java Stream  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích khác biệt giữa **`map` (một đầu vào → một đầu ra)** và **`flatMap`/`mapMulti` (mỗi đầu vào → không, một hoặc nhiều đầu ra)**.
2. Viết `Stream.flatMap` để trải phẳng danh sách con, dữ liệu lồng nhau, kết quả tra cứu trả nhiều bản ghi hoặc `Optional` thành luồng phần tử.
3. Viết `Stream.mapMulti` (có từ Java 16; dùng trong Java 17) với `Consumer<R>` để **phát trực tiếp 0..N phần tử** mà không nhất thiết tạo `Stream` con ở mã ứng dụng cho mỗi đầu vào.
4. So sánh tính phù hợp của hai API theo kiểu dữ liệu, độ phức tạp biểu đạt, khả năng bảo toàn ngữ cảnh nguồn, chi phí cấp phát, lỗi và giới hạn thực thi.
5. Kiểm soát **kiểu generic** của `mapMulti`, biến thể `flatMapToInt/Long/Double` và `mapMultiToInt/Long/Double`, cùng cách xử lý `null` và `Optional`.
6. Viết ví dụ Java 17 làm phẳng `Order → List<OrderLine> → LineContribution` bằng cả hai cách, đối chiếu `SUM/COUNT/units` từng khách với thuật toán vòng lặp độc lập.
7. Nhận diện rủi ro **nhân bản đóng góp**, biến một join một-nhiều thành phép tổng doanh thu sai, và các ranh giới của pipeline lazy, short-circuit, parallel, streaming, batch, state và checkpoint.
8. Thiết kế kiểm thử cho danh sách con rỗng, nhiều phần tử, null, thứ tự, lỗi chuyển kiểu, duplicate ID, retry, bộ nhớ và đầu ra theo group.

## 2. Bài toán: dữ liệu ở dạng lồng nhau nhưng báo cáo cần một dòng cho mỗi phần tử con

Một API trả về **danh sách đơn hàng**, mỗi đơn chứa từ 0 đến nhiều dòng hàng:

```text
Order o-01
  customerId = c-01
  status = PAID
  lines = [
    {lineId=l-01, quantity=2, unitPrice=10.00},
    {lineId=l-02, quantity=1, unitPrice=15.00}
  ]

Order o-02
  customerId = c-02
  status = PAID
  lines = [
    {lineId=l-03, quantity=3, unitPrice=5.00}
  ]

Order o-03
  status = PENDING
  lines = [...]

Order o-04
  status = PAID
  lines = []
```

Nếu muốn tính doanh thu theo **từng dòng hàng đã thanh toán**, cấu trúc đầu vào `List<Order>` chưa phải dạng thuận tiện nhất: `Order` chứa một danh sách `lines`. Ta muốn tạo `Stream<LineContribution>`:

```text
(o-01,c-01,l-01, quantity=2, amount=20.00)
(o-01,c-01,l-02, quantity=1, amount=15.00)
(o-02,c-02,l-03, quantity=3, amount=15.00)
...
```

Chú ý: `o-04` có **0 dòng**, không tạo contribution; `o-03` đang PENDING nên không đóng góp doanh thu, dù dữ liệu của nó vẫn có thể phải được kiểm tra schema theo hợp đồng.

Đây là thao tác **flattening**: biến cấu trúc cha–con thành luồng bản ghi phẳng, trong đó một đầu vào có thể sinh ra **0, 1 hoặc N phần tử**.

```mermaid
flowchart LR
    A["Stream<Order>"] --> B["Validate, filter / choose expansion"]
    B --> C{"Flatten"}
    C --> D["flatMap(order → Stream<LineContribution>)"]
    C --> E["mapMulti((order, out) → out.accept(...))"]
    D --> F["Stream<LineContribution>"]
    E --> F
    F --> G["groupBy(customerId)"]
    G --> H["SUM(amount), COUNT(lines), SUM(quantity)"]
```

**Flattening không đồng nghĩa aggregation.** `flatMap` và `mapMulti` thay đổi **số lượng/phạm vi phần tử** trong luồng; `collect`/`reduce` mới hợp nhất các phần tử đó thành kết quả.

## 3. So sánh nhanh map, flatMap và mapMulti

| API | Hàm nhận vào | Hàm tạo ra | Kiểu kết quả | Phù hợp |
|---|---|---|---|---|
| `map` | Một phần tử `T` | Đúng một `R`, kể cả khi `R` là List | `Stream<R>` | Chuẩn hóa, chiếu trường, biến đổi 1:1 |
| `flatMap` | Một phần tử `T` | Một `Stream<R>` có 0..N phần tử | `Stream<R>` sau khi trải | Dữ liệu con đã biểu diễn tốt bằng Stream, nhiều mức lồng nhau |
| `mapMulti` | Một `T` và `Consumer<R>` | Gọi `accept` 0..N lần | `Stream<R>` sau khi phát | Mỗi đầu vào sinh ít phần tử, lọc/phân nhánh và phát trực tiếp |

### Ví dụ kích thước đầu ra

Giả sử có ba đơn với số dòng `[2,0,3]`:

```text
map(Order::lines):
  Stream<List<Line>>:
    [line1,line2], [], [line3,line4,line5]
  Số PHẦN TỬ stream bên ngoài = 3.

flatMap(order -> order.lines().stream()):
  Stream<Line>:
    line1,line2,line3,line4,line5
  Số phần tử = 5.

mapMulti((order,out) -> for each line out.accept(line)):
  Stream<Line>:
    line1,line2,line3,line4,line5
  Số phần tử = 5.
```

**Đừng dùng `map` rồi ép kiểu/`toString` để xử lý dữ liệu lồng nhau.** `map` có thể tạo ra `Stream<List<Line>>` hợp lệ, nhưng nếu nghiệp vụ cần duyệt mọi `Line`, còn cần bước làm phẳng.

## 4. Hợp đồng của Stream.flatMap

Với `Stream<T>`, ý tưởng của `flatMap` là:

```java
<R> Stream<R> flatMap(
    Function<? super T, ? extends Stream<? extends R>> mapper
)
```

*Đây là chữ ký rút gọn để giải thích API, không phải khai báo mới trong dự án.*

Với mỗi phần tử `T`, mapper trả một luồng `Stream<R>`. `flatMap` nối các phần tử của luồng con vào luồng kết quả:

```java
List<List<String>> batches = List.of(
    List.of("p-01", "p-02"),
    List.of(),
    List.of("p-03")
);

List<String> ids = batches.stream()
    .flatMap(List::stream)
    .toList();
// ["p-01", "p-02", "p-03"]
```

### Một số chi tiết API dễ bỏ sót

- `flatMap` là **intermediate operation**: tạo pipeline lazy; thao tác thực tế diễn ra khi có terminal operation như `toList`/`collect`/`count`.
- Mỗi luồng con được `flatMap` sử dụng và **đóng** khi việc xử lý luồng con đó hoàn thành theo contract. Nếu mapper tạo Stream gắn tài nguyên, xem mục 21 về việc xử lý tài nguyên và lỗi.
- Nếu mapper của `flatMap` trả `null`, API xử lý nó **như luồng rỗng**, theo contract. Điều này không có nghĩa toàn bộ dữ liệu `null` trong các cấu trúc lồng nhau đều hợp lệ; nên chốt schema rõ và ưu tiên `Stream.empty()` để biểu đạt ý định.
- Mapper nên **không can thiệp nguồn** (*non-interfering*) và **không phụ thuộc trạng thái mutable bên ngoài** (*stateless*) đối với phần lớn thao tác Stream.
- Một Stream con sinh số phần tử rất lớn vẫn có thể tạo lượng công việc lớn; flatten không áp đặt quota hay bộ nhớ tối đa cho kết quả được collect.

### Mapper trả 0, 1 hoặc nhiều phần tử

```java
Stream<String> normalized = List.of("", " A ", " B,C ").stream()
    .flatMap(raw -> {
        if (raw.isBlank()) return Stream.empty();
        return Arrays.stream(raw.split(","))
            .map(String::strip)
            .filter(token -> !token.isEmpty());
    });
```

Đoạn minh họa cần import `Stream`, `Arrays`, `List`. Nó chỉ thể hiện flatten các token đơn giản, **không phải parser CSV tổng quát**: quoted comma/newline cần thư viện parser và provenance theo đúng hợp đồng dữ liệu.

## 5. Hợp đồng của Stream.mapMulti

`Stream.mapMulti` xuất hiện từ **Java 16**, do đó khả dụng với Java 17 của module. Ý tưởng chữ ký:

```java
<R> Stream<R> mapMulti(
    BiConsumer<? super T, ? super Consumer<R>> mapper
)
```

Thay vì trả một luồng con, callback nhận:

1. Phần tử nguồn `T`.
2. Một `Consumer<R> downstream` do Stream cung cấp.

Để phát một phần tử, gọi `downstream.accept(value)`. **Gọi 0 lần** nghĩa là phần tử nguồn không sinh kết quả; **gọi nhiều lần** nghĩa là sinh nhiều kết quả.

```java
List<List<String>> batches = List.of(
    List.of("p-01", "p-02"),
    List.of(),
    List.of("p-03")
);

List<String> ids = batches.stream()
    .<String>mapMulti((batch, out) -> {
        for (String id : batch) {
            out.accept(id);
        }
    })
    .toList();
// ["p-01", "p-02", "p-03"]
```

### Điều `mapMulti` không phải

- Không phải “phân luồng đa luồng” mặc dù tên có chữ `Multi`. Nó có thể hoạt động trong Stream tuần tự hoặc parallel tùy source/pipeline.
- Không phải một queue dùng lâu dài: **không được giữ tham chiếu `out` để gọi `accept` sau khi callback trả về** hoặc từ một task bất đồng bộ.
- Không tự bảo đảm output không trùng; mỗi lần `accept` tạo một phần tử trong luồng, kể cả khi cùng ID.
- Không tự quản lý source ACK, checkpoint, retry, window state, join hay side effect.
- Không nhất thiết luôn nhanh hơn `flatMap`. Cách triển khai mặc định trong đặc tả có thể dùng buffer nội bộ và `flatMap`; đặc tính hiệu năng cần đo trên đúng JDK, loại workload và terminal operation.

### Chú ý generic type inference

Khi `mapMulti` được gọi mà không có thông tin kiểu đích đủ rõ, Java có thể suy ra kiểu quá rộng như `Object`:

```java
List<String> tokens = List.of("a", "", "b").stream()
    .<String>mapMulti((s, out) -> {
        if (!s.isEmpty()) {
            out.accept(s);
        }
    })
    .toList();
```

`.<String>mapMulti` là **type witness** giúp trình biên dịch biết `R`. Điều này đặc biệt hữu ích khi pipeline còn tiếp tục bằng method chỉ tồn tại trên kiểu `R` hoặc khi gán kết quả `toList()`.

## 6. Phân biệt ba chiều: số phần tử, ngữ nghĩa và quyền sở hữu

Một thao tác flatten không chỉ là thay đổi kiểu `Stream<List<T>>` thành `Stream<T>`; nó còn thay đổi **đơn vị được đếm và đơn vị phát sinh hiệu lực**.

| Đang đo | Trước flatten | Sau flatten Order → Line |
|---|---|---|
| `count()` | Số đơn hàng | Số dòng hàng phát ra |
| `distinct()` | Đơn hàng khác nhau theo `equals/hashCode` | Dòng hàng khác nhau theo `equals/hashCode` |
| `limit(5)` | Năm đơn | Năm dòng hàng (có thể chưa đủ một đơn) |
| `groupingBy(customerId)` | Một đóng góp/đơn nếu `Order` được nhóm | Một đóng góp/dòng hàng |
| `SUM` | Có thể dùng total tiền đã chuẩn hóa của đơn | Tổng các dòng hàng; cần tránh double-count |
| `sourceOrdinal` | Chỉ số đơn trong nguồn | Cần giữ thêm `lineIndex/lineId` khi flatten |

Nếu muốn `COUNT(orders)`, không dùng số dòng sau flatten như câu trả lời; với đơn rỗng `o-04`, số dòng bằng 0 nhưng đơn vẫn tồn tại. Ngược lại, nếu muốn `COUNT(order_lines)`, nên flatten đúng lớp dữ liệu đó.

### Bảo toàn provenance khi làm phẳng

Khi một `Order` sinh nhiều `LineContribution`, mỗi phần tử đầu ra nên mang ít nhất:

```text
orderId, customerId, lineId, quantity, amount
```

Trong pipeline thật còn có thể cần `sourceId`, `sourceVersion`, `recordOrdinal`, `lineOrdinal`, `schemaVersion` và `ruleVersion`. Nếu chỉ phát `amount`, về sau sẽ khó truy ngược dòng nào gây lỗi tổng.

## 7. Bộ dữ liệu xuyên suốt: đơn hàng PAID, PENDING và danh sách rỗng

Chọn bảy đơn hàng đã chuẩn hóa:

| orderId | customerId | status | Dòng hàng (`quantity × unitPrice`) | Doanh thu hợp lệ |
|---|---|---|---|---:|
| `o-01` | `c-01` | PAID | `l-01: 2×10.00`, `l-02: 1×15.00` | 35.00 |
| `o-02` | `c-02` | PAID | `l-03: 3×5.00` | 15.00 |
| `o-03` | `c-01` | PENDING | `l-04: 7×100.00` | 0.00 |
| `o-04` | `c-01` | PAID | *(rỗng)* | 0.00 |
| `o-05` | `c-03` | PAID | `l-05: 1×8.50`, `l-06: 2×4.25` | 17.00 |
| `o-06` | `c-02` | PAID | `l-07: 1×6.00` | 6.00 |
| `o-07` | `c-03` | PAID | `l-08: 2×9.00` | 18.00 |

Đối với phép **flatten dòng hàng của đơn PAID**:

- Số đơn đầu vào = **7**.
- Số đơn PAID = **6**; PENDING = **1**.
- Số đơn PAID không có dòng = **1**.
- Số dòng `LineContribution` được phát = **7** (không phải 6 đơn, cũng không phải 8 dòng mọi trạng thái).
- Tổng số **đơn vị sản phẩm** `SUM(quantity)` = **12**.
- Tổng doanh thu `SUM(quantity × unitPrice)` = **91.00 USD**.

Kết quả theo khách:

| customerId | SUM(amountUsd) | COUNT(lines) | SUM(units) |
|---|---:|---:|---:|
| `c-01` | 35.00 | 2 | 3 |
| `c-02` | 21.00 | 2 | 4 |
| `c-03` | 35.00 | 3 | 5 |
| **Tổng** | **91.00** | **7** | **12** |

Các số trên là **oracle tính tay** để đối chiếu cả hai API. Đơn PAID rỗng không xuất hiện trong `COUNT(lines)`, nhưng nếu nghiệp vụ báo cáo `COUNT(paidOrders)` thì vẫn phải đếm nó ở tầng đơn.

## 8. Java 17 hoàn chỉnh: flatMap, mapMulti và oracle vòng lặp

Ví dụ sau tự chứa, không cần dependency ngoài Java 17. Chương trình:

1. Chốt nguồn là danh sách `Order` bất biến; mỗi `OrderLine` có định danh.
2. Validate **mọi đơn và mọi line** trước khi lọc `PAID`, tránh che dữ liệu PENDING sai schema.
3. Tạo `LineContribution` qua `flatMap`.
4. Tạo cùng kết quả qua `mapMulti`, trong đó filter `PAID` nằm ngay bên trong callback.
5. Đối chiếu toàn bộ danh sách contribution, thống kê theo khách và kết quả vòng lặp không dùng Stream.
6. Kiểm tra riêng số đơn PAID, đơn rỗng và các số kỳ vọng.

**Hợp đồng:** `orderId` duy nhất trong snapshot, `lineId` duy nhất bên trong từng đơn, `quantity > 0`, `unitPrice` là USD có đúng hai chữ số thập phân và không âm; `Order`, `OrderLine`, `LineContribution` đều là `record` với dữ liệu dùng trong ví dụ bất biến.

Lưu thành `FlattenOrdersExample.java`:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class FlattenOrdersExample {
    enum Status { PAID, PENDING }

    record OrderLine(
        String lineId,
        int quantity,
        BigDecimal unitPriceUsd
    ) {}

    record Order(
        String orderId,
        String customerId,
        Status status,
        List<OrderLine> lines
    ) {}

    record LineContribution(
        String orderId,
        String customerId,
        String lineId,
        long units,
        BigDecimal amountUsd
    ) {}

    record Stats(
        BigDecimal amountUsd,
        long lines,
        long units
    ) {
        Stats plus(Stats other) {
            return new Stats(
                amountUsd.add(other.amountUsd()),
                Math.addExact(lines, other.lines()),
                Math.addExact(units, other.units())
            );
        }
    }

    record Summary(
        Map<String, Stats> byCustomer,
        long totalLines,
        long totalUnits,
        BigDecimal totalAmountUsd
    ) {}

    static void requireText(String text, String field) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("MISSING_" + field);
        }
    }

    static Order checked(Order order) {
        if (order == null) {
            throw new IllegalArgumentException("NULL_ORDER");
        }
        requireText(order.orderId(), "ORDER_ID");
        requireText(order.customerId(), "CUSTOMER_ID");
        if (order.status() == null || order.lines() == null) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }

        Set<String> lineIds = new HashSet<>();
        for (OrderLine line : order.lines()) {
            if (line == null) {
                throw new IllegalArgumentException("NULL_LINE");
            }
            requireText(line.lineId(), "LINE_ID");
            if (!lineIds.add(line.lineId())
                    || line.quantity() <= 0
                    || line.unitPriceUsd() == null
                    || line.unitPriceUsd().signum() < 0
                    || line.unitPriceUsd().scale() != 2) {
                throw new IllegalArgumentException(
                    "INVALID_OR_DUPLICATE_LINE");
            }
        }
        return order;
    }

    static void validateUniqueOrders(List<Order> source) {
        Set<String> orderIds = new HashSet<>();
        for (Order order : source) {
            checked(order);
            if (!orderIds.add(order.orderId())) {
                throw new IllegalArgumentException(
                    "DUPLICATE_ORDER_ID");
            }
        }
    }

    static LineContribution contribution(
            Order order, OrderLine line) {
        BigDecimal amount = line.unitPriceUsd()
            .multiply(BigDecimal.valueOf(line.quantity()));
        return new LineContribution(
            order.orderId(),
            order.customerId(),
            line.lineId(),
            line.quantity(),
            amount
        );
    }

    // Cách A: với mỗi Order PAID tạo một Stream con.
    static List<LineContribution> viaFlatMap(List<Order> source) {
        return source.stream()
            .map(FlattenOrdersExample::checked)
            .filter(order -> order.status() == Status.PAID)
            .flatMap(order -> order.lines().stream()
                .map(line -> contribution(order, line)))
            .toList();
    }

    // Cách B: gọi downstream.accept 0..N lần trong callback.
    static List<LineContribution> viaMapMulti(List<Order> source) {
        return source.stream()
            .map(FlattenOrdersExample::checked)
            .<LineContribution>mapMulti((order, downstream) -> {
                if (order.status() != Status.PAID) {
                    return; // 0 contribution cho PENDING.
                }
                for (OrderLine line : order.lines()) {
                    downstream.accept(contribution(order, line));
                }
            })
            .toList();
    }

    // Oracle: vòng lặp thông thường, không dùng flatMap/mapMulti.
    static List<LineContribution> direct(List<Order> source) {
        List<LineContribution> result = new ArrayList<>();
        for (Order order : source) {
            checked(order);
            if (order.status() != Status.PAID) {
                continue;
            }
            for (OrderLine line : order.lines()) {
                result.add(contribution(order, line));
            }
        }
        return List.copyOf(result);
    }

    static Summary summarize(List<LineContribution> rows) {
        Map<String, Stats> totals = new HashMap<>();
        long lines = 0;
        long units = 0;
        BigDecimal amount = new BigDecimal("0.00");

        for (LineContribution row : rows) {
            Stats delta = new Stats(
                row.amountUsd(), 1L, row.units());
            totals.merge(row.customerId(), delta, Stats::plus);
            lines = Math.addExact(lines, 1L);
            units = Math.addExact(units, row.units());
            amount = amount.add(row.amountUsd());
        }
        return new Summary(
            Map.copyOf(totals), lines, units, amount);
    }

    static OrderLine line(
            String id, int quantity, String price) {
        return new OrderLine(
            id, quantity, new BigDecimal(price));
    }

    static Order order(
            String id, String customer, Status status,
            OrderLine... lines) {
        return new Order(
            id, customer, status, List.of(lines));
    }

    public static void main(String[] args) {
        List<Order> source = List.of(
            order("o-01", "c-01", Status.PAID,
                line("l-01", 2, "10.00"),
                line("l-02", 1, "15.00")),
            order("o-02", "c-02", Status.PAID,
                line("l-03", 3, "5.00")),
            order("o-03", "c-01", Status.PENDING,
                line("l-04", 7, "100.00")),
            order("o-04", "c-01", Status.PAID),
            order("o-05", "c-03", Status.PAID,
                line("l-05", 1, "8.50"),
                line("l-06", 2, "4.25")),
            order("o-06", "c-02", Status.PAID,
                line("l-07", 1, "6.00")),
            order("o-07", "c-03", Status.PAID,
                line("l-08", 2, "9.00"))
        );

        validateUniqueOrders(source);
        List<LineContribution> flat = viaFlatMap(source);
        List<LineContribution> multi = viaMapMulti(source);
        List<LineContribution> oracle = direct(source);

        Summary directSummary = summarize(oracle);
        Summary flatSummary = summarize(flat);
        Summary multiSummary = summarize(multi);

        // Dùng thêm Stream API để kiểm tra số đơn PAID,
        // không nhầm lẫn với số dòng sau flatten.
        long paidOrders = source.stream()
            .filter(o -> o.status() == Status.PAID)
            .count();
        long emptyPaidOrders = source.stream()
            .filter(o -> o.status() == Status.PAID)
            .filter(o -> o.lines().isEmpty())
            .count();

        // Phép tổng hợp Stream độc lập về traversal của rows.
        Map<String, Stats> streamGrouped = oracle.stream()
            .collect(Collectors.toMap(
                LineContribution::customerId,
                row -> new Stats(
                    row.amountUsd(), 1L, row.units()),
                Stats::plus
            ));

        if (!flat.equals(oracle)
                || !multi.equals(oracle)
                || !flatSummary.equals(directSummary)
                || !multiSummary.equals(directSummary)
                || !streamGrouped.equals(directSummary.byCustomer())
                || source.size() != 7
                || paidOrders != 6
                || emptyPaidOrders != 1
                || directSummary.totalLines() != 7
                || directSummary.totalUnits() != 12
                || directSummary.totalAmountUsd()
                    .compareTo(new BigDecimal("91.00")) != 0
                || !new Stats(new BigDecimal("35.00"), 2, 3)
                    .equals(streamGrouped.get("c-01"))
                || !new Stats(new BigDecimal("21.00"), 2, 4)
                    .equals(streamGrouped.get("c-02"))
                || !new Stats(new BigDecimal("35.00"), 3, 5)
                    .equals(streamGrouped.get("c-03"))) {
            throw new AssertionError("FLATTEN_RECONCILIATION_FAILED");
        }

        System.out.println(
            "Orders=" + source.size()
            + " PaidOrders=" + paidOrders
            + " EmptyPaidOrders=" + emptyPaidOrders);
        System.out.println(
            "Lines=" + directSummary.totalLines()
            + " Units=" + directSummary.totalUnits()
            + " Amount=" + directSummary.totalAmountUsd()
                .toPlainString());
        new TreeMap<>(directSummary.byCustomer())
            .forEach((customer, stats) ->
                System.out.println(customer
                    + " amount=" + stats.amountUsd().toPlainString()
                    + " lines=" + stats.lines()
                    + " units=" + stats.units()));
        System.out.println("flatMap == mapMulti == oracle: true");
    }
}
```

Đầu ra dự kiến:

```text
Orders=7 PaidOrders=6 EmptyPaidOrders=1
Lines=7 Units=12 Amount=91.00
c-01 amount=35.00 lines=2 units=3
c-02 amount=21.00 lines=2 units=4
c-03 amount=35.00 lines=3 units=5
flatMap == mapMulti == oracle: true
```

## 9. Mổ xẻ ví dụ: hai API cùng kết quả nhưng đường đi khác nhau

### Đường `flatMap`

```java
source.stream()
    .map(FlattenOrdersExample::checked)
    .filter(order -> order.status() == Status.PAID)
    .flatMap(order -> order.lines().stream()
        .map(line -> contribution(order, line)))
    .toList();
```

Một `Order` PAID được mở thành `Stream<OrderLine>`; mỗi line được chuyển sang `LineContribution`, giữ `orderId/customerId` của cha. Một `Order` có danh sách rỗng tạo luồng rỗng; PENDING bị filter trước khi flatten.

### Đường `mapMulti`

```java
source.stream()
    .map(FlattenOrdersExample::checked)
    .<LineContribution>mapMulti((order, downstream) -> {
        if (order.status() != Status.PAID) return;
        for (OrderLine line : order.lines()) {
            downstream.accept(contribution(order, line));
        }
    })
    .toList();
```

Không tạo `Stream` con rõ ràng cho mỗi đơn. Trong callback:

- PENDING → gọi `accept` **0 lần**.
- PAID với `lines=[]` → gọi **0 lần**.
- PAID với hai lines → gọi **2 lần**.

**Đừng gộp sai thứ tự validation:** cả hai cách đều `map(checked)` trước khi quyết định đóng góp. Nếu chỉ validate các line sau filter, đơn PENDING sai schema có thể bị giấu đi; đó là thay đổi business rule chứ không phải tối ưu kỹ thuật trung tính.

### Oracle và invariant

`direct(source)` dùng hai vòng `for`, không gọi `flatMap` hoặc `mapMulti`, để xác minh tất cả `LineContribution` theo thứ tự nguồn. `summarize` dùng `BigDecimal` và `Map.merge`; `Collectors.toMap` là phép kiểm tra bổ sung. Việc so **cả danh sách** và **`Stats` từng khách** giúp bắt lỗi nhân bản/bỏ dòng, sai customer ID và sai phép nhân tiền.

`List.toList()` của Stream trong Java 17 trả List không sửa được; **không** giả định có thể `remove` trực tiếp như một `ArrayList`. `List.copyOf` ở oracle cũng trả List không sửa được. Nếu pipeline cần mutate một working copy, tạo `new ArrayList<>(...)` rõ ràng.
## 10. Khi nào ưu tiên flatMap?

`flatMap` thường dễ đọc nhất khi mỗi phần tử **đã có một danh sách hoặc một Stream con** và phép biến đổi có thể viết ngắn gọn:

```java
List<String> allTags = orders.stream()
    .flatMap(order -> order.tags().stream())
    .toList();
```

*Đoạn trên giả định `orders` chứa đối tượng có `tags(): List<String>`; đây là mẫu minh họa, không phải kiểu `Order` của chương trình ở mục 8.*

### Các trường hợp phổ biến

1. **Flatten List của List:** `batches.stream().flatMap(List::stream)`.
2. **Flatten qua nhiều cấp:** đơn → line → discount, container → file → record.
3. **Mapper đã trả Stream:** `flatMap(this::queryToStream)` giúp nối tự nhiên với API hiện có.
4. **Optional đã có kết quả:** `Stream<Optional<T>>.flatMap(Optional::stream)` để lấy các giá trị hiện diện.
5. **Mỗi input sinh một Stream riêng có xử lý bổ sung:** `order.lines().stream().filter(...).map(...)`.

Một pipeline `flatMap` có thể cho thấy rõ **đường đi của phần tử con** và cho phép viết filter/map riêng trên Stream con. Nhưng phải quyết định liệu việc “mở” từng Stream con có chi phí đáng kể trong workload thật hay không.

### Lựa chọn không nên chỉ dựa trên số dòng code

`flatMap` không mặc định sai hoặc chậm. Nó có thể phù hợp hơn `mapMulti` khi cần ghép các pipeline con có nhiều thao tác, khi nguồn đã là Stream hoặc khi sự rõ ràng quan trọng hơn lợi ích cấp phát nhỏ.

Ngược lại, nếu tất cả callback chỉ là:

```java
.flatMap(order -> order.lines().stream())
```

thì dùng `mapMulti` có thể tránh tạo một Stream con rõ ràng cho mỗi đơn ở **mã người dùng**, nhưng phải đánh giá theo implementation JDK và số phần tử thực.

## 11. Khi nào ưu tiên mapMulti?

`mapMulti` đặc biệt dễ diễn đạt khi một phần tử có thể:

- Không sinh kết quả, tương đương filter.
- Sinh một kết quả, tương đương map có điều kiện.
- Sinh vài kết quả bằng một vòng lặp ngắn.
- Chọn nhánh để phát các dạng kết quả khác nhau cùng kiểu `R`.

Ví dụ chuyển các dòng văn bản thành `int` mà không tạo Stream con:

```java
List<Integer> ids = List.of("10", "", "20").stream()
    .<Integer>mapMulti((raw, downstream) -> {
        if (!raw.isBlank()) {
            downstream.accept(Integer.parseInt(raw));
        }
    })
    .toList();
// [10, 20]
```

**Chú ý:** `Integer.parseInt` vẫn ném lỗi với dữ liệu như `"abc"`. Không đặt `catch(Exception ignored)` rồi âm thầm loại bỏ input sai nếu business contract phải ghi nhận lỗi.

### Phân nhánh thành nhiều bản ghi

Một event có thể tạo 0..2 hành động **dữ liệu**:

```java
record Alert(String kind, String id) {}

List<Alert> alerts = List.of("warn-1", "error-2").stream()
    .<Alert>mapMulti((raw, out) -> {
        if (raw.startsWith("warn-")) {
            out.accept(new Alert("WARN", raw));
        }
        if (raw.startsWith("error-")) {
            out.accept(new Alert("ERROR", raw));
            out.accept(new Alert("AUDIT", raw));
        }
    })
    .toList();
```

Kết quả gồm một alert WARN và hai alert ERROR/AUDIT của sự kiện thứ hai. Đây chỉ là **tạo dữ liệu sự kiện trong Stream**; `out.accept` không đồng nghĩa đã gửi email, đã ghi broker hoặc đã commit audit vào database.

### Không giữ downstream Consumer sang lúc khác

Sai ý tưởng:

```java
// Pseudocode SAI: sử dụng downstream sau khi mapper kết thúc.
stream.mapMulti((value, out) -> {
    executor.submit(() -> out.accept(transform(value)));
});
```

Callback của `mapMulti` phải phát phần tử **ngay trong lần gọi hiện tại**. Không gửi `out` qua thread/background task, không lưu nó vào biến static/field và không dùng nó sau khi mapper trả về. Nếu cần async I/O, hãy dùng một API bất đồng bộ có completion/ordering/backpressure rõ rồi biến **kết quả đã hoàn tất** thành Stream ở ranh giới thích hợp.

## 12. Kiểu generic, type witness và xử lý nhiều kiểu đầu ra

`mapMulti` thường cần thông tin kiểu `R` tường minh vì Java chỉ nhìn thấy lời gọi `out.accept` bên trong lambda. Khi chuỗi pipeline thiếu target typing rõ, compiler có thể suy luận `Object`.

```java
List<Integer> result = List.of("1", "", "2").stream()
    .<Integer>mapMulti((text, out) -> {
        if (!text.isEmpty()) out.accept(Integer.valueOf(text));
    })
    .toList();
```

Dấu `.<Integer>` chỉ ra rõ kiểu đầu ra. Với `flatMap`, kiểu thường suy ra từ `Stream<Integer>` mà mapper trả về:

```java
List<Integer> result = List.of("1", "", "2").stream()
    .flatMap(text -> text.isEmpty()
        ? Stream.<Integer>empty()
        : Stream.of(Integer.valueOf(text)))
    .toList();
```

### Không nên phát các kiểu khác nhau không có hợp đồng chung

```java
// Pseudocode đáng ngờ: vừa số nguyên vừa chuỗi,
// khiến downstream khó giữ schema ổn định.
.<Object>mapMulti((raw, out) -> {
    out.accept(123);
    out.accept("123");
})
```

Trong pipeline `DATA_PROCESSING`, nên định nghĩa type chung như `ValidationResult` hoặc sealed interface nếu thực sự cần các biến thể, để compile-time type kiểm tra được kết quả. Ví dụ:

```java
sealed interface ParseOutcome
    permits Accepted, Rejected {}

record Accepted(long amountMinor) implements ParseOutcome {}
record Rejected(String errorCode) implements ParseOutcome {}

List<ParseOutcome> outcomes = List.of("100", "bad").stream()
    .<ParseOutcome>mapMulti((raw, out) -> {
        try {
            out.accept(new Accepted(Long.parseLong(raw)));
        } catch (NumberFormatException ex) {
            out.accept(new Rejected("INVALID_AMOUNT"));
        }
    })
    .toList();
```

Ví dụ trên giữ lỗi như **dữ liệu** để phục vụ quarantine, thay vì im lặng bỏ mọi chuỗi không parse được. Nó chưa đầy đủ rule tiền tệ (currency, scale, overflow hoặc format), chỉ minh họa typed result.

## 13. Null, Optional và danh sách con vắng mặt

Dữ liệu nguồn thực tế có thể có:

1. `lines=[]`: danh sách hợp lệ nhưng rỗng.
2. `lines=null`: dữ liệu thiếu hoặc vi phạm schema, tùy hợp đồng.
3. `line=null`: phần tử trong danh sách bị lỗi.
4. `Optional.empty()`: kết quả tra cứu **không có giá trị** nhưng có thể là trường hợp hợp lệ.
5. Một record con có trạng thái không đủ điều kiện được phát.

**Đừng mặc định tất cả năm trường hợp đều là “không có contribution”.** Trong ví dụ mục 8, `lines=null` hoặc `line=null` là lỗi validation, còn `lines=[]` là hợp lệ.

### Null list — chọn reject hay coi như rỗng

Khi hợp đồng nói `null` = “không có dòng”, ta *có thể* viết:

```java
.flatMap(order -> order.lines() == null
    ? Stream.<OrderLine>empty()
    : order.lines().stream())
```

Nhưng nếu `null` báo lỗi dữ liệu, dòng code này **che lỗi**. Cần validate và quarantine thay vì quy đổi sai thành rỗng.

### Optional.stream trong Java 9+

```java
List<Optional<String>> lookups = List.of(
    Optional.of("c-01"),
    Optional.empty(),
    Optional.of("c-02")
);

List<String> customers = lookups.stream()
    .flatMap(Optional::stream)
    .toList();
// [c-01, c-02]
```

`Optional::stream` tạo Stream có 0 hoặc 1 phần tử. Nếu business cần ghi nhận `REFERENCE_NOT_FOUND` cho mỗi `Optional.empty()`, không được chỉ làm phẳng rồi mất luôn source ID; phải mang một `LookupResult` chứa locator và outcome.

### Stream.ofNullable và null mapper

`Stream.ofNullable(x)` (Java 9+) tạo luồng 0 phần tử nếu `x == null`, 1 phần tử nếu khác null. `flatMap` cũng coi mapper trả `null` như luồng rỗng theo contract. Dù vậy, người học nên dùng `Optional`, `Stream.empty()` hoặc error type theo chính sách, không dựa vào tính “nuốt null” để biến dữ liệu sai thành success.

Trong `mapMulti`, callback phát `out.accept(null)` về mặt kiểu có thể được chấp nhận nhưng downstream collector/operation có thể từ chối null. Ngược lại, callback không gọi `accept` mới là “phát 0 phần tử”. Phân biệt **một phần tử có giá trị null** với **không có phần tử nào**.

## 14. Làm phẳng nhiều cấp mà không đánh mất thông tin của cha

Một mô hình ba cấp:

```text
Department
 ├── Team
 │    ├── Member
 │    └── Member
 └── Team
      └── Member
```

Muốn trả `MemberReference(departmentId,teamId,memberId)`, cần mang đủ hai parent ID.

Ví dụ rút gọn với các record Java 17:

```java
record Member(String id) {}
record Team(String id, List<Member> members) {}
record Department(String id, List<Team> teams) {}
record MemberReference(
    String departmentId, String teamId, String memberId) {}
```

Cách `flatMap` giữ context qua lambda lồng:

```java
List<MemberReference> refs = departments.stream()
    .flatMap(dep -> dep.teams().stream()
        .flatMap(team -> team.members().stream()
            .map(member -> new MemberReference(
                dep.id(), team.id(), member.id()))))
    .toList();
```

Cách `mapMulti` phát trực tiếp:

```java
List<MemberReference> refs = departments.stream()
    .<MemberReference>mapMulti((dep, out) -> {
        for (Team team : dep.teams()) {
            for (Member member : team.members()) {
                out.accept(new MemberReference(
                    dep.id(), team.id(), member.id()));
            }
        }
    })
    .toList();
```

Đoạn code minh họa giả định `departments: List<Department>` đã được khởi tạo và mọi danh sách không null. Nếu cần validate source, thực hiện trước khi flatten.

### Flatten chỉ những gì có nghĩa

Không nhất thiết **mọi** cấp đều nên làm phẳng. Nếu nghiệp vụ tính `COUNT(departments)` hoặc `COUNT(teams)`, flatten tới Member sẽ thay đơn vị đếm. Với dữ liệu nhiều-nhiều, flatten có thể tạo nhiều `MemberReference` cho cùng member trong các team khác nhau; cần quyết định uniqueness theo `(departmentId,teamId,memberId)` hay `memberId`.

## 15. Các biến thể primitive: flatMapToInt và mapMultiToInt

Nếu mỗi bản ghi sinh các giá trị số nguyên/thực và cần aggregate, Java Stream có phiên bản primitive giúp tránh một số chi phí boxing:

- `flatMapToInt`, `flatMapToLong`, `flatMapToDouble` trả `IntStream`, `LongStream`, `DoubleStream`.
- `mapMultiToInt`, `mapMultiToLong`, `mapMultiToDouble` phát trực tiếp primitive consumer và trả primitive stream.
- `mapToInt`/`mapToLong` chỉ biến **một** phần tử thành **một** primitive; không flatten 0..N.

### Ví dụ đếm tổng số đơn vị hàng PAID

Với `source` và các kiểu ở mục 8:

```java
int unitsViaFlatMap = source.stream()
    .filter(order -> order.status() == Status.PAID)
    .flatMapToInt(order -> order.lines().stream()
        .mapToInt(OrderLine::quantity))
    .sum();

int unitsViaMapMulti = source.stream()
    .mapMultiToInt((order, out) -> {
        if (order.status() == Status.PAID) {
            for (OrderLine line : order.lines()) {
                out.accept(line.quantity());
            }
        }
    })
    .sum();
// Cùng bằng 12 với dữ liệu mẫu.
```

Lưu ý hai đoạn tập trung vào flatten/aggregate, giả định input đã qua validation như ví dụ chính. Trong pipeline thực, validate phải được bố trí nhất quán, không chỉ tin số `quantity` hợp lệ.

### Tràn số và tiền tệ

`IntStream.sum()` hay `LongStream.sum()` không tự bảo đảm báo lỗi khi tràn; một lượng hàng lớn có thể cần `long` và `Math.addExact` hoặc `BigInteger`. Không chuyển tiền USD sang `double` để chạy `mapMultiToDouble` nếu cần đối soát chính xác theo tiền tệ. Có thể lưu **minor units** theo `long` nếu quy tắc currency/scale và giới hạn tràn được kiểm soát.

## 16. Thứ tự, kết quả ổn định và tác động của unordered source

Một `List<Order>` trong Java có **encounter order**. Nếu dùng `stream()` tuần tự, `flatMap` hoặc `mapMulti` phát các phần tử con theo thứ tự được mapper/callback tạo. Trong ví dụ chính, các dòng giữ thứ tự đơn hàng rồi thứ tự line của từng đơn.

```text
source List:
  o-01: l-01, l-02
  o-02: l-03
  o-03: PENDING
  o-04: []
  o-05: l-05, l-06
  o-06: l-07
  o-07: l-08

flatten output:
  l-01, l-02, l-03, l-05, l-06, l-07, l-08
```

### Khi nào thứ tự không đáng tin?

- Duyệt `HashSet`/`HashMap` không có cam kết encounter order ổn định.
- Dùng `unordered()` có thể bỏ bảo đảm encounter order ở các thao tác sau.
- `parallelStream().forEach` không bảo đảm callback được gọi đúng thứ tự encounter.
- Các operation/collector hoặc sink ngoài có thể không giữ thứ tự dù upstream Stream có order.
- Khi nhiều task/enrichment hoàn thành bất đồng bộ, thứ tự completion không tự là thứ tự event time hay version.

Nếu cần deterministic output cho file hoặc checksum, dùng khóa sắp xếp **đã định nghĩa trong nghiệp vụ**, ví dụ `(orderId,lineOrdinal)` hoặc `(eventTime,eventId)` và sort theo comparator. Không coi `HashMap` iteration order là một phần của hợp đồng.

### Đừng dùng thứ tự để thay idempotency

Hai bản sao cùng `lineId` ở hai vị trí khác nhau vẫn được `flatMap`/`mapMulti` phát hai lần. `sorted()` chỉ đổi vị trí, không làm duplicate biến mất. `distinct()` dùng `equals/hashCode` và giữ state, chưa chắc đúng khóa business. Cần dedup theo `(source,eventId,lineId,revision)` hoặc ledger theo hợp đồng.

## 17. Lazy evaluation, short-circuit và chi phí mở rộng

Cả `flatMap` và `mapMulti` là **intermediate operations**. Chúng không chạy chỉ vì ta khai báo pipeline:

```java
Stream<LineContribution> pipeline = source.stream()
    .flatMap(order -> order.lines().stream()
        .map(line -> contribution(order, line)));

// Chưa thực hiện terminal operation.
// Giả sử source đã validate và ví dụ chỉ làm rõ tính lazy.
long count = pipeline.count(); // Bây giờ mới thực thi pipeline.
```

### Short-circuit không phải cam kết mapper chỉ xử lý đúng N phần tử

`findFirst`, `anyMatch` và `limit` có thể dừng một pipeline sớm. Nhưng cách các thao tác flatten tiến hành một **Stream con** hoặc một **callback mapMulti** là chi tiết phải cẩn thận:

- `mapMulti` callback có thể phát nhiều phần tử trong một lần gọi. `Consumer` do `mapMulti` nhận **không cung cấp tín hiệu “downstream đã đủ”** ở kiểu API, nên không được dựa vào `limit(5)` để bảo đảm callback không tạo hơn năm output.
- Mô tả implementation mặc định của `mapMulti` cho phép gom các kết quả mapper vào buffer rồi làm phẳng, vì vậy một input có triệu phần tử con vẫn có thể gây allocation hoặc công việc lớn trước khi downstream nhận đủ.
- `flatMap` với Stream con rất lớn cũng không phải công cụ áp quota; khả năng hủy sớm/phát từng phần tử phụ thuộc operation và implementation trong giới hạn contract.
- Khi terminal operation là `count()` hoặc `findFirst()`, không được nhét mutation/ghi database quan trọng vào `peek`/mapper rồi giả định mỗi input được thực thi đúng một lần.

**Nếu cần xử lý giới hạn N phần tử theo nghĩa nghiệp vụ**, hãy biểu diễn limit tại đúng tầng dữ liệu, rồi kiểm chứng event coverage, không chỉ đặt `limit` cuối pipeline và suy rằng toàn bộ upstream chi phí cũng bị giới hạn.

## 18. Side effect trong mapper, mapMulti callback và parallel Stream

Ví dụ nguy hiểm:

```java
// Pseudocode KHÔNG NÊN: gửi tiền hoặc ghi DB trong mapper.
source.parallelStream()
    .<LineContribution>mapMulti((order, out) -> {
        for (OrderLine line : order.lines()) {
            database.incrementRevenue(order.customerId(),
                line.unitPriceUsd().multiply(
                    BigDecimal.valueOf(line.quantity())));
            out.accept(contribution(order, line));
        }
    })
    .count();
```

Vì Stream có thể thực thi song song, bị hủy sớm hoặc được cấu trúc để tránh một số thao tác trung gian theo quy tắc optimization, logic side effect quan trọng **không được dựa vào số lần gọi mapper**. Ngoài ra, database write đang nằm ngoài transaction/source ACK; khi job retry có thể cộng trùng.

### Cách đúng về mặt phân lớp

1. **Flatten trong phép biến đổi thuần:** tạo dữ liệu `LineContribution`, không ghi side effect.
2. **Validate/dedup theo business ID** và group bằng phép tổng hợp có điều kiện rõ.
3. **Commit output** qua sink có idempotency, transaction hoặc absolute/versioned upsert.
4. **ACK/checkpoint** source sau khi hiệu lực an toàn theo giao thức.
5. Ghi metric attempts và effective contributions **tách riêng**.

### Parallel và shared state

Không viết:

```java
Map<String, BigDecimal> totals = new HashMap<>();
source.parallelStream().forEach(order -> {
    // SAI: HashMap mutable không đồng bộ giữa threads.
    totals.merge(order.customerId(),
        new BigDecimal("1.00"), BigDecimal::add);
});
```

Dùng collector/aggregation thích hợp hoặc thiết kế phân vùng và merge; với tiền tệ, ưu tiên `BigDecimal`/minor units rõ chính sách rounding. `mapMulti` không làm một callback trở nên thread-safe.

### Kiểm soát thứ tự và kết quả của parallel

Với Stream có encounter order và terminal `toList()`, kết quả theo contract giữ encounter order, nhưng không được suy ra **lệnh bên trong mapper** diễn ra theo thứ tự đó khi chạy parallel. Điều này rất quan trọng với `first/last`, CDC revision, API quota và side effect.
## 19. Hiệu năng và độ phức tạp: chọn API theo dữ liệu, không theo khẩu hiệu

Gọi `N` là số phần tử cha và `M` là **tổng số phần tử con được xét** trước/hoặc sau filter theo phạm vi được nêu. Nếu một phép flatten duyệt mỗi phần tử cha và con đúng một lần, chi phí xử lý thuần thường cỡ:

\[
T(N,M)=O(N+M)
\]

chưa tính chi phí mapper, chuẩn hóa tiền tệ, I/O, join và collector.

Điều đó không nói hai API có **cùng allocation profile**:

| Đặc điểm | `flatMap` | `mapMulti` |
|---|---|---|
| Mapper trả | Stream con | Gọi Consumer 0..N lần |
| Dễ ghép với API trả Stream | Có | Có thể phải viết vòng lặp hoặc adapter |
| Mã tạo Stream con cho từng parent | Thường có | Không bắt buộc ở mã người dùng |
| Một parent chỉ sinh 0..2 kết quả | Hợp lệ | Thường rất trực tiếp |
| Nhiều cấp lồng nhau | Dễ xâu chuỗi Stream con | Dùng nested loops/callback |
| Generic inference | Thường suy ra từ Stream con | Đôi khi cần `.<R>mapMulti` |
| Đóng Stream con gắn tài nguyên | `flatMap` có contract đóng stream con | `mapMulti` không nhận Stream con làm kết quả |
| Dùng với parallel | Theo contract Stream | Theo contract Stream; không tự an toàn side effect |
| Hiệu năng tuyệt đối | Phụ thuộc source/JDK/workload | Phụ thuộc source/JDK/workload/implementation |

### Đặc biệt: `mapMulti` không được cam kết “zero allocation”

Tài liệu API mô tả **default implementation** của `mapMulti` có thể dùng buffer và `flatMap` để biểu diễn kết quả. Một implementation được tối ưu có thể giảm overhead ở trường hợp mỗi input sinh ít phần tử, nhưng **không** được tuyên bố mọi JDK 17/collector/pipeline đều tránh allocation.

Cần đo trên **JDK mục tiêu**, với JIT warm-up, workload ổn định, heap/GC và cùng điều kiện đầu vào. Một benchmark rất nhỏ có thể bị overhead của test, compiler optimizations hoặc chi phí logging che khuất.

### Khi mỗi parent sinh hàng triệu child

`mapMulti` callback tạo tất cả output của một parent bằng cách liên tục gọi `accept`. Nếu implementation phải buffer các output đó, bộ nhớ tạm có thể rất lớn. `flatMap` từ Stream con có khả năng diễn đạt nguồn phát lười từng phần tử, nhưng không có bảo đảm tổng thể rằng mọi tổ hợp `flatMap + limit + collector` đều không giữ buffer.

Với dữ liệu quá lớn:
- Cân nhắc giới hạn số child bằng **hợp đồng nghiệp vụ**, không chỉ `limit` ở cuối.
- Không dùng `toList()` nếu mục tiêu chỉ là aggregate per key mà kết quả phẳng rất lớn.
- Kiểm soát số nhóm `U`, kích thước state, tài nguyên nguồn và chi phí terminal collector.
- Nếu cần xử lý phân tán, đo **network shuffle, skew, spill, checkpoint**, không chỉ nanosecond cho callback flatten.

## 20. Bộ nhớ: toList hay collect theo từng nhóm?

Với ví dụ mục 8, hai cách tạo `List<LineContribution>` rồi gọi `summarize` giúp đối chiếu dễ dàng. Nhưng trong batch thật, một triệu đơn có thể tạo mười triệu dòng, khiến `toList()` giữ nhiều object trung gian.

Có thể **flatten rồi group trực tiếp** để không lưu một List phẳng hoàn chỉnh:

```java
Map<String, Stats> totals = source.stream()
    .map(FlattenOrdersExample::checked)
    .filter(order -> order.status() == Status.PAID)
    .flatMap(order -> order.lines().stream()
        .map(line -> contribution(order, line)))
    .collect(Collectors.toMap(
        LineContribution::customerId,
        row -> new Stats(row.amountUsd(), 1L, row.units()),
        Stats::plus
    ));
```

Đây là code được thiết kế để đặt bên trong `FlattenOrdersExample` ở mục 8, nơi `Stats`/`contribution` đã được khai báo. Đổi `flatMap` sang `.<LineContribution>mapMulti(...)` ở phần giữa sẽ cho cùng ngữ nghĩa nếu giữ validation và điều kiện lọc.

**Bộ nhớ `groupBy` không bằng O(1) chỉ vì không có List trung gian.** Với `U` khóa khách hàng duy nhất, map tổng hợp thường cần bộ nhớ tương ứng `U`, cộng overhead của collector/allocator. Với hot key hoặc lượng khóa rất lớn, cần thiết kế partial aggregation, spill, partitioning hoặc external state.

### Dung lượng input và output

Một pipeline có thể có:
- `N=100.000` đơn.
- `M=2.000.000` dòng sau flatten.
- `U=8.000` khách khác nhau.

`toList()` giữ cỡ M phần tử phẳng, còn `collect(toMap)` giữ cỡ U nhóm (bỏ qua các buffer/phụ thuộc implementation). Nếu chỉ cần báo cáo theo khách, **không nhất thiết lưu tất cả `LineContribution` trong RAM**; nhưng để audit từng dòng, có thể cần ledger hoặc file versioned tách biệt.

## 21. Tài nguyên: Stream con, Files.lines và đóng nguồn

Streams gắn với file, socket, database cursor hoặc tài nguyên I/O có vòng đời khác với List trong RAM. `Stream` extends `AutoCloseable`, nhưng **terminal operation không tự đóng một outer resource stream**.

Ví dụ với file văn bản UTF-8:

```java
// Đặt trong phương thức có throws IOException và import
// java.nio.file.Files, java.nio.file.Path,
// java.nio.charset.StandardCharsets, java.util.stream.Stream.
try (Stream<String> fileLines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    long nonBlank = fileLines
        .filter(line -> !line.isBlank())
        .count();
    System.out.println(nonBlank);
}
```

Khi hoàn thành hoặc có exception, try-with-resources đóng `fileLines`. Với `flatMap`, các Stream **do mapper trả** được đóng theo contract khi xử lý xong; song vẫn phải đóng outer stream nguồn nếu nó sở hữu resource.

### Cẩn thận với Stream con mở file

```java
// Pseudocode minh họa:
// với mỗi path, mở một Stream<String> bằng Files.lines.
// Chỉ dùng nếu quản lý IOException, giới hạn tài nguyên và
// đóng outer Stream<Path> đúng theo contract.
paths.flatMap(filePath -> openLines(filePath))
     .forEach(this::handleLine);
```

Ở đây `openLines` phải có hợp đồng trả Stream có thể đóng và xử lý lỗi mở file; `handleLine` không nên tự tạo side effect không idempotent. Mẫu này không tự động thích hợp cho hàng triệu file/network connections.

### Đối với mapMulti

`mapMulti` không nhận một Stream con để có thể tự đóng sau callback. Nếu callback mở file/cursor, code callback phải tự bảo đảm đóng tài nguyên; tốt hơn nên tách đọc I/O ra khỏi thao tác flatten và dùng một adapter nguồn có vòng đời minh bạch.

### Lỗi I/O và việc đã emit một phần

Khi một mapper đã phát một số phần tử rồi ném `UncheckedIOException`, terminal operation có thể đã xử lý một phần đầu ra trong RAM hoặc đã chạy các side effect ở downstream. Không được coi “stream ném exception” nghĩa là sink chắc chắn chưa có hiệu lực. Cần transaction/idempotency/manifest khi ghi đầu ra thật.

## 22. FlatMap không sửa lỗi join một-nhiều hoặc bùng nổ cardinality

Trong pipeline dữ liệu, một `payment` đôi khi được làm giàu bằng nhiều bản ghi `customer_profile` từ một API. Dùng:

```java
// Pseudocode: mỗi payment có thể khớp nhiều profile.
payments.stream()
    .flatMap(payment -> profileLookup(payment.customerId())
        .stream()
        .map(profile -> join(payment, profile)));
```

thực hiện phép mở rộng **một-nhiều**. Nếu nghiệp vụ mong một payment khớp **đúng một** profile tại thời điểm giao dịch, việc phát tất cả profile là lỗi cardinality, không phải chỉ lựa chọn API.

Giả sử:
- `10.000` giao dịch cùng khách.
- `20` profile lịch sử của khách đó.
- Join không chọn phiên bản hiệu lực.

Kết quả có thể là:

\[
10.000\times20=200.000\text{ cặp}.
\]

Nếu sau join cộng `payment.amount` một lần cho **mỗi cặp**, doanh thu có thể bị nhân lên tới 20 lần.

### Phải chốt phép join trước khi flatten

1. Xác định key và tính duy nhất của bảng lookup.
2. Nếu cần profile theo thời điểm, chọn **as-of/temporal join** dựa trên event time và reference version.
3. Nếu hợp đồng yêu cầu đúng một profile, báo `JOIN_CARDINALITY_VIOLATION` khi có nhiều.
4. Nếu nghiệp vụ thực sự là một-nhiều, chốt đơn vị đếm và cách phân bổ doanh thu, không mặc định cộng nguyên số tiền trên mỗi bản ghi con.
5. Giữ source/payment ID và reference ID trong result để debug.
6. Đối soát số input, số matching keys và `output/input ratio`.

Thay `flatMap` bằng `mapMulti` **không sửa được lỗi business join**. Hai API đều có thể phát mọi cặp và nhân bản effect như nhau.

## 23. Batch hữu hạn: flatten theo chunk, không nhầm số record nguồn

Trong batch, có thể chia input thành các chunk có giới hạn:
 
```mermaid
flowchart LR
    S[(Immutable source snapshot)] --> C["Bounded chunks / source ranges"]
    C --> V["Validate all parent records"]
    V --> F["flatMap / mapMulti into child rows"]
    F --> A["Partial SUM/COUNT per group"]
    A --> M["Merge partials + reconcile"]
    M --> P["Versioned report publish"]
```

Một chunk có `1.000` Order và sinh `7.500` LineContribution là bình thường. **Không** so `recordsRead=1.000` trực tiếp với `flattenedCount=7.500` như thể đó là lỗi duplicate.

### Bất biến theo tầng

Với tất cả Order hợp lệ:

\[
\mathrm{ordersRead}=
\mathrm{paidOrders}+
\mathrm{otherStatusOrders}.
\]

Với đơn PAID, nếu không có lỗi child:

\[
\mathrm{emittedLines}=
\sum_{\mathrm{paid}\ o}|\mathrm{lines}(o)|.
\]

Nếu mọi dòng phát tạo đúng một `LineContribution`:

\[
\sum_k\mathrm{groupLineCount}[k]
=\mathrm{emittedLines}.
\]

Doanh thu:

\[
\sum_k\mathrm{groupAmount}[k]
=\sum_{\mathrm{paid}\ o}\sum_{\ell\in\mathrm{lines}(o)}
\ell.\mathrm{quantity}\times\ell.\mathrm{unitPrice}.
\]

Nếu có valid/rejected/duplicate và join expansion, cần thêm số đếm tương ứng, không lấy công thức đơn giản của dữ liệu mẫu để thay cho hợp đồng thật.

### Chunk retry

Khi chunk C7 có hai task attempt vì worker crash, cả hai có thể tạo cùng `LineContribution` và cùng `SUM/COUNT`. Coordinator chỉ nên nhận **một partial hợp lệ/chunk** hoặc dùng idempotent sink theo `(sourceSnapshotId,chunkId,reportVersion)`. Cách triển khai `flatMap`/`mapMulti` hoàn toàn không quyết định retry đúng hay sai.

Một báo cáo batch hoàn chỉnh cần manifest: input snapshot, chunk range, source/rule/reference version, recordsRead, childRowsEmitted, partial checksum và số nhóm hợp lệ. Chỉ publish khi đủ chunk và reconciliation PASS.

## 24. Streaming/event time: Java Stream API không phải streaming engine

`Stream<T>` trong Java Collections API là abstraction cho tính toán theo pipeline; nó **không tự cung cấp**:

- Event-time watermark.
- Stateful keyed window trên cluster.
- Broker offset/checkpoint.
- Backpressure xuyên network.
- Retry/rescale/fencing.
- Exactly-once effect tại sink.
- Quota dependency hoặc trạng thái CDC.

Có thể dùng `flatMap`/`mapMulti` trong một bước xử lý event của ứng dụng streaming, nhưng cần engine/giao thức nguồn–state–sink đảm nhiệm các phần trên.

### Một event sinh nhiều output theo cửa sổ

Giả sử một sự kiện cần đóng góp vào nhiều cửa sổ trượt (*sliding windows*), phép `mapMulti` có thể phát 0..N bản ghi `(eventId,windowStart,amount)`. Đây là **mở rộng có chủ đích**. Nếu source replay lại cùng eventId, mọi output window có thể phát lại. Vì vậy sink cần khóa hiệu lực thích hợp, ví dụ:

```text
(source, eventId, windowStart, ruleVersion)
```

Khóa chính xác còn tùy nghiệp vụ có revision/correction hay không. Với cửa sổ theo event time, không lấy thời điểm callback flatten thực thi để chọn window.

### Trạng thái và event đến muộn

Nếu eventTime=10:04 được xử lý lúc 10:08, nó vẫn thuộc cửa sổ `[10:00,10:05)` của tumbling 5 phút theo UTC. Nếu cửa sổ đã công bố, cần policy late update/retraction hoặc backfill. `flatMap` không tự đẩy event sang cửa sổ mới, nhưng mapper dùng `Instant.now()` sai mục đích có thể làm vậy.

### Xử lý liên tục và giới hạn bộ nhớ

Một stream vô hạn không thể luôn `toList()` toàn bộ. Cần ranh giới window/chunk/batch có giới hạn, bộ nhớ state, bounded queue, cancellation và checkpoint. Làm phẳng trước khi buffer có thể tăng tốc độ output lên nhiều lần so với input; phải đo **expansion factor** và áp backpressure cho sink.

## 25. Phân tán và skew: một khóa nóng có thể nóng hơn sau flatten

Một input cha có thể sinh hàng nghìn phần tử con. Nếu nhiều Order đều thuộc khách `c-hot`, sau flatten những `LineContribution` này có thể dồn vào **một** reducer khi `groupBy(customerId)`:
 
```text
Input:
  1.000 Order, trong đó 800 thuộc c-hot

Flatten:
  5.000 LineContribution, trong đó 4.500 thuộc c-hot

Shuffle:
  hash(customerId) → c-hot tập trung một partition
```

**Tăng số partition không tự chia một khóa nóng.** Nếu `SUM/COUNT` theo khách có tính kết hợp/giao hoán trên miền số học phù hợp, có thể dùng:
 
1. Partial local aggregation **trước shuffle** để giảm số dòng qua mạng.
2. Salting `(customerId,shard)` nếu cần chia việc xử lý khóa nóng; sau đó merge partial theo customerId gốc.
3. Bounded source/chunk size và spill/partitioned aggregation nếu state lớn.
4. Metrics của max/median row count, byte shuffle, task duration, spill và checkpoint.

Nếu phép toán yêu cầu **ordering per payment**, CDC before/after hoặc session window, salting không được phá quyền sở hữu state/version. Chỉ flatten xong và phân tán ngẫu nhiên có thể khiến revision đến sai thứ tự, làm SUM/COUNT sai.

### Hiệu lực của một dòng sau retry

Một `LineContribution` nên có identity như `(orderId,lineId,revision)` hoặc `(eventId,lineId)`, tùy dữ liệu nguồn. Nếu một task bị retry sau khi sink đã commit delta, phát lại cùng các dòng có thể nhân đôi tiền nếu sink chỉ `SUM += delta`. Cần idempotent marker, absolute upsert theo version hoặc checkpoint-aware transaction; `mapMulti` không cung cấp bảo đảm này.

## 26. Xử lý lỗi, validation và cách ly dữ liệu bị sai

Một trong những cách làm sai phổ biến:

```java
// Pseudocode SAI về tính đầy đủ dữ liệu:
rows.stream().<LineContribution>mapMulti((row, out) -> {
    try {
        out.accept(parse(row));
    } catch (Exception ignored) {
        // Mọi lỗi bị coi là "không có contribution".
    }
});
```

Nếu một Order lỗi amount hoặc reference bị timeout, trả 0 output có thể tạo **báo cáo thiếu doanh thu nhưng không báo lỗi**.

### Phân biệt 0 output hợp lệ và 0 output do lỗi

| Trường hợp | Phát bao nhiêu? | Xử lý |
|---|---:|---|
| `PAID` có `lines=[]` và hợp đồng cho phép | 0 | Hợp lệ; đếm empty order nếu cần |
| `PENDING` có dữ liệu hợp lệ | 0 trong báo cáo doanh thu | Ghi số đã lọc |
| `amountUsd` sai scale | Không phát contribution sai | Reject/quarantine có mã lỗi |
| `quantity <= 0` ngoài contract | Không phát contribution sai | Validation error |
| Lookup trả 0 profile hợp lệ theo hợp đồng | 0 hoặc one result với null marker, tùy schema | Quyết định business rule |
| Lookup HTTP `503` | Chưa đủ thông tin để kết luận 0 | Retry theo budget, không coi là empty |
| Kết quả join nhiều hơn cardinality cho phép | Không được tùy ý phát mọi bản sao | Fail hoặc quarantine `JOIN_CARDINALITY_VIOLATION` |
| Sink commit không chắc chắn | Không suy ra output không có | Retry cùng key/kiểm tra trạng thái |

### Phát lỗi như dữ liệu có kiểu

Nếu muốn giữ pipeline thuần và báo lỗi chi tiết, dùng outcome tường minh:

```java
sealed interface Outcome permits Good, Bad {}
record Good(LineContribution value) implements Outcome {}
record Bad(String sourceId, String rule, String errorCode)
    implements Outcome {}
```

Sau đó `mapMulti` phát `Good` hoặc `Bad` như các **phần tử dữ liệu**. Phải điều phối việc ghi sink kết quả và quarantine/Dead-letter queue để tránh ACK trước khi cả đường cần thiết bền vững; không cho phép `Bad` rơi mất khi chỉ filter `Good` rồi công bố success.

### Giữ nguồn/lineage

Error record sau flatten nên có `orderId, lineId, sourceLocator, sourceVersion, ruleVersion` và `stage`. Với một dòng chưa parse ra `lineId`, cần giữ vị trí/ordinal nguồn thay thế; không tự bịa ID rồi coi là độc nhất xuyên retry.

## 27. Ma trận kiểm thử flatMap và mapMulti

| Ca | Input | Kỳ vọng |
|---|---|---|
| Input rỗng | `List.of()` | Hai API phát 0 phần tử, không tạo nhóm giả |
| Một đơn không có dòng | `PAID,lines=[]` | 0 contribution, `paidOrders` vẫn tăng 1 |
| Một đơn một dòng | `PAID,lines=[l1]` | Một contribution |
| Một đơn nhiều dòng | `PAID,lines=[l1,l2,l3]` | Ba contribution, thứ tự đúng với source có order |
| Đơn PENDING có dòng | `PENDING` | Không đóng góp báo cáo doanh thu |
| PENDING có field sai | `amount=null` | Validation phát lỗi nếu hợp đồng validate toàn nguồn |
| Danh sách con null | `lines=null` | Reject hoặc theo null policy rõ, không tự bỏ qua |
| Phần tử con null | `lines=[null]` | Reject hợp đồng dữ liệu |
| Hai line ID trùng trong một đơn | `l1,l1` | Báo lỗi uniqueness/contract |
| Order ID trùng nguồn | `o1,o1` | Không tự phát như hai đơn mới nếu contract đòi duy nhất |
| Giá bằng 0 đúng scale | `0.00` | Có thể là contribution 0 hợp lệ, count vẫn tăng |
| Quantity âm/0 | `-1`, `0` | Reject trong ví dụ |
| Quantity lớn | Gần `Integer.MAX_VALUE` | Cân nhắc `long` và phép tổng tránh overflow |
| Decimal sai scale | `1.0` thay `1.00` | Reject theo rule của ví dụ |
| Dữ liệu mẫu 7 đơn | Bảng mục 7 | 7 lines, 12 units, 91.00 USD |
| So danh sách flat vs multi | Cùng immutable input | `flat.equals(multi)` và bằng oracle |
| Đổi thứ tự đơn | Shuffle List snapshot có kiểm soát | Tập/stat theo key bằng nhau; encounter order có thể đổi |
| Gọi `limit` | Một input sinh nhiều child | Không coi `limit` là quota callback |
| `mapMulti` type inference | Không có target type | Thêm type witness `.<R>mapMulti` |
| Optional.empty | Một lookup thiếu | Theo contract: 0 phần tử hoặc error record |
| Parallel execution | Stream từ List có order | Kết quả collector đúng; không dùng shared mutable Map |
| HashMap/HashSet source | Không có order contract | Không assert vị trí output không có comparator |
| Nested join một-nhiều | Một payment khớp nhiều reference | Kiểm tra cardinality và không cộng nhân tiền |
| Worker/chunk retry | Hai attempts cùng chunk | Chỉ một partial có hiệu lực |
| Sink timeout after commit | Retry cùng event ID | Không cộng trùng |
| File Stream bị lỗi | Error giữa stream | Đóng tài nguyên và không tự publish output dở |
| Streaming window late | EventTime cũ đến muộn | Routing/window policy theo event time |
| Hot key sau flatten | Một khách có nhiều lines | Đo skew, tránh một reducer nghẽn |
| Large expansion | Một parent sinh rất nhiều child | Đo RAM/GC và backpressure |
| Async callback giữ `out` | Gọi accept sau mapper | Không được phép theo hợp đồng mapMulti |

### Kiểm thử ở ba cấp

**Unit:** so hai danh sách flatten với vòng lặp trực tiếp, kiểm 0/1/N phần tử, null, ordering và type witness.

**Property-based:** sinh nhiều Order có 0..N lines với amount/quantity hợp lệ, đổi thứ tự các Order, so `SUM/COUNT/units` theo key. Với test lỗi, tạo schema bad và yêu cầu mã lỗi xác định thay vì kết quả rỗng.

**Integration:** chạy với chunk/replay/failover và sink có idempotency; kiểm `sourceCoverage`, `flattenedRows`, `emittedLineIds`, `groupTotals` và trạng thái đã publish. Test lỗi sau commit trước ACK để phát hiện double-count.

## 28. Checklist lựa chọn và bài tập vận dụng

### Checklist trước khi dùng flatMap/mapMulti

1. **Xác định đơn vị đầu ra:** Order, OrderLine, event/window contribution hay cặp join?
2. **Chốt 0/N semantics:** đầu vào rỗng, PENDING, null, lỗi schema và reference missing có cùng nghĩa không?
3. **Xác định API hợp lý:** có sẵn Stream con → `flatMap`; sinh 0..vài giá trị qua điều kiện/vòng lặp → cân nhắc `mapMulti`.
4. **Giữ kiểu generic:** dùng `.<R>mapMulti` khi trình biên dịch không suy rõ R.
5. **Giữ identity/provenance:** `orderId/lineId`, source locator, version và business key.
6. **Giữ validation trước filter** nếu hợp đồng đòi mọi record đều hợp lệ.
7. **Tránh side effects trong mapper:** không ghi DB hay gọi API side-effect chỉ vì một phần tử được phát.
8. **Kiểm soát bộ nhớ:** tránh `toList()` nếu đầu ra phẳng quá lớn; đo size nhóm và expansion factor.
9. **Bảo toàn thứ tự khi cần:** không mặc định thứ tự của `HashMap`, callback song song hoặc completion order.
10. **Chốt semantics join/correction:** flatten không được biến một payment thành nhiều đóng góp tiền ngoài ý muốn.
11. **Kiểm chứng theo key:** so với oracle độc lập, không chỉ grand total.
12. **Khôi phục an toàn:** idempotent sink, checkpoint/source ACK và versioned publication khi retry/crash.

### Bài tập

**Bài 1 — Bắt đầu với map.** Cho `List<List<String>>` gồm `["a","b"]`, `[]`, `["c"]`. Viết `map(List::size)`, `map(List::stream)`, `flatMap(List::stream)` và `mapMulti`, ghi lại kiểu và số phần tử của từng kết quả.

**Bài 2 — Hai cách trên Order.** Chạy `FlattenOrdersExample` ở mục 8. Thay `o-04` từ rỗng thành một line `(l-09, quantity=2, unitPrice=3.50)`. Tính lại số dòng, số lượng sản phẩm, tổng tiền, `Stats` c-01 và cả hai kết quả.

**Bài 3 — PENDING không tính doanh thu.** Đổi một Order PENDING thành PAID và tính lại oracle. Sau đó cố ý đặt unitPrice là `null` ở một line PENDING. Giải thích vì sao thứ tự `validate → filter` quan trọng theo hợp đồng bài này.

**Bài 4 — Type witness.** Viết `Stream<String>` làm phẳng từ `"1,2"`, `""` và `"3"` thành `List<Integer>`. Thử `mapMulti` không có `.<Integer>` rồi thêm type witness; giải thích khi nào compiler có thể suy kiểu quá rộng.

**Bài 5 — Primitive quantities.** Dùng `flatMapToInt` và `mapMultiToInt` để tính `SUM(quantity)` của các Order PAID; đối chiếu với vòng lặp. Nếu quantity nhiều hơn giới hạn int, đề xuất kiểu/kiểm tra tràn.

**Bài 6 — Optional lookup.** Một `Order` có `Optional<CustomerProfile>` từ tham chiếu. Dùng `flatMap(Optional::stream)` để phát các profile có mặt, sau đó thiết kế nhánh `Bad` cho trường hợp không tìm thấy profile khi nghiệp vụ yêu cầu tồn tại.

**Bài 7 — Flatten ba cấp.** Với `Department → Team → Member`, viết cả `flatMap` lồng và `mapMulti`, xuất `(departmentId,teamId,memberId)`. Kiểm tra team rỗng, department rỗng và member trùng giữa các team.

**Bài 8 — Join fan-out.** Có 1.000 payment cùng khách và 5 bản profile lịch sử. Tính số cặp nếu làm phẳng tất cả, giải thích tại sao báo cáo không được `SUM(payment.amount)` trên mọi cặp nếu mỗi payment chỉ được tính một lần; thiết kế điều kiện as-of join.

**Bài 9 — Large expansion.** Một parent có 1 triệu child; benchmark về RAM/GC/throughput giữa `flatMap` và `mapMulti` trên cùng JDK. Đừng chỉ công bố kết luận “luôn nhanh hơn”; ghi source size, expansion ratio, terminal operation, warm-up và heap.

**Bài 10 — Short-circuit.** Viết callback `mapMulti` phát 100 phần tử/parent, sau đó đặt `limit(5)`. Phân tích vì sao không được dựa vào `limit` để chứng minh callback chỉ tạo 5 phần tử hoặc chỉ ghi 5 side effects.

**Bài 11 — Batch và retry.** Một chunk có 100 Order, tạo 250 LineContribution. Worker chạy lại và tạo thêm partial giống hệt. Thiết kế `(sourceSnapshotId,chunkId,attemptId)` và coordinator chọn winner để `SUM/COUNT` không nhân đôi khi merge.

**Bài 12 — Streaming và watermark.** Một payment event sinh contribution cho hai sliding windows, bị replay và đến muộn. Đề xuất khóa hiệu lực theo `(eventId,windowStart)`, revision/checkpoint và cách sửa nếu payment chuyển customer hoặc eventTime.

**Bài 13 — Xác minh per-key.** Tạo hai dữ liệu input có cùng grand total nhưng phân bổ doanh thu cho hai khách khác nhau. Chứng minh vì sao chỉ assert `SUM(all)` không đủ; so `Map<customerId,Stats>` và danh tính line phát ra.

**Bài 14 — Triển khai thực tế.** Thiết kế một pipeline `read → validate → flatten → enrich → groupBy → publish`, phân biệt nơi dùng Java Stream với nơi cần streaming/distributed engine; bổ sung bounded queue, retry budget, idempotent sink, error record và manifest.

### Ghi nhớ

**`map` giữ quan hệ 1:1, còn `flatMap` và `mapMulti` tạo quan hệ 1:0..N giữa phần tử nguồn và phần tử đầu ra.** `flatMap` trả Stream con rồi làm phẳng; `mapMulti` gọi `Consumer.accept` trực tiếp trong callback. Hai API có thể cho cùng kết quả nghiệp vụ, nhưng không tự bảo đảm số lượng đóng góp hợp lệ, cardinality join, quản lý trạng thái, tốc độ I/O hoặc đúng một lần hiệu lực khi replay. Trong `DATA_PROCESSING`, hãy giữ source identity, validate đúng thứ tự, kiểm soát memory/ordering/side effects, đối soát `SUM/COUNT` theo khóa và chọn giao thức checkpoint/commit phù hợp khi xử lý batch, streaming và phân tán.
