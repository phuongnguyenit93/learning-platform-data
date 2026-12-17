# Sắp xếp nhiều worksheet trên dashboard và thiết kế bố cục theo thiết bị

Một dashboard Tableau thường kết hợp nhiều worksheet: KPI, biểu đồ xu hướng, bảng xếp hạng, bộ lọc và chú giải. Nếu chỉ kéo các worksheet lên canvas cho vừa chỗ, dashboard có thể khó đọc, khó sửa và vỡ bố cục khi chuyển từ màn hình desktop sang điện thoại.

Thiết kế tốt bắt đầu từ thứ tự câu hỏi kinh doanh, sau đó mới chọn cách sắp xếp các thành phần. Người xem cần thấy KPI nào trước, biểu đồ nào giải thích biến động, bộ lọc nào tác động đến trang và bảng chi tiết nào cần mở khi muốn kiểm tra sâu hơn.

Tableau cung cấp các đối tượng Tiled và Floating, container ngang/dọc, Layout pane, tùy chọn kích thước dashboard và Device Designer để tổ chức các worksheet. Các công cụ này giúp tạo một bố cục desktop có cấu trúc, rồi điều chỉnh trải nghiệm riêng cho tablet và phone.

Bài này xây dựng dashboard Sales Overview gồm KPI, xu hướng doanh thu, doanh thu theo khu vực và bảng chi tiết. Ta sẽ tổ chức worksheet bằng container, kiểm soát kích thước và khoảng cách, tạo bố cục theo thiết bị, thiết lập tương tác và kiểm thử trước khi publish.

Trong module **BUSINESS_INTELLIGENCE**, bàn giao dashboard không chỉ là sắp xếp biểu đồ đẹp mắt. Bố cục phải giúp người dùng tìm được thông tin đúng trên thiết bị họ sử dụng, hiểu được bộ lọc đang áp dụng và tiếp tục thao tác mà không làm sai ngữ cảnh phân tích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định thứ tự thông tin theo câu hỏi kinh doanh trước khi thiết kế dashboard.
2. Phân biệt đối tượng Tiled và Floating.
3. Dùng Horizontal Container và Vertical Container để tổ chức nhiều worksheet.
4. Đọc và chỉnh sửa cấu trúc trong Layout pane.
5. Chọn kích thước dashboard Fixed, Range hoặc Automatic phù hợp.
6. Điều chỉnh Fit, padding, spacing và phân phối kích thước.
7. Tạo bố cục riêng cho desktop, tablet và phone bằng Device Designer.
8. Chọn worksheet cần giữ, ẩn hoặc sắp xếp lại trên màn hình nhỏ.
9. Thiết kế filter, highlight, dashboard action và navigation.
10. Kiểm tra khả năng đọc, hiệu năng, accessibility và tính nhất quán của KPI.
11. Bàn giao dashboard kèm hướng dẫn sử dụng và kiểm thử.

## 1. Bắt đầu từ mục tiêu và thứ tự thông tin

### 1.1. Xác định người dùng và quyết định cần hỗ trợ

Trước khi kéo worksheet lên dashboard, hãy trả lời:

- Ai là người xem chính: giám đốc, quản lý khu vực, nhân viên bán hàng hay nhóm phân tích?
- Họ cần quyết định điều gì?
- Chỉ số nào cần thấy ngay khi mở dashboard?
- Biểu đồ nào giải thích thay đổi của chỉ số?
- Khi cần điều tra, họ cần bảng chi tiết hoặc trang nào?
- Họ thường xem trên desktop, tablet hay điện thoại?

Một dashboard dành cho giám đốc có thể ưu tiên KPI, xu hướng và cảnh báo. Dashboard cho quản lý khu vực có thể ưu tiên so sánh Region và danh sách đơn hàng cần xử lý.

### 1.2. Quy tắc thứ tự đọc

Một trang Sales Overview có thể sắp theo thứ tự:

1. Tiêu đề, kỳ dữ liệu và trạng thái cập nhật.
2. Bộ lọc quan trọng như Year, Region và Category.
3. Dải KPI: Net Sales, Order Count, Units Sold và Average Order Value.
4. Biểu đồ xu hướng doanh thu theo thời gian.
5. Biểu đồ so sánh doanh thu theo Region.
6. Bảng chi tiết hoặc danh sách nhóm cần kiểm tra.
7. Ghi chú định nghĩa KPI và nguồn dữ liệu.

Thứ tự này giúp người xem đi từ kết quả tổng quan đến nguyên nhân và chi tiết. Không phải dashboard nào cũng cần đủ các thành phần; chỉ giữ những worksheet hỗ trợ quyết định cụ thể.

### 1.3. Phác thảo trước khi xây

Có thể vẽ sơ đồ bố cục trước:

~~~text
Sales Overview
|
+-- Header: Title | Data as of | Navigation
|
+-- Filters: Year | Region | Category
|
+-- KPI row
|   +-- Net Sales
|   +-- Order Count
|   +-- Units Sold
|   +-- Average Order Value
|
+-- Analysis row
|   +-- Sales Trend
|   +-- Sales by Region
|
+-- Detail section
    +-- Sales by Category / Order Detail
~~~

Sơ đồ chỉ mô tả cấu trúc thông tin. Khi đưa vào Tableau, dùng container để giữ quan hệ và cách co giãn giữa các vùng.

### 1.4. Chọn worksheet theo vai trò

| Worksheet | Vai trò | Mức ưu tiên |
|---|---|---|
| KPI Net Sales | Cho biết quy mô doanh thu | Rất cao |
| KPI Order Count | Cho biết số đơn | Cao |
| Sales Trend | Giải thích xu hướng | Rất cao |
| Sales by Region | So sánh địa bàn | Cao |
| Sales by Category | Giải thích cơ cấu sản phẩm | Trung bình |
| Order Detail | Kiểm tra giao dịch | Theo nhu cầu |

Nếu màn hình phone không đủ chỗ, giữ các thông tin cần hành động trước. Người dùng có thể mở trang chi tiết riêng cho phần phân tích sâu.

## 2. Chuẩn bị các worksheet

### 2.1. Mô hình dữ liệu ví dụ

Dashboard sử dụng các trường đã chuẩn hóa:

- FactSales: OrderID, OrderDate, ProductID, RegionKey, Quantity, NetSales.
- DimDate: Date, Year, Month, YearMonth.
- DimRegion: RegionKey, Region.
- DimProduct: ProductID, Category, ProductName.

Các relationship cần có khóa đúng và grain rõ. Nếu fact chứa một dòng cho mỗi dòng sản phẩm của đơn hàng, OrderID có thể lặp; measure Order Count phải đếm đơn duy nhất.

### 2.2. Measure cơ sở

Trong Tableau, tạo các calculated field hoặc measure theo quy tắc dữ liệu của nguồn.

Net Sales:

~~~tableau
SUM([NetSales])
~~~

Order Count:

~~~tableau
COUNTD([OrderID])
~~~

Units Sold:

~~~tableau
SUM([Quantity])
~~~

Average Order Value:

~~~tableau
IF COUNTD([OrderID]) = 0 THEN
    NULL
ELSE
    SUM([NetSales]) / COUNTD([OrderID])
END
~~~

Các biểu thức trên là ví dụ. Nếu có hoàn trả, hủy đơn, thuế hoặc chiết khấu, định nghĩa Net Sales và Order Count cần tuân theo quy tắc nghiệp vụ đã thống nhất.

### 2.3. Tạo worksheet cho KPI

Tạo riêng từng worksheet:
- KPI - Net Sales.
- KPI - Order Count.
- KPI - Units Sold.
- KPI - Average Order Value.

Mỗi worksheet nên:
- Hiển thị một chỉ số chính.
- Có nhãn ngắn và đơn vị rõ.
- Không chứa header hoặc gridline không cần thiết.
- Có tooltip giải thích nếu cách tính dễ hiểu nhầm.
- Dùng cùng định dạng số giữa các trang.

### 2.4. Tạo worksheet phân tích

Tạo thêm:
- Sales Trend: Order Date theo tháng và Net Sales.
- Sales by Region: Region và Net Sales.
- Sales by Category: Category và Net Sales.
- Order Detail: OrderID, Order Date, Region, Product, Quantity và Net Sales.

Đặt tên worksheet dễ nhận biết. Tránh tên mặc định như Sheet 1 hoặc Sheet 2 khi workbook được bàn giao cho người khác.

### 2.5. Kiểm tra worksheet độc lập

Trước khi đưa lên dashboard:
- Kiểm tra tổng Sales với nguồn.
- Kiểm tra filter mặc định.
- Kiểm tra title, axis, label và tooltip.
- Xác nhận worksheet không chứa dữ liệu thừa.
- Xác định filter nào sẽ được hiển thị trên dashboard.
- Kiểm tra worksheet có hoạt động đúng khi thay đổi kích thước.

Một worksheet hoạt động đúng khi đứng riêng sẽ dễ kiểm tra hơn sau khi ghép vào dashboard.

## 3. Hiểu Tiled và Floating

### 3.1. Tiled — bố trí theo vùng

Tiled đặt đối tượng vào các vùng của dashboard và sắp xếp chúng theo cấu trúc container. Khi thêm đối tượng, Tableau hiển thị vùng thả để chỉ vị trí nó sẽ chiếm.

Tiled phù hợp với:
- Dải KPI.
- Hàng biểu đồ.
- Cột bộ lọc.
- Dashboard có cấu trúc rõ.
- Bố cục cần co giãn theo kích thước thiết bị.

Ưu điểm:
- Dễ tổ chức bằng container.
- Các vùng phối hợp kích thước với nhau.
- Ít chồng lấn.
- Dễ bảo trì khi thêm hoặc bỏ worksheet.

### 3.2. Floating — đặt tự do

Floating cho phép đặt đối tượng tại vị trí và kích thước cụ thể trên canvas. Đối tượng có thể chồng lên hoặc nằm trên đối tượng khác.

Floating phù hợp với:
- Logo.
- Nút điều hướng.
- Chú thích hoặc nhãn nổi.
- Lớp phủ hướng dẫn.
- Thành phần cần vị trí cố định.

Rủi ro:
- Dễ chồng lấn khi kích thước màn hình thay đổi.
- Cần tự kiểm soát vị trí và kích thước.
- Có thể khó bảo trì nếu quá nhiều đối tượng floating.
- Có thể bị cắt khi thiết kế theo một kích thước cố định.

### 3.3. Bảng so sánh

| Tiêu chí | Tiled | Floating |
|---|---|---|
| Cách đặt | Theo vùng và container | Tọa độ/kích thước tự do |
| Co giãn | Phối hợp với bố cục | Cần kiểm soát riêng |
| Chồng lấn | Không phải mục đích chính | Có thể chồng lấn |
| Phù hợp | Cấu trúc chính của dashboard | Thành phần trang trí/điều hướng |
| Bảo trì | Dễ hơn với layout có container | Khó hơn nếu có nhiều lớp |

Dùng Tiled làm nền tảng cho cấu trúc chính. Chỉ dùng Floating khi có lý do rõ ràng và đã kiểm thử trên các kích thước mục tiêu.

### 3.4. Chuyển đổi và kiểm tra

Khi đổi một đối tượng từ Tiled sang Floating hoặc ngược lại:
- Kiểm tra vị trí.
- Kiểm tra kích thước.
- Kiểm tra thứ tự lớp.
- Kiểm tra tương tác và tooltip.
- Xem lại trên Device Preview.

Không chuyển toàn bộ dashboard sang Floating chỉ để kéo các worksheet tự do cho vừa một màn hình.

## 4. Dùng Container để tổ chức worksheet

### 4.1. Vertical Container

Vertical Container xếp các đối tượng theo chiều dọc.

Ví dụ:
- Header.
- Filter row.
- KPI row.
- Analysis row.
- Detail table.

Đặt các vùng này trong một Vertical Container giúp dashboard phát triển theo chiều dọc và giữ thứ tự đọc.

### 4.2. Horizontal Container

Horizontal Container xếp các đối tượng cạnh nhau.

Ví dụ:
- Bốn KPI trong một hàng.
- Sales Trend cạnh Sales by Region.
- Bộ lọc Year, Region và Category trong cùng một hàng.

Horizontal Container giúp các đối tượng chia sẻ chiều rộng của vùng cha.

### 4.3. Cấu trúc container mẫu

~~~text
Dashboard (Tiled)
|
+-- Vertical Container: Main
    |
    +-- Horizontal Container: Header
    |   +-- Text: Sales Overview
    |   +-- Text: Data as of
    |
    +-- Horizontal Container: Filters
    |   +-- Year Filter
    |   +-- Region Filter
    |   +-- Category Filter
    |
    +-- Horizontal Container: KPI Row
    |   +-- KPI Net Sales
    |   +-- KPI Orders
    |   +-- KPI Units
    |   +-- KPI AOV
    |
    +-- Horizontal Container: Analysis Row
    |   +-- Sales Trend
    |   +-- Sales by Region
    |
    +-- Vertical Container: Detail
        +-- Sales by Category
        +-- Order Detail
~~~

Tên container trong sơ đồ là tên gợi ý để người phát triển dễ nhận biết; Tableau cho phép đổi tên đối tượng trong Layout pane tùy phiên bản và loại đối tượng.

### 4.4. Thêm container

Trong Dashboard pane:
1. Chọn Horizontal hoặc Vertical trong Objects.
2. Kéo container vào canvas.
3. Chờ vùng thả được làm nổi bật.
4. Thả container vào vùng mong muốn.
5. Kéo worksheet hoặc object khác vào container.
6. Quan sát đường viền/vùng thả để xác định nó nằm bên trong container hay cạnh container.

Nếu worksheet rơi ra ngoài container, dùng Layout pane để kéo nó vào đúng vị trí hoặc sắp xếp lại cấu trúc.

### 4.5. Lồng container

Có thể lồng Horizontal trong Vertical hoặc ngược lại.

Ví dụ:
- Main là Vertical Container.
- KPI Row là Horizontal Container nằm trong Main.
- Analysis Row là Horizontal Container nằm trong Main.
- Mỗi vùng phân tích có thể có container dọc riêng để giữ title và chart.

Không lồng quá sâu nếu không cần. Container nhiều cấp khiến việc chọn đúng object, điều chỉnh padding và tìm nguyên nhân layout khó hơn.

### 4.6. Phân phối kích thước

Với các đối tượng trong cùng container:
- Điều chỉnh chiều rộng/chiều cao theo vai trò.
- Dùng Distribute Contents Evenly nếu các vùng cần chia đều.
- Dành nhiều diện tích hơn cho biểu đồ cần đọc chi tiết.
- Giữ KPI có kích thước đủ để nhãn và giá trị không bị cắt.

Chia đều không phải lúc nào cũng tốt. Một biểu đồ xu hướng có thể cần rộng hơn một bộ lọc hoặc KPI.

## 5. Quản lý Layout pane

### 5.1. Đọc cấu trúc

Layout pane cho thấy cây phân cấp của các đối tượng trong dashboard. Người thiết kế có thể chọn container, worksheet, text, image hoặc object khác để chỉnh.

Cây bố cục giúp trả lời:
- Worksheet nằm trong container nào?
- Object nào đang là cha?
- Thứ tự hiển thị của các đối tượng là gì?
- Có object floating nào nằm trên object khác?
- Container nào đang chứa quá nhiều phần tử?

### 5.2. Đổi tên object

Đặt tên có ý nghĩa:
- Main Vertical.
- Header Row.
- Filter Row.
- KPI Row.
- Analysis Row.
- Detail Section.

Tên rõ giúp người bàn giao sửa dashboard mà không phải chọn từng object để đoán chức năng.

### 5.3. Sắp xếp lại thứ tự

Trong Layout pane:
1. Chọn object.
2. Kéo object đến vị trí mới trong cây nếu giao diện cho phép.
3. Kiểm tra object có nằm trong đúng container.
4. Quay lại canvas để xác nhận thứ tự trực quan.

Nếu không thể kéo theo ý muốn, có thể xóa object khỏi dashboard rồi thêm lại vào container đúng vị trí. Trước khi xóa, xác nhận đây chỉ là object trên dashboard; không xóa worksheet nguồn khỏi workbook nếu vẫn cần dùng ở nơi khác.

### 5.4. Padding và khoảng cách

Padding tạo khoảng đệm bên trong object hoặc vùng bố cục. Có thể điều chỉnh:
- Top.
- Bottom.
- Left.
- Right.

Dùng padding để:
- Tạo khoảng cách giữa KPI.
- Tránh nhãn chạm sát viền.
- Tách nhóm biểu đồ.
- Giữ bố cục dễ đọc.

Không dùng nhiều Blank object để tạo khoảng trống nếu container spacing hoặc padding đã giải quyết được. Quá nhiều Blank object làm cây layout phức tạp.

### 5.5. Border và background

Dùng border/background có chủ đích:
- Phân nhóm KPI.
- Tách vùng filter khỏi chart.
- Tạo phân cấp thị giác.
- Giữ nền đủ tương phản với chữ và mark.

Không thêm đường viền quanh mọi worksheet nếu làm dashboard nặng và rối. Hãy dùng khoảng trắng, tiêu đề và container để tạo nhóm.

## 6. Chọn kích thước dashboard

### 6.1. Fixed Size

Fixed Size dùng kích thước cụ thể cho dashboard, ví dụ chiều rộng và chiều cao được xác định trước.

Phù hợp khi:
- Dashboard được trình chiếu trên màn hình chuẩn.
- Kích thước embed đã được quy định.
- Cần kiểm soát chính xác vị trí và tỷ lệ.
- Người dùng chủ yếu sử dụng một nhóm kích thước màn hình.

Rủi ro:
- Có thể xuất hiện khoảng trống hoặc thanh cuộn trên màn hình khác.
- Floating objects dễ lệch hoặc bị cắt.
- Text và biểu đồ có thể không còn vừa khi hiển thị ở vùng nhỏ hơn.

### 6.2. Range

Range cho phép xác định kích thước tối thiểu và tối đa trong phạm vi hỗ trợ của Tableau. Dashboard thay đổi trong giới hạn này theo không gian hiển thị.

Phù hợp khi:
- Người xem sử dụng nhiều kích thước màn hình desktop.
- Muốn bố cục co giãn nhưng vẫn kiểm soát giới hạn.
- Không muốn dashboard mở rộng quá rộng hoặc quá hẹp.

Kiểm tra ở cả hai đầu:
- Kích thước nhỏ nhất.
- Kích thước lớn nhất.
- Một hoặc hai kích thước trung gian.

Nếu một worksheet chỉ hoạt động ở đầu lớn nhất, cần sửa container hoặc giảm thông tin ở kích thước nhỏ.

### 6.3. Automatic

Automatic cho Tableau tự điều chỉnh dashboard theo không gian có sẵn.

Phù hợp khi:
- Dashboard cần lấp đầy vùng chứa.
- Môi trường hiển thị thay đổi kích thước thường xuyên.
- Bố cục được thiết kế để co giãn.

Rủi ro:
- Thành phần có thể quá nhỏ khi vùng hiển thị hẹp.
- Một số biểu đồ thay đổi tỷ lệ hoặc nhãn.
- Floating objects có thể khó kiểm soát.

Automatic không tự tạo một thiết kế phone tốt. Với màn hình nhỏ, nên tạo device layout riêng.

### 6.4. Chọn kiểu kích thước

| Nhu cầu | Lựa chọn thường phù hợp |
|---|---|
| Một kích thước màn hình cố định | Fixed |
| Nhiều kích thước desktop có giới hạn | Range |
| Tự lấp đầy vùng hiển thị | Automatic |
| Desktop, tablet và phone có cách đọc khác nhau | Default layout kết hợp Device Designer |

Tên tùy chọn và cách hiển thị kích thước có thể thay đổi theo phiên bản Tableau.

### 6.5. Kiểm tra Fit trong từng worksheet

Fit của worksheet quyết định cách nội dung biểu đồ lấp đầy vùng dashboard:

- Standard: giữ kích thước mark/worksheet theo cách hiển thị mặc định.
- Fit Width: vừa theo chiều rộng.
- Fit Height: vừa theo chiều cao.
- Entire View: vừa cả chiều rộng và chiều cao.

Chọn theo loại biểu đồ:
- Line chart thường có thể dùng Entire View hoặc Fit Width.
- Bảng nhiều cột có thể cần Fit Width và vùng cuộn phù hợp.
- KPI thường cần Entire View để căn giá trị.
- Biểu đồ cần nhãn chi tiết có thể giữ Standard nếu co giãn làm chữ quá nhỏ.

Fit không thay thế việc thiết kế kích thước dashboard và container.

## 7. Thiết kế bố cục cho Desktop

### 7.1. Bố cục ngang

Desktop thường có chiều rộng đủ để đặt:
- Header.
- Filter row.
- KPI row.
- Hai biểu đồ cạnh nhau.
- Bảng chi tiết ở dưới.

Sử dụng Main Vertical Container, bên trong là các Horizontal Container.

### 7.2. Phân bổ không gian

Ví dụ:
- Header: chiều cao nhỏ.
- Filters: một hàng ngắn.
- KPI: bốn cột bằng nhau.
- Analysis: Sales Trend chiếm khoảng 2/3 chiều rộng, Sales by Region chiếm 1/3.
- Detail: toàn chiều rộng phía dưới.

Tỷ lệ chỉ là điểm khởi đầu. Điều chỉnh dựa trên số nhãn, chiều dài tên khu vực, số series và độ rộng bảng.

### 7.3. Đặt filter ở vị trí nhất quán

Bộ lọc chính nên nằm gần đầu trang:
- Year.
- Region.
- Category.

Nếu có filter phụ ít dùng, đặt trong khu vực mở rộng hoặc trang chi tiết. Không để mỗi worksheet có một bản sao filter giống nhau mà không rõ phạm vi tác động.

### 7.4. Giữ tiêu đề và thời điểm dữ liệu

Header nên có:
- Tên dashboard.
- Mô tả ngắn phạm vi.
- Kỳ đang xem hoặc ngày cập nhật dữ liệu.
- Nút điều hướng nếu cần.

Ngày cập nhật cần phản ánh nguồn dữ liệu hoặc thời điểm refresh thực tế. Không dùng ngày hiện tại làm bằng chứng rằng dữ liệu đã được cập nhật.

### 7.5. Tránh quá tải

Không đưa quá nhiều worksheet lên cùng trang. Nếu người xem phải cuộn qua nhiều màn hình để tìm KPI, cân nhắc tách dashboard theo nhiệm vụ:
- Executive Overview.
- Regional Performance.
- Product Performance.
- Order Detail.

Tách trang khi câu hỏi kinh doanh khác nhau, không chỉ vì thiếu chỗ.

## 8. Thiết kế bố cục cho Tablet

### 8.1. Đặc điểm màn hình

Tablet thường hẹp hơn desktop nhưng vẫn có không gian lớn hơn phone. Bố cục hai cột có thể phù hợp ở chế độ landscape; ở portrait có thể cần xếp dọc nhiều thành phần.

Không giả định mọi tablet có cùng tỷ lệ hoặc cách hiển thị. Kiểm tra kích thước mục tiêu và orientation.

### 8.2. Điều chỉnh thứ tự

Một layout tablet có thể:
1. Header.
2. Net Sales và Order Count.
3. Sales Trend.
4. Sales by Region.
5. Category summary.
6. Bộ lọc và chi tiết khi cần.

Nếu thiết bị ở portrait, xếp các biểu đồ thành một cột. Nếu landscape, có thể giữ hai biểu đồ cạnh nhau khi đủ rộng.

### 8.3. Giảm thông tin ít quan trọng

Có thể:
- Ẩn bảng chi tiết dài.
- Bỏ legend trùng lặp.
- Rút gọn nhãn.
- Giảm số KPI.
- Dùng filter đơn giản hơn.
- Chuyển chi tiết sang trang khác.

Không ẩn một filter quan trọng mà không cung cấp cách thay đổi phạm vi dữ liệu khác.

## 9. Thiết kế bố cục cho Phone bằng Device Designer

### 9.1. Mở Device Preview

Trong Tableau Desktop:
1. Mở dashboard.
2. Chọn Device Preview hoặc chức năng preview thiết bị trong Dashboard menu.
3. Chọn loại thiết bị cần xem.
4. Kiểm tra dashboard mặc định trên thiết bị đó.
5. Tạo hoặc chỉnh device layout nếu cần.

Tên menu có thể thay đổi theo phiên bản Tableau. Chức năng Device Designer cho phép xem và tổ chức layout cho các loại thiết bị được hỗ trợ.

### 9.2. Tạo Phone Layout

Trong Device Designer:
1. Chọn Phone.
2. Tạo hoặc chỉnh Phone Layout.
3. Xem danh sách các dashboard items có thể đưa vào layout.
4. Thêm worksheet cần thiết.
5. Sắp xếp theo thứ tự đọc từ trên xuống.
6. Điều chỉnh kích thước và định dạng.
7. Ẩn các thành phần không cần trên phone.
8. Kiểm tra preview sau mỗi thay đổi.

Device layout có thể dùng một tập worksheet và thứ tự khác với dashboard mặc định. Điều này hữu ích vì người dùng phone thường cần một luồng ngắn và thao tác chạm đơn giản.

### 9.3. Chọn nội dung cho phone

Một layout phone có thể chỉ giữ:
1. Tiêu đề và kỳ dữ liệu.
2. KPI Net Sales.
3. KPI Order Count.
4. Sales Trend.
5. Sales by Region.
6. Nút mở chi tiết hoặc điều hướng sang dashboard khác.

Bảng chi tiết dài và nhiều bộ lọc có thể chuyển sang trang riêng nếu không cần dùng thường xuyên trên phone.

### 9.4. Sắp xếp theo chiều dọc

Trên phone:
- Ưu tiên một cột.
- Đặt KPI quan trọng lên trước.
- Đặt biểu đồ xu hướng sau KPI.
- Đặt so sánh khu vực tiếp theo.
- Đưa bảng dài xuống cuối hoặc sang trang riêng.
- Hạn chế nhiều vùng cạnh nhau khiến chữ và mark quá nhỏ.

Không chỉ thu nhỏ desktop layout. Nếu bốn KPI cạnh nhau trên desktop, phone có thể xếp chúng thành hai hàng hoặc chỉ giữ KPI quan trọng nhất.

### 9.5. Tối ưu thao tác chạm

Người dùng phone tương tác bằng ngón tay:
- Nút và filter cần đủ lớn.
- Tránh đặt nhiều control sát nhau.
- Không phụ thuộc hover tooltip để truyền thông tin bắt buộc.
- Hạn chế menu thả xuống dài.
- Giữ thao tác lọc và quay lại đơn giản.

Nếu tooltip chứa định nghĩa KPI quan trọng, hãy đưa thông tin đó vào subtitle hoặc chú thích hiển thị.

### 9.6. Kiểm tra Phone Layout sau publish

Preview trong Desktop là bước đầu. Sau publish:
- Mở workbook trên Tableau Mobile hoặc thiết bị được hỗ trợ.
- Kiểm tra đăng nhập và quyền.
- Kiểm tra filter và actions.
- Kiểm tra cuộn dọc.
- Kiểm tra chữ, nhãn, tooltip và vùng chạm.
- Kiểm tra layout được chọn đúng cho thiết bị.

Cách hiển thị thực tế có thể phụ thuộc phiên bản ứng dụng, thiết bị và cấu hình Tableau Server/Cloud.

## 10. Filter, Action và Navigation trên dashboard

### 10.1. Filter card

Khi hiển thị filter:
1. Chọn worksheet hoặc filter field.
2. Chọn Show Filter.
3. Đặt filter card vào container phù hợp.
4. Chọn kiểu control phù hợp như single value, multiple values hoặc range.
5. Đặt title dễ hiểu.
6. Xác định filter áp dụng cho worksheet nào.

Không phải filter của một worksheet tự động điều khiển mọi worksheet khác. Dùng Apply to Worksheets để chọn phạm vi phù hợp.

### 10.2. Apply to Worksheets

Tùy nhu cầu, filter có thể áp dụng:
- Chỉ worksheet hiện tại.
- Các worksheet dùng cùng data source.
- Các worksheet được chọn.
- Các worksheet liên quan theo cấu hình.

Trước khi bàn giao, kiểm tra filter Year hoặc Region có thực sự tác động đến các KPI và biểu đồ cần thiết hay không.

### 10.3. Filter Action

Dashboard Filter Action cho phép chọn mark ở một worksheet để lọc worksheet khác.

Ví dụ:
- Chọn Miền Nam trên Sales by Region.
- Sales Trend hoặc Sales by Category được lọc theo Miền Nam.

Thiết lập trong Dashboard → Actions → Add Action → Filter. Chọn source sheet, target sheet và hành vi khi selection được xóa.

Kiểm tra:
- Source và target đúng.
- Các trường dùng để truyền filter khớp.
- Clearing selection có hành vi phù hợp.
- Người dùng hiểu vì sao các biểu đồ khác thay đổi.

### 10.4. Highlight Action

Highlight Action làm nổi bật các mark liên quan khi người dùng chọn một giá trị. Nó phù hợp khi muốn giữ toàn bộ dữ liệu trên chart nhưng nhấn mạnh nhóm được chọn.

Ví dụ, chọn một Category để làm nổi bật Category đó trên biểu đồ Region.

### 10.5. Navigation

Dùng Navigation button hoặc đối tượng điều hướng phù hợp để chuyển giữa:
- Sales Overview.
- Regional Detail.
- Product Detail.
- Order Detail.

Tên nút nên mô tả đích đến. Nếu người dùng có thể quay lại, đặt Back hoặc đường dẫn điều hướng rõ ràng theo khả năng của phiên bản Tableau.

Không dùng dashboard action thay cho bảo mật. Filter và navigation không thay thế quyền truy cập dữ liệu hoặc row-level security ở nguồn.

## 11. Hiệu năng và khả năng đọc

### 11.1. Giảm số worksheet cần tải

Mỗi worksheet có thể tạo truy vấn riêng. Dashboard có quá nhiều worksheet, filter và action có thể làm tăng thời gian tải.

Đánh giá:
- Worksheet nào thực sự cần trên trang đầu?
- Có worksheet trùng thông tin không?
- Có thể gộp KPI vào một view phù hợp không?
- Bảng chi tiết có thể chuyển sang trang riêng không?
- Có filter card nào đang tạo truy vấn không cần thiết?

Không gộp worksheet nếu làm giảm khả năng đọc hoặc gây khó bảo trì.

### 11.2. Giảm mark và độ phức tạp

Một biểu đồ với hàng nghìn mark có thể chậm và khó đọc. Cân nhắc:
- Giảm cấp độ chi tiết mặc định.
- Dùng filter khoảng thời gian.
- Giới hạn số nhóm bằng Top N nếu đúng mục tiêu.
- Chuyển dữ liệu giao dịch sang trang detail.
- Tối ưu calculated field và truy vấn nguồn.

Không cắt bỏ dữ liệu quan trọng chỉ để đạt tốc độ mà không nêu rõ phạm vi.

### 11.3. Dùng Performance Recording

Nếu dashboard chậm:
- Dùng Performance Recording trong Tableau Desktop nếu phiên bản hỗ trợ.
- Xác định worksheet hoặc query tốn thời gian.
- Kiểm tra nguồn dữ liệu và calculated field.
- Đo lại sau khi tối ưu.

Thiết kế layout tốt giúp người dùng đọc dễ hơn, nhưng không tự động làm truy vấn nhanh hơn.

### 11.4. Tương phản và chữ

Kiểm tra:
- Cỡ chữ trên desktop và phone.
- Tương phản chữ/nền.
- Màu không phải cách duy nhất để truyền ý nghĩa.
- Tiêu đề có rõ và ngắn không.
- Nhãn trục có bị cắt không.
- Số liệu có đơn vị không.
- Màu biểu đồ có nhất quán giữa worksheet không.

### 11.5. Tránh quá nhiều màu và đường viền

Dùng màu để mã hóa ý nghĩa:
- Màu nhấn cho KPI quan trọng.
- Màu trung tính cho nền.
- Cùng một Region dùng cùng màu trên các biểu đồ nếu có thể.

Không dùng mỗi worksheet một bảng màu không liên quan. Người xem sẽ khó nhận ra cùng một nhóm qua các view.

## 12. Kiểm thử trước khi publish

### 12.1. Kiểm tra trên các kích thước

Tạo bộ kích thước thử:
- Desktop nhỏ.
- Desktop lớn.
- Tablet landscape.
- Tablet portrait.
- Phone.

Với mỗi kích thước:
- Không có object bị cắt.
- Không có text chồng lên chart.
- Không có filter bị khuất.
- Không có vùng trống bất thường.
- Thứ tự đọc hợp lý.
- Nút và filter thao tác được.

### 12.2. Kiểm tra filter và action

Thử:
- Year = 2025.
- Region = Miền Nam.
- Category = Thiết bị.
- Chọn một mark trên Sales by Region.
- Xóa selection.
- Điều hướng sang Regional Detail rồi quay lại.

Xác nhận KPI, biểu đồ và bảng chi tiết cùng phản ánh đúng phạm vi filter theo thiết kế.

### 12.3. Kiểm tra số liệu

Đối soát:
- Net Sales trên KPI với tổng từ nguồn.
- Order Count với số OrderID duy nhất.
- Sales Trend với tổng theo tháng.
- Sales by Region với tổng theo khu vực.
- Order Detail với tổng đơn tương ứng.

Đảm bảo định nghĩa KPI và cách lọc không khác nhau giữa các worksheet.

### 12.4. Kiểm tra quyền và dữ liệu nhạy cảm

Nếu dashboard có dữ liệu theo khu vực hoặc khách hàng:
- Kiểm tra quyền xem workbook.
- Kiểm tra quyền truy cập nguồn và project.
- Kiểm tra user filters hoặc row-level security nếu có.
- Thử bằng tài khoản/role đại diện.
- Xác nhận export/download theo chính sách.

Ẩn worksheet hoặc filter card không phải cơ chế bảo mật.

### 12.5. Kiểm tra khi publish

Trước khi publish:
1. Lưu workbook.
2. Kiểm tra data source credentials hoặc extract refresh theo môi trường.
3. Xác định project và quyền người xem.
4. Publish lên Tableau Server hoặc Tableau Cloud.
5. Mở workbook đã publish.
6. Kiểm tra dashboard và device layout trên môi trường thật.
7. Xác nhận extract, connection và filter hoạt động.

Không giả định dashboard hiển thị giống hệt Desktop sau publish. Môi trường, quyền, kết nối và kích thước embed có thể làm khác kết quả.

## 13. Bàn giao dashboard cho người sử dụng

### 13.1. Thông tin bàn giao tối thiểu

Tài liệu bàn giao nên có:
- Tên dashboard và mục đích.
- Đối tượng sử dụng.
- Định nghĩa KPI.
- Nguồn dữ liệu.
- Thời điểm cập nhật dữ liệu.
- Các filter chính và phạm vi áp dụng.
- Cách dùng Filter Action và Navigation.
- Thiết bị/layout được hỗ trợ.
- Người liên hệ khi có lỗi.

### 13.2. Ghi rõ khác biệt theo thiết bị

Ví dụ:

| Thành phần | Desktop | Tablet | Phone |
|---|---|---|---|
| KPI | 4 KPI cùng hàng | 2 KPI mỗi hàng | 1–2 KPI ưu tiên |
| Sales Trend | Cạnh Sales by Region | Có thể xếp dọc | Một biểu đồ toàn chiều rộng |
| Sales by Category | Hiển thị | Hiển thị nếu đủ chỗ | Có thể chuyển trang |
| Order Detail | Bảng phía dưới | Rút gọn hoặc trang riêng | Mở qua navigation |
| Filters | Một hàng | Nhóm gọn | Giữ filter quan trọng |

Bảng là ví dụ thiết kế. Chọn nội dung thực tế theo nhu cầu người dùng và kích thước thiết bị mục tiêu.

### 13.3. Hướng dẫn đọc dashboard

Giải thích:
- KPI nào là tổng, KPI nào là trung bình.
- Thời gian dữ liệu được cập nhật đến khi nào.
- Bộ lọc nào đang áp dụng.
- Cách xóa selection.
- Cách chuyển sang trang chi tiết.
- Vì sao số liệu có thể thay đổi khi lọc.

### 13.4. Quản lý phiên bản

Khi cập nhật:
- Ghi phiên bản hoặc ngày thay đổi.
- Nêu worksheet hoặc KPI đã sửa.
- Kiểm thử desktop và phone.
- Kiểm tra action/filter bị ảnh hưởng.
- Thông báo thay đổi quan trọng theo quy trình nội bộ.

Không publish thay đổi chỉ vì desktop preview đẹp; cần kiểm tra các device layout đã cấu hình.

## 14. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Kéo worksheet trực tiếp không dùng container | Khó kiểm soát kích thước và thứ tự | Dùng Vertical/Horizontal Container |
| Dùng quá nhiều Floating object | Layout dễ lệch khi đổi màn hình | Dùng Tiled cho cấu trúc chính |
| Lồng container quá sâu | Khó bảo trì | Giữ cây layout đơn giản |
| Chia đều mọi worksheet | Biểu đồ quan trọng bị quá hẹp | Phân bổ theo mức ưu tiên |
| Dùng Fixed cho mọi kích thước | Có thể bị cắt trên màn hình khác | Dùng Range/Automatic hoặc device layout |
| Nghĩ Automatic tự tạo phone layout tốt | Chữ và chart quá nhỏ | Tạo Phone Layout riêng |
| Chỉ preview desktop | Bỏ sót lỗi trên tablet/phone | Kiểm tra Device Designer và thiết bị thật |
| Giữ tất cả worksheet trên phone | Người dùng phải cuộn quá nhiều | Ưu tiên KPI và chart quan trọng |
| Filter chỉ áp dụng một worksheet | KPI và chart không đồng bộ | Kiểm tra Apply to Worksheets |
| Action truyền sai field | Chọn Region nhưng view không lọc đúng | Kiểm tra source/target và field mapping |
| Không xử lý clearing selection | Dashboard giữ filter ngoài ý muốn | Cấu hình hành vi khi bỏ chọn |
| Dùng hover tooltip cho nội dung bắt buộc | Người dùng phone không tiếp cận được | Hiển thị trực tiếp subtitle/label |
| Quá nhiều worksheet cùng tải | Dashboard chậm | Giảm view dư thừa và đo performance |
| Ẩn sheet để bảo mật | Dữ liệu vẫn có thể truy cập qua nguồn khác | Dùng quyền và row-level security |
| Không đối soát KPI sau khi ghép | Các worksheet cho kết quả không đồng nhất | Kiểm tra cùng định nghĩa và filter context |
| Publish nhưng không kiểm tra môi trường thật | Khác biệt credentials, quyền hoặc layout | Mở workbook đã publish và test lại |

## 15. Tình huống thực hành: bàn giao Sales Overview cho ba thiết bị

Một nhóm BI bàn giao dashboard cho giám đốc và quản lý khu vực.

Dashboard có:
- Net Sales.
- Order Count.
- Units Sold.
- Average Order Value.
- Sales Trend theo tháng.
- Sales by Region.
- Sales by Category.
- Order Detail.

Yêu cầu:
- Desktop hiển thị đủ KPI, hai biểu đồ chính và bảng chi tiết.
- Tablet giữ KPI và biểu đồ quan trọng, có thể xếp dọc khi portrait.
- Phone ưu tiên Net Sales, Order Count, Sales Trend và Sales by Region.
- Người xem có thể lọc Year và Region.
- Chọn một Region sẽ lọc biểu đồ liên quan.
- Order Detail mở qua nút điều hướng hoặc trang riêng.

Thiết kế đề xuất:

**Desktop**
- Main Vertical Container.
- Header và Filter Row.
- KPI Row gồm bốn worksheet.
- Analysis Row gồm Sales Trend rộng hơn Sales by Region.
- Detail Section chứa Sales by Category và Order Detail.

**Tablet**
- Header.
- KPI chia hai cột.
- Sales Trend toàn chiều rộng.
- Sales by Region.
- Sales by Category nếu đủ không gian.
- Order Detail chuyển sang trang riêng.

**Phone**
- Header rút gọn.
- Net Sales.
- Order Count.
- Sales Trend.
- Sales by Region.
- Nút mở chi tiết.

Kiểm thử:
1. Chọn Year = 2026.
2. Chọn Region = Miền Nam.
3. Xác nhận KPI và biểu đồ phản ánh đúng filter.
4. Chọn mark Miền Nam trên Sales by Region.
5. Kiểm tra Filter Action.
6. Xóa selection và kiểm tra trạng thái trở về.
7. Mở Order Detail.
8. Kiểm tra desktop, tablet và phone.
9. Đối soát KPI với nguồn.
10. Publish và kiểm tra lại trên môi trường đích.

## 16. Bài tập thực hành

Dùng tình huống Sales Overview ở mục 15.

**Câu 1.** Nêu thứ tự thông tin phù hợp cho dashboard dành cho giám đốc kinh doanh.

**Câu 2.** Phân biệt Tiled và Floating. Chọn kiểu cho cấu trúc dashboard chính và giải thích.

**Câu 3.** Vẽ cây container gồm Header, Filters, KPI Row, Analysis Row và Detail Section.

**Câu 4.** Khi nào dùng Horizontal Container và khi nào dùng Vertical Container?

**Câu 5.** Giải thích vai trò của Layout pane và cách đổi thứ tự worksheet.

**Câu 6.** So sánh Fixed, Range và Automatic.

**Câu 7.** Chọn Fit cho KPI, line chart và bảng chi tiết. Giải thích lựa chọn.

**Câu 8.** Thiết kế desktop layout với bốn KPI và hai biểu đồ chính.

**Câu 9.** Điều chỉnh layout cho tablet landscape và portrait.

**Câu 10.** Chọn worksheet cần giữ trên phone và giải thích thứ tự.

**Câu 11.** Mô tả cách tạo Phone Layout trong Device Designer.

**Câu 12.** Phân biệt Apply to Worksheets và Dashboard Filter Action.

**Câu 13.** Nêu cách kiểm tra clearing selection của Filter Action.

**Câu 14.** Đề xuất các kiểm thử về KPI, quyền, hiệu năng và publish.

### Gợi ý tự đối chiếu

1. Header và kỳ dữ liệu → filter → KPI → xu hướng → so sánh khu vực → chi tiết.
2. Tiled theo vùng/container, Floating đặt tự do; dùng Tiled làm cấu trúc chính và Floating cho nút/logo khi cần.
3. Main Vertical chứa Header, Filter Row, KPI Row, Analysis Row và Detail Section.
4. Horizontal xếp cạnh nhau; Vertical xếp trên dưới.
5. Layout pane hiển thị cây object; dùng để chọn, kiểm tra cha-con và sắp xếp lại object.
6. Fixed dùng kích thước xác định; Range cho khoảng min/max; Automatic tự lấp vùng có sẵn.
7. KPI thường Entire View; line chart Entire View hoặc Fit Width; bảng rộng có thể Fit Width hoặc giữ chế độ cuộn phù hợp.
8. Header, Filter Row, KPI Row bốn cột; Analysis Row với Sales Trend rộng hơn Sales by Region; Detail ở dưới.
9. Landscape có thể giữ hai cột; portrait nên xếp dọc và giảm worksheet phụ.
10. Giữ Header, Net Sales, Order Count, Sales Trend, Sales by Region và nút mở chi tiết.
11. Mở Device Preview, chọn Phone, tạo/chỉnh layout, thêm worksheet, sắp xếp, điều chỉnh và kiểm tra preview.
12. Apply to Worksheets quyết định filter card áp dụng tới worksheet nào; Filter Action truyền filter khi chọn mark từ source sheet sang target sheet.
13. Cấu hình hành vi clearing selection, chọn mark rồi bỏ chọn và xác nhận target trở về đúng phạm vi.
14. Đối soát KPI, test role, test filter/action, xem nhiều kích thước, đo thời gian tải và mở workbook đã publish.

### Checklist nghiệm thu dashboard Tableau theo thiết bị

- [ ] Dashboard có mục tiêu và người dùng chính rõ.
- [ ] Worksheet được chọn theo câu hỏi kinh doanh.
- [ ] Tiled được dùng cho cấu trúc chính khi phù hợp.
- [ ] Floating chỉ dùng cho thành phần cần vị trí tự do.
- [ ] Có Horizontal/Vertical Container với cấu trúc dễ bảo trì.
- [ ] Layout pane có tên object dễ hiểu.
- [ ] Padding, spacing và phân phối kích thước hợp lý.
- [ ] Đã chọn Fixed, Range hoặc Automatic theo môi trường hiển thị.
- [ ] Fit của từng worksheet phù hợp với nội dung.
- [ ] Desktop layout không có object bị cắt hoặc chồng lấn.
- [ ] Tablet layout đã được kiểm tra ở orientation mục tiêu.
- [ ] Phone layout được tổ chức riêng theo thứ tự ưu tiên.
- [ ] Filter card có phạm vi Apply to Worksheets đúng.
- [ ] Dashboard actions có source, target và clearing behavior đúng.
- [ ] Navigation button dẫn đến đúng trang.
- [ ] Nội dung bắt buộc không chỉ nằm trong hover tooltip.
- [ ] Chữ, màu, tương phản và nhãn đọc được trên màn hình nhỏ.
- [ ] Đã kiểm tra hiệu năng và số lượng worksheet.
- [ ] KPI và tổng dữ liệu được đối soát.
- [ ] Quyền truy cập và bảo mật được kiểm tra theo người dùng.
- [ ] Workbook đã publish được mở và kiểm tra trên môi trường đích.
- [ ] Có tài liệu bàn giao về KPI, nguồn, filter, layout và owner.

**Ghi nhớ:** Hãy sắp xếp dashboard theo thứ tự câu hỏi kinh doanh, dùng container để giữ cấu trúc và Tiled cho phần bố cục chính. Kích thước Fixed, Range hoặc Automatic quyết định cách dashboard phản ứng với vùng hiển thị; Device Designer giúp tạo trải nghiệm riêng cho tablet và phone. Luôn kiểm tra filter/action, số liệu, quyền và layout trên thiết bị thật trước khi bàn giao.
