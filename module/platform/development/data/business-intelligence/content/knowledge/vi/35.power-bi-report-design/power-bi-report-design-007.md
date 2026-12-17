# Dùng drill-down theo phân cấp và drill-through tới chi tiết đơn hàng

Một báo cáo Power BI tốt cho phép người xem đi từ bức tranh tổng quan tới nguyên nhân của một con số. Khi doanh thu theo năm giảm, người dùng có thể drill-down xuống quý, tháng và ngày để tìm giai đoạn thay đổi. Khi thấy một đơn hàng có giá trị bất thường, họ có thể drill-through sang trang chi tiết để xem từng dòng sản phẩm của đúng đơn đó.

**Drill-down** và **drill-through** đều hỗ trợ khám phá dữ liệu nhưng giải quyết hai nhu cầu khác nhau. Drill-down di chuyển giữa các cấp độ trong một hierarchy ngay trên visual hiện tại. Drill-through chuyển người dùng sang một trang báo cáo khác, mang theo ngữ cảnh của điểm dữ liệu được chọn, chẳng hạn OrderID, khách hàng hoặc khu vực.

Bài này xây dựng ba hierarchy cho ngày, sản phẩm và địa lý; sau đó tạo trang Order Details để xem các dòng sản phẩm của một đơn hàng. Ta sẽ thiết lập trường drill-through, giữ các bộ lọc liên quan, thêm nút quay lại và kiểm tra các trường hợp nguồn không có đủ ngữ cảnh để mở đúng chi tiết.

Trong module **BUSINESS_INTELLIGENCE**, thiết kế tương tác phải giúp người dùng trả lời câu hỏi kinh doanh nhanh và đúng. Drill-down hỗ trợ phân tích theo cấp độ; drill-through hỗ trợ kiểm tra chi tiết và giải thích kết quả tổng hợp. Cả hai cần dựa trên mô hình dữ liệu, hierarchy và bộ lọc được thiết kế có chủ đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt drill-down, drill-up, expand, go to next level và drill-through.
2. Tạo hierarchy ngày, sản phẩm và địa lý để phân tích từ tổng quát đến chi tiết.
3. Sắp xếp các cấp độ hierarchy theo đúng thứ tự nghiệp vụ.
4. Tạo trang drill-through để xem chi tiết đơn hàng theo OrderID.
5. Cấu hình Drill-through fields và Keep all filters.
6. Thiết kế visual nguồn có đủ ngữ cảnh để mở đúng trang đích.
7. Thêm nút Back và tổ chức trải nghiệm điều hướng.
8. Phân biệt drill-through theo OrderID với drill-through theo khu vực hoặc sản phẩm.
9. Kiểm tra tác động của relationship, RLS, bộ lọc và hiệu năng.
10. Xây checklist nghiệm thu luồng khám phá từ tổng quan đến chi tiết.

## 1. Phân biệt các kiểu tương tác

### 1.1. Drill-down

Drill-down là đi xuống cấp độ chi tiết hơn trong cùng một hierarchy và visual.

Ví dụ hierarchy ngày:

**Year → Quarter → Month → Date**

Khi biểu đồ đang hiển thị doanh thu theo Year, người dùng có thể chọn năm 2026 rồi drill xuống Quarter, tiếp tục xuống Month và Date.

Ví dụ hierarchy sản phẩm:

**Category → Subcategory → ProductName**

Người dùng bắt đầu ở Category, chọn một nhóm hàng rồi xem các nhóm con và sản phẩm thuộc nhóm đó.

Kết quả vẫn nằm trên visual hiện tại. Visual được tính lại theo cấp độ và ngữ cảnh đang chọn.

### 1.2. Drill-up

Drill-up quay từ cấp độ chi tiết về cấp độ tổng quát trước đó.

Ví dụ đang xem doanh thu theo từng ProductName, người dùng có thể drill-up về Subcategory hoặc Category.

Drill-up hữu ích khi người dùng đã tìm được chi tiết cần kiểm tra và muốn quay lại bức tranh tổng thể trong cùng visual.

### 1.3. Expand hoặc expand all down one level

Expand hiển thị thêm cấp con nhưng vẫn giữ cấp cha trong cấu trúc phân cấp.

Ví dụ Matrix có hierarchy Category → Subcategory. Khi expand Category, Matrix hiển thị các Subcategory bên dưới từng Category, vẫn giữ nhãn Category làm nhóm cha.

Điều này khác với drill xuống hoàn toàn: khi chuyển hẳn sang cấp Subcategory, visual có thể chỉ còn các nhóm con mà không hiển thị cấu trúc cha như khi expand.

### 1.4. Go to next level

Go to next level chuyển toàn bộ visual xuống cấp tiếp theo của hierarchy.

Ví dụ biểu đồ doanh thu đang hiển thị tất cả Category. Chọn Go to next level sẽ hiển thị tất cả Subcategory, thay vì chỉ đi xuống một Category được chọn.

### 1.5. Drill-through

Drill-through điều hướng sang một trang báo cáo khác và chuyển theo giá trị trường được chọn.

Ví dụ người xem chọn OrderID O1001 trong bảng tổng hợp, nhấp phải và chọn Drill through → Order Details. Trang đích nhận bộ lọc OrderID = O1001 rồi hiển thị các dòng sản phẩm thuộc đơn đó.

Drill-through thay đổi trang báo cáo và thường dùng để xem bảng chi tiết, KPI bổ sung, lịch sử giao dịch hoặc thông tin vận hành.

### 1.6. Bảng so sánh

| Tương tác | Vị trí | Ngữ cảnh được dùng | Mục đích |
|---|---|---|---|
| Drill-down | Cùng visual | Cấp hiện tại của hierarchy | Xem cấp chi tiết hơn |
| Drill-up | Cùng visual | Cấp cha của hierarchy | Quay lại tổng quan |
| Expand | Cùng visual | Cấp cha và cấp con | Mở rộng cấu trúc |
| Go to next level | Cùng visual | Toàn bộ dữ liệu của cấp tiếp theo | Chuyển cả visual xuống cấp dưới |
| Drill-through | Trang báo cáo khác | Trường drill-through và các filter được giữ | Xem chi tiết theo điểm dữ liệu |

Không nhầm drill-through với cross-filter hoặc cross-highlight. Cross-filter và cross-highlight tác động lên visual khác trong trang hiện tại; drill-through điều hướng sang một trang đích.

## 2. Mô hình dữ liệu cho ví dụ

### 2.1. Mô hình sao

Bài sử dụng FactSales ở grain một dòng cho một dòng sản phẩm trong đơn hàng:

- DimDate: một dòng mỗi ngày.
- DimProduct: một dòng mỗi sản phẩm.
- DimRegion: một dòng mỗi khu vực.
- DimCustomer: một dòng mỗi khách hàng.
- FactSales: một dòng mỗi OrderID và ProductID trong đơn.

~~~text
DimDate       (1) -------- (*) FactSales
DimProduct    (1) -------- (*) FactSales
DimRegion     (1) -------- (*) FactSales
DimCustomer   (1) -------- (*) FactSales
~~~

Các relationship active, một-nhiều và lọc một chiều từ dimension sang FactSales.

OrderID có thể lặp trong FactSales vì một đơn hàng có nhiều dòng sản phẩm. Đây là điểm quan trọng khi thiết kế trang Order Details: một OrderID được truyền vào trang đích, còn bảng chi tiết hiển thị tất cả các dòng fact của đơn đó.

### 2.2. Dữ liệu FactSales

| OrderID | OrderDate | ProductID | RegionKey | CustomerKey | Quantity | NetSalesVND |
|---|---|---|---|---|---:|---:|
| O1001 | 02/11/2026 | P01 | R01 | C01 | 2 | 400.000 |
| O1001 | 02/11/2026 | P02 | R01 | C01 | 1 | 300.000 |
| O1002 | 04/11/2026 | P03 | R02 | C02 | 1 | 500.000 |
| O1003 | 02/12/2026 | P01 | R01 | C01 | 3 | 600.000 |
| O1004 | 03/12/2026 | P04 | R02 | C03 | 1 | 250.000 |

### 2.3. Dimension sản phẩm

| ProductID | Category | Subcategory | ProductName |
|---|---|---|---|
| P01 | Thiết bị | Laptop | Laptop 14 inch |
| P02 | Phụ kiện | Thiết bị ngoại vi | Chuột không dây |
| P03 | Thiết bị | Màn hình | Màn hình 24 inch |
| P04 | Phụ kiện | Bàn phím | Bàn phím cơ |

Tạo hierarchy Product hierarchy:

**Category → Subcategory → ProductName**

ProductID giữ vai trò khóa định danh và có thể ẩn khỏi report view nếu người làm báo cáo chỉ cần các nhãn nghiệp vụ.

### 2.4. Dimension địa lý

| RegionKey | Country | Region | City |
|---|---|---|---|
| R01 | Việt Nam | Miền Nam | TP. Hồ Chí Minh |
| R02 | Việt Nam | Miền Bắc | Hà Nội |

Tạo hierarchy Geography hierarchy:

**Country → Region → City**

Nếu tổ chức có thêm cấp tỉnh, quận hoặc cửa hàng, hãy thêm theo cấu trúc nghiệp vụ và bảo đảm mỗi cấp có quan hệ cha-con rõ ràng.

### 2.5. Dimension khách hàng

| CustomerKey | CustomerName |
|---|---|
| C01 | An |
| C02 | Bình |
| C03 | Chi |

CustomerKey phải duy nhất trong DimCustomer. Các thuộc tính hiển thị như CustomerName được dùng trong visual; khóa kỹ thuật có thể ẩn nếu không cần kéo trực tiếp.

### 2.6. Measure cơ sở

Tạo các explicit measure:

~~~dax
Net Sales =
SUM ( FactSales[NetSalesVND] )
~~~

~~~dax
Units Sold =
SUM ( FactSales[Quantity] )
~~~

~~~dax
Order Count =
DISTINCTCOUNT ( FactSales[OrderID] )
~~~

Với dữ liệu mẫu:

- O1001 có hai dòng sản phẩm, tổng 700.000 VND.
- O1002 có một dòng, tổng 500.000 VND.
- O1003 có một dòng, tổng 600.000 VND.
- O1004 có một dòng, tổng 250.000 VND.

Tổng Net Sales là 2.050.000 VND và Order Count là 4 đơn.

## 3. Tạo hierarchy cho drill-down

### 3.1. Hierarchy ngày

Trong DimDate, tạo các trường:

- Year.
- Quarter.
- Month.
- Date.

Tạo Date hierarchy theo thứ tự:

**Year → Quarter → Month → Date**

Nếu dùng MonthName, hãy thiết lập Sort by column theo MonthNumber. Nếu báo cáo hiển thị qua nhiều năm, dùng YearMonth và sort theo YearMonthKey để tránh gộp các tháng cùng tên của nhiều năm.

Nên dùng DimDate riêng trong semantic model dùng chung thay vì phụ thuộc hoàn toàn vào Auto date/time hierarchy được tạo tự động cho từng cột ngày.

### 3.2. Hierarchy sản phẩm

Trong Model view hoặc Fields/Data pane:

1. Nhấp phải Category trong DimProduct.
2. Chọn Create hierarchy.
3. Đổi tên thành Product hierarchy.
4. Thêm Subcategory sau Category.
5. Thêm ProductName ở cuối.
6. Kiểm tra thứ tự cấp độ.

Hierarchy phải đi từ nhóm tổng quát đến sản phẩm cụ thể. Không đặt ProductID lên trước Category nếu mục tiêu của người dùng là khám phá danh mục.

### 3.3. Hierarchy địa lý

Tạo Geography hierarchy:

1. Country.
2. Region.
3. City.

Kiểm tra mỗi City thuộc đúng Region và Country. Nếu tên thành phố có thể trùng ở nhiều vùng, giữ khóa định danh đầy đủ trong dimension để quan hệ không bị nhập nhằng.

### 3.4. Hierarchy không thay thế relationship

Hierarchy chỉ tổ chức đường drill. Nó không tự tạo quan hệ giữa dimension và fact.

Nếu người dùng drill xuống ProductName nhưng số liệu bị lặp hoặc thiếu, kiểm tra:
- Khóa ProductID có duy nhất trong DimProduct không.
- Relationship có active không.
- Cardinality có đúng một-nhiều không.
- Hướng lọc có truyền từ DimProduct sang FactSales không.
- ProductName có bị trùng hoặc thiếu mapping không.

### 3.5. Kiểm tra cấp độ và sort

Trước khi đưa hierarchy vào visual:
- Sắp xếp tháng theo MonthNumber.
- Sắp xếp quý theo QuarterNumber.
- Sắp xếp YearMonth theo YearMonthKey.
- Đảm bảo mỗi nhãn hiển thị ánh xạ nhất quán tới một sort key.
- Dùng tên cấp độ dễ hiểu với report author.

## 4. Sử dụng drill-down trên biểu đồ

### 4.1. Tạo biểu đồ doanh thu theo Date hierarchy

1. Tạo Clustered column chart.
2. Đưa Date hierarchy vào X-axis.
3. Đưa [Net Sales] vào Y-axis.
4. Chọn cấp Year để xem doanh thu theo năm.
5. Bật drill controls ở phần đầu visual nếu chưa hiển thị.

Trên visual, Power BI cung cấp các thao tác drill tùy loại visual và cấu hình:

- Drill down: bật chế độ chọn một điểm dữ liệu để đi xuống cấp con.
- Go to next level: chuyển toàn bộ visual xuống cấp kế tiếp.
- Expand all down one level: hiển thị cấp con đồng thời giữ nhóm cha.
- Drill up: quay về cấp cha.

Tên và vị trí biểu tượng có thể khác theo phiên bản Power BI Desktop.

### 4.2. Drill xuống một năm cụ thể

Giả sử biểu đồ đang hiển thị Year:

1. Bật Drill down.
2. Chọn cột năm 2026.
3. Visual chuyển xuống Quarter của năm 2026.
4. Chọn quý cần xem để tiếp tục xuống Month.
5. Tiếp tục đến Date nếu cần tìm ngày cụ thể.

Khi drill theo một điểm dữ liệu, phạm vi chọn được giữ làm ngữ cảnh cho cấp dưới. Người dùng có thể drill-up để quay lại.

### 4.3. Go to next level cho toàn bộ dữ liệu

Nếu muốn chuyển cả biểu đồ từ Year sang Quarter:
1. Chọn Go to next level.
2. Power BI hiển thị các quý của tập dữ liệu đang lọc.
3. Không cần chọn riêng một cột năm trước khi chuyển.

Cách này hữu ích khi người xem muốn so sánh mọi quý trong phạm vi filter hiện tại.

### 4.4. Expand để giữ cấp cha

Nếu muốn xem từng Quarter bên dưới từng Year:
1. Chọn Expand all down one level.
2. Visual giữ cấu trúc nhóm năm và mở các quý bên dưới.
3. Người dùng có thể so sánh quý giữa các năm mà vẫn biết quý thuộc năm nào.

Đây thường là cách dễ đọc khi cần so sánh nhiều nhánh hierarchy trên cùng một biểu đồ hoặc Matrix.

### 4.5. Drill-down trong Matrix

Với Matrix:

- Rows: Product hierarchy.
- Values: Net Sales, Units Sold.
- Bật biểu tượng expand/collapse.
- Dùng dấu cộng để mở Category xuống Subcategory.
- Tiếp tục mở xuống ProductName.
- Dùng dấu trừ hoặc Drill up để thu gọn.

Matrix phù hợp khi người dùng cần giữ cấu trúc cha-con và xem nhiều nhóm cùng lúc.

## 5. Tạo trang Order Details cho drill-through

### 5.1. Mục đích trang đích

Trang Order Details dùng để kiểm tra một đơn cụ thể. Khi người dùng chọn O1001 từ bảng tổng hợp, trang đích chỉ hiển thị các dòng FactSales có OrderID = O1001.

Vì FactSales có hai dòng cho O1001, trang đích sẽ hiển thị:

| OrderID | ProductName | Quantity | NetSalesVND |
|---|---|---:|---:|
| O1001 | Laptop 14 inch | 2 | 400.000 |
| O1001 | Chuột không dây | 1 | 300.000 |
| **Tổng** | | **3** | **700.000** |

Một OrderID được chọn, nhưng trang chi tiết có thể hiển thị nhiều dòng fact. Đây là kết quả đúng với grain một dòng cho một dòng sản phẩm.

### 5.2. Tạo trang mới

Trong Power BI Desktop:

1. Thêm một report page mới.
2. Đổi tên trang thành Order Details.
3. Tạo tiêu đề rõ ràng, ví dụ “Chi tiết đơn hàng”.
4. Tạo một Card hoặc visual phù hợp để hiển thị OrderID được chọn nếu cần.
5. Tạo Table visual chứa:
   - FactSales[OrderID].
   - DimDate[Date] hoặc ngày đơn hàng.
   - DimCustomer[CustomerName].
   - DimProduct[ProductName].
   - FactSales[Quantity].
   - FactSales[NetSalesVND].
6. Thêm Card cho [Net Sales], [Units Sold] và [Order Count] nếu có ích.

Các measure sẽ được tính trong filter context của OrderID được truyền tới trang đích.

### 5.3. Cấu hình Drill-through field

Trên trang Order Details:

1. Chọn vùng trống của trang để mở phần cấu hình page-level.
2. Tìm khu vực Drill-through trong Filters pane/Build pane tùy phiên bản giao diện.
3. Kéo FactSales[OrderID] vào vùng Drill-through fields.
4. Xác nhận trang đích nhận OrderID làm trường drill-through.
5. Bật Keep all filters nếu muốn mang theo các bộ lọc khác từ trang nguồn.
6. Kiểm tra trang có thể nhận một OrderID và hiển thị đúng các dòng fact.

OrderID phải có kiểu dữ liệu và ý nghĩa nhất quán ở nguồn và trang đích. Không dùng measure Net Sales làm drill-through field; trường drill-through phải là cột có giá trị nhận diện ngữ cảnh.

### 5.4. Thêm nút Back

Trên trang Order Details:

1. Chọn Insert → Buttons.
2. Chọn Back.
3. Đặt nút ở vị trí dễ thấy, thường gần tiêu đề.
4. Kiểm tra nút quay về trang nguồn trước đó khi người dùng mở trang bằng drill-through.

Nút Back phục vụ luồng điều hướng. Nếu người dùng mở trang Order Details trực tiếp từ tab trang hoặc bookmark, hành vi quay lại có thể khác với luồng drill-through; hãy kiểm tra trải nghiệm trong report đã publish.

### 5.5. Trang đích không phải bản sao của trang tổng quan

Trang Order Details nên tập trung vào thông tin giúp kiểm tra đơn:
- Mã đơn và ngày đặt.
- Khách hàng.
- Dòng sản phẩm.
- Số lượng.
- Giá trị từng dòng.
- Tổng giá trị đơn.
- Trạng thái xử lý nếu có trong mô hình.

Không cần sao chép tất cả KPI tổng quan. Giữ trang gọn để người xem tìm được nguyên nhân và thông tin cần xác minh.

## 6. Thiết kế visual nguồn có đủ ngữ cảnh

### 6.1. Bảng đơn hàng là nguồn drill-through rõ nhất

Trên trang Sales Overview, tạo Table visual với:

- FactSales[OrderID].
- DimDate[Date].
- DimCustomer[CustomerName].
- [Net Sales].
- [Units Sold].

Do FactSales có nhiều dòng cho mỗi OrderID, khi dùng OrderID làm hàng của Table, measure [Net Sales] tổng hợp các dòng của đúng đơn đó.

Người xem có thể nhấp phải dòng O1001 và chọn Drill through → Order Details.

### 6.2. Trường drill-through phải có trong ngữ cảnh nguồn

Trang đích được cấu hình nhận FactSales[OrderID]. Visual nguồn phải cung cấp giá trị OrderID trong data point context để Power BI biết cần truyền đơn nào.

Nếu visual chỉ có Region và Net Sales, một cột “Miền Bắc” có thể đại diện cho nhiều đơn. Power BI không thể suy ra một OrderID duy nhất từ điểm dữ liệu đó.

Cách xử lý:
- Thêm bảng OrderID để người dùng chọn đơn cụ thể.
- Hoặc tạo trang drill-through theo Region nếu mục tiêu là xem tất cả đơn trong khu vực.
- Hoặc dùng một visual nguồn khác có grain đơn hàng.

### 6.3. Drill-through theo khu vực

Nếu người dùng muốn từ biểu đồ doanh thu theo Region mở trang Region Details, cấu hình trang đích nhận DimRegion[Region].

Khi chọn Miền Bắc, trang Region Details nhận Region = Miền Bắc và hiển thị danh sách đơn, khách hàng hoặc sản phẩm trong khu vực đó.

Đây là drill-through theo Region, không phải drill-through theo OrderID. Hai trang đích có thể cùng tồn tại với mục tiêu khác nhau.

### 6.4. Có thể dùng nhiều trường drill-through

Trang đích có thể nhận nhiều trường, ví dụ:
- Region.
- CustomerName.
- OrderID.

Khi thêm nhiều trường, visual nguồn phải có đủ ngữ cảnh tương ứng để tạo điều kiện lọc mong muốn. Trước khi phát hành, kiểm tra trường nào bắt buộc và trường nào chỉ là filter bổ sung.

Tránh cấu hình quá nhiều trường khiến người dùng không hiểu vì sao một visual nguồn không hiển thị tùy chọn Drill through.

## 7. Keep all filters và phạm vi ngữ cảnh

### 7.1. Keep all filters là gì?

Keep all filters cho phép mang theo các bộ lọc hiện hành từ trang nguồn sang trang drill-through, ngoài các trường drill-through được cấu hình.

Ví dụ trang Sales Overview đang có:
- Year = 2026.
- Region = Miền Nam.
- CustomerName = An.
- OrderID = O1001.

Nếu Keep all filters được bật, trang Order Details nhận ngữ cảnh đơn hàng cùng các filter đang có theo hành vi của report.

Nếu tắt, trang đích vẫn nhận trường drill-through đã cấu hình nhưng không giữ tất cả các filter khác từ nguồn.

### 7.2. Khi nào nên bật?

Bật Keep all filters khi:
- Trang đích cần giữ phạm vi báo cáo mà người dùng đang phân tích.
- Bộ lọc năm, vùng hoặc khách hàng phải tiếp tục giới hạn chi tiết.
- Người dùng cần giải thích một đơn trong cùng ngữ cảnh dashboard.

Cân nhắc tắt khi:
- Trang đích được thiết kế như một hồ sơ đơn hàng độc lập.
- Một số filter nguồn không nên làm mất các dòng chi tiết cần xem.
- Nhóm BI đã quy định rõ filter nào cần truyền bằng drill-through fields.

Không bật hoặc tắt theo thói quen. Xác định filter nào phải giữ để trang đích trả lời đúng câu hỏi.

### 7.3. Bộ lọc trang đích có thể kết hợp

Filter nhận từ drill-through được kết hợp với filter đã đặt sẵn trên trang đích và các slicer còn hoạt động theo cấu hình report.

Nếu trang Order Details có page filter Region = Miền Bắc nhưng đơn O1001 thuộc Miền Nam, kết quả có thể không có dòng. Đây có thể là xung đột filter ngoài ý muốn.

Kiểm tra:
- Page-level filters.
- Report-level filters.
- Slicers trên trang đích.
- Drill-through fields.
- Keep all filters.
- Filter do visual hoặc bookmark áp dụng.

### 7.4. Kiểm thử filter context

Thử drill-through O1001 trong các tình huống:
- Không có filter ngoài.
- Chọn Year = 2026.
- Chọn Region = Miền Nam.
- Chọn Customer = An.
- Chọn filter xung đột Region = Miền Bắc.

Xác nhận kết quả đúng với thiết kế. Nếu filter xung đột làm trang rỗng, tiêu đề hoặc thông báo có thể giúp người dùng hiểu phạm vi đang được áp dụng.

## 8. Điều hướng và trải nghiệm người dùng

### 8.1. Gợi ý vị trí nút và tiêu đề

Trang tổng quan nên giúp người dùng biết:
- Visual nào hỗ trợ drill-down.
- Visual nào có thể drill-through.
- Chi tiết nào sẽ mở ở trang đích.

Có thể dùng subtitle hoặc tooltip ngắn như “Nhấp phải OrderID để xem chi tiết đơn hàng”.

Trang Order Details nên có:
- Tiêu đề.
- OrderID hiện tại.
- Nút Back.
- Các KPI của đơn.
- Bảng dòng sản phẩm.

### 8.2. Dùng tooltip cho thông tin nhanh

Nếu người dùng chỉ cần xem vài trường ngắn như doanh thu, số lượng hoặc khách hàng, report page tooltip có thể phù hợp hơn việc điều hướng sang trang mới.

Dùng drill-through khi người dùng cần:
- Nhiều dòng chi tiết.
- Một trang có bố cục riêng.
- Các KPI và thuộc tính bổ sung.
- Xuất hoặc kiểm tra chi tiết trong phạm vi quyền cho phép.

### 8.3. Tránh tạo quá nhiều trang chi tiết

Một report có thể có:
- Order Details.
- Customer Details.
- Product Details.
- Region Details.

Mỗi trang nên có mục đích riêng. Nếu chỉ khác một trường lọc, cân nhắc một trang chi tiết dùng nhiều drill-through fields thay vì sao chép nhiều trang gần giống nhau.

Tuy nhiên, nếu bố cục và thông tin cần xem khác nhau đáng kể, tách trang có thể giúp trải nghiệm rõ ràng hơn.

### 8.4. Đặt tên thân thiện

Tên trang, hierarchy và trường nên dùng thuật ngữ nghiệp vụ:
- Product hierarchy.
- Geography hierarchy.
- Date hierarchy.
- Order Details.
- Order ID.
- Net Sales.

Tránh để người dùng nhìn thấy các tên kỹ thuật như FKey_01, Col12 hoặc Table2.

## 9. Bảo mật và quyền truy cập

### 9.1. Drill-through không vượt qua RLS

Drill-through không phải cơ chế cấp thêm quyền truy cập dữ liệu. Row-level security (RLS) vẫn được thực thi trên trang đích theo danh tính người dùng và semantic model.

Nếu người dùng không có quyền xem một đơn hàng, việc biết OrderID hoặc mở trang drill-through không được phép làm lộ dữ liệu của đơn đó.

### 9.2. Kiểm thử bằng vai trò thực tế

Thử với:
- Người dùng quản trị có quyền xem toàn bộ.
- Người dùng chỉ xem một Region.
- Người dùng chỉ xem một nhóm khách hàng nếu có RLS tương ứng.

Xác nhận:
- Bảng nguồn chỉ hiển thị đơn được phép.
- Trang Order Details chỉ hiển thị dòng fact được phép.
- KPI trên trang đích không cộng dữ liệu ngoài quyền.
- Export underlying data tuân theo quyền và chính sách tổ chức.

### 9.3. Hide field không phải bảo mật

Ẩn OrderID khỏi report view chỉ làm Fields pane gọn hơn; không thay thế RLS, OLS hoặc quyền nguồn.

Nếu OrderID là dữ liệu nhạy cảm, cần xác định chính sách hiển thị và bảo mật riêng. Không dùng Hide in report view để bảo vệ dữ liệu.

## 10. Hiệu năng và thiết kế mô hình

### 10.1. Giữ grain và relationship rõ ràng

- FactSales có một dòng cho mỗi dòng đơn hàng.
- DimProduct có một dòng mỗi ProductID.
- DimCustomer có một dòng mỗi CustomerKey.
- DimRegion có một dòng mỗi RegionKey.
- DimDate có một dòng mỗi ngày.
- OrderID có thể lặp ở FactSales nhưng mỗi dòng chi tiết phải có định danh dòng nếu cần đối soát.

Mô hình sao và relationship đúng giúp drill-down và drill-through truyền filter dễ dự đoán.

### 10.2. Tránh trang chi tiết quá nặng

Không đưa tất cả cột kỹ thuật hoặc hàng triệu dòng vào trang Order Details. Hãy giới hạn chi tiết theo OrderID, chỉ hiển thị trường có ích và dùng measures cần thiết.

Nếu trang đích chậm:
- Kiểm tra số visual.
- Giảm số cột và biểu thức phức tạp.
- Kiểm tra relationship và cardinality.
- Dùng Performance Analyzer để xác định visual chậm.
- Kiểm tra query và nguồn dữ liệu nếu model dùng DirectQuery.

### 10.3. Kiểm tra số liệu ở cả hai trang

Nếu bảng nguồn hiển thị O1001 = 700.000 VND, trang Order Details phải có tổng các dòng của O1001 bằng 700.000 VND.

Nếu không khớp:
- Kiểm tra OrderID có được truyền đúng không.
- Kiểm tra Keep all filters.
- Kiểm tra page/report filters.
- Kiểm tra relationship.
- Kiểm tra measure và grain.
- Kiểm tra RLS.

## 11. Drill-through liên báo cáo

Power BI có thể hỗ trợ cross-report drill-through trong một số cấu hình báo cáo và môi trường được hỗ trợ.

Ví dụ, từ Sales Overview trong một report, người dùng mở trang Order Details trong một report khác. Để thực hiện:
- Bật và cấu hình tính năng cross-report drill-through theo yêu cầu sản phẩm.
- Các trường drill-through ở hai report phải tương thích về tên/kiểu dữ liệu và ngữ cảnh.
- Report đích phải được thiết kế để nhận các trường đó.
- Kiểm tra quyền truy cập cả report nguồn và report đích.

Cross-report drill-through có thêm phụ thuộc về publish, workspace, quyền và cấu hình. Nếu chỉ cần điều hướng giữa các trang trong cùng một report, dùng drill-through nội bộ đơn giản hơn.

Không giả định mọi môi trường hoặc mọi loại report đều hỗ trợ cross-report giống nhau; kiểm tra cấu hình Power BI hiện tại trước khi triển khai.

## 12. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng drill-down khi cần xem trang chi tiết | Không có bố cục hoặc bảng chi tiết riêng | Tạo drill-through page |
| Dùng drill-through để đi xuống hierarchy | Tăng trang không cần thiết | Dùng hierarchy và drill-down |
| Hierarchy sắp cấp độ sai | Người dùng drill không theo trình tự nghiệp vụ | Sắp từ tổng quát đến chi tiết |
| Tháng sắp xếp alphabet | Drill theo thời gian khó đọc | Sort MonthName theo MonthNumber |
| Nguồn không có OrderID trong ngữ cảnh | Không thấy tùy chọn Drill through hoặc không xác định được đơn | Thêm OrderID vào visual nguồn |
| Chọn điểm dữ liệu Region nhưng mong mở một OrderID | Một Region đại diện cho nhiều đơn | Drill-through theo Region hoặc chọn một dòng OrderID |
| Trang đích thiếu Drill-through field | Không nhận được filter mong muốn | Thêm cùng trường vào Drill-through fields |
| Keep all filters tắt ngoài ý muốn | Mất filter năm/vùng/khách hàng | Bật và kiểm tra filter context |
| Keep all filters bật nhưng filter trang đích xung đột | Trang chi tiết rỗng | Rà page/report filters và slicers |
| FactSales lặp OrderID bị hiểu là lỗi | Người dùng nghĩ đơn bị nhân | Xác định grain dòng đơn và dùng DISTINCTCOUNT cho Order Count |
| Không có nút Back | Người dùng khó quay lại trang nguồn | Thêm Back button và kiểm thử |
| Ẩn OrderID rồi kỳ vọng là bảo mật | Dữ liệu vẫn có thể truy cập theo quyền khác | Dùng RLS/OLS và quyền nguồn |
| Trang chi tiết có quá nhiều visual | Trang tải chậm | Giảm visual và cột, đo bằng Performance Analyzer |
| Dùng tooltip cho bảng chi tiết dài | Nội dung khó đọc và giới hạn không gian | Dùng trang drill-through |
| Không đối soát tổng đơn | Tổng chi tiết khác trang tổng quan | So sánh tổng Net Sales theo OrderID |

## 13. Bài tập thực hành

Dùng mô hình và dữ liệu FactSales ở mục 2.

**Câu 1.** Phân biệt drill-down, drill-up, expand all down one level và drill-through. Nêu một tình huống phù hợp cho mỗi kiểu.

**Câu 2.** Tạo Date hierarchy Year → Quarter → Month → Date. Nêu cách sắp xếp tháng đúng thứ tự.

**Câu 3.** Tạo Product hierarchy Category → Subcategory → ProductName. Vì sao ProductID không nên là cấp đầu tiên cho người dùng nghiệp vụ?

**Câu 4.** Tạo Geography hierarchy Country → Region → City. Nêu các điều kiện về khóa và relationship để drill cho kết quả đúng.

**Câu 5.** Tạo biểu đồ Net Sales theo Year. Mô tả thao tác drill xuống Quarter của năm 2026 rồi tiếp tục xuống Month.

**Câu 6.** Khi nào dùng Go to next level và khi nào dùng Expand all down one level?

**Câu 7.** Tạo trang Order Details và cấu hình FactSales[OrderID] làm Drill-through field.

**Câu 8.** Tạo bảng nguồn có OrderID và Net Sales. Mô tả cách mở Order Details cho O1001.

**Câu 9.** Vì sao biểu đồ chỉ có Region và Net Sales không thể xác định duy nhất một OrderID để mở chi tiết đơn?

**Câu 10.** Khi bật Keep all filters, các filter Year, Region và Customer ảnh hưởng trang Order Details thế nào?

**Câu 11.** Thêm nút Back và kiểm thử khi mở trang từ drill-through so với mở trực tiếp từ tab.

**Câu 12.** Nếu người dùng chỉ được xem Miền Nam theo RLS, họ có thể mở chi tiết một đơn Miền Bắc bằng cách nhập OrderID không? Giải thích.

**Câu 13.** Đối soát tổng đơn O1001 ở trang nguồn và trang chi tiết. Kết quả mong đợi là bao nhiêu?

**Câu 14.** Đề xuất các kiểm thử cho hierarchy, drill-through fields, Keep all filters, RLS và hiệu năng.

### Gợi ý tự đối chiếu

1. Drill-down đi xuống cấp con trong cùng visual; drill-up quay lên; expand giữ nhóm cha và mở cấp con; drill-through chuyển sang trang khác theo filter context.
2. Year → Quarter → Month → Date; Sort Month theo MonthNumber.
3. ProductID là khóa kỹ thuật; người dùng nên bắt đầu từ Category để hiểu nhóm sản phẩm.
4. Mỗi khóa dimension duy nhất, relationship active một-nhiều và lọc từ dimension đến fact; mapping City/Region/Country phải đúng.
5. Bật Drill down, chọn cột 2026 để đi xuống Quarter, chọn quý để xuống Month.
6. Go to next level chuyển toàn visual xuống cấp kế tiếp; Expand all down one level giữ cấp cha và mở cấp con cho mọi nhánh.
7. Trên trang Order Details, kéo FactSales[OrderID] vào Drill-through fields; bật Keep all filters nếu cần giữ ngữ cảnh nguồn.
8. Nhấp phải dòng O1001 → Drill through → Order Details.
9. Region có nhiều đơn hàng; điểm dữ liệu chỉ chứa filter Region, không có OrderID duy nhất.
10. Nếu bật Keep all filters, các filter liên quan từ nguồn được mang sang và kết hợp với filter trang đích.
11. Back quay về trang trước trong luồng điều hướng; mở trực tiếp từ tab không nhất thiết có cùng lịch sử điều hướng.
12. Không. RLS vẫn được áp dụng trên trang đích; biết OrderID không cấp thêm quyền.
13. O1001 có hai dòng: 400.000 + 300.000 = 700.000 VND.
14. Kiểm tra hierarchy order, sort keys, filter truyền, một OrderID nhiều dòng, filter xung đột, RLS theo người dùng, tổng đối soát và thời gian tải.

### Checklist nghiệm thu drill-down và drill-through

- [ ] Mô hình có grain rõ cho fact và dimension.
- [ ] Relationship active, đúng cardinality và hướng lọc.
- [ ] Date hierarchy đi theo Year → Quarter → Month → Date.
- [ ] Product hierarchy đi theo Category → Subcategory → ProductName.
- [ ] Geography hierarchy đi theo Country → Region → City.
- [ ] Các cấp tháng/quý có sort key đúng.
- [ ] Drill-down, drill-up, go to next level và expand được kiểm thử riêng.
- [ ] Trang Order Details có bố cục tập trung vào thông tin đơn.
- [ ] FactSales[OrderID] được cấu hình trong Drill-through fields.
- [ ] Visual nguồn cung cấp OrderID trong data point context.
- [ ] Trang đích hiển thị tất cả dòng sản phẩm của OrderID được chọn.
- [ ] Keep all filters được bật/tắt theo yêu cầu đã xác định.
- [ ] Page-level và report-level filters không gây xung đột ngoài ý muốn.
- [ ] Có nút Back và đã kiểm thử luồng quay lại.
- [ ] Drill-through theo OrderID được phân biệt với drill-through theo Region/Product.
- [ ] RLS/OLS vẫn được thực thi ở trang đích.
- [ ] Tổng Net Sales và Units Sold khớp giữa trang nguồn và trang chi tiết.
- [ ] Trang chi tiết không tải dữ liệu vượt phạm vi cần thiết.
- [ ] Đã kiểm tra Performance Analyzer và các visual chậm.
- [ ] Hướng dẫn điều hướng đủ rõ để người xem tự sử dụng.

**Ghi nhớ:** Drill-down giúp đi sâu qua các cấp của hierarchy trong cùng visual; drill-through chuyển sang trang khác theo trường được chọn như OrderID. Muốn xem đúng chi tiết đơn, visual nguồn phải cung cấp ngữ cảnh OrderID và trang đích phải nhận cùng trường đó. Giữ filter có chủ đích, đối soát tổng số liệu và luôn kiểm tra RLS để luồng từ tổng quan đến chi tiết vừa dễ dùng vừa an toàn.
