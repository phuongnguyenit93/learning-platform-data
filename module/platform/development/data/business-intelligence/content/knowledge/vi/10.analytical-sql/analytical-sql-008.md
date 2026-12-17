# Bổ sung ngày không có giao dịch bằng bảng lịch và kiểm tra kỳ báo cáo còn thiếu

## 1. Vấn đề: SQL tổng hợp giao dịch thường làm biến mất ngày không có dữ liệu

Giả sử trưởng bộ phận bán hàng cần báo cáo **doanh thu từng ngày** để theo dõi hoạt động cửa hàng. Bảng giao dịch chỉ có dòng khi phát sinh đơn. Nếu ngày 02/11 không có đơn nào, câu lệnh `GROUP BY transaction_date` sẽ **không trả dòng cho ngày 02/11**. Trên biểu đồ, trục thời gian có thể nhảy từ ngày 01/11 sang ngày 03/11; người xem khó biết đó là ngày doanh thu bằng 0 hay kỳ chưa được tải dữ liệu.

Trong Business Intelligence (BI), báo cáo không chỉ cần tính đúng tổng mà còn phải **đại diện đầy đủ cho các ngày dự kiến phải báo cáo**. Cách phổ biến là tạo **trục ngày (date spine)** từ **bảng lịch (calendar/date dimension)**, sau đó `LEFT JOIN` số liệu giao dịch đã tổng hợp lên trục ngày. Tuy nhiên, `COALESCE(doanh_thu, 0)` một cách vô điều kiện có thể che giấu lỗi nạp dữ liệu. Một ngày **đã xác nhận đầy đủ nhưng không có giao dịch** mới có cơ sở hiển thị `0`; ngày **chưa được đối soát** nên giữ trạng thái `NULL/INCOMPLETE` hoặc cảnh báo phù hợp.

Bài học thuộc chương **SQL phân tích** của module **BUSINESS_INTELLIGENCE** giúp chuẩn hóa cách tạo bảng dữ liệu theo ngày và kiểm tra độ đầy đủ của kỳ báo cáo, trước khi đưa kết quả lên Excel, Power BI, Tableau hoặc Looker. Sau bài này, người học có thể:

- Giải thích vì sao `GROUP BY` trên fact không tạo hàng cho ngày không có giao dịch.
- Thiết kế bảng lịch, trục ngày và trục **ngày × đối tượng** ở mức chi tiết báo cáo phù hợp.
- Dùng `LEFT JOIN`, `COALESCE` và điều kiện kiểm tra trạng thái nạp để phân biệt **0 hợp lệ**, **thiếu dữ liệu** và **không thuộc phạm vi**.
- Tìm các ngày/kỳ báo cáo chưa đủ bằng chứng hoàn tất, kể cả khi ngày đó không có dòng giao dịch.
- Kiểm tra các lỗi thường gặp như `LEFT JOIN` bị biến thành `INNER JOIN`, nhân dòng khi nối dimension hoặc tính sai mẫu số trung bình.
- Tổ chức việc đối soát và cập nhật báo cáo có thể giải thích bằng truy vấn SQL và metadata vận hành.

## 2. Phân biệt ba tình huống: có số, số 0 và chưa biết

Một báo cáo theo ngày cần phân biệt ít nhất các trạng thái sau:

| Tình huống | Bằng chứng từ nguồn | Giá trị KPI nên hiển thị | Ý nghĩa |
| --- | --- | --- | --- |
| **Có giao dịch hợp lệ** | Có các dòng giao dịch đã kiểm tra và kỳ đã được xác nhận đầy đủ | Tổng thực tế (có thể lớn hơn, bằng hoặc nhỏ hơn 0 tùy định nghĩa KPI) | Kết quả đã được đối soát |
| **Không có giao dịch, kỳ đã đầy đủ** | Không có dòng giao dịch nhưng nguồn xác nhận đã nạp/đối soát toàn bộ phạm vi ngày | `0` đối với KPI dạng luồng như số đơn/doanh thu | Ngày hoạt động không phát sinh giao dịch theo KPI |
| **Không biết kỳ đã đủ chưa** | Thiếu xác nhận hoàn thành, nạp dở, lỗi nguồn hoặc thiếu phân vùng | `NULL`, trạng thái `INCOMPLETE` hoặc cảnh báo | Chưa đủ cơ sở khẳng định KPI bằng 0 |
| **Ngoài phạm vi được kỳ vọng** | Cửa hàng chưa khai trương/đã ngừng hoạt động, hoặc ngày nằm ngoài kỳ yêu cầu | Không tạo hàng ở trục ngày × cửa hàng, hoặc gắn `NOT_APPLICABLE` theo chính sách | Không thể gọi là “cửa hàng doanh thu bằng 0” |

**`NULL` không đồng nghĩa `0`.** `0` là một giá trị đo được hoặc được suy ra hợp lệ từ **một ngày đã đủ dữ liệu**; `NULL` thường diễn tả chưa biết, không áp dụng hoặc không tính được, tùy cột. Một ngày có dòng đơn bị hủy nhưng không có đơn hoàn tất cũng có thể có **doanh thu hoàn tất bằng 0**, nếu nguồn đã đủ và định nghĩa KPI loại đơn hủy.

Một phép `LEFT JOIN` chỉ giúp tạo **hàng ngày còn thiếu** trong kết quả. Nó **không tự chứng minh** rằng API đã trả hết trang, pipeline đã xử lý xong hoặc nguồn không có giao dịch. Cần **hợp đồng dữ liệu và bảng kiểm soát mức độ bao phủ** (*coverage/completeness control*).

### 2.1. “Đủ ngày” phải gắn với kỳ, nguồn và phạm vi

Nói “tháng 11 có đủ 30 ngày” chỉ là kiểm tra bảng lịch. Để kết luận **dữ liệu bán hàng tháng 11 đầy đủ**, còn phải xác định:

1. Phạm vi tháng theo **ngày nghiệp vụ** và múi giờ (ví dụ `Asia/Ho_Chi_Minh`).
2. Có dự kiến báo cáo mọi ngày hay chỉ **ngày làm việc/ngày cửa hàng hoạt động**.
3. Trạng thái hoàn tất **của nguồn giao dịch** cho từng ngày, từng tenant/kênh/cửa hàng nếu cần.
4. Đã đọc hết các trang hoặc partition, xử lý cập nhật/hủy/hoàn tiền đến mốc chốt và vượt qua kiểm tra chất lượng chưa.
5. Có kỳ chưa được chốt, chẳng hạn hôm nay mới có dữ liệu tới hết hôm qua.

Nếu kiểm soát chỉ ở **cấp ngày cho cả hệ thống**, nó chỉ đủ để kết luận hoàn thành cho mọi cửa hàng khi nguồn và quy trình đối soát thực sự bảo đảm **mọi cửa hàng thuộc phạm vi** đã được bao phủ. Nếu từng cửa hàng đồng bộ độc lập, trạng thái kiểm soát phải ở **ngày × cửa hàng** hoặc cấp nguồn phân vùng tương ứng.

## 3. Bảng lịch (date dimension) và trục ngày (date spine)

**Bảng lịch** `dim_date` chứa một hàng cho mỗi ngày trong miền lịch sử và tương lai mà hệ thống BI cần. Trường khóa tự nhiên thường là `calendar_date` kiểu `DATE`; có thể bổ sung khóa số `date_key` tùy mô hình. Các thuộc tính hữu ích:

| Cột | Mô tả | Ví dụ |
| --- | --- | --- |
| `calendar_date` | Ngày duy nhất ở mức grain một ngày | `2026-11-02` |
| `calendar_year`, `calendar_month` | Năm, tháng theo lịch dương | `2026`, `11` |
| `week_start_date` | Ngày đầu tuần theo quy tắc được phê duyệt | Thứ Hai của tuần |
| `quarter_key` / `fiscal_period` | Quý hoặc kỳ tài chính nếu sử dụng | `2026Q4` |
| `day_of_week` | Thứ trong tuần | Thứ Hai |
| `is_business_day`, `is_holiday` | Ngày làm việc/ngày nghỉ theo lịch được quản trị | `TRUE`, `FALSE` |
| `month_start`, `month_end` | Ranh giới phục vụ phân nhóm | `2026-11-01`, `2026-11-30` |

**Date spine** là tập các ngày lấy từ bảng lịch cho **một cửa sổ báo cáo cụ thể**. Bảng lịch không cần có dòng giao dịch mới tồn tại. Vì vậy, nó tạo ra các ngày còn thiếu trên biểu đồ trước khi nối dữ liệu fact.

Ví dụ dùng cú pháp **GoogleSQL (BigQuery)**:

```sql
SELECT calendar_date AS report_date
FROM dim_date
WHERE calendar_date >= DATE '2026-11-01'
  AND calendar_date <  DATE '2026-11-08'
ORDER BY report_date;
```

Kết quả có **7 ngày liên tục**, từ 01/11 đến 07/11. Cách lọc khoảng **nửa mở** `[start, end)` giúp không chồng lấn hai kỳ liên tiếp. Khi dùng kiểu `TIMESTAMP`, phải quy về múi giờ nghiệp vụ trước khi trích ngày; không dùng ngày UTC để báo cáo theo ngày Việt Nam nếu các giao dịch sát nửa đêm có thể chuyển ngày.

### 3.1. Tạo ngày khi chưa có bảng lịch vật lý

Trong BigQuery, có thể tạo một trục ngày tạm:

```sql
SELECT day AS report_date
FROM UNNEST(
  GENERATE_DATE_ARRAY(DATE '2026-11-01', DATE '2026-11-07')
) AS day
ORDER BY report_date;
```

`GENERATE_DATE_ARRAY` dùng **hai đầu mút bao gồm**, khác điều kiện nửa mở ở truy vấn `dim_date`. Với PostgreSQL có thể dùng `generate_series`; với SQL Server hoặc hệ khác, dùng bảng lịch hoặc cơ chế sinh dãy được hỗ trợ. **Không chuyển nguyên cú pháp BigQuery sang hệ quản trị khác** khi chưa kiểm tra.

Bảng lịch vật lý vẫn hữu ích vì quản lý **ngày lễ, tuần ISO, kỳ tài chính, ngày làm việc và lịch sử quy tắc** ở một nơi, thay vì mỗi dashboard tự tính khác nhau.

### 3.2. Chọn đúng mức chi tiết: ngày khác ngày × cửa hàng

Nếu báo cáo chỉ hiển thị doanh thu **toàn hệ thống theo ngày**, trục gồm 7 ngày. Nếu cần doanh thu **theo từng cửa hàng và ngày**, trục phải gồm các tổ hợp **ngày × cửa hàng đủ điều kiện**. Với hai cửa hàng hoạt động cả bảy ngày, trục có `7 × 2 = 14` hàng.

Không `CROSS JOIN` tất cả cửa hàng lịch sử với tất cả ngày một cách mù quáng. Nếu S02 chỉ khai trương ngày 03/11, hai ngày 01–02/11 **không phải ngày kỳ vọng của S02** theo một báo cáo phạm vi cửa hàng đang vận hành tại ngày đó. Cần dùng `active_from_date` và `active_to_date` hoặc bảng lịch hoạt động có hiệu lực. **Đóng cửa cuối tuần** lại là một chính sách riêng: báo cáo lịch có thể vẫn muốn hiển thị 0 doanh thu vào ngày đóng cửa, hoặc loại ngày khỏi phép tính “doanh thu trung bình mỗi ngày mở cửa”.

## 4. Ví dụ dữ liệu: không giao dịch hay chưa nạp xong?

**Tình huống minh họa giả định:** Chuỗi bán lẻ có hai cửa hàng `S01` và `S02`, đều thuộc phạm vi báo cáo trong **01–07/11/2026**. Mỗi dòng giao dịch dưới đây là một đơn hoàn tất với một dòng bán, doanh thu thuần tính bằng **VND chưa gồm VAT**, đã xử lý chiết khấu và hoàn tiền theo quy tắc đã chốt. Mốc báo cáo là ngày nghiệp vụ tại Việt Nam.

| `order_id` | Ngày giao dịch | Cửa hàng | Doanh thu thuần (VND) |
| --- | --- | --- | ---: |
| O101 | 01/11 | S01 | 300.000 |
| O102 | 01/11 | S02 | 150.000 |
| O103 | 03/11 | S01 | 200.000 |
| O104 | 05/11 | S01 | 400.000 |
| O105 | 06/11 | S02 | 250.000 |

**Bảng kiểm soát tải dữ liệu** `source_daily_control` gồm một hàng cho mỗi **ngày × nguồn `SALES`**, và xác nhận tính đầy đủ đối với **cả hai cửa hàng** trong ví dụ. Các ngày 01–06 đã tải/đối soát thành công; ngày 07 đang nạp dở, chưa được công nhận là đầy đủ.

| Ngày nghiệp vụ | `load_status` | `reconciled` | Ý nghĩa |
| --- | --- | --- | --- |
| 01/11 | COMPLETE | TRUE | Đã đủ |
| 02/11 | COMPLETE | TRUE | Đã đủ, không có đơn hoàn tất |
| 03/11 | COMPLETE | TRUE | Đã đủ |
| 04/11 | COMPLETE | TRUE | Đã đủ, không có đơn hoàn tất |
| 05/11 | COMPLETE | TRUE | Đã đủ |
| 06/11 | COMPLETE | TRUE | Đã đủ |
| 07/11 | INCOMPLETE | FALSE | Chưa kết luận được doanh thu cuối ngày |

**Dữ liệu mong đợi sau bổ sung trục ngày × cửa hàng:**

| Ngày | S01 (VND) | S02 (VND) | Trạng thái ngày |
| --- | ---: | ---: | --- |
| 01/11 | 300.000 | 150.000 | COMPLETE |
| 02/11 | **0** | **0** | COMPLETE |
| 03/11 | 200.000 | **0** | COMPLETE |
| 04/11 | **0** | **0** | COMPLETE |
| 05/11 | 400.000 | **0** | COMPLETE |
| 06/11 | **0** | 250.000 | COMPLETE |
| 07/11 | **NULL** | **NULL** | INCOMPLETE |

Các ngày **02/11 và 04/11** có doanh thu bằng 0 **vì nguồn đã đối soát đủ**. Riêng ngày **07/11** không thể gán 0 chỉ vì chưa thấy giao dịch. Tổng doanh thu **trên sáu ngày đã hoàn tất** là `900.000 VND` của S01 cộng `400.000 VND` của S02, bằng **1.300.000 VND**. Đây **chưa phải tổng đã chốt của cả cửa sổ 01–07/11**.

Trong 14 hàng `ngày × cửa hàng` dự kiến, có **12 hàng của ngày COMPLETE** (5 hàng có số tiền dương và 7 hàng doanh thu 0) và **2 hàng INCOMPLETE**. Những phép đếm này giúp kiểm tra độ bao phủ tốt hơn chỉ đếm năm dòng giao dịch gốc.

## 5. SQL hoàn chỉnh: tạo date spine, tổng hợp trước khi nối, giữ trạng thái đầy đủ

Đoạn SQL sau dùng **GoogleSQL (BigQuery)** với các bảng giả định:

- `dim_date(calendar_date)`: mỗi ngày duy nhất một hàng.
- `dim_store(store_id, active_from_date, active_to_date, is_reportable)`: một hàng cho mỗi cửa hàng trong ví dụ; `active_to_date` là mốc **loại trừ** hoặc `NULL` nếu đang hoạt động. Nếu danh mục theo SCD Type 2, cần kiểm tra không chồng lấn khoảng hiệu lực.
- `fact_sales_line(transaction_date, store_id, order_id, net_revenue_vnd, order_status)`: `transaction_date` là kiểu `DATE` đã chuẩn về ngày nghiệp vụ Việt Nam; một dòng bán không trùng khóa.
- `source_daily_control(source_name, business_date, load_status, reconciled)`: đúng **một hàng cho một nguồn và ngày**. Chỉ được gắn `COMPLETE` và `reconciled=TRUE` khi pipeline đã nạp/kiểm tra đủ toàn bộ hai cửa hàng.

```sql
WITH date_spine AS (
  SELECT calendar_date AS report_date
  FROM dim_date
  WHERE calendar_date >= DATE '2026-11-01'
    AND calendar_date <  DATE '2026-11-08'
),
expected_store_dates AS (
  SELECT d.report_date, s.store_id
  FROM date_spine AS d
  JOIN dim_store AS s
    ON d.report_date >= s.active_from_date
   AND (s.active_to_date IS NULL
        OR d.report_date < s.active_to_date)
  WHERE s.is_reportable = TRUE
),
daily_sales AS (
  SELECT
    transaction_date AS report_date,
    store_id,
    SUM(net_revenue_vnd) AS revenue_vnd,
    COUNT(DISTINCT order_id) AS completed_orders
  FROM fact_sales_line
  WHERE transaction_date >= DATE '2026-11-01'
    AND transaction_date <  DATE '2026-11-08'
    AND order_status = 'COMPLETED'
  GROUP BY transaction_date, store_id
),
daily_control AS (
  SELECT business_date AS report_date,
         load_status, reconciled
  FROM source_daily_control
  WHERE source_name = 'SALES'
    AND business_date >= DATE '2026-11-01'
    AND business_date <  DATE '2026-11-08'
)
SELECT
  g.report_date,
  g.store_id,
  CASE
    WHEN c.load_status = 'COMPLETE'
         AND c.reconciled IS TRUE
      THEN COALESCE(s.revenue_vnd, 0)
    ELSE NULL
  END AS net_revenue_vnd,
  CASE
    WHEN c.load_status = 'COMPLETE'
         AND c.reconciled IS TRUE
      THEN COALESCE(s.completed_orders, 0)
    ELSE NULL
  END AS completed_orders,
  CASE
    WHEN c.report_date IS NULL THEN 'MISSING_CONTROL'
    WHEN c.load_status = 'COMPLETE'
         AND c.reconciled IS TRUE THEN 'COMPLETE'
    ELSE 'INCOMPLETE'
  END AS coverage_status
FROM expected_store_dates AS g
LEFT JOIN daily_sales AS s
  ON g.report_date = s.report_date
 AND g.store_id = s.store_id
LEFT JOIN daily_control AS c
  ON g.report_date = c.report_date
ORDER BY g.report_date, g.store_id;
```

**Giải thích từng bước:**

1. `date_spine` tạo đủ bảy ngày mong đợi, dù không có đơn nào.
2. `expected_store_dates` nhân ngày với các cửa hàng **thuộc phạm vi theo ngày đó**; đây là **grain kết quả** một ngày – một cửa hàng.
3. `daily_sales` lọc trạng thái hợp lệ và **tổng hợp fact về đúng grain** trước khi ghép, giảm rủi ro nhân doanh thu khi `JOIN`.
4. `LEFT JOIN daily_sales` giữ các tổ hợp không có giao dịch (các cột `s.*` sẽ `NULL`).
5. `LEFT JOIN daily_control` lấy bằng chứng ngày đã được tải/đối soát.
6. `CASE` chỉ đổi doanh thu và số đơn từ `NULL` sang **0** khi `coverage_status` thực sự là `COMPLETE`; ngày chưa đủ dữ liệu vẫn giữ `NULL`.

Không được dùng bảng kiểm soát thiếu hoặc trạng thái `COMPLETE` được tạo chỉ từ `MAX(transaction_date)`: việc thấy giao dịch ngày 06/11 **không chứng minh** toàn bộ giao dịch của ngày 02/11 đã về đủ. Trạng thái hoàn tất phải dựa trên **manifest/đối soát nguồn, số bản ghi kỳ vọng, việc đọc hết phân trang, watermark hoặc hợp đồng công bố** phù hợp từng nguồn.

### 5.1. Lỗi phổ biến: biến LEFT JOIN thành INNER JOIN

Truy vấn sau **sai mục tiêu tạo ngày không có giao dịch**:

```sql
SELECT d.calendar_date, SUM(f.net_revenue_vnd) AS revenue_vnd
FROM dim_date AS d
LEFT JOIN fact_sales_line AS f
  ON d.calendar_date = f.transaction_date
WHERE d.calendar_date >= DATE '2026-11-01'
  AND d.calendar_date <  DATE '2026-11-08'
  AND f.order_status = 'COMPLETED'
GROUP BY d.calendar_date;
```

Điều kiện `f.order_status = 'COMPLETED'` ở **WHERE** loại những hàng `LEFT JOIN` không khớp fact (vì `f.order_status` là `NULL`). Kết quả lại mất ngày không có giao dịch. Cần lọc fact trong CTE như truy vấn chính hoặc đặt điều kiện tương ứng **trong ON** khi phép nối đúng grain, tránh lọc cột phía phải sau `LEFT JOIN`.

Một lỗi khác là `WHERE s.revenue_vnd > 0` ở ngoài cùng: nó xóa ngày doanh thu **0 hợp lệ** và có thể xóa cả ngày doanh thu âm do hoàn tiền/điều chỉnh, dù chính sách KPI có thể cho phép âm. Bộ lọc giao diện phải được thiết kế để người dùng **nhìn được ngày zero và trạng thái thiếu**.

### 5.2. Bảo đảm `dim_date` và chiều cửa hàng không làm nhân dòng

**Bảng lịch cần có duy nhất một dòng cho mỗi `calendar_date`**. Nếu bảng lịch có hai dòng cho cùng ngày, join làm nhân doanh thu. Tương tự, nếu hai bản ghi SCD của `dim_store` đều hiệu lực ở ngày 03/11 cho S01, trục ngày × cửa hàng có thể sinh hai hàng S01/03-11. Khi đó tổng báo cáo sai ngay cả khi bản ghi fact hoàn toàn đúng.

Trước khi dùng kết quả, cần xác minh:

- `dim_date.calendar_date` là duy nhất, phạm vi lịch không thiếu ngày.
- Mỗi `store_id` trong `dim_store` có **tối đa một** bản ghi hợp lệ tại mỗi ngày báo cáo.
- `source_daily_control` có **một** kết quả kiểm soát cuối cùng cho mỗi nguồn × ngày; nếu giữ lịch sử nhiều lần chạy, phải chọn **phiên bản đã duyệt/as-of** trước khi join.
- `daily_sales` đã tổng hợp đúng mức ngày × cửa hàng; nguồn fact không trùng khóa giao dịch/dòng bán.
- Fact phát sinh ở cửa hàng ngoài trục kỳ vọng phải được **báo ngoại lệ**, không âm thầm mất doanh thu vì join ngược vào trục hợp lệ.

## 6. Kiểm tra kỳ báo cáo còn thiếu: tìm khoảng trống chứ không chỉ vẽ biểu đồ

Một trục ngày đầy đủ **không đồng nghĩa dữ liệu đầy đủ**. Cần có phép kiểm tra riêng theo ngày và theo kỳ để hỏi: “Ngày nào chưa hoàn thành? Có ngày nào chưa có dòng kiểm soát? Có đủ mọi ngày dự kiến của kỳ cần công bố chưa?”.

### 6.1. Tìm các ngày chưa có xác nhận hoàn tất

Giả sử `source_daily_control` có một dòng cho mỗi ngày × nguồn, truy vấn BigQuery sau tìm ngày chưa đủ điều kiện:

```sql
WITH expected_days AS (
  SELECT calendar_date AS report_date
  FROM dim_date
  WHERE calendar_date >= DATE '2026-11-01'
    AND calendar_date <  DATE '2026-11-08'
)
SELECT
  d.report_date,
  CASE
    WHEN c.business_date IS NULL THEN 'MISSING_CONTROL'
    WHEN c.load_status = 'COMPLETE'
         AND c.reconciled IS TRUE THEN 'COMPLETE'
    ELSE 'INCOMPLETE'
  END AS day_status
FROM expected_days AS d
LEFT JOIN source_daily_control AS c
  ON c.business_date = d.report_date
 AND c.source_name = 'SALES'
WHERE c.business_date IS NULL
   OR COALESCE(c.load_status, 'UNKNOWN') <> 'COMPLETE'
   OR COALESCE(c.reconciled, FALSE) = FALSE
ORDER BY d.report_date;
```

Theo dữ liệu mẫu, truy vấn trả về **07/11/2026 – INCOMPLETE**. Nếu không có dòng control ngày 04/11, kết quả phải trả thêm **04/11 – MISSING_CONTROL**, dù không có đơn nào trong fact. Đây là điểm khác biệt quan trọng giữa **“ngày không giao dịch”** và **“ngày chưa có bằng chứng nạp đủ”**.

Nếu nguồn chỉ làm việc từ Thứ Hai đến Thứ Sáu hoặc cửa hàng nghỉ theo lịch, phải **xây tập `expected_days` theo phạm vi nghiệp vụ**. Không mặc định lọc `is_business_day=TRUE` cho doanh nghiệp bán lẻ mở cửa cả cuối tuần.

### 6.2. Kiểm tra độ bao phủ của một cửa sổ báo cáo

Đối với cửa sổ 01–07/11, số ngày **dự kiến** là bảy. Một truy vấn kiểm soát minh họa:

```sql
WITH expected_days AS (
  SELECT calendar_date
  FROM dim_date
  WHERE calendar_date >= DATE '2026-11-01'
    AND calendar_date <  DATE '2026-11-08'
),
coverage AS (
  SELECT
    d.calendar_date,
    CASE WHEN c.load_status = 'COMPLETE'
               AND c.reconciled IS TRUE
         THEN TRUE ELSE FALSE END AS is_complete
  FROM expected_days AS d
  LEFT JOIN source_daily_control AS c
    ON d.calendar_date = c.business_date
   AND c.source_name = 'SALES'
)
SELECT
  COUNT(*) AS expected_days,
  COUNTIF(is_complete) AS complete_days,
  COUNTIF(NOT is_complete) AS incomplete_days,
  COUNTIF(NOT is_complete) = 0 AS can_publish_complete_window
FROM coverage;
```

Theo ví dụ: `expected_days = 7`, `complete_days = 6`, `incomplete_days = 1`, `can_publish_complete_window = FALSE`. Vì vậy, có thể công bố **kết quả tạm tính của sáu ngày đã đủ** kèm nhãn phạm vi, nhưng **không** công bố 1.300.000 VND như tổng cuối cùng của cả bảy ngày.

Khi chuyển lên **báo cáo tháng**, `expected_days` phải chứa **toàn bộ ngày cần có của tháng**, không phải chỉ bảy ngày mẫu. Ví dụ tháng 11/2026 theo lịch dương có **30 ngày**, không thể tuyên bố đủ tháng từ phép kiểm tra phạm vi 01–07/11.

### 6.3. Kiểm tra cấp ngày × cửa hàng, không chỉ cấp ngày

Trong doanh nghiệp có nhiều pipeline độc lập, một ngày có thể hoàn tất cho S01 nhưng **chưa hoàn tất cho S02**. Khi đó cần một bảng `store_daily_control(business_date, store_id, status, reconciled)` theo đúng grain **ngày × cửa hàng**. Kết quả một cửa hàng có nguồn hoàn tất có thể hiển thị 0; cửa hàng còn lỗi phải giữ NULL dù cùng ngày.

Không dùng `COUNT(DISTINCT report_date)` trên giao dịch làm phép kiểm tra bao phủ: một ngày có một đơn từ S01 không chứng minh S02 đã đồng bộ. Tạo trục **ngày × cửa hàng hợp lệ**, `LEFT JOIN` trạng thái kiểm soát ở cùng grain và kiểm tra toàn bộ hàng bắt buộc.

## 7. Ảnh hưởng đến KPI, biểu đồ và phép so sánh kỳ

Việc thêm ngày 0 không đơn thuần để biểu đồ đẹp; nó **thay đổi mẫu số** của các chỉ số bình quân:

| Cách tính | Dữ liệu của sáu ngày đã hoàn tất | Kết quả |
| --- | --- | ---: |
| Tổng doanh thu đã xác nhận | 450.000 + 0 + 200.000 + 0 + 400.000 + 250.000 | **1.300.000 VND** |
| Trung bình doanh thu **mỗi ngày đã hoàn tất** | 1.300.000 / 6 | **≈ 216.666,67 VND/ngày** |
| Trung bình **trên ngày có doanh thu dương** | 1.300.000 / 4 | **325.000 VND/ngày** |
| Trung bình của đủ bảy ngày | Chưa đủ dữ liệu ngày 07/11 | **Chưa kết luận được** |

Trên sáu ngày đã hoàn tất, các ngày có giao dịch là 01, 03, 05, 06/11 — **bốn ngày**. Nếu báo cáo định nghĩa “doanh thu bình quân mỗi ngày trong phạm vi được xác nhận”, phải bao gồm **hai ngày có doanh thu bằng 0** (02 và 04/11). Tính trung bình chỉ từ những ngày hiện diện trong fact có thể làm kết quả cao giả tạo.

Với doanh thu cửa hàng có thể cho phép âm do điều chỉnh, **ngày có giao dịch** không nhất thiết tương đương **ngày doanh thu dương**; hãy đặt tên mẫu số chính xác. Với tỷ lệ chuyển đổi, tỷ lệ giao đúng hạn hay giá trị đơn trung bình, không cộng/trung bình đơn giản các tỷ lệ ngày: phải tính lại từ tử số/mẫu số của cùng phạm vi và cùng trạng thái hoàn tất.

### 7.1. Bình quân trượt và window functions

Sau khi xây bảng ngày có `coverage_status`, SQL có thể dùng `AVG(net_revenue_vnd) OVER (...) ` để tính bình quân trượt. Nhưng lưu ý:

- `AVG` **bỏ qua NULL**: thiếu ngày dữ liệu có thể khiến “trung bình bảy ngày” thực chất chỉ dùng sáu ngày.
- `ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` lấy **bảy dòng** chứ không nhất thiết bảy ngày nếu date spine không liên tục hoặc bị nhân dòng.
- Phải kiểm tra **số ngày đầy đủ trong cửa sổ** trước khi công bố số “bình quân 7 ngày”. Nếu chưa đủ, có thể hiển thị `NULL` hoặc “chưa đủ kỳ” theo chính sách.

Một cách triển khai là tính đồng thời `COUNTIF(coverage_status = 'COMPLETE') OVER (...)` và chỉ xuất kết quả khi **đếm đúng 7 ngày** trên trục ngày liên tục. Nếu còn nhiều cửa hàng, phải phân vùng theo `store_id`; không tính lẫn các cửa hàng trong một cửa sổ.

### 7.2. MoM/YoY và kỳ chưa chốt

Nếu so sánh **MTD** (month-to-date) từ 01 đến 07/11 nhưng ngày 07 chưa hoàn tất, không so tổng tạm tính đó với toàn bộ tháng 10 hoặc toàn bộ tháng 11 năm trước rồi gọi là tăng trưởng MoM/YoY chuẩn. Chọn **kỳ có cùng phạm vi số ngày đã được xác nhận**, hoặc giữ trạng thái tạm tính và chờ đủ kỳ theo chính sách báo cáo. Ngày nghỉ và số ngày làm việc khác nhau có thể cần thêm góc nhìn so sánh cùng số ngày hoạt động.

Đối với chỉ số theo kỳ đã chốt, cần kiểm tra **bảng lịch không thiếu ngày**, **nguồn hoàn tất từng ngày** và **phạm vi chiều tổ chức không có lỗ hổng**. Nếu đổi múi giờ hoặc lịch tài chính, phải áp cùng quy tắc thời gian cho kỳ hiện tại và kỳ tham chiếu.

## 8. Các lỗi thực hành và cách phát hiện

| Lỗi | Hậu quả | Phương pháp kiểm tra / sửa |
| --- | --- | --- |
| Chỉ `GROUP BY` fact, không có date spine | Bỏ mất ngày 0, trục ngày đứt đoạn | Tạo `dim_date` và `LEFT JOIN` số liệu đã tổng hợp |
| `COALESCE` mọi ngày thiếu thành 0 | Che giấu kỳ chưa nạp hoặc nguồn lỗi | Chỉ đặt 0 khi có **bằng chứng COMPLETE** đúng grain |
| Lọc cột fact ở `WHERE` sau `LEFT JOIN` | Loại các hàng không có giao dịch | Lọc fact trong CTE hoặc điều kiện `ON` phù hợp |
| Nối giao dịch chi tiết trước khi chốt grain | Nhân dòng và nhân KPI khi có quan hệ một–nhiều | Tổng hợp fact về grain của trục trước khi nối |
| Trùng ngày trong `dim_date` hoặc chồng lấn SCD | Nhân hàng ngày hoặc nhân doanh thu | Kiểm tra khóa duy nhất và khoảng hiệu lực không chồng lấn |
| Không có dòng control cho một ngày | Không biết 0 hay chưa nạp | Gắn `MISSING_CONTROL`, không tự tạo trạng thái COMPLETE |
| Coi `MAX(transaction_date)` là dấu hoàn tất | Bỏ qua trang/chi nhánh hoặc cập nhật muộn | Dùng manifest, đối soát số dòng/tổng, watermark, trạng thái batch |
| Dùng `COUNT(DISTINCT transaction_date)` để đo độ đủ | Ngày không giao dịch bị đánh dấu thiếu, hoặc không phát hiện thiếu một cửa hàng | So với tập **ngày × phạm vi kỳ vọng** và trạng thái nguồn |
| Tính bình quân trên các hàng fact đang có | Bỏ ngày 0 và làm cao chỉ số trung bình | Dùng bảng ngày; định nghĩa rõ số ngày đủ điều kiện |
| Trộn NULL với 0 trên dashboard | Người dùng hiểu sai chất lượng dữ liệu | Có cột `coverage_status`, tooltip/nhãn độ mới và quy tắc hiển thị |
| `CROSS JOIN` ngày với cửa hàng ngoài thời gian hoạt động | Tạo ngày 0 giả cho cửa hàng chưa khai trương/đã đóng | Lọc cửa hàng theo ngày hiệu lực hoặc lịch hoạt động |
| Bảng kiểm soát có nhiều bản ghi cho một ngày | `LEFT JOIN` nhân hàng, sai số | Chọn đúng phiên bản `run_id` đã duyệt trước khi nối |

### 8.1. Bộ kiểm tra SQL tối thiểu

Trước khi phát hành bảng phục vụ dashboard, nên có ít nhất:

1. **Tính liên tục của lịch:** số ngày duy nhất của bảng lịch bằng số ngày dự kiến của kỳ.
2. **Độ duy nhất của grain:** không trùng cặp `(report_date, store_id)` trong bảng kết quả.
3. **Kiểm soát đối chiếu:** tổng doanh thu **của các ngày COMPLETE** từ bảng có date spine khớp tổng fact đã chuẩn hóa với cùng bộ lọc, cùng phạm vi.
4. **Trạng thái nạp:** ngày thiếu control hoặc INCOMPLETE có doanh thu/số đơn hiển thị `NULL` theo quy tắc đã duyệt; không bị biến thành 0.
5. **Kiểm tra ngoại phạm vi:** giao dịch thuộc cửa hàng không hợp lệ vào ngày giao dịch được ghi nhận lỗi/ngoại lệ thay vì mất khỏi tổng mà không có cảnh báo.
6. **Độ mới:** ngày cuối nguồn đối soát đủ (`data_as_of`) và lần nạp thành công gần nhất (`last_successful_refresh`) được ghi riêng.

Nếu cần xác nhận **bảy ngày có đủ từng cửa hàng**, số hàng kỳ vọng là 14 nhưng điều kiện mạnh hơn là **14 khóa ngày–cửa hàng duy nhất và 14 trạng thái COMPLETE**. Trong ví dụ chỉ có 12 hàng COMPLETE; vì vậy toàn cửa sổ chưa đạt nghiệm thu dù bảng kết quả đã có đủ 14 dòng.

### 8.2. Vì sao số dòng dự kiến vẫn chưa đủ để tuyên bố đúng?

Nếu pipeline bỏ mất đơn O103 nhưng lại tải trùng O104, có thể vẫn có **năm dòng nguồn** và nhiều kiểm tra số dòng sẽ không phát hiện. Cần xác minh khóa `order_id`/`order_line_id`, phép tổng và khả năng đối soát với nguồn. Nếu source `COMPLETED` cho một ngày nhưng một dòng bán có `net_revenue_vnd = NULL` do lỗi parse, `SUM` có thể bỏ qua giá trị này và trả tổng thấp mà không báo. Chỉ cho phép `reconciled=TRUE` khi **quy tắc chất lượng bắt buộc** đã được kiểm tra xong.

## 9. Quy trình vận hành và cập nhật báo cáo BI

```mermaid
flowchart TD
    A["Xác định kỳ, múi giờ, đối tượng được kỳ vọng"] --> B["Sinh trục ngày từ bảng lịch"]
    C["Nạp và chuẩn hóa giao dịch từ nguồn"] --> D["Đối soát trạng thái ngày × nguồn/phạm vi"]
    D --> E{"Hoàn tất và chất lượng đạt?"}
    E -->|Có| F["Tổng hợp fact đến grain báo cáo"]
    E -->|Chưa| G["Gắn INCOMPLETE/MISSING_CONTROL"]
    B --> H["LEFT JOIN trục ngày và fact đã tổng hợp"]
    F --> H
    G --> H
    H --> I["Chỉ COALESCE thành 0 ở kỳ COMPLETE"]
    I --> J["Kiểm tra ngày thiếu, số hàng, tổng KPI"]
    J --> K{"Toàn kỳ đã được xác nhận?"}
    K -->|Có| L["Công bố KPI/kỳ hoàn chỉnh"]
    K -->|Chưa| M["Giữ bản chốt cũ hoặc hiển thị tạm tính + cảnh báo"]
    L --> N["Excel / Power BI / Tableau / Looker"]
    M --> N
```

**Thực tế triển khai:** Có thể tạo bảng `mart_store_daily_sales` với `report_date`, `store_id`, `net_revenue_vnd`, `completed_orders`, `coverage_status`, `data_as_of` và `run_id`. Tableau/Looker/Power BI dùng bảng này để vẽ biểu đồ ngày, còn Excel có thể tạo PivotTable từ cùng nguồn. Nếu tính `0` riêng trong từng công cụ mà không truyền trạng thái hoàn tất, kết quả giữa các dashboard dễ lệch.

Với bảng tính **Excel**, thiết lập trục ngày liên tục rồi ghép doanh thu bằng Power Query hoặc hàm tra cứu; với **Power BI**, dùng bảng Date có quan hệ đúng grain, bảo đảm trục hiển thị đủ ngày và measure giữ nguyên ý nghĩa `BLANK` so với 0. Trong **Tableau/Looker**, chức năng hiển thị ngày thiếu có thể lấp trống trực quan, nhưng **không thay thế** truy vấn kiểm tra việc nạp đầy đủ ở nguồn.

## 10. Bài thực hành và tự đối chiếu

**Tình huống độc lập:** Một nhà bán lẻ có hai cửa hàng `A` và `B` hoạt động liên tục từ **01 đến 05/12/2026**, muốn theo dõi doanh thu thuần theo ngày. Mọi số tiền tính bằng **nghìn VND**, một dòng là một đơn hoàn tất. Dữ liệu fact đã được chuẩn hóa như sau:

| Ngày | Cửa hàng | `order_id` | Doanh thu thuần (nghìn VND) |
| --- | --- | --- | ---: |
| 01/12 | A | OA1 | 100 |
| 01/12 | B | OB1 | 200 |
| 03/12 | A | OA2 | 150 |
| 04/12 | B | OB2 | 300 |

**Bảng kiểm soát nạp dữ liệu:** 01/12, 02/12, 03/12 và 04/12 có trạng thái `COMPLETE` và đã đối soát đầy đủ cho hai cửa hàng; **05/12 đang `INCOMPLETE`**. Giả sử chưa có sai khác khóa và nguồn đã đồng nhất múi giờ nghiệp vụ.

Hãy tự thực hiện trước khi xem gợi ý:

1. Tạo trục ngày cho 01–05/12 rồi tạo grain **ngày × cửa hàng**. Có bao nhiêu hàng phải xuất hiện?
2. Tính doanh thu mỗi ngày của A/B theo nguyên tắc `0` khi COMPLETE và `NULL` khi INCOMPLETE.
3. Tính tổng doanh thu của **bốn ngày đã chốt**, số ngày trọn vẹn đã xác nhận và doanh thu bình quân mỗi ngày hoàn tất của toàn hệ thống.
4. Viết SQL (hoặc pseudocode SQL) dùng bảng lịch, `LEFT JOIN` tổng hợp fact và trạng thái nguồn; nêu vị trí lọc `order_status` để không xóa ngày 0.
5. Nêu tối thiểu bốn kiểm tra nghiệm thu; giải thích tại sao không được tuyên bố toàn kỳ 01–05/12 đã đầy đủ.

**Tự đối chiếu:**

| Ngày | A (nghìn VND) | B (nghìn VND) | Trạng thái |
| --- | ---: | ---: | --- |
| 01/12 | 100 | 200 | COMPLETE |
| 02/12 | **0** | **0** | COMPLETE |
| 03/12 | 150 | **0** | COMPLETE |
| 04/12 | **0** | 300 | COMPLETE |
| 05/12 | **NULL** | **NULL** | INCOMPLETE |

- Có `5 × 2 = 10` hàng ngày × cửa hàng dự kiến; `4 × 2 = 8` hàng COMPLETE và hai hàng chưa hoàn tất.
- Tổng doanh thu bốn ngày đã xác nhận: `100 + 200 + 150 + 300 = 750 nghìn VND`; trung bình `750/4 = 187,5 nghìn VND/ngày`. Không lấy 750/3 vì chỉ có giao dịch vào ba ngày 01, 03, 04; cũng không lấy 750/5 vì ngày 05 chưa đủ dữ liệu.
- Nguồn còn ngày 05 INCOMPLETE nên tổng toàn cửa sổ chưa thể chốt. Kiểm tra nên bao gồm lịch đủ năm ngày, duy nhất ngày–cửa hàng, tổng fact khớp mart cho ngày COMPLETE, giữ NULL ở ngày chưa hoàn tất, không trùng khóa đơn và có mốc cập nhật theo nguồn.

**Ghi nhớ:** Bổ sung ngày thiếu vào báo cáo SQL không phải thao tác “thêm số 0 cho biểu đồ đẹp”. Cần **bảng lịch đúng kỳ, trục theo đúng grain, LEFT JOIN không làm mất hàng và bằng chứng dữ liệu hoàn tất trước khi thay NULL bằng 0**. Chỉ khi đồng thời kiểm tra được ngày dự kiến, trạng thái bao phủ và tổng số liệu, dashboard BI mới phản ánh chính xác cả những ngày không có giao dịch lẫn những kỳ chưa thể kết luận.
