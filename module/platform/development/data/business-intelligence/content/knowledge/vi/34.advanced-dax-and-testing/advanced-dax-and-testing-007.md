# Dựng bảng ca thử gồm khóa thiếu, ngày trống, tổng phụ và nhiều bộ lọc

> **Chương:** DAX nâng cao và kiểm thử  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Một measure DAX có thể trả về con số trông hợp lý nhưng vẫn sai vì dữ liệu nguồn chứa khóa thiếu, ngày trống hoặc dòng tổng phụ được nhập chung với giao dịch. Khi người xem đồng thời lọc khu vực, trạng thái, sản phẩm và thời gian, lỗi có thể chỉ xuất hiện trong một ngữ cảnh cụ thể.

Để kiểm tra có hệ thống, hãy dựng một **bảng ca thử có chủ đích**: một số dòng hợp lệ, một dòng thiếu OrderID, một dòng thiếu OrderDate và các dòng tổng phụ theo khu vực. Sau đó viết measure có quy tắc rõ ràng, tạo ca thử với kết quả kỳ vọng, chạy measure trong nhiều filter context và so sánh kết quả thực tế với kết quả chuẩn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Tạo bảng dữ liệu kiểm thử bằng DATATABLE.
2. Phân biệt dòng chi tiết với dòng tổng phụ trong cùng một nguồn.
3. Phát hiện OrderID thiếu và OrderDate trống mà không đếm nhầm dòng tổng phụ.
4. Viết measure loại dòng tổng phụ khỏi doanh thu và số dòng giao dịch.
5. Tạo measure chỉ tính các dòng có khóa và ngày hợp lệ.
6. Dùng CALCULATE với nhiều điều kiện lọc đồng thời.
7. Phân biệt hành vi ghi đè bộ lọc với KEEPFILTERS.
8. Kiểm tra kết quả ở nhiều tổ hợp Region, Status, Product và OrderDate.
9. Dùng truy vấn DAX để tạo bảng kết quả PASS/FAIL.
10. Tách dữ liệu thử nghiệm khỏi mô hình production và lưu dấu vết kiểm thử.

## 2. Xác định những lỗi cần đưa vào ca thử

Bài này kiểm tra bốn nhóm tình huống:

| Nhóm | Dữ liệu thử | Rủi ro nếu không kiểm tra |
|---|---|---|
| Khóa thiếu | Dòng DETAIL có OrderID = BLANK | Không truy vết được đơn hàng; DISTINCTCOUNT có thể tính BLANK như một giá trị |
| Ngày trống | Dòng DETAIL có OrderDate = BLANK | Giao dịch không vào được kỳ thời gian và có thể mất khỏi phân tích |
| Dòng tổng phụ | Dòng SUBTOTAL chứa tổng theo Region | SUM toàn bảng cộng cả giao dịch và tổng phụ, làm doanh thu bị nhân đôi |
| Nhiều bộ lọc | Region + Status + Product + khoảng ngày | Measure có thể đúng ở tổng nhưng sai khi nhiều bộ lọc cùng tác động |

Điều quan trọng là tạo các lỗi này có chủ đích và biết trước kết quả mong đợi. Khi đó ta có thể phân biệt lỗi công thức, lỗi dữ liệu và khác biệt do filter context.

## 3. Tạo bảng TestSales bằng DATATABLE

Trong Power BI Desktop, chọn Modeling → New table và nhập:

~~~dax
TestSales =
DATATABLE (
    "RowID", INTEGER,
    "OrderID", STRING,
    "OrderDate", DATETIME,
    "Region", STRING,
    "Product", STRING,
    "Status", STRING,
    "RowType", STRING,
    "NetAmount", INTEGER,
    {
        { 1, "D-001", DATE ( 2026, 1, 5 ), "North", "Laptop", "COMPLETED", "DETAIL", 100 },
        { 2, "D-001", DATE ( 2026, 1, 5 ), "North", "Mouse", "COMPLETED", "DETAIL", 20 },
        { 3, "D-002", DATE ( 2026, 1, 6 ), "North", "Laptop", "COMPLETED", "DETAIL", 80 },
        { 4, "D-003", DATE ( 2026, 1, 7 ), "South", "Laptop", "PENDING", "DETAIL", 50 },
        { 5, BLANK (), DATE ( 2026, 1, 8 ), "North", "Mouse", "COMPLETED", "DETAIL", 30 },
        { 6, "D-004", BLANK (), "North", "Laptop", "COMPLETED", "DETAIL", 40 },
        { 7, "D-005", DATE ( 2026, 1, 9 ), "South", "Mouse", "COMPLETED", "DETAIL", 60 },
        { 8, BLANK (), BLANK (), "North", BLANK (), BLANK (), "SUBTOTAL", 270 },
        { 9, BLANK (), BLANK (), "South", BLANK (), BLANK (), "SUBTOTAL", 110 }
    }
)
~~~

DATATABLE cho phép khai báo kiểu dữ liệu từng cột và một tập giá trị cố định. Trong ví dụ, BLANK() được dùng có chủ đích để tạo khóa thiếu, ngày trống và các ô không áp dụng trên dòng tổng phụ.

Đơn vị NetAmount trong bảng thử là **nghìn VND**. Ví dụ 100 tương ứng 100.000 VND. Giữ cùng đơn vị trong mọi phép tính để dễ đối soát.

### 3.1. Grain và ý nghĩa từng dòng

- DETAIL: một dòng cho một dòng hàng của đơn.
- SUBTOTAL: một dòng tổng phụ được chèn vào nguồn theo Region.
- D-001 có hai dòng chi tiết, vì vậy OrderID có thể lặp lại hợp lệ.
- RowID là khóa riêng của từng dòng thử, không thay thế OrderID.

Trong hệ thống thực tế, bảng fact nên chứa dòng giao dịch ở một grain thống nhất. Dòng tổng phụ thường cần được loại ở Power Query trước khi load vào model. Bài học giữ chúng trong TestSales để kiểm tra xem measure có bảo vệ được phép tổng hợp hay không.

## 4. Đối soát thủ công trước khi viết measure

Tách riêng bảy dòng DETAIL:

| RowID | OrderID | OrderDate | Region | Product | Status | NetAmount |
|---:|---|---|---|---|---|---:|
| 1 | D-001 | 2026-01-05 | North | Laptop | COMPLETED | 100 |
| 2 | D-001 | 2026-01-05 | North | Mouse | COMPLETED | 20 |
| 3 | D-002 | 2026-01-06 | North | Laptop | COMPLETED | 80 |
| 4 | D-003 | 2026-01-07 | South | Laptop | PENDING | 50 |
| 5 | BLANK | 2026-01-08 | North | Mouse | COMPLETED | 30 |
| 6 | D-004 | BLANK | North | Laptop | COMPLETED | 40 |
| 7 | D-005 | 2026-01-09 | South | Mouse | COMPLETED | 60 |

Hai dòng SUBTOTAL:

| RowID | Region | RowType | NetAmount |
|---:|---|---|---:|
| 8 | North | SUBTOTAL | 270 |
| 9 | South | SUBTOTAL | 110 |

Kết quả chuẩn:

- Tổng số dòng trong bảng: **9**.
- Số dòng DETAIL: **7**.
- Số dòng SUBTOTAL: **2**.
- Tổng NetAmount của DETAIL: **380**.
- Tổng các dòng SUBTOTAL: **380** (North 270 + South 110).
- SUM toàn bảng nếu không lọc RowType: **760**, bị cộng trùng phần tổng phụ.
- Dòng DETAIL thiếu OrderID: **1**.
- Dòng DETAIL thiếu OrderDate: **1**.
- Dòng DETAIL có cả OrderID và OrderDate hợp lệ: **5**, tổng tiền **310**.

Hai dòng lỗi khóa và ngày là hai giao dịch khác nhau trong dữ liệu mẫu. Trong dữ liệu thật, một dòng có thể đồng thời thiếu cả khóa và ngày; khi đó phải đếm số dòng lỗi kết hợp theo từng dòng, không cộng hai số đếm riêng rồi giả định chúng luôn là hai dòng khác nhau.

## 5. Tạo measure tổng tiền có kiểm soát

Tạo measure tổng thô để thấy ảnh hưởng của subtotal:

~~~dax
Raw Amount =
SUM ( TestSales[NetAmount] )
~~~

Raw Amount = **760** vì measure cộng cả bảy dòng DETAIL lẫn hai dòng SUBTOTAL.

Measure doanh thu chỉ tính dòng chi tiết:

~~~dax
Detail Sales Amount =
CALCULATE (
    SUM ( TestSales[NetAmount] ),
    TestSales[RowType] = "DETAIL"
)
~~~

Detail Sales Amount = **380**. Điều kiện RowType loại các dòng tổng phụ ra khỏi phép cộng.

Đếm dòng chi tiết:

~~~dax
Detail Rows =
CALCULATE (
    COUNTROWS ( TestSales ),
    TestSales[RowType] = "DETAIL"
)
~~~

Detail Rows = **7**.

Đếm dòng tổng phụ:

~~~dax
Subtotal Rows =
CALCULATE (
    COUNTROWS ( TestSales ),
    TestSales[RowType] = "SUBTOTAL"
)
~~~

Subtotal Rows = **2**.

### 5.1. Vì sao không nên chỉ SUM toàn bảng?

Nếu dữ liệu nguồn đã chứa dòng tổng phụ theo Region, SUM(TestSales[NetAmount]) cộng:

\[
380\ \text{(DETAIL)} + 380\ \text{(SUBTOTAL)} = 760
\]

Đây không phải doanh thu thật. Một measure trong production nên dựa trên bảng fact đã loại subtotal ở Power Query. Điều kiện RowType trong bài là một lớp phòng vệ và một ca thử để phát hiện lỗi mô hình.

## 6. Đếm khóa thiếu và ngày trống

Các phép đếm cần giới hạn ở dòng DETAIL để không đếm BLANK trên dòng SUBTOTAL như lỗi giao dịch.

Đếm dòng chi tiết thiếu OrderID:

~~~dax
Detail Rows Missing Order ID =
CALCULATE (
    COUNTROWS ( TestSales ),
    TestSales[RowType] = "DETAIL",
    ISBLANK ( TestSales[OrderID] )
)
~~~

Kết quả = **1**.

Đếm dòng chi tiết thiếu OrderDate:

~~~dax
Detail Rows Missing Order Date =
CALCULATE (
    COUNTROWS ( TestSales ),
    TestSales[RowType] = "DETAIL",
    ISBLANK ( TestSales[OrderDate] )
)
~~~

Kết quả = **1**.

Đếm dòng có ít nhất một trong hai lỗi:

~~~dax
Detail Rows Missing Key Or Date =
COUNTROWS (
    FILTER (
        TestSales,
        TestSales[RowType] = "DETAIL"
            && (
                ISBLANK ( TestSales[OrderID] )
                    || ISBLANK ( TestSales[OrderDate] )
            )
    )
)
~~~

Kết quả = **2**. FILTER kiểm tra từng dòng DETAIL; toán tử OR đảm bảo một dòng thiếu cả hai trường vẫn chỉ được đếm một lần.

### 6.1. Phân biệt BLANK với chuỗi rỗng

Trong TestSales, giá trị thiếu được tạo bằng BLANK(). Dữ liệu thực tế có thể chứa chuỗi rỗng hoặc chuỗi chỉ gồm dấu cách như `   `. Hãy chuẩn hóa khóa trong Power Query bằng Trim/Clean và chuyển chuỗi rỗng thành null trước khi load. ISBLANK kiểm tra giá trị BLANK; không nên giả định mọi chuỗi ký tự trông trống đều đã được chuẩn hóa thành BLANK.

## 7. Tạo measure chỉ tính dòng có khóa và ngày hợp lệ

Doanh thu chi tiết 380 bao gồm cả hai dòng lỗi: 30 của dòng thiếu OrderID và 40 của dòng thiếu OrderDate. Để kiểm tra riêng phần có thể truy vết và gắn vào kỳ thời gian, tạo measure:

~~~dax
Valid Detail Sales Amount =
CALCULATE (
    [Detail Sales Amount],
    KEEPFILTERS (
        NOT ISBLANK ( TestSales[OrderID] )
    ),
    KEEPFILTERS (
        NOT ISBLANK ( TestSales[OrderDate] )
    )
)
~~~

Measure giữ lại các bộ lọc hiện có, đồng thời chỉ lấy dòng có OrderID và OrderDate. Kết quả:

- Valid Detail Sales Amount = **310**.
- Valid Detail Rows = **5**.

Measure đếm dòng hợp lệ:

~~~dax
Valid Detail Rows =
CALCULATE (
    [Detail Rows],
    KEEPFILTERS (
        NOT ISBLANK ( TestSales[OrderID] )
    ),
    KEEPFILTERS (
        NOT ISBLANK ( TestSales[OrderDate] )
    )
)
~~~

Đây là measure kiểm soát chất lượng cho ví dụ, không phải quyết định kế toán rằng hai dòng lỗi không có doanh thu. Nếu nghiệp vụ vẫn ghi nhận giá trị của giao dịch thiếu mã nhưng chưa cho phép phân bổ theo ngày, hãy giữ riêng doanh thu DETAIL, doanh thu có thể phân tích theo thời gian và giá trị chờ xử lý. Chủ sở hữu dữ liệu phải quyết định cách ghi nhận.

## 8. Đếm OrderID và hiểu tác động của BLANK

Trong bảy dòng DETAIL, các mã đơn không trống là D-001, D-002, D-003, D-004 và D-005. D-001 xuất hiện hai lần nhưng vẫn chỉ là một đơn. Có thêm một giá trị OrderID BLANK.

Measure đếm OrderID duy nhất, bỏ BLANK:

~~~dax
Detail Order Count =
CALCULATE (
    DISTINCTCOUNTNOBLANK ( TestSales[OrderID] ),
    TestSales[RowType] = "DETAIL"
)
~~~

Kết quả = **5**.

Nếu dùng DISTINCTCOUNT thay cho DISTINCTCOUNTNOBLANK, BLANK được tính như một giá trị riêng; kết quả sẽ là **6**. Đây là lý do cần kiểm tra khóa thiếu riêng thay vì chỉ nhìn số distinct.

Đếm đơn có cả khóa và ngày hợp lệ:

~~~dax
Valid Order Count =
CALCULATE (
    DISTINCTCOUNTNOBLANK ( TestSales[OrderID] ),
    TestSales[RowType] = "DETAIL",
    KEEPFILTERS (
        NOT ISBLANK ( TestSales[OrderDate] )
    )
)
~~~

Kết quả = **4**: D-001, D-002, D-003 và D-005. D-004 có OrderID nhưng ngày trống nên bị loại khỏi phép đếm hợp lệ này.

## 9. Kiểm tra nhiều bộ lọc cùng lúc bằng CALCULATE

Một KPI thường phải thỏa nhiều điều kiện đồng thời. Ví dụ cần doanh thu của Laptop đã COMPLETED tại North trong tháng 01/2026:

~~~dax
North Completed Laptop January Sales =
CALCULATE (
    [Valid Detail Sales Amount],
    TestSales[Region] = "North",
    TestSales[Status] = "COMPLETED",
    TestSales[Product] = "Laptop",
    TestSales[OrderDate] >= DATE ( 2026, 1, 1 )
        && TestSales[OrderDate] <= DATE ( 2026, 1, 31 )
)
~~~

Kết quả = **180**:

- RowID 1: Laptop, COMPLETED, North, 05/01 = 100.
- RowID 3: Laptop, COMPLETED, North, 06/01 = 80.
- RowID 6 có OrderDate trống nên không đạt điều kiện ngày và cũng bị loại bởi measure hợp lệ.
- Dòng SUBTOTAL không được tính vì [Valid Detail Sales Amount] đã lọc RowType = DETAIL.

Đếm số dòng thỏa cùng bộ lọc:

~~~dax
North Completed Laptop January Rows =
CALCULATE (
    [Valid Detail Rows],
    TestSales[Region] = "North",
    TestSales[Status] = "COMPLETED",
    TestSales[Product] = "Laptop",
    TestSales[OrderDate] >= DATE ( 2026, 1, 1 )
        && TestSales[OrderDate] <= DATE ( 2026, 1, 31 )
)
~~~

Kết quả = **2 dòng**. Nếu đếm OrderID duy nhất trong cùng ngữ cảnh, kết quả cũng là **2 đơn**: D-001 và D-002.

Các điều kiện trên các cột khác nhau được áp dụng đồng thời. Có thể đọc biểu thức như một phép AND: Region phải là North, Status phải là COMPLETED, Product phải là Laptop và OrderDate phải nằm trong tháng 1.

## 10. Kiểm tra ghi đè bộ lọc và KEEPFILTERS

CALCULATE mặc định thay thế bộ lọc đang có trên cột được dùng trong filter argument. Ví dụ người xem chọn Product = Mouse trên slicer, nhưng measure sau yêu cầu Product = Laptop:

~~~dax
Laptop Sales Override Product =
CALCULATE (
    [Valid Detail Sales Amount],
    TestSales[Product] = "Laptop"
)
~~~

Điều kiện Product = Laptop thay thế lựa chọn Product = Mouse hiện có. Trong ngữ cảnh North và COMPLETED, measure trả **180**.

Nếu muốn điều kiện Laptop giao với lựa chọn hiện tại, dùng KEEPFILTERS:

~~~dax
Laptop Sales Keep Product Selection =
CALCULATE (
    [Valid Detail Sales Amount],
    KEEPFILTERS (
        TestSales[Product] = "Laptop"
    )
)
~~~

Khi slicer đang chọn Mouse, giao giữa Mouse và Laptop là tập rỗng; kết quả measure là BLANK. Nếu visual cần hiển thị 0:

~~~dax
Laptop Sales Keep Product Selection Display =
COALESCE (
    [Laptop Sales Keep Product Selection],
    0
)
~~~

Hãy xác định measure cần **ghi đè** hay **giao với lựa chọn người xem**. Không thêm KEEPFILTERS cho mọi điều kiện một cách máy móc.

## 11. Kiểm tra một bộ lọc ngày và nhiều bộ lọc chéo

Nếu model production có DimDate, DimRegion và DimProduct, nên dùng thuộc tính từ dimension trong slicer và relationship một-nhiều tới fact. TestSales dùng cột OrderDate trực tiếp để minh họa điều kiện ngày mà không cần dựng thêm bảng dimension.

Một ca thử nhiều bộ lọc nên ghi rõ:

| Bộ lọc | Giá trị |
|---|---|
| Region | North |
| Status | COMPLETED |
| Product | Laptop |
| OrderDate | 01/01/2026 đến 31/01/2026 |
| RowType | DETAIL, được measure nền áp dụng |
| OrderID | Không BLANK, được measure hợp lệ áp dụng |
| OrderDate | Không BLANK, được measure hợp lệ áp dụng |

Kết quả chuẩn là **180** và **2 dòng**. Khi thay Region = South, không có dòng Laptop COMPLETED trong dữ liệu mẫu; kết quả doanh thu là BLANK (hoặc 0 nếu dùng COALESCE). Khi thay Status = PENDING và giữ North + Laptop, cũng không có dòng phù hợp.

## 12. Dựng bảng kết quả test PASS/FAIL

Sau khi tạo các measure trong model, mở DAX Query View hoặc DAX Studio và chạy:

~~~dax
EVALUATE
UNION (
    ROW (
        "Test", "Raw Amount includes subtotal",
        "Expected", 760,
        "Actual", [Raw Amount],
        "Result", IF ( [Raw Amount] = 760, "PASS", "FAIL" )
    ),
    ROW (
        "Test", "Detail rows",
        "Expected", 7,
        "Actual", [Detail Rows],
        "Result", IF ( [Detail Rows] = 7, "PASS", "FAIL" )
    ),
    ROW (
        "Test", "Subtotal rows",
        "Expected", 2,
        "Actual", [Subtotal Rows],
        "Result", IF ( [Subtotal Rows] = 2, "PASS", "FAIL" )
    ),
    ROW (
        "Test", "Missing OrderID",
        "Expected", 1,
        "Actual", [Detail Rows Missing Order ID],
        "Result", IF ( [Detail Rows Missing Order ID] = 1, "PASS", "FAIL" )
    ),
    ROW (
        "Test", "Missing OrderDate",
        "Expected", 1,
        "Actual", [Detail Rows Missing Order Date],
        "Result", IF ( [Detail Rows Missing Order Date] = 1, "PASS", "FAIL" )
    ),
    ROW (
        "Test", "Valid detail amount",
        "Expected", 310,
        "Actual", [Valid Detail Sales Amount],
        "Result", IF ( [Valid Detail Sales Amount] = 310, "PASS", "FAIL" )
    ),
    ROW (
        "Test", "Multiple filters",
        "Expected", 180,
        "Actual",
            CALCULATE (
                [Valid Detail Sales Amount],
                TestSales[Region] = "North",
                TestSales[Status] = "COMPLETED",
                TestSales[Product] = "Laptop",
                TestSales[OrderDate] >= DATE ( 2026, 1, 1 )
                    && TestSales[OrderDate] <= DATE ( 2026, 1, 31 )
            ),
        "Result",
            IF (
                CALCULATE (
                    [Valid Detail Sales Amount],
                    TestSales[Region] = "North",
                    TestSales[Status] = "COMPLETED",
                    TestSales[Product] = "Laptop",
                    TestSales[OrderDate] >= DATE ( 2026, 1, 1 )
                        && TestSales[OrderDate] <= DATE ( 2026, 1, 31 )
                ) = 180,
                "PASS",
                "FAIL"
            )
    )
)
~~~

Kết quả là bảng có bảy ca thử. Tất cả phải trả về PASS. DAX Query View/DAX Studio chạy truy vấn kiểm thử trên model hiện tại; nó không tự tạo measure hoặc lưu bảng kết quả thành một phần của model.

## 13. Bố trí visual để thử tương tác

Tạo một trang kiểm thử riêng:

1. Card: Raw Amount, Detail Sales Amount, Valid Detail Sales Amount.
2. Card: Detail Rows, Subtotal Rows, Missing Order ID, Missing Order Date.
3. Slicer: Region, Status, Product.
4. Slicer hoặc filter: OrderDate.
5. Table: RowID, OrderID, OrderDate, Region, Product, Status, RowType, NetAmount.
6. Matrix: Region ở Rows, Product ở Columns, Detail Sales Amount ở Values.

Thử lần lượt:

- Không chọn bộ lọc: Detail Sales Amount = 380.
- Chọn Region = North: Detail Sales Amount = 270.
- Chọn Region = South: Detail Sales Amount = 110.
- Chọn Region = North, Status = COMPLETED, Product = Laptop, ngày trong tháng 1: Valid Detail Sales Amount = 180.
- Chọn Product = Mouse rồi đặt measure override Laptop: kết quả theo Laptop vẫn là 180 trong ngữ cảnh North + COMPLETED.
- Chọn Product = Mouse rồi dùng measure KEEPFILTERS Laptop: kết quả BLANK vì không có giao nhau.

Kiểm tra cả tổng và từng dòng. Một measure có thể đúng ở Grand Total nhưng sai ở từng nhóm nếu công thức xóa hoặc ghi đè filter context ngoài ý muốn.

## 14. Dùng bảng lỗi và bảng giao dịch sạch trong vận hành

Trong môi trường production, không nên giữ subtotal và giao dịch lỗi lẫn trong cùng bảng fact mà không có phân loại. Có thể tổ chức:

- **FactSales:** chỉ chứa dòng giao dịch đúng grain, đã loại dòng tổng phụ.
- **DataQualityIssues:** lưu dòng thiếu khóa, ngày trống hoặc giá trị không hợp lệ để điều tra.
- **SourceAudit:** lưu tên file, batch, thời điểm nạp và số dòng trước/sau.

Measure trên fact production có thể đơn giản hơn vì quy tắc chất lượng đã được thực hiện ở bước nạp. TestSales vẫn hữu ích như một fixture nhỏ để kiểm tra measure có phản ứng đúng khi dữ liệu xấu xuất hiện.

Không tự động loại giao dịch thiếu khóa/ngày khỏi báo cáo tài chính nếu chưa có quy tắc được chủ sở hữu nghiệp vụ phê duyệt. Giữ số tiền trong bảng đối soát và hiển thị riêng giá trị đang chờ xử lý.

## 15. Lỗi thường gặp khi viết ca thử DAX

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Doanh thu gấp đôi | SUM cộng cả DETAIL và SUBTOTAL | Lọc RowType = DETAIL hoặc loại subtotal ở Power Query |
| Số đơn lớn hơn dự kiến | Dùng COUNTROWS thay cho distinct count | Dùng DISTINCTCOUNTNOBLANK trên OrderID |
| Đếm thiếu hoặc thừa một đơn | DISTINCTCOUNT tính BLANK như một giá trị | Đếm khóa thiếu riêng và dùng DISTINCTCOUNTNOBLANK nếu đúng nghiệp vụ |
| Dòng subtotal bị tính là lỗi thiếu khóa | Đếm BLANK trên toàn bảng mà không lọc RowType | Giới hạn kiểm tra ở DETAIL |
| Giao dịch không vào tháng nào | OrderDate trống hoặc timestamp không khớp Date dimension | Chuẩn hóa ngày và đưa dòng lỗi vào bảng kiểm tra |
| Measure trả số khác khi thêm slicer | Filter context thay đổi | Ghi rõ từng filter và kiểm tra từng tổ hợp |
| CALCULATE bỏ qua lựa chọn slicer | Filter argument ghi đè cột đang lọc | Dùng KEEPFILTERS nếu cần giao hai bộ lọc |
| CALCULATE trả BLANK thay vì 0 | Không có dòng phù hợp | Dùng COALESCE khi yêu cầu hiển thị số 0 |
| Test PASS nhưng báo cáo sai | Chỉ kiểm tra tổng, không kiểm tra nhóm và nhiều bộ lọc | Thêm ca thử theo Region, Product, Status và Date |
| Test dùng dữ liệu khác production | Fixture không phản ánh grain thực tế | Ghi rõ grain, quy tắc và snapshot nguồn của ca thử |

## 16. Tiêu chí chấp nhận có thể kiểm thử

Dùng TestSales ở mục 3 và các measure ở mục 5–10:

| Mã | Tình huống | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Đếm toàn bộ dòng TestSales | 9 dòng |
| **AC-02** | Đếm dòng DETAIL | 7 dòng |
| **AC-03** | Đếm dòng SUBTOTAL | 2 dòng |
| **AC-04** | SUM toàn bộ NetAmount | 760 nghìn VND |
| **AC-05** | Detail Sales Amount | 380 nghìn VND |
| **AC-06** | Tổng hai dòng SUBTOTAL | 380 nghìn VND |
| **AC-07** | Dòng DETAIL thiếu OrderID | 1 |
| **AC-08** | Dòng DETAIL thiếu OrderDate | 1 |
| **AC-09** | Dòng DETAIL thiếu khóa hoặc ngày | 2 |
| **AC-10** | Dòng DETAIL có khóa và ngày hợp lệ | 5 |
| **AC-11** | Valid Detail Sales Amount | 310 nghìn VND |
| **AC-12** | DISTINCTCOUNTNOBLANK(OrderID) trên DETAIL | 5 đơn |
| **AC-13** | DISTINCTCOUNT(OrderID) trên DETAIL | 6 giá trị, gồm BLANK |
| **AC-14** | Valid Order Count | 4 đơn |
| **AC-15** | North + COMPLETED + Laptop + tháng 1 | 180 nghìn VND, 2 dòng |
| **AC-16** | Slicer Product = Mouse, measure override Laptop | 180 nghìn VND trong ngữ cảnh North + COMPLETED |
| **AC-17** | Slicer Product = Mouse, measure KEEPFILTERS Laptop | BLANK do giao hai tập rỗng |
| **AC-18** | Region = North, Detail Sales Amount | 270 nghìn VND |
| **AC-19** | Region = South, Detail Sales Amount | 110 nghìn VND |
| **AC-20** | Chạy bảng test PASS/FAIL | Cả bảy ca trong truy vấn đều PASS |

Với mỗi ca thử, ghi tên measure, filter context, giá trị kỳ vọng, giá trị thực tế, trạng thái PASS/FAIL và ghi chú nguyên nhân nếu FAIL. Không thay đổi dữ liệu thử để ép kết quả PASS; sửa measure hoặc quy tắc dữ liệu rồi chạy lại cùng một fixture.

## 17. Checklist trước khi phát hành measure đã kiểm thử

- [ ] Bảng ca thử ghi rõ grain của từng dòng?
- [ ] Có ít nhất một khóa thiếu và một ngày trống?
- [ ] Có dòng subtotal để xác nhận measure không cộng trùng?
- [ ] Đã phân biệt RowType DETAIL và SUBTOTAL?
- [ ] Đã kiểm tra khóa thiếu và ngày trống chỉ trên dòng DETAIL?
- [ ] Đã so sánh tổng thô với tổng sau khi loại subtotal?
- [ ] Đã xác định chính sách cho giao dịch thiếu khóa/ngày?
- [ ] Đã kiểm tra CALCULATE với nhiều cột lọc cùng lúc?
- [ ] Đã kiểm tra filter argument ghi đè lựa chọn slicer?
- [ ] Đã kiểm tra KEEPFILTERS khi cần giao với lựa chọn slicer?
- [ ] Đã kiểm tra cả Card, Table, Matrix và Grand Total?
- [ ] Đã chạy truy vấn DAX PASS/FAIL với cùng fixture?
- [ ] Đã lưu kết quả kiểm thử và phiên bản measure?
- [ ] Đã tách fixture kiểm thử khỏi FactSales production?
- [ ] Đã có bảng lưu các dòng lỗi để điều tra và xử lý?

**Ghi nhớ:** Một bộ ca thử tốt phải chứa dữ liệu hợp lệ lẫn dữ liệu lỗi có chủ đích. Hãy tách DETAIL khỏi SUBTOTAL, đo riêng khóa thiếu và ngày trống, viết measure có quy tắc rõ ràng, rồi chạy cùng một bộ điều kiện Region + Status + Product + Date. Kiểm tra cả cách CALCULATE ghi đè filter và cách KEEPFILTERS lấy giao; chỉ phát hành measure khi các ca thử đều khớp kết quả kỳ vọng.

**Tài liệu tham khảo chính thức:**

- [DATATABLE — Microsoft Learn](https://learn.microsoft.com/en-us/dax/datatable-function-dax)
- [CALCULATE — Microsoft Learn](https://learn.microsoft.com/en-us/dax/calculate-function-dax)
- [KEEPFILTERS — Microsoft Learn](https://learn.microsoft.com/en-us/dax/keepfilters-function-dax)
- [COUNTROWS — Microsoft Learn](https://learn.microsoft.com/en-us/dax/countrows-function-dax)
- [DISTINCTCOUNTNOBLANK — Microsoft Learn](https://learn.microsoft.com/en-us/dax/distinctcountnoblank-function-dax)
- [ISBLANK — Microsoft Learn](https://learn.microsoft.com/en-us/dax/isblank-function-dax)
- [FILTER — Microsoft Learn](https://learn.microsoft.com/en-us/dax/filter-function-dax)
- [DAX Query View — Microsoft Learn](https://learn.microsoft.com/en-us/power-bi/transform-model/dax-query-view)
- [Avoid using FILTER as a filter argument — Microsoft Learn](https://learn.microsoft.com/en-us/dax/best-practices/dax-avoid-avoid-filter-as-filter-argument)
