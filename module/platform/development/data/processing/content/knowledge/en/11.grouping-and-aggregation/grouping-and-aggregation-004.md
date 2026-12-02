# Trung bình có trọng số và mẫu số hợp lệ

> **Nhóm và tổng hợp · DATA_PROCESSING** — Trong một pipeline chuẩn hóa, lọc, biến đổi, join và tổng hợp, **trung bình có trọng số** chỉ đúng khi **tử số và mẫu số được tạo từ cùng tập quan sát hợp lệ**. Nếu vẫn cộng trọng số của các bản ghi bị lỗi, bị lọc hoặc không khớp join vào mẫu số, kết quả sẽ sai dù công thức nhìn có vẻ đúng. Bài học này triển khai phép tính bằng Java Collections và Stream API, giải thích dữ liệu rỗng, trọng số bằng không, làm tròn, gom nhóm, kết hợp kết quả từng phần và mở rộng sang batch, streaming, xử lý phân tán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **trung bình cộng** với **trung bình có trọng số**, biết khi nào trọng số đại diện số lượng, thời lượng, mức phơi nhiễm hoặc mức độ tin cậy.
2. Xác định một cách tường minh **tập bản ghi hợp lệ**, **tử số** và **mẫu số**; không trộn dữ liệu thuộc những tập hoặc đơn vị đo khác nhau.
3. Quy định rõ hành vi với giá trị thiếu, trọng số âm/bằng không, dữ liệu sai, bản ghi trùng, kết quả join thiếu hoặc nhân bản và nhóm có mẫu số bằng không.
4. Viết pipeline Java 17 với `BigDecimal`, `List`, `Map`, `Collectors.toMap` và phép kết hợp các accumulator có thể dùng cho gom nhóm.
5. Chứng minh vì sao **không thể lấy trung bình các trung bình nhóm** nếu không biết trọng số của từng nhóm.
6. Tính được kết quả theo batch, streaming và phân tán bằng state `(weightedSum, weightSum)`; xử lý cửa sổ thời gian, cập nhật, phát lại, backpressure và kiểm chứng.

## 2. Công thức đúng và vai trò của mẫu số

Với mỗi quan sát \(i\), gọi \(x_i\) là giá trị cần lấy trung bình và \(w_i\) là trọng số. Cho \(V\) là tập quan sát đã vượt qua các điều kiện hợp lệ của nghiệp vụ:

\[
\overline{x}_{w}
= \frac{\sum_{i\in V}w_ix_i}{\sum_{i\in V}w_i}
= \frac{S_{wx}}{S_w},
\qquad S_w>0.
\]

Trong đó:

- **Tử số** \(S_{wx}\): tổng *giá trị nhân trọng số*, chỉ tính những quan sát thuộc `V`.
- **Mẫu số** \(S_w\): tổng *trọng số tương ứng*, cũng chỉ tính những quan sát thuộc **chính tập `V`**.
- **Điều kiện xác định**: \(S_w>0\) theo hợp đồng trọng số không âm của bài này. Khi mẫu số bằng 0, **không có trung bình hợp lệ**; đừng âm thầm trả số 0.
- **Trọng số** không phải số dòng: tùy bài toán, trọng số có thể là số sản phẩm, số lượt yêu cầu, số học sinh, thời lượng sử dụng hoặc số mẫu đo.

Nếu mọi quan sát đều có trọng số `1`, công thức trở thành trung bình cộng:

\[
\overline{x}=\frac{\sum x_i}{n}.
\]

Nhưng nếu trọng số khác nhau, `count` số dòng và `sum(weight)` không phải một đại lượng.

### 2.1. Ví dụ: đơn giá trung bình theo số sản phẩm đã bán

| Dòng sản phẩm | Đơn giá \(x_i\) (VND/đơn vị) | Số lượng \(w_i\) (đơn vị) | Thành tiền \(x_iw_i\) (VND) |
|---|---:|---:|---:|
| L01 | 10000 | 2 | 20000 |
| L02 | 20000 | 1 | 20000 |
| **Tổng** | | **3** | **40000** |

Trung bình cộng đơn giản của hai **đơn giá** là `(10000 + 20000) / 2 = 15000` VND/đơn vị. Nhưng khách hàng đã mua **3 sản phẩm**, nên đơn giá trung bình **trên mỗi sản phẩm thực bán** là:

\[
\frac{10000\times 2+20000\times 1}{2+1}
=\frac{40000}{3}
\approx 13333.33 \text{ VND/đơn vị}.
\]

Không có một kết quả “đúng” cho mọi câu hỏi: `15000` đúng nếu hỏi **trung bình đơn giá của hai dòng**, còn `13333.33` đúng nếu hỏi **trung bình đơn giá của tất cả sản phẩm bán ra**. Phải xác định **đơn vị phân tích** trước khi chọn mẫu số.

### 2.2. Vì sao “mẫu số hợp lệ” không chỉ là khác 0?

Một phép chia có thể không bị lỗi nhưng vẫn sai nghiệp vụ. Chẳng hạn, nếu đơn giá một dòng bị lỗi nhưng số lượng của dòng đó vẫn được cộng vào `SUM(quantity)`, mẫu số sẽ lớn lên trong khi tử số không có khoản tiền tương ứng. Giá trung bình bị **kéo xuống giả tạo**.

Một mẫu số chỉ hợp lệ khi thỏa đồng thời:

1. **Cùng phạm vi đầu vào** với tử số: cùng thời kỳ, cùng nhóm, cùng phiên bản, cùng trạng thái nghiệp vụ.
2. **Cùng chính sách hợp lệ**: quan sát có `x` sai hoặc không thể xác minh không đóng góp `w` vào mẫu số.
3. **Không nhân bản hoặc bỏ sót ngoài hợp đồng**: khử trùng và join đã có chính sách đối soát.
4. **Trọng số đúng đơn vị**: ví dụ số lượng sản phẩm chứ không phải số dòng đơn hàng.
5. **Tổng trọng số dương**: nếu bằng không, kết quả là không xác định; nếu trọng số âm có ý nghĩa đặc biệt, phải dùng mô hình và quy tắc riêng, không áp công thức của ví dụ một cách máy móc.

## 3. Xác định chính sách dữ liệu hợp lệ trước khi chia

Trong bài toán tính **đơn giá trung bình theo số lượng của dòng `PAID`**, mỗi bản ghi có:

| Thuộc tính | Ý nghĩa | Chính sách minh họa |
|---|---|---|
| `lineId` | Định danh dòng bán hàng | Bắt buộc; kiểm tra trùng trên phạm vi nguồn |
| `customerId` | Khóa tra cứu khu vực | Bắt buộc; chuẩn hóa bằng `strip()` và `Locale.ROOT` |
| `status` | Trạng thái dòng | Chỉ dòng `PAID` tham gia trung bình |
| `unitPriceText` | Đơn giá từ nguồn | Parse thành `BigDecimal`; số dương; tối đa hai chữ số thập phân |
| `quantity` | Trọng số số lượng | Trong ví dụ là số nguyên **không âm** |
| `region` | Giá trị nhận từ bảng khách hàng | Phải join được đúng **một** khu vực để vào báo cáo theo vùng |

**Các quyết định nghiệp vụ của ví dụ:**

- **Giá thiếu/sai định dạng hoặc không dương:** bản ghi bị từ chối; **không tính cả `price×quantity` lẫn `quantity`**.
- **Trọng số âm:** bị từ chối. Mô hình đơn giá bán ra này không dùng số lượng âm để biểu diễn hoàn tiền; giao dịch hoàn trả cần mô hình bút toán và quy tắc tổng hợp riêng.
- **Trọng số bằng 0:** bản ghi hợp lệ để phản ánh dữ liệu nguồn nhưng **không đóng góp gì** vào tử số hoặc mẫu số. Nhóm có toàn trọng số bằng 0 sẽ nhận trạng thái **không có trung bình**, không nhận số 0.
- **Trạng thái `CANCELLED`:** hợp lệ về dữ liệu nhưng không thuộc tập được hỏi; phải loại trước khi tính cả tử và mẫu.
- **Thiếu tham chiếu khách hàng:** trong báo cáo theo khu vực này, dòng được cách ly hoặc đưa vào danh sách `unmatched` và không đóng góp tử hay mẫu của các nhóm vùng.
- **Trùng cùng dòng nghiệp vụ:** phải xử lý trước khi tổng hợp; nếu cùng dòng được gửi lại hai lần mà không khử trùng, cả tử và mẫu đều bị nhân, thậm chí **trung bình có thể nhìn không đổi** nhưng tổng số lượng/doanh thu và các nhóm khác đã sai.
- **Nhóm không có bản ghi nào:** có thể không có khóa trong kết quả gom nhóm. **Nhóm có bản ghi hợp lệ nhưng tổng trọng số bằng 0:** có thể hiện diện trong kết quả với mẫu số 0; hai tình huống không nhất thiết giống nhau.

**Không nên thay `null` của đơn giá bằng `0`** chỉ để chia được: điều đó làm đổi tử số và có thể giữ một trọng số không có giá hợp lệ trong mẫu số. Nếu cần hiển thị số 0 khi không có dữ liệu vì yêu cầu giao diện, phải phân biệt rõ **giá trị placeholder** với kết quả thống kê thực tế.

## 4. Thiết kế luồng và tính bất biến

Thứ tự xử lý tham khảo:

```mermaid
flowchart LR
    A["Dòng bán hàng thô"] --> B["Chuẩn hóa và validate<br/>đơn giá, số lượng, ID"]
    B -->|Sai| E["Cách ly + mã lỗi"]
    B -->|Đúng| C["Khử trùng theo khóa nghiệp vụ"]
    C --> D["Lọc trạng thái PAID"]
    D --> J["Join khu vực<br/>kiểm tra n:1"]
    J -->|Không khớp| U["Unmatched + đối soát"]
    J -->|Khớp| G["groupBy(region)"]
    G --> S["Tổng Σ(price×qty)<br/>và Σ(qty)"]
    S --> Q{"Σ(qty) > 0?"}
    Q -->|Có| R["Chia và làm tròn<br/>chỉ ở bước cuối"]
    Q -->|Không| N["Không có trung bình hợp lệ"]
```

Điểm quan trọng: **tạo cặp `(numerator, denominator)` từ cùng một quan sát**, sau đó mới kết hợp các cặp. Đừng viết hai pipeline khác điều kiện lọc:

```java
// Phản ví dụ: tử số lọc PAID nhưng mẫu số tính tất cả dòng!
BigDecimal numerator = rows.stream()
    .filter(row -> row.status().equals("PAID"))
    .map(row -> row.price().multiply(BigDecimal.valueOf(row.qty())))
    .reduce(BigDecimal.ZERO, BigDecimal::add);

long denominator = rows.stream()
    .mapToLong(Row::qty)
    .sum();
```

Trong đoạn trên, bản ghi `CANCELLED`, bản có giá sai hoặc bản thiếu join (nếu hai nhánh xử lý khác nhau) có thể ảnh hưởng mẫu số không đồng đều. Chính sách đúng là **dùng chung một luồng bản ghi đủ điều kiện** và accumulator giữ cả tử lẫn mẫu.

Một số đẳng thức cần giữ:

\[
\text{inputCount}
= \text{invalidCount}+\text{validCount}
\]

\[
\text{paidCount}
= \text{unmatchedCount}+\text{joinedCount}
\quad \text{(khi join là n:1 và các nhánh loại trừ nhau)}
\]

\[
\sum_g S_{wx,g} = S_{wx,\mathrm{global}},
\qquad
\sum_g S_{w,g} = S_{w,\mathrm{global}},
\]

trong đó tập nhóm \(g\) phân hoạch đúng tập bản ghi được tính. Nếu join một-nhiều hoặc một bản ghi được đưa vào nhiều nhóm, đẳng thức phải đổi theo hợp đồng.

## 5. Ví dụ Java 17: trung bình đơn giá theo khu vực

Ví dụ dùng dữ liệu nhỏ có chủ đích để thể hiện **giá sai, giá thiếu, số lượng âm, số lượng bằng 0, đơn bị hủy và dòng không join được**. Dữ liệu đã có `lineId` duy nhất trong tập mẫu; môi trường thật phải bổ sung kiểm tra trùng theo khóa phù hợp với đơn hàng và nguồn sự kiện.

### 5.1. Dữ liệu nguồn

| Dòng | Khách | Trạng thái | Giá nguồn (VND/đơn vị) | Quantity | Xử lý |
|---|---|---|---:|---:|---|
| L01 | C01 (Bắc) | PAID | 10000 | 2 | Tính |
| L02 | C01 (Bắc) | PAID | 20000 | 1 | Tính |
| L03 | C02 (Nam) | PAID | 30000 | 3 | Tính |
| L04 | C02 (Nam) | PAID | 12000 | 2 | Tính |
| L05 | C01 (Bắc) | PAID | 50000 | 0 | Hợp lệ, đóng góp 0 |
| L06 | C01 (Bắc) | PAID | abc | 4 | Giá sai, loại tử và mẫu |
| L07 | C01 (Bắc) | CANCELLED | 9000 | 1 | Lọc nghiệp vụ |
| L08 | C99 (không có vùng) | PAID | 10000 | 1 | Không khớp join |
| L09 | C03 (Trung) | PAID | 7000 | 0 | Nhóm Trung có mẫu số 0 |
| L10 | C02 (Nam) | PAID | null | 3 | Thiếu giá, loại tử và mẫu |
| L11 | C02 (Nam) | PAID | 8000 | -2 | Trọng số âm, loại tử và mẫu |

Snapshot tham chiếu: `C01 → Bắc`, `C02 → Nam`, `C03 → Trung`. Trong bài này, khách `C99` không được gán mặc định một khu vực. Dòng có `quantity=0` vẫn phải có **đơn giá và mã hợp lệ** theo hợp đồng; chính sách khác có thể chọn loại dòng 0 sớm hơn nhưng phải ghi rõ.

### 5.2. Chương trình Java 17 độc lập

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.stream.Collectors;

public class WeightedAverageDemo {
    record RawLine(String lineId, String customerId, String status,
                   String unitPriceText, long quantity) {}

    record CleanLine(String lineId, String customerId, String status,
                     BigDecimal unitPrice, long quantity) {}

    record JoinedLine(String region, BigDecimal unitPrice, long quantity) {}

    sealed interface Validation permits Accepted, Rejected {}
    record Accepted(CleanLine line) implements Validation {}
    record Rejected(String lineId, String reason) implements Validation {}

    // Lưu cả tử và mẫu, không chỉ trung bình đã làm tròn.
    record Stats(long rowCount, long contributingRows,
                 BigDecimal weightedSum, BigDecimal weightSum) {
        static Stats zero() {
            return new Stats(0L, 0L, BigDecimal.ZERO, BigDecimal.ZERO);
        }

        static Stats from(JoinedLine line) {
            BigDecimal weight = BigDecimal.valueOf(line.quantity());
            return new Stats(
                1L,
                line.quantity() > 0 ? 1L : 0L,
                line.unitPrice().multiply(weight),
                weight
            );
        }

        static Stats merge(Stats a, Stats b) {
            return new Stats(
                Math.addExact(a.rowCount(), b.rowCount()),
                Math.addExact(a.contributingRows(), b.contributingRows()),
                a.weightedSum().add(b.weightedSum()),
                a.weightSum().add(b.weightSum())
            );
        }

        Optional<BigDecimal> average(int scale) {
            if (weightSum.signum() <= 0) return Optional.empty();
            return Optional.of(weightedSum.divide(
                weightSum, scale, RoundingMode.HALF_UP));
        }
    }

    static String normalize(String value) {
        return value == null
            ? null : value.strip().toUpperCase(Locale.ROOT);
    }

    static Validation validate(RawLine raw) {
        if (raw == null) return new Rejected("?", "NULL_LINE");

        String id = normalize(raw.lineId());
        String customerId = normalize(raw.customerId());
        String status = normalize(raw.status());

        if (id == null || id.isBlank())
            return new Rejected("?", "MISSING_LINE_ID");
        if (customerId == null || customerId.isBlank())
            return new Rejected(id, "MISSING_CUSTOMER_ID");
        if (!"PAID".equals(status) && !"CANCELLED".equals(status))
            return new Rejected(id, "INVALID_STATUS");
        if (raw.quantity() < 0)
            return new Rejected(id, "INVALID_WEIGHT");
        if (raw.unitPriceText() == null
                || raw.unitPriceText().isBlank())
            return new Rejected(id, "MISSING_PRICE");

        String priceText = raw.unitPriceText().strip();
        if (!priceText.matches("[0-9]+([.][0-9]{1,2})?"))
            return new Rejected(id, "INVALID_PRICE");

        BigDecimal price = new BigDecimal(priceText);
        if (price.signum() <= 0)
            return new Rejected(id, "INVALID_PRICE");

        return new Accepted(new CleanLine(
            id, customerId, status, price, raw.quantity()));
    }

    public static void main(String[] args) {
        List<RawLine> input = List.of(
            new RawLine("L01", "C01", "PAID", "10000", 2),
            new RawLine("L02", "C01", "PAID", "20000", 1),
            new RawLine("L03", "C02", "PAID", "30000", 3),
            new RawLine("L04", "C02", "PAID", "12000", 2),
            new RawLine("L05", "C01", "PAID", "50000", 0),
            new RawLine("L06", "C01", "PAID", "abc", 4),
            new RawLine("L07", "C01", "CANCELLED", "9000", 1),
            new RawLine("L08", "C99", "PAID", "10000", 1),
            new RawLine("L09", "C03", "PAID", "7000", 0),
            new RawLine("L10", "C02", "PAID", null, 3),
            new RawLine("L11", "C02", "PAID", "8000", -2)
        );

        Map<String, String> regionByCustomer = Map.of(
            "C01", "Bắc", "C02", "Nam", "C03", "Trung"
        );

        List<Validation> validation = input.stream()
            .map(WeightedAverageDemo::validate)
            .toList();

        List<Rejected> rejected = validation.stream()
            .filter(v -> v instanceof Rejected)
            .map(v -> (Rejected) v)
            .toList();

        List<CleanLine> valid = validation.stream()
            .filter(v -> v instanceof Accepted)
            .map(v -> ((Accepted) v).line())
            .toList();

        List<CleanLine> paid = valid.stream()
            .filter(line -> line.status().equals("PAID"))
            .toList();

        List<String> unmatched = paid.stream()
            .filter(line ->
                !regionByCustomer.containsKey(line.customerId()))
            .map(CleanLine::lineId)
            .toList();

        List<JoinedLine> joined = paid.stream()
            .flatMap(line -> Optional.ofNullable(
                    regionByCustomer.get(line.customerId()))
                .map(region -> new JoinedLine(
                    region, line.unitPrice(), line.quantity()))
                .stream())
            .toList();

        // Mỗi JoinedLine sinh một cặp (tử, mẫu) cùng phạm vi.
        // Merge các cặp bằng phép cộng, CHƯA CHIA khi gom nhóm.
        Map<String, Stats> byRegion = joined.stream().collect(
            Collectors.toMap(
                JoinedLine::region,
                Stats::from,
                Stats::merge,
                TreeMap::new
            )
        );

        Stats global = byRegion.values().stream()
            .reduce(Stats.zero(), Stats::merge);

        long zeroWeightRows = joined.stream()
            .filter(line -> line.quantity() == 0)
            .count();

        System.out.printf(
            "input=%d valid=%d invalid=%d paid=%d " +
            "businessFiltered=%d joined=%d unmatched=%d " +
            "zeroWeight=%d groups=%d%n",
            input.size(), valid.size(), rejected.size(), paid.size(),
            valid.size() - paid.size(), joined.size(),
            unmatched.size(), zeroWeightRows, byRegion.size()
        );

        byRegion.forEach((region, stats) ->
            System.out.printf(
                "REGION %s | rows=%d | effective=%d | " +
                "weightedSum=%s | weightSum=%s | average=%s%n",
                region,
                stats.rowCount(), stats.contributingRows(),
                stats.weightedSum().toPlainString(),
                stats.weightSum().toPlainString(),
                stats.average(2)
                    .map(BigDecimal::toPlainString)
                    .orElse("N/A")
            )
        );

        System.out.printf(
            "GLOBAL | rows=%d | effective=%d | " +
            "weightedSum=%s | weightSum=%s | average=%s%n",
            global.rowCount(), global.contributingRows(),
            global.weightedSum().toPlainString(),
            global.weightSum().toPlainString(),
            global.average(2)
                .map(BigDecimal::toPlainString)
                .orElse("N/A")
        );

        rejected.forEach(e -> System.out.printf(
            "REJECT %s %s%n", e.lineId(), e.reason()));
        unmatched.forEach(id ->
            System.out.println("UNMATCHED " + id));
    }
}
```

### 5.3. Kết quả dự kiến

```text
input=11 valid=8 invalid=3 paid=7 businessFiltered=1 joined=6 unmatched=1 zeroWeight=2 groups=3
REGION Bắc | rows=3 | effective=2 | weightedSum=40000 | weightSum=3 | average=13333.33
REGION Nam | rows=2 | effective=2 | weightedSum=114000 | weightSum=5 | average=22800.00
REGION Trung | rows=1 | effective=0 | weightedSum=0 | weightSum=0 | average=N/A
GLOBAL | rows=6 | effective=4 | weightedSum=154000 | weightSum=8 | average=19250.00
REJECT L06 INVALID_PRICE
REJECT L10 MISSING_PRICE
REJECT L11 INVALID_WEIGHT
UNMATCHED L08
```

Giải thích:

- `L01 + L02` ở Bắc: \(S_{wx}=10000\times2+20000\times1=40000\), \(S_w=2+1=3\). Trung bình xấp xỉ **13333.33 VND/đơn vị**.
- `L03 + L04` ở Nam: \(S_{wx}=30000\times3+12000\times2=114000\), \(S_w=3+2=5\). Trung bình **22800.00 VND/đơn vị**.
- `L05` hợp lệ nhưng `quantity=0` nên không đổi tử, mẫu Bắc. `L09` làm nhóm Trung xuất hiện nhưng mẫu bằng 0: `average=N/A`.
- `L06` sai giá, `L10` thiếu giá, `L11` có trọng số âm: không đóng góp **cả hai vế**.
- `L07` có trạng thái `CANCELLED`: hợp lệ về schema nhưng không tính vào báo cáo `PAID`.
- `L08` có giá và số lượng hợp lệ nhưng `C99` không được tra ra vùng: không cộng giá trị hay trọng số vào nhóm nào của báo cáo khu vực.

**Trung bình toàn cục** không phải trung bình cộng của các trung bình khu vực; nó được tính từ cặp tổng gộp: \(154000/8=19250.00\) VND/đơn vị. Nhóm Trung có mẫu số 0 và không ảnh hưởng kết quả toàn cục.

### 5.4. Đối soát số bản ghi và mẫu số

```text
input_count = invalid_count + valid_count
            = 3 + 8 = 11

valid_count = business_filtered_count + paid_count
            = 1 + 7 = 8

paid_count = unmatched_count + joined_count
           = 1 + 6 = 7

joined_count = zero_weight_row_count + contributing_row_count
             = 2 + 4 = 6

SUM(group.rowCount) = 3 + 2 + 1 = 6 = joined_count
SUM(group.weightSum) = 3 + 5 + 0 = 8
SUM(group.weightedSum) = 40000 + 114000 + 0 = 154000

global_weighted_average = 154000 / 8 = 19250.00
```

Nếu dùng `SUM(quantity)` trên **mọi dòng nguồn** hoặc trên dòng chưa join, mẫu số không còn khớp `SUM(unitPrice*quantity)` của tập dòng hợp lệ. Khi đối soát giá trị, cần ghi rõ số lượng và tổng tiền của những nhánh bị loại, thay vì cố làm cho tỷ lệ ra một con số “đẹp”.

### 5.5. Giới hạn của ví dụ

- `lineId` được giả định duy nhất trong lô. Trong dữ liệu sản xuất, khóa dòng sản phẩm có thể là `(orderId,lineId)` hoặc `(source,eventId)`; không khử trùng theo `customerId` hoặc đơn giá.
- Khu vực được join từ một `Map` bất biến và mỗi khóa khách hàng chỉ có một khu vực. Join n:1 có tính chất giữ số dòng cho những bản ghi khớp; join một-nhiều sẽ nhân cả tử và mẫu và có thể làm sai trung bình theo nhóm.
- Ví dụ **chấp nhận dòng có số lượng 0**, nhưng không chấp nhận số lượng âm. Với báo cáo hoàn tiền hoặc tồn kho, trọng số âm cần mô hình hóa riêng và xác định điều kiện mẫu số.
- `Stats` giữ kết quả thập phân chính xác trong phạm vi `BigDecimal`; phép `divide` chỉ thực hiện ở bước trình bày với `scale=2` và `HALF_UP`. Quy tắc làm tròn cuối cùng là một phần hợp đồng nghiệp vụ.
- Các bản ghi `RawLine` đã được đưa vào bộ nhớ để minh họa; với dữ liệu lớn hoặc luồng sự kiện, cần đọc cuốn chiếu hoặc dùng state backend phù hợp.

## 6. Không được lấy trung bình cộng các trung bình nhóm

Giả sử một hệ thống chia dữ liệu thành hai nhóm:

| Nhóm | Trung bình có trọng số | Tổng trọng số |
|---|---:|---:|
| Bắc | 13333.333… | 3 |
| Nam | 22800.00 | 5 |

Nếu lấy trung bình đơn giản:

\[
\frac{13333.333\ldots+22800}{2}
\approx18066.67,
\]

kết quả **sai** so với giá trung bình của tất cả sản phẩm đã bán là `19250.00`.

Cách gộp chính xác:

\[
\overline{x}_{\mathrm{global}}
=\frac{\overline{x}_{\mathrm{Bắc}}\cdot3
+\overline{x}_{\mathrm{Nam}}\cdot5}{3+5}
=\frac{40000+114000}{8}
=19250.
\]

**Tốt nhất là không gộp bằng các trung bình đã làm tròn.** Hãy truyền **cặp chưa chia** `(weightedSum, weightSum)` qua từng chặng, cộng thành phần tương ứng, rồi chia **một lần** cuối cùng. Nếu chỉ lưu `average`, nhất là giá trị đã làm tròn, bạn thường không thể tái tạo trung bình toàn cục chính xác.

### Tính kết hợp giúp xử lý phân tán

Mỗi bản ghi hợp lệ tạo một cặp:

\[
a_i=(w_ix_i,\;w_i).
\]

Định nghĩa phép kết hợp:

\[
(a,b)\oplus(c,d)=(a+c,\;b+d).
\]

`(0,0)` là phần tử trung hòa; phép cộng có tính **kết hợp** ở mức số học chính xác. Nhờ vậy có thể tính từng chunk hoặc từng partition, rồi gộp các cặp lại. Đây là cơ sở để dùng `Stats::merge` trong Java và để thiết kế tổng hợp hai giai đoạn.

Nếu dùng kiểu số thực dấu phẩy động, thứ tự cộng có thể làm chênh lệch phần chữ số cuối do sai số; với `BigDecimal` cộng chính xác nhưng vẫn cần giới hạn miền và kiểm tra chi phí bộ nhớ/CPU. Với bộ đếm `long`, dùng `Math.addExact` để phát hiện tràn thay vì âm thầm wrap.

**Không nên tính `round(average_partial)` rồi dùng kết quả đó như tử số của phần dữ liệu còn lại.** Phép chia và làm tròn ở mỗi partition có thể gây sai số hoặc làm phép gộp phụ thuộc thứ tự.

## 7. Trung bình có trọng số của tỷ lệ và chỉ số

Một ứng dụng khác là tổng hợp **tỷ lệ thành công** của dịch vụ theo các nhóm có kích thước khác nhau.

| Nhóm | Thành công | Tổng yêu cầu | Tỷ lệ thành công |
|---|---:|---:|---:|
| A | 9 | 10 | 90% |
| B | 50 | 100 | 50% |

Trung bình cộng hai tỷ lệ là `70%`, nhưng tỷ lệ thành công **của toàn bộ yêu cầu** là:

\[
\frac{9+50}{10+100}=\frac{59}{110}\approx 53.64\%.
\]

Có thể xem đây là trung bình có trọng số của các tỷ lệ nhóm với trọng số bằng **số yêu cầu**:

\[
\frac{0.9\times 10+0.5\times100}{10+100}
=\frac{59}{110}.
\]

Điều kiện quan trọng:

- Tử số `successCount` phải thực sự thuộc **cùng tập `requestCount`**, không trộn định nghĩa “thành công” giữa các nhóm.
- Một nhóm có `requestCount=0` **không có tỷ lệ xác định**; nó cũng không đóng góp vào tỷ lệ toàn cục.
- Nếu có yêu cầu bị từ chối vì dữ liệu sai, phải ghi rõ những yêu cầu đó **thuộc mẫu số hay không**, dựa trên định nghĩa SLA/chỉ số.
- Một số chỉ số không thể gộp đơn giản bằng trọng số số lượng: **percentile/median**, tỷ lệ phức tạp, điểm đánh giá đã làm tròn hoặc số liệu lấy mẫu không đại diện có thể cần dữ liệu/thuật toán chuyên biệt.
- Nếu các nhóm có phân phối khách hàng khác nhau, tỷ lệ toàn cục có thể phản ánh mức pha trộn nhóm; cần phân biệt **tỷ lệ tổng hợp** với **so sánh hiệu quả đã kiểm soát yếu tố nền**.

**Quy tắc thực hành:** khi tỷ lệ là `numerator_i/denominator_i`, hãy cố gắng **gộp các tử số và mẫu số gốc** trước rồi chia. Chỉ gộp các tỷ lệ khi hiểu rõ ý nghĩa và trọng số của chúng.

## 8. SQL: tính một cách nhất quán với Java

Nếu đã có bảng `validated_sales` chứa dòng có kiểu chính xác và bảng `customer_regions` có **một dòng trên mỗi `customer_id`**, có thể biểu diễn logic tương ứng bằng SQL dạng khái niệm:

```sql
WITH eligible AS (
    SELECT
        c.region,
        s.unit_price,
        s.quantity
    FROM validated_sales AS s
    JOIN customer_regions AS c
      ON c.customer_id = s.customer_id
    WHERE s.status = 'PAID'
      AND s.unit_price > 0
      AND s.quantity >= 0
)
SELECT
    region,
    COUNT(*) AS joined_rows,
    SUM(CASE WHEN quantity > 0 THEN 1 ELSE 0 END) AS contributing_rows,
    SUM(unit_price * quantity) AS weighted_sum,
    SUM(quantity) AS weight_sum,
    SUM(unit_price * quantity)
        / NULLIF(SUM(quantity), 0) AS weighted_average
FROM eligible
GROUP BY region;
```

Trong biểu thức này:

- `NULLIF(SUM(quantity), 0)` trả `NULL` khi mẫu số bằng 0, ngăn phép chia cho 0; `NULL` trong SQL biểu thị không có giá trị trung bình hợp lệ. Không dùng `COALESCE(...,0)` để ngụy tạo rằng giá trị trung bình bằng 0 nếu hợp đồng yêu cầu phân biệt không có dữ liệu.
- `validated_sales` **đã** phải được kiểm tra kiểu, chống trùng và chính sách lỗi; điều kiện `unit_price > 0` không thay thế đầy đủ các ràng buộc đầu vào.
- Tùy SQL dialect, cần `CAST` tử/mẫu sang kiểu `DECIMAL` thích hợp để tránh **chia nguyên**, mất độ chính xác hoặc overflow. Chỉ làm tròn ở bước công bố theo quy tắc được chọn.
- Một inner join có thể làm mất dòng thiếu tham chiếu; hãy dùng truy vấn đối soát/`LEFT JOIN` riêng để biết số dòng và trọng số bị mất.
- Nếu bảng tham chiếu có khóa `customer_id` trùng, join có thể nhân bản dòng và làm tăng tử lẫn mẫu; cần kiểm tra cardinality thay vì tin rằng `AVG` sẽ tự sửa được.

SQL `AVG(unit_price)` lấy trung bình **theo số dòng có giá không `NULL`**, không phải trung bình có trọng số theo `quantity`. SQL `AVG(unit_price*quantity)` cũng **không** phải công thức weighted average nếu mỗi dòng có trọng số khác nhau, vì nó chia cho số dòng.

## 9. Batch: dữ liệu hữu hạn, công bố sau đối soát

Trong **batch**, bài toán thường là báo cáo trung bình theo ngày, vùng hoặc kênh bán hàng từ một tập file/SQL hữu hạn. Thiết kế nên xác định:

1. **Snapshot nguồn** và thời kỳ báo cáo: dữ liệu có bổ sung muộn thì quy tắc chạy lại là gì?
2. **Version hợp đồng**: cách parse giá, đơn vị tiền, xử lý trọng số âm/0 và dữ liệu thiếu có thay đổi không?
3. **Khóa chống trùng**: `(orderId,lineId)` hay `(source,eventId)`; cùng dòng bị gửi lại có được cộng hai lần không?
4. **Snapshot bảng tham chiếu**: một khách thuộc vùng nào tại thời điểm được xét; join có nhân bản không?
5. **Kết quả trung gian**: lưu `weightedSum` và `weightSum` cho mỗi nhóm, không chỉ một tỷ lệ đã làm tròn.
6. **Kiểm chứng**: đối soát input → valid → paid → joined → grouped và tổng tử/mẫu.
7. **Ghi ra sink**: dùng khóa duy nhất, ví dụ `(snapshotId, businessDate, region)`, và `UPSERT`/ghi đè có kiểm soát để chạy lại an toàn.

Với dữ liệu vượt RAM, không bắt buộc đưa toàn bộ bản ghi vào `List` như ví dụ. Có thể đọc theo chunk, chuẩn hóa và cập nhật `Stats` cục bộ, sau đó kết hợp các accumulator. Bộ nhớ thường tăng theo **số nhóm còn hoạt động**, không nhất thiết theo số dòng, nhưng nếu khóa quá chi tiết thì số nhóm có thể rất lớn và cần external aggregation hoặc engine phù hợp.

### Vì sao số đếm dòng chưa đủ để đối soát?

Hai tập có cùng `rowCount=3` nhưng trọng số `[1,1,1]` và `[100,1,1]` có mẫu số lần lượt là `3` và `102`. Vì vậy phải theo dõi **cả**:

- `rowCount`: số dòng đã được đưa vào xử lý.
- `contributingRows`: số dòng có trọng số dương.
- `weightSum`: tổng trọng số hợp lệ.
- `weightedSum`: tổng giá trị nhân trọng số hợp lệ.

Chỉ khi biết bốn số này và hợp đồng nguồn thì mới dễ giải thích thay đổi của trung bình.

## 10. Streaming: mẫu số hợp lệ trong từng cửa sổ thời gian

Trong hệ thống sự kiện, dữ liệu đến liên tục và kết quả có thể cập nhật nhiều lần. Khi tính trung bình có trọng số theo **cửa sổ năm phút**:

```text
Key = (region, windowStart)
State = (weightedSum, weightSum, rowCount, contributingRows)

Khi một sự kiện hợp lệ đến:
  weightedSum += unitPrice × quantity
  weightSum   += quantity
  rowCount    += 1
  contributingRows += (quantity > 0 ? 1 : 0)

Khi xuất kết quả:
  nếu weightSum > 0:
      average = weightedSum / weightSum
  ngược lại:
      average = N/A
```

Bộ xử lý cần phân biệt:

- **Event time**: thời điểm bán hàng thực sự xảy ra; dùng để xác định cửa sổ nếu hợp đồng yêu cầu.
- **Processing time**: thời điểm consumer thực hiện xử lý; không tự động thay thế event time.
- **Watermark và late events**: cửa sổ có thể đã được công bố nhưng sau đó nhận bản ghi thuộc thời gian cũ; chính sách phải nêu có cập nhật lại tỷ lệ hay không.
- **State**: phải lưu **cả tử và mẫu** theo khóa/cửa sổ. Nếu chỉ lưu average đã làm tròn, không thể gộp chính xác một sự kiện mới.
- **Dữ liệu trùng và replay**: một giao dịch có thể phát lại sau crash; cần khóa idempotency hoặc trạng thái chống trùng để không tăng tử/mẫu lần nữa.
- **Hoàn tiền/sửa số lượng**: khi thay đổi một sự kiện đã đóng góp, cần biết **giá và trọng số cũ** để trừ cặp đóng góp cũ rồi cộng cặp mới; hoặc dùng bản ghi bù theo ledger.
- **Mẫu số bằng 0 sau hiệu chỉnh**: kết quả phải trở thành “không xác định”, không được giữ lại average cũ.
- **TTL và retention**: nếu đã xóa state sớm, sự kiện đến muộn hoặc bị replay có thể không còn được xử lý đúng; cấu hình này phải bám theo SLA và thời gian lưu nguồn.

Ví dụ, một vùng có `weightedSum=40000` và `weightSum=3`. Khi nhận thêm một dòng hợp lệ `price=30000, quantity=2` thuộc cùng cửa sổ, kết quả mới là:

\[
\frac{40000+30000\times2}{3+2}
=\frac{100000}{5}=20000.
\]

Không tính bằng cách lấy `13333.33` (average cũ) và `30000` rồi chia 2; đó là trung bình của hai **báo cáo** chứ không phải trung bình của **5 đơn vị sản phẩm**.

### Checkpoint và ghi đầu ra

Để có báo cáo nhất quán khi restart, state, tiến độ đọc và sink cần được phối hợp theo bảo đảm của engine. Một số môi trường có checkpoint/changelog và exactly-once trong phạm vi hỗ trợ; điều đó không bảo đảm mọi HTTP API bên ngoài chỉ nhận lệnh một lần. Nếu ghi bản cập nhật theo `(region, windowStart)`, có thể cần `UPSERT` và version của kết quả, tránh nhiều bản báo cáo không phân biệt lần cập nhật.

**Backpressure** xuất hiện khi tốc độ nhận sự kiện vượt khả năng validate, join, cập nhật state hoặc ghi sink. Theo dõi consumer lag, watermark lag, kích thước state, số nhóm/cửa sổ còn mở và tần suất checkpoint; không được bỏ dòng âm thầm để giữ tỷ lệ “đẹp”.

## 11. Xử lý phân tán: gộp cặp tổng, không gộp các giá trị trung bình

Khi dữ liệu được phân vùng trên nhiều node, mỗi node có thể tính:

```text
Partition A → (weightedSumA, weightSumA)
Partition B → (weightedSumB, weightSumB)
Partition C → (weightedSumC, weightSumC)

Reducer → (
    weightedSumA + weightedSumB + weightedSumC,
    weightSumA + weightSumB + weightSumC
)

average → totalWeightedSum / totalWeightSum
```

Điều kiện để kết quả đúng:

1. **Phân vùng các bản ghi theo tập hợp không chồng lặp** hoặc có chống trùng phù hợp. Nếu một sự kiện được tính tại hai worker, sẽ bị cộng hai lần.
2. **Cùng hợp đồng lọc/validate** trên mọi node: không có worker chấp nhận trọng số âm trong khi worker khác loại.
3. **Cùng khóa nhóm và ngữ nghĩa thời gian**: `(region, windowStart)` phải được tính bằng cùng múi giờ, kích thước cửa sổ và nguồn event time.
4. **Cùng đơn vị và độ chính xác**: không gộp VND với USD, hoặc giá sau thuế với giá trước thuế; làm tròn ở cuối.
5. **Join có cardinality được kiểm soát**: một dòng phải không bị nhân bản ngoài yêu cầu khi shuffle hoặc join.
6. **Tích hợp state, retry và sink**: gộp partial result nhiều lần do retry có thể nhân cả tử và mẫu nếu thiếu ID/chính sách commit.
7. **Điều tiết tải và skew**: một khu vực cực lớn có thể tạo khóa nóng; có thể cần partial aggregation theo nhiều partition rồi hợp nhất theo cùng `Stats::merge`.

`parallelStream()` trong Java chỉ song song hóa trong một JVM; nó không tự tạo checkpoint, phân phối trạng thái bền vững hay bảo đảm chống lặp toàn cụm. Tuy nhiên, một bộ tích lũy có phép kết hợp chính xác như `Stats::merge` giúp cùng logic kinh doanh dễ mở rộng sang engine phân tán.

## 12. Những lỗi thường gặp

| Sai lầm | Hậu quả | Quy tắc thay thế |
|---|---|---|
| Dùng `AVG(price)` thay cho `SUM(price*qty)/SUM(qty)` | Coi mọi dòng có cùng trọng số | Xác định đơn vị trung bình và trọng số |
| Tử số lọc dữ liệu sai nhưng mẫu số tính tất cả | Bình quân bị kéo lệch | Dùng cùng tập `V` cho cả hai |
| Gán giá thiếu bằng 0 nhưng giữ quantity | Tử 0, mẫu tăng; trung bình thấp giả | Cách ly dữ liệu thiếu hoặc dùng quy tắc nghiệp vụ có căn cứ |
| Chia cho số dòng thay vì tổng trọng số | Sai khi quantity khác 1 | Tổng hợp `SUM(quantity)` |
| Chia khi mẫu bằng 0 | Lỗi hoặc giá trị không có nghĩa | Trả `Optional.empty`/`NULL`/N/A |
| Gộp average của các nhóm bằng phép cộng rồi chia số nhóm | Sai khi nhóm có trọng số khác nhau | Gộp `weightedSum` và `weightSum` |
| Làm tròn từng dòng/partition quá sớm | Sai số tích lũy | Giữ tử/mẫu chính xác, chia một lần cuối |
| Trọng số âm được nhận ngầm | Mẫu có thể âm hoặc triệt tiêu; ý nghĩa sai | Quy định rõ mô hình refund/adjustment |
| Không chống trùng sự kiện | Có thể nhân tử/mẫu và làm lệch tỷ trọng vùng | Dedup theo khóa và phạm vi đã công bố |
| Join với bảng tham chiếu trùng khóa | Nhân dòng và nhân trọng số | Kiểm tra tính duy nhất, cardinality |
| Chỉ giữ `average` trong streaming state | Khó cập nhật/chạy lại chính xác | Giữ `(weightedSum, weightSum)` và metadata |
| Dùng `double` để cộng tiền | Sai số biểu diễn thập phân | `BigDecimal` cùng quy tắc scale/rounding |
| Coi `quantity=0` tương đương với thiếu quantity | Không phân biệt hợp lệ và lỗi | Hợp đồng riêng cho 0, null, âm |
| Công bố báo cáo thiếu dữ liệu mà không đánh dấu | Người dùng tưởng mẫu đại diện toàn bộ | Đối soát nguồn, số nhánh bị loại và chất lượng kết quả |

## 13. Checklist trước khi công bố một chỉ số weighted average

- **Định nghĩa:** chỉ số đang trung bình **cái gì**, theo đơn vị nào, với trọng số đại diện điều gì?
- **Tập hợp lệ:** dữ liệu sai/thiếu, bản ghi không thuộc nghiệp vụ, trùng, không join được đã có quy tắc?
- **Trọng số:** 0 có hợp lệ không? Trọng số âm có bị từ chối hay phải thể hiện bản ghi điều chỉnh? Tổng trọng số có thể bằng 0 không?
- **Tử và mẫu:** hai tổng có cùng filter/join/window/version không? Có thể đối soát về tập nguồn?
- **Đơn vị tiền:** giá, quantity và tiền tệ có nhất quán giữa tất cả nhóm/nguồn?
- **Precision:** phép nhân/cộng dùng kiểu đủ chính xác; chính sách chia và làm tròn được công bố?
- **Gom nhóm:** khóa nhóm có đủ thông tin thời gian, vùng, sản phẩm, đơn vị đo? Các nhóm có phân hoạch tập đầu vào không?
- **Join:** có kiểm tra bản ghi không khớp và n:1 của bảng tham chiếu không?
- **Phân tán:** có gộp cặp tổng thay vì giá trị average đã làm tròn; có xử lý retry và khóa trùng?
- **Streaming:** có state, watermark/late events, changelog/cập nhật, TTL, backpressure, checkpoint, idempotency?
- **Kiểm chứng:** có công thức đối soát số dòng, tổng tử, tổng mẫu, mẫu số 0, tập nhỏ kiểm thử độc lập và phiên bản dữ liệu?

## 14. Bài tập vận dụng

1. Một cửa hàng bán hai sản phẩm: giá `10000` số lượng `2`, giá `20000` số lượng `1`. Tính trung bình đơn giá **theo dòng** và **theo số sản phẩm**. Vì sao khác nhau?
2. Thêm vào ví dụ một dòng `PAID` có `quantity=5` nhưng `unitPriceText="abc"`. Mẫu số vùng tương ứng có được tăng thêm 5 không? Vì sao?
3. Cho ba nhóm có cặp `(weightedSum, weightSum)` lần lượt `(120,3)`, `(80,2)`, `(0,0)`. Tính trung bình toàn cục và cho biết nhóm thứ ba có giá trị average hợp lệ không.
4. Viết hàm `Optional<BigDecimal> average(Stats stats)` theo chính sách scale 3, `HALF_EVEN`. Điều gì thay đổi khi mẫu số bằng 0?
5. Trong một dataset có `quantity=-2` do hoàn hàng, bạn có thể dùng cùng công thức của chỉ số “giá bình quân hàng đã bán” mà không thay hợp đồng không? Đề xuất mô hình thay thế.
6. Dùng hai partition: A có `weightedSum=40000`, `weightSum=3`; B có `weightedSum=114000`, `weightSum=5`. Chứng minh gộp hai cặp đúng hơn lấy trung bình hai average.
7. Một join theo `customerId` tạo hai dòng cho cùng một dòng bán hàng. Chỉ số trung bình có trọng số có thể bị lệch hay không? Hãy đưa ví dụ với những khách khác có trọng số khác nhau.
8. Viết SQL tương đương dùng `SUM(price*quantity)/NULLIF(SUM(quantity),0)` sau khi đã validate và join, nêu những trường hợp cần ép sang kiểu `DECIMAL`.
9. Một sự kiện đến trễ thuộc cửa sổ đã công bố. Cần giữ state và thông tin nào để tính lại tử/mẫu khi cho phép cập nhật?
10. Một bản ghi `PAID` được phát lại sau crash. Nếu average của nhóm vô tình không đổi, những số liệu nào vẫn có thể sai? Hãy thiết kế kiểm tra chống lặp và đối soát.

**Ghi nhớ:** Trung bình có trọng số là **tổng của giá trị nhân trọng số chia tổng trọng số hợp lệ**, không phải trung bình cộng của các trung bình con. Hãy đảm bảo **tử số và mẫu số đến từ cùng tập bản ghi đạt hợp đồng**, xử lý rõ trọng số âm/0, dữ liệu thiếu, trùng, lỗi join và mẫu số bằng 0. Trong `DATA_PROCESSING`, giữ `(weightedSum, weightSum)` cho từng nhóm để kết hợp và kiểm chứng chính xác bằng Java Collections/Stream API, batch, streaming và hệ thống phân tán; chỉ chia/làm tròn khi công bố kết quả theo quy tắc rõ ràng.
