# Phát hiện bất thường từ phân bố dữ liệu và giá trị tổng hợp

## 1. Vì sao dữ liệu hợp lệ từng dòng vẫn có thể tạo ra kết quả sai?

Trong module **DATA_PROCESSING**, chúng ta xây dựng pipeline **chuẩn hóa → lọc → biến đổi → join → gom nhóm → tổng hợp**, kết hợp Java Collections và Stream API. Một bản ghi có thể vượt qua mọi kiểm tra về kiểu dữ liệu và định dạng nhưng **tập dữ liệu sau xử lý** vẫn chứa bất thường: số đơn hàng tăng đột biến, một khu vực biến mất, doanh thu lệch quá xa mức bình thường, hoặc tỷ trọng trạng thái lỗi tăng mạnh.

Ví dụ một ngày có đúng 12 đơn hàng, bằng ngày đối chiếu. Tuy nhiên, tổng doanh thu tăng hơn sáu lần, nhóm `HCM` biến mất và xuất hiện nhóm `OTHER`. Nếu chỉ kiểm tra `amount >= 0` và mỗi dòng có đủ cột, pipeline có thể không phát hiện điều gì.

**Phát hiện bất thường từ phân bố và giá trị tổng hợp** là kiểm tra ở cấp tập dữ liệu, nhóm dữ liệu và cửa sổ thời gian. Các phép đo trả lời:

- **Số lượng và tính đầy đủ:** tổng số bản ghi có thay đổi bất ngờ không? Một nguồn hoặc nhóm có ngừng phát dữ liệu không?
- **Giá trị tổng hợp:** `sum`, `count`, `average`, `min/max`, số khóa phân biệt có lệch mức kỳ vọng không?
- **Hình dạng phân bố:** phần lớn giá trị có dịch chuyển hay chỉ vài điểm ngoại lệ? Tỷ trọng các nhóm có thay đổi không?
- **Chất lượng và nguồn gốc:** số giá trị `null`, trùng ID, khóa ngoài danh mục, bản ghi lỗi và tỷ lệ bị loại tăng ở giai đoạn nào?

**Mục tiêu:** nhận ra tín hiệu bất thường, đo mức độ, tìm nhóm hoặc bản ghi đóng góp vào sai lệch, lưu bằng chứng truy vết và lựa chọn cách phản ứng. Một cảnh báo thống kê **chưa chứng minh dữ liệu sai**: đợt khuyến mãi, ngày lễ, thay đổi hành vi khách hàng hoặc nâng cấp sản phẩm có thể tạo ra biến động hợp lệ.

## 2. Phân biệt bất thường từng bản ghi, bất thường tổng hợp và thay đổi phân bố

| Cấp kiểm tra | Ví dụ | Phép đo thường dùng |
| --- | --- | --- |
| **Record-level** | Doanh thu âm trong tập chỉ cho phép đơn bán; timestamp không hợp lệ | Ràng buộc kiểu, phạm vi, định dạng, khóa duy nhất |
| **Nhóm (group-level)** | Không còn đơn hàng ở `HCM`; nhóm `UNKNOWN` tăng | Đếm theo khóa, tổng theo khóa, tỷ trọng nhóm |
| **Tổng thể (dataset-level)** | Tổng tiền tăng 500% nhưng số dòng giữ nguyên | `count`, `sum`, `mean`, `median` |
| **Phân bố số** | Có vài giá trị tiền lớn bất thường; phân vị 95 tăng mạnh | Histogram, quantile, IQR, MAD, ngưỡng nghiệp vụ |
| **Phân bố phân loại** | Tỷ trọng trạng thái `FAILED` tăng; mã vùng mới xuất hiện | Tần suất, tỷ trọng, số khóa khác nhau, drift score |
| **Theo thời gian** | Khối lượng giờ 10:00 giảm so với các ngày tương đương | Cửa sổ thời gian, baseline theo mùa vụ, độ trễ dữ liệu |
| **Giữa các giai đoạn** | Sau join mất 30% đơn hàng | Đối soát số dòng, tổng tiền, số bản ghi unmatched trước/sau join |

Ba kiểu bất thường quan trọng:

1. **Outlier:** một hoặc một vài giá trị khác xa phần còn lại, ví dụ đơn `10_000` khi đơn thường quanh `100–200`.
2. **Shift/drift:** toàn bộ phân bố thay đổi, ví dụ trung vị thời gian xử lý từ 100 ms lên 500 ms hoặc tỷ trọng `HN` từ 33% lên 50%.
3. **Missing segment:** một phân khúc, partition, loại giao dịch hoặc khoảng thời gian không còn dữ liệu dù tổng số dòng có thể bình thường.

Một chỉ số đơn lẻ hiếm khi đủ: **trung bình** rất nhạy với điểm ngoại lệ, trong khi **trung vị** bền hơn; **tổng tiền** có thể tăng vì số đơn tăng hoặc vì số tiền mỗi đơn tăng. Nên kết hợp nhiều phép đo để phân biệt nguyên nhân.

## 3. Bộ số liệu đối chiếu: tổng tăng nhưng trung vị giảm

Giả sử mỗi dòng là một đơn hàng hợp lệ, có `id`, `region` và `amountVnd`. Đơn vị tiền trong ví dụ là VND nguyên để tránh sai số dấu phẩy động.

**Ngày chuẩn (baseline):**

| Khu vực | Số đơn | Giá trị các đơn (VND) | Tổng (VND) |
| --- | ---: | --- | ---: |
| HN | 4 | 90, 100, 110, 120 | 420 |
| HCM | 4 | 190, 200, 210, 220 | 820 |
| DN | 4 | 130, 140, 150, 160 | 580 |
| **Toàn bộ** | **12** | | **1.820** |

**Ngày cần giám sát:**

| Khu vực | Số đơn | Giá trị các đơn (VND) | Tổng (VND) |
| --- | ---: | --- | ---: |
| HN | 6 | 100, 110, 120, 90, 115, 105 | 640 |
| HCM | 0 | Không có | 0 |
| DN | 4 | 140, 145, 155, 150 | 590 |
| OTHER | 2 | 130, 10.000 | 10.130 |
| **Toàn bộ** | **12** | | **11.360** |

Các tín hiệu nhìn thấy ngay:

- Số dòng **12 → 12**, nên kiểm tra tổng số dòng đơn thuần sẽ bỏ sót vấn đề.
- Tổng tiền **1.820 → 11.360**, tăng khoảng **524,2%**.
- Trung vị tiền đơn **145 → 125**: phần lớn đơn vẫn ở cỡ giá trị bình thường, trong khi một đơn `10.000` làm tổng và trung bình tăng mạnh.
- `HCM` từ **4/12 = 33,3%** xuống **0%**; `OTHER` từ **0%** lên **2/12 = 16,7%**.

Với dữ liệu thực, muốn kết luận phải kiểm tra `10.000` là giao dịch lớn hợp lệ hay lỗi đơn vị, và `OTHER` xuất hiện vì mở rộng vùng kinh doanh hay lỗi chuẩn hóa/tra cứu. Bảng có ít bản ghi chỉ nhằm minh họa phép đo; baseline sản xuất phải đủ lịch sử và được phân tầng phù hợp.

## 4. Các chỉ số thống kê cần tính đúng

### 4.1. Số dòng, tổng tiền và trung bình

Với `n` phần tử có giá trị `x_i`:

\[
\mathrm{count}=n,\qquad
\mathrm{sum}=\sum_{i=1}^{n}x_i,\qquad
\mathrm{mean}=\frac{\mathrm{sum}}{n}\quad(n>0)
\]

Tỷ lệ thay đổi khi baseline khác 0:

\[
\mathrm{change\%}
=100\times\left(\frac{\mathrm{current}}{\mathrm{baseline}}-1\right)
\]

Nếu baseline bằng 0 thì tỷ lệ này **không xác định**. Không nên tự thay bằng 100%: hãy dùng cờ riêng như `NEW_NONZERO_VALUE` hoặc ngưỡng tuyệt đối. Khi số lượng thay đổi mạnh, nên so sánh thêm **giá trị trung bình trên một bản ghi** và **giá trị tổng theo nhóm** để phân biệt tăng lưu lượng với tăng giá trị.

### 4.2. Trung vị, phân vị và IQR

**Median (trung vị)** là giá trị nằm ở giữa dữ liệu đã sắp xếp, ít bị một outlier kéo lệch hơn mean. **Quantile (phân vị)** như p50, p90, p95, p99 giúp theo dõi đuôi phân bố, đặc biệt với độ trễ và giá trị tiền.

Một phương pháp phát hiện ngoại lệ đơn giản dựa trên **khoảng tứ phân vị (IQR)**:

\[
\mathrm{IQR}=Q_3-Q_1
\]
\[
\mathrm{lowerFence}=Q_1-1.5\,\mathrm{IQR},\qquad
\mathrm{upperFence}=Q_3+1.5\,\mathrm{IQR}
\]

Với baseline ở mục 3, khi chia 12 giá trị đã sắp xếp thành hai nửa bằng nhau rồi lấy trung vị từng nửa (quy ước Tukey's hinges dạng này):

- Nửa dưới: `90,100,110,120,130,140` → `Q1 = 115`.
- Nửa trên: `150,160,190,200,210,220` → `Q3 = 195`.
- `IQR = 80`, nên `upperFence = 315`.
- Đơn `10.000` vượt ngưỡng 315 rất xa.

**Quy ước phân vị khác nhau** (nội suy tuyến tính, nearest rank, Tukey hinges...) có thể cho con số Q1/Q3 khác nhau. Khi xây dashboard hoặc so kết quả giữa Java, SQL và Spark, phải thống nhất quy ước và độ chính xác của phép phân vị.

IQR chỉ là **quy tắc sàng lọc**, không phải bằng chứng gian lận hoặc sai dữ liệu. Với phân bố có đuôi dài tự nhiên, biến đổi log hoặc phân ngưỡng theo phân khúc có thể hợp lý hơn. Với tập ít quan sát hoặc gần như tất cả giá trị bằng nhau, IQR có thể bằng 0 và tạo nhiều cảnh báo giả.

### 4.3. Tỷ trọng nhóm và độ lệch điểm phần trăm

Với `count_k` là số bản ghi của nhóm `k`:

\[
\mathrm{share}(k)=\frac{\mathrm{count}_k}{\mathrm{count}_{all}}\quad
(\mathrm{count}_{all}>0)
\]

Khi so sánh tỷ trọng, cần phân biệt **điểm phần trăm (percentage points, pp)** và **tỷ lệ tăng tương đối**. Ví dụ `HN` từ 33,3% lên 50,0% là **+16,7 pp**; tăng tương đối khoảng 50% so với tỷ trọng cũ. Không được gọi 16,7 pp là tăng 16,7% theo nghĩa tương đối.

Phải xét **hợp nhất khóa** giữa hai thời kỳ; nếu chỉ duyệt khóa xuất hiện trong kỳ hiện tại, ta sẽ bỏ sót nhóm **biến mất hoàn toàn** như `HCM`.

### 4.4. Bất thường từ dữ liệu thiếu, trùng và nhóm lạ

Ngoài các phép tổng hợp nghiệp vụ, còn nên theo dõi:

- `nullRate(field) = missingCount / totalCount` cho từng trường bắt buộc.
- `invalidRate = rejectedCount / inputCount`, trong đó phải định nghĩa rõ bản ghi lỗi gồm những trường hợp nào.
- `duplicateRate` theo khóa **đúng với nghiệp vụ**; một `orderId` có nhiều cập nhật hợp lệ không nhất thiết là trùng.
- `distinctKeyCount`, số nhóm mới, nhóm đã biến mất, nhóm `UNKNOWN` và độ lệch tỷ trọng.
- Mức tăng/giảm `sum` **trước và sau** lọc, join, deduplicate, aggregation.

Tránh lấp giá trị `null` bằng 0 hoặc `UNKNOWN` rồi chỉ theo dõi kết quả đã làm sạch: cần **đếm dữ liệu gốc bị thiếu** trước bước thay thế để không mất tín hiệu chất lượng.

## 5. Ví dụ Java 11 hoàn chỉnh: phân bố nhóm, tổng tiền và điểm ngoại lệ

Ví dụ sau dùng **Java 11+**, chạy với JDK thuần. Nó tạo hai tập đơn hàng, chuẩn hóa khóa vùng, tính `count` và `sum` bằng Stream API, dùng baseline để tính IQR rồi phát cảnh báo khi tỷ trọng nhóm lệch ít nhất **15 điểm phần trăm** hoặc số tiền vượt ngưỡng.

Có thể lưu mã thành `DistributionAnomalyDemo.java` để thử độc lập. Các giá trị ngưỡng chỉ dùng để minh họa; ứng dụng thực tế cần hiệu chỉnh theo lịch sử và tác động nghiệp vụ.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class DistributionAnomalyDemo {
    static final class Order {
        final String id;
        final String region;
        final long amountVnd;

        Order(String id, String region, long amountVnd) {
            this.id = id;
            this.region = region;
            this.amountVnd = amountVnd;
        }
    }

    private static Order parse(String csv) {
        String[] fields = csv.split(",", -1);
        if (fields.length != 3
                || fields[0].trim().isEmpty()
                || fields[1].trim().isEmpty()) {
            throw new IllegalArgumentException("Dòng không hợp lệ: " + csv);
        }
        long amount = Long.parseLong(fields[2].trim());
        if (amount < 0) {
            throw new IllegalArgumentException(
                    "Ví dụ này không cho phép số tiền âm: " + csv);
        }
        return new Order(
                fields[0].trim(),
                fields[1].trim().toUpperCase(Locale.ROOT),
                amount);
    }

    private static List<Order> load(String... lines) {
        return Arrays.stream(lines)
                .map(DistributionAnomalyDemo::parse)
                .collect(Collectors.toList());
    }

    private static Map<String, Long> counts(List<Order> orders) {
        return orders.stream().collect(Collectors.groupingBy(
                o -> o.region,
                TreeMap::new,
                Collectors.counting()));
    }

    private static Map<String, Long> sums(List<Order> orders) {
        return orders.stream().collect(Collectors.groupingBy(
                o -> o.region,
                TreeMap::new,
                Collectors.reducing(
                        0L, o -> o.amountVnd, Math::addExact)));
    }

    private static long total(List<Order> orders) {
        return orders.stream()
                .map(o -> o.amountVnd)
                .reduce(0L, Math::addExact);
    }

    // Trung vị của đoạn [from, to) trên danh sách đã sắp xếp.
    private static double medianOfSorted(
            List<Long> sorted, int from, int to) {
        int size = to - from;
        if (size <= 0) {
            throw new IllegalArgumentException("Không có dữ liệu");
        }
        int mid = from + size / 2;
        if (size % 2 == 1) {
            return sorted.get(mid);
        }
        // Chia đôi trước khi cộng để tránh tràn phép cộng long.
        return sorted.get(mid - 1) / 2.0 + sorted.get(mid) / 2.0;
    }

    private static List<Long> sortedAmounts(List<Order> orders) {
        return orders.stream()
                .map(o -> o.amountVnd)
                .sorted()
                .collect(Collectors.toList());
    }

    public static void main(String[] args) {
        List<Order> baseline = load(
                "B01,HN,90", "B02,HN,100", "B03,HN,110", "B04,HN,120",
                "B05,HCM,190", "B06,HCM,200", "B07,HCM,210", "B08,HCM,220",
                "B09,DN,130", "B10,DN,140", "B11,DN,150", "B12,DN,160");

        List<Order> current = load(
                "C01,HN,100", "C02,HN,110", "C03,HN,120",
                "C04,HN,90", "C05,HN,115", "C06,HN,105",
                "C07,DN,140", "C08,DN,145", "C09,DN,155", "C10,DN,150",
                "C11,OTHER,130", "C12,OTHER,10000");

        Map<String, Long> oldCounts = counts(baseline);
        Map<String, Long> newCounts = counts(current);
        Map<String, Long> newSums = sums(current);

        long oldTotal = total(baseline);
        long newTotal = total(current);
        System.out.println("Baseline count = " + baseline.size());
        System.out.println("Current  count = " + current.size());
        System.out.println("Baseline total = " + oldTotal); // 1820
        System.out.println("Current  total = " + newTotal); // 11360
        System.out.println("Current sum by region = " + newSums);

        if (oldTotal != 0) {
            double changePercent =
                    100.0 * ((double) newTotal / oldTotal - 1.0);
            System.out.printf(Locale.ROOT,
                    "Total change = %+.1f%%%n", changePercent);
        } else {
            System.out.println("Total change = undefined (baseline 0)");
        }

        // Kiểm tra các khóa của CẢ HAI kỳ để thấy nhóm biến mất.
        Set<String> keys = new TreeSet<>(oldCounts.keySet());
        keys.addAll(newCounts.keySet());
        for (String region : keys) {
            double oldShare = 100.0
                    * oldCounts.getOrDefault(region, 0L) / baseline.size();
            double newShare = 100.0
                    * newCounts.getOrDefault(region, 0L) / current.size();
            double changePp = newShare - oldShare;

            if (Math.abs(changePp) >= 15.0) {
                System.out.printf(Locale.ROOT,
                        "SHARE_ALERT region=%s old=%.1f%% new=%.1f%% delta=%+.1f pp%n",
                        region, oldShare, newShare, changePp);
            }
        }

        List<Long> oldAmounts = sortedAmounts(baseline);
        List<Long> newAmounts = sortedAmounts(current);
        int n = oldAmounts.size();

        double q1 = medianOfSorted(oldAmounts, 0, n / 2);
        double q3 = medianOfSorted(oldAmounts, (n + 1) / 2, n);
        double upperFence = q3 + 1.5 * (q3 - q1);

        System.out.println("Baseline median = "
                + medianOfSorted(oldAmounts, 0, n));          // 145.0
        System.out.println("Current median = "
                + medianOfSorted(newAmounts, 0, newAmounts.size())); // 125.0
        System.out.println("Baseline IQR upper fence = " + upperFence); // 315

        List<String> flaggedIds = current.stream()
                .filter(o -> o.amountVnd > upperFence)
                .map(o -> o.id)
                .collect(Collectors.toList());
        System.out.println("High-value outlier IDs = " + flaggedIds); // [C12]
    }
}
```

### Kết quả cốt lõi cần kiểm chứng

```text
Baseline count = 12
Current  count = 12
Baseline total = 1820
Current  total = 11360
Current sum by region = {DN=590, HN=640, OTHER=10130}
Total change = +524.2%
SHARE_ALERT region=HCM old=33.3% new=0.0% delta=-33.3 pp
SHARE_ALERT region=HN old=33.3% new=50.0% delta=+16.7 pp
SHARE_ALERT region=OTHER old=0.0% new=16.7% delta=+16.7 pp
Baseline median = 145.0
Current median = 125.0
Baseline IQR upper fence = 315.0
High-value outlier IDs = [C12]
```

**Đọc kết quả:** cảnh báo tổng thể tăng mạnh, cảnh báo nhóm `HCM` mất dữ liệu, nhóm `OTHER` mới xuất hiện và bản ghi `C12` có giá trị cực lớn. Các tín hiệu hỗ trợ nhau và chỉ đến những nơi cần kiểm tra nguồn gốc, thay vì chỉ báo “tổng tiền lớn”.

### Giới hạn của ví dụ

- Dataset mẫu chỉ có 12 dòng mỗi kỳ. Trong vận hành, chưa đủ để đánh giá biến động ngẫu nhiên, mùa vụ hoặc kiểm định thống kê.
- Hàm `parse` minh họa CSV đơn giản, không xử lý trường có dấu phẩy nằm trong cặp dấu nháy; hệ thực tế cần parser và schema phù hợp.
- Chương trình **ném lỗi** khi gặp dữ liệu không hợp lệ; pipeline thực tế có thể phải đếm, cách ly và truy vết bản ghi lỗi thay vì dừng toàn bộ.
- Ngưỡng `15 pp` và `1.5 × IQR` là ví dụ, không được dùng nguyên xi như SLA cho mọi trường dữ liệu.
- Mã tính giá trị phân vị bằng cách **sắp xếp toàn bộ dữ liệu**, cần `O(n log n)` thời gian và giữ dữ liệu trong bộ nhớ; với dữ liệu lớn nên xem phép tổng hợp phân tán hoặc thuật toán ước lượng phân vị.

## 6. So sánh phân bố số: histogram, quantile và chỉ số drift

### 6.1. Histogram và tỷ trọng từng khoảng

Chia giá trị tiền thành các khoảng có ý nghĩa nghiệp vụ, ví dụ:

| Khoảng giá trị | Baseline (12 đơn) | Current (12 đơn) |
| --- | ---: | ---: |
| Dưới 100 | 1 | 1 |
| Từ 100 đến dưới 200 | 8 | 10 |
| Từ 200 đến dưới 500 | 3 | 0 |
| Từ 500 trở lên | 0 | 1 |

Từ histogram, ta thấy một phần phân bố dịch sang khoảng thấp hơn, trong khi có một điểm cực lớn. Nếu chỉ so sánh tổng thì sẽ không biết phân bố thay đổi theo hai hướng này.

**Quy tắc quan trọng:** các khoảng histogram phải có **cùng ranh giới** ở baseline và current. Nếu để mỗi kỳ tự tạo khoảng theo min/max riêng, so sánh phần trăm giữa các cột sẽ mất ý nghĩa. Khoảng nên được thiết kế theo đơn vị và quy tắc nghiệp vụ.

### 6.2. Chỉ số PSI và các phép đo khác

**Population Stability Index (PSI)** thường được dùng để theo dõi sự thay đổi tỷ trọng của phân bố đã chia thành các bin. Với `p_i` là tỷ lệ tham chiếu và `q_i` là tỷ lệ hiện tại ở bin `i`:

\[
\mathrm{PSI}=\sum_i (q_i-p_i)\ln\left(\frac{q_i}{p_i}\right)
\]

PSI **không xác định** nếu có tỷ lệ bin bằng 0 mà không có xử lý phù hợp. Có thể dùng làm trơn (smoothing) với quy ước được ghi rõ, gộp các bin quá hiếm và đặt ngưỡng bằng dữ liệu lịch sử thực tế. Không có một ngưỡng PSI chung chính xác cho mọi tập dữ liệu. Với 12 quan sát như ví dụ, các bin 0 rất thường gặp nên PSI không phải cảnh báo đáng tin cậy.

Những phép đo có thể bổ sung:

- **Chênh lệch phân vị** `p50/p90/p95/p99`, đặc biệt cho thời gian xử lý, kích thước bản ghi và số tiền.
- **Jensen–Shannon divergence** trên các tỷ trọng được chuẩn hóa, nếu cần một chỉ số so sánh phân bố có xử lý các bin phù hợp.
- **Kolmogorov–Smirnov (KS) statistic** cho hai mẫu phân bố số; cân nhắc đặc điểm mẫu, nhiều giá trị trùng và cách kiểm định.
- **Median Absolute Deviation (MAD)**: đo độ lệch tuyệt đối quanh median, thường ít bị outlier ảnh hưởng hơn độ lệch chuẩn.
- **Z-score** theo mean/standard deviation khi giả định thống kê phù hợp; với phân bố lệch mạnh và nhiều outlier, z-score có thể cảnh báo sai.

Không nên chọn công cụ chỉ vì một công thức tạo ra số đẹp. Một chỉ số drift cần được gắn với câu hỏi nghiệp vụ: *Nhóm nào thay đổi? Mức thay đổi có ảnh hưởng kết quả không? Có thể truy vết tới dữ liệu gốc không?*

## 7. Phát hiện bất thường theo cửa sổ và baseline lịch sử

So sánh hôm nay với **một ngày bất kỳ** thường tạo cảnh báo sai: chủ nhật khác thứ hai, giờ cao điểm khác nửa đêm, ngày khuyến mãi khác ngày thường.

Một thiết kế baseline thực tế có thể:

1. Đo số lượng, tổng tiền, median và phân bố theo **cửa sổ 5 phút, 1 giờ hoặc 1 ngày**, tùy SLA.
2. So sánh với **nhiều cửa sổ cùng giờ và cùng thứ trong tuần**, hoặc cùng loại chiến dịch.
3. Lưu `median`, vùng phân vị hoặc ngưỡng phù hợp của *metric theo cửa sổ* (ví dụ: tổng doanh thu mỗi giờ), thay vì áp dụng IQR của **tiền từng đơn** cho **tổng tiền của một giờ**.
4. Đặt ngưỡng tối thiểu về số lượng mẫu; nhóm có 1–2 sự kiện dễ tạo dao động tỷ lệ rất lớn.
5. Tách mức cảnh báo: `INFO` cho thay đổi nhỏ, `WARNING` cho lệch bền vững, `CRITICAL` cho vi phạm kiểm soát nghiệp vụ.

Ví dụ baseline 28 ngày gần nhất theo cùng khung giờ 10:00–11:00:

| Chỉ số theo giờ | Kỳ vọng lịch sử minh họa | Quan sát hôm nay | Diễn giải ban đầu |
| --- | ---: | ---: | --- |
| Số đơn hợp lệ | Khoảng 900–1.100 | 250 | Nghi vấn thiếu dữ liệu hoặc giảm lưu lượng thật |
| Tỷ lệ `UNKNOWN` | Thường dưới 2% | 17% | Nghi vấn lỗi mapping/schema |
| Tổng tiền | Khoảng 120–160 triệu | 180 triệu | Cần tách tăng số đơn, tăng giá trị và outlier |
| Tỷ lệ bản ghi đến muộn | Thường dưới 1% | 12% | Cần kiểm tra trễ mạng, queue, consumer lag |

Đây là bảng **giả định để giải thích cách đọc chỉ số**, không phải dữ liệu thực hay ngưỡng có thể áp dụng ngay. Nếu lịch sử có ngày lễ, giờ cao điểm hoặc đợt triển khai mới, phải phân nhóm và kiểm tra nguyên nhân trước khi kết luận.

### Event time, processing time và dữ liệu đến trễ

Trong streaming, dữ liệu tới sau có thể thuộc cửa sổ **event time** trước đó. Nếu cảnh báo khi cửa sổ mới nhận được một phần dữ liệu, hệ thống dễ báo “thiếu đơn” giả. Cần chỉ rõ:

- Thời gian nghiệp vụ của sự kiện là gì: `eventTime` hay thời gian hệ thống nhận?
- Bao lâu được phép đến trễ; có **watermark/grace** hay không?
- Khi nào cửa sổ được xem là đủ dữ liệu để so sánh?
- Nếu có cập nhật/correction sau đó, cảnh báo và kết quả được điều chỉnh thế nào?

Java Stream API có thể tổng hợp một danh sách hữu hạn trong bộ nhớ, nhưng **không tự cung cấp** checkpoint, watermark, quản lý state qua restart hay backpressure. Khi dùng Kafka Streams, Flink hoặc Spark Structured Streaming, phải cấu hình và kiểm chứng các yếu tố này theo công cụ; việc có engine streaming không tự giải quyết đúng chính sách nghiệp vụ.

## 8. Kiểm tra kết quả ở từng giai đoạn pipeline

Các bất thường thường phát sinh **sau phép biến đổi hoặc join**, không nhất thiết có sẵn ở nguồn. Nên đo **cả trước và sau** những bước có thể thay đổi số lượng hoặc giá trị:

```mermaid
flowchart LR
    A["Nguồn: count, tổng, null, distinct IDs"] --> B["Chuẩn hóa / Parse"]
    B --> C["Sau lọc: kept, rejected, tỷ lệ lỗi"]
    C --> D["Sau join: matched, unmatched, nhân bản"]
    D --> E["Sau nhóm: share, sum, median"]
    E --> F["So baseline và ngưỡng"]
    F --> G["Cảnh báo + lineage + mẫu bản ghi"]
```

Ví dụ khi join `orders` với `customers`:

- **Inner join** có thể loại đơn hàng không tìm được customer, gây giảm `count` và `sum`.
- Nếu bảng khách hàng có **nhiều bản ghi cùng khóa**, một đơn có thể được nhân bản khi join, khiến tổng tăng gấp đôi mà không hề có đơn hàng mới.
- **Left join** giữ đơn hàng nhưng có thể sinh `null` ở trường bên phải; phải tách nhóm `UNMATCHED` hoặc đếm thiếu tham chiếu.
- Dữ liệu CDC có `INSERT`, `UPDATE`, `DELETE`: cộng mọi record như “đơn hàng mới” có thể khiến tổng sai. Cần mô hình trạng thái hiện hành hoặc delta đúng nghiệp vụ.

Hãy định nghĩa các **invariant** hoặc phương trình đối soát. Với bước lọc chia đầu vào thành hai nhóm không trùng nhau:

\[
\mathrm{inputCount}=\mathrm{keptCount}+\mathrm{rejectedCount}
\]

Với phép tổng tiền qua nhóm, nếu mọi bản ghi hợp lệ thuộc đúng một nhóm:

\[
\mathrm{sum(validInput)}=\sum_{k}\mathrm{sumByGroup}(k)
\]

Các phương trình chỉ đúng dưới **giả thiết đã nêu**. Nếu pipeline có loại trùng, tạo bản ghi mới, quy đổi tiền tệ hoặc cập nhật bù trừ, invariant phải phản ánh đúng phép biến đổi đó.

## 9. Bất thường không phải lúc nào cũng là lỗi: giảm cảnh báo giả

Hệ thống giám sát không nên coi mọi thay đổi là lỗi dữ liệu. Những tình huống hợp lệ gồm:

- Một khu vực tăng doanh số do chiến dịch khuyến mãi.
- Một loại sản phẩm mới xuất hiện và tạo khóa mới.
- Lưu lượng theo giờ thay đổi do ngày nghỉ, lễ, chiến dịch hoặc di chuyển người dùng.
- Hệ thống chuyển từ ghi một sự kiện mỗi đơn sang nhiều sự kiện cho mỗi thay đổi trạng thái.
- Định nghĩa metric hoặc schema thay đổi có chủ đích.

Cách giảm cảnh báo giả:

1. **Gắn metric với phân khúc:** theo vùng, loại nguồn, thiết bị, trạng thái nghiệp vụ; tránh baseline toàn hệ thống che lấp thay đổi cục bộ.
2. **Dùng nhiều lịch sử:** điều chỉnh theo mùa vụ; lưu lại sự kiện triển khai, chiến dịch và thay đổi schema.
3. **Yêu cầu bằng chứng:** một cửa sổ đơn lẻ lệch nhẹ có thể chỉ `WARNING`, trong khi nhiều cửa sổ liên tiếp bất thường mới nâng mức.
4. **Tách lỗi chất lượng chắc chắn khỏi cảnh báo thống kê:** schema hỏng hoặc thiếu khóa bắt buộc có thể là lỗi xác định; PSI cao chưa chắc sai.
5. **Theo dõi tỷ lệ cảnh báo sai và bị bỏ sót:** dùng dữ liệu đã được phân loại sau điều tra để điều chỉnh ngưỡng.
6. **Đặt ngưỡng theo chi phí nghiệp vụ:** nghi vấn doanh thu mất 30% có thể cần xử lý nhanh hơn biến động nhẹ của một nhóm rất nhỏ.

**Cẩn trọng với số lượng phép kiểm:** chạy hàng nghìn kiểm tra cho nhiều nhóm và phân vị sẽ luôn có một số nhóm dao động bất thường do ngẫu nhiên. Ưu tiên nhóm quan trọng, điều chỉnh mức báo theo quy mô mẫu và quan sát độ bền theo thời gian.

## 10. Lineage: từ cảnh báo quay lại nguyên nhân

Một cảnh báo hữu ích nên chỉ rõ **dữ liệu nào**, **qua những bước nào** và **được so với baseline nào**. Lineage ở đây là thông tin truy vết nguồn và phép biến đổi, không chỉ là “file nào được đọc”.

Ví dụ bản ghi sự kiện cảnh báo:

```json
{
  "checkId": "revenue-distribution-v2",
  "runId": "daily-2026-11-29",
  "windowStart": "2026-11-29T00:00:00Z",
  "windowEnd": "2026-11-30T00:00:00Z",
  "source": "orders/day=2026-11-29/",
  "transformVersion": "normalize-region-v3",
  "baselineVersion": "same-weekday-8-weeks-v1",
  "metric": "region-share",
  "groupKey": "HCM",
  "expectedShare": 0.3333,
  "observedShare": 0.0,
  "deltaPercentagePoints": -33.33,
  "severity": "WARNING",
  "sampleRecordIds": []
}
```

Thông tin trong JSON chỉ là **mẫu cấu trúc**, giá trị tỷ trọng lấy từ dữ liệu minh họa mục 3; tên đường dẫn, mã phiên bản và thời gian là ví dụ. Khi lưu thật, nên bổ sung:

- **Nguồn:** đường dẫn, phiên bản/snapshot file, batch ID, topic–partition–offset hoặc watermark theo công cụ.
- **Biến đổi:** phiên bản chương trình, cấu hình chuẩn hóa, quy tắc lọc, join, deduplication và quy tắc xử lý lỗi.
- **Đầu vào/đầu ra:** tổng số dòng, số hợp lệ/bị loại, checksum hay hash bản ghi khi phù hợp, tổng tiền trước/sau bước.
- **Baseline:** ngày/cửa sổ đối chiếu, phạm vi phân khúc, thuật toán phân vị, ngưỡng, phiên bản cấu hình.
- **Bằng chứng:** nhóm sai lệch, định danh bản ghi nghi vấn, top contributor, số bản ghi thiếu hoặc unmatched.
- **Hành động:** cảnh báo chuyển cho ai, đã chấp nhận thay đổi nghiệp vụ hay cần chạy lại pipeline.

Ví dụ phát hiện `HCM` biến mất: trước hết kiểm tra số dòng tại source; nếu source còn đủ, kiểm tra bước `normalizeRegion` và phép join danh mục vùng; nếu lỗi chỉ xuất hiện sau join, đối soát các ID unmatched. Cách này thu hẹp nơi phát sinh lỗi thay vì chạy lại toàn bộ hệ thống không có bằng chứng.

Lineage cũng phục vụ **replay** có kiểm soát. Khi khắc phục một rule bị lỗi, muốn tính lại cần biết đúng tập dữ liệu gốc, phiên bản logic và cách chống ghi trùng đầu ra. Nếu dữ liệu nguồn đã bị retention xóa hoặc không giữ snapshot, khả năng replay có thể bị giới hạn.

## 11. Thiết kế giám sát cho batch, streaming và phân tán

### Batch

Một batch hữu hạn có thể tính các metric đầu vào, kiểm tra sau mỗi bước và quyết định **pass / quarantine / fail batch** trước khi công bố kết quả. Có thể đối soát với batch hôm trước và các baseline lịch sử. Nếu file lớn hơn bộ nhớ, dùng tổng hợp theo khối hoặc engine phân tán; tránh buộc `collect()` tất cả bản ghi vào heap chỉ để tính vài thống kê.

### Streaming

Hệ thống phải xác định cửa sổ tính metric, cách cập nhật cảnh báo khi sự kiện đến trễ, giới hạn state, thời điểm xuất kết quả và cơ chế phục hồi checkpoint. Một thay đổi phân bố có thể phản ánh **consumer lag**, nghẽn nguồn, backpressure hoặc sự kiện thực sự đã đổi; đo đồng thời metric nghiệp vụ và metric vận hành để phân biệt.

### Xử lý phân tán

Các worker/partition có thể trả metric từng phần. **Count** và **sum** có thể gộp từ các phần khi phép cộng đúng và không đếm trùng; min/max cũng gộp được. **Median và quantile chính xác** thường cần phân phối hoặc sắp xếp dữ liệu nhiều hơn; có thể dùng cấu trúc ước lượng như t-digest/KLL hoặc hàm phân vị gần đúng của engine, đồng thời ghi lại mức sai số.

Một phép thống kê gần đúng **không được báo như kết quả chính xác tuyệt đối**. Nếu dùng approximate distinct count hoặc approximate quantile, cần lưu phương pháp, tham số và chấp nhận sai số theo nghiệp vụ.

Với hệ thống distributed có retry, phải tránh cộng metric hai lần nếu một partition/task chạy lại. Nên gắn metric với run ID, partition ID, attempt hoặc commit đã được xác nhận theo cơ chế engine. Đảm bảo exactly-once đối với đầu ra hoặc cảnh báo bên ngoài phải được thiết kế riêng theo nguồn và đích.

## 12. Tiêu chí cảnh báo và hành động vận hành

Một hệ thống cảnh báo nên tách **phát hiện**, **đánh giá mức độ** và **xử lý**:

| Phát hiện | Cần xem thêm | Hành động có thể áp dụng |
| --- | --- | --- |
| Nhóm `HCM` đột ngột bằng 0 | Dữ liệu gốc, mapping mã vùng, lỗi join, độ trễ | Kiểm tra nguồn hoặc dừng publish báo cáo nếu không đủ dữ liệu |
| Một giao dịch `10.000` vượt IQR | ID giao dịch, loại sản phẩm, đơn vị tiền tệ | Kiểm tra nghiệp vụ, cách ly nếu chắc chắn sai |
| Tổng tăng 524% nhưng count không đổi | Mean/median, outlier, phân bố nhóm | Phân rã tổng theo nhóm và top contributor |
| Tỷ lệ bản ghi bị loại tăng | Schema/version, field thiếu, chính sách parse | Ghi lỗi có ngữ cảnh, kiểm tra producer hoặc rule |
| Các metric sụt trong cửa sổ gần nhất | Event time, lag, watermark, source health | Chờ đủ dữ liệu hoặc cảnh báo chậm nguồn theo SLA |
| Tổng sau join khác tổng trước join | Tỷ lệ unmatched, khóa lặp, cardinality | Kiểm tra quy tắc join và cấu trúc dữ liệu tham chiếu |

**Tuyệt đối tránh tự động xóa mọi outlier** hoặc âm thầm làm tròn/truncate chỉ để cảnh báo biến mất. Điều đó có thể khiến dữ liệu tài chính hoặc các chỉ số nghiệp vụ bị thay đổi mà không truy vết được. Quy tắc sửa lỗi cần được kiểm chứng bằng nguồn gốc và hợp đồng dữ liệu.

## 13. Kiểm chứng bộ phát hiện và bài tập áp dụng

Với một bộ dữ liệu có thể lặp lại, cần xác minh ít nhất:

1. **Không có bất thường:** hai kỳ giống nhau → không cảnh báo thay đổi; các invariant tổng hợp giữ nguyên.
2. **Một outlier lớn:** chỉ một giá trị tăng mạnh → `sum/mean` tăng, `median` có thể ít thay đổi, ID vượt IQR được ghi nhận.
3. **Một nhóm mất hoàn toàn:** `HCM` biến mất → phát hiện dù vòng lặp chỉ nhìn các khóa current sẽ bỏ sót; dùng tập hợp khóa của cả hai kỳ.
4. **Tỷ trọng nhóm thay đổi nhưng tổng count không đổi:** cảnh báo share shift không bị check tổng số dòng che khuất.
5. **Baseline rỗng hoặc bằng 0:** không chia cho 0; đưa trạng thái `INSUFFICIENT_BASELINE` hoặc `NEW_NONZERO_VALUE`.
6. **Dữ liệu sai và thiếu:** bản ghi malformed, `null`, ID trùng hoặc join không có cặp; có đếm reject/unmatched thay vì âm thầm làm mất dữ liệu.
7. **Dữ liệu đến trễ:** kiểm chứng cùng một cửa sổ theo event time trước/sau watermark hoặc grace.
8. **Chạy lại và retry:** kết quả cuối không bị đếm trùng do retry task hoặc ghi lặp.
9. **Đổi cấu hình baseline:** lưu `baselineVersion` và kiểm tra cảnh báo thay đổi đúng với phiên bản quy tắc.

**Bài tập mở rộng:** thêm trường `paymentStatus` vào ví dụ Java, tính tỷ trọng `FAILED` theo khu vực rồi phát cảnh báo khi nhóm nào đó tăng quá 10 pp. Tiếp tục thêm một bản ghi trùng `id` và so sánh hai hợp đồng: **append-only events** (mỗi sự kiện là một khoản cộng) với **upsert orders** (mỗi đơn chỉ tính giá trị hiện hành). Việc chọn hợp đồng khác nhau sẽ thay đổi cả bước deduplicate, tổng doanh thu và tiêu chí bất thường.

**Ghi nhớ:** chất lượng dữ liệu không dừng lại ở việc từng bản ghi có đúng schema. Cần quan sát **phân bố, tổng hợp, tỷ trọng nhóm và biến động theo cửa sổ**; giữ đủ **lineage** để truy ngược từng cảnh báo về nguồn và phép biến đổi. Một phát hiện tốt chỉ ra *dữ liệu nào khác thường, khác bao nhiêu, so với điều gì và cần kiểm tra ở đâu*.
