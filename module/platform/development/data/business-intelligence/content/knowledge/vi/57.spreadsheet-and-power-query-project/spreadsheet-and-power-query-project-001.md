# Thiết kế workbook doanh số có trang dữ liệu, phép tính và tổng kiểm soát

> **Chương:** Dự án bảng tính và Power Query  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Một workbook doanh số có thể bắt đầu bằng một bảng đơn hàng và vài công thức SUM. Nhưng khi dữ liệu tăng lên, có nhiều nguồn, nhiều kênh bán và nhiều người cùng sử dụng, một file chỉ có một sheet sẽ nhanh chóng khó kiểm tra: người dùng sửa nhầm dữ liệu gốc, công thức không được kéo hết dòng, chiết khấu cấp đơn bị tính lặp, hoặc tổng báo cáo không khớp với nguồn.

Bài thực hành này hướng dẫn thiết kế một workbook Excel có cấu trúc rõ ràng, dùng Power Query để nhập và chuẩn hóa dữ liệu, dùng công thức hoặc semantic layer để tính doanh số, và có trang Control để kiểm tra số dòng cùng tổng tiền trước khi công bố dashboard. Workbook được tổ chức để người khác có thể refresh, đối soát và bàn giao.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chia workbook thành các trang dữ liệu nguồn, mapping, tính toán, kiểm soát và báo cáo.
2. Xác định cấu trúc dữ liệu đơn hàng và dòng hàng.
3. Dùng Power Query để nhập, đổi kiểu dữ liệu, làm sạch và ghép bảng.
4. Tính Gross Sales, Line Discount, Order Discount phân bổ và Net Sales.
5. Tránh lặp chiết khấu cấp đơn khi một đơn có nhiều dòng hàng.
6. Thiết kế bảng Excel có tên, structured references và công thức tự mở rộng.
7. Xây dựng Control sheet để phát hiện thiếu dòng, trùng khóa, thiếu mapping và sai tổng.
8. Tạo PivotTable, slicer và dashboard doanh số.
9. Thiết lập refresh và quy trình cập nhật workbook.
10. Bàn giao workbook có tài liệu, quyền sở hữu và dấu vết kiểm tra.

## 2. Bài toán và phạm vi workbook

Giả sử nhóm Sales Operations cần một báo cáo doanh số theo:

- Ngày, tháng.
- Sản phẩm và nhóm sản phẩm.
- Kênh bán.
- Khu vực.
- Đơn hàng.

Người dùng cần biết:

- Tổng giá trị hàng trước giảm giá là bao nhiêu?
- Giảm giá tại dòng hàng và giảm giá toàn đơn là bao nhiêu?
- Doanh số sau giảm giá là bao nhiêu?
- Đơn hàng nào thiếu thông tin sản phẩm hoặc không khớp dữ liệu nguồn?
- Tổng doanh số trong workbook có khớp tổng kiểm soát từ nguồn không?

Để bài thực hành tập trung vào cấu trúc workbook và Power Query, ví dụ giả định:

1. Mỗi dòng trong bảng Order Lines là một dòng sản phẩm của đơn hàng.
2. Giá và discount đều cùng một reporting currency là VND.
3. Amount không bao gồm VAT/thuế thu hộ.
4. Workbook giữ các trạng thái để phục vụ kiểm soát; KPI doanh số trên Dashboard chỉ tính đơn Paid.
5. Dữ liệu mẫu chưa có hoàn trả; nếu có, phải bổ sung nguồn Returns riêng và xác định date basis.
6. Order Discount được lưu một lần ở bảng Order Headers, sau đó phân bổ về dòng hàng đủ điều kiện.

Đây là giả định cho workbook mẫu. Khi áp dụng thực tế, Finance/Sales owner phải duyệt trạng thái ghi nhận doanh số, thuế, currency và chính sách chiết khấu.

## 3. Thiết kế cấu trúc workbook

Không nên để dữ liệu, công thức, kiểm tra và biểu đồ trộn trong cùng một sheet. Một workbook tham khảo có các trang:

| Sheet | Vai trò | Người dùng có sửa trực tiếp? |
|---|---|---|
| **00_Readme** | Mục đích, hướng dẫn refresh, owner, định nghĩa KPI | Chỉ owner |
| **01_OrderHeaders** | Bảng đơn hàng từ nguồn | Không; dữ liệu được refresh |
| **02_OrderLines** | Bảng chi tiết dòng hàng từ nguồn | Không; dữ liệu được refresh |
| **03_ProductMap** | Mapping mã sản phẩm, nhóm và trạng thái | Chỉ data owner |
| **04_SalesCalc** | Dữ liệu đã ghép và các phép tính | Không sửa thủ công từng dòng |
| **05_Control** | Tổng kiểm soát, cảnh báo và trạng thái PASS/CHECK | Công thức/query tự tính |
| **06_Dashboard** | KPI, PivotTable và biểu đồ cho người dùng | Chỉ filter/slicer |

Nếu workbook dùng Power Query lấy trực tiếp từ file nguồn hoặc database, các sheet staging có thể được đặt ở chế độ ẩn hoặc chỉ kết nối (connection only). Không xóa query nguồn chỉ vì không muốn hiển thị bảng staging.

### 3.1. Quy tắc đặt tên

- Sheet có số thứ tự để dễ đọc theo luồng.
- Excel Table dùng tiền tố **tbl**, ví dụ **tblOrderHeaders**, **tblOrderLines**, **tblProductMap**, **tblSalesCalc**.
- Query dùng tên mô tả như **q_OrderHeaders**, **q_OrderLines**, **q_SalesCalc**.
- Named range dùng tên có ý nghĩa như **p_ReportDate**, **p_Tolerance**.
- Tránh tên **Table1**, **Query2**, **Sheet3**, **Final_Final**.

### 3.2. Luồng dữ liệu

~~~text
Order Headers ----+
                  |
Order Lines ------+--> Power Query --> Sales_Calc --> Pivot / Dashboard
                  |                       |
Product Mapping --+                       v
                                      Control Sheet
                                           |
                                           v
                                     PASS / CHECK
~~~

Power Query chịu trách nhiệm nhập và biến đổi dữ liệu có thể lặp lại. Công thức Excel/measure chịu trách nhiệm tính KPI theo cấu trúc đã thống nhất. Control sheet kiểm tra dữ liệu trước khi người dùng tin vào dashboard.

## 4. Thiết kế bảng nguồn

Tách bảng đơn hàng và bảng dòng hàng vì chúng có grain khác nhau.

### 4.1. Bảng Order Headers

Một dòng đại diện cho một đơn hàng.

| Cột | Ví dụ | Ý nghĩa |
|---|---|---|
| OrderID | SO-1001 | Khóa đơn hàng |
| OrderDate | 2026-11-01 | Ngày đặt/ghi nhận theo giả định mẫu |
| OrderStatus | Paid | Trạng thái |
| ChannelCode | WEB | Mã kênh |
| RegionCode | NORTH | Mã khu vực |
| OrderDiscount | 100000 | Discount cấp đơn |
| CurrencyCode | VND | Tiền tệ |

OrderID phải duy nhất trong bảng này. Nếu một OrderID có nhiều header do lịch sử cập nhật hoặc snapshot, cần quy tắc chọn phiên bản hợp lệ trước khi ghép.

### 4.2. Bảng Order Lines

Một dòng đại diện cho một dòng sản phẩm trong đơn.

| Cột | Ví dụ | Ý nghĩa |
|---|---|---|
| OrderID | SO-1001 | Khóa liên kết về đơn |
| OrderLineID | 1 | Số dòng trong đơn |
| ProductCode | SKU-A | Mã sản phẩm |
| Quantity | 2 | Số lượng |
| UnitPrice | 300000 | Đơn giá trước discount |
| LineDiscount | 0 | Discount tại dòng |

Khóa nghiệp vụ của dòng hàng là tổ hợp **OrderID + OrderLineID**. Tổ hợp này phải duy nhất trong tập dữ liệu đã chọn.

### 4.3. Bảng Product Map

Một dòng cho mỗi ProductCode đang được quản lý:

| Cột | Ví dụ |
|---|---|
| ProductCode | SKU-A |
| ProductName | Sản phẩm A |
| Category | Thiết bị |
| IsActive | TRUE |

Không dùng tên sản phẩm làm khóa nếu mã sản phẩm đã tồn tại. Tên có thể đổi hoặc trùng; ProductCode cần ổn định.

### 4.4. Vì sao không đặt Order Discount trong từng dòng nguồn?

Order Discount thuộc cấp đơn hàng. Khi ghép Order Headers với Order Lines, giá trị này được lặp trên từng dòng hàng. Đây là thuộc tính được lặp để tính phân bổ, không phải amount có thể SUM trực tiếp.

Ví dụ đơn SO-1001 có hai dòng và Order Discount 100.000 VND. Sau khi merge, cột OrderDiscount xuất hiện 100.000 trên cả hai dòng. Nếu cộng cột đó sẽ thành 200.000 VND, sai gấp đôi.

Tổng Order Discount gốc phải lấy từ bảng header (mỗi đơn một lần); tổng discount phân bổ lấy từ Sales_Calc. Hai tổng này được đối chiếu với nhau trên Control sheet.

## 5. Chuẩn hóa dữ liệu trước khi tính

Các trường cần được chuẩn hóa:

- **OrderID, OrderLineID, ProductCode:** kiểu text hoặc kiểu khóa nhất quán.
- **OrderDate:** kiểu Date, không để chuỗi ngày lẫn nhiều định dạng.
- **Quantity:** số nguyên nếu nghiệp vụ chỉ bán theo đơn vị nguyên; nếu bán theo trọng lượng có thể cần Decimal Number.
- **UnitPrice, LineDiscount, OrderDiscount:** kiểu số tiền thống nhất.
- **OrderStatus, ChannelCode, RegionCode:** mã chuẩn, không dùng nhiều cách viết cho cùng một giá trị.
- **CurrencyCode:** không được bỏ trống nếu có nhiều tiền tệ.

Không chuyển mã như 00125 thành số 125 nếu số 0 đầu có ý nghĩa. Không dùng Changed Type tự động mà không kiểm tra kết quả, nhất là cột ngày và số tiền có dấu phân cách hàng nghìn/thập phân khác locale.

## 6. Nhập dữ liệu bằng Power Query

Power Query cho phép tạo các bước biến đổi có thể refresh mà không phải copy/paste thủ công mỗi kỳ.

### 6.1. Nguồn dữ liệu

Workbook có thể lấy dữ liệu từ:

- Excel Table trong workbook hoặc file khác.
- CSV/TXT.
- Một thư mục chứa các file theo tháng.
- Database hoặc data warehouse.
- SharePoint/OneDrive hoặc nguồn được tổ chức hỗ trợ.

Với file theo tháng, ưu tiên lấy từ folder theo quy tắc tên và schema thống nhất. Tránh append mọi file trong thư mục nếu có file backup, file tạm hoặc bản export trùng.

### 6.2. Các bước query

1. Kết nối nguồn.
2. Chọn đúng sheet/table.
3. Đổi tên cột theo data contract.
4. Gán kiểu dữ liệu.
5. Loại dòng rỗng và dòng header lặp nếu có căn cứ.
6. Chuẩn hóa mã và khoảng trắng.
7. Kiểm tra khóa trùng.
8. Merge Order Headers vào Order Lines.
9. Merge Product Map.
10. Tạo Gross Sales và Eligible Amount.
11. Tính tổng Eligible Amount theo OrderID.
12. Phân bổ Order Discount và nạp Sales_Calc.

Không xóa dòng lỗi một cách âm thầm. Hãy đưa dòng không hợp lệ vào query exception để Control sheet hiển thị số lượng và giá trị bị loại.

### 6.3. Ví dụ Power Query M: nhập, đổi kiểu và merge

Ví dụ sau giả định ba Excel Table đã có sẵn trong workbook với tên đúng như phần trên:

~~~powerquery
let
    CurrencyDecimals = 0,

    LinesSource =
        Excel.CurrentWorkbook(){[Name="tblOrderLines"]}[Content],
    HeadersSource =
        Excel.CurrentWorkbook(){[Name="tblOrderHeaders"]}[Content],
    ProductsSource =
        Excel.CurrentWorkbook(){[Name="tblProductMap"]}[Content],

    LinesTyped =
        Table.TransformColumnTypes(
            LinesSource,
            {
                {"OrderID", type text},
                {"OrderLineID", type text},
                {"ProductCode", type text},
                {"Quantity", Int64.Type},
                {"UnitPrice", Currency.Type},
                {"LineDiscount", Currency.Type}
            },
            "vi-VN"
        ),

    HeadersTyped =
        Table.TransformColumnTypes(
            HeadersSource,
            {
                {"OrderID", type text},
                {"OrderDate", type date},
                {"OrderStatus", type text},
                {"ChannelCode", type text},
                {"RegionCode", type text},
                {"OrderDiscount", Currency.Type},
                {"CurrencyCode", type text}
            },
            "vi-VN"
        ),

    ProductsTyped =
        Table.TransformColumnTypes(
            ProductsSource,
            {
                {"ProductCode", type text},
                {"ProductName", type text},
                {"Category", type text},
                {"IsActive", type logical}
            },
            "vi-VN"
        ),

    MergeHeader =
        Table.NestedJoin(
            LinesTyped,
            {"OrderID"},
            HeadersTyped,
            {"OrderID"},
            "OrderHeader",
            JoinKind.LeftOuter
        ),

    ExpandHeader =
        Table.ExpandTableColumn(
            MergeHeader,
            "OrderHeader",
            {
                "OrderDate",
                "OrderStatus",
                "ChannelCode",
                "RegionCode",
                "OrderDiscount",
                "CurrencyCode"
            },
            {
                "OrderDate",
                "OrderStatus",
                "ChannelCode",
                "RegionCode",
                "OrderDiscount",
                "CurrencyCode"
            }
        ),

    MergeProduct =
        Table.NestedJoin(
            ExpandHeader,
            {"ProductCode"},
            ProductsTyped,
            {"ProductCode"},
            "Product",
            JoinKind.LeftOuter
        ),

    ExpandProduct =
        Table.ExpandTableColumn(
            MergeProduct,
            "Product",
            {"ProductName", "Category", "IsActive"},
            {"ProductName", "Category", "IsActive"}
        ),

    AddGrossSales =
        Table.AddColumn(
            ExpandProduct,
            "GrossSales",
            each [Quantity] * [UnitPrice],
            Currency.Type
        ),

    AddEligibleAmount =
        Table.AddColumn(
            AddGrossSales,
            "EligibleAmount",
            each [GrossSales] - [LineDiscount],
            Currency.Type
        ),

    EligibleRows =
        Table.SelectRows(
            AddEligibleAmount,
            each [EligibleAmount] <> null and [EligibleAmount] > 0
        ),

    GroupedOrders =
        Table.Group(
            EligibleRows,
            {"OrderID"},
            {
                {
                    "Rows",
                    each Table.AddIndexColumn(
                        Table.Sort(_, {{"OrderLineID", Order.Ascending}}),
                        "AllocationSeq",
                        1,
                        1,
                        Int64.Type
                    )
                },
                {
                    "OrderEligibleTotal",
                    each List.Sum([EligibleAmount]),
                    Currency.Type
                },
                {
                    "EligibleLineCount",
                    each Table.RowCount(_),
                    Int64.Type
                }
            }
        ),

    AllocationRows =
        Table.ExpandTableColumn(
            GroupedOrders,
            "Rows",
            {"OrderLineID", "AllocationSeq"},
            {"OrderLineID", "AllocationSeq"}
        ),

    JoinAllocation =
        Table.NestedJoin(
            AddEligibleAmount,
            {"OrderID", "OrderLineID"},
            AllocationRows,
            {"OrderID", "OrderLineID"},
            "AllocationMeta",
            JoinKind.LeftOuter
        ),

    ExpandAllocation =
        Table.ExpandTableColumn(
            JoinAllocation,
            "AllocationMeta",
            {"OrderEligibleTotal", "EligibleLineCount", "AllocationSeq"},
            {"OrderEligibleTotal", "EligibleLineCount", "AllocationSeq"}
        ),

    AddBaseAllocation =
        Table.AddColumn(
            ExpandAllocation,
            "BaseAllocation",
            each
                if [EligibleAmount] = null
                    or [EligibleAmount] <= 0
                    or [OrderEligibleTotal] = null
                    or [OrderEligibleTotal] <= 0
                then 0
                else Number.Round(
                    [OrderDiscount] * [EligibleAmount] / [OrderEligibleTotal],
                    CurrencyDecimals,
                    RoundingMode.AwayFromZero
                ),
            Currency.Type
        ),

    GroupedFinal =
        Table.Group(
            AddBaseAllocation,
            {"OrderID"},
            {
                {
                    "Rows",
                    (t as table) as table =>
                        let
                            Sorted =
                                Table.Sort(t, {{"AllocationSeq", Order.Ascending}}),
                            Eligible =
                                Table.SelectRows(
                                    Sorted,
                                    each [EligibleAmount] <> null and [EligibleAmount] > 0
                                ),
                            EligibleCount = Table.RowCount(Eligible),
                            LastSeq =
                                if EligibleCount = 0
                                then null
                                else List.Max(Eligible[AllocationSeq]),
                            BaseValues = Eligible[BaseAllocation],
                            OrderDiscountValue =
                                List.First(List.RemoveNulls(Eligible[OrderDiscount]), 0),
                            Remainder =
                                if EligibleCount = 0
                                then 0
                                else OrderDiscountValue - List.Sum(List.RemoveLastN(BaseValues, 1)),
                            AddAllocated =
                                Table.AddColumn(
                                    Sorted,
                                    "AllocatedOrderDiscount",
                                    each
                                        if [EligibleAmount] = null or [EligibleAmount] <= 0
                                        then 0
                                        else if [AllocationSeq] = LastSeq
                                        then Remainder
                                        else [BaseAllocation],
                                    Currency.Type
                                ),
                            AddNetSales =
                                Table.AddColumn(
                                    AddAllocated,
                                    "NetSales",
                                    each [GrossSales] - [LineDiscount] - [AllocatedOrderDiscount],
                                    Currency.Type
                                )
                        in
                            AddNetSales
                }
            }
        ),

    SalesCalc = Table.Combine(GroupedFinal[Rows])
in
    SalesCalc
~~~

Đây là phần query nền để minh họa nhập, gán kiểu và merge. Trước khi chạy cần bảo đảm OrderID duy nhất ở Headers và ProductCode duy nhất ở Product Map. Nếu bảng lookup có khóa trùng, merge có thể nhân số dòng. Hãy tạo query kiểm tra khóa riêng và chặn publish khi có duplicate; không tự dùng Table.Distinct để xóa bản ghi mà chưa xác định quy tắc chọn đúng.

Phần GroupedOrders chỉ đánh số các dòng có EligibleAmount dương. Khi merge AllocationRows trở lại bảng dòng hàng, các dòng không đủ điều kiện có AllocationSeq và EligibleLineCount rỗng; query đặt discount phân bổ của các dòng đó bằng 0. Đơn không có dòng đủ điều kiện nhưng vẫn có OrderDiscount phải được ghi vào exception. CurrencyDecimals trong ví dụ đặt bằng 0 cho VND; nếu nguồn có nhiều currency, hãy tách xử lý theo CurrencyCode và dùng precision tương ứng.

Nếu file nguồn nằm ngoài workbook, thay Excel.CurrentWorkbook() bằng connector phù hợp như Excel.Workbook(File.Contents(...)), Csv.Document(...) hoặc connector database. Không hard-code đường dẫn máy cá nhân khi workbook được nhiều người refresh.

## 7. Phân bổ Order Discount

Một đơn hàng có thể có nhiều dòng sản phẩm nhưng chỉ có một Order Discount. Để tính doanh số theo sản phẩm, cần phân bổ khoản này về các dòng đủ điều kiện.

### 7.1. Công thức phân bổ

Trước tiên:

\[
\text{Gross Sales}_i = \text{Quantity}_i \times \text{Unit Price}_i
\]

\[
\text{Eligible Amount}_i =
\text{Gross Sales}_i - \text{Line Discount}_i
\]

Sau đó:

\[
\text{Order Eligible Total} =
\sum_i \text{Eligible Amount}_i
\]

\[
\text{Base Allocation}_i =
\text{Order Discount} \times
\frac{\text{Eligible Amount}_i}{\text{Order Eligible Total}}
\]

### 7.2. Làm tròn và xử lý phần dư

Nếu làm tròn từng dòng theo precision tiền tệ, tổng các dòng có thể lệch một đơn vị nhỏ so với Order Discount gốc. Để đối soát chính xác:

1. Sắp xếp dòng đủ điều kiện theo OrderID và OrderLineID.
2. Tạo AllocationSeq tuần tự trong từng OrderID, chỉ đánh số các dòng có Eligible Amount dương.
3. Tạo EligibleLineCount cho từng đơn.
4. Làm tròn Base Allocation cho các dòng.
5. Với dòng đủ điều kiện cuối cùng, đặt Allocated Order Discount bằng Order Discount trừ tổng Base Allocation của các dòng đủ điều kiện trước đó.
6. Nếu Order Eligible Total bằng 0 nhưng Order Discount khác 0, đưa đơn vào exception thay vì chia cho 0.

Quy tắc dòng cuối phải ổn định, ví dụ OrderLineID tăng dần. Không chọn dòng cuối theo thứ tự hiển thị trên sheet vì người dùng có thể sort bảng.

### 7.3. Công thức Excel

Giả sử tblSalesCalc đã có Order ID, Order Discount, Eligible Amount, Order Eligible Total, Allocation Seq, Eligible Line Count và Base Allocation.

Tạo named cell p_CurrencyDecimals trên trang 00_Readme. Ví dụ VND thường dùng 0 chữ số thập phân; USD/EUR thường dùng 2, nhưng phải theo precision và quy tắc kế toán của từng currency.

Các công thức dưới đây là phương án dùng Excel Table có calculated columns. Nếu tblSalesCalc được load trực tiếp từ Power Query, không thêm công thức thủ công vào vùng output của query; hãy đưa cùng phép tính vào các bước M hoặc semantic model. Chọn một lớp tính toán làm nguồn chính và dùng Control để đối chiếu.

Gross Sales:

~~~excel
= [@Quantity] * [@UnitPrice]
~~~

Eligible Amount:

~~~excel
= [@[Gross Sales]] - [@[Line Discount]]
~~~

Order Eligible Total:

~~~excel
= SUMIFS(
    tblSalesCalc[Eligible Amount],
    tblSalesCalc[Order ID], [@[Order ID]],
    tblSalesCalc[Eligible Amount], ">0"
)
~~~

Base Allocation:

~~~excel
= IF(
    OR(
        [@[Eligible Amount]] <= 0,
        [@[Order Eligible Total]] <= 0
    ),
    0,
    ROUND(
        [@[Order Discount]] * [@[Eligible Amount]]
        / [@[Order Eligible Total]],
        p_CurrencyDecimals
    )
)
~~~

Allocated Order Discount:

~~~excel
= IF(
    [@[Eligible Amount]] <= 0,
    0,
    IF(
        [@[Allocation Seq]] = [@[Eligible Line Count]],
        [@[Order Discount]]
            - SUMIFS(
                tblSalesCalc[Base Allocation],
                tblSalesCalc[Order ID], [@[Order ID]],
                tblSalesCalc[Allocation Seq], "<" & [@[Allocation Seq]]
            ),
        [@[Base Allocation]]
    )
)
~~~

Net Sales:

~~~excel
= [@[Gross Sales]]
    - [@[Line Discount]]
    - [@[Allocated Order Discount]]
~~~

Công thức trên giả định Order Discount được áp dụng cho các dòng có Eligible Amount dương và mỗi dòng trong cùng OrderID dùng cùng một Order Discount lấy từ header. Nếu chính sách discount có điều kiện phức tạp hơn, phải tính tập dòng đủ điều kiện trước khi phân bổ.

Excel theo locale có thể dùng dấu chấm phẩy ; thay cho dấu phẩy , để phân cách tham số. Hãy kiểm tra regional settings và công thức thực tế của workbook.

## 8. Bảng tính Sales_Calc

tblSalesCalc nên có các trường:

| Cột | Nguồn/cách tạo | Mục đích |
|---|---|---|
| OrderID | Order Headers | Nhóm đơn |
| OrderLineID | Order Lines | Định danh dòng |
| OrderDate | Order Headers | Phân tích thời gian |
| OrderStatus | Order Headers | Lọc trạng thái |
| ProductCode | Order Lines | Khóa sản phẩm |
| ProductName, Category | Product Map | Phân tích sản phẩm |
| ChannelCode, RegionCode | Order Headers | Phân tích kênh/khu vực |
| Quantity, UnitPrice | Order Lines | Số lượng và giá |
| GrossSales | Quantity × UnitPrice | Doanh thu trước discount |
| LineDiscount | Order Lines | Discount cấp dòng |
| OrderDiscount | Order Headers | Giá trị gốc, không SUM cột này |
| EligibleAmount | GrossSales - LineDiscount | Cơ sở phân bổ |
| OrderEligibleTotal | Power Query Group By hoặc SUMIFS theo OrderID | Mẫu số phân bổ |
| AllocationSeq | Power Query | Thứ tự dòng đủ điều kiện |
| EligibleLineCount | Power Query | Số dòng đủ điều kiện |
| BaseAllocation | Power Query M hoặc Excel formula | Phân bổ đã làm tròn sơ bộ |
| AllocatedOrderDiscount | Power Query M hoặc Excel formula | Discount cuối cùng |
| NetSales | Power Query M hoặc Excel formula | Doanh số sau giảm giá |

Không để người dùng sửa trực tiếp giá trị tính toán trong tblSalesCalc. Nếu có điều chỉnh nghiệp vụ, ghi nhận tại nguồn hoặc bảng adjustment có owner, lý do, ngày hiệu lực và dấu vết phê duyệt.

## 9. Công thức và hàm tra cứu bổ trợ

### 9.1. Tra cứu tên sản phẩm

Nếu chưa merge Product Map trong Power Query, có thể dùng XLOOKUP:

~~~excel
= XLOOKUP(
    [@[Product Code]],
    tblProductMap[ProductCode],
    tblProductMap[ProductName],
    "MISSING"
)
~~~

Nếu Excel không hỗ trợ XLOOKUP, dùng INDEX/MATCH hoặc thực hiện merge trong Power Query. Trong workbook chuẩn, nên chọn một nơi duy nhất làm nguồn mapping để tránh cùng một sản phẩm có tên khác nhau giữa các sheet.

### 9.2. Tổng doanh số theo kênh

~~~excel
= SUMIFS(
    tblSalesCalc[NetSales],
    tblSalesCalc[ChannelCode], $B$2,
    tblSalesCalc[OrderStatus], "Paid"
)
~~~

### 9.3. Đếm số đơn duy nhất

Với Excel hỗ trợ dynamic arrays:

~~~excel
= COUNTA(
    UNIQUE(
        FILTER(
            tblSalesCalc[OrderID],
            tblSalesCalc[OrderStatus] = "Paid"
        )
    )
)
~~~

Nếu workbook cần tương thích với phiên bản Excel cũ, dùng PivotTable với Distinct Count khi thêm dữ liệu vào Data Model, hoặc tạo query Group By OrderID. Không dùng COUNT(OrderID) thay cho số đơn duy nhất vì mỗi đơn có thể có nhiều dòng.

## 10. Trang Control: tổng kiểm soát bắt buộc

Control sheet là cổng kiểm tra trước khi công bố báo cáo. Nó cần so sánh dữ liệu nguồn với dữ liệu sau biến đổi, đồng thời hiển thị lỗi chất lượng dữ liệu.

### 10.1. Các tổng kiểm soát chính

| Kiểm tra | Source | Calculated | Điều kiện |
|---|---:|---:|---|
| Số dòng Order Lines hợp lệ | Đếm dòng nguồn đủ điều kiện | Đếm dòng Sales_Calc | Khớp |
| Gross Sales | SUM Quantity × UnitPrice từ nguồn | SUM GrossSales | Chênh lệch trong tolerance |
| Line Discount | SUM từ Order Lines | SUM LineDiscount | Khớp |
| Order Discount | SUM một lần mỗi đơn từ Order Headers | SUM AllocatedOrderDiscount | Khớp trong tolerance |
| Net Sales | Gross - Line Discount - Order Discount | SUM NetSales | Khớp |
| Order Count | Distinct OrderID từ header trong phạm vi nguồn | Distinct OrderID từ Sales_Calc | Khớp |
| Duplicate line key | Số khóa trùng | Số khóa trùng sau transform | Bằng 0 |
| Missing product mapping | Số ProductCode không map được | Số dòng Category/ProductName rỗng | Bằng 0 hoặc được phê duyệt |
| Orphan order line | Dòng không tìm thấy Order Header | Dòng thiếu OrderDate/OrderStatus | Bằng 0 |

Không SUM OrderDiscount trong Sales_Calc vì giá trị header được lặp theo số dòng. Tổng source lấy từ tblOrderHeaders, nơi mỗi OrderID chỉ có một bản ghi. Control sheet kiểm tra toàn bộ trạng thái trong phạm vi nguồn; Dashboard dùng filter OrderStatus = Paid cho KPI doanh số.

### 10.2. Ví dụ công thức kiểm soát

Số dòng tính toán:

~~~excel
= ROWS(tblSalesCalc[OrderLineID])
~~~

Số dòng nguồn:

~~~excel
= ROWS(tblOrderLines[OrderLineID])
~~~

Gross Sales từ nguồn:

~~~excel
= SUMPRODUCT(
    tblOrderLines[Quantity],
    tblOrderLines[UnitPrice]
)
~~~

Gross Sales đã tính:

~~~excel
= SUM(tblSalesCalc[GrossSales])
~~~

Order Discount nguồn, mỗi đơn một lần:

~~~excel
= SUM(tblOrderHeaders[OrderDiscount])
~~~

Order Discount đã phân bổ:

~~~excel
= SUM(tblSalesCalc[AllocatedOrderDiscount])
~~~

Net Sales:

~~~excel
= SUM(tblSalesCalc[NetSales])
~~~

Distinct Order Count trên Excel 365:

~~~excel
= COUNTA(
    UNIQUE(
        FILTER(tblSalesCalc[OrderID], tblSalesCalc[OrderID] <> "")
    )
)
~~~

### 10.3. Trạng thái PASS/CHECK

Mỗi dòng kiểm soát nên có:

- Tên kiểm tra.
- Giá trị nguồn.
- Giá trị tính toán.
- Chênh lệch.
- Tolerance.
- Trạng thái.
- Owner xử lý.
- Ghi chú/exception ID.

Ví dụ:

~~~excel
= IF(
    ABS([@Difference]) <= [@Tolerance],
    "PASS",
    "CHECK"
)
~~~

Tolerance phải phù hợp với currency precision và quy tắc làm tròn. Với VND có thể dùng đơn vị đồng hoặc precision được hệ thống kế toán quy định; không mặc định một ngưỡng cố định cho mọi loại tiền.

### 10.4. Các exception cần hiển thị riêng

- OrderID trùng trong Order Headers.
- OrderLineID trùng trong cùng OrderID.
- Order Line không tìm thấy Order Header.
- ProductCode không tìm thấy Product Map.
- Quantity âm hoặc bằng 0 ngoài trường hợp hợp lệ.
- UnitPrice âm hoặc null.
- LineDiscount lớn hơn Gross Sales.
- OrderDiscount lớn hơn tổng Eligible Amount.
- Order Eligible Total bằng 0 nhưng Order Discount khác 0.
- CurrencyCode không nhất quán.
- Ngày đơn nằm ngoài kỳ báo cáo.
- Dòng bị loại do trạng thái không đủ điều kiện.

Không che exception bằng cách thay null thành 0 ở mọi trường hợp. Null có thể biểu thị thiếu mapping hoặc thiếu dữ liệu; số 0 là một giá trị nghiệp vụ khác.

## 11. Ví dụ dữ liệu và kết quả tính

### 11.1. Order Headers

| OrderID | OrderDate | OrderStatus | ChannelCode | RegionCode | OrderDiscount | Currency |
|---|---|---|---|---|---:|---|
| SO-1001 | 2026-11-01 | Paid | WEB | NORTH | 100.000 | VND |
| SO-1002 | 2026-11-02 | Paid | STORE | SOUTH | 30.000 | VND |

### 11.2. Order Lines

| OrderID | LineID | ProductCode | Quantity | UnitPrice | LineDiscount |
|---|---:|---|---:|---:|---:|
| SO-1001 | 1 | SKU-A | 2 | 300.000 | 0 |
| SO-1001 | 2 | SKU-B | 1 | 400.000 | 0 |
| SO-1002 | 1 | SKU-A | 1 | 500.000 | 20.000 |

### 11.3. Phân bổ Order Discount

Với SO-1001:

- Gross Sales dòng A = 2 × 300.000 = 600.000 VND.
- Gross Sales dòng B = 1 × 400.000 = 400.000 VND.
- Eligible Total = 1.000.000 VND.
- Order Discount = 100.000 VND.
- Phân bổ A = 100.000 × 600.000 / 1.000.000 = 60.000 VND.
- Phân bổ B = 100.000 × 400.000 / 1.000.000 = 40.000 VND.

Với SO-1002:

- Gross Sales = 1 × 500.000 = 500.000 VND.
- Eligible Amount = 500.000 - 20.000 = 480.000 VND.
- Order Eligible Total = 480.000 VND.
- Toàn bộ Order Discount 30.000 VND được phân bổ cho dòng này.

### 11.4. Sales_Calc sau phân bổ

| OrderID | Product | Gross Sales | Line Discount | Allocated Order Discount | Net Sales |
|---|---|---:|---:|---:|---:|
| SO-1001 | SKU-A | 600.000 | 0 | 60.000 | 540.000 |
| SO-1001 | SKU-B | 400.000 | 0 | 40.000 | 360.000 |
| SO-1002 | SKU-A | 500.000 | 20.000 | 30.000 | 450.000 |
| **Tổng** | | **1.500.000** | **20.000** | **130.000** | **1.350.000** |

Tổng Order Discount nguồn là 100.000 + 30.000 = 130.000 VND; tổng phân bổ cũng là 130.000 VND. Không lấy SUM cột OrderDiscount đã lặp sau merge.

### 11.5. Kết quả Control

| Kiểm tra | Source | Calculated | Difference | Status |
|---|---:|---:|---:|---|
| Order Lines | 3 | 3 | 0 | PASS |
| Gross Sales | 1.500.000 | 1.500.000 | 0 | PASS |
| Line Discount | 20.000 | 20.000 | 0 | PASS |
| Order Discount | 130.000 | 130.000 | 0 | PASS |
| Net Sales | 1.350.000 | 1.350.000 | 0 | PASS |
| Distinct Orders | 2 | 2 | 0 | PASS |
| Duplicate line key | 0 | 0 | 0 | PASS |
| Missing product mapping | 0 | 0 | 0 | PASS |

Nếu một dòng Product Map bị thiếu, các tổng tiền vẫn có thể khớp nhưng dashboard theo Category sẽ thiếu nhóm. Vì vậy, kiểm soát cấu trúc và mapping quan trọng không kém kiểm soát tổng tiền.

## 12. Thiết kế trang Dashboard

Dashboard chỉ hiển thị khi Control sheet đạt các kiểm tra bắt buộc. Nếu có CHECK, hiển thị cảnh báo rõ và không gửi báo cáo như dữ liệu đã xác nhận.

### 12.1. KPI cards

- Gross Sales.
- Line Discount.
- Allocated Order Discount.
- Net Sales.
- Distinct Orders.
- Average Order Value (AOV), nếu định nghĩa và mẫu số đã thống nhất.

Ví dụ:

\[
\text{AOV} =
\frac{\text{Net Sales}}{\text{Distinct Paid Orders}}
\]

Trong measure AOV, Net Sales cũng phải được lọc OrderStatus = Paid để tử số và mẫu số cùng phạm vi.

Không chia cho số dòng hàng; một đơn có thể có nhiều dòng.

### 12.2. Biểu đồ

| Câu hỏi | Visual |
|---|---|
| Doanh số biến động theo tháng? | Line chart |
| Kênh nào đóng góp nhiều doanh số? | Bar chart |
| Nhóm sản phẩm nào có doanh số cao? | Bar chart hoặc treemap nếu số nhóm phù hợp |
| Khu vực nào tăng/giảm? | Bar chart hoặc map nếu dữ liệu địa lý đủ tốt |
| Chiết khấu ảnh hưởng doanh số thế nào? | Waterfall hoặc bảng phân rã |
| Đơn nào cần kiểm tra? | Detail table có giới hạn quyền |

### 12.3. Bộ lọc

- Date range.
- Order Status.
- Channel.
- Region.
- Product Category.

Các visual phải dùng cùng filter context trừ khi có lý do nghiệp vụ được ghi rõ. Thể hiện đơn vị VND, kỳ dữ liệu và thời điểm refresh trên dashboard.

## 13. PivotTable và Data Model

Với dữ liệu nhỏ hoặc trung bình, PivotTable có thể tổng hợp trực tiếp từ tblSalesCalc.

Gợi ý:

- Rows: Category, ProductName.
- Columns: Month.
- Values: Sum of GrossSales, Sum of NetSales, Sum of AllocatedOrderDiscount.
- Filters/Slicers: Channel, Region, OrderStatus.

Nếu cần Distinct Count, relationship giữa nhiều bảng hoặc dữ liệu lớn, thêm dữ liệu vào Excel Data Model và xây relationship phù hợp. Không tạo relationship nhiều-nhiều tùy tiện; kiểm tra cardinality và filter direction.

Không đặt các measure như Discount Rate vào Values dưới dạng Sum. Discount Rate cần tính lại bằng tổng Discount chia tổng Gross Sales trong filter context.

## 14. Refresh và cập nhật workbook

Quy trình refresh chuẩn:

1. Kiểm tra nguồn mới đã được xuất đầy đủ.
2. Đưa file vào thư mục nguồn đúng quy ước hoặc xác nhận database đã nạp xong.
3. Kiểm tra file không bị trùng, đổi tên sai hoặc thiếu cột.
4. Refresh query Order Headers, Order Lines và Product Map.
5. Refresh query Sales_Calc và Pivot/Data Model theo dependency.
6. Chờ refresh hoàn tất; kiểm tra lỗi query.
7. Mở Control sheet và xác nhận mọi kiểm tra bắt buộc PASS.
8. Kiểm tra kỳ dữ liệu và thời điểm refresh.
9. Kiểm tra KPI tổng quan và một số lát cắt mẫu.
10. Lưu workbook, ghi refresh log và phân phối đúng audience.

Nếu refresh thất bại, không gửi dashboard từ lần trước như thể dữ liệu mới. Hiển thị thời điểm dữ liệu gần nhất đã xác nhận và thông báo trạng thái.

### 14.1. Refresh log

Có thể ghi các trường:

| Trường | Ý nghĩa |
|---|---|
| RefreshRunID | Mã lần refresh |
| StartedAt | Thời điểm bắt đầu |
| CompletedAt | Thời điểm kết thúc |
| SourceFile/BatchID | Nguồn hoặc batch |
| SourceRows | Số dòng nguồn |
| OutputRows | Số dòng Sales_Calc |
| ControlStatus | PASS/CHECK |
| RefreshedBy | Người hoặc service account |
| Notes | Lỗi, exception hoặc ghi chú |

Không lưu mật khẩu hoặc token trong refresh log.

## 15. Quản lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Net Sales tăng gấp đôi | Join header hoặc promotion bị fanout | So sánh row count trước/sau merge; kiểm tra khóa lookup |
| Order Discount lớn bất thường | SUM cột header đã lặp ở từng dòng | So sánh tổng header với tổng allocated discount |
| Thiếu sản phẩm trong Pivot | ProductCode không map được | Lọc ProductName/Category null |
| Ngày hiển thị sai tháng | Date bị parse theo locale khác | Kiểm tra type và locale trong Power Query |
| Công thức không chạy dòng mới | Dữ liệu không ở Excel Table hoặc calculation mode manual | Kiểm tra Table resize và Calculation Options |
| Tổng Control lệch vài đồng | Làm tròn phân bổ từng dòng | Kiểm tra residual và quy tắc dòng cuối |
| Refresh lỗi sau khi đổi file | Schema/cột nguồn thay đổi | So sánh column names và query steps |
| Số đơn cao hơn thực tế | Đếm dòng thay vì distinct OrderID | Dùng Distinct Count/Group By OrderID |
| Dashboard cũ dù query thành công | Pivot/Data Model chưa refresh hoặc report đang dùng cache cũ | Refresh theo dependency và kiểm tra timestamp |

Không sửa trực tiếp kết quả query để làm Control chuyển sang PASS. Hãy sửa nguyên nhân tại nguồn hoặc bước transformation rồi refresh lại.

## 16. Hiệu năng và dung lượng workbook

- Dùng Power Query để biến đổi dữ liệu thay vì hàng nghìn công thức lặp lại.
- Tránh tham chiếu toàn cột trong công thức nặng khi workbook lớn.
- Dùng Excel Table để công thức tự mở rộng.
- Chỉ giữ cột cần thiết trong query output.
- Đặt query trung gian ở connection only nếu không cần hiển thị.
- Dùng Data Model khi dữ liệu lớn hoặc có nhiều dimension.
- Hạn chế volatile functions như NOW, TODAY, OFFSET, INDIRECT trong bảng tính lớn.
- Tránh tạo nhiều bản copy của cùng một bảng dữ liệu.
- Không tải dữ liệu giao dịch chi tiết lên Dashboard nếu chỉ cần tổng hợp.

Nếu workbook trở nên quá lớn hoặc nhiều người cùng cần truy cập, chuyển transformation và dữ liệu chính sang warehouse/Power BI semantic model; Excel giữ vai trò phân tích, kiểm soát hoặc phân phối phù hợp.

## 17. Bảo vệ và quản trị workbook

- Khóa/protect sheet công thức và Control để hạn chế sửa nhầm.
- Chỉ data owner được cập nhật Product Map.
- Lưu workbook tại SharePoint/OneDrive hoặc vị trí được tổ chức quản lý.
- Dùng quyền truy cập theo nhóm; không gửi file chứa dữ liệu nhạy cảm qua kênh cá nhân.
- Tách quyền xem, chỉnh sửa và refresh connection.
- Không lưu credential trong cell, VBA code hoặc query parameter dạng plain text.
- Ghi owner, ngày cập nhật và version workbook.
- Dùng bản phát hành có tên/version rõ ràng; tránh tạo nhiều file tên gần giống nhau.

Protect sheet không phải biện pháp bảo mật dữ liệu. Nếu workbook chứa thông tin mà một số người không được phép xem, phải giới hạn quyền ở nguồn/lớp phân phối và chỉ cung cấp dữ liệu đã được phép.

## 18. Quy trình bàn giao workbook

Trước khi bàn giao:

1. Xác nhận nguồn và quyền refresh.
2. Ghi data dictionary cho từng cột.
3. Ghi định nghĩa Gross Sales, Discount, Net Sales và điều kiện lọc.
4. Giải thích các query và dependency.
5. Chỉ rõ vùng mapping và người được phép sửa.
6. Hướng dẫn refresh và xử lý lỗi.
7. Xác định Control nào bắt buộc PASS.
8. Ghi thời điểm dữ liệu và owner báo cáo.
9. Kiểm tra người nhận có thể mở, refresh và đọc dashboard.
10. Lưu phiên bản workbook và ghi nhận người phê duyệt.

## 19. Checklist nghiệm thu

### Cấu trúc

- [ ] Có Readme, Source, Mapping, Sales_Calc, Control và Dashboard?
- [ ] Các vùng dữ liệu nguồn được chuyển thành Excel Table hoặc query rõ ràng?
- [ ] Table/query có tên dễ hiểu?
- [ ] Grain và khóa của Order Headers, Order Lines đã được ghi rõ?

### Power Query và phép tính

- [ ] Kiểu dữ liệu ngày, số lượng và tiền tệ đã đúng?
- [ ] OrderID duy nhất ở Header?
- [ ] ProductCode duy nhất ở Product Map?
- [ ] Merge không làm tăng dòng ngoài dự kiến?
- [ ] Gross Sales và Eligible Amount đúng?
- [ ] Order Discount được phân bổ, không bị SUM lặp?
- [ ] Phần dư làm tròn được xử lý có quy tắc?
- [ ] Net Sales tính đúng?

### Control và Dashboard

- [ ] Source và calculated row count khớp?
- [ ] Gross Sales, Line Discount, Order Discount và Net Sales đối soát?
- [ ] Duplicate, orphan và missing mapping được kiểm tra?
- [ ] Có tolerance và trạng thái PASS/CHECK?
- [ ] Dashboard hiển thị currency, kỳ và data-as-of?
- [ ] Filter và PivotTable phản ánh đúng phạm vi?

### Vận hành và bàn giao

- [ ] Refresh chạy thành công từ nguồn được phép?
- [ ] Có refresh log và owner?
- [ ] Người dùng không thể sửa nhầm dữ liệu/công thức?
- [ ] Có hướng dẫn refresh, xử lý lỗi và liên hệ owner?
- [ ] Quyền truy cập đã được kiểm tra?

**Ghi nhớ:** Một workbook doanh số đáng tin cậy có ba lớp tách biệt: dữ liệu nguồn được nhập có kiểm soát, phép tính được chuẩn hóa và trang Control chứng minh tổng số khớp. Dashboard chỉ là lớp trình bày cuối cùng. Khi workbook được thiết kế theo luồng này, người dùng có thể refresh, kiểm tra và bàn giao mà không phải đoán công thức hoặc tin vào một con số chưa đối soát.
