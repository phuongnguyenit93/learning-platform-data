# Kiểm tra công thức chỉ số bằng tập dữ liệu có kết quả kỳ vọng

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Tạo một tập dữ liệu kiểm thử nhỏ với kết quả kỳ vọng được tính độc lập.
2. Xác định grain trước khi viết và kiểm tra công thức KPI.
3. Kiểm tra SUM, COUNT DISTINCT, trung bình, tỷ lệ và chỉ số có điều kiện.
4. Đối chiếu kết quả theo tổng thể, vùng, tháng và trạng thái.
5. Phát hiện lỗi đếm dòng thay vì đếm đối tượng, cộng distinct count và lấy trung bình tỷ lệ.
6. Kiểm tra filter context, ranh giới ngày, NULL, số 0, dòng trùng và dữ liệu âm.
7. Viết test case, expected result, actual result và quy tắc chấp nhận.
8. Tổ chức kiểm thử hồi quy để phát hiện công thức bị thay đổi ngoài dự kiến trong báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Vì sao phải kiểm tra công thức bằng dữ liệu có kết quả kỳ vọng?

Một chỉ số có thể hiển thị đẹp, có vẻ hợp lý nhưng vẫn sai vì công thức hoặc mức hạt dữ liệu không đúng. Ví dụ:

- Đếm số dòng thay vì số đơn hàng.
- Cộng số khách hàng duy nhất của từng tháng để ra tổng khách hàng toàn kỳ.
- Tính biên lợi nhuận bằng trung bình các tỷ lệ từng dòng thay vì tổng lợi nhuận chia tổng doanh thu.
- Dùng AVG(Revenue) khi câu hỏi cần giá trị trung bình trên mỗi đơn hàng.
- Lọc Status = complete trên toàn bộ báo cáo khiến mẫu số của tỷ lệ hoàn tất cũng chỉ còn đơn hoàn tất.
- Join bảng chi tiết làm một dòng doanh thu xuất hiện nhiều lần.

Kiểm thử công thức cần một tập dữ liệu nhỏ mà người kiểm tra có thể tự tính được kết quả. Tập dữ liệu này được gọi là **golden dataset** hoặc test fixture. Với mỗi công thức, nhóm BI ghi trước:

1. Định nghĩa chỉ số và đơn vị.
2. Grain của dữ liệu đầu vào.
3. Điều kiện bao gồm và loại trừ.
4. Phạm vi filter được áp dụng.
5. Expected result được tính độc lập.
6. Actual result từ Excel, SQL, Power BI, Tableau hoặc Looker.
7. Sai lệch cho phép và hành động khi test thất bại.

Module **BUSINESS_INTELLIGENCE** hướng tới: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Vì vậy, mỗi KPI cần có cách tính có thể giải thích, kiểm tra và lặp lại.

## 2. Quy trình kiểm thử một chỉ số

~~~mermaid
flowchart TD
    A[Định nghĩa KPI] --> B[Xác định grain và filter]
    B --> C[Tạo golden dataset]
    C --> D[Tính expected result độc lập]
    D --> E[Viết công thức trong công cụ BI]
    E --> F[Chạy test và ghi actual result]
    F --> G{Actual = Expected trong tolerance?}
    G -->|Có| H[Kiểm tra theo nhóm và edge cases]
    G -->|Không| I[Phân loại lỗi: dữ liệu, công thức, filter, join]
    I --> E
    H --> J[Lưu test và chạy regression]
~~~

Thứ tự này giúp tránh việc nhìn kết quả từ dashboard trước rồi điều chỉnh expected result cho khớp. Expected result phải được tính độc lập từ dữ liệu gốc, không lấy lại từ chính công thức đang kiểm thử.

## 3. Golden dataset: dữ liệu bán hàng mẫu

Giả sử bảng Sales có grain là **một dòng hàng trong đơn hàng**. Một đơn có thể có nhiều dòng hàng; một khách hàng có thể mua ở nhiều tháng và nhiều khu vực.

| Order Line ID | Order ID | Customer ID | Order Date | Region | Status | Quantity | Revenue | Cost |
|---|---|---|---|---|---|---:|---:|---:|
| L001 | O100 | C01 | 2026-01-03 | North | complete | 2 | 200 | 120 |
| L002 | O100 | C01 | 2026-01-03 | North | complete | 1 | 100 | 60 |
| L003 | O101 | C02 | 2026-01-04 | North | complete | 1 | 300 | 180 |
| L004 | O102 | C03 | 2026-01-05 | South | pending | 2 | 200 | 120 |
| L005 | O103 | C01 | 2026-01-10 | South | complete | 1 | 150 | 90 |
| L006 | O104 | C04 | 2026-02-02 | North | complete | 1 | 250 | 150 |
| L007 | O105 | C05 | 2026-02-10 | South | cancelled | 1 | 100 | 70 |
| L008 | O106 | C01 | 2026-02-12 | South | complete | 2 | 400 | 240 |

Quy ước:

- Revenue và Cost là nghìn VND của từng dòng hàng.
- Profit của dòng = Revenue − Cost.
- Order Line ID là duy nhất.
- Order ID có thể lặp; O100 có hai dòng hàng nhưng chỉ là một đơn.
- Status chỉ có ba giá trị: complete, pending và cancelled.
- Dữ liệu không có thuế hoặc hoàn tiền riêng; không có dòng trùng hoặc NULL trong golden dataset ban đầu.

Đây là tập dữ liệu kiểm thử, không phải dữ liệu vận hành. Ta cố ý chọn khách C01 mua ở cả North/South và cả tháng 1/tháng 2 để kiểm tra distinct count theo nhóm.

## 4. Tính expected result bằng tay trước

### 4.1. Tổng toàn bộ dữ liệu

| Chỉ số | Cách tính | Expected |
|---|---|---:|
| Số dòng hàng | COUNT(Order Line ID) | 8 |
| Số đơn duy nhất | COUNT DISTINCT(Order ID) | 7 |
| Số khách hàng duy nhất | COUNT DISTINCT(Customer ID) | 5 |
| Tổng Quantity | SUM(Quantity) | 11 |
| Tổng Revenue | SUM(Revenue) | 1.700 |
| Tổng Cost | SUM(Cost) | 1.030 |
| Tổng Profit | SUM(Revenue − Cost) | 670 |

Kiểm tra phép tính:

- Revenue = 200 + 100 + 300 + 200 + 150 + 250 + 100 + 400 = **1.700**.
- Cost = 120 + 60 + 180 + 120 + 90 + 150 + 70 + 240 = **1.030**.
- Profit = 1.700 − 1.030 = **670**.
- O100 có hai dòng, do đó 8 dòng hàng nhưng chỉ có 7 đơn.

### 4.2. Chỉ số cho đơn hoàn tất

Chỉ tính những dòng có Status = complete:

| Order ID | Revenue | Cost | Profit |
|---|---:|---:|---:|
| O100 | 300 | 180 | 120 |
| O101 | 300 | 180 | 120 |
| O103 | 150 | 90 | 60 |
| O104 | 250 | 150 | 100 |
| O106 | 400 | 240 | 160 |
| **Tổng** | **1.400** | **840** | **560** |

Kết quả kỳ vọng:

- Completed Revenue = **1.400**.
- Completed Cost = **840**.
- Completed Profit = **560**.
- Completed Order Count = **5** đơn duy nhất.
- Completed Customer Count = **3** khách duy nhất: C01, C02 và C04.
- Completed Line Count = **6** dòng hàng.

### 4.3. Trung bình và tỷ lệ

| Chỉ số | Công thức | Expected |
|---|---|---:|
| Average Completed Order Value | 1.400 / 5 đơn | 280 nghìn VND/đơn |
| Average Completed Line Revenue | 1.400 / 6 dòng | 233,33 nghìn VND/dòng |
| Completed Gross Margin | 560 / 1.400 | 40% |
| Overall Gross Margin | 670 / 1.700 | 39,41% |
| Completed Order Share | 5 / 7 | 71,43% |

Average Completed Order Value khác Average Completed Line Revenue vì O100 có hai dòng hàng. Nếu lấy AVG(Revenue) trực tiếp trên sáu dòng complete, ta đang tính trung bình dòng hàng, không phải trung bình đơn hàng.

## 5. Kiểm tra công thức cơ bản

### 5.1. SUM

Revenue và Cost là giá trị ở grain dòng hàng, có thể cộng:

~~~text
Total Revenue = SUM(Revenue)
Total Cost = SUM(Cost)
Total Profit = SUM(Revenue) - SUM(Cost)
~~~

Expected:

- Total Revenue = 1.700.
- Total Cost = 1.030.
- Total Profit = 670.

Nếu Revenue đã là tổng đơn hàng nhưng bị lặp trên từng dòng hàng, không được SUM trực tiếp. Phải xác định grain và mô hình hóa đúng trước khi kiểm tra phép cộng.

### 5.2. COUNT và COUNT DISTINCT

~~~text
Line Count = COUNT(Order Line ID)
Order Count = COUNT_DISTINCT(Order ID)
Customer Count = COUNT_DISTINCT(Customer ID)
~~~

Expected:

- Line Count = 8.
- Order Count = 7.
- Customer Count = 5.

Một test đơn giản nhưng rất hữu ích: nếu COUNT(Order ID) trả 8 trong khi COUNT DISTINCT trả 7, dữ liệu có một đơn nhiều dòng. Nếu KPI định nghĩa số đơn, dùng distinct count.

### 5.3. Công thức có điều kiện

~~~text
Completed Revenue =
SUM(Revenue WHERE Status = "complete")

Completed Order Count =
COUNT_DISTINCT(Order ID WHERE Status = "complete")
~~~

Expected:

- Completed Revenue = 1.400.
- Completed Order Count = 5.

Pending Revenue = 200; Cancelled Revenue = 100. Tổng của ba nhóm trạng thái = 1.400 + 200 + 100 = 1.700.

### 5.4. Tỷ lệ phải tính từ tổng

Completed Gross Margin:

~~~text
SUM(Profit WHERE Status = "complete")
/ SUM(Revenue WHERE Status = "complete")
~~~

Kết quả = 560 / 1.400 = **40%**.

Không lấy AVG(Profit / Revenue) của từng dòng nếu KPI cần biên lợi nhuận tổng hợp. Trung bình tỷ lệ từng dòng cho mỗi dòng trọng số như nhau, trong khi tỷ lệ tổng có trọng số theo doanh thu.

### 5.5. Phép chia an toàn

Khi mẫu số có thể bằng 0, định nghĩa kết quả cho trường hợp đó:

- Trả NULL để thể hiện không xác định/không có cơ sở tính.
- Trả 0 chỉ khi nghiệp vụ xác định số 0 có nghĩa phù hợp.
- Không để lỗi chia cho 0 xuất hiện trong dashboard.

Trong SQL BigQuery, dùng SAFE_DIVIDE; trong DAX, dùng DIVIDE. Trong Excel, có thể kiểm tra mẫu số trước khi chia.

## 6. Kiểm tra theo Region và Month

### 6.1. Expected result theo Region

| Region | Revenue | Cost | Profit | Order Count | Completed Orders | Completed Customers |
|---|---:|---:|---:|---:|---:|---:|
| North | 850 | 510 | 340 | 3 | 3 | 3 |
| South | 850 | 520 | 330 | 4 | 2 | 1 |
| **Toàn bộ** | **1.700** | **1.030** | **670** | **7** | **5** | **3** |

Lưu ý: số Completed Customers của North và South cộng lại là 4, nhưng toàn bộ chỉ có 3 khách hoàn tất duy nhất. C01 xuất hiện ở cả hai vùng. Distinct count không phải chỉ số cộng được qua các nhóm có thể giao nhau.

### 6.2. Expected result theo Month

| Month | Revenue | Cost | Profit | Order Count | Completed Orders | Completed Customers |
|---|---:|---:|---:|---:|---:|---:|
| Jan 2026 | 950 | 570 | 380 | 4 | 3 | 2 |
| Feb 2026 | 750 | 460 | 290 | 3 | 2 | 2 |
| **Toàn bộ** | **1.700** | **1.030** | **670** | **7** | **5** | **3** |

Completed Customers theo tháng cộng lại là 4 nhưng toàn kỳ chỉ có 3 vì C01 có đơn hoàn tất trong cả tháng 1 và tháng 2.

### 6.3. Kiểm tra theo giao điểm Region × Month

| Region | Month | Revenue | Completed Revenue | Completed Orders |
|---|---|---:|---:|---:|
| North | Jan | 600 | 600 | 2 |
| North | Feb | 250 | 250 | 1 |
| South | Jan | 350 | 150 | 1 |
| South | Feb | 500 | 400 | 1 |
| **Tổng** | | **1.700** | **1.400** | **5** |

Đây là test hữu ích để tìm lỗi filter hoặc join: tổng Revenue của bốn ô phải khớp 1.700; tổng Completed Revenue phải khớp 1.400. Số đơn distinct chỉ cộng ra 5 trong ví dụ này vì mỗi đơn chỉ nằm trong một cặp Region × Month. Không giả định tính cộng được nếu đơn có thể đi qua nhiều vùng hoặc kỳ.

## 7. Kiểm tra công thức trong các công cụ BI

### 7.1. SQL: tạo kết quả đối chiếu độc lập

Đây là cách tham chiếu tốt để kiểm tra kết quả từ dashboard. Chạy trên cùng tập dữ liệu và cùng phạm vi ngày/filter:

~~~sql
SELECT
  COUNT(*) AS line_count,
  COUNT(DISTINCT order_id) AS order_count,
  COUNT(DISTINCT customer_id) AS customer_count,
  SUM(quantity) AS total_quantity,
  SUM(revenue) AS total_revenue,
  SUM(cost) AS total_cost,
  SUM(revenue - cost) AS total_profit,
  SUM(CASE WHEN status = 'complete' THEN revenue ELSE 0 END)
    AS completed_revenue,
  SUM(CASE WHEN status = 'complete' THEN cost ELSE 0 END)
    AS completed_cost,
  COUNT(DISTINCT CASE
    WHEN status = 'complete' THEN order_id
  END) AS completed_order_count,
  COUNT(DISTINCT CASE
    WHEN status = 'complete' THEN customer_id
  END) AS completed_customer_count,
  SAFE_DIVIDE(
    SUM(CASE WHEN status = 'complete' THEN revenue - cost ELSE 0 END),
    SUM(CASE WHEN status = 'complete' THEN revenue ELSE 0 END)
  ) AS completed_margin
FROM bi_test.sales_lines;
~~~

Tên bảng bi_test.sales_lines là ví dụ; thay bằng bảng test của dự án. Tránh lấy expected result từ chính query đang kiểm thử nếu query đó là nguồn của calculated field trong báo cáo. Với golden dataset nhỏ, có thể tính bằng tay rồi dùng query độc lập để xác nhận.

### 7.2. DAX trong Power BI

~~~dax
Revenue :=
SUM(Sales[Revenue])

Cost :=
SUM(Sales[Cost])

Profit :=
[Revenue] - [Cost]

Completed Revenue :=
CALCULATE(
    [Revenue],
    KEEPFILTERS(Sales[Status] = "complete")
)

Completed Orders :=
CALCULATE(
    DISTINCTCOUNT(Sales[Order ID]),
    KEEPFILTERS(Sales[Status] = "complete")
)

Completed AOV :=
DIVIDE([Completed Revenue], [Completed Orders])

Completed Margin :=
DIVIDE(
    CALCULATE(
        [Profit],
        KEEPFILTERS(Sales[Status] = "complete")
    ),
    [Completed Revenue]
)
~~~

KEEPFILTERS giữ điều kiện Status = complete giao với filter context hiện tại. Nếu người dùng đang lọc Status = pending, kết quả measure complete sẽ không có dòng thỏa mãn; đây là hành vi cần được đưa vào test case. Nếu muốn measure bỏ qua filter Status hiện có để luôn tính riêng complete, phải định nghĩa rõ bằng REMOVEFILTERS hoặc logic tương ứng và kiểm thử riêng.

### 7.3. Tableau

~~~tableau
SUM([Revenue])
~~~

~~~tableau
COUNTD(
  IF [Status] = "complete" THEN [Order ID] END
)
~~~

~~~tableau
SUM(
  IF [Status] = "complete" THEN [Revenue] END
)
~~~

Biên lợi nhuận đơn hoàn tất:

~~~tableau
SUM(
  IF [Status] = "complete" THEN [Revenue] - [Cost] END
)
/
SUM(
  IF [Status] = "complete" THEN [Revenue] END
)
~~~

Kiểm tra aggregation và level of detail của view. Nếu đưa Region hoặc Month vào view, distinct customer count có thể thay đổi theo nhóm; tổng ở Grand Total không nhất thiết bằng tổng các mark.

### 7.4. Excel

Giả sử dữ liệu nằm trong Excel Table tên Sales:

~~~excel
=SUM(Sales[Revenue])
~~~

Doanh thu đơn hoàn tất:

~~~excel
=SUMIFS(Sales[Revenue], Sales[Status], "complete")
~~~

Số đơn hoàn tất duy nhất trong Excel 365:

~~~excel
=IFERROR(
  COUNTA(UNIQUE(FILTER(Sales[Order ID], Sales[Status]="complete"))),
  0
)
~~~

Giá trị đơn hoàn tất trung bình:

~~~excel
=IFERROR(
  SUMIFS(Sales[Revenue], Sales[Status], "complete") /
  COUNTA(UNIQUE(FILTER(Sales[Order ID], Sales[Status]="complete"))),
  0
)
~~~

Nếu nghiệp vụ cần phân biệt “không có đơn” với “giá trị bằng 0”, thay kết quả 0 của IFERROR bằng chuỗi/giá trị trống có chủ đích và ghi rõ quy tắc. Các công thức UNIQUE/FILTER yêu cầu phiên bản Excel hỗ trợ dynamic arrays.

## 8. Test case: expected result và actual result

Không chỉ ghi “đã kiểm tra”. Mỗi test cần có điều kiện, expected, actual, sai lệch và trạng thái.

Mẫu test case:

| ID | Điều kiện | Chỉ số | Expected |
|---|---|---|---:|
| T01 | Không filter | Revenue | 1.700 |
| T02 | Không filter | Cost | 1.030 |
| T03 | Không filter | Profit | 670 |
| T04 | Status = complete | Completed Revenue | 1.400 |
| T05 | Status = complete | Completed Orders (distinct) | 5 |
| T06 | Status = complete | Completed Customers (distinct) | 3 |
| T07 | Status = complete | Completed AOV | 280 |
| T08 | Status = complete | Completed Margin | 40% |
| T09 | Region = North | Revenue | 850 |
| T10 | Region = South | Revenue | 850 |
| T11 | Month = Jan 2026 | Revenue | 950 |
| T12 | Month = Feb 2026 | Revenue | 750 |
| T13 | Region = South, Status = complete | Completed Revenue | 550 |
| T14 | Region × Month | Revenue tổng bốn ô | 1.700 |
| T15 | Không filter | Completed Customer Count toàn kỳ | 3 |

Khi thực hiện, thêm các cột:

| Actual | Variance | Tolerance | Status | Evidence |
|---:|---:|---:|---|---|
| Kết quả thực tế | Actual − Expected | Mức sai lệch cho phép | PASS/FAIL | Query, ảnh, workbook hoặc link test |

Không dùng một tolerance tùy tiện cho mọi KPI. Count ID thường cần khớp tuyệt đối. Số tiền có thể cho phép sai khác do làm tròn ở lớp hiển thị, nhưng giá trị nền phải khớp theo precision đã quy định. Tỷ lệ cần xác định số chữ số thập phân và cách làm tròn.

## 9. Edge cases phải có trong bộ kiểm thử

Golden dataset cơ bản xác nhận công thức trong tình huống bình thường. Để kiểm tra độ bền, tạo thêm test riêng cho các trường hợp biên. Không cộng các dòng test biên vào expected result ban đầu.

### 9.1. NULL Customer ID

Thêm một dòng giả lập:

| Order Line ID | Order ID | Customer ID | Status | Revenue | Cost |
|---|---|---|---|---:|---:|
| L009 | O107 | NULL | complete | 40 | 25 |

Expected sau khi thêm dòng:

- Total Revenue tăng từ 1.700 lên 1.740.
- Completed Revenue tăng từ 1.400 lên 1.440.
- Completed Order Count tăng từ 5 lên 6 nếu O107 là đơn mới.
- Completed Customer Count vẫn là 3 vì NULL không phải một Customer ID hợp lệ để đếm distinct.

Nếu nghiệp vụ muốn coi khách chưa định danh là một nhóm riêng, hãy tạo nhãn Unknown Customer rõ ràng. Không ngầm coi mọi NULL là cùng một khách hàng thực.

### 9.2. Dòng trùng

Nếu L001 bị nạp lặp:

- SUM Revenue tăng thêm 200.
- SUM Cost tăng thêm 120.
- COUNT DISTINCT Order ID vẫn giữ nguyên vì Order ID O100 không đổi.
- COUNT DISTINCT Customer ID cũng có thể vẫn giữ nguyên.

Vì vậy chỉ kiểm tra distinct order/customer không phát hiện được duplicate line. Cần kiểm tra tính duy nhất của Order Line ID và đối chiếu row count.

### 9.3. Mẫu số bằng 0

Tạo một phạm vi filter không có dòng doanh thu hoặc một tập dữ liệu thử có Revenue = 0:

- Gross Margin = Profit / Revenue không xác định khi Revenue = 0.
- Dùng SAFE_DIVIDE hoặc DIVIDE.
- Expected nên là NULL/blank nếu định nghĩa không có cơ sở tính; không mặc định là 0%.

### 9.4. Giá trị âm và hoàn tiền

Doanh thu âm có thể hợp lệ nếu hệ thống lưu credit note hoặc hoàn tiền. Vì vậy, bất biến “Completed Revenue luôn nhỏ hơn Total Revenue” chỉ đúng khi dữ liệu và trạng thái không có điều chỉnh âm làm thay đổi quan hệ đó.

Hãy xác định hoàn tiền được lưu:

- Thành dòng âm trong đơn gốc.
- Thành một giao dịch riêng.
- Hay thành trạng thái/loại giao dịch khác.

Sau đó bổ sung test expected tương ứng. Không đánh dấu dữ liệu âm là lỗi chỉ vì giá trị nhỏ hơn 0.

### 9.5. Ranh giới ngày

Tạo test cho:

- 00:00 ở ngày bắt đầu.
- Thời điểm cuối ngày.
- 00:00 ngày kế tiếp.
- Timestamp gần nửa đêm UTC nhưng đã sang ngày mới tại Asia/Ho_Chi_Minh.

Xác nhận bộ lọc ngày dùng khoảng [start, end] hay [start, end) theo cách triển khai. Không để giao dịch đúng nửa đêm bị tính hai lần hoặc bị bỏ sót giữa hai kỳ.

### 9.6. Trùng khách qua nhiều nhóm

Trong golden dataset, C01 mua ở North và South, tháng 1 và tháng 2. Kết quả:

- Completed Customer Count toàn kỳ = 3.
- North = 3, South = 1; cộng theo vùng = 4.
- Jan = 2, Feb = 2; cộng theo tháng = 4.

Expected của Grand Total là distinct count tính lại trên toàn bộ tập dữ liệu, không phải SUM các distinct count của từng nhóm.

## 10. Các bất biến để kiểm tra tính nhất quán

Bất biến là quan hệ phải đúng nếu định nghĩa và giả định dữ liệu đã được đáp ứng.

Với golden dataset này:

1. Total Profit = Total Revenue − Total Cost.
2. Completed Profit = Completed Revenue − Completed Cost.
3. Revenue = Completed Revenue + Pending Revenue + Cancelled Revenue.
4. Tổng Revenue theo Region = Revenue toàn bộ.
5. Tổng Revenue theo Month = Revenue toàn bộ.
6. Completed Order Count không lớn hơn Order Count.
7. Completed Customer Count không lớn hơn Customer Count.
8. Completed Margin = Completed Profit / Completed Revenue khi mẫu số khác 0.
9. Số dòng hàng không nhỏ hơn số đơn duy nhất khi mỗi đơn có ít nhất một dòng.
10. Grand Total của distinct customer được tính lại trên toàn bộ phạm vi, không cộng các nhóm.

Không biến bất biến có điều kiện thành quy tắc tuyệt đối. Ví dụ, Revenue = Completed + Pending + Cancelled chỉ đúng nếu ba trạng thái bao phủ mọi dòng và không có trạng thái khác. Nếu có Refunded hoặc Unknown, phải bổ sung nhóm đó.

## 11. Phân loại sai lệch khi test thất bại

Khi Actual khác Expected, không sửa công thức ngay. Trước hết xác định lỗi thuộc lớp nào:

| Nhóm lỗi | Dấu hiệu | Cách điều tra |
|---|---|---|
| Dữ liệu nguồn | Thiếu dòng, trùng khóa, sai trạng thái | Đối chiếu Order Line ID, row count và nguồn gốc |
| Grain | Đếm dòng thay vì đơn hoặc cộng snapshot | Xác nhận một dòng đại diện cho điều gì |
| Công thức | SUM/AVG/COUNTD hoặc mẫu số sai | Tính thủ công và so sánh biểu thức |
| Filter context | Một bộ lọc thay đổi cả tử số và mẫu số | Ghi rõ filter áp dụng cho từng measure |
| Join fanout | Tổng tăng sau khi thêm bảng | So sánh trước/sau join và kiểm tra cardinality |
| Date/timezone | Sai ngày ở ranh giới kỳ | Kiểm tra kiểu ngày, múi giờ và khoảng lọc |
| Null/zero | NULL bị đổi thành 0 hoặc ngược lại | Kiểm tra từng trạng thái và quy tắc thay thế |
| Rounding/format | Chỉ lệch ở số hiển thị | So sánh giá trị thô trước khi format |
| Cache/refresh | Dashboard cũ nhưng query mới đúng | Kiểm tra freshness và thời điểm cập nhật |

Một test fail là tín hiệu cần điều tra, không phải lý do tự động chỉnh expected result. Chỉ thay expected khi định nghĩa KPI hoặc dữ liệu chuẩn được chủ sở hữu phê duyệt thay đổi.

## 12. Quy trình kiểm thử hồi quy

Khi sửa công thức KPI, thay đổi model, join hoặc nguồn dữ liệu:

1. Lưu golden dataset cùng phiên bản.
2. Lưu bảng expected result và ngày phê duyệt.
3. Chạy lại toàn bộ test case cơ bản.
4. Chạy lại các test theo Region, Month và Status.
5. Chạy các edge cases NULL, duplicate, zero denominator và date boundary.
6. So sánh actual với expected và kết quả của phiên bản trước.
7. Ghi rõ test nào fail, nguyên nhân và quyết định xử lý.
8. Chỉ phát hành khi các test bắt buộc đạt hoặc có ngoại lệ được phê duyệt.

Không chỉ kiểm tra KPI vừa sửa. Một thay đổi trong join hoặc filter có thể ảnh hưởng nhiều measure khác dùng chung Explore, data model hoặc calculated field.

## 13. Bài thực hành: kiểm tra bộ KPI bán hàng

Nhóm BI nhận một bảng dữ liệu bán hàng có grain một dòng hàng. Mỗi đơn có thể gồm nhiều dòng; khách hàng có thể mua ở nhiều khu vực và nhiều tháng.

| Order Line ID | Order ID | Customer ID | Order Date | Region | Status | Quantity | Revenue | Cost |
|---|---|---|---|---|---|---:|---:|---:|
| L001 | O100 | C01 | 2026-01-03 | North | complete | 2 | 200 | 120 |
| L002 | O100 | C01 | 2026-01-03 | North | complete | 1 | 100 | 60 |
| L003 | O101 | C02 | 2026-01-04 | North | complete | 1 | 300 | 180 |
| L004 | O102 | C03 | 2026-01-05 | South | pending | 2 | 200 | 120 |
| L005 | O103 | C01 | 2026-01-10 | South | complete | 1 | 150 | 90 |
| L006 | O104 | C04 | 2026-02-02 | North | complete | 1 | 250 | 150 |
| L007 | O105 | C05 | 2026-02-10 | South | cancelled | 1 | 100 | 70 |
| L008 | O106 | C01 | 2026-02-12 | South | complete | 2 | 400 | 240 |

Đơn vị Revenue và Cost là nghìn VND. Profit = Revenue − Cost. Status = complete được dùng cho các KPI đơn hoàn tất. Bộ dữ liệu ban đầu không có NULL, dòng trùng hoặc hoàn tiền.

**Yêu cầu:**

1. Xác định grain và khóa duy nhất.
2. Tính Total Revenue, Cost, Profit, Order Count và Customer Count.
3. Tính Completed Revenue, Completed Order Count và Completed Customer Count.
4. Tính Completed AOV và Completed Margin.
5. Lập bảng đối chiếu theo Region và Month.
6. Kiểm tra vì sao tổng Completed Customer Count theo vùng/tháng có thể lớn hơn Grand Total.
7. Viết ít nhất tám test case gồm expected result.
8. Thêm test riêng cho NULL Customer ID, duplicate Order Line ID và mẫu số bằng 0.
9. Chạy công thức trong một công cụ BI và đối chiếu với SQL độc lập.
10. Ghi actual, variance, tolerance và evidence.

### Gợi ý tự đối chiếu

- Có 8 dòng hàng, 7 Order ID và 5 Customer ID.
- Total Revenue = **1.700**, Total Cost = **1.030**, Total Profit = **670**.
- Completed Revenue = **1.400**, Completed Cost = **840**, Completed Profit = **560**.
- Completed Order Count = **5**; Completed Customer Count = **3**.
- Completed AOV = **280 nghìn VND/đơn**.
- Completed Margin = **40%**.
- North Revenue = **850**; South Revenue = **850**.
- Jan Revenue = **950**; Feb Revenue = **750**.
- C01 xuất hiện ở cả North/South và Jan/Feb; distinct customer count theo nhóm không cộng trực tiếp ra Grand Total.

## 14. Checklist trước khi phê duyệt chỉ số

### Định nghĩa

- [ ] Tên KPI và câu hỏi nghiệp vụ được mô tả rõ.
- [ ] Grain và khóa duy nhất của nguồn được xác định.
- [ ] Điều kiện bao gồm/loại trừ được ghi lại.
- [ ] Đơn vị, tiền tệ, thời gian và quy tắc làm tròn được thống nhất.
- [ ] Filter context và phạm vi mẫu số được xác định.

### Expected result và công thức

- [ ] Có golden dataset với kết quả tính độc lập.
- [ ] SUM, COUNT, COUNT DISTINCT và AVG được kiểm tra đúng grain.
- [ ] Tỷ lệ được tính từ tử số/mẫu số phù hợp.
- [ ] Có test tổng thể, theo nhóm và theo filter.
- [ ] Distinct count không bị cộng sai qua nhóm giao nhau.
- [ ] Có test NULL, zero, duplicate, negative và date boundary.
- [ ] Có quy tắc tolerance phù hợp từng loại chỉ số.

### Phát hành và hồi quy

- [ ] Actual result khớp expected result.
- [ ] Sai lệch có evidence và nguyên nhân.
- [ ] Invariants và đối soát tổng đạt.
- [ ] Golden dataset và expected result được lưu phiên bản.
- [ ] Đã chạy regression sau thay đổi công thức/model/join.
- [ ] Chủ sở hữu KPI phê duyệt định nghĩa và kết quả.

## Ghi nhớ

**Không thể xác nhận một công thức KPI chỉ bằng cách nhìn dashboard.** Hãy tạo golden dataset nhỏ, tính expected result độc lập, kiểm tra theo grain, trạng thái, thời gian và nhóm phân tích; sau đó đối chiếu actual result từ công cụ BI. COUNT DISTINCT không cộng được qua các nhóm giao nhau, tỷ lệ phải tính từ tổng phù hợp, và filter context có thể thay đổi mẫu số. Lưu test case và chạy regression mỗi khi công thức hoặc mô hình dữ liệu thay đổi để bảo đảm báo cáo BUSINESS_INTELLIGENCE đáng tin cậy.

## Tài liệu tham khảo

- [GoogleSQL documentation — Aggregate functions](https://cloud.google.com/bigquery/docs/reference/standard-sql/aggregate_functions)
- [GoogleSQL documentation — Mathematical functions and SAFE_DIVIDE](https://cloud.google.com/bigquery/docs/reference/standard-sql/mathematical_functions)
- [Microsoft Learn — DISTINCTCOUNT (DAX)](https://learn.microsoft.com/dax/distinctcount-function-dax)
- [Microsoft Learn — DIVIDE (DAX)](https://learn.microsoft.com/dax/divide-function-dax)
- [Microsoft Learn — KEEPFILTERS (DAX)](https://learn.microsoft.com/dax/keepfilters-function-dax)
- [Tableau Help — Aggregate Functions](https://help.tableau.com/current/pro/desktop/en-us/calculations_aggregation.htm)
- [Tableau Help — COUNTD](https://help.tableau.com/current/pro/desktop/en-us/functions_functions_aggregate.htm)
