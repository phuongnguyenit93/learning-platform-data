# Đọc ngữ cảnh lọc của một ô trong ma trận sau khi chọn slicer

## 1. Vì sao mỗi ô trong Matrix có thể cho một kết quả khác nhau?

Trong báo cáo bán hàng Power BI, một Matrix thường đặt sản phẩm ở hàng, ngày ở cột và doanh thu ở Values. Người xem chọn khu vực trên slicer. Một ô giao giữa sản phẩm và ngày lúc này phải phản ánh đồng thời ba điều kiện: sản phẩm của hàng, ngày của cột và khu vực được chọn. Nếu không hiểu các điều kiện này kết hợp ra sao, người làm báo cáo dễ đọc nhầm subtotal, grand total hoặc cho rằng slicer không hoạt động.

Trong chương **Ngữ cảnh tính toán DAX** của module **BUSINESS_INTELLIGENCE**, bài này tập trung vào việc đọc **filter context của một ô Matrix sau khi chọn slicer**. Bạn sẽ lần theo bộ lọc từ slicer và tiêu đề hàng/cột qua mô hình sao đến bảng dữ kiện; tự tính kết quả của từng ô, subtotal và grand total; dùng DAX để quan sát ngữ cảnh; và chẩn đoán những trường hợp giá trị không như mong đợi.

Sau bài học, bạn có thể:

- Liệt kê các bộ lọc đang tác động lên một ô Matrix.
- Giải thích cách slicer, row header và column header giao nhau trong filter context.
- Tự tính doanh thu của một ô, subtotal và grand total từ dữ liệu nguồn.
- Phân biệt filter context với row context trong DAX.
- Dùng SELECTEDVALUE, VALUES, HASONEVALUE và ISINSCOPE để đọc ngữ cảnh.
- Nhận biết tác động của CALCULATE, REMOVEFILTERS và KEEPFILTERS.
- Kiểm tra tương tác visual, quan hệ và tùy chọn Show items with no data khi Matrix hiển thị khác dự kiến.

## 2. Filter context của một ô Matrix

**Filter context** là tập điều kiện lọc đang áp dụng khi một measure DAX được tính. Trong một Matrix, mỗi ô dữ liệu được tính trong một ngữ cảnh riêng do các thành phần sau tạo nên:

1. **Report filters:** bộ lọc áp dụng toàn báo cáo.
2. **Page filters:** bộ lọc áp dụng trang hiện tại.
3. **Visual filters:** bộ lọc áp dụng riêng Matrix.
4. **Slicer và filter pane:** lựa chọn người xem đang áp dụng.
5. **Row headers:** giá trị của nhóm hàng chứa ô hiện tại.
6. **Column headers:** giá trị của nhóm cột chứa ô hiện tại.
7. **Visual interactions:** bộ lọc hoặc highlight đến từ visual khác nếu tương tác được bật.

Các điều kiện này thường được kết hợp theo phép giao. Ví dụ, nếu người xem chọn Region = North, ô nằm ở hàng Product = Keyboard và cột Date = 01/06/2026, measure chỉ nhìn thấy các dòng fact thỏa cả ba điều kiện.

### 2.1. Sơ đồ ngữ cảnh của một ô

~~~mermaid
flowchart TB
    S["Slicer: Region = North"]
    R["Matrix row: Product = Keyboard"]
    C["Matrix column: Date = 2026-06-01"]
    F["Filter context của ô"]
    D["DimProduct / DimCustomer / DimDate"]
    X["FactSales: chỉ các dòng thỏa cả 3 điều kiện"]
    M["Measure: Sales Amount"]
    S --> F
    R --> F
    C --> F
    F --> D
    D --> X
    X --> M
~~~

Sơ đồ là cách đọc logic của một ô. Các dimension truyền bộ lọc tới fact qua quan hệ; measure được tính trên các dòng FactSales còn lại sau khi các bộ lọc đã kết hợp.

### 2.2. Một ô không phải một dòng dữ liệu

Ô Matrix có thể đại diện cho nhiều dòng fact. Ví dụ một ô Product = Keyboard và Date = 02/06/2026, Region = North có thể chứa nhiều giao dịch của nhiều đơn hàng. Measure SUM cộng các dòng còn lại trong ngữ cảnh đó.

Nếu không có dòng fact phù hợp, SUM thường trả về BLANK. Nếu measure dùng COALESCE để thay BLANK bằng 0, ô có thể hiển thị số 0. Đây là khác biệt giữa **không có dòng phù hợp** và **có dòng nhưng giá trị tổng bằng 0**; cần giữ đúng ý nghĩa khi thiết kế báo cáo.

## 3. Bộ dữ liệu thực hành

Tạo bốn bảng gồm ba dimension và một fact. Grain của FactSales là **một hàng cho mỗi dòng sản phẩm trong một đơn hàng**. SalesAmount là doanh thu của dòng hàng, tính bằng VND.

### 3.1. DimProduct

| ProductKey | ProductName | Category |
|---|---|---|
| P01 | Keyboard | Accessories |
| P02 | Monitor | Electronics |

### 3.2. DimCustomer

| CustomerKey | CustomerName | Region |
|---|---|---|
| C01 | An | North |
| C02 | Binh | South |

### 3.3. DimDate

| DateKey | Date | Month |
|---:|---|---|
| 20260101 | 2026-01-01 | 2026-01 |
| 20260102 | 2026-01-02 | 2026-01 |

### 3.4. FactSales

| SalesLineID | OrderID | DateKey | ProductKey | CustomerKey | Qty | SalesAmount |
|---|---|---:|---|---|---:|---:|
| S001 | O101 | 20260101 | P01 | C01 | 2 | 200.000 |
| S002 | O102 | 20260101 | P02 | C01 | 1 | 300.000 |
| S003 | O103 | 20260102 | P01 | C02 | 1 | 100.000 |
| S004 | O104 | 20260102 | P02 | C02 | 1 | 300.000 |
| S005 | O105 | 20260102 | P01 | C01 | 1 | 100.000 |
| S006 | O106 | 20260101 | P02 | C02 | 1 | 300.000 |

Tổng doanh thu toàn bộ FactSales là **1.300.000 VND**, gồm **6 dòng** và **6 đơn hàng**. Các tổng kiểm soát:

| Phân nhóm | Giá trị | Doanh thu |
|---|---|---:|
| Product | Keyboard | 400.000 |
| Product | Monitor | 900.000 |
| Date | 2026-01-01 | 800.000 |
| Date | 2026-01-02 | 500.000 |
| Region | North | 600.000 |
| Region | South | 700.000 |

Các tổng trên sẽ được dùng để kiểm tra Matrix trước và sau khi chọn slicer.

## 4. Tạo mô hình sao và quan hệ

Trong Power BI Desktop, tạo các quan hệ Active, One-to-many, Cross filter direction = Single:

| Bảng phía 1 | Khóa | Bảng phía nhiều | Khóa |
|---|---|---|---|
| DimProduct | ProductKey | FactSales | ProductKey |
| DimCustomer | CustomerKey | FactSales | CustomerKey |
| DimDate | DateKey | FactSales | DateKey |

Khóa trong mỗi dimension phải duy nhất. Khóa ngoại trong FactSales được phép lặp. Bộ lọc truyền từ dimension tới FactSales; ba dimension có thể cùng lọc fact mà không cần nối trực tiếp với nhau.

~~~mermaid
flowchart TB
    P["DimProduct"]
    C["DimCustomer"]
    D["DimDate"]
    F["FactSales"]
    P -->|"ProductKey 1 → *"| F
    C -->|"CustomerKey 1 → *"| F
    D -->|"DateKey 1 → *"| F
~~~

Không nối DimProduct với DimCustomer chỉ để slicer của hai bảng tác động đồng thời. Cả hai dimension lọc FactSales, và filter context của fact là giao của các điều kiện.

## 5. Tạo measure và Matrix

Tạo measure doanh thu:

~~~dax
Sales Amount =
SUM ( FactSales[SalesAmount] )
~~~

Tạo thêm hai measure hỗ trợ đối soát:

~~~dax
Sales Rows =
COUNTROWS ( FactSales )

Distinct Orders =
DISTINCTCOUNT ( FactSales[OrderID] )
~~~

Thiết lập Matrix:

- **Rows:** DimProduct[ProductName].
- **Columns:** DimDate[Date].
- **Values:** [Sales Amount].
- **Slicer:** DimCustomer[Region].

Trong ví dụ, dùng ngày thực ở cột Columns, không dùng hierarchy tự động Year/Quarter/Month/Day. Bật row subtotals, column subtotals và grand total để quan sát các cấp ngữ cảnh.

### 5.1. Matrix khi chưa chọn slicer

Kết quả kỳ vọng:

| Product | 2026-01-01 | 2026-01-02 | Total |
|---|---:|---:|---:|
| Keyboard | 200.000 | 200.000 | 400.000 |
| Monitor | 600.000 | 300.000 | 900.000 |
| **Total** | **800.000** | **500.000** | **1.300.000** |

Giải thích từng ô:

- Keyboard × 01/01: chỉ có S001, doanh thu 200.000.
- Keyboard × 02/01: S003 và S005, tổng 200.000.
- Monitor × 01/01: S002 và S006, tổng 600.000.
- Monitor × 02/01: chỉ có S004, doanh thu 300.000.

Row subtotal của Keyboard bỏ bộ lọc ngày của từng cột, nhưng vẫn giữ bộ lọc Product = Keyboard. Column subtotal của 01/01 bỏ bộ lọc sản phẩm của từng hàng, nhưng vẫn giữ ngày 01/01. Grand total không giữ riêng bộ lọc hàng hoặc cột nào; nó tính lại measure trên toàn bộ fact đang được lọc bởi các slicer và filter cấp cao hơn.

## 6. Đọc từng ô sau khi chọn Region trên slicer

Chọn Region = **North**. Slicer lọc DimCustomer còn CustomerKey = C01. Quan hệ DimCustomer → FactSales truyền khóa C01 sang fact. Khi đó Matrix được tính lại:

| Product | 2026-01-01 | 2026-01-02 | Total |
|---|---:|---:|---:|
| Keyboard | 200.000 | 100.000 | 300.000 |
| Monitor | 300.000 | (blank) | 300.000 |
| **Total** | **500.000** | **100.000** | **600.000** |

### 6.1. Đọc filter context của ô Keyboard × 02/01

Ô này có ba điều kiện chính:

| Nguồn bộ lọc | Điều kiện |
|---|---|
| Slicer | DimCustomer[Region] = North |
| Row header | DimProduct[ProductName] = Keyboard |
| Column header | DimDate[Date] = 2026-01-02 |

Các khóa tương ứng là CustomerKey C01, ProductKey P01 và DateKey 20260102. Trong FactSales, chỉ S005 thỏa cả ba điều kiện. Vì vậy:

- Sales Rows = **1**.
- Sales Amount = **100.000 VND**.
- Distinct Orders = **1**.

### 6.2. Đọc ô Monitor × 02/01

Điều kiện là Region = North, Product = Monitor, Date = 02/01. FactSales không có dòng nào có đồng thời CustomerKey C01, ProductKey P02 và DateKey 20260102. Measure SUM trả **BLANK**.

Nếu thay slicer thành South, ô Monitor × 02/01 giữ S004 và trả **300.000 VND**. Ô Keyboard × 02/01 giữ S003 và trả **100.000 VND**.

### 6.3. Subtotal và grand total sau khi chọn North

- **Total của Keyboard:** bỏ điều kiện ngày riêng của từng cột; giữ Product = Keyboard và Region = North. Còn S001 + S005 = **300.000 VND**.
- **Total của Monitor:** giữ Product = Monitor và Region = North. Còn S002 = **300.000 VND**.
- **Total cột 01/01:** bỏ điều kiện Product của từng hàng; giữ Date = 01/01 và Region = North. Còn S001 + S002 = **500.000 VND**.
- **Total cột 02/01:** giữ Date = 02/01 và Region = North. Còn S005 = **100.000 VND**.
- **Grand total:** chỉ giữ Region = North và các filter cấp report/page/visual khác. Còn S001, S002, S005 = **600.000 VND**.

Grand total của Matrix là measure được tính lại trong filter context tổng. Với SUM trên các nhóm rời nhau, kết quả bằng tổng các ô chi tiết. Với DISTINCTCOUNT, tỷ lệ hoặc trung bình, grand total thường không bằng tổng/cộng trung bình các ô; nó được tính lại theo toàn bộ tập dòng của ngữ cảnh tổng.

## 7. Filter context của subtotal và grand total

Mỗi cấp của Matrix bỏ một số bộ lọc do hàng/cột tạo ra, trong khi slicer và filter cấp cao hơn vẫn còn hiệu lực.

| Vị trí trong Matrix | Bộ lọc hàng | Bộ lọc cột | Bộ lọc Region = North |
|---|---|---|---|
| Ô Keyboard × 01/01 | Product = Keyboard | Date = 01/01 | Giữ |
| Total hàng Keyboard | Product = Keyboard | Không còn một ngày riêng | Giữ |
| Total cột 01/01 | Không còn một sản phẩm riêng | Date = 01/01 | Giữ |
| Grand total | Không có một Product riêng | Không có một Date riêng | Giữ |

Một subtotal không phải phép cộng số hiển thị bằng mọi giá. Power BI gọi measure trong ngữ cảnh của subtotal. Đây là lý do một measure có thể hiển thị số ở các ô chi tiết nhưng trả một giá trị khác ở total.

### 7.1. Ví dụ measure trung bình đơn giá

Tạo measure:

~~~dax
Total Quantity =
SUM ( FactSales[Qty] )

Average Unit Price =
DIVIDE (
    [Sales Amount],
    [Total Quantity]
)
~~~

Với slicer Region = North:

| Product × Date | Sales Amount | Total Quantity | Average Unit Price |
|---|---:|---:|---:|
| Keyboard × 01/01 | 200.000 | 2 | 100.000 |
| Keyboard × 02/01 | 100.000 | 1 | 100.000 |
| Monitor × 01/01 | 300.000 | 1 | 300.000 |
| Monitor × 02/01 | (blank) | (blank) | (blank) |
| **Grand total** | **600.000** | **4** | **150.000** |

Grand total Average Unit Price là 600.000 / 4 = **150.000 VND/đơn vị**. Nó không phải trung bình cộng đơn giản của ba giá trị ô (100.000, 100.000, 300.000), vì mỗi ô có số lượng khác nhau. Measure được đánh giá lại trên bốn đơn vị của toàn bộ tập dữ liệu North.

## 8. Phân biệt filter context với row context

Trong Matrix, một hàng hiển thị Product = Keyboard tạo ra **filter context** cho measure. Nó không tự tạo row context như một vòng lặp DAX hoặc một calculated column.

| Ngữ cảnh | Nơi thường gặp | Ý nghĩa |
|---|---|---|
| **Filter context** | Slicer, filter pane, row/column group của visual, CALCULATE | Giới hạn tập dòng mà measure có thể nhìn thấy. |
| **Row context** | Calculated column, iterator như SUMX/FILTER/ADDCOLUMNS | Đang xử lý một hàng hiện tại; bản thân nó không tự lọc các bảng liên quan. |
| **Context transition** | CALCULATE hoặc gọi measure trong row context | Chuyển row context hiện tại thành filter context để tính biểu thức. |

Ví dụ measure cơ bản:

~~~dax
Sales Amount =
SUM ( FactSales[SalesAmount] )
~~~

Measure này không cần tự đọc ProductName. Khi được gọi tại ô Keyboard × 01/01, filter context của ô đã giới hạn FactSales; SUM chỉ cộng các dòng còn lại.

Ví dụ iterator:

~~~dax
Sales by Visible Products =
SUMX (
    VALUES ( DimProduct[ProductKey] ),
    [Sales Amount]
)
~~~

VALUES tạo danh sách sản phẩm đang nhìn thấy trong filter context hiện tại. SUMX lặp từng ProductKey và gọi measure [Sales Amount]. Khi measure được gọi trong row context của iterator, context transition giúp ProductKey hiện tại lọc phép tính measure. Với measure đơn giản này, kết quả thường bằng [Sales Amount]; ví dụ nhằm minh họa iterator và context transition, không phải công thức tối ưu thay thế SUM.

## 9. Dùng DAX để đọc ngữ cảnh hiện tại

Các hàm sau giúp quan sát những giá trị đang có trong filter context:

| Hàm | Câu hỏi trả lời |
|---|---|
| SELECTEDVALUE(Column) | Có đúng một giá trị phân biệt trong ngữ cảnh không? Nếu có, trả giá trị đó. |
| VALUES(Column) | Những giá trị phân biệt nào đang nhìn thấy trong ngữ cảnh? |
| HASONEVALUE(Column) | Có đúng một giá trị phân biệt đang nhìn thấy không? |
| ISFILTERED(Column) | Cột có bị lọc trực tiếp không? |
| ISCROSSFILTERED(Column) | Cột có bị lọc trực tiếp hoặc do bộ lọc truyền qua quan hệ không? |
| ISINSCOPE(Column) | Cột có đang là cấp nhóm hiện tại của visual không? |

### 9.1. Measure hiển thị sản phẩm, ngày và khu vực

~~~dax
Product In Cell =
SELECTEDVALUE (
    DimProduct[ProductName],
    "Nhiều sản phẩm hoặc subtotal"
)

Date In Cell =
IF (
    HASONEVALUE ( DimDate[Date] ),
    FORMAT ( SELECTEDVALUE ( DimDate[Date] ), "dd/MM/yyyy" ),
    "Nhiều ngày hoặc subtotal"
)

Region In Context =
SWITCH (
    TRUE (),
    NOT ISFILTERED ( DimCustomer[Region] ), "Không lọc Region",
    HASONEVALUE ( DimCustomer[Region] ),
        SELECTEDVALUE ( DimCustomer[Region] ),
    CONCATENATEX (
        VALUES ( DimCustomer[Region] ),
        DimCustomer[Region],
        ", "
    )
)
~~~

Đặt các measure này trong một Table visual có ProductName và Date. Khi chọn North, Region In Context phải là North ở các ô chịu ảnh hưởng bởi slicer. Ở total, Product In Cell hoặc Date In Cell có thể chuyển sang nhãn subtotal tùy cấp đang tổng hợp.

SELECTEDVALUE không có nghĩa là “giá trị được chọn trên slicer”. Nó trả một giá trị duy nhất trong toàn bộ filter context hiện tại. Một ô Matrix có thể có đúng một Product do row header dù slicer không lọc Product; ngược lại, subtotal có thể vẫn có đúng một Product do một filter khác. Muốn biết cột có được lọc trực tiếp, dùng ISFILTERED; muốn biết nó có nằm ở cấp nhóm hiện tại, dùng ISINSCOPE.

### 9.2. Measure nhận diện cấp Matrix

~~~dax
Matrix Cell Level =
SWITCH (
    TRUE (),
    ISINSCOPE ( DimProduct[ProductName] )
        && ISINSCOPE ( DimDate[Date] ), "Ô chi tiết",
    ISINSCOPE ( DimProduct[ProductName] ), "Total theo sản phẩm",
    ISINSCOPE ( DimDate[Date] ), "Total theo ngày",
    "Grand total"
)
~~~

Với Matrix có ProductName ở Rows và Date ở Columns:

- Ô giao Product và Date: cả hai cột đều in scope.
- Total cột của một sản phẩm: ProductName in scope, Date không in scope.
- Total hàng của một ngày: Date in scope, ProductName không in scope.
- Grand total: cả hai không in scope.

Nếu thêm hierarchy hoặc nhiều trường vào Rows/Columns, cần cập nhật measure để phản ánh đúng thứ tự cấp nhóm.

### 9.3. Đếm số dòng fact trong ngữ cảnh ô

~~~dax
Fact Rows In Cell =
COUNTROWS ( FactSales )

Visible Products =
COUNTROWS ( VALUES ( DimProduct[ProductKey] ) )

Visible Dates =
COUNTROWS ( VALUES ( DimDate[DateKey] ) )
~~~

Khi chọn North:

- Keyboard × 01/01: Fact Rows In Cell = 1.
- Keyboard × 02/01: Fact Rows In Cell = 1.
- Monitor × 01/01: Fact Rows In Cell = 1.
- Monitor × 02/01: Fact Rows In Cell = 0; Sales Amount trả BLANK.
- Grand total: Fact Rows In Cell = 3.

Visible Products và Visible Dates đếm giá trị dimension trong filter context. Chúng giúp xem slicer và tiêu đề Matrix đang giới hạn các dimension ra sao.

Lưu ý với quan hệ Single: slicer Region lọc FactSales nhưng không lọc ngược DimProduct hoặc DimDate. Vì vậy, tại grand total, Visible Products và Visible Dates có thể vẫn đếm toàn bộ thành viên của hai dimension, dù chỉ một phần trong số đó có giao dịch ở Region đang chọn. Nếu cần đếm khóa thực sự xuất hiện trong các dòng fact còn lại, dùng:

~~~dax
Products In Remaining Fact =
COUNTROWS (
    VALUES ( FactSales[ProductKey] )
)

Dates In Remaining Fact =
COUNTROWS (
    VALUES ( FactSales[DateKey] )
)
~~~

Hai measure này đọc khóa từ fact sau khi các dimension đã truyền filter tới FactSales. Hãy chọn measure phù hợp với câu hỏi: số thành viên trong dimension hay số khóa còn xuất hiện trong fact đã lọc.

## 10. CALCULATE thay đổi filter context như thế nào?

CALCULATE đánh giá một biểu thức trong filter context đã được sửa đổi. Nó có thể thêm, thay thế hoặc loại bỏ bộ lọc. Vì vậy, measure bên trong Matrix không nhất thiết giữ nguyên mọi điều kiện do slicer và tiêu đề hàng/cột tạo ra.

### 10.1. Thay thế một bộ lọc trên cùng cột

Giả sử người xem chọn Category = Electronics trên slicer. Measure:

~~~dax
Sales Accessories Override =
CALCULATE (
    [Sales Amount],
    DimProduct[Category] = "Accessories"
)
~~~

đặt điều kiện Category = Accessories trong phép tính. Bộ lọc hiện có trên chính cột Category được thay thế trong biểu thức CALCULATE; các bộ lọc khác như Region và Date vẫn được giữ nếu không bị sửa. Trên card chỉ chịu slicer Category = Electronics, measure này trả **400.000 VND** của Accessories.

### 10.2. KEEPFILTERS yêu cầu giao của các điều kiện

~~~dax
Sales Accessories Intersect =
CALCULATE (
    [Sales Amount],
    KEEPFILTERS (
        DimProduct[Category] = "Accessories"
    )
)
~~~

KEEPFILTERS yêu cầu điều kiện mới giao với bộ lọc đang có thay vì thay thế nó. Nếu slicer đang chọn Electronics, giao giữa Electronics và Accessories rỗng; measure trả BLANK. Khi slicer chọn Accessories, measure trả 400.000 VND.

| Category slicer | Sales Amount | Sales Accessories Override | Sales Accessories Intersect |
|---|---:|---:|---:|
| Accessories | 400.000 | 400.000 | 400.000 |
| Electronics | 900.000 | 400.000 | (blank) |
| Không lọc | 1.300.000 | 400.000 | 400.000 |

Ví dụ này dùng card ở cấp tổng, không đặt ProductName làm hàng. Nếu có row header ProductName, filter từ sản phẩm của hàng vẫn tham gia ngữ cảnh; một sản phẩm Monitor không thể đồng thời thuộc Accessories.

### 10.3. REMOVEFILTERS loại bộ lọc được chỉ định

~~~dax
Sales All Products =
CALCULATE (
    [Sales Amount],
    REMOVEFILTERS ( DimProduct )
)

Sales All Dates =
CALCULATE (
    [Sales Amount],
    REMOVEFILTERS ( DimDate )
)
~~~

Với Region = North:

- [Sales Amount] = **600.000 VND**.
- [Sales All Products] = **600.000 VND** ở grand total; bộ lọc sản phẩm không còn nhưng Region vẫn còn.
- [Sales All Dates] = **600.000 VND** ở grand total; bộ lọc ngày không còn nhưng Region vẫn còn.

Trong một ô Product × Date, Sales All Products bỏ bộ lọc sản phẩm nhưng giữ ngày và Region; Sales All Dates bỏ bộ lọc ngày nhưng giữ sản phẩm và Region. Hãy đọc measure trong đúng vị trí Matrix trước khi so sánh kết quả.

## 11. Slicer một giá trị, nhiều giá trị và không chọn

Slicer có thể ở ba trạng thái:

- **Một giá trị:** Region = North.
- **Nhiều giá trị:** Region = North và South.
- **Không lọc:** tất cả Region được phép trong dữ liệu.

SELECTEDVALUE chỉ trả một giá trị khi ngữ cảnh có đúng một giá trị phân biệt. Nếu có nhiều giá trị hoặc không có giá trị, hàm trả BLANK hoặc giá trị thay thế được chỉ định. Không nên diễn giải BLANK từ SELECTEDVALUE là “người dùng chưa chọn”; có thể do nhiều giá trị đang cùng tồn tại.

~~~dax
Region Selection Label =
SWITCH (
    TRUE (),
    NOT ISFILTERED ( DimCustomer[Region] ),
        "Tất cả khu vực",
    HASONEVALUE ( DimCustomer[Region] ),
        SELECTEDVALUE ( DimCustomer[Region] ),
    CONCATENATEX (
        VALUES ( DimCustomer[Region] ),
        DimCustomer[Region],
        ", "
    )
)
~~~

Measure này hiển thị nhãn dễ đọc cho slicer Region:

| Trạng thái slicer | Nhãn |
|---|---|
| Không lọc | Tất cả khu vực |
| North | North |
| South | South |
| North và South | North, South |

Nếu model có thêm filter từ visual hoặc quan hệ khác tác động tới Region, hãy xem xét ISFILTERED và ISCROSSFILTERED phù hợp với câu hỏi cần trả lời. Một cột có thể bị cross-filter dù người dùng không đặt slicer trực tiếp lên cột đó.

## 12. BLANK, số 0 và Show items with no data

Khi Region = North, ô Monitor × 02/01 không có dòng FactSales phù hợp. [Sales Amount] trả BLANK. Có thể tạo measure hiển thị số 0:

~~~dax
Sales Amount Zero =
COALESCE (
    [Sales Amount],
    0
)
~~~

Hai measure có ý nghĩa hiển thị khác nhau:

| Measure | Ô không có dòng fact phù hợp |
|---|---|
| Sales Amount | BLANK |
| Sales Amount Zero | 0 |

BLANK giúp phân biệt ô không có giao dịch với giao dịch có giá trị bằng 0. Số 0 có thể phù hợp khi người dùng cần nhìn thấy mọi giao điểm và so sánh định lượng, nhưng có thể làm Matrix dày hơn và khiến người xem tưởng đã có giao dịch. Chọn theo định nghĩa KPI.

### 12.1. Show items with no data

Tùy chọn **Show items with no data** có thể hiển thị thành viên dimension dù measure trả BLANK. Nó ảnh hưởng việc Matrix liệt kê nhóm nào, không tự thay đổi filter context hay hướng quan hệ. Khi bật, có thể thấy một sản phẩm/ngày không có giao dịch trong lựa chọn slicer.

Nếu cần hiển thị đầy đủ danh mục, bật tùy chọn này có chủ đích và cân nhắc dùng measure BLANK để người đọc nhận ra không có giao dịch. Nếu cần chỉ hiển thị nhóm có dữ liệu, giữ tùy chọn tắt hoặc lọc visual theo measure is not blank.

## 13. Quy trình đọc và chẩn đoán một ô Matrix

Khi kết quả không như mong đợi, dùng trình tự sau:

1. Xác định chính xác ô, subtotal hay grand total đang xem.
2. Ghi lại trường ở Rows và Columns cùng giá trị hiện tại của chúng.
3. Ghi lại lựa chọn slicer, report/page/visual filters và visual interactions.
4. Kiểm tra quan hệ Active, khóa và hướng truyền filter từ dimension tới fact.
5. Liệt kê các dòng FactSales thỏa đồng thời các khóa Product, Date, Region.
6. Tính measure trên các dòng còn lại và so với card hoặc bảng đối soát.
7. Kiểm tra DAX có CALCULATE, REMOVEFILTERS, ALL, KEEPFILTERS hoặc USERELATIONSHIP làm thay đổi ngữ cảnh hay không.
8. Kiểm tra measure trả BLANK hay 0 và trạng thái Show items with no data.
9. Kiểm tra Edit interactions nếu slicer chỉ tác động một số visual.

### 13.1. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Mọi ô đều lặp cùng một tổng | Measure loại bỏ filter context, visual dùng trường từ bảng rời hoặc quan hệ không hoạt động | Xem ALL/REMOVEFILTERS; kiểm tra quan hệ và nguồn trường Rows/Columns. |
| Slicer đổi card nhưng không đổi Matrix | Edit interactions đặt None hoặc Matrix dùng bảng không liên quan | Chọn slicer → Format → Edit interactions; kiểm tra field trong Matrix. |
| Ô hiển thị BLANK | Không có dòng fact trong giao của các bộ lọc, hoặc measure trả BLANK | Đếm Fact Rows In Cell và kiểm tra khóa. |
| Ô hiển thị 0 | Measure dùng COALESCE hoặc dữ liệu có giá trị tổng bằng 0 | Xem measure gốc và số dòng fact. |
| Grand total khác tổng cộng các ô | Measure không cộng tính như DISTINCTCOUNT, ratio, average; hoặc nhóm không rời nhau | Tính lại measure trong ngữ cảnh grand total, không cộng các kết quả hiển thị. |
| Subtotal không theo slicer | Slicer interaction tắt, measure xóa bộ lọc dimension hoặc quan hệ không truyền filter | Kiểm tra visual interaction, DAX và relationship. |
| SELECTEDVALUE trả nhãn thay thế | Ngữ cảnh có 0 hoặc nhiều giá trị phân biệt | Dùng VALUES/COUNTROWS để xem tập giá trị. |
| Matrix hiện nhiều nhóm trống | Show items with no data bật hoặc measure trả BLANK | Kiểm tra tùy chọn và visual-level filter. |

### 13.2. Dùng Performance Analyzer khi Matrix nặng

Khi Matrix có nhiều hàng/cột hoặc nhiều measure, mở **View → Performance Analyzer**, bắt đầu recording rồi refresh visual. Công cụ cho biết thời gian visual và truy vấn DAX để xác định phần nào tốn thời gian. Trước khi tối ưu, kiểm tra mô hình sao, quan hệ và grain; tránh tạo quan hệ Both hoặc measure lặp phức tạp chỉ để sửa một ô hiển thị.

## 14. Ma trận kiểm thử và bài tập thực hành

### 14.1. Ma trận kiểm thử

| Test | Thiết lập | Kết quả mong đợi |
|---|---|---|
| T01 — Baseline | Không chọn slicer | 1.300.000 VND; 6 dòng; 6 đơn. |
| T02 — North | Region = North | 600.000 VND; 3 dòng. |
| T03 — South | Region = South | 700.000 VND; 3 dòng. |
| T04 — North detail | North, Keyboard × 01/01 | 200.000 VND; 1 dòng. |
| T05 — North detail | North, Keyboard × 02/01 | 100.000 VND; 1 dòng. |
| T06 — North no data | North, Monitor × 02/01 | BLANK cho Sales Amount; 0 cho Sales Amount Zero; 0 dòng fact. |
| T07 — North subtotal | North, Total Keyboard | 300.000 VND. |
| T08 — North subtotal | North, Total cột 01/01 | 500.000 VND. |
| T09 — North grand total | North, Grand total | 600.000 VND. |
| T10 — South grand total | South, Grand total | 700.000 VND. |
| T11 — Region multi-select | North + South | 1.300.000 VND. |
| T12 — Average | North, Grand total Average Unit Price | 150.000 VND/đơn vị, không phải trung bình cộng đơn giản của các ô. |
| T13 — Override | Slicer Category = Electronics, card Sales Accessories Override | 400.000 VND. |
| T14 — Keep filters | Slicer Category = Electronics, card Sales Accessories Intersect | BLANK do giao hai category rỗng. |
| T15 — Remove product | Region = North, Sales All Products ở grand total | 600.000 VND. |

### 14.2. Bài tập

Dùng đúng bốn bảng DimProduct, DimCustomer, DimDate và FactSales ở mục 3. Matrix đặt ProductName ở Rows, Date ở Columns, [Sales Amount] ở Values; slicer đặt DimCustomer[Region].

**Yêu cầu:**

1. Liệt kê các bộ lọc của ô Keyboard × 02/01 khi slicer chọn North.
2. Tìm dòng FactSales còn lại trong ô đó và tính doanh thu.
3. Tính total hàng Keyboard, total cột 01/01 và grand total khi chọn North.
4. Giải thích vì sao Monitor × 02/01 trả BLANK khi chọn North nhưng trả 300.000 khi chọn South.
5. Phân biệt filter context của ô chi tiết với row context.
6. Viết measure nhận diện cấp Matrix bằng ISINSCOPE.
7. Giải thích SELECTEDVALUE có thể trả giá trị duy nhất dù slicer không chọn cột đó.
8. Phân biệt CALCULATE với KEEPFILTERS khi Category slicer đang chọn Electronics.
9. Vì sao grand total của Average Unit Price là 150.000 VND chứ không phải 166.667 VND?
10. Nêu các bước kiểm tra nếu slicer Region đổi card nhưng không đổi Matrix.

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | Region = North; Product = Keyboard; Date = 2026-01-02. |
| 2 | Dòng S005 (C01, P01, 20260102), SalesAmount **100.000 VND**. |
| 3 | Keyboard total **300.000 VND**; total cột 01/01 **500.000 VND**; grand total **600.000 VND**. |
| 4 | Không có dòng fact thỏa đồng thời North + Monitor + 02/01; South có S004 với doanh thu **300.000 VND**. |
| 5 | Ô Matrix tạo filter context từ slicer và các header; row context thường xuất hiện trong calculated column hoặc iterator, không phải chỉ vì Matrix có một hàng hiển thị. |
| 6 | Dùng SWITCH(TRUE()) kết hợp ISINSCOPE(ProductName) và ISINSCOPE(Date) để phân biệt ô chi tiết, total theo sản phẩm, total theo ngày và grand total. |
| 7 | Giá trị có thể duy nhất do row/column header hoặc filter khác; SELECTEDVALUE xét toàn bộ filter context, không chỉ slicer. |
| 8 | CALCULATE thay bộ lọc hiện có trên cùng cột Category bằng Accessories; KEEPFILTERS giao Accessories với Electronics nên rỗng. |
| 9 | North có doanh thu 600.000 và tổng Qty = 4; average = 600.000 / 4 = **150.000 VND/đơn vị**. 166.667 là trung bình không trọng số của ba ô có dữ liệu. |
| 10 | Kiểm tra Edit interactions, trường slicer và Matrix, quan hệ Active/đúng khóa/hướng lọc, measure có xóa filter không, visual filters và bookmark. |

## 15. Checklist và ghi nhớ

- [ ] Đã xác định đúng Rows, Columns, slicer và các filter cấp report/page/visual.
- [ ] Đã xác định filter context của ô chi tiết, subtotal và grand total.
- [ ] Đã kiểm tra quan hệ dimension-to-fact và khóa ngoại.
- [ ] Đã đối soát dòng fact thực sự còn lại trong từng ô.
- [ ] Đã phân biệt BLANK với 0 và quyết định có dùng COALESCE hay không.
- [ ] Đã dùng SELECTEDVALUE, VALUES, HASONEVALUE hoặc ISINSCOPE đúng câu hỏi.
- [ ] Đã kiểm tra CALCULATE, KEEPFILTERS, REMOVEFILTERS và các hàm thay đổi filter context.
- [ ] Đã kiểm tra Edit interactions và Show items with no data.
- [ ] Đã xác nhận grand total được tính lại theo ngữ cảnh tổng, nhất là với average và distinct count.

Một ô Matrix được tính trong filter context hình thành từ slicer, filter cấp báo cáo/trang/visual và các giá trị ở hàng/cột hiện tại. Các bộ lọc từ dimension gặp nhau tại bảng fact; measure được tính trên những dòng còn lại. Subtotal và grand total bỏ một số bộ lọc hàng/cột nhưng vẫn giữ slicer và filter cấp cao hơn, rồi đánh giá measure lại trong ngữ cảnh mới. Hãy đọc đúng ngữ cảnh trước khi sửa DAX: dùng SELECTEDVALUE/VALUES để xem giá trị, ISINSCOPE để nhận diện cấp visual, CALCULATE/KEEPFILTERS/REMOVEFILTERS để kiểm soát thay đổi ngữ cảnh, và đối soát với các dòng fact để xác nhận kết quả.
