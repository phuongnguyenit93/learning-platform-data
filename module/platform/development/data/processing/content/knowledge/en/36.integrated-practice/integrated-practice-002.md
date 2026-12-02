# Lọc, nhóm và tổng hợp kết quả bằng vòng lặp rồi bằng Stream

## 1. Mục tiêu của bài thực hành

Trong module **DATA_PROCESSING**, một pipeline xử lý dữ liệu thường trải qua các bước chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp. Ở Java, ta có thể hiện thực các bước ấy bằng **vòng lặp trên Collections** hoặc **Stream API**. Hai cách viết có thể cho cùng kết quả nghiệp vụ, nhưng khác ở cách diễn đạt, quản lý trạng thái và khả năng quan sát từng bước.

Bài thực hành thuộc phần **Thực hành tổng hợp** này yêu cầu xây dựng một pipeline nhỏ nhưng đủ ý nghĩa:

1. Đọc các dòng hàng bán ra.
2. Kiểm tra kiểu và các ràng buộc dữ liệu.
3. Lọc những dòng thuộc đơn hàng đã thanh toán (`PAID`).
4. Tính số tiền gộp, giảm giá và doanh thu thuần của từng dòng.
5. **Nhóm theo khu vực và danh mục sản phẩm**.
6. Tổng hợp số dòng hàng, số lượng sản phẩm, doanh thu gộp, giảm giá và doanh thu thuần của mỗi nhóm.
7. Hiện thực **lần thứ nhất bằng `for` và `Map.merge`**, **lần thứ hai bằng `stream().filter(...).collect(...)`**.
8. So sánh hai kết quả với đáp án tính tay độc lập.

Người học cũng sẽ phân biệt `count(line)` với `countDistinct(order_id)`, xử lý dữ liệu rỗng và bất hợp lệ, và hiểu khi nào cách làm này cần được điều chỉnh để chạy batch, streaming hoặc phân tán.

**Kết quả mong đợi:** cả hai phiên bản trả về chính xác cùng một `Map<GroupKey, Summary>`. So sánh toàn bộ khóa và số đo giúp phát hiện lỗi mà việc chỉ kiểm tra một tổng cuối không nhìn thấy.

## 2. Xác định quy tắc nghiệp vụ trước khi viết code

Giả sử hệ thống bán hàng lưu **mỗi bản ghi là một dòng sản phẩm trong đơn hàng**. Mỗi dòng có định danh `line_id`, `order_id`, khu vực, danh mục sản phẩm, trạng thái đơn, số lượng, giá một sản phẩm và giảm giá **của riêng dòng**.

| Thành phần | Quy tắc |
|---|---|
| Đơn vị đầu vào | Một dòng sản phẩm trong đơn; `line_id` duy nhất trong fixture |
| Điều kiện chọn | Chỉ lấy dòng có `status == PAID` |
| Đơn vị tiền | VND nguyên, lưu bằng `long`; không quy đổi ngoại tệ |
| `grossVnd` | `quantity × unitPriceVnd` |
| `netVnd` | `grossVnd − lineDiscountVnd` |
| Khóa nhóm | Bộ đôi `(region, category)` |
| `lineCount` | Số dòng hợp lệ trong nhóm |
| `units` | Tổng số lượng sản phẩm trong nhóm |
| `grossVnd`, `discountVnd`, `netVnd` | Tổng các số tương ứng của mọi dòng hợp lệ trong nhóm |
| Dữ liệu lỗi | Từ chối với thông báo cụ thể; không âm thầm tính vào báo cáo |
| Dữ liệu thiếu nhóm | Không sinh nhóm có tổng 0 nếu không có dòng hợp lệ, trừ khi yêu cầu báo cáo quy định khác |

Với quy tắc trên, **trạng thái đơn hàng được giả định đã gắn đúng vào từng dòng**. Một hệ thống thật thường phải join bảng đơn hàng với bảng chi tiết trước khi lọc theo trạng thái; khi làm vậy, cần kiểm tra khóa và cardinality để không nhân đôi các dòng hàng.

Dữ liệu dùng một mức giảm giá cố định trên từng dòng, **không có thuế, phí vận chuyển hoặc hoàn tiền**. Nếu nghiệp vụ dùng giảm giá ở cấp đơn, công thức phân bổ giảm giá và grain phải được định nghĩa riêng trước khi tổng hợp theo danh mục.

### Tại sao chọn `long`?

Bộ dữ liệu chỉ dùng VND nguyên và giá trị nhỏ, nên `long` giúp cộng chính xác mà không gặp sai số `double`. Ta dùng `Math.multiplyExact`, `Math.addExact` và `Math.subtractExact` để phát hiện tràn số thay vì trả kết quả đã bị wrap. Nếu có tỷ giá, tiền có phần thập phân hoặc quy tắc làm tròn phức tạp, cần dùng `BigDecimal` với precision và rounding mode theo hợp đồng nghiệp vụ.

## 3. Bộ dữ liệu nhỏ và đáp án tính tay

### 3.1. Dữ liệu đầu vào

Giả sử có hai khu vực `HCM` (TP.HCM), `HN` (Hà Nội), hai danh mục `BOOK` và `TECH`. Bảng sau có **9 dòng**, trong đó 7 dòng thuộc đơn `PAID`:

| Dòng | Đơn | Khu vực | Danh mục | Trạng thái | Số lượng | Đơn giá (VND) | Giảm giá dòng (VND) |
|---|---|---|---|---|---:|---:|---:|
| L1 | O1 | HCM | BOOK | PAID | 2 | 10.000 | 0 |
| L2 | O1 | HCM | TECH | PAID | 1 | 30.000 | 5.000 |
| L3 | O2 | HCM | BOOK | PAID | 3 | 10.000 | 3.000 |
| L4 | O3 | HN | BOOK | PAID | 1 | 10.000 | 0 |
| L5 | O3 | HN | TECH | PAID | 2 | 30.000 | 10.000 |
| L6 | O4 | HN | BOOK | CANCELLED | 5 | 10.000 | 0 |
| L7 | O5 | HCM | TECH | PAID | 1 | 30.000 | 0 |
| L8 | O6 | HN | BOOK | PAID | 2 | 10.000 | 2.000 |
| L9 | O7 | HCM | BOOK | PENDING | 1 | 20.000 | 0 |

Cố ý có **O1 và O3 gồm hai dòng** để người học không nhầm số dòng với số đơn; **L6 và L9** giúp kiểm tra bước lọc. Các dòng có cùng danh mục nhưng khác khu vực và giảm giá giúp phân biệt lỗi group, lỗi tính giá và lỗi lọc.

### 3.2. Tính tay từng dòng

Lần lượt tính `gross = quantity × unitPrice` và `net = gross − discount`:

| Dòng | Gross (VND) | Discount (VND) | Net (VND) | Xử lý |
|---|---:|---:|---:|---|
| L1 | 20.000 | 0 | **20.000** | Nhận |
| L2 | 30.000 | 5.000 | **25.000** | Nhận |
| L3 | 30.000 | 3.000 | **27.000** | Nhận |
| L4 | 10.000 | 0 | **10.000** | Nhận |
| L5 | 60.000 | 10.000 | **50.000** | Nhận |
| L6 | 50.000 | 0 | 50.000 | Loại: `CANCELLED` |
| L7 | 30.000 | 0 | **30.000** | Nhận |
| L8 | 20.000 | 2.000 | **18.000** | Nhận |
| L9 | 20.000 | 0 | 20.000 | Loại: `PENDING` |

Nhìn riêng dòng L3: `gross = 3 × 10.000 = 30.000` và `net = 30.000 − 3.000 = 27.000 VND`. L6 và L9 không được xuất hiện trong bất kỳ nhóm kết quả nào, dù giá trị của chúng hợp lệ về số học.

### 3.3. Tổng hợp theo khu vực và danh mục

| Khóa nhóm | Các dòng hợp lệ | Số dòng | Số sản phẩm | Gross (VND) | Discount (VND) | Net (VND) |
|---|---|---:|---:|---:|---:|---:|
| HCM / BOOK | L1, L3 | 2 | 5 | 50.000 | 3.000 | **47.000** |
| HCM / TECH | L2, L7 | 2 | 2 | 60.000 | 5.000 | **55.000** |
| HN / BOOK | L4, L8 | 2 | 3 | 30.000 | 2.000 | **28.000** |
| HN / TECH | L5 | 1 | 2 | 60.000 | 10.000 | **50.000** |
| **Toàn bộ** | **7 dòng** | **7** | **12** | **200.000** | **20.000** | **180.000** |

Từ bảng:

- Tổng doanh thu HCM: `47.000 + 55.000 = 102.000 VND`.
- Tổng doanh thu HN: `28.000 + 50.000 = 78.000 VND`.
- Tổng các nhóm: `102.000 + 78.000 = 180.000 VND`.
- Tổng doanh thu thuần cũng bằng `200.000 − 20.000 = 180.000 VND`.
- Có **7 dòng PAID**, nhưng chỉ có **5 đơn hàng PAID duy nhất**: O1, O2, O3, O5, O6.

Đây là **oracle**: các giá trị expected được tính trước và độc lập với cả hai đoạn code. Không tạo đáp án bằng cách chạy phiên bản vòng lặp rồi lấy nó làm expected duy nhất cho phiên bản Stream, vì nếu vòng lặp sai, cả hai có thể cùng sai.

## 4. Cách 1: vòng lặp `for` và `Map.merge`

Hướng tiếp cận cơ bản:

1. Tạo một `Map<GroupKey, Summary>` rỗng.
2. Duyệt lần lượt từng dòng.
3. Nếu trạng thái khác `PAID` thì `continue`.
4. Lấy khóa nhóm từ `region` và `category`.
5. Tính summary của riêng dòng hiện tại.
6. Cộng summary đó vào nhóm đã có hoặc tạo nhóm mới.
7. Trả về map kết quả.

Mã giả:

```text
result = empty map
for each line in input:
    if line.status != PAID:
        continue
    key = (line.region, line.category)
    current = (1, line.quantity, gross(line), discount(line), net(line))
    result[key] = sum(result.getOrDefault(key, ZERO), current)
return result
```

Cách viết này dễ đặt breakpoint theo từng dòng, in trạng thái biến, phát hiện nhóm bị sai và điều khiển nhánh lỗi rõ ràng.

**Bất biến của vòng lặp:** sau khi duyệt `k` dòng đầu vào, mỗi `result[key]` phải bằng tổng các dòng `PAID` có khóa ấy trong **`k` dòng đã duyệt**. Đây là cơ sở để giải thích tính đúng của vòng lặp.

`Map.merge(key, value, Summary::plus)` có nghĩa: nếu khóa chưa có thì dùng `value`; nếu đã có thì kết hợp `Summary` cũ với `value`. Với `Summary` bất biến, mỗi lần cộng tạo bản tổng mới, dễ đọc và kiểm chứng.

## 5. Cách 2: Stream API với `filter` và `groupingBy`

Cùng một quy tắc có thể viết theo pipeline khai báo:

```java
return lines.stream()
    .filter(line -> line.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        line -> new GroupKey(line.region(), line.category()),
        Collectors.reducing(
            Summary.ZERO,
            Summary::from,
            Summary::plus)));
```

Đọc từ trái sang phải:

- `stream()` tạo luồng phần tử từ danh sách, **không tự tạo xử lý bất đồng bộ**.
- `filter(...)` chỉ cho các dòng thuộc đơn `PAID` đi tiếp.
- `groupingBy(classifier, downstream)` xác định khóa `(region, category)` cho từng dòng.
- `reducing(identity, mapper, op)` chuyển mỗi dòng thành `Summary` rồi cộng với các summary cùng nhóm.
- `collect(...)` là terminal operation kích hoạt việc duyệt Stream và tạo map kết quả.

Một phép gom nhóm bằng Stream vẫn cần trạng thái nội bộ để lưu các nhóm; Stream API không làm biến mất chi phí bộ nhớ của `Map`. Việc gọi `stream()` cũng **không tự động làm code nhanh hơn** vòng lặp; cần đo bằng workload đại diện và kiểm tra kết quả.

### So sánh các bước tương đương

| Ý định | Vòng lặp | Stream API |
|---|---|---|
| Duyệt bản ghi | `for (SaleLine line : lines)` | `lines.stream()` |
| Lọc | `if (...) continue;` | `filter(...)` |
| Tạo khóa nhóm | `new GroupKey(region, category)` | Hàm `classifier` của `groupingBy` |
| Biến đổi dòng | `Summary.from(line)` | Hàm `mapper` trong `reducing` |
| Cộng dồn | `Map.merge(..., Summary::plus)` | `Collectors.reducing(..., Summary::plus)` |
| Trả kết quả | `Map` đã được xây | `Map` từ `collect(...)` |

Cả hai phải dùng **cùng định nghĩa** của `GroupKey` và `Summary`. Đổi công thức hoặc điều kiện giữa hai nhánh sẽ làm mất ý nghĩa so sánh.

## 6. Mã Java 17 hoàn chỉnh: hai cách triển khai và kiểm tra kết quả

Chương trình tự chứa sau có thể đặt trong tệp `LoopVsStreamPractice.java` để chạy với Java 17. Nó có đủ dữ liệu đầu vào, validation, hai hàm aggregation, bảng expected và các phép kiểm tra. Toàn bộ mã nằm ở một khối để người học dễ sao chép và thử nghiệm.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public class LoopVsStreamPractice {
    enum Status { PAID, CANCELLED, PENDING }
    enum Region { HCM, HN }
    enum Category { BOOK, TECH }

    record SaleLine(
            String lineId,
            String orderId,
            Region region,
            Category category,
            Status status,
            int quantity,
            long unitPriceVnd,
            long lineDiscountVnd) {

        void validate() {
            if (lineId == null || lineId.isBlank()
                    || orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing line/order ID");
            }
            Objects.requireNonNull(region, "region");
            Objects.requireNonNull(category, "category");
            Objects.requireNonNull(status, "status");
            if (quantity <= 0 || unitPriceVnd < 0 || lineDiscountVnd < 0) {
                throw new IllegalArgumentException(
                        "Invalid quantity, price or discount: " + lineId);
            }
            long gross = Math.multiplyExact((long) quantity, unitPriceVnd);
            if (lineDiscountVnd > gross) {
                throw new IllegalArgumentException(
                        "Discount exceeds gross: " + lineId);
            }
        }
    }

    record GroupKey(Region region, Category category) {}

    record Summary(
            long lineCount,
            long units,
            long grossVnd,
            long discountVnd,
            long netVnd) {

        static final Summary ZERO = new Summary(0, 0, 0, 0, 0);

        static Summary from(SaleLine line) {
            long gross = Math.multiplyExact(
                    (long) line.quantity(), line.unitPriceVnd());
            long net = Math.subtractExact(
                    gross, line.lineDiscountVnd());
            return new Summary(
                    1, line.quantity(), gross,
                    line.lineDiscountVnd(), net);
        }

        Summary plus(Summary other) {
            return new Summary(
                    Math.addExact(lineCount, other.lineCount),
                    Math.addExact(units, other.units),
                    Math.addExact(grossVnd, other.grossVnd),
                    Math.addExact(discountVnd, other.discountVnd),
                    Math.addExact(netVnd, other.netVnd));
        }
    }

    static void validateInput(List<SaleLine> lines) {
        Objects.requireNonNull(lines, "lines");
        Set<String> seenLineIds = new HashSet<>();
        for (SaleLine line : lines) {
            Objects.requireNonNull(line, "line");
            line.validate();
            if (!seenLineIds.add(line.lineId())) {
                throw new IllegalArgumentException(
                        "Duplicate line ID: " + line.lineId());
            }
        }
    }

    // Phiên bản 1: vòng lặp, biến kết quả được cập nhật từng bước.
    static Map<GroupKey, Summary> aggregateWithLoop(
            List<SaleLine> lines) {
        validateInput(lines);

        Map<GroupKey, Summary> result = new HashMap<>();
        for (SaleLine line : lines) {
            if (line.status() != Status.PAID) {
                continue;
            }

            GroupKey key = new GroupKey(line.region(), line.category());
            Summary lineSummary = Summary.from(line);
            result.merge(key, lineSummary, Summary::plus);
        }
        return result;
    }

    // Phiên bản 2: Stream API với cùng điều kiện và phép gộp.
    static Map<GroupKey, Summary> aggregateWithStream(
            List<SaleLine> lines) {
        validateInput(lines);

        return lines.stream()
                .filter(line -> line.status() == Status.PAID)
                .collect(Collectors.groupingBy(
                        line -> new GroupKey(line.region(), line.category()),
                        Collectors.reducing(
                                Summary.ZERO,
                                Summary::from,
                                Summary::plus)));
    }

    static List<SaleLine> fixture() {
        return List.of(
                new SaleLine("L1", "O1", Region.HCM, Category.BOOK,
                        Status.PAID, 2, 10_000, 0),
                new SaleLine("L2", "O1", Region.HCM, Category.TECH,
                        Status.PAID, 1, 30_000, 5_000),
                new SaleLine("L3", "O2", Region.HCM, Category.BOOK,
                        Status.PAID, 3, 10_000, 3_000),
                new SaleLine("L4", "O3", Region.HN, Category.BOOK,
                        Status.PAID, 1, 10_000, 0),
                new SaleLine("L5", "O3", Region.HN, Category.TECH,
                        Status.PAID, 2, 30_000, 10_000),
                new SaleLine("L6", "O4", Region.HN, Category.BOOK,
                        Status.CANCELLED, 5, 10_000, 0),
                new SaleLine("L7", "O5", Region.HCM, Category.TECH,
                        Status.PAID, 1, 30_000, 0),
                new SaleLine("L8", "O6", Region.HN, Category.BOOK,
                        Status.PAID, 2, 10_000, 2_000),
                new SaleLine("L9", "O7", Region.HCM, Category.BOOK,
                        Status.PENDING, 1, 20_000, 0));
    }

    static void check(boolean condition, String detail) {
        if (!condition) {
            throw new AssertionError(detail);
        }
    }

    public static void main(String[] args) {
        List<SaleLine> lines = fixture();

        Map<GroupKey, Summary> expected = Map.of(
                new GroupKey(Region.HCM, Category.BOOK),
                new Summary(2, 5, 50_000, 3_000, 47_000),

                new GroupKey(Region.HCM, Category.TECH),
                new Summary(2, 2, 60_000, 5_000, 55_000),

                new GroupKey(Region.HN, Category.BOOK),
                new Summary(2, 3, 30_000, 2_000, 28_000),

                new GroupKey(Region.HN, Category.TECH),
                new Summary(1, 2, 60_000, 10_000, 50_000));

        Map<GroupKey, Summary> loop = aggregateWithLoop(lines);
        Map<GroupKey, Summary> stream = aggregateWithStream(lines);

        // 1) Đối chiếu oracle độc lập cho từng phiên bản.
        check(loop.equals(expected),
                "Loop result mismatch; actual=" + loop);
        check(stream.equals(expected),
                "Stream result mismatch; actual=" + stream);

        // 2) Hai cách triển khai phải cho cùng Map.
        check(loop.equals(stream), "Loop and Stream disagree");

        // 3) Kiểm tra tổng qua các nhóm.
        Summary all = loop.values().stream()
                .reduce(Summary.ZERO, Summary::plus);
        check(all.equals(new Summary(
                        7, 12, 200_000, 20_000, 180_000)),
                "Wrong grand total: " + all);

        // 4) Đếm DISTINCT order_id theo đơn, không theo line.
        long paidOrders = lines.stream()
                .filter(line -> line.status() == Status.PAID)
                .map(SaleLine::orderId)
                .distinct()
                .count();
        check(paidOrders == 5, "Expected 5 paid orders");

        // 5) Đầu vào rỗng trả về Map rỗng.
        check(aggregateWithLoop(List.of()).isEmpty(),
                "Loop empty-input behavior mismatch");
        check(aggregateWithStream(List.of()).isEmpty(),
                "Stream empty-input behavior mismatch");

        // 6) Tập chỉ có CANCELLED không tạo nhóm.
        List<SaleLine> excluded = List.of(
                new SaleLine("LX", "OX", Region.HN, Category.TECH,
                        Status.CANCELLED, 1, 10_000, 0));
        check(aggregateWithLoop(excluded).isEmpty(),
                "Loop must exclude cancelled");
        check(aggregateWithStream(excluded).isEmpty(),
                "Stream must exclude cancelled");

        System.out.println("PASS: loop and stream match hand-calculated oracle");
        System.out.println("Groups: " + loop);
        System.out.println("Grand total: " + all);
        System.out.println("Distinct paid orders: " + paidOrders);
    }
}
```

### Lệnh chạy tham khảo

Nếu lưu lớp vào đúng tệp `LoopVsStreamPractice.java` và môi trường có JDK 17 trở lên:

```bash
javac LoopVsStreamPractice.java
java LoopVsStreamPractice
```

Kết quả kiểm chứng chính:

```text
PASS: loop and stream match hand-calculated oracle
Grand total: Summary[lineCount=7, units=12, grossVnd=200000,
                      discountVnd=20000, netVnd=180000]
Distinct paid orders: 5
```

Dòng `Groups` và thứ tự các cặp khóa có thể khác nhau vì `HashMap`/map do `groupingBy` tạo ra **không cam kết thứ tự duyệt**. Khi kiểm thử, so sánh bằng `Map.equals(...)` thay vì so chuỗi `toString()` hoặc dựa vào thứ tự in console. Các dòng kết quả minh họa ở trên không phải nhật ký một lần chạy thực tế của bài học.

## 7. Giải thích chi tiết các lựa chọn trong code

### 7.1. Tại sao dùng `record` cho khóa nhóm?

`GroupKey(Region region, Category category)` là một `record`. Java tạo sẵn `equals` và `hashCode` dựa trên cả hai thành phần, nên phù hợp làm khóa `Map`.

Không nên ghép chuỗi tùy tiện như `region + "_" + category` nếu các thành phần có thể chứa ký tự phân cách, hoặc nếu sau này muốn mở rộng nhóm theo ngày. Khóa có kiểu rõ ràng giúp compiler và reviewer phát hiện sử dụng nhầm trường.

### 7.2. Tại sao `Summary` bất biến?

`Summary` cũng là `record`; `plus` trả về summary mới. Điều này giúp:

- Hai cách triển khai cùng sử dụng một phép cộng, giảm rủi ro khác logic.
- Không có đối tượng tổng dùng chung bị sửa ngoài ý muốn.
- Phép reduce có phần tử đơn vị `ZERO` với các trường bằng 0.
- Dễ kiểm tra tính kết hợp của phép cộng trên số nguyên khi không overflow.

Với một ứng dụng tối ưu hiệu năng cao, cách tạo nhiều object `Summary` có thể tốn allocation hơn accumulator mutable trong vòng lặp. Khi thay đổi tối ưu, cần kiểm thử kết quả và benchmark; không đánh đổi ngữ nghĩa chỉ để giảm object.

### 7.3. Tại sao validation nằm trước filter?

Dữ liệu phải đáp ứng hợp đồng về ID, vùng, danh mục, số lượng và discount. Một record `CANCELLED` có trường tiền bất hợp lệ vẫn là dữ liệu nguồn cần được ghi nhận theo chính sách chất lượng: nếu validation chỉ chạy sau filter, lỗi của những record bị loại có thể không được phát hiện.

Bài tập quy định **reject toàn bộ lô nếu có record không hợp lệ**. Một pipeline sản xuất có thể chọn cách khác (quarantine từng record và vẫn tính lô hợp lệ), nhưng phải diễn đạt rõ và làm giống nhau ở cả hai phiên bản. `validateInput` được gọi trước aggregation, nên bước group chỉ tập trung vào logic đã được kiểm tra.

### 7.4. Tại sao không đếm đơn hàng bằng `lineCount`?

Vì một đơn có thể chứa nhiều dòng:

- O1 có L1 và L2, O3 có L4 và L5.
- Tổng `lineCount` là 7, nhưng `order_id` duy nhất chỉ có 5.
- Nếu sau này nhóm theo `category`, cùng O1 có thể xuất hiện trong cả BOOK và TECH. Cộng các `countDistinct(order_id)` của từng nhóm có thể lớn hơn số đơn toàn bộ.

Nên định nghĩa **grain của từng metric** trước khi tính. `lineCount` thuộc grain dòng hàng; `paidOrders` thuộc grain đơn hàng.

### 7.5. Vì sao so sánh cùng kết quả chưa đủ?

Nếu cùng một bug được sao chép giữa hai cách triển khai, `loop.equals(stream)` vẫn trả true. Ta phải so từng bản triển khai với **oracle tính tay**. Việc assert cả `grossVnd`, `discountVnd`, `units`, `lineCount` và `netVnd` cũng bắt được những trường hợp lỗi cộng trừ vô tình bù trừ khiến net chung vẫn bằng expected.

## 8. Những sai lầm thường gặp và cách tự phát hiện

| Sai lầm | Kết quả sai đi như thế nào? | Kiểm tra nên có |
|---|---|---|
| Quên lọc `status` | L6/L9 bị cộng vào tổng | Số dòng hợp lệ phải bằng 7 |
| Viết `status != CANCELLED` | L9 `PENDING` vẫn được tính | So sánh HCM/BOOK với 47.000 |
| Lấy `quantity + unitPrice` thay cho nhân | Gross sai | Assertion từng dòng và per-group |
| Quên trừ discount | Net tăng từ 180.000 thành 200.000 | Kiểm tra gross, discount và net |
| Chỉ nhóm theo `category` | Gộp HCM với HN | Kiểm tra đủ 4 khóa nhóm |
| Dùng khóa `orderId` | Tách nhóm theo từng đơn | So sánh tập khóa với oracle |
| Dùng `count(*)` làm số đơn | Báo 7 đơn thay vì 5 | Kiểm tra `distinct(orderId)` |
| Bỏ qua ID dòng trùng | Replay có thể cộng đôi | Validation và chính sách dedup/idempotency |
| Sửa biến tổng dùng chung giữa các nhóm | Tổng nhóm này lẫn vào nhóm khác | `Summary` bất biến, test 4 nhóm |
| Dùng `double` cho số tiền | Sai số làm tròn khi tổng hợp lớn | Dùng tiền nguyên/`BigDecimal` theo hợp đồng |
| In Map rồi so thứ tự chuỗi | Test phụ thuộc thứ tự HashMap | Dùng `Map.equals` hoặc sort khi hiển thị |
| Dùng `parallelStream` rồi cập nhật `HashMap` thường | Race condition và kết quả không ổn định | Collector đúng hoặc phân vùng/đồng bộ rõ ràng |

Trong quá trình gỡ lỗi, nên kiểm tra **các dòng đã qua filter**, **các khóa được tạo**, **số dòng của mỗi nhóm** rồi mới đến tổng tiền. Chỉ nhìn một con số tổng thường khiến khó xác định lỗi nằm ở filter, classifier hay reducer.

## 9. Tự mở rộng bài tập theo từng bước

### 9.1. Bài tập A: thêm tổng theo khu vực

Từ `Map<GroupKey, Summary>` của hai phiên bản, tính tổng `netVnd` theo khu vực bất kể danh mục:

- HCM phải bằng `47.000 + 55.000 = 102.000`.
- HN phải bằng `28.000 + 50.000 = 78.000`.
- Tổng hai khu vực phải bằng `180.000`.

Một cách viết bằng vòng lặp:

```java
Map<Region, Long> netByRegion = new HashMap<>();
for (Map.Entry<GroupKey, Summary> entry : loop.entrySet()) {
    netByRegion.merge(
            entry.getKey().region(),
            entry.getValue().netVnd(),
            Math::addExact);
}
```

Và phiên bản Stream từ kết quả đã nhóm:

```java
Map<Region, Long> netByRegionStream = stream.entrySet().stream()
        .collect(Collectors.groupingBy(
                entry -> entry.getKey().region(),
                Collectors.summingLong(
                        entry -> entry.getValue().netVnd())));
```

Hai cách cần cho cùng map `{HCM=102000, HN=78000}`. `Collectors.summingLong` sử dụng phép cộng `long` thông thường và **không tự phát hiện overflow**; nếu nghiệp vụ đòi an toàn khi tràn, dùng reducer với `Math.addExact` hoặc một kiểu số đáp ứng hợp đồng.

### 9.2. Bài tập B: thêm điều kiện giá trị dòng

Yêu cầu mới: chỉ tính dòng `PAID` có `netVnd >= 20.000`.

Từ bảng tính tay, các dòng hợp lệ mới là `L1` (20.000), `L2` (25.000), `L3` (27.000), `L5` (50.000), `L7` (30.000). `L4` (10.000) và `L8` (18.000) bị loại theo ngưỡng; L6/L9 vốn đã không hợp lệ về trạng thái.

Kết quả:

| Nhóm | Số dòng | Net VND |
|---|---:|---:|
| HCM / BOOK | 2 | 47.000 |
| HCM / TECH | 2 | 55.000 |
| HN / TECH | 1 | 50.000 |
| **Tổng** | **5** | **152.000** |

**Lưu ý:** Nhóm `HN / BOOK` biến mất vì không còn dòng nào đủ ngưỡng. Nếu báo cáo đòi xuất nhóm rỗng với 0 VND, cần tạo nhóm đó bằng bước bổ sung từ danh sách nhóm chuẩn. Không thể kỳ vọng `groupingBy` tự tạo khóa cho nhóm không có đầu vào.

### 9.3. Bài tập C: xử lý đầu vào trùng và lỗi

Thử thêm lần thứ hai record `L2` với cùng `lineId` rồi gọi hai hàm aggregation. Theo hợp đồng của ví dụ, `validateInput` sẽ phát hiện ID trùng và ném `IllegalArgumentException`, chứ không âm thầm cộng thêm 25.000 VND.

Đối với hệ thống streaming có retry, cần phân biệt:

- **Bản phát lại của cùng một sự kiện:** chỉ được tính một lần nếu hợp đồng yêu cầu dedup.
- **Bản cập nhật mới cho cùng thực thể:** có thể yêu cầu upsert/retraction theo version.
- **Hai dòng hợp lệ khác ID nhưng cùng giá trị:** đều phải được tính; không dedup theo số tiền.

`HashSet` trong ví dụ kiểm tra trùng **trong một lô**. Để dedup qua nhiều lô hoặc qua restart, cần state bền vững, phạm vi ID và chính sách hết hạn state phù hợp.

### 9.4. Bài tập D: thay khóa nhóm

Thử nhóm theo `(region, category, businessDate)` nếu nguồn có ngày nghiệp vụ. Với các event gần ranh giới ngày, phải chỉ rõ timezone và liệu nhóm theo **event time** hay **processing time**. Đổi khóa nhóm có thể làm cardinality tăng mạnh; kiểm tra bộ nhớ và số nhóm trước khi dùng dữ liệu lớn.

## 10. Từ ví dụ nhỏ đến batch, streaming và phân tán

Bài thực hành này chạy trên `List` trong một JVM. Khi chuyển sang workload thật, ý nghĩa của **lọc → nhóm → tổng hợp** vẫn giữ nguyên, nhưng cách quản lý tài nguyên, thời gian và trạng thái thay đổi.

### 10.1. Batch

Batch có thể đọc hàng triệu dòng. Nếu dùng `List` chứa toàn bộ dữ liệu rồi `groupingBy`, bộ nhớ giữ cả danh sách và map kết quả. Nếu số nhóm lớn hoặc dòng rộng, heap và GC dễ trở thành điểm nghẽn.

- Có thể đọc theo chunk/iterator và cập nhật tổng theo từng phần; cần giữ phép cộng/tập khóa đúng.
- Nếu dữ liệu vượt bộ nhớ, cần chiến lược external aggregation, database/engine hỗ trợ spill hoặc phân vùng.
- Khi ghép kết quả nhiều chunk, chỉ cộng các `Summary` thuộc cùng khóa và không xử lý trùng dòng.
- Giữ báo cáo `input_count`, `valid_count`, `invalid_count`, `group_count`, tổng doanh thu và phiên bản transform để đối soát.

### 10.2. Streaming

Streaming nhận từng event thay vì có một `List` hoàn chỉnh ngay từ đầu. Mỗi event hợp lệ cập nhật state của nhóm tương ứng:

```text
Event mới
  -> validate
  -> filter status=PAID
  -> key=(region,category)
  -> update Summary của key trong state store
  -> phát kết quả cập nhật / output theo chính sách
```

Nhưng nếu record có update/hủy sau khi từng được tính là `PAID`, không thể cứ cộng thêm `Summary.from(event)`. Phải biết semantics của sự kiện: append-only, change log, upsert hay retraction. Nếu cửa sổ theo ngày/giờ, giữ `windowId`/event time và watermark cùng chính sách late event. Khi sink ghi lại kết quả sau retry, cần idempotency để không nhân đôi tổng.

### 10.3. Xử lý phân tán

Trong phân tán, các worker có thể tính partial summary cho từng `GroupKey`, sau đó merge bằng `Summary::plus`. Phép cộng từng trường có tính kết hợp trong miền số nguyên khi không tràn, nên có thể ghép subtotal từ các partition **không trùng dữ liệu**.

Tuy nhiên:

- Nếu một `GroupKey` xuất hiện rất nhiều (hot key), một worker/shuffle partition có thể nghẽn. Cân nhắc local pre-aggregation hoặc salting rồi merge khi phù hợp.
- Nếu phép toán là `average`, cần merge `(sum, count)` trước khi chia, không lấy trung bình các trung bình cục bộ.
- Nếu cần `countDistinct(order_id)`, không cộng số đếm duy nhất từ các partition có thể chứa cùng ID; cần tập ID, phép merge đúng hoặc kỹ thuật distinct có công bố độ chính xác.
- `parallelStream()` không đảm bảo nhanh hơn: chi phí fork/join và combiner có thể vượt lợi ích trên fixture nhỏ; không dùng side effect vào `HashMap` thường từ nhiều thread.

### 10.4. Backpressure và lỗi

Giả sử upstream biến đổi 30.000 dòng/s nhưng downstream ghi kết quả chỉ nhận 10.000 updates/s. Dù hàm `filter`/`groupBy` rất nhanh, queue sau đó sẽ phình nếu không có bounded queue/backpressure hoặc cơ chế tích lũy/batch hợp lý.

Khi thử nghiệm với workload lớn, đo đồng thời `input_rate`, `output_rate`, hàng đợi/lag, p95/p99 latency, heap/GC, số nhóm state và lỗi. Hiệu năng chỉ có ý nghĩa khi kết quả vẫn khớp hợp đồng và số liệu đối soát.

## 11. Tiêu chí hoàn thành bài thực hành

Có thể tự kiểm tra kết quả theo checklist:

- [ ] Mô tả đúng grain dữ liệu, điều kiện lọc và đơn vị tiền.
- [ ] Tính tay đủ từng dòng rồi cả 4 nhóm, có đối soát tổng 180.000 VND.
- [ ] Hàm vòng lặp lọc `PAID` và cộng bằng `Map.merge` theo `GroupKey`.
- [ ] Hàm Stream dùng cùng `filter`, `groupingBy` và `reducing`.
- [ ] Kết quả hai hàm khớp **từng khóa và mọi metric**, không chỉ tổng chung.
- [ ] Đếm đúng 7 dòng PAID, 12 sản phẩm và 5 đơn PAID duy nhất.
- [ ] Test đầu vào rỗng và toàn dòng bị loại không tự tạo nhóm.
- [ ] Validation phát hiện thiếu ID, số âm, discount vượt gross và trùng `lineId`.
- [ ] Nhận ra rằng thứ tự phần tử của `Map` không phải một phần của hợp đồng kết quả.
- [ ] Giải thích được điểm cần bổ sung khi chạy batch, streaming hoặc phân tán.

**Ghi nhớ:** viết aggregation bằng `for` hay Stream API đều bắt đầu từ **một định nghĩa nghiệp vụ duy nhất**. Vòng lặp làm rõ trạng thái cộng dồn; Stream làm rõ các phép biến đổi nối tiếp. Cả hai chỉ đáng tin khi dữ liệu đã được kiểm tra, khóa nhóm và grain đúng, phép cộng an toàn, và kết quả được đối chiếu với một đáp án độc lập.

