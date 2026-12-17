# Dùng Performance Recording để tìm truy vấn và thao tác hiển thị chậm

## Mục tiêu bài học

Một dashboard Tableau có thể mở chậm vì truy vấn dữ liệu mất nhiều thời gian, vì Tableau phải tính toán bố cục của nhiều worksheet, hoặc vì cả hai phần đều tốn thời gian. Nếu chỉ đo thời gian từ lúc nhấp mở dashboard đến khi trang xuất hiện, người phát triển khó biết nên tối ưu database, workbook hay cách thiết kế dashboard.

Performance Recording của Tableau ghi lại các sự kiện trong quá trình người dùng tương tác với workbook. Bản ghi giúp quan sát thời gian thực thi truy vấn, biên dịch truy vấn, kết nối nguồn, tính toán bố cục và một số công việc khác. Người phát triển có thể dùng timeline và chi tiết event để xác định worksheet hoặc thao tác cần điều tra.

Bài học này hướng dẫn **dùng Performance Recording để tìm truy vấn và thao tác hiển thị chậm**. Bạn sẽ chuẩn bị kịch bản đo, bắt đầu và dừng recording, đọc timeline, phân biệt thời gian truy vấn với thời gian hiển thị, thử nghiệm từng worksheet, kiểm tra lại sau tối ưu và chuẩn bị bằng chứng để bàn giao dashboard.

Sau bài học, bạn có thể:

- Giải thích Performance Recording ghi nhận những gì và giới hạn của nó.
- Bắt đầu và dừng một phiên ghi nhận trong Tableau Desktop.
- Đọc timeline, event và chi tiết theo worksheet.
- Phân biệt query execution, query compilation, connection và layout/rendering.
- Xác định dashboard chậm do nguồn dữ liệu hay do cách trình bày.
- Tái hiện một thao tác chậm bằng kịch bản có filter và trạng thái rõ ràng.
- Đối chiếu event query với log hoặc công cụ giám sát của database.
- Kiểm tra mark count, filter, label, tooltip, map và cấu trúc container khi layout chậm.
- Đo trước/sau trong cùng điều kiện và tránh kết luận từ một lần chạy.
- Ghi lại phát hiện, thay đổi, giới hạn và tiêu chí nghiệm thu khi bàn giao.

Bài thuộc chương **Bàn giao dashboard Tableau** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Dashboard Sales Overview có bốn worksheet: Sales by Month, Sales by Product, Sales Detail và KPI Summary. Người dùng phản ánh dashboard tải lâu khi mở, và thao tác chọn Region đôi lúc phản hồi chậm. Các thời gian trong bài là dữ liệu giả lập để minh họa cách đọc recording, không phải benchmark của Tableau.

## 1. Performance Recording giải quyết vấn đề gì?

### 1.1. Từ cảm nhận chậm đến bằng chứng

Một lời phản ánh như “dashboard chậm” chưa đủ để quyết định cách sửa. Có thể có nhiều nguyên nhân:

- Database xử lý truy vấn lâu.
- Tableau cần thời gian biên dịch hoặc chuẩn bị truy vấn.
- Kết nối nguồn dữ liệu mất thời gian.
- Dashboard phải tính toán bố cục cho nhiều worksheet.
- View có quá nhiều mark, label hoặc thành phần hiển thị.
- Nhiều worksheet cùng tải và tạo workload đồng thời.
- Nguồn dữ liệu, mạng hoặc môi trường chạy đang quá tải.

Performance Recording ghi lại chuỗi hoạt động để người phát triển nhìn thấy phần nào chiếm thời gian trong kịch bản đã thực hiện.

### 1.2. Công cụ ghi nhận, không tự tối ưu

Performance Recording giúp tìm điểm cần điều tra. Nó không tự:

- Tạo index cho SQL Server.
- Viết lại truy vấn SQL.
- Đơn giản hóa calculated field.
- Giảm số mark trong view.
- Sửa quan hệ dữ liệu hoặc join.
- Tăng tài nguyên Tableau Server.
- Sửa cấu hình mạng hoặc Bridge.

Sau khi tìm được event đáng chú ý, cần dùng công cụ phù hợp ở lớp tiếp theo: database query log, execution plan, Tableau workbook, Tableau Server monitoring hoặc kiểm tra mạng.

### 1.3. Phạm vi của bài học

Quy trình chính được thực hiện trong Tableau Desktop. Performance Recording trên Desktop hữu ích để tái hiện workbook và phân tích cấu trúc truy vấn/hiển thị.

Hiệu năng khi publish lên Tableau Server hoặc Tableau Cloud có thể khác do server resources, concurrency, caching, extract refresh, Bridge, mạng và trình duyệt. Không dùng một bản ghi Desktop để cam kết thời gian đáp ứng production.

## 2. Hiểu các nhóm event trong Performance Recording

Tên event và cách trình bày có thể khác theo phiên bản Tableau, connector và loại nguồn. Các nhóm thường gặp gồm:

| Nhóm event | Ý nghĩa khái quát | Hướng điều tra |
|---|---|---|
| Query execution / Executing Query | Thời gian thực thi truy vấn gửi đến nguồn hoặc engine dữ liệu | SQL, query plan, index, lượng dữ liệu, tải nguồn |
| Compiling query / Compiling Query | Thời gian Tableau chuẩn bị hoặc biên dịch truy vấn | Độ phức tạp workbook, biểu thức, cấu trúc query |
| Connecting to data source | Thời gian thiết lập kết nối hoặc phiên làm việc với nguồn | DNS, network, authentication, connection setup |
| Computing layout / Layout computations | Thời gian tính toán bố cục view/dashboard | Mark count, worksheet, label, container, dashboard layout |
| Rendering-related events | Công việc liên quan đến dựng và hiển thị nội dung, nếu phiên bản ghi riêng | Độ phức tạp visual, trình duyệt, custom view |
| Extract generation | Thời gian tạo hoặc làm mới extract | Query refresh, kích thước extract, nguồn và lịch refresh |
| Data blending / Geocoding | Các công việc bổ sung khi workbook sử dụng tính năng tương ứng | Nguồn kết hợp, địa lý và dữ liệu vị trí |

### 2.1. Query execution

Query execution là nhóm quan trọng khi nghi ngờ nguồn dữ liệu phản hồi chậm. Một event kéo dài có thể cho thấy truy vấn mất nhiều thời gian, nhưng chưa tự xác định lý do là thiếu index, join nặng, blocking hay tải máy chủ.

Nếu recording có phần chi tiết query, dùng nó để xác định worksheet và truy vấn liên quan. Với SQL Server hoặc database khác, cần đối chiếu query với log, query history hoặc execution plan phía nguồn.

### 2.2. Query compilation

Compilation là thời gian Tableau chuẩn bị truy vấn trước khi thực thi. Nếu compilation cao, hãy xem xét độ phức tạp của workbook, số trường tính toán, cấu trúc truy vấn và connector.

Không gộp compilation vào thời gian database thực thi. Database có thể chưa bắt đầu chạy truy vấn trong phần thời gian Tableau đang chuẩn bị câu lệnh.

### 2.3. Connection

Connection event phản ánh thời gian thiết lập hoặc sử dụng kết nối tới nguồn trong kịch bản ghi nhận. Nếu phần này cao, kiểm tra DNS, mạng, xác thực, driver, connection pooling và trạng thái nguồn.

Một lần kết nối đầu tiên có thể khác các lần truy vấn tiếp theo do session hoặc connection đã được thiết lập. Cần đo nhiều lần và ghi rõ trạng thái môi trường.

### 2.4. Layout và rendering

Layout computations phản ánh công việc Tableau cần làm để bố trí các thành phần của view hoặc dashboard. Đây là nhóm đáng chú ý khi truy vấn đã nhanh nhưng dashboard vẫn hiển thị chậm.

Các yếu tố thường làm tăng công việc hiển thị:

- Nhiều worksheet trên một dashboard.
- Quá nhiều mark hoặc category.
- Nhiều label và tooltip.
- Nhiều legend, filter card và quick filter.
- Container lồng nhau phức tạp.
- Bản đồ có nhiều điểm hoặc lớp địa lý.
- Dashboard dùng nhiều đối tượng ảnh, web page hoặc extension.
- Worksheet phải tính nhiều thành phần hiển thị trước khi hoàn tất.

Tên event hiển thị có thể là Computing Layout hoặc một nhãn tương tự. Không giả định mọi phiên bản đều có một event tên Rendering riêng.

### 2.5. Extract generation

Extract generation xuất hiện khi workbook tạo hoặc refresh extract. Nếu mục tiêu là đo tương tác người dùng trên dashboard đã có extract, hãy tách riêng lần tạo/refresh extract khỏi lần mở dashboard.

Một refresh extract lâu có thể do truy vấn nguồn hoặc lượng dữ liệu lớn, nhưng không đồng nghĩa thao tác mở dashboard cũng chậm vì cùng nguyên nhân.

## 3. Chuẩn bị workbook và kịch bản đo

### 3.1. Chọn đúng workbook và trang

Dùng workbook gần với tình huống người dùng phản ánh. Ghi lại:

- Tên workbook và phiên bản.
- Tên dashboard.
- Các worksheet được đặt trên dashboard.
- Nguồn dữ liệu Live hay Extract.
- Server/database hoặc published data source.
- Filter mặc định.
- Các action, parameter và tooltip liên quan.

Không đo một worksheet đơn lẻ rồi kết luận toàn dashboard đã được tối ưu.

### 3.2. Tạo kịch bản có thể lặp lại

Ví dụ kịch bản A — mở dashboard:

1. Mở workbook.
2. Chọn dashboard Sales Overview.
3. Giữ Year = 2026.
4. Giữ Region = All.
5. Chờ dashboard ổn định.
6. Ghi thời gian và event.

Ví dụ kịch bản B — lọc Region:

1. Mở dashboard ở cùng trạng thái ban đầu.
2. Chọn Region = South.
3. Chờ tất cả worksheet phản hồi.
4. Ghi các event phát sinh.
5. Chọn Region = North và đo lại nếu cần.

### 3.3. Ghi trạng thái filter

Một phép đo không thể so sánh nếu baseline dùng All Regions nhưng lần sau chỉ chọn South. Ghi rõ:

- Date range.
- Region.
- Category.
- Parameter.
- Filter cấp data source, worksheet và dashboard.
- Trạng thái drill-down.
- Lựa chọn mark hoặc highlight.
- Workbook version và extract timestamp.

### 3.4. Chuẩn bị môi trường

Cố gắng giữ giống nhau:

- Máy tính và phiên bản Tableau Desktop.
- Workbook và dữ liệu.
- Kết nối mạng.
- Trạng thái database.
- Trạng thái cache nếu có thể kiểm soát.
- Các ứng dụng khác đang chạy trên máy.
- Thời điểm tải nguồn và batch ETL.

Nếu nguồn đang chạy batch hoặc chịu tải cao bất thường, ghi chú để không quy nhầm nguyên nhân.

## 4. Bắt đầu và dừng Performance Recording trong Tableau Desktop

### 4.1. Bắt đầu ghi

Trong Tableau Desktop:

1. Mở workbook cần phân tích.
2. Mở menu Help.
3. Chọn Settings and Performance.
4. Chọn Start Performance Recording.
5. Thực hiện đúng kịch bản đã chuẩn bị.
6. Chờ các event hoàn tất và dashboard ổn định.

Tên menu có thể thay đổi nhẹ theo phiên bản. Nếu không thấy mục này, kiểm tra phiên bản Desktop và tài liệu trợ giúp tương ứng.

### 4.2. Dừng ghi

Khi đã hoàn thành kịch bản:

1. Mở Help.
2. Chọn Settings and Performance.
3. Chọn Stop Performance Recording.
4. Tableau mở một workbook kết quả chứa dữ liệu ghi nhận.
5. Lưu workbook recording nếu cần chia sẻ hoặc so sánh.

Không để phiên recording chạy quá lâu với nhiều thao tác không liên quan. Bản ghi càng rõ kịch bản thì càng dễ gắn event với hành động người dùng.

### 4.3. Ghi từng kịch bản riêng

Nên tạo recording riêng cho:

- Mở dashboard.
- Chọn một giá trị slicer/filter.
- Drill-down.
- Mở tooltip hoặc detail view.
- Refresh extract nếu cần điều tra refresh.

Không gộp nhiều kịch bản vào một recording dài nếu không có ghi chú thời điểm. Khi đó khó xác định event nào phát sinh từ thao tác nào.

## 5. Đọc workbook Performance Recording

### 5.1. Timeline

Workbook recording thường có timeline để biểu diễn các event theo thời gian. Dùng timeline để nhận biết:

- Event nào kéo dài.
- Event nào xảy ra liên tiếp.
- Event nào chồng lấn.
- Thao tác nào tạo nhiều event.
- Worksheet hoặc datasource nào liên quan.

Không cộng tất cả duration của event để suy ra thời gian chờ của người dùng. Một số event có thể chồng lấn hoặc được xử lý theo cơ chế khác nhau; timeline giúp hiểu thứ tự và mối quan hệ của chúng.

### 5.2. Xem chi tiết event

Chọn event đáng chú ý và xem các trường thông tin có sẵn, có thể gồm:

- Event type.
- Start time.
- Duration.
- Worksheet hoặc view liên quan.
- Data source.
- Query text hoặc thông tin truy vấn nếu được ghi.
- Thông tin bổ sung tùy event và phiên bản.

Ghi lại event theo worksheet thay vì chỉ ghi tổng thời gian. Một dashboard có thể có một worksheet truy vấn chậm và một worksheet layout chậm; hai nguyên nhân cần hai hướng xử lý khác nhau.

### 5.3. Xác định event bất thường

Một event đáng chú ý khi:

- Chiếm phần lớn thời gian trong cùng một kịch bản.
- Lặp lại ở nhiều lần đo.
- Xuất hiện ở thao tác người dùng quan trọng.
- Gắn với worksheet có giá trị nghiệp vụ cao.
- Tăng rõ rệt so với baseline trước đó.

Không dùng một ngưỡng milliseconds chung cho mọi dashboard. SLA phụ thuộc mục đích báo cáo và kỳ vọng người dùng.

## 6. Phân biệt truy vấn chậm và hiển thị chậm

### 6.1. Ví dụ kết quả giả lập

Giả sử recording cho dashboard Sales Overview cho thấy:

| Worksheet | Query execution | Compilation | Layout-related | Nhận xét |
|---|---:|---:|---:|---|
| Sales by Month | 1.200 ms | 80 ms | 250 ms | Truy vấn tương đối chậm |
| Sales by Product | 5.800 ms | 120 ms | 400 ms | Truy vấn chi phối |
| Sales Detail | 1.100 ms | 70 ms | 4.900 ms | Layout/hiển thị chi phối |
| KPI Summary | 300 ms | 40 ms | 180 ms | Chưa phải ưu tiên |

Các số liệu là giả định để thực hành.

### 6.2. Sales by Product: ưu tiên truy vấn

Query execution là phần lớn thời gian. Hướng điều tra:

- Xem query text nếu recording cung cấp.
- Xác định bảng và phép join.
- Kiểm tra filter có được đẩy xuống nguồn không.
- Kiểm tra execution plan.
- Kiểm tra index, statistics và blocking.
- Kiểm tra lượng dòng nguồn cần đọc.
- Xem worksheet có yêu cầu quá nhiều dimension không.

### 6.3. Sales Detail: ưu tiên hiển thị

Query execution chỉ khoảng 1,1 giây nhưng layout-related lên tới 4,9 giây. Hướng điều tra:

- Số mark và số dòng đang hiển thị.
- Số cột và nhãn dữ liệu.
- Tooltip và dashboard actions.
- Conditional formatting hoặc custom shapes.
- Container và bố cục dashboard.
- Có thể chuyển chi tiết sang một trang drill-through hay không.

Tối ưu SQL có thể không giải quyết được nút thắt layout của worksheet này.

### 6.4. Khi cả hai cùng chậm

Nếu query execution và layout đều cao:

1. Giảm dữ liệu truy vấn nếu có thể.
2. Đo lại query.
3. Sau khi query nhanh hơn, đo layout lần nữa.
4. Tối ưu mark count và thành phần hiển thị.
5. Kiểm tra tổng thời gian người dùng chờ.

Tối ưu từng lớp một giúp xác định tác động thực sự của mỗi thay đổi.

## 7. Điều tra query execution chậm

### 7.1. Xác định worksheet và datasource

Từ event, xác định worksheet nào tạo truy vấn và datasource nào được sử dụng. Nếu dashboard có nhiều nguồn, không gộp chúng thành một lỗi chung.

### 7.2. Kiểm tra query text

Nếu event có thông tin truy vấn:

- Sao chép hoặc lưu nội dung theo chính sách bảo mật.
- Xác định bảng, view, join và điều kiện WHERE.
- Kiểm tra cột được truy xuất.
- Kiểm tra phép tổng hợp và group by.
- Đối chiếu với truy vấn được ghi trong database logs.

Query text Tableau ghi nhận có thể là truy vấn được gửi tới connector hoặc dạng truy vấn ở lớp Tableau. Tùy connector, nó không nhất thiết là câu SQL cuối cùng database thực thi.

### 7.3. Dùng công cụ phía database

Với SQL Server hoặc database tương ứng, DBA có thể dùng:

- Query Store hoặc query history.
- Actual execution plan.
- Index và statistics.
- Wait statistics.
- CPU, memory và I/O.
- Blocking/locking.
- Số kết nối và workload đồng thời.

Đối chiếu theo thời điểm, database, người dùng kỹ thuật và query signature. Không chạy lại query nặng trên production tùy tiện nếu chưa được phép.

### 7.4. Kiểm tra cấu trúc workbook

Query có thể nặng do workbook yêu cầu nhiều chiều hoặc nhiều phép tính:

- Nhiều dimension trong view.
- Join hoặc relationship tạo cardinality lớn.
- Calculated field phức tạp.
- Filter không được pushdown như mong muốn.
- Data blending.
- Custom SQL khó tối ưu.
- Nhiều worksheet truy vấn cùng lúc.

Đánh giá lại grain của view và chỉ giữ trường cần thiết cho câu hỏi kinh doanh.

### 7.5. Kiểm tra Live và Extract

Nếu workbook dùng Live, mỗi tương tác có thể tạo truy vấn đến nguồn. Nếu dùng Extract, truy vấn tương tác chủ yếu chạy trên extract; nhưng refresh extract vẫn cần truy vấn nguồn.

Không chuyển Live sang Extract chỉ để làm event biến mất mà chưa đánh giá freshness SLA, dung lượng, lịch refresh và bảo mật bản sao dữ liệu.

## 8. Điều tra layout và thao tác hiển thị chậm

### 8.1. Kiểm tra mark count

Một view có hàng chục nghìn mark có thể khó hiển thị và tương tác. Hãy thử:

- Tổng hợp theo tháng thay vì từng ngày hoặc từng giao dịch.
- Dùng Top N khi câu hỏi chỉ cần nhóm lớn nhất.
- Đưa dữ liệu chi tiết sang sheet riêng.
- Dùng filter để giới hạn phạm vi có ý nghĩa.
- Dùng drill-through để mở chi tiết khi người dùng cần.

Không cắt dữ liệu chỉ để tăng tốc nếu người dùng cần đầy đủ phạm vi; hãy thiết kế mức tổng hợp phù hợp với quyết định.

### 8.2. Giảm nhãn và định dạng không cần thiết

Kiểm tra:

- Data labels trên mọi mark.
- Nhiều màu và shape khác nhau.
- Nhiều đường tham chiếu.
- Tooltip quá nhiều trường hoặc chứa worksheet lồng.
- Format number và conditional formatting phức tạp.
- Nhiều header, divider và border.

Tắt từng thành phần trong bản thử nghiệm rồi ghi lại recording để xác định yếu tố có tác động.

### 8.3. Kiểm tra dashboard container

Dashboard có thể chậm khi có:

- Nhiều worksheet cùng tải.
- Container lồng nhau khó bố trí.
- Nhiều floating object.
- Nhiều filter card hoặc parameter control.
- Image, web page hoặc extension.
- Nhiều dashboard actions kích hoạt worksheet khác.

Thử ẩn từng worksheet hoặc tạm tạo bản dashboard tối giản để tìm thành phần gây chậm. Không xóa nội dung khỏi bản production khi chưa xác định được tác động.

### 8.4. Bản đồ và địa lý

Nếu dashboard có map:

- Kiểm tra số lượng mark địa lý.
- Kiểm tra geocoding.
- Giảm mức chi tiết khi phù hợp.
- Dùng aggregation theo tỉnh/thành hoặc vùng thay vì từng địa chỉ.
- Tránh hiển thị quá nhiều label và layer.

Map có thể tốn thời gian ở cả truy vấn dữ liệu lẫn công việc địa lý/hiển thị.

## 9. Đo riêng worksheet và toàn dashboard

### 9.1. Bắt đầu từ worksheet đơn

Nếu nghi ngờ Sales Detail, mở worksheet riêng và ghi recording trong cùng filter context. Điều này giúp phân biệt chi phí bản thân worksheet với chi phí khi nó nằm cùng các sheet khác trên dashboard.

### 9.2. So sánh với dashboard tối giản

Tạo bản thử nghiệm gồm:

- Chỉ worksheet đang nghi ngờ.
- Filter cần thiết.
- Không có tooltip page hoặc action không liên quan.

So sánh với dashboard đầy đủ. Nếu worksheet đơn chạy nhanh nhưng dashboard đầy đủ chậm, có thể vấn đề nằm ở số sheet tải đồng thời, container hoặc tương tác.

### 9.3. Kiểm tra action

Dashboard action có thể làm các sheet khác truy vấn lại khi người dùng chọn mark. Ghi recording riêng cho:

- Filter action.
- Highlight action.
- Parameter action.
- Navigation.
- Tooltip có worksheet nhúng.

Xác định có bao nhiêu worksheet bị kích hoạt sau mỗi thao tác và liệu tất cả có cần cập nhật hay không.

## 10. Đo trước và sau tối ưu

### 10.1. Baseline

Ghi lại:

- Workbook version.
- Dashboard và worksheet.
- Kịch bản thao tác.
- Filter và parameter.
- Nguồn Live/Extract.
- Thời điểm đo.
- Tableau Desktop version.
- Query execution, compilation, connection, layout.
- Số mark và số worksheet.

### 10.2. Thay đổi từng yếu tố

Ví dụ:

- Thay đổi A: thêm index hoặc tối ưu view nguồn.
- Thay đổi B: giảm số mark.
- Thay đổi C: bỏ label trên mọi mark.
- Thay đổi D: tách Sales Detail sang drill-through.

Không thực hiện tất cả cùng lúc nếu cần biết thay đổi nào tạo hiệu quả.

### 10.3. Đo lại cùng kịch bản

Dùng lại filter, workbook, dữ liệu và thao tác. Đo nhiều lần nếu có thể. Ghi riêng lần đầu và các lần sau vì connection, cache hoặc trạng thái hệ thống có thể làm thời gian khác nhau.

### 10.4. Bảng so sánh giả lập

| Kịch bản | Event chính | Trước | Sau | Thay đổi |
|---|---|---:|---:|---:|
| Mở dashboard | Query Sales by Product | 5.800 ms | 2.100 ms | -63,8% |
| Mở dashboard | Layout Sales Detail | 4.900 ms | 1.700 ms | -65,3% |
| Chọn Region = South | Tổng event liên quan | 3.400 ms | 1.900 ms | -44,1% |

Các giá trị chỉ minh họa. Không cộng event chồng lấn để tuyên bố thời gian người dùng chờ giảm đúng bằng tổng các phần trăm trên.

### 10.5. Công thức phần trăm cải thiện

\[
Improvement\% = \frac{Before - After}{Before} \times 100\%
\]

Nếu Before bằng 0, không tính phần trăm theo công thức này. Ghi thay đổi theo thời gian tuyệt đối hoặc dùng chỉ tiêu khác.

## 11. Performance Recording trên Tableau Server và Tableau Cloud

### 11.1. Desktop recording không đại diện production

Desktop recording hữu ích để điều tra workbook, nhưng production còn có:

- Năng lực và tải của Tableau Server/Cloud.
- Số người dùng đồng thời.
- Backgrounder và extract refresh.
- Cache.
- Tableau Bridge nếu nguồn riêng tư.
- Mạng người dùng đến nền tảng.
- Trình duyệt và thiết bị người xem.

Một workbook nhanh trên Desktop vẫn có thể chậm trên Server khi nhiều người truy cập.

### 11.2. Tableau Server

Tùy phiên bản, quyền và cấu hình site, quản trị viên có thể bật hoặc sử dụng các chức năng performance recording và administrative views để điều tra view chậm.

Khi cần phân tích production:

- Làm việc với site/server administrator.
- Ghi lại URL view, thời gian và user context thử nghiệm.
- Kiểm tra administrative views liên quan đến hiệu năng.
- Đối chiếu background tasks, extract refresh và server process.
- Thu thập log theo chính sách quản trị.

Không tự bật tính năng hoặc thay đổi cấu hình server production nếu không có quyền và phê duyệt.

### 11.3. Tableau Cloud

Tableau Cloud do Tableau vận hành. Người phát triển thường không có quyền truy cập filesystem hoặc tiến trình máy chủ như môi trường Server tự quản lý.

Sử dụng các trang quản trị, dữ liệu monitoring và công cụ được cấp trong tenant. Nếu nguồn riêng tư dùng Tableau Bridge, kiểm tra trạng thái client, hàng đợi job và kết nối đến nguồn.

### 11.4. Đối chiếu theo cùng timestamp

Để liên kết recording với log nguồn hoặc nền tảng:

- Ghi timestamp và múi giờ.
- Ghi tên workbook/view.
- Ghi thao tác người dùng.
- Ghi datasource và tài khoản kỹ thuật nếu được phép.
- Ghi mã truy vấn hoặc query signature nếu có.

Không chia sẻ query chứa dữ liệu nhạy cảm, token hoặc thông tin kết nối trong ticket không được bảo vệ.

## 12. Các giới hạn và sai lầm khi đọc recording

### 12.1. Nhầm thời gian query với thời gian toàn dashboard

Một event query dài không đồng nghĩa toàn dashboard chỉ chờ đúng thời gian đó. Nhiều worksheet có thể tải song song hoặc chồng lấn.

### 12.2. Cộng duration của event chồng lấn

Timeline có thể chứa event diễn ra cùng lúc. Tổng duration của các event có thể lớn hơn wall-clock time người dùng chờ. Dùng timeline và thời điểm hoàn tất dashboard để diễn giải.

### 12.3. Kết luận database chậm chỉ từ query event

Query event dài có thể liên quan đến nguồn, nhưng cũng cần kiểm tra compilation, connector, mạng, gateway hoặc tải đồng thời. Đối chiếu log và execution plan phía database.

### 12.4. Kết luận rendering chậm chỉ từ thời gian mở trang

Một trang mở chậm có thể do truy vấn. Cần xem event breakdown trước khi thay đổi layout.

### 12.5. So sánh hai recording khác điều kiện

Khác filter, dữ liệu, cache, phiên bản hoặc tải nguồn sẽ làm phép so sánh thiếu tin cậy. Ghi lại điều kiện đo.

### 12.6. Dùng một lần đo duy nhất

Thời gian có thể dao động. Lặp lại kịch bản và ghi median hoặc khoảng giá trị, đồng thời ghi nhận lần đầu nếu cold connection/cache có ý nghĩa.

### 12.7. Không kiểm tra tính đúng sau tối ưu

Giảm số mark hoặc filter có thể làm dashboard nhanh hơn nhưng bỏ mất thông tin. Sau mỗi thay đổi, đối soát KPI, số dòng, phạm vi filter và kết quả drill-down.

## 13. Mẫu báo cáo phát hiện hiệu năng để bàn giao

Một handoff hữu ích cần đủ bằng chứng để người nhận có thể tái hiện và tiếp tục điều tra.

| Trường | Nội dung cần ghi |
|---|---|
| Workbook | Tên và phiên bản |
| Dashboard | Tên view |
| Kịch bản | Mở trang, chọn filter, drill-down |
| Filter context | Date, Region, Category, parameter |
| Data source | Tên nguồn và Live/Extract |
| Event chậm | Query execution, compilation, layout hoặc nhóm khác |
| Worksheet liên quan | Tên sheet |
| Duration | Thời gian và số lần đo |
| Bằng chứng | Recording workbook, query/log reference |
| Giả thuyết | Nguyên nhân cần xác minh |
| Thay đổi | Điều chỉnh đã thực hiện |
| Kết quả | Trước/sau và tác động |
| Rủi ro | Ảnh hưởng đến dữ liệu, bảo mật hoặc trải nghiệm |
| Owner | Người phụ trách tiếp theo |

### 13.1. Phân biệt phát hiện và giả thuyết

Ví dụ:

- **Phát hiện:** Event Query execution của Sales by Product kéo dài 5,8 giây trong ba lần đo.
- **Giả thuyết:** Truy vấn join fact và product dimension có thể đọc quá nhiều dòng.
- **Bằng chứng tiếp theo:** Query Store và actual execution plan từ DBA.
- **Không ghi:** “Database chắc chắn thiếu index” nếu chưa có execution plan xác nhận.

### 13.2. Bàn giao file recording

Khi chia sẻ recording:

- Dùng thư mục dự án hoặc nơi lưu được phê duyệt.
- Đặt tên file theo workbook, dashboard và kịch bản.
- Ghi phiên bản Tableau Desktop.
- Loại bỏ hoặc bảo vệ thông tin nhạy cảm trong query.
- Chỉ cấp quyền cho người cần xử lý.
- Ghi rõ file recording có thể chứa tên datasource, query text hoặc thông tin môi trường.

## 14. Quy trình nghiệm thu dashboard

1. **Chốt SLA:** thời gian mở trang và phản hồi thao tác quan trọng.
2. **Chốt kịch bản:** mở dashboard, filter, drill-down và tooltip.
3. **Ghi baseline:** tạo Performance Recording trước tối ưu.
4. **Xác định nút thắt:** query, compilation, connection hay layout.
5. **Chuyển đúng owner:** DBA cho query nguồn, BI developer cho workbook, IT cho mạng/connection, admin cho Server/Cloud.
6. **Thử thay đổi có kiểm soát:** mỗi lần một nhóm thay đổi.
7. **Ghi recording sau tối ưu:** cùng điều kiện.
8. **Đối soát dữ liệu:** tổng KPI, số dòng, filter và quyền truy cập.
9. **Kiểm tra production:** xác nhận trên Server/Cloud và tải đồng thời phù hợp.
10. **Bàn giao:** lưu recording, ghi phát hiện, owner, rủi ro và lịch theo dõi.

## 15. Bài tập thực hành

Dùng dashboard Sales Overview với bốn worksheet: Sales by Month, Sales by Product, Sales Detail và KPI Summary.

Kết quả recording giả lập:

| Worksheet | Query execution | Compilation | Layout-related |
|---|---:|---:|---:|
| Sales by Month | 1.200 ms | 80 ms | 250 ms |
| Sales by Product | 5.800 ms | 120 ms | 400 ms |
| Sales Detail | 1.100 ms | 70 ms | 4.900 ms |
| KPI Summary | 300 ms | 40 ms | 180 ms |

### Bài 1 — Chọn nút thắt

Worksheet nào cần ưu tiên điều tra query? Worksheet nào cần ưu tiên điều tra layout? Giải thích dựa trên breakdown.

### Bài 2 — Tạo kịch bản recording

Viết các bước ghi Performance Recording cho thao tác mở dashboard và chọn Region = South. Nêu filter context cần giữ giống nhau.

### Bài 3 — Query execution chậm

Sales by Product có Query execution 5.800 ms. Liệt kê các bước kiểm tra từ query text, database logs, execution plan, index đến workload đồng thời.

### Bài 4 — Layout chậm

Sales Detail có Layout-related 4.900 ms. Đề xuất tối thiểu bốn thử nghiệm giảm công việc hiển thị và cách đo lại.

### Bài 5 — Event chồng lấn

Vì sao không thể cộng duration của mọi event để suy ra thời gian chờ thực tế của dashboard? Mô tả cách đọc timeline.

### Bài 6 — Đo trước/sau

Một query giảm từ 5.800 ms xuống 2.100 ms. Tính phần trăm cải thiện. Nêu điều kiện cần có để so sánh đáng tin.

### Bài 7 — Production handoff

Tạo danh sách thông tin phải bàn giao cho DBA, BI developer và Tableau administrator khi dashboard chậm trên Server.

### Bài 8 — Nghiệm thu

Lập checklist xác nhận dashboard nhanh hơn nhưng không mất dữ liệu, không sai KPI, không làm hỏng filter và vẫn đáp ứng quyền truy cập.

## 16. Gợi ý tự đối chiếu

### Bài 1

- Sales by Product: Query execution 5.800 ms là thành phần nổi bật; điều tra truy vấn và nguồn.
- Sales Detail: Layout-related 4.900 ms cao hơn query 1.100 ms; điều tra mark count, nhãn, tooltip và cấu trúc dashboard.
- KPI Summary có thời gian thấp nhất trong dữ liệu giả lập.

### Bài 2

1. Mở workbook và đặt Year = 2026, Region = All.
2. Help → Settings and Performance → Start Performance Recording.
3. Mở Sales Overview và chờ ổn định.
4. Chọn Region = South.
5. Chờ các worksheet hoàn tất.
6. Stop Performance Recording.
7. Ghi lại event, worksheet, datasource, timestamp và filter.

Nếu đo riêng lần mở trang và thao tác filter, nên tạo hai recording riêng.

### Bài 3

Xác định worksheet và query event. Lấy query text nếu có. Đối chiếu query history/Query Store, actual execution plan, index, statistics, blocking, CPU/I/O và số truy vấn đồng thời. Không kết luận thiếu index trước khi xem plan.

### Bài 4

Có thể thử:

- Giảm mark bằng tổng hợp theo tháng hoặc nhóm.
- Bỏ data labels trên mọi mark.
- Giảm số cột và filter card.
- Chuyển chi tiết sang drill-through.
- Rút gọn tooltip.
- Tạm tắt action hoặc custom extension để đo tác động.

Mỗi thử nghiệm cần recording riêng hoặc ghi chú thay đổi rõ ràng.

### Bài 5

Event có thể chồng lấn hoặc chạy song song. Tổng duration của event không bằng wall-clock time. Dùng timeline để xem thời điểm bắt đầu, kết thúc và quan hệ giữa event.

### Bài 6

\[
\frac{5.800 - 2.100}{5.800} \times 100\% \approx 63,8\%
\]

Cần cùng workbook, dữ liệu, filter, kịch bản, phiên bản, nguồn và môi trường tải. Đo nhiều lần và ghi trạng thái cache.

### Bài 7

- DBA: query text/reference, timestamp, datasource, execution plan, query history, tải nguồn.
- BI developer: workbook version, worksheet, filter context, mark count, recording, thay đổi layout/calculation.
- Tableau administrator: URL view, thời điểm, user context thử nghiệm, Server/Cloud health, background tasks, Bridge status nếu có, log và capacity/resource data.

### Bài 8

Checklist:

- [ ] Cùng kịch bản và filter trước/sau.
- [ ] Query và layout event đã giảm theo mục tiêu.
- [ ] KPI và tổng doanh số khớp nguồn.
- [ ] Không mất category, mark hoặc dòng chi tiết cần thiết.
- [ ] Filter, action, tooltip và drill-down hoạt động.
- [ ] Quyền truy cập và row-level security vẫn đúng.
- [ ] Refresh extract và freshness không bị ảnh hưởng ngoài SLA.
- [ ] Recording và phát hiện được lưu cùng owner tiếp theo.

## Ghi nhớ để áp dụng

Performance Recording giúp xác định thời gian nằm ở **truy vấn, biên dịch, kết nối hay tính toán layout/hiển thị**. Query execution cao hướng đến điều tra truy vấn và database; layout cao hướng đến mark count, worksheet, label, tooltip và cấu trúc dashboard. Connection và extract generation cần được tách khỏi thời gian tương tác thông thường.

Một bản ghi tốt phải có kịch bản tái hiện, filter context, workbook version và timestamp. Đọc timeline thay vì cộng máy móc duration của event; đối chiếu query với công cụ database và kiểm tra lại trên Server/Cloud trước khi nghiệm thu. Khi bàn giao, ghi rõ phát hiện, giả thuyết, bằng chứng cần bổ sung, thay đổi đã thử, kết quả và owner tiếp theo.

Trước khi bàn giao, hãy xác nhận: **worksheet nào chậm? event nào chi phối? chậm do query hay layout? kịch bản có tái hiện được không? thay đổi có cải thiện cùng điều kiện đo không? KPI và quyền truy cập còn đúng không? người nhận có đủ recording và thông tin để tiếp tục xử lý không?**
