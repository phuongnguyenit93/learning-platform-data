# Hoàn thiện hợp đồng, kiểm thử, phép đo và hướng dẫn vận hành

## 1. Đích đến của bài thực hành tổng hợp

Một pipeline **DATA_PROCESSING** chỉ thực sự hoàn thành khi đội phát triển và vận hành có thể trả lời bốn câu hỏi: **dữ liệu nào được chấp nhận, kết quả nào là đúng, hiệu năng nào là đủ và phải làm gì khi có sự cố?** Việc viết xong đoạn Java sử dụng Collections hoặc Stream API để lọc, join và tổng hợp mới giải quyết phần tính toán.

Bài thực hành này biến một chương trình xử lý dữ liệu thành một thành phần có thể bàn giao. Ta sẽ lần lượt hoàn thiện:

1. **Hợp đồng dữ liệu (data contract):** schema, ngữ nghĩa, đơn vị đo, khóa, độ hạt, ranh giới thời gian, lỗi và phiên bản.
2. **Kiểm thử:** đáp án tính tay, kiểm thử từng phép biến đổi, kiểm thử tích hợp, các trường hợp bất thường và tính đúng khi chạy lại.
3. **Phép đo:** throughput, độ trễ, tải bộ nhớ, trạng thái hàng đợi, phân bố khóa, giới hạn tài nguyên và cách so sánh trước/sau tối ưu.
4. **Hướng dẫn vận hành (runbook):** triển khai, quan sát, xử lý cảnh báo, retry, replay, backfill, khôi phục và đối soát sau sự cố.

Trọng tâm của phần **Thực hành tổng hợp** là liên kết các bước chuẩn hóa, lọc, biến đổi, join, group/aggregate với những cam kết đầu-cuối. Ví dụ được viết bằng **Java 17, Collections và Stream API**, sau đó chỉ ra điều gì phải thay đổi khi mở rộng sang batch, streaming và xử lý phân tán.

### Kết quả cần bàn giao

| Hạng mục | Sản phẩm có thể review | Dấu hiệu đạt |
|---|---|---|
| Hợp đồng | Bảng schema, quy tắc biến đổi, version và chính sách lỗi | Không phải đoán ý nghĩa cột hoặc xử lý null |
| Logic | Pipeline Java có đầu vào, đầu ra và hàm tổng hợp rõ ràng | Cùng dữ liệu cho cùng kết quả theo contract |
| Oracle | Fixture nhỏ và bảng expected tính tay | Có thể tính lại mà không chạy code |
| Kiểm thử | Danh sách test và assertion ở nhiều tầng | Lọc, join, group, số học và lỗi được bao phủ |
| Phép đo | Workload profile, SLO, metrics và báo cáo chạy thử | Phát hiện được bottleneck và backlog |
| Vận hành | Runbook, ID truy vết, chính sách replay/rollback | Có thể xử lý sự cố mà không nhân đôi kết quả |

**Ranh giới:** ví dụ dưới đây trình bày một thiết kế có thể triển khai, không giả định đã chạy thử trên hệ thống sản xuất. Những ngưỡng tốc độ/độ trễ chỉ là **mục tiêu minh họa**; cần được thay bằng số liệu thực tế khi áp dụng.

## 2. Tình huống xuyên suốt: báo cáo doanh thu đã thanh toán

Nhiệm vụ của job `daily-paid-revenue` là tính doanh thu **đơn hàng PAID** theo ba chiều:

\[
(\text{business\_date},\ \text{region},\ \text{category})
\]

Nguồn dữ liệu gồm:

- **`orders`:** một hàng cho một đơn, với `order_id`, khu vực, trạng thái và thời điểm sự kiện.
- **`order_lines`:** một hàng cho một dòng sản phẩm, với `line_id`, khóa đơn, SKU, số lượng, giá và giảm giá của dòng.
- **`products`:** danh mục tra cứu, ánh xạ SKU chuẩn hóa sang danh mục `BOOK` hoặc `TECH`.

Luồng xử lý:

```mermaid
flowchart LR
    O["orders"] --> J["Join theo order_id"]
    L["order_lines"] --> V["Validate và normalize SKU"]
    V --> J
    P["products"] --> C["Join danh mục theo SKU"]
    J --> C
    C --> F["Chỉ nhận đơn PAID"]
    F --> G["Group theo ngày, khu vực, danh mục"]
    G --> A["Sum, count, distinct"]
    A --> S["Báo cáo + đối soát + metadata run"]
```

**Grain phải được phân biệt:** đơn hàng là một thực thể; dòng hàng là một thực thể khác; đầu ra là **một nhóm theo ngày × khu vực × danh mục**. Sau join, đếm số dòng không tương đương đếm số đơn. Một đơn có thể xuất hiện ở nhiều danh mục; tổng `distinct_order_count` của các nhóm có thể lớn hơn số đơn duy nhất toàn cục.

### 2.1. Hợp đồng đầu vào

| Tập/trường | Kiểu logic | Bắt buộc | Định nghĩa và ràng buộc |
|---|---|---|---|
| `orders.order_id` | String | Có | ID duy nhất trong tập nguồn |
| `orders.region` | Enum `HCM/HN` | Có | Khu vực của đơn |
| `orders.status` | Enum `PAID/CANCELLED/PENDING` | Có | Chỉ `PAID` vào báo cáo |
| `orders.event_time` | Instant | Có | Thời điểm nghiệp vụ có offset/UTC rõ |
| `order_lines.line_id` | String | Có | ID dòng duy nhất, dùng nhận diện retry |
| `order_lines.order_id` | String | Có | Khóa ngoại tới `orders.order_id` |
| `order_lines.sku` | String | Có | Chuẩn hóa `trim` và uppercase `Locale.ROOT` |
| `order_lines.quantity` | Integer | Có | Lớn hơn 0 |
| `order_lines.unit_price_vnd` | Long | Có | VND nguyên cho một sản phẩm, không âm |
| `order_lines.discount_vnd` | Long | Có | Giảm giá **cấp dòng**, từ 0 đến gross |
| `products.sku` | String | Có | SKU chuẩn hóa duy nhất |
| `products.category` | Enum | Có | `BOOK` hoặc `TECH` |

Quy tắc ràng buộc tham chiếu: mỗi dòng hàng phải có **đúng một** đơn và một SKU hợp lệ trong danh mục. Dòng tham chiếu tới đơn bị hủy vẫn phải hợp lệ về schema; sau khi xác minh, bước filter loại nó khỏi kết quả. Với hệ thống sản xuất, chính sách đối với bản ghi lỗi có thể là từ chối cả lô hoặc cách ly từng bản ghi; trong ví dụ, **mọi vi phạm hợp đồng đều làm lô thất bại**.

### 2.2. Hợp đồng phép biến đổi và đầu ra

| Quy tắc | Kết quả/cam kết |
|---|---|
| Chuẩn hóa SKU | `" book-a " → "BOOK-A"` |
| Join | `order_lines.order_id` tới đơn; SKU chuẩn hóa tới `products` |
| Lọc | Bỏ dòng thuộc đơn có trạng thái khác `PAID` |
| Ngày nghiệp vụ | `LocalDate` theo `Asia/Ho_Chi_Minh` từ `event_time` |
| Gross dòng | `quantity × unit_price_vnd` |
| Net dòng | `gross_vnd − discount_vnd` |
| Khóa nhóm | `(business_date, region, category)` |
| `line_count` | Số dòng PAID sau lọc |
| `units` | Tổng số lượng |
| `gross_vnd` | Tổng doanh thu gộp |
| `discount_vnd` | Tổng giảm giá dòng |
| `net_vnd` | `gross_vnd − discount_vnd` |
| `distinct_orders` | Số `order_id` khác nhau trong **chính nhóm ấy** |

Đồng tiền trong fixture là VND nguyên; vì vậy dùng `long` và `Math.addExact/multiplyExact/subtractExact` để bắt tràn số. Nếu hệ thống có tiền lẻ, nhiều đồng tiền hoặc thuế/phí, phải mở rộng contract (đồng tiền, tỷ giá và hiệu lực, quy tắc làm tròn, cách phân bổ) trước khi reuse logic.

**Ngày nghiệp vụ khác ngày UTC.** `2026-11-28T16:30:00Z` là 23:30 ngày 28/11 tại TP.HCM; `2026-11-28T17:10:00Z` là 00:10 ngày 29/11. Nhóm theo `Instant` UTC bằng cách lấy ngày UTC sẽ sai đối với đơn thứ hai.

### 2.3. Các trường hợp phải được quyết định trong contract

- **Null/rỗng:** thiếu ID, SKU, status, thời điểm, khu vực hoặc category bị từ chối; không tự đoán.
- **Số học:** quantity ≤ 0, giá âm, giảm giá âm hoặc giảm giá lớn hơn gross bị từ chối.
- **Uniqueness:** trùng `order_id`, trùng SKU sau chuẩn hóa hoặc trùng `line_id` là lỗi trong lô này.
- **Không có dòng hợp lệ:** đầu ra là tập nhóm rỗng; nếu yêu cầu đủ ngày với giá trị 0 cần bước sinh nhóm riêng.
- **Dữ liệu thay đổi:** mô hình ví dụ xử lý snapshot; khi có event cập nhật/hủy sau thanh toán, cần hợp đồng upsert/retraction.
- **Lỗi lookup:** SKU chưa xuất hiện trong catalog không được mặc định thành danh mục bất kỳ.
- **Thứ tự nhóm:** không có cam kết thứ tự `Map`; khóa/giá trị mới là hợp đồng.

## 3. Dữ liệu thực hành và đáp án tính tay

Để soạn test không phụ thuộc code, ta tính trước từ ba bảng.

### 3.1. Đơn hàng và danh mục

| Đơn | Khu vực | Trạng thái | `event_time` (UTC) | Ngày nghiệp vụ (+07:00) |
|---|---|---|---|---|
| O1 | HCM | PAID | `2026-11-28T16:30:00Z` | 2026-11-28 |
| O2 | HCM | PAID | `2026-11-28T17:10:00Z` | 2026-11-29 |
| O3 | HN | CANCELLED | `2026-11-28T10:00:00Z` | 2026-11-28 |
| O4 | HN | PAID | `2026-11-28T08:00:00Z` | 2026-11-28 |
| O5 | HN | PAID | `2026-11-29T01:00:00Z` | 2026-11-29 |

| SKU chuẩn | Danh mục |
|---|---|
| BOOK-A | BOOK |
| BOOK-B | BOOK |
| TECH-X | TECH |

### 3.2. Dòng hàng và phép tính trước khi lọc

| Dòng | Đơn | SKU nguồn | Số lượng | Đơn giá VND | Discount VND | Gross VND | Net VND |
|---|---|---|---:|---:|---:|---:|---:|
| L1 | O1 | BOOK-A | 2 | 10.000 | 0 | 20.000 | 20.000 |
| L2 | O1 | TECH-X | 1 | 30.000 | 5.000 | 30.000 | 25.000 |
| L3 | O2 | `" book-a "` | 1 | 10.000 | 1.000 | 10.000 | 9.000 |
| L4 | O2 | TECH-X | 2 | 30.000 | 0 | 60.000 | 60.000 |
| L5 | O3 | BOOK-A | 4 | 10.000 | 0 | 40.000 | **40.000 (loại)** |
| L6 | O4 | BOOK-B | 3 | 8.000 | 2.000 | 24.000 | 22.000 |
| L7 | O5 | TECH-X | 1 | 30.000 | 0 | 30.000 | 30.000 |
| L8 | O5 | BOOK-B | 1 | 8.000 | 0 | 8.000 | 8.000 |
| L9 | O2 | TECH-X | 1 | 30.000 | 3.000 | 30.000 | 27.000 |
| L10 | O4 | BOOK-B | 1 | 8.000 | 0 | 8.000 | 8.000 |

Chỉ `L5` bị loại vì thuộc đơn `O3` bị hủy. Có **10 dòng đầu vào, 9 dòng PAID, 4 đơn PAID khác nhau**. SKU của L3 cần chuẩn hóa trước khi join.

### 3.3. Bảng expected theo khóa nhóm

| Ngày | Khu vực | Danh mục | Dòng | Units | Gross VND | Discount VND | Net VND | Distinct orders trong nhóm |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 28/11 | HCM | BOOK | 1 | 2 | 20.000 | 0 | **20.000** | 1 |
| 28/11 | HCM | TECH | 1 | 1 | 30.000 | 5.000 | **25.000** | 1 |
| 28/11 | HN | BOOK | 2 | 4 | 32.000 | 2.000 | **30.000** | 1 |
| 29/11 | HCM | BOOK | 1 | 1 | 10.000 | 1.000 | **9.000** | 1 |
| 29/11 | HCM | TECH | 2 | 3 | 90.000 | 3.000 | **87.000** | 1 |
| 29/11 | HN | TECH | 1 | 1 | 30.000 | 0 | **30.000** | 1 |
| 29/11 | HN | BOOK | 1 | 1 | 8.000 | 0 | **8.000** | 1 |
| **Tổng** | | | **9** | **13** | **220.000** | **11.000** | **209.000** | **4 toàn cục** |

Kiểm chứng:

- 28/11: `20.000 + 25.000 + 30.000 = 75.000 VND`.
- 29/11: `9.000 + 87.000 + 30.000 + 8.000 = 134.000 VND`.
- Tổng: `75.000 + 134.000 = 209.000 VND`.
- Phép đối soát số học: `220.000 − 11.000 = 209.000 VND`.

Tổng distinct orders **không bằng** cộng cột distinct của các nhóm: `1+1+1+1+1+1+1=7` trong khi toàn bộ chỉ có 4 đơn (O1, O2, O4, O5). Một đơn bán hàng có thể tạo dòng ở nhiều danh mục; distinct count không cộng được giữa các nhóm có tập ID giao nhau.

Đây là **test oracle độc lập**. Nếu pipeline viết bằng hai thuật toán cùng sai, bảng expected vẫn có khả năng phát hiện lỗi.

## 4. Hiện thực Java 17: chuẩn hóa, join, lọc và tổng hợp

Chương trình sau sử dụng `record` cho dữ liệu và tổng bất biến. Việc chuẩn hóa, kiểm tra tham chiếu và tính số tiền được gom vào `preparePaidFacts`; hai phép tổng hợp độc lập về cách viết (vòng lặp và Stream API) cùng sử dụng các fact đã được xác thực.

Có thể lưu toàn bộ đoạn mã vào `IntegratedDeliveryPractice.java` khi tự thực hành. Mục tiêu của ví dụ là chứng minh hành vi và dữ liệu kỳ vọng; bài viết không giả định đã benchmark hay triển khai database.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public class IntegratedDeliveryPractice {
    private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");

    enum Region { HCM, HN }
    enum Status { PAID, CANCELLED, PENDING }
    enum Category { BOOK, TECH }

    record Order(String id, Region region, Status status, Instant eventTime) {}
    record OrderLine(
            String id, String orderId, String sku,
            int quantity, long unitPriceVnd, long discountVnd) {}
    record Product(String sku, Category category) {}

    record GroupKey(LocalDate day, Region region, Category category) {}

    record Fact(
            String lineId, String orderId,
            GroupKey key, long quantity,
            long grossVnd, long discountVnd, long netVnd) {}

    record Summary(
            long lineCount, long units, long grossVnd,
            long discountVnd, long netVnd, Set<String> orderIds) {

        static final Summary ZERO =
                new Summary(0, 0, 0, 0, 0, Set.of());

        static Summary one(Fact fact) {
            return new Summary(
                    1, fact.quantity(), fact.grossVnd(),
                    fact.discountVnd(), fact.netVnd(),
                    Set.of(fact.orderId()));
        }

        Summary plus(Summary other) {
            Set<String> union = new HashSet<>(orderIds);
            union.addAll(other.orderIds());
            return new Summary(
                    Math.addExact(lineCount, other.lineCount),
                    Math.addExact(units, other.units),
                    Math.addExact(grossVnd, other.grossVnd),
                    Math.addExact(discountVnd, other.discountVnd),
                    Math.addExact(netVnd, other.netVnd),
                    Set.copyOf(union));
        }

        int distinctOrders() { return orderIds.size(); }
    }

    static String skuKey(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing SKU");
        }
        return value.trim().toUpperCase(Locale.ROOT);
    }

    static void require(boolean ok, String message) {
        if (!ok) throw new IllegalArgumentException(message);
    }

    static List<Fact> preparePaidFacts(
            List<Order> orders, List<OrderLine> lines,
            List<Product> products) {

        Objects.requireNonNull(orders, "orders");
        Objects.requireNonNull(lines, "lines");
        Objects.requireNonNull(products, "products");

        Map<String, Order> orderById = new HashMap<>();
        for (Order order : orders) {
            Objects.requireNonNull(order, "order");
            require(order.id() != null && !order.id().isBlank(),
                    "Missing order ID");
            require(order.region() != null && order.status() != null
                            && order.eventTime() != null,
                    "Missing order attributes: " + order.id());
            require(orderById.putIfAbsent(order.id(), order) == null,
                    "Duplicate order ID: " + order.id());
        }

        Map<String, Category> categoryBySku = new HashMap<>();
        for (Product product : products) {
            Objects.requireNonNull(product, "product");
            String sku = skuKey(product.sku());
            require(product.category() != null,
                    "Missing product category: " + sku);
            require(categoryBySku.putIfAbsent(sku, product.category()) == null,
                    "Duplicate catalog SKU: " + sku);
        }

        Set<String> seenLineIds = new HashSet<>();
        List<Fact> paidFacts = new ArrayList<>();

        for (OrderLine line : lines) {
            Objects.requireNonNull(line, "line");
            require(line.id() != null && !line.id().isBlank(),
                    "Missing line ID");
            require(seenLineIds.add(line.id()),
                    "Duplicate line ID: " + line.id());
            require(line.orderId() != null && !line.orderId().isBlank(),
                    "Missing order reference: " + line.id());
            Order order = orderById.get(line.orderId());
            require(order != null, "Unknown order: " + line.orderId());

            String sku = skuKey(line.sku());
            Category category = categoryBySku.get(sku);
            require(category != null, "Unknown product: " + sku);
            require(line.quantity() > 0 && line.unitPriceVnd() >= 0
                            && line.discountVnd() >= 0,
                    "Invalid quantity/price/discount: " + line.id());

            long gross = Math.multiplyExact(
                    (long) line.quantity(), line.unitPriceVnd());
            require(line.discountVnd() <= gross,
                    "Discount exceeds gross: " + line.id());
            long net = Math.subtractExact(gross, line.discountVnd());

            // Validate tất cả record, kể cả record sẽ bị filter.
            if (order.status() != Status.PAID) continue;

            LocalDate day = LocalDate.ofInstant(
                    order.eventTime(), BUSINESS_ZONE);
            GroupKey key = new GroupKey(day, order.region(), category);
            paidFacts.add(new Fact(
                    line.id(), order.id(), key, line.quantity(),
                    gross, line.discountVnd(), net));
        }
        return List.copyOf(paidFacts);
    }

    static Map<GroupKey, Summary> withLoop(List<Fact> facts) {
        Map<GroupKey, Summary> result = new HashMap<>();
        for (Fact fact : facts) {
            result.merge(
                    fact.key(), Summary.one(fact), Summary::plus);
        }
        return result;
    }

    static Map<GroupKey, Summary> withStream(List<Fact> facts) {
        return facts.stream().collect(Collectors.groupingBy(
                Fact::key,
                Collectors.reducing(
                        Summary.ZERO, Summary::one, Summary::plus)));
    }

    static void assertEquals(Object expected, Object actual, String what) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(what + ": expected="
                    + expected + ", actual=" + actual);
        }
    }

    static List<Order> orders() {
        return List.of(
                new Order("O1", Region.HCM, Status.PAID,
                        Instant.parse("2026-11-28T16:30:00Z")),
                new Order("O2", Region.HCM, Status.PAID,
                        Instant.parse("2026-11-28T17:10:00Z")),
                new Order("O3", Region.HN, Status.CANCELLED,
                        Instant.parse("2026-11-28T10:00:00Z")),
                new Order("O4", Region.HN, Status.PAID,
                        Instant.parse("2026-11-28T08:00:00Z")),
                new Order("O5", Region.HN, Status.PAID,
                        Instant.parse("2026-11-29T01:00:00Z")));
    }

    static List<Product> products() {
        return List.of(
                new Product("BOOK-A", Category.BOOK),
                new Product("BOOK-B", Category.BOOK),
                new Product("TECH-X", Category.TECH));
    }

    static List<OrderLine> lines() {
        return List.of(
                new OrderLine("L1", "O1", "BOOK-A", 2, 10_000, 0),
                new OrderLine("L2", "O1", "TECH-X", 1, 30_000, 5_000),
                new OrderLine("L3", "O2", " book-a ", 1, 10_000, 1_000),
                new OrderLine("L4", "O2", "TECH-X", 2, 30_000, 0),
                new OrderLine("L5", "O3", "BOOK-A", 4, 10_000, 0),
                new OrderLine("L6", "O4", "BOOK-B", 3, 8_000, 2_000),
                new OrderLine("L7", "O5", "TECH-X", 1, 30_000, 0),
                new OrderLine("L8", "O5", "BOOK-B", 1, 8_000, 0),
                new OrderLine("L9", "O2", "TECH-X", 1, 30_000, 3_000),
                new OrderLine("L10", "O4", "BOOK-B", 1, 8_000, 0));
    }

    public static void main(String[] args) {
        List<Fact> facts =
                preparePaidFacts(orders(), lines(), products());

        LocalDate d28 = LocalDate.parse("2026-11-28");
        LocalDate d29 = LocalDate.parse("2026-11-29");
        Map<GroupKey, Summary> expected = Map.of(
                new GroupKey(d28, Region.HCM, Category.BOOK),
                new Summary(1, 2, 20_000, 0, 20_000, Set.of("O1")),
                new GroupKey(d28, Region.HCM, Category.TECH),
                new Summary(1, 1, 30_000, 5_000, 25_000, Set.of("O1")),
                new GroupKey(d28, Region.HN, Category.BOOK),
                new Summary(2, 4, 32_000, 2_000, 30_000, Set.of("O4")),
                new GroupKey(d29, Region.HCM, Category.BOOK),
                new Summary(1, 1, 10_000, 1_000, 9_000, Set.of("O2")),
                new GroupKey(d29, Region.HCM, Category.TECH),
                new Summary(2, 3, 90_000, 3_000, 87_000, Set.of("O2")),
                new GroupKey(d29, Region.HN, Category.TECH),
                new Summary(1, 1, 30_000, 0, 30_000, Set.of("O5")),
                new GroupKey(d29, Region.HN, Category.BOOK),
                new Summary(1, 1, 8_000, 0, 8_000, Set.of("O5")));

        Map<GroupKey, Summary> loop = withLoop(facts);
        Map<GroupKey, Summary> stream = withStream(facts);

        // Oracle được nhập độc lập từ bảng tính tay.
        assertEquals(9, facts.size(), "paid line count");
        assertEquals(expected, loop, "loop aggregation");
        assertEquals(expected, stream, "stream aggregation");
        assertEquals(loop, stream, "implementations agree");

        Summary all = loop.values().stream()
                .reduce(Summary.ZERO, Summary::plus);
        assertEquals(
                new Summary(9, 13, 220_000, 11_000, 209_000,
                        Set.of("O1", "O2", "O4", "O5")),
                all, "grand total + distinct orders");

        // Không phụ thuộc thứ tự fact.
        List<Fact> reversed = new ArrayList<>(facts);
        Collections.reverse(reversed);
        assertEquals(loop, withLoop(reversed), "order invariance");
        assertEquals(stream, withStream(reversed), "stream invariance");

        assertEquals(Map.of(), withLoop(List.of()), "empty loop");
        assertEquals(Map.of(), withStream(List.of()), "empty stream");

        System.out.println("PASS: contract and hand-calculated oracle");
        System.out.println("paid_lines=9, groups=7, orders=4, net_vnd=209000");
    }
}
```

### 4.1. Ý nghĩa các lựa chọn trong code

- `preparePaidFacts` là ranh giới **validate → normalize → join → filter → derive**. Cả vòng lặp và Stream dùng cùng fact để tập trung kiểm tra phép group; oracle vẫn kiểm tra cả pipeline vì giá trị expected được lập độc lập.
- `LocalDate.ofInstant(..., BUSINESS_ZONE)` tránh lấy nhầm ngày UTC; ngày nghiệp vụ được tạo trước khi group.
- `Summary.orderIds` là một tập để minh họa `count distinct` chính xác; khi merge nhóm, phép hợp của các tập mới cho kết quả đúng cả khi O2 có nhiều dòng cùng nhóm.
- `Summary::plus` sử dụng phép cộng có kiểm tra tràn; tính bất biến giúp giảm nguy cơ mutation ngoài ý muốn.
- `Map.equals` kiểm tra toàn bộ khóa và giá trị; không giả định thứ tự của `HashMap`.
- `Set.copyOf` và `List.copyOf` giúp đầu ra trung gian khó bị thay đổi ngoài ý muốn.
- Dữ liệu không hợp lệ bị từ chối ngay, kể cả khi thuộc đơn sẽ bị lọc. Nếu muốn xử lý lỗi từng record thay vì từ chối cả lô, phải đổi hợp đồng, đầu ra và kiểm thử tương ứng.

**Giới hạn của ví dụ:** giữ tập `orderIds` theo nhóm là cách rõ ràng để dạy đếm duy nhất nhưng tốn bộ nhớ ở dữ liệu lớn. Trong thực tế, có thể tính distinct ở grain đơn trước khi join, dùng state/set có TTL phù hợp hoặc giải pháp xấp xỉ khi nghiệp vụ cho phép; tuyệt đối không thay một metric chính xác bằng số xấp xỉ mà không công bố.

**Lưu ý về số học:** `Math.addExact` và `Math.multiplyExact` ném lỗi khi tràn số nguyên; ở các phép cộng giảm theo `long`, không dùng `Collectors.summingLong` nếu contract yêu cầu phát hiện overflow vì collector đó không tự kiểm tra tràn.

## 5. Hoàn thiện hợp đồng dưới dạng phiên bản có thể kiểm soát

Một mô tả cô đọng để review cùng code (minh họa YAML, chưa phải tệp cấu hình bắt buộc):

```yaml
contract_id: daily-paid-revenue
contract_version: 1.0.0
pipeline_version: example-v1
input:
  orders:
    key: order_id
    required: [order_id, region, status, event_time]
  order_lines:
    key: line_id
    required: [line_id, order_id, sku, quantity, unit_price_vnd, discount_vnd]
  products:
    key: sku_normalized
normalization:
  sku: trim_and_uppercase_locale_root
  timezone_for_business_date: Asia/Ho_Chi_Minh
filter:
  order_status: PAID
group_key: [business_date, region, category]
measures:
  line_count: count_line_ids_after_filter
  units: sum_quantity
  gross_vnd: sum_quantity_times_unit_price_vnd
  discount_vnd: sum_line_discount_vnd
  net_vnd: gross_vnd_minus_discount_vnd
  distinct_orders: exact_distinct_order_id_per_group
error_policy: fail_batch_on_any_contract_violation
empty_input: no_output_groups
output_write_policy: replace_run_result_atomically
```

### 5.1. Quản lý thay đổi hợp đồng

| Thay đổi | Ảnh hưởng | Hành động cần làm |
|---|---|---|
| Thêm cột tùy chọn không làm thay đổi metric | Thường tương thích | Cập nhật schema, test reader |
| Thay timezone ngày nghiệp vụ | Có thể đổi nhóm ngày và tổng lịch sử | Version semantic, test ranh giới ngày, backfill có kiểm soát |
| Đổi `discount_vnd` từ giảm giá dòng sang giảm giá đơn | Đổi grain và quy tắc tổng | Thiết kế metric mới/contract version mới |
| Đổi tiền VND sang đơn vị nghìn VND | Thay đổi đơn vị đo | Đổi tên/schema, test hệ số và rounding |
| Cho phép `CANCELLED` xuất hiện với hoàn tiền | Thay đổi điều kiện lọc và net | Thêm rule, fixture và oracle mới |
| Thay lookup danh mục theo phiên bản hiệu lực | Join thay đổi theo event time | Lưu snapshot/catalog version, test temporal join |

Ghi `contract_version` và `pipeline_version` cùng đầu ra hoặc metadata run để có thể giải thích vì sao hai lần chạy cùng ngày lại khác nhau. Không thay nghĩa của một cột hiện có một cách âm thầm.

## 6. Chiến lược kiểm thử trước khi bàn giao

Một chiến lược tốt kết hợp **đúng giá trị**, **đúng ngữ nghĩa**, **đúng khi gặp lỗi** và **đúng sau retry**.

### 6.1. Ma trận kiểm thử

| Lớp kiểm thử | Ca thử | Kết quả mong đợi |
|---|---|---|
| Normalize | `" book-a "` | Join được `BOOK-A` |
| Join | `L3.order_id=O2`, SKU `BOOK-A` | Phân loại HCM/BOOK, ngày 29/11 |
| Filter | `O3.status=CANCELLED` | L5 bị loại; tổng 9 dòng |
| Aggregate | L4 và L9 cùng nhóm HCM/TECH ngày 29/11 | `net=87.000`, `lineCount=2`, `distinctOrders=1` |
| Group date | O1 lúc 16:30Z, O2 lúc 17:10Z | Nằm ở **hai ngày nghiệp vụ khác nhau** |
| Oracle | Fixture đầy đủ | 7 nhóm, gross 220.000, discount 11.000, net 209.000 |
| Distinct toàn cục | O1, O2, O4, O5 | 4 đơn, không cộng 7 từ từng nhóm |
| Empty input | `lines=[]` | Map kết quả rỗng |
| Missing join key | Dòng tham chiếu `OX` | Lỗi contract; không âm thầm bỏ |
| Missing SKU | SKU không có catalog | Lỗi contract; không tự tạo danh mục |
| Duplicate | Hai dòng cùng `line_id` | Lỗi ở lô hiện tại |
| Invalid numeric | Quantity 0, discount > gross, số âm | Lỗi contract |
| Overflow | Quantity × price vượt `long` | Bắt lỗi tràn |
| Invariance | Đảo thứ tự danh sách fact | Kết quả map không đổi |
| Partition | Chia fact thành hai tập không giao nhau | Merge subtotal bằng `Summary.plus` cho cùng kết quả |
| Replay | Phát lại cùng event vào pipeline streaming | Kết quả theo chính sách dedup/idempotency |
| Sink failure | Thất bại khi ghi một phần kết quả | Không công bố báo cáo nửa vời |

Những ca replay và sink failure là **kịch bản hệ thống cần kiểm thử thêm**; `List`/`Map` trong ví dụ Java chưa cung cấp checkpoint và transaction thật.

### 6.2. Kiểm thử tính chất và phép đối soát

Bên cạnh oracle cụ thể, bảo vệ các bất biến:

\[
\sum_{\text{groups}} \text{net} =
\sum_{\text{groups}} \text{gross} -
\sum_{\text{groups}} \text{discount}
\]

\[
\text{input line count} =
\text{accepted line count} + \text{filtered line count} + \text{rejected line count}
\]

Công thức thứ hai áp dụng khi chính sách **phân loại mỗi dòng đúng một lần** và không tạo/bỏ nhân bản giữa các bước. Với ví dụ fail-fast, kết quả chỉ được công bố nếu lô qua validation; ở trường hợp thành công, ta có `10=9+1+0`.

Những tính chất quan trọng khác:

- Thêm một đơn `CANCELLED` hợp lệ không làm thay đổi các tổng `PAID`.
- Hoán vị thứ tự fact không thay đổi kết quả group khi phép cộng hợp lệ và không overflow.
- Tách input thành các tập không giao nhau, group riêng rồi merge bằng phép kết hợp đúng phải cho cùng kết quả.
- Không dùng `sum(distinctOrdersPerGroup)` để suy ra distinct orders toàn cục.
- Nếu thay đổi timezone, phải có test ranh giới của ngày và **chủ động chấp nhận** nhóm ngày mới theo contract.

### 6.3. Các phép kiểm tra sau mỗi stage

Không chỉ assert tổng cuối. Với fixture, số đo nên là:

| Ranh giới | Chỉ số cần xác minh | Kỳ vọng |
|---|---|---|
| Input | Số order / line / product | `5 / 10 / 3` |
| Validate | Dòng sai và ID trùng | `0 / 0` |
| Normalize + join | Dòng tham chiếu đầy đủ | `10` |
| Filter PAID | Dòng được giữ / bị loại | `9 / 1` |
| Aggregate | Số nhóm | `7` |
| Output | Gross / discount / net | `220.000 / 11.000 / 209.000` |
| Global distinct | `order_id` duy nhất | `4` |

Khi một test thất bại, các checkpoint này giúp khoanh vùng: sai count sau join là vấn đề tham chiếu/cardinality; sai số nhóm nhưng net tổng đúng là vấn đề khóa group hoặc ngày; sai net nhưng gross đúng thường liên quan discount.

## 7. Phép đo hiệu năng có mục tiêu và cùng định nghĩa

### 7.1. Chọn workload đại diện

Fixture nhỏ chứng minh **tính đúng**; nó không chứng minh hiệu năng. Tạo thêm workload lớn dựa trên profile thực tế:

| Kịch bản | Kích thước minh họa | Phân bố/đặc tính | Mục đích |
|---|---:|---|---|
| S0 - correctness | 10 line | Tính tay được | Regression và oracle |
| S1 - baseline | 100.000 line | Nhiều SKU, đều khu vực | Đo tốc độ cơ sở |
| S2 - representative | 1.000.000 line | Skew theo SKU và khu vực như thực tế | Đo hash/state/join |
| S3 - high cardinality | 1.000.000 line | Nhiều khóa nhóm hoặc nhiều cửa sổ | Đo bộ nhớ state |
| S4 - wide rows | 1.000.000 line | Payload kích thước lớn, p99 rộng | Đo byte throughput và GC |
| S5 - replay + late | Theo profile nguồn | Trùng ID, event đến muộn | Kiểm tra tính đúng khi tăng tải |
| S6 - slow sink | Giảm công suất ghi đích | Backpressure, lag, độ trễ phục hồi | Đo ổn định đầu-cuối |

**Lưu ý phân bố:** nếu chỉ có hai region, hai category và vài ngày, cardinality của khóa group rất nhỏ, dù có hàng triệu đơn. Muốn kiểm tra state lớn, cần kịch bản theo khách hàng/SKU/khung thời gian thực tế hoặc tăng số cửa sổ. Đừng nhầm số dòng nguồn với số khóa nhóm.

Khi sinh dữ liệu, giữ lại `seed`, schema, phiên bản generator, tỷ lệ invalid/duplicate, kích thước byte và tỷ lệ hot key để có thể chạy lại và so sánh.

### 7.2. Xác định rõ phép đo

| Metric | Định nghĩa | Tại sao cần |
|---|---|---|
| `input_rows/s` | Dòng nguồn đọc mỗi giây | Đo tải thật, kể cả dòng bị lọc |
| `accepted_rows/s` | Dòng PAID đã hợp lệ/giây | Đánh giá work thực sự vào aggregate |
| `join_output_rows/s` | Dòng sau join/giây | Bắt lỗi fan-out ngoài dự kiến |
| `output_groups` | Số nhóm được tạo | Theo dõi cardinality |
| `run_wall_time` | Thời gian từ bắt đầu job đến đầu ra có hiệu lực | So deadline batch |
| `end_to_end_latency` | Từ mốc ingest/event đã quy định đến commit của output | So SLO streaming |
| `queue_lag` | Dữ liệu còn chờ xử lý | Bắt nghẽn và backpressure |
| `heap_used/GC_pause` | Dùng heap, tần suất và thời gian GC | Tìm chi phí materialization/state |
| `sink_commit_rate` | Output được ghi thành công/giây | Đo công suất thật sự của đích |
| `error/retry/duplicate_rate` | Lỗi, lần thử và event trùng theo mẫu số rõ | Đánh giá độ tin cậy |

Đo p50/p95/p99 độ trễ đầu-cuối thay vì chỉ average. Với batch không có yêu cầu phản hồi theo event, deadline và tổng tài nguyên thường quan trọng hơn latency từng phần tử.

### 7.3. Ngưỡng tham khảo để xây thử nghiệm

Ví dụ nếu một hệ thống được yêu cầu:

- Batch 1 triệu dòng hoàn thành trong **120 giây** trên cấu hình chuẩn.
- Streaming nhận ổn định **5.000 event/s** và p99 end-to-end **≤ 2 giây**.
- Sau burst **10.000 event/s trong 30 giây**, backlog phải trở về ngưỡng bình thường trong vòng **90 giây**.
- Mọi lần chạy thành công đều không có sai lệch count/sum và không bỏ sót event.

Các ngưỡng này là **giả định đào tạo**, phải được phê chuẩn bằng yêu cầu nghiệp vụ và số liệu thật. Cần ghi số CPU, memory, worker, partition, heap, database/sink, byte trung bình, phân bố khóa và trạng thái cache cùng mỗi phép đo.

**Đánh giá backlog bằng phép tính tay:** nếu nguồn phát 5.000/s nhưng downstream chỉ xử lý 4.000/s, backlog tăng 1.000/s. Sau 60 giây là khoảng 60.000 event. Một queue lớn hơn chỉ trì hoãn việc đầy; không tăng năng lực. Để thành công, phải nâng công suất downstream, giảm nguồn hoặc chấp nhận cơ chế lưu backlog bền vững theo SLO.

### 7.4. Phép đo Java đơn giản và giới hạn

Ở trong một JVM, có thể đo elapsed time bằng `System.nanoTime()`:

```java
long startedNanos = System.nanoTime();
Map<GroupKey, Summary> result = withStream(facts);
long elapsedNanos = System.nanoTime() - startedNanos;

System.out.println("elapsed_ms=" + elapsedNanos / 1_000_000.0);
System.out.println("groups=" + result.size());
```

**Không lấy một phép đo ngắn làm benchmark chính thức.** JVM cần warm-up, JIT và GC làm kết quả dao động; code phía trên chỉ đo phần aggregation trên dữ liệu đã được chuẩn bị, không bao gồm đọc nguồn, join, ghi sink, network hay checkpoint. Khi so sánh loop với Stream API, giữ cùng dataset, số lần chạy, cấu hình JVM và xác minh map kết quả. Nếu cần microbenchmark đáng tin, dùng công cụ benchmark phù hợp như JMH; kiểm thử tải đầu-cuối phải đo cả các tầng nguồn/sink.

## 8. Thiết kế log, metric, trace và lineage trước khi vận hành

### 8.1. Định danh cho một lần chạy

Một quy ước đơn giản:

- `job_id`: tên ổn định như `daily-paid-revenue`.
- `run_id`: ID mới cho **mỗi lần thực thi mới**.
- `logical_date` hoặc `window_id`: phạm vi dữ liệu nghiệp vụ, có thể giữ nguyên qua backfill.
- `stage_id`: `read`, `validate`, `normalize`, `join`, `filter`, `aggregate`, `write`.
- `partition_id` và `partition_epoch`: phần việc cụ thể của từng stage nếu phân tán.
- `attempt`: lần thử lại task hoặc run.
- `contract_version`, `pipeline_version`, `source_snapshot_id`: đủ thông tin để giải thích kết quả.

Khi retry một partition, giữ định danh logic và thay `attempt`; khi tạo một run backfill, tạo `run_id` mới và ghi quan hệ với run trước. **`run_id` không được dùng làm khóa idempotency nghiệp vụ** nếu cùng một sự kiện có thể xuất hiện trong nhiều lần chạy.

### 8.2. Structured log cho pipeline

Một log tổng kết run có thể như sau:

```json
{
  "event": "pipeline_run_completed",
  "job_id": "daily-paid-revenue",
  "run_id": "example-run-001",
  "contract_version": "1.0.0",
  "pipeline_version": "example-v1",
  "source_snapshot_id": "snapshot-demo-001",
  "status": "SUCCEEDED",
  "input_orders": 5,
  "input_lines": 10,
  "input_products": 3,
  "accepted_lines": 9,
  "filtered_lines": 1,
  "invalid_lines": 0,
  "output_groups": 7,
  "gross_vnd": 220000,
  "discount_vnd": 11000,
  "net_vnd": 209000,
  "distinct_orders": 4
}
```

Đây là **ví dụ cấu trúc log và giá trị mong đợi của fixture**, không phải log đã phát từ hệ thống đang chạy.

Mỗi stage nên có `stage_id`, counts in/out, duration, status và `error_code` nếu lỗi. Với streaming/distributed, bổ sung partition, attempt, checkpoint, watermark và sink commit. Log dữ liệu lỗi nên mang ID nguồn và lý do, tránh in toàn bộ payload có thông tin nhạy cảm.

### 8.3. Gắn nhãn metric hợp lý

Các metric tổng hợp có thể là `pipeline_records_total{job,stage,result}`, `pipeline_run_duration_seconds{job,status}`, `pipeline_lag_seconds{job,source}` và `pipeline_sink_errors_total{job,error_class}`.

Không đặt `event_id` hay `run_id` ngẫu nhiên vào mọi nhãn metric: số lượng chuỗi thời gian sẽ tăng rất nhanh. ID có cardinality cao nên dùng để truy log/trace hoặc kho metadata run; dashboard và alert dùng nhãn có số giá trị giới hạn.

Trace thể hiện một số đường xử lý được chọn để hiểu chỗ chờ và call phụ thuộc. Trace được sampling nên không thay cho đối soát số lượng record. Với group hoặc join, lineage thường cần snapshot/range manifest và quy tắc tạo đầu ra, thay vì cố gắn một `event_id` duy nhất cho tổng của hàng triệu dòng.

## 9. Hướng dẫn vận hành: chuẩn bị, chạy, xác minh và bàn giao

### 9.1. Trước khi chạy

1. Xác định `contract_version`, `pipeline_version` và phiên bản lookup `products`.
2. Chốt khoảng dữ liệu: `business_date` hoặc `window_start/end` cùng timezone.
3. Chọn snapshot/offset nguồn có thể tái dựng; lưu `source_snapshot_id`.
4. Kiểm tra tài nguyên: CPU, heap, worker, partition, disk, network, dung lượng sink và retention.
5. Đảm bảo output được ghi qua cơ chế **staging → validate → atomic publish** hoặc phương án transaction/upsert có semantics tương đương.
6. Lấy `run_id` mới và ghi metadata run `QUEUED/RUNNING`.
7. Chạy sanity fixture, kiểm tra contract/đầu ra đã công bố và tương thích schema.
8. Xác nhận dashboard/alert và quyền truy vấn log/trace đã sẵn sàng.

### 9.2. Khi đang chạy

- Theo dõi `input_count`, `accepted_count`, `invalid_count`, `output_count`, tổng tiền và số nhóm.
- Giám sát throughput, p95/p99 latency hoặc deadline batch, heap/GC, queue lag, lỗi và retries.
- Khi join có fan-out khác dự kiến, kiểm tra catalog có trùng SKU/vi phạm key contract không.
- Nếu lỗi chất lượng theo chính sách `fail_batch`, dừng publish và ghi lỗi có thể tái hiện.
- Nếu downstream chậm, kích hoạt bounded queue/backpressure và giữ backlog ở nơi phù hợp; không tăng buffer vô hạn.
- Chỉ chuyển run sang `SUCCEEDED` khi dữ liệu đã được **commit và đối soát**; hoàn thành tính toán trong memory chưa đồng nghĩa publish thành công.

### 9.3. Sau khi chạy

Bảng đối soát tối thiểu:

| Kiểm tra | Fixture mong đợi | Nếu lệch |
|---|---:|---|
| Input orders | 5 | Sai snapshot/source |
| Input lines | 10 | Thiếu/trùng đầu vào |
| Accepted lines | 9 | Sai filter, trạng thái |
| Filtered lines | 1 | Sai status hoặc logic loại |
| Output groups | 7 | Sai khóa nhóm/ngày/catalog |
| Gross VND | 220.000 | Sai quantity, giá hoặc join |
| Discount VND | 11.000 | Sai discount hoặc nhân bản |
| Net VND | 209.000 | Sai phép trừ/tổng |
| Distinct orders | 4 | Đếm sai grain |

Đối với dữ liệu thực, thay số fixture bằng giá trị từ oracle/snapshot đã được đối chiếu. Chỉ publish khi checks qua ngưỡng chấp nhận theo contract. Ghi trạng thái `SUCCEEDED` hoặc `FAILED` cùng run metadata, số lỗi và phiên bản đầu vào.

## 10. Runbook xử lý sự cố thường gặp

| Triệu chứng | Kiểm tra theo thứ tự | Hướng xử lý | Sau xử lý phải xác minh |
|---|---|---|---|
| Không tìm thấy `order_id` | ID dòng, snapshot order, thời điểm join | Fail/quarantine theo contract; sửa nguồn/đồng bộ snapshot | Không có orphan trong tập đã publish |
| SKU mới không có catalog | SKU sau normalize, catalog version | Cập nhật catalog có kiểm soát, backfill | Số dòng qua join và category đúng |
| Tổng net lớn bất thường | Số dòng trước/sau join, trùng `line_id`, fan-out | Sửa cardinality hoặc dedup đúng ID | Gross/discount/net và per-group khớp |
| Nhóm sai ngày | `event_time`, timezone, window bound | Sửa rule ngày, version và backfill | Fixture ranh giới ngày đạt |
| p99/lag tăng | Input rate, queue, worker nóng, sink commit | Điều tiết upstream, tăng năng lực downstream | Lag giảm, không mất/nhân đôi event |
| Worker retry lặp | Error code, attempt, checkpoint, ID nguồn | Backoff có giới hạn; tách lỗi dữ liệu và lỗi tạm | Retry không tạo duplicate |
| Sink ghi một phần | Transaction/staging, commit marker, run ID | Không publish run nửa vời; rollback hoặc retry idempotent | Chỉ một snapshot output có hiệu lực |
| State/window phình | Key cardinality, late events, TTL, watermark | Điều chỉnh cấu hình theo semantics đã chốt | State ổn định và kết quả đúng |
| Mất một partition | Partition/epoch, input offset, checkpoint | Khôi phục state và replay có kiểm soát | Đối soát event ID và tổng cuối |

### 10.1. Cách xử lý khi kiểm thử cho thấy kết quả sai

1. Dừng publish của run bị nghi sai; giữ nguyên dữ liệu và metadata để điều tra.
2. Ghi `run_id`, version, source snapshot và stage có số liệu lệch.
3. So sánh count/sum qua từng bước để tìm vị trí sai.
4. Cô lập input tối thiểu tái hiện được lỗi, bổ sung regression test.
5. Sửa transform hoặc contract, cập nhật phiên bản khi đổi semantics.
6. Tạo run backfill/repair mới với quan hệ tới run cũ.
7. Đối soát lại toàn bộ key và các tổng; chỉ sau đó mới chuyển output có hiệu lực.

Không chỉnh trực tiếp số liệu đầu ra cho khớp báo cáo mà bỏ qua nguồn gốc; điều đó làm mất khả năng tái lập và có thể che lỗi lớn hơn.

### 10.2. Retry, replay, rollback và idempotency

Phân biệt rõ:

- **Retry tác vụ:** xử lý lại do lỗi tạm trong cùng run/task logic, attempt thay đổi.
- **Replay sự kiện:** nguồn phát lại cùng event; `event_id`/business key phải đủ ổn định để nhận ra trùng.
- **Backfill:** một run mới xử lý lại khoảng dữ liệu cũ, có thể dùng snapshot hoặc version khác.
- **Rollback:** ngừng đưa bản kết quả mới vào sử dụng và trở lại output đã được xác minh; không giả định đảo ngược mọi side effect là đơn giản.

**Chọn khóa đầu ra theo ngữ nghĩa.** Nếu báo cáo là một projection duy nhất cho mỗi `(business_date, region, category)`, khóa nghiệp vụ có thể là bộ ba ấy, kèm version/quy tắc publish. Một bảng audit lịch sử thì có thể thêm `run_id` để lưu đủ các lần chạy. Nếu đưa `run_id` vào khóa projection hiện tại, backfill dễ tạo nhiều bản cùng nghĩa.

Để đạt exactly-once ở ranh giới mong muốn cần kết hợp checkpoint/offset commit, state, sink transaction hoặc upsert idempotent. **Có ID là điều kiện quan sát/dedup hữu ích, không tự tạo bảo đảm exactly-once.**

## 11. Chuyển cùng hợp đồng sang batch, streaming và xử lý phân tán

### 11.1. Batch

- Chốt snapshot đầu vào và catalog trước khi tính; backfill có `run_id` mới.
- Đọc theo chunk nếu bộ nhớ không chứa hết input; merge `Summary` theo đúng khóa.
- Có staging để không xuất bản dữ liệu chỉ chạy được một phần.
- Kết quả cuối phải đối soát theo count, group key và sum; nếu tổng sai, xem join fan-out và version đầu vào.

### 11.2. Streaming

- Chốt sự kiện theo `event_time` và chính sách watermark/allowed lateness; ngày nghiệp vụ phải có timezone thống nhất.
- Giữ state theo khóa nhóm và cửa sổ; xác định khi nào state được xóa và xử lý late update.
- Nếu status đơn thay đổi từ `PENDING` sang `PAID`, hoặc `PAID` sang `CANCELLED`, cần change-log/upsert/retraction; không chỉ cộng thêm mọi event.
- Theo dõi backlog, processing latency, checkpoint và thời gian phục hồi. Một kết quả tạm của cửa sổ chưa thể so trực tiếp với kết quả đã đóng.
- Khi phát lại cùng event, áp dụng idempotency theo event/source ID và ranh giới state/sink đã định.

### 11.3. Phân tán

- Partition theo khóa phù hợp để group; khi skew, có thể pre-aggregate cục bộ hoặc dùng hai tầng tổng hợp.
- Mỗi worker tạo partial `Summary`; merge các subtotal bằng phép cộng đối với dữ liệu **không trùng**, và phép **hợp tập ID** cho distinct.
- Không cộng `distinctOrders` scalar của các partition nếu cùng đơn có thể ở nhiều partition.
- Giữ `partition_epoch` và `task_attempt` để điều tra khi reshard/retry.
- Đo throughput, hot key, spill, heap/GC và queue **theo worker**, không chỉ trung bình cluster.
- Nâng công suất một stage không được làm downstream quá tải; luôn kiểm tra tốc độ output, queue và latency đầu-cuối.

## 12. Bài tập bàn giao thực tế

Một đội vận hành nhận yêu cầu mới: thêm **doanh thu theo tuần** và cho phép **đơn hủy sau thanh toán**.

Hãy đề xuất thay đổi cần thiết trước khi triển khai:

1. **Hợp đồng:** bổ sung `week_start` theo timezone và quy tắc tuần; xác định cách biểu diễn sự kiện hủy và mối quan hệ với dòng đã được ghi nhận.
2. **Logic:** khi nhận hủy, phát update/retraction hợp lệ; tránh cộng doanh thu hai lần khi xử lý lại cùng thay đổi trạng thái.
3. **Oracle:** tạo một đơn nằm sát ranh giới tuần, một đơn hủy sau khi PAID, và tính tay số trước/sau.
4. **Kiểm thử:** thêm test timezone, retry/replay, thay đổi trạng thái, merge nhiều partition và rollback của sink.
5. **Phép đo:** đo state size theo số tuần mở, late event, lag và p99 khi có retraction.
6. **Vận hành:** version contract; chạy backfill tuần cũ vào staging, đối soát rồi publish có kiểm soát.

**Tiêu chí chấp nhận:** báo cáo ngày/tuần có định nghĩa rõ, mọi trường hợp hủy và replay cho kết quả nhất quán, lô backfill có lineage và có thể phục hồi bản công bố trước đó.

## 13. Checklist kết thúc STEP thực hành

- [ ] Có hợp đồng cho schema, khóa, grain, đơn vị, timezone, null và policy lỗi.
- [ ] Có version code/contract, nguồn/snapshot đủ để tái lập.
- [ ] Có fixture nhỏ, phép tính tay độc lập và kết quả theo từng nhóm.
- [ ] Kiểm thử join, filter, normalize, grouping, số học, distinct và đầu vào rỗng.
- [ ] Có test missing reference, duplicate, invalid, overflow, retry và replay theo phạm vi.
- [ ] Có phép đo với định nghĩa metric, workload đại diện và ngưỡng SLO.
- [ ] Quan sát được stage, partition, attempt, latency, queue, throughput, lỗi và commit.
- [ ] Có runbook phát hiện, khoanh vùng, sửa lỗi, backfill, đối soát và rollback.
- [ ] Có cơ chế publish/commit và idempotency phù hợp, không dựa vào mỗi `run_id`.
- [ ] Có người chịu trách nhiệm và tiêu chí ký nhận kết quả trước khi vận hành.

**Ghi nhớ:** hoàn thành pipeline dữ liệu nghĩa là bàn giao cả **hợp đồng, bằng chứng tính đúng, phép đo hiệu năng và cách vận hành khi lỗi**. Một phép tổng hợp viết đúng bằng Java Collections/Stream API vẫn chưa đủ nếu ngày nghiệp vụ mơ hồ, join nhân bản bản ghi, sink ghi nửa vời hoặc replay làm cộng đôi. Bốn phần này phải thống nhất thì pipeline DATA_PROCESSING mới có thể được kiểm chứng, mở rộng và phục hồi một cách đáng tin cậy.

