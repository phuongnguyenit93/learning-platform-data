# Tổ chức phân cấp, định dạng, thứ tự sắp xếp và trường ẩn cho người làm báo cáo

Một mô hình Power BI có thể tính đúng doanh thu nhưng vẫn khó sử dụng nếu danh sách trường chứa đầy mã kỹ thuật, cột trung gian và tên khó hiểu. Người làm báo cáo phải tự tìm ngày, tháng, nhóm sản phẩm, khu vực hoặc measure cần dùng. Họ cũng có thể kéo nhầm khóa vào visual, cộng một mã định danh hoặc hiển thị tỷ lệ dưới dạng số thập phân.

Các thuộc tính mô hình như **hierarchy**, **format**, **Sort by column**, **default summarization**, **display folder**, **description** và **Hide in report view** giúp biến mô hình dữ liệu thành một giao diện làm báo cáo có tổ chức. Người xây dựng mô hình chuẩn bị sẵn đường drill-down, thứ tự hiển thị, định dạng và các trường được phép dùng; người làm báo cáo tập trung vào câu hỏi kinh doanh thay vì phải tự sửa từng visual.

Trong module **BUSINESS_INTELLIGENCE**, mô hình phải hỗ trợ báo cáo nhất quán, chuẩn hóa chỉ số và giảm nguy cơ người dùng diễn giải sai. Bài thuộc chương **Mô hình dữ liệu Power BI**, hướng dẫn tổ chức trường trong semantic model để người làm báo cáo tìm đúng trường, đọc đúng đơn vị, sắp xếp đúng thứ tự và drill qua các cấp độ có ý nghĩa.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Tạo hierarchy cho ngày, sản phẩm và địa lý theo thứ tự cấp độ hợp lý.
2. Phân biệt hierarchy tự động của Auto date/time với hierarchy do người thiết kế tạo trong dimension.
3. Đặt Sort by column để tháng, quý, năm-tháng và nhóm sản phẩm hiển thị đúng thứ tự.
4. Hiểu yêu cầu mỗi nhãn hiển thị phải ánh xạ nhất quán tới một sort key.
5. Định dạng cột và measure theo kiểu dữ liệu, đơn vị và ý nghĩa nghiệp vụ.
6. Chọn default summarization phù hợp, tránh cộng mã định danh hoặc cộng tỷ lệ sai cách.
7. Dùng display folders, tên thân thiện và description để tổ chức Fields pane.
8. Ẩn khóa kỹ thuật và trường không dành cho người làm báo cáo mà không xóa dữ liệu hoặc phá relationship.
9. Kiểm thử hierarchy, sort, format và khả năng hiển thị trước khi phát hành model.

## 1. Tổ chức mô hình để người làm báo cáo dễ sử dụng

### 1.1. Từ mô hình dữ liệu đến trải nghiệm Fields pane

Semantic model không chỉ là tập bảng và relationship. Nó còn là danh mục trường mà report author nhìn thấy trong Power BI Desktop hoặc công cụ kết nối semantic model.

Một mô hình được tổ chức tốt nên trả lời nhanh các câu hỏi:

- Ngày giao dịch nằm ở bảng nào?
- Muốn xem doanh thu theo tháng thì dùng trường nào?
- Muốn drill từ nhóm sản phẩm xuống sản phẩm cụ thể thì kéo hierarchy nào?
- Measure doanh thu thuần và tỷ lệ lợi nhuận nằm ở đâu?
- Trường nào là mã kỹ thuật, không nên kéo trực tiếp vào biểu đồ?
- Đơn vị tiền và cách hiển thị số lượng là gì?

Mục tiêu là làm cho trường đúng dễ tìm, trường kỹ thuật ít gây nhầm và cách tổng hợp mặc định phù hợp với ý nghĩa dữ liệu.

### 1.2. Mô hình sao thực hành

Bài dùng mô hình sao đơn giản:

~~~text
DimDate       (1) -------- (*) FactSales
DimProduct    (1) -------- (*) FactSales
DimGeography  (1) -------- (*) FactSales
~~~

- **FactSales:** một dòng là một dòng giao dịch bán hàng.
- **DimDate:** một dòng cho một ngày lịch.
- **DimProduct:** một dòng cho một sản phẩm.
- **DimGeography:** một dòng cho một đơn vị địa lý.

Relationship một-nhiều đi từ dimension sang fact. Hierarchy thường được tạo trong dimension để người dùng drill theo các cấp độ cùng chủ đề. Không tạo hierarchy trên các khóa ngoại lặp lại ở fact chỉ vì chúng xuất hiện trong bảng giao dịch.

### 1.3. Dữ liệu ví dụ

**FactSales**

| SalesLineID | OrderDate | ProductID | GeographyKey | Quantity | NetAmountVND |
|---|---|---|---|---:|---:|
| SL001 | 02/11/2026 | P01 | G01 | 2 | **200.000** |
| SL002 | 03/11/2026 | P02 | G02 | 1 | **300.000** |
| SL003 | 05/12/2026 | P03 | G01 | 3 | **450.000** |
| SL004 | 07/01/2027 | P04 | G03 | 1 | **500.000** |

**DimProduct**

| ProductID | Category | CategorySort | Subcategory | ProductName |
|---|---|---:|---|---|
| P01 | Phụ kiện | 2 | Chuột | Chuột không dây |
| P02 | Màn hình | 3 | Màn hình | Màn hình 24 inch |
| P03 | Phụ kiện | 2 | Giá đỡ | Giá đỡ laptop |
| P04 | Thiết bị nhập | 1 | Bàn phím | Bàn phím cơ |

**DimGeography**

| GeographyKey | Country | Region | City |
|---|---|---|---|
| G01 | Việt Nam | Miền Nam | TP. Hồ Chí Minh |
| G02 | Việt Nam | Miền Bắc | Hà Nội |
| G03 | Việt Nam | Miền Trung | Đà Nẵng |

**DimDate** có một dòng cho mỗi ngày liên tục trong phạm vi báo cáo, với các cột Date, Year, QuarterNo, Quarter, MonthNo, MonthName, YearMonth và YearMonthKey.

### 1.4. Measure mẫu

Tạo measures ở bảng measure hoặc bảng FactSales:

~~~dax
Net Revenue =
SUM ( FactSales[NetAmountVND] )

Units Sold =
SUM ( FactSales[Quantity] )

Sales Lines =
COUNTROWS ( FactSales )
~~~

Các measure có ý nghĩa tổng hợp rõ ràng. Người làm báo cáo nên kéo Net Revenue hoặc Units Sold vào visual thay vì tự kéo một cột kỹ thuật rồi chọn cách tổng hợp theo cảm tính.

## 2. Tạo hierarchy và tổ chức cấp độ drill-down

### 2.1. Hierarchy là gì?

Hierarchy là một tập hợp các trường được sắp theo cấp độ từ tổng quát đến chi tiết. Khi đưa hierarchy vào visual, người dùng có thể drill xuống hoặc quay lên giữa các cấp độ.

Ví dụ:

- **Date hierarchy:** Year → Quarter → Month → Date.
- **Product hierarchy:** Category → Subcategory → ProductName.
- **Geography hierarchy:** Country → Region → City.

Hierarchy thể hiện đường phân tích đã được người thiết kế mô hình xác định. Nó giúp người dùng không phải tự ghép nhiều trường mỗi lần tạo visual.

### 2.2. Tạo hierarchy trong Model view

Trong Power BI Desktop:

1. Mở Model view.
2. Tìm dimension cần tạo hierarchy, ví dụ DimProduct.
3. Nhấp phải cột Category và chọn Create hierarchy.
4. Power BI tạo hierarchy mới; đổi tên thành Product hierarchy.
5. Kéo Subcategory vào hierarchy, đặt sau Category.
6. Kéo ProductName vào cuối.
7. Kiểm tra thứ tự cấp độ trong hierarchy.
8. Tương tự, tạo Date hierarchy trong DimDate và Geography hierarchy trong DimGeography.

Tên lệnh và vị trí menu có thể khác nhẹ theo phiên bản Power BI Desktop. Có thể thao tác từ Fields/Data pane hoặc Model view tùy giao diện đang dùng.

### 2.3. Product hierarchy

Thứ tự:

**Category → Subcategory → ProductName**

Người dùng có thể xem tổng doanh thu theo Category, drill xuống Subcategory rồi tới từng ProductName.

Không đưa ProductID lên trước Category nếu người dùng cần phân tích theo nhóm sản phẩm. ProductID vẫn cần cho relationship và kiểm tra dữ liệu, nhưng không nhất thiết là cấp độ báo cáo.

### 2.4. Geography hierarchy

Thứ tự:

**Country → Region → City**

Đường drill này phù hợp khi tổ chức phân tích địa lý từ phạm vi quốc gia xuống vùng và thành phố.

Nếu một quốc gia có nhiều vùng trùng tên thành phố, cần giữ đủ khóa địa lý trong mô hình để mỗi thành phố thuộc đúng Region/Country. Hierarchy chỉ tổ chức trường hiển thị; nó không thay thế relationship hay khóa định danh.

### 2.5. Date hierarchy tự tạo

Với dimension ngày riêng, tạo:

**Year → Quarter → MonthName → Date**

Cấp độ MonthName được sắp xếp theo MonthNo. Nếu người dùng muốn phân tích liên tục qua nhiều năm mà không gom tất cả tháng 1 vào một nhóm, có thể dùng YearMonth thay cho MonthName ở cấp cuối trước Date:

**Year → YearMonth → Date**

Không dùng MonthName đơn lẻ để thay thế YearMonth trong visual cần phân biệt tháng giữa các năm.

### 2.6. Hierarchy khác với nhiều trường rời

Nếu kéo Year, Quarter, Month và Date riêng lẻ vào visual, người dùng phải tự sắp xếp và có thể chọn sai thứ tự. Hierarchy đóng gói đường drill đã định nghĩa.

Tuy nhiên, hierarchy không tự bảo đảm dữ liệu sạch. Nếu ProductName bị null, City không gắn đúng Region hoặc DimDate có ngày trùng, cần xử lý chất lượng và relationship trước khi phát hành.

## 3. Date table và hierarchy ngày

### 3.1. Vì sao nên có DimDate riêng?

Power BI có thể tạo Auto date/time hierarchy cho một số cột Date/DateTime khi tính năng Auto date/time được bật. Cách này tiện cho mô hình nhỏ, nhưng thường tạo bảng ngày ẩn riêng cho từng cột ngày và không thay thế một date dimension dùng chung trong mô hình BI được quản trị.

DimDate riêng giúp:

- Dùng chung lịch cho nhiều bảng fact.
- Chuẩn hóa năm tài chính, quý, tháng và tuần.
- Kiểm soát tên và thứ tự cấp độ.
- Tạo relationship rõ ràng.
- Dùng các cột thời gian nhất quán cho measures.

### 3.2. Tạo DimDate bằng DAX

Ví dụ tạo bảng ngày từ đầu năm 2026 đến hết năm 2027:

~~~dax
DimDate =
CALENDAR (
    DATE ( 2026, 1, 1 ),
    DATE ( 2027, 12, 31 )
)
~~~

Sau khi tạo bảng, thêm các calculated columns:

Mỗi biểu thức dưới đây được tạo thành **một calculated column riêng** bằng Modeling → New column. Không dán tất cả biểu thức vào cùng một định nghĩa cột.

~~~dax
Year =
YEAR ( DimDate[Date] )
~~~

~~~dax
QuarterNo =
QUARTER ( DimDate[Date] )
~~~

~~~dax
Quarter =
"Q" & FORMAT ( DimDate[QuarterNo], "0" )
~~~

~~~dax
MonthNo =
MONTH ( DimDate[Date] )
~~~

~~~dax
MonthName =
FORMAT ( DimDate[Date], "MMMM", "vi-VN" )
~~~

~~~dax
YearMonthKey =
YEAR ( DimDate[Date] ) * 100
    + MONTH ( DimDate[Date] )
~~~

~~~dax
YearMonth =
FORMAT ( DimDate[Date], "MMM yyyy", "vi-VN" )
~~~

Trong mô hình production, phạm vi lịch nên được tính theo dữ liệu thực tế, năm tài chính và nhu cầu dự báo. Ví dụ cố định 2026–2027 chỉ phục vụ bài thực hành.

### 3.3. Mark as date table

Với DimDate:

1. Chọn bảng DimDate trong Model view hoặc Data view.
2. Mở Table tools.
3. Chọn Mark as date table.
4. Chọn cột Date.
5. Xác nhận cột Date có giá trị duy nhất, không null và liên tục theo yêu cầu date table.
6. Kiểm tra relationship từ DimDate[Date] đến cột ngày tương ứng trong FactSales.

Cột ngày được đánh dấu phải có kiểu Date hoặc DateTime phù hợp và đáp ứng điều kiện của Power BI. Nếu ngày bị trùng hoặc thiếu ngày giữa phạm vi, cần sửa dimension trước.

### 3.4. Tạo hierarchy Date

Tạo hierarchy trong DimDate:

1. Nhấp phải Year → Create hierarchy.
2. Đổi tên thành Date hierarchy.
3. Thêm Quarter, MonthName và Date theo thứ tự.
4. Chọn MonthName và thiết lập Sort by column = MonthNo.
5. Nếu dùng YearMonth, thiết lập Sort by column = YearMonthKey.
6. Kiểm tra hierarchy bằng Matrix hoặc chart có drill.

### 3.5. Auto date/time và hierarchy tự động

Auto date/time có thể cung cấp Date hierarchy tự động cho từng trường ngày. Tên cấp độ và cách tạo phụ thuộc cài đặt và loại model.

Đối với semantic model dùng chung, nên ưu tiên DimDate được thiết kế rõ ràng. Khi đã có date dimension, tránh để người dùng vô tình dùng một hierarchy ẩn khác từ cột ngày ở fact, vì có thể tạo đường lọc và kết quả không thống nhất.

## 4. Sort by column: sắp xếp theo khóa thay vì theo chữ

### 4.1. Vì sao cần Sort by column?

Mặc định, văn bản thường được sắp xếp theo alphabet. Điều này không phù hợp với tháng, quý, trạng thái hoặc nhóm có thứ tự nghiệp vụ.

Ví dụ, sắp xếp MonthName theo chữ có thể cho thứ tự:

April, August, December, February...

Trong khi thứ tự lịch phải là January, February, March...

Sort by column cho phép chọn một cột khóa sắp xếp để điều khiển thứ tự của nhãn hiển thị.

### 4.2. Sắp xếp MonthName theo MonthNo

Trong DimDate:

| MonthName | MonthNo |
|---|---:|
| January | 1 |
| February | 2 |
| March | 3 |
| ... | ... |
| November | 11 |
| December | 12 |

Thao tác:

1. Chọn cột MonthName.
2. Mở Column tools.
3. Chọn Sort by column.
4. Chọn MonthNo.
5. Kiểm tra biểu đồ hoặc slicer dùng MonthName.

Khi đó, MonthName được sắp theo số tháng thay vì alphabet.

### 4.3. Sắp xếp Quarter theo QuarterNo

| Quarter | QuarterNo |
|---|---:|
| Q1 | 1 |
| Q2 | 2 |
| Q3 | 3 |
| Q4 | 4 |

Chọn Quarter và Sort by column = QuarterNo.

Không sắp Quarter bằng một chuỗi tự tạo nếu có thể dùng khóa số rõ ràng.

### 4.4. Sắp xếp YearMonth theo YearMonthKey

MonthName có thể lặp lại theo nhiều năm, nhưng YearMonth phải phân biệt từng tháng trong từng năm.

Ví dụ:

| YearMonth | YearMonthKey |
|---|---:|
| Nov 2026 | 202611 |
| Dec 2026 | 202612 |
| Jan 2027 | 202701 |
| Feb 2027 | 202702 |

Chọn YearMonth và Sort by column = YearMonthKey.

Nếu sắp YearMonth bằng MonthNo, thứ tự có thể thành Jan 2027 trước Nov 2026. Khóa YearMonthKey bảo toàn thứ tự thời gian xuyên năm.

### 4.5. Sắp xếp Category theo thứ tự kinh doanh

DimProduct có CategorySort:

| Category | CategorySort |
|---|---:|
| Thiết bị nhập | 1 |
| Phụ kiện | 2 |
| Màn hình | 3 |

Chọn Category → Column tools → Sort by column → CategorySort.

Nếu doanh nghiệp đổi thứ tự ưu tiên nhóm hàng, cập nhật CategorySort ở nguồn hoặc bước biến đổi được quản trị; không yêu cầu mỗi report author tự sort visual.

### 4.6. Quy tắc quan trọng: mỗi nhãn phải ánh xạ tới một sort key

Power BI yêu cầu các giá trị trong cột hiển thị có thứ tự sắp xếp nhất quán theo cột sort. Nói cách khác, một nhãn không được ánh xạ tới nhiều sort key khác nhau.

Ví dụ hợp lệ:

- MonthName = January luôn có MonthNo = 1.
- YearMonth = Jan 2027 chỉ có YearMonthKey = 202701.
- Category = Phụ kiện luôn có CategorySort = 2.

Ví dụ không hợp lệ:

| Label | SortKey |
|---|---:|
| Tháng 1 | 1 |
| Tháng 1 | 13 |

Nếu cùng nhãn Tháng 1 được dùng cho nhiều năm nhưng sort key là số thứ tự tháng trong toàn bộ lịch, một nhãn sẽ có hai khóa khác nhau. Hãy dùng MonthNo cho MonthName, hoặc đổi nhãn thành YearMonth và dùng YearMonthKey.

### 4.7. Sort by column không thay mọi thiết lập sort của visual

Sort by column thiết lập thứ tự mặc định của cột nhãn theo một cột khác trong model. Người dùng vẫn có thể chọn sắp xếp visual theo measure hoặc theo trường khác nếu visual hỗ trợ.

Vì vậy, khi kiểm thử, cần kiểm cả:

- Thứ tự mặc định của cột trong slicer.
- Thứ tự khi dùng cột làm axis.
- Sort tùy chỉnh ở visual.
- Sort tăng dần/giảm dần.
- Drill qua hierarchy có giữ thứ tự mong muốn không.

## 5. Định dạng dữ liệu và measure

### 5.1. Data type khác format

Data type quyết định bản chất và cách engine xử lý giá trị. Format quyết định cách giá trị được hiển thị.

Ví dụ:

- 0,15 là giá trị số; format Percentage hiển thị 15%.
- 2500000 là số tiền; format Currency hoặc custom format có thể hiển thị 2.500.000 ₫.
- Date là ngày; format có thể hiển thị 02/11/2026 hoặc 2 Nov 2026.
- ProductID là Text dù có thể chỉ gồm chữ số.

Không chuyển số thành Text chỉ để gắn đơn vị hoặc dấu phân cách. Khi chuyển thành Text, phép cộng, sắp xếp số và tính toán có thể thay đổi ý nghĩa.

### 5.2. Định dạng cột trong Column tools

Chọn cột trong Model/Data view, sau đó cấu hình:

- Data type.
- Format.
- Decimal places.
- Thousands separator.
- Summarization.
- Data category nếu phù hợp.

Tên thuộc tính có thể khác đôi chút theo phiên bản Power BI Desktop và loại trường.

### 5.3. Định dạng measure

Chọn measure trong Fields/Model view và đặt format phù hợp:

| Measure | Ví dụ giá trị | Format gợi ý |
|---|---:|---|
| Net Revenue | 2.550.000 | Currency/Whole number theo đơn vị VND |
| Units Sold | 12 | Whole number |
| Margin % | 0,25 | Percentage, 1–2 chữ số thập phân |
| Average Order Value | 425.000 | Currency, 0 chữ số thập phân |
| Sales Lines | 6 | Whole number |

Measure nên có tên và mô tả dễ hiểu, ví dụ Net Revenue (VND), để người dùng biết đơn vị.

### 5.4. Percentage lưu dạng tỷ lệ

Nếu Margin % = 0,25 thì format Percentage hiển thị 25%. Không nhân measure với 100 rồi lại đặt format Percentage, nếu không kết quả sẽ thành 2.500%.

Ví dụ:

~~~dax
Margin % =
DIVIDE ( [Gross Profit], [Net Revenue] )
~~~

Ví dụ giả định mô hình đã có hai measure [Gross Profit] và [Net Revenue], mỗi measure được định nghĩa theo quy tắc tài chính đã thống nhất.

Đặt format của Margin % là Percentage. DIVIDE xử lý mẫu số bằng 0 theo quy tắc của hàm và có thể trả BLANK nếu không chỉ định alternate result.

### 5.5. Định dạng ngày

Chọn một chuẩn thống nhất theo ngôn ngữ báo cáo:

- dd/MM/yyyy cho ngày.
- MMM yyyy cho tháng-năm.
- yyyy-MM cho nhãn kỹ thuật hoặc kỳ báo cáo.
- Quarter label như Q1, Q2 nếu có sort key.

Format không thay đổi giá trị Date. Nếu cần sắp xếp hoặc relationship theo ngày, giữ cột ở kiểu Date.

### 5.6. Đơn vị và display units

Format của cột/measure có thể quy định ký hiệu tiền, số chữ số thập phân và dấu phân cách. Display units trong visual có thể hiển thị nghìn, triệu hoặc tỷ để tiết kiệm không gian.

Ví dụ, số tiền 2.550.000 VND có thể hiển thị 2,55 triệu tùy display units. Cần ghi rõ đơn vị trong tiêu đề, subtitle hoặc format để người xem không nhầm số đã chia cho một triệu với giá trị gốc.

Không gắn chữ “VND” bằng phép nối chuỗi vào measure số chỉ để trình bày. Dùng format string hoặc tiêu đề visual.

### 5.7. Dynamic format string

Trong mô hình nâng cao, dynamic format string có thể thay đổi cách hiển thị measure theo ngữ cảnh, ví dụ chọn đơn vị VND, nghìn VND hoặc triệu VND. Tính năng và cách cấu hình phụ thuộc loại model và phiên bản công cụ.

Chỉ dùng khi có nhu cầu rõ ràng và kiểm tra cùng một measure ở card, matrix, chart và tooltip. Nếu chỉ cần một đơn vị cố định, format tĩnh dễ hiểu và dễ bảo trì hơn.

## 6. Default summarization: chọn cách tổng hợp mặc định

### 6.1. Vì sao default summarization quan trọng?

Khi report author kéo một cột số vào visual, Power BI có thể tự chọn Sum, Average, Min, Max hoặc một cách tổng hợp khác. Nếu cột là mã định danh hoặc tỷ lệ, cách tổng hợp mặc định không phù hợp có thể tạo số liệu gây hiểu lầm.

Đặt default summarization giúp giảm lỗi khi người dùng kéo trường trực tiếp vào visual.

### 6.2. Quy tắc tham khảo

| Loại trường | Default summarization gợi ý | Lý do |
|---|---|---|
| ProductID, CustomerID, OrderID | Do not summarize | Mã định danh không phải số đo |
| Quantity | Sum | Có thể cộng số lượng theo giao dịch |
| NetAmountVND | Sum | Giá trị tiền cộng được theo grain |
| UnitPriceVND | Do not summarize hoặc Average tùy ngữ nghĩa | Cần định nghĩa rõ giá đơn vị |
| Margin % | Dùng measure, không cộng cột tỷ lệ | Tỷ lệ tổng phải tính từ tổng tử số/mẫu số |
| Date | Do not summarize | Ngày dùng để lọc/nhóm |
| SortKey | Do not summarize và thường ẩn | Chỉ phục vụ thứ tự |

Không có một lựa chọn mặc định phù hợp cho mọi cột. Ví dụ UnitPrice có thể cần Average có trọng số, nhưng không thể lấy trung bình đơn giản nếu mỗi dòng có Quantity khác nhau.

### 6.3. Tỷ lệ nên là measure

Giả sử hai giao dịch có margin 10% và 90%, trung bình đơn giản là 50%, nhưng nếu doanh thu mỗi giao dịch rất khác nhau thì margin tổng có thể không bằng 50%.

Nên tính:

~~~dax
Margin % =
DIVIDE (
    [Gross Profit],
    [Net Revenue]
)
~~~

Không SUM hoặc AVERAGE cột MarginPct ở fact nếu chỉ số báo cáo cần tỷ lệ trên tổng doanh thu và tổng lợi nhuận.

### 6.4. Thay default summarization

Trong Power BI Desktop:

1. Chọn cột cần cấu hình.
2. Mở Column tools.
3. Tìm Summarization hoặc Default summarization.
4. Chọn Sum, Average, Min, Max, Count, Distinct count hoặc Do not summarize tùy trường hợp.
5. Kiểm tra bằng cách kéo trường vào visual mới.

Với measure, cách tổng hợp đã nằm trong biểu thức DAX; người dùng không chọn Sum của measure như với cột số thông thường.

## 7. Ẩn trường kỹ thuật khỏi người làm báo cáo

### 7.1. Hide in report view là gì?

Ẩn trường trong report view làm trường không còn xuất hiện như lựa chọn thông thường trong Fields/Data pane của report author. Trường vẫn tồn tại trong semantic model và có thể tiếp tục được dùng bởi relationship, measure hoặc logic mô hình.

Ẩn trường không phải xóa trường, xóa dữ liệu hay thay đổi quyền bảo mật. Nếu người dùng không được phép xem dữ liệu nhạy cảm, phải dùng cơ chế bảo mật phù hợp như RLS, OLS, quyền model và quyền nguồn; Hide in report view chỉ là cách tổ chức giao diện authoring.

### 7.2. Các trường thường nên ẩn

Trong FactSales:

- ProductID nếu report author nên dùng DimProduct[ProductName].
- GeographyKey nếu report author nên dùng DimGeography[City]/[Region].
- Các cột ETL batch, source row ID, load timestamp nếu không cần trong báo cáo.
- Cột tính toán trung gian chỉ phục vụ kỹ thuật.

Trong dimension:

- SortKey như MonthNo, YearMonthKey hoặc CategorySort.
- Surrogate key nếu người dùng không cần kéo vào visual.
- Cột thay thế/chuẩn hóa không dành cho report author.

Không ẩn các trường nghiệp vụ người dùng cần lọc, nhóm hoặc drill. Không ẩn Date hierarchy hoặc các cấp độ cần dùng chỉ vì chúng có tên kỹ thuật.

### 7.3. Ẩn cột khóa nhưng giữ relationship

Ví dụ FactSales[ProductID] liên kết với DimProduct[ProductID]. Có thể ẩn FactSales[ProductID] khỏi report view để người dùng chọn ProductName từ dimension.

Relationship vẫn tồn tại và tiếp tục lọc fact theo sản phẩm. Measure vẫn có thể tham chiếu cột ẩn trong DAX. Nếu cần điều tra dữ liệu hoặc chỉnh model, modeler vẫn có thể xem trường trong Model view tùy giao diện.

### 7.4. Không ẩn mọi trường trong một bảng dimension

Nếu ẩn tất cả trường có ý nghĩa của DimProduct, report author sẽ không còn trường để phân tích sản phẩm. Hãy giữ các trường thân thiện:

- ProductName.
- Category.
- Subcategory.
- Product hierarchy.

Các trường kỹ thuật như ProductID hoặc CategorySort có thể ẩn nếu không cần kéo trực tiếp vào visual.

### 7.5. Ẩn bảng kỹ thuật

Một số bảng có thể chỉ phục vụ cấu hình, tham số hoặc hỗ trợ tính toán. Có thể ẩn bảng khỏi report view nếu report author không cần dùng trực tiếp.

Trước khi ẩn, kiểm tra bảng có chứa measure quan trọng hay không. Nếu measure được lưu trong bảng đó, cần bảo đảm report author vẫn tìm thấy measure trong Fields pane; có thể tổ chức measures vào một bảng chuyên dụng thay vì ẩn cả bảng.

## 8. Display folders, tên trường và mô tả

### 8.1. Display folders

Display folders gom các trường trong cùng bảng thành nhóm hiển thị trong Fields/Data pane.

Ví dụ trong FactSales hoặc bảng Measures:

- Revenue
- Quantity
- Profitability
- Operations
- Technical

Measures có thể được tổ chức:

| Display folder | Measure |
|---|---|
| Revenue | Net Revenue, Gross Sales |
| Profitability | Gross Profit, Margin % |
| Volume | Units Sold, Sales Lines |
| Operations | Open Orders, Returned Lines |

Trong Model view, chọn measure hoặc cột rồi thiết lập Display folder trong Properties. Có thể dùng thư mục con theo quy ước tên nếu model hỗ trợ cấu trúc folder phù hợp.

### 8.2. Tên thân thiện

Tên trường nên thể hiện ý nghĩa nghiệp vụ và đơn vị khi cần:

- Net Revenue (VND).
- Units Sold.
- Product Name.
- Order Date.
- Sales Region.
- Margin %.

Tránh tên khó hiểu như Col17, Amount2, Flag_A hoặc FKey_Product nếu report author không cần biết cấu trúc kỹ thuật.

Không đặt tên mơ hồ như Revenue nếu model có cả Gross Revenue, Net Revenue và Recognized Revenue. Tên phải khớp định nghĩa chỉ số.

### 8.3. Description

Description giúp người dùng hiểu định nghĩa và cách dùng trường. Ví dụ:

- **Net Revenue (VND):** doanh thu thuần theo định nghĩa đã được bộ phận tài chính phê duyệt; cộng theo giao dịch.
- **Margin %:** Gross Profit chia Net Revenue; không cộng tỷ lệ giữa các dòng.
- **Order Date:** ngày đơn hàng được ghi nhận; dùng để phân tích thời gian.
- **Product hierarchy:** drill từ Category xuống Subcategory và Product Name.

Description đặc biệt hữu ích với measure có logic phức tạp, trường có điều kiện lọc hoặc trường dễ bị dùng sai.

### 8.4. Synonyms và Q&A

Nếu tổ chức dùng Q&A hoặc trải nghiệm ngôn ngữ tự nhiên, synonyms có thể giúp người dùng tìm trường theo từ đồng nghĩa thường dùng. Ví dụ Net Revenue có thể có synonyms “doanh thu thuần” hoặc “net sales” nếu cùng định nghĩa.

Không thêm synonym khiến hai chỉ số khác nhau bị xem là một. Synonym phải phản ánh đúng ngữ nghĩa đã được quản trị.

## 9. Tổ chức Fields pane cho report author

### 9.1. Bảng dimension

DimDate nên hiển thị:

- Date hierarchy.
- Date.
- Year.
- Quarter.
- MonthName hoặc YearMonth.
- Các trường lọc thời gian cần thiết.

Có thể ẩn MonthNo và YearMonthKey nếu chúng chỉ phục vụ sort. Không ẩn Date hoặc hierarchy nếu report author cần phân tích thời gian.

DimProduct nên hiển thị Product hierarchy, ProductName, Category và Subcategory. DimGeography nên hiển thị Geography hierarchy, Region và City.

### 9.2. Bảng fact

FactSales nên tập trung vào measures và các trường giao dịch cần thiết. Các khóa ngoại lặp như ProductID hoặc GeographyKey có thể ẩn nếu dimension đã cung cấp nhãn thay thế.

Nếu người dùng cần xem chi tiết giao dịch, giữ SalesLineID hoặc TxnID theo cách đặt tên rõ ràng, hoặc cung cấp một trang drill-through chuyên biệt.

### 9.3. Bảng Measures

Với mô hình có nhiều measure, có thể tạo bảng Measures riêng hoặc dùng display folders trong một bảng hiện có.

Ví dụ nhóm:

- Revenue.
- Cost and Profit.
- Quantity.
- Customer.
- Service Level.

Không tạo nhiều bảng measure chỉ để làm Fields pane đẹp hơn nếu điều đó khiến quản lý model phức tạp. Ưu tiên cấu trúc mà nhóm BI có thể duy trì.

### 9.4. Quy ước đặt tên

Một quy ước nhất quán có thể là:

- Bảng dimension bắt đầu bằng Dim: DimDate, DimProduct.
- Bảng fact bắt đầu bằng Fact: FactSales.
- Measure dùng tên nghiệp vụ, không thêm tiền tố kỹ thuật.
- Khóa kỹ thuật có hậu tố Key hoặc ID và được ẩn khi không cần.
- Trường ngày có tên phân biệt rõ Order Date, Ship Date, Invoice Date.

Nếu có nhiều vai trò ngày trong cùng fact, không dùng một hierarchy duy nhất cho mọi vai trò mà không giải thích relationship. Có thể cần role-playing dimensions hoặc inactive relationships với measures riêng.

## 10. Thử nghiệm hierarchy, sort và format trong report

### 10.1. Matrix drill-down

Tạo Matrix:

- Rows: Product hierarchy.
- Values: Net Revenue.
- Bật biểu tượng drill và thử Category → Subcategory → ProductName.
- Kiểm tổng ở từng cấp có nhất quán.
- Kiểm sản phẩm không bị lặp do relationship sai.

### 10.2. Biểu đồ doanh thu theo tháng

Tạo column chart:

- X-axis: DimDate[MonthName] hoặc hierarchy Date.
- Y-axis: Net Revenue.
- Kiểm tháng sắp theo MonthNo.
- Nếu báo cáo có nhiều năm, dùng YearMonth và YearMonthKey.
- Thử lọc năm 2026 và 2027 để xác nhận tháng không bị gộp nhầm.

### 10.3. Slicer địa lý

Tạo slicer từ Geography hierarchy hoặc các trường Region/City:

- Chọn Việt Nam.
- Drill hoặc expand xuống Region.
- Chọn Miền Nam.
- Kiểm TP. Hồ Chí Minh và số liệu FactSales được lọc đúng.

### 10.4. Kiểm format

Tạo card cho Net Revenue, Units Sold và Margin %:

- Net Revenue hiển thị đơn vị VND.
- Units Sold là số nguyên.
- Margin % hiển thị phần trăm.
- Không có cột ID bị tự động Sum trong visual.
- Các nhãn và tiêu đề nói rõ đơn vị.

### 10.5. Kiểm trường ẩn

Mở Fields/Data pane ở chế độ report author:

- ProductID kỹ thuật không xuất hiện như trường để kéo.
- ProductName và Product hierarchy vẫn có.
- MonthNo và YearMonthKey không gây rối.
- Các measure quan trọng vẫn dễ tìm.
- Relationship và số liệu không thay đổi sau khi ẩn trường.

Ẩn trường không phải kiểm thử bảo mật. Hãy dùng tài khoản/role phù hợp để kiểm RLS/OLS riêng.

## 11. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Tạo hierarchy theo thứ tự ngược | Drill từ chi tiết lên tổng hoặc khó hiểu | Sắp cấp độ từ tổng quát đến chi tiết |
| Dùng Auto date/time cho mọi báo cáo doanh nghiệp | Nhiều date table ẩn và logic không nhất quán | Tạo DimDate dùng chung |
| Dùng MonthName mà không Sort by MonthNo | Tháng sắp alphabet | Sort MonthName theo MonthNo |
| Dùng MonthNo để sắp YearMonth | Tháng giữa nhiều năm bị đảo thứ tự | Dùng YearMonthKey |
| Một nhãn ánh xạ nhiều sort key | Power BI báo lỗi Sort by column hoặc thứ tự mơ hồ | Chọn sort key cùng grain với nhãn |
| Dùng CategorySort không duy nhất theo Category | Sort không hợp lệ | Đảm bảo mỗi Category có một CategorySort |
| Format số tiền bằng cách nối Text | Measure/cột không còn là số | Giữ kiểu số và dùng format string |
| Lưu tỷ lệ 15 thay vì 0,15 rồi đặt Percentage | Hiển thị 1.500% | Chuẩn hóa giá trị tỷ lệ và format |
| Để ProductID mặc định Sum | Visual tạo tổng mã vô nghĩa | Đặt Do not summarize và ẩn nếu không cần |
| Cộng cột MarginPct | Tỷ lệ tổng sai | Tạo measure từ tổng lợi nhuận/tổng doanh thu |
| Ẩn trường đang cần cho report author | Người dùng không tìm thấy trường | Giữ trường nghiệp vụ, chỉ ẩn trường kỹ thuật |
| Nghĩ Hide in report view là bảo mật | Dữ liệu vẫn có thể truy cập qua quyền khác | Dùng RLS/OLS và quyền nguồn phù hợp |
| Ẩn cả bảng Measures | Người dùng không tìm thấy measure | Giữ bảng measure hiển thị hoặc tổ chức riêng |
| Không thêm description | Người dùng hiểu sai định nghĩa KPI | Mô tả định nghĩa, đơn vị và cách tổng hợp |
| Visual sort override thứ tự model | Báo cáo hiển thị thứ tự khác mong đợi | Kiểm Sort by column và sort ở visual |
| Dùng hierarchy nhưng relationship sai | Drill cho số liệu lặp hoặc thiếu | Kiểm cardinality, filter direction và khóa dimension |

## 12. Bài tập thực hành

Dùng mô hình FactSales, DimDate, DimProduct và DimGeography trong bài. Người học cần thiết kế Fields pane để report author có thể phân tích doanh thu theo thời gian, sản phẩm và địa lý.

**Câu 1.** Tạo Product hierarchy theo Category → Subcategory → ProductName. Giải thích vì sao ProductID không nên là cấp đầu tiên cho người làm báo cáo.

**Câu 2.** Tạo Geography hierarchy theo Country → Region → City. Nêu điều kiện cần có để City được gắn đúng Region.

**Câu 3.** Tạo Date hierarchy theo Year → Quarter → MonthName → Date. Vì sao cần DimDate riêng trong semantic model dùng chung?

**Câu 4.** Viết các cột DAX Year, QuarterNo, Quarter, MonthNo, MonthName, YearMonthKey và YearMonth.

**Câu 5.** Thiết lập Sort by column cho MonthName, Quarter và YearMonth. Chọn sort key nào cho mỗi trường?

**Câu 6.** Vì sao không thể dùng MonthNo để sắp xếp một nhãn YearMonth nếu nhãn chứa nhiều năm?

**Câu 7.** Một cột Category có giá trị Phụ kiện nhưng CategorySort lần lượt là 2 và 5. Vì sao Power BI không thể dùng cột này làm Sort by column ổn định? Cách sửa?

**Câu 8.** Đặt format cho Net Revenue, Units Sold và Margin %. Giải thích sự khác nhau giữa data type và format.

**Câu 9.** ProductID, GeographyKey, MonthNo và YearMonthKey nên có default summarization/visibility như thế nào?

**Câu 10.** Vì sao Margin % nên là measure thay vì SUM hoặc AVERAGE một cột tỷ lệ trên fact?

**Câu 11.** Ẩn FactSales[ProductID] có làm mất relationship tới DimProduct không? Hide in report view có phải cơ chế bảo mật không?

**Câu 12.** Tạo display folders cho các measure Revenue, Profitability và Volume. Viết description cho Net Revenue và Margin %.

**Câu 13.** Lập checklist nghiệm thu Fields pane trước khi bàn giao semantic model cho report author.

### Gợi ý tự đối chiếu

1. Product hierarchy gồm Category, Subcategory, ProductName; ProductID là khóa kỹ thuật, hữu ích cho relationship nhưng không phải nhãn phân tích.
2. Country → Region → City; dimension cần khóa định danh duy nhất và mapping City thuộc đúng Region/Country.
3. DimDate dùng chung lịch, chuẩn hóa năm/quý/tháng và quan hệ với nhiều fact; tránh các date hierarchy tự động rời rạc.
4. Tạo từng calculated column riêng bằng Modeling → New column: Year dùng YEAR(Date), QuarterNo dùng QUARTER(Date), Quarter dùng "Q" & FORMAT(QuarterNo, "0"), MonthNo dùng MONTH(Date), MonthName dùng FORMAT(Date, "MMMM", "vi-VN"), YearMonthKey dùng YEAR(Date) * 100 + MONTH(Date), YearMonth dùng FORMAT(Date, "MMM yyyy", "vi-VN").
5. MonthName → MonthNo; Quarter → QuarterNo; YearMonth → YearMonthKey.
6. MonthNo lặp lại từ 1 đến 12 qua các năm, nên một nhãn YearMonth không có khóa thời gian duy nhất phù hợp; dùng YearMonthKey.
7. Một nhãn Phụ kiện ánh xạ hai sort key khác nhau; chuẩn hóa CategorySort để mỗi Category có đúng một thứ tự.
8. Net Revenue: Currency/Whole number theo VND; Units Sold: Whole number; Margin %: Percentage. Data type quyết định cách tính, format quyết định cách hiển thị.
9. ProductID và GeographyKey: Do not summarize, ẩn nếu không cần kéo; MonthNo/YearMonthKey: Do not summarize và ẩn nếu chỉ dùng để sort.
10. Margin tổng phải bằng tổng Gross Profit chia tổng Net Revenue; cộng hoặc trung bình tỷ lệ theo dòng có thể sai trọng số.
11. Relationship vẫn tồn tại và DAX có thể tiếp tục dùng cột ẩn; Hide in report view chỉ tổ chức Fields pane, không bảo vệ dữ liệu.
12. Revenue: Net Revenue; Profitability: Gross Profit, Margin %; Volume: Units Sold, Sales Lines. Description cần nêu định nghĩa, đơn vị và cách tổng hợp.
13. Kiểm hierarchy, sort keys, data type, format, default summarization, hidden fields, display folders, descriptions, relationships và RLS/OLS riêng.

### Checklist nghiệm thu mô hình cho report author

- [ ] Dimension và fact có grain, khóa và relationship rõ ràng.
- [ ] Product hierarchy đi từ Category xuống ProductName.
- [ ] Geography hierarchy đi từ Country xuống City.
- [ ] Date hierarchy dùng DimDate và các cấp độ theo thứ tự mong muốn.
- [ ] DimDate có ngày duy nhất, không null và liên tục; đã Mark as date table.
- [ ] MonthName được sắp theo MonthNo.
- [ ] Quarter được sắp theo QuarterNo.
- [ ] YearMonth được sắp theo YearMonthKey.
- [ ] Mỗi nhãn hiển thị ánh xạ tới một sort key nhất quán.
- [ ] Format của tiền, số lượng, tỷ lệ và ngày đúng đơn vị.
- [ ] Không nối chuỗi để thay thế kiểu số trong measure/cột.
- [ ] Default summarization phù hợp với ý nghĩa trường.
- [ ] Tỷ lệ được tính bằng measure phù hợp, không cộng tỷ lệ theo dòng.
- [ ] Khóa kỹ thuật và sort key được ẩn khi report author không cần dùng.
- [ ] Trường nghiệp vụ và hierarchy cần thiết vẫn hiển thị.
- [ ] Display folders gom measure theo nhóm dễ tìm.
- [ ] Description giải thích định nghĩa, đơn vị và cách sử dụng KPI.
- [ ] Relationship và kết quả measure không đổi sau khi ẩn trường.
- [ ] Hide in report view không bị nhầm với RLS/OLS hoặc bảo mật nguồn.
- [ ] Đã thử drill, slicer, sort, card, matrix và chart.
- [ ] Đã kiểm bằng vai trò người dùng đại diện trước khi phát hành.

**Ghi nhớ:** Hierarchy cung cấp đường drill từ tổng quát đến chi tiết; Sort by column bảo đảm nhãn hiển thị theo thứ tự nghiệp vụ; format giúp người dùng đọc đúng đơn vị; default summarization giảm nguy cơ tổng hợp sai; display folders và description giúp tìm hiểu trường; Hide in report view làm Fields pane gọn hơn mà không xóa relationship. Tổ chức các thuộc tính này có chủ đích để semantic model trở thành giao diện làm báo cáo rõ ràng và nhất quán.
