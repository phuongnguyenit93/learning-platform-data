# Phân nhóm đánh giá theo nguồn, sản phẩm và khu vực

## 1. Vì sao phải đánh giá chất lượng dữ liệu theo từng nhóm?

Trong một hệ thống **DATA_QUALITY**, tỷ lệ chất lượng chung của cả bảng có thể tốt nhưng vẫn che giấu một vấn đề nghiêm trọng ở một nguồn nhập liệu, một nhóm sản phẩm hoặc một khu vực. Ví dụ, báo cáo tổng thể cho biết **98%** dòng đơn hàng đến đúng hạn; nhưng riêng nguồn bán hàng trực tuyến tại một khu vực chỉ đạt **72%**. Nếu chỉ nhìn một con số chung, nhóm vận hành khó tìm đúng nơi cần sửa.

**Phân nhóm đánh giá (segmented data quality assessment)** là cách chia tập dữ liệu thành các nhóm có ý nghĩa nghiệp vụ, đo cùng một bộ quy tắc trên từng nhóm và so sánh kết quả theo ngữ cảnh. Ba chiều phân nhóm phổ biến:

- **Nguồn (source):** hệ thống phát sinh dữ liệu như website, POS, ERP, đối tác; đôi khi phân sâu theo phiên bản API, kênh tiếp nhận, batch hoặc loại tệp.
- **Sản phẩm (product):** mã sản phẩm (SKU), họ/danh mục sản phẩm, dòng dịch vụ hoặc **sản phẩm dữ liệu (data product)**. Phải ghi rõ nghĩa được dùng; bài này lấy *mặt hàng bán* làm ví dụ chính và giải thích cách áp dụng cho data product.
- **Khu vực (region):** nơi bán, nơi giao, chi nhánh hoặc vùng cư trú của khách hàng. Các định nghĩa này không tương đương; chỉ chọn một định nghĩa đã thống nhất cho mỗi phép đo.

Phân nhóm giúp trả lời: **lỗi tập trung ở đâu, tác động tới ai, liên quan quy tắc nào, xuất hiện từ khi nào và nhóm nào chịu trách nhiệm xử lý?** Đây là một lớp của **ngữ cảnh đánh giá**, không thay thế các kiểm tra đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời.

### Mục tiêu sau bài học

Người học có thể xác định đơn vị quan sát và khóa phân nhóm; xây dựng chỉ số cùng mẫu số minh bạch; viết SQL và Java tổng hợp chất lượng theo nguồn, sản phẩm, khu vực; nhận diện các vấn đề như nhóm ít dữ liệu, giá trị vùng chưa ánh xạ, bản ghi trùng xuyên nhóm; và thiết lập cảnh báo/quality gate có thể truy nguyên tới pipeline.

## 2. Xác định ngữ cảnh, đơn vị quan sát và khóa nhóm

Trước khi tính tỷ lệ, cần xác định **grain**: mỗi hàng là một đơn hàng, một dòng đơn, một sự kiện hay một phiên bản của thực thể? Ví dụ xuyên suốt bài là **một dòng hàng của đơn trong một snapshot của batch**. Bảng `stg_order_lines` có các cột minh họa:

| Trường | Vai trò | Lưu ý khi đánh giá |
|---|---|---|
| `batch_id` | Định danh đợt nhận dữ liệu | Dùng để so sánh đúng phạm vi dữ liệu. |
| `source_system` | Nguồn: `WEB`, `POS`, `PARTNER` | Mã nguồn phải chuẩn hóa và có chủ sở hữu. |
| `line_id` | Khóa dòng đơn trong một nguồn | Khóa nghiệp vụ của snapshot: `(batch_id, source_system, line_id)`. |
| `product_code` | Mã SKU | Có thể ánh xạ tới `product_family` theo danh mục tại thời điểm phát sinh. |
| `product_family` | Nhóm sản phẩm: `ELECTRONICS`, `FOOD`, ... | Nhóm dùng cho so sánh; lưu cả mã chưa ánh xạ. |
| `region_code` | Khu vực giao hàng chuẩn hóa | Phải phân biệt với khu vực của kho hoặc cửa hàng. |
| `quantity`, `unit_price` | Số lượng và đơn giá | Dùng kiểm tra miền và phép tính. |
| `reported_line_amount` | Tổng tiền dòng hàng do nguồn khai báo | Dùng kiểm tra nhất quán theo công thức đã quy định. |
| `currency` | Mã tiền tệ | Quy ước tiền tệ và làm tròn phải thống nhất. |
| `source_updated_at`, `ingested_at` | Thời điểm cập nhật nguồn và nhận vào pipeline | Dùng đo độ trễ tiếp nhận. |

**Giả định dữ liệu:** bảng lưu một snapshot cho mỗi `batch_id`, và trong snapshot, mỗi khóa `(source_system, line_id)` phải xuất hiện đúng một lần. Nếu thực tế lưu CDC chứa nhiều lần cập nhật hợp lệ, phải kiểm tra trên phiên bản hiện hành hoặc đưa `event_version` vào khóa. Không được dùng quy tắc uniqueness của snapshot cho một luồng sự kiện nhiều phiên bản.

### Chọn cách nhóm có ý nghĩa

| Chiều | Câu hỏi điều tra | Sai lầm dễ gặp |
|---|---|---|
| Nguồn | API đối tác nào thường gửi thiếu mã hàng? | Gộp mọi đối tác vào một mã `PARTNER`, mất thông tin nhà cung cấp gây lỗi. |
| Sản phẩm | Nhóm hàng nào thường sai số tiền hoặc thiếu đơn vị tính? | Dùng danh mục sản phẩm *hiện tại* để gán lại lịch sử, khiến chỉ số tháng trước biến động khó giải thích. |
| Khu vực | Vùng giao hàng nào có dữ liệu địa chỉ không đầy đủ? | Trộn vùng giao hàng và vùng cửa hàng, hoặc so sánh vùng có múi giờ khác mà không chuẩn hóa. |
| Giao nhau | `WEB × ELECTRONICS × SOUTH` có vấn đề gì? | Chia quá nhỏ tạo nhiều nhóm chỉ có một vài bản ghi, tỷ lệ thiếu ổn định. |

Với **data product**, thay `product_code/product_family` bằng `data_product_id` hoặc `dataset_id`; ví dụ so sánh chất lượng của bộ dữ liệu `customer_360` và `sales_mart` ở các nguồn và khu vực. Không trộn mã SKU với mã data product trong cùng một cột phân nhóm nếu chưa có mô hình phân cấp rõ ràng.

### Chuẩn hóa khóa nhóm trước khi đánh giá

Một số nguồn có thể gửi `HCM`, `Ho Chi Minh`, `TP.HCM` cho cùng một địa bàn. Nhóm cần một **bảng ánh xạ có hiệu lực theo thời gian**, quy tắc chuẩn Unicode/viết hoa và bản lưu giá trị gốc để truy vết. Khu vực cần có mức phân cấp rõ ràng, ví dụ `country → province → sales_region`; tên vùng kinh doanh có thể thay đổi theo cơ cấu tổ chức.

Đặc biệt, không loại hàng thiếu `region_code` hoặc `product_family` trước khi tổng hợp: điều này khiến **completeness trông tốt giả**. Hãy đưa chúng vào nhóm riêng như `UNKNOWN_REGION`, `UNKNOWN_PRODUCT`, đồng thời đo tỷ lệ ánh xạ thành công. Một nguồn trống cũng nên vào nhóm `UNKNOWN_SOURCE` và được đánh dấu lỗi.

## 3. Định nghĩa sáu chiều chất lượng trong từng nhóm

Các chỉ số phải có **quy tắc, tử số, mẫu số, đơn vị, phạm vi và thời điểm đo**. Với nhóm `g` gồm `N_g` dòng đủ điều kiện đo:

\[
\mathrm{PassRate}_{g,r} = 100 \times \frac{\#\{\text{dòng thuộc }g\text{ vượt qua quy tắc }r\}}{N_g}
\]

Quy tắc có thể có **population riêng**. Ví dụ, kiểm tra accuracy đối soát với chứng từ chỉ áp dụng cho các dòng có chứng từ đáng tin; mẫu số của accuracy là **số dòng đã được đối soát**, không phải tất cả dòng.

| Chiều chất lượng | Quy tắc minh họa theo nhóm | Đặc điểm cần lưu ý |
|---|---|---|
| **Đầy đủ (completeness)** | Có `source_system`, `line_id`, `product_code`, `region_code` bắt buộc. | Nhóm `UNKNOWN_*` cần xuất hiện trong kết quả; không “lọc sạch” trước khi đo. |
| **Hợp lệ (validity)** | `quantity > 0`, `unit_price >= 0`, mã tiền thuộc danh mục hỗ trợ. | Quy tắc miền có thể khác theo ngành hàng; ghi rõ ngoại lệ. |
| **Chính xác (accuracy)** | Giá trị tiền khớp chứng từ nguồn đã xác minh. | Không thể chứng minh chỉ bằng việc đúng schema hoặc đúng công thức nội bộ. |
| **Nhất quán (consistency)** | `reported_line_amount` khớp `quantity × unit_price` theo hợp đồng nghiệp vụ. | Công thức thực tế có thể có thuế, giảm giá, phí và nhiều tiền tệ. |
| **Duy nhất (uniqueness)** | Không trùng khóa `(batch_id, source_system, line_id)`. | Phải tính trùng trên **toàn bộ tập liên quan trước khi tách nhóm**. |
| **Kịp thời (timeliness)** | `ingested_at − source_updated_at ≤ 30 phút` và không có timestamp thiếu/sai chiều. | Cần đo thêm độ mới của bản dữ liệu đã công bố, vì nhận đúng hạn chưa đảm bảo dashboard mới. |

Đừng gộp sáu chiều thành một “điểm chất lượng” nếu chưa có trọng số, quy tắc tổng hợp và mức quan trọng nghiệp vụ. Một nhóm có 100% hợp lệ nhưng 0% kịp thời vẫn có thể không dùng được cho vận hành thời gian thực.

## 4. Thiết kế báo cáo phân nhóm nhiều cấp

Nên bắt đầu từ chỉ số toàn bộ tập để biết quy mô, sau đó phân rã:

`Toàn bộ → theo nguồn → theo sản phẩm → theo khu vực → theo (nguồn, sản phẩm, khu vực)`

Đây là các **góc nhìn song song**; không thể lấy các dòng tổng hợp theo nguồn cộng trực tiếp với dòng tổng hợp theo sản phẩm, bởi chúng đều đếm lại cùng các bản ghi.

```mermaid
flowchart TD
    A["Dataset / Batch"] --> B["Chỉ số tổng thể"]
    A --> C["Theo nguồn"]
    A --> D["Theo nhóm sản phẩm"]
    A --> E["Theo khu vực"]
    C --> F["Nhóm giao nhau: nguồn × sản phẩm × khu vực"]
    D --> F
    E --> F
    F --> G["Drill down: dòng lỗi, rule_id, batch_id"]
    G --> H["Owner nguồn / sản phẩm / khu vực"]
```

Ví dụ minh họa về **tỷ lệ nhận đúng hạn** (các tỷ lệ đã được tính trên từng nhóm):

| Nguồn | Số dòng | Đạt đúng hạn | Tỷ lệ |
|---|---:|---:|---:|
| `WEB` | 10.000 | 9.000 | 90,00% |
| `POS` | 4.000 | 3.980 | 99,50% |
| `PARTNER` | 200 | 200 | 100,00% |
| **Toàn bộ** | **14.200** | **13.180** | **92,82%** |

Tỷ lệ toàn bộ được tính từ tổng tử số / tổng mẫu số: `13.180 / 14.200 ≈ 92,82%`. **Không** lấy trung bình cộng đơn giản của 90%, 99,5% và 100%, vì ba nguồn có quy mô rất khác nhau. Trung bình không trọng số (96,5%) trả lời một câu hỏi khác: “trung bình tỷ lệ của ba nguồn”, chứ không phải “tỷ lệ dòng đạt”.

Ngoài số dòng, biểu đồ hoặc dashboard nên hiển thị **mức độ ảnh hưởng**: số bản ghi lỗi, số khách hàng/đơn bị ảnh hưởng, độ trễ, mức quan trọng của nhóm và xu hướng so với các kỳ tương đương. Nếu một nguồn chỉ có 5 dòng, tỷ lệ 80% có thể phản ánh đúng một lỗi, nhưng cần hiển thị `n=5` và cảnh báo độ tin cậy trước khi xếp hạng nhóm.

## 5. SQL: kiểm tra và tổng hợp theo ba chiều

Ví dụ sử dụng **PostgreSQL**, bảng `stg_order_lines` theo grain và schema mục 2. `:batch_id` là tham số job; điều kiện thời gian và danh mục tiền tệ chỉ là giả định minh họa. Query tính cờ đạt/không đạt theo từng dòng rồi tổng hợp theo ba chiều. Dấu cờ `0` bao gồm cả giá trị thiếu (`NULL`), tránh bỏ qua lỗi do logic ba giá trị của SQL.

```sql
WITH scoped AS (
    SELECT *
    FROM stg_order_lines
    WHERE batch_id = :batch_id
),
keyed AS (
    SELECT s.*,
           COUNT(*) OVER (
               PARTITION BY batch_id, source_system, line_id
           ) AS key_occurrences
    FROM scoped AS s
),
checks AS (
    SELECT
        COALESCE(NULLIF(BTRIM(source_system), ''), 'UNKNOWN_SOURCE')
            AS source_group,
        COALESCE(NULLIF(BTRIM(product_family), ''), 'UNKNOWN_PRODUCT')
            AS product_group,
        COALESCE(NULLIF(BTRIM(region_code), ''), 'UNKNOWN_REGION')
            AS region_group,
        CASE
            WHEN NULLIF(BTRIM(source_system), '') IS NOT NULL
             AND NULLIF(BTRIM(line_id), '') IS NOT NULL
             AND NULLIF(BTRIM(product_code), '') IS NOT NULL
             AND NULLIF(BTRIM(product_family), '') IS NOT NULL
             AND NULLIF(BTRIM(region_code), '') IS NOT NULL
            THEN 1 ELSE 0
        END AS completeness_ok,
        CASE
            WHEN quantity > 0 AND unit_price >= 0
             AND currency IN ('VND', 'USD')
            THEN 1 ELSE 0
        END AS validity_ok,
        CASE
            WHEN reported_line_amount IS NOT NULL
             AND quantity > 0 AND unit_price >= 0
             AND ABS(reported_line_amount - quantity * unit_price) <= 0.01
            THEN 1 ELSE 0
        END AS consistency_ok,
        CASE
            WHEN NULLIF(BTRIM(source_system), '') IS NOT NULL
             AND NULLIF(BTRIM(line_id), '') IS NOT NULL
             AND key_occurrences = 1
            THEN 1 ELSE 0
        END AS uniqueness_ok,
        CASE
            WHEN source_updated_at IS NOT NULL
             AND ingested_at IS NOT NULL
             AND ingested_at >= source_updated_at
             AND ingested_at - source_updated_at
                 <= INTERVAL '30 minutes'
            THEN 1 ELSE 0
        END AS timeliness_ok
    FROM keyed
)
SELECT
    source_group, product_group, region_group,
    COUNT(*) AS rows_checked,
    SUM(1 - completeness_ok) AS incomplete_rows,
    SUM(1 - uniqueness_ok) AS non_unique_key_rows,
    ROUND(100.0 * AVG(completeness_ok), 2)
        AS completeness_pct,
    ROUND(100.0 * AVG(validity_ok), 2)
        AS validity_pct,
    ROUND(100.0 * AVG(consistency_ok), 2)
        AS consistency_pct,
    ROUND(100.0 * AVG(uniqueness_ok), 2)
        AS uniqueness_pct,
    ROUND(100.0 * AVG(timeliness_ok), 2)
        AS timeliness_pct
FROM checks
GROUP BY source_group, product_group, region_group
ORDER BY timeliness_pct ASC, rows_checked DESC;
```

**Cách đọc đúng kết quả:**

1. Query chỉ tạo nhóm có ít nhất một dòng. **Batch hoàn toàn rỗng không sinh nhóm**; cần kiểm tra riêng số dòng nhận được so với manifest/lịch đến. Một nhóm được kỳ vọng nhưng không có dòng cũng cần phát hiện bằng cách đối chiếu danh sách nhóm kỳ vọng.
2. Tỷ lệ uniqueness là **tỷ lệ dòng có khóa duy nhất trong snapshot**, không phải tỷ lệ khóa phân biệt. Hai dòng cùng khóa đều được đánh dấu không đạt.
3. Cờ trùng được tính **trước khi phân nhóm**. Nếu hai dòng trùng khóa có `product_family` hoặc `region_code` khác nhau, cả hai vẫn bị phát hiện. Nếu tính `COUNT(*)` theo khóa ngay trong từng nhóm, lỗi này dễ bị che mất.
4. `consistency_pct` mới kiểm tra công thức nội bộ, **không được đổi tên thành accuracy**. Giả định công thức chưa có giảm giá, thuế/phí, và ngưỡng 0,01 chưa thích hợp với mọi tiền tệ. Công thức và chính sách làm tròn phải được điều chỉnh theo hợp đồng nghiệp vụ.
5. Cần kiểm tra giá trị `UNKNOWN_*`, các trường `NULL` và phân bố nhóm. Nếu ánh xạ tên nguồn/sản phẩm/khu vực chưa được chuẩn hóa, các nhóm vẫn có thể bị chia sai.

### Chỉ số accuracy cần tập đối soát riêng

Giả sử bảng `verified_lines` chứa đúng **một chứng từ đã xác minh** cho mỗi khóa `(batch_id, source_system, line_id)` với cột `verified_amount` và `is_approved`; phải bảo đảm uniqueness của bảng tham chiếu trước khi join. Trường hợp có hai dòng nguồn cùng khóa được xem là lỗi uniqueness, cần loại khỏi phép đối soát một-một và điều tra riêng.

```sql
WITH source_keys AS (
    SELECT
        batch_id, source_system, line_id,
        COUNT(*) AS source_rows,
        MAX(product_family) AS product_family,
        MAX(region_code) AS region_code,
        MAX(reported_line_amount) AS reported_line_amount
    FROM stg_order_lines
    WHERE batch_id = :batch_id
      AND NULLIF(BTRIM(source_system), '') IS NOT NULL
      AND NULLIF(BTRIM(line_id), '') IS NOT NULL
    GROUP BY batch_id, source_system, line_id
),
audited AS (
    SELECT s.source_system,
           COALESCE(NULLIF(BTRIM(s.product_family), ''),
                    'UNKNOWN_PRODUCT') AS product_group,
           COALESCE(NULLIF(BTRIM(s.region_code), ''),
                    'UNKNOWN_REGION') AS region_group,
           CASE
               WHEN ABS(s.reported_line_amount - v.verified_amount)
                    <= 0.01
               THEN 1 ELSE 0
           END AS accurate
    FROM source_keys AS s
    JOIN verified_lines AS v
      ON v.batch_id = s.batch_id
     AND v.source_system = s.source_system
     AND v.line_id = s.line_id
    WHERE s.source_rows = 1
      AND v.is_approved = TRUE
      AND s.reported_line_amount IS NOT NULL
      AND v.verified_amount IS NOT NULL
)
SELECT source_system, product_group, region_group,
       COUNT(*) AS audited_rows,
       SUM(accurate) AS accurate_rows,
       ROUND(100.0 * AVG(accurate), 2) AS accuracy_pct
FROM audited
GROUP BY source_system, product_group, region_group;
```

**Accuracy chỉ được công bố cho tập đã đối soát.** Bên cạnh `accuracy_pct` phải công bố `audited_rows` và **độ bao phủ đối soát** (số dòng được đối soát / số dòng thuộc phạm vi kỳ vọng). Nếu chỉ kiểm tra những dòng dễ xác minh, mẫu có thể thiên lệch và không đại diện cho toàn nhóm. Chứng từ còn phải cùng định nghĩa số tiền, tiền tệ và thời điểm hiệu lực.

### Tổng hợp các cấp mà không đếm trùng

Để tạo dashboard, có thể lưu cờ dòng đạt từ CTE `checks` vào một bảng chỉ số trung gian với `batch_id`, `rule_version` và chiều nhóm chuẩn hóa, rồi chạy `GROUPING SETS`:

```sql
-- group_quality_flags chứa một hàng mỗi dòng nguồn trong snapshot
-- và có source_group, product_group, region_group, timeliness_ok.
SELECT
    CASE WHEN GROUPING(source_group) = 1
         THEN 'ALL_SOURCES' ELSE source_group END AS source_group,
    CASE WHEN GROUPING(product_group) = 1
         THEN 'ALL_PRODUCTS' ELSE product_group END AS product_group,
    CASE WHEN GROUPING(region_group) = 1
         THEN 'ALL_REGIONS' ELSE region_group END AS region_group,
    COUNT(*) AS rows_checked,
    ROUND(100.0 * AVG(timeliness_ok), 2) AS timeliness_pct
FROM group_quality_flags
WHERE batch_id = :batch_id
GROUP BY GROUPING SETS (
    (),
    (source_group),
    (product_group),
    (region_group),
    (source_group, product_group, region_group)
);
```

`ALL_*` là ký hiệu của mức tổng hợp, còn `UNKNOWN_*` là giá trị thiếu thực sự. **Không gộp hai loại này.** Nếu lưu nhiều mức tổng hợp chung một bảng, thêm trường `aggregation_level` hoặc dùng các cờ `GROUPING` để tránh dashboard cộng nhầm các hàng đã tổng hợp.

## 6. Java: gom nhóm kết quả kiểm tra và bảo toàn mẫu số

Trong một pipeline Java, bước đầu kiểm tra từng bản ghi theo quy tắc, đồng thời tính uniqueness trên **toàn batch** hoặc bằng ràng buộc lưu trữ phù hợp. Bước sau mới gom theo ba chiều. Ví dụ Java 17 sau nhận danh sách `Observation` có các cờ đã được tính và đếm tỷ lệ theo nhóm; `accurate` là `null` khi dòng chưa có chứng cứ đối soát.

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class GroupQualityMetrics {
    record Flags(
        boolean complete,
        boolean valid,
        Boolean accurate,    // null = chưa đối soát
        boolean consistent,
        boolean unique,
        boolean timely
    ) {}

    record Observation(
        String source, String productFamily, String region,
        Flags flags
    ) {}

    record GroupKey(String source, String product, String region) {}

    static String groupValue(String value, String unknown) {
        return value == null || value.isBlank()
            ? unknown : value.trim();
    }

    static double percent(long passed, long eligible) {
        // NaN = không có đủ mẫu số để công bố tỷ lệ
        return eligible == 0 ? Double.NaN : 100.0 * passed / eligible;
    }

    static void report(List<Observation> observations) {
        Map<GroupKey, List<Observation>> groups =
            observations.stream().collect(Collectors.groupingBy(
                o -> new GroupKey(
                    groupValue(o.source(), "UNKNOWN_SOURCE"),
                    groupValue(o.productFamily(), "UNKNOWN_PRODUCT"),
                    groupValue(o.region(), "UNKNOWN_REGION")
                )
            ));

        groups.forEach((key, rows) -> {
            long total = rows.size();
            long complete = rows.stream()
                .filter(o -> o.flags().complete()).count();
            long timely = rows.stream()
                .filter(o -> o.flags().timely()).count();
            long audited = rows.stream()
                .filter(o -> o.flags().accurate() != null).count();
            long accurate = rows.stream()
                .filter(o -> Boolean.TRUE.equals(o.flags().accurate()))
                .count();

            System.out.printf(
                "%s | n=%d | completeness=%.2f%%"
                  + " | timeliness=%.2f%% | accuracy=%.2f%% (audited=%d)%n",
                key, total,
                percent(complete, total),
                percent(timely, total),
                percent(accurate, audited), audited
            );
        });
    }
}
```

Trong hệ thống thật, kết quả nên được lưu dưới dạng **số đạt và số đủ điều kiện**, thay vì chỉ lưu phần trăm đã làm tròn. Như vậy mới tính được tỷ lệ có trọng số khi gộp nhóm. `NaN` trong ví dụ thể hiện *chưa đo được*; khi ghi ra cơ sở dữ liệu hoặc API, nên chuyển thành `NULL` / “N/A” theo hợp đồng dữ liệu, không tự coi là đạt 100%.

**Lưu ý khi tăng quy mô:** ví dụ này gom toàn bộ dữ liệu vào bộ nhớ để dễ học. Với pipeline lớn, SQL aggregation, stream aggregation theo khóa và cửa sổ, hoặc công cụ xử lý phân tán sẽ phù hợp hơn. Nếu tái xử lý dữ liệu, phải bảo đảm batch idempotent để số bản ghi không bị cộng hai lần.

## 7. Giám sát bất thường theo nhóm mà vẫn giữ bối cảnh

Một ngưỡng chung, ví dụ `timeliness >= 95%`, là điểm bắt đầu nhưng chưa đủ. Phân nhóm cho phép phát hiện:

1. **Sự cố theo nguồn:** đối tác chuyển API phiên bản mới, làm tỷ lệ thiếu `product_code` tăng riêng tại `PARTNER`.
2. **Sự cố theo sản phẩm:** nhóm hàng cân ký chuyển đơn vị từ gram sang kilogram, làm nhiều dòng sai `quantity` và `reported_line_amount`.
3. **Sự cố theo khu vực:** dịch vụ ánh xạ địa chỉ thiếu mã tỉnh mới, tạo đột biến `UNKNOWN_REGION`.
4. **Sự cố giao nhau:** lỗi chỉ xảy ra ở `WEB × ELECTRONICS × SOUTH`, dù thống kê riêng theo `WEB` hoặc `SOUTH` vẫn gần như bình thường.

Cần so cùng **mùa vụ, ngày trong tuần, khung giờ và phiên bản pipeline**; ví dụ so chiều thứ Hai với chiều thứ Hai tuần trước, không mặc nhiên so với đêm Chủ Nhật. Nếu doanh số một khu vực vừa tăng đột ngột, lượng lỗi tuyệt đối có thể tăng dù *tỷ lệ* lỗi không đổi. Nên theo dõi đồng thời:

- `rows_checked`, `failed_rows`, `pass_rate` và số lượng nhóm không phát sinh dữ liệu theo lịch kỳ vọng.
- Mức thay đổi so với baseline của **chính nhóm đó**; nhóm ít dữ liệu cần ngưỡng tối thiểu hoặc khoảng tin cậy thích hợp.
- Tỷ lệ bản ghi `UNKNOWN_SOURCE`, `UNKNOWN_PRODUCT`, `UNKNOWN_REGION` và tỷ lệ ánh xạ danh mục thành công.
- Độ trễ tiếp nhận và độ mới bản dữ liệu **đã công bố**; nguồn có thể gửi đúng giờ nhưng job tổng hợp khu vực bị kẹt.
- Số vi phạm theo `rule_id` và `rule_version` để phân biệt lỗi dữ liệu với tác động khi thay đổi quy tắc.

Một ví dụ về sự khác nhau giữa hai loại cảnh báo:

| Quan sát | Kết luận ban đầu | Hành động |
|---|---|---|
| `WEB × FOOD × NORTH`: 5 dòng, 1 dòng lỗi → 80% đạt | Nhóm quá nhỏ để kết luận xu hướng. | Giữ cảnh báo nếu lỗi nghiêm trọng; hiển thị `n=5` và xem thêm kỳ tương đương. |
| `WEB × FOOD × NORTH`: 5.000 dòng, 1.000 dòng lỗi → 80% đạt | Vấn đề rõ rệt ở quy mô lớn. | Ưu tiên điều tra nguồn/biến đổi, kiểm tra batch bị ảnh hưởng. |
| `PARTNER`: không có dòng nào trong kỳ dự kiến | Thiếu dữ liệu toàn bộ nhóm; không được tính 100% đạt. | Kiểm tra lịch giao tệp, manifest, trạng thái kết nối và owner. |

Khi phân nhóm tạo quá nhiều tổ hợp, áp dụng mức tối thiểu dữ liệu cho biểu đồ, ưu tiên các nhóm trọng yếu, và drill down theo yêu cầu. **Không ẩn các lỗi nghiêm trọng** chỉ vì nhóm có ít dòng; riêng các chỉ số thống kê có thể đánh dấu “chưa đủ mẫu”.

## 8. Quality gate và xử lý bản ghi lỗi theo tác động

Kết quả phân nhóm cần dẫn đến quyết định vận hành: **publish, publish kèm cảnh báo, cô lập bản ghi hay chặn phần dữ liệu chịu ảnh hưởng**. Ví dụ chính sách do data owner thống nhất:

| Điều kiện | Quyết định minh họa |
|---|---|
| Thiếu `line_id`, trùng khóa nghiệp vụ hoặc tiền âm | Cách ly dòng lỗi; có thể chặn bảng tổng hợp phụ thuộc cho tới khi reconciled. |
| Mã khu vực chưa ánh xạ | Lưu vào `UNKNOWN_REGION` và hàng đợi xử lý mapping; nếu báo cáo theo vùng là mục đích chính, chặn công bố phần liên quan. |
| Một nhóm trọng yếu có `timeliness < 95%` với đủ mẫu | Cảnh báo trực tiếp cho owner nguồn, nêu batch, nhóm và mức ảnh hưởng. |
| Tập khu vực kỳ vọng không xuất hiện trong batch | Cảnh báo thiếu dữ liệu / SLA, không đánh dấu “không có lỗi”. |
| Một nhóm ít dữ liệu vi phạm rule mang tính rủi ro cao | Cảnh báo dựa trên sự kiện/lỗi cụ thể, không chỉ dựa vào tỷ lệ phần trăm. |

Mỗi sự cố nên giữ `dataset_id`, `batch_id`, `source_group`, `product_group`, `region_group`, `rule_id`, `rule_version`, `rows_checked`, `failed_rows`, mức nghiêm trọng và `owner`. Với bản ghi lỗi, giữ tham chiếu đến payload gốc và thời điểm kiểm tra; bảo vệ thông tin cá nhân theo quyền truy cập. Khi replay, khóa idempotency phải ngăn sự kiện/dòng đơn bị cộng hai lần.

**Ranh giới trách nhiệm:** owner của hệ thống nguồn sửa dữ liệu phát sinh, owner danh mục sản phẩm/khu vực xác nhận mapping, đội dữ liệu vận hành rule và pipeline, còn người phụ trách sản phẩm dữ liệu quyết định điều kiện được công bố. Một lỗi có thể cần nhiều đội cùng xử lý nhưng phải có một đầu mối chịu trách nhiệm chính.

## 9. Bài thực hành: truy ra nhóm chất lượng thấp

Giả sử nhóm phân tích chuẩn bị dashboard doanh thu ngày, sử dụng dữ liệu từ `WEB` và `POS` cho hai họ sản phẩm `FOOD`, `ELECTRONICS` và hai vùng `NORTH`, `SOUTH`. Dataset có 20.000 dòng đầu vào trong batch `B-1209`. Hệ thống có các quy tắc:

- **DQ-COMP:** đủ khóa dòng, mã SKU, họ sản phẩm và mã vùng.
- **DQ-VAL:** `quantity > 0`, `unit_price >= 0`, mã tiền hợp lệ.
- **DQ-UNIQ:** khóa dòng không trùng trong snapshot, bất kể kết quả gán nhóm.
- **DQ-CONS:** số tiền báo cáo khớp công thức của hợp đồng.
- **DQ-TIME:** thay đổi nguồn đến staging trong vòng 30 phút.
- **DQ-ACC:** đối soát với chứng từ tin cậy, chỉ cho các dòng đủ điều kiện audit.

Số liệu rút gọn cho quy tắc `DQ-TIME`:

| Nguồn | Nhóm sản phẩm | Vùng | Số dòng | Đúng hạn |
|---|---|---|---:|---:|
| `WEB` | `FOOD` | `NORTH` | 4.000 | 3.960 |
| `WEB` | `FOOD` | `SOUTH` | 3.000 | 2.970 |
| `WEB` | `ELECTRONICS` | `NORTH` | 3.000 | 2.940 |
| `WEB` | `ELECTRONICS` | `SOUTH` | 2.000 | 1.400 |
| `POS` | `FOOD` | `NORTH` | 3.000 | 2.985 |
| `POS` | `FOOD` | `SOUTH` | 2.000 | 1.990 |
| `POS` | `ELECTRONICS` | `NORTH` | 2.000 | 1.980 |
| `POS` | `ELECTRONICS` | `SOUTH` | 1.000 | 990 |
| **Tổng** | | | **20.000** | **19.215** |

Các nhiệm vụ:

1. Tính `timeliness_pct` toàn bộ và theo từng nguồn. Xác định nhóm giao nhau gây phần lớn lỗi.
2. Viết SQL trả về `source_group`, `product_group`, `region_group`, `rows_checked`, `failed_rows`, `timeliness_pct` và sắp theo **số dòng lỗi giảm dần**.
3. Giả sử `WEB × ELECTRONICS × SOUTH` có 80 dòng trùng khóa nhưng mỗi dòng thuộc một `region_code` khác nhau ở hai bản ghi nguồn. Giải thích vì sao phải tính uniqueness trước phân nhóm.
4. Giả sử một mã khu vực mới không nằm trong danh mục mapping. Thiết kế nhóm `UNKNOWN_REGION`, chỉ số mapping coverage và người chịu trách nhiệm sửa.
5. Viết Java gom các cờ chất lượng theo ba chiều. Trình bày cách trả accuracy “N/A” khi không có dòng đối soát.
6. Đề xuất điều kiện cảnh báo cho nhóm trọng yếu và cơ chế phân biệt **nhóm thiếu hoàn toàn** với **nhóm có dữ liệu nhưng nhiều lỗi**.

**Kết quả để tự kiểm tra:** toàn bộ có `19.215/20.000 = 96,075%` đúng hạn (làm tròn hai chữ số: **96,08%**). Nhóm `WEB × ELECTRONICS × SOUTH` có `1.400/2.000 = 70%`, gây **600/785** dòng trễ của cả tập, tương đương khoảng **76,43% số dòng trễ**. Nguồn `WEB` có `11.270/12.000 ≈ 93,92%` và `POS` có `7.945/8.000 ≈ 99,31%`. Vì vậy điều tra nhóm giao nhau hiệu quả hơn chỉ nhìn tỷ lệ chung.

## 10. Checklist trước khi công bố bảng đánh giá

1. **Định nghĩa:** xác nhận grain, khóa nghiệp vụ, nguồn và thời điểm của snapshot; giải thích cụ thể ý nghĩa “sản phẩm” và “khu vực”.
2. **Phạm vi:** có danh sách nhóm kỳ vọng, phân biệt nhóm thiếu dữ liệu với nhóm chất lượng tốt; giữ `UNKNOWN_*` trong thống kê.
3. **Quy tắc:** đo sáu chiều theo mục đích dùng; accuracy có nguồn đối soát, uniqueness đúng phạm vi, timeliness có SLA rõ ràng.
4. **Mẫu số:** hiển thị số dòng, số đạt, số lỗi và số đủ điều kiện; không lấy trung bình tỷ lệ nhóm như tỷ lệ tổng.
5. **So sánh:** chuẩn hóa danh mục, phiên bản mapping và thời gian; kiểm soát nhóm nhỏ, mùa vụ và thay đổi schema.
6. **Hành động:** báo cáo dẫn tới batch/rule/owner cụ thể, có quality gate, quarantine, replay idempotent và phản hồi tới hệ thống nguồn.

Khi hoàn thành các bước trên, nhóm vận hành có thể chuyển từ câu hỏi chung “dữ liệu này có tốt không?” sang câu hỏi có thể xử lý được: **“Nguồn nào, nhóm sản phẩm nào, khu vực nào đang vi phạm quy tắc nào, ảnh hưởng bao nhiêu dòng và ai sẽ khắc phục?”** Đó là giá trị của phân nhóm đánh giá trong quản trị chất lượng dữ liệu xuyên suốt quá trình thu thập, xử lý và khai thác.
