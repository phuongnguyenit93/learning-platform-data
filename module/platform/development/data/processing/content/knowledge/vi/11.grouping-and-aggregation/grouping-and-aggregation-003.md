# Tính trung bình từ tổng và số lượng

## 1. Vì sao nên giữ cả tổng và số lượng?

Trong module **DATA_PROCESSING**, pipeline thường đọc và chuẩn hóa dữ liệu, lọc các bản ghi đủ điều kiện, rồi dùng Java Collections hoặc Stream API để **gom nhóm và tổng hợp**. Một kết quả thường gặp là giá trị trung bình: giá trị đơn hàng trung bình theo khu vực, thời gian xử lý trung bình theo loại yêu cầu, hoặc điểm kiểm tra trung bình theo khóa học.

Tính trung bình có vẻ chỉ cần một phép chia, nhưng kết quả chỉ đúng khi trả lời được ba câu hỏi:

1. **Giá trị nào được cộng?** Ví dụ số tiền của đơn đã được xác nhận, thời gian từ nhận đến hoàn tất, hay giá trị của từng lần giao?
2. **Bản ghi nào được đếm?** Đếm đơn hàng, khách hàng, sự kiện hay giá trị không-null? Đơn hủy, bản ghi sai và bản sao do retry xử lý ra sao?
3. **Tổng và số lượng có được tính trên cùng một tập không?** Nếu tử số đã lọc theo trạng thái nhưng mẫu số lại đếm tất cả các dòng nguồn, phép chia không phản ánh đúng chỉ số nghiệp vụ.

Với một tập bản ghi hợp lệ, trung bình số học được định nghĩa bằng:

\[
\overline{x}=\frac{S}{N}
=\frac{\sum_{i=1}^{N}x_i}{N},\quad N>0
\]

Trong đó **S** là tổng của các giá trị đủ điều kiện, **N** là số đơn vị quan sát hợp lệ. Nếu `N = 0`, trung bình **không xác định**. Không nên tự báo `0`, vì “không có đơn để đo” khác với “có đơn và trung bình bằng 0”.

**Giữ cặp (tổng, số lượng)** là một thiết kế quan trọng: nó cho phép kiểm chứng phép tính, gộp kết quả từ các nhóm con, tổng hợp phân tán, lưu trạng thái streaming và tính lại trung bình mà không phải tính trung bình của các giá trị đã làm tròn.

## 2. Chốt ngữ nghĩa của trung bình trước khi tính

Ví dụ nghiệp vụ:

> “Tính **giá trị đơn hàng trung bình theo khu vực** trong tập đơn hợp lệ đã chốt. Một mã đơn chỉ được tính một lần; đơn hủy bị loại; số tiền được ghi bằng đơn vị đồng (VND) và phải hợp lệ.”

Hợp đồng minh họa:

| Thành phần | Quy tắc |
| --- | --- |
| Đơn vị quan sát (grain) | **Một đơn hàng** theo `orderId` trong snapshot đã chốt |
| Phân nhóm | `region` đã được chuẩn hóa theo danh mục tại cùng phiên bản |
| Giá trị đo | `amountDong` của đơn đã được xác thực; là số nguyên đơn vị đồng |
| Tập đủ điều kiện | Đơn hợp lệ và **không bị hủy**, mỗi `orderId` xuất hiện đúng một lần |
| Tổng | Cộng `amountDong` của những đơn đủ điều kiện trong cùng khu vực |
| Số lượng | Đếm **chính các đơn đã đóng góp vào tổng** |
| Kết quả | `averageDong = sumDong / count`; chỉ làm tròn khi trình bày |
| Nhóm rỗng | `count = 0`, tổng là 0, **average = không xác định** |
| Thời điểm và phiên bản | Snapshot, quy tắc lọc, xử lý hủy, tiền tệ và danh mục khu vực phải cố định |

Nếu muốn đo “**chi tiêu bình quân trên mỗi khách hàng**”, mẫu số phải là số khách hàng theo định nghĩa; nếu muốn đo “**giá trị của mỗi lần giao**”, mẫu số phải là số lần giao hợp lệ. Không thể giữ nguyên phép đếm số đơn rồi đổi tên chỉ số. Một khách có nhiều đơn sẽ khiến “trung bình đơn hàng” và “trung bình mỗi khách” khác nhau.

### 2.1. Ví dụ dữ liệu xuyên suốt

Dữ liệu thô của một kỳ báo cáo có các dòng sau:

| Dòng nguồn | orderId | Khu vực | amountDong | Trạng thái | Xử lý |
| ---: | --- | --- | ---: | --- | --- |
| 1 | DH01 | HCM | 100000 | Hợp lệ | Nhận |
| 2 | DH02 | HCM | 300000 | Hợp lệ | Nhận |
| 3 | DH03 | HCM | 200000 | Hợp lệ | Nhận |
| 4 | DH04 | HN | 400000 | Hợp lệ | Nhận |
| 5 | DH05 | HN | 600000 | Hợp lệ | Nhận |
| 6 | DH06 | HN | 500000 | Đã hủy | Loại khỏi chỉ số |
| 7 | DH02 | HCM | 300000 | Bản gửi lại giống dòng 2 | Khử trùng, không đếm lần hai |
| 8 | DH08 | DN | Không có | Sai hợp đồng bắt buộc số tiền | Cách ly để xử lý lỗi |

Sau kiểm tra đầu vào và khử trùng, có **7 đơn khác nhau**, trong đó một đơn thiếu số tiền cần cách ly; còn **6 đơn có số tiền hợp lệ**, gồm **5 đơn không hủy** và **1 đơn hủy**. Cả tổng và số lượng của chỉ số đều chỉ lấy từ **5 đơn đủ điều kiện**.

| Khu vực | Các số tiền được tính (VND) | Tổng S (VND) | Số lượng N | Trung bình S/N (VND/đơn) |
| --- | --- | ---: | ---: | ---: |
| HCM | 100000, 300000, 200000 | 600000 | 3 | 200000,00 |
| HN | 400000, 600000 | 1000000 | 2 | 500000,00 |
| DN | Không có đơn đủ điều kiện | 0 | 0 | Không xác định |
| **Toàn bộ** | 5 đơn | **1600000** | **5** | **320000,00** |

Lưu ý **DN** không có bản ghi đủ điều kiện; nó chỉ xuất hiện trong báo cáo nếu chủ động ghép với **danh mục khu vực đầy đủ**. Một phép `groupingBy` thông thường chỉ tạo nhóm có dữ liệu. Nếu hiển thị dòng DN, phải giữ `N = 0` và trung bình không xác định, không trình bày thành 0 VND/đơn.

### 2.2. Tại sao không lấy trung bình của trung bình?

Hai vùng có trung bình lần lượt **200000** và **500000**. Trung bình đơn giản của hai tỷ lệ là:

\[
\frac{200000+500000}{2}=350000
\]

Con số **350000 VND/đơn là sai** nếu câu hỏi là trung bình trên **mọi đơn hợp lệ**, bởi HCM có 3 đơn còn HN chỉ có 2 đơn. Phải cộng **tổng và số lượng** trước:

\[
\overline{x}_{all}
=\frac{S_{\text{HCM}}+S_{\text{HN}}}{N_{\text{HCM}}+N_{\text{HN}}}
=\frac{600000+1000000}{3+2}
=320000
\]

Cũng có thể viết trung bình có trọng số:

\[
\overline{x}_{all}
=\frac{3\cdot 200000+2\cdot 500000}{3+2}
=320000
\]

Chỉ được gộp các **trung bình đã tính** theo công thức có trọng số nếu còn giữ **số lượng gốc**, độ chính xác chưa bị mất do làm tròn và các nhóm không giao nhau. Cách an toàn và dễ kiểm chứng nhất là **gộp (S, N)**.

## 3. Cặp (S, N) là đơn vị tổng hợp có thể kết hợp

Với mỗi khu vực `g`, lưu trạng thái:

\[
A_g=(S_g,N_g)
\]

Khi gặp một đơn hợp lệ có giá trị `v`, cập nhật:

\[
(S_g,N_g)\longrightarrow(S_g+v,\ N_g+1)
\]

Khi ghép hai tập bản ghi **không chồng lặp**, kết hợp:

\[
(S_1,N_1)\oplus(S_2,N_2)
=(S_1+S_2,\ N_1+N_2)
\]

Phần tử đơn vị là `(0, 0)`. Khi phép cộng được thực hiện **chính xác**, phép kết hợp này có tính kết hợp và giao hoán: `(A ⊕ B) ⊕ C = A ⊕ (B ⊕ C)`. Vì thế pipeline có thể gom nhóm theo từng batch, từng partition hoặc từng cửa sổ rồi ghép trạng thái, miễn là **không đếm bản ghi hai lần**.

~~~mermaid
flowchart TD
    A["Bản ghi đã chuẩn hóa, lọc, khử trùng"] --> B["Chia thành các tập không chồng lặp"]
    B --> C["Nhánh 1: tổng S1, số lượng N1"]
    B --> D["Nhánh 2: tổng S2, số lượng N2"]
    C --> E["Ghép trạng thái: S1+S2, N1+N2"]
    D --> E
    E --> F{"N > 0?"}
    F -- "Có" --> G["Trung bình = S/N, làm tròn ở đầu ra"]
    F -- "Không" --> H["Chưa xác định / N/A"]
~~~

**Tổng và số lượng là trạng thái cộng gộp được**; trung bình một mình không đủ để gộp nhóm khác kích thước. Một phép cộng trùng, bỏ sót hoặc join nhân bản đầu vào sẽ làm hỏng cả S và N cho dù phép chia cuối vẫn đúng về mặt số học.

### 3.1. Ý nghĩa của số lượng

`N` phải là số **đơn vị quan sát** thực sự đóng góp vào S, không mặc nhiên là `list.size()` trước lọc. Có thể có nhiều phép đếm khác nhau:

- `raw_rows`: số dòng vật lý được đọc, bao gồm bản gửi lại.
- `unique_orders`: số `orderId` khác nhau sau khử trùng.
- `valid_orders`: số đơn vượt qua quy tắc chất lượng.
- `eligible_orders`: số đơn hợp lệ và không bị hủy, được tính vào trung bình.
- `invalid_rows`: số dòng bị cách ly hoặc từ chối theo hợp đồng.

Không được tùy tiện thay `eligible_orders` bằng `raw_rows` hay `valid_orders`. Nếu một đơn có nhiều sự kiện, dùng `Stream.count()` trên từng sự kiện sẽ đo “số sự kiện”, không phải “số đơn”.

## 4. Giá trị thiếu, số 0 và mẫu số bằng 0

Giả sử `amountDong` từ JSON có thể thiếu trường, null, chuỗi rỗng hoặc sai kiểu. Quy tắc nghiệp vụ phải quyết định có được phép coi chúng là **0 đồng** không. Với ví dụ này, số tiền là trường bắt buộc; giá trị thiếu hoặc sai định dạng cần đi nhánh lỗi chứ không được tự thay 0.

| Đầu vào | Ý nghĩa | Ảnh hưởng tới S và N theo hợp đồng ví dụ |
| --- | --- | --- |
| Số tiền hợp lệ bằng 0 | Đơn hợp lệ, giá trị 0 | **S += 0, N += 1** |
| Thiếu amount | Thiếu dữ liệu bắt buộc | Cách ly; không đưa vào S/N và báo lỗi nguồn |
| amount = null | Null tường minh, trái hợp đồng | Cách ly; không tự dùng 0 |
| amount = chuỗi rỗng | Không parse được thành số hợp lệ | Cách ly hoặc từ chối |
| Đơn đã hủy | Bị loại theo chính sách chỉ số | **Không cộng S và không tăng N** |
| Đơn gửi lại cùng event/order | Bản sao theo quy tắc nguồn | Không đếm lần hai |

Ví dụ có 2 đơn hợp lệ với số tiền `0` và `100`: `S = 100`, `N = 2`, trung bình `50`. Nếu loại đơn bằng 0 vì nghĩ “rỗng”, kết quả sẽ sai thành 100.

### 4.1. COUNT(*) khác COUNT(column) trong SQL

SQL thường có sự khác biệt:

~~~sql
SELECT
    region,
    SUM(amount_dong) AS sum_amount,
    COUNT(*) AS row_count,
    COUNT(amount_dong) AS non_null_amount_count,
    AVG(amount_dong) AS avg_non_null
FROM orders
GROUP BY region;
~~~

`COUNT(*)` đếm tất cả dòng; `COUNT(amount_dong)` và `AVG(amount_dong)` thường bỏ qua SQL NULL; `SUM(amount_dong)` cũng thường bỏ qua NULL. Vì vậy `SUM(amount_dong) / COUNT(*)` có thể cho kết quả khác `AVG(amount_dong)` khi có null.

Nếu hợp đồng cấm thiếu số tiền, tốt nhất là **kiểm tra và phân loại dữ liệu lỗi trước khi tổng hợp**. Nếu nghiệp vụ thật sự muốn trung bình của các giá trị không-null, cần định nghĩa rõ tập được phép đo và dùng cùng tập đó cho S và N. Không nên để khác biệt `COUNT(*)` và `COUNT(column)` ngầm quyết định nghiệp vụ.

### 4.2. Nhóm rỗng và chia cho 0

Không tính `0 / 0` và không trả `NaN` như một tỷ lệ hợp lệ để hiển thị. Trong Java có thể dùng `Optional<BigDecimal>`, hoặc trong hệ thống xuất báo cáo dùng một trường nullable kèm `count = 0`. Với một nhóm không có dữ liệu, trạng thái gốc là `S = 0`, `N = 0`; phép tính trung bình chỉ được thực hiện khi `N > 0`.

Trong SQL, có thể dùng `NULLIF(count, 0)` để tránh chia cho 0 khi đã chủ động xây một dòng cho nhóm rỗng. Với Java, kiểm tra mẫu số trước khi gọi `BigDecimal.divide`.

## 5. Java 17: gom nhóm một lần, giữ tổng và số lượng

Đoạn mã sau minh họa một bộ gom nhóm theo `region`, dùng **BigInteger** cho tổng tiền nguyên để tránh tràn `long` khi số đơn lớn, dùng `long` cho số lượng với kiểm tra tràn và dùng **BigDecimal** khi chia. Kết quả trung bình chỉ làm tròn ở bước lấy kết quả hiển thị.

Giả định: đầu vào đã là một snapshot đã xác thực đơn vị tiền, `orderId` duy nhất và không có dòng thiếu/sai kiểu. Đoạn mã vẫn kiểm tra một số bất biến trước khi xử lý và loại đơn hủy theo hợp đồng; công đoạn đọc nguồn, sửa schema, giải quyết bản sao và quarantine thuộc phía trước.

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.util.*;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public final class MeanFromSumCount {
    private MeanFromSumCount() {}

    public record Order(
            String orderId,
            String region,
            long amountDong,
            boolean canceled) {}

    public record Totals(BigInteger sumDong, long count) {
        public Totals {
            Objects.requireNonNull(sumDong, "sumDong");
            if (count < 0) {
                throw new IllegalArgumentException("Negative count");
            }
        }

        public Optional<BigDecimal> averageDong() {
            if (count == 0) return Optional.empty();
            return Optional.of(new BigDecimal(sumDong).divide(
                    BigDecimal.valueOf(count),
                    2, RoundingMode.HALF_UP));
        }

        public Totals merge(Totals other) {
            return new Totals(
                    sumDong.add(other.sumDong()),
                    Math.addExact(count, other.count()));
        }
    }

    private static final class Accumulator {
        private BigInteger sum = BigInteger.ZERO;
        private long count = 0;

        void add(Order order) {
            sum = sum.add(BigInteger.valueOf(order.amountDong()));
            count = Math.addExact(count, 1L);
        }

        Accumulator merge(Accumulator other) {
            sum = sum.add(other.sum);
            count = Math.addExact(count, other.count);
            return this;
        }

        Totals finish() {
            return new Totals(sum, count);
        }
    }

    public static SortedMap<String, Totals> summarize(List<Order> orders) {
        Objects.requireNonNull(orders, "orders");
        Set<String> seenIds = new HashSet<>();
        Set<String> knownRegions = Set.of("HCM", "HN", "DN");

        // Các điều kiện dưới đây phải được xác nhận bởi ingestion.
        // Nếu có bản sao, hãy giải quyết theo eventId/revision ở bước trước.
        for (Order o : orders) {
            Objects.requireNonNull(o, "order");
            if (o.orderId() == null || o.orderId().isBlank()
                    || o.region() == null
                    || !knownRegions.contains(o.region())
                    || o.amountDong() < 0) {
                throw new IllegalArgumentException("Invalid order: " + o);
            }
            if (!seenIds.add(o.orderId())) {
                throw new IllegalArgumentException(
                        "Duplicate orderId: " + o.orderId());
            }
        }

        SortedMap<String, Totals> result = orders.stream()
                .filter(o -> !o.canceled())
                .collect(Collectors.groupingBy(
                        Order::region,
                        TreeMap::new,
                        Collector.of(
                                Accumulator::new,
                                Accumulator::add,
                                Accumulator::merge,
                                Accumulator::finish)));

        return Collections.unmodifiableSortedMap(result);
    }

    public static void main(String[] args) {
        List<Order> cleanOrders = List.of(
                new Order("DH01", "HCM", 100000, false),
                new Order("DH02", "HCM", 300000, false),
                new Order("DH03", "HCM", 200000, false),
                new Order("DH04", "HN", 400000, false),
                new Order("DH05", "HN", 600000, false),
                new Order("DH06", "HN", 500000, true));

        SortedMap<String, Totals> result = summarize(cleanOrders);
        result.forEach((region, totals) -> System.out.println(
                region + " -> sum=" + totals.sumDong()
                        + ", count=" + totals.count()
                        + ", average=" + totals.averageDong()
                            .map(BigDecimal::toPlainString).orElse("N/A")));

        Totals all = result.values().stream()
                .reduce(new Totals(BigInteger.ZERO, 0L), Totals::merge);
        System.out.println(
                "ALL -> sum=" + all.sumDong()
                + ", count=" + all.count()
                + ", average=" + all.averageDong()
                    .map(BigDecimal::toPlainString).orElse("N/A"));

        Totals dn = result.getOrDefault(
                "DN", new Totals(BigInteger.ZERO, 0L));
        System.out.println("DN average: " + dn.averageDong()
                .map(BigDecimal::toPlainString).orElse("N/A"));
    }
}
~~~

Kết quả dự kiến:

~~~text
HCM -> sum=600000, count=3, average=200000.00
HN -> sum=1000000, count=2, average=500000.00
ALL -> sum=1600000, count=5, average=320000.00
DN average: N/A
~~~

Trong code, `Collector.of` tạo một bộ tích lũy **(S, N)** cho mỗi nhóm. `Accumulator.merge` kết hợp trạng thái của các nhánh con nên logic có thể sử dụng khi giảm song song trên các tập không giao nhau. Bộ tích lũy có thể thay đổi nội bộ nhưng **không chia sẻ cùng một instance giữa các worker**; collector không khai báo thuộc tính `CONCURRENT`.

`Math.addExact` giúp phát hiện tràn bộ đếm thay vì âm thầm chuyển số. `BigInteger` tránh tràn khi cộng tổng tiền qua nhiều đơn, còn `BigDecimal.divide(..., 2, HALF_UP)` được thực hiện **sau khi đã cộng đầy đủ**. Trong ví dụ tiền tính theo đơn vị đồng; hai chữ số thập phân chỉ là chính sách hiển thị chỉ số trung bình. Việc thanh toán hoặc chia tiền thật có thể cần quy tắc làm tròn khác do nghiệp vụ quy định.

### 5.1. Vì sao không lưu trung bình trong accumulator?

Giả sử đã xử lý 3 đơn HCM và 2 đơn HN. Nếu chỉ lưu trung bình của mỗi nhóm mà bỏ số lượng, không có cách nào biết mỗi giá trị trung bình đại diện cho bao nhiêu đơn. Lưu `(sum, count)` cho phép gộp chính xác; `average` chỉ là giá trị suy ra từ trạng thái.

Ngay cả khi có trung bình và số lượng, **làm tròn trung bình nhóm trước khi nhân trọng số** có thể tạo sai số. Hãy gộp các tổng gốc rồi chia một lần ở cuối.

Một cách viết ngắn hơn với Stream là `Collectors.teeing`:

~~~java
// Minh họa cho dữ liệu nhỏ, số lượng và tổng vừa phạm vi long:
record SumCount(long sum, long count) {}

SumCount summary = cleanOrders.stream()
        .filter(o -> !o.canceled())
        .collect(Collectors.teeing(
                Collectors.summingLong(Order::amountDong),
                Collectors.counting(),
                SumCount::new));
~~~

Ví dụ này chỉ mô tả cách thu song song hai thống kê; `summingLong` có thể **tràn long** nếu tổng quá lớn. Với dữ liệu tài chính hoặc khối lượng lớn, dùng kiểu có miền giá trị phù hợp như `BigInteger`, và giữ nguyên kiểm tra bất biến. Chỉ thực hiện phép chia sau khi có đủ `sum` và `count`.

## 6. Những lỗi làm trung bình sai dù phép chia đúng

### 6.1. Không cùng tập bản ghi cho tử số và mẫu số

Ví dụ lấy tổng đơn **không hủy** nhưng đếm tất cả đơn kể cả đã hủy:

~~~java
long wrongCount = orders.size();
// Trong khi sum được tính sau filter(o -> !o.canceled()).
~~~

Nếu giữ DH06 trong `N`, tổng vẫn là 1600000 nhưng `N = 6` và trung bình khoảng 266666,67. Đây là lỗi **ngữ nghĩa dữ liệu**. Cùng một predicate tư cách phải được áp dụng trước **cả phép cộng và phép đếm**.

### 6.2. Khử trùng lặp và join nhân bản

Nếu DH02 bị gửi lại một lần với cùng giá trị 300000, tổng HCM thành 900000 và số lượng thành 4 nếu đếm cả hai. Trung bình HCM sẽ thành **225000**, khác 200000. Bản sao làm thay đổi mẫu số lẫn tử số.

Với một phép join một-nhiều, một đơn có thể ghép với hai dòng lịch sử khu vực và bị tính hai lần sau `groupBy`. Trước khi tính trung bình theo đơn, phải bảo đảm **mỗi đơn đủ điều kiện chỉ đóng góp đúng một cặp (amount, 1)**. Nếu bảng tham chiếu có nhiều phiên bản, hãy join theo thời điểm hiệu lực hoặc phiên bản đã chốt rồi kiểm tra số lượng.

### 6.3. Chia trước khi gộp, làm tròn quá sớm

Ví dụ một nhóm có 3 giá trị `100000`, `100000` và `100001` đồng. Tổng `S = 300001`, `N = 3`; trung bình thực là `100000,333...`, hiển thị hai chữ số là **100000,33**. Nếu tính trung bình từng phần rồi làm tròn, sau đó mới ghép các trung bình bằng nhau, có thể mất phần lẻ cần thiết.

Khi tính bằng số nguyên, `sum / count` trong Java (nếu cả hai là kiểu nguyên) là phép **chia nguyên** và cắt phần thập phân. Hãy dùng `BigDecimal` hoặc kiểu tính phù hợp khi cần kết quả chính xác hơn số nguyên.

### 6.4. Tràn số và độ chính xác dấu phẩy động

`long` có thể tràn khi cộng đủ nhiều số; `double` có thể tạo sai số biểu diễn do nhiều số thập phân không thể lưu chính xác trong nhị phân. Với số tiền, dùng đơn vị nhỏ nhất dưới dạng số nguyên có kiểm tra tràn hoặc `BigDecimal/BigInteger`. Với dữ liệu cảm biến hoặc thống kê khoa học chấp nhận sai số, có thể dùng `double` nhưng cần công bố độ chính xác và, khi xử lý phân tán, chính sách sai số được chấp nhận.

### 6.5. Nhầm trung bình đơn giản và trung bình có trọng số

Một số đại lượng đã là **tỷ lệ trên tập mẫu**: tỷ lệ giao đúng hạn, tỷ lệ lỗi, tỷ lệ chuyển đổi. Khi gộp khu vực, phải cộng **tử số và mẫu số của từng tỷ lệ** trước, không lấy trung bình các tỷ lệ vùng. Tương tự, “thời gian xử lý trung bình của tất cả yêu cầu” không phải trung bình đơn giản của các trung bình theo đội nếu số yêu cầu mỗi đội khác nhau.

### 6.6. Không xác định rõ cách xử lý giá trị âm và dữ liệu điều chỉnh

Một dòng hoàn tiền có thể mang `amountDong < 0` trong sổ giao dịch. Nếu bài toán là giá trị đơn hàng gốc thì dòng hoàn tiền có thể là **một loại sự kiện khác** và cần liên kết về đơn; nếu bài toán là giá trị giao dịch thuần (*net amount*) thì số âm có thể hợp lệ. Ví dụ Java ở trên từ chối số âm theo **hợp đồng giá trị đơn không âm**, không phải một quy tắc có thể áp cho mọi chỉ số.

## 7. Từ Collections tới batch, streaming và xử lý phân tán

### 7.1. Batch: chia lô rồi gộp trạng thái

Với batch hữu hạn, có thể đọc các phần dữ liệu, tạo `(S_g, N_g)` cho từng khu vực rồi gộp theo cùng khóa. Khi dùng snapshot cố định và phép tính chính xác, thay kích thước batch **không làm đổi kết quả**.

Ví dụ nhóm HCM được chia làm hai batch:

- Batch A: `100000, 300000` → `(400000, 2)`.
- Batch B: `200000` → `(200000, 1)`.
- Gộp: `(400000, 2) ⊕ (200000, 1) = (600000, 3)` → **200000**.

Nếu mỗi batch tự chia rồi chỉ lấy trung bình hai batch, ta có `200000` và `200000` nên tình cờ giống kết quả thật; điều đó **không chứng minh cách tính đúng**. Đổi số liệu hoặc kích thước batch sẽ lộ sai lệch. Hãy gộp trạng thái `(S, N)` ở mọi trường hợp.

### 7.2. Streaming: cập nhật và rút lại đóng góp

Trong streaming, trạng thái tổng hợp theo `(region, window)` có thể lưu `sum` và `count`. Mỗi event hợp lệ làm tăng tổng và số lượng **một lần**; phải liên kết state với checkpoint/offset để sau khi restart không cộng lại cùng event. Nếu engine cho phép nhận sự kiện nhiều lần, cần dedup theo `eventId` hoặc dùng cơ chế exactly-once trong phạm vi nguồn, state và sink được hỗ trợ.

Nếu đơn DH02 đã ghi nhận 300000 nhưng một bản sửa đổi hợp lệ đổi thành **360000**, không được cộng thêm toàn bộ 360000 như một đơn mới. Với chỉ số theo **trạng thái hiện hành của đơn**, cần thực hiện điều chỉnh:

\[
(S,N)\longrightarrow(S-300000+360000,\ N)
\]

Nếu đơn bị hủy và chính sách loại đơn hủy khỏi trung bình, cần **rút lại** đóng góp cũ: `S -= 300000` và `N -= 1` (hoặc theo giá trị mới được công nhận tùy quy tắc trạng thái). Nếu đơn chuyển khu vực từ HCM sang HN, cần trừ đóng góp ở nhóm HCM và cộng vào nhóm HN, giữ tổng toàn hệ thống nhất quán.

Ở **cửa sổ theo event time**, sự kiện đến muộn có thể sửa `sum/count` của một cửa sổ cũ. Watermark và quy tắc chấp nhận sự kiện muộn quyết định lúc nào công bố kết quả tạm/chốt, nhưng không thay thế khóa dedup và chính sách cập nhật. Đầu ra được công bố cần hỗ trợ cập nhật/upsert hoặc phát bản điều chỉnh theo hợp đồng.

### 7.3. Phân tán: phép gộp chịu được thay đổi thứ tự

Trong xử lý phân tán, mỗi worker có thể tính một phần `(S, N)` rồi gửi kết quả cho bộ gộp theo khu vực. Với số nguyên hoặc `BigInteger`, phép cộng **đúng và có tính kết hợp**, nên đổi thứ tự merge không đổi S và N. Tuy nhiên phải bảo đảm **mỗi bản ghi thuộc đúng một phần nguồn** hoặc có bước khử trùng; tính kết hợp không bảo vệ khỏi đầu vào bị nhân bản.

Nếu một partition tính `sum=1000000,count=2` và partition khác tính `sum=600000,count=3`, tổng toàn hệ thống là `(1600000,5)` và trung bình 320000. Khi dùng `double`, thứ tự cộng khác nhau có thể tạo khác biệt số học nhỏ; với tiền hãy ưu tiên số học chính xác và chỉ làm tròn sau gộp.

**Backpressure:** nếu downstream xử lý chậm, cần giới hạn bản ghi chưa xác nhận và duy trì trạng thái/checkpoint nhất quán. Một lỗi ở sink sau khi tăng `sum/count` nhưng trước khi cam kết offset có thể dẫn đến cộng lại khi replay; hệ thống phải khôi phục cả state và vị trí nguồn theo cùng checkpoint hoặc xử lý bù/dedup. Không được nâng tiến độ đọc qua một batch lỗi rồi bỏ âm thầm các đóng góp bị thiếu.

## 8. Kiểm chứng tổng, số lượng và trung bình

Một bộ kiểm thử tốt không dừng ở việc xác minh kết quả chia. Cần kiểm tra cả tập dữ liệu hợp lệ, đếm trùng, trạng thái trung gian và điều kiện gộp.

### 8.1. Bảng ca kiểm thử

| Tình huống | Kỳ vọng |
| --- | --- |
| Ba đơn HCM và hai đơn HN như ví dụ | HCM: `(600000,3)`, HN: `(1000000,2)`, toàn bộ: `(1600000,5)` |
| Có bản sao của DH02 | Không tăng S hoặc N sau dedup |
| Đơn hủy | Không đóng góp vào S và N |
| Đơn hợp lệ với amount = 0 | **N tăng 1**, S không đổi |
| Thiếu/null/sai kiểu số tiền | Quarantine/reject theo hợp đồng, không tự đổi 0 |
| Nhóm DN không có đơn | `(0,0)` nếu hiển thị; trung bình **không xác định** |
| Chia dữ liệu thành nhiều batch | Kết quả sau merge bằng tính một lượt |
| Đảo thứ tự nguồn | Tổng và số lượng không đổi với dữ liệu hợp lệ |
| Bản sửa đổi tăng tiền, cùng orderId | Điều chỉnh S theo chênh lệch, N giữ nguyên |
| Một đơn chuyển vùng | Trừ đóng góp khỏi vùng cũ, cộng sang vùng mới |
| Retry sau crash | Không làm cộng đôi một event/order |
| Giá trị tiền lớn | Không tràn âm thầm; dùng kiểu hoặc cơ chế phát hiện tràn |
| Trung bình có phần lẻ | Chia với độ chính xác và làm tròn đã chốt ở cuối |
| Chạy phân tán với số partition khác | Kết quả cùng S/N; sai số hiển thị theo hợp đồng nếu dùng floating point |

### 8.2. Các bất biến cần đối soát

- `N_g >= 0` cho mỗi nhóm; số lượng biểu diễn đúng đơn vị quan sát đủ điều kiện.
- Tổng số lượng của các nhóm **không giao nhau và bao phủ đầy đủ** bằng tổng đơn đủ điều kiện: `sum_g N_g = N_eligible`.
- Tổng tiền các nhóm bằng tổng tiền trên toàn tập đủ điều kiện: `sum_g S_g = S_eligible`.
- Trung bình được suy từ **S/N** khi N dương; với N bằng 0 không xuất giá trị trung bình hợp lệ.
- Khi nhận lại cùng sự kiện/bản ghi, trạng thái đã cam kết không thay đổi nếu hợp đồng yêu cầu dedup.
- Khi có update/retraction, thay đổi của tổng và số lượng toàn hệ thống khớp với đóng góp cũ và mới.
- So sánh kết quả theo khóa nghiệp vụ và **cả S, N**, thay vì chỉ so trung bình được làm tròn. Hai cặp khác nhau như `(100,1)` và `(200,2)` đều có trung bình 100 nhưng không cùng khối lượng dữ liệu.

### 8.3. Kiểm thử Java minh họa

~~~java
// Đặt trong phương thức kiểm thử với các record/classes ở phần 5.
var result = MeanFromSumCount.summarize(cleanOrders);

if (!result.get("HCM").sumDong().equals(
        java.math.BigInteger.valueOf(600000))) {
    throw new AssertionError("Wrong HCM sum");
}
if (result.get("HCM").count() != 3L) {
    throw new AssertionError("Wrong HCM count");
}

var all = result.values().stream().reduce(
        new MeanFromSumCount.Totals(java.math.BigInteger.ZERO, 0L),
        MeanFromSumCount.Totals::merge);
if (all.count() != 5L || !all.sumDong().equals(
        java.math.BigInteger.valueOf(1600000))) {
    throw new AssertionError("Wrong global totals");
}
if (!all.averageDong().orElseThrow().equals(
        new java.math.BigDecimal("320000.00"))) {
    throw new AssertionError("Wrong global average");
}
~~~

Đoạn trên cần được đặt trong phương thức có biến `cleanOrders` giống ví dụ chính. Trong dự án thực nên dùng JUnit và kiểm tra cả dữ liệu biên, duplicate, số 0, nhóm rỗng, trường hợp chia có phần lẻ và phục hồi sau lỗi. Các phép kiểm tra ở đây có mục đích minh họa **tiêu chí đúng** của phép tổng hợp, không phải chạy một vòng QA học thuật đầy đủ.

## 9. Mẫu hợp đồng đầu ra và điểm cần chốt

Một cấu trúc đầu ra có thể gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `region` | Khóa nhóm đã chuẩn hóa |
| `sum_amount_dong` | Tổng số tiền của các đơn đủ điều kiện |
| `eligible_order_count` | Số đơn đã đóng góp vào tổng |
| `average_amount_dong` | Số suy từ tổng/số lượng, nullable khi N = 0 |
| `source_snapshot`, `rule_version` | Dữ liệu và quy tắc được dùng để tạo chỉ số |
| `as_of` | Mốc thời gian của nguồn/trạng thái được chốt |
| `quality_status` | Tình trạng đối soát dữ liệu trước khi công bố |

Ví dụ biểu diễn theo YAML để trao đổi nội bộ (chỉ là mô hình minh họa):

~~~yaml
metric: average_order_amount_by_region
grain: one_current_order_per_order_id
group_by: [region]
source_snapshot: orders-2026-W47-close
eligible_when: "validated && !canceled"
value: amountDong
unit: "VND per order"
sum_field: sum_amount_dong
count_field: eligible_order_count
mean_formula: "sum_amount_dong / eligible_order_count"
rounding: "HALF_UP, 2 decimals, once after division"
zero_denominator: null
duplicate_policy: "dedup by orderId and authoritative revision"
correction_policy: "retract previous contribution, apply new"
rule_version: "avg-order-v1"
~~~

Trong thực tế, cần làm rõ trạng thái đơn nào là có thẩm quyền, mức độ đầy đủ nguồn, cách tính tiền khi có trả hàng/hoàn tiền và quyền truy cập dữ liệu lịch sử. Nếu thay công thức hoặc điều kiện lọc, nên ghi phiên bản luật và đánh giá việc backfill kết quả cũ.

## 10. Bài thực hành tự kiểm tra

Một nhóm A có 2 yêu cầu xử lý trong 10 và 20 phút; nhóm B có 3 yêu cầu trong 30, 40 và 50 phút. Chỉ tính các yêu cầu hoàn tất và không bị trùng.

**Câu hỏi 1.** Tính cặp (S,N) cho mỗi nhóm.

- A: `S_A = 10 + 20 = 30` phút, `N_A = 2`, trung bình **15 phút/yêu cầu**.
- B: `S_B = 30 + 40 + 50 = 120` phút, `N_B = 3`, trung bình **40 phút/yêu cầu**.

**Câu hỏi 2.** Trung bình trên cả hai nhóm là bao nhiêu?

\[
\overline{x}=\frac{30+120}{2+3}=30\ \text{phút/yêu cầu}
\]

Không dùng `(15 + 40)/2 = 27,5` phút vì nhóm A và B có số yêu cầu khác nhau.

**Câu hỏi 3.** Nếu một yêu cầu của nhóm B bị gửi lại hai lần do retry, có được tăng N thêm hai không? — **Không** nếu chỉ số theo yêu cầu duy nhất. Khử trùng theo khóa sự kiện/yêu cầu có thẩm quyền trước khi tổng hợp.

**Câu hỏi 4.** Một yêu cầu mới hoàn tất với thời gian 0 phút có được tính không? — **Có**, nếu 0 là dữ liệu hợp lệ theo định nghĩa đo thời gian; tăng N một, S không đổi.

**Câu hỏi 5.** Nhóm C không có yêu cầu hoàn tất, trung bình là 0 phút đúng không? — **Không**; số lượng bằng 0 nên trung bình không xác định, có thể hiển thị N/A.

**Câu hỏi 6.** Sau khi công bố, một yêu cầu nhóm B được đính chính thời gian từ 50 xuống 45 phút. Nếu chỉ số dựa trên trạng thái hiện hành, phải cập nhật thế nào? — `S_B` giảm 5, `N_B` giữ 3; kết quả mới của B là `115/3 = 38,333...` phút, hiển thị **38,33** nếu hợp đồng làm tròn hai chữ số. Cần lưu phiên bản/điều chỉnh theo chính sách công bố.

Khi thiết kế một bước **nhóm và tổng hợp**, hãy xác nhận rõ **cặp tổng–số lượng đang đo đúng tập bản ghi nào, cách xử lý bản sao/null/đơn hủy, điều kiện nhóm rỗng, thời điểm làm tròn và cách gộp trạng thái giữa các lô hoặc partition**. Giữ `(S,N)` đến ranh giới xuất kết quả giúp pipeline tính trung bình chính xác, kiểm chứng được, và tiếp tục xử lý an toàn trong batch, streaming hay hệ thống phân tán.
