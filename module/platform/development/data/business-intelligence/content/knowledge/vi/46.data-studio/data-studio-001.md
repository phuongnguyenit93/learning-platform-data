# Chọn nguồn Google Sheets hoặc BigQuery và kiểm tra kiểu trường khi kết nối

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Chọn Google Sheets hoặc BigQuery theo quy mô, tần suất cập nhật và cách quản trị dữ liệu.
2. Chuẩn bị bảng Google Sheets có cấu trúc phù hợp để kết nối với Looker Studio (Data Studio).
3. Kết nối bảng, view hoặc custom query từ BigQuery và xác định đúng project thanh toán.
4. Phân biệt quyền truy cập dữ liệu theo Owner's credentials, Viewer's credentials và Service account credentials.
5. Kiểm tra schema, tên trường, data type và default aggregation trong data source.
6. Phân biệt dimension, metric, kiểu dữ liệu và phép tổng hợp.
7. Xử lý đúng trường số, mã định danh, ngày giờ, phần trăm, tiền tệ, Boolean và trường địa lý.
8. Nhận biết trường hợp cần chuẩn hóa dữ liệu hoặc CAST trong BigQuery trước khi kết nối.
9. Phân biệt Refresh data với Refresh fields khi dữ liệu hoặc schema thay đổi.
10. Đối soát số dòng, tổng doanh thu, số đơn và khoảng ngày trước khi dựng báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Chọn nguồn dữ liệu trước khi tạo báo cáo

Looker Studio (tên Data Studio vẫn xuất hiện trong nhiều trang tài liệu kỹ thuật của Google Cloud) có connector cho Google Sheets và BigQuery. Cả hai đều có thể cung cấp dữ liệu cho bảng, biểu đồ, bộ lọc và dashboard, nhưng phù hợp với cách vận hành khác nhau.

Phạm vi chuyên môn của module BUSINESS_INTELLIGENCE là: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Bài học thuộc chương Data Studio (Looker Studio), tập trung vào lựa chọn connector và kiểm tra schema trước khi tạo dashboard.

| Tiêu chí | Google Sheets | BigQuery |
|---|---|---|
| Quy mô thường phù hợp | Bảng nhỏ hoặc vừa, dữ liệu nhóm có thể quản lý bằng bảng tính | Dữ liệu lớn, nhiều bảng, lịch sử dài hoặc nhiều người dùng truy vấn |
| Cách cập nhật | Người dùng sửa bảng; connector kiểm tra giá trị và hàng mới khi truy vấn báo cáo | Dữ liệu được nạp/cập nhật trong warehouse; báo cáo gửi query tới BigQuery |
| Chuẩn hóa schema | Cần người quản lý giữ hàng tiêu đề và kiểu cột nhất quán | Schema được định nghĩa rõ theo kiểu dữ liệu của BigQuery |
| Phân tích nhiều bảng | Có thể phải chuẩn bị bảng tổng hợp hoặc blend | Có thể dùng table, view hoặc custom SQL với JOIN |
| Quản trị và phân quyền | Phụ thuộc quyền Google Drive/Sheets và credentials của data source | Phụ thuộc IAM, dataset/table permissions, billing project và credentials |
| Chi phí truy vấn | Không tính phí query BigQuery cho connector Sheets thông thường | Có thể phát sinh chi phí xử lý/lưu trữ BigQuery theo cách sử dụng |
| Tối ưu hiệu năng | Hạn chế bảng quá rộng, quá nhiều dòng và công thức nặng | Dùng partition, cluster, view hoặc bảng tổng hợp phù hợp |
| Trường hợp điển hình | Kế hoạch ngân sách, danh sách mục tiêu, dữ liệu nhập thủ công | Giao dịch bán hàng, sự kiện web, lịch sử đơn hàng, dữ liệu đa nguồn |

### 1.1. Khi nào chọn Google Sheets?

Chọn Google Sheets khi:

- Dữ liệu đã được nhóm quản lý dưới dạng bảng tính.
- Số dòng và số cột ở mức vừa phải, có thể kiểm tra trực tiếp.
- Người dùng nghiệp vụ cần thường xuyên nhập hoặc chỉnh sửa dữ liệu.
- Báo cáo cần ra nhanh và nguồn dữ liệu chưa cần warehouse.
- Mỗi worksheet có một bảng phẳng, một hàng tiêu đề và kiểu dữ liệu rõ.

Ví dụ: bảng mục tiêu doanh thu theo tháng do trưởng vùng cập nhật, bảng ngân sách đã được duyệt hoặc danh sách cửa hàng.

### 1.2. Khi nào chọn BigQuery?

Chọn BigQuery khi:

- Dữ liệu có quy mô lớn hoặc tăng liên tục.
- Có nhiều bảng cần nối và chuẩn hóa bằng SQL.
- Cần lịch sử dài, phân vùng theo ngày hoặc tối ưu query.
- Nhiều báo cáo dùng chung một mô hình dữ liệu đã được quản trị.
- Cần tách quyền truy cập theo project, dataset, table hoặc người dùng.

Ví dụ: dữ liệu từng dòng đơn hàng, dữ liệu sự kiện website, chi tiết thanh toán và dữ liệu tồn kho.

### 1.3. Không chọn chỉ dựa trên số dòng

Không có một ngưỡng số dòng duy nhất phù hợp với mọi báo cáo. Một bảng ít dòng nhưng nhiều công thức, cột không ổn định hoặc nhiều người cùng chỉnh sửa có thể khó quản trị. Một bảng BigQuery rất lớn nhưng được tổng hợp và lọc theo partition đúng cách có thể phục vụ báo cáo hiệu quả.

Hãy cân nhắc đồng thời quy mô, số người dùng, tần suất cập nhật, độ phức tạp phép nối, quyền truy cập và chi phí vận hành.

## 2. Chuẩn bị Google Sheets trước khi kết nối

Google Sheets connector kết nối tới **một worksheet trong một spreadsheet cho mỗi data source**. Vì vậy, hãy chuẩn bị worksheet có cấu trúc phẳng và ổn định.

### 2.1. Dùng một hàng tiêu đề duy nhất

Ví dụ bảng Sales:

| Order ID | Order Date | Region | Customer ID | Revenue | Cost | Profit |
|---|---|---|---|---:|---:|---:|
| O1001 | 2026-01-05 | North | C001 | 1.500.000 | 1.000.000 | 500.000 |
| O1002 | 2026-01-06 | South | C002 | 2.000.000 | 1.350.000 | 650.000 |
| O1003 | 2026-01-07 | North | C003 | 900.000 | 600.000 | 300.000 |

Quy tắc chuẩn bị:

- Hàng đầu tiên chứa tên trường, không có nhiều hàng tiêu đề.
- Tên cột không trống và không dùng tên trùng nhau.
- Mỗi hàng là một bản ghi ở cùng một mức hạt, ví dụ một dòng đơn hàng.
- Không chèn hàng tổng cộng hoặc subtotal giữa các bản ghi.
- Không merge cell trong vùng dữ liệu.
- Không trộn ghi chú, tiêu đề phụ hoặc biểu đồ vào giữa bảng.
- Mỗi cột giữ cùng một kiểu dữ liệu; ví dụ Revenue luôn là số, không có dòng ghi “chưa có”.
- Không dùng chuỗi định dạng tiền tệ trong cột số; lưu số thuần và đặt format ở báo cáo.
- Không để mã có số 0 đầu bị tự chuyển thành số, ví dụ mã cửa hàng 0012.

Nếu bỏ chọn tùy chọn Use first row as headers khi kết nối, connector dùng nhãn cột mặc định A, B, C... Vì vậy, với bảng dữ liệu nghiệp vụ, thường nên giữ tùy chọn này.

### 2.2. Chọn worksheet, phạm vi và ô ẩn

Khi tạo data source:

1. Chọn connector Google Sheets.
2. Chọn spreadsheet.
3. Chọn worksheet cần kết nối.
4. Kiểm tra Use first row as headers.
5. Kiểm tra Include hidden and filtered cells.
6. Có thể khai báo Optional Range, ví dụ A1:G5000, nếu chỉ muốn kết nối một vùng cụ thể.
7. Chọn CONNECT để xem danh sách field.

Tùy chọn Include hidden and filtered cells mặc định bao gồm các ô ẩn và các hàng/cột bị lọc trong Sheets. Nếu bỏ chọn, các hàng/cột ẩn hoặc bị filter theo tùy chọn tương ứng sẽ không được đưa vào nguồn. Cần kiểm tra thiết lập này vì tổng số dòng và doanh thu có thể khác với bảng người dùng đang nhìn thấy.

Filter view trong Sheets và filter thường không hoàn toàn giống nhau. Không nên dùng thao tác ẩn hàng như một cơ chế bảo mật hoặc như cách loại dữ liệu đáng tin cậy. Nếu dữ liệu không được phép chia sẻ, hãy tạo vùng/bảng nguồn riêng với quyền truy cập phù hợp.

### 2.3. Ngày và số trong Google Sheets

Một cột ngày có thể hiển thị giống nhau nhưng lưu khác kiểu:

- Giá trị Date thực sự của Sheets.
- Chuỗi văn bản như 05/01/2026.
- Số serial ngày được nhập hoặc xuất từ hệ thống khác.

Một cột doanh thu cũng có thể chứa số thật và chuỗi văn bản như “1.500.000 VND”. Khi trộn các kiểu, connector có thể nhận trường thành Text hoặc không diễn giải nhất quán.

Khuyến nghị:

- Dùng giá trị Date thực sự, không nhập ngày dưới dạng text nếu cần date range control.
- Dùng định dạng ngày thống nhất, ưu tiên YYYY-MM-DD trong dữ liệu trao đổi.
- Giữ số tiền dưới dạng Number; dùng format để hiển thị VND.
- Mã định danh như Order ID và Customer ID nên là Text để giữ số 0 đầu và tránh phép cộng vô nghĩa.
- Dùng một giá trị rõ ràng cho trạng thái chưa biết; không trộn số 0, dấu gạch ngang và chữ “N/A” trong cùng cột số.

### 2.4. Công thức trong Sheets

Connector đọc giá trị của worksheet để tạo báo cáo. Nếu cột tính bằng công thức:

- Đảm bảo công thức được điền đầy đủ cho các hàng dữ liệu.
- Kiểm tra kết quả công thức là số/ngày/text theo đúng mục đích.
- Xử lý lỗi #N/A, #VALUE! hoặc chuỗi rỗng trước khi dùng làm metric.
- Không để công thức tổng hợp ở cuối bảng bị hiểu như một bản ghi.

Nếu cần logic tính toán dùng chung cho nhiều báo cáo, cân nhắc chuẩn hóa thành một bảng đầu ra hoặc view trong BigQuery thay vì mỗi spreadsheet tự định nghĩa khác nhau.

## 3. Kết nối Google Sheets với Looker Studio

### 3.1. Các bước kết nối

1. Mở Looker Studio.
2. Chọn Create → Data Source hoặc mở report và chọn Add data.
3. Tìm connector Google Sheets.
4. Chọn spreadsheet và worksheet.
5. Kiểm tra tùy chọn tiêu đề, ô ẩn/filtered cells và phạm vi.
6. Chọn CONNECT.
7. Kiểm tra field panel trước khi tạo report.
8. Đặt tên data source dễ nhận biết, ví dụ Sales Plan - Google Sheets.
9. Chọn CREATE REPORT hoặc thêm data source vào report hiện tại.

Một spreadsheet có nhiều worksheet thường cần một data source riêng cho từng worksheet muốn sử dụng.

### 3.2. Kiểm tra quyền truy cập spreadsheet

Người tạo data source phải có quyền truy cập spreadsheet. Tài khoản Google đang dùng trong Looker Studio cần đúng tài khoản Drive có quyền trên tệp.

Khi chia sẻ data source cho người khác:

- Can view cho người chỉ xem định nghĩa data source.
- Can edit cho người được sửa định nghĩa và cấu hình nguồn.

Quyền xem report và quyền chỉnh sửa data source là hai phạm vi khác nhau. Không cấp Can edit cho mọi người chỉ vì họ cần xem dashboard.

### 3.3. Credentials của data source

Data credentials quyết định danh tính được dùng để đọc dữ liệu:

- **Owner's credentials:** report dùng quyền của chủ sở hữu data source. Người xem có thể xem dữ liệu mà không cần quyền trực tiếp trên spreadsheet, tùy cấu hình chia sẻ.
- **Viewer's credentials:** mỗi người xem phải có quyền truy cập nguồn dữ liệu bằng tài khoản của họ.

Owner's credentials thuận tiện khi chia sẻ báo cáo rộng, nhưng chủ sở hữu chịu trách nhiệm về phạm vi dữ liệu được cung cấp qua data source. Không chia sẻ dữ liệu nhạy cảm bằng owner credentials nếu người nhận không được phép xem dữ liệu đó.

## 4. Chuẩn bị BigQuery trước khi kết nối

BigQuery phù hợp khi dữ liệu đã được tổ chức trong project, dataset và table/view.

### 4.1. Hiểu ba thành phần kết nối

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Project | Không gian tài nguyên Google Cloud; project thanh toán chịu chi phí query | bi-prod |
| Dataset | Nhóm bảng và view trong một project | reporting |
| Table/View | Bảng vật lý hoặc truy vấn được lưu dưới dạng view | sales_daily |

Một BigQuery data source có thể kết nối tới một table, view hoặc custom SQL query. Khi kết nối table/view, cần chọn project, dataset và bảng cụ thể.

### 4.2. Quyền IAM cần thiết

Để đọc dữ liệu và chạy query, hai quyền phổ biến là:

- BigQuery Data Viewer (roles/bigquery.dataViewer): đọc dữ liệu và metadata của table/view.
- BigQuery Job User (roles/bigquery.jobUser): tạo query job trong billing project.

Ai cần các quyền này phụ thuộc data credentials:

| Credentials | Ai cần quyền BigQuery? |
|---|---|
| Owner's credentials | Chủ sở hữu data source |
| Viewer's credentials | Mỗi người xem báo cáo |
| Service account credentials | Service account được cấu hình |

Không nhầm quyền chia sẻ report Looker Studio với quyền IAM của BigQuery. Nếu người xem dùng Viewer's credentials mà thiếu BigQuery Data Viewer hoặc BigQuery Job User, biểu đồ có thể báo lỗi quyền dù họ mở được report.

### 4.3. Billing project và chi phí

BigQuery yêu cầu Google Cloud project có Billing account. Project được chọn làm billing project chịu chi phí xử lý query theo cấu hình và mức sử dụng.

Có thể truy vấn dữ liệu ở một project nhưng tính chi phí ở project khác nếu cấu hình billing project và tham chiếu đúng tên đầy đủ:

~~~sql
SELECT
  order_date,
  region,
  SUM(revenue) AS revenue
FROM `bi-prod.reporting.sales_fact`
GROUP BY order_date, region
~~~

Trước khi phát hành report:

- Xác nhận billing project thuộc đúng môi trường production hoặc môi trường thử nghiệm.
- Hạn chế query toàn bảng nếu có thể lọc theo ngày.
- Dùng partition date khi dữ liệu được phân vùng.
- Chỉ chọn field cần dùng; tránh SELECT * trong custom query dùng lâu dài.
- Theo dõi mức tiêu thụ query và làm việc với quản trị viên Cloud nếu cần giới hạn ngân sách.

BigQuery là dịch vụ tính phí; kết nối báo cáo có thể tạo chi phí query và lưu trữ. Cần xem xét chi phí trước khi chia sẻ dashboard cho nhiều người dùng hoặc đặt lịch refresh dày.

## 5. Kết nối BigQuery table, view hoặc custom SQL

### 5.1. Kết nối table hoặc view

1. Mở Looker Studio và chọn Create → Report hoặc Add data.
2. Chọn connector BigQuery.
3. Authorize nếu được yêu cầu.
4. Chọn project dữ liệu.
5. Chọn billing project nếu giao diện yêu cầu riêng.
6. Chọn dataset.
7. Chọn table hoặc view.
8. Chọn CONNECT/Add.
9. Kiểm tra field panel.

View hữu ích khi nhóm dữ liệu muốn chuẩn hóa tên cột, kiểu dữ liệu và phép biến đổi trong BigQuery trước khi Looker Studio nhận schema. Nhiều report có thể dùng chung view đã được quản trị.

### 5.2. Kết nối bằng custom SQL

Custom query phù hợp khi cần:

- CAST kiểu dữ liệu.
- Đổi tên trường.
- JOIN nhiều bảng.
- Chuẩn hóa null và trạng thái.
- Lọc dữ liệu theo logic đã kiểm thử.
- Tính trường chuẩn hóa trước khi đưa vào báo cáo.

Ví dụ giả định order_timestamp là TIMESTAMP, các trường revenue/cost là kiểu số và muốn quy đổi ngày theo múi giờ Việt Nam:

~~~sql
SELECT
  CAST(order_id AS STRING) AS order_id,
  DATE(order_timestamp, "Asia/Ho_Chi_Minh") AS order_date,
  CAST(region AS STRING) AS region,
  CAST(customer_id AS STRING) AS customer_id,
  CAST(revenue AS NUMERIC) AS revenue,
  CAST(cost AS NUMERIC) AS cost,
  CAST(revenue - cost AS NUMERIC) AS profit
FROM `bi-prod.raw.sales_orders`
WHERE order_timestamp IS NOT NULL
~~~

Đây là ví dụ minh họa; cần thay project, dataset, table và kiểu nguồn theo schema thật. Nếu order_timestamp là DATETIME thay vì TIMESTAMP, không truyền múi giờ vào DATE theo cách trên; phải xử lý theo đúng ngữ nghĩa nguồn.

Khuyến nghị:

1. Viết và chạy thử SQL trong BigQuery Console.
2. Kiểm tra tên cột, kiểu trả về và số dòng.
3. Đối soát tổng Revenue, Cost, Profit.
4. Xác nhận điều kiện ngày và múi giờ.
5. Sau khi query đúng mới sao chép vào Custom Query của Looker Studio.

Custom SQL không nên là nơi viết lại toàn bộ logic mô hình nếu cùng một logic cần tái sử dụng trong nhiều báo cáo. Khi đó, tạo view hoặc bảng reporting có quản trị trong BigQuery.

### 5.3. Bảng phân vùng theo ngày

BigQuery hỗ trợ table partitioned theo DATE, DATETIME hoặc TIMESTAMP. Khi kết nối, có thể chọn partition field làm date filter chính cho biểu đồ. Bộ lọc đúng partition giúp giảm dữ liệu cần đọc và có thể giảm thời gian/chi phí query.

Với bảng sharded theo ngày có hậu tố YYYYMMDD, connector có hành vi mặc định chỉ truy vấn 28 ngày gần nhất khi tạo chart từ multi-day table. Hãy kiểm tra Date Range properties nếu báo cáo cần lịch sử dài hơn.

## 6. Kiểm tra kiểu trường trong data source

Sau khi bấm CONNECT, mở trang cấu hình data source. Đây là bước bắt buộc trước khi tạo chart.

Các cột cần kiểm tra:

- Field: tên trường trong data source.
- Type: kiểu dữ liệu Looker Studio hiểu.
- Default Aggregation: phép tổng hợp mặc định.
- Description: mô tả ý nghĩa trường.

Màu sắc thường dùng trong field list:

- Dimension có màu xanh lá.
- Metric có màu xanh dương.

Màu hiển thị giúp nhận biết vai trò field trong giao diện; không thay thế việc kiểm tra Type và Aggregation.

### 6.1. Kiểu dữ liệu phổ biến

| Kiểu Looker Studio | Dữ liệu phù hợp | Ví dụ | Kiểm tra |
|---|---|---|---|
| Text | Nhãn, mã, tên, trạng thái | Order ID, Region, Customer ID | Không cộng hoặc lấy trung bình |
| Number | Số lượng, giá trị đo lường | Quantity, Revenue | Có thể SUM/AVG tùy ý nghĩa |
| Currency | Giá trị tiền | Revenue, Cost | Xác nhận tiền tệ và đơn vị |
| Percent | Tỷ lệ | Margin Rate, Conversion Rate | Lưu tỷ lệ dạng 0–1 hoặc phần trăm theo quy ước nhất quán |
| Date | Ngày lịch | Order Date | Dùng làm date range dimension |
| Date & Time | Ngày và thời điểm | Event Timestamp | Kiểm tra múi giờ và độ hạt |
| Boolean | Đúng/sai | Is Returned | Không biến chuỗi TRUE/FALSE thành text nếu cần logic Boolean |
| Geo | Quốc gia, vùng, địa chỉ hoặc tọa độ | Country, Latitude/Longitude | Kiểm tra đúng loại địa lý |
| URL/Hyperlink | Đường dẫn | Product URL | Kiểm tra định dạng URL |

Một số kiểu hiển thị và tính năng có thể phụ thuộc connector. Không phải kiểu SQL nào trong BigQuery cũng có kiểu tương ứng một-một trong Looker Studio.

### 6.2. Kiểu BigQuery và cách kiểm tra

| BigQuery type | Cách hiểu thường dùng trong báo cáo | Lưu ý |
|---|---|---|
| STRING | Text | Mã định danh, tên, trạng thái |
| INT64 | Number | Mã số vẫn có thể cần CAST thành STRING |
| NUMERIC / BIGNUMERIC | Number hoặc Currency | Phù hợp số tiền chính xác; đặt format tiền ở data source/report |
| FLOAT64 | Number | Số gần đúng; kiểm tra độ chính xác khi đối soát |
| BOOL | Boolean | Dùng cho cờ đúng/sai |
| DATE | Date | Ngày lịch, không chứa giờ/múi giờ |
| DATETIME | Date & Time | Ngày giờ không gắn múi giờ |
| TIMESTAMP | Date & Time | Một thời điểm tuyệt đối; kiểm tra chuyển đổi múi giờ |
| TIME | Text trong connector hiện tại | Không giả định có thể sắp xếp/tổng hợp như giờ; cân nhắc chuyển thành DATETIME |
| GEOGRAPHY | Dữ liệu địa lý theo hỗ trợ connector/biểu đồ | Polygon có thể dùng với Google Maps trong trường hợp được hỗ trợ |

BigQuery phân biệt DATE, DATETIME, TIMESTAMP và TIME:

- DATE là ngày lịch, không có giờ.
- DATETIME là ngày và giờ dân sự, không gắn múi giờ.
- TIMESTAMP là một thời điểm tuyệt đối; cách hiển thị phụ thuộc múi giờ.
- TIME là thời gian trong ngày, không có ngày; Looker Studio connector chuyển TIME thành Text.

Nếu báo cáo cần phân tích giờ trong ngày từ trường TIME, có thể chuyển sang DATETIME với một ngày cơ sở trong custom SQL rồi định dạng hiển thị chỉ phần giờ. Chọn ngày cơ sở theo quy ước và ghi rõ trong mô hình.

### 6.3. Mã số không phải metric

Các trường như Order ID, Customer ID, Product ID, Postal Code hoặc Store Code có thể chứa toàn chữ số nhưng mang ý nghĩa định danh.

Nếu giữ kiểu Number, giao diện có thể cho phép SUM hoặc AVG và tạo kết quả vô nghĩa. Hãy chuyển sang Text hoặc CAST thành STRING trong BigQuery để bảo đảm:

- Giữ số 0 đầu.
- Không bị cộng mã.
- Dùng được làm dimension hoặc khóa nối.
- Không bị diễn giải thành một đại lượng đo lường.

Ví dụ mã cửa hàng 0012 phải giữ là Text; không nên lưu thành số 12 nếu số 0 đầu có ý nghĩa.

### 6.4. Kiểm tra aggregation mặc định

Aggregation là cách Looker Studio tóm tắt dữ liệu khi đưa field vào biểu đồ. Ba giá trị mặc định thường gặp:

- **None:** thường dùng cho dimension không phải số; field được dùng để nhóm.
- **Sum:** thường dùng cho cột số thô từ Sheets, CSV hoặc BigQuery; có thể dùng như dimension hoặc metric tùy cách sử dụng.
- **Auto:** dùng cho metric đã được định nghĩa bởi dataset, connector hoặc calculated field; phép tổng hợp bị cố định và không thể thay đổi trực tiếp.

Không đồng nhất Type = Number với việc field chắc chắn phải SUM. Hãy chọn aggregation theo định nghĩa nghiệp vụ.

Ví dụ:

| Field | Type | Aggregation hợp lý | Lý do |
|---|---|---|---|
| Revenue | Currency | Sum | Doanh thu dòng có thể cộng |
| Quantity | Number | Sum | Số lượng dòng có thể cộng |
| Order ID | Text | None | Mã đơn là dimension |
| Customer ID | Text | None | Mã khách là dimension |
| Discount Rate | Percent | Không SUM máy móc | Tỷ lệ tổng cần tính theo tử số/mẫu số |
| Conversion Rate | Percent | Không AVG/SUM tùy tiện | Cần xác định tổng conversions / tổng eligible sessions |
| Inventory Balance | Currency/Number | Thường lấy snapshot cuối kỳ | Số dư tại thời điểm không cộng qua các ngày |

Nếu field có Auto aggregation, không thể đổi phép tổng hợp ở chart như một metric thông thường. Nếu cần logic khác, tạo calculated field hoặc chuẩn hóa ở nguồn dữ liệu.

## 7. Kiểm tra ngày, múi giờ và phạm vi thời gian

### 7.1. Ngày không phải chuỗi

Một trường có dạng 2026-01-05 nhưng Type = Text sẽ không hoạt động như Date:

- Không dùng được làm date range dimension đúng cách.
- Sắp xếp có thể sai nếu định dạng chuỗi không chuẩn.
- Không dùng được đầy đủ hàm ngày.

Hãy sửa dữ liệu nguồn thành Date thực hoặc CAST trong BigQuery:

~~~sql
SAFE_CAST(order_date_text AS DATE) AS order_date
~~~

Kiểm tra các giá trị không chuyển được thành ngày. SAFE_CAST trả NULL với giá trị không hợp lệ; cần đếm và xử lý những dòng đó thay vì bỏ qua.

### 7.2. Timestamp và múi giờ

BigQuery TIMESTAMP biểu diễn thời điểm tuyệt đối. Một đơn hàng tạo lúc 17:00 UTC có thể hiển thị thành ngày tiếp theo tại múi giờ Việt Nam. Nếu KPI báo cáo theo ngày kinh doanh Việt Nam, hãy chuyển đổi nhất quán:

~~~sql
DATE(order_timestamp, "Asia/Ho_Chi_Minh") AS order_date_vn
~~~

Không chuyển múi giờ ở nhiều lớp mà không kiểm tra; có thể khiến thời điểm bị cộng/trừ hai lần.

### 7.3. Date range dimension

Trong data source hoặc chart, xác nhận trường ngày chính được chọn làm Date Range Dimension. Nếu chart dùng nhầm Created Date thay vì Order Date, bộ lọc ngày có thể cho số liệu đúng về kỹ thuật nhưng sai câu hỏi nghiệp vụ.

Luôn kiểm tra:

- Ngày nhỏ nhất và lớn nhất.
- Số dòng có ngày null.
- Múi giờ sử dụng.
- Ngày bắt đầu/kết thúc của kỳ báo cáo.
- Date range mặc định của report và của từng chart.

## 8. Kiểm tra null, số 0 và trường hợp không hợp lệ

Ba trạng thái sau có ý nghĩa khác nhau:

- **NULL:** không có giá trị hoặc không xác định.
- **0:** giá trị số thực sự bằng không.
- **Text rỗng:** chuỗi không chứa ký tự; không nhất thiết tương đương NULL.

Ví dụ Revenue = 0 có thể là giao dịch miễn phí; Revenue = NULL có thể là dữ liệu chưa được nạp. Không tự thay tất cả NULL thành 0 nếu điều đó làm sai KPI.

Trong BigQuery, kiểm tra:

~~~sql
SELECT
  COUNT(*) AS row_count,
  COUNTIF(order_id IS NULL) AS null_order_id,
  COUNTIF(order_date IS NULL) AS null_order_date,
  COUNTIF(revenue IS NULL) AS null_revenue,
  COUNTIF(revenue = 0) AS zero_revenue,
  COUNT(DISTINCT order_id) AS distinct_orders,
  SUM(revenue) AS total_revenue
FROM `bi-prod.reporting.sales_fact`
~~~

Nếu dùng Google Sheets, có thể tạo cột kiểm tra hoặc filter các ô trống, text không hợp lệ và giá trị lỗi trước khi kết nối.

## 9. Tạo metric đúng sau khi kiểm tra field

Kiểu dữ liệu đúng vẫn chưa bảo đảm metric đúng. Phải kiểm tra phép tổng hợp.

### 9.1. Doanh thu

Nếu mỗi dòng là một dòng hàng và Revenue là doanh thu của dòng đó:

~~~text
SUM(Revenue)
~~~

Đây là tổng doanh thu theo các dimension đang có trong chart.

### 9.2. Giá trị đơn trung bình

Không dùng AVG(Revenue) nếu bảng có nhiều dòng cho một đơn nhưng KPI cần giá trị trung bình mỗi đơn.

Định nghĩa phù hợp:

~~~text
SUM(Revenue) / COUNT_DISTINCT(Order ID)
~~~

Mẫu số phải đếm đơn duy nhất trong cùng phạm vi filter.

### 9.3. Biên lợi nhuận

Không lấy AVG(Margin Rate) theo dòng nếu muốn biên lợi nhuận tổng thể. Công thức thường dùng:

~~~text
SUM(Profit) / SUM(Revenue)
~~~

Đặt kiểu hiển thị là Percent và kiểm tra khi Revenue = 0. Nếu tính trong BigQuery, có thể dùng SAFE_DIVIDE(SUM(profit), SUM(revenue)).

### 9.4. Tổng tồn kho

Nếu Inventory Balance là số dư tại từng ngày, SUM qua nhiều ngày sẽ cộng lặp cùng hàng tồn. Cần xác định KPI là tồn cuối ngày, tồn cuối tháng hay tồn bình quân và chọn phép tính theo snapshot.

## 10. Kiểm tra schema và làm mới data source

Có hai việc khác nhau:

1. **Refresh report data:** lấy giá trị dữ liệu mới từ nguồn theo cơ chế cập nhật của connector và data freshness.
2. **Refresh fields:** cập nhật cấu trúc schema của data source khi field được thêm, xóa, đổi tên hoặc thay đổi cấu trúc.

### 10.1. Khi nào cần Refresh fields?

Thực hiện khi:

- Thêm cột mới vào Google Sheets.
- Xóa cột khỏi worksheet.
- Đổi tên cột.
- Sửa custom SQL khiến số field hoặc cấu trúc field thay đổi.
- Thay đổi schema table/view mà data source chưa nhận biết.

Trong trang Edit data source, chọn REFRESH FIELDS; nếu có thay đổi, kiểm tra danh sách rồi chọn APPLY.

### 10.2. Tác động khi Refresh fields

Refresh fields có thể thay đổi data source và các report dùng nó:

- Field mới có dữ liệu được thêm.
- Field đã xóa khỏi dataset có thể bị xóa khỏi data source.
- Field được đổi tên thường được xem là field cũ bị xóa và field mới được thêm; tên mới không tự động đổi tên field cũ.
- Thay đổi thứ tự field có thể được áp dụng vào cấu trúc nội bộ.

Refresh fields có thể gây thay đổi đáng kể cho data source và các report phụ thuộc; các thay đổi được áp dụng không có thao tác hoàn tác tự động. Do đó, không đổi tên cột nguồn tùy tiện sau khi nhiều report đã sử dụng. Trước khi Apply, kiểm tra các chart, calculated field, filter và blend đang tham chiếu field đó; nếu cần, thử trên bản sao data source/report trước.

### 10.3. Khi nào không cần Refresh fields?

Nếu chỉ thêm bản ghi mới hoặc cập nhật giá trị trong các cột hiện có, thường không cần refresh schema. Với Google Sheets connector, Looker Studio kiểm tra giá trị thay đổi và hàng mới khi query report. Với BigQuery, dữ liệu được truy vấn theo bảng/view và data freshness của data source/report.

Nếu báo cáo vẫn hiển thị dữ liệu cũ, kiểm tra data freshness, cache, khoảng thời gian chart và trạng thái cập nhật nguồn trước khi refresh fields.

## 11. Quy trình kiểm tra trước khi tạo chart

Thực hiện theo thứ tự:

1. **Kiểm tra nguồn:** đúng spreadsheet/worksheet hoặc project/dataset/table.
2. **Kiểm tra credentials:** người xem có quyền cần thiết theo chế độ credentials.
3. **Kiểm tra hàng/cột:** một hàng tiêu đề, tên field rõ, không có dòng tổng xen giữa.
4. **Kiểm tra grain:** một dòng là giao dịch, dòng hàng, khách hàng hay snapshot?
5. **Kiểm tra Type:** ID là Text, số là Number/Currency, ngày là Date/Date & Time.
6. **Kiểm tra Aggregation:** Sum, None hoặc Auto có đúng ý nghĩa không?
7. **Kiểm tra Description:** tên field và đơn vị có đủ rõ không?
8. **Kiểm tra null/zero:** đếm trường hợp thiếu hoặc không hợp lệ.
9. **Kiểm tra ngày:** min/max, timezone và Date Range Dimension.
10. **Đối soát:** tổng dòng, tổng doanh thu, số đơn duy nhất và tổng theo Region.
11. **Kiểm tra Refresh fields:** chỉ thực hiện nếu schema đã đổi.
12. **Tạo chart kiểm thử:** một table chart và một scorecard trước khi thiết kế dashboard hoàn chỉnh.

## 12. Ví dụ thực hành: cùng một dữ liệu trên Sheets và BigQuery

Nhóm BI có dữ liệu bán hàng:

| Order Line ID | Order ID | Order Date | Region | Customer ID | Revenue | Cost |
|---|---|---|---|---|---:|---:|
| L01 | O100 | 2026-01-05 | North | C01 | 100 | 70 |
| L02 | O100 | 2026-01-05 | North | C01 | 50 | 30 |
| L03 | O101 | 2026-01-06 | South | C02 | 200 | 120 |
| L04 | O102 | 2026-01-07 | North | C03 | 150 | 90 |
| L05 | O103 | 2026-01-08 | South | C01 | 100 | 60 |

Đơn vị Revenue và Cost là nghìn VND. Mỗi dòng là một dòng hàng; một Order ID có thể có nhiều dòng. Profit = Revenue − Cost.

**Yêu cầu:**

1. Chuẩn bị worksheet Google Sheets có một hàng tiêu đề và năm dòng dữ liệu.
2. Kết nối worksheet bằng Google Sheets connector.
3. Kiểm tra Order ID và Customer ID là Text; Order Date là Date; Revenue và Cost là Number/Currency.
4. Xác định Default Aggregation cho Revenue và Cost.
5. Kết nối cùng dữ liệu trong BigQuery bằng table hoặc view.
6. Nếu Order Date đang là TIMESTAMP, tạo trường ngày theo Asia/Ho_Chi_Minh khi cần báo cáo theo ngày Việt Nam.
7. Kiểm tra field panel và so sánh schema của hai nguồn.
8. Tạo bảng theo Region với SUM(Revenue), SUM(Cost) và SUM(Profit).
9. Tính số đơn bằng COUNT_DISTINCT(Order ID), không dùng COUNT(Order ID).
10. Đối soát tổng và xác định trường nào cần chuyển kiểu.

### Gợi ý tự đối chiếu

- Tổng Revenue = **600 nghìn VND**.
- Tổng Cost = **370 nghìn VND**.
- Tổng Profit = **230 nghìn VND**.
- Có **4 Order ID duy nhất**, dù có 5 dòng hàng.
- Có **3 Customer ID duy nhất**.
- North: Revenue = 300, Cost = 190, Profit = 110.
- South: Revenue = 300, Cost = 180, Profit = 120.
- Mã ID phải giữ Text; không cộng hoặc lấy trung bình mã.
- Revenue và Cost là số có thể cộng ở grain dòng hàng.
- Ngày cần là Date/Date & Time phù hợp với cách báo cáo; không để thành Text.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tên field là A, B, C | Không dùng hàng đầu làm header | Bật Use first row as headers rồi kiểm tra lại schema |
| Một số doanh thu không được cộng | Cột trộn số và text | Chuẩn hóa cột nguồn hoặc CAST trong BigQuery |
| Mã 0012 thành 12 | ID bị nhận dạng Number | Chuyển cột thành Text trước khi kết nối |
| Ngày không dùng được date range | Ngày là Text hoặc parse không thành công | Chuẩn hóa Date và kiểm tra giá trị lỗi |
| Giờ trong BigQuery không sắp xếp theo thời gian | TIME được connector chuyển thành Text | Tạo trường DATETIME trong SQL rồi định dạng phần giờ |
| Tổng doanh thu tăng bất thường | Join làm nhân bản dòng hoặc subtotal bị đưa vào nguồn | Kiểm tra grain, join và dòng tổng |
| Đếm đơn nhiều hơn thực tế | Dùng Record Count/COUNT thay vì distinct Order ID | Dùng COUNT_DISTINCT(Order ID) |
| Biên lợi nhuận sai | Cộng hoặc AVG phần trăm dòng | Tính SUM(Profit)/SUM(Revenue) |
| Không thấy cột mới | Schema data source chưa cập nhật | Refresh fields và kiểm tra thay đổi trước khi Apply |
| Report không cập nhật số liệu | Data freshness/cache hoặc query chưa chạy lại | Kiểm tra freshness và refresh report data |
| Người xem báo lỗi BigQuery permission | Dùng Viewer's credentials nhưng user thiếu IAM | Cấp BigQuery Data Viewer và Job User hoặc chọn credentials phù hợp |
| Query chạy nhưng tốn chi phí | Quét quá nhiều dữ liệu hoặc không lọc partition | Chọn field cần thiết, dùng partition/date filter, tối ưu view/query |
| Một phần chart không có dữ liệu | Field Type, filter, date range hoặc credentials sai | Kiểm tra từng lớp từ schema đến quyền và filter |

## 14. Checklist trước khi phát hành

### Nguồn và kết nối

- [ ] Đã chọn nguồn Sheets hoặc BigQuery theo quy mô và cách cập nhật.
- [ ] Đúng spreadsheet/worksheet hoặc project/dataset/table/view.
- [ ] Google Sheets có một hàng header và cấu trúc phẳng.
- [ ] BigQuery có billing project và quyền đọc/chạy query phù hợp.
- [ ] Credentials được chọn đúng với đối tượng người xem.
- [ ] Đã cân nhắc chi phí query và tần suất refresh.

### Kiểu trường và aggregation

- [ ] ID và mã phân loại được nhận là Text.
- [ ] Trường tiền và số lượng được nhận là Number/Currency.
- [ ] Trường tỷ lệ được định nghĩa là Percent với công thức đúng.
- [ ] Date/Date & Time đúng kiểu và đúng múi giờ.
- [ ] Boolean và Geo được nhận đúng nếu có sử dụng.
- [ ] Default Aggregation phù hợp; không SUM ID hoặc tỷ lệ.
- [ ] Auto aggregation được giữ nguyên hoặc thay bằng calculated field có chủ đích.
- [ ] Description và đơn vị của field rõ ràng.

### Chất lượng và nghiệm thu

- [ ] Đã xác định grain của dữ liệu.
- [ ] Đã kiểm tra null, zero, lỗi parse và giá trị bất thường.
- [ ] Đã đối soát row count, SUM và COUNT_DISTINCT.
- [ ] Đã kiểm tra ngày nhỏ nhất/lớn nhất và Date Range Dimension.
- [ ] Đã phân biệt Refresh fields với refresh report data.
- [ ] Đã kiểm tra các report phụ thuộc trước khi Apply schema changes.
- [ ] Table chart và scorecard kiểm thử khớp nguồn.

## Ghi nhớ

**Google Sheets phù hợp với bảng nghiệp vụ nhỏ, phẳng và được cập nhật trực tiếp; BigQuery phù hợp với dữ liệu lớn, nhiều bảng và cần SQL/quản trị tập trung.** Sau khi kết nối, luôn kiểm tra Type, Default Aggregation, grain và credentials. Mã định danh không phải metric; ngày không nên là text; tỷ lệ không được cộng máy móc. Refresh fields chỉ dành cho thay đổi schema, còn dữ liệu mới được cập nhật theo cơ chế query/freshness. Đối soát số dòng, tổng tiền và số đối tượng duy nhất trước khi xây dựng báo cáo BUSINESS_INTELLIGENCE.

## Tài liệu tham khảo

- [Google Cloud — Connect to Google Sheets](https://docs.cloud.google.com/data-studio/connect-to-google-sheets)
- [Google Cloud — Tutorial: Create a Google Sheets data source](https://docs.cloud.google.com/data-studio/tutorial-create-a-google-sheets-data-source)
- [Google Cloud — Connect to Google BigQuery](https://docs.cloud.google.com/data-studio/connect-to-google-bigquery)
- [Google Cloud — Tutorial: Create a BigQuery data source](https://docs.cloud.google.com/data-studio/tutorial-create-a-bigquery-data-source)
- [Google Cloud — Data types in Data Studio](https://docs.cloud.google.com/data-studio/data-types)
- [Google Cloud — Model your data](https://docs.cloud.google.com/data-studio/model-your-data)
- [Google Cloud — Dates and times](https://docs.cloud.google.com/data-studio/dates-and-times)
- [Google Cloud — Refresh data source fields](https://docs.cloud.google.com/data-studio/refresh-data-source-fields)
- [Google Cloud — Troubleshoot BigQuery connector errors and limitations](https://docs.cloud.google.com/data-studio/bigquery-connector-troubleshooting)
- [Google Cloud — BigQuery data types](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/data-types)
