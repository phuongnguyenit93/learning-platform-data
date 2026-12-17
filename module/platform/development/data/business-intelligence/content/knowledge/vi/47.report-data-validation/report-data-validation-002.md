# Đối soát số bản ghi, tổng tiền và số lượng theo các mốc kiểm soát

Một báo cáo có thể hiển thị biểu đồ đẹp nhưng vẫn sai dữ liệu. Tổng doanh thu có thể bị nhân đôi sau khi join; số đơn có thể bị đếm theo số dòng hàng; một batch nạp thiếu có thể làm báo cáo thấp hơn nguồn. Để phát hiện những vấn đề này, cần đối soát nhiều chỉ số tại các mốc kiểm soát khác nhau trong quy trình dữ liệu.

Ba nhóm chỉ số nền tảng là **số bản ghi**, **tổng tiền** và **số lượng**. Tuy nhiên, số bản ghi không đồng nghĩa số đơn hàng: một đơn có thể có nhiều dòng hàng. Tổng tiền cũng cần thống nhất định nghĩa là trước hay sau chiết khấu, đã trừ hoàn trả hay chưa, và chỉ gồm trạng thái nào. Nếu không thống nhất grain, thời điểm và phạm vi lọc, hai con số khác nhau chưa chắc là lỗi.

Bài học thuộc chương **Kiểm tra số liệu** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn xây dựng mốc kiểm soát độc lập, tính các chỉ số đối soát, so sánh từ nguồn đến báo cáo, phân tích sai lệch và lưu bằng chứng nghiệm thu.

Sau khi hoàn thành, người học có thể:

1. Phân biệt số dòng, số thực thể duy nhất, số lượng hàng và giá trị tiền.
2. Xác định grain và phạm vi dữ liệu trước khi so sánh.
3. Thiết lập control totals tại nguồn, staging, mô hình chuẩn hóa và báo cáo.
4. Viết truy vấn SQL và công thức bảng tính để tính chỉ số kiểm soát.
5. Tính chênh lệch tuyệt đối và tỷ lệ sai lệch.
6. Phát hiện bản ghi trùng, thiếu, sai trạng thái và lỗi nhân bản do join.
7. Đối soát theo ngày, khu vực, trạng thái và các chiều quan trọng.
8. Lập quy trình xử lý sai lệch và checklist trước khi phát hành báo cáo.

## 1. Đối soát số liệu là gì?

### 1.1. Mục tiêu

Đối soát số liệu (data reconciliation) là quá trình so sánh các chỉ số được tính từ hai hoặc nhiều điểm trong luồng dữ liệu để xác định chúng có khớp theo cùng một định nghĩa hay không.

Ví dụ:

- Tổng số dòng giao dịch ở hệ thống nguồn so với số dòng sau khi nạp vào staging.
- Số đơn duy nhất ở staging so với mô hình dữ liệu chuẩn hóa.
- Tổng số lượng hàng và doanh thu trong mô hình so với số liệu trong dashboard.
- Tổng theo khu vực trong báo cáo so với bảng kiểm soát được tính độc lập từ nguồn.

Đối soát giúp trả lời ba câu hỏi: dữ liệu có đầy đủ không; phép biến đổi có làm thay đổi số liệu ngoài dự kiến không; và báo cáo có thể giải thích, tái lập từ nguồn không?

### 1.2. Những chỉ số cần phân biệt

| Chỉ số | Ý nghĩa | Ví dụ |
|---|---|---|
| Row count | Số dòng vật lý trong tập dữ liệu | 6 dòng hàng |
| Distinct entity count | Số thực thể nghiệp vụ duy nhất | 5 đơn hàng |
| Quantity | Tổng số đơn vị hàng hóa | 10 sản phẩm |
| Gross amount | Giá trị trước chiết khấu | 1.030.000 VND |
| Discount amount | Tổng chiết khấu | 50.000 VND |
| Net amount | Giá trị sau chiết khấu theo định nghĩa đã chọn | 980.000 VND |

Không thay thế các chỉ số này cho nhau. Nếu một đơn có ba dòng hàng, row count tăng ba dòng nhưng distinct order count chỉ tăng một đơn.

### 1.3. Vì sao cần đối soát nhiều cấp?

Hai tổng doanh thu bằng nhau vẫn có thể che giấu lỗi phân bổ. Ví dụ, doanh thu North bị thiếu 100.000 VND nhưng South bị cộng thừa đúng 100.000 VND. Tổng công ty vẫn khớp, trong khi báo cáo theo khu vực sai.

Vì vậy, đối soát cần thực hiện ở nhiều cấp: tổng toàn bộ; theo ngày hoặc kỳ báo cáo; theo khu vực, sản phẩm hoặc trạng thái; và theo khóa nghiệp vụ khi cần tìm bản ghi thiếu hoặc trùng.

## 2. Xác định grain và định nghĩa chỉ số trước khi kiểm tra

### 2.1. Grain là gì?

Grain mô tả một dòng dữ liệu đại diện cho điều gì. Ví dụ:

- Một dòng cho mỗi đơn hàng.
- Một dòng cho mỗi dòng hàng trong đơn.
- Một dòng cho mỗi lần thanh toán.
- Một dòng cho mỗi sự kiện giao hàng.

Trước khi đối soát, phải xác định grain của từng mốc. Không so row count của bảng đơn hàng với row count của bảng dòng hàng rồi kết luận dữ liệu bị thiếu.

Trong bài thực hành, bảng nguồn ở grain **một dòng hàng trong một đơn hàng**. Khóa dòng hàng là Line ID; Order ID có thể lặp vì một đơn có nhiều dòng.

### 2.2. Định nghĩa giá trị tiền

Bài dùng các định nghĩa:

- Gross Sales = Quantity × Unit Price.
- Discount Amount = số tiền chiết khấu của dòng hàng.
- Net Sales = Gross Sales − Discount Amount.

Đây là giá trị hàng hóa sau chiết khấu trên dòng hàng. Ví dụ chưa xét thuế, phí vận chuyển, hoàn trả hoặc điều chỉnh kế toán. Trong hệ thống thực tế, phải xác định rõ các thành phần đó có nằm trong KPI hay không.

### 2.3. Định nghĩa phạm vi dữ liệu

Mỗi phép so sánh cần cùng:

- Khoảng thời gian và timezone.
- Trạng thái giao dịch.
- Đơn vị tiền và quy tắc quy đổi ngoại tệ.
- Phạm vi khu vực, sản phẩm và kênh bán.
- Quy tắc loại đơn hủy, đơn thử nghiệm hoặc giao dịch nội bộ.
- Thời điểm chốt dữ liệu (as-of timestamp).
- Quy tắc xử lý chiết khấu, hoàn trả và điều chỉnh.

Nếu báo cáo chỉ gồm đơn đã thanh toán nhưng bảng nguồn chứa cả đơn pending và cancelled, tổng tiền khác nhau có thể là kết quả đúng của filter. Phải làm rõ phạm vi trước khi gắn nhãn sai lệch.

## 3. Bộ dữ liệu thực hành

### 3.1. Bảng SalesLines

Dùng bảng giả định có sáu dòng hàng:

| Line ID | Order ID | Order Date | Region | Status | Quantity | Unit Price | Discount |
|---|---|---|---|---|---:|---:|---:|
| L001 | O101 | 2026-11-01 | North | Paid | 2 | 100.000 | 10.000 |
| L002 | O101 | 2026-11-01 | North | Paid | 1 | 50.000 | 0 |
| L003 | O102 | 2026-11-02 | South | Paid | 3 | 80.000 | 0 |
| L004 | O103 | 2026-11-02 | North | Pending | 1 | 200.000 | 20.000 |
| L005 | O104 | 2026-11-03 | South | Paid | 2 | 120.000 | 20.000 |
| L006 | O105 | 2026-11-03 | South | Cancelled | 1 | 100.000 | 0 |

Một đơn O101 có hai dòng hàng. Vì vậy bảng có sáu dòng nhưng chỉ có năm đơn hàng duy nhất.

### 3.2. Tính từng dòng

| Line ID | Gross Sales | Discount | Net Sales |
|---|---:|---:|---:|
| L001 | 200.000 | 10.000 | 190.000 |
| L002 | 50.000 | 0 | 50.000 |
| L003 | 240.000 | 0 | 240.000 |
| L004 | 200.000 | 20.000 | 180.000 |
| L005 | 240.000 | 20.000 | 220.000 |
| L006 | 100.000 | 0 | 100.000 |
| **Tổng** | **1.030.000** | **50.000** | **980.000** |

Kiểm tra: 1.030.000 − 50.000 = 980.000 VND.

### 3.3. Control totals của toàn bộ nguồn

| Chỉ số | Giá trị kiểm soát |
|---|---:|
| Row count | 6 |
| Distinct Order ID | 5 |
| Total Quantity | 10 |
| Gross Sales | 1.030.000 VND |
| Discount Amount | 50.000 VND |
| Net Sales | 980.000 VND |

Đây là mốc kiểm soát cho toàn bộ sáu dòng, gồm Paid, Pending và Cancelled.

### 3.4. Control totals của phạm vi Paid

Nếu báo cáo doanh thu chỉ gồm Status = Paid, tập dữ liệu còn L001, L002, L003 và L005:

| Chỉ số | Giá trị kiểm soát |
|---|---:|
| Row count | 4 |
| Distinct Order ID | 3 |
| Total Quantity | 8 |
| Gross Sales | 730.000 VND |
| Discount Amount | 30.000 VND |
| Net Sales | 700.000 VND |

Theo khu vực:

| Region | Row count | Distinct Orders | Quantity | Net Sales |
|---|---:|---:|---:|---:|
| North | 2 | 1 | 3 | 240.000 |
| South | 2 | 2 | 5 | 460.000 |
| **Tổng** | **4** | **3** | **8** | **700.000** |

Phải giữ riêng hai phạm vi: toàn bộ giao dịch là 980.000 VND; chỉ Paid là 700.000 VND. Không dùng một con số làm mốc cho báo cáo có filter khác.

## 4. Các mốc kiểm soát trong luồng dữ liệu

### 4.1. Bốn mốc thường gặp

| Mốc | Thành phần | Câu hỏi cần trả lời |
|---|---|---|
| M0 — Source | Bảng hoặc hệ thống giao dịch gốc | Nguồn ghi nhận bao nhiêu dòng, đơn, số lượng và tiền? |
| M1 — Staging | Dữ liệu được nạp gần nguyên trạng | Có thiếu, trùng hoặc sai kiểu dữ liệu khi ingest không? |
| M2 — Curated/Model | Dữ liệu đã làm sạch, chuẩn hóa và liên kết | Quy tắc làm sạch, join và tính toán có giữ đúng số liệu không? |
| M3 — Report | Dataset hoặc truy vấn phục vụ dashboard | Filter, aggregation và định nghĩa KPI có khớp yêu cầu không? |

Mỗi mốc cần có thời điểm chụp dữ liệu, phạm vi và truy vấn kiểm soát. Không đối chiếu một bảng staging đã nạp lúc 09:00 với nguồn thay đổi tới 10:00 rồi kết luận thiếu dữ liệu nếu chưa cố định watermark.

### 4.2. Ví dụ sai lệch do bản ghi trùng ở staging

Giả sử M1 nạp nhầm dòng L003 hai lần. Khi đó:

| Chỉ số | M0 Source | M1 Staging | Chênh lệch M1 − M0 |
|---|---:|---:|---:|
| Row count | 6 | 7 | +1 |
| Distinct Orders | 5 | 5 | 0 |
| Quantity | 10 | 13 | +3 |
| Gross Sales | 1.030.000 | 1.270.000 | +240.000 |
| Discount | 50.000 | 50.000 | 0 |
| Net Sales | 980.000 | 1.220.000 | +240.000 |

Distinct Order ID vẫn là 5 vì dòng trùng thuộc đơn O102 đã tồn tại. Chỉ nhìn số đơn duy nhất sẽ không phát hiện được lỗi này. Row count, quantity và amount cùng tăng giúp khoanh vùng bản ghi trùng.

### 4.3. Ví dụ khác biệt hợp lệ do filter báo cáo

M3 là báo cáo doanh thu Paid-only. So với toàn bộ nguồn, M3 có ít dòng hơn và tổng tiền thấp hơn. Đây không phải lỗi nếu filter Paid được yêu cầu.

| Mốc/phạm vi | Rows | Orders | Quantity | Net Sales |
|---|---:|---:|---:|---:|
| Source — all statuses | 6 | 5 | 10 | 980.000 |
| Report — Paid only | 4 | 3 | 8 | 700.000 |

Nếu không lưu phạm vi, người kiểm tra có thể báo sai lệch 280.000 VND dù báo cáo đang làm đúng yêu cầu.

## 5. Tính control totals bằng SQL

### 5.1. Truy vấn tổng kiểm soát

Ví dụ SQL tổng hợp trên bảng SalesLines:

~~~sql
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(quantity) AS total_quantity,
    SUM(quantity * unit_price) AS gross_sales,
    SUM(discount_amount) AS discount_amount,
    SUM(quantity * unit_price - discount_amount) AS net_sales
FROM sales_lines
WHERE order_date >= DATE '2026-11-01'
  AND order_date < DATE '2026-12-01';
~~~

Dùng khoảng ngày nửa mở từ đầu kỳ tới trước đầu kỳ tiếp theo để tránh lỗi ở thời điểm cuối ngày nếu cột nguồn là timestamp. Nếu order_date là DATE thuần, điều kiện vẫn dễ đọc và rõ phạm vi.

### 5.2. Truy vấn theo trạng thái

~~~sql
SELECT
    status,
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(quantity) AS total_quantity,
    SUM(quantity * unit_price - discount_amount) AS net_sales
FROM sales_lines
WHERE order_date >= DATE '2026-11-01'
  AND order_date < DATE '2026-12-01'
GROUP BY status
ORDER BY status;
~~~

Kết quả theo trạng thái kỳ vọng:

| Status | Rows | Orders | Quantity | Net Sales |
|---|---:|---:|---:|---:|
| Paid | 4 | 3 | 8 | 700.000 |
| Pending | 1 | 1 | 1 | 180.000 |
| Cancelled | 1 | 1 | 1 | 100.000 |

Tổng các nhóm phải khớp tổng toàn bộ nếu mỗi dòng chỉ thuộc đúng một trạng thái và không có nhóm NULL bị bỏ sót.

### 5.3. Truy vấn theo khu vực

~~~sql
SELECT
    region,
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(quantity) AS total_quantity,
    SUM(quantity * unit_price - discount_amount) AS net_sales
FROM sales_lines
WHERE status = 'Paid'
GROUP BY region
ORDER BY region;
~~~

Kết quả phải khớp bảng Paid theo khu vực ở mục 3.4. Nếu một đơn có nhiều dòng thuộc các khu vực khác nhau do lỗi dữ liệu, distinct order count theo khu vực có thể cộng lớn hơn distinct count toàn công ty. Cần kiểm tra quy tắc gán Region ở grain đơn.

### 5.4. Tìm khóa dòng bị trùng

~~~sql
SELECT
    line_id,
    COUNT(*) AS occurrences
FROM sales_lines
GROUP BY line_id
HAVING COUNT(*) > 1;
~~~

Nếu Line ID được định nghĩa là khóa duy nhất, truy vấn không nên trả kết quả. Nếu hệ thống cho phép nhiều phiên bản hoặc lịch sử thay đổi, phải xác định khóa đúng, ví dụ Line ID kết hợp Version hoặc Effective Timestamp.

### 5.5. Tìm khóa bị thiếu

~~~sql
SELECT
    COUNT(*) AS rows_missing_line_id
FROM sales_lines
WHERE line_id IS NULL;
~~~

Có thể kiểm tra các field bắt buộc khác như order_id, order_date, quantity, unit_price và status. Không chỉ kiểm tra NULL; cần xác nhận giá trị hợp lệ theo miền nghiệp vụ, ví dụ quantity phải dương nếu nguồn không lưu dòng điều chỉnh âm.

### 5.6. So sánh hai mốc bằng FULL OUTER JOIN

Khi hai bảng có cùng grain và cùng khóa, có thể so sánh theo Line ID:

~~~sql
SELECT
    COALESCE(s.line_id, t.line_id) AS line_id,
    s.order_id AS source_order_id,
    t.order_id AS target_order_id,
    s.quantity AS source_quantity,
    t.quantity AS target_quantity,
    s.net_sales AS source_net_sales,
    t.net_sales AS target_net_sales
FROM source_sales_lines s
FULL OUTER JOIN curated_sales_lines t
    ON s.line_id = t.line_id
WHERE s.line_id IS NULL
   OR t.line_id IS NULL
   OR s.quantity <> t.quantity
   OR s.net_sales <> t.net_sales;
~~~

Truy vấn này tìm dòng chỉ có ở một phía hoặc có giá trị khác nhau. Nếu một phía có NULL trong các trường so sánh, cần dùng phép so sánh NULL-safe phù hợp với dialect SQL. Không dùng phép nối chỉ theo Order ID khi một đơn có nhiều dòng; làm vậy có thể tạo quan hệ nhiều-nhiều và nhân bản dữ liệu.

## 6. Tính sai lệch và ngưỡng chấp nhận

### 6.1. Chênh lệch tuyệt đối

Variance = Observed − Control.

Ví dụ M1 Net Sales = 1.220.000, M0 Net Sales = 980.000:

1.220.000 − 980.000 = **+240.000 VND**.

Dấu dương nghĩa là mốc quan sát cao hơn mốc kiểm soát; dấu âm nghĩa là thấp hơn.

### 6.2. Tỷ lệ sai lệch

Variance % = (Observed − Control) / Control × 100%.

Với ví dụ staging:

240.000 / 980.000 × 100% ≈ **24,49%**.

Nếu control bằng 0, tỷ lệ phần trăm không xác định. Khi đó ghi N/A và đánh giá chênh lệch tuyệt đối; không chia cho 0 hoặc tự đặt mẫu số 1.

### 6.3. Chọn tolerance

Không phải chỉ số nào cũng dùng cùng một tolerance:

- Row count và distinct key count thường yêu cầu khớp chính xác sau khi cố định phạm vi.
- Quantity thường yêu cầu khớp chính xác nếu dùng số nguyên; nếu có đơn vị đo thập phân, quy định độ chính xác.
- Tiền có thể cần tolerance do làm tròn, quy đổi ngoại tệ hoặc phân bổ chiết khấu.
- Tỷ lệ phần trăm có thể chênh do cách làm tròn hiển thị.

Tolerance phải được thống nhất trước khi chạy kiểm tra. Không tăng tolerance sau khi thấy sai lệch để biến lỗi thành Pass.

### 6.4. So sánh tiền bằng đơn vị nhỏ nhất

Nếu nguồn lưu tiền bằng số thập phân hoặc số thực, hãy hiểu quy tắc làm tròn của hệ thống. Với tiền VND không có đơn vị thập phân trong báo cáo, có thể chuẩn hóa về đồng nguyên trước khi so sánh. Với ngoại tệ có minor units, cần thống nhất độ chính xác theo loại tiền.

Không dùng số thực dấu phẩy động cho đối soát tiền nếu có thể dùng DECIMAL/NUMERIC. Ví dụ, 0,1 + 0,2 có thể không được biểu diễn chính xác trong binary floating point; điều đó không nên tạo ra sai lệch giả trong kiểm tra tiền.

## 7. Đối soát bằng Excel hoặc Google Sheets

### 7.1. Chuẩn bị bảng dữ liệu

Đưa dữ liệu vào Excel Table tên SalesLines với các cột:

- Line ID
- Order ID
- Order Date
- Region
- Status
- Quantity
- Unit Price
- Discount
- Net Sales

Trong cột Net Sales, dùng công thức:

~~~excel
=[@Quantity]*[@[Unit Price]]-[@Discount]
~~~

Dùng Table giúp công thức tự mở rộng khi thêm dòng mới và tránh phạm vi cố định bị thiếu bản ghi.

### 7.2. Công thức control totals

| Chỉ số | Công thức Excel |
|---|---|
| Row count | =ROWS(SalesLines[Line ID]) |
| Distinct Orders (Excel hỗ trợ Dynamic Arrays) | =COUNTA(UNIQUE(SalesLines[Order ID])) |
| Total Quantity | =SUM(SalesLines[Quantity]) |
| Gross Sales | =SUMPRODUCT(SalesLines[Quantity],SalesLines[Unit Price]) |
| Discount | =SUM(SalesLines[Discount]) |
| Net Sales | =SUM(SalesLines[Net Sales]) |

Nếu dữ liệu có ô Order ID rỗng, công thức distinct cần loại blank trước khi đếm. Ví dụ:

~~~excel
=COUNTA(UNIQUE(FILTER(SalesLines[Order ID],SalesLines[Order ID]<>"")))
~~~

Với phiên bản Excel không có UNIQUE/FILTER, có thể dùng PivotTable, Power Query hoặc công thức tương thích để đếm khóa duy nhất.

### 7.3. Tổng theo trạng thái

Dùng SUMIFS và COUNTIFS:

~~~excel
=COUNTIFS(SalesLines[Status],"Paid")
~~~

~~~excel
=SUMIFS(SalesLines[Net Sales],SalesLines[Status],"Paid")
~~~

~~~excel
=SUMIFS(SalesLines[Quantity],SalesLines[Status],"Paid")
~~~

COUNTIFS ở đây đếm dòng Paid, không đếm đơn duy nhất. Nếu cần distinct order count theo trạng thái, dùng UNIQUE/FILTER trên Order ID hoặc tạo Pivot/Power Query ở đúng grain.

### 7.4. Tính variance

Giả sử B2 là control total và C2 là observed total.

Variance:

~~~excel
=C2-B2
~~~

Variance %:

~~~excel
=IF(B2=0,"N/A",(C2-B2)/B2)
~~~

Định dạng Variance % thành Percentage. Giữ giá trị gốc trong bảng đối soát; không chỉ lưu phần trăm đã làm tròn.

### 7.5. Kiểm tra dòng trùng

Có thể thêm cột kiểm tra số lần xuất hiện của Line ID:

~~~excel
=COUNTIF(SalesLines[Line ID],[@[Line ID]])
~~~

Giá trị lớn hơn 1 cần được điều tra nếu Line ID phải duy nhất. Không xóa trùng ngay trước khi xác minh nguồn gốc; có thể đó là phiên bản hợp lệ hoặc giao dịch điều chỉnh theo thiết kế.

## 8. Phân tích sai lệch theo nhiều chiều

### 8.1. Vì sao tổng toàn bộ chưa đủ?

Giả sử nguồn có North = 240.000 VND, South = 460.000 VND, tổng = 700.000 VND.

Báo cáo có North = 200.000 VND, South = 500.000 VND, tổng vẫn là 700.000 VND. Tổng công ty khớp nhưng phân bổ theo khu vực sai 40.000 VND ở mỗi phía. Có thể Region bị gán sai hoặc join dimension khu vực không đúng.

### 8.2. Các chiều nên đối soát

Tùy nghiệp vụ, hãy đối soát theo:

- Ngày, tuần, tháng hoặc kỳ kế toán.
- Khu vực, chi nhánh hoặc đơn vị kinh doanh.
- Trạng thái giao dịch.
- Sản phẩm, nhóm sản phẩm hoặc kênh.
- Loại tiền hoặc quốc gia.
- Nguồn hệ thống hoặc batch nạp.

Không cần tạo mọi tổ hợp chiều trong mọi lần kiểm tra. Chọn chiều có rủi ro cao và chiều trực tiếp tham gia filter/aggregation của báo cáo.

### 8.3. Đối soát theo khóa nghiệp vụ

Khi tổng không khớp, đi từ tổng xuống từng nhóm rồi đến từng khóa:

1. So sánh tổng.
2. So sánh theo ngày/khu vực/trạng thái.
3. Xác định nhóm có variance.
4. So sánh danh sách Line ID hoặc Order ID trong nhóm.
5. Phân loại dòng chỉ có ở nguồn, chỉ có ở đích, hoặc có giá trị khác.
6. Xác định nguyên nhân tại bước ingest, transform, join hoặc report.

Cách đi từ tổng xuống khóa giúp thu hẹp phạm vi nhanh hơn việc kiểm tra từng dòng ngay từ đầu.

## 9. Các nguyên nhân sai lệch phổ biến

| Nguyên nhân | Dấu hiệu | Cách xác minh |
|---|---|---|
| Bản ghi trùng | Row count, quantity và tiền tăng; distinct orders có thể không đổi | Kiểm tra khóa dòng và số lần xuất hiện |
| Bản ghi thiếu | Row count và tổng thấp hơn nguồn | Anti-join theo khóa, kiểm tra batch/watermark |
| Sai grain sau join | Tổng tiền tăng nhưng số đơn có thể giữ nguyên | Kiểm tra cardinality và số dòng trước/sau join |
| Đếm dòng thay vì đếm đơn | Order count bằng số dòng hàng | So sánh COUNT(*) với COUNT(DISTINCT order_id) |
| Filter trạng thái khác nhau | Tổng tiền khác nhưng nhóm trạng thái giải thích được | Kiểm tra filter và định nghĩa KPI |
| Lệch biên thời gian | Thiếu hoặc thừa giao dịch đầu/cuối ngày | Kiểm tra timezone, timestamp và điều kiện ngày |
| Chiết khấu tính hai lần | Net Sales thấp bất thường | Kiểm tra công thức ở từng tầng |
| Hoàn trả/điều chỉnh chưa xử lý | Tiền lệch theo kỳ hoặc dấu âm | Kiểm tra transaction type và chính sách ghi nhận |
| NULL bị loại hoặc thay bằng 0 | Số dòng/tiền thay đổi khi lọc | Kiểm tra quy tắc NULL và completeness |
| Quy đổi tiền tệ khác nhau | Tổng tiền lệch theo loại tiền | Kiểm tra tỷ giá, ngày tỷ giá và làm tròn |
| Dữ liệu đến muộn | Số liệu thay đổi sau thời điểm chốt | Kiểm tra late-arriving data và lịch refresh |
| Dashboard cache cũ | Nguồn và model mới nhưng report vẫn hiện số cũ | Kiểm tra thời điểm refresh và freshness |

### 9.1. Phân biệt dữ liệu đến muộn với dữ liệu bị mất

Một giao dịch có thể được tạo ở nguồn trước thời điểm chốt nhưng chỉ đến kho dữ liệu sau đó. Khi đó, hai hệ thống chụp ở thời điểm khác nhau sẽ có tổng khác nhau.

Ghi nhận:

- Event time: thời điểm nghiệp vụ xảy ra.
- Ingestion time: thời điểm dữ liệu được nạp.
- Watermark: mốc dữ liệu đã nạp hoàn tất.
- As-of time: thời điểm lấy snapshot để đối soát.

Chỉ so sánh hai mốc có cùng quy tắc chốt dữ liệu. Nếu cho phép late-arriving data, cần có cửa sổ cập nhật lại và quy tắc restatement báo cáo.

### 9.2. Phân biệt NULL và 0

NULL có thể nghĩa là chưa biết, chưa nạp hoặc không áp dụng. Số 0 nghĩa là đã xác nhận không có giá trị phát sinh. Không thay NULL bằng 0 một cách tổng quát chỉ để tổng khớp.

Ví dụ quantity NULL có thể là lỗi dữ liệu bắt buộc; quantity = 0 có thể là dòng điều chỉnh hoặc dòng không tính số lượng. Phải dựa trên định nghĩa nguồn.

## 10. Quy trình xử lý một sai lệch

### 10.1. Ghi nhận sai lệch

Một phiếu đối soát tối thiểu gồm:

| Trường | Nội dung |
|---|---|
| Reconciliation ID | Mã lần đối soát |
| Dataset/report | Bảng hoặc báo cáo được kiểm tra |
| Control point | M0/M1/M2/M3 |
| As-of time | Thời điểm chốt |
| Scope | Khoảng ngày, trạng thái, khu vực, tiền tệ |
| Metric | Row count, distinct orders, quantity, gross/net |
| Control value | Giá trị chuẩn |
| Observed value | Giá trị quan sát |
| Variance | Chênh lệch tuyệt đối và % |
| Owner | Người xử lý |
| Status | Open / Investigating / Resolved / Accepted |

### 10.2. Phân loại nguyên nhân

Nhóm nguyên nhân có thể gồm:

- Ingestion: batch thiếu, nạp lặp, watermark sai.
- Transformation: công thức, kiểu dữ liệu, lọc hoặc chuẩn hóa sai.
- Modeling: grain, join, relationship hoặc khóa sai.
- Reporting: filter, aggregation, timezone, cache hoặc hiển thị sai.
- Business definition: hai bên đang dùng định nghĩa KPI khác nhau.
- Timing: snapshot khác thời điểm hoặc dữ liệu đến muộn.

Không sửa số trực tiếp trong dashboard để che sai lệch ở tầng trước. Sửa tại tầng phát sinh nguyên nhân và chạy lại các mốc kiểm soát liên quan.

### 10.3. Xác nhận sau sửa

Sau khi sửa:

1. Chạy lại truy vấn kiểm soát tại mốc lỗi.
2. Đối chiếu row count, distinct key, quantity và money.
3. Kiểm tra các nhóm chiều bị ảnh hưởng.
4. Kiểm tra các chỉ số liên quan không bị tác động ngoài dự kiến.
5. Ghi lại nguyên nhân gốc, thay đổi và bằng chứng.
6. Chỉ đóng sai lệch khi người chịu trách nhiệm xác nhận.

Nếu sai lệch được chấp nhận do khác biệt định nghĩa hoặc tolerance đã phê duyệt, ghi rõ lý do, người duyệt và thời hạn xem xét lại.

## 11. Checklist nghiệm thu đối soát

### 11.1. Phạm vi và grain

- [ ] Đã ghi rõ grain của mỗi bảng.
- [ ] Đã xác định khóa dòng và khóa thực thể nghiệp vụ.
- [ ] Đã thống nhất kỳ, timezone, trạng thái và đơn vị tiền.
- [ ] Đã thống nhất gross, discount, net và quy tắc hoàn trả.
- [ ] Đã cố định as-of time/watermark.

### 11.2. Chỉ số kiểm soát

- [ ] Row count được so sánh riêng.
- [ ] Distinct entity count được so sánh riêng.
- [ ] Quantity được so sánh riêng.
- [ ] Gross, discount và net amount được kiểm tra.
- [ ] Variance và variance % được tính đúng.
- [ ] Tolerance được phê duyệt trước khi kiểm tra.

### 11.3. Phân tích và bằng chứng

- [ ] Tổng toàn bộ đã khớp hoặc có giải thích.
- [ ] Đã đối soát theo các chiều quan trọng.
- [ ] Đã kiểm tra duplicate, missing key và NULL.
- [ ] Đã kiểm tra join fan-out và filter.
- [ ] Đã lưu truy vấn, thời điểm, phạm vi và kết quả.
- [ ] Sai lệch có owner, nguyên nhân và trạng thái xử lý.
- [ ] Dashboard được kiểm tra lại sau khi sửa.

## 12. Bài tập thực hành

Dùng bảng SalesLines ở mục 3. Mọi giá trị tiền tính bằng VND; một dòng là một dòng hàng. Các bài tập độc lập trừ khi đề bài nói rõ dùng cùng phạm vi.

### Bài 1 — Tính control totals

Tính cho toàn bộ dữ liệu: row count, distinct Order ID, total quantity, gross sales, discount amount và net sales. Kiểm tra phương trình Gross Sales − Discount = Net Sales.

### Bài 2 — Đối soát phạm vi Paid

Lọc Status = Paid và tính lại sáu chỉ số ở Bài 1. Giải thích vì sao Row count là 4 nhưng Distinct Orders là 3.

### Bài 3 — Tìm lỗi duplicate

M1 staging có thêm một bản sao của L003.

1. Tính row count, distinct orders và quantity của M1.
2. Tính gross, discount và net sales.
3. Xác định các variance so với M0.
4. Vì sao chỉ kiểm tra distinct order count sẽ không phát hiện đầy đủ lỗi?

### Bài 4 — Phân biệt khác biệt hợp lệ và sai lệch

Một dashboard chỉ tính Paid, trong khi control source tính mọi trạng thái. Tổng source là 980.000 VND, dashboard là 700.000 VND.

1. Chênh lệch là bao nhiêu?
2. Có thể kết luận dashboard sai không?
3. Cần ghi gì trong phạm vi đối soát để tránh so sánh nhầm?

### Bài 5 — Phân tích theo khu vực

Với Paid-only, tính row count, distinct orders, quantity và net sales của North và South. Xác nhận tổng hai khu vực có khớp toàn bộ Paid-only không.

### Bài 6 — Phát hiện lỗi grain

Bảng Orders có một dòng mỗi đơn, bảng SalesLines có nhiều dòng mỗi đơn. Một developer join hai bảng rồi dùng COUNT(*) để báo số đơn.

1. Lỗi có thể xảy ra là gì?
2. Cần dùng chỉ số nào để đếm đơn duy nhất?
3. Cần kiểm tra khóa và cardinality nào trước khi tin tổng tiền?

### Bài 7 — Tính variance

Control Net Sales = 980.000 VND, Observed Net Sales = 1.220.000 VND.

1. Tính variance.
2. Tính variance %.
3. Nếu control bằng 0 thì variance % nên được xử lý thế nào?

### Bài 8 — Lập kế hoạch đối soát

Một dashboard tháng bị thấp doanh thu 3%. Hãy viết trình tự điều tra từ tổng toàn bộ đến từng khóa giao dịch, bao gồm kiểm tra thời điểm chốt, filter, trạng thái, duplicate, missing rows, join, timezone và cache. Nêu bằng chứng cần lưu trước khi đóng sai lệch.

## 13. Gợi ý tự đối chiếu

### Bài 1

- Row count = **6**.
- Distinct Order ID = **5**.
- Total Quantity = **10**.
- Gross Sales = **1.030.000 VND**.
- Discount = **50.000 VND**.
- Net Sales = **980.000 VND**.

Phương trình: 1.030.000 − 50.000 = 980.000.

### Bài 2

Paid-only gồm L001, L002, L003, L005:

- Row count = **4**.
- Distinct Orders = **3** (O101, O102, O104).
- Quantity = **8**.
- Gross Sales = 200.000 + 50.000 + 240.000 + 240.000 = **730.000 VND**.
- Discount = 10.000 + 0 + 0 + 20.000 = **30.000 VND**.
- Net Sales = **700.000 VND**.

O101 có hai dòng hàng nhưng chỉ là một đơn.

### Bài 3

L003 bị lặp:

- Row count = **7**.
- Distinct Orders = **5**.
- Quantity = **13**.
- Gross Sales = **1.270.000 VND**.
- Discount = **50.000 VND**.
- Net Sales = **1.220.000 VND**.

Variance so với nguồn:

- Row count: **+1**.
- Distinct Orders: **0**.
- Quantity: **+3**.
- Gross Sales: **+240.000 VND**.
- Discount: **0**.
- Net Sales: **+240.000 VND**.

Distinct order count không đổi vì bản sao thuộc O102 đã có trong nguồn. Cần kiểm tra khóa dòng và các chỉ số khác.

### Bài 4

Variance dashboard − source = 700.000 − 980.000 = **−280.000 VND**.

Không thể kết luận dashboard sai nếu dashboard được thiết kế Paid-only. Phải ghi filter Status = Paid và so dashboard với control Paid-only = 700.000 VND. So với nguồn toàn bộ giao dịch là so sánh khác phạm vi.

### Bài 5

Paid-only theo khu vực:

| Region | Rows | Orders | Quantity | Net Sales |
|---|---:|---:|---:|---:|
| North | 2 | 1 | 3 | 240.000 |
| South | 2 | 2 | 5 | 460.000 |
| **Tổng** | **4** | **3** | **8** | **700.000** |

Các tổng đều khớp Paid-only. Lưu ý distinct orders cộng theo Region chỉ khớp toàn bộ khi mỗi Order thuộc đúng một Region.

### Bài 6

Join Orders (một dòng mỗi đơn) với SalesLines (nhiều dòng mỗi đơn) tạo một dòng kết quả cho mỗi dòng hàng. COUNT(*) đếm dòng hàng sau join, không phải số đơn.

Dùng COUNT(DISTINCT order_id) nếu cần đếm đơn duy nhất và xác nhận order_id không NULL. Kiểm tra quan hệ một-nhiều theo Order ID, khóa dòng SalesLine, cardinality và khả năng fan-out từ các bảng khác. Không cộng một measure ở grain đơn sau khi nó bị lặp trên từng dòng hàng.

### Bài 7

Variance:

1.220.000 − 980.000 = **+240.000 VND**.

Variance %:

240.000 / 980.000 × 100% ≈ **24,49%**.

Nếu control bằng 0, ghi N/A/không xác định và xem variance tuyệt đối; không chia cho 0.

### Bài 8

Trình tự gợi ý:

1. Cố định as-of time, watermark, kỳ báo cáo và timezone.
2. So sánh control totals toàn bộ: rows, distinct orders, quantity, gross, discount, net.
3. Xác nhận filter ngày, status, region, currency và các điều kiện loại trừ.
4. So sánh theo ngày, khu vực và trạng thái để tìm nhóm lệch.
5. Kiểm tra duplicate keys và missing rows bằng anti-join.
6. Kiểm tra grain, join cardinality và fan-out.
7. Đối chiếu công thức gross/discount/net, hoàn trả và điều chỉnh.
8. Kiểm tra timestamp, timezone và biên đầu/cuối kỳ.
9. Kiểm tra ingestion time, late-arriving data, lịch refresh và cache.
10. Sửa tại tầng phát sinh, chạy lại đối soát và lưu truy vấn, variance trước/sau, nguyên nhân gốc, người xử lý và người xác nhận.

Không đóng sai lệch chỉ vì tổng dashboard đã khớp; phải xác nhận các chiều và khóa nghiệp vụ quan trọng cũng đúng.

**Ghi nhớ:** Trước khi so sánh số liệu, hãy thống nhất grain, phạm vi, thời điểm chốt và định nghĩa KPI. Đối soát riêng row count, distinct entity count, quantity, gross, discount và net; đi từ tổng xuống từng chiều rồi đến khóa nghiệp vụ. Một tổng khớp chưa đủ chứng minh báo cáo đúng, và một tổng lệch chưa đủ chứng minh báo cáo sai nếu phạm vi hoặc thời điểm khác nhau.

