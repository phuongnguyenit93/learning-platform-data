# Phân biệt bộ lọc trên biểu đồ, trên trang và trên toàn báo cáo

## 1. Vì sao cần phân biệt phạm vi bộ lọc?

Trong Power BI, cùng một trường dữ liệu có thể được dùng để lọc một biểu đồ, tất cả biểu đồ trên một trang hoặc mọi trang trong báo cáo. Nếu đặt bộ lọc sai phạm vi, người xem có thể thấy một biểu đồ chỉ còn một ngành hàng trong khi KPI bên cạnh vẫn hiển thị toàn bộ ngành hàng; hoặc một lựa chọn vùng vô tình ảnh hưởng tới tất cả các trang.

Power BI có ba phạm vi chính trong Filters pane:

- **Visual-level filter (bộ lọc cấp visual):** chỉ áp dụng cho visual được chọn.
- **Page-level filter (bộ lọc cấp trang):** áp dụng cho các visual trên một trang báo cáo.
- **Report-level filter (bộ lọc cấp báo cáo):** áp dụng trên các trang trong toàn bộ báo cáo.

Phạm vi rộng hơn không phải lúc nào cũng tốt hơn. Bộ lọc cấp visual phù hợp khi chỉ một biểu đồ cần giới hạn; bộ lọc cấp trang phù hợp khi toàn bộ nội dung của trang cùng trả lời một câu hỏi; bộ lọc cấp báo cáo phù hợp với điều kiện chung cần áp dụng xuyên suốt báo cáo.

Trong **BUSINESS_INTELLIGENCE**, thiết kế dashboard cần giúp người xem hiểu đúng chỉ số, phạm vi dữ liệu và cách tương tác. Bài học thuộc chương **Thiết kế báo cáo Power BI**, tập trung phân biệt ba cấp bộ lọc, kiểm tra cách chúng kết hợp và tránh nhầm lẫn với slicer hoặc tương tác giữa các visual.

Sau bài học, người học có thể:

1. Xác định bộ lọc visual, page và report trong Filters pane.
2. Chọn đúng phạm vi cho yêu cầu nghiệp vụ.
3. Giải thích cách các bộ lọc ở nhiều cấp cùng tác động tới một visual.
4. Phân biệt Filters pane với slicer và Edit interactions.
5. Kiểm tra kết quả bằng một báo cáo nhiều trang và dữ liệu mẫu.
6. Phát hiện xung đột bộ lọc, filter ẩn và trường hợp người xem hiểu sai tổng.
7. Kiểm tra báo cáo sau khi publish và xác nhận trạng thái lọc mặc định.

## 2. Bộ dữ liệu mẫu cho báo cáo bán hàng

Tình huống: nhóm BI xây dựng báo cáo doanh thu gồm hai trang:

- **Tổng quan:** xem doanh thu theo vùng, ngành hàng và tháng.
- **Chi tiết:** xem danh sách giao dịch và doanh thu theo kênh.

Tạo bảng FactSales với mỗi dòng là một giao dịch:

```csv
OrderID,OrderDate,RegionCode,ChannelCode,Category,NetSalesVND
OD-001,2026-01-03,BAC,WEB,Electronics,500000
OD-002,2026-01-05,NAM,STORE,Furniture,800000
OD-003,2026-01-08,BAC,STORE,Electronics,300000
OD-004,2026-01-12,TRUNG,WEB,Furniture,600000
OD-005,2026-02-02,NAM,WEB,Electronics,700000
OD-006,2026-02-10,BAC,MOBILE,Furniture,400000
OD-007,2026-02-15,TRUNG,STORE,Electronics,500000
OD-008,2026-02-20,NAM,MOBILE,Furniture,200000
OD-009,2026-03-01,BAC,WEB,Furniture,450000
OD-010,2026-03-04,NAM,STORE,Electronics,550000
OD-011,2026-03-07,TRUNG,MOBILE,Furniture,350000
OD-012,2026-03-10,BAC,STORE,Electronics,250000
```

Các trường:

- `OrderID`: mã giao dịch duy nhất.
- `OrderDate`: ngày nghiệp vụ, kiểu Date.
- `RegionCode`: BAC, NAM hoặc TRUNG.
- `ChannelCode`: WEB, STORE hoặc MOBILE.
- `Category`: Electronics hoặc Furniture.
- `NetSalesVND`: doanh thu thuần, đơn vị VND.

### 2.1. Kết quả kiểm soát nguồn

Trước khi thêm bộ lọc, tổng dữ liệu phải khớp:

| Chiều phân tích | Nhóm | Doanh thu |
| --- | --- | ---: |
| Toàn bộ | Tất cả giao dịch | **5.600.000** |
| Vùng | BAC | 1.900.000 |
| Vùng | NAM | 2.250.000 |
| Vùng | TRUNG | 1.450.000 |
| Kênh | WEB | 2.250.000 |
| Kênh | STORE | 2.400.000 |
| Kênh | MOBILE | 950.000 |
| Ngành hàng | Electronics | 2.800.000 |
| Ngành hàng | Furniture | 2.800.000 |

Tổng theo vùng, theo kênh và theo ngành hàng đều phải bằng 5.600.000 VND. Đây là số đối chiếu trước khi thử các phạm vi lọc.

## 3. Tạo measure và các visual cơ bản

Nạp dữ liệu vào Power BI Desktop bằng **Home → Enter data** hoặc kết nối tới file dữ liệu. Đặt tên bảng là `FactSales`, rồi kiểm tra kiểu dữ liệu:

| Cột | Kiểu dữ liệu |
| --- | --- |
| OrderID | Text |
| OrderDate | Date |
| RegionCode | Text |
| ChannelCode | Text |
| Category | Text |
| NetSalesVND | Whole number |

Tạo measure:

```dax
Net Sales =
SUM ( FactSales[NetSalesVND] )
```

Tạo một trang tên **Tổng quan** và một trang tên **Chi tiết**. Trên trang Tổng quan, thêm:

- Card: `[Net Sales]`.
- Column chart: Axis = `RegionCode`, Values = `[Net Sales]`.
- Bar chart: Axis = `Category`, Values = `[Net Sales]`.
- Line chart: Axis = `OrderDate` hoặc trường tháng từ Date table, Values = `[Net Sales]`.

Trên trang Chi tiết, thêm Table visual gồm `OrderID`, `OrderDate`, `RegionCode`, `ChannelCode`, `Category`, `NetSalesVND`.

Nếu sử dụng Date dimension, tạo quan hệ active một-nhiều từ `DimDate[Date]` tới `FactSales[OrderDate]` và dùng trường ngày từ dimension cho slicer thời gian. Bài thực hành về phạm vi filter vẫn giữ nguyên.

## 4. Bộ lọc cấp visual (Visual-level filter)

Visual-level filter chỉ tác động tới visual được chọn. Các visual khác trên cùng trang vẫn dùng filter context riêng của chúng và không nhận bộ lọc cấp visual đó.

### 4.1. Cách thêm bộ lọc cấp visual

1. Chọn đúng biểu đồ cần lọc trên canvas.
2. Mở **Filters pane**.
3. Tìm khu vực **Filters on this visual**.
4. Kéo trường cần lọc, ví dụ `Category`, vào khu vực này nếu trường chưa có.
5. Chọn giá trị cần giữ, ví dụ `Electronics`.
6. Kiểm tra chỉ biểu đồ đang chọn thay đổi.

Ví dụ: trên trang Tổng quan, đặt visual-level filter `Category = Electronics` cho Bar chart doanh thu theo ngành hàng. Biểu đồ chỉ hiển thị Electronics với tổng **2.800.000 VND**. Card tổng doanh thu, biểu đồ theo vùng và biểu đồ theo tháng vẫn có thể hiển thị toàn bộ ngành hàng nếu không có bộ lọc khác.

### 4.2. Khi nào nên dùng?

- Chỉ một biểu đồ cần giới hạn Top N sản phẩm.
- Một bảng chi tiết chỉ hiển thị giao dịch có trạng thái cụ thể.
- Một visual cần bỏ nhóm dữ liệu không phù hợp với câu hỏi của visual.
- Một KPI cần lọc riêng, trong khi các KPI bên cạnh vẫn giữ tổng rộng hơn.

### 4.3. Kiểm tra phạm vi

Sau khi thêm filter, chọn visual khác và quan sát Filters pane. Bộ lọc Category trong **Filters on this visual** chỉ xuất hiện trên visual được cấu hình. Nếu thấy nó nằm trong **Filters on this page** hoặc **Filters on all pages**, phạm vi đang rộng hơn dự định.

## 5. Bộ lọc cấp trang (Page-level filter)

Page-level filter áp dụng cho các visual trên một trang báo cáo. Khi chuyển sang trang khác, bộ lọc cấp trang của trang cũ không tự áp dụng sang trang mới.

### 5.1. Cách thêm bộ lọc cấp trang

1. Chọn vùng trống trên canvas để không tập trung vào một visual cụ thể.
2. Mở Filters pane.
3. Tìm khu vực **Filters on this page**.
4. Kéo `ChannelCode` vào khu vực này.
5. Chọn `WEB`.
6. Kiểm tra tất cả visual trên trang Tổng quan phản ánh dữ liệu WEB.
7. Chuyển sang trang Chi tiết và xác nhận filter page-level của Tổng quan không tự áp dụng sang trang Chi tiết.

Ví dụ: đặt `ChannelCode = WEB` ở trang Tổng quan. Với toàn bộ dữ liệu mẫu, doanh thu WEB là **2.250.000 VND**. Tất cả visual trên trang Tổng quan chịu bộ lọc này; trang Chi tiết vẫn có thể hiển thị các kênh khác.

### 5.2. Khi nào nên dùng?

- Một trang được thiết kế riêng cho kênh Web.
- Một trang chuyên theo dõi một đơn vị hoặc một nhóm sản phẩm.
- Trang phân tích chỉ cần dữ liệu của một kỳ hoặc trạng thái nghiệp vụ cụ thể.
- Các visual trên trang cần cùng chia sẻ một điều kiện nền.

### 5.3. Bộ lọc cấp trang và slicer

Page-level filter thường được người thiết kế cấu hình trong Filters pane. Slicer là một visual mà người xem có thể thao tác trực tiếp. Cả hai đều có thể lọc nhiều visual trên một trang, nhưng cách trình bày và quyền tương tác khác nhau:

- Page-level filter phù hợp với điều kiện nền do người thiết kế đặt.
- Slicer phù hợp với lựa chọn mà người xem cần thay đổi trong lúc phân tích.
- Slicer có thể được đồng bộ qua nhiều trang bằng **Sync slicers**; page-level filter không tự trở thành slicer đồng bộ.

## 6. Bộ lọc cấp báo cáo (Report-level filter)

Report-level filter áp dụng cho các trang trong toàn bộ báo cáo. Đây là phạm vi rộng nhất trong ba khu vực của Filters pane.

### 6.1. Cách thêm bộ lọc cấp báo cáo

1. Chọn trang bất kỳ trong báo cáo.
2. Mở Filters pane.
3. Tìm khu vực **Filters on all pages**.
4. Kéo `RegionCode` vào khu vực này.
5. Chọn `BAC`.
6. Chuyển qua từng trang để xác nhận bộ lọc vùng Bắc vẫn có hiệu lực.

Ví dụ: đặt `RegionCode = BAC` trong Filters on all pages. Mọi trang chỉ còn các giao dịch vùng Bắc, trừ khi có một điều kiện bảo mật hoặc logic khác giới hạn dữ liệu thêm.

Với dữ liệu mẫu, tổng doanh thu vùng Bắc là **1.900.000 VND**. Bộ lọc này áp dụng cho cả trang Tổng quan và trang Chi tiết.

### 6.2. Khi nào nên dùng?

- Toàn bộ báo cáo chỉ phục vụ một pháp nhân, thị trường hoặc vùng.
- Báo cáo được phát hành cho một nhóm đối tượng có phạm vi dữ liệu cố định.
- Mọi trang cần tuân theo một điều kiện chung, ví dụ chỉ xem năm tài chính đã chọn cố định.

Không dùng report-level filter chỉ vì muốn tạo một lựa chọn thuận tiện cho người xem. Nếu người xem cần thay đổi phạm vi thường xuyên, hãy cân nhắc slicer hoặc cơ chế tham số phù hợp.

### 6.3. Report-level filter không phải cơ chế bảo mật

Report-level filter là điều kiện phân tích được lưu trong báo cáo. Nó không thay thế **Row-Level Security (RLS)**. Nếu người dùng cần bị giới hạn quyền xem dữ liệu theo vùng hoặc đơn vị, hãy cấu hình RLS trên semantic model và kiểm thử bằng danh tính/role tương ứng. Không dùng filter ẩn, filter khóa hoặc một giá trị cố định trong Filters pane để bảo vệ dữ liệu nhạy cảm.

## 7. So sánh ba phạm vi trên cùng một báo cáo

Áp dụng đồng thời ba bộ lọc cho báo cáo mẫu:

- **Report-level:** `RegionCode = BAC`.
- **Page Tổng quan:** `ChannelCode = WEB`.
- **Visual-level:** `Category = Electronics` trên Bar chart doanh thu theo ngành hàng.
- **Page Chi tiết:** `ChannelCode = STORE`.

Kết quả kiểm tra:

| Vị trí | Các bộ lọc có hiệu lực | Doanh thu |
| --- | --- | ---: |
| Card trên Tổng quan | Report BAC + Page WEB | **950.000** |
| Bar chart ngành hàng trên Tổng quan | Report BAC + Page WEB + Visual Electronics | **500.000** |
| Column chart vùng trên Tổng quan | Report BAC + Page WEB | **950.000** |
| Table trên Chi tiết | Report BAC + Page STORE | **550.000** |

Giải thích:

- Vùng BAC có 5 giao dịch, tổng 1.900.000 VND.
- Trong vùng BAC, kênh WEB có OD-001 = 500.000 và OD-009 = 450.000, tổng 950.000 VND.
- Trong BAC + WEB + Electronics, chỉ OD-001 thỏa điều kiện, tổng 500.000 VND.
- Trong vùng BAC, kênh STORE có OD-003 = 300.000 và OD-012 = 250.000, tổng 550.000 VND.

Điều này cho thấy các phạm vi lọc được kết hợp để xác định tập dòng dữ liệu của từng visual. Visual-level filter thu hẹp thêm một visual; page-level filter thu hẹp các visual trên trang; report-level filter tạo điều kiện chung cho mọi trang.

## 8. Các bộ lọc cùng trường và cách chúng kết hợp

Thông thường, các điều kiện lọc từ nhiều phạm vi được giao với nhau để tạo tập dữ liệu cuối cùng. Ví dụ:

- Report-level `RegionCode = BAC`.
- Page-level `RegionCode = NAM`.

Hai điều kiện này xung đột vì cùng yêu cầu một giao dịch vừa thuộc BAC vừa thuộc NAM. Kết quả sẽ không có dòng nào. Nếu bộ lọc ở phạm vi rộng hơn và hẹp hơn cùng trường, hãy kiểm tra chúng có chủ ý hay không.

Khi chọn nhiều giá trị trong cùng một filter card, các giá trị được chọn trong cùng trường thường có nghĩa OR giữa các giá trị; các trường khác nhau tiếp tục kết hợp theo logic AND trong filter context. Ví dụ:

- `RegionCode = BAC hoặc NAM`.
- `ChannelCode = WEB`.

Kết quả là giao dịch thuộc BAC hoặc NAM **và** kênh WEB.

### 8.1. Bộ lọc không phải lúc nào cũng là một thứ tự ưu tiên

Không nên nghĩ report-level filter ghi đè page-level filter và page-level filter ghi đè visual-level filter. Chúng thường cùng đóng góp điều kiện vào filter context. Nếu hai điều kiện tương thích, kết quả là giao của các điều kiện; nếu mâu thuẫn, có thể không còn dòng dữ liệu.

Một số biểu thức DAX như `REMOVEFILTERS`, `ALL`, `KEEPFILTERS` hoặc measure có logic riêng có thể thay đổi cách filter được áp dụng. Vì vậy, khi số liệu khác dự kiến, cần kiểm tra cả Filters pane lẫn định nghĩa measure.

## 9. Phân biệt Filters pane, slicer và Edit interactions

Ba cơ chế này thường bị nhầm vì đều có thể làm visual thay đổi:

| Cơ chế | Vai trò | Phạm vi điển hình |
| --- | --- | --- |
| Filters pane | Người thiết kế hoặc người xem đặt điều kiện lọc theo visual/page/report | Một visual, một trang hoặc toàn báo cáo |
| Slicer | Visual cho phép người xem chọn giá trị lọc | Trang hiện tại; có thể đồng bộ qua trang khác |
| Edit interactions | Quy định một visual tác động tới visual khác như filter, highlight hoặc none | Giữa các visual trên trang |

RLS là lớp bảo mật ở semantic model và được áp dụng độc lập với ba phạm vi filter trong Filters pane. Một report-level filter có thể thu hẹp dữ liệu mà người dùng nhìn thấy, nhưng không cấp hoặc thu hồi quyền truy cập dữ liệu.

### 9.1. Slicer không mặc định là report-level filter

Một slicer RegionCode đặt trên trang Tổng quan thường chỉ lọc các visual được cấu hình nhận tương tác trên trang đó. Nếu muốn cùng lựa chọn xuất hiện trên nhiều trang, dùng **View → Sync slicers**, sau đó cấu hình trang nào hiển thị slicer và trang nào chỉ nhận đồng bộ.

Slicer đồng bộ có thể tạo trải nghiệm tương tự một lựa chọn chung, nhưng cơ chế của nó khác report-level filter trong Filters pane. Hãy kiểm tra biểu tượng đồng bộ, trạng thái hiển thị và phạm vi trang trong Sync slicers pane.

### 9.2. Edit interactions

Chọn một visual, vào **Format → Edit interactions** (tên vị trí có thể khác theo phiên bản giao diện). Trên các visual còn lại, chọn kiểu tương tác:

- **Filter:** lựa chọn từ visual nguồn lọc dữ liệu của visual đích.
- **Highlight:** làm nổi phần liên quan trong visual đích nếu visual hỗ trợ.
- **None:** visual đích không phản ứng với lựa chọn từ visual nguồn.

Edit interactions điều khiển tương tác giữa các visual; nó không biến filter của một visual thành page-level hay report-level filter.

## 10. Kiểm tra và quản lý bộ lọc trong báo cáo

### 10.1. Đọc Filters pane theo đúng khu vực

Khi điều tra một visual:

1. Chọn visual đó.
2. Đọc **Filters on this visual**.
3. Đọc **Filters on this page**.
4. Đọc **Filters on all pages**.
5. Kiểm tra slicer đang tác động và các tương tác visual nếu kết quả vẫn chưa rõ.

Ghi lại trường, giá trị, kiểu filter và phạm vi của từng điều kiện. Đừng chỉ ghi “đang lọc vùng Bắc”; cần biết điều kiện nằm ở cấp visual, page hay report.

### 10.2. Filter card ẩn hoặc khóa

Trong Filters pane, người thiết kế có thể ẩn filter card khỏi người xem hoặc khóa khả năng chỉnh sửa tùy cấu hình. Điều này không đồng nghĩa điều kiện filter đã bị xóa. Khi kiểm tra số liệu, hãy xác nhận cả filter đang áp dụng lẫn khả năng người xem có nhìn thấy/thay đổi nó hay không.

Ẩn một filter có thể làm người xem khó hiểu vì sao tổng không giống dữ liệu đầy đủ. Nếu cần giữ filter ẩn, nên giải thích phạm vi dữ liệu trong tiêu đề, mô tả hoặc thông tin báo cáo.

### 10.3. Trạng thái mặc định và reset

Trước khi phát hành:

- Xác nhận filter mặc định ở đúng phạm vi.
- Kiểm tra **Reset to default** nếu report được publish lên Service.
- Nếu dùng bookmark để điều hướng hoặc lưu trạng thái, xác nhận bookmark có lưu Data/filter state theo chủ ý.
- Kiểm tra filter pane và slicer trên Service sau khi publish, vì trải nghiệm người xem có thể khác Desktop.

Không dùng bookmark để che giấu một bộ lọc không được tài liệu hóa. Trạng thái mặc định cần phản ánh đúng kỳ, vùng và phạm vi dữ liệu mà báo cáo tuyên bố.

## 11. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Một biểu đồ khác Card dù cùng trang | Có visual-level filter riêng | Chọn từng visual và so Filters on this visual |
| Mọi visual trên một trang đều thiếu dữ liệu | Page-level filter đang giới hạn toàn trang | Kiểm tra Filters on this page |
| Tất cả các trang đều chỉ còn một vùng | Report-level filter đang áp dụng | Kiểm tra Filters on all pages |
| Trang thứ hai không nhận lựa chọn slicer | Slicer chưa được Sync hoặc trang không được chọn trong Sync slicers | Mở Sync slicers pane |
| Chọn một cột trong biểu đồ nhưng visual khác không đổi | Edit interactions đặt None hoặc visual không hỗ trợ tương tác đó | Chọn visual nguồn và kiểm tra Edit interactions |
| Visual trống sau khi thêm filter | Các điều kiện ở nhiều cấp xung đột | Kiểm tra cùng trường ở report/page/visual |
| Người xem không biết vì sao tổng thấp | Filter card bị ẩn/khóa hoặc tiêu đề không nêu phạm vi | Kiểm tra filter state và mô tả báo cáo |
| Desktop đúng nhưng Service khác | Trạng thái filter, bookmark hoặc quyền người dùng khác | Mở report trên Service bằng tài khoản kiểm thử |

Quy trình điều tra:

1. Chọn visual có số liệu bất thường.
2. Kiểm tra filter visual.
3. Kiểm tra filter page.
4. Kiểm tra filter report.
5. Kiểm tra slicer, sync slicer và Edit interactions.
6. Kiểm tra measure DAX nếu filter context vẫn không giải thích được kết quả.
7. Ghi lại phạm vi filter và kết quả sau khi gỡ từng điều kiện để xác định nguyên nhân.

## 12. Bài thực hành: thiết kế phạm vi filter cho báo cáo hai trang

**Tình huống:** bạn nhận bảng FactSales gồm 12 giao dịch ở phần 2. Cần thiết kế báo cáo có hai trang Tổng quan và Chi tiết. Quản lý yêu cầu toàn báo cáo chỉ xem vùng Bắc; trang Tổng quan chỉ xem kênh WEB; trang Chi tiết chỉ xem kênh STORE; riêng biểu đồ ngành hàng trên trang Tổng quan chỉ xem Electronics.

**Yêu cầu:**

1. Nạp dữ liệu, kiểm tra 12 OrderID duy nhất và tạo measure `[Net Sales]`.
2. Tạo hai trang Tổng quan và Chi tiết với các visual như phần 3.
3. Đặt `RegionCode = BAC` vào Filters on all pages.
4. Đặt `ChannelCode = WEB` vào Filters on this page của trang Tổng quan.
5. Đặt `ChannelCode = STORE` vào Filters on this page của trang Chi tiết.
6. Chọn Bar chart ngành hàng trên trang Tổng quan và đặt `Category = Electronics` vào Filters on this visual.
7. Ghi kết quả của Card, biểu đồ ngành hàng và bảng giao dịch.
8. Tạm thời đặt page-level `RegionCode = NAM` ở trang Tổng quan; giải thích vì sao visual có thể không còn dữ liệu.
9. Thêm một slicer vùng và thử Sync slicers; phân biệt kết quả với report-level filter.
10. Dùng Edit interactions để tắt tương tác từ một biểu đồ tới visual khác và mô tả khác biệt.

### 12.1. Phần tự đối chiếu

- Tổng nguồn trước filter: **5.600.000 VND**.
- Report-level BAC: tổng toàn báo cáo còn **1.900.000 VND**.
- Trang Tổng quan, thêm page-level WEB: Card và các visual không có filter riêng còn **950.000 VND**.
- Biểu đồ ngành hàng, thêm visual-level Electronics: **500.000 VND**.
- Trang Chi tiết, thêm page-level STORE: bảng giao dịch còn **550.000 VND**.
- Nếu report-level BAC và page-level NAM cùng áp dụng, giao của hai điều kiện không có dòng dữ liệu.
- Visual-level filter chỉ làm thay đổi visual được cấu hình; các visual khác trên trang Tổng quan vẫn theo report-level BAC và page-level WEB.

**Ghi nhớ:** Visual-level filter chỉ lọc một visual; page-level filter lọc các visual trên một trang; report-level filter áp dụng xuyên suốt báo cáo. Các điều kiện thường được kết hợp trong filter context, không đơn giản ghi đè nhau theo thứ tự. Slicer và Edit interactions là cơ chế tương tác riêng, vì vậy hãy kiểm tra cả ba phạm vi trong Filters pane trước khi kết luận một KPI hoặc biểu đồ đang hiển thị sai.
