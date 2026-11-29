# Kiểm thử tổng hợp với dữ liệu nhỏ có kết quả tính tay

## 1. Vì sao cần một bộ dữ liệu nhỏ có đáp án độc lập?

Trong module **DATA_PROCESSING**, một pipeline có thể đọc dữ liệu, chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections, Stream API hoặc hệ thống batch/streaming. Kết quả cuối thường chỉ còn vài con số như tổng doanh thu, số đơn hàng hay tỷ lệ lỗi. Một phép join làm nhân bản hàng hoặc một điều kiện lọc bị đặt sai chỗ vẫn có thể trả về dữ liệu *trông hợp lý*, dù tổng bị sai.

**Kiểm thử tổng hợp với dữ liệu nhỏ có kết quả tính tay** là cách xác minh toàn bộ đường đi từ đầu vào đến phép tổng hợp bằng một tập bản ghi đủ nhỏ để người đọc tự tính kết quả, nhưng đủ phong phú để phơi bày các lỗi thật. “Tổng hợp” trong bài này là **aggregation**: `sum`, `count`, `count distinct`, `average`, `groupingBy` và các phép tính theo nhóm/cửa sổ.

Bộ kiểm thử tốt có hai phần tách biệt:

1. **Đáp án chuẩn (test oracle):** phép tính thủ công và quy tắc nghiệp vụ được chốt *trước khi* chạy code.
2. **Kết quả chương trình (actual):** đầu ra pipeline được so với đáp án chuẩn bằng các assertion rõ ràng, bao gồm khóa nhóm, số nhóm, tổng và trường hợp biên.

Không nên tạo “expected” bằng cách chạy lại chính đoạn code cần kiểm thử: nếu hai đoạn dùng chung giả định sai, test vẫn có thể báo đạt.

### Mục tiêu học tập

Sau bài học, người học có thể:

- Thiết kế fixture nhỏ nhưng bao phủ lọc, join, group, sum, count distinct và tính tỷ lệ.
- Lập bảng kết quả tính tay cho từng bản ghi và từng nhóm.
- Viết kiểm thử Java cho pipeline Collections/Stream API và phân biệt lỗi phép toán với lỗi ngữ nghĩa.
- Mở rộng oracle cho batch, streaming, dữ liệu đến muộn, trùng lặp và tổng hợp phân tán.
- Nhận biết giới hạn của bộ dữ liệu nhỏ và bổ sung các phép kiểm tra phù hợp.

## 2. Chốt hợp đồng nghiệp vụ trước khi tính

Xét hệ thống thương mại điện tử báo cáo doanh thu **đơn hàng đã thanh toán** theo **ngày nghiệp vụ**. Có hai nguồn dữ liệu:

- `orders`: mỗi hàng là một đơn hàng, khóa `order_id` duy nhất, chứa `customer_id`, `business_day` và `status`.
- `order_lines`: mỗi hàng là một dòng sản phẩm, khóa `line_id` duy nhất; một đơn hàng có thể có nhiều dòng.

Giả sử ngày nghiệp vụ đã được xác định nhất quán theo múi giờ mà hệ thống quy định. Mọi số tiền trong ví dụ là **VND nguyên**, không có thuế/phí vận chuyển; giá bán là giá của **một sản phẩm**, giảm giá ghi trực tiếp trên **dòng hàng**. Không có hoàn tiền, trả hàng hay hủy một phần.

| Chỉ tiêu | Định nghĩa chính xác |
|---|---|
| Đơn hàng hợp lệ | Chỉ lấy `orders.status = PAID` |
| Doanh thu gộp mỗi dòng | `quantity × unit_price_vnd` |
| Giảm giá mỗi dòng | `line_discount_vnd` |
| Doanh thu thuần mỗi dòng | `gross_vnd − line_discount_vnd` |
| Tổng số lượng | Cộng `quantity` của các dòng thuộc đơn hàng `PAID` |
| Tổng doanh thu thuần | Cộng `net_vnd` của các dòng thuộc đơn hàng `PAID` |
| Số đơn hàng | Đếm `order_id` **duy nhất** trong các đơn `PAID` |
| Nhóm theo ngày | Dùng `business_day` của đơn hàng |
| Nhóm theo SKU | Dùng `sku` của dòng hàng |
| Tỷ lệ giảm giá | `SUM(line_discount_vnd) / SUM(gross_vnd)`, nếu mẫu số > 0 |

**Grain (độ hạt)** cần được ghi rõ: một hàng trong `orders` là **một đơn**, một hàng trong `order_lines` là **một dòng**, còn hàng sau join `orders × order_lines` là **một dòng hàng gắn thông tin đơn**. Sau join, `count(*)` là đếm *dòng hàng*, không phải đếm *đơn hàng*.

Việc định nghĩa hạt dữ liệu trước khi viết test giúp phát hiện lỗi thường gặp nhất của aggregation: cộng/đếm ở sai cấp thực thể.

## 3. Fixture nhỏ, đủ tình huống để phát hiện lỗi

### 3.1. Bảng đơn hàng

| `order_id` | `customer_id` | `business_day` | `status` |
|---|---|---|---|
| O1 | C1 | 2026-05-01 | PAID |
| O2 | C1 | 2026-05-01 | PAID |
| O3 | C2 | 2026-05-01 | CANCELLED |
| O4 | C2 | 2026-05-02 | PAID |

### 3.2. Bảng dòng hàng

| `line_id` | `order_id` | `sku` | `quantity` | `unit_price_vnd` | `line_discount_vnd` |
|---|---|---|---:|---:|---:|
| L1 | O1 | P | 2 | 10.000 | 0 |
| L2 | O1 | Q | 1 | 5.000 | 1.000 |
| L3 | O2 | P | 1 | 10.000 | 0 |
| L4 | O3 | Q | 4 | 5.000 | 0 |
| L5 | O4 | Q | 3 | 5.000 | 3.000 |

Bộ dữ liệu chỉ có 4 đơn, 5 dòng hàng, 2 ngày và 2 SKU, nhưng đã cố ý chứa:

- **Một đơn nhiều dòng (O1)** để phát hiện lỗi `count(*)` sau join và nhân bản metric cấp đơn.
- **Hai đơn trong cùng ngày (O1, O2)** để kiểm tra gom nhóm.
- **Một đơn bị hủy nhưng có dòng hàng (O3)** để kiểm tra điều kiện lọc.
- **Hai SKU** để kiểm tra khóa nhóm thay vì chỉ kiểm tra một tổng chung.
- **Giảm giá ở mức dòng (L2, L5)** để kiểm tra phép trừ và phép tính tỷ lệ.
- **Hai ngày khác nhau** để phát hiện group key, ranh giới ngày hoặc thứ tự xử lý sai.

Dùng những giá trị vừa có thể tính nhẩm, vừa có khả năng làm lộ lỗi. Bộ dữ liệu “toàn số 1” hoặc “mỗi đơn chỉ một dòng” thường không phân biệt được nhiều cách triển khai đúng/sai.

## 4. Tính tay từng dòng: tạo nguồn chân lý cho test

Tính `gross = quantity × unit_price` và `net = gross − discount` **trước khi viết code**:

| Dòng | Trạng thái đơn | Phép tính gross | Giảm giá | Net | Có đưa vào tổng? |
|---|---|---|---:|---:|---|
| L1 | PAID | `2 × 10.000 = 20.000` | 0 | 20.000 | Có |
| L2 | PAID | `1 × 5.000 = 5.000` | 1.000 | 4.000 | Có |
| L3 | PAID | `1 × 10.000 = 10.000` | 0 | 10.000 | Có |
| L4 | CANCELLED | `4 × 5.000 = 20.000` | 0 | 20.000 | **Không** |
| L5 | PAID | `3 × 5.000 = 15.000` | 3.000 | 12.000 | Có |

Từ đây, chỉ các dòng `L1, L2, L3, L5` đi vào tổng hợp.

### 4.1. Kết quả tính tay theo ngày

| Ngày nghiệp vụ | Đơn PAID duy nhất | Dòng PAID | Số lượng | Gross VND | Discount VND | Net VND |
|---|---:|---:|---:|---:|---:|---:|
| 2026-05-01 | 2 | 3 | 4 | 35.000 | 1.000 | **34.000** |
| 2026-05-02 | 1 | 1 | 3 | 15.000 | 3.000 | **12.000** |
| **Toàn bộ** | **3** | **4** | **7** | **50.000** | **4.000** | **46.000** |

Kiểm tra chi tiết ngày đầu:

- Đơn hợp lệ: `O1` và `O2`, tức **2 đơn**, dù có **3 dòng**.
- Số lượng: `2 + 1 + 1 = 4`.
- Gross: `20.000 + 5.000 + 10.000 = 35.000`.
- Discount: `0 + 1.000 + 0 = 1.000`.
- Net: `35.000 − 1.000 = 34.000`.

Ngày thứ hai chỉ có `O4`: `3 × 5.000 − 3.000 = 12.000 VND`.

### 4.2. Kết quả tính tay theo SKU

| SKU | Dòng hợp lệ | Số lượng | Gross VND | Discount VND | Net VND |
|---|---|---:|---:|---:|---:|
| P | L1, L3 | 3 | 30.000 | 0 | **30.000** |
| Q | L2, L5 | 4 | 20.000 | 4.000 | **16.000** |
| **Toàn bộ** | 4 dòng | **7** | **50.000** | **4.000** | **46.000** |

Hai phép group theo ngày và SKU tạo ra các bảng kết quả khác nhau nhưng tổng cuối phải **đối soát bằng nhau**. Nếu một phía thiếu `L5` hoặc cộng `L4`, đối soát sẽ không đạt.

### 4.3. Số đếm, trung bình và tỷ lệ cần có mẫu số đúng

- `count(order_lines) = 4` với các đơn PAID, còn `count(distinct order_id) = 3`.
- **Giá trị đơn hàng trung bình toàn bộ (AOV)**: `46.000 / 3 ≈ 15.333,33 VND/đơn`.
- **AOV ngày 01-05**: `34.000 / 2 = 17.000 VND/đơn`.
- **AOV ngày 02-05**: `12.000 / 1 = 12.000 VND/đơn`.
- **Tỷ lệ giảm giá toàn bộ**: `4.000 / 50.000 = 0,08 = 8%`.

Không lấy trung bình cộng hai AOV theo ngày: `(17.000 + 12.000) / 2 = 14.500`, khác AOV toàn bộ `15.333,33` vì số đơn mỗi ngày không bằng nhau. Tương tự, không lấy trung bình tỷ lệ giảm giá ngày đầu (`1.000 / 35.000 ≈ 2,86%`) và ngày sau (`3.000 / 15.000 = 20%`) để suy ra tỷ lệ toàn bộ; cần tổng tử số chia tổng mẫu số.

**Oracle chính:** các số **34.000, 12.000, 46.000, 30.000, 16.000, 3 đơn, 4 dòng, 7 sản phẩm, 8%** đều được tính độc lập với code.

## 5. Xây pipeline Java 17 để đối chiếu đáp án

Đoạn mã sau tự chứa, dùng Java Collections/Stream API, `record` và assertion chủ động. Không cần JUnit để chạy ví dụ, nhưng trong dự án thực tế có thể chuyển mỗi `require(...)` thành `assertEquals(...)` hoặc `assertThrows(...)` trong JUnit 5.

Để bài tập dễ kiểm chứng, tiền VND được lưu bằng `long` vì fixture chỉ có số nguyên. Nếu nghiệp vụ cho phép đơn vị tiền lẻ hoặc quy đổi ngoại tệ, cần hợp đồng `BigDecimal`, thang đo và cách làm tròn riêng.

```java
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

public class HandCalculatedAggregationTest {
    enum Status { PAID, CANCELLED }

    record Order(
            String orderId, String customerId,
            LocalDate businessDay, Status status) {}

    record OrderLine(
            String lineId, String orderId, String sku,
            int quantity, long unitPriceVnd, long lineDiscountVnd) {}

    record PaidLine(
            String orderId, LocalDate day, String sku,
            long quantity, long gross, long discount, long net) {

        Totals totals() {
            return new Totals(quantity, gross, discount, net);
        }
    }

    record Totals(long quantity, long gross, long discount, long net) {
        static final Totals ZERO = new Totals(0, 0, 0, 0);

        Totals plus(Totals other) {
            return new Totals(
                    Math.addExact(quantity, other.quantity),
                    Math.addExact(gross, other.gross),
                    Math.addExact(discount, other.discount),
                    Math.addExact(net, other.net));
        }
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static Map<LocalDate, Totals> totalsByDay(List<PaidLine> lines) {
        return lines.stream().collect(Collectors.groupingBy(
                PaidLine::day,
                Collectors.reducing(
                        Totals.ZERO, PaidLine::totals, Totals::plus)));
    }

    static Map<String, Totals> totalsBySku(List<PaidLine> lines) {
        return lines.stream().collect(Collectors.groupingBy(
                PaidLine::sku,
                Collectors.reducing(
                        Totals.ZERO, PaidLine::totals, Totals::plus)));
    }

    public static void main(String[] args) {
        LocalDate d1 = LocalDate.of(2026, 5, 1);
        LocalDate d2 = LocalDate.of(2026, 5, 2);

        List<Order> orders = List.of(
                new Order("O1", "C1", d1, Status.PAID),
                new Order("O2", "C1", d1, Status.PAID),
                new Order("O3", "C2", d1, Status.CANCELLED),
                new Order("O4", "C2", d2, Status.PAID));

        List<OrderLine> inputLines = List.of(
                new OrderLine("L1", "O1", "P", 2, 10_000, 0),
                new OrderLine("L2", "O1", "Q", 1, 5_000, 1_000),
                new OrderLine("L3", "O2", "P", 1, 10_000, 0),
                new OrderLine("L4", "O3", "Q", 4, 5_000, 0),
                new OrderLine("L5", "O4", "Q", 3, 5_000, 3_000));

        // 1) Join bằng khóa order_id. toMap từ chối order_id trùng.
        Map<String, Order> ordersById = orders.stream()
                .collect(Collectors.toMap(
                        Order::orderId, Function.identity()));

        // 2) Kiểm tra tham chiếu và miền giá trị trước khi lọc.
        for (OrderLine line : inputLines) {
            require(ordersById.containsKey(line.orderId()),
                    "Orphan order line: " + line.lineId());
            require(line.quantity() > 0 && line.unitPriceVnd() >= 0,
                    "Invalid quantity/price: " + line.lineId());
            long gross = Math.multiplyExact(
                    (long) line.quantity(), line.unitPriceVnd());
            require(line.lineDiscountVnd() >= 0
                            && line.lineDiscountVnd() <= gross,
                    "Invalid discount: " + line.lineId());
        }

        // 3) Chỉ nhận đơn PAID, join và tạo dòng có số đo tường minh.
        List<PaidLine> paidLines = inputLines.stream()
                .filter(line ->
                        ordersById.get(line.orderId()).status() == Status.PAID)
                .map(line -> {
                    Order order = ordersById.get(line.orderId());
                    long gross = Math.multiplyExact(
                            (long) line.quantity(), line.unitPriceVnd());
                    long net = Math.subtractExact(
                            gross, line.lineDiscountVnd());
                    return new PaidLine(
                            line.orderId(), order.businessDay(), line.sku(),
                            line.quantity(), gross, line.lineDiscountVnd(), net);
                })
                .toList();

        // 4) Tổng theo ngày và SKU tính độc lập.
        Map<LocalDate, Totals> byDay = totalsByDay(paidLines);
        Map<String, Totals> bySku = totalsBySku(paidLines);

        // 5) Đếm đơn PAID ở grain đơn hàng, không đếm dòng join.
        Map<LocalDate, Long> paidOrderCounts = orders.stream()
                .filter(order -> order.status() == Status.PAID)
                .collect(Collectors.groupingBy(
                        Order::businessDay, Collectors.counting()));

        // 6) Đáp án được nhập tường minh từ bảng tính tay.
        Map<LocalDate, Totals> expectedByDay = Map.of(
                d1, new Totals(4, 35_000, 1_000, 34_000),
                d2, new Totals(3, 15_000, 3_000, 12_000));

        Map<String, Totals> expectedBySku = Map.of(
                "P", new Totals(3, 30_000, 0, 30_000),
                "Q", new Totals(4, 20_000, 4_000, 16_000));

        require(byDay.equals(expectedByDay),
                "Day totals: expected " + expectedByDay + ", got " + byDay);
        require(bySku.equals(expectedBySku),
                "SKU totals: expected " + expectedBySku + ", got " + bySku);
        require(paidOrderCounts.equals(Map.of(d1, 2L, d2, 1L)),
                "Distinct paid orders per day mismatch");
        require(paidLines.size() == 4,
                "Expected exactly four lines from PAID orders");

        Totals allDays = byDay.values().stream()
                .reduce(Totals.ZERO, Totals::plus);
        Totals allSkus = bySku.values().stream()
                .reduce(Totals.ZERO, Totals::plus);

        Totals expectedAll = new Totals(7, 50_000, 4_000, 46_000);
        require(allDays.equals(expectedAll), "Grand total mismatch");
        require(allSkus.equals(expectedAll), "Reconciliation mismatch");

        // 8% tổng giảm giá: đối chiếu bằng số nguyên, không qua double.
        require(Math.multiplyExact(allDays.discount(), 100)
                        == Math.multiplyExact(allDays.gross(), 8),
                "Discount rate is not 8%");

        System.out.println("PASS: manual aggregate oracle matches pipeline");
    }
}
```

### Giải thích các điểm dễ sai

- `Map<orderId, Order>` mô phỏng join một-nhiều: lookup thông tin đơn cho từng dòng. Nếu duplicate `order_id`, `Collectors.toMap` mặc định phát sinh lỗi, giúp phát hiện vi phạm uniqueness.
- Kiểm tra tham chiếu dòng hàng trước khi lọc; nếu có `order_id` không tồn tại, không được âm thầm bỏ mất dòng rồi coi tổng là đúng.
- Chỉ các dòng thuộc đơn `PAID` đi vào `paidLines`, nhưng dòng `L4` vẫn nằm trong fixture để chắc chắn bộ lọc có hiệu lực.
- `totalsByDay` và `totalsBySku` cộng một đối tượng `Totals` gồm đủ số lượng, gross, discount và net. Điều này cho phép assert cả **các thành phần trung gian**, tránh trường hợp hai lỗi triệt tiêu nhau trên net.
- Đếm đơn trực tiếp từ `orders` để không nhầm bốn dòng hàng thành bốn đơn. Nếu cần `countDistinct` trên tập đã join, phải dùng `order_id` phân biệt, không dùng `count(*)`.
- `Math.addExact` và `Math.multiplyExact` làm phép toán thất bại khi `long` tràn số, thay vì silently wrap thành số âm/dương không đúng.
- So sánh `Map` bằng `equals` kiểm tra **cả tập khóa nhóm và giá trị**, không phụ thuộc thứ tự duyệt của hash map. Assertion chỉ kiểm tra tổng `46.000` sẽ không phát hiện việc vô tình chuyển doanh thu từ ngày này sang ngày khác.

**Lưu ý về phạm vi fixture:** có ba đơn `PAID` đều có ít nhất một dòng hàng. Trong hệ thống thực, đơn `PAID` không có dòng vẫn phải được kiểm tra và xử lý theo hợp đồng nghiệp vụ; nếu chọn inner join, đơn không có dòng có thể biến mất khỏi phép đếm theo join.

## 6. Thiết kế test sao cho lỗi không thể “ẩn” trong tổng cuối

### 6.1. Đặt assertion ở nhiều cấp

Một test hữu ích nên kiểm tra từ nhỏ đến lớn:

| Cấp | Assertion | Lỗi bắt được |
|---|---|---|
| Dòng đã transform | L2: `gross=5.000`, `discount=1.000`, `net=4.000` | Công thức giảm giá sai |
| Điều kiện lọc | L4 của O3 không xuất hiện | Không loại đơn hủy |
| Số dòng sau join | Chính xác 4 dòng hợp lệ | Thiếu hàng hoặc nhân bản hàng |
| Đếm thực thể | Tổng 3 đơn PAID khác 4 dòng PAID | Đếm sai grain |
| Group theo ngày | `{01-05: 34.000, 02-05: 12.000}` | Khóa nhóm hoặc thời điểm sai |
| Group theo SKU | `{P: 30.000, Q: 16.000}` | Ánh xạ SKU hoặc lọc sai |
| Tổng toàn cục | `46.000` | Bỏ sót/cộng thừa tổng |
| Đối soát hai cách nhóm | `SUM(byDay)=SUM(bySku)` | Mất nhất quán giữa hai nhánh |

Ví dụ một bug cộng thừa `L4` và bỏ sót một dòng khác có `net=20.000` có thể giữ nguyên tổng toàn cục. Kiểm tra per-group, row count và trung gian giúp phát hiện loại sai số bù trừ này.

### 6.2. Đánh đúng điểm ranh giới

Bổ sung các fixture nhỏ bên cạnh fixture chính, mỗi fixture chỉ kiểm tra một giả thuyết:

| Trường hợp | Đầu vào kiểm thử | Kỳ vọng |
|---|---|---|
| Không có đơn PAID | Một đơn `CANCELLED` với một dòng | Tổng rỗng hoặc 0 theo contract |
| Ngày không có dữ liệu | Không có giao dịch ngày `2026-05-03` | Không tự sinh nhóm hoặc sinh nhóm 0 theo contract |
| Nhóm chỉ có một dòng | Một đơn PAID, một dòng | Tổng đúng bằng giá trị dòng |
| Giảm giá bằng 0 | `gross=10.000, discount=0` | `net=10.000` |
| Giảm giá bằng gross | `gross=10.000, discount=10.000` | `net=0` |
| Giảm giá lớn hơn gross | `gross=10.000, discount=11.000` | Từ chối dữ liệu |
| Thiếu khóa join | `order_id=OX` không có trong `orders` | Báo lỗi/cách ly; không âm thầm bỏ |
| Trùng khóa đơn | Hai `orders` cùng `order_id=O1` | Phát hiện vi phạm uniqueness |
| Dòng trùng ID | Hai event/dòng cùng `line_id` | Xử lý theo chính sách idempotency |
| Số âm, overflow | Quantity âm hoặc giá trị nhân vượt `long` | Không trả tổng đã wrap |
| Chia cho 0 | `SUM(gross)=0` | Tỷ lệ null/không xác định theo contract, không Infinity/NaN |
| Lệch ngày nghiệp vụ | Sự kiện gần nửa đêm khi đổi múi giờ | Vào đúng ngày được quy định |

Test “không có dữ liệu” cần xác định rõ kết quả mong muốn: `Map.empty` và một nhóm có tổng `0` không nhất thiết tương đương về nghĩa. Tương tự, “không tính được tỷ lệ vì mẫu số 0” không giống tỷ lệ bằng `0%`.

## 7. Kiểm thử phép join khi tổng hợp

Đây là nơi nhiều test số học đơn giản bị thiếu.

Giả sử một bảng `order_promotions` lưu **một mức giảm giá ở cấp đơn**, và O1 có `order_discount_vnd=2.000`. Nếu join `orders` với `order_lines` rồi cộng `order_discount_vnd` trên từng dòng, O1 xuất hiện hai lần và giảm giá cấp đơn bị đếm thành `4.000`.

**Cách phòng tránh:**

1. Nêu rõ `order_discount_vnd` thuộc grain **đơn**, còn `line_discount_vnd` thuộc grain **dòng**.
2. Tính metric cấp đơn trước/sau join tại đúng grain; không cộng một thuộc tính cấp đơn qua các hàng dòng đã bị nhân lên.
3. Viết test có một đơn hai dòng như O1, vì nếu mỗi đơn chỉ có một dòng, bug này không lộ ra.
4. Khi join bảng danh mục hoặc thuộc tính người dùng, kiểm tra phía lookup có duy nhất theo khóa và **ngày hiệu lực** nếu dùng dữ liệu lịch sử (SCD/type-2 hoặc lookup thời gian).
5. Đối soát số dòng trước và sau join dựa vào cardinality kỳ vọng: join nhiều-nhiều ngoài dự kiến thường làm tổng tăng bất thường.

Một test nên ghi rõ số bản ghi của từng giai đoạn: `orders=4`, `order_lines=5`, `paid orders=3`, `paid joined lines=4`. Con số này hoạt động như “đèn báo” cho phép join và filter.

## 8. Property test và kiểm thử biến đổi dữ liệu

Bảng tính tay là oracle cụ thể. Ta có thể kiểm tra thêm **tính chất tổng quát** (property) mà không cần tính tay hàng trăm bộ dữ liệu:

### 8.1. Bất biến của phép tổng hợp

- **Bất biến hoán vị:** xáo thứ tự dòng đầu vào nhưng giữ nguyên tập record thì kết quả nhóm và tổng phải giống nhau đối với `sum/count` được định nghĩa độc lập thứ tự.
- **Đối soát các lát cắt:** tổng net theo ngày = tổng net theo SKU = tổng net toàn bộ nếu chúng cùng lọc cùng tập dòng.
- **Phép cộng theo phân hoạch:** chia các dòng hợp lệ thành hai tập không giao nhau, tính tổng riêng rồi cộng kết quả phải bằng tổng khi xử lý chung (với phép cộng số nguyên không overflow).
- **Loại trừ dữ liệu không liên quan:** thêm một đơn `CANCELLED` không được đổi tổng doanh thu `PAID`.
- **Khóa nhóm:** thêm một dòng PAID ngày 02-05 phải chỉ làm thay đổi nhóm ngày 02-05 và các tổng có liên quan.
- **Tính lặp lại:** cùng đầu vào, cùng hợp đồng và cùng phiên bản code phải cho đầu ra tương đương khi chạy lại.

Một ví dụ kiểm tra bất biến hoán vị trong Java:

```java
// Giả sử paidLines là List<PaidLine> của ví dụ trước.
// List.copyOf(...) giữ nguyên tập dữ liệu, đổi thứ tự duyệt.
List<PaidLine> reversed = new java.util.ArrayList<>(paidLines);
java.util.Collections.reverse(reversed);

require(
    totalsByDay(reversed).equals(totalsByDay(paidLines)),
    "Aggregation depends on input order"
);
```

Lưu ý: các phép **floating-point sum** có thể có khác biệt làm tròn khi đổi thứ tự; vì vậy bất biến “bằng tuyệt đối” phải được điều chỉnh theo kiểu số và độ sai số cho phép. Dùng `long` (có kiểm tra overflow) hoặc `BigDecimal` phù hợp giúp đơn giản hóa kiểm chứng.

### 8.2. Không nhân đôi khi phát lại sự kiện

Trong streaming, cùng một event có thể được gửi lại khi retry hoặc replay. Nếu logic yêu cầu **mỗi `line_id` chỉ được tính một lần**, một test nên phát lại L2:

- Lần đầu L2 đóng góp `net=4.000`.
- Lần phát lại cùng `line_id=L2` không được tăng tổng thêm `4.000`.
- Nếu có event sửa giá trị của L2, kết quả phụ thuộc contract: cập nhật bằng hiệu số/retraction, hoặc lưu phiên bản mới và loại bản cũ.

Điều này cần state/deduplication thật sự hoặc sink idempotent có khóa và chính sách rõ ràng; một phép `sum()` thuần trên danh sách có hai bản sao L2 sẽ **đúng theo multiset đầu vào** nhưng **không đúng với nghiệp vụ đếm event duy nhất**.

## 9. Áp dụng với batch, streaming và xử lý phân tán

Cùng một bảng oracle có thể dùng để kiểm tra nhiều chế độ thực thi; điểm khác nằm ở cách dữ liệu đến và khi nào được coi là hoàn chỉnh.

| Hình thức | Cách kiểm thử bằng fixture nhỏ | Điểm cần lưu ý |
|---|---|---|
| Batch | Đưa 4 orders + 5 lines vào một lần chạy; so sánh bảng by-day và by-SKU | Tránh join trùng, lọc sai, sort phụ thuộc input |
| Micro-batch | Chia `L1,L2` và `L3,L4,L5` thành hai đợt; cộng kết quả đúng grain | Không để cùng `order_id` bị đếm hai lần khi merge |
| Streaming | Phát từng event với thời gian sự kiện đã biết; nhận output theo cửa sổ | Watermark, late data, replay, state lifecycle |
| Distributed | Phân vùng dòng sang hai worker rồi merge subtotal | Hàm merge phải kết hợp đúng, không nhân đôi, chịu được đổi thứ tự |
| Pipeline có backpressure | Gửi nhanh hơn tốc độ xử lý trong thời gian ngắn | Không được mất sự kiện hoặc tạo thêm sự kiện trong các chế độ bảo đảm tương ứng |

### 9.1. Kiểm thử cửa sổ thời gian nhỏ

Nếu nhóm theo *ngày sự kiện*, cần fixture với timestamp có timezone rõ ràng. Ví dụ, theo múi giờ `Asia/Ho_Chi_Minh`:

| Event time (UTC) | Ngày địa phương UTC+7 |
|---|---|
| `2026-04-30T16:59:59Z` | 2026-04-30 |
| `2026-04-30T17:00:00Z` | **2026-05-01** |
| `2026-05-01T16:59:59Z` | 2026-05-01 |
| `2026-05-01T17:00:00Z` | **2026-05-02** |

Hai event cách nhau một giây tại ranh giới ngày phải nằm ở hai nhóm ngày khác nhau. Nếu có cửa sổ `[start, end)`, test event đúng `start`, ngay trước `end` và đúng `end` để bảo vệ quy tắc bao hàm ranh giới.

Với dữ liệu đến muộn, không nên đòi “một kết quả cuối cùng” trước khi cửa sổ được đóng theo watermark/chính sách cho phép trễ. Kiểm thử cần phát một chuỗi event và quy định rõ đầu ra nào là bản cập nhật tạm, bản cập nhật lại hoặc bản cuối.

### 9.2. Kiểm thử phép merge theo phân vùng

Dữ liệu hợp lệ có thể chia theo dòng:

- Worker A nhận `L1 + L5`: net `20.000 + 12.000 = 32.000`.
- Worker B nhận `L2 + L3`: net `4.000 + 10.000 = 14.000`.
- Merge hai subtotal: `32.000 + 14.000 = 46.000`.

Để kiểm tra **số đơn hàng duy nhất**, không cộng các `countDistinct` cục bộ một cách máy móc: O1 có L1 ở worker A và L2 ở worker B. Nếu mỗi worker thấy 2 đơn duy nhất, cộng hai con số sẽ thành 4 thay vì kết quả đúng 3. Cần phân vùng theo `order_id`, merge tập ID, hoặc sử dụng thuật toán/giải pháp đếm distinct phù hợp (có xác định tính chính xác hay xấp xỉ).

Phép cộng amount là phép tổng hợp **có thể merge theo nhóm** khi dữ liệu không trùng và số học an toàn; phép tính AOV là **metric suy diễn**: merge tổng doanh thu và số đơn đúng grain rồi mới chia, không trung bình cộng AOV cục bộ.

## 10. Checklist để một bài kiểm thử thực sự đáng tin

- [ ] Hợp đồng chỉ tiêu nêu rõ đơn vị, trạng thái được phép, cách tính, grain và khóa group.
- [ ] Fixture đủ nhỏ để tính tay; có cả ca bình thường và ca dễ lỗi (một-nhiều, hủy, discount, hai nhóm).
- [ ] Kết quả kỳ vọng được lập **độc lập** và ghi rõ công thức cho từng dòng, từng nhóm.
- [ ] Assert đủ khóa nhóm và đủ chỉ tiêu, không chỉ một tổng cuối.
- [ ] Kiểm tra `count`, `count distinct` và tập dòng sau join/filter.
- [ ] Đối soát các hướng tổng hợp (ngày, SKU, toàn bộ) cùng tập dữ liệu.
- [ ] Có test riêng cho đầu vào rỗng, khóa thiếu, trùng khóa, chia cho 0, giá trị ngoài miền và overflow.
- [ ] Khi có thời gian, test đúng ranh giới múi giờ và cửa sổ; với streaming kiểm tra late/replay/duplicate.
- [ ] Khi có phân tán, kiểm tra merge subtotal và grain trước khi đếm distinct.
- [ ] Test thất bại phải nêu **nhóm nào, expected bao nhiêu, actual bao nhiêu**, để khoanh vùng nhanh.

**Bài tập tự làm:** sửa fixture bằng cách thêm một đơn `O5`, `PAID` ngày 2026-05-02, có hai dòng: `2 × 7.000` giảm `1.000` và `1 × 3.000` không giảm. Hãy tính tay lại `byDay`, tổng toàn bộ, số đơn duy nhất và AOV, rồi cập nhật **giá trị expected** trong test trước khi chạy. Đáp số đối chiếu: O5 net `16.000`; ngày 02-05 net `28.000`; toàn bộ net `62.000`; số đơn PAID `4`; AOV `15.500 VND/đơn`. Tổng gross toàn bộ `67.000`, discount `5.000`.

**Ghi nhớ:** độ tin cậy của kiểm thử tổng hợp đến từ **định nghĩa chỉ tiêu rõ ràng, fixture có dụng ý, phép tính tay độc lập và assertion theo đúng grain**. Khi tập dữ liệu nhỏ đã bóc tách được filter, join và aggregate, ta có nền tảng để kiểm thử pipeline lớn hơn với các vấn đề state, cửa sổ, tải, lỗi và tính đúng khi chạy phân tán.

