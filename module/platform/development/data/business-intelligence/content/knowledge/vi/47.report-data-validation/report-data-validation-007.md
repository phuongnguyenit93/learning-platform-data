# Kiểm tra dữ liệu rỗng, ngoại lệ, bản ghi muộn và dữ liệu sửa hồi tố

Trong **Business Intelligence (BI)**, một báo cáo có thể cộng đúng các dòng dữ liệu nhưng vẫn đưa ra kết luận sai nếu nguồn thiếu giá trị, có giao dịch bất thường, nhận dữ liệu trễ hoặc sửa lại giao dịch của kỳ đã báo cáo. Kiểm tra số liệu vì vậy cần xem cả giá trị, thời điểm phát sinh, thời điểm hệ thống nhận dữ liệu và lịch sử thay đổi.

Bài học thuộc chương **Kiểm tra số liệu** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là kiểm tra dữ liệu rỗng, ngoại lệ, bản ghi muộn và dữ liệu sửa hồi tố; xác định cách xử lý có căn cứ; giữ dấu vết kiểm toán; và đối soát lại báo cáo sau mỗi lần cập nhật.

Sau bài học, bạn có thể:

- Phân biệt `NULL`, chuỗi rỗng, giá trị không hợp lệ và số 0 hợp lệ.
- Thiết kế quy tắc kiểm tra tính đầy đủ, hợp lệ, duy nhất và nhất quán.
- Phát hiện ngoại lệ bằng ngưỡng nghiệp vụ và phân tích thống kê.
- Phân biệt ngày nghiệp vụ với ngày nạp dữ liệu để nhận diện bản ghi đến muộn.
- Xử lý dữ liệu sửa hồi tố mà không đếm đồng thời phiên bản cũ và mới.
- Xây dựng quy trình giữ dữ liệu gốc, cách ly bản ghi lỗi và ghi nhận quyết định xử lý.
- Đối soát tổng doanh thu, số bản ghi và trạng thái ngoại lệ trước khi công bố báo cáo.

## 1. Bốn tình huống cần kiểm tra

| Tình huống | Dấu hiệu | Rủi ro nếu xử lý sai |
|---|---|---|
| **Dữ liệu rỗng** | Thiếu doanh thu, ngày, mã đơn hoặc khu vực; có chuỗi rỗng/placeholder. | Tổng bị thiếu, nhóm dữ liệu không đầy đủ hoặc phép tính chia sai. |
| **Ngoại lệ** | Giá trị quá lớn/nhỏ, số âm, tỷ lệ bất thường hoặc trạng thái không hợp lệ. | Xóa nhầm giao dịch thật hoặc để lỗi nguồn làm lệch KPI. |
| **Bản ghi muộn** | Giao dịch phát sinh trong kỳ trước nhưng chỉ được nạp vào kỳ sau. | Báo cáo kỳ phát sinh bị thiếu và số liệu giữa các lần chạy không nhất quán. |
| **Sửa hồi tố** | Bản ghi của kỳ cũ được điều chỉnh sau khi đã báo cáo. | Đếm cả phiên bản cũ và mới, hoặc không giải thích được vì sao số liệu lịch sử thay đổi. |

Các tình huống có thể xuất hiện cùng lúc. Một giao dịch đến muộn cũng có thể có giá trị bất thường; một bản ghi sửa hồi tố có thể thay đổi khu vực hoặc ngày nghiệp vụ. Vì vậy, cần quản lý trạng thái xử lý ở cấp bản ghi.

## 2. Dữ liệu mẫu và chính sách báo cáo

Toàn bộ mã đơn, thời điểm và số liệu dưới đây là **giả định để học**. Đơn vị doanh thu là **triệu VND**. Báo cáo cần xác định doanh thu của tháng 01/2026.

### 2.1. Bảng giao dịch sau khi lấy phiên bản hiện hành

| Order ID | Event Date | Loaded At | Region | Net Sales | Trạng thái kiểm tra |
|---|---|---|---|---:|---|
| O-001 | 2026-01-03 | 2026-01-04 | North | 120 | Hợp lệ |
| O-002 | 2026-01-05 | 2026-01-06 | South | 80 | Hợp lệ |
| O-003 | 2026-01-07 | 2026-01-08 | North | NULL | Thiếu doanh thu |
| O-004 | 2026-01-09 | 2026-01-10 | South | 0 | Có lý do miễn phí đã duyệt |
| O-005 | 2026-01-11 | 2026-01-12 | North | 900 | Ngoại lệ, đang chờ xác minh |
| O-006 | 2026-01-14 | 2026-02-02 | South | 150 | Đến muộn |
| O-007 | 2026-01-18 | 2026-02-05 | North | 180 | Đã sửa hồi tố, phiên bản mới được duyệt |
| O-008 | 2026-01-21 | 2026-01-22 | South | 70 | Hợp lệ |
| O-009 | 2026-01-25 | 2026-01-26 | North | 60 | Hợp lệ |
| O-010 | 2026-01-27 | 2026-01-28 | NULL | 40 | Thiếu khu vực |

Lịch sử của O-007 có hai phiên bản:

| Order ID | Version | Updated At | Net Sales | Trạng thái |
|---|---:|---|---:|---|
| O-007 | 1 | 2026-01-19 | 200 | Đã được duyệt trước đó |
| O-007 | 2 | 2026-02-05 | 180 | Phiên bản thay thế đã được duyệt |

Khi lập báo cáo hiện hành cho tháng 01, chỉ dùng phiên bản 2 của O-007. Không cộng 200 và 180 thành 380.

### 2.2. Chính sách xử lý trong ví dụ

| Trường hợp | Cách xử lý | Lý do |
|---|---|---|
| O-003 thiếu Net Sales | Cách ly khỏi tổng doanh thu đã xác nhận cho đến khi nguồn bổ sung giá trị. | Không thể suy ra doanh thu từ trường đang rỗng. |
| O-004 có Net Sales = 0 | Giữ lại khi có mã lý do miễn phí/chiết khấu 100% đã được duyệt. | Số 0 có thể là kết quả nghiệp vụ hợp lệ, không phải dữ liệu thiếu. |
| O-005 có Net Sales = 900 | Đưa vào hàng đợi xác minh, chưa cộng vào số chính thức. | Giá trị cao bất thường cần kiểm tra chứng từ và quy tắc phê duyệt. |
| O-006 phát sinh tháng 01 nhưng nạp tháng 02 | Ghi nhận vào tháng 01 theo Event Date sau khi batch được xác minh. | Kỳ nghiệp vụ là tháng phát sinh, không phải tháng hệ thống nhận dữ liệu. |
| O-007 có phiên bản 1 và 2 | Chọn phiên bản 2 đã duyệt, giữ lịch sử phiên bản 1. | Báo cáo dùng giá trị được xác nhận mới nhất, vẫn truy vết được thay đổi. |
| O-010 thiếu Region | Giữ trong tổng công ty và xếp vào nhóm `Unknown Region` cho đến khi bổ sung mã. | Doanh thu đã hợp lệ; thiếu dimension không đồng nghĩa doanh thu bằng 0. |

Chính sách này là giả định của bài tập. Trong môi trường thật, chủ sở hữu dữ liệu và nghiệp vụ phải phê duyệt cách xử lý số 0, ngoại lệ, bản ghi đến muộn và kỳ đã khóa sổ.

## 3. Kiểm tra dữ liệu rỗng: NULL không giống số 0

Giá trị rỗng có nhiều dạng:

- `NULL`: không có giá trị trong cột.
- Chuỗi rỗng `""`: có chuỗi nhưng không chứa ký tự.
- Chuỗi chỉ có dấu cách: ví dụ `"   "`.
- Placeholder: `"N/A"`, `"Unknown"`, `"-"` hoặc `"0"` được lưu dưới dạng text.
- Số 0: một giá trị số cụ thể, có thể hợp lệ theo nghiệp vụ.

Không được tự động chuyển mọi giá trị rỗng thành 0. Với doanh thu, `NULL` có thể có nghĩa là chưa nhận được dữ liệu; số 0 có thể có nghĩa đơn hàng miễn phí hoặc được giảm giá toàn bộ. Hai trạng thái này cần cách diễn giải khác nhau.

### 3.1. Xác định trường bắt buộc

| Trường | Quy tắc | Xử lý khi thiếu |
|---|---|---|
| Order ID | Bắt buộc, duy nhất trong phạm vi hệ thống nguồn. | Cách ly vì không thể nhận diện giao dịch. |
| Event Date | Bắt buộc, nằm trong phạm vi ngày hợp lệ. | Cách ly và yêu cầu nguồn bổ sung. |
| Net Sales | Bắt buộc là số; số 0 cần lý do nghiệp vụ. | Cách ly nếu NULL hoặc không chuyển được sang số. |
| Region | Bắt buộc cho báo cáo theo vùng; có thể tạm dùng Unknown. | Giữ tổng công ty nếu doanh thu hợp lệ, đánh dấu thiếu dimension. |
| Load Timestamp | Bắt buộc cho kiểm soát độ trễ. | Không thể xác định thời điểm nhận dữ liệu; cần điều tra pipeline. |

### 3.2. Kiểm tra NULL và chuỗi rỗng bằng SQL

Ví dụ cú pháp phổ biến:

```sql
SELECT
  COUNT(*) AS total_rows,
  SUM(CASE WHEN net_sales IS NULL THEN 1 ELSE 0 END) AS null_sales_rows,
  SUM(
    CASE
      WHEN region IS NULL OR TRIM(region) = ''
      THEN 1 ELSE 0
    END
  ) AS missing_region_rows,
  SUM(
    CASE
      WHEN order_id IS NULL OR TRIM(order_id) = ''
      THEN 1 ELSE 0
    END
  ) AS missing_order_id_rows
FROM staging.sales_orders;
```

Tên hàm trim và cú pháp có thể cần điều chỉnh theo database. Nếu dữ liệu dùng placeholder như N/A, hãy chuẩn hóa placeholder theo hợp đồng dữ liệu trước khi kiểm tra.

### 3.3. Không tự động thay NULL bằng 0

Chỉ dùng `COALESCE(net_sales, 0)` khi nghiệp vụ xác nhận rằng giá trị thiếu thực sự có nghĩa là không phát sinh doanh thu. Nếu chưa có xác nhận, phép thay thế sẽ làm tổng trông đầy đủ nhưng che giấu dữ liệu chưa nhận được.

Với O-010, có thể chuẩn hóa Region thành `Unknown Region` trong báo cáo tổng công ty, đồng thời giữ cờ `region_missing = true`. Không gán North hoặc South bằng suy đoán.

## 4. Kiểm tra ngoại lệ và giá trị bất thường

Ngoại lệ là bản ghi vi phạm quy tắc nghiệp vụ hoặc khác biệt đáng kể so với phân bố dữ liệu. Không phải mọi ngoại lệ đều là lỗi.

### 4.1. Quy tắc nghiệp vụ

Ví dụ:

- Net Sales không được âm, trừ khi hệ thống biểu diễn hoàn trả/điều chỉnh bằng số âm.
- Đơn hàng có doanh thu bằng 0 phải có lý do miễn phí hoặc chiết khấu được duyệt.
- Đơn hàng trên 500 triệu VND cần kiểm tra bổ sung theo chính sách giả định của bài học.
- Region phải thuộc danh mục mã vùng hợp lệ.
- Trạng thái giao dịch phải thuộc tập giá trị đã quy định.

O-005 có doanh thu 900 triệu VND, vượt ngưỡng kiểm tra 500 triệu VND. Đây là **cờ cần xác minh**, chưa đủ bằng chứng để kết luận giao dịch sai.

### 4.2. Ngưỡng thống kê

Có thể dùng phân vị, độ lệch chuẩn hoặc IQR để phát hiện điểm khác biệt:

- IQR = Q3 − Q1.
- Cận dưới tham khảo = Q1 − 1,5 × IQR.
- Cận trên tham khảo = Q3 + 1,5 × IQR.

Ngưỡng thống kê chỉ giúp ưu tiên kiểm tra. Doanh thu lớn của một khách hàng quan trọng có thể hợp lệ; doanh thu nhỏ bất thường cũng có thể là lỗi đơn vị hoặc thiếu dòng.

Không xóa, cắt ngọn (cap) hoặc winsorize giá trị chỉ để biểu đồ trông cân đối. Mọi thay đổi phải có quy tắc, người duyệt và dấu vết.

### 4.3. Tạo hàng đợi ngoại lệ

Nên lưu các trường kiểm soát:

| Trường | Mục đích |
|---|---|
| rule_id | Mã quy tắc phát hiện |
| record_id | Bản ghi bị đánh dấu |
| detected_at | Thời điểm phát hiện |
| observed_value | Giá trị quan sát |
| expected_rule | Ngưỡng hoặc quy tắc bị vi phạm |
| review_status | Pending, Approved, Rejected hoặc Corrected |
| reviewer | Người chịu trách nhiệm |
| resolution_note | Lý do và cách xử lý |

Một bản ghi ngoại lệ đã được xác minh hợp lệ có thể được đưa lại vào báo cáo. Bản ghi sai cần sửa ở nguồn hoặc qua quy trình điều chỉnh được kiểm soát, không chỉ xóa khỏi biểu đồ.

## 5. Phân biệt bản ghi muộn với giao dịch của kỳ hiện tại

Một giao dịch có ít nhất hai mốc thời gian quan trọng:

- **Event Date / Business Date:** ngày giao dịch thực sự phát sinh.
- **Loaded At / Ingested At:** thời điểm dữ liệu được nạp vào warehouse.

Nếu Event Date là 14/01 nhưng Loaded At là 02/02, giao dịch O-006 là bản ghi đến muộn của tháng 01. Nó không phải doanh thu tháng 02 chỉ vì pipeline nhận dữ liệu trong tháng 02.

### 5.1. Tính độ trễ nạp

Độ trễ đơn giản:

```sql
SELECT
  order_id,
  event_date,
  loaded_at,
  DATE_DIFF(DATE(loaded_at), DATE(event_date), DAY) AS load_lag_days
FROM analytics.sales_orders;
```

Đây là ví dụ theo cú pháp BigQuery. Nếu hệ thống lưu timestamp theo múi giờ khác nhau, cần chuẩn hóa múi giờ trước khi tính độ trễ.

### 5.2. Quy tắc đưa bản ghi vào kỳ báo cáo

Với báo cáo doanh thu theo tháng phát sinh:

- Nhóm theo tháng của Event Date.
- Dùng Loaded At để theo dõi độ trễ và thời điểm dữ liệu sẵn sàng.
- Khi bản ghi muộn được xác minh, cập nhật lại kỳ Event Date tương ứng.
- Ghi nhận báo cáo đã được cập nhật sau thời điểm công bố ban đầu.

Nếu doanh nghiệp cần báo cáo theo ngày ghi nhận kế toán, có thể dùng Posting Date thay cho Event Date. Hai định nghĩa trả lời hai câu hỏi khác nhau; tên KPI phải nêu rõ đang dùng ngày nào.

### 5.3. Theo dõi cửa sổ dữ liệu đến muộn

Có thể quy định cửa sổ theo dõi, ví dụ:

- Báo cáo sơ bộ được tạo sau khi batch ngày hoàn tất.
- Trong 3 ngày tiếp theo, tiếp tục theo dõi giao dịch đến muộn.
- Sau cửa sổ, bản ghi đến muộn vẫn được ghi nhận nhưng phải qua quy trình điều chỉnh và thông báo nếu kỳ đã công bố.

Ba ngày chỉ là ví dụ. Cửa sổ thực tế cần dựa trên phân bố độ trễ, cam kết của hệ thống nguồn và yêu cầu khóa sổ.

## 6. Xử lý dữ liệu sửa hồi tố và lịch sử phiên bản

Sửa hồi tố xảy ra khi thông tin của giao dịch đã phát sinh trong quá khứ được điều chỉnh sau đó. Ví dụ O-007 được ghi nhận 200 triệu VND ở phiên bản 1, sau đối soát được sửa thành 180 triệu VND ở phiên bản 2.

### 6.1. Giữ lịch sử thay đổi

Không ghi đè mất dấu vết nếu nghiệp vụ cần kiểm toán. Nên lưu tối thiểu:

- Khóa nghiệp vụ như Order ID.
- Số phiên bản hoặc sequence tăng dần.
- Giá trị trước và sau.
- Thời điểm hiệu lực nghiệp vụ nếu có.
- Thời điểm hệ thống ghi nhận thay đổi.
- Người hoặc hệ thống thực hiện.
- Trạng thái phê duyệt và lý do điều chỉnh.

Hai khái niệm thời gian thường gặp:

- **Valid time:** thời điểm/khoảng thời gian mà thông tin có hiệu lực trong nghiệp vụ.
- **Transaction time:** thời điểm hệ thống ghi nhận thông tin đó.

Với O-007, Event Date vẫn thuộc tháng 01; Transaction Time của phiên bản 2 là tháng 02. Điều này cho phép báo cáo theo kỳ phát sinh nhưng vẫn giải thích được khi nào dữ liệu được sửa.

### 6.2. Chọn phiên bản dùng cho báo cáo hiện hành

Nếu chính sách là dùng phiên bản mới nhất đã được duyệt, hãy lọc trạng thái được duyệt trước rồi chọn version mới nhất cho mỗi Order ID. Ví dụ BigQuery:

```sql
SELECT
  order_id,
  event_date,
  region,
  net_sales,
  version,
  updated_at
FROM analytics.sales_order_history
WHERE record_status = 'APPROVED'
QUALIFY ROW_NUMBER() OVER (
  PARTITION BY order_id
  ORDER BY version DESC, updated_at DESC
) = 1;
```

Truy vấn trên giả định version tăng dần theo từng Order ID và bản ghi APPROVED mới nhất là phiên bản có hiệu lực cho báo cáo hiện hành. Nếu hệ thống có nhiều loại điều chỉnh, trạng thái hủy hoặc khoảng hiệu lực, cần bổ sung quy tắc nghiệp vụ tương ứng.

Không chọn phiên bản mới nhất chỉ bằng updated_at nếu một bản ghi mới hơn có thể đang ở trạng thái chờ duyệt hoặc bị từ chối.

### 6.3. Báo cáo đã khóa sổ và báo cáo restated

Khi dữ liệu quá khứ thay đổi, cần phân biệt:

- **As originally reported:** số liệu đúng theo dữ liệu có tại thời điểm công bố ban đầu.
- **Restated/current view:** số liệu lịch sử đã được cập nhật theo các điều chỉnh được duyệt đến thời điểm hiện tại.

Nếu báo cáo tháng 01 đã khóa sổ, không âm thầm thay số cũ. Hãy giữ snapshot hoặc phiên bản báo cáo đã công bố, tạo số restated và ghi rõ lý do, thời điểm, người duyệt. Chính sách kế toán và báo cáo quản trị quyết định có hồi tố kỳ cũ hay ghi điều chỉnh vào kỳ hiện tại.

## 7. Quy trình kiểm tra và xử lý trước khi công bố

Một quy trình có thể triển khai theo các bước:

1. **Giữ dữ liệu thô:** lưu bản ghi nhận từ nguồn cùng thông tin batch và thời điểm nạp.
2. **Chuẩn hóa:** chuẩn hóa kiểu dữ liệu, khoảng trắng, mã vùng, đơn vị và múi giờ.
3. **Kiểm tra đầy đủ:** tìm NULL, chuỗi rỗng, trường bắt buộc bị thiếu.
4. **Kiểm tra hợp lệ:** kiểm tra miền giá trị, định dạng, danh mục và quy tắc nghiệp vụ.
5. **Kiểm tra duy nhất:** phát hiện bản ghi trùng theo khóa nghiệp vụ.
6. **Kiểm tra thời gian:** phân biệt Event Date, Posting Date và Loaded At; nhận diện bản ghi muộn.
7. **Kiểm tra phiên bản:** chọn phiên bản được duyệt theo chính sách và giữ lịch sử thay đổi.
8. **Cách ly ngoại lệ:** đưa bản ghi chưa rõ vào hàng đợi review, không tự ý xóa.
9. **Tạo tập dữ liệu được xác nhận:** chỉ đưa bản ghi đã qua quy tắc vào chỉ số chính thức; giữ nhóm Unknown nếu giá trị metric hợp lệ nhưng dimension thiếu.
10. **Đối soát:** so sánh tổng, số dòng, số khóa, giá trị null và ngoại lệ với nguồn.
11. **Công bố:** ghi thời điểm dữ liệu, phạm vi, trạng thái và các điều chỉnh sau kỳ.

### 7.1. Trạng thái xử lý gợi ý

| Trạng thái | Ý nghĩa | Được tính vào KPI chính? |
|---|---|---|
| VALIDATED | Đã qua kiểm tra và được xác nhận. | Có |
| VALID_ZERO | Giá trị 0 có lý do hợp lệ được duyệt. | Có, giá trị cộng bằng 0 |
| LATE_VALIDATED | Đến muộn nhưng đã xác minh và gán đúng kỳ. | Có |
| CORRECTED_APPROVED | Phiên bản điều chỉnh mới đã được duyệt. | Có, dùng phiên bản hiện hành theo chính sách |
| PENDING_REVIEW | Đang chờ xác minh ngoại lệ. | Chưa |
| MISSING_REQUIRED | Thiếu trường bắt buộc. | Chưa, trừ khi có quy tắc thay thế được duyệt |
| REJECTED | Bản ghi không hợp lệ hoặc bị từ chối. | Không |
| UNKNOWN_DIMENSION | Metric hợp lệ nhưng dimension chưa xác định. | Có thể tính tổng chung; tách nhóm Unknown |

Không nên gộp trạng thái chất lượng vào một cờ boolean duy nhất nếu người dùng cần biết vì sao bản ghi bị loại.

## 8. Ví dụ SQL kiểm tra và tạo báo cáo đã xác nhận

Các truy vấn dưới đây dùng BigQuery SQL để minh họa. Cần điều chỉnh tên bảng và cột theo hệ thống thực tế.

### 8.1. Đếm bản ghi thiếu trường bắt buộc

```sql
SELECT
  COUNT(*) AS row_count,
  COUNTIF(order_id IS NULL OR TRIM(order_id) = '') AS missing_order_id,
  COUNTIF(event_date IS NULL) AS missing_event_date,
  COUNTIF(net_sales IS NULL) AS missing_net_sales,
  COUNTIF(region IS NULL OR TRIM(region) = '') AS missing_region
FROM staging.sales_orders;
```

### 8.2. Tìm đơn hàng trùng trong tập hiện hành

```sql
SELECT
  order_id,
  COUNT(*) AS row_count
FROM analytics.sales_orders_current
GROUP BY order_id
HAVING COUNT(*) > 1;
```

Kết quả mong đợi là không có dòng. Nếu có, kiểm tra xem dữ liệu đang chứa nhiều phiên bản hay join đã làm thay đổi grain.

### 8.3. Phát hiện giá trị cần review

```sql
SELECT
  order_id,
  event_date,
  net_sales,
  CASE
    WHEN net_sales IS NULL THEN 'MISSING_SALES'
    WHEN net_sales < 0 THEN 'NEGATIVE_SALES_REVIEW'
    WHEN net_sales > 500 THEN 'HIGH_VALUE_REVIEW'
    WHEN net_sales = 0 THEN 'ZERO_VALUE_CHECK_REASON'
    ELSE 'STANDARD'
  END AS validation_flag
FROM analytics.sales_orders_current;
```

Ngưỡng 500 và quy tắc số âm chỉ là ví dụ. Trong thực tế, cần tách hoàn trả hợp lệ khỏi lỗi âm và phê duyệt ngưỡng theo ngành hàng, tiền tệ và quy mô giao dịch.

### 8.4. Theo dõi bản ghi đến muộn

```sql
SELECT
  order_id,
  event_date,
  loaded_at,
  DATE_DIFF(DATE(loaded_at), DATE(event_date), DAY) AS lag_days
FROM analytics.sales_orders_current
WHERE DATE(loaded_at) > DATE_ADD(DATE(event_date), INTERVAL 1 DAY);
```

Ví dụ dùng cửa sổ một ngày để đánh dấu cần xem xét. Ngưỡng thực tế phụ thuộc SLA và lịch nạp.

### 8.5. Tạo tổng doanh thu theo kỳ từ phiên bản đã duyệt

Giả sử bảng sales_orders_current đã chọn một phiên bản hiện hành cho mỗi đơn và có validation_status:

```sql
SELECT
  DATE_TRUNC(event_date, MONTH) AS report_month,
  COALESCE(NULLIF(TRIM(region), ''), 'Unknown Region') AS region_group,
  COUNT(*) AS validated_order_count,
  SUM(net_sales) AS validated_net_sales
FROM analytics.sales_orders_current
WHERE validation_status IN (
  'VALIDATED',
  'VALID_ZERO',
  'LATE_VALIDATED',
  'CORRECTED_APPROVED',
  'UNKNOWN_DIMENSION'
)
GROUP BY report_month, region_group;
```

Điều kiện WHERE giả định quy trình upstream đã loại bản ghi thiếu doanh thu và ngoại lệ chưa được duyệt. Nếu UNKNOWN_DIMENSION chỉ áp dụng khi doanh thu hợp lệ, bản ghi vẫn được tính vào tổng chung và xuất hiện ở nhóm Unknown Region.

## 9. Đối soát dữ liệu mẫu

Theo chính sách tại mục 2:

- O-003 bị giữ lại do thiếu Net Sales.
- O-005 đang chờ xác minh nên chưa tính vào KPI chính.
- O-004 có số 0 hợp lệ, được giữ lại.
- O-006 được đưa vào tháng 01 vì Event Date thuộc tháng 01, dù nạp trong tháng 02.
- O-007 dùng phiên bản 2 đã duyệt: 180 triệu VND.
- O-010 có doanh thu hợp lệ nhưng thiếu Region, được xếp vào Unknown Region.

### 9.1. Tổng theo khu vực

| Region Group | Các đơn được tính | Net Sales |
|---|---|---:|
| North | O-001, O-007 v2, O-009 | 120 + 180 + 60 = **360** |
| South | O-002, O-004, O-006, O-008 | 80 + 0 + 150 + 70 = **300** |
| Unknown Region | O-010 | **40** |
| **Tổng đã xác nhận** | **8 đơn** | **700** |

### 9.2. Đối chiếu số bản ghi

| Chỉ tiêu | Số lượng | Diễn giải |
|---|---:|---|
| Order ID duy nhất trong tập hiện hành | 10 | O-001 đến O-010; O-007 chỉ còn một phiên bản hiện hành |
| Được tính vào doanh thu đã xác nhận | 8 | Bao gồm đơn đến muộn, số 0 hợp lệ và Unknown Region |
| Chưa được tính | 2 | O-003 thiếu doanh thu; O-005 chờ xác minh |
| Lịch sử phiên bản của O-007 | 2 phiên bản | Chỉ v2 được dùng trong báo cáo hiện hành |

Kiểm tra tổng:

\[
360 + 300 + 40 = 700\text{ triệu VND}
\]

Không cộng O-007 v1 vào tổng. Không cộng O-005 khi chưa xác minh. Không biến O-003 thành 0. Không loại O-010 khỏi tổng công ty chỉ vì thiếu Region.

Nếu O-005 sau đó được xác minh hợp lệ, tổng doanh thu đã xác nhận sẽ tăng thêm 900 triệu VND thành 1.600 triệu VND. Khi đó cần lưu thời điểm xác nhận và cập nhật báo cáo theo chính sách restatement.

## 10. Cách trình bày chất lượng dữ liệu trong báo cáo

Không nên chỉ hiển thị một KPI tổng mà không nói rõ dữ liệu đang ở trạng thái nào. Có thể bổ sung một vùng **Data Quality & Freshness**:

| Chỉ số kiểm soát | Ví dụ |
|---|---:|
| Net Sales đã xác nhận | 700 triệu VND |
| Đơn đã xác nhận | 8 |
| Bản ghi thiếu doanh thu | 1 |
| Ngoại lệ chờ xác minh | 1 |
| Bản ghi đến muộn đã xử lý | 1 |
| Bản ghi sửa hồi tố đã áp dụng | 1 |
| Bản ghi thiếu Region | 1 |
| Thời điểm nạp gần nhất | 2026-02-05 |

Nhãn báo cáo nên nói rõ:

- Kỳ nghiệp vụ: tháng 01/2026.
- Dữ liệu cập nhật đến: thời điểm batch cuối cùng được công bố.
- Cách xử lý: phiên bản mới nhất đã duyệt; bản ghi thiếu/ngoại lệ đang chờ review được loại khỏi KPI chính.
- Unknown Region được giữ trong tổng công ty nhưng tách riêng khi phân tích khu vực.

Nếu dashboard so sánh với lần công bố trước, nên hiển thị chênh lệch do bản ghi muộn và điều chỉnh hồi tố. Điều này giúp người dùng hiểu vì sao số liệu tháng cũ thay đổi.

## 11. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tổng doanh thu tăng sau khi thay NULL bằng 0 | Giá trị chưa biết bị coi là không phát sinh doanh thu. | Giữ NULL/cách ly cho đến khi nguồn xác nhận. |
| Đơn miễn phí bị coi là lỗi | Quy tắc kiểm tra nhầm số 0 với dữ liệu thiếu. | Yêu cầu reason code và giữ số 0 hợp lệ. |
| Giao dịch lớn bị xóa khỏi báo cáo | Dùng ngưỡng thống kê như kết luận lỗi. | Chuyển vào review, xác minh chứng từ và ghi quyết định. |
| Tháng trước tăng doanh thu khi nạp dữ liệu tháng này | Bản ghi đến muộn có Event Date thuộc tháng trước. | Phân biệt Event Date với Loaded At và cập nhật kỳ phát sinh. |
| Doanh thu lịch sử bị cộng đôi | Cộng cả phiên bản cũ và phiên bản sửa. | Chọn phiên bản được duyệt theo version/effective time. |
| Báo cáo đã khóa sổ tự thay đổi | Không lưu snapshot hoặc không có quy tắc restatement. | Giữ bản công bố gốc và tạo bản restated có ghi chú. |
| Một phần doanh thu biến mất khi lọc Region | Bản ghi thiếu Region bị loại khỏi truy vấn. | Giữ nhóm Unknown nếu metric hợp lệ và công bố tỷ lệ thiếu dimension. |
| Số bản ghi tăng đột ngột | Nạp trùng, join làm thay đổi grain hoặc nhiều phiên bản chưa được lọc. | Kiểm tra khóa nghiệp vụ và lịch sử version. |
| Báo cáo không giải thích được chênh lệch | Không lưu batch ID, thời điểm nạp hoặc lý do điều chỉnh. | Lưu lineage, audit fields và log xử lý. |

## 12. Bài tập thực hành

Dùng dữ liệu O-001 đến O-010 và lịch sử phiên bản O-007 ở mục 2. Báo cáo cần tính doanh thu tháng 01/2026 theo Event Date. Đơn vị là triệu VND.

Tự giải trước khi xem đáp án:

1. Phân biệt O-003 thiếu doanh thu với O-004 có doanh thu bằng 0.
2. Xác định cách xử lý O-005 có giá trị 900 khi ngưỡng review là 500.
3. Xác định tháng báo cáo của O-006 và giải thích vai trò của Loaded At.
4. Chọn phiên bản O-007 dùng cho báo cáo hiện hành.
5. Quyết định cách đưa O-010 vào tổng công ty và báo cáo khu vực.
6. Tính doanh thu đã xác nhận của North, South và Unknown Region.
7. Tính tổng doanh thu đã xác nhận và số đơn được tính.
8. Tính tổng mới nếu O-005 được xác minh hợp lệ.
9. Nêu thông tin cần giữ để có thể tái tạo báo cáo gốc trước khi điều chỉnh O-007.
10. Đề xuất các chỉ số chất lượng dữ liệu nên hiển thị cùng KPI doanh thu.

### Đáp án tự đối chiếu

1. O-003 có NULL nên thiếu dữ liệu; O-004 có 0 và reason code miễn phí đã duyệt nên là giá trị hợp lệ.
2. O-005 được đưa vào hàng đợi review, chưa cộng vào KPI chính cho đến khi được xác minh.
3. O-006 thuộc tháng 01 theo Event Date; Loaded At tháng 02 chỉ cho biết dữ liệu được nhận muộn.
4. Dùng O-007 phiên bản 2, Net Sales = 180; giữ v1 trong lịch sử nhưng không cộng đồng thời.
5. O-010 được tính vào tổng công ty 40 và xếp vào Unknown Region khi phân tích theo vùng.
6. North = **360**, South = **300**, Unknown Region = **40 triệu VND**.
7. Tổng = **700 triệu VND**, gồm **8 đơn** được tính.
8. Nếu O-005 được duyệt, tổng = 700 + 900 = **1.600 triệu VND**.
9. Lưu version, giá trị cũ/mới, thời điểm cập nhật, người duyệt, lý do, batch ID và snapshot báo cáo đã công bố.
10. Hiển thị số bản ghi NULL, ngoại lệ pending, bản ghi đến muộn, điều chỉnh hồi tố, thiếu dimension, thời điểm nạp và số đơn đã xác nhận.

## 13. Checklist trước khi công bố báo cáo

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Dữ liệu rỗng** | Đã phân biệt NULL, chuỗi rỗng, placeholder và số 0. |
| **Trường bắt buộc** | Có quy tắc cho Order ID, Event Date, Net Sales và dimension cần thiết. |
| **Ngoại lệ** | Có ngưỡng, trạng thái review, người duyệt và lý do xử lý. |
| **Số 0/số âm** | Có quy tắc nghiệp vụ cho miễn phí, hoàn trả và điều chỉnh. |
| **Bản ghi muộn** | Có Event Date, Loaded At, quy tắc gán kỳ và cửa sổ theo dõi. |
| **Sửa hồi tố** | Có version, valid/transaction time, trạng thái duyệt và chính sách restatement. |
| **Tính duy nhất** | Không đếm nhiều phiên bản hoặc bản ghi trùng như giao dịch riêng. |
| **Unknown** | Dimension thiếu được tách riêng; không tự suy đoán giá trị. |
| **Đối soát** | Tổng và số đơn khớp với tập dữ liệu đã xác nhận. |
| **Freshness** | Hiển thị thời điểm batch được công bố gần nhất. |
| **Audit trail** | Có batch ID, thời điểm phát hiện, quyết định và người chịu trách nhiệm. |
| **Bàn giao** | Nêu rõ bản báo cáo gốc, bản restated và các ngoại lệ còn mở. |

**Ghi nhớ:** Kiểm tra số liệu không chỉ là tìm ô trống hoặc giá trị lớn bất thường. Hãy phân biệt NULL với số 0, điều tra ngoại lệ trước khi loại bỏ, dùng ngày nghiệp vụ để gán kỳ và thời điểm nạp để đo độ trễ, đồng thời giữ lịch sử phiên bản khi sửa hồi tố. Chỉ công bố KPI sau khi đã xác định trạng thái bản ghi, đối soát tổng và lưu dấu vết để có thể giải thích mọi thay đổi.
