# Tính lũy kế và so sánh với kỳ trước trên cùng lịch báo cáo

Trong **Business Intelligence (BI)**, nhà quản lý không chỉ muốn biết doanh thu hôm nay mà còn hỏi: **từ đầu tháng đến nay đã đạt bao nhiêu**, **cùng thời điểm tháng trước đạt bao nhiêu** và **mức tăng/giảm có phản ánh hoạt động kinh doanh hay chỉ do báo cáo thiếu ngày**? SQL phân tích giúp giải các câu hỏi đó bằng bảng lịch (*calendar/date dimension*), tổng hợp theo ngày và hàm cửa sổ (*window function*). Một phép tính đúng về cú pháp vẫn có thể gây hiểu lầm nếu hai kỳ dùng **khác mốc thời gian, khác số ngày hoặc khác trạng thái dữ liệu**.

Bài học thuộc phần **SQL phân tích** của module `BUSINESS_INTELLIGENCE`, hướng đến chuẩn hóa chỉ số và tổ chức dữ liệu báo cáo có thể kiểm chứng trong Excel, Power BI, Tableau và Looker.

Sau bài học, bạn có thể:

- Dựng **lịch báo cáo liên tục** và phân biệt ngày không có giao dịch với ngày chưa có dữ liệu đầy đủ.
- Tính **lũy kế trong tháng (MTD)**, trong quý (QTD), từ đầu năm (YTD) bằng `SUM(...) OVER`.
- So sánh lũy kế với **cùng ngày trong tháng trước** theo một hệ lịch thống nhất, thay vì so tháng đang chạy với cả tháng trước.
- Tính chênh lệch tuyệt đối, phần trăm thay đổi và xử lý mẫu số bằng 0/thiếu dữ liệu.
- Kiểm tra ranh giới tháng, năm nhuận, lịch tài chính, dữ liệu đến muộn và khả năng đối soát giữa SQL với dashboard.

## 1. Hiểu đúng các phép đo theo thời gian

Giả sử định nghĩa chỉ số là **doanh số sau chiết khấu của giao dịch hợp lệ** (*net sales*), đơn vị **nghìn đồng Việt Nam**, ngày nghiệp vụ là ngày thanh toán theo múi giờ `Asia/Ho_Chi_Minh`.

| Phép đo | Ý nghĩa | Ví dụ báo cáo ngày 05/07/2026 |
|---|---|---|
| Doanh số ngày | Tổng doanh số thuộc đúng ngày đó. | Chỉ giao dịch ngày 05/07. |
| **MTD** (*month-to-date*) | Tổng từ ngày đầu tháng đến hết ngày đang xét. | 01/07–05/07, gồm cả hai đầu. |
| **QTD** (*quarter-to-date*) | Tổng từ đầu quý theo lịch đã chọn đến hết ngày đang xét. | 01/07–05/07 nếu dùng quý dương lịch. |
| **YTD** (*year-to-date*) | Tổng từ đầu năm theo lịch đã chọn đến hết ngày đang xét. | 01/01–05/07 nếu dùng năm dương lịch. |
| **Kỳ trước tương ứng** | Cùng số ngày đã trôi qua hoặc cùng mốc trên lịch kỳ trước theo quy ước. | MTD 01/06–05/06, nếu so theo **ngày thứ 5 của tháng**. |
| **Chênh lệch kỳ trước** | Kết quả hiện tại trừ kết quả kỳ trước tương ứng. | `MTD_07_05 − MTD_06_05`. |
| **Tăng trưởng kỳ trước (%)** | Chênh lệch chia cho giá trị kỳ trước tương ứng. | `(MTD_07_05 / MTD_06_05 − 1) × 100%`, khi mẫu số khác 0. |

**Không nhầm ba loại so sánh:**

1. **Ngày so với ngày trước:** 05/07 với 04/07; dùng `LAG` một dòng sau khi đã có một dòng mỗi ngày.
2. **MTD so với MTD tháng trước tại cùng ngày trong tháng:** 01–05/07 với 01–05/06; cần ánh xạ qua **tháng và ngày trong tháng**.
3. **Cả tháng so với cả tháng trước (MoM):** tổng tháng 7 so với tổng tháng 6 **chỉ khi tháng 7 đã kết thúc và dữ liệu đã chốt đủ**.

Một biểu đồ ghi “tăng trưởng tháng 7” nhưng lấy doanh số đến ngày 05/07 chia tổng tháng 6 sẽ làm sai ý nghĩa. Nếu muốn so hai kỳ **đang tiến triển**, cần so với cùng mức tiến triển của kỳ trước.

## 2. Chốt hợp đồng chỉ số và cùng một lịch báo cáo

Trước khi viết SQL, ghi rõ “cùng lịch báo cáo” nghĩa là gì. Trong ví dụ này:

| Thành phần | Quy ước sử dụng |
|---|---|
| Grain giao dịch | Một dòng giao dịch bán hợp lệ, có khóa duy nhất `sale_id`. |
| Chỉ số | `net_sales` sau chiết khấu; không gồm hoàn trả, thuế hoặc phí giao hàng trong **bộ dữ liệu minh họa**. |
| Grain báo cáo | Một dòng cho **mỗi ngày lịch**, kể cả ngày không phát sinh giao dịch. |
| Ngày nghiệp vụ | `paid_date_local`: ngày thanh toán theo `Asia/Ho_Chi_Minh`, đã chuẩn hóa. |
| Lịch | Lịch Gregorian; tháng bắt đầu ngày 1, quý vào tháng 1/4/7/10, năm bắt đầu 01/01. |
| Lũy kế | Cộng từ **đầu kỳ** đến **cuối ngày báo cáo**, bao gồm ngày đang xét. |
| Kỳ so sánh MTD | Cùng **ngày thứ N trong tháng trước**; nếu tháng trước không có ngày đó, để giá trị so sánh `NULL` và ghi rõ chính sách. |
| Thời điểm chốt | Dữ liệu đến hết ngày 05/07/2026 đã đầy đủ tại `as_of = 06/07/2026 00:00 +07:00`. |
| Giá trị thiếu | Ngày **đã xác minh nguồn nạp đủ** nhưng không có giao dịch → doanh số 0; ngày chưa nạp đủ → chưa xác định, không tự thay thành 0. |
| Tiền tệ | Tất cả giao dịch đã cùng đơn vị nghìn VND; không cộng các đồng tiền khác khi chưa quy đổi theo quy tắc. |

Một **bảng lịch báo cáo** (`dim_date`) có một dòng cho từng `calendar_date`. Ngoài ngày, nó có thể chứa `month_start`, `quarter_start`, `year_start`, `calendar_year`, `month_number`, `day_of_month`, `iso_week`, `iso_year`, cờ ngày làm việc, ngày nghỉ và các trường lịch tài chính. Đây là nguồn **thống nhất** cho trục thời gian, nhóm tháng/quý và ánh xạ kỳ trước.

```text
dim_date (1 dòng / ngày)
  calendar_date | month_start | quarter_start | year_start | day_of_month
         |            |              |             |
         +------------+--------------+-------------+--> quy tắc MTD/QTD/YTD
         |
         +--> nối tới daily_net_sales (một dòng / ngày)
```

Trong báo cáo thực, có thể dùng bảng lịch vật lý tái sử dụng cho nhiều fact thay cho việc sinh ngày động ở từng câu SQL. Với PostgreSQL, ví dụ dưới đây dùng `generate_series` để người học chạy độc lập.

## 3. Bộ dữ liệu thực hành và kết quả cần đạt

Giả định hệ thống bán hàng đã loại giao dịch test/hủy, khử trùng lặp và tính `net_amount` chính xác theo hợp đồng. Mỗi dòng sau là **một giao dịch hợp lệ**; dữ liệu hoàn toàn **giả định**, không phải doanh số thực của doanh nghiệp.

| `sale_id` | `paid_date_local` | `net_amount` (nghìn VND) |
|---|---|---:|
| J01 | 01/06/2026 | 100 |
| J02 | 02/06/2026 | 200 |
| J03 | 04/06/2026 | 150 |
| J04 | 05/06/2026 | 50 |
| L01 | 01/07/2026 | 120 |
| L02 | 02/07/2026 | 80 |
| L03 | 04/07/2026 | 200 |
| L04 | 05/07/2026 | 100 |

**Không có giao dịch ngày 03/06 và 03/07.** Ở ví dụ này, nguồn đã được xác nhận **đầy đủ** cho cả tháng 6 và từ 01/07 đến hết 05/07, nên doanh số hai ngày đó là **0**. Mốc 06/07 trở đi chưa thuộc phạm vi đã chốt, do đó không được hiển thị như các ngày có số 0 xác nhận.

Trước khi chạy SQL, tự tính:

- MTD tháng 6 ngày 01–05: `100 → 300 → 300 → 450 → 500`.
- MTD tháng 7 ngày 01–05: `120 → 200 → 200 → 400 → 500`.
- Tổng giao dịch trong ví dụ: tháng 6 có 4 dòng, tháng 7 đến 05/07 có 4 dòng; tổng tháng 6 là **500**, tổng tháng 7 tại mốc chốt là **500** (nghìn VND).

Kết quả đối chiếu MTD cho **tháng 7**:

| Ngày báo cáo | Doanh số ngày | MTD tháng 7 | MTD tháng 6 cùng ngày | Chênh lệch | Tăng trưởng so cùng ngày tháng trước |
|---|---:|---:|---:|---:|---:|
| 01/07 | 120 | 120 | 100 | +20 | +20,00% |
| 02/07 | 80 | 200 | 300 | −100 | −33,33% |
| 03/07 | 0 | 200 | 300 | −100 | −33,33% |
| 04/07 | 200 | 400 | 450 | −50 | −11,11% |
| 05/07 | 100 | 500 | 500 | 0 | 0,00% |

Đến 05/07, **MTD so với MTD của 05/06** bằng nhau. Điều này không chứng minh doanh số cả tháng 7 sẽ bằng tháng 6: còn các ngày chưa diễn ra và có thể có điều chỉnh dữ liệu đến muộn.

## 4. SQL PostgreSQL: từ giao dịch đến lũy kế và kỳ trước

Câu SQL sau **tự chứa bộ dữ liệu giả định**, dựng lịch từ 01/06 đến 05/07 và tính MTD cho mọi ngày. Cú pháp được viết cho **PostgreSQL**: các hệ khác có cách tạo lịch và hàm ngày khác nhau.

```sql
WITH fact_sales (sale_id, paid_date_local, net_amount) AS (
    VALUES
        ('J01', DATE '2026-06-01', 100::numeric),
        ('J02', DATE '2026-06-02', 200::numeric),
        ('J03', DATE '2026-06-04', 150::numeric),
        ('J04', DATE '2026-06-05',  50::numeric),
        ('L01', DATE '2026-07-01', 120::numeric),
        ('L02', DATE '2026-07-02',  80::numeric),
        ('L03', DATE '2026-07-04', 200::numeric),
        ('L04', DATE '2026-07-05', 100::numeric)
),
calendar AS (
    SELECT
        g::date AS report_date,
        DATE_TRUNC('month', g)::date AS month_start,
        EXTRACT(DAY FROM g)::int AS day_of_month
    FROM GENERATE_SERIES(
        TIMESTAMP '2026-06-01 00:00:00',
        TIMESTAMP '2026-07-05 00:00:00',
        INTERVAL '1 day'
    ) AS g
),
daily_source AS (
    -- Có thể có nhiều giao dịch trong cùng ngày: gom về đúng 1 dòng/ngày.
    SELECT
        paid_date_local AS report_date,
        SUM(net_amount) AS daily_net_sales
    FROM fact_sales
    GROUP BY paid_date_local
),
daily AS (
    SELECT
        c.report_date,
        c.month_start,
        c.day_of_month,
        COALESCE(s.daily_net_sales, 0::numeric) AS daily_net_sales
    FROM calendar AS c
    LEFT JOIN daily_source AS s
        ON s.report_date = c.report_date
),
running AS (
    SELECT
        report_date,
        month_start,
        day_of_month,
        daily_net_sales,
        SUM(daily_net_sales) OVER (
            PARTITION BY month_start
            ORDER BY report_date
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS mtd_net_sales
    FROM daily
),
aligned AS (
    SELECT
        cur.report_date,
        cur.daily_net_sales,
        cur.mtd_net_sales,
        prev.mtd_net_sales AS prior_month_same_day_mtd
    FROM running AS cur
    LEFT JOIN running AS prev
        ON prev.month_start = (cur.month_start - INTERVAL '1 month')::date
       AND prev.day_of_month = cur.day_of_month
    WHERE cur.report_date >= DATE '2026-07-01'
      AND cur.report_date <  DATE '2026-07-06'
)
SELECT
    report_date,
    daily_net_sales,
    mtd_net_sales,
    prior_month_same_day_mtd,
    mtd_net_sales - prior_month_same_day_mtd AS mtd_difference,
    ROUND(
        100.0 * (mtd_net_sales - prior_month_same_day_mtd)
        / NULLIF(prior_month_same_day_mtd, 0),
        2
    ) AS mtd_change_pct
FROM aligned
ORDER BY report_date;
```

Kết quả phải trùng bảng ở mục 3. Ví dụ dòng **05/07** trả `daily_net_sales = 100`, `mtd_net_sales = 500`, `prior_month_same_day_mtd = 500`, `mtd_difference = 0`, `mtd_change_pct = 0.00`. Mọi giá trị tiền đều tính bằng **nghìn VND** và tỷ lệ trả dưới dạng số như `20.00` nghĩa là **20%**.

### 4.1. Giải thích từng lớp truy vấn

**`fact_sales`** đại diện tập fact đủ điều kiện đã chuẩn hóa. Bảng fact ngoài thực tế cần có `sale_id` duy nhất và logic điều chỉnh hoàn tiền/hủy được xác nhận; `SUM` không thể tự phát hiện các giao dịch bị nhân đôi.

**`calendar`** cung cấp **một dòng cho mỗi ngày** ngay cả khi `fact_sales` không có giao dịch. `month_start` là khóa phân vùng MTD; `day_of_month` là vị trí cần khớp với tháng trước. Ở ví dụ, lịch sinh cả các ngày 06–30/06; do nguồn tháng 6 đã hoàn tất nên các ngày vắng giao dịch được tính bằng 0 và MTD giữ ở 500.

**`daily_source`** gom nhiều giao dịch cùng ngày về **đúng một dòng/ngày**. Nếu bỏ bước này, `SUM(...) OVER` chạy trên các dòng giao dịch có cùng ngày có thể tạo nhiều giá trị cho cùng một ngày; phép nối kỳ trước cũng dễ nhân bản các dòng.

**`daily`** `LEFT JOIN` từ lịch sang giao dịch. `COALESCE(...,0)` **chỉ đúng do dữ liệu trong phạm vi lịch đã chốt được xác nhận đầy đủ**. Với ngày chưa đồng bộ, cần mang trạng thái dữ liệu riêng hoặc để `NULL`, không dùng công thức này để che giấu thiếu dữ liệu.

**`running`** tạo lũy kế bằng hàm cửa sổ:

```sql
SUM(daily_net_sales) OVER (
    PARTITION BY month_start
    ORDER BY report_date
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
) AS mtd_net_sales
```

`PARTITION BY month_start` làm MTD **bắt đầu lại từ 0 tại đầu mỗi tháng**; `ORDER BY report_date` bảo đảm tích lũy theo thứ tự ngày. `ROWS BETWEEN ...` xác định rõ khung từ dòng đầu phân vùng đến dòng hiện tại. Vì `daily` có **một dòng duy nhất/ngày**, thứ tự này không có ngày trùng để gây bất định.

**`aligned`** tự nối bảng kết quả theo **tháng trước + cùng số ngày trong tháng**. Không dùng `LAG(mtd_net_sales, 1)` để lấy tháng trước: đó là **dòng ngày hôm trước**. Cũng không dùng `LAG(..., 30)` để “lùi một tháng”, vì tháng có 28/29/30/31 ngày và có thể có ngày chưa được nạp.

**`NULLIF(prior_month_same_day_mtd, 0)`** ngăn chia cho 0; nếu kỳ trước bằng 0 hoặc không có ngày so sánh, tỷ lệ trả `NULL` và dashboard cần hiển thị nhãn phù hợp. Chênh lệch tuyệt đối vẫn có ý nghĩa khi kỳ trước bằng 0 (nếu cả hai kỳ có dữ liệu), nhưng **phần trăm tăng trưởng so với 0 không xác định** theo công thức này.

## 5. Vì sao phải có lịch báo cáo liên tục?

Nếu chỉ tính lũy kế trên bảng ngày **có giao dịch**, kết quả không xuất hiện dòng cho 03/07. Dashboard nối các điểm 02/07 và 04/07 có thể làm người xem tưởng ngày 03/07 chưa được báo cáo. Muốn hiển thị doanh thu **0** cho ngày đã đóng sổ, lịch cần chứa ngày đó trước khi nối với tổng giao dịch.

So sánh:

| Cách xây dựng | Ngày 03/07 | MTD ngày 04/07 | Rủi ro |
|---|---|---:|---|
| Chỉ `GROUP BY paid_date_local` | Không có dòng | Có thể tính được 400 trên dữ liệu mẫu | Mất ngày 0, khó so kỳ trước tại đúng ngày. |
| Lịch ngày + `LEFT JOIN` + 0 khi đã chốt | Có dòng, ngày = 0 | 400 | Trục liên tục và đối chiếu đúng. |
| Lịch ngày nhưng tự điền 0 khi nguồn chưa tải | Có dòng, hiển thị 0 sai | Có thể bị thấp giả | Che lỗi độ đầy đủ của dữ liệu. |

Trong sản xuất, bảng lịch còn cần **thông tin trạng thái nạp dữ liệu theo ngày và nguồn**, chẳng hạn `load_status = COMPLETE/PENDING/FAILED`, `closed_at`, `as_of`. Nếu chưa có trạng thái `COMPLETE`, không nên tự diễn giải **vắng giao dịch** thành **doanh số 0**. Có thể chặn công bố hoặc hiển thị dữ liệu chưa đủ với thông báo rõ.

**Điểm kỹ thuật:** ngày lịch trong `dim_date` không tự chứng minh dữ liệu ngày đó đầy đủ. Lịch xác định **những ngày cần có trên báo cáo**, còn giám sát pipeline xác nhận **ngày nào đã sẵn sàng**.

## 6. So sánh kỳ trước: chọn đúng mức tương ứng

### 6.1. MTD của cùng ngày trong tháng trước

Trong ví dụ, ngày 05/07 so với ngày 05/06 hợp lý vì hai kỳ đều gồm **5 ngày dương lịch**. Đối với ngày 31/03, tháng 02 **không có ngày 31**, nên phép nối theo `day_of_month = 31` sẽ trả **`NULL`** cho tháng trước. Đây là kết quả có chủ đích của đặc tả “cùng ngày thứ N”.

Các chính sách khác nhau cần được đặt tên khác nhau, ví dụ:

- **Cùng ngày thứ N** (*same day-of-month*): thiếu ngày tương ứng → `NULL`. Phù hợp cho truy vấn ở mục 4 và các ngày thông thường.
- **Chốt tại ngày cuối tháng trước** (*capped comparison*): 31/03 được so với MTD 28/02 hoặc 29/02 tùy năm. Hai kỳ có **khác số ngày**, cần ghi rõ trên báo cáo.
- **Cùng số ngày làm việc** (*business-day aligned*): ngày làm việc thứ 5 của tháng này so với ngày làm việc thứ 5 của tháng trước. Phải dùng cột chỉ số thứ tự ngày làm việc từ lịch nghiệp vụ, không đoán theo ngày dương lịch.
- **Cùng thứ trong tuần/kỳ bán lẻ** (*retail calendar aligned*): so các kỳ 4-4-5 hoặc tuần vận hành nếu doanh nghiệp dùng lịch tài chính riêng. Cần bảng ánh xạ kỳ do doanh nghiệp quản trị.

Không trộn các chính sách trong cùng một đường xu hướng mà không công bố sự thay đổi. Với năm nhuận, **29/02** không có ngày tương ứng trong **tháng 02 năm không nhuận** khi so theo cùng tháng-ngày năm trước; lựa chọn bỏ so sánh, ghép với 28/02 hoặc quy tắc khác phải được phê duyệt.

### 6.2. So sánh cả tháng với cả tháng trước

Với **hai tháng đã chốt đầy đủ**, ta có thể dựng một dòng cho **mỗi tháng** rồi dùng `LAG` để lấy tổng tháng trước. Đây là trường hợp `LAG` rất phù hợp, nhưng phải bảo đảm không thiếu dòng tháng và đã loại các tháng chưa chốt:

```sql
-- Giả định mart_monthly_sales có đúng một dòng cho mỗi tháng đã chốt,
-- kể cả tháng đã xác nhận doanh số bằng 0; month_start là DATE.
WITH compared AS (
    SELECT
        month_start,
        net_sales,
        LAG(net_sales) OVER (ORDER BY month_start)
            AS prior_month_sales
    FROM mart_monthly_sales
    WHERE month_is_closed IS TRUE
)
SELECT
    month_start,
    net_sales,
    prior_month_sales,
    net_sales - prior_month_sales AS mom_difference,
    ROUND(
        100.0 * (net_sales - prior_month_sales)
        / NULLIF(prior_month_sales, 0), 2
    ) AS mom_change_pct
FROM compared
ORDER BY month_start;
```

**Cảnh báo:** nếu `mart_monthly_sales` thiếu cả tháng **không phát sinh giao dịch** hoặc tháng đang chờ dữ liệu, `LAG` có thể trả kỳ cách xa hơn một tháng. Cần xây **lịch tháng đầy đủ** và cờ `month_is_closed`, rồi chỉ so khi **cả tháng hiện tại và tháng ngay trước đó** đã đóng; truy vấn minh họa phía trên chỉ dùng khi tập tháng liền kề đã được đảm bảo. Nếu bỏ tháng chưa chốt trong `WHERE`, phải kiểm tra lại rằng hai tháng thực sự kề nhau, thay vì dựa vào vị trí dòng.

Không coi tổng **500** của tháng 7 trong dữ liệu mẫu tại 05/07 là kết quả tháng 7 **đã đóng**. Đây chỉ là MTD cho một tháng đang diễn ra; việc công bố **MoM cả tháng** ở thời điểm này là sai hợp đồng.

### 6.3. `LAG` cho ngày trước khác với MTD tháng trước

Sau khi có bảng `daily` một dòng/ngày:

```sql
SELECT
    report_date,
    daily_net_sales,
    LAG(daily_net_sales) OVER (ORDER BY report_date)
        AS prior_day_net_sales
FROM daily;
```

Nếu lịch không thiếu ngày, đây là doanh số **ngày hôm trước**. Khi muốn so **thứ Hai tuần này** với **thứ Hai tuần trước** trong lịch dương, có thể chọn ngày lùi đúng 7 ngày trên bảng lịch (sau khi xác nhận không có ngày thiếu); còn **MTD tháng trước** vẫn phải có quy tắc ánh xạ theo tháng.

## 7. Mở rộng lũy kế QTD và YTD

Nếu có bảng `daily` đã nối lịch và nguồn đầy đủ từ **đầu quý/năm**, ta có thể dùng cùng một cấu trúc:

```sql
SELECT
    report_date,
    daily_net_sales,
    SUM(daily_net_sales) OVER (
        PARTITION BY DATE_TRUNC('month', report_date)
        ORDER BY report_date
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS mtd_net_sales,
    SUM(daily_net_sales) OVER (
        PARTITION BY DATE_TRUNC('quarter', report_date)
        ORDER BY report_date
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS qtd_net_sales,
    SUM(daily_net_sales) OVER (
        PARTITION BY DATE_TRUNC('year', report_date)
        ORDER BY report_date
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS ytd_net_sales
FROM daily
ORDER BY report_date;
```

**Điều kiện bắt buộc:** bảng `daily` phải bao phủ và đã xác nhận đầy đủ **từ ngày đầu tiên của từng quý/năm cần báo cáo**. Với dữ liệu mẫu chỉ bắt đầu 01/06, việc gọi kết quả tháng 6 là **QTD quý II** hoặc **YTD năm 2026** là sai vì thiếu tháng 4–5 và tháng 1–5. Truy vấn trên chỉ là **mẫu cú pháp để dùng khi phạm vi ngày đã đủ**, không phải lời khẳng định bộ dữ liệu minh họa đủ cho mọi lũy kế.

Với **năm tài chính không trùng năm dương lịch** hoặc kỳ 4-4-5, không dùng `DATE_TRUNC('year'/'quarter',...)` theo lịch dương. Thay bằng khóa `fiscal_year`, `fiscal_quarter`, `fiscal_period` từ `dim_date` và `ORDER BY calendar_date` hoặc thứ tự kỳ được định nghĩa. Khi tính YTD cần có cả **số đo** lẫn **ngày khởi đầu năm tài chính** đúng.

## 8. Những trường hợp biên thường làm sai báo cáo

| Tình huống | Hậu quả khi xử lý sơ sài | Quy tắc đúng |
|---|---|---|
| **Ngày không phát sinh giao dịch** nhưng nguồn đầy đủ | Bị bỏ trên biểu đồ hoặc nhầm thành thiếu. | Sinh ngày từ lịch, doanh số ngày = 0, giữ MTD như ngày trước. |
| **Nguồn chưa nạp xong** | `COALESCE(NULL,0)` làm doanh số thấp giả. | Dùng trạng thái completeness; không công bố 0 như sự thật. |
| **Ngày 31 so với tháng 2** | Ghép nhầm 28/02 thành “cùng ngày” hoặc `LAG(30)`. | Cùng ngày thứ N trả `NULL`, hoặc áp dụng chính sách chặn ở cuối tháng có tên rõ. |
| **Ngày 29/02 và YoY** | Năm trước không có 29/02. | Định nghĩa quy tắc so theo ngày hoặc theo thứ tự ngày trong năm riêng. |
| **Tháng 7 mới qua 5 ngày** | MTD bị so với cả tháng 6. | So cùng 5 ngày; chỉ tính full-MoM khi cả hai tháng đã chốt. |
| **Dữ liệu đến muộn/điều chỉnh** | Lũy kế kỳ trước thay đổi dù công thức không đổi. | Lưu `as_of`, phiên bản công bố và chính sách cập nhật hồi tố. |
| **Giờ UTC vs giờ Việt Nam** | Giao dịch gần nửa đêm rơi sai ngày/tháng. | Chuyển về múi giờ nghiệp vụ **trước** khi xác định ngày. |
| **Có nhiều dòng cho một ngày** | `ROWS` tạo nhiều giá trị MTD trong cùng ngày. | Gom về một dòng/ngày trước phép tính cửa sổ. |
| **Khóa fact nhân đôi sau join** | Doanh số ngày và MTD tăng giả. | Xác minh grain, khóa duy nhất và đối soát tổng trước/sau join. |
| **Đổi bộ lọc kênh/sản phẩm** | Hai kỳ có tập đối tượng khác nhau. | Dùng cùng metric contract và cùng bộ lọc tại cả hai kỳ. |
| **Tiền khác đơn vị** | Cộng nghìn VND với VND/USD. | Chuẩn hóa tiền tệ, đơn vị và tỷ giá theo ngày/loại tỷ giá được duyệt. |
| **Mẫu số kỳ trước bằng 0** | Chia 0 hoặc hiển thị tăng trưởng vô cực. | Chênh lệch có thể giữ; phần trăm để `NULL` và hiển thị “không xác định”. |

### Múi giờ và ranh giới thời gian

Nếu nguồn lưu `paid_at` kiểu `TIMESTAMPTZ` theo UTC, trong PostgreSQL có thể tạo ngày Việt Nam bằng:

```sql
(paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS paid_date_local
```

Nếu ngày nghiệp vụ được xác định theo một giờ **chốt sổ khác 00:00**, quy tắc phải được mô tả riêng. Ví dụ cửa hàng chốt sổ lúc 04:00 thì giao dịch 02:00 có thể thuộc ngày kinh doanh trước. Không thay đổi quy tắc này bằng việc đổi timezone của dashboard.

Nên lọc timestamp bằng khoảng **nửa mở** sau khi chuẩn hóa về hệ thời gian phù hợp, chẳng hạn `[2026-07-01 00:00 +07, 2026-07-06 00:00 +07)`. Tránh `BETWEEN` trên timestamp ở ranh giới `23:59:59` vì có thể bỏ sót phần giây.

## 9. Kết nối SQL với Excel, Power BI, Tableau và Looker

Lớp dữ liệu phục vụ dashboard nên xuất **một dòng/ngày/nhóm** với các cột có ý nghĩa rõ:

```text
report_date
channel_key               -- chỉ khi báo cáo có phân tổ theo kênh
daily_net_sales
mtd_net_sales
prior_month_same_day_mtd
mtd_difference
mtd_change_pct
data_as_of
is_source_complete
calendar_version
metric_version
```

Trong **Excel**, dùng Power Query lấy bảng ngày đã chuẩn hóa; PivotTable/biểu đồ nên có đầy đủ ngày từ bảng lịch. Nếu tự tính MTD bằng `SUMIFS`, phải cố định ngày đầu tháng, mốc kết thúc và phạm vi nhóm tương tự SQL. Không dùng `SUM` của các giá trị MTD từng ngày để ra doanh số tháng: MTD đã chứa phần lũy kế từ ngày trước, cộng lại sẽ **đếm lặp**.

Trong **Power BI**, tạo quan hệ ngày giữa `DimDate[Date]` và cột ngày của fact, với `DimDate` có **ngày duy nhất, liên tục**, đúng phạm vi. Có thể tính measure thời gian bằng DAX hoặc dùng bảng/mart SQL đã xuất; cần chọn **một định nghĩa chuẩn** để tránh hai nơi dùng lịch khác nhau. Nếu Power BI tự tạo lịch dương và SQL dùng lịch tài chính, YTD hoặc kỳ trước sẽ khác nhau dù các giao dịch giống nhau.

Trong **Tableau** và **Looker**, đưa tên trường cùng mô tả kỳ so sánh vào semantic layer: ví dụ `mtd_sales` và `prior_month_same_day_mtd` rõ hơn `current`/`previous`. Cần xác nhận việc điền ngày thiếu, bộ lọc phân đoạn và múi giờ không thay đổi grain khi người dùng drill-down.

**Nguyên tắc hiển thị:** bên cạnh đường MTD, hiển thị **ngày cập nhật dữ liệu**, mô tả kỳ so sánh, phần trăm (nếu xác định được) và thông báo khi ngày chưa chốt. Đường MTD của tháng trước có thể vẽ như một đường tham chiếu theo **ngày thứ N** của tháng hiện tại, nhưng nhãn trục phải nói rõ hai đường thuộc các tháng khác nhau.

## 10. Đối soát và kiểm thử kết quả

Một báo cáo MTD cần qua ít nhất các kiểm tra sau trước khi phát hành:

1. **Khóa và grain:** `sale_id` duy nhất trong fact; `daily_source` có một dòng/ngày; `calendar` có một dòng/ngày. Các phép join không làm nhân dòng.
2. **Độ liên tục của lịch:** từ 01/06 đến 05/07 có **35 ngày** (`30 ngày tháng 6 + 5 ngày tháng 7`), không trùng và không thiếu ngày. Riêng tháng 7 có 5 ngày đã chốt.
3. **Đối soát tổng:** tổng fact tháng 6 là 500, tháng 7 đến 05/07 là 500. Tổng doanh số ngày trong kỳ bằng MTD của ngày cuối kỳ tương ứng.
4. **Kiểm tra ngày không giao dịch:** 03/06 và 03/07 có doanh số ngày = 0; MTD không giảm nếu mọi khoản trong ví dụ đều không âm.
5. **Reset đầu tháng:** ngày 01/07 MTD = 120, không cộng tiếp 500 từ tháng 6.
6. **Đúng đối chiếu:** tại 04/07, MTD hiện tại 400 so với 04/06 là 450, chênh −50 và tỷ lệ −11,11%; tại 05/07 là 500 so với 500, chênh 0.
7. **Mẫu số 0, ngày thiếu:** không trả vô cực/giá trị giả; kiểm tra chính sách cho tháng thiếu ngày hoặc dữ liệu chưa đầy đủ.
8. **Tính lại sau điều chỉnh:** cùng `as_of`, dữ liệu và phiên bản công thức phải tạo cùng kết quả; nếu dữ liệu đến muộn làm đổi MTD, có nhật ký lý do và phiên bản công bố.
9. **Kiểm tra bộ lọc:** doanh số khi lọc một kênh/ngành hàng phải tính trên cùng kênh/ngành hàng ở cả hiện tại lẫn kỳ trước; tránh lấy MTD phân khúc so với MTD toàn doanh nghiệp.
10. **Kiểm tra quyền truy cập:** khi dùng phân quyền theo vùng/kênh, tử số/mẫu số và đối chiếu đều phải tính trên tập dữ liệu người dùng được phép xem, hoặc công bố rõ KPI tổng được cấp quyền riêng.

Có thể kiểm tra lịch với truy vấn PostgreSQL độc lập:

```sql
-- Với một bảng dim_date vật lý có mỗi ngày duy nhất:
SELECT
    COUNT(*) AS calendar_rows,
    COUNT(DISTINCT calendar_date) AS distinct_days,
    MIN(calendar_date) AS first_day,
    MAX(calendar_date) AS last_day
FROM dim_date
WHERE calendar_date >= DATE '2026-06-01'
  AND calendar_date < DATE '2026-07-06';
-- Kỳ vọng: 35 dòng, 35 ngày khác nhau, 01/06 và 05/07.
```

Nếu ngày 03/07 không có giao dịch và cũng không có bằng chứng nguồn đã tải đủ, phép kiểm tra sẽ báo vấn đề completeness; không được tự dùng `COALESCE` để vượt kiểm tra.

## 11. Bài tập thực hành

Dùng **đúng tám giao dịch và giả định đã chốt** trong mục 3. Tính tay trước, sau đó đối chiếu SQL:

1. Viết lại công thức cửa sổ tính MTD từ bảng `daily` có một dòng/ngày. Vì sao phải `PARTITION BY month_start` và `ORDER BY report_date`?
2. Tính doanh số ngày, MTD và MTD tháng trước tương ứng của ngày **03/07**. Nếu bỏ bảng lịch, ngày này có xuất hiện trong kết quả gom nhóm giao dịch không?
3. Tính chênh lệch tuyệt đối và phần trăm tại ngày **04/07**, làm tròn hai chữ số thập phân.
4. Một dashboard lấy `500` (MTD đến 05/07) chia cho **tổng tháng 6** là `500`, gọi kết quả `0% MoM` của **tháng 7 hoàn chỉnh**. Hãy chỉ ra phần nào là đúng trên số liệu mẫu và phần nào là sai về phương pháp.
5. Nếu dùng `LAG(mtd_net_sales, 1)` trên bảng ngày đã có đủ ngày, giá trị `prior` của 05/07 là bao nhiêu? Nó đại diện cho ngày nào? Có phải MTD 05/06 không?
6. Nếu tháng hiện tại có ngày 31 mà tháng trước không có ngày 31, truy vấn ánh xạ theo cùng `day_of_month` trả gì? Nêu một cách xử lý thay thế và giới hạn của cách đó.
7. Nếu có một giao dịch hợp lệ **70 nghìn VND** của ngày 03/07 nhưng đến hệ thống vào ngày 07/07, báo cáo tính lại sau đó sẽ thay đổi MTD ngày 03, 04, 05 ra sao (giả định không có điều chỉnh khác)? Điều kiện nào để vẫn tái tạo bản công bố cũ?

### Đáp án tự đối chiếu

1. `SUM(daily_net_sales) OVER (PARTITION BY month_start ORDER BY report_date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`. Phân vùng làm MTD đặt lại ở tháng mới; thứ tự ngày quyết định phạm vi tích lũy.
2. Ngày 03/07 có `daily_net_sales = 0`, `mtd_net_sales = 200`, `prior_month_same_day_mtd = 300`. Nếu chỉ `GROUP BY` giao dịch thì **không có dòng ngày 03/07**.
3. `400 − 450 = −50` nghìn VND; `(400−450)/450 × 100 = −11,11%`.
4. Phép tính `500/500−1 = 0%` **trùng hợp** với so MTD 05/07 và MTD 05/06 trong dữ liệu mẫu; nhưng nhãn **“MoM tháng 7 hoàn chỉnh” sai** vì tháng 7 chưa kết thúc và chưa thể công bố tổng cuối tháng. Cần ghi “MTD so với cùng ngày tháng trước”.
5. `LAG(mtd_net_sales,1)` của 05/07 là **400**, tương ứng **MTD ngày 04/07**, không phải **500** của 05/06.
6. `NULL` vì không có ngày tương ứng. Nếu dùng “chốt tại cuối tháng trước”, 31/03 có thể so với 28/02 hoặc 29/02, nhưng hai kỳ khác số ngày; phải ghi rõ quy tắc.
7. Sau khi bổ sung doanh số 70 cho 03/07, MTD 03/07 từ **200 lên 270**, 04/07 từ **400 lên 470**, 05/07 từ **500 lên 570**. Các dòng tháng 6 không đổi; MTD 05/07 mới so với 05/06 là `570 − 500 = 70`, tương đương **+14%**. Muốn tái tạo số cũ phải giữ phiên bản snapshot/as-of trước khi giao dịch đến hoặc truy vấn được lịch sử bản tin đã biết tại thời điểm chốt cũ.

## 12. Mẫu đặc tả trước khi đưa vào dashboard

| Trường đặc tả | Câu hỏi cần trả lời |
|---|---|
| Tên KPI và công thức | Tổng số đo gì? Những giao dịch nào được tính? |
| Ngày nghiệp vụ | Ngày tạo, ngày thanh toán, ngày ghi nhận hay ngày giao? Múi giờ nào? |
| Bộ lịch | Gregorian hay lịch tài chính? Tháng/quý/năm bắt đầu khi nào? |
| Grain | Một dòng giao dịch, một ngày hay một ngày × kênh? Khóa duy nhất? |
| Lũy kế | MTD, QTD hay YTD? Ngày hiện tại có được tính? Khi nào reset? |
| Căn kỳ trước | Cùng ngày trong tháng, cùng số ngày làm việc hay kỳ 4-4-5 tương ứng? |
| Ngày không tồn tại | Ngày 31/29/02 xử lý `NULL`, chặn ở cuối kỳ hay quy tắc khác? |
| Ngày không giao dịch | Đã xác minh nguồn đủ để gán 0 chưa? |
| Tỷ lệ | Mẫu số kỳ trước bằng 0/`NULL` hiển thị thế nào? |
| Nguồn và as-of | Snapshot nào, lịch cập nhật, dữ liệu đến muộn, phiên bản báo cáo? |
| Đối soát | Bộ mẫu đáp án, kiểm tra số ngày, khóa, tổng, ranh giới kỳ. |
| Tiêu thụ | Excel/Power BI/Tableau/Looker dùng cùng lịch, cùng bộ lọc và mô tả chỉ số chưa? |

**Điều cần nhớ:** Để tính lũy kế đáng tin cậy, hãy bắt đầu từ **ngày báo cáo liên tục** và **grain một dòng/ngày**, sau đó dùng `SUM(...) OVER` với phân vùng kỳ rõ ràng. Để so với kỳ trước, phải xác định **ngày tương ứng trên cùng hệ lịch**, độ đầy đủ dữ liệu và quy tắc xử lý ngày không tồn tại. Một tỷ lệ tăng trưởng chỉ hữu ích cho quyết định kinh doanh khi hai phía của phép so sánh thực sự đo **cùng một đối tượng, cùng phạm vi và cùng mức tiến triển thời gian**.
