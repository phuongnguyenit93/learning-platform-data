# Chẩn đoán dữ liệu cũ, trường bị đổi tên và lỗi truy cập khi bàn giao

Một báo cáo Data Studio có thể vẫn mở được nhưng hiển thị số liệu cũ, chart báo lỗi sau khi đổi tên cột hoặc người nhận bàn giao không xem được dữ liệu. Những triệu chứng này thường xuất phát từ ba lớp khác nhau: dữ liệu nguồn chưa cập nhật, cấu trúc field trong data source không còn khớp schema, hoặc danh tính/quyền truy cập đã thay đổi.

Các tài liệu Google hiện dùng tên Data Studio; Looker Studio là tên trước đây của sản phẩm báo cáo này.

Cách xử lý hiệu quả là xác định lỗi nằm ở lớp nào trước khi thay đổi kết nối. Refresh report data dùng để lấy lại kết quả truy vấn; Refresh fields dùng để đồng bộ cấu trúc field; Reconnect dùng để sửa kết nối hoặc nhận thay đổi kiểu dữ liệu/aggregation; còn credentials và quyền quyết định ai có thể đọc dữ liệu. Các thao tác này không thay thế cho nhau.

Bài này xây dựng một runbook bàn giao cho nhóm BI: xác định phạm vi lỗi, kiểm tra freshness và cache, chẩn đoán schema drift, phục hồi chart sau khi field bị đổi tên, kiểm tra quyền report và data source, chuyển giao asset owner và credential owner, rồi chạy smoke test bằng tài khoản người nhận.

Trong module **BUSINESS_INTELLIGENCE**, quy trình này giúp giữ báo cáo hoạt động sau khi thay đổi nguồn dữ liệu hoặc nhân sự, bảo đảm KPI vẫn đúng và người tiếp nhận có đủ quyền vận hành mà không mở rộng quyền dữ liệu ngoài chính sách.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt dữ liệu nguồn cũ, cache/Data freshness và lỗi kết nối.
2. Phân biệt Refresh report data, Refresh data source fields và Reconnect.
3. Chẩn đoán nguồn live, extracted data source và CSV file upload.
4. Nhận biết schema drift khi thêm, xóa, đổi tên hoặc đổi kiểu field.
5. Phục hồi chart và calculated field sau khi field bị đổi tên.
6. Hiểu field ID và lý do hai field cùng tên vẫn có thể không dùng chung filter.
7. Phân biệt report permission, data source permission và data credentials.
8. Chẩn đoán Owner's credentials, Viewer's credentials và Service Account credentials.
9. Kiểm tra OAuth, quyền dataset, chính sách Workspace và lỗi connector.
10. Chuyển giao report, data source và credential owner có kiểm soát.
11. Phân biệt embedded data source và reusable data source khi bàn giao.
12. Lập checklist smoke test và bằng chứng bàn giao.

## 1. Xác định lỗi đang xảy ra ở đâu

### 1.1. Không bắt đầu bằng thao tác Refresh

Khi nhận báo cáo lỗi, trước tiên hãy ghi lại:
- Tên report và trang có lỗi.
- Chart hoặc component bị ảnh hưởng.
- Data source được dùng bởi chart.
- Connector và dataset/bảng nguồn.
- Thời điểm dữ liệu cuối cùng được xác nhận đúng.
- Thời điểm lỗi bắt đầu.
- Người bị ảnh hưởng: một người, một nhóm hay tất cả người xem.
- Lỗi xảy ra khi mở report, khi đổi filter hay khi refresh.
- Nội dung thông báo lỗi nguyên văn.

Một thao tác Refresh fields hoặc Reconnect có thể thay đổi cấu trúc data source dùng chung và làm nhiều report khác bị ảnh hưởng. Chỉ chọn thao tác sau khi đã xác định loại lỗi.

### 1.2. Phân loại theo phạm vi

| Triệu chứng | Hướng điều tra đầu tiên |
|---|---|
| Tất cả chart trong report đều cũ | Data freshness, upstream pipeline, extract schedule |
| Chỉ một chart cũ | Data source của chart, filter, blend, cache/query riêng |
| Một người thấy dữ liệu, người khác không | Credentials, dataset permissions, report sharing |
| Tất cả người xem đều mất dữ liệu | Credential owner, kết nối nguồn, dataset hoặc connector |
| Chart báo Invalid Dimension/Metric | Field bị xóa/đổi tên, type hoặc aggregation thay đổi |
| Chart báo Chart configuration incomplete | Field mapping, calculated field, metric/dimension không tương thích |
| Report báo Missing data source | Data source bị xóa, detach hoặc chưa được thêm lại |
| Report mở được nhưng không chỉnh sửa được | Người dùng chỉ có Viewer permission |
| Một filter không tác động mọi chart | Field ID khác nhau giữa data sources |
| CSV report không có dữ liệu mới | File upload/extract chưa được cập nhật |

### 1.3. Hỏi ba câu trước khi sửa

1. Dữ liệu đã mới ở nguồn chưa?
2. Data Studio đang dùng đúng schema và đúng kết nối chưa?
3. Danh tính dùng để truy cập nguồn còn hợp lệ và có đủ quyền không?

Ba câu hỏi này tách biệt lỗi dữ liệu, lỗi cấu trúc và lỗi quyền truy cập.

## 2. Hiểu ba lớp cập nhật dữ liệu

### 2.1. Dữ liệu nguồn

Dữ liệu nguồn có thể là:
- Google Sheets.
- BigQuery.
- MySQL, PostgreSQL hoặc SQL Server.
- Google Analytics.
- Google Ads.
- Một connector đối tác.
- Extracted data source.
- CSV upload.

Nếu pipeline chưa ghi dữ liệu mới vào nguồn, Data Studio không thể hiển thị dữ liệu chưa tồn tại ở nguồn. Hãy kiểm tra bảng, sheet, file hoặc hệ thống upstream trước.

### 2.2. Data freshness và cache

Với phần lớn live data sources, Data Studio tạm lưu kết quả truy vấn trong bộ nhớ. Data freshness đặt ngưỡng thời gian để Data Studio có thể tái sử dụng kết quả đã lưu thay vì truy vấn lại nguồn.

Data freshness là chính sách cache của truy vấn. Nó không phải lịch chạy ETL, lịch đồng bộ Google Sheets hay lịch cập nhật dữ liệu trong warehouse.

Ví dụ:
- Pipeline nạp BigQuery mỗi ngày lúc 06:00.
- Data source có Data freshness 12 giờ.
- Report được mở lúc 08:00 và có thể dùng kết quả đã lưu từ truy vấn trước đó trong ngưỡng freshness.
- Khi cần dữ liệu mới, editor có thể refresh report data nếu quyền và connector cho phép.

Đặt freshness quá ngắn có thể tăng số lần truy vấn, chi phí và quota. Đặt quá dài khiến người dùng dễ hiểu nhầm rằng báo cáo không được cập nhật.

### 2.3. Extracted data source

Extracted data source là snapshot tĩnh được lưu trong Data Studio. Nó không tự truy vấn live source mỗi lần mở report.

Muốn cập nhật extract:
- Bật Auto update và đặt lịch nếu cấu hình hỗ trợ.
- Hoặc mở data source, chọn Edit Connection và chạy Save and Extract lại.
- Người thực hiện cần quyền phù hợp; thao tác Edit Connection của extract yêu cầu owner của data source.

Nếu report dùng extract mà lịch Auto update tắt hoặc lỗi, refresh report thông thường không làm snapshot tự mới lên.

### 2.4. CSV file upload

CSV upload là dữ liệu được nhập vào Data Studio. Dữ liệu không tự thay đổi chỉ vì file nguồn ở máy tính hoặc nơi lưu trữ đã được sửa.

Khi có file mới:
- Kiểm tra đúng dataset upload.
- Kiểm tra cấu trúc cột và kiểu dữ liệu.
- Thực hiện upload/append theo đúng ý định.
- Đối chiếu số dòng và kỳ dữ liệu.
- Nếu owner rời tổ chức, cần lưu ý CSV file upload data source không thể chuyển ownership như data source thông thường; người nhận phải tạo lại nguồn upload.

### 2.5. Sơ đồ các lớp cập nhật

~~~text
Upstream pipeline / Google Sheet / Database
                  |
                  v
           Underlying dataset
                  |
          +-------+--------+
          |                |
          v                v
       Live source      Extract / CSV
          |                |
          v                v
   Data freshness      Snapshot / upload
   query cache         update schedule
          |                |
          +-------+--------+
                  |
                  v
             Data Studio
                  |
                  v
                Report
             Charts / Tables
~~~

Hãy xác định report đang dùng loại data source nào trước khi quyết định refresh.

## 3. Chẩn đoán dữ liệu cũ

### 3.1. Kiểm tra dấu thời gian trong report

Data Studio hiển thị ngày giờ refresh gần nhất ở góc dưới bên trái report.

Đối chiếu:
- Thời điểm cuối cùng report refresh.
- Thời điểm dữ liệu nguồn được nạp.
- Thời điểm người dùng thay đổi filter/date range.
- Data freshness được cấu hình cho data source.

Nếu thời gian refresh trong report cũ hơn lần thay đổi view hiện tại, các chart có thể đang dùng kết quả trong memory cache.

### 3.2. Kiểm tra pipeline trước Data Studio

Mở trực tiếp nguồn dữ liệu hoặc công cụ kiểm tra upstream:
- Google Sheets: xác nhận đúng file, tab, range và dữ liệu mới.
- BigQuery: kiểm tra bảng/partition mới nhất và thời điểm job hoàn tất.
- Database: kiểm tra transaction đã commit và replica có đồng bộ không.
- Google Analytics/Ads: kiểm tra độ trễ xử lý và giới hạn cập nhật của connector.
- Community connector: kiểm tra trạng thái API và thông báo từ nhà phát triển connector.

Nếu nguồn chưa mới, xử lý pipeline hoặc độ trễ nguồn trước khi thay đổi Data Studio.

### 3.3. Kiểm tra Data freshness

Nếu nguồn đã có dữ liệu mới:
1. Mở Edit data source.
2. Xem mục Data freshness.
3. Ghi nhận ngưỡng hiện tại.
4. Kiểm tra connector có cho phép đổi ngưỡng không.
5. So sánh ngưỡng với SLA cập nhật dữ liệu.
6. Chọn mức freshness phù hợp nếu cần và được phê duyệt.

Một số connector có ngưỡng mặc định hoặc giới hạn riêng. Không giả định mọi connector đều cho phép refresh theo phút.

### 3.4. Refresh report data thủ công

Với người có quyền Editor:
1. Mở report ở chế độ View hoặc Edit.
2. Chọn More options.
3. Chọn Refresh data.
4. Chờ truy vấn hoàn tất.
5. Kiểm tra lại timestamp và chart.

Viewer chỉ có thể refresh thủ công nếu editor bật Viewer data refresh trong Report settings. Khi được bật, viewer có thể refresh một component hoặc dùng nút Refresh data được cấu hình sẵn.

Có khoảng cooldown một phút giữa các lần refresh thủ công. Nếu vừa refresh xong, thao tác lặp ngay có thể không chạy.

### 3.5. Trường hợp report nhúng

Viewer của embedded report không thể tự refresh data thủ công. Dữ liệu sẽ được cập nhật khi ngưỡng Data freshness hết hạn và hệ thống truy vấn lại theo cơ chế của data source.

Thiết lập auto refresh của report không làm thay đổi Data freshness của data source. Nếu report auto refresh nhanh hơn ngưỡng freshness, chart vẫn có thể lấy dữ liệu từ memory cache.

### 3.6. Kiểm tra blend

Nếu report dùng blended data:
- Kiểm tra từng data source trong blend.
- Kiểm tra freshness của từng nguồn.
- Kiểm tra lịch cập nhật upstream của từng nguồn.
- Kiểm tra khóa join và grain.
- Đối chiếu thời điểm dữ liệu của từng nguồn.

Data freshness của blended data source dùng ngưỡng ngắn nhất trong các nguồn thành phần. Tuy nhiên, nguồn upstream chậm vẫn có thể khiến kết quả blend không phản ánh cùng một thời điểm nghiệp vụ.

### 3.7. Kiểm tra extracted data source

Nếu dùng extract:
1. Mở trang Data Sources.
2. Chọn extracted data source.
3. Kiểm tra Auto update có bật không.
4. Kiểm tra lịch cập nhật.
5. Kiểm tra lần extract cuối.
6. Nếu cần, mở Edit Connection.
7. Chọn Save and Extract.
8. Kiểm tra lại số dòng, kỳ dữ liệu và report.

Nếu không có quyền Edit Connection, yêu cầu owner thực hiện hoặc chuyển giao ownership theo quy trình.

### 3.8. Bảng phân biệt thao tác

| Nhu cầu | Thao tác phù hợp |
|---|---|
| Lấy lại kết quả truy vấn từ nguồn hiện tại | Refresh report data |
| Nguồn đã thêm/xóa/đổi tên cột | Refresh data source fields |
| Kiểu dữ liệu hoặc aggregation thay đổi | Reconnect data source hoặc chỉnh cấu hình field |
| Đổi sang sheet/bảng/account khác | Edit Connection → Reconnect |
| Snapshot extract cũ | Save and Extract hoặc Auto update |
| CSV upload cũ | Upload dữ liệu mới theo quy trình |
| Người xem không truy cập được dữ liệu | Kiểm tra credentials và quyền nguồn |

Không dùng Refresh fields để xử lý dữ liệu cũ nếu schema không đổi.

## 4. Chẩn đoán schema drift và field bị đổi tên

### 4.1. Schema drift là gì?

Schema drift xảy ra khi cấu trúc dataset thay đổi so với cấu trúc mà data source đang lưu.

Các thay đổi phổ biến:
- Thêm cột.
- Xóa cột.
- Đổi tên cột.
- Đổi thứ tự cột.
- Đổi kiểu dữ liệu.
- Đổi aggregation hoặc logic của field.
- Đổi truy vấn SQL trả về tập cột khác.

Data Studio không tự động phát hiện mọi thay đổi schema. Data source có thể lệch với dataset cho đến khi được refresh hoặc reconnect.

### 4.2. Refresh fields xử lý những thay đổi nào?

Dùng Refresh fields khi:
- Thêm field mới.
- Xóa field.
- Đổi tên field.
- Đổi thứ tự field.

Quy trình:
1. Mở Edit data source.
2. Chọn REFRESH FIELDS ở góc dưới bên trái.
3. Xem danh sách thay đổi.
4. Kiểm tra từng field được thêm hoặc xóa.
5. Chọn APPLY khi đã hiểu tác động.
6. Mở các report phụ thuộc và sửa chart bị lỗi.

### 4.3. Điều gì xảy ra khi đổi tên field?

Data Studio xử lý field được đổi tên như hai thay đổi:
- Field cũ bị xóa.
- Field mới được thêm.

Tên mới không tự động được áp vào field cũ. Do đó:
- Chart dùng field cũ có thể báo configuration error.
- Calculated field tham chiếu field cũ có thể bị disable.
- Filter/control có thể không còn lọc được chart.
- Blend có thể mất join key hoặc dimension.
- Các report vẫn gắn với data source nhưng cần sửa component bị ảnh hưởng.

Refresh fields có thể gây thay đổi lớn và không có thao tác undo tự động. Hãy lập danh sách report phụ thuộc và có bản sao kiểm thử trước khi Apply.

### 4.4. Đổi kiểu dữ liệu hoặc aggregation

Refresh fields không phát hiện mọi thay đổi kiểu dữ liệu hoặc aggregation trong dataset.

Nếu cột đổi từ text sang date, hoặc metric đổi cách tổng hợp:
1. Kiểm tra schema nguồn.
2. Mở Edit Connection.
3. Chọn Reconnect.
4. Chọn đúng dataset/account/table.
5. Chọn RECONNECT.
6. Xem danh sách field thay đổi.
7. Chọn APPLY sau khi review.
8. Kiểm tra type, aggregation và chart.

Reconnect có thể ảnh hưởng nhiều report sử dụng data source đó.

### 4.5. Refresh fields có rủi ro gì?

Khi Apply:
- Field mới có dữ liệu được thêm.
- Field bị xóa khỏi dataset sẽ bị xóa khỏi data source.
- Field bị đổi tên được coi là xóa cũ/thêm mới.
- Chart dùng field cũ có thể báo lỗi.
- Calculated field phụ thuộc field cũ có thể bị disable.
- Các report dùng data source vẫn gắn với nguồn nhưng component cần được sửa.
- Một số field rỗng có thể không được thêm vào danh sách.

Refresh fields có thể gây thay đổi đáng kể cho data source và các report đang dùng nó. Thao tác Apply không có nút undo để khôi phục toàn bộ trạng thái trước đó; hãy kiểm kê consumer và thử trên bản sao trước khi cập nhật nguồn dùng chung.

Với reusable data source, thay đổi ảnh hưởng mọi report dùng nguồn đó. Không thực hiện refresh schema dùng chung khi chưa đánh giá toàn bộ consumer.

## 5. Khôi phục report sau khi field bị đổi tên

### 5.1. Quy trình sửa có kiểm soát

Giả sử Google Sheet đổi tên cột Net Sales thành Net Revenue.

Trước khi sửa:
1. Xác nhận sheet và tab đúng.
2. Xác nhận cột mới chứa dữ liệu tương đương.
3. Xác nhận đơn vị, kiểu dữ liệu và aggregation không đổi.
4. Tìm report và chart đang dùng Net Sales.
5. Ghi nhận calculated field, blend và filter phụ thuộc.
6. Sao chép report để thử nếu đây là report quan trọng.

Sau đó:
1. Mở data source.
2. Chọn Refresh fields.
3. Xem Net Sales bị loại và Net Revenue được thêm.
4. Chọn Apply.
5. Mở chart báo lỗi.
6. Thay field Net Sales bằng Net Revenue.
7. Sửa calculated field tham chiếu field cũ.
8. Sửa filter/control và blend nếu có.
9. Chạy đối soát.
10. Chỉ cập nhật report chính sau khi bản thử nghiệm đạt.

### 5.2. Sửa calculated field

Ví dụ calculated field cũ:

~~~text
Average Order Value =
SUM(Net Sales) / COUNT_DISTINCT(Order ID)
~~~

Sau khi field bị đổi tên:

~~~text
Average Order Value =
SUM(Net Revenue) / COUNT_DISTINCT(Order ID)
~~~

Kiểm tra:
- Field mới có cùng đơn vị tiền tệ không?
- Aggregation có còn là SUM không?
- Có filter hoặc điều kiện nào bị mất không?
- Kết quả có bằng công thức đối soát không?

Không chỉ thay tên field rồi cho rằng KPI vẫn đúng. Đổi tên có thể đi cùng thay đổi ý nghĩa hoặc grain.

### 5.3. Nếu field mới có kiểu dữ liệu khác

Ví dụ:
- Revenue trước là Number, nay được trả về Text.
- Order Date trước là Date, nay thành Text.
- Quantity trước là Integer, nay là Decimal.

Reconnect hoặc chỉnh type trong data source theo schema thực. Sau đó kiểm tra calculated field, date range, sort và aggregation.

Nếu kiểu dữ liệu không tương thích, cần sửa upstream hoặc tạo field chuẩn hóa trong nguồn trước khi sửa chart.

### 5.4. Field name và Field ID

Mỗi field trong data source có một internal Field ID. Chart và filter control dùng Field ID để nhận diện dimension/metric, không chỉ dùng tên hiển thị.

Vì vậy:
- Hai field cùng tên hiển thị nhưng Field ID khác nhau vẫn có thể không được coi là cùng field.
- Một filter control có thể không tác động chart từ data source khác nếu ID không khớp.
- Đổi display name không nhất thiết thay đổi Field ID.

### 5.5. Quản lý field ID ở cấp report

Khi cần filter control hoạt động qua nhiều data source:
1. Mở report ở chế độ Edit.
2. Chọn Resource.
3. Chọn Manage field names and IDs.
4. Chọn Add field override.
5. Chọn field cần điều chỉnh.
6. Đặt New display name hoặc New ID nếu cần.
7. Lưu report.
8. Kiểm tra tất cả chart và filter dùng field đó.

Giới hạn:
- Không thể sửa Field ID trực tiếp trong data source editor.
- Có thể override Field ID ở cấp report.
- Đổi ID đang được dùng có thể làm chart bị lỗi; phải chọn lại field trong từng chart.
- Các field dùng chung một ID cần cùng kiểu dữ liệu.

Không thay Field ID chỉ để hai field có tên giống nhau. Trước tiên xác nhận chúng cùng ý nghĩa và cùng kiểu dữ liệu.

## 6. Khi nào cần Reconnect data source?

### 6.1. Reconnect khác Refresh fields

Reconnect dùng khi:
- Kết nối nguồn bị hỏng.
- Đổi account, Google Sheet, database table hoặc dataset.
- Đổi connector.
- Sửa BigQuery custom query connection.
- Cần nhận thay đổi type hoặc aggregation mà Refresh fields không phát hiện.

Reconnect có thể giữ các tùy chỉnh data source như:
- Tên field được đổi ở data source.
- Field type được chỉnh.
- Aggregation được chỉnh.
- Description.
- Calculated fields không phụ thuộc field bị loại.

Tuy nhiên, nếu field bị xóa hoặc thay đổi, calculated field và chart phụ thuộc vẫn có thể cần sửa.

### 6.2. Các bước Reconnect

1. Mở Edit data source.
2. Chọn EDIT CONNECTION.
3. Chọn account, file, sheet, table hoặc dataset mới.
4. Chọn RECONNECT.
5. Xem các field thay đổi.
6. Kiểm tra connection và credentials.
7. Chọn APPLY.
8. Mở report sử dụng data source.
9. Kiểm tra chart, calculated fields và filters.
10. Đối soát số liệu.

### 6.3. Reconnect có thể đổi credential owner

Khi reconnect và thay đổi field hoặc dataset, người thực hiện có thể trở thành credential owner mới theo hành vi của Data Studio. Nếu data source dùng service account credentials mà người reconnect không có quyền sử dụng service account đó, credential owner có thể thay đổi.

Trước khi reconnect data source dùng chung:
- Xác nhận ai đang là credential owner.
- Xác nhận người thực hiện có quyền truy cập nguồn.
- Xác nhận credentials mới được tổ chức chấp thuận.
- Ghi lại thay đổi.
- Test bằng tài khoản người xem.

### 6.4. Kiểm thử trước khi đổi nguồn

Nếu chuyển từ Google Sheet A sang Sheet B:
- Tên cột có khớp không?
- Kiểu dữ liệu có giống không?
- Header có cùng hàng không?
- Range có bao phủ đủ dòng/cột không?
- Có cột ẩn hoặc filter làm thiếu dữ liệu không?
- Khóa join có giữ nguyên không?
- Tổng số dòng và tổng metric có khớp không?

Không reconnect một data source sản xuất sang nguồn thử nghiệm chỉ để xem report có mở được hay không.

## 7. Phân biệt Report, Data Source và Data Credentials

### 7.1. Report permission

Report permission quyết định người dùng có thể:
- Xem report.
- Tương tác filter/control.
- Chỉnh sửa report.
- Chia sẻ report.
- Xóa hoặc chuyển ownership nếu có quyền Owner.

Người dùng có Viewer role có thể xem report và tương tác control nhưng không sửa report.

### 7.2. Data source permission

Data source permission quyết định người dùng có thể:
- Xem schema.
- Dùng data source trong report.
- Chỉnh sửa field.
- Đổi connection.
- Thay credentials.
- Chia sẻ data source.

Với reusable data source, cần quyền riêng trên data source để chỉnh sửa. Với embedded data source, người có Editor permission trên report có thể xem và sửa data source nhúng trong report đó.

Chia sẻ report không tự động chia sẻ quyền chỉnh sửa reusable data source. Nếu người nhận cần quản trị nguồn dùng chung, hãy chia sẻ data source riêng với role phù hợp.

### 7.3. Data credentials

Data credentials quyết định danh tính nào được dùng để truy cập dataset:
- Owner's credentials.
- Viewer's credentials.
- Service Account credentials.

Report Viewer có quyền mở report chưa chắc đã có quyền truy cập trực tiếp dataset. Quyền asset và quyền dữ liệu là hai lớp riêng.

### 7.4. Bảng phân biệt

| Lớp | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| Report permission | Người này có mở/sửa report không? | Không thấy report hoặc không có nút Edit |
| Data source permission | Người này có sửa nguồn hoặc xem schema không? | Không thể chỉnh connection/field |
| Data credentials | Danh tính nào truy cập dataset? | No data set access, credential error |
| Source permission/IAM | Danh tính đó có quyền trên BigQuery/Sheet/database không? | Access denied từ nguồn |
| Workspace policy | Tổ chức có bật Data Studio và cho phép chia sẻ không? | Service disabled for your account |

## 8. Chẩn đoán lỗi truy cập

### 8.1. Report không mở được

Kiểm tra:
1. Link có đúng không?
2. Report còn tồn tại không?
3. Người dùng đã được chia sẻ chưa?
4. Có đúng tài khoản Google đang đăng nhập không?
5. Người dùng thuộc domain khác có bị chính sách tổ chức chặn không?
6. Data Studio có được bật cho tổ chức người nhận không?

Nếu thông báo cho biết Data Studio service bị tắt, người gửi không thể tự sửa quyền domain của người nhận. Cần administrator của tổ chức người nhận bật dịch vụ.

### 8.2. Report mở được nhưng chart không có dữ liệu

Kiểm tra:
- Data credentials của data source.
- Quyền dataset của credential owner hoặc viewer.
- Google OAuth consent.
- Quyền BigQuery dataset/table/job.
- Quyền xem Google Sheet.
- Data source có bị xóa hoặc detach không.
- Kết nối có đổi account/table không.
- Connector có lỗi hoặc quota không.

Đừng chỉ cấp Editor cho report rồi kỳ vọng lỗi truy cập nguồn tự biến mất.

### 8.3. Owner's credentials

Owner's credentials dùng credential owner của data source để truy cập dataset.

Đặc điểm:
- Người xem report không cần quyền truy cập trực tiếp dataset trong một số trường hợp.
- Report dùng quyền của credential owner để lấy dữ liệu.
- Người nhận không tự động có quyền mở dataset gốc.
- Credential owner phải duy trì quyền và thông tin xác thực hợp lệ.

Rủi ro bàn giao:
- Credential owner rời tổ chức hoặc bị xóa.
- Credential bị revoke.
- Quyền nguồn của owner bị thu hồi.
- Người nhận không thể reconnect vì không có quyền dataset.

### 8.4. Viewer's credentials

Viewer's credentials yêu cầu từng người xem có quyền và credentials riêng trên nguồn dữ liệu.

Khi report dùng chế độ này:
- Người A có quyền dataset có thể xem dữ liệu.
- Người B không có quyền dataset có thể mở report nhưng không xem được dữ liệu.
- Mỗi người có thể có trạng thái data freshness riêng.
- Khi bàn giao, phải kiểm tra quyền nguồn của người nhận.

### 8.5. Service Account credentials

Service account là danh tính không gắn với một nhân viên cụ thể.

Trong Data Studio:
- Tùy chọn này chỉ có cho BigQuery data sources.
- Tổ chức cần được quản lý bởi Google Workspace hoặc Cloud Identity.
- Service account phải được administrator thiết lập.
- Service account cần quyền phù hợp trên dataset.
- Người chỉnh sửa data source phải chọn đúng service account.

Nếu lỗi service account:
- Kiểm tra email service account.
- Kiểm tra account có tồn tại.
- Kiểm tra IAM trên BigQuery project/dataset.
- Kiểm tra cấu hình token/ủy quyền.
- Nhờ Google Workspace hoặc Cloud administrator xác minh nếu thiếu quyền quản trị.

### 8.6. OAuth bị thu hồi hoặc hết hiệu lực

Nếu người dùng từng truy cập được nhưng sau đó xuất hiện consent hoặc credential error:
1. Kiểm tra tài khoản Google đang dùng.
2. Kiểm tra OAuth consent.
3. Kiểm tra quyền truy cập connector.
4. Reconnect hoặc cấp lại consent theo quy trình.
5. Nếu tổ chức dùng Context-Aware Access, nhờ Workspace admin kiểm tra chính sách truy cập API.
6. Thử lại bằng tài khoản đại diện.

Không yêu cầu người dùng chia sẻ mật khẩu hoặc token cá nhân cho người bàn giao.

## 9. Bàn giao Ownership và Credential Owner

### 9.1. Phân biệt ba chủ thể

Một data source có thể có:
- **Asset owner:** người sở hữu report hoặc data source.
- **Credential owner:** người có credentials được dùng để truy cập dataset nếu chọn Owner's credentials.
- **Dataset owner/admin:** người quản trị dữ liệu gốc, IAM hoặc quyền nguồn.

Ba vai trò này có thể là ba người khác nhau. Chuyển asset owner không tự động đổi credential owner.

### 9.2. Embedded và reusable data source

**Embedded data source**
- Được tạo khi chỉnh sửa report.
- Nằm trong report.
- Người có Editor role trên report có thể sửa data source và connection.
- Khi copy/share report, data source nhúng được copy/chia sẻ cùng report.

**Reusable data source**
- Được tạo độc lập từ trang Data Sources.
- Có thể dùng trong nhiều report.
- Có thể chia sẻ riêng.
- Chỉ người có quyền phù hợp trên data source mới sửa được.
- Người có credential owner role là người kiểm soát credentials tương ứng.

Trước khi bàn giao, liệt kê report dùng embedded source và reusable source riêng.

### 9.3. Chuyển ownership của report/data source thông thường

Quy trình tổng quát:
1. Chia sẻ asset với người nhận mới.
2. Cấp Editor hoặc Viewer theo vai trò dự kiến.
3. Mở Share.
4. Chọn menu role của người nhận.
5. Chọn Make owner.
6. Xác nhận chuyển ownership.
7. Kiểm tra người nhận thấy asset và có thể quản lý.

Với reusable data source, mở và chia sẻ data source trực tiếp từ trang Data Sources, không chỉ mở data source bên trong report. Chọn đúng người nhận trước khi xác nhận vì ownership transfer có giới hạn và không nên xem là thao tác có thể đảo ngược.

### 9.4. Claim data source sau khi chuyển ownership

Chuyển ownership data source và claim credentials là hai bước riêng.

Khi chuyển data source ownership, credentials hiện có có thể vẫn được giữ nguyên. Điều đó không có nghĩa credential owner đã đổi sang người nhận; người nhận cần claim/reconnect để dùng credentials của mình nếu tổ chức yêu cầu. Nếu credential owner cũ bị xóa, data source dùng Owner's credentials của tài khoản đó có thể ngừng tải dữ liệu.

Người nhận cần:
1. Mở report có thông báo Ownership changed hoặc need to be fixed.
2. Mở Resource > Manage added data sources.
3. Chọn FIX IT cho data source cần claim.
4. Chọn EDIT CONNECTION.
5. Xác nhận dataset/connection.
6. Chọn RECONNECT.
7. Kiểm tra credentials mới.
8. Chạy report và xác nhận dữ liệu.

Nếu người nhận không có quyền trên dataset cũ, phải chọn nguồn mới mà họ được cấp quyền hoặc nhờ data owner cấp quyền.

### 9.5. Chuyển credential owner

Với data source dùng Owner's credentials, editor có thể cập nhật credentials và chọn Make me the owner nếu được phép.

Trước khi đổi:
- Xác nhận người nhận có quyền trên dataset.
- Kiểm tra người xem khác có phụ thuộc quyền cũ không.
- Kiểm tra lịch gửi và report dùng chung.
- Xác nhận chính sách Workspace cho phép loại credentials đó.

Thay đổi credentials có thể làm người không có quyền dataset bắt đầu thấy lỗi. Vì vậy cần thử bằng các tài khoản đại diện.

### 9.6. Data Studio Pro và Team Workspaces

Với Data Studio Pro, nội dung thuộc tổ chức thay vì một cá nhân. Team Workspaces giúp nhóm duy trì nội dung khi nhân sự đổi vai trò hoặc rời công ty.

Bàn giao nên bao gồm:
- Chuyển report vào Team Workspace phù hợp.
- Đảm bảo workspace có Manager.
- Cấp Contributor/Content manager/Manager theo nhiệm vụ.
- Kiểm tra data source và credentials.
- Không phụ thuộc một cá nhân làm chủ mọi nội dung quan trọng.

### 9.7. Trường hợp CSV upload

CSV file upload data source không thể chuyển ownership theo quy trình thông thường. Người nhận cần tạo lại data source và nạp lại dữ liệu.

Khi làm lại:
- Xác nhận file nguồn chuẩn.
- Kiểm tra header và kiểu dữ liệu.
- Kiểm tra số dòng.
- Kiểm tra filter/date range.
- Cập nhật report dùng nguồn mới.
- Đối soát KPI trước khi thay report cũ.

## 10. Bảng tra lỗi thường gặp

| Thông báo/lỗi | Nguyên nhân có thể | Bước kiểm tra |
|---|---|---|
| Missing data source | Nguồn bị xóa hoặc chưa gắn vào report | Manage added data sources, thêm đúng nguồn |
| Data source not attached | Component mất liên kết nguồn | Edit chart, chọn data source đúng |
| Data source needs to be added | Report copy hoặc nguồn chưa được kết nối | Add data source, kiểm tra credentials |
| The underlying data has changed | Schema nguồn khác data source | Refresh fields, review thay đổi |
| Database connection error | Connection hoặc credential lỗi | Edit Connection, kiểm tra nguồn và quyền |
| No data set access | Credential identity thiếu quyền nguồn | Kiểm tra Owner/Viewer credentials và IAM |
| Data set configuration error | Cấu hình nguồn không hợp lệ | Kiểm tra connector, connection, fields |
| Invalid Dimension | Field bị xóa/đổi tên hoặc không tương thích | Chọn field mới, kiểm tra type |
| Invalid Metric | Metric mất field hoặc aggregation sai | Chọn field/aggregation phù hợp |
| Chart configuration incomplete | Component thiếu hoặc field không hợp lệ | Kiểm tra dimension, metric và formula |
| Invalid combination of metrics and dimensions | Connector không hỗ trợ cặp field | Kiểm tra tương thích field của connector |
| Credential settings are incorrect | OAuth, CAA hoặc service account setup | Reconnect, kiểm tra Workspace admin |
| Service disabled for your account | Data Studio bị tắt ở Workspace | Nhờ admin bật dịch vụ |
| Ownership changed | Asset đã đổi owner nhưng source chưa claim | FIX IT, EDIT CONNECTION, RECONNECT |
| Blend join key incomplete | Field join bị xóa/đổi tên | Sửa join condition và key |
| Scheduled email chỉ có link, thiếu PDF | VPC Service Controls chặn background request | Nhờ Cloud admin kiểm tra VPC-SC và service account |

### 10.1. Lỗi chart không nhất thiết là lỗi nguồn

Nếu chỉ một chart bị lỗi nhưng chart khác cùng data source hoạt động:
- Kiểm tra chart fields.
- Kiểm tra calculated field.
- Kiểm tra metric/dimension compatibility.
- Kiểm tra filter.
- Tạo chart thử với một dimension và một metric.
- Thêm field từng bước để xác định thành phần gây lỗi.

### 10.2. Lỗi blend

Nếu chart dùng blend:
- Kiểm tra mỗi table còn data source.
- Kiểm tra join key có tồn tại.
- Kiểm tra field type hai phía.
- Kiểm tra join operator và condition.
- Kiểm tra field bị đổi tên trong từng nguồn.
- Reconnect table mất nguồn.
- Đối soát số dòng trước và sau blend.

### 10.3. Lỗi hệ thống hoặc trình duyệt

Nếu nhiều report không phản hồi hoặc xuất hiện System error:
- Refresh browser.
- Kiểm tra kết nối mạng.
- Thử browser khác.
- Tắt extension gây xung đột.
- Chờ và kiểm tra trạng thái dịch vụ.
- So sánh lỗi trên thiết bị/tài khoản khác.

Chỉ đi sâu vào cấu hình data source khi lỗi không phải sự cố tạm thời của trình duyệt hoặc dịch vụ.

## 11. Cây quyết định chẩn đoán

~~~text
Bắt đầu: Report lỗi hoặc dữ liệu cũ
                 |
                 v
       Phạm vi lỗi là gì?
         /       |        \
        /        |         \
   Tất cả     Một chart    Một người
    report      hoặc trang  không xem
      |            |           |
      v            v           v
 Kiểm tra       Kiểm tra     Report permission?
 Workspace,     component,   Credentials?
 nguồn,         field,       Dataset access?
 connector      blend        Workspace policy?
      |            |           |
      +------------+-----------+
                   |
                   v
           Nguồn có dữ liệu mới?
              /          \
            Không          Có
             |              |
             v              v
       Sửa pipeline      Schema có đổi?
       hoặc upstream       /       \
                         Có         Không
                          |           |
                          v           v
                    Refresh fields  Kiểm tra
                    hoặc Reconnect  Data freshness,
                    tùy loại đổi    cache, extract
                          |           |
                          +-----+-----+
                                |
                                v
                     Kiểm tra chart và KPI
                                |
                                v
                    Smoke test bằng người nhận
                                |
                                v
                            Bàn giao
~~~

## 12. Runbook bàn giao một report cho người mới

### 12.1. Chuẩn bị hồ sơ report

Trước khi chuyển:
- Tên report và link.
- Mục đích và người dùng.
- Report owner hiện tại.
- Data source owner.
- Credential owner.
- Connector và dataset.
- Embedded/reusable/extract/CSV.
- Data freshness.
- Last refresh.
- Lịch upstream.
- Danh sách chart và field quan trọng.
- Calculated fields và blends.
- Filter/control.
- Người liên hệ upstream.
- Quyền report, data source và dataset.

### 12.2. Kiểm tra quyền người nhận

Bằng tài khoản người nhận:
1. Mở được report.
2. Xem được các chart.
3. Tương tác được filter.
4. Xem được data source schema nếu cần.
5. Chỉnh sửa được report nếu nhiệm vụ yêu cầu.
6. Chỉnh sửa data source nếu nhiệm vụ yêu cầu.
7. Truy cập được dataset nếu dùng Viewer's credentials.
8. Chạy được refresh hoặc extract theo vai trò.

### 12.3. Kiểm tra credentials

Ghi nhận:
- Credential type.
- Credential owner.
- Dataset/project mà credentials truy cập.
- Ai có thể thay đổi credentials.
- Cách khôi phục khi owner nghỉ việc.
- Quyền và trách nhiệm của service account nếu có.

Không ghi password, token hoặc secret vào tài liệu bàn giao. Chỉ ghi tên loại credential, owner và quy trình liên hệ/quản trị.

### 12.4. Kiểm tra schema và report dependencies

Lập danh sách:
- Field đang dùng trong chart.
- Calculated fields.
- Filter controls.
- Blend keys.
- Sort và date range.
- Field IDs quan trọng.
- Chart cần sửa nếu schema thay đổi.

Nếu nguồn dùng chung nhiều report, xác định tất cả report trước khi refresh fields hoặc reconnect.

### 12.5. Smoke test

Người nhận phải:
1. Mở report.
2. Kiểm tra timestamp refresh.
3. Chạy refresh nếu được phép.
4. Chọn một khoảng ngày mẫu.
5. Chọn một Region/Category mẫu.
6. Đối soát KPI với nguồn.
7. Mở trang chi tiết.
8. Kiểm tra chart không báo lỗi.
9. Kiểm tra blend và filter.
10. Kiểm tra quyền và lịch gửi.
11. Ghi kết quả.

### 12.6. Ghi nhận bằng chứng

Mỗi lỗi hoặc thao tác cần ghi:
- Timestamp và timezone.
- Tên report/chart/data source.
- Tên connector.
- Error message nguyên văn.
- Account/role đã thử, không ghi thông tin bí mật.
- Bước tái hiện.
- Thay đổi đã thực hiện.
- Kết quả trước/sau.
- Người phê duyệt.
- Link ticket hoặc incident nếu có.

## 13. Tình huống thực hành: dữ liệu cũ và cột bị đổi tên

Một báo cáo Sales Overview sử dụng Google Sheets. Data source có các field:
- Order Date.
- Region.
- Category.
- Net Sales.
- Order ID.

Báo cáo có:
- Scorecard Net Sales.
- Line chart doanh thu theo tháng.
- Bar chart doanh thu theo Region.
- Calculated field Average Order Value.
- Filter Year và Region.

Nhóm vận hành đổi cột Net Sales thành Net Revenue. Sau đó người dùng báo:
- Scorecard có configuration error.
- Calculated field Average Order Value bị lỗi.
- Một số chart khác vẫn hiển thị.
- Dữ liệu hôm qua có vẻ chưa được cập nhật.

### 13.1. Chẩn đoán

Trước tiên xác nhận:
1. Google Sheet đã có cột Net Revenue.
2. Dữ liệu mới đã được ghi vào đúng tab và range.
3. Data source đang trỏ đúng file/tab.
4. Lỗi chart bắt đầu sau thay đổi header.
5. Report timestamp và Data freshness.

Có hai vấn đề riêng:
- Schema field đổi tên.
- Dữ liệu có thể đang được phục vụ từ cache hoặc nguồn chưa nạp xong.

### 13.2. Sửa schema

1. Sao chép report để thử.
2. Mở data source.
3. Chọn Refresh fields.
4. Xác nhận Net Sales bị loại và Net Revenue được thêm.
5. Chọn Apply.
6. Mở từng chart báo lỗi.
7. Thay Net Sales bằng Net Revenue.
8. Sửa Average Order Value.
9. Kiểm tra filter/control và blend.
10. Đối soát tổng doanh thu với Google Sheet.

### 13.3. Sửa dữ liệu cũ

1. Kiểm tra thời điểm pipeline cập nhật Sheet.
2. Kiểm tra Data freshness của source.
3. Chọn Refresh data trong report nếu cần.
4. Kiểm tra timestamp mới.
5. So sánh tổng doanh thu report với nguồn.
6. Nếu nguồn là extract, chạy lại Save and Extract.
7. Nếu nguồn CSV upload, nạp lại file mới.

Không dùng Refresh fields để cập nhật các dòng dữ liệu mới nếu schema không đổi.

## 14. Tình huống thực hành: nhân sự rời nhóm và người nhận không truy cập được

Một nhân viên tạo report và reusable data source dùng Owner's credentials để truy cập BigQuery. Nhân viên nghỉ việc; người mới được chuyển ownership report và data source nhưng chart bắt đầu báo lỗi sau khi tài khoản cũ bị xóa.

### 14.1. Xác định hai lớp ownership

Kiểm tra:
- Report owner đã được chuyển chưa?
- Data source asset owner đã được chuyển chưa?
- Credential owner còn hoạt động không?
- Người nhận có quyền BigQuery dataset không?
- Data source đã được claim/reconnect chưa?

Chuyển asset owner không tự động chuyển credential owner. Data source dùng credentials của tài khoản đã bị xóa có thể ngừng tải dữ liệu.

### 14.2. Quy trình phục hồi

1. Chia sẻ asset với người nhận.
2. Chuyển ownership theo chính sách tổ chức.
3. Người nhận mở report.
4. Chọn FIX IT cho data source có trạng thái Ownership changed.
5. Chọn EDIT CONNECTION.
6. Xác nhận project/dataset.
7. Chọn RECONNECT.
8. Kiểm tra credential type và credential owner.
9. Kiểm tra quyền BigQuery.
10. Chạy report bằng tài khoản người nhận.
11. Đối soát KPI và scheduled delivery.

Nếu tổ chức muốn dùng Viewer credentials, cấp quyền dataset cho từng người xem theo chính sách. Nếu muốn dùng service account, nhờ administrator thiết lập và cấp IAM đúng phạm vi.

### 14.3. Kiểm tra lại sau bàn giao

- Người nhận xem được report.
- Người nhận chỉnh sửa được report nếu cần.
- Data source kết nối thành công.
- Credentials hoạt động.
- BigQuery query chạy được.
- Dashboard trả số liệu đúng.
- Scheduled delivery hoạt động.
- Người nhận biết cách xử lý khi nguồn thay đổi.

## 15. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng Refresh fields để lấy dữ liệu mới | Không giải quyết cache/pipeline | Refresh report data và kiểm tra nguồn |
| Dùng Refresh data để cập nhật schema | Field mới không xuất hiện | Refresh data source fields |
| Nghĩ Data freshness là lịch ETL | Chẩn đoán sai lớp cập nhật | Kiểm tra upstream pipeline riêng |
| Không kiểm tra timestamp | Không biết report đã refresh lúc nào | Đọc thời gian refresh trong report |
| Thấy dữ liệu cũ liền reconnect | Có thể làm hỏng nguồn dùng chung | Kiểm tra freshness và pipeline trước |
| Đổi tên field rồi chỉ sửa chart | Calculated field hoặc filter vẫn lỗi | Kiểm tra toàn bộ dependencies |
| Apply Refresh fields mà không kiểm tra | Field/chart khác bị gỡ hoặc lỗi | Review danh sách thay đổi và sao lưu report |
| Nghĩ rename giữ nguyên field ID | Filter cross-source không hoạt động | Kiểm tra Field ID và override nếu phù hợp |
| Dùng chung reusable source nhưng không biết report phụ thuộc | Một thay đổi ảnh hưởng nhiều report | Lập inventory consumer trước khi sửa |
| Nhầm report permission với dataset permission | Người xem mở report nhưng không thấy dữ liệu | Kiểm tra data credentials và source IAM |
| Chuyển report owner nhưng quên credential owner | Data source ngừng tải sau khi nhân viên rời đi | Claim/reconnect và chuyển credential owner |
| Owner's credentials không có người kế nhiệm | Credential error | Chuyển credential owner hoặc chọn phương thức khác |
| Dùng Viewer credentials nhưng không cấp quyền nguồn | Chỉ một số người thấy dữ liệu | Cấp IAM/permission theo role |
| Dùng Service Account nhưng thiếu IAM | BigQuery access denied | Nhờ admin cấp quyền service account |
| Chia sẻ report nhưng không chia sẻ reusable source khi người dùng cần sửa | Người nhận không chỉnh được data source | Cấp quyền data source phù hợp |
| Nghĩ Editor trên report luôn sửa được reusable source | Không sửa được nguồn dùng chung | Cấp quyền trực tiếp trên reusable data source |
| Dùng CSV upload rồi cố chuyển ownership | Không chuyển được asset | Người nhận tạo lại nguồn upload |
| Không kiểm tra Team Workspace | Asset còn gắn với cá nhân | Chuyển nội dung Pro vào workspace tổ chức |
| Chỉ test bằng tài khoản owner | Không phát hiện lỗi người xem | Smoke test bằng tài khoản đại diện |
| Không kiểm tra extract schedule | Snapshot cũ kéo dài | Kiểm tra Auto update và Save and Extract |
| Không kiểm tra blend | Join key bị mất sau schema change | Reconnect nguồn và sửa join key |

## 16. Bài tập thực hành

Dùng tình huống Sales Overview và bàn giao nhân sự ở mục 13–14.

**Câu 1.** Phân biệt Refresh report data, Refresh fields và Reconnect.

**Câu 2.** Vì sao Data freshness không thể thay thế việc kiểm tra upstream pipeline?

**Câu 3.** Một report có BigQuery freshness 12 giờ. Nguồn vừa nạp dữ liệu mới sau 30 phút. Hãy nêu các bước kiểm tra trước khi kết luận report bị lỗi.

**Câu 4.** Data source dùng Extract data. Vì sao Refresh report data chưa chắc cập nhật snapshot?

**Câu 5.** Khi đổi tên Net Sales thành Net Revenue, Refresh fields xử lý field cũ và field mới thế nào?

**Câu 6.** Vì sao chart và calculated field có thể bị lỗi sau khi refresh fields?

**Câu 7.** Khi nào cần Reconnect thay vì Refresh fields?

**Câu 8.** Phân biệt embedded data source và reusable data source khi bàn giao.

**Câu 9.** Report viewer mở được report nhưng chart báo No data set access. Cần kiểm tra những lớp quyền nào?

**Câu 10.** So sánh Owner's credentials và Viewer's credentials.

**Câu 11.** Service Account credentials của Data Studio có giới hạn nào?

**Câu 12.** Vì sao chuyển asset owner không tự động chuyển credential owner?

**Câu 13.** Nêu quy trình claim data source sau khi ownership changed.

**Câu 14.** Vì sao CSV upload data source cần được tạo lại bởi người nhận?

**Câu 15.** Một filter không tác động chart từ data source khác dù hai field cùng tên. Hãy giải thích vai trò Field ID.

**Câu 16.** Lập checklist smoke test cho người nhận report sau khi bàn giao.

### Gợi ý tự đối chiếu

1. Refresh report data lấy lại kết quả query; Refresh fields đồng bộ schema; Reconnect sửa connection hoặc nhận thay đổi dataset/type/aggregation.
2. Cache chỉ quyết định khi nào Data Studio truy vấn lại nguồn; nếu pipeline chưa nạp dữ liệu, nguồn vẫn cũ.
3. Kiểm tra bảng/partition, thời điểm load, timestamp report, Data freshness, refresh thủ công và quyền truy cập nguồn.
4. Extract là snapshot tĩnh; cần Auto update hoặc Save and Extract.
5. Field cũ được coi là xóa, field mới được thêm; không tự áp tên mới vào field cũ.
6. Chart và calculated field đang tham chiếu field cũ hoặc ID cũ.
7. Khi field type/aggregation đổi, đổi dataset/account/table/connector hoặc connection hỏng.
8. Embedded source nằm trong report và report editor có thể sửa; reusable source dùng nhiều report và cần quyền riêng trên data source.
9. Report sharing, data source permission, data credentials, source IAM và Workspace policy.
10. Owner's credentials dùng quyền của credential owner; Viewer's credentials yêu cầu từng người xem có quyền nguồn riêng.
11. Chỉ cho BigQuery data sources trong tổ chức Google Workspace/Cloud Identity được quản lý và service account do admin thiết lập.
12. Asset owner và credential owner là hai vai trò riêng; credentials không tự thay theo ownership transfer.
13. FIX IT → Manage added data sources → EDIT CONNECTION → RECONNECT → kiểm tra credentials và quyền dataset.
14. CSV file upload data source không hỗ trợ transfer ownership thông thường; người nhận phải tạo lại.
15. Filter control dựa trên Field ID, không chỉ display name; cần kiểm tra/override ID ở report level và sửa chart nếu đổi ID đang dùng.
16. Kiểm tra quyền, data source, timestamp, filter, KPI, chart, extract/refresh, scheduled delivery và xác nhận bằng tài khoản người nhận.

### Checklist nghiệm thu bàn giao Data Studio

- [ ] Report owner và người nhận đã được xác định.
- [ ] Data source owner đã được xác định.
- [ ] Credential owner đã được xác định riêng.
- [ ] Connector, dataset, project, sheet/tab và range đã được ghi.
- [ ] Đã phân loại live, reusable, embedded, extract hoặc CSV upload.
- [ ] Đã ghi Data freshness và lịch upstream.
- [ ] Đã kiểm tra timestamp refresh.
- [ ] Đã xác định người có quyền Refresh report data.
- [ ] Đã xác định owner có quyền Refresh fields/Reconnect.
- [ ] Đã lập danh sách field, calculated field, filter và blend.
- [ ] Đã ghi field ID quan trọng nếu report dùng nhiều data source.
- [ ] Đã kiểm tra schema hiện tại khớp data source.
- [ ] Đã kiểm tra quyền Viewer/Editor/Owner trên report.
- [ ] Đã kiểm tra quyền trên reusable data source.
- [ ] Đã xác nhận data credentials type.
- [ ] Đã xác nhận credential owner còn hoạt động.
- [ ] Đã kiểm tra quyền dataset/Google Sheet/database.
- [ ] Đã chuyển ownership hoặc Team Workspace phù hợp.
- [ ] Data source ownership transfer đã được claim/reconnect nếu cần.
- [ ] CSV upload đã được tạo lại nếu cần.
- [ ] Đã test bằng tài khoản người nhận.
- [ ] KPI và tổng dữ liệu khớp nguồn.
- [ ] Chart, filter, calculated field và blend không lỗi.
- [ ] Extract Auto update hoặc lịch cập nhật đã được xác nhận.
- [ ] Scheduled delivery và alert quan trọng hoạt động.
- [ ] Có người hỗ trợ khi connector hoặc pipeline lỗi.
- [ ] Có ghi timestamp, kết quả và ticket/bằng chứng bàn giao.

## 17. Tài liệu tham khảo chính thức

- [Google Cloud — Troubleshoot errors in Data Studio](https://docs.cloud.google.com/data-studio/troubleshooting-guide): lỗi truy cập, kết nối, chart, blend, quota và hướng cô lập lỗi.
- [Google Cloud — Manage data freshness](https://docs.cloud.google.com/data-studio/manage-data-freshness): cache, freshness threshold, refresh thủ công, extract và thời gian refresh.
- [Google Cloud — Refresh data source fields](https://docs.cloud.google.com/data-studio/refresh-data-source-fields): đồng bộ schema, tác động của field rename và field type changes.
- [Google Cloud — Edit the data source connection](https://docs.cloud.google.com/data-studio/edit-the-data-source-connection): reconnect, thay nguồn và tác động tới report.
- [Google Cloud — Data credentials](https://docs.cloud.google.com/data-studio/data-credentials-article): Owner's, Viewer's và Service Account credentials; credential owner và cách cập nhật credentials.
- [Google Cloud — Roles and permissions](https://docs.cloud.google.com/data-studio/roles-and-permissions): Viewer, Editor, Owner và quyền data source.
- [Google Cloud — Transfer ownership](https://docs.cloud.google.com/data-studio/transfer-ownership): chuyển report/data source và giới hạn ownership.
- [Google Cloud — Complete data source ownership transfer](https://docs.cloud.google.com/data-studio/complete-data-source-ownership-transfer): claim data source và reconnect credentials sau khi chuyển.
- [Google Cloud — Extract data for faster performance](https://docs.cloud.google.com/data-studio/extract-data-for-faster-performance): snapshot, Auto update và Save and Extract.
- [Google Cloud — Edit a data source](https://docs.cloud.google.com/data-studio/edit-a-data-source-article): embedded/reusable data source, Field ID và quyền chỉnh sửa.
- [Google Cloud — Filter across data sources](https://docs.cloud.google.com/data-studio/use-controls-across-data-sources): override field ID để filter hoạt động qua nhiều data source.

**Ghi nhớ:** Dữ liệu cũ, schema lệch và lỗi truy cập là ba vấn đề khác nhau. Refresh report data cập nhật kết quả truy vấn; Refresh fields đồng bộ schema; Reconnect sửa connection hoặc nhận thay đổi kiểu dữ liệu/aggregation. Khi bàn giao, phải kiểm tra riêng report owner, data source owner, credential owner và quyền dataset. Hãy thử report bằng tài khoản người nhận và đối soát KPI trước khi xác nhận bàn giao hoàn tất.
