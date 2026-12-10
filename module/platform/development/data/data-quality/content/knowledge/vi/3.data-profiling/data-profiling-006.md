# Khảo sát giá trị nhỏ nhất, lớn nhất và các phân vị

Khi khảo sát dữ liệu (*data profiling*) trong **DATA_QUALITY**, ba câu hỏi đầu tiên với một cột định lượng thường là: **giá trị nhỏ nhất là bao nhiêu, lớn nhất là bao nhiêu, và phần lớn dữ liệu nằm trong khoảng nào?** Các phép thống kê **MIN**, **MAX** và **phân vị (percentile/quantile)** giúp mô tả hình dạng phân bố, nhận biết giá trị có vẻ bất thường và đặt cơ sở cho quy tắc kiểm soát chất lượng.

Tuy nhiên, **giá trị khác thường không tự động là giá trị sai**. Một request mất 1.000 ms giữa nhiều request chỉ mất 100–200 ms có thể là sự kiện thật cần điều tra; một giá trị -10 ms có thể vi phạm trực tiếp quy tắc nghiệp vụ rằng thời gian xử lý không âm. Bài thuộc chương **Khảo sát dữ liệu** này hướng dẫn phân biệt thống kê mô tả với kết luận chất lượng, đồng thời thực hành SQL/Java để tạo hồ sơ dữ liệu có thể giải thích và giám sát.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **MIN**, **MAX**, trung vị và các phân vị P25, P50, P75, P90, P95, P99.
2. Tính phân vị theo quy tắc **nội suy liên tục** và hiểu sự khác nhau giữa phân vị liên tục, phân vị rời rạc và phân vị xấp xỉ.
3. Khảo sát một cột có **NULL**, giá trị không hợp lệ và giá trị cực đoan mà không làm sai lệch mẫu số.
4. Viết truy vấn **PostgreSQL** và mã **Java 17** để tính các chỉ số trên cùng một tập dữ liệu.
5. Phát hiện ứng viên bất thường bằng khoảng phân vị/IQR, chọn cửa sổ và nhóm so sánh phù hợp, rồi chuyển kết quả profiling thành quy tắc có kiểm chứng.

## 2. MIN và MAX cho biết điều gì?

Cho tập giá trị định lượng đã xác định phạm vi đánh giá:

\[
X = \{x_1,x_2,\dots,x_n\}
\]

- **MIN** là giá trị nhỏ nhất quan sát được: \(\min(X)\).
- **MAX** là giá trị lớn nhất quan sát được: \(\max(X)\).
- **Range** (độ rộng khoảng giá trị) = MAX − MIN, khi các giá trị có cùng đơn vị và phép trừ có ý nghĩa.

Ví dụ, nếu độ trễ của một API được ghi bằng mili-giây (*ms*) là **100, 120, 150, 170, 1.000**, thì MIN = 100 ms, MAX = 1.000 ms. Range = 900 ms. MIN và MAX giúp nhìn thấy biên quan sát nhưng **không mô tả được số lượng request nằm gần từng biên**.

| Ưu điểm | Giới hạn cần nhớ |
|---|---|
| Dễ hiểu, dễ tính và hữu ích để tìm giá trị ngoài miền cho phép | Bị ảnh hưởng mạnh bởi một giá trị cực đoan |
| Hỗ trợ kiểm tra khoảng tuổi, số lượng, giá, thời gian xử lý | Chỉ cho biết hai điểm biên, không phản ánh hình dạng phân bố |
| Thuận tiện theo dõi thay đổi biên qua các kỳ | Dễ gây hiểu nhầm nếu dữ liệu ít, bị thiếu hoặc sai đơn vị |

MIN = −10 ms có thể chỉ ra lỗi nhập liệu hoặc đồng hồ đo; MAX = 1.000 ms có thể là một request chậm có thật. **Quy tắc nghiệp vụ** quyết định giá trị nào không hợp lệ, còn thống kê chỉ giúp ưu tiên kiểm tra.

**Không nên dùng MIN/MAX máy móc cho mọi kiểu dữ liệu:** với mã khách hàng dạng chuỗi, MIN/MAX thường là thứ tự từ điển theo collation, không có ý nghĩa là khách hàng “nhỏ nhất/lớn nhất”. Với thời điểm sự kiện, MIN/MAX có ý nghĩa là sự kiện sớm nhất/muộn nhất nhưng cần xét múi giờ và cửa sổ đánh giá.

## 3. Phân vị: mô tả phân bố vượt ra ngoài hai điểm biên

**Phân vị mức \(p\)** (với \(0 \le p \le 1\)) là một mốc trong phân bố sau khi sắp xếp dữ liệu. Ký hiệu thường dùng: **P25**, **P50**, **P75**, **P95** tương ứng mức 25%, 50%, 75%, 95%.

| Phân vị | Cách đọc | Ứng dụng tham khảo |
|---|---|---|
| **P25 (Q1)** | Mốc phân vị 25% | Nhận biết phần tư thấp của phân bố |
| **P50 (trung vị)** | Mốc trung tâm của dữ liệu đã sắp xếp | Đo mức điển hình, ít nhạy với giá trị cực đoan hơn trung bình |
| **P75 (Q3)** | Mốc phân vị 75% | Đánh giá khoảng tập trung của phần lớn mẫu |
| **P90 / P95 / P99** | Các mốc phía đuôi phân bố | Giám sát độ trễ, giao dịch lớn, thời gian hoàn thành ở nhóm cao |

Cách nói “95% request có thời gian xử lý **không vượt quá P95**” thường là cách diễn giải hữu ích. Nhưng với mẫu hữu hạn, **cách tính phân vị** (nội suy hay chọn giá trị quan sát) ảnh hưởng tới số bản ghi thực tế ở bên dưới mốc. Vì vậy không nên xem P95 là một giá trị duy nhất bất kể thuật toán.

### 3.1. Hai cách tính phổ biến

Giả sử đã sắp xếp tăng dần \(x_{(1)} \le \ldots \le x_{(n)}\).

**Phân vị liên tục – nội suy (*percentile_cont*):**

Đây là cách PostgreSQL sử dụng với \`percentile_cont\`. Đặt

\[
h = 1 + (n-1)p
\]

Nếu \(h\) nguyên, lấy giá trị tại vị trí \(h\) (đếm từ 1). Nếu \(h\) không nguyên, **nội suy tuyến tính** giữa hai giá trị nằm hai bên vị trí đó. Kết quả có thể là một số **không xuất hiện** trong dữ liệu gốc.

**Phân vị rời rạc – lấy giá trị đã quan sát (*percentile_disc*):**

Với cách **nearest rank** thường dùng cho \`percentile_disc\`, lấy giá trị tại vị trí

\[
k = \max(1,\lceil np\rceil)
\]

trong dãy tăng dần. Khi \(p=0\), quy ước vị trí đầu tiên. Kết quả luôn là một **giá trị xuất hiện trong tập**.

Hai cách có thể trả kết quả khác nhau và cả hai đều hữu ích. Cần ghi rõ phương pháp, đặc biệt với mẫu ít bản ghi hoặc phân vị đuôi P95/P99. Những thư viện khác còn có nhiều quy ước phân vị hợp lệ; không giả định cùng tên “P95” luôn cho cùng kết quả.

## 4. Ví dụ tính tay từ bộ dữ liệu có lỗi

Giả sử hệ thống đo thời gian xử lý request, đơn vị **mili-giây (ms)**. Trong một cửa sổ đánh giá có **15** bản ghi:

| Loại | Giá trị (ms) | Số bản ghi | Quy tắc sơ bộ |
|---|---|---:|---|
| Dữ liệu hiện diện, hợp lệ về miền | 100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200, 1.000 | 12 | Thời gian đo không âm |
| Dữ liệu hiện diện, không hợp lệ về miền | −10 | 1 | Vi phạm quy tắc không âm |
| Dữ liệu thiếu | NULL, NULL | 2 | Không đủ giá trị để tính phân vị |

Trong ví dụ này, **1.000 ms vẫn hợp lệ theo quy tắc “không âm”**. Ta chưa có bằng chứng để kết luận đó là lỗi; có thể là request thực sự chậm.

Trước khi tính phân vị, xác định **tập giá trị phân tích là 12 bản ghi hiện diện và hợp lệ về miền**, đã sắp xếp tăng dần:

\[
100,\ 110,\ 120,\ 130,\ 140,\ 150,\ 160,\ 170,\ 180,\ 190,\ 200,\ 1000
\]

Kết quả:

| Chỉ số | Công thức/diễn giải | Kết quả |
|---|---|---:|
| Tổng số bản ghi | Kể cả thiếu và lỗi | **15** |
| Số bản ghi thiếu | NULL | **2** |
| Số bản ghi vi phạm miền | −10 ms | **1** |
| Số giá trị dùng cho phân vị | Hiện diện và không âm | **12** |
| MIN / MAX | Hai biên dữ liệu phân tích | **100 / 1.000 ms** |
| P25 (liên tục) | \(h=1+11\times0{,}25=3{,}75\) | **127,5 ms** |
| P50 (liên tục) | Nội suy giữa 150 và 160 | **155 ms** |
| P75 (liên tục) | \(h=9{,}25\); giữa 180 và 190 | **182,5 ms** |
| P90 (liên tục) | \(h=10{,}9\); giữa 190 và 200 | **199 ms** |
| P95 (liên tục) | \(h=11{,}45\); giữa 200 và 1.000 | **560 ms** |
| P99 (liên tục) | \(h=11{,}89\); giữa 200 và 1.000 | **912 ms** |
| P95 (rời rạc) | Vị trí \(\lceil12\times0{,}95\rceil=12\) | **1.000 ms** |

Điểm đáng chú ý:

- **MAX = 1.000 ms** khiến khoảng biến thiên rộng, nhưng **P50 = 155 ms** cho thấy phần giữa phân bố gần 150 ms.
- **P95 liên tục = 560 ms** không phải thời gian xử lý của request nào; đó là kết quả **nội suy**.
- Chỉ có 12 giá trị đủ điều kiện; **P95/P99 rất nhạy** với một điểm ở đuôi. Chưa nên suy từ bộ dữ liệu nhỏ này thành cam kết SLA vận hành.
- **Không xóa** bản ghi −10 hoặc NULL khỏi dữ liệu gốc. Hãy giữ số lượng và lý do loại khỏi phép thống kê để báo cáo completeness/validity riêng.

Tỷ lệ hiện diện trong ví dụ là **13/15 ≈ 86,67%**. Tỷ lệ hợp lệ về miền trong nhóm hiện diện là **12/13 ≈ 92,31%**. Hai tỷ lệ này trả lời câu hỏi khác với các phân vị; không được dùng 12 làm mẫu số cho mọi chỉ số.

## 5. Thực hành PostgreSQL: tính MIN, MAX và phân vị

Truy vấn sau tự tạo 15 dòng dữ liệu, tách ba nhóm **MISSING**, **INVALID**, **VALID**, rồi thống kê chỉ trên giá trị **VALID**. PostgreSQL hỗ trợ hàm ordered-set \`percentile_cont\` và \`percentile_disc\` với cú pháp \`WITHIN GROUP (ORDER BY ...)\`.

~~~sql
WITH sample(duration_ms) AS (
    VALUES
        (100::numeric), (110), (120), (130),
        (140), (150), (160), (170),
        (180), (190), (200), (1000),
        (-10), (NULL::numeric), (NULL::numeric)
),
classified AS (
    SELECT
        duration_ms,
        CASE
            WHEN duration_ms IS NULL THEN 'MISSING'
            WHEN duration_ms < 0 THEN 'INVALID'
            ELSE 'VALID'
        END AS quality_state
    FROM sample
),
coverage AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (
            WHERE quality_state = 'MISSING'
        ) AS missing_rows,
        COUNT(*) FILTER (
            WHERE quality_state = 'INVALID'
        ) AS invalid_rows,
        COUNT(*) FILTER (
            WHERE quality_state = 'VALID'
        ) AS valid_rows
    FROM classified
),
distribution AS (
    SELECT
        MIN(duration_ms) AS min_ms,
        MAX(duration_ms) AS max_ms,
        percentile_cont(0.25) WITHIN GROUP (
            ORDER BY duration_ms::double precision
        ) AS p25_ms,
        percentile_cont(0.50) WITHIN GROUP (
            ORDER BY duration_ms::double precision
        ) AS p50_ms,
        percentile_cont(0.75) WITHIN GROUP (
            ORDER BY duration_ms::double precision
        ) AS p75_ms,
        percentile_cont(0.90) WITHIN GROUP (
            ORDER BY duration_ms::double precision
        ) AS p90_ms,
        percentile_cont(0.95) WITHIN GROUP (
            ORDER BY duration_ms::double precision
        ) AS p95_ms,
        percentile_cont(0.99) WITHIN GROUP (
            ORDER BY duration_ms::double precision
        ) AS p99_ms,
        percentile_disc(0.95) WITHIN GROUP (
            ORDER BY duration_ms
        ) AS p95_discrete_ms
    FROM classified
    WHERE quality_state = 'VALID'
)
SELECT
    c.total_rows,
    c.missing_rows,
    c.invalid_rows,
    c.valid_rows,
    d.min_ms,
    d.max_ms,
    ROUND(d.p25_ms::numeric, 2) AS p25_ms,
    ROUND(d.p50_ms::numeric, 2) AS p50_ms,
    ROUND(d.p75_ms::numeric, 2) AS p75_ms,
    ROUND(d.p90_ms::numeric, 2) AS p90_ms,
    ROUND(d.p95_ms::numeric, 2) AS p95_ms,
    ROUND(d.p99_ms::numeric, 2) AS p99_ms,
    d.p95_discrete_ms
FROM coverage AS c
CROSS JOIN distribution AS d;
~~~

Kết quả mong đợi:

| total_rows | missing_rows | invalid_rows | valid_rows | min_ms | max_ms | p25_ms | p50_ms | p75_ms | p90_ms | p95_ms | p99_ms | p95_discrete_ms |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 15 | 2 | 1 | 12 | 100 | 1000 | 127.50 | 155.00 | 182.50 | 199.00 | 560.00 | 912.00 | 1000 |

**Giải thích lựa chọn trong truy vấn:**

1. \`quality_state\` giữ rõ lý do tại sao một số dòng không thể tham gia phép tính.
2. \`COUNT(*)\` đếm tất cả bản ghi; \`COUNT(duration_ms)\` sẽ bỏ qua NULL. Hai biểu thức không tương đương khi đánh giá tính đầy đủ.
3. \`percentile_cont\` ở PostgreSQL nhận giá trị sắp xếp kiểu **double precision** hoặc **interval**, nên ở ví dụ này dùng \`duration_ms::double precision\` để nêu rõ kiểu tính toán.
4. \`percentile_disc\` trả về một phần tử thuộc kiểu dữ liệu được sắp xếp, ở đây là \`numeric\`.
5. Nếu không có bản ghi hợp lệ, các thống kê như MIN, MAX và percentile sẽ là **NULL**, nên báo **N/A (không đủ dữ liệu)**; không tự điền 0.

Với dữ liệu tài chính cần độ chính xác thập phân đặc biệt, nên cân nhắc tác động của việc chuyển sang **double precision** trước khi chọn hàm/đường tính phân vị. Không dùng kết quả nội suy kiểu dấu phẩy động làm giá trị thanh toán đã được xác thực.

## 6. Thực hành Java 17: tính phân vị liên tục và rời rạc

Để tính phân vị chính xác trên một tập nhỏ trong Java, có thể lọc dữ liệu theo quy tắc, sắp xếp tăng dần và nội suy. Đoạn mã sau sử dụng cùng 15 giá trị với SQL.

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public final class DistributionProfile {

    // Dữ liệu vào phương thức đã được sắp tăng dần, có ít nhất 1 phần tử.
    static double percentileCont(double[] sorted, double p) {
        if (sorted.length == 0 || p < 0 || p > 1 ||
                Double.isNaN(p)) {
            throw new IllegalArgumentException(
                "Need nonempty sorted data and 0 <= p <= 1");
        }

        // Tương ứng quy tắc nội suy tuyến tính:
        // h = 1 + (n - 1) * p, ở đây chỉ số mảng bắt đầu từ 0.
        double index = (sorted.length - 1) * p;
        int lo = (int) Math.floor(index);
        int hi = (int) Math.ceil(index);
        double fraction = index - lo;

        return sorted[lo] +
            (sorted[hi] - sorted[lo]) * fraction;
    }

    static double percentileDisc(double[] sorted, double p) {
        if (sorted.length == 0 || p < 0 || p > 1 ||
                Double.isNaN(p)) {
            throw new IllegalArgumentException(
                "Need nonempty sorted data and 0 <= p <= 1");
        }
        int pos = Math.max(0, (int) Math.ceil(sorted.length * p) - 1);
        return sorted[pos];
    }

    public static void main(String[] args) {
        List<Long> input = Arrays.asList(
            100L, 110L, 120L, 130L, 140L, 150L,
            160L, 170L, 180L, 190L, 200L, 1000L,
            -10L, null, null
        );

        long missing = input.stream()
            .filter(Objects::isNull)
            .count();
        long invalid = input.stream()
            .filter(v -> v != null && v < 0)
            .count();

        double[] sortedValid = input.stream()
            .filter(Objects::nonNull)
            .filter(v -> v >= 0)
            .mapToDouble(Long::doubleValue)
            .sorted()
            .toArray();

        System.out.printf(Locale.ROOT,
            "total=%d missing=%d invalid=%d valid=%d%n",
            input.size(), missing, invalid, sortedValid.length
        );

        if (sortedValid.length == 0) {
            System.out.println("No valid values; percentiles = N/A");
            return;
        }

        System.out.printf(Locale.ROOT,
            "min=%.0f max=%.0f P25=%.2f P50=%.2f " +
            "P75=%.2f P90=%.2f P95=%.2f P99=%.2f " +
            "P95_disc=%.0f%n",
            sortedValid[0],
            sortedValid[sortedValid.length - 1],
            percentileCont(sortedValid, 0.25),
            percentileCont(sortedValid, 0.50),
            percentileCont(sortedValid, 0.75),
            percentileCont(sortedValid, 0.90),
            percentileCont(sortedValid, 0.95),
            percentileCont(sortedValid, 0.99),
            percentileDisc(sortedValid, 0.95)
        );
    }
}
~~~

Đầu ra kỳ vọng:

~~~text
total=15 missing=2 invalid=1 valid=12
min=100 max=1000 P25=127.50 P50=155.00 P75=182.50 P90=199.00 P95=560.00 P99=912.00 P95_disc=1000
~~~

Độ phức tạp của việc sắp xếp toàn bộ \(n\) giá trị là khoảng **O(n log n)** theo thời gian và lưu tập giá trị trong bộ nhớ. Với dữ liệu lớn hoặc streaming, không nên gom hàng triệu bản ghi vào một danh sách Java trên một tiến trình chỉ để tính P99.

**Lưu ý:** hai ví dụ đều minh họa tập giá trị không âm, có cùng đơn vị ms. Khi xử lý kiểu \`double\` từ nguồn ngoài, cần loại riêng NaN, vô cực và giá trị không thể diễn giải trước khi tính. Nếu phép đo dùng mili-giây kiểu nguyên lớn hơn vùng biểu diễn chính xác của \`double\`, không nên âm thầm chuyển kiểu mà không đánh giá sai số.

## 7. Khảo sát ngoại lệ bằng phân vị và IQR

**Khoảng tứ phân vị (*interquartile range*, IQR)** là:

\[
IQR = Q3 - Q1 = P75 - P25
\]

Một quy tắc phát hiện **ứng viên ngoại lệ** phổ biến là:

\[
\text{lower fence} = Q1 - 1.5 \times IQR,\quad
\text{upper fence} = Q3 + 1.5 \times IQR
\]

Với ví dụ:

- Q1 = **127,5 ms**; Q3 = **182,5 ms**.
- IQR = **55 ms**.
- Lower fence = **45 ms**.
- Upper fence = **265 ms**.
- Giá trị **1.000 ms** nằm ngoài hàng rào trên, do đó là **ứng viên cần điều tra**.

Nếu yêu cầu hệ thống là \`duration_ms >= 0\`, thì **1.000 ms vẫn đạt validity**; nó chỉ là điểm bất thường xét trên phân bố này. Ngược lại, **−10 ms** vi phạm quy tắc tính hợp lệ ngay cả khi không áp dụng IQR.

IQR hữu ích trong khảo sát ban đầu vì ít bị ảnh hưởng bởi cực trị hơn min/max. Tuy nhiên, với dữ liệu lệch mạnh, nhiều nhóm hành vi khác nhau hoặc phân bố có nhiều đỉnh, hàng rào IQR có thể gắn nhãn rất nhiều quan sát hợp lệ là ngoại lệ. Các ngưỡng **1,5 × IQR** là heuristic khảo sát, không phải quy tắc nghiệp vụ mặc định.

### 7.1. Phân biệt bất thường, không hợp lệ và không chính xác

| Kết quả quan sát | Có thể kết luận ngay? | Cần bước tiếp theo |
|---|---|---|
| −10 ms trong cột độ trễ phải không âm | **Không hợp lệ** theo quy tắc đã nêu | Kiểm tra nguồn sinh dữ liệu, đồng hồ, phép trừ timestamp |
| 1.000 ms, trong khi phần lớn request 100–200 ms | **Bất thường thống kê**, chưa chắc sai | Kiểm tra trace, route, payload, tải hệ thống |
| 150 ms đo từ log nhưng trace xác thực ghi 120 ms | Có thể **không chính xác** nếu cùng event và nguồn tham chiếu đáng tin cậy | Đối chiếu thời điểm, phương pháp đo và mã request |
| NULL trong trường độ trễ bắt buộc | **Không đầy đủ** | Kiểm tra instrumentation và luồng nạp |
| Nhiều hàng có cùng request_id | Có thể **không duy nhất** | Kiểm tra khóa nghiệp vụ, retry và chính sách dedup |

Data profiling giúp **phát hiện tín hiệu và đặt giả thuyết**. Chỉ khi đã có quy tắc, phạm vi hoặc bằng chứng thích hợp mới chuyển tín hiệu thành một kết luận chất lượng.

## 8. Chọn phạm vi, mẫu số và nhóm để so sánh

MIN, MAX và phân vị chỉ có ý nghĩa trong **quần thể đã chọn**. Với DATA_QUALITY, trước khi xuất chỉ số cần xác định:

1. **Dữ liệu nào?** Cột \`duration_ms\` của request thành công, lỗi, hay cả hai? Có tính retries?
2. **Trong khoảng thời gian nào?** Theo event time hay ingestion time? Cửa sổ [start, end) và múi giờ là gì?
3. **Quan sát đến thời điểm nào?** Có dữ liệu đến muộn hoặc backfill sau \`evaluated_at\` không?
4. **Đơn vị nào?** ms, giây, VND, USD, byte, ngày... Các giá trị đã cùng đơn vị chưa?
5. **Nhóm nào?** Theo API route, service, khu vực, loại khách hàng, phiên bản ứng dụng?
6. **Dữ liệu nào đủ điều kiện?** NULL, lỗi parsing, số âm hay dòng trùng bị xử lý ra sao?
7. **Cỡ mẫu bao nhiêu?** Mỗi nhóm có đủ quan sát để báo P95/P99 ổn định không?

**Trộn nhóm có thể che giấu lỗi.** Ví dụ service A thường xử lý 50 ms, service B thường 2.000 ms. Một P95 chung của toàn hệ thống có thể biến động chỉ vì tỷ trọng traffic giữa A và B thay đổi, dù chất lượng của từng service không đổi. Nên báo cả chỉ số toàn cục **và** theo nhóm có ý nghĩa nghiệp vụ.

Mẫu số của percentile là **số giá trị thực sự tham gia phân phối**. Trong ví dụ trên là **12**, không phải tổng 15 dòng. Báo cáo nên hiển thị đồng thời \`total_rows\`, \`missing_rows\`, \`invalid_rows\`, \`valid_rows\`. Nếu một nhóm có 0 giá trị hợp lệ, báo **N/A**, không suy diễn phân vị bằng 0.

## 9. Ví dụ profiling theo ngày và service trong pipeline

Với bảng nghiệp vụ giả định \`api_request_events\` có \`event_at\`, \`ingested_at\`, \`service_name\`, \`duration_ms\`, truy vấn dưới đây tính P50/P95 và biên của request phát sinh trong một ngày địa phương. Chính sách ví dụ: **ngày Việt Nam 09/12/2026**, dữ liệu quan sát **đến 10/12/2026 01:30 +07**.

~~~sql
SELECT
    service_name,
    COUNT(*) AS valid_samples,
    MIN(duration_ms) AS min_ms,
    MAX(duration_ms) AS max_ms,
    percentile_cont(0.50) WITHIN GROUP (
        ORDER BY duration_ms::double precision
    ) AS p50_ms,
    percentile_cont(0.95) WITHIN GROUP (
        ORDER BY duration_ms::double precision
    ) AS p95_ms
FROM api_request_events
WHERE event_at >= TIMESTAMPTZ '2026-12-09 00:00:00+07'
  AND event_at < TIMESTAMPTZ '2026-12-10 00:00:00+07'
  AND ingested_at <= TIMESTAMPTZ '2026-12-10 01:30:00+07'
  AND duration_ms IS NOT NULL
  AND duration_ms >= 0
GROUP BY service_name
ORDER BY service_name;
~~~

Truy vấn này **chỉ mô tả phân phối của nhóm giá trị hợp lệ đã quan sát**. Để giám sát tính đầy đủ và hợp lệ, cần có phần thống kê **toàn bộ các dòng trong phạm vi**, bao gồm NULL và số âm, trước khi áp bộ lọc cuối. Không nên dùng \`WHERE duration_ms >= 0\` rồi công bố “0% giá trị không hợp lệ” vì các dòng lỗi đã bị loại khỏi mẫu.

Trong sản xuất, nên thiết kế bước profiling như sau:

~~~mermaid
flowchart LR
    A["Nguồn dữ liệu theo cửa sổ"] --> B["Kiểm tra schema, đơn vị, NULL và miền"]
    B --> C["Ghi số dòng thiếu / không hợp lệ"]
    B --> D["Tập giá trị đủ điều kiện"]
    D --> E["MIN, MAX, P25, P50, P75, P95, P99"]
    E --> F["So sánh theo service / kỳ"]
    F --> G["Đánh dấu ứng viên bất thường"]
    G --> H["Đối chiếu log, trace hoặc nghiệp vụ"]
    H --> I["Quy tắc / cảnh báo được xác minh"]
~~~

**Đối với cửa sổ đã chốt:** lưu \`window_start\`, \`window_end\`, \`evaluated_at\`, phiên bản dữ liệu và phương pháp tính percentile để kết quả lần chạy sau có thể đối chiếu. Nếu backfill làm đổi tập bản ghi, phải phân biệt kết quả phát hành lại với kết quả cũ.

## 10. Tính phân vị trên dữ liệu lớn và luồng thời gian thực

Phân vị chính xác thường cần thao tác chọn thứ tự hoặc sắp xếp nhiều giá trị. Trên dữ liệu rất lớn, việc gom toàn bộ giá trị để tính có thể tốn CPU, bộ nhớ hoặc chi phí truyền dữ liệu.

| Cách tiếp cận | Ưu điểm | Điểm cần ghi rõ |
|---|---|---|
| **Exact percentile** | Có thể đối chiếu chính xác với tập dữ liệu và quy tắc đã xác định | Chi phí tính toán và sắp xếp; cách nội suy/rời rạc |
| **Approximate percentile** (ví dụ t-digest, KLL, histogram) | Thường tiết kiệm tài nguyên khi stream/aggregate lớn | Thuật toán, sai số, cấu hình, khả năng gộp và tính tái lập |
| **Lấy mẫu** | Giảm dung lượng dữ liệu cần phân tích | Thiên lệch mẫu; cực trị/đuôi hiếm có thể bị bỏ sót |
| **Kết hợp** | Approximate để phát hiện xu hướng, exact cho điều tra nhỏ | Cần thống nhất khi nào và vì sao đổi phương pháp |

Kết quả P95 xấp xỉ không nhất thiết bằng P95 chính xác; nhiều thuật toán bảo đảm hoặc đánh đổi theo **sai số hạng (*rank error*)**, không trực tiếp là sai số tuyệt đối theo ms. Trên phân phối có đuôi dài, sai số vị trí nhỏ cũng có thể gây khác biệt lớn ở giá trị.

**Không cộng hay lấy trung bình các P95 của từng lô để suy ra P95 của toàn bộ dữ liệu.** Percentile không có tính kết hợp tuyến tính như COUNT hoặc SUM. Muốn gộp, phải có tập dữ liệu gốc hoặc một cấu trúc thống kê có hỗ trợ gộp phù hợp (và chấp nhận sai số nếu dùng approximate sketch).

Khi báo số liệu, kèm ít nhất: \`method=exact_cont/exact_disc/approx\`, cấu hình thuật toán (nếu có), kích thước mẫu, khoảng thời gian và đơn vị đo.

## 11. Từ profiling đến quy tắc kiểm soát chất lượng

Một chu trình áp dụng có thể gồm:

1. **Khảo sát ban đầu:** đo MIN, MAX, P25, P50, P75, P95, P99, số NULL và số vi phạm miền theo từng nhóm.
2. **Xác nhận ngữ nghĩa:** hỏi chủ dữ liệu khoảng giá trị nào là có thể xảy ra, dữ liệu có bị đổi đơn vị, làm tròn hoặc ghi đè không.
3. **Xác lập quy tắc validity:** ví dụ \`duration_ms >= 0\`; giới hạn trên chỉ nên thành quy tắc cứng nếu được nghiệp vụ xác nhận.
4. **Đặt ngưỡng giám sát:** ví dụ P95 lớn hơn một SLA được phê duyệt trong các cửa sổ đủ cỡ mẫu; khác với lỗi một giá trị đơn lẻ.
5. **Xử lý ngoại lệ:** chuyển các request cực đoan sang bảng điều tra kèm \`run_id\`, \`record_id\`, \`rule_id\`, \`observed_value\`, \`window\` và lý do.
6. **Theo dõi theo thời gian:** so sánh các cửa sổ có cùng phương pháp và đơn vị; cân nhắc lịch cao điểm, mùa vụ và thay đổi tỷ trọng service.

Khi kết quả phân vị thay đổi đáng kể, hãy hỏi: **phân bố thật đã thay đổi, dữ liệu có lỗi, hay ngữ cảnh đánh giá đã thay đổi?** Ví dụ P95 tăng từ 200 lên 450 ms do hệ thống tải cao là vấn đề hiệu năng có thể thật, không nhất thiết là dữ liệu không chính xác. P95 tăng vì một nguồn chuyển từ ms sang giây mà không chuẩn hóa mới là tín hiệu lỗi chất lượng dữ liệu.

## 12. Các lỗi cần tránh

| Sai lầm | Vì sao sai? | Cách xử lý |
|---|---|---|
| Chỉ nhìn MIN/MAX để mô tả phân bố | Không biết phần lớn dữ liệu nằm ở đâu | Bổ sung phân vị và số lượng quan sát |
| Gọi mọi giá trị trên P95 là dữ liệu sai | P95 là mốc thống kê, không phải quy tắc validity | Xác minh bằng quy tắc nghiệp vụ hoặc nguồn tham chiếu |
| Đưa NULL vào mẫu số percentile | Không có giá trị số để sắp xếp | Báo NULL riêng; percentile tính trên giá trị đủ điều kiện |
| Lọc bản ghi lỗi rồi quên chúng tồn tại | Làm đẹp chỉ số và che giấu completeness/validity | Ghi đầy đủ số dòng theo trạng thái trước khi tính |
| So sánh P95 không cùng đơn vị hoặc không cùng phương pháp | Kết luận sai về biến động | Lưu unit, method, window và version |
| Cộng trung bình P95 của các nhóm | Percentile không cộng gộp tuyến tính | Dùng dữ liệu gốc hoặc sketch gộp được |
| Báo P99 với nhóm có rất ít bản ghi | Một điểm cực đoan có thể chi phối | Báo cỡ mẫu; đặt ngưỡng tối thiểu hoặc gắn nhãn không ổn định |
| Gộp số liệu của service rất khác nhau | Biến động tỷ trọng traffic gây nhiễu | Phân nhóm có ý nghĩa rồi giải thích số liệu tổng |

## 13. Bài tập thực hành

Một cột \`payment_latency_ms\` trong lô đánh giá chứa các giá trị:

\[
20,\ 30,\ 40,\ 50,\ 60,\ 70,\ 80,\ 90,\ 100,\ 500,\ -5,\ NULL
\]

Quy tắc nghiệp vụ: \`payment_latency_ms >= 0\`, mọi giao dịch phải có giá trị độ trễ.

1. Có bao nhiêu dòng tổng cộng, bao nhiêu dòng thiếu và bao nhiêu dòng không hợp lệ? Có bao nhiêu giá trị dùng cho phép tính phân vị?
2. Tính MIN, MAX và P50 **liên tục** trên các giá trị hợp lệ.
3. Tính P75 **liên tục** theo quy tắc nội suy của bài.
4. Giá trị 500 có chắc chắn là lỗi dữ liệu không? Cần kiểm tra gì?
5. Tại sao không thể lấy trung bình P95 của hai service và coi là P95 của tất cả request?
6. Nếu cùng tập đầu vào nhưng Java trả P95 khác SQL, hãy nêu ít nhất ba nguyên nhân có thể có.

### Đáp án gợi ý

1. **12 dòng**; **1 NULL**, **1 giá trị −5 không hợp lệ**, **10 giá trị hợp lệ**.
2. Tập hợp lệ sắp xếp: 20, 30, 40, 50, 60, 70, 80, 90, 100, 500. **MIN = 20**, **MAX = 500**, **P50 = (60 + 70)/2 = 65**.
3. \(h=1+9\times0{,}75=7{,}75\), nội suy giữa vị trí 7 (80) và 8 (90): **P75 = 87,5 ms**.
4. **Không**. Có thể là giao dịch chậm thật; cần đối chiếu trace, logs, tải, endpoint, đơn vị thời gian và chính sách nghiệp vụ trước khi kết luận.
5. Vì P95 phụ thuộc thứ tự phân phối chung, kích thước từng nhóm và hình dạng đuôi; phép trung bình P95 nhóm không khôi phục được phân vị từ tập gộp.
6. Có thể do **khác tập lọc** (NULL/số âm), **khác thuật toán** (continuous/discrete), **khác cách làm tròn/kiểu số**, **khác thời điểm chụp dữ liệu**, hoặc **khác đơn vị**.

## 14. Ghi nhớ

- **MIN/MAX** phản ánh hai giá trị biên đã quan sát.
- **Các phân vị** mô tả vị trí trong phân bố; P50 ít nhạy với cực trị, còn P95/P99 thường giúp quan sát phần đuôi.
- **Percentile liên tục, rời rạc và xấp xỉ** có thể cho kết quả khác nhau; luôn công bố phương pháp.
- **NULL, giá trị không hợp lệ và giá trị bất thường** là ba khái niệm khác nhau; phải theo dõi riêng để không che giấu chất lượng dữ liệu.
- **Kết luận chất lượng** phải dựa trên bối cảnh nghiệp vụ, cửa sổ đánh giá, cỡ mẫu, quy tắc và bằng chứng. Profiling là bước khám phá giúp xây kiểm soát chất lượng có thể giải thích, theo dõi và cải thiện bằng SQL/Java.
