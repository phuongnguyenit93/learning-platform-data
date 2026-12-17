# Phân biệt nguồn dùng lại với nguồn nhúng trong báo cáo

## Mục tiêu bài học

Looker Studio (tên trước đây là Google Data Studio) cho phép một báo cáo kết nối với nhiều nguồn dữ liệu. Khi thêm nguồn, người tạo cần chọn phạm vi quản lý phù hợp: nguồn dùng lại (reusable data source) hay nguồn nhúng trong báo cáo (embedded data source).

Cả hai loại đều có thể dùng connector như BigQuery, Google Sheets, Google Analytics 4 hoặc connector đối tác. Khác biệt chính nằm ở nơi quản lý cấu hình, phạm vi tái sử dụng, quyền chia sẻ và tác động khi chỉnh sửa. Chọn sai phạm vi có thể khiến nhiều báo cáo dùng các định nghĩa khác nhau, hoặc một thay đổi trường dữ liệu làm hỏng nhiều báo cáo cùng lúc.

Bài học này hướng dẫn **phân biệt nguồn dùng lại với nguồn nhúng trong báo cáo**. Bạn sẽ tạo từng loại nguồn, so sánh phạm vi sử dụng, quản lý credentials và data freshness, hiểu ảnh hưởng của việc sao chép báo cáo, kết hợp nhiều nguồn bằng data blending và chuyển một nguồn nhúng thành nguồn dùng lại theo quy trình có kiểm tra.

Sau bài học, bạn có thể:

- Giải thích reusable data source và embedded data source trong Looker Studio.
- Chọn loại nguồn theo phạm vi sử dụng và yêu cầu quản trị.
- Tạo nguồn dùng lại từ trang chủ Looker Studio.
- Tạo nguồn nhúng trực tiếp trong một báo cáo.
- Phân biệt cấu hình nguồn, field và calculated field ở cấp data source với calculated field ở cấp chart.
- Hiểu tác động của thay đổi schema đối với các báo cáo đang dùng nguồn.
- Phân biệt quyền truy cập báo cáo, quyền chỉnh sửa data source và credentials kết nối.
- Chọn Owner's credentials hoặc Viewer's credentials theo chính sách dữ liệu.
- Cấu hình data freshness và giải thích giới hạn của cache.
- Kết hợp nguồn doanh thu với nguồn mục tiêu bằng data blending.
- Kiểm soát grain và tránh nhân bản số liệu khi blend.
- Chuyển nguồn nhúng thành nguồn dùng lại mà không làm sai biểu đồ.
- Xây dựng quy trình đặt tên, sở hữu, review và bảo trì data source.

Bài thuộc chương **Data Studio (Looker Studio)** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Nhóm kinh doanh có ba báo cáo: Sales Overview, Regional Performance và Monthly Management Review. Cả ba cần dùng cùng một nguồn doanh thu từ BigQuery. Riêng Sales Overview còn cần một bảng mục tiêu theo khu vực được quản lý trong Google Sheets. Nguồn doanh thu phù hợp để dùng lại; bảng mục tiêu có thể được nhúng nếu chỉ phục vụ báo cáo Sales Overview.

## 1. Hai loại data source trong Looker Studio

### 1.1. Reusable data source — nguồn dùng lại

Reusable data source được tạo và quản lý độc lập với một báo cáo cụ thể. Sau khi tạo, người dùng có quyền phù hợp có thể thêm nguồn này vào nhiều báo cáo.

Ví dụ, một nguồn BigQuery tên DS_Sales_Production kết nối tới view doanh thu chuẩn. Sales Overview, Regional Performance và Monthly Management Review đều dùng nguồn đó.

Nguồn dùng lại phù hợp khi:

- Nhiều báo cáo cần cùng một cấu trúc dữ liệu.
- Tên trường, kiểu dữ liệu và định nghĩa chỉ số cần nhất quán.
- Một nhóm quản trị muốn kiểm soát kết nối và credentials tập trung.
- Thay đổi schema cần được review trước khi ảnh hưởng nhiều báo cáo.
- Có owner chịu trách nhiệm bảo trì nguồn.

### 1.2. Embedded data source — nguồn nhúng

Embedded data source được tạo trong phạm vi một báo cáo. Nguồn thuộc cấu hình của báo cáo đó và thường được quản lý cùng nội dung báo cáo.

Ví dụ, Sales Overview dùng một Google Sheet riêng chứa mục tiêu tháng do nhóm kinh doanh cập nhật. Nếu bảng mục tiêu chỉ phục vụ báo cáo này, nguồn nhúng có thể giúp giữ cấu hình tại đúng nơi sử dụng.

Nguồn nhúng phù hợp khi:

- Nguồn chỉ phục vụ một báo cáo.
- Cấu trúc hoặc calculated field chỉ có ý nghĩa trong báo cáo đó.
- Báo cáo là nguyên mẫu hoặc phân tích tạm thời.
- Người tạo muốn giới hạn phạm vi tác động của việc chỉnh sửa nguồn.
- Chưa có nhu cầu chuẩn hóa nguồn thành tài sản dùng chung.

### 1.3. Khác biệt cốt lõi

Reusable và embedded đều là data source của Looker Studio. Chúng có thể dùng cùng connector và cùng bảng dữ liệu. Khác biệt nằm ở **phạm vi quản lý và tái sử dụng**, không phải ở việc một loại có dữ liệu mới hơn hoặc truy vấn nhanh hơn loại còn lại.

Không mặc định reusable luôn nhanh hơn embedded. Hiệu năng phụ thuộc connector, truy vấn, kích thước dữ liệu, cache, cấu hình biểu đồ và cách báo cáo sử dụng nguồn.

## 2. Bảng so sánh reusable và embedded

| Tiêu chí | Reusable data source | Embedded data source |
|---|---|---|
| Nơi tạo phổ biến | Trang chủ Looker Studio hoặc khu vực quản lý data sources | Bên trong một report |
| Phạm vi sử dụng | Có thể thêm vào nhiều report | Gắn với report chứa nguồn |
| Quản lý | Quản lý như tài sản riêng | Quản lý cùng report |
| Sửa schema/cấu hình | Có thể ảnh hưởng mọi report đang dùng nguồn | Thường chỉ ảnh hưởng report đó |
| Chia sẻ | Có thể chia sẻ quyền với data source riêng | Quyền thường đi cùng phạm vi report |
| Tính nhất quán | Thuận lợi cho chuẩn hóa trường và metric | Linh hoạt cho trường hợp riêng |
| Bảo trì | Có owner và vòng đời nguồn riêng | Owner report thường quản lý nguồn |
| Sao chép report | Bản sao có thể tiếp tục tham chiếu nguồn dùng lại hiện có; cần xác minh quyền và kết nối | Cấu hình nguồn nhúng thường đi theo bản sao report; cần xác minh credentials |
| Trường hợp phù hợp | KPI chuẩn, nguồn dùng trong nhiều báo cáo | Nguồn tạm thời hoặc chỉ dùng một report |

Hành vi cụ thể khi sao chép, chuyển quyền hoặc chia sẻ có thể thay đổi theo loại connector và phiên bản giao diện. Luôn kiểm tra nguồn và credentials trong bản sao trước khi phát hành.

## 3. Hiểu các lớp cấu hình của data source

### 3.1. Connector và connection

Connector xác định cách Looker Studio truy cập dữ liệu, ví dụ BigQuery, Google Sheets, Google Analytics 4 hoặc connector đối tác.

Connection xác định tài nguyên cụ thể, ví dụ:

- Google Cloud project.
- BigQuery dataset và table/view.
- Google Spreadsheet và worksheet.
- GA4 property.
- Tài khoản hoặc không gian dữ liệu của connector bên thứ ba.

Reusable hay embedded không thay thế connector. Cả hai loại nguồn đều cần connector và cấu hình kết nối hợp lệ.

### 3.2. Schema và fields

Data source có danh sách field được nhận diện từ nguồn:

- Dimension: ngày, khu vực, sản phẩm, trạng thái.
- Metric: doanh thu, số lượng, chi phí.
- Field type: text, number, date, boolean hoặc kiểu phù hợp.
- Default aggregation: Sum, Average, Count hoặc None.
- Field name và mô tả.

Nếu schema nguồn đổi, data source có thể cần refresh fields hoặc cập nhật cấu hình. Các biểu đồ dùng field bị xóa hoặc đổi kiểu có thể lỗi.

### 3.3. Calculated fields

Calculated field có thể được tạo ở cấp data source hoặc cấp chart tùy chức năng và loại connector.

- Field ở cấp data source có thể được tái sử dụng trong các chart sử dụng nguồn đó. Với reusable source, field có thể phục vụ nhiều report đang dùng nguồn.
- Field ở cấp chart chỉ phục vụ chart nơi field được tạo.
- Một số loại blend hoặc connector có giới hạn riêng về field và công thức.

Không nhầm calculated field trong data source với một cột vật lý đã được thêm vào warehouse.

### 3.4. Credentials và data freshness

Data source còn có các thiết lập như credentials và data freshness. Đây là thuộc tính vận hành và bảo mật của kết nối. Chúng không phải đặc điểm làm reusable nhanh hơn embedded.

## 4. Tạo reusable data source

### 4.1. Chuẩn bị nguồn

Ví dụ nguồn doanh thu BigQuery có view analytics.vw_sales_daily.

| Field | Kiểu | Ý nghĩa |
|---|---|---|
| order_date | Date | Ngày ghi nhận đơn |
| region | Text | Khu vực |
| channel | Text | Kênh bán |
| net_revenue | Number | Doanh thu thuần |
| order_count | Number | Số đơn đã tổng hợp |

View đã được chuẩn hóa ở warehouse. Mỗi dòng đại diện cho một ngày, khu vực và kênh.

Trước khi kết nối, xác nhận owner của view, grain, timezone, currency, quy tắc refund và quyền truy cập BigQuery.

### 4.2. Tạo nguồn từ trang chủ

Quy trình khái quát:

1. Mở trang chủ Looker Studio.
2. Chọn Create hoặc nút tạo mới.
3. Chọn Data Source.
4. Chọn connector BigQuery.
5. Chọn Google Cloud project, dataset và view vw_sales_daily.
6. Xác nhận kết nối và quyền truy cập.
7. Kiểm tra field name, type và default aggregation.
8. Cấu hình credentials theo chính sách.
9. Chọn data freshness phù hợp với SLA.
10. Đặt tên nguồn, ví dụ DS_Sales_Production.
11. Lưu data source.
12. Tạo report mới hoặc thêm nguồn đã lưu vào các report hiện có.

Tên menu có thể thay đổi theo phiên bản giao diện và quyền tài khoản. Nguyên tắc nhận biết là data source được tạo như một tài sản riêng, không chỉ nằm bên trong một report.

### 4.3. Kiểm tra sau khi tạo

- Mở data source ở chế độ chỉnh sửa.
- Xác nhận đúng project, dataset và view.
- Xác nhận số field và kiểu dữ liệu.
- Kiểm tra aggregation của net_revenue là Sum.
- Kiểm tra order_date được nhận dạng là Date.
- Chạy một report thử với net_revenue theo region.
- Đối chiếu kết quả với BigQuery.
- Ghi owner và mục đích sử dụng.

### 4.4. Thêm nguồn dùng lại vào report

Trong report:

1. Mở report cần dùng nguồn.
2. Chọn Add data.
3. Chọn tab hoặc danh sách data sources đã tạo.
4. Chọn DS_Sales_Production.
5. Thêm nguồn vào report.
6. Tạo chart và xác nhận field picker hiển thị đúng fields.

Người dùng cần quyền phù hợp để sử dụng data source. Quyền xem report và quyền chỉnh sửa data source là hai phạm vi cần kiểm tra riêng.

## 5. Tạo embedded data source

### 5.1. Tạo trực tiếp trong report

Ví dụ Sales Overview cần bảng mục tiêu từ Google Sheets:

| Month | Region | Target Revenue |
|---|---|---:|
| 2026-01 | North | 3,0 |
| 2026-01 | South | 2,8 |
| 2026-01 | East | 1,6 |

Quy trình khái quát:

1. Mở report Sales Overview.
2. Chọn Add data.
3. Chọn connector Google Sheets.
4. Chọn Spreadsheet và worksheet mục tiêu.
5. Xác nhận header và kiểu dữ liệu.
6. Kiểm tra Month, Region và Target Revenue.
7. Cấu hình credentials và data freshness.
8. Chọn Add to report.
9. Đổi tên nguồn theo quy ước, ví dụ EMB_SalesOverview_Targets.
10. Tạo chart hoặc blend sử dụng nguồn này.

Nguồn được tạo trong report sẽ được quản lý ở phạm vi report đó. Tên và vị trí một số lệnh có thể khác theo phiên bản Looker Studio.

### 5.2. Khi nào bảng mục tiêu nên là embedded?

Nếu bảng mục tiêu chỉ phục vụ Sales Overview và đang trong giai đoạn thử nghiệm, embedded source giúp giữ cấu hình cùng báo cáo. Nhóm có thể thay đổi cách phân loại hoặc field riêng mà không ảnh hưởng các report khác.

Nếu nhiều báo cáo quản trị đều cần cùng bảng mục tiêu, nên cân nhắc chuyển thành reusable source hoặc đưa dữ liệu mục tiêu vào warehouse để quản lý tập trung.

### 5.3. Kiểm tra nguồn nhúng

- Report có kết nối đúng Spreadsheet không?
- Worksheet có đúng tên và đúng header không?
- Dữ liệu Month có được nhận dạng đúng kiểu không?
- Region có cùng cách viết với nguồn doanh thu không?
- Target Revenue có bị nhận dạng thành text không?
- Người xem report có thể truy cập dữ liệu theo credentials đã chọn không?
- Data freshness có phù hợp với lịch cập nhật Sheet không?

## 6. Phạm vi calculated field và thay đổi schema

### 6.1. Field ở cấp reusable data source

Nếu tạo calculated field Revenue per Order trong reusable source bằng công thức:

~~~text
net_revenue / order_count
~~~

Các report dùng nguồn đó có thể chọn field này. Khi công thức được sửa, các report dùng nguồn có thể nhận định nghĩa mới khi truy vấn lại.

Điều này thuận tiện cho chuẩn hóa nhưng cũng tạo phạm vi ảnh hưởng rộng. Cần review trước khi sửa công thức dùng chung.

### 6.2. Field ở cấp embedded data source

Nếu tạo calculated field trong embedded source của Sales Overview, field đó chỉ thuộc nguồn nhúng trong report. Regional Performance dùng một nguồn khác sẽ không tự có field đó.

Cách làm này phù hợp với phân tích riêng nhưng dễ tạo logic trùng lặp nếu nhiều report tự tạo cùng một chỉ tiêu.

### 6.3. Field ở cấp chart

Một field được tạo trực tiếp trong chart chỉ dùng trong chart đó. Nó phù hợp với phép tính trình bày đơn giản, ví dụ tỷ lệ target attainment của một biểu đồ cụ thể.

Không đưa logic KPI quan trọng vào nhiều chart riêng lẻ nếu cần cùng một định nghĩa ở cấp báo cáo.

### 6.4. Refresh fields sau khi schema thay đổi

Khi BigQuery view hoặc Google Sheet đổi schema:

1. Xác định field nào được thêm, xóa hoặc đổi kiểu.
2. Mở data source cần cập nhật.
3. Dùng chức năng refresh/update fields nếu connector hỗ trợ.
4. Kiểm tra field mapping và aggregation.
5. Mở các report phụ thuộc.
6. Kiểm tra chart, filter, calculated field và blend.
7. Đối soát dữ liệu trước khi phát hành.

Không xóa hoặc đổi tên field dùng chung khi chưa rà soát các report downstream.

## 7. Quyền truy cập và credentials

### 7.1. Ba lớp quyền cần phân biệt

- **Report permission:** ai được xem hoặc chỉnh sửa báo cáo.
- **Data source permission:** ai được dùng hoặc chỉnh sửa cấu hình nguồn dùng lại.
- **Underlying data permission:** tài khoản kết nối có quyền đọc bảng dữ liệu thực tế hay không.

Một người có quyền chỉnh sửa report không mặc nhiên có quyền chỉnh sửa reusable data source hoặc quyền truy cập trực tiếp vào database.

### 7.2. Owner's credentials

Khi dùng Owner's credentials, truy vấn được thực hiện bằng quyền truy cập của chủ sở hữu credentials theo cơ chế connector.

Người xem report có thể xem dữ liệu được trả về mà không cần có cùng quyền trực tiếp trên nguồn gốc, tùy cấu hình và chính sách sản phẩm.

Chỉ dùng cách này khi chủ sở hữu và tổ chức chấp nhận phạm vi dữ liệu mà người xem report có thể nhìn thấy. Không chia sẻ report chứa dữ liệu nhạy cảm nếu chưa kiểm tra quyền lọc và chính sách truy cập.

### 7.3. Viewer's credentials

Khi dùng Viewer's credentials, người xem cần xác thực và có quyền truy cập nguồn dữ liệu bằng tài khoản của mình.

Cách này phù hợp khi quyền truy cập dữ liệu phải được thực thi theo từng người dùng. Người xem có thể gặp lỗi nếu chưa được cấp quyền hoặc chưa xác thực connector.

### 7.4. Service account credentials

Một số connector và cấu hình tổ chức hỗ trợ service account credentials. Khi có lựa chọn này, cần quản lý service account, quyền tối thiểu, rotation và owner theo chính sách bảo mật.

Không phải connector nào cũng hỗ trợ loại credentials này. Kiểm tra khả năng thực tế của connector trước khi thiết kế.

### 7.5. Quyền report và quyền nguồn dùng lại

Khi chia sẻ report có reusable source:

- Xác nhận người nhận có quyền sử dụng nguồn.
- Xác nhận credentials phù hợp.
- Xác nhận người nhận không cần quyền chỉnh sửa nguồn nếu chỉ xem report.
- Kiểm tra report với tài khoản viewer thực tế.

Khi chia sẻ embedded source, quyền và credentials thường được quản lý cùng report; vẫn phải kiểm tra quyền trên nguồn gốc và cơ chế credentials.

## 8. Data freshness và cache

### 8.1. Data freshness là gì?

Looker Studio có thể lưu cache kết quả truy vấn để giảm số lần gọi connector và tăng tốc hiển thị. Data freshness xác định khoảng thời gian kết quả có thể được tái sử dụng trước khi cần truy vấn nguồn lại, theo connector và cấu hình hỗ trợ.

Data freshness không có nghĩa dữ liệu nguồn tự động được nạp. Nếu Google Sheet hoặc BigQuery chưa có batch mới, truy vấn mới cũng không thể hiển thị dữ liệu chưa tồn tại.

### 8.2. Cấu hình freshness

Trong data source settings, chọn mức freshness phù hợp với connector và SLA. Ví dụ:

- Báo cáo điều hành cần cập nhật thường xuyên.
- Báo cáo quản trị tháng có thể chấp nhận khoảng cache dài hơn.
- Bảng mục tiêu Google Sheets có thể được cập nhật thủ công mỗi ngày.

Các mức lựa chọn cụ thể tùy connector. Không giả định mọi connector đều hỗ trợ cùng khoảng thời gian.

### 8.3. Reusable và embedded không quyết định độ mới

Cùng một connector và cùng freshness setting có thể có hành vi cache tương tự dù nguồn được dùng lại hay nhúng. Phạm vi quản lý nguồn không đồng nghĩa với tần suất dữ liệu mới.

Với reusable source, thay đổi freshness ở nguồn dùng chung có thể ảnh hưởng các report dùng nguồn đó. Với embedded source, thay đổi thường chỉ ảnh hưởng report sở hữu nguồn.

### 8.4. Hiển thị timestamp

Nên hiển thị mốc dữ liệu có ý nghĩa:

- Nguồn dữ liệu cập nhật đến thời điểm nào.
- Batch warehouse hoàn tất lúc nào.
- Google Sheet được cập nhật lúc nào.
- Dashboard được truy vấn lúc nào, nếu có thể đo.

Không ghi Real-time nếu dữ liệu được cache hoặc cập nhật theo batch.

## 9. Data blending giữa reusable và embedded source

### 9.1. Tình huống

Sales Overview dùng:

- Reusable source DS_Sales_Production từ BigQuery.
- Embedded source EMB_SalesOverview_Targets từ Google Sheets.

Cả hai có thể được dùng trong một data blend của report. Việc hai nguồn thuộc hai phạm vi quản lý khác nhau không ngăn cản việc kết hợp, nếu connector và cấu hình hỗ trợ.

### 9.2. Xác định grain trước khi blend

Nguồn doanh thu ví dụ có grain:

Month × Region × Channel

Nguồn mục tiêu có grain:

Month × Region

Nếu blend theo Month và Region, doanh thu có thể có nhiều dòng Channel cho một cặp Month × Region. Cần tổng hợp doanh thu về Month × Region trước khi so sánh với target hoặc bảo đảm blend xử lý aggregation đúng.

Nếu join trực tiếp một target row với nhiều channel rows, Target Revenue có thể bị lặp khi tổng hợp.

### 9.3. Thiết lập blend

Quy trình khái quát:

1. Tạo chart hoặc blend trong Sales Overview.
2. Chọn BigQuery source và Google Sheets source.
3. Chọn Month và Region làm join keys.
4. Chọn Net Revenue từ nguồn doanh thu.
5. Chọn Target Revenue từ nguồn mục tiêu.
6. Xác nhận join condition và cách tổng hợp.
7. Tạo calculated field Target Attainment.
8. Kiểm tra từng Region/Month với bảng nguồn.

Công thức ví dụ:

~~~text
SUM(Net Revenue) / SUM(Target Revenue)
~~~

Cú pháp và aggregation khả dụng có thể khác tùy vị trí tạo field và blend. Nếu field được tạo sau blend, dùng đúng tên field được giao diện hiển thị.

### 9.4. Đối soát ví dụ

Giả sử doanh thu và target tháng 01/2026:

| Region | Net Revenue | Target Revenue | Attainment |
|---|---:|---:|---:|
| North | 3,30 | 3,00 | 110,00% |
| South | 2,65 | 2,80 | 94,64% |
| East | 1,50 | 1,60 | 93,75% |
| **Tổng** | **7,45** | **7,40** | **100,68%** |

Tỷ lệ tổng phải tính từ tổng doanh thu chia tổng target, không lấy trung bình ba tỷ lệ vùng.

### 9.5. Khi blend gây sai số

Kiểm tra:

- Join key có cùng kiểu và format không?
- Month có cùng timezone và grain không?
- Region có tên chuẩn không?
- Có duplicate Month × Region trong bảng target không?
- Có nhiều channel ở nguồn doanh thu không?
- Target có bị nhân lặp khi blend không?
- Null key hoặc unmatched row được xử lý thế nào?

Data blending không tự sửa grain sai. Hãy chuẩn hóa và tổng hợp dữ liệu trước khi blend.

## 10. Sao chép báo cáo và quản lý phụ thuộc

### 10.1. Khi sao chép report

Khi sao chép report có embedded source, cấu hình nguồn nhúng thường được sao chép cùng report. Tuy nhiên, người sao chép vẫn cần xác nhận quyền và credentials với connector.

Khi report dùng reusable source, bản sao có thể tiếp tục tham chiếu nguồn dùng lại hiện có thay vì tạo bản sao độc lập. Hành vi cụ thể phụ thuộc thao tác copy và lựa chọn trong giao diện.

Sau khi copy:

1. Mở bản sao bằng tài khoản dự kiến sử dụng.
2. Kiểm tra từng data source.
3. Xác nhận connector và tài nguyên nguồn.
4. Kiểm tra credentials.
5. Kiểm tra chart, calculated field và blend.
6. Đối soát một vài KPI với report gốc.

### 10.2. Khi xóa hoặc chuyển quyền

Trước khi xóa reusable source, tìm các report đang phụ thuộc. Nếu nguồn bị xóa hoặc quyền bị thu hồi, report có thể không truy vấn được.

Khi chuyển owner:

- Chọn owner mới có quyền nguồn.
- Xác nhận credentials không phụ thuộc tài khoản cũ.
- Kiểm tra quyền chia sẻ data source.
- Kiểm tra report và schedule.
- Xác nhận người nhận chịu trách nhiệm vận hành.

Không giả định chuyển quyền report tự động chuyển quyền truy cập underlying data.

## 11. Chuyển embedded source thành reusable source

### 11.1. Khi nào cần chuyển?

Một embedded source ban đầu phục vụ một report có thể trở thành nguồn dùng chung khi:

- Nhiều report bắt đầu cần cùng schema.
- Calculated fields đã được chuẩn hóa.
- Cần một owner quản trị.
- Cần kiểm soát credentials và freshness tập trung.
- Có yêu cầu audit và review thay đổi.

### 11.2. Quy trình chuyển đổi

1. Kiểm kê report đang dùng embedded source.
2. Ghi lại connector, project/file, fields và field types.
3. Ghi calculated fields, default aggregation, credentials và freshness.
4. Xác định owner và quyền truy cập.
5. Tạo reusable source mới từ cùng tài nguyên.
6. Đồng bộ field definitions và calculated fields cần dùng chung.
7. Mở bản sao thử nghiệm của report.
8. Dùng chức năng thay thế data source nếu giao diện hỗ trợ, hoặc thêm reusable source rồi ánh xạ lại chart.
9. Kiểm tra chart, filter, controls, blend và calculated fields.
10. Đối soát số liệu với report cũ.
11. Chỉ thay report production sau khi kiểm thử và review.
12. Ghi lại phụ thuộc và thông báo owner.

### 11.3. Rủi ro khi thay nguồn

- Field name khác nhau.
- Field type thay đổi.
- Default aggregation khác.
- Calculated field ở cấp report không được chuyển tự động.
- Filter và chart mapping bị mất.
- Blend dùng field ID hoặc cấu hình khác.
- Credentials của nguồn mới không tương đương.
- Data freshness thay đổi.

Không xóa embedded source cũ trước khi xác nhận report mới hoạt động đúng.

## 12. Quy ước quản trị data source

### 12.1. Đặt tên

Dùng tên thể hiện hệ thống, domain và môi trường:

| Loại | Ví dụ |
|---|---|
| Reusable | RS_BI_Sales_Production |
| Reusable | RS_BI_Marketing_Production |
| Embedded | EMB_SalesOverview_Targets |
| Embedded | EMB_Prototype_CampaignTest |

Tên cần nhất quán với quy ước tổ chức. Tránh các tên không rõ nghĩa như Data Source 1 hoặc Final Copy.

### 12.2. Metadata nên ghi

- Business owner.
- Technical owner.
- Connector.
- Project/dataset/file.
- Grain.
- Refresh/freshness expectation.
- Credentials mode.
- Các KPI chính.
- Các report phụ thuộc.
- Ngày review gần nhất.
- Kênh hỗ trợ hoặc người xử lý lỗi.

### 12.3. Review thay đổi nguồn dùng chung

Trước khi sửa reusable source:

1. Xác định report downstream.
2. Kiểm tra field bị đổi hoặc xóa.
3. Kiểm tra calculated fields phụ thuộc.
4. Kiểm tra credentials và freshness.
5. Thử thay đổi trên report kiểm thử.
6. Đối soát KPI.
7. Review và thông báo trước khi phát hành.

Một thay đổi field dùng chung có thể ảnh hưởng nhiều report dù chỉ sửa ở một nơi.

## 13. Lỗi thường gặp và cách khắc phục

### 13.1. Dùng embedded source cho nhiều report cần cùng KPI

Mỗi report tự định nghĩa field và filter riêng nên kết quả dễ lệch. Chuyển logic chuẩn sang reusable source hoặc warehouse.

### 13.2. Dùng reusable source cho dữ liệu thử nghiệm riêng

Một thay đổi thử nghiệm có thể ảnh hưởng nhiều report. Giữ thử nghiệm trong embedded source hoặc môi trường riêng cho đến khi được duyệt.

### 13.3. Nhầm report permission với data source permission

Người dùng có thể xem report nhưng không có quyền chỉnh sửa reusable source. Kiểm tra đúng loại quyền và credentials.

### 13.4. Dùng Owner's credentials mà không rà soát dữ liệu

Người xem có thể nhận dữ liệu được truy vấn bằng quyền của owner. Xác nhận phạm vi dữ liệu, filter và chính sách chia sẻ trước khi công bố.

### 13.5. Data freshness quá dài

Dashboard có thể hiển thị cache cũ lâu hơn SLA. Chọn freshness theo nhu cầu và khả năng connector, đồng thời hiển thị watermark nếu cần.

### 13.6. Nghĩ nguồn reusable tự động làm mới dữ liệu

Reusable chỉ mô tả phạm vi quản lý và tái sử dụng. Nó không tự nạp dữ liệu vào BigQuery hoặc Google Sheets.

### 13.7. Blend hai nguồn khác grain

Target bị nhân lên khi ghép với nhiều channel hoặc dòng chi tiết. Tổng hợp về cùng grain và kiểm tra join key trước khi blend.

### 13.8. Thay nguồn nhưng không kiểm tra calculated field

Một số công thức có thể không được ánh xạ đúng khi thay source. Mở từng chart, kiểm tra field và đối soát kết quả.

### 13.9. Xóa nguồn dùng lại khi chưa kiểm tra phụ thuộc

Report khác có thể mất kết nối. Kiểm kê downstream dependencies và chuyển nguồn trước khi xóa.

## 14. Quy trình lựa chọn và vận hành

1. **Xác định phạm vi:** một report hay nhiều report?
2. **Xác định owner:** ai chịu trách nhiệm schema, credentials và freshness?
3. **Chuẩn hóa dữ liệu:** grain, field type, aggregation và KPI.
4. **Chọn reusable:** nếu nhiều report cần cùng logic và cần quản trị tập trung.
5. **Chọn embedded:** nếu nguồn chỉ phục vụ một report hoặc một thử nghiệm.
6. **Cấu hình credentials:** owner, viewer hoặc service account nếu connector hỗ trợ.
7. **Cấu hình freshness:** theo SLA và khả năng nguồn.
8. **Tạo calculated fields:** đặt ở cấp data source nếu cần dùng lại; đặt ở chart nếu chỉ phục vụ chart.
9. **Blend khi cần:** xác nhận join keys và grain.
10. **Kiểm thử:** đối soát KPI và kiểm tra bằng quyền viewer.
11. **Chia sẻ:** cấp đúng quyền report và data source.
12. **Bảo trì:** theo dõi schema, credentials, freshness và report dependencies.

## 15. Bài tập thực hành

Dùng tình huống ba báo cáo Sales Overview, Regional Performance và Monthly Management Review cùng cần nguồn doanh thu BigQuery; riêng Sales Overview cần thêm bảng mục tiêu từ Google Sheets.

### Bài 1 — Chọn loại nguồn

Chọn reusable hay embedded cho:

1. BigQuery view doanh thu được ba báo cáo sử dụng.
2. Google Sheet mục tiêu chỉ dùng trong Sales Overview.
3. Google Sheet thử nghiệm chỉ dùng trong một prototype.
4. Bảng KPI chuẩn cần được quản trị và cập nhật cho nhiều báo cáo.

Giải thích lý do.

### Bài 2 — Tạo reusable source

Viết các bước tạo DS_Sales_Production từ BigQuery view analytics.vw_sales_daily. Nêu các field và cấu hình cần kiểm tra.

### Bài 3 — Tạo embedded source

Viết các bước thêm Google Sheet mục tiêu vào Sales Overview và giải thích vì sao nguồn có thể được giữ ở phạm vi report.

### Bài 4 — Phạm vi calculated field

Một field Revenue per Order được tạo ở cấp reusable data source. Nó có thể được dùng ở đâu? Nếu field chỉ được tạo trong chart thì phạm vi thay đổi thế nào?

### Bài 5 — Credentials

So sánh Owner's credentials và Viewer's credentials. Nêu tình huống phù hợp và rủi ro khi chia sẻ report có dữ liệu nhạy cảm.

### Bài 6 — Data freshness

BigQuery batch hoàn tất lúc 07:00 nhưng dashboard vẫn hiển thị dữ liệu đến 06:30. Liệt kê các bước điều tra từ nguồn, cache freshness đến reload report.

### Bài 7 — Blend và grain

Nguồn doanh thu có grain Month × Region × Channel; bảng target có grain Month × Region. Nêu cách tránh nhân bản Target Revenue khi blend.

### Bài 8 — Chuyển nguồn

Lập checklist chuyển embedded source đang dùng trong một report thành reusable source. Bao gồm field mapping, calculated field, credentials, freshness, chart, blend và đối soát.

## 16. Gợi ý tự đối chiếu

### Bài 1

1. BigQuery doanh thu: reusable vì ba report cần cùng cấu trúc và định nghĩa.
2. Bảng mục tiêu: embedded nếu chỉ phục vụ Sales Overview; reusable nếu nhiều report cùng cần.
3. Prototype: embedded để giới hạn phạm vi thử nghiệm.
4. KPI chuẩn: reusable source hoặc tầng semantic/warehouse dùng chung, có owner và quy trình review.

### Bài 2

Các bước:

- Tạo Data Source từ trang chủ.
- Chọn BigQuery connector.
- Chọn project, dataset và view.
- Xác nhận order_date là Date, region/channel là Text, net_revenue là Number.
- Xác nhận aggregation của net_revenue là Sum.
- Chọn credentials và freshness theo chính sách.
- Đặt tên RS_BI_Sales_Production hoặc tên quy ước của nhóm.
- Tạo report thử và đối soát với BigQuery.

### Bài 3

Mở Sales Overview, Add data, chọn Google Sheets, chọn đúng Spreadsheet và worksheet, kiểm tra Month/Region/Target Revenue, cấu hình credentials/freshness rồi Add to report. Nguồn được tạo trong phạm vi report nên phù hợp với bảng mục tiêu chỉ dùng tại đây.

### Bài 4

Calculated field ở cấp reusable data source có thể được dùng trong các chart/report sử dụng nguồn đó, tùy quyền và hỗ trợ của connector. Field ở cấp chart chỉ phục vụ chart nơi nó được tạo.

### Bài 5

Owner's credentials dùng quyền của owner để truy vấn nguồn; cần rà soát dữ liệu mà người xem report có thể nhìn thấy. Viewer's credentials yêu cầu từng người xem xác thực và có quyền nguồn; phù hợp khi quyền dữ liệu phải theo từng người dùng nhưng có thể gây lỗi nếu người xem thiếu quyền.

### Bài 6

1. Xác nhận BigQuery đã có batch mới.
2. Kiểm tra data freshness setting và cache.
3. Chạy lại truy vấn hoặc dùng tùy chọn refresh phù hợp.
4. Xác nhận report dùng đúng data source.
5. Reload report và kiểm tra filter/date range.
6. Đối chiếu timestamp và kết quả với nguồn.
7. Ghi nhận connector hoặc quota nếu refresh không thành công.

### Bài 7

Tổng hợp doanh thu về Month × Region trước khi blend hoặc đảm bảo chart/aggregation giữ đúng grain. Kiểm tra bảng target có đúng một dòng cho mỗi Month × Region, join trên cả hai khóa, rồi đối chiếu tổng target trước và sau blend.

### Bài 8

Checklist:

- [ ] Xác định connector và tài nguyên nguồn.
- [ ] Ghi grain, field name và field type.
- [ ] Kiểm kê chart, filter và control đang dùng nguồn.
- [ ] Ghi calculated fields ở cấp data source và chart.
- [ ] Tạo reusable source với owner rõ ràng.
- [ ] Cấu hình credentials và freshness.
- [ ] Thay hoặc ánh xạ nguồn trong report thử nghiệm.
- [ ] Kiểm tra chart, blend và calculated fields.
- [ ] Kiểm tra quyền bằng tài khoản viewer.
- [ ] Đối soát KPI với report cũ và nguồn gốc.
- [ ] Review trước khi thay report production.
- [ ] Ghi lại report dependencies và owner bảo trì.

## Ghi nhớ để áp dụng

Reusable data source là tài sản dữ liệu được quản lý độc lập và có thể được nhiều report sử dụng. Embedded data source nằm trong phạm vi một report và phù hợp với dữ liệu hoặc cấu hình riêng của report đó. Hai loại nguồn không tự quyết định độ mới hay hiệu năng; connector, credentials, cache freshness và cách thiết kế báo cáo mới quyết định các yếu tố đó.

Dùng reusable cho dữ liệu chuẩn cần dùng lại, có owner và được review tập trung. Dùng embedded cho nguồn riêng, prototype hoặc bảng phụ chỉ phục vụ một report. Khi blend, phải đưa các nguồn về grain tương thích và kiểm tra join key để tránh nhân bản số liệu. Trước khi chia sẻ hoặc chuyển nguồn, kiểm tra quyền report, quyền data source, credentials, field mapping và các report phụ thuộc.

Trước khi phát hành, hãy xác nhận: **nguồn có cần dùng ở nhiều report không? ai sở hữu schema và credentials? field và aggregation có thống nhất không? data freshness đáp ứng SLA không? blend có cùng grain không? người xem có đúng quyền dữ liệu không? các report downstream đã được kiểm tra chưa?**
