# Tách bước tính bằng VAR và RETURN rồi kiểm tra kết quả trung gian

## Mục tiêu bài học

Một measure DAX thường phải thực hiện nhiều bước: lấy doanh số, trừ giảm giá, tính số đơn, so sánh với kỳ trước hoặc chia cho tổng để ra tỷ lệ. Nếu viết toàn bộ biểu thức trong một dòng dài, người đọc khó biết từng thành phần được tính ở đâu và khó xác định bước nào làm kết quả sai.

DAX cung cấp hai từ khóa **VAR** và **RETURN** để đặt tên cho các biểu thức trung gian. Bạn có thể tách một phép tính thành các phần nhỏ, kiểm tra từng phần rồi trả về kết quả cuối cùng. Đây là kỹ thuật quan trọng để viết measure dễ đọc, dễ bảo trì và dễ gỡ lỗi.

Bài học này hướng dẫn cách **tách bước tính bằng VAR và RETURN rồi kiểm tra kết quả trung gian** trong Power BI.

Sau bài học, bạn có thể:

- Hiểu cấu trúc VAR ... RETURN trong measure DAX.
- Đặt tên và sắp xếp biến theo thứ tự phụ thuộc.
- Phân biệt biến vô hướng (scalar) và biến bảng (table).
- Hiểu biến được đánh giá trong filter context tại nơi khai báo.
- Tách một measure nhiều bước thành các biến có tên rõ ràng.
- Kiểm tra từng giá trị trung gian bằng cách thay biểu thức RETURN hoặc tạo debug measure.
- Dùng VAR trong CALCULATE mà không mắc lỗi giữ lại giá trị của filter context cũ.
- Phân biệt VAR trong measure với VAR trong calculated column.
- Đối soát kết quả DAX với dữ liệu nguồn và kiểm tra theo từng chiều phân tích.

Bài thuộc chương **DAX cơ bản** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Dữ liệu minh họa:** Bảng Sales có 6 dòng, mỗi dòng là một mặt hàng trong đơn hàng. Tất cả giá trị tiền là VND. GrossAmount đã bằng Quantity nhân UnitPrice; DiscountAmount được ghi ở cấp dòng. Net Sales được định nghĩa là GrossAmount trừ DiscountAmount. Các số liệu dùng để học DAX, không mặc định là định nghĩa doanh thu kế toán.

## 1. Vì sao cần VAR và RETURN?

Giả sử cần tính Giá trị bán thuần:

\[
Net\ Sales = Gross\ Amount - Discount\ Amount
\]

Có thể viết trực tiếp:

~~~dax
Net Sales =
SUM ( Sales[GrossAmount] )
    - SUM ( Sales[DiscountAmount] )
~~~

Biểu thức ngắn này hợp lệ. Nhưng khi công thức có thêm số đơn, doanh số kỳ trước, tỷ lệ hoặc điều kiện nghiệp vụ, việc lặp lại biểu thức dài sẽ làm measure khó đọc.

VAR cho phép đặt tên cho biểu thức trung gian:

~~~dax
Net Sales =
VAR GrossValue =
    SUM ( Sales[GrossAmount] )
VAR DiscountValue =
    SUM ( Sales[DiscountAmount] )
VAR NetValue =
    GrossValue - DiscountValue
RETURN
    NetValue
~~~

Có thể đọc công thức như một chuỗi bước:

1. Tính tổng giá trị trước giảm giá.
2. Tính tổng giảm giá.
3. Lấy giá trị trước giảm giá trừ giảm giá.
4. Trả về NetValue.

Tên biến giúp người viết và người rà soát hiểu ý nghĩa của từng thành phần mà không phải phân tích lại toàn bộ biểu thức.

### 1.1. VAR không phải là cột dữ liệu mới

Biến khai báo bằng VAR chỉ tồn tại trong biểu thức DAX nơi nó được khai báo. Nó không tạo cột mới trong bảng, không lưu giá trị vĩnh viễn vào mô hình và không xuất hiện trong Fields pane như một measure riêng.

Nếu cần dùng cùng một kết quả ở nhiều measure, hãy tạo measure dùng chung rồi tham chiếu measure đó. Nếu chỉ cần tách các bước trong một measure, VAR là lựa chọn phù hợp.

### 1.2. RETURN xác định kết quả của biểu thức

Một biểu thức có thể có nhiều khai báo VAR nhưng chỉ có một biểu thức kết quả sau RETURN.

~~~dax
Example =
VAR FirstValue = 10
VAR SecondValue = 20
VAR TotalValue = FirstValue + SecondValue
RETURN
    TotalValue
~~~

Kết quả là 30.

RETURN không phải lệnh in ra tất cả các biến. Nếu muốn kiểm tra nhiều biến cùng lúc, dùng một bảng/visual, tạo các debug measure riêng hoặc dùng DAX Query View với ROW.

## 2. Cấu trúc và quy tắc khai báo biến

### 2.1. Cấu trúc cơ bản

~~~dax
Measure Name =
VAR VariableOne = ExpressionOne
VAR VariableTwo = ExpressionTwo
VAR Result = VariableOne + VariableTwo
RETURN
    Result
~~~

Các quy tắc cần nhớ:

- VAR đứng trước biểu thức RETURN.
- Mỗi biến có một tên và một biểu thức gán.
- Có thể khai báo nhiều biến liên tiếp.
- Biến khai báo sau có thể tham chiếu biến đã khai báo trước.
- Biến chỉ có phạm vi trong biểu thức hiện tại.
- RETURN trả về một biểu thức scalar hoặc table tùy loại biểu thức đang tạo.

### 2.2. Đặt tên biến có ý nghĩa

Tên biến nên nói rõ giá trị mà nó đại diện:

| Tên khó hiểu | Tên rõ nghĩa |
|---|---|
| x | GrossSales |
| a | DiscountAmount |
| v1 | PreviousMonthSales |
| tmp | CurrentRegionSales |
| n | OrderCount |

Ví dụ:

~~~dax
Average Order Value =
VAR TotalNetSales = [Net Sales]
VAR NumberOfOrders = [Order Count]
RETURN
    DIVIDE ( TotalNetSales, NumberOfOrders )
~~~

Người đọc biết ngay tử số và mẫu số là gì.

### 2.3. Thứ tự khai báo

Biến phải được khai báo trước khi được tham chiếu trong các khai báo tiếp theo.

Đúng:

~~~dax
Measure Example =
VAR GrossValue = [Gross Sales]
VAR DiscountValue = [Discount Amount]
VAR NetValue = GrossValue - DiscountValue
RETURN
    NetValue
~~~

Không viết NetValue trước khi khai báo GrossValue và DiscountValue.

### 2.4. Biến là giá trị bất biến trong biểu thức

Sau khi được định nghĩa, giá trị của biến không thay đổi ở những dòng sau. Nếu một biến scalar được tính trong filter context hiện tại, việc dùng biến đó bên trong CALCULATE không làm nó được tính lại trong filter context mới.

Đây là một trong những điểm quan trọng nhất khi dùng VAR với CALCULATE. Phần 8 sẽ minh họa lỗi thường gặp này.

## 3. Bộ dữ liệu thực hành

Tạo bảng Sales trong Power BI bằng Enter Data hoặc nạp từ CSV. Bảng có các cột:

| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| OrderID | Text | Mã đơn hàng |
| SaleDate | Date | Ngày bán, hiển thị theo dd/MM/yyyy |
| Product | Text | Sản phẩm |
| Region | Text | Khu vực |
| Quantity | Whole Number | Số lượng |
| UnitPrice | Decimal Number | Đơn giá VND |
| GrossAmount | Decimal Number | Quantity nhân UnitPrice |
| DiscountAmount | Decimal Number | Giảm giá cấp dòng |

Dữ liệu gồm 6 dòng:

| OrderID | SaleDate | Product | Region | Quantity | UnitPrice | GrossAmount | DiscountAmount |
|---|---|---|---|---:|---:|---:|---:|
| O1001 | 05/01/2026 | Keyboard | North | 2 | 100 | 200 | 10 |
| O1001 | 05/01/2026 | Mouse | North | 1 | 200 | 200 | 0 |
| O1002 | 06/01/2026 | Keyboard | South | 3 | 100 | 300 | 15 |
| O1003 | 02/02/2026 | Monitor | North | 1 | 300 | 300 | 30 |
| O1004 | 05/02/2026 | Mouse | South | 2 | 200 | 400 | 20 |
| O1004 | 05/02/2026 | Monitor | South | 1 | 300 | 300 | 0 |

### 3.1. Kiểm tra dữ liệu nguồn trước khi viết measure

- Tổng số dòng: 6.
- Số đơn phân biệt: 4.
- Tổng số lượng: 10.
- Tổng GrossAmount: 1.700 VND theo đơn vị số minh họa.
- Tổng DiscountAmount: 75.
- Tổng Net Sales: 1.625.

Trong ví dụ, đơn vị số được ghi là VND nhưng giá trị nhỏ để phép tính dễ kiểm tra. Trong báo cáo thật, định dạng hiển thị tiền theo đơn vị và số chữ số thập phân đã thống nhất.

Net Sales của từng dòng:

| OrderID | Product | GrossAmount | DiscountAmount | Net Sales |
|---|---|---:|---:|---:|
| O1001 | Keyboard | 200 | 10 | 190 |
| O1001 | Mouse | 200 | 0 | 200 |
| O1002 | Keyboard | 300 | 15 | 285 |
| O1003 | Monitor | 300 | 30 | 270 |
| O1004 | Mouse | 400 | 20 | 380 |
| O1004 | Monitor | 300 | 0 | 300 |
| **Tổng** | | **1.700** | **75** | **1.625** |

### 3.2. Các measure nền tảng

Tạo từng measure riêng bằng các biểu thức sau:

~~~dax
Gross Sales =
SUM ( Sales[GrossAmount] )
~~~

~~~dax
Discount Amount =
SUM ( Sales[DiscountAmount] )
~~~

~~~dax
Units Sold =
SUM ( Sales[Quantity] )
~~~

~~~dax
Order Count =
DISTINCTCOUNT ( Sales[OrderID] )
~~~

Với bộ dữ liệu mẫu, kết quả lần lượt là 1.700, 75, 10 và 4.

Order Count dùng DISTINCTCOUNT vì một đơn có thể có nhiều dòng sản phẩm. COUNTROWS(Sales) sẽ trả về 6, tức số dòng hàng.

DISTINCTCOUNT cũng tính BLANK như một giá trị phân biệt. Vì vậy, trước khi dùng measure này trong báo cáo sản xuất, hãy kiểm tra OrderID không null/blank hoặc xử lý các dòng thiếu mã đơn theo quy tắc chất lượng dữ liệu.

## 4. Tách một measure thành nhiều bước bằng VAR

### 4.1. Measure Net Sales

~~~dax
Net Sales =
VAR GrossValue =
    [Gross Sales]
VAR DiscountValue =
    [Discount Amount]
VAR NetValue =
    GrossValue - DiscountValue
RETURN
    NetValue
~~~

Trong filter context hiện tại, GrossValue lấy tổng Gross Sales và DiscountValue lấy tổng Discount Amount. NetValue là phần chênh lệch.

Kết quả tổng thể:

\[
1.700 - 75 = 1.625
\]

### 4.2. Measure Average Order Value

AOV là giá trị bán thuần trung bình trên một đơn:

\[
AOV = \frac{Net\ Sales}{Distinct\ Orders}
\]

~~~dax
Average Order Value =
VAR RevenueValue =
    [Net Sales]
VAR NumberOfOrders =
    [Order Count]
VAR AverageValue =
    DIVIDE ( RevenueValue, NumberOfOrders )
RETURN
    AverageValue
~~~

Với dữ liệu mẫu:

\[
AOV = 1.625 / 4 = 406,25
\]

Dùng DIVIDE thay cho phép chia trực tiếp để xử lý trường hợp mẫu số bằng 0. Mặc định DIVIDE trả BLANK khi mẫu số bằng 0 hoặc BLANK; có thể truyền đối số thứ ba nếu nghiệp vụ yêu cầu giá trị thay thế cụ thể.

### 4.3. Measure Discount Rate

Tỷ lệ giảm giá được định nghĩa là tổng giảm giá chia tổng giá trị trước giảm giá:

~~~dax
Discount Rate =
VAR DiscountValue =
    [Discount Amount]
VAR GrossValue =
    [Gross Sales]
VAR RateValue =
    DIVIDE ( DiscountValue, GrossValue )
RETURN
    RateValue
~~~

Kết quả:

\[
75 / 1.700 = 4,4118\%
\]

Định dạng measure thành Percentage trong Power BI. Không nhân thêm 100 trong công thức nếu đã định dạng phần trăm.

### 4.4. Measure kiểm tra đối soát

Có thể tạo measure kiểm tra Gross trừ Discount có bằng Net không:

~~~dax
Sales Reconciliation =
VAR GrossValue =
    [Gross Sales]
VAR DiscountValue =
    [Discount Amount]
VAR NetValue =
    [Net Sales]
VAR DifferenceValue =
    GrossValue - DiscountValue - NetValue
RETURN
    DifferenceValue
~~~

Kết quả mong đợi là 0. Nếu khác 0, kiểm tra công thức Net Sales, phạm vi lọc, dữ liệu null hoặc việc measure được định nghĩa không cùng phạm vi.

## 5. Hiểu biến được tính trong filter context nào

### 5.1. Filter context của visual

Giả sử tạo Table visual:

- Rows: Sales[Region].
- Values: [Net Sales].

Mỗi hàng visual tạo một filter context riêng:

- North chỉ tính các dòng có Region = North.
- South chỉ tính các dòng có Region = South.

Measure dùng VAR vẫn được đánh giá theo context của từng hàng.

Ví dụ:

~~~dax
Net Sales by Region =
VAR GrossValue =
    [Gross Sales]
VAR DiscountValue =
    [Discount Amount]
RETURN
    GrossValue - DiscountValue
~~~

Kết quả:

| Region | Net Sales |
|---|---:|
| North | 660 |
| South | 965 |
| **Total** | **1.625** |

Tổng ở dòng Total được tính lại trong filter context tổng, không phải cộng máy móc các biến đã hiển thị ở hai dòng.

### 5.2. Tính tỷ trọng khu vực trên tổng tất cả khu vực

Muốn tính tỷ trọng Net Sales của mỗi khu vực trong tổng doanh số, cần bỏ bộ lọc Region nhưng giữ các bộ lọc khác:

~~~dax
Region Sales Share =
VAR CurrentRegionSales =
    [Net Sales]
VAR AllRegionSales =
    CALCULATE (
        [Net Sales],
        REMOVEFILTERS ( Sales[Region] )
    )
VAR ShareValue =
    DIVIDE ( CurrentRegionSales, AllRegionSales )
RETURN
    ShareValue
~~~

Khi đặt Region vào hàng của visual:

- CurrentRegionSales được tính cho khu vực của hàng đó.
- AllRegionSales xóa bộ lọc Region.
- Bộ lọc ngày, sản phẩm hoặc các bộ lọc khác vẫn được giữ nếu không bị xóa riêng.

Kết quả:

| Region | Net Sales | Region Sales Share |
|---|---:|---:|
| North | 660 | 40,6154% |
| South | 965 | 59,3846% |
| **Total** | **1.625** | **100%** |

Nếu mô hình dùng DimRegion thay cho cột Region trong Sales, hãy dùng REMOVEFILTERS(DimRegion[Region]) để xóa bộ lọc từ đúng dimension đang điều khiển visual.

### 5.3. Biến không tự thay đổi khi visual đổi context

Khi measure được đánh giá lại cho một hàng hoặc một lựa chọn slicer khác, các biến được tính lại trong context mới của lần đánh giá đó. Nhưng bên trong cùng một lần đánh giá, giá trị của biến đã khai báo không tự thay đổi chỉ vì một biểu thức phía sau dùng CALCULATE.

Phân biệt hai tình huống:

- Visual chuyển từ North sang South: measure được đánh giá trong context mới.
- Trong cùng biểu thức, CALCULATE thay đổi filter context: biến scalar đã khai báo trước CALCULATE vẫn giữ giá trị được tính tại nơi khai báo.

## 6. Kiểm tra giá trị trung gian bằng cách thay RETURN

Đây là kỹ thuật đơn giản để tìm bước gây sai.

Giả sử measure:

~~~dax
Net Sales =
VAR GrossValue =
    [Gross Sales]
VAR DiscountValue =
    [Discount Amount]
VAR NetValue =
    GrossValue - DiscountValue
RETURN
    NetValue
~~~

Nếu kết quả Net Sales không đúng, tạm thay dòng RETURN để kiểm tra từng biến.

### 6.1. Kiểm tra GrossValue

~~~dax
Net Sales - Debug Gross =
VAR GrossValue =
    [Gross Sales]
RETURN
    GrossValue
~~~

Kết quả tổng thể mong đợi: 1.700.

### 6.2. Kiểm tra DiscountValue

~~~dax
Net Sales - Debug Discount =
VAR DiscountValue =
    [Discount Amount]
RETURN
    DiscountValue
~~~

Kết quả tổng thể mong đợi: 75.

### 6.3. Kiểm tra NetValue

~~~dax
Net Sales - Debug Net =
VAR NetValue =
    [Net Sales]
RETURN
    NetValue
~~~

Kết quả tổng thể mong đợi: 1.625.

Sau khi tìm được biến sai, quay lại kiểm tra measure hoặc cột đầu vào đã tạo ra biến đó. Các measure debug nên được đặt tên có tiền tố Debug và xóa/ẩn sau khi kiểm tra xong.

### 6.4. Tạo visual để kiểm tra nhiều biến cùng lúc

Một cách khác là tạo các measure debug riêng:

~~~dax
Debug Gross =
[Gross Sales]

Debug Discount =
[Discount Amount]

Debug Net =
[Net Sales]

Debug Reconciliation =
[Sales Reconciliation]
~~~

Đưa bốn measure vào Card visual hoặc Table visual cùng Region, Product, SaleDate. Khi lọc theo một khu vực, bạn có thể xem Gross, Discount, Net và Difference thay đổi như thế nào.

Không cố viết nhiều dòng RETURN trong một measure. Một measure chỉ trả về một biểu thức kết quả; muốn hiển thị nhiều chỉ tiêu, dùng nhiều measure hoặc một biểu thức trả về table trong ngữ cảnh phù hợp.

## 7. Kiểm tra nhiều biến trong DAX Query View

DAX Query View cho phép chạy một truy vấn trả về bảng kết quả để kiểm tra nhiều measure cùng lúc.

Ví dụ:

~~~dax
EVALUATE
ROW (
    "Gross Sales", [Gross Sales],
    "Discount Amount", [Discount Amount],
    "Net Sales", [Net Sales],
    "Order Count", [Order Count],
    "Reconciliation", [Sales Reconciliation]
)
~~~

Kết quả là một dòng có các cột:

| Gross Sales | Discount Amount | Net Sales | Order Count | Reconciliation |
|---:|---:|---:|---:|---:|
| 1.700 | 75 | 1.625 | 4 | 0 |

Có thể kiểm tra theo từng Region bằng cách tạo một bảng tạm:

~~~dax
EVALUATE
SUMMARIZECOLUMNS (
    Sales[Region],
    "Gross", [Gross Sales],
    "Discount", [Discount Amount],
    "Net", [Net Sales],
    "Check", [Sales Reconciliation]
)
ORDER BY
    Sales[Region]
~~~

DAX Query View hữu ích khi cần xem nhiều giá trị cùng lúc mà không phải tạo nhiều visual. Kết quả truy vấn phụ thuộc model và filter được khai báo trong truy vấn; nó không tự thay thế việc kiểm tra report context thực tế.

## 8. VAR kết hợp với CALCULATE: lỗi thường gặp

Đây là lỗi quan trọng cần hiểu rõ.

### 8.1. Công thức sai: lưu giá trị trước khi đổi filter context

Giả sử muốn tính Net Sales của tháng trước. Công thức sau không làm điều đó:

~~~dax
Net Sales Previous Month - Wrong =
VAR CurrentNetSales =
    [Net Sales]
RETURN
    CALCULATE (
        CurrentNetSales,
        DATEADD ( 'Date'[Date], -1, MONTH )
    )
~~~

CurrentNetSales là một giá trị scalar đã được tính trong filter context ban đầu. CALCULATE thay đổi filter context cho biểu thức của nó, nhưng biến scalar không được tính lại. Vì vậy, kết quả có thể vẫn bằng doanh số hiện tại.

### 8.2. Công thức đúng: đặt biểu thức cần tính trong CALCULATE

~~~dax
Net Sales Previous Month =
VAR PreviousMonthSales =
    CALCULATE (
        [Net Sales],
        DATEADD ( 'Date'[Date], -1, MONTH )
    )
RETURN
    PreviousMonthSales
~~~

Ở đây, [Net Sales] được đánh giá bên trong CALCULATE với filter context đã dịch chuyển về tháng trước.

Có thể tiếp tục dùng VAR để tính chênh lệch:

~~~dax
Net Sales MoM Change =
VAR CurrentMonthSales =
    [Net Sales]
VAR PreviousMonthSales =
    CALCULATE (
        [Net Sales],
        DATEADD ( 'Date'[Date], -1, MONTH )
    )
VAR ChangeValue =
    CurrentMonthSales - PreviousMonthSales
RETURN
    ChangeValue
~~~

### 8.3. Cần có bảng ngày phù hợp

DATEADD cần một cột ngày từ bảng ngày phù hợp. Tạo bảng Date:

~~~dax
Date =
CALENDAR (
    DATE ( YEAR ( MIN ( Sales[SaleDate] ) ), 1, 1 ),
    DATE ( YEAR ( MAX ( Sales[SaleDate] ) ), 12, 31 )
)
~~~

Sau đó:

1. Đặt Date[Date] thành kiểu Date.
2. Tạo quan hệ Date[Date] (1) tới Sales[SaleDate] (*).
3. Đánh dấu Date là Date Table.
4. Dùng Date[Date] trong visual và measure thời gian.

Bảng Date cần liên tục và có đủ phạm vi ngày cần phân tích. Ví dụ trên mở rộng từ đầu năm nhỏ nhất đến cuối năm lớn nhất để khi lọc theo tháng, DATEADD có đủ toàn bộ ngày của tháng hiện tại và tháng so sánh. Nếu cần so sánh với cùng kỳ năm trước, phạm vi lịch phải bao gồm cả kỳ so sánh.

### 8.4. Kiểm tra kết quả theo tháng

Với dữ liệu mẫu:

| Tháng | Net Sales |
|---|---:|
| 01/2026 | 675 |
| 02/2026 | 950 |
| **Tổng** | **1.625** |

Tháng 2 tăng 275 so với tháng 1:

\[
950 - 675 = 275
\]

Tỷ lệ tăng:

\[
275 / 675 = 40,7407\%
\]

Measure thay đổi tháng:

~~~dax
Net Sales MoM % =
VAR CurrentMonthSales =
    [Net Sales]
VAR PreviousMonthSales =
    CALCULATE (
        [Net Sales],
        DATEADD ( 'Date'[Date], -1, MONTH )
    )
VAR ChangeValue =
    CurrentMonthSales - PreviousMonthSales
RETURN
    DIVIDE ( ChangeValue, PreviousMonthSales )
~~~

Tháng đầu tiên không có dữ liệu tháng trước có thể trả BLANK. Không tự thay bằng 0 nếu điều đó khiến người xem hiểu nhầm rằng tăng trưởng bằng 0%.

## 9. VAR trong calculated column và measure

### 9.1. Trong calculated column

Calculated column được tính theo từng dòng, có row context. Ví dụ:

~~~dax
Line Net Amount =
VAR GrossValue =
    Sales[Quantity] * Sales[UnitPrice]
VAR DiscountValue =
    Sales[DiscountAmount]
RETURN
    GrossValue - DiscountValue
~~~

Mỗi dòng có GrossValue và DiscountValue riêng. Cột kết quả được lưu trong mô hình và tính lại khi refresh theo quy tắc calculated column.

### 9.2. Trong measure

Measure được đánh giá theo filter context tại thời điểm visual hoặc truy vấn yêu cầu kết quả:

~~~dax
Net Sales =
VAR GrossValue =
    SUM ( Sales[GrossAmount] )
VAR DiscountValue =
    SUM ( Sales[DiscountAmount] )
RETURN
    GrossValue - DiscountValue
~~~

Measure không lưu một kết quả cố định cho từng dòng; nó tính theo filter context hiện tại.

### 9.3. Chọn loại nào?

| Nhu cầu | Cách phù hợp |
|---|---|
| Tính giá trị riêng cho từng dòng và lưu trong model | Calculated column |
| Tính tổng theo bộ lọc của report | Measure |
| Tách các bước trong một measure | VAR / RETURN |
| Tính kết quả trung gian để kiểm tra | VAR và debug measure |
| Tạo bảng kết quả phục vụ model | Calculated table hoặc query phù hợp |

Không tạo calculated column chỉ để có thể dùng VAR. VAR dùng được trong measure và calculated column; hãy chọn loại biểu thức theo nhu cầu mô hình và cách kết quả được sử dụng.

## 10. Biến bảng (table variable)

VAR không chỉ lưu một số hoặc chuỗi. Nó cũng có thể lưu một biểu thức trả về table.

Ví dụ tạo danh sách doanh số theo sản phẩm và lấy sản phẩm có Net Sales cao nhất:

~~~dax
Top Product by Net Sales =
VAR ProductTotals =
    ADDCOLUMNS (
        VALUES ( Sales[Product] ),
        "@NetSales", [Net Sales]
    )
VAR TopProduct =
    TOPN (
        1,
        ProductTotals,
        [@NetSales],
        DESC
    )
RETURN
    CONCATENATEX (
        TopProduct,
        Sales[Product],
        ", "
    )
~~~

Các bước:

1. VALUES tạo danh sách sản phẩm trong filter context hiện tại.
2. ADDCOLUMNS thêm cột tính Net Sales cho từng sản phẩm.
3. TOPN lấy sản phẩm có doanh số cao nhất.
4. CONCATENATEX trả tên sản phẩm.

Với bộ dữ liệu mẫu, Mouse có Net Sales cao nhất là 580, nên measure trả về Mouse.

Nếu có nhiều sản phẩm đồng hạng ở vị trí đầu, TOPN có thể trả nhiều dòng. Nếu cần chỉ một sản phẩm duy nhất, thêm tiêu chí sắp xếp phụ như tên sản phẩm hoặc mã sản phẩm.

Biến bảng hữu ích khi cần tái sử dụng một tập dòng trung gian trong cùng biểu thức. Không nên tạo table variable phức tạp nếu một measure đơn giản đã giải quyết được yêu cầu.

## 11. Cách kiểm tra kết quả theo từng cấp

Không chỉ kiểm tra một con số ở Card tổng. Hãy kiểm tra theo nhiều filter context.

### 11.1. Kiểm tra tổng thể

Tạo Card cho:

- Gross Sales = 1.700.
- Discount Amount = 75.
- Net Sales = 1.625.
- Order Count = 4.
- Units Sold = 10.
- Sales Reconciliation = 0.

### 11.2. Kiểm tra theo tháng

| Tháng | Net Sales |
|---|---:|
| 01/2026 | 675 |
| 02/2026 | 950 |

Kiểm tra slicer ngày có làm measure thay đổi đúng không.

### 11.3. Kiểm tra theo khu vực

| Region | Net Sales | Share |
|---|---:|---:|
| North | 660 | 40,6154% |
| South | 965 | 59,3846% |

Tỷ trọng hai khu vực cộng lại bằng 100%.

### 11.4. Kiểm tra theo sản phẩm

| Product | Net Sales |
|---|---:|
| Keyboard | 475 |
| Mouse | 580 |
| Monitor | 570 |
| **Tổng** | **1.625** |

Nếu tổng theo sản phẩm khác tổng Net Sales, kiểm tra khóa sản phẩm, quan hệ dimension và các dòng chưa ánh xạ.

## 12. Lỗi thường gặp khi dùng VAR và RETURN

### 12.1. Khai báo biến sau RETURN

Không thể khai báo biến sau khi đã bắt đầu biểu thức kết quả. Đặt toàn bộ VAR trước RETURN.

### 12.2. Quên RETURN

Một biểu thức có biến nhưng không có RETURN sẽ không tạo được measure hợp lệ. Kiểm tra từ khóa và thứ tự khai báo.

### 12.3. Trả về tên biến chưa được khai báo

Tên biến phải khớp chính xác với tên đã khai báo. Dùng tên có nghĩa và kiểm tra lỗi chính tả.

### 12.4. Nghĩ rằng CALCULATE tính lại biến scalar

Biến scalar khai báo trước CALCULATE giữ giá trị tại context nơi nó được tính. Nếu cần tính measure trong context mới, đặt measure hoặc biểu thức bên trong CALCULATE rồi gán kết quả cho biến.

### 12.5. Dùng cùng một tên cho nhiều ý nghĩa

Đừng dùng Revenue cho cả Gross Sales và Net Sales. Đặt tên rõ như GrossValue, NetValue, PreviousMonthSales.

### 12.6. Trả nhiều biến bằng nhiều RETURN

Một measure có một biểu thức kết quả sau RETURN. Để xem nhiều giá trị, tạo nhiều debug measure hoặc dùng ROW/SUMMARIZECOLUMNS trong DAX Query View.

### 12.7. Dùng VAR mà không cần thiết

Không phải measure ngắn nào cũng cần nhiều biến. Nếu công thức chỉ có một phép SUM đơn giản, viết trực tiếp có thể dễ đọc hơn. Dùng VAR khi nó giúp đặt tên bước, tái sử dụng biểu thức hoặc kiểm tra logic.

### 12.8. Nhầm scalar variable với table variable

Một biến có thể chứa scalar hoặc table. Các hàm dùng cho scalar không tự áp dụng được cho table và ngược lại. Xem kiểu kết quả của biểu thức gán cho biến trước khi sử dụng.

### 12.9. Kiểm tra ở một context rồi kết luận cho mọi context

Measure có thể đúng ở tổng nhưng sai ở từng Region hoặc tháng. Kiểm tra ở Card, Table, slicer và các filter context quan trọng của báo cáo.

## 13. Quy trình viết và gỡ lỗi measure bằng VAR

1. **Nêu mục tiêu:** xác định measure cần trả về giá trị gì và ở grain nào.
2. **Viết measure nền:** tạo các measure cơ bản như Gross Sales, Discount Amount, Order Count.
3. **Tách biến:** đặt tên cho từng thành phần có ý nghĩa.
4. **Xác định context:** ghi rõ biến nào cần giữ filter hiện tại, biến nào cần tính trong context CALCULATE.
5. **Viết RETURN:** trả về một kết quả cuối cùng.
6. **Kiểm tra từng biến:** tạm đổi RETURN hoặc tạo debug measure.
7. **Kiểm tra theo chiều:** ngày, khu vực, sản phẩm, khách hàng và các slicer.
8. **Đối soát:** so sánh với dữ liệu nguồn và measure kiểm tra.
9. **Khôi phục công thức cuối:** xóa/ẩn measure debug tạm thời.
10. **Định dạng và tài liệu hóa:** đơn vị tiền, phần trăm, mô tả nghiệp vụ và điều kiện lọc.

## 14. Bài tập thực hành

Dùng bảng Sales ở mục 3. Một dòng là một mặt hàng trong đơn. Tất cả số liệu tiền là VND theo bộ dữ liệu minh họa.

### Bài 1 — Hiểu cấu trúc

1. VAR dùng để làm gì?
2. RETURN dùng để làm gì?
3. Một measure có thể khai báo bao nhiêu biến?
4. Một measure có thể có bao nhiêu biểu thức kết quả sau RETURN?
5. Biến VAR có xuất hiện như một cột trong Fields pane không?

### Bài 2 — Tách measure Net Sales

Viết measure dùng VAR để:

1. Tính GrossValue.
2. Tính DiscountValue.
3. Tính NetValue.
4. Trả về NetValue.

Kết quả tổng thể phải là 1.625.

### Bài 3 — Tính AOV

Viết measure Average Order Value với hai biến:

- RevenueValue = [Net Sales].
- NumberOfOrders = [Order Count].

Dùng DIVIDE để trả kết quả. Kết quả kỳ vọng là 406,25.

### Bài 4 — Kiểm tra biến trung gian

Measure Net Sales trả về 1.700 thay vì 1.625.

1. Tạo measure kiểm tra GrossValue.
2. Tạo measure kiểm tra DiscountValue.
3. Kiểm tra NetValue.
4. Nêu thứ tự kiểm tra hợp lý để tìm nguyên nhân.

### Bài 5 — Tỷ trọng khu vực

Viết measure Region Sales Share:

1. CurrentRegionSales lấy Net Sales trong filter context hiện tại.
2. AllRegionSales dùng CALCULATE và REMOVEFILTERS để bỏ filter Region.
3. ShareValue dùng DIVIDE.

Kết quả North khoảng 40,6154%, South khoảng 59,3846%.

### Bài 6 — Phát hiện lỗi context

Giải thích vì sao công thức sau sai khi tính doanh số tháng trước:

~~~dax
Previous Month - Wrong =
VAR CurrentSales =
    [Net Sales]
RETURN
    CALCULATE (
        CurrentSales,
        DATEADD ( 'Date'[Date], -1, MONTH )
    )
~~~

Viết lại measure đúng bằng cách đặt [Net Sales] bên trong CALCULATE trước khi gán cho biến PreviousMonthSales.

### Bài 7 — Calculated column và measure

Viết calculated column Line Net Amount bằng VAR:

- GrossValue = Quantity * UnitPrice.
- DiscountValue = DiscountAmount.
- RETURN GrossValue - DiscountValue.

Giải thích vì sao công thức này tính theo từng dòng, trong khi measure Net Sales thay đổi theo filter context.

### Bài 8 — Kiểm tra bằng DAX Query View

Viết một truy vấn EVALUATE ROW để hiển thị:

- Gross Sales.
- Discount Amount.
- Net Sales.
- Order Count.
- Sales Reconciliation.

Kết quả kỳ vọng: 1.700; 75; 1.625; 4; 0.

## 15. Gợi ý tự đối chiếu

### Bài 1

VAR khai báo và đặt tên cho biểu thức trung gian. RETURN trả về biểu thức kết quả. Có thể khai báo nhiều biến, nhưng một measure chỉ có một biểu thức kết quả sau RETURN. Biến không tạo cột hoặc measure mới trong model.

### Bài 2

~~~dax
Net Sales =
VAR GrossValue =
    [Gross Sales]
VAR DiscountValue =
    [Discount Amount]
VAR NetValue =
    GrossValue - DiscountValue
RETURN
    NetValue
~~~

Kết quả: 1.700 - 75 = 1.625.

### Bài 3

~~~dax
Average Order Value =
VAR RevenueValue =
    [Net Sales]
VAR NumberOfOrders =
    [Order Count]
RETURN
    DIVIDE ( RevenueValue, NumberOfOrders )
~~~

Kết quả: 1.625 / 4 = 406,25.

### Bài 4

Tạo các debug measure riêng hoặc tạm thay RETURN:

- GrossValue: 1.700.
- DiscountValue: 75.
- NetValue: 1.625.

Kiểm tra measure nguồn trước, sau đó phép trừ và cuối cùng filter context. Nếu GrossValue hoặc DiscountValue sai, truy về dữ liệu/công thức nền. Nếu hai biến đúng nhưng NetValue sai, kiểm tra phép tính hoặc công thức đang được trả về.

### Bài 5

~~~dax
Region Sales Share =
VAR CurrentRegionSales =
    [Net Sales]
VAR AllRegionSales =
    CALCULATE (
        [Net Sales],
        REMOVEFILTERS ( Sales[Region] )
    )
RETURN
    DIVIDE ( CurrentRegionSales, AllRegionSales )
~~~

North = 660 / 1.625 = 40,6154%. South = 965 / 1.625 = 59,3846%.

### Bài 6

CurrentSales được tính trước CALCULATE trong filter context ban đầu. CALCULATE không tính lại biến scalar đó. Công thức đúng:

~~~dax
Previous Month =
VAR PreviousMonthSales =
    CALCULATE (
        [Net Sales],
        DATEADD ( 'Date'[Date], -1, MONTH )
    )
RETURN
    PreviousMonthSales
~~~

Measure [Net Sales] được đánh giá trong filter context đã dịch chuyển về tháng trước.

### Bài 7

~~~dax
Line Net Amount =
VAR GrossValue =
    Sales[Quantity] * Sales[UnitPrice]
VAR DiscountValue =
    Sales[DiscountAmount]
RETURN
    GrossValue - DiscountValue
~~~

Calculated column có row context và tính cho từng dòng. Measure tổng hợp theo filter context của visual hoặc truy vấn.

### Bài 8

~~~dax
EVALUATE
ROW (
    "Gross Sales", [Gross Sales],
    "Discount Amount", [Discount Amount],
    "Net Sales", [Net Sales],
    "Order Count", [Order Count],
    "Reconciliation", [Sales Reconciliation]
)
~~~

Kết quả:

| Gross Sales | Discount Amount | Net Sales | Order Count | Reconciliation |
|---:|---:|---:|---:|---:|
| 1.700 | 75 | 1.625 | 4 | 0 |

## Ghi nhớ để áp dụng

VAR và RETURN giúp tách một measure thành các bước có tên rõ ràng. Mỗi biến được đánh giá trong context tại nơi khai báo và giữ giá trị đó trong phần còn lại của biểu thức. Khi dùng CALCULATE, hãy đặt measure cần tính trong CALCULATE trước khi gán kết quả cho biến nếu muốn dùng filter context mới.

Khi measure cho kết quả sai, kiểm tra từng biến bằng cách tạm đổi RETURN, tạo debug measure hoặc chạy DAX Query View. Sau đó thử ở tổng thể và từng filter context quan trọng, đối soát với dữ liệu nguồn, rồi khôi phục công thức cuối.

Một measure tốt không chỉ trả đúng một con số ở Card. Nó phải giải thích được các bước tính, hoạt động đúng khi lọc theo ngày/khu vực/sản phẩm và có thể được kiểm tra khi dữ liệu hoặc định nghĩa nghiệp vụ thay đổi.
