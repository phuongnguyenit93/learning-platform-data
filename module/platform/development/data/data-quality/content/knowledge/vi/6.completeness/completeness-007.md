# Nhận diện dữ liệu thiếu có hệ thống qua phân tích theo nhóm

Một bảng đơn hàng có tỷ lệ thiếu `customer_id` chỉ **1,58%**. Con số tổng thể có thể trông chấp nhận được, nhưng nếu riêng nguồn đối tác bị thiếu **14%** và một khu vực trong nguồn này bị thiếu tới **60%**, vấn đề không còn là một vài giá trị rỗng ngẫu nhiên. Có thể đang tồn tại lỗi mapping, biểu mẫu thu thập không đồng nhất hoặc một nhánh pipeline bỏ sót dữ liệu.

Bài học thuộc chương **Tính đầy đủ** của mô-đun **DATA_QUALITY**. Mô-đun đánh giá dữ liệu dựa trên **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**; người học sử dụng data profiling, SQL/Java, quy tắc có ngưỡng, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline. Nội dung này tập trung vào một kỹ năng thiết yếu: **phát hiện dữ liệu thiếu tập trung ở những nhóm cụ thể và giải thích nguyên nhân có bằng chứng**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thiếu giá trị trong bản ghi**, **thiếu bản ghi hoàn toàn** và **thiếu dữ liệu theo ngữ cảnh nghiệp vụ**.
2. Chọn nhóm phân tích phù hợp: nguồn, kênh, vùng, loại khách hàng, thời gian, phiên bản ứng dụng hoặc bước pipeline.
3. Viết SQL tính **tử số, mẫu số và tỷ lệ thiếu theo từng nhóm**, kể cả nhóm có thông tin phân loại bị thiếu.
4. Phát hiện sự tập trung lỗi và sự thay đổi cơ cấu nhóm khiến chỉ số tổng thể đánh lạc hướng.
5. So sánh với baseline, ngưỡng nghiệp vụ và kiểm tra quy mô mẫu trước khi phát cảnh báo.
6. Dùng Java 17+ để gom chỉ số theo nhóm và thiết kế quy trình cách ly, truy vết, xử lý và giám sát lỗi.

## 2. Thế nào là dữ liệu thiếu có hệ thống?

**Thiếu dữ liệu (missing data)** là trạng thái thông tin cần thiết không có mặt trong phạm vi đã thống nhất. Nó có nhiều biểu hiện:

| Biểu hiện | Ví dụ | Cách nhận diện |
|---|---|---|
| `NULL` thật | Cột `customer_id` là `NULL` | `IS NULL` |
| Chuỗi rỗng/khoảng trắng | `customer_id = ''` hoặc `'   '` | `NULLIF(BTRIM(customer_id), '') IS NULL` |
| Giá trị giả | `'N/A'`, `'UNKNOWN'`, `'-'` | Chuẩn hóa theo từ điển giá trị giả đã duyệt |
| Thiếu có điều kiện | Đơn của khách đã đăng ký thiếu mã khách; khách vãng lai được phép không có mã | Quy tắc `required_when` theo nghiệp vụ |
| Thiếu bản ghi | Nguồn thông báo 20.500 sự kiện nhưng hệ thống chỉ nhận 20.000 | Đối chiếu manifest, watermark, khóa/sự kiện đầu cuối |
| Thiếu một phần tập dữ liệu | Không nhận dữ liệu từ một vùng hoặc phiên bản ứng dụng | Đối chiếu số lượng theo nhóm và danh mục nguồn kỳ vọng |

**Thiếu có hệ thống** ở đây là *mẫu hình thiếu có liên hệ rõ rệt với nguồn, nhóm hoặc hoàn cảnh*, chẳng hạn tập trung ở một API, khu vực, phiên bản mobile hay khoảng giờ. Phân tích nhóm có thể chỉ ra nơi cần điều tra; **nó chưa chứng minh quan hệ nhân quả** giữa nhóm và lỗi.

### 2.1. Ba cơ chế thiếu trong phân tích thống kê

Trong thống kê, có ba khái niệm thường dùng để suy nghĩ về cơ chế thiếu:

- **MCAR – Missing Completely At Random:** xác suất thiếu không phụ thuộc vào giá trị quan sát được lẫn giá trị chưa quan sát, theo mô hình giả định.
- **MAR – Missing At Random:** sau khi điều kiện hóa trên các biến đã quan sát, xác suất thiếu không còn phụ thuộc vào chính phần giá trị bị thiếu.
- **MNAR – Missing Not At Random:** ngay cả sau khi xét biến quan sát, việc thiếu vẫn phụ thuộc vào giá trị chưa quan sát hoặc một cơ chế chưa được giải thích.

Ví dụ: thiếu `income` chủ yếu ở nhóm sử dụng một phiên bản form có lỗi là dấu hiệu về **cơ chế thu thập**, có thể phân tích qua biến `form_version`. Người có thu nhập rất cao chủ động bỏ qua câu hỏi lại có thể tạo cơ chế khác. **Không thể khẳng định MCAR/MAR/MNAR chỉ từ một bảng tỷ lệ theo nhóm**; cần thêm thông tin về quy trình thu thập, dữ liệu độc lập và giả định thống kê. Trong công việc Data Quality, mục tiêu thực tế trước tiên là **phát hiện, khoanh vùng và khắc phục**.

### 2.2. Thiếu về mặt hiện diện và thiếu về mặt sử dụng

Giả sử `customer_id` được phép trống với khách vãng lai (`GUEST`), nhưng bắt buộc với khách đã đăng ký (`REGISTERED`). Nếu tính tỷ lệ thiếu trên **mọi đơn hàng**, chỉ số có thể tăng mạnh khi số khách vãng lai tăng, dù chất lượng thu thập không xấu đi.

Quy tắc thích hợp là:

> Trong các đơn có `customer_type = 'REGISTERED'`, `customer_id` phải khác `NULL` và khác chuỗi trắng sau chuẩn hóa. Đơn `GUEST` nằm ngoài mẫu số của quy tắc này.

Việc `customer_type` bị thiếu hoặc có mã ngoài miền phải được đo bằng **quy tắc riêng**. Không tự suy diễn rằng bản ghi không rõ loại khách hàng là `GUEST` để loại khỏi mẫu số.

## 3. Thiết kế chỉ số trước khi phân nhóm

Mỗi chỉ số phải có một hợp đồng đo lường rõ:

| Thuộc tính | Ví dụ |
|---|---|
| `rule_id` | `REGISTERED_CUSTOMER_ID_REQUIRED` |
| Dataset | `raw_orders`, batch đã đóng |
| Mức hạt | Một dòng sự kiện đơn hàng theo `(batch_id, ingest_row_id)` |
| Tập đủ điều kiện | `customer_type = 'REGISTERED'` |
| Điều kiện thiếu | `customer_id IS NULL OR BTRIM(customer_id) = ''` |
| Tử số | Số dòng `REGISTERED` thiếu mã khách |
| Mẫu số | Tổng số dòng `REGISTERED` được kiểm tra |
| Tỷ lệ | `missing_pct = missing_rows / eligible_rows × 100` |
| Nhóm phân tích | `source_system`, `region`, `app_version`, ngày/giờ |
| Ngưỡng | Theo mục đích sử dụng và rủi ro, có phiên bản |
| Trường chứng cứ | `batch_id`, `run_id`, `rule_version`, `source_row_id` |

Nếu `eligible_rows = 0`, tỷ lệ **không xác định** (`NULL`/`NOT_MEASURED`), không tự coi là **0% lỗi**. Nếu bản ghi có thể bị lặp do JOIN, phải chọn đúng mức hạt hoặc loại trùng theo khóa đã thống nhất *trước* khi tính mẫu số; việc JOIN làm nhân bản dòng có thể thổi phồng cả tỷ lệ và số lượng.

Để phát hiện thiếu **bản ghi hoàn toàn**, phải có một mẫu số độc lập như số sự kiện trong manifest nguồn, danh mục phân vùng kỳ vọng hoặc tập khóa từ nguồn có thẩm quyền. Hồ sơ trên những dòng đã đến không thể thấy các dòng chưa bao giờ được nhận.

## 4. Tình huống xuyên suốt: đơn hàng từ hai hệ thống

Giả sử có dữ liệu:

```text
raw_orders(
    batch_id TEXT,
    ingest_row_id TEXT,
    source_system TEXT,
    region TEXT,
    app_version TEXT,
    customer_type TEXT,
    customer_id TEXT,
    order_id TEXT,
    amount_vnd NUMERIC(18,2),
    order_ts TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ
)
```

**Hợp đồng của ví dụ:**

- Một dòng là một đơn mới được nhận. `(batch_id, ingest_row_id)` định danh duy nhất một dòng nguồn; `batch_id` chỉ định kỳ xử lý đã đóng.
- `source_system` thuộc `WEB` hoặc `PARTNER`. `region` mô tả vùng bán hàng; nếu bị thiếu, nó phải tạo **một nhóm lỗi riêng**, không bị loại khỏi báo cáo.
- `customer_type` thuộc `REGISTERED` hoặc `GUEST`; chỉ `REGISTERED` bắt buộc có `customer_id`.
- `order_ts` là thời điểm tạo đơn; `ingested_at` là thời điểm tiếp nhận. Độ trễ đo trên đơn mới. Với snapshot đơn lịch sử, cần định nghĩa lại mốc thời gian.
- Số liệu mẫu dưới đây giả định **20.000 đơn `REGISTERED` đã nhận**; các nhóm đều sử dụng cùng điều kiện đủ đánh giá.

| Nguồn / nhóm | Số dòng đủ điều kiện | Dòng thiếu `customer_id` | Tỷ lệ thiếu |
|---|---:|---:|---:|
| WEB | 18.000 | 36 | 0,20% |
| PARTNER – miền Bắc | 1.600 | 40 | 2,50% |
| PARTNER – miền Nam | 400 | 240 | 60,00% |
| **PARTNER tổng** | **2.000** | **280** | **14,00%** |
| **Toàn bộ** | **20.000** | **316** | **1,58%** |

Nếu chỉ nhìn **1,58%**, có thể bỏ qua nguyên nhân rất nặng ở nhóm PARTNER – miền Nam. Nếu chỉ nhìn 60%, cũng có thể nhầm đây là toàn bộ hệ thống. Cần báo đồng thời **tử số, mẫu số, tỷ lệ và phạm vi**, rồi đánh giá tác động đến ứng dụng tiêu thụ dữ liệu.

## 5. Phân tích theo nhóm bằng PostgreSQL

Các truy vấn sau sử dụng cú pháp **PostgreSQL 15+**; `$1` là tham số `batch_id` ứng dụng truyền vào. Chúng giả định bảng `raw_orders` đang giữ một dòng trên mỗi khóa nguồn, chưa bị JOIN nhân bản.

### 5.1. Profiling theo hệ thống nguồn

```sql
WITH scoped AS (
    SELECT
        source_system,
        customer_type,
        NULLIF(BTRIM(customer_id), '') AS customer_key
    FROM raw_orders
    WHERE batch_id = $1
),
profile AS (
    SELECT
        source_system,
        COUNT(*) AS all_rows,
        COUNT(*) FILTER (
            WHERE customer_type = 'REGISTERED'
        ) AS eligible_rows,
        COUNT(*) FILTER (
            WHERE customer_type = 'REGISTERED'
              AND customer_key IS NULL
        ) AS missing_rows,
        COUNT(*) FILTER (
            WHERE customer_type IS NULL
               OR customer_type NOT IN ('REGISTERED', 'GUEST')
        ) AS invalid_customer_type_rows
    FROM scoped
    GROUP BY source_system
)
SELECT
    source_system,
    all_rows,
    eligible_rows,
    missing_rows,
    invalid_customer_type_rows,
    ROUND(
        100.0 * missing_rows / NULLIF(eligible_rows, 0), 4
    ) AS missing_pct
FROM profile
ORDER BY source_system NULLS FIRST;
```

Giải thích: `invalid_customer_type_rows` là phép đo **hợp lệ** của trường phân loại, tránh việc thiếu `customer_type` khiến dòng bị bỏ sót khỏi quy tắc completeness. `source_system = NULL` vẫn xuất hiện thành một nhóm; chính nó cần kiểm tra riêng. `all_rows` và `eligible_rows` có thể khác nhau vì đơn `GUEST` không thuộc phạm vi kiểm tra mã khách.

Trong ví dụ, hai nguồn có tỷ lệ thiếu **0,20%** và **14,00%**. Tỷ lệ của PARTNER gấp **70 lần** WEB trên dữ liệu hiện tại, nhưng đây chỉ là khác biệt quan sát, không chứng minh “nguồn PARTNER gây lỗi” khi các yếu tố khu vực, phiên bản ứng dụng hoặc cơ cấu khách hàng chưa được kiểm soát.

### 5.2. Drill-down từ nguồn đến khu vực

```sql
WITH selected AS (
    SELECT
        source_system,
        region,
        NULLIF(BTRIM(customer_id), '') AS customer_key
    FROM raw_orders
    WHERE batch_id = $1
      AND customer_type = 'REGISTERED'
)
SELECT
    source_system,
    region,
    COUNT(*) AS eligible_rows,
    COUNT(*) FILTER (
        WHERE customer_key IS NULL
    ) AS missing_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE customer_key IS NULL)
        / NULLIF(COUNT(*), 0), 2
    ) AS missing_pct
FROM selected
GROUP BY source_system, region
ORDER BY missing_pct DESC NULLS LAST, eligible_rows DESC;
```

`GROUP BY region` tạo một nhóm riêng cho giá trị `NULL`. Không dùng `WHERE region IS NOT NULL` khi đang điều tra thiếu dữ liệu: thao tác đó sẽ che khuất các dòng đồng thời thiếu vùng và mã khách hàng.

Một mẫu điều tra hiệu quả là **bắt đầu từ chỉ số tổng → theo nguồn → theo vùng → theo phiên bản ứng dụng hoặc giờ nhận**, rồi kiểm tra nhóm nào tạo ra số lỗi tuyệt đối lớn nhất. Với ví dụ trên, miền Nam có 240/316 dòng thiếu, khoảng **75,95% tổng số dòng thiếu**, dù chỉ chiếm 400/20.000 = **2%** số đơn đủ điều kiện.

### 5.3. Phát hiện nhiều trường thiếu cùng lúc

Các trường có thể thiếu **cùng một dòng**. Điều này giúp tìm lỗi payload hoặc một nhánh mapping bỏ qua nhiều thuộc tính:

```sql
WITH flags AS (
    SELECT
        source_system,
        (NULLIF(BTRIM(customer_id), '') IS NULL)
            AS missing_customer,
        (region IS NULL OR BTRIM(region) = '')
            AS missing_region,
        (order_ts IS NULL)
            AS missing_order_time
    FROM raw_orders
    WHERE batch_id = $1
      AND customer_type = 'REGISTERED'
)
SELECT
    source_system,
    COUNT(*) AS checked_rows,
    COUNT(*) FILTER (WHERE missing_customer) AS customer_missing,
    COUNT(*) FILTER (WHERE missing_region) AS region_missing,
    COUNT(*) FILTER (
        WHERE missing_customer AND missing_region
    ) AS both_customer_and_region_missing,
    COUNT(*) FILTER (
        WHERE missing_customer OR missing_region
           OR missing_order_time
    ) AS distinct_rows_with_any_missing_field
FROM flags
GROUP BY source_system
ORDER BY source_system NULLS FIRST;
```

Không cộng số lỗi ba trường rồi gọi đó là số **bản ghi lỗi khác nhau**: một dòng thiếu cả ba trường vẫn là **một** dòng cần phân loại/cách ly. Chỉ số `distinct_rows_with_any_missing_field` dùng phép OR trên cùng dòng.

### 5.4. Phân tích theo ngày và phiên bản ứng dụng

Một lỗi xuất hiện ngay sau khi phát hành ứng dụng thường cần kiểm tra theo `app_version` và thời gian. Ví dụ nhóm theo **ngày nhận dữ liệu tại Việt Nam**:

```sql
SELECT
    (ingested_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS ingest_day_vn,
    source_system,
    app_version,
    COUNT(*) AS eligible_rows,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(customer_id), '') IS NULL
    ) AS missing_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE NULLIF(BTRIM(customer_id), '') IS NULL
        ) / NULLIF(COUNT(*), 0), 3
    ) AS missing_pct
FROM raw_orders
WHERE customer_type = 'REGISTERED'
  AND ingested_at IS NOT NULL
  AND batch_id = $1
GROUP BY
    (ingested_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date,
    source_system,
    app_version
ORDER BY ingest_day_vn, source_system, app_version;
```

Truy vấn này **không bao gồm dòng có `ingested_at` thiếu**; phải đo những dòng đó riêng, nếu không một lỗi timestamp có thể khiến phân tích theo ngày trông tốt giả tạo. Nếu batch chỉ có một ngày, để so nhiều ngày hãy thay bộ lọc `batch_id` bằng khoảng thời gian đúng hợp đồng và đảm bảo không đếm cùng một sự kiện ở các batch nạp lại.

Những dấu hiệu nên điều tra: tỷ lệ thiếu tăng đúng lúc `app_version` mới phát hành; chỉ xuất hiện ở giờ cao điểm; tập trung ở một đối tác; hoặc các dòng thiếu thường cùng thiếu thông tin vùng.

## 6. Chống kết luận sai khi phân tích theo nhóm

### 6.1. Không lấy trung bình các tỷ lệ nhóm

Tỷ lệ tổng của các nhóm **không chồng lắp và cùng định nghĩa phép đo** là:

```text
missing_pct_total
    = 100 × SUM(missing_rows) / SUM(eligible_rows)
```

Trong ví dụ:

```text
WEB:     36 / 18.000  = 0,20%
PARTNER: 280 / 2.000  = 14,00%
Tổng:   (36 + 280) / (18.000 + 2.000) = 1,58%
```

Trung bình đơn giản `(0,20% + 14,00%) / 2 = 7,10%` là **sai** cho tỷ lệ thiếu của toàn bộ 20.000 dòng vì hai nhóm khác kích thước. Cần giữ số đếm gốc thay vì chỉ lưu phần trăm đã làm tròn.

### 6.2. Thay đổi cơ cấu có thể đảo chiều nhận định

Xét hai tuần, mỗi tuần 10.000 đơn đủ điều kiện:

| Nguồn | Tuần 1 | Tuần 2 |
|---|---|---|
| WEB | 10/1.000 = **1%** thiếu | 180/9.000 = **2%** thiếu |
| PARTNER | 900/9.000 = **10%** thiếu | 110/1.000 = **11%** thiếu |
| **Tổng** | **910/10.000 = 9,1%** | **290/10.000 = 2,9%** |

**Cả WEB lẫn PARTNER đều xấu đi**, nhưng tỷ lệ tổng cải thiện vì tuần 2 có nhiều đơn WEB hơn. Đây là ví dụ về **nghịch lý tổng hợp theo cơ cấu (Simpson's paradox)**. Muốn đánh giá thay đổi chất lượng thu thập, hãy xem **tỷ lệ từng nhóm** và, khi phù hợp, **chuẩn hóa theo tỷ trọng nhóm cố định**. Mức tổng vẫn hữu ích để đo tác động hiện tại, nhưng không đủ để kết luận quy trình thu thập đã tốt hơn.

### 6.3. Quy mô mẫu, nhiều nhóm và tính ổn định

- **1 lỗi / 5 dòng = 20%** nghe cao nhưng quá ít quan sát để kết luận nhóm đó có cơ chế thiếu ổn định.
- **240 lỗi / 400 dòng = 60%** là tín hiệu lớn hơn nhiều; cần hành động dù nhóm chỉ chiếm tỷ trọng nhỏ.
- Khi chia hàng trăm nhóm nhỏ theo nhiều chiều, một số nhóm sẽ xuất hiện tỷ lệ cao tình cờ. Cần giới hạn nhóm có ý nghĩa nghiệp vụ, yêu cầu số dòng tối thiểu và xác minh qua nhiều kỳ; nếu đưa ra kết luận thống kê, cân nhắc khoảng tin cậy và vấn đề kiểm định nhiều lần.
- Nhóm `NULL` hoặc `UNKNOWN` của biến phân loại có thể chính là nguồn lỗi; phải hiện rõ số lượng và quy tắc phân loại nó.

**Cảnh báo bất thường không đồng nghĩa với kết luận nguyên nhân.** Một khác biệt có thể đến từ phân khúc, thay đổi quy trình, dữ liệu lịch sử được nạp lại hoặc điều kiện loại trừ sai.

## 7. So với baseline và thiết lập ngưỡng phù hợp

Baseline là mức tham chiếu được xác nhận từ những kỳ dữ liệu **có thể so sánh**: cùng tập đủ điều kiện, cùng rule version, nguồn, vùng, nhịp xử lý và trạng thái batch hoàn chỉnh. Không tự học baseline từ các kỳ đã có sự cố nhưng chưa được điều tra.

Giả sử có bảng `dq_customer_missing_daily` được xây từ các lần profiling đã lưu:

```text
dq_customer_missing_daily(
    run_date DATE,
    source_system TEXT,
    region TEXT,
    eligible_rows BIGINT,
    missing_rows BIGINT,
    run_mode TEXT,
    is_complete BOOLEAN,
    approved_for_baseline BOOLEAN,
    rule_version TEXT
)
```

Một cohort baseline có thể lấy tổng số lỗi và tổng số dòng của **8 hoặc nhiều ngày tương đồng**. Query ví dụ tính theo nguồn/vùng trong giai đoạn chỉ định:

```sql
SELECT
    source_system,
    region,
    COUNT(*) AS observed_days,
    SUM(missing_rows) AS baseline_missing_rows,
    SUM(eligible_rows) AS baseline_eligible_rows,
    ROUND(
        100.0 * SUM(missing_rows)
        / NULLIF(SUM(eligible_rows), 0), 4
    ) AS baseline_missing_pct
FROM dq_customer_missing_daily
WHERE run_date >= $1::date
  AND run_date < $2::date
  AND run_mode = 'NORMAL'
  AND is_complete IS TRUE
  AND approved_for_baseline IS TRUE
  AND rule_version = 'registered-customer-v1'
GROUP BY source_system, region
HAVING COUNT(*) >= 8
   AND SUM(eligible_rows) > 0
ORDER BY source_system, region;
```

Ở đây `baseline_missing_pct` là tỷ lệ gộp theo các dòng lịch sử, **không phải trung vị của tỷ lệ theo ngày**. Chúng là hai phép đo khác nhau. Mỗi ngày phải chỉ có một profile đã chốt trong mỗi nhóm; nếu nạp lại tạo thêm profile, không đếm cả bản gốc và bản nạp lại thành hai ngày độc lập.

**Ví dụ ngưỡng cảnh báo**, cần điều chỉnh theo rủi ro và được chủ dữ liệu phê duyệt:

- Với nhóm có ít nhất 100 dòng đủ điều kiện và đủ lịch sử, cảnh báo nếu tỷ lệ thiếu hiện tại **lớn hơn 3 lần baseline và đồng thời lớn hơn 2%**.
- Với nhóm ít dòng hoặc chưa có baseline, đánh dấu **INSUFFICIENT_BASELINE** và theo dõi số dòng lỗi, không tự coi là đạt.
- Với quy tắc bắt buộc liên quan đối soát thanh toán, thiếu khóa có thể phải bằng **0 dòng**; **hard rule** đó độc lập với baseline. Không cho phép ngưỡng thống kê “bù” một lỗi nghiệp vụ nghiêm trọng.

Ngưỡng “>3 lần và >2%” chỉ là minh họa. Nếu baseline gần 0%, phép nhân tỷ lệ rất dễ phát cảnh báo giả; thêm quy tắc số lỗi tuyệt đối, quy mô mẫu và quá trình xác minh theo nghiệp vụ.

### 7.1. Phát hiện thay đổi sau biến đổi

Nếu `raw_orders` đầy đủ nhưng `fact_orders` thiếu trường sau một bước JOIN/mapping, cần đo **cùng khóa nguồn ở từng tầng**. Ví dụ, với `ingest_row_id` duy nhất trong batch:

```sql
SELECT
    r.source_system,
    COUNT(*) AS matched_rows,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(r.customer_id), '') IS NOT NULL
          AND NULLIF(BTRIM(f.customer_id), '') IS NULL
    ) AS became_missing_after_transform
FROM raw_orders AS r
JOIN fact_orders AS f
  ON f.batch_id = r.batch_id
 AND f.ingest_row_id = r.ingest_row_id
WHERE r.batch_id = $1
  AND r.customer_type = 'REGISTERED'
GROUP BY r.source_system;
```

Truy vấn giả định bảng đích có `customer_id` và `ingest_row_id`, mỗi khóa đúng một dòng. Trước đó phải kiểm tra **bảo toàn tập khóa, số dòng thiếu/thừa và tính duy nhất**; `INNER JOIN` tự nó không thấy các bản ghi đã mất hoàn toàn. Nếu thiếu chỉ xuất hiện sau biến đổi, ưu tiên kiểm tra phép JOIN, ánh xạ trường, chuẩn hóa và logic áp dụng `NULL`.

## 8. Thiếu bản ghi: đừng nhầm với thiếu trường

Giả sử nguồn gửi manifest rằng phải có **20.500 đơn `REGISTERED`** trong một batch đã chốt, nhưng `raw_orders` chỉ có **20.000 đơn `REGISTERED`** được tiếp nhận. Khi phạm vi, mức hạt và quy tắc chọn đơn của manifest **giống hệt dữ liệu nhận**, phép đối chiếu cho:

```text
received_coverage = 20.000 / 20.500 × 100 ≈ 97,56%
missing_events = 20.500 - 20.000 = 500
```

**500 dòng không đến** sẽ không xuất hiện trong phép tính 316 dòng thiếu `customer_id` đã quan sát; đây là **hai loại thiếu khác nhau**. Nếu manifest tính cả khách `GUEST` nhưng raw chỉ lọc `REGISTERED`, phép đối chiếu trên là sai do khác phạm vi, không thể kết luận mất 500 bản ghi.

Để xác định **mất ở nhóm nào**, cần manifest theo nguồn/vùng hoặc danh sách ID sự kiện đã phát sinh từ hệ thống có thẩm quyền. SQL đối soát số lượng minh họa:

```sql
-- source_manifest(batch_id, source_system, customer_type,
--                 expected_rows, is_closed)
WITH received AS (
    SELECT
        source_system,
        COUNT(*) AS received_rows
    FROM raw_orders
    WHERE batch_id = $1
      AND customer_type = 'REGISTERED'
    GROUP BY source_system
)
SELECT
    m.source_system,
    m.expected_rows,
    COALESCE(r.received_rows, 0) AS received_rows,
    m.expected_rows - COALESCE(r.received_rows, 0)
        AS row_count_difference,
    m.is_closed
FROM source_manifest AS m
LEFT JOIN received AS r
  ON r.source_system = m.source_system
WHERE m.batch_id = $1
  AND m.customer_type = 'REGISTERED';
```

Kết quả chỉ đáng dùng khi manifest **đã đóng, không trùng nguồn và đủ danh mục nguồn dự kiến**. Cần kiểm tra **nguồn có trong raw nhưng không có manifest** qua phép đối soát ngược, và kiểm tra khóa/sự kiện khi có thể. Tổng số bằng nhau vẫn có thể che tình huống **mất một bản ghi, nhận trùng một bản ghi khác**. Chỉ số `row_count_difference < 0` thể hiện có dòng dư theo phạm vi so sánh, không tự động là “đã nhận quá đủ”.

## 9. Minh họa gom chỉ số theo nhóm bằng Java 17+

SQL thường phù hợp cho profiling theo batch. Java có thể thực hiện quy tắc đầu vào ngay khi tiếp nhận sự kiện và tạo số đếm nhóm dùng cho giám sát. Ví dụ sau chỉ đo `customer_id` đối với `REGISTERED`; các loại khách hàng ngoài miền phải có quy tắc khác:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class GroupMissingness {
    public record Order(
        String sourceSystem,
        String region,
        String customerType,
        String customerId
    ) {}

    public record GroupKey(String sourceSystem, String region) {}

    public record Counts(long eligible, long missing) {
        Counts plus(Counts other) {
            return new Counts(
                eligible + other.eligible,
                missing + other.missing
            );
        }

        BigDecimal missingPct() {
            if (eligible == 0) return null; // NOT_MEASURED
            return BigDecimal.valueOf(missing)
                .multiply(BigDecimal.valueOf(100))
                .divide(BigDecimal.valueOf(eligible), 4,
                        RoundingMode.HALF_UP);
        }
    }

    public static Map<GroupKey, Counts> profile(List<Order> orders) {
        Map<GroupKey, Counts> counts = new LinkedHashMap<>();

        for (Order row : orders) {
            if (row == null)
                throw new IllegalArgumentException("Null input row");

            if (!"REGISTERED".equals(row.customerType())) {
                // GUEST và loại chưa biết cần được phân biệt
                // bằng kiểm tra validity độc lập.
                continue;
            }

            GroupKey key = new GroupKey(
                row.sourceSystem(), row.region()
            ); // field null được giữ thành nhóm riêng

            boolean missing = row.customerId() == null
                || row.customerId().isBlank();

            counts.merge(
                key,
                new Counts(1, missing ? 1 : 0),
                Counts::plus
            );
        }

        return Map.copyOf(counts);
    }
}
```

`GroupKey` là một record không `NULL`, mặc dù các trường bên trong có thể `NULL`; nhờ vậy nhóm thiếu nguồn/vùng vẫn được giữ trong `Map`. `missingPct()` chỉ có ý nghĩa với mẫu số dương. Code sản xuất cần thêm khóa batch, version rule, kiểm tra `ingest_row_id` duy nhất, số dòng phân loại ngoài miền, metrics thời gian, lưu lỗi/quarantine và cơ chế truyền kết quả vào metric store.

Nếu một nguồn có chỉ **5 đơn** và thiếu 1, chương trình trả về **20%**, nhưng cảnh báo cần kết hợp cả số lượng, baseline và độ rủi ro. Không áp dụng cùng một ngưỡng % cho mọi quy mô.

## 10. Từ tín hiệu theo nhóm đến điều tra nguyên nhân

Một quy trình xử lý có thể thực hiện theo thứ tự:

1. **Xác nhận tín hiệu:** so cùng `batch_id`, cùng rule version, tập đủ điều kiện và số lượng đủ lớn; kiểm tra xem tỷ lệ theo nhóm có bị nhân do JOIN hoặc batch chưa đóng không.
2. **Khoanh nhóm ảnh hưởng:** bắt đầu theo nguồn, rồi vùng, phiên bản app, thời gian và loại giao dịch. Đưa nhóm `NULL`/`UNKNOWN` vào kết quả.
3. **Tìm nơi lỗi xuất hiện lần đầu:** raw đã thiếu hay chỉ sau chuẩn hóa/JOIN? So mã vết sự kiện ở payload nguồn, raw, staging và fact.
4. **Đối chiếu sự kiện thay đổi:** deploy API, đổi form, migration, thêm nguồn, thay schema/contract, retry hoặc phát sinh chính sách khách hàng mới.
5. **Xác minh với chủ dữ liệu nguồn:** lấy log, manifest, mẫu bản ghi đã che thông tin nhạy cảm và định nghĩa nghiệp vụ để tránh suy luận nguyên nhân từ tương quan.
6. **Quyết định theo rủi ro:** chặn phát hành, cách ly, phát hành có cảnh báo hoặc yêu cầu sửa tại nguồn theo chính sách của consumer.
7. **Sửa và đo lại:** khôi phục mapping/contract, nạp lại idempotent, so số dòng, tập khóa, trường bắt buộc và tỷ lệ theo từng nhóm.
8. **Ngăn tái diễn:** thêm kiểm tra tự động theo nguồn/phiên bản, gán chủ sở hữu, dashboard và cảnh báo khi nhóm lại vượt ngưỡng.

**Không tự điền một mã khách hàng giả** chỉ để đưa tỷ lệ thiếu về 0%: điều đó làm giảm tính chính xác và duy nhất, có thể ghép sai người. Với tác vụ phân tích cho phép dùng giá trị suy đoán, phải lưu cờ `imputed`, phương pháp suy đoán, phạm vi được phép và mức bất định; không sửa dữ liệu nguồn một cách âm thầm.

### 10.1. Mẫu bảng theo dõi giám sát

| Thông tin | Lý do cần lưu |
|---|---|
| `dataset`, `batch_id`, `run_id` | Biết chính xác kỳ và lần kiểm tra |
| `rule_id`, `rule_version` | Tránh nhầm thay đổi logic với dữ liệu xấu đi |
| `source_system`, `region`, `app_version` | Xác định nhóm ảnh hưởng |
| `eligible_rows`, `missing_rows`, `missing_pct` | Giữ tử số/mẫu số, tránh làm tròn và gộp sai |
| `baseline_version`, ngưỡng, mức nghiêm trọng | Giải thích vì sao phát cảnh báo hoặc BLOCK |
| `investigation_status`, `owner`, `evidence_link` | Theo dõi xử lý và bằng chứng |
| `decision`, `resolved_at` | Phục vụ kiểm toán và đánh giá sau sửa |

Không nên đưa `customer_id` hoặc `order_id` trực tiếp vào nhãn metric trên dashboard; cardinality cao và có thể lộ dữ liệu. Lưu khóa bản ghi chi tiết trong kho kiểm toán có phân quyền; chỉ hiển thị số liệu nhóm trong dashboard.

## 11. Bài thực hành có đáp án

Một batch đã đóng chứa **20.000 đơn `REGISTERED`**, chia thành:

| Nhóm | Dòng đủ điều kiện | Thiếu mã khách |
|---|---:|---:|
| WEB | 18.000 | 36 |
| PARTNER / miền Bắc | 1.600 | 40 |
| PARTNER / miền Nam | 400 | 240 |

Một nguồn độc lập xác nhận manifest của **cùng tập đơn REGISTERED** có **20.500 dòng**. Baseline PARTNER / miền Nam ở các ngày tương đồng là **2% thiếu mã**, được tính từ các batch đã xác nhận. Nhóm phân tích yêu cầu ngưỡng cảnh báo minh họa: *ít nhất 100 dòng hiện tại và tỷ lệ thiếu >3 lần baseline, đồng thời >2%*. Dữ liệu thanh toán yêu cầu mã khách hàng bắt buộc theo hợp đồng.

Hãy trả lời:

1. Tính tỷ lệ thiếu theo WEB, PARTNER tổng, miền Bắc, miền Nam và toàn batch.
2. Có bao nhiêu phần trăm **số bản ghi thiếu mã đã quan sát** đến từ PARTNER / miền Nam? Vì sao chỉ nhìn tỷ lệ tổng thể là nguy hiểm?
3. PARTNER / miền Nam có vượt ngưỡng cảnh báo minh họa không? Đã đủ để kết luận nguyên nhân do miền Nam chưa?
4. Nếu manifest và raw cùng mức hạt/định nghĩa, có bao nhiêu **bản ghi chưa tới**? Phải kiểm tra gì để xác định chúng thiếu ở nhóm nào?
5. Có thể phát hành dữ liệu cho báo cáo thanh toán chỉ vì tỷ lệ thiếu toàn bộ là 1,58% không?
6. Nếu tuần sau phần lớn đơn chuyển từ PARTNER sang WEB, tỷ lệ thiếu toàn hệ thống giảm, có thể kết luận mọi nguồn cải thiện không?

### Đáp án tham khảo

1. WEB: `36/18.000 × 100 = 0,20%`. PARTNER: `280/2.000 × 100 = 14%`. Miền Bắc: `40/1.600 × 100 = 2,50%`. Miền Nam: `240/400 × 100 = 60%`. Toàn bộ: `316/20.000 × 100 = 1,58%`.
2. Tỷ trọng số lỗi đến từ PARTNER / miền Nam: `240/316 × 100 ≈ 75,95%`. Nhóm này chỉ có 400 đơn, tức 2% tổng dòng đủ điều kiện nhưng tạo ra phần lớn trường hợp thiếu.
3. **Có:** 400 ≥ 100; 60% > 3 × 2% = 6% và 60% > 2%. Cần điều tra ngay, nhưng đây chưa chứng minh nguyên nhân do khu vực; có thể là phiên bản tích hợp, đối tác cụ thể hoặc phân bố nhóm khách khác nhau.
4. `20.500 - 20.000 = 500` bản ghi chưa tới theo chênh số lượng. Cần manifest theo nguồn/vùng hoặc danh sách khóa sự kiện kỳ vọng, xác thực tính duy nhất và trạng thái đóng batch; tổng số khớp/không khớp một mình không chứng minh đã mất đúng những ID nào.
5. **Không.** Phải áp dụng hard rule của báo cáo thanh toán, kiểm tra các dòng thiết yếu, cách ly/sửa và đối soát lại. Baseline chỉ gợi ý điều tra, không cho phép bỏ qua rủi ro tài chính.
6. **Không.** Cơ cấu nguồn thay đổi có thể làm tỷ lệ chung giảm dù tỷ lệ thiếu ở từng nguồn đều tăng. So sánh tỷ lệ từng nhóm, số dòng và cơ cấu theo các kỳ tương đương.

## 12. Ghi nhớ

Để nhận diện thiếu dữ liệu có hệ thống, hãy **định nghĩa đúng khi nào trường bắt buộc → giữ tử số/mẫu số → phân tích theo nguồn, vùng, thời gian, phiên bản và các nhóm `NULL` → so với baseline có cùng phạm vi → truy tìm bước phát sinh lỗi → xử lý theo rủi ro và giám sát sau sửa**. Tỷ lệ thiếu tổng thể không đủ để phản ánh mọi phân khúc; một nhóm nhỏ có thể mang phần lớn lỗi. Đồng thời, **thiếu giá trị trong dòng đã nhận** và **thiếu bản ghi chưa tới** là hai câu hỏi khác nhau, cần bằng chứng và phép đo riêng.
