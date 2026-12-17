# Tính giá bán bình quân có trọng số bằng tổng doanh thu chia tổng số lượng

## Mục tiêu bài học

Khi phân tích giá bán, một câu hỏi thường gặp là: “Trung bình mỗi đơn vị sản phẩm được bán với giá bao nhiêu?”. Một cách tính dễ viết nhưng thường sai là lấy trung bình cộng cột UnitPrice. Cách này cho mỗi dòng bán hàng trọng số như nhau, dù một dòng bán một sản phẩm còn dòng khác bán hàng trăm sản phẩm.

Giá bán bình quân có trọng số phải phản ánh số lượng thực tế đã bán. Công thức cốt lõi là:

\[
Weighted\ ASP = \frac{Total\ Revenue}{Total\ Quantity}
\]

Trong Power BI, hãy xây dựng tử số và mẫu số thành các measure rồi chia bằng `DIVIDE`. Khi người dùng lọc theo sản phẩm, tháng, khu vực hoặc kênh, cả doanh thu và số lượng đều được tính lại trong cùng filter context.

Bài học này hướng dẫn **tính giá bán bình quân có trọng số bằng tổng doanh thu chia tổng số lượng**, phân biệt giá bình quân trước và sau giảm giá, so sánh với trung bình cộng, xử lý filter context và kiểm tra kết quả bằng dữ liệu mẫu.

Sau bài học, bạn có thể:

- Giải thích vì sao giá bán bình quân cần trọng số theo số lượng.
- Phân biệt Gross ASP và Net ASP.
- Xây dựng measure doanh thu, số lượng và giá bán bình quân bằng DAX.
- Dùng `DIVIDE` để xử lý mẫu số bằng 0.
- Hiểu vì sao tổng của visual phải được tính lại từ tổng doanh thu chia tổng số lượng.
- So sánh kết quả theo sản phẩm, khu vực và thời gian.
- Nhận diện lỗi khi dùng `AVERAGE(UnitPrice)` hoặc trung bình cộng các ASP theo nhóm.
- Xác định cách xử lý giảm giá, hàng trả lại, đơn vị tính, thuế và phí vận chuyển.
- Đối soát measure với dữ liệu nguồn và kiểm tra chất lượng dữ liệu.

Bài thuộc chương **Mẫu tính DAX** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Dữ liệu minh họa:** Bảng Sales có 5 dòng, mỗi dòng là một dòng bán hàng của một sản phẩm. Quantity là số đơn vị bán; UnitPrice, GrossAmount, DiscountAmount và NetSalesAmount dùng VND. GrossAmount = Quantity × UnitPrice; NetSalesAmount = GrossAmount − DiscountAmount. Thuế và phí vận chuyển không nằm trong doanh thu của ví dụ. Đây là định nghĩa KPI học tập; khi triển khai cần dùng định nghĩa đã được doanh nghiệp phê duyệt.

## 1. Giá bán bình quân có trọng số là gì?

### 1.1. Trung bình cộng không phản ánh số lượng bán

Giả sử có hai dòng bán cùng một sản phẩm:

| Dòng | Số lượng | Đơn giá | Doanh thu |
|---|---:|---:|---:|
| A | 1 | 100.000 | 100.000 |
| B | 9 | 200.000 | 1.800.000 |
| **Tổng** | **10** | | **1.900.000** |

Trung bình cộng của hai đơn giá:

\[
(100.000 + 200.000) / 2 = 150.000
\]

Nhưng giá bán bình quân thực tế trên mỗi đơn vị:

\[
1.900.000 / 10 = 190.000
\]

Dòng B chiếm 9 trong 10 đơn vị bán ra, vì vậy giá 200.000 phải có trọng số lớn hơn giá 100.000. Trung bình cộng 150.000 bỏ qua sự khác biệt về số lượng.

### 1.2. Công thức tổng quát

Với mỗi dòng bán hàng \(i\):

- \(q_i\): số lượng bán.
- \(p_i\): đơn giá áp dụng.
- \(r_i = q_i \times p_i\): doanh thu dòng hàng.

Giá bán bình quân có trọng số:

\[
Weighted\ ASP =
\frac{\sum_i(q_i \times p_i)}{\sum_i q_i}
=
\frac{\sum_i r_i}{\sum_i q_i}
\]

Trọng số của mỗi dòng là số lượng \(q_i\), không phải số dòng hoặc số đơn hàng.

### 1.3. Khi nào cần dùng chỉ tiêu này?

Giá bán bình quân có trọng số thường được dùng để:

- Theo dõi mức giá thực tế trung bình trên mỗi đơn vị bán.
- So sánh giá giữa các tháng, khu vực, cửa hàng hoặc kênh.
- Đánh giá tác động của cơ cấu sản phẩm lên giá bán.
- Theo dõi hiệu quả khuyến mại và giảm giá.
- Phân tích thay đổi giá bán theo nhóm khách hàng hoặc phân khúc.
- Làm đầu vào cho kế hoạch doanh thu khi có dự báo sản lượng.

Chỉ tiêu này chỉ có ý nghĩa khi tử số và mẫu số cùng phạm vi dữ liệu, cùng đơn vị tiền tệ và cùng quy tắc nghiệp vụ.

## 2. Phân biệt Gross ASP và Net ASP

Từ “doanh thu” có thể mang nhiều định nghĩa. Trước khi viết DAX, cần thống nhất dùng doanh thu trước giảm giá hay doanh thu sau giảm giá.

### 2.1. Gross ASP — giá bình quân trước giảm giá

Gross ASP dùng doanh thu trước giảm giá:

\[
Gross\ ASP =
\frac{Gross\ Sales}{Units\ Sold}
\]

Trong ví dụ:

- Gross Sales = tổng Quantity × UnitPrice.
- Units Sold = tổng Quantity.

Chỉ tiêu cho biết giá bán theo đơn giá trước khi trừ discount.

### 2.2. Net ASP — giá bình quân sau giảm giá

Net ASP dùng doanh thu sau giảm giá:

\[
Net\ ASP =
\frac{Net\ Sales}{Units\ Sold}
\]

Trong ví dụ:

\[
Net\ Sales = Gross\ Sales - Discount\ Amount
\]

Net ASP phản ánh số tiền bán thuần trên mỗi đơn vị sau khi trừ khoản giảm giá được định nghĩa trong KPI.

### 2.3. Bảng chọn chỉ tiêu

| Mục tiêu phân tích | Tử số | Mẫu số |
|---|---|---|
| Giá bình quân trước giảm giá | Gross Sales | Units Sold |
| Giá bình quân sau giảm giá | Net Sales | Units Sold |
| Giá bình quân sau hoàn tiền | Net revenue sau hoàn tiền | Số lượng thuần theo quy tắc trả hàng |
| Giá niêm yết bình quân | Tổng giá niêm yết × số lượng | Tổng số lượng |
| Giá bán bình quân theo đơn | Net Sales | Số đơn phân biệt |

Giá bán bình quân theo đơn là Average Order Value (AOV), không phải ASP. ASP chia cho số lượng đơn vị sản phẩm; AOV chia cho số đơn hàng.

### 2.4. Ghi rõ định nghĩa trong tên measure

Không đặt tên chung chung là Average Price nếu báo cáo có thể chứa cả giá trước và sau giảm giá.

Nên đặt:

- `Gross Weighted ASP`.
- `Net Weighted ASP`.
- `Average Order Value`.

Mô tả measure nên ghi rõ thuế, phí vận chuyển, hàng trả lại và discount nào được tính vào tử số.

## 3. Bộ dữ liệu thực hành

Tạo bảng Sales trong Power BI bằng Enter Data hoặc nạp từ CSV.

| Cột | Kiểu dữ liệu | Ý nghĩa |
|---|---|---|
| OrderID | Text | Mã đơn hàng |
| SaleDate | Date | Ngày bán |
| Product | Text | Mã/tên sản phẩm |
| Region | Text | Khu vực |
| Quantity | Whole Number | Số lượng bán |
| UnitPrice | Decimal Number | Đơn giá trước giảm giá |
| GrossAmount | Decimal Number | Quantity × UnitPrice |
| DiscountAmount | Decimal Number | Giảm giá cấp dòng |

Dữ liệu giả định:

| OrderID | SaleDate | Product | Region | Quantity | UnitPrice | GrossAmount | DiscountAmount |
|---|---|---|---|---:|---:|---:|---:|
| O1001 | 05/01/2026 | P01 | North | 2 | 100.000 | 200.000 | 10.000 |
| O1002 | 06/01/2026 | P01 | North | 1 | 120.000 | 120.000 | 0 |
| O1003 | 02/02/2026 | P02 | South | 3 | 80.000 | 240.000 | 12.000 |
| O1004 | 05/02/2026 | P02 | South | 2 | 90.000 | 180.000 | 18.000 |
| O1005 | 10/02/2026 | P03 | North | 1 | 150.000 | 150.000 | 0 |

### 3.1. Tính NetSalesAmount theo từng dòng

\[
NetSalesAmount = GrossAmount - DiscountAmount
\]

| OrderID | Product | Quantity | GrossAmount | DiscountAmount | NetSalesAmount |
|---|---|---:|---:|---:|---:|
| O1001 | P01 | 2 | 200.000 | 10.000 | 190.000 |
| O1002 | P01 | 1 | 120.000 | 0 | 120.000 |
| O1003 | P02 | 3 | 240.000 | 12.000 | 228.000 |
| O1004 | P02 | 2 | 180.000 | 18.000 | 162.000 |
| O1005 | P03 | 1 | 150.000 | 0 | 150.000 |
| **Tổng** | | **9** | **890.000** | **40.000** | **850.000** |

### 3.2. Bộ số đối soát

| Chỉ tiêu | Kết quả |
|---|---:|
| Số dòng bán hàng | 5 |
| Số đơn phân biệt | 5 |
| Tổng số lượng | 9 |
| Gross Sales | 890.000 VND |
| Discount Amount | 40.000 VND |
| Net Sales | 850.000 VND |
| Gross Weighted ASP | 98.888,89 VND/đơn vị |
| Net Weighted ASP | 94.444,44 VND/đơn vị |

Tính bằng tay:

\[
Gross\ ASP = 890.000 / 9 = 98.888,89
\]

\[
Net\ ASP = 850.000 / 9 = 94.444,44
\]

Giữ độ chính xác đầy đủ trong phép tính. Làm tròn khi định dạng hiển thị hoặc ở bước nghiệp vụ đã quy định.

## 4. Xây dựng các measure nền tảng trong DAX

Trước tiên, tạo các measure cơ bản. Mỗi đoạn code sau là một measure riêng trong Power BI.

### 4.1. Gross Sales

Nếu bảng fact đã có cột GrossAmount được tính và kiểm tra ở cấp dòng:

~~~dax
Gross Sales =
SUM ( Sales[GrossAmount] )
~~~

Nếu nguồn chỉ có Quantity và UnitPrice, có thể tính doanh thu dòng bằng SUMX:

~~~dax
Gross Sales =
SUMX (
    Sales,
    Sales[Quantity] * Sales[UnitPrice]
)
~~~

SUMX lặp qua các dòng trong Sales, tính Quantity × UnitPrice cho từng dòng rồi cộng các kết quả. Chọn một cách theo cấu trúc dữ liệu; không cộng đồng thời GrossAmount và kết quả SUMX vì sẽ nhân đôi doanh thu.

### 4.2. Discount Amount

~~~dax
Discount Amount =
SUM ( Sales[DiscountAmount] )
~~~

Công thức giả định DiscountAmount được lưu dưới dạng số dương cần trừ khỏi Gross Sales. Nếu hệ thống nguồn lưu discount là số âm, phải thống nhất lại dấu trước khi dùng measure.

### 4.3. Net Sales

~~~dax
Net Sales =
[Gross Sales] - [Discount Amount]
~~~

Nếu fact đã có NetSalesAmount được tính và đối soát ở cấp dòng, có thể dùng:

~~~dax
Net Sales =
SUM ( Sales[NetSalesAmount] )
~~~

Chỉ chọn một cách định nghĩa. Nếu NetSalesAmount đã trừ discount, không trừ Discount Amount thêm lần nữa.

### 4.4. Units Sold

~~~dax
Units Sold =
SUM ( Sales[Quantity] )
~~~

Quantity phải cùng đơn vị đo. Không cộng số chiếc, kg, lít hoặc bộ vào một tổng số lượng chung nếu không có quy tắc chuyển đổi đơn vị.

## 5. Viết measure giá bán bình quân có trọng số

### 5.1. Gross Weighted ASP

~~~dax
Gross Weighted ASP =
DIVIDE (
    [Gross Sales],
    [Units Sold]
)
~~~

Tử số là tổng doanh thu trước giảm giá; mẫu số là tổng số lượng. Với bộ dữ liệu mẫu:

\[
890.000 / 9 = 98.888,89
\]

### 5.2. Net Weighted ASP

~~~dax
Net Weighted ASP =
DIVIDE (
    [Net Sales],
    [Units Sold]
)
~~~

Với bộ dữ liệu mẫu:

\[
850.000 / 9 = 94.444,44
\]

Đây là giá bán thuần bình quân trên mỗi đơn vị sau khi trừ discount.

### 5.3. Dùng VAR để làm rõ tử số và mẫu số

Nếu muốn tách các bước tính:

~~~dax
Net Weighted ASP =
VAR RevenueValue =
    [Net Sales]
VAR QuantityValue =
    [Units Sold]
VAR AverageValue =
    DIVIDE ( RevenueValue, QuantityValue )
RETURN
    AverageValue
~~~

RevenueValue và QuantityValue được đánh giá trong filter context hiện tại. Measure trả về tỷ lệ giữa hai giá trị đó.

### 5.4. Vì sao dùng DIVIDE?

Không dùng phép chia trực tiếp nếu mẫu số có thể bằng 0:

~~~dax
Net Weighted ASP =
DIVIDE (
    [Net Sales],
    [Units Sold]
)
~~~

DIVIDE trả BLANK khi mẫu số bằng 0 hoặc BLANK nếu không truyền kết quả thay thế. Điều này giúp tránh lỗi chia cho 0 và tránh hiển thị một giá bán bình quân giả khi không có đơn vị bán.

Có thể truyền đối số thứ ba nếu nghiệp vụ yêu cầu, nhưng không tự động dùng 0. Giá bán bình quân bằng 0 có ý nghĩa khác với trường hợp không có số lượng để tính.

### 5.5. Định dạng measure

Chọn measure trong Model view hoặc Measure tools:

- Format: Currency hoặc Decimal Number theo chuẩn báo cáo.
- Currency symbol: VND hoặc ký hiệu được doanh nghiệp sử dụng.
- Decimal places: thường 0 hoặc 2 tùy mức độ chi tiết.
- Display folder: có thể gom các measure ASP vào nhóm Giá bán bình quân.
- Description: ghi rõ Gross hay Net, có/không gồm discount, thuế và hàng trả lại.

Không nhân measure với 100. ASP là giá trị tiền trên một đơn vị, không phải tỷ lệ phần trăm.

## 6. Vì sao AVERAGE(UnitPrice) cho kết quả sai?

### 6.1. Trung bình đơn giá theo số dòng

Có thể viết:

~~~dax
Average Unit Price - Wrong =
AVERAGE ( Sales[UnitPrice] )
~~~

Với dữ liệu mẫu:

\[
(100.000 + 120.000 + 80.000 + 90.000 + 150.000) / 5
= 108.000
\]

Kết quả 108.000 cho mỗi dòng trọng số như nhau. Nhưng các dòng có số lượng 1, 2 hoặc 3 đơn vị khác nhau.

### 6.2. So sánh hai cách tính

| Cách tính | Công thức | Kết quả |
|---|---|---:|
| Trung bình cộng đơn giá theo dòng | AVERAGE(UnitPrice) | 108.000 |
| Gross ASP có trọng số | Gross Sales / Units Sold | 98.888,89 |
| Net ASP có trọng số | Net Sales / Units Sold | 94.444,44 |

108.000 không phải giá bình quân trên mỗi đơn vị đã bán trong bộ dữ liệu.

### 6.3. AVERAGE không sai trong mọi trường hợp

AVERAGE(UnitPrice) có thể phù hợp nếu câu hỏi thực sự là: “Đơn giá trung bình của một dòng báo giá là bao nhiêu?” hoặc “Giá niêm yết trung bình giữa các bản ghi sản phẩm là bao nhiêu?” khi mỗi bản ghi có trọng số ngang nhau.

Nhưng nếu câu hỏi là “Khách hàng thực tế trả trung bình bao nhiêu cho mỗi đơn vị đã mua?”, hãy dùng doanh thu chia số lượng theo đúng định nghĩa Gross hoặc Net.

### 6.4. Không lấy trung bình các ASP theo nhóm để tạo ASP tổng

Giả sử mỗi sản phẩm có một ASP riêng. Trung bình cộng các ASP sản phẩm không cho ASP chung nếu số lượng bán giữa các sản phẩm khác nhau.

ASP toàn bộ phải tính từ:

\[
\frac{\text{Tổng doanh thu của mọi sản phẩm}}
{\text{Tổng số lượng của mọi sản phẩm}}
\]

Không lấy:

\[
\frac{ASP_{P01} + ASP_{P02} + ASP_{P03}}{3}
\]

trừ khi mục tiêu nghiệp vụ thật sự là “trung bình không trọng số của ASP giữa các sản phẩm”.

## 7. Kết quả theo sản phẩm

Với dữ liệu mẫu:

| Product | Units Sold | Gross Sales | Net Sales | Gross ASP | Net ASP |
|---|---:|---:|---:|---:|---:|
| P01 | 3 | 320.000 | 310.000 | 106.666,67 | 103.333,33 |
| P02 | 5 | 420.000 | 390.000 | 84.000,00 | 78.000,00 |
| P03 | 1 | 150.000 | 150.000 | 150.000,00 | 150.000,00 |
| **Tổng** | **9** | **890.000** | **850.000** | **98.888,89** | **94.444,44** |

Dòng Total không phải trung bình cộng của ba dòng ASP. Power BI đánh giá lại measure trong filter context tổng:

\[
850.000 / 9 = 94.444,44
\]

Nếu lấy trung bình cộng Net ASP của ba sản phẩm:

\[
(103.333,33 + 78.000 + 150.000) / 3
= 110.444,44
\]

Kết quả 110.444,44 là trung bình không trọng số của ba ASP sản phẩm, không phải Net ASP của toàn bộ đơn vị đã bán.

### 7.1. Tạo visual theo sản phẩm

Trong Report view:

1. Thêm Table visual.
2. Kéo Sales[Product] vào Rows/Columns của visual.
3. Thêm [Units Sold].
4. Thêm [Gross Sales] và [Net Sales].
5. Thêm [Gross Weighted ASP] và [Net Weighted ASP].
6. Bật Total để kiểm tra kết quả tổng.

Khi lọc một sản phẩm, cả doanh thu và số lượng đều thay đổi; measure tự tính lại tỷ số trong context đó.

## 8. Kết quả theo khu vực và thời gian

### 8.1. Theo khu vực

| Region | Units Sold | Gross Sales | Net Sales | Gross ASP | Net ASP |
|---|---:|---:|---:|---:|---:|
| North | 4 | 470.000 | 460.000 | 117.500 | 115.000 |
| South | 5 | 420.000 | 390.000 | 84.000 | 78.000 |
| **Tổng** | **9** | **890.000** | **850.000** | **98.888,89** | **94.444,44** |

Nếu lấy trung bình cộng Net ASP của hai khu vực:

\[
(115.000 + 78.000) / 2 = 96.500
\]

Kết quả 96.500 không bằng Net ASP toàn bộ 94.444,44 vì North có 4 đơn vị và South có 5 đơn vị.

### 8.2. Theo tháng

| Tháng | Units Sold | Gross Sales | Net Sales | Gross ASP | Net ASP |
|---|---:|---:|---:|---:|---:|
| 01/2026 | 3 | 320.000 | 310.000 | 106.666,67 | 103.333,33 |
| 02/2026 | 6 | 570.000 | 540.000 | 95.000,00 | 90.000,00 |
| **Tổng** | **9** | **890.000** | **850.000** | **98.888,89** | **94.444,44** |

Tháng 2 có nhiều đơn vị bán hơn tháng 1, vì vậy ASP tổng phải dựa trên doanh thu và số lượng của cả hai tháng.

### 8.3. Filter context quyết định phạm vi tử số và mẫu số

Nếu người dùng chọn:

- Product = P01: Net ASP = 310.000 / 3 = 103.333,33.
- Region = South: Net ASP = 390.000 / 5 = 78.000.
- Month = 01/2026: Net ASP = 310.000 / 3 = 103.333,33.
- Không chọn bộ lọc: Net ASP = 850.000 / 9 = 94.444,44.

Cùng một measure hoạt động trong nhiều visual và slicer vì Power BI tính cả hai measure thành phần trong cùng filter context.

## 9. Kiểm tra kết quả bằng DAX Query View

DAX Query View cho phép kiểm tra measure theo nhóm mà không cần tạo visual tạm.

### 9.1. Kiểm tra tổng thể

~~~dax
EVALUATE
ROW (
    "Units Sold", [Units Sold],
    "Gross Sales", [Gross Sales],
    "Net Sales", [Net Sales],
    "Gross ASP", [Gross Weighted ASP],
    "Net ASP", [Net Weighted ASP]
)
~~~

Kết quả kỳ vọng:

| Units Sold | Gross Sales | Net Sales | Gross ASP | Net ASP |
|---:|---:|---:|---:|---:|
| 9 | 890.000 | 850.000 | 98.888,89 | 94.444,44 |

### 9.2. Kiểm tra theo sản phẩm

~~~dax
EVALUATE
SUMMARIZECOLUMNS (
    Sales[Product],
    "Units", [Units Sold],
    "Gross", [Gross Sales],
    "Net", [Net Sales],
    "Gross ASP", [Gross Weighted ASP],
    "Net ASP", [Net Weighted ASP]
)
ORDER BY
    Sales[Product]
~~~

Dùng kết quả để đối chiếu với bảng sản phẩm ở mục 7.

### 9.3. Kiểm tra theo khu vực

~~~dax
EVALUATE
SUMMARIZECOLUMNS (
    Sales[Region],
    "Units", [Units Sold],
    "Net Sales", [Net Sales],
    "Net ASP", [Net Weighted ASP]
)
ORDER BY
    Sales[Region]
~~~

Kết quả cần có North: 4 đơn vị, Net Sales 460.000, Net ASP 115.000; South: 5 đơn vị, Net Sales 390.000, Net ASP 78.000.

### 9.4. Kiểm tra phép nhân ngược

Một kiểm tra hữu ích là nhân ASP với số lượng để xem có quay về doanh thu không:

~~~dax
Net ASP Reconciliation =
VAR RebuiltRevenue =
    [Net Weighted ASP] * [Units Sold]
RETURN
    [Net Sales] - RebuiltRevenue
~~~

Kết quả kỳ vọng bằng 0 khi Units Sold khác 0 và các measure cùng phạm vi. Nếu dùng số thập phân hoặc kiểu floating point, có thể xuất hiện sai số rất nhỏ; dùng ngưỡng kiểm tra phù hợp thay vì yêu cầu so sánh chính xác tuyệt đối trong mọi mô hình.

## 10. Xử lý giảm giá và các thành phần doanh thu

### 10.1. Discount cấp dòng

Trong bộ dữ liệu, DiscountAmount thuộc từng dòng bán hàng:

\[
NetSalesAmount_i = GrossAmount_i - DiscountAmount_i
\]

Sau đó:

\[
Net\ ASP =
\frac{\sum_i NetSalesAmount_i}{\sum_i Quantity_i}
\]

Đây là cách tính đúng nếu discount đã được phân bổ về từng dòng và không bị ghi lặp.

### 10.2. Discount cấp đơn

Nếu nguồn lưu một khoản giảm giá chung ở cấp đơn nhưng lặp trên mọi dòng hàng, không cộng cột đó trực tiếp trong FactSales ở mức dòng. Ví dụ đơn có hai dòng, discount cấp đơn 20.000 bị lặp trên cả hai dòng sẽ bị cộng thành 40.000.

Có thể:

- Lưu discount cấp đơn trong FactOrder với một dòng mỗi đơn.
- Phân bổ discount xuống từng dòng theo quy tắc đã phê duyệt.
- Tính Net Sales từ bảng đúng grain hoặc từ một measure phân bổ rõ ràng.

Không lấy một giá trị cấp đơn rồi trừ nhiều lần khỏi doanh thu dòng.

### 10.3. Thuế và phí vận chuyển

Cần quyết định doanh thu trong KPI có bao gồm:

- VAT hoặc thuế bán hàng.
- Phí vận chuyển.
- Phụ phí.
- Phí lắp đặt.
- Khoản hoàn tiền.
- Khoản giảm giá hoặc voucher do doanh nghiệp tài trợ.

Nếu tử số gồm cả phí vận chuyển nhưng mẫu số chỉ là số sản phẩm, ASP sẽ tăng bởi một thành phần không phải giá sản phẩm. Điều đó có thể đúng cho một KPI “doanh thu trên đơn vị hàng giao” nhưng thường không phải giá bán sản phẩm.

### 10.4. Tiền tệ và tỷ giá

Không cộng doanh thu VND với USD hoặc EUR rồi chia cho tổng số lượng. Trước khi tính ASP đa tiền tệ:

1. Chọn đồng tiền báo cáo.
2. Xác định tỷ giá áp dụng và ngày tỷ giá.
3. Quy đổi doanh thu về cùng đồng tiền.
4. Xác nhận quy tắc xử lý làm tròn.
5. Chỉ sau đó mới chia cho tổng số lượng.

Nếu sản phẩm có đơn vị đo khác nhau, cần chuẩn hóa về cùng đơn vị hoặc tính ASP riêng theo từng nhóm đơn vị.

## 11. Hàng trả lại, số lượng bằng 0 và dữ liệu ngoại lệ

### 11.1. Hàng trả lại

Hàng trả lại có thể được ghi bằng Quantity âm và NetSalesAmount âm. Cần xác định KPI đang đo:

- **Giá bán trên hàng đã bán:** chỉ lấy các dòng bán hợp lệ, loại dòng trả hàng khỏi cả tử số và mẫu số.
- **Giá bán thuần sau trả hàng:** cộng doanh thu sau hoàn tiền và số lượng thuần sau trả hàng theo cùng quy tắc.
- **Giá bán gốc tại thời điểm bán:** dùng giá giao dịch bán ban đầu; không để dòng trả hàng làm thay đổi giá lịch sử của đơn bán.

Không chỉ loại Quantity âm mà giữ nguyên tiền hoàn lại, hoặc ngược lại. Tử số và mẫu số phải cùng phạm vi nghiệp vụ.

### 11.2. Mẫu số bằng 0

Nếu không có đơn vị bán trong filter context, ASP không xác định. `DIVIDE([Net Sales], [Units Sold])` trả BLANK theo mặc định.

Không thay BLANK bằng 0 nếu người xem có thể hiểu 0 là đã bán hàng miễn phí. “Không có dữ liệu để tính” và “giá bán bằng 0” là hai trạng thái khác nhau.

### 11.3. Số lượng âm hoặc bằng 0

- Quantity âm có thể là trả hàng, điều chỉnh hoặc đảo giao dịch.
- Quantity bằng 0 có thể là dòng phí hoặc điều chỉnh không gắn số lượng.
- Quantity thập phân có thể hợp lệ với kg, lít hoặc mét.

Phải xác định ý nghĩa trước khi đưa các dòng này vào ASP. Không xóa ngoại lệ chỉ để công thức cho ra một giá trị đẹp.

### 11.4. Hàng tặng hoặc giá bằng 0

Hàng tặng có thể có Quantity dương nhưng doanh thu bằng 0. Nếu mục tiêu là giá thực thu trên toàn bộ đơn vị được giao, hàng tặng nên được tính vào mẫu số và làm giảm ASP. Nếu KPI chỉ đo đơn vị bán có thu tiền, cần lọc cả tử số và mẫu số theo một trạng thái nghiệp vụ rõ ràng.

### 11.5. Dữ liệu thiếu hoặc sai kiểu

Kiểm tra:

- Quantity có null hoặc text không?
- UnitPrice có âm hoặc sai đơn vị không?
- GrossAmount có khớp Quantity × UnitPrice không?
- DiscountAmount có lớn hơn GrossAmount không?
- NetSalesAmount có bị trừ discount hai lần không?
- CurrencyCode có thống nhất không?
- Các dòng hủy đơn có bị tính vào doanh thu không?

Chỉ đưa các dòng đạt điều kiện vào measure theo quy tắc đã xác nhận.

## 12. Những biến thể DAX thường dùng

### 12.1. ASP chỉ tính đơn bán hoàn tất

Giả sử bảng có cột Status và chỉ đơn Completed được tính:

~~~dax
Completed Net Sales =
CALCULATE (
    [Net Sales],
    Sales[Status] = "Completed"
)
~~~

~~~dax
Completed Units =
CALCULATE (
    [Units Sold],
    Sales[Status] = "Completed"
)
~~~

~~~dax
Completed Net ASP =
DIVIDE (
    [Completed Net Sales],
    [Completed Units]
)
~~~

Điều kiện trạng thái phải áp dụng giống nhau cho tử số và mẫu số. Không lọc doanh thu theo Completed nhưng lại lấy số lượng của cả đơn Cancelled.

### 12.2. ASP chỉ tính hàng có thu tiền

Nếu nghiệp vụ loại hàng tặng khỏi KPI, cần có cờ/loại dòng được quản lý, ví dụ IsPaidUnit:

~~~dax
Paid Net Sales =
CALCULATE (
    [Net Sales],
    Sales[IsPaidUnit] = TRUE ()
)
~~~

~~~dax
Paid Units =
CALCULATE (
    [Units Sold],
    Sales[IsPaidUnit] = TRUE ()
)
~~~

~~~dax
Paid Net ASP =
DIVIDE (
    [Paid Net Sales],
    [Paid Units]
)
~~~

Không suy ra hàng tặng chỉ từ UnitPrice = 0 nếu nguồn có thể có chiết khấu 100%, điều chỉnh hoặc cách ghi khác. Dùng trạng thái nghiệp vụ được xác nhận.

### 12.3. ASP so với kỳ trước

Khi có bảng Date liên tục và quan hệ active tới SaleDate:

~~~dax
Net ASP Previous Month =
CALCULATE (
    [Net Weighted ASP],
    DATEADD ( 'Date'[Date], -1, MONTH )
)
~~~

~~~dax
Net ASP MoM Change =
[Net Weighted ASP] - [Net ASP Previous Month]
~~~

~~~dax
Net ASP MoM % =
DIVIDE (
    [Net ASP MoM Change],
    [Net ASP Previous Month]
)
~~~

Measure này tính ASP trong tháng trước từ doanh thu và số lượng của tháng trước. Không lấy trung bình các ASP ngày/tháng để tạo chỉ tiêu kỳ trước.

### 12.4. So sánh ASP với kế hoạch

Nếu có measure Plan Revenue và Plan Units:

~~~dax
Plan ASP =
DIVIDE (
    [Plan Revenue],
    [Plan Units]
)
~~~

~~~dax
ASP vs Plan =
[Net Weighted ASP] - [Plan ASP]
~~~

Chỉ so sánh khi Plan Revenue và Plan Units cùng phạm vi sản phẩm, đơn vị đo, tiền tệ và thời gian với dữ liệu thực tế.

## 13. Trình bày ASP trên báo cáo

### 13.1. Bộ visual gợi ý

Một trang báo cáo ASP có thể gồm:

- Card: Net Weighted ASP.
- Card: Gross Weighted ASP.
- Card: Units Sold.
- Card: Net Sales.
- Line chart: Net ASP theo tháng.
- Bar chart: Net ASP theo sản phẩm.
- Matrix: sản phẩm × khu vực với Net Sales, Units và Net ASP.
- Slicer: thời gian, khu vực, kênh và nhóm sản phẩm.

### 13.2. Luôn đặt ASP cạnh doanh thu và số lượng

Một ASP tăng có thể do:

- Giá bán tăng.
- Tỷ trọng sản phẩm giá cao tăng.
- Khuyến mại giảm.
- Khu vực/kênh có giá cao chiếm tỷ trọng lớn hơn.
- Số lượng hàng giá thấp giảm.

Chỉ nhìn ASP không đủ để kết luận doanh nghiệp đã tăng giá. Hãy xem cùng Net Sales, Units Sold và cơ cấu sản phẩm.

### 13.3. Dòng Total của matrix

Dùng measure [Net Weighted ASP] trực tiếp trong matrix. Power BI sẽ tính lại:

\[
Total\ Net\ ASP = \frac{Total\ Net\ Sales}{Total\ Units}
\]

Không dùng calculated column chứa ASP từng dòng rồi lấy AVERAGE để hiển thị tổng.

### 13.4. Làm tròn ở bước trình bày

Nếu ASP là 94.444,444..., có thể hiển thị 94.444 hoặc 94.444,44 tùy quy chuẩn. Không ROUND từng dòng trước khi cộng nếu không có yêu cầu nghiệp vụ; làm vậy có thể tạo sai lệch tích lũy.

## 14. Lỗi thường gặp và cách khắc phục

### 14.1. Dùng AVERAGE(UnitPrice)

Mỗi dòng có trọng số ngang nhau. Thay bằng tổng doanh thu chia tổng số lượng.

### 14.2. Chia doanh thu cho số dòng

Số dòng không phải số đơn vị. Dùng SUM(Quantity) ở mẫu số.

### 14.3. Chia doanh thu cho số đơn hàng

Đây là AOV, không phải ASP. Dùng tổng số lượng để tính giá trên mỗi đơn vị.

### 14.4. Dùng Net Sales với Gross Quantity khác phạm vi

Tử số và mẫu số phải cùng bộ lọc trạng thái, thời gian, sản phẩm và quy tắc loại trừ. Kiểm tra các measure thành phần riêng biệt.

### 14.5. Lấy trung bình ASP của từng sản phẩm

Đây là trung bình không trọng số của nhóm. Tổng ASP phải tính lại bằng tổng doanh thu chia tổng số lượng.

### 14.6. Quên giảm giá hoặc trừ giảm giá hai lần

Xác định Net Sales đã được tính ở nguồn hay chưa. Nếu NetSalesAmount đã trừ discount, không trừ lần nữa.

### 14.7. Cộng tiền từ nhiều loại tiền tệ

Quy đổi về cùng currency trước khi tổng hợp. Ghi rõ tỷ giá và thời điểm áp dụng.

### 14.8. Gộp các đơn vị đo khác nhau

Không chia tổng doanh thu của sản phẩm tính theo chiếc cho tổng lượng của sản phẩm tính theo kg nếu không có quy tắc quy đổi.

### 14.9. Thay BLANK bằng 0

Không có số lượng để tính khác với ASP bằng 0. Giữ BLANK khi mẫu số bằng 0 trừ khi KPI quy định khác.

### 14.10. Không xử lý trả hàng

Quy tắc trả hàng phải nhất quán ở cả doanh thu và số lượng. Không chỉ loại một phía.

### 14.11. Làm tròn quá sớm

Giữ độ chính xác trong measure; chỉ định dạng hoặc làm tròn theo chính sách hiển thị/kế toán.

## 15. Quy trình xây dựng và nghiệm thu measure ASP

1. **Chốt định nghĩa:** Gross ASP hay Net ASP; có gồm thuế, phí, hàng tặng và hàng trả lại không.
2. **Xác nhận grain:** mỗi dòng fact là dòng bán hàng, đơn hàng hay một sự kiện khác.
3. **Chuẩn hóa số lượng:** đơn vị đo, dấu âm, null và dòng hủy.
4. **Chuẩn hóa doanh thu:** currency, discount, refund, tax và shipping.
5. **Tạo measure nền:** Gross Sales, Discount Amount, Net Sales, Units Sold.
6. **Tạo ASP:** dùng DIVIDE(doanh thu, số lượng).
7. **Kiểm tra mẫu số:** không có số lượng hoặc mẫu số bằng 0 thì kết quả phải theo chính sách.
8. **So sánh phương pháp:** đối chiếu với AVERAGE(UnitPrice) để giải thích sự khác biệt, không dùng nhầm.
9. **Kiểm tra theo chiều:** sản phẩm, khu vực, tháng, kênh và slicer.
10. **Kiểm tra tổng:** Total ASP phải bằng Total Revenue / Total Quantity.
11. **Đối soát:** nhân ASP với số lượng để kiểm tra doanh thu, tính đến sai số làm tròn.
12. **Tài liệu hóa:** tên measure, đơn vị, phạm vi, ngoại lệ và owner nghiệp vụ.

## 16. Bài tập thực hành

Dùng bảng Sales ở mục 3. Tất cả tiền là VND; DiscountAmount là số dương cần trừ; không có hàng trả lại, thuế hoặc phí vận chuyển trong bộ dữ liệu.

### Bài 1 — Hiểu trọng số

1. Vì sao trung bình cộng hai đơn giá 100.000 và 200.000 không phản ánh giá bán bình quân khi số lượng lần lượt là 1 và 9?
2. Tính tổng doanh thu và tổng số lượng của ví dụ.
3. Tính Weighted ASP.
4. Nêu trọng số của mỗi dòng.

### Bài 2 — Phân biệt Gross ASP và Net ASP

1. Gross Sales là bao nhiêu?
2. Discount Amount là bao nhiêu?
3. Net Sales là bao nhiêu?
4. Gross Weighted ASP bằng bao nhiêu?
5. Net Weighted ASP bằng bao nhiêu?
6. Vì sao hai chỉ tiêu khác nhau?

### Bài 3 — Viết measure DAX

Viết các measure riêng:

- Gross Sales.
- Discount Amount.
- Net Sales.
- Units Sold.
- Gross Weighted ASP.
- Net Weighted ASP.

Dùng DIVIDE cho phép chia và nêu kết quả tổng thể.

### Bài 4 — Phát hiện cách tính sai

1. Tính AVERAGE(Sales[UnitPrice]).
2. So sánh với Gross Weighted ASP.
3. Giải thích tại sao kết quả khác nhau.
4. Trong trường hợp nào AVERAGE(UnitPrice) có thể là chỉ tiêu phù hợp?

### Bài 5 — Phân tích theo sản phẩm

Tính Units Sold, Net Sales và Net ASP cho P01, P02 và P03. Giải thích vì sao Net ASP tổng không phải trung bình cộng ba Net ASP sản phẩm.

### Bài 6 — Phân tích theo khu vực

Tính Net ASP cho North và South. Sau đó:

1. Tính trung bình cộng của hai Net ASP khu vực.
2. Tính Net ASP toàn bộ.
3. Giải thích vì sao hai kết quả khác nhau.

### Bài 7 — Xử lý ngoại lệ

Đề xuất cách tính khi dữ liệu có:

- Quantity = 0.
- Quantity âm do hàng trả lại.
- Hàng tặng có Quantity dương và doanh thu bằng 0.
- Đơn vị tính khác nhau.
- Một số dòng dùng USD, dòng khác dùng VND.

Nêu rõ quy tắc nào ảnh hưởng tử số, quy tắc nào ảnh hưởng mẫu số.

### Bài 8 — Kiểm tra measure

Viết DAX Query View dùng SUMMARIZECOLUMNS để kiểm tra theo Product:

- Units Sold.
- Net Sales.
- Net Weighted ASP.

Nêu các điều kiện để dòng Total của visual bằng Total Net Sales chia Total Units Sold.

## 17. Gợi ý tự đối chiếu

### Bài 1

Trung bình cộng cho mỗi dòng một trọng số, dù dòng B có 9 đơn vị còn dòng A có 1 đơn vị. Doanh thu là 1.900.000; số lượng là 10; Weighted ASP là 190.000. Trọng số theo số lượng: A chiếm 10%, B chiếm 90%.

### Bài 2

- Gross Sales = 890.000 VND.
- Discount Amount = 40.000 VND.
- Net Sales = 850.000 VND.
- Gross ASP = 890.000 / 9 = 98.888,89 VND/đơn vị.
- Net ASP = 850.000 / 9 = 94.444,44 VND/đơn vị.

Net ASP thấp hơn vì đã trừ giảm giá.

### Bài 3

~~~dax
Gross Sales =
SUM ( Sales[GrossAmount] )
~~~

~~~dax
Discount Amount =
SUM ( Sales[DiscountAmount] )
~~~

~~~dax
Net Sales =
[Gross Sales] - [Discount Amount]
~~~

~~~dax
Units Sold =
SUM ( Sales[Quantity] )
~~~

~~~dax
Gross Weighted ASP =
DIVIDE ( [Gross Sales], [Units Sold] )
~~~

~~~dax
Net Weighted ASP =
DIVIDE ( [Net Sales], [Units Sold] )
~~~

Kết quả: Gross ASP = 98.888,89; Net ASP = 94.444,44 VND/đơn vị.

### Bài 4

AVERAGE(UnitPrice):

\[
(100.000 + 120.000 + 80.000 + 90.000 + 150.000) / 5 = 108.000
\]

Gross Weighted ASP = 98.888,89. Hai kết quả khác nhau vì AVERAGE không tính đến Quantity. AVERAGE phù hợp khi câu hỏi cần trung bình đơn giá của mỗi bản ghi và mỗi bản ghi có trọng số ngang nhau.

### Bài 5

| Product | Units | Net Sales | Net ASP |
|---|---:|---:|---:|
| P01 | 3 | 310.000 | 103.333,33 |
| P02 | 5 | 390.000 | 78.000 |
| P03 | 1 | 150.000 | 150.000 |
| **Tổng** | **9** | **850.000** | **94.444,44** |

Tổng tính lại bằng 850.000 / 9. Trung bình cộng các ASP sản phẩm là 110.444,44, không phản ánh trọng số số lượng.

### Bài 6

- North: 460.000 / 4 = 115.000.
- South: 390.000 / 5 = 78.000.
- Trung bình cộng hai ASP khu vực = 96.500.
- Net ASP toàn bộ = 850.000 / 9 = 94.444,44.

North và South có số lượng khác nhau, vì vậy không thể cho mỗi khu vực trọng số bằng nhau khi tính ASP toàn bộ.

### Bài 7

- Quantity = 0: không có giá trên đơn vị để tính; DIVIDE trả BLANK nếu tổng mẫu số bằng 0.
- Quantity âm: xác định đây là trả hàng hay điều chỉnh; nếu đo giá bán trên hàng đã bán thì loại cả dòng khỏi doanh thu và số lượng của KPI đó; nếu đo sau trả hàng thì trừ cả doanh thu hoàn và số lượng trả theo quy tắc thống nhất.
- Hàng tặng: nếu KPI đo trên mọi đơn vị giao, giữ số lượng và doanh thu bằng 0; nếu chỉ đo hàng có thu tiền, lọc cả tử số và mẫu số.
- Đơn vị khác nhau: chuẩn hóa hoặc tách ASP theo từng đơn vị đo.
- USD và VND: quy đổi doanh thu về một currency báo cáo trước khi cộng; mẫu số cũng phải theo đơn vị sản phẩm có thể so sánh.

### Bài 8

~~~dax
EVALUATE
SUMMARIZECOLUMNS (
    Sales[Product],
    "Units Sold", [Units Sold],
    "Net Sales", [Net Sales],
    "Net ASP", [Net Weighted ASP]
)
ORDER BY
    Sales[Product]
~~~

Dòng Total bằng Total Net Sales / Total Units Sold khi measure dùng cùng filter context, cùng phạm vi trạng thái giao dịch, cùng quy tắc discount/returns và đơn vị đo đã chuẩn hóa. Không thay measure bằng trung bình cộng ASP của các nhóm.

## Ghi nhớ để áp dụng

Giá bán bình quân có trọng số phải được tính bằng **tổng doanh thu chia tổng số lượng**, không phải trung bình cộng đơn giá hoặc trung bình cộng ASP của từng nhóm. Chọn Gross ASP hay Net ASP theo định nghĩa doanh thu; dùng `DIVIDE` để xử lý mẫu số bằng 0 và giữ tử số/mẫu số trong cùng phạm vi dữ liệu.

Trước khi phát hành measure, hãy xác nhận: **doanh thu đã trừ những khoản nào? số lượng có cùng đơn vị đo không? hàng trả lại và hàng tặng được xử lý thế nào? currency đã được chuẩn hóa chưa? slicer có lọc cả tử số và mẫu số không? dòng Total có bằng tổng doanh thu chia tổng số lượng không?**

Khi định nghĩa nghiệp vụ và trọng số được thống nhất, ASP sẽ phản ánh mức giá thực tế trên mỗi đơn vị đã bán và có thể so sánh nhất quán giữa sản phẩm, khu vực, kênh và thời gian.
