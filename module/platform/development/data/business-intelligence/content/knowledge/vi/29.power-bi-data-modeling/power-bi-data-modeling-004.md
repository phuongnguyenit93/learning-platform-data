# Chuyển bảng bán hàng phẳng thành mô hình sao có mức chi tiết rõ ràng

## Mục tiêu bài học

Một bảng bán hàng phẳng thường lặp lại tên khách hàng, khu vực, tên sản phẩm, nhóm hàng và thông tin kênh trên từng dòng giao dịch. Cấu trúc này thuận tiện khi xuất dữ liệu, nhưng khi đưa thẳng vào Power BI có thể làm mô hình cồng kềnh, gây nhầm lẫn khi tính số đơn, tạo quan hệ không rõ ràng và khiến cùng một chỉ tiêu được định nghĩa theo nhiều cách.

Mô hình sao (star schema) tách dữ liệu đo lường thành bảng fact và thông tin mô tả thành các bảng dimension. Tuy nhiên, bước quan trọng nhất không phải tạo thật nhiều bảng, mà là **xác định chính xác một dòng trong fact đại diện cho điều gì**. Nếu không thống nhất mức chi tiết (grain), các phép tổng hợp có thể đếm trùng hoặc cộng lặp.

Bài học này hướng dẫn chuyển một bảng bán hàng phẳng thành mô hình sao trong Power BI, bắt đầu từ việc khai báo grain, xác định fact/dimension, tạo khóa, thiết lập quan hệ và xây dựng measure.

Sau bài học, bạn có thể:

- Xác định grain của bảng fact và viết thành một câu có thể kiểm tra.
- Phân biệt fact table, dimension table và degenerate dimension.
- Chuyển một bảng bán hàng phẳng thành FactSales, DimDate, DimCustomer, DimProduct và DimChannel.
- Chọn khóa nghiệp vụ và khóa thay thế phù hợp.
- Thiết lập quan hệ một-nhiều, hướng lọc một chiều và xử lý các ngày có nhiều vai trò.
- Viết measure đếm đơn đúng với fact ở mức dòng hàng.
- Nhận diện lỗi nhân bản dữ liệu khi dimension không có khóa duy nhất.
- Kiểm tra tổng tiền, số dòng, số đơn và dữ liệu không ánh xạ được.
- Biết khi nào cần bridge table, snapshot hoặc fact riêng cho cấp đơn hàng.
- Tổ chức mô hình có thể mở rộng và dễ sử dụng cho báo cáo BI.

Bài thuộc chương **Mô hình dữ liệu Power BI** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Dữ liệu minh họa:** Bảng bán hàng trong bài có 8 dòng, tất cả giá trị tiền đều là VND. Mỗi dòng là một mặt hàng trong một đơn. Discount được ghi ở cấp dòng hàng. Measure Giá trị bán thuần được tính bằng GrossAmount trừ DiscountAmount. Đây là mô hình học tập, không mặc định là định nghĩa doanh thu kế toán.

## 1. Vì sao không nên dùng bảng phẳng làm mô hình cuối cùng?

Một bảng phẳng thường trộn hai loại thông tin:

- **Sự kiện đo lường:** số lượng, đơn giá, giá trị trước giảm giá, giảm giá và giá trị bán thuần.
- **Thông tin mô tả:** ngày, khách hàng, khu vực, sản phẩm, nhóm hàng và kênh bán.

Ví dụ, một khách hàng mua nhiều sản phẩm trong nhiều đơn. Tên và khu vực khách hàng lặp lại trên từng dòng. Tên sản phẩm và nhóm hàng cũng lặp lại mỗi lần sản phẩm xuất hiện.

Bảng phẳng hữu ích cho trao đổi dữ liệu, nhưng có một số hạn chế khi làm mô hình:

- Thay đổi tên khách hàng có thể phải cập nhật nhiều dòng.
- Danh mục sản phẩm lặp lại làm tăng kích thước mô hình.
- Quan hệ giữa các bảng khó kiểm soát nếu dùng tên thay vì mã.
- Người viết báo cáo dễ cộng nhầm trường không có tính cộng dồn.
- Đếm số đơn bằng COUNTROWS có thể đếm số dòng hàng thay vì số đơn.
- Các thuộc tính mô tả có thể bị dùng làm khóa dù không duy nhất.

Mô hình sao tách các chiều phân tích khỏi sự kiện giao dịch. Người dùng lọc theo ngày, khách hàng, sản phẩm hoặc kênh, còn các measure tính trên fact.

## 2. Bước đầu tiên: xác định grain của FactSales

### 2.1. Grain là gì?

Grain là mức chi tiết của một dòng trong bảng fact. Nó phải mô tả được mỗi dòng đại diện cho một sự kiện nghiệp vụ cụ thể.

Trong bài này, grain được xác định là:

**Một dòng FactSales đại diện cho một mặt hàng trong một đơn hàng tại thời điểm bán.**

Điều đó có nghĩa:

- Một đơn có thể có nhiều dòng fact.
- Một order_id có thể xuất hiện nhiều lần.
- Mỗi cặp order_id + order_line_no chỉ xuất hiện một lần trong nguồn của ví dụ.
- Quantity, GrossAmount, DiscountAmount và NetSalesAmount được ghi nhận ở cấp dòng hàng.

### 2.2. Grain quyết định cách tính measure

Nếu FactSales ở mức dòng hàng:

- Tổng số lượng: cộng Quantity.
- Giá trị bán thuần: cộng NetSalesAmount.
- Số đơn: đếm OrderID phân biệt, không đếm số dòng.
- Số khách hàng: đếm CustomerKey phân biệt.
- Đơn giá: không cộng đơn giá của các dòng.

Ví dụ đơn O1001 có hai dòng sản phẩm. FactSales có hai bản ghi nhưng chỉ có một đơn hàng. Nếu dùng COUNTROWS(FactSales) làm số đơn, kết quả sẽ lớn hơn thực tế.

### 2.3. Grain cần được ghi lại trong tài liệu mô hình

Một mô tả grain tốt có thể được kiểm tra bằng khóa:

- Business key của dòng: OrderID + OrderLineNo, trong phạm vi một hệ thống nguồn.
- Nếu có nhiều hệ thống nguồn: SourceSystem + OrderID + OrderLineNo.
- Một khóa dòng duy nhất phải xác định đúng một sự kiện bán hàng.

Không viết grain chung chung như “mỗi dòng là một giao dịch” nếu từ giao dịch có thể hiểu là đơn hàng, dòng hàng, thanh toán hoặc lần giao hàng. Hãy nêu rõ đơn vị nghiệp vụ.

## 3. Dữ liệu nguồn bán hàng phẳng

Giả sử nhóm BI nhận một bảng SalesExport có cấu trúc:

| Cột nguồn | Ý nghĩa |
|---|---|
| order_id | Mã đơn hàng |
| order_line_no | Số thứ tự dòng trong đơn |
| order_date | Ngày đặt hàng |
| customer_code | Mã khách hàng |
| customer_name | Tên khách hàng |
| region | Khu vực khách hàng |
| product_code | Mã sản phẩm |
| product_name | Tên sản phẩm |
| category | Nhóm sản phẩm |
| channel | Kênh bán |
| quantity | Số lượng |
| unit_price | Đơn giá |
| discount_amount | Giảm giá tại dòng |

Bộ dữ liệu có 8 dòng:

| order_id | line | order_date | customer_code | customer_name | region | product_code | product_name | category | channel | qty | unit_price | discount |
|---|---:|---|---|---|---|---|---|---|---|---:|---:|---:|
| O1001 | 1 | 05/01/2026 | C01 | An | Hà Nội | P01 | Keyboard | Accessories | Online | 2 | 500.000 | 50.000 |
| O1001 | 2 | 05/01/2026 | C01 | An | Hà Nội | P02 | Mouse | Accessories | Online | 1 | 250.000 | 0 |
| O1002 | 1 | 06/01/2026 | C02 | Bình | Đà Nẵng | P03 | Monitor | Displays | Store | 1 | 3.000.000 | 150.000 |
| O1003 | 1 | 02/02/2026 | C01 | An | Hà Nội | P01 | Keyboard | Accessories | Online | 1 | 500.000 | 25.000 |
| O1003 | 2 | 02/02/2026 | C01 | An | Hà Nội | P04 | Desk | Furniture | Online | 1 | 2.000.000 | 100.000 |
| O1004 | 1 | 15/02/2026 | C03 | Chi | TP.HCM | P02 | Mouse | Accessories | Store | 3 | 250.000 | 0 |
| O1005 | 1 | 01/03/2026 | C04 | Dũng | TP.HCM | P03 | Monitor | Displays | Online | 2 | 3.000.000 | 300.000 |
| O1005 | 2 | 01/03/2026 | C04 | Dũng | TP.HCM | P04 | Desk | Furniture | Online | 1 | 2.000.000 | 0 |

Trong ví dụ, dữ liệu đã được chuẩn hóa sơ bộ: mã không rỗng, ngày hợp lệ, mỗi dòng có một sản phẩm, đơn giá và số lượng là số. Trong triển khai thật, phải kiểm tra các điều kiện này trước khi tạo mô hình.

### 3.1. Tính giá trị tại cấp dòng hàng

Công thức:

\[
GrossAmount = Quantity \times UnitPrice
\]

\[
NetSalesAmount = GrossAmount - DiscountAmount
\]

Ví dụ O1001, dòng 1:

- Quantity = 2.
- UnitPrice = 500.000 VND.
- GrossAmount = 1.000.000 VND.
- DiscountAmount = 50.000 VND.
- NetSalesAmount = 950.000 VND.

### 3.2. Bảng đối soát nguồn

| Chỉ tiêu | Kết quả |
|---|---:|
| Số dòng hàng | 8 |
| Số đơn phân biệt | 5 |
| Số khách hàng | 4 |
| Số sản phẩm | 4 |
| Tổng số lượng | 12 |
| GrossAmount | 15.500.000 VND |
| DiscountAmount | 625.000 VND |
| NetSalesAmount | 14.875.000 VND |

Tổng NetSalesAmount phải bằng GrossAmount trừ DiscountAmount:

\[
15.500.000 - 625.000 = 14.875.000
\]

Đây là bộ số chuẩn để đối chiếu sau khi tách bảng.

## 4. Xác định bảng fact và các bảng dimension

### 4.1. FactSales — bảng sự kiện bán hàng

FactSales lưu các dòng hàng theo grain đã khai báo.

Các cột chính:

- OrderID.
- OrderLineNo.
- DateKey.
- CustomerKey.
- ProductKey.
- ChannelKey.
- Quantity.
- UnitPrice.
- GrossAmount.
- DiscountAmount.
- NetSalesAmount.

OrderID và OrderLineNo là các thuộc tính định danh giao dịch ở cấp dòng. Trong mô hình sao, có thể giữ OrderID trong fact như một **degenerate dimension**: mã nghiệp vụ có ích cho lọc/đếm/tra cứu nhưng không cần bảng dimension riêng nếu không có thuộc tính mô tả cấp đơn.

### 4.2. DimDate — chiều thời gian

DimDate có một dòng cho mỗi ngày trong phạm vi báo cáo:

- DateKey.
- Date.
- Day.
- MonthNumber.
- MonthName.
- Quarter.
- Year.

Một khóa ngày dạng số có thể dùng định dạng YYYYMMDD, ví dụ 20260105. Cột Date vẫn nên là kiểu Date thực để hỗ trợ tính toán thời gian và đánh dấu Date Table trong Power BI.

### 4.3. DimCustomer — chiều khách hàng

DimCustomer có một dòng cho mỗi khách hàng theo quy tắc duy nhất:

- CustomerKey.
- CustomerCode.
- CustomerName.
- Region.

CustomerCode là mã nghiệp vụ từ nguồn. CustomerKey là khóa thay thế của dimension trong mô hình.

### 4.4. DimProduct — chiều sản phẩm

DimProduct có một dòng cho mỗi sản phẩm:

- ProductKey.
- ProductCode.
- ProductName.
- Category.

Category được lưu như thuộc tính của sản phẩm. Không cần tách DimCategory thành bảng riêng trong ví dụ đơn giản này. Chỉ tạo dimension riêng nếu nhóm hàng có thuộc tính, quy tắc quản lý hoặc quan hệ độc lập cần phân tích.

### 4.5. DimChannel — chiều kênh bán

DimChannel có một dòng cho mỗi kênh:

- ChannelKey.
- ChannelCode.
- ChannelName.

Trong ví dụ, có hai kênh Online và Store. Nếu kênh có nhiều thuộc tính quản trị như nhóm kênh, đối tác, loại điểm bán, các thuộc tính này có thể nằm trong dimension.

### 4.6. Sơ đồ mô hình sao

~~~mermaid
erDiagram
    DimDate ||--o{ FactSales : "DateKey"
    DimCustomer ||--o{ FactSales : "CustomerKey"
    DimProduct ||--o{ FactSales : "ProductKey"
    DimChannel ||--o{ FactSales : "ChannelKey"

    DimDate {
        int DateKey PK
        date Date
        int Year
        int MonthNumber
        string MonthName
        string Quarter
    }
    DimCustomer {
        int CustomerKey PK
        string CustomerCode
        string CustomerName
        string Region
    }
    DimProduct {
        int ProductKey PK
        string ProductCode
        string ProductName
        string Category
    }
    DimChannel {
        int ChannelKey PK
        string ChannelName
    }
    FactSales {
        int DateKey FK
        int CustomerKey FK
        int ProductKey FK
        int ChannelKey FK
        string OrderID
        int OrderLineNo
        int Quantity
        decimal UnitPrice
        decimal GrossAmount
        decimal DiscountAmount
        decimal NetSalesAmount
    }
~~~

Các dimension nằm ở phía một, FactSales nằm ở phía nhiều. Bộ lọc từ dimension đi xuống fact để phân tích chỉ tiêu.

## 5. Xây dựng các dimension từ bảng phẳng

### 5.1. Bắt đầu bằng query staging

Trong Power Query, tạo query staging tên stgSalesRaw:

1. Kết nối nguồn SalesExport.
2. Đặt kiểu dữ liệu ban đầu rõ ràng.
3. Trim mã và văn bản theo quy tắc nguồn.
4. Kiểm tra khóa dòng OrderID + OrderLineNo.
5. Kiểm tra số lượng, đơn giá, giảm giá và ngày.
6. Giữ cột nguồn để truy vết.
7. Chưa xóa bản ghi lỗi trước khi có báo cáo chất lượng.

Query staging là lớp giữ dữ liệu gần với nguồn và thực hiện kiểm tra ban đầu. Không tạo nhiều logic nghiệp vụ khác nhau trên cùng một nguồn nếu có thể tham chiếu một staging query chung.

### 5.2. Tạo DimCustomer

Tạo query tham chiếu từ staging:

~~~powerquery
let
    Source = stgSalesRaw,
    Selected = Table.SelectColumns(
        Source,
        {"customer_code", "customer_name", "region"}
    ),
    DistinctCustomers = Table.Distinct(
        Selected,
        {"customer_code"}
    ),
    Sorted = Table.Sort(
        DistinctCustomers,
        {{"customer_code", Order.Ascending}}
    ),
    AddCustomerKey = Table.AddIndexColumn(
        Sorted,
        "CustomerKey",
        1,
        1,
        Int64.Type
    )
in
    AddCustomerKey
~~~

Đây là ví dụ đơn giản khi một customer_code chỉ có một phiên bản tên và region trong phạm vi mô hình. Trước khi dùng Table.Distinct, phải kiểm tra cùng một customer_code có bị gắn nhiều tên hoặc nhiều region không.

Không chọn một dòng bất kỳ khi một mã khách hàng có nhiều thuộc tính khác nhau mà chưa có quy tắc. Cần xác định bản ghi hiện hành, ngày hiệu lực hoặc quy tắc ưu tiên từ owner dữ liệu.

### 5.3. Tạo DimProduct

~~~powerquery
let
    Source = stgSalesRaw,
    Selected = Table.SelectColumns(
        Source,
        {"product_code", "product_name", "category"}
    ),
    DistinctProducts = Table.Distinct(
        Selected,
        {"product_code"}
    ),
    Sorted = Table.Sort(
        DistinctProducts,
        {{"product_code", Order.Ascending}}
    ),
    AddProductKey = Table.AddIndexColumn(
        Sorted,
        "ProductKey",
        1,
        1,
        Int64.Type
    )
in
    AddProductKey
~~~

Kiểm tra mỗi product_code chỉ ánh xạ đến một product_name và category theo quy tắc dimension hiện tại. Nếu category thay đổi theo thời gian và báo cáo cần giữ lịch sử phân loại, cần mô hình lịch sử thay đổi dimension thay vì chỉ lấy giá trị mới nhất.

### 5.4. Tạo DimChannel

~~~powerquery
let
    Source = stgSalesRaw,
    Selected = Table.SelectColumns(Source, {"channel"}),
    Renamed = Table.RenameColumns(
        Selected,
        {{"channel", "channel_name"}}
    ),
    DistinctChannels = Table.Distinct(Renamed),
    Sorted = Table.Sort(
        DistinctChannels,
        {{"channel_name", Order.Ascending}}
    ),
    AddChannelKey = Table.AddIndexColumn(
        Sorted,
        "ChannelKey",
        1,
        1,
        Int64.Type
    )
in
    AddChannelKey
~~~

Nếu nguồn có channel_code ổn định, hãy dùng channel_code làm business key thay vì tên hiển thị. Tên kênh có thể đổi cách viết hoặc ngôn ngữ.

### 5.5. Tạo DimDate

DimDate nên có một dòng cho mỗi ngày liên tục trong khoảng thời gian báo cáo. Có thể lấy min/max từ dữ liệu đã kiểm tra rồi tạo lịch:

~~~powerquery
let
    Dates = List.RemoveNulls(stgSalesRaw[order_date]),
    MinDate = Date.StartOfYear(List.Min(Dates)),
    MaxDate = Date.EndOfYear(List.Max(Dates)),
    DateList = List.Dates(
        MinDate,
        Duration.Days(MaxDate - MinDate) + 1,
        #duration(1, 0, 0, 0)
    ),
    DateTable = Table.FromList(
        DateList,
        Splitter.SplitByNothing(),
        {"Date"}
    ),
    Typed = Table.TransformColumnTypes(
        DateTable,
        {{"Date", type date}}
    ),
    AddDateKey = Table.AddColumn(
        Typed,
        "DateKey",
        each Date.Year([Date]) * 10000
            + Date.Month([Date]) * 100
            + Date.Day([Date]),
        Int64.Type
    ),
    AddYear = Table.AddColumn(
        AddDateKey,
        "Year",
        each Date.Year([Date]),
        Int64.Type
    ),
    AddMonthNumber = Table.AddColumn(
        AddYear,
        "MonthNumber",
        each Date.Month([Date]),
        Int64.Type
    ),
    AddMonthName = Table.AddColumn(
        AddMonthNumber,
        "MonthName",
        each Date.ToText([Date], "MMMM", "vi-VN"),
        type text
    ),
    AddQuarter = Table.AddColumn(
        AddMonthName,
        "Quarter",
        each "Q" & Text.From(Date.QuarterOfYear([Date])),
        type text
    ),
    AddYearMonth = Table.AddColumn(
        AddQuarter,
        "YearMonth",
        each Date.ToText([Date], "yyyy-MM", "en-US"),
        type text
    ),
    AddYearMonthSort = Table.AddColumn(
        AddYearMonth,
        "YearMonthSort",
        each Date.Year([Date]) * 100 + Date.Month([Date]),
        Int64.Type
    )
in
    AddYearMonthSort
~~~

Mẫu này giả định có ít nhất một ngày hợp lệ. Trong pipeline thật, nếu Dates rỗng hoặc toàn bộ ngày lỗi, phải trả lỗi kiểm soát rõ ràng thay vì gọi List.Min/List.Max.

Nếu cần phân tích theo ngày giao hàng hoặc ngày thanh toán, DimDate phải bao phủ cả phạm vi các ngày đó. Có thể dùng cùng một bảng ngày với quan hệ inactive hoặc tạo các role-playing date dimensions tùy nhu cầu sử dụng.

### 5.6. Vì sao không nên tạo dimension bằng cách distinct theo tên?

Tên có thể:

- Bị viết khác nhau.
- Đổi theo thời gian.
- Trùng giữa hai khách hàng hoặc sản phẩm.
- Có khoảng trắng hoặc khác biệt chữ hoa/thường.

Dùng mã nghiệp vụ đã được quản lý làm business key. Dimension phải có đúng một dòng cho mỗi key được dùng trong quan hệ.

## 6. Khóa nghiệp vụ, khóa thay thế và khóa dòng fact

### 6.1. Business key

Business key là mã từ hệ thống nghiệp vụ, ví dụ:

- CustomerCode = C01.
- ProductCode = P01.
- OrderID = O1001.

Business key giúp truy ngược đến hệ thống nguồn và thường được dùng để tìm thực thể khi nạp dữ liệu.

### 6.2. Surrogate key

Surrogate key là khóa thay thế do hệ thống dữ liệu tạo ra, ví dụ:

- CustomerKey = 101.
- ProductKey = 201.
- ChannelKey = 1.

Khóa thay thế thường là số nguyên, không mang ý nghĩa nghiệp vụ. Nó giúp quản lý dimension và các phiên bản lịch sử, đồng thời tách mô hình khỏi cách mã hóa của hệ thống nguồn.

### 6.3. Khi nào dùng business key trực tiếp trong Power BI?

Trong một mô hình nhỏ, nguồn đã có mã duy nhất, ổn định và không cần lưu lịch sử phiên bản dimension, có thể dùng CustomerCode/ProductCode làm khóa quan hệ trực tiếp.

Nếu dùng business key trực tiếp:

- Phải đảm bảo duy nhất ở phía dimension.
- Cùng kiểu dữ liệu ở hai phía.
- Không có null/blank.
- Không có khoảng trắng hoặc khác biệt định dạng chưa chuẩn hóa.
- Không dùng tên hiển thị làm khóa.

### 6.4. Cẩn thận với Index Column làm surrogate key

Power Query có thể thêm Index Column vào dimension. Điều này hữu ích trong một số mô hình nhỏ nếu fact tra cứu khóa từ chính dimension được tạo trong cùng lần refresh.

Tuy nhiên, index không tự ổn định giữa các lần refresh. Khi thêm một mã mới và thứ tự sắp xếp thay đổi, key số có thể dịch chuyển. Nếu fact và dimension được tính nhất quán trong cùng một lần refresh thì quan hệ có thể vẫn khớp, nhưng key không phù hợp làm khóa bền vững cho lịch sử, incremental load hoặc nhiều pipeline độc lập.

Trong các đoạn M minh họa ở mục 5, CustomerKey, ProductKey và ChannelKey được tạo bằng Index Column sau khi dimension đã được sắp xếp. Đây là cách tạo khóa để minh họa quy trình Merge trong cùng một lần refresh; fact phải tra cứu đúng các dimension query đó, không tự tạo index riêng. Trong hệ thống sản xuất, ưu tiên surrogate key được quản lý bền vững trong data warehouse/ETL. Nếu chưa có kho dữ liệu và business key ổn định, có thể dùng business key làm relationship key trong Power BI.

### 6.5. Khóa dòng fact

Với grain một dòng trên một order line, khóa tự nhiên của dòng là:

**SourceSystem + OrderID + OrderLineNo**

Nếu hệ thống nguồn bảo đảm OrderID duy nhất toàn cục, có thể chỉ cần OrderID + OrderLineNo. Nếu không, phải thêm SourceSystem hoặc mã tenant.

Không dùng một OrderID lặp lại làm khóa duy nhất cho từng dòng fact.

## 7. Tạo FactSales bằng cách gắn khóa dimension

Sau khi tạo các dimension, FactSales cần chứa khóa liên kết và các measure ở cấp dòng hàng.

### 7.1. Giữ các cột sự kiện và chỉ tiêu

Bắt đầu từ staging:

- OrderID.
- OrderLineNo.
- OrderDate.
- CustomerCode.
- ProductCode.
- Channel.
- Quantity.
- UnitPrice.
- DiscountAmount.

Tạo GrossAmount và NetSalesAmount:

~~~powerquery
let
    Source = stgSalesRaw,
    AddGross = Table.AddColumn(
        Source,
        "GrossAmount",
        each [quantity] * [unit_price],
        type number
    ),
    AddNet = Table.AddColumn(
        AddGross,
        "NetSalesAmount",
        each [GrossAmount] - [discount_amount],
        type number
    )
in
    AddNet
~~~

Cần kiểm tra Quantity, UnitPrice và DiscountAmount là số hợp lệ, không null ngoài quy tắc cho phép. Nếu nguồn đã có GrossAmount hoặc NetSalesAmount, đối chiếu với công thức thay vì mặc nhiên tin một trong hai.

### 7.2. Gắn CustomerKey bằng Merge

Ví dụ dimension có CustomerCode và CustomerKey:

~~~powerquery
let
    Source = SalesWithAmounts,
    MergedCustomer = Table.NestedJoin(
        Source,
        {"customer_code"},
        DimCustomer,
        {"customer_code"},
        "Customer",
        JoinKind.LeftOuter
    ),
    ExpandedCustomer = Table.ExpandTableColumn(
        MergedCustomer,
        "Customer",
        {"CustomerKey"},
        {"CustomerKey"}
    )
in
    ExpandedCustomer
~~~

Làm tương tự cho ProductKey và ChannelKey. DateKey có thể được tạo từ order_date theo quy tắc YYYYMMDD hoặc tra cứu từ DimDate.

Đoạn dưới đây ghép đủ các khóa trong ví dụ. DimCustomer, DimProduct và DimChannel là các query đã tạo ở mục 5; các cột key được tạo trong chính những query đó:

~~~powerquery
let
    Source = SalesWithAmounts,
    MergeCustomer = Table.NestedJoin(
        Source,
        {"customer_code"},
        DimCustomer,
        {"customer_code"},
        "Customer",
        JoinKind.LeftOuter
    ),
    ExpandCustomer = Table.ExpandTableColumn(
        MergeCustomer,
        "Customer",
        {"CustomerKey"},
        {"CustomerKey"}
    ),
    MergeProduct = Table.NestedJoin(
        ExpandCustomer,
        {"product_code"},
        DimProduct,
        {"product_code"},
        "Product",
        JoinKind.LeftOuter
    ),
    ExpandProduct = Table.ExpandTableColumn(
        MergeProduct,
        "Product",
        {"ProductKey"},
        {"ProductKey"}
    ),
    MergeChannel = Table.NestedJoin(
        ExpandProduct,
        {"channel"},
        DimChannel,
        {"channel_name"},
        "Channel",
        JoinKind.LeftOuter
    ),
    ExpandChannel = Table.ExpandTableColumn(
        MergeChannel,
        "Channel",
        {"ChannelKey"},
        {"ChannelKey"}
    ),
    AddDateKey = Table.AddColumn(
        ExpandChannel,
        "DateKey",
        each Date.Year([order_date]) * 10000
            + Date.Month([order_date]) * 100
            + Date.Day([order_date]),
        Int64.Type
    ),
    FactColumns = Table.SelectColumns(
        AddDateKey,
        {
            "order_id",
            "order_line_no",
            "DateKey",
            "CustomerKey",
            "ProductKey",
            "ChannelKey",
            "quantity",
            "unit_price",
            "GrossAmount",
            "discount_amount",
            "NetSalesAmount"
        }
    ),
    RenamedFactColumns = Table.RenameColumns(
        FactColumns,
        {
            {"order_id", "OrderID"},
            {"order_line_no", "OrderLineNo"},
            {"quantity", "Quantity"},
            {"unit_price", "UnitPrice"},
            {"discount_amount", "DiscountAmount"}
        }
    )
in
    RenamedFactColumns
~~~

Đây là phần cốt lõi của FactSales cho mô hình mẫu. Nếu dùng business key trực tiếp thay surrogate key, giữ các mã customer_code, product_code và channel trong fact, rồi tạo quan hệ bằng các mã đó. Không trộn hai cách trong cùng một quan hệ.

Với thứ tự sắp xếp trong các query dimension ở mục 5, các khóa minh họa là:

| Dimension | Business key | Surrogate key |
|---|---|---:|
| DimCustomer | C01 | 1 |
| DimCustomer | C02 | 2 |
| DimCustomer | C03 | 3 |
| DimCustomer | C04 | 4 |
| DimProduct | P01 | 1 |
| DimProduct | P02 | 2 |
| DimProduct | P03 | 3 |
| DimProduct | P04 | 4 |
| DimChannel | Online | 1 |
| DimChannel | Store | 2 |

Ví dụ các dòng đầu ra FactSales:

| OrderID | Line | DateKey | CustomerKey | ProductKey | ChannelKey | Quantity | GrossAmount | DiscountAmount | NetSalesAmount |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| O1001 | 1 | 20260105 | 1 | 1 | 1 | 2 | 1.000.000 | 50.000 | 950.000 |
| O1001 | 2 | 20260105 | 1 | 2 | 1 | 1 | 250.000 | 0 | 250.000 |
| O1002 | 1 | 20260106 | 2 | 3 | 2 | 1 | 3.000.000 | 150.000 | 2.850.000 |
| O1003 | 1 | 20260202 | 1 | 1 | 1 | 1 | 500.000 | 25.000 | 475.000 |

FactSales vẫn có 8 dòng sau khi hoàn tất; bảng trên chỉ hiển thị 4 dòng đầu để minh họa khóa được gắn từ các dimension.

### 7.3. Không để Merge làm tăng số dòng fact

Nếu DimCustomer có hai dòng cho cùng CustomerCode, một dòng nguồn có thể khớp với nhiều dòng dimension. Khi Expand, số dòng fact tăng lên và tổng tiền có thể bị nhân đôi.

Trước khi Merge:

- Đếm số dòng theo business key ở dimension.
- Xác nhận key duy nhất.
- Xác nhận không có key null.
- Kiểm tra số dòng fact trước và sau Merge.
- Kiểm tra các khóa không tìm thấy.

Với phép Left Outer Join tới dimension có key duy nhất, số dòng fact sau Expand phải bằng số dòng trước Merge.

### 7.4. Xử lý khóa không ánh xạ được

Nếu CustomerCode trong fact không tìm thấy trong DimCustomer:

- Không tự xóa dòng bán hàng.
- Ghi nhận dòng ngoại lệ.
- Tìm nguyên nhân: mã mới, sai chính tả, khoảng trắng, thiếu master data hoặc sai mapping.
- Có thể dùng một member Unknown/Not Assigned với khóa quy ước nếu tổ chức có chính sách.
- Giữ trạng thái để theo dõi tỷ lệ chưa ánh xạ.

Không gán tùy tiện một khách hàng có thật để làm mất blank trong báo cáo.

### 7.5. Tạo DateKey

Với ngày đã là Date:

~~~powerquery
Table.AddColumn(
    Source,
    "DateKey",
    each Date.Year([order_date]) * 10000
        + Date.Month([order_date]) * 100
        + Date.Day([order_date]),
    Int64.Type
)
~~~

DateKey phải khớp với DimDate. Nếu ngày nguồn có timestamp, xác định timezone và ngày nghiệp vụ trước khi lấy phần Date.

### 7.6. Chọn cột cuối cùng của FactSales

FactSales cuối cùng có thể gồm:

| Cột | Vai trò |
|---|---|
| DateKey | FK tới DimDate |
| CustomerKey | FK tới DimCustomer |
| ProductKey | FK tới DimProduct |
| ChannelKey | FK tới DimChannel |
| OrderID | Degenerate dimension / mã đơn |
| OrderLineNo | Thành phần khóa dòng |
| Quantity | Measure cộng dồn |
| UnitPrice | Giá tại dòng, không cộng trực tiếp |
| GrossAmount | Measure cộng dồn |
| DiscountAmount | Measure cộng dồn |
| NetSalesAmount | Measure cộng dồn |

Có thể giữ SourceSystem và source_record để truy vết. Không cần đưa customer_name, region, product_name, category và channel_name lặp lại vào fact nếu các thuộc tính đó đã có trong dimension.

## 8. Thiết lập quan hệ trong Power BI

### 8.1. Quan hệ chuẩn trong mô hình sao

Mỗi dimension kết nối tới FactSales bằng quan hệ:

- Cardinality: One-to-many (1:*).
- Phía One: dimension.
- Phía Many: FactSales.
- Cross-filter direction: Single.
- Relationship: Active cho vai trò mặc định.

Sơ đồ quan hệ:

~~~text
DimDate       1 ───── * FactSales
DimCustomer   1 ───── * FactSales
DimProduct    1 ───── * FactSales
DimChannel    1 ───── * FactSales
~~~

### 8.2. Vì sao ưu tiên Single direction?

Hướng lọc một chiều từ dimension sang fact giúp đường lọc rõ ràng và giảm nguy cơ tạo đường truyền filter vòng hoặc mơ hồ.

Ví dụ, chọn Region = Hà Nội trong DimCustomer sẽ lọc các dòng FactSales của khách hàng thuộc Hà Nội. Không cần bật Both để measure Net Sales hoạt động.

### 8.3. Khi nào Both có thể gây vấn đề?

Cross-filter Both có thể:

- Tạo nhiều đường lọc giữa các bảng.
- Gây kết quả bất ngờ khi có nhiều dimension và bridge.
- Làm khó giải thích vì sao một slicer ảnh hưởng đến visual khác.
- Tăng độ phức tạp khi xử lý nhiều-nhiều.

Chỉ bật Both khi có lý do mô hình rõ ràng, hiểu tác động và đã kiểm thử. Không dùng Both như cách chữa mọi quan hệ không hoạt động.

### 8.4. Ẩn cột kỹ thuật khỏi Report View

Sau khi thiết lập quan hệ, có thể ẩn:

- CustomerKey, ProductKey, ChannelKey, DateKey trong dimension hoặc fact nếu người dùng không cần kéo trực tiếp.
- Các cột raw và cột hỗ trợ kỹ thuật.
- Cột khóa dòng nội bộ.

Giữ các trường nghiệp vụ có ý nghĩa như CustomerName, ProductName, Category, Region, Date và ChannelName. Đặt tên measure thống nhất để người dùng chọn đúng chỉ tiêu.

### 8.5. Không nối dimension trực tiếp với nhau khi không cần

Trong mô hình sao cơ bản, dimension lọc fact. Ví dụ DimCustomer không cần nối trực tiếp DimProduct. Nếu có quan hệ phân cấp độc lập, hãy cân nhắc snowflake hoặc bridge dựa trên yêu cầu thực tế, nhưng đừng tạo thêm đường quan hệ chỉ để tránh một bước làm sạch.

## 9. Quan hệ ngày và nhiều vai trò của DimDate

Một bảng fact có thể có nhiều ngày:

- OrderDate: ngày đặt hàng.
- ShipDate: ngày giao hàng.
- PaymentDate: ngày thanh toán.
- ReturnDate: ngày trả hàng.

Một DimDate duy nhất có thể kết nối với nhiều cột ngày, nhưng trong Power BI chỉ một quan hệ giữa cùng hai bảng có thể active tại một thời điểm theo mô hình thông thường.

### 9.1. Dùng một quan hệ active và các quan hệ inactive

Ví dụ:

- DimDate[DateKey] → FactSales[OrderDateKey] là active.
- DimDate[DateKey] → FactSales[ShipDateKey] là inactive.

Measure theo ngày giao hàng có thể kích hoạt quan hệ inactive:

~~~dax
Net Sales =
SUM ( FactSales[NetSalesAmount] )

Net Sales by Ship Date =
CALCULATE (
    [Net Sales],
    USERELATIONSHIP (
        DimDate[DateKey],
        FactSales[ShipDateKey]
    )
)
~~~

Khi dùng measure Net Sales by Ship Date, bộ lọc ngày từ DimDate sẽ được áp dụng qua quan hệ ShipDate trong phép tính đó.

Ví dụ này giả định FactSales có thêm cột ShipDateKey và quan hệ inactive tương ứng. Nếu nguồn chỉ có OrderDate, không tạo measure theo Ship Date cho đến khi có trường dữ liệu giao hàng đáng tin cậy.

### 9.2. Dùng role-playing dimensions khi người dùng cần nhiều slicer ngày độc lập

Nếu người dùng cần cùng lúc chọn Order Date và Ship Date trong các slicer khác nhau, có thể tạo hai bản dimension:

- DimOrderDate.
- DimShipDate.

Mỗi dimension có quan hệ active riêng tới cột ngày tương ứng. Đây là cách role-playing dimension giúp mỗi vai trò ngày có tên và bộ lọc độc lập.

### 9.3. Mark as Date Table

Trong Power BI Desktop:

1. Chọn bảng DimDate.
2. Chọn **Table tools → Mark as date table**.
3. Chọn cột Date có kiểu Date, duy nhất và không null.
4. Xác nhận.

DimDate cần có đủ ngày liên tục trong phạm vi cần phân tích. Cột Date phải là duy nhất và không có giá trị trống.

### 9.4. Sắp xếp tên tháng

Nếu MonthName là text, Power BI có thể sắp xếp theo alphabet. Chọn MonthName và dùng **Sort by column → MonthNumber**. Nếu có nhiều năm trên cùng biểu đồ, dùng YearMonth hoặc YearMonthSort để tránh gộp tháng 1 của nhiều năm thành một nhóm.

## 10. Xây dựng measure đúng với grain

Sau khi mô hình có quan hệ rõ ràng, tạo measure DAX thay vì cộng cột ở nhiều visual theo các cách khác nhau.

### 10.1. Giá trị bán thuần

~~~dax
Net Sales =
SUM ( FactSales[NetSalesAmount] )
~~~

Measure cộng NetSalesAmount của các dòng fact trong filter context hiện tại.

### 10.2. Gross và Discount

~~~dax
Gross Sales =
SUM ( FactSales[GrossAmount] )

Discount Amount =
SUM ( FactSales[DiscountAmount] )
~~~

Có thể kiểm tra:

~~~dax
Sales Reconciliation =
[Gross Sales] - [Discount Amount] - [Net Sales]
~~~

Kết quả phải bằng 0 nếu các cột được tính nhất quán.

### 10.3. Số lượng sản phẩm

~~~dax
Units Sold =
SUM ( FactSales[Quantity] )
~~~

### 10.4. Số đơn hàng

~~~dax
Order Count =
DISTINCTCOUNT ( FactSales[OrderID] )
~~~

Không dùng COUNTROWS(FactSales) làm số đơn vì grain là một dòng trên một order line. Trong hệ thống nhiều nguồn, dùng khóa đơn duy nhất theo phạm vi toàn mô hình, ví dụ OrderKey hoặc SourceSystem + OrderID.

Đảm bảo OrderID không null/blank trước khi tính measure này. DISTINCTCOUNT có thể tính BLANK như một giá trị phân biệt; khóa đơn thiếu phải được xử lý trong kiểm soát chất lượng thay vì để trở thành một “đơn hàng” giả.

### 10.5. Giá trị trung bình mỗi đơn (AOV)

~~~dax
Average Order Value =
DIVIDE (
    [Net Sales],
    [Order Count]
)
~~~

DIVIDE giúp xử lý mẫu số bằng 0 mà không tạo lỗi chia cho 0.

### 10.6. Giá trị bán thuần bình quân trên một đơn vị

~~~dax
Average Selling Price =
DIVIDE (
    [Net Sales],
    [Units Sold]
)
~~~

Đây là bình quân có trọng số theo số lượng. Không dùng AVERAGE(FactSales[UnitPrice]) nếu muốn giá bán bình quân trên mỗi đơn vị, vì mỗi dòng hàng có thể có số lượng khác nhau.

### 10.7. Tỷ lệ giảm giá

~~~dax
Discount Rate =
DIVIDE (
    [Discount Amount],
    [Gross Sales]
)
~~~

Định nghĩa tỷ lệ phải được thống nhất. Nếu Gross Sales bằng 0, DIVIDE trả BLANK theo mặc định; không tự gán 0 nếu báo cáo cần phân biệt không có mẫu số.

### 10.8. Kết quả kỳ vọng của dữ liệu mẫu

| Measure | Kết quả |
|---|---:|
| Net Sales | 14.875.000 VND |
| Gross Sales | 15.500.000 VND |
| Discount Amount | 625.000 VND |
| Units Sold | 12 |
| Order Count | 5 |
| Average Order Value | 2.975.000 VND |
| Average Selling Price | 1.239.583,33 VND |
| Discount Rate | 4,0323% |

AOV được tính bằng 14.875.000 / 5. Average Selling Price được tính bằng 14.875.000 / 12.

## 11. Phân tích theo dimension và kiểm tra tổng

### 11.1. Theo tháng

| Tháng | Net Sales |
|---|---:|
| 01/2026 | 4.050.000 |
| 02/2026 | 3.125.000 |
| 03/2026 | 7.700.000 |
| **Tổng** | **14.875.000** |

### 11.2. Theo khu vực khách hàng

| Khu vực | Net Sales |
|---|---:|
| Hà Nội | 3.575.000 |
| Đà Nẵng | 2.850.000 |
| TP.HCM | 8.450.000 |
| **Tổng** | **14.875.000** |

### 11.3. Theo kênh bán

| Kênh | Net Sales |
|---|---:|
| Online | 11.275.000 |
| Store | 3.600.000 |
| **Tổng** | **14.875.000** |

Tổng theo từng dimension phải khớp tổng toàn fact nếu mọi dòng có khóa dimension hợp lệ và mỗi dòng chỉ thuộc một thành viên trong dimension tương ứng. Nếu tổng theo khu vực thấp hơn tổng chung, kiểm tra khách hàng chưa ánh xạ hoặc region null. Nếu tổng lớn hơn tổng chung, kiểm tra quan hệ dimension bị trùng khóa hoặc đường lọc nhiều-nhiều.

## 12. Những trường hợp cần fact riêng hoặc mô hình mở rộng

### 12.1. Thông tin cấp đơn hàng và cấp dòng hàng

Một bảng bán hàng có thể trộn thông tin ở hai mức:

- Cấp đơn hàng: ngày tạo đơn, khách hàng, trạng thái đơn, phí vận chuyển, tổng đơn.
- Cấp dòng hàng: sản phẩm, số lượng, đơn giá, giảm giá dòng.

Nếu phí vận chuyển 50.000 VND được lặp trên hai dòng của cùng đơn, cộng cột ShippingAmount ở fact dòng hàng sẽ đếm 100.000 thay vì 50.000.

Cách xử lý:

- Giữ phí vận chuyển ở bảng FactOrder có một dòng mỗi đơn; hoặc
- Phân bổ phí xuống các dòng theo quy tắc được phê duyệt và lưu allocated_shipping_amount.

Không lặp measure cấp đơn vào từng dòng fact rồi cộng như measure cấp dòng.

### 12.2. Discount cấp đơn

Trong ví dụ, DiscountAmount thuộc cấp dòng. Nếu nguồn có một khoản giảm giá ở cấp đơn, cần xác định:

- Khoản giảm giá được lưu riêng ở FactOrder; hoặc
- Được phân bổ cho từng dòng theo tỷ trọng gross/quantity/quy tắc thương mại.

Không copy nguyên khoản giảm giá đơn vào tất cả các dòng sản phẩm.

### 12.3. Factless fact và bridge table

Nếu một khách hàng có thể thuộc nhiều phân khúc cùng lúc, hoặc một sản phẩm có nhiều tag, quan hệ dimension-fact thông thường có thể không đủ. Bridge table có thể biểu diễn quan hệ nhiều-nhiều giữa các thực thể.

Không dùng bridge chỉ vì relationship đang báo many-to-many. Trước hết xác định grain và quy tắc phân bổ. Nếu một giao dịch được nối tới nhiều nhóm, cần biết measure sẽ được phân bổ hay lặp trên mỗi nhóm.

### 12.4. Snapshot và accumulating snapshot

Không phải mọi fact đều là giao dịch cộng dồn:

- Transaction fact: một dòng cho mỗi sự kiện, như dòng bán hàng.
- Periodic snapshot: một dòng cho mỗi thực thể tại mỗi kỳ, như tồn kho cuối ngày.
- Accumulating snapshot: một dòng cho mỗi quy trình, cập nhật các mốc thời gian, như đơn hàng từ tạo đến giao.

Chọn fact theo sự kiện cần phân tích. Không đưa tồn kho cuối ngày vào cùng grain với dòng bán hàng nếu không có mô hình và measure riêng.

### 12.5. Lịch sử thay đổi dimension

Nếu khu vực của khách hàng thay đổi và báo cáo lịch sử phải giữ khu vực tại thời điểm bán, dimension kiểu 1 đơn giản có thể không đáp ứng.

Có thể cần Slowly Changing Dimension Type 2:

- CustomerKey mới cho phiên bản khách hàng.
- CustomerCode giữ làm business key.
- EffectiveFrom và EffectiveTo.
- IsCurrent.
- Fact tham chiếu đúng CustomerKey có hiệu lực tại ngày giao dịch.

Nếu chỉ cập nhật Region hiện tại vào một dòng DimCustomer, mọi giao dịch lịch sử có thể hiển thị theo khu vực hiện tại thay vì khu vực lúc phát sinh.

## 13. Các lỗi mô hình thường gặp

### 13.1. Không khai báo grain

Người xây dựng dùng một dòng vừa đại diện cho đơn, vừa đại diện cho sản phẩm. Kết quả là measure đếm đơn và measure cộng tiền không nhất quán. Hãy viết grain và xác định khóa dòng trước khi tạo fact.

### 13.2. Dùng COUNTROWS để đếm đơn

COUNTROWS(FactSales) đếm dòng hàng. Dùng DISTINCTCOUNT(OrderID/OrderKey) để đếm đơn nếu grain là order line.

### 13.3. Dùng tên làm khóa quan hệ

Tên khách hàng hoặc sản phẩm có thể trùng hoặc thay đổi. Dùng business code ổn định hoặc surrogate key.

### 13.4. Dimension có khóa trùng

Quan hệ 1:* yêu cầu phía One có giá trị duy nhất. Nếu DimProduct có nhiều dòng cho cùng ProductCode, xử lý trùng và lịch sử trước khi tạo quan hệ.

### 13.5. Dùng Both để sửa mô hình chưa rõ

Bật Both có thể che vấn đề về đường quan hệ và tạo filter ambiguity. Thiết kế lại quan hệ, bridge hoặc measure theo yêu cầu thực tế.

### 13.6. Đưa mọi thuộc tính vào fact

Lặp tên, khu vực, tên sản phẩm và category trên mọi dòng làm mô hình lớn hơn và gây khó bảo trì. Đưa thuộc tính mô tả vào dimension phù hợp.

### 13.7. Cộng đơn giá

UnitPrice không phải measure cộng dồn. Dùng Net Sales / Units hoặc định nghĩa weighted average phù hợp.

### 13.8. Nhân đôi measure cấp đơn trên fact dòng hàng

Shipping, order discount hoặc order total lặp trên nhiều dòng sẽ bị cộng nhiều lần. Đưa measure về đúng grain hoặc phân bổ có quy tắc.

### 13.9. Bỏ qua khóa không ánh xạ

Blank key làm mất dữ liệu khi người dùng lọc dimension. Theo dõi unmatched keys và xử lý theo quy tắc Unknown member.

### 13.10. Không đối soát sau Merge

Dimension trùng key có thể nhân bản fact rows. So sánh row count và totals trước/sau Merge.

## 14. Quy trình xây dựng và nghiệm thu mô hình sao

1. **Định nghĩa nghiệp vụ:** xác định sự kiện bán hàng và mục đích phân tích.
2. **Khai báo grain:** một dòng fact đại diện cho một dòng hàng trong đơn.
3. **Kiểm tra nguồn:** khóa dòng, kiểu dữ liệu, giá trị null, trùng và đơn vị tiền.
4. **Tạo staging:** giữ dữ liệu raw và metadata nguồn.
5. **Tạo dimensions:** distinct theo business key đã kiểm tra, chuẩn hóa thuộc tính.
6. **Tạo date dimension:** ngày liên tục, khóa ngày và thuộc tính thời gian.
7. **Tạo fact:** giữ khóa dimension và measures đúng grain.
8. **Merge khóa:** kiểm tra dimension unique và unmatched keys.
9. **Thiết lập quan hệ:** 1:*, single direction, active/inactive theo vai trò.
10. **Tạo measure:** dùng SUM, DISTINCTCOUNT, DIVIDE theo grain.
11. **Đối soát:** row count, số đơn, số lượng, gross, discount, net và totals theo chiều.
12. **Kiểm tra báo cáo:** slicer từng dimension lọc đúng fact.
13. **Tài liệu hóa:** grain, khóa, quan hệ, measure definitions, owner và quy tắc ngoại lệ.

## 15. Bài tập thực hành

Dùng bảng SalesExport ở mục 3. Mỗi dòng là một mặt hàng trong đơn. DiscountAmount nằm ở cấp dòng hàng. Tất cả tiền tệ là VND.

### Bài 1 — Xác định grain

1. Viết một câu mô tả grain của FactSales.
2. Vì sao O1001 có hai dòng nhưng chỉ là một đơn?
3. Business key nào xác định duy nhất một dòng hàng?
4. Nếu có hai hệ thống nguồn cùng tạo order_id O1001, cần bổ sung thành phần nào vào khóa?

### Bài 2 — Phân loại fact và dimension

Phân loại các trường sau vào fact, dimension hoặc degenerate dimension:

- order_id.
- order_line_no.
- order_date.
- customer_code.
- customer_name.
- region.
- product_code.
- product_name.
- category.
- channel.
- quantity.
- unit_price.
- discount_amount.
- NetSalesAmount.

### Bài 3 — Thiết kế mô hình sao

1. Nêu các bảng dimension trong bài.
2. Nêu các khóa chính và khóa ngoại.
3. Vẽ sơ đồ quan hệ.
4. Vì sao DimProduct có thể chứa Category mà chưa cần DimCategory?
5. Vì sao DimDate nên có một dòng cho mỗi ngày liên tục?

### Bài 4 — Chọn khóa

1. Phân biệt CustomerCode và CustomerKey.
2. Khi nào có thể dùng CustomerCode làm khóa quan hệ trực tiếp?
3. Rủi ro của Index Column làm surrogate key là gì?
4. Vì sao ProductName không phù hợp làm khóa?

### Bài 5 — Measure theo grain

Viết DAX cho:

1. Net Sales.
2. Units Sold.
3. Order Count.
4. Average Order Value.
5. Discount Rate.

Giải thích vì sao Order Count không dùng COUNTROWS(FactSales).

### Bài 6 — Đối soát

Tính hoặc kiểm tra:

1. Tổng số dòng fact.
2. Tổng số đơn phân biệt.
3. Tổng GrossAmount.
4. Tổng DiscountAmount.
5. Tổng NetSalesAmount.
6. Net Sales theo tháng.
7. Net Sales theo Region.
8. Net Sales theo Channel.

### Bài 7 — Phát hiện lỗi Merge

Sau khi Merge DimCustomer vào fact, số dòng tăng từ 8 lên 10.

1. Nguyên nhân nào có khả năng xảy ra?
2. Kiểm tra gì ở DimCustomer?
3. Làm sao tìm customer_code chưa ánh xạ?
4. Vì sao không nên loại bỏ hai dòng tăng thêm mà không điều tra?

### Bài 8 — Xử lý measure cấp đơn

Nguồn có ShippingAmount = 50.000 VND ở cấp đơn O1001 và giá trị này bị lặp trên hai dòng sản phẩm của đơn.

1. Nếu cộng trực tiếp cột này trên FactSales, kết quả cho O1001 là bao nhiêu?
2. Giá trị đúng của phí vận chuyển đơn là bao nhiêu?
3. Đề xuất hai cách mô hình hóa.
4. Vì sao cần xác định grain trước khi đưa cột vào fact?

## 16. Gợi ý tự đối chiếu

### Bài 1

Grain: một dòng FactSales đại diện cho một mặt hàng trong một đơn hàng tại thời điểm bán. O1001 có hai sản phẩm nên có hai dòng hàng nhưng chỉ một OrderID. Business key dòng là OrderID + OrderLineNo trong phạm vi nguồn; nếu nhiều hệ thống, thêm SourceSystem.

### Bài 2

- FactSales: order_date key, customer key, product key, channel key, quantity, unit_price, discount_amount, GrossAmount, NetSalesAmount.
- Dimensions: Date, Customer, Product, Channel và các thuộc tính mô tả.
- Degenerate dimension: order_id; order_line_no là thành phần khóa dòng có thể giữ trong fact.
- Business codes dùng để tra cứu dimension, không nhất thiết phải giữ như thuộc tính phân tích trong fact cuối.

### Bài 3

Dimension: DimDate, DimCustomer, DimProduct, DimChannel. Fact: FactSales. Quan hệ 1:* từ từng dimension đến fact. DimProduct chứa Category trong ví dụ vì Category chỉ là thuộc tính mô tả sản phẩm và chưa có nhu cầu quản lý độc lập. DimDate liên tục hỗ trợ phân tích thời gian và đảm bảo ngày không phát sinh giao dịch vẫn có thể xuất hiện trong trục thời gian.

### Bài 4

CustomerCode là business key từ hệ thống nguồn; CustomerKey là surrogate key do mô hình/kho dữ liệu quản lý. Dùng CustomerCode trực tiếp khi duy nhất, ổn định, không null, cùng kiểu và không cần quản lý nhiều phiên bản dimension. Index có thể đổi khi tập giá trị hoặc thứ tự thay đổi; không nên xem nó là key bền vững qua pipeline độc lập. ProductName có thể đổi hoặc trùng nên không đáng tin cậy làm khóa.

### Bài 5

~~~dax
Net Sales =
SUM ( FactSales[NetSalesAmount] )

Units Sold =
SUM ( FactSales[Quantity] )

Order Count =
DISTINCTCOUNT ( FactSales[OrderID] )

Average Order Value =
DIVIDE ( [Net Sales], [Order Count] )

Discount Rate =
DIVIDE ( [Discount Amount], [Gross Sales] )
~~~

Order Count dùng DISTINCTCOUNT vì một đơn có thể có nhiều dòng sản phẩm. COUNTROWS sẽ đếm dòng hàng.

### Bài 6

- Fact rows: 8.
- Orders: 5.
- GrossAmount: 15.500.000 VND.
- DiscountAmount: 625.000 VND.
- NetSalesAmount: 14.875.000 VND.
- Theo tháng: tháng 1 = 4.050.000; tháng 2 = 3.125.000; tháng 3 = 7.700.000 VND.
- Theo Region: Hà Nội = 3.575.000; Đà Nẵng = 2.850.000; TP.HCM = 8.450.000 VND.
- Theo Channel: Online = 11.275.000; Store = 3.600.000 VND.

### Bài 7

DimCustomer có thể chứa hai dòng cùng CustomerCode, làm một dòng fact khớp nhiều dòng dimension và tăng row count. Kiểm tra distinct count theo CustomerCode, các phiên bản lịch sử, mapping và null. Tìm khóa không ánh xạ bằng Left Anti join hoặc kiểm tra CustomerKey null sau Merge. Không xóa dòng vì có thể mất giao dịch hoặc che lỗi master data.

### Bài 8

Nếu ShippingAmount 50.000 bị lặp trên hai dòng, SUM sẽ cho 100.000 VND trong khi phí đúng là 50.000 VND. Có thể tạo FactOrder với một dòng mỗi đơn để lưu shipping, hoặc phân bổ phí xuống dòng hàng theo quy tắc được phê duyệt và chỉ cộng cột allocated amount. Grain quyết định một giá trị có xuất hiện một lần hay nhiều lần trong fact.

## Ghi nhớ để áp dụng

Một mô hình sao tốt bắt đầu bằng **grain rõ ràng**, rồi mới xác định fact, dimension, khóa và quan hệ. Với bảng bán hàng trong bài, FactSales có một dòng cho mỗi order line; OrderID có thể lặp và số đơn phải dùng DISTINCTCOUNT. Dimension chứa thuộc tính mô tả, còn fact giữ khóa và measures ở đúng mức chi tiết.

Trước khi phát hành mô hình, hãy xác nhận: **mỗi dòng fact đại diện cho điều gì? Khóa dòng có duy nhất không? Dimension có khóa duy nhất không? Merge có làm tăng số dòng không? Các measure có đúng grain không? Bộ lọc có đi theo quan hệ 1:* một chiều như dự kiến không? Tổng sau mô hình có khớp dữ liệu nguồn không?**

Khi grain, quan hệ và định nghĩa measure được ghi rõ, người dùng Power BI có thể phân tích cùng một tập dữ liệu theo ngày, khách hàng, sản phẩm và kênh mà không vô tình đếm trùng hoặc cộng sai.
