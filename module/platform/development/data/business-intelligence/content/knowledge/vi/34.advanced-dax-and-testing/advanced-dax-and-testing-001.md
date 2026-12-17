# Giải thích vì sao tổng của measure khác tổng các dòng đang hiển thị

## Mục tiêu bài học

Khi xem một bảng hoặc matrix trong Power BI, người dùng thường cộng các giá trị đang hiển thị ở từng dòng rồi so sánh với dòng Total. Với một số measure, hai kết quả không bằng nhau. Ví dụ, giá bán bình quân của ba sản phẩm lần lượt là 103.333,33; 98.333,33 và 150.000 VND, nhưng tổng ASP toàn bộ sản phẩm là 105.000 VND, không phải tổng ba giá trị trên.

Đây không nhất thiết là lỗi. Trong Power BI, measure được tính lại ở từng ô của visual theo **filter context** của ô đó. Dòng Total có filter context riêng, thường không còn bộ lọc của từng sản phẩm hoặc nhóm đang hiển thị. Vì vậy, measure có thể trả về một kết quả mới ở Total thay vì cộng các kết quả từng dòng.

Bài học này giải thích **vì sao tổng của measure khác tổng các dòng đang hiển thị**, cách nhận biết measure cộng được và không cộng được, cách kiểm chứng kết quả, và cách viết measure thay thế khi nghiệp vụ thực sự yêu cầu cộng các giá trị nhóm.

Sau bài học, bạn có thể:

- Giải thích cách Power BI tính measure ở dòng chi tiết, subtotal và grand total.
- Phân biệt phép cộng có tính cộng dồn với chỉ tiêu không cộng dồn.
- Hiểu vì sao ASP, tỷ lệ phần trăm, trung bình và DISTINCTCOUNT có Total khác tổng các dòng.
- Tính giá trị bình quân có trọng số bằng tổng tử số chia tổng mẫu số.
- Nhận biết số đơn hàng bị đếm trùng giữa các nhóm sản phẩm.
- Dùng SUMX hoặc AVERAGEX khi cần tổng/trung bình của các kết quả nhóm.
- Dùng ISINSCOPE để nhận biết cấp hiển thị trong matrix.
- Phân biệt ISINSCOPE với HASONEVALUE và SELECTEDVALUE.
- Kiểm tra tác động của filter, slicer, visual-level filter, BLANK và RLS.
- Đối soát kết quả bằng DAX Query View và dữ liệu nguồn.

Bài thuộc chương **DAX nâng cao và kiểm thử** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Dữ liệu minh họa:** FactSales có một dòng cho mỗi dòng sản phẩm trong đơn hàng. Quantity là số lượng đơn vị bán; GrossAmount = Quantity × UnitPrice; DiscountAmount là giảm giá cấp dòng; NetSalesAmount = GrossAmount − DiscountAmount. Tất cả giá trị tiền là VND. Ví dụ không bao gồm thuế, phí vận chuyển hoặc hàng trả lại.

## 1. Vì sao Total không nhất thiết bằng tổng các dòng?

### 1.1. Measure được đánh giá lại trong từng ô

Giả sử có measure:

~~~dax
Net ASP =
DIVIDE (
    [Net Sales],
    [Units Sold]
)
~~~

Khi visual có Product trên hàng:

- Dòng P01 tính Net Sales và Units Sold trong filter context của P01.
- Dòng P02 tính lại hai measure trong filter context của P02.
- Dòng P03 tính lại hai measure trong filter context của P03.
- Dòng Total tính hai measure trong filter context tổng, không còn bộ lọc riêng của từng Product row.

Do đó, Total là:

\[
Total\ Net\ ASP =
\frac{Total\ Net\ Sales}{Total\ Units\ Sold}
\]

Nó không mặc nhiên là:

\[
Net\ ASP_{P01} + Net\ ASP_{P02} + Net\ ASP_{P03}
\]

### 1.2. Dòng Total là một lần tính measure mới

Measure không lưu các con số đã vẽ ở từng dòng rồi cộng chúng lại. Visual gửi truy vấn với các nhóm và ngữ cảnh lọc; DAX engine đánh giá biểu thức cho từng nhóm và cho Total.

Với measure cộng được như Net Sales, Total thường bằng tổng các nhóm nếu các nhóm phân hoạch đầy đủ và không chồng lấn. Với measure không cộng được như ASP hoặc DISTINCTCOUNT, Total phải tuân theo định nghĩa nghiệp vụ của measure.

### 1.3. Các bộ lọc khác vẫn có hiệu lực

Ở grand total, bộ lọc Product của từng dòng bị bỏ khỏi context của Total. Nhưng các bộ lọc khác vẫn có thể còn:

- Slicer thời gian.
- Region được chọn.
- Channel được chọn.
- Filter ở cấp trang hoặc báo cáo.
- Filter từ visual hoặc tương tác với visual khác.
- Row-level security (RLS).

Vì vậy, Total không có nghĩa là “toàn bộ dữ liệu trong database”. Nó là kết quả trong filter context còn hiệu lực tại ô Total.

## 2. Bộ dữ liệu bán hàng thực hành

Dùng bảng FactSales với grain một dòng trên một sản phẩm trong một đơn hàng.

| OrderID | SaleDate | ProductCode | Region | Quantity | UnitPrice | GrossAmount | DiscountAmount |
|---|---|---|---|---:|---:|---:|---:|
| O1001 | 05/01/2026 | P01 | North | 2 | 100.000 | 200.000 | 10.000 |
| O1001 | 05/01/2026 | P02 | North | 1 | 200.000 | 200.000 | 0 |
| O1002 | 06/01/2026 | P01 | South | 1 | 120.000 | 120.000 | 0 |
| O1003 | 02/02/2026 | P02 | South | 3 | 80.000 | 240.000 | 12.000 |
| O1004 | 05/02/2026 | P03 | North | 1 | 150.000 | 150.000 | 0 |
| O1004 | 05/02/2026 | P02 | North | 2 | 90.000 | 180.000 | 18.000 |

### 2.1. Tính NetSalesAmount theo dòng

\[
NetSalesAmount = GrossAmount - DiscountAmount
\]

| OrderID | ProductCode | Quantity | GrossAmount | DiscountAmount | NetSalesAmount |
|---|---|---:|---:|---:|---:|
| O1001 | P01 | 2 | 200.000 | 10.000 | 190.000 |
| O1001 | P02 | 1 | 200.000 | 0 | 200.000 |
| O1002 | P01 | 1 | 120.000 | 0 | 120.000 |
| O1003 | P02 | 3 | 240.000 | 12.000 | 228.000 |
| O1004 | P03 | 1 | 150.000 | 0 | 150.000 |
| O1004 | P02 | 2 | 180.000 | 18.000 | 162.000 |
| **Tổng** | | **10** | **1.090.000** | **40.000** | **1.050.000** |

### 2.2. Các measure nền tảng

Tạo từng measure riêng:

~~~dax
Gross Sales =
SUM ( FactSales[GrossAmount] )
~~~

~~~dax
Discount Amount =
SUM ( FactSales[DiscountAmount] )
~~~

~~~dax
Net Sales =
SUM ( FactSales[NetSalesAmount] )
~~~

~~~dax
Units Sold =
SUM ( FactSales[Quantity] )
~~~

~~~dax
Order Count =
DISTINCTCOUNT ( FactSales[OrderID] )
~~~

Các kết quả tổng thể:

| Measure | Kết quả |
|---|---:|
| Gross Sales | 1.090.000 VND |
| Discount Amount | 40.000 VND |
| Net Sales | 1.050.000 VND |
| Units Sold | 10 |
| Order Count | 4 |

OrderID xuất hiện lặp vì một đơn có thể chứa nhiều sản phẩm. Vì vậy Order Count dùng DISTINCTCOUNT, không dùng COUNTROWS.

DISTINCTCOUNT tính BLANK như một giá trị phân biệt. Nếu OrderID có thể trống, cần xử lý dòng thiếu mã đơn hoặc định nghĩa khóa đơn thay thế trước khi công bố Order Count. Nếu nhiều hệ thống có thể dùng trùng OrderID, tạo OrderKey duy nhất hoặc dùng khóa ghép SourceSystem + OrderID.

### 2.3. Mô hình dimension

Trong ví dụ, có thể dùng:

- DimProduct: ProductKey, ProductCode, ProductName, Category.
- DimRegion: RegionKey, RegionName.
- DimDate: Date, Month, Year.
- FactSales: ProductKey, RegionKey, SaleDate, OrderID và các chỉ tiêu dòng hàng.

Các dimension lọc FactSales qua quan hệ một-nhiều. Khi dùng visual, ưu tiên trường nhóm từ dimension thay vì trường mô tả lặp trong fact.

Nếu mô hình đơn giản chưa có dimension riêng, có thể thay DimProduct[ProductCode] bằng FactSales[ProductCode] trong ví dụ, nhưng phải bảo đảm mã sản phẩm được chuẩn hóa và duy nhất ở cấp danh mục.

## 3. Ví dụ 1: Giá bán bình quân có trọng số (ASP)

### 3.1. Measure Net ASP

~~~dax
Net ASP =
DIVIDE (
    [Net Sales],
    [Units Sold]
)
~~~

Measure chia tổng doanh thu thuần cho tổng số lượng trong filter context hiện tại.

### 3.2. Kết quả theo sản phẩm

| ProductCode | Net Sales | Units Sold | Net ASP |
|---|---:|---:|---:|
| P01 | 310.000 | 3 | 103.333,33 |
| P02 | 590.000 | 6 | 98.333,33 |
| P03 | 150.000 | 1 | 150.000,00 |
| **Total** | **1.050.000** | **10** | **105.000,00** |

Tại Total:

\[
Net\ ASP = 1.050.000 / 10 = 105.000
\]

Tổng ASP của ba dòng:

\[
103.333,33 + 98.333,33 + 150.000 = 351.666,66
\]

351.666,66 không phải giá bán bình quân trên mỗi đơn vị. Đó chỉ là tổng ba tỷ số sản phẩm.

### 3.3. Trung bình cộng ASP sản phẩm cũng là chỉ tiêu khác

Nếu nghiệp vụ muốn trả lời “ASP trung bình của một sản phẩm trong danh mục là bao nhiêu, mỗi sản phẩm có trọng số ngang nhau?”, dùng AVERAGEX:

~~~dax
Average Product ASP =
AVERAGEX (
    FILTER (
        VALUES ( DimProduct[ProductKey] ),
        NOT ISBLANK ( CALCULATE ( [Net ASP] ) )
    ),
    CALCULATE ( [Net ASP] )
)
~~~

Với ba sản phẩm trong ví dụ:

\[
(103.333,33 + 98.333,33 + 150.000) / 3
= 117.222,22
\]

117.222,22 là trung bình không trọng số giữa ASP của các sản phẩm. Nó khác Net ASP toàn bộ là 105.000 vì sản phẩm có số lượng bán khác nhau.

### 3.4. Khi nào dùng từng kết quả?

| Chỉ tiêu | Công thức | Câu hỏi được trả lời |
|---|---|---|
| Net ASP toàn bộ | Tổng Net Sales / Tổng Units | Mỗi đơn vị bán ra thu về bao nhiêu? |
| Average Product ASP | Trung bình ASP từng sản phẩm | Một sản phẩm điển hình có ASP bao nhiêu nếu mỗi sản phẩm có trọng số ngang nhau? |
| Sum of Product ASP | Tổng ASP từng sản phẩm | Tổng số học các ASP nhóm là bao nhiêu? |

Không thay thế lẫn nhau. Tên measure cần nêu rõ ý nghĩa để người dùng không nhầm.

## 4. Ví dụ 2: DISTINCTCOUNT không cộng được giữa các nhóm

### 4.1. Measure Order Count

~~~dax
Order Count =
DISTINCTCOUNT ( FactSales[OrderID] )
~~~

Kết quả theo sản phẩm:

| ProductCode | Các đơn có sản phẩm | Order Count |
|---|---|---:|
| P01 | O1001, O1002 | 2 |
| P02 | O1001, O1003, O1004 | 3 |
| P03 | O1004 | 1 |
| **Total** | **O1001, O1002, O1003, O1004** | **4** |

Nếu cộng các dòng sản phẩm:

\[
2 + 3 + 1 = 6
\]

Nhưng tổng đơn hàng phân biệt chỉ là 4. O1001 có cả P01 và P02; O1004 có cả P02 và P03. Các đơn đó xuất hiện trong nhiều nhóm sản phẩm.

### 4.2. Tổng distinct count phải tính trên tập hợp hợp nhất

Distinct count tại Total là số OrderID duy nhất trong toàn bộ filter context:

\[
|Orders(P01) \cup Orders(P02) \cup Orders(P03)| = 4
\]

Không phải tổng kích thước từng tập hợp:

\[
|Orders(P01)| + |Orders(P02)| + |Orders(P03)| = 6
\]

Hai cách chỉ bằng nhau nếu các tập hợp đơn hàng giữa các nhóm không giao nhau.

### 4.3. Khi nào cần cộng số đơn theo sản phẩm?

Có thể doanh nghiệp muốn đo **số lượt sản phẩm xuất hiện trong đơn** hoặc **số cặp đơn hàng-sản phẩm**. Đây là một chỉ tiêu khác với số đơn phân biệt.

Hãy đặt tên đúng, ví dụ Product-Order Occurrences. Không đổi định nghĩa Order Count chỉ để Total bằng tổng các dòng.

## 5. Ví dụ 3: Tỷ trọng phần trăm và tỷ lệ

### 5.1. Tỷ trọng doanh thu theo sản phẩm

~~~dax
Product Sales Share =
VAR ProductSales =
    [Net Sales]
VAR AllProductSales =
    CALCULATE (
        [Net Sales],
        REMOVEFILTERS ( DimProduct )
    )
RETURN
    DIVIDE ( ProductSales, AllProductSales )
~~~

Trong dòng P01, ProductSales là 310.000 và AllProductSales là 1.050.000:

\[
310.000 / 1.050.000 = 29,5238\%
\]

Kết quả:

| ProductCode | Net Sales | Product Sales Share |
|---|---:|---:|
| P01 | 310.000 | 29,5238% |
| P02 | 590.000 | 56,1905% |
| P03 | 150.000 | 14,2857% |
| **Total** | **1.050.000** | **100%** |

Ở Total, ProductSales và AllProductSales đều bằng 1.050.000, nên tỷ trọng là 100%. DAX tính lại tỷ lệ trong filter context tổng; nó không cộng các phần trăm một cách máy móc.

### 5.2. REMOVEFILTERS và ALLSELECTED trả lời câu hỏi khác nhau

Measure trên dùng REMOVEFILTERS(DimProduct), nghĩa là mẫu số bỏ bộ lọc từ toàn bộ dimension sản phẩm. Nếu người dùng dùng slicer Product để chỉ chọn P01 và P02, mẫu số vẫn có thể bao gồm tất cả sản phẩm, vì filter trên DimProduct bị xóa.

Nếu muốn tỷ trọng trong tập sản phẩm đang được người dùng chọn ở slicer, có thể dùng ALLSELECTED:

~~~dax
Product Share of Selected Products =
VAR ProductSales =
    [Net Sales]
VAR SelectedProductsSales =
    CALCULATE (
        [Net Sales],
        ALLSELECTED ( DimProduct )
    )
RETURN
    DIVIDE ( ProductSales, SelectedProductsSales )
~~~

ALLSELECTED thường giữ lựa chọn bên ngoài visual như slicer trong khi bỏ ngữ cảnh hàng hiện tại của visual. Hãy kiểm thử với cấu trúc visual và các tương tác thực tế; không dùng REMOVEFILTERS hoặc ALLSELECTED theo thói quen mà chưa xác định mẫu số mong muốn.

### 5.3. Tỷ lệ tổng hợp phải dùng tỷ số của tổng

Các chỉ tiêu như:

- Tỷ lệ giảm giá = Tổng Discount / Tổng Gross Sales.
- Tỷ lệ chuyển đổi = Tổng số chuyển đổi / Tổng lượt truy cập.
- Tỷ lệ lỗi = Tổng bản ghi lỗi / Tổng bản ghi được kiểm tra.
- Biên lợi nhuận = Tổng lợi nhuận / Tổng doanh thu.

Tại Total, cần tính lại tử số và mẫu số trong context tổng. Không cộng tỷ lệ phần trăm của từng nhóm; cũng không lấy trung bình cộng tỷ lệ nhóm trừ khi KPI được định nghĩa rõ là trung bình không trọng số.

Ví dụ, nếu nhóm A có 1 chuyển đổi trên 10 lượt (10%) và nhóm B có 90 chuyển đổi trên 100 lượt (90%), tỷ lệ tổng là:

\[
(1 + 90) / (10 + 100) = 82,7273\%
\]

Không phải tổng 100% hay trung bình 50% nếu mục tiêu là tỷ lệ chuyển đổi của toàn bộ lượt truy cập.

## 6. Ví dụ 4: AVERAGE và trung bình của các trung bình

### 6.1. AVERAGE trên fact

~~~dax
Average Unit Price =
AVERAGE ( FactSales[UnitPrice] )
~~~

AVERAGE tính trung bình các giá trị UnitPrice của những dòng nằm trong filter context. Nó không tự áp trọng số Quantity.

Giá bán bình quân trước giảm giá:

~~~dax
Gross ASP =
DIVIDE (
    [Gross Sales],
    [Units Sold]
)
~~~

Với dữ liệu mẫu, các đơn giá là 100.000, 200.000, 120.000, 80.000, 150.000 và 90.000 VND:

\[
AVERAGE(UnitPrice) = 740.000 / 6 = 123.333,33
\]

Gross ASP có trọng số là:

\[
Gross\ ASP = 1.090.000 / 10 = 109.000
\]

AVERAGE(UnitPrice) khác Gross ASP vì mỗi dòng có trọng số như nhau, còn Gross ASP dùng Quantity làm trọng số. Net ASP là 105.000 VND vì đã trừ thêm 40.000 VND giảm giá.

### 6.2. Trung bình các ASP theo tháng

Theo tháng:

| Tháng | Net Sales | Units | Net ASP |
|---|---:|---:|---:|
| 01/2026 | 510.000 | 4 | 127.500 |
| 02/2026 | 540.000 | 6 | 90.000 |
| **Total** | **1.050.000** | **10** | **105.000** |

Trung bình cộng hai ASP tháng là:

\[
(127.500 + 90.000) / 2 = 108.750
\]

108.750 là trung bình ASP của hai tháng với trọng số mỗi tháng bằng nhau. Net ASP toàn kỳ là 105.000 vì tháng 2 có 6 đơn vị còn tháng 1 có 4 đơn vị.

### 6.3. AVERAGEX dùng khi muốn trung bình các nhóm

~~~dax
Average Monthly ASP =
AVERAGEX (
    FILTER (
        VALUES ( 'Date'[YearMonth] ),
        NOT ISBLANK ( CALCULATE ( [Net ASP] ) )
    ),
    CALCULATE ( [Net ASP] )
)
~~~

Measure này tính ASP từng tháng rồi lấy trung bình các tháng có dữ liệu. Nó không phải ASP toàn kỳ. Dùng khi câu hỏi nghiệp vụ là “ASP trung bình của một tháng” và mỗi tháng có trọng số như nhau.

## 7. Measure cộng được và không cộng được

### 7.1. Các nhóm measure phổ biến

| Loại measure | Ví dụ | Total thường được tính thế nào? |
|---|---|---|
| Additive | Net Sales, Units Sold | Cộng các bản ghi trong filter context |
| Non-additive | ASP, margin %, conversion rate | Tính lại từ tử số/mẫu số hoặc định nghĩa tổng |
| Distinct count | Order Count, Customer Count | Đếm tập hợp duy nhất trong context tổng |
| Average | Average Unit Price | Trung bình các bản ghi trong context tổng |
| Semi-additive | Tồn kho cuối kỳ, số dư tài khoản | Cộng theo một số chiều, chọn thời điểm theo chiều ngày |
| Extremum | MAX, MIN, latest date | Lấy cực trị trong context tổng |

Không có một quy tắc “mọi Total đều phải bằng tổng các dòng”. Quy tắc đúng phụ thuộc loại chỉ tiêu và câu hỏi nghiệp vụ.

### 7.2. Measure additive vẫn có thể khác tổng các dòng đang nhìn thấy

Với Net Sales, tổng của các nhóm sản phẩm sẽ bằng Total nếu:

- Mỗi dòng fact thuộc đúng một sản phẩm.
- Các nhóm hiển thị bao phủ toàn bộ dữ liệu trong context.
- Không có nhóm bị ẩn bởi filter hoặc giới hạn Top N.
- Không có quan hệ làm nhân bản dòng fact.
- Không có khác biệt về RLS hoặc tương tác filter.

Nếu visual chỉ hiển thị Top 3 sản phẩm, Total của Net Sales có thể phản ánh tập dữ liệu theo filter context chứ không nhất thiết là phép cộng ba dòng được nhìn thấy. Hãy kiểm tra filter visual và query context trước khi kết luận.

### 7.3. Một số measure không thể cộng qua nhóm

- ASP của các sản phẩm không cộng thành ASP toàn bộ.
- DISTINCTCOUNT đơn hàng theo sản phẩm có thể trùng đơn giữa các sản phẩm.
- Tỷ lệ chuyển đổi theo kênh không cộng thành tỷ lệ toàn công ty.
- Tồn kho cuối tháng không cộng với tồn kho cuối các tháng trước.
- MAX doanh số từng khu vực không cộng thành MAX toàn công ty.

## 8. Khi nào cần SUMX để cộng các giá trị nhóm?

### 8.1. SUMX tạo ra một định nghĩa tổng khác

Nếu người dùng thực sự muốn **tổng số học ASP của từng sản phẩm**, có thể viết:

~~~dax
Sum of Product ASP =
SUMX (
    FILTER (
        VALUES ( DimProduct[ProductKey] ),
        NOT ISBLANK ( CALCULATE ( [Net ASP] ) )
    ),
    CALCULATE ( [Net ASP] )
)
~~~

Với dữ liệu mẫu:

\[
103.333,33 + 98.333,33 + 150.000 = 351.666,66
\]

Measure này cộng ASP của từng sản phẩm. Nó không phải giá bán bình quân của toàn bộ đơn vị.

### 8.2. Vì sao phải xác định đúng grain của iterator?

VALUES(DimProduct[ProductKey]) tạo danh sách sản phẩm trong filter context hiện tại. SUMX lặp qua danh sách đó, tính [Net ASP] cho từng sản phẩm rồi cộng.

Nếu visual có cả Product và Region, chỉ lặp qua ProductKey có thể không tương ứng với các ô chi tiết của visual. Muốn cộng giá trị theo từng cặp Product × Region, iterator phải dùng đúng tập hợp các cặp khóa đó.

Ví dụ tổng quát:

~~~dax
Sum of Product Region ASP =
SUMX (
    SUMMARIZE (
        FactSales,
        DimProduct[ProductKey],
        DimRegion[RegionKey]
    ),
    CALCULATE ( [Net ASP] )
)
~~~

Cần kiểm tra bảng nhóm mà SUMMARIZE tạo ra có đúng các cặp đang cần tính và không bao gồm nhóm rỗng. Với visual phức tạp, Top N hoặc nhiều cấp phân cấp, hãy đối chiếu với filter context thực tế trước khi dùng measure tổng tùy chỉnh.

### 8.3. Không dùng SUMX chỉ để làm Total trông giống phép cộng

Nếu chỉ tiêu được định nghĩa là tỷ số doanh thu trên số lượng, hãy giữ [Net ASP] làm measure chính. Tạo [Sum of Product ASP] riêng nếu có nhu cầu phân tích số học các ASP nhóm, và ghi rõ ý nghĩa trong tên/description.

## 9. Khi nào cần AVERAGEX?

AVERAGEX tính biểu thức cho từng dòng của một bảng rồi lấy trung bình các kết quả.

Ví dụ trung bình ASP sản phẩm:

~~~dax
Average Product ASP =
AVERAGEX (
    FILTER (
        VALUES ( DimProduct[ProductKey] ),
        NOT ISBLANK ( CALCULATE ( [Net ASP] ) )
    ),
    CALCULATE ( [Net ASP] )
)
~~~

Measure này trả 117.222,22 VND cho bộ dữ liệu mẫu.

### 9.1. AVERAGEX và ASP toàn bộ

| Measure | Kết quả | Ý nghĩa |
|---|---:|---|
| Net ASP | 105.000 | Tổng Net Sales / Tổng Units |
| Average Product ASP | 117.222,22 | Trung bình ASP của các sản phẩm |
| Sum of Product ASP | 351.666,66 | Tổng số học ASP của các sản phẩm |

Cả ba có thể hợp lệ nếu tên và mục đích rõ ràng. Chỉ Net ASP trả lời câu hỏi giá bán thuần bình quân trên mỗi đơn vị đã bán.

### 9.2. BLANK và nhóm không có dữ liệu

AVERAGEX bỏ qua các kết quả BLANK khi tính trung bình. Nếu dùng VALUES trên dimension có sản phẩm không phát sinh giao dịch, lọc BLANK giúp xác định rõ tập nhóm được tính.

Không thay BLANK bằng 0 tùy tiện. ASP không xác định do không có số lượng khác với sản phẩm có giá bán bằng 0.

## 10. Dùng ISINSCOPE cho Total có quy tắc riêng

### 10.1. ISINSCOPE nhận biết cấp nhóm trong visual

ISINSCOPE kiểm tra một cột có đang là cấp nhóm được dùng trong hierarchy/visual hay không. Ví dụ:

~~~dax
Net ASP with Average Product Total =
IF (
    ISINSCOPE ( DimProduct[ProductCode] ),
    [Net ASP],
    [Average Product ASP]
)
~~~

Ở dòng sản phẩm, measure trả Net ASP của sản phẩm. Ở Total, nó trả Average Product ASP. Đây là lựa chọn có chủ ý nếu doanh nghiệp muốn dòng Total thể hiện trung bình ASP giữa các sản phẩm.

Tên measure cần nêu rõ quy tắc Total này. Không đặt tên đơn giản là Net ASP nếu Total không còn là tổng Net Sales chia tổng Units.

### 10.2. ISINSCOPE khác HASONEVALUE

~~~dax
Product Scope Check =
IF (
    ISINSCOPE ( DimProduct[ProductCode] ),
    "Product row",
    "Outside product row"
)
~~~

ISINSCOPE kiểm tra cấp hiển thị. HASONEVALUE kiểm tra trong filter context có đúng một giá trị phân biệt hay không.

Một slicer có thể chọn đúng một ProductCode ở grand total. Khi đó HASONEVALUE(DimProduct[ProductCode]) có thể TRUE nhưng ISINSCOPE(DimProduct[ProductCode]) vẫn FALSE vì ProductCode không phải cấp hàng của visual.

### 10.3. SELECTEDVALUE không phải cách thay thế ISINSCOPE

SELECTEDVALUE trả một giá trị nếu context có đúng một giá trị, nếu không thì trả BLANK hoặc giá trị thay thế. Nó hữu ích để lấy lựa chọn hiện tại, nhưng không tự cho biết ô đang ở subtotal hay grand total.

Dùng:

- ISINSCOPE khi cần biết cấp visual.
- HASONEVALUE khi cần biết có đúng một giá trị trong filter context.
- SELECTEDVALUE khi cần lấy chính giá trị duy nhất đó.

## 11. Subtotal trong Matrix và hierarchy

Matrix có thể hiển thị nhiều cấp, ví dụ:

- Region
  - Product
- Year
  - Month

Mỗi subtotal được tính trong context của cấp cha. Với ASP:

- Dòng P01 tính ASP của P01 trong Region hiện tại.
- Subtotal North tính tổng Net Sales North chia Units North.
- Grand Total tính tổng Net Sales toàn context chia Units toàn context.

Subtotal không phải tổng các ASP của sản phẩm con. Nếu cần subtotal theo một quy tắc khác, hãy định nghĩa measure rõ ràng và dùng ISINSCOPE cho đúng cấp.

### 11.1. Kiểm tra cấp hiển thị

Có thể tạo measure debug:

~~~dax
Debug Matrix Level =
SWITCH (
    TRUE (),
    ISINSCOPE ( DimProduct[ProductCode] ), "Product",
    ISINSCOPE ( DimRegion[RegionName] ), "Region",
    "Grand Total"
)
~~~

Nếu matrix có hierarchy khác, điều chỉnh thứ tự kiểm tra từ cấp chi tiết nhất đến cấp cao hơn.

### 11.2. Total không nhất thiết là phép cộng subtotal

Ví dụ DISTINCTCOUNT Order Count theo Product có thể là:

- North: 2 đơn.
- South: 2 đơn.
- Total: 4 đơn.

Nếu một đơn có dòng thuộc nhiều Region do cách gán vùng ở cấp dòng, tổng 2 + 2 có thể lớn hơn 4. Total phải đếm OrderID duy nhất trong context toàn bộ, không cộng subtotal.

## 12. Filter, slicer và visual-level filters ảnh hưởng Total thế nào?

### 12.1. Slicer

Slicer lọc dữ liệu cho cả visual. Khi chọn một tháng, các measure ở dòng chi tiết và Total đều tính trong tháng đó.

### 12.2. Filter ở cấp visual, page và report

Các filter này có thể giới hạn tập dữ liệu mà visual sử dụng. Khi Total khác tổng các dòng nhìn thấy, kiểm tra:

- Visual-level filters.
- Page-level filters.
- Report-level filters.
- Top N.
- Điều kiện chỉ hiển thị giá trị không BLANK.
- Tương tác từ visual khác.
- RLS của người xem.

### 12.3. Top N và nhóm bị ẩn

Nếu bảng chỉ hiển thị Top 5 sản phẩm, đừng mặc định Total là tổng của năm sản phẩm đang nhìn thấy. Cần xác minh filter Top N có nằm trong query context của Total hay không và measure iterator có dùng đúng tập sản phẩm được chọn hay không.

Nếu nghiệp vụ cần “tổng của Top 5 đang hiển thị”, hãy tạo measure riêng theo tập Top N được xác định rõ, thay vì đổi ý nghĩa measure doanh thu hoặc ASP cơ bản.

### 12.4. RLS

RLS giới hạn dữ liệu mà người dùng được phép xem. Total được tính trong phạm vi dữ liệu người dùng có quyền truy cập. Không dùng ALL hoặc REMOVEFILTERS với ý định vượt qua RLS; các hàm DAX không phải cơ chế cấp quyền truy cập dữ liệu.

## 13. BLANK, zero và làm tròn

### 13.1. BLANK khác zero

- BLANK: không có giá trị để tính hoặc measure không trả kết quả.
- Zero: kết quả số học bằng 0.

Ví dụ sản phẩm không có đơn vị bán thì ASP thường là BLANK. Sản phẩm có bán 2 chiếc với doanh thu bằng 0 có ASP bằng 0.

### 13.2. BLANK có thể làm nhóm không xuất hiện

Visual có thể ẩn các nhóm mà tất cả measure đều BLANK. Khi bật Show items with no data, các nhóm không có dữ liệu có thể xuất hiện. Điều này ảnh hưởng cách người dùng cộng nhẩm các dòng đang thấy.

Khi dùng SUMX hoặc AVERAGEX trên VALUES(DimProduct[ProductKey]), quyết định có đưa nhóm không có dữ liệu vào iterator hay không phải khớp định nghĩa nghiệp vụ.

### 13.3. Làm tròn ở bước hiển thị

Các dòng ASP có thể hiển thị 2 chữ số thập phân nhưng Total được tính từ giá trị đầy đủ. Tổng các con số đã làm tròn trên màn hình có thể lệch một lượng nhỏ so với kết quả Total.

Không ROUND từng dòng trước khi cộng nếu không có yêu cầu nghiệp vụ. Hãy giữ độ chính xác trong measure và định dạng ở visual.

## 14. Quy trình điều tra khi Total khác tổng dòng

Khi người dùng báo Total “không khớp”, thực hiện theo thứ tự:

1. **Xác định measure:** measure là SUM, ratio, average, distinct count, balance hay extremum?
2. **Viết định nghĩa nghiệp vụ:** Total cần là tổng doanh thu, tỷ lệ tổng, ASP có trọng số, hay tổng các kết quả nhóm?
3. **Xác nhận grain:** mỗi dòng fact đại diện cho dòng hàng, đơn hàng, khách hàng hay snapshot?
4. **Kiểm tra filter context:** Product/Region/Date nào bị bỏ ở Total và filter nào vẫn còn?
5. **Kiểm tra quan hệ:** dimension có khóa duy nhất, quan hệ đúng hướng và không nhân bản fact không?
6. **Kiểm tra nhóm bị ẩn:** Top N, BLANK, filter visual hoặc Show items with no data.
7. **Tính lại độc lập:** đối chiếu tử số, mẫu số và tập khóa phân biệt.
8. **Kiểm tra Total tùy chỉnh:** nếu dùng SUMX/AVERAGEX/ISINSCOPE, xác nhận iterator đúng grain.
9. **Kiểm tra độ chính xác:** phân biệt sai lệch làm tròn với sai logic.
10. **Tài liệu hóa:** ghi rõ Total được tính theo định nghĩa nào.

Không sửa measure chỉ để Total trùng phép cộng dòng nếu phép cộng đó không đúng về mặt nghiệp vụ.

## 15. Kiểm chứng bằng DAX Query View

DAX Query View giúp xem các measure theo nhóm và ở context tổng.

### 15.1. Kiểm tra theo sản phẩm

~~~dax
EVALUATE
SUMMARIZECOLUMNS (
    DimProduct[ProductCode],
    "Net Sales", [Net Sales],
    "Units Sold", [Units Sold],
    "Net ASP", [Net ASP],
    "Order Count", [Order Count]
)
ORDER BY
    DimProduct[ProductCode]
~~~

Kết quả kỳ vọng:

| ProductCode | Net Sales | Units Sold | Net ASP | Order Count |
|---|---:|---:|---:|---:|
| P01 | 310.000 | 3 | 103.333,33 | 2 |
| P02 | 590.000 | 6 | 98.333,33 | 3 |
| P03 | 150.000 | 1 | 150.000,00 | 1 |

### 15.2. Kiểm tra context tổng

~~~dax
EVALUATE
ROW (
    "Net Sales", [Net Sales],
    "Units Sold", [Units Sold],
    "Net ASP", [Net ASP],
    "Order Count", [Order Count]
)
~~~

Kết quả kỳ vọng:

| Net Sales | Units Sold | Net ASP | Order Count |
|---:|---:|---:|---:|
| 1.050.000 | 10 | 105.000 | 4 |

### 15.3. Kiểm tra các cách tổng hợp ASP

~~~dax
EVALUATE
ROW (
    "Net ASP", [Net ASP],
    "Average Product ASP", [Average Product ASP],
    "Sum of Product ASP", [Sum of Product ASP]
)
~~~

Kết quả kỳ vọng:

| Net ASP | Average Product ASP | Sum of Product ASP |
|---:|---:|---:|
| 105.000 | 117.222,22 | 351.666,66 |

### 15.4. Kiểm tra theo khu vực

~~~dax
EVALUATE
SUMMARIZECOLUMNS (
    DimRegion[RegionName],
    "Net Sales", [Net Sales],
    "Units Sold", [Units Sold],
    "Net ASP", [Net ASP],
    "Order Count", [Order Count]
)
ORDER BY
    DimRegion[RegionName]
~~~

Kết quả kỳ vọng:

| Region | Net Sales | Units | Net ASP | Order Count |
|---|---:|---:|---:|---:|
| North | 702.000 | 6 | 117.000 | 2 |
| South | 348.000 | 4 | 87.000 | 2 |

Truy vấn này chỉ trả hai dòng khu vực. Dùng truy vấn tổng thể ở mục 15.2 để kiểm tra Total: Net Sales 1.050.000, Units 10, Net ASP 105.000 và Order Count 4.

### 15.5. Kiểm tra bằng phép tính độc lập

Với ASP:

\[
Net\ ASP \times Units\ Sold = Net\ Sales
\]

Với distinct count:

- Tạo danh sách OrderID duy nhất toàn bộ context.
- So sánh với hợp các tập OrderID của từng sản phẩm.
- Xác nhận các đơn xuất hiện ở nhiều sản phẩm không bị cộng lặp.

## 16. Các measure mẫu tổng hợp

### 16.1. Measure cơ bản và measure không cộng dồn

~~~dax
Net Sales =
SUM ( FactSales[NetSalesAmount] )
~~~

~~~dax
Units Sold =
SUM ( FactSales[Quantity] )
~~~

~~~dax
Net ASP =
DIVIDE (
    [Net Sales],
    [Units Sold]
)
~~~

~~~dax
Order Count =
DISTINCTCOUNT ( FactSales[OrderID] )
~~~

### 16.2. Average và Sum của ASP sản phẩm

~~~dax
Average Product ASP =
AVERAGEX (
    FILTER (
        VALUES ( DimProduct[ProductKey] ),
        NOT ISBLANK ( CALCULATE ( [Net ASP] ) )
    ),
    CALCULATE ( [Net ASP] )
)
~~~

~~~dax
Sum of Product ASP =
SUMX (
    FILTER (
        VALUES ( DimProduct[ProductKey] ),
        NOT ISBLANK ( CALCULATE ( [Net ASP] ) )
    ),
    CALCULATE ( [Net ASP] )
)
~~~

### 16.3. Measure hiển thị Total theo quy tắc riêng

~~~dax
Net ASP with Average Product Total =
IF (
    ISINSCOPE ( DimProduct[ProductCode] ),
    [Net ASP],
    [Average Product ASP]
)
~~~

Chỉ dùng measure này nếu Total được định nghĩa là trung bình không trọng số giữa các sản phẩm. Nếu mục tiêu là giá bán bình quân trên mỗi đơn vị, dùng [Net ASP].

## 17. Bài tập thực hành

Dùng dữ liệu FactSales ở mục 2. Grain là một dòng trên một dòng sản phẩm trong đơn. DiscountAmount là số dương cần trừ khỏi GrossAmount. Các đơn O1001 và O1004 chứa nhiều sản phẩm.

### Bài 1 — Hiểu Total

1. Vì sao Power BI tính lại measure tại dòng Total?
2. Filter Product của từng dòng có còn ở grand total không?
3. Những filter nào khác vẫn có thể tác động đến Total?
4. Vì sao không thể kết luận Total sai chỉ vì nó khác tổng các dòng?

### Bài 2 — Tính ASP

1. Tính Net Sales và Units Sold cho từng sản phẩm.
2. Tính Net ASP từng sản phẩm.
3. Tính Net ASP toàn bộ.
4. So sánh tổng ASP từng sản phẩm với Net ASP toàn bộ.
5. Giải thích vì sao hai kết quả khác nhau.

### Bài 3 — DISTINCTCOUNT

1. Tính Order Count theo từng sản phẩm.
2. Cộng ba kết quả.
3. Tính số đơn phân biệt toàn bộ.
4. Xác định đơn nào xuất hiện trong nhiều nhóm.
5. Giải thích vì sao Total là 4 thay vì 6.

### Bài 4 — Tỷ trọng doanh thu

Viết measure Product Sales Share bằng DIVIDE và CALCULATE/REMOVEFILTERS. Tính tỷ trọng P01, P02, P03 và giải thích vì sao Total bằng 100%.

### Bài 5 — Trung bình các nhóm

Viết measure Average Product ASP dùng AVERAGEX. Tính kết quả và giải thích vì sao đây không phải ASP có trọng số toàn bộ.

### Bài 6 — Tổng các giá trị nhóm

Viết measure Sum of Product ASP dùng SUMX trên VALUES(DimProduct[ProductKey]). Nêu kết quả và trường hợp nghiệp vụ nào thực sự cần chỉ tiêu này.

### Bài 7 — ISINSCOPE và HASONEVALUE

1. Viết measure kiểm tra ProductCode đang ở cấp hàng hay không.
2. Giải thích trường hợp slicer chỉ chọn một sản phẩm ở grand total.
3. Vì sao HASONEVALUE có thể TRUE trong khi ISINSCOPE là FALSE?
4. Khi nào dùng SELECTEDVALUE?

### Bài 8 — Chẩn đoán Total không khớp

Một matrix hiển thị Net Sales theo sản phẩm, nhưng Total lớn hơn tổng ba dòng đang nhìn thấy. Lập danh sách kiểm tra gồm:

- Loại measure.
- Top N và visual filters.
- Sản phẩm BLANK/ẩn.
- Quan hệ dimension-fact.
- RLS và slicer.
- Làm tròn số.
- DAX Query View.

## 18. Gợi ý tự đối chiếu

### Bài 1

Measure được đánh giá lại trong filter context của từng ô. Tại grand total, bộ lọc riêng của từng Product row không còn, nhưng các slicer, filter trang/báo cáo, visual context và RLS vẫn có thể còn hiệu lực. Total khác tổng dòng là hành vi bình thường đối với measure không cộng dồn.

### Bài 2

| Product | Net Sales | Units | Net ASP |
|---|---:|---:|---:|
| P01 | 310.000 | 3 | 103.333,33 |
| P02 | 590.000 | 6 | 98.333,33 |
| P03 | 150.000 | 1 | 150.000 |
| **Total** | **1.050.000** | **10** | **105.000** |

Tổng ASP sản phẩm là 351.666,66. Net ASP toàn bộ là 1.050.000 / 10 = 105.000. Từng sản phẩm có số lượng khác nhau nên ASP toàn bộ phải được trọng số theo Quantity.

### Bài 3

- P01: O1001, O1002 → 2 đơn.
- P02: O1001, O1003, O1004 → 3 đơn.
- P03: O1004 → 1 đơn.
- Tổng các dòng = 6.
- Distinct OrderID toàn bộ = O1001, O1002, O1003, O1004 → 4.

O1001 xuất hiện ở P01/P02; O1004 xuất hiện ở P02/P03. DISTINCTCOUNT ở Total đếm mỗi OrderID một lần.

### Bài 4

~~~dax
Product Sales Share =
VAR ProductSales =
    [Net Sales]
VAR AllProductSales =
    CALCULATE (
        [Net Sales],
        REMOVEFILTERS ( DimProduct )
    )
RETURN
    DIVIDE ( ProductSales, AllProductSales )
~~~

- P01: 310.000 / 1.050.000 = 29,5238%.
- P02: 590.000 / 1.050.000 = 56,1905%.
- P03: 150.000 / 1.050.000 = 14,2857%.
- Total: 100%.

### Bài 5

~~~dax
Average Product ASP =
AVERAGEX (
    FILTER (
        VALUES ( DimProduct[ProductKey] ),
        NOT ISBLANK ( CALCULATE ( [Net ASP] ) )
    ),
    CALCULATE ( [Net ASP] )
)
~~~

Kết quả khoảng 117.222,22. Đây là trung bình không trọng số giữa ba ASP sản phẩm.

### Bài 6

~~~dax
Sum of Product ASP =
SUMX (
    FILTER (
        VALUES ( DimProduct[ProductKey] ),
        NOT ISBLANK ( CALCULATE ( [Net ASP] ) )
    ),
    CALCULATE ( [Net ASP] )
)
~~~

Kết quả khoảng 351.666,66. Chỉ dùng nếu cần tổng số học ASP theo sản phẩm; không dùng thay Net ASP toàn bộ.

### Bài 7

~~~dax
Product Scope Check =
IF (
    ISINSCOPE ( DimProduct[ProductCode] ),
    "Product row",
    "Outside product row"
)
~~~

Slicer có thể giới hạn ProductCode còn một giá trị ở grand total. Khi đó HASONEVALUE có thể TRUE nhưng ProductCode không phải cấp nhóm của visual nên ISINSCOPE là FALSE. SELECTEDVALUE dùng để lấy giá trị duy nhất trong context, không dùng thay kiểm tra cấp hiển thị.

### Bài 8

Kiểm tra loại measure trước; nếu là tỷ lệ, ASP hoặc distinct count thì Total có thể được tính lại. Sau đó kiểm tra Top N/visual filters, nhóm BLANK hoặc bị ẩn, quan hệ có nhân bản fact, filter từ slicer, RLS và sai lệch làm tròn. Chạy SUMMARIZECOLUMNS để xem measure theo Product và ROW để xem context tổng. Nếu Net Sales là SUM additive, xác nhận các nhóm có bao phủ toàn bộ fact trong cùng filter context hay không.

## Ghi nhớ để áp dụng

Dòng Total trong Power BI là kết quả measure được tính lại trong filter context tổng. Với measure cộng được, Total thường bằng tổng nhóm khi các nhóm bao phủ đầy đủ và không chồng lấn. Với ASP, tỷ lệ, average, DISTINCTCOUNT và số dư, Total phải theo định nghĩa nghiệp vụ của chính measure.

Trước khi sửa công thức, hãy hỏi: **Total đang trả lời câu hỏi nào? Có cần tổng các giá trị nhóm hay cần tính lại chỉ tiêu trên toàn bộ dữ liệu? Các nhóm có giao nhau không? Tử số và mẫu số có cùng filter context không? Có nhóm bị ẩn bởi filter hoặc Top N không?**

Chỉ dùng SUMX, AVERAGEX hoặc ISINSCOPE khi có yêu cầu nghiệp vụ rõ ràng về cách tổng hợp nhóm. Giữ measure cơ bản đúng định nghĩa, đặt tên rõ cho các biến thể Total và kiểm chứng bằng DAX Query View cùng dữ liệu nguồn.
