# Đối chiếu kỳ trước với cùng kỳ năm trước bằng DATEADD và SAMEPERIODLASTYEAR

## 1. Vì sao cần so sánh theo thời gian?

Báo cáo kinh doanh thường không chỉ trả lời “kỳ này đạt bao nhiêu?” mà còn phải cho biết kết quả đang tăng hay giảm so với một mốc phù hợp. Một con số doanh thu 150 triệu đồng có thể là tốt nếu tháng trước chỉ đạt 120 triệu, nhưng lại đáng lo nếu cùng kỳ năm trước đạt 200 triệu.

Hai kiểu so sánh thường dùng:

- **Kỳ trước (previous period):** so sánh kỳ hiện tại với kỳ liền trước ở cùng cấp phân tích, chẳng hạn tháng này với tháng trước hoặc quý này với quý trước.
- **Cùng kỳ năm trước (same period last year):** so sánh với khoảng thời gian tương ứng cách một năm, chẳng hạn tháng 11/2026 với tháng 11/2025 hoặc quý III/2026 với quý III/2025.

Trong DAX, hai hàm thường dùng để dịch chuyển tập ngày là:

- **DATEADD:** dịch tập ngày hiện tại một số khoảng thời gian xác định, ví dụ lùi một tháng hoặc một năm.
- **SAMEPERIODLASTYEAR:** trả về tập ngày tương ứng của một năm trước.

Các hàm này không tự tính doanh thu. Chúng thay đổi tập ngày trong filter context để measure cơ sở được tính lại trên kỳ cần đối chiếu.

Bài thuộc chương **Phân tích thời gian với DAX** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật bằng Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt kỳ trước với cùng kỳ năm trước.
2. Chuẩn bị Date table phù hợp cho time intelligence.
3. Dùng DATEADD để dịch tập ngày theo tháng, quý hoặc năm.
4. Dùng SAMEPERIODLASTYEAR để lấy cùng tập ngày của năm trước.
5. Tạo measure doanh thu kỳ trước và cùng kỳ năm trước.
6. Tính chênh lệch tuyệt đối và tỷ lệ tăng trưởng.
7. Hiểu cách các hàm dịch chuyển ngày tương tác với filter context.
8. Xử lý kỳ chưa đầy đủ, tháng có số ngày khác nhau và ngày nhuận.
9. Đối chiếu kết quả với dữ liệu nguồn và kiểm tra trường hợp mẫu số bằng 0.
10. Thiết kế visual so sánh có nhãn và định nghĩa kỳ rõ ràng.

## 2. Phân biệt kỳ trước và cùng kỳ năm trước

Hai khái niệm này trả lời hai câu hỏi khác nhau.

| Kiểu so sánh | Câu hỏi | Ví dụ khi đang xem tháng 11/2026 |
|---|---|---|
| Kỳ trước | Kết quả thay đổi so với kỳ liền trước thế nào? | So với tháng 10/2026. |
| Cùng kỳ năm trước | Kết quả thay đổi so với cùng khoảng thời gian năm trước thế nào? | So với tháng 11/2025. |

Nếu đang xem quý IV/2026:

- Kỳ trước là quý III/2026.
- Cùng kỳ năm trước là quý IV/2025.

Nếu đang xem ngày 15/11/2026:

- Kỳ trước có thể là ngày 14/11/2026 nếu phân tích theo ngày.
- Cùng kỳ năm trước là ngày tương ứng 15/11/2025.

Vì vậy, trước khi viết DAX, phải xác định cấp thời gian đang phân tích: ngày, tháng, quý hay năm. Không nên dùng cụm “kỳ trước” mà không nói rõ kỳ được xác định theo cấp nào.

## 3. Điều kiện nền tảng: Date table đúng chuẩn

Các hàm time intelligence cổ điển hoạt động đáng tin cậy khi mô hình có bảng ngày (Date table) được thiết kế đúng.

Một Date table nên có:

- Một dòng cho mỗi ngày lịch.
- Cột ngày có giá trị duy nhất, không trùng.
- Không có ngày trống.
- Các ngày liên tục, không bị thiếu ngày giữa phạm vi.
- Phạm vi bao phủ toàn bộ ngày trong fact và các kỳ cần so sánh.
- Các thuộc tính như năm, tháng, quý và YearMonth để lọc, nhóm và hiển thị.

Ví dụ tạo Date table bằng DAX:

~~~dax
DimDate =
ADDCOLUMNS (
    CALENDAR ( DATE ( 2024, 1, 1 ), DATE ( 2027, 12, 31 ) ),
    "Year", YEAR ( [Date] ),
    "MonthNo", MONTH ( [Date] ),
    "MonthName", FORMAT ( [Date], "MMM" ),
    "YearMonth", FORMAT ( [Date], "yyyy-MM" ),
    "QuarterNo", QUARTER ( [Date] ),
    "QuarterLabel", "Q" & QUARTER ( [Date] )
)
~~~

CALENDAR tạo một dòng cho mỗi ngày trong phạm vi từ 01/01/2024 đến 31/12/2027. Các cột còn lại phục vụ phân tích và hiển thị.

### 3.1. Đánh dấu Date table

Trong Power BI Desktop:

1. Chọn bảng DimDate trong Model view hoặc Data view.
2. Mở Table tools.
3. Chọn **Mark as date table**.
4. Chọn cột [Date].
5. Xác nhận cột ngày có giá trị duy nhất và liên tục.

Với mô hình dùng classic time intelligence theo date column, nên đánh dấu Date table để Power BI nhận diện đúng vai trò của bảng lịch.

### 3.2. Sắp xếp tên tháng và YearMonth

Cột MonthName chứa tên tháng như Jan, Feb, Mar. Nếu để mặc định, Power BI có thể sắp xếp theo alphabet thay vì thứ tự lịch.

Trong Model view:

- Chọn DimDate[MonthName].
- Chọn **Sort by column** → MonthNo.

Cột YearMonth theo định dạng yyyy-MM có thứ tự chữ phù hợp thứ tự thời gian, ví dụ 2026-01, 2026-02, 2026-10. Nếu dùng định dạng khác, cần có cột sort riêng như YearMonthSort = Year * 100 + MonthNo.

### 3.3. Quan hệ giữa Date table và fact

Mô hình sao nên có quan hệ một-nhiều từ DimDate tới FactSales:

~~~mermaid
flowchart TD
    Date["DimDate<br/>Date (unique)"] --> Sales["FactSales<br/>OrderDate"]
    Product["DimProduct"] --> Sales
    Store["DimStore"] --> Sales
~~~

Yêu cầu:

- DimDate[Date] ở phía 1.
- FactSales[OrderDate] ở phía nhiều.
- Relationship active nếu đây là ngày phân tích chính.
- Hướng lọc thường là Single từ dimension sang fact.
- Hai cột khóa quan hệ phải tương thích kiểu dữ liệu.

Nếu FactSales[OrderDate] chứa cả giờ/phút/giây trong khi DimDate[Date] chỉ có ngày, cần tạo cột ngày không có phần thời gian để nối quan hệ. Không nối trực tiếp một Date với DateTime có giá trị giờ khác 00:00:00 rồi kỳ vọng mọi dòng khớp.

## 4. Measure cơ sở trước khi so sánh

Nên tạo measure cơ sở để tái sử dụng:

~~~dax
Net Sales =
SUM ( FactSales[NetSalesVND] )
~~~

Measure này trả doanh thu thuần trong filter context hiện tại, bao gồm các bộ lọc ngày, sản phẩm, cửa hàng, kênh và trạng thái được áp dụng qua mô hình.

Ví dụ nếu người dùng chọn:

- YearMonth = 2026-11.
- Category = Laptop.
- StoreCode = HN.

[Net Sales] trả doanh thu của Laptop tại HN trong tháng 11/2026.

Các measure kỳ trước và cùng kỳ năm trước sẽ dùng lại [Net Sales] nhưng dịch chuyển tập ngày.

## 5. Dùng DATEADD để lấy kỳ trước

Cú pháp classic date-column:

~~~dax
DATEADD ( <dates>, <number_of_intervals>, <interval> )
~~~

Trong đó:

- dates: cột ngày hoặc biểu thức ngày.
- number_of_intervals: số khoảng thời gian cần dịch chuyển; số âm là lùi về quá khứ, số dương là tiến về tương lai.
- interval: YEAR, QUARTER, MONTH hoặc DAY.

Để lấy tháng liền trước:

~~~dax
Net Sales Previous Month =
CALCULATE (
    [Net Sales],
    DATEADD ( DimDate[Date], -1, MONTH )
)
~~~

Nếu ngữ cảnh hiện tại là tháng 11/2026, DATEADD dịch tập ngày đang chọn lùi một tháng. [Net Sales] được tính lại trên tháng 10/2026.

### 5.1. Thay đổi cấp kỳ

Cùng một hàm có thể dùng cho các cấp thời gian khác:

Lùi một quý:

~~~dax
Net Sales Previous Quarter =
CALCULATE (
    [Net Sales],
    DATEADD ( DimDate[Date], -1, QUARTER )
)
~~~

Lùi một ngày:

~~~dax
Net Sales Previous Day =
CALCULATE (
    [Net Sales],
    DATEADD ( DimDate[Date], -1, DAY )
)
~~~

Lùi một năm:

~~~dax
Net Sales Previous Year =
CALCULATE (
    [Net Sales],
    DATEADD ( DimDate[Date], -1, YEAR )
)
~~~

Phải chọn interval theo đúng cấp phân tích. Không dùng -1, MONTH nếu yêu cầu là so sánh quý hiện tại với quý trước.

### 5.2. DATEADD dịch tập ngày đang có trong filter context

DATEADD không mặc định lấy toàn bộ tháng trước trong mọi tình huống. Nó dịch tập ngày hiện đang được chọn.

Ví dụ:

- Nếu ngữ cảnh chứa toàn bộ ngày 01–30/11/2026, DATEADD -1 MONTH sẽ dịch khoảng ngày sang tháng trước theo quy tắc của hàm.
- Nếu ngữ cảnh chỉ chứa ngày 01–15/11/2026, hàm dịch tập ngày tương ứng sang tháng trước.
- Nếu ngữ cảnh chứa một khoảng ngày tùy chọn, kết quả là tập ngày được dịch theo khoảng đó.

Đây là điểm quan trọng khi so sánh tháng-to-date (MTD), quý-to-date (QTD) hoặc một khoảng ngày tùy chọn.

## 6. Dùng SAMEPERIODLASTYEAR để lấy cùng kỳ năm trước

Cú pháp:

~~~dax
SAMEPERIODLASTYEAR ( <dates> )
~~~

Hàm trả về một tập ngày tương ứng lùi một năm so với các ngày trong ngữ cảnh hiện tại.

Measure:

~~~dax
Net Sales Same Period Last Year =
CALCULATE (
    [Net Sales],
    SAMEPERIODLASTYEAR ( DimDate[Date] )
)
~~~

Nếu đang xem tháng 11/2026, measure tính [Net Sales] trên cùng kỳ tháng 11/2025.

Nếu đang xem từ ngày 01 đến 15/11/2026, tập ngày được dịch tương ứng về năm trước, thay vì tự động lấy toàn bộ tháng 11/2025.

### 6.1. SAMEPERIODLASTYEAR và DATEADD -1 YEAR

Có thể viết cùng phép so sánh năm trước bằng DATEADD:

~~~dax
Net Sales Same Period LY (DATEADD) =
CALCULATE (
    [Net Sales],
    DATEADD ( DimDate[Date], -1, YEAR )
)
~~~

Với classic date-column syntax, SAMEPERIODLASTYEAR thường tương đương với DATEADD của tập ngày lùi một năm:

~~~dax
SAMEPERIODLASTYEAR ( DimDate[Date] )
~~~

và

~~~dax
DATEADD ( DimDate[Date], -1, YEAR )
~~~

cùng phục vụ mục tiêu lấy cùng kỳ năm trước trong các trường hợp thông thường. Microsoft lưu ý có khác biệt về cách xử lý ngày nhuận giữa classic và calendar-based time intelligence. Với lịch tài chính 4-4-5 hoặc kỳ kế toán không trùng lịch dương, SAMEPERIODLASTYEAR vẫn dịch theo năm lịch; nó không tự hiểu “cùng kỳ tài chính”. Khi đó cần có khóa kỳ tài chính hoặc bảng ánh xạ kỳ tương ứng do doanh nghiệp định nghĩa, rồi kiểm tra measure theo quy tắc lịch đó.

### 6.2. Khi nào nên dùng hàm nào?

| Nhu cầu | Hàm gợi ý |
|---|---|
| Tháng hiện tại so với tháng trước | DATEADD(..., -1, MONTH) |
| Quý hiện tại so với quý trước | DATEADD(..., -1, QUARTER) |
| Ngày hiện tại so với ngày trước | DATEADD(..., -1, DAY) |
| Cùng kỳ năm trước | SAMEPERIODLASTYEAR(...) |
| Cùng kỳ năm trước nhưng muốn thể hiện rõ phép dịch năm | DATEADD(..., -1, YEAR) |

Tên measure nên diễn đạt đúng kỳ được so sánh, tránh đặt chung chung là Previous Sales nếu có cả tháng trước và năm trước.

## 7. Bộ dữ liệu minh họa cho ba kỳ

Một doanh nghiệp bán hàng tại cửa hàng HN có doanh thu thuần như sau:

| Ngày | Kỳ | NetSalesVND |
|---|---|---:|
| 2025-11-05 | Cùng kỳ năm trước | 40.000.000 |
| 2025-11-20 | Cùng kỳ năm trước | 60.000.000 |
| 2026-10-10 | Kỳ trước | 50.000.000 |
| 2026-10-25 | Kỳ trước | 70.000.000 |
| 2026-11-03 | Kỳ hiện tại | 80.000.000 |
| 2026-11-18 | Kỳ hiện tại | 70.000.000 |

Tổng hợp:

| Kỳ | Doanh thu |
|---|---:|
| Tháng 11/2025 | 100.000.000 |
| Tháng 10/2026 | 120.000.000 |
| Tháng 11/2026 | 150.000.000 |

Khi chọn tháng 11/2026:

- [Net Sales] = 150.000.000 VND.
- [Net Sales Previous Month] = 120.000.000 VND.
- [Net Sales Same Period Last Year] = 100.000.000 VND.

DATEADD -1 MONTH tìm tháng 10/2026. SAMEPERIODLASTYEAR tìm tháng 11/2025.

## 8. Tính chênh lệch so với kỳ trước

Sau khi có measure kỳ hiện tại và kỳ trước, tạo measure chênh lệch tuyệt đối:

~~~dax
Net Sales Change vs Previous Month =
[Net Sales] - [Net Sales Previous Month]
~~~

Với dữ liệu mẫu:

\[
150.000.000 - 120.000.000 = 30.000.000
\]

Doanh thu tăng 30 triệu đồng so với tháng trước.

Tỷ lệ thay đổi:

~~~dax
Net Sales Change vs Previous Month % =
DIVIDE (
    [Net Sales] - [Net Sales Previous Month],
    [Net Sales Previous Month]
)
~~~

Kết quả:

\[
\frac{150.000.000 - 120.000.000}{120.000.000}
=25\%
\]

Nếu doanh thu kỳ trước bằng 0 hoặc BLANK, DIVIDE trả BLANK theo mặc định. Không tự hiểu trường hợp đó là tăng trưởng 0%; cần xem doanh thu kỳ trước không phát sinh hay thiếu dữ liệu.

## 9. Tính chênh lệch so với cùng kỳ năm trước

Measure chênh lệch tuyệt đối:

~~~dax
Net Sales YoY Change =
[Net Sales] - [Net Sales Same Period Last Year]
~~~

Với dữ liệu mẫu:

\[
150.000.000 - 100.000.000 = 50.000.000
\]

Tỷ lệ tăng trưởng cùng kỳ năm trước:

~~~dax
Net Sales YoY % =
DIVIDE (
    [Net Sales] - [Net Sales Same Period Last Year],
    [Net Sales Same Period Last Year]
)
~~~

Kết quả:

\[
\frac{150.000.000 - 100.000.000}{100.000.000}
=50\%
\]

Doanh thu tháng 11/2026 cao hơn tháng 11/2025 là 50 triệu đồng, tương đương tăng 50%.

### 9.1. Phân biệt phần trăm thay đổi với điểm phần trăm

Nếu so sánh một tỷ lệ như Gross Margin:

- Kỳ hiện tại: 30%.
- Cùng kỳ năm trước: 25%.

Chênh lệch tuyệt đối giữa hai tỷ lệ là **5 điểm phần trăm (percentage points)**.

Mức tăng tương đối là:

\[
\frac{30\%-25\%}{25\%}=20\%
\]

Không gọi 5 điểm phần trăm là tăng trưởng 5%. Với doanh thu tiền tệ, chênh lệch và phần trăm thay đổi thường được gọi trực tiếp là amount change và percentage change.

## 10. Tạo bộ measure đầy đủ

Có thể tổ chức measure theo nhóm:

~~~dax
Net Sales =
SUM ( FactSales[NetSalesVND] )
~~~

~~~dax
Net Sales Previous Month =
CALCULATE (
    [Net Sales],
    DATEADD ( DimDate[Date], -1, MONTH )
)
~~~

~~~dax
Net Sales Same Period Last Year =
CALCULATE (
    [Net Sales],
    SAMEPERIODLASTYEAR ( DimDate[Date] )
)
~~~

~~~dax
Net Sales Change vs Previous Month =
[Net Sales] - [Net Sales Previous Month]
~~~

~~~dax
Net Sales Change vs Previous Month % =
DIVIDE (
    [Net Sales Change vs Previous Month],
    [Net Sales Previous Month]
)
~~~

~~~dax
Net Sales YoY Change =
[Net Sales] - [Net Sales Same Period Last Year]
~~~

~~~dax
Net Sales YoY % =
DIVIDE (
    [Net Sales YoY Change],
    [Net Sales Same Period Last Year]
)
~~~

Định dạng:

- Net Sales và các measure Change: Currency hoặc Whole number theo đơn vị VND.
- Các measure Change % và YoY %: Percentage.
- Không nhân 100 trong DAX nếu đã định dạng Percentage.
- Chọn số chữ số thập phân phù hợp với người dùng báo cáo.

## 11. Filter context và bộ lọc ngoài ngày

Các hàm DATEADD và SAMEPERIODLASTYEAR dịch chuyển tập ngày, nhưng các bộ lọc khác vẫn có ý nghĩa.

Ví dụ người dùng chọn:

- Category = Laptop.
- StoreCode = HN.
- Channel = Online.
- YearMonth = 2026-11.

[Net Sales Same Period Last Year] sẽ tính doanh thu trên tập ngày tương ứng năm trước, đồng thời giữ ngữ cảnh sản phẩm, cửa hàng và kênh theo mô hình quan hệ.

Điều này giúp so sánh “cùng một nhóm sản phẩm, cùng cửa hàng, cùng kênh” giữa hai kỳ.

### 11.1. Không bỏ toàn bộ filter dimension nếu không có chủ đích

Không cần dùng REMOVEFILTERS(DimProduct) hoặc ALL(FactSales) chỉ để tính năm trước. Làm vậy có thể xóa điều kiện nghiệp vụ và tạo kết quả không còn cùng phạm vi so sánh.

Thông thường, chỉ cần truyền tập ngày đã dịch vào CALCULATE; các bộ lọc dimension khác tiếp tục được áp dụng theo filter context và relationship.

### 11.2. Kiểm tra quan hệ ngày đang dùng

Một fact có thể có nhiều ngày:

- OrderDate.
- ShipDate.
- InvoiceDate.
- PaymentDate.

Nếu measure doanh thu đang dùng quan hệ active với OrderDate nhưng người dùng muốn so sánh theo ngày giao hàng, phải kích hoạt đúng relationship bằng USERELATIONSHIP hoặc thiết kế role-playing Date dimension phù hợp.

Ví dụ:

~~~dax
Net Sales by Ship Date Same Period LY =
CALCULATE (
    [Net Sales],
    USERELATIONSHIP ( DimDate[Date], FactSales[ShipDate] ),
    SAMEPERIODLASTYEAR ( DimDate[Date] )
)
~~~

Chỉ dùng khi quan hệ DimDate[Date] – FactSales[ShipDate] đã tồn tại và đang inactive. Cần kiểm tra quan hệ và filter context trước khi công bố.

## 12. So sánh kỳ chưa đầy đủ: MTD và YTD

Một tình huống thường gặp là tháng hiện tại chưa kết thúc. Ví dụ ngày báo cáo là 15/11/2026, người dùng muốn so sánh doanh thu từ ngày 01–15/11/2026 với:

- 01–15/10/2026 nếu so với kỳ trước theo tháng.
- 01–15/11/2025 nếu so với cùng kỳ năm trước.

DATEADD và SAMEPERIODLASTYEAR dịch tập ngày hiện có trong filter context. Nếu ngày đang chọn là 01–15/11/2026, chúng thường trả tập ngày tương ứng được dịch, không tự động mở rộng thành toàn tháng.

### 12.1. Không so sánh MTD với cả tháng đã hoàn tất

Nếu tháng hiện tại mới có dữ liệu 15 ngày nhưng tháng trước dùng đủ 31 ngày, kết quả so sánh không công bằng.

Cần thống nhất:

- So sánh cùng số ngày đã qua.
- So sánh cả tháng đã hoàn tất với tháng hoàn tất gần nhất.
- Hoặc chỉ công bố tăng trưởng sau khi kỳ đóng sổ.

Tên measure và tiêu đề visual phải thể hiện rõ MTD/QTD/YTD nếu dùng kỳ chưa đầy đủ.

### 12.2. YTD với cùng kỳ năm trước

Nếu người dùng chọn từ 01/01 đến 15/11/2026, SAMEPERIODLASTYEAR dịch tập ngày tương ứng về 01/01 đến 15/11/2025. Measure này có thể dùng để so sánh YTD với cùng kỳ YTD năm trước, miễn là Date table và filter context được thiết kế đúng.

Không tự kết hợp YTD và SAMEPERIODLASTYEAR theo cách tạo hai tập ngày mâu thuẫn. Hãy kiểm tra rowset ngày được trả về nếu kết quả không như mong đợi.

## 13. Tháng có số ngày khác nhau và ngày nhuận

Khi dịch chuyển theo tháng hoặc năm, lịch không phải lúc nào cũng có số ngày tương ứng giống nhau:

- Tháng 2 có 28 hoặc 29 ngày.
- Tháng 30 ngày và 31 ngày khác nhau.
- Năm nhuận có thêm ngày 29/02.
- Một kỳ tài chính có thể không trùng tháng dương lịch.

Do đó, khi phân tích theo ngày, cần hiểu hàm đang dịch tập ngày theo quy tắc lịch chứ không phải luôn ghép ngày thứ N với ngày thứ N một cách đơn giản.

### 13.1. Kiểm tra kỳ cuối tháng

Nếu báo cáo tập trung vào ngày cuối tháng, hãy thử các tình huống:

- 31/03 so với kỳ trước.
- 30/04 so với kỳ trước.
- 28/02 và 29/02 trong năm nhuận.
- Ngày cuối tháng của năm trước và năm hiện tại.

DATEADD với classic date-column syntax có quy tắc mở rộng ngày cuối tháng trong một số trường hợp; SAMEPERIODLASTYEAR cũng có hành vi đặc biệt với ngày cuối tháng. Khi kết quả cần tuân theo lịch kế toán hoặc quy ước ngày chốt kỳ riêng, hãy xác định rõ ngày so sánh bằng Date table và kiểm thử các biên lịch.

### 13.2. DATEADD yêu cầu tập ngày phù hợp

Với cú pháp classic dùng một cột ngày, DATEADD yêu cầu tập ngày hiện tại liên tục; lựa chọn ngày rời rạc có thể gây lỗi. Vì vậy:

- Date table phải liên tục.
- Tránh truyền một tập ngày rời rạc tự tạo vào DATEADD mà chưa kiểm tra.
- Khi người dùng chọn các ngày không liền nhau, xác định rõ có nên hỗ trợ so sánh hay không.
- Nếu dùng calendar-based time intelligence mới, cần kiểm tra cú pháp và quy tắc lịch tương ứng với phiên bản Power BI đang triển khai.

## 14. Kiểm tra kết quả bằng bảng đối chiếu

Với dữ liệu mẫu:

| Measure | Giá trị |
|---|---:|
| Net Sales | 150.000.000 |
| Net Sales Previous Month | 120.000.000 |
| Net Sales Same Period Last Year | 100.000.000 |
| Net Sales Change vs Previous Month | 30.000.000 |
| Net Sales Change vs Previous Month % | 25% |
| Net Sales YoY Change | 50.000.000 |
| Net Sales YoY % | 50% |

Một query kiểm tra có thể tạo bảng tổng hợp:

~~~dax
EVALUATE
    ROW (
        "CurrentPeriodSales", [Net Sales],
        "PreviousMonthSales", [Net Sales Previous Month],
        "SamePeriodLYSales", [Net Sales Same Period Last Year],
        "PreviousMonthChange", [Net Sales Change vs Previous Month],
        "PreviousMonthChangePct", [Net Sales Change vs Previous Month %],
        "YoYChange", [Net Sales YoY Change],
        "YoYPct", [Net Sales YoY %]
    )
~~~

Chạy query trong DAX Query View hoặc DAX Studio với filter context tương ứng. Một DAX query độc lập không tự nhận slicer của report page; nếu muốn kiểm tra một cửa hàng hoặc sản phẩm cụ thể, phải đưa filter tương ứng vào query hoặc dùng truy vấn visual đã sao chép từ Performance Analyzer.

### 14.1. Kiểm tra tập ngày đã dịch

Nếu doanh thu kỳ trước sai, hãy xem chính tập ngày mà DATEADD trả về:

~~~dax
EVALUATE
    DATEADD ( DimDate[Date], -1, MONTH )

ORDER BY
    [Date]
~~~

Kiểm tra tương tự cho SAMEPERIODLASTYEAR:

~~~dax
EVALUATE
    SAMEPERIODLASTYEAR ( DimDate[Date] )

ORDER BY
    [Date]
~~~

Trong DAX Query View, các truy vấn này giúp quan sát ngày thực tế được trả về theo filter context của query. Nếu cần tái tạo filter của visual, phải thêm điều kiện tương ứng cho kỳ hiện tại.

## 15. Thiết kế visual so sánh kỳ

Một trang dashboard có thể bố trí:

| Chỉ số | Kết quả |
|---|---:|
| Doanh thu tháng hiện tại | 150 triệu |
| Doanh thu tháng trước | 120 triệu |
| Thay đổi so với tháng trước | +30 triệu |
| Tăng trưởng so với tháng trước | +25% |
| Doanh thu cùng kỳ năm trước | 100 triệu |
| Thay đổi so với cùng kỳ năm trước | +50 triệu |
| Tăng trưởng YoY | +50% |

Visual gợi ý:

- Card cho Net Sales.
- Card cho Previous Month Change %.
- Card cho YoY %.
- Line chart theo tháng với doanh thu hiện tại và doanh thu cùng kỳ năm trước.
- Matrix theo cửa hàng hoặc nhóm sản phẩm.
- Tooltip hiển thị kỳ đối chiếu cụ thể.

### 15.1. Đặt nhãn rõ ràng

Không dùng hai card đều ghi “Tăng trưởng” nếu một card là MoM và card kia là YoY.

Nên ghi:

- Tăng trưởng so với tháng trước (MoM).
- Tăng trưởng so với cùng kỳ năm trước (YoY).
- Doanh thu kỳ trước.
- Doanh thu cùng kỳ năm trước.

Nếu visual hiển thị dữ liệu MTD hoặc YTD, thêm chữ MTD/YTD vào nhãn để người xem hiểu khoảng thời gian được so sánh.

### 15.2. Total trong Matrix

Các measure thời gian được tính lại theo filter context ở từng cấp dòng và cấp tổng. Total của tỷ lệ tăng trưởng thường không bằng trung bình phần trăm tăng trưởng từng cửa hàng.

Ví dụ:

- Tổng doanh thu hiện tại của tất cả cửa hàng.
- Tổng doanh thu kỳ trước của tất cả cửa hàng.
- Chênh lệch và phần trăm được tính từ hai tổng đó.

Đây thường là cách phù hợp cho tăng trưởng toàn doanh nghiệp. Nếu cần trung bình tăng trưởng không trọng số theo cửa hàng, tạo một measure riêng bằng AVERAGEX và đặt tên rõ ràng.

## 16. Lỗi thường gặp khi dùng DATEADD và SAMEPERIODLASTYEAR

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Measure năm trước trả BLANK | Date table không bao phủ năm trước hoặc không có dữ liệu tương ứng. | Mở rộng Date table và kiểm tra fact. |
| Kỳ trước trả sai tháng | Dùng sai interval hoặc filter context không đúng cấp kỳ. | Kiểm tra DATEADD và tập ngày hiện tại. |
| Kết quả tăng gấp nhiều lần | Relationship ngày hoặc khóa fact bị nhân dòng. | Kiểm tra cardinality, khóa và quan hệ. |
| Chỉ có kết quả khi lọc theo ngày, không có khi lọc YearMonth | YearMonth không thuộc Date table hoặc quan hệ không hoạt động đúng. | Dùng thuộc tính của DimDate và kiểm tra relationship. |
| So sánh tháng chưa hoàn tất với cả tháng trước | Filter context hiện tại chỉ chứa MTD. | So sánh cùng số ngày hoặc dùng kỳ đã đóng sổ. |
| DATEADD báo lỗi với lựa chọn ngày rời rạc | Tập ngày truyền vào không liên tục trong classic date-column syntax. | Dùng khoảng ngày liên tục hoặc thiết kế lại cách chọn kỳ. |
| SAMEPERIODLASTYEAR không khớp lịch tài chính | Date table hoặc fiscal calendar không phản ánh quy tắc năm tài chính. | Xây Date table theo lịch doanh nghiệp và kiểm thử. |
| YoY % trống | Doanh thu cùng kỳ năm trước bằng 0 hoặc BLANK. | Kiểm tra mẫu số; không tự đổi BLANK thành 0%. |
| MoM và YoY hiển thị cùng một giá trị | Hai measure dùng cùng interval hoặc cùng tên/logic. | Kiểm tra lại DATEADD -1 MONTH và SAMEPERIODLASTYEAR. |
| Kết quả query khác report visual | Query không có slicer/page filter/RLS context giống visual. | Tái tạo filter context hoặc sao chép DAX từ Performance Analyzer. |
| Ngày cuối tháng hoặc ngày nhuận khác kỳ vọng | Quy tắc lịch khi dịch chuyển ngày. | Kiểm tra các ngày biên và xác định chính sách lịch. |
| Tổng tăng trưởng không bằng trung bình các cửa hàng | Total được tính từ tổng doanh thu hai kỳ. | Phân biệt tỷ lệ tăng trưởng tổng và trung bình tăng trưởng từng đơn vị. |

## 17. Bài tập độc lập: đối chiếu tháng trước và cùng kỳ năm trước

Một cửa hàng HN theo dõi doanh thu thuần theo tháng. Date table có ngày liên tục, được đánh dấu là Date table và liên kết active tới FactSales[OrderDate].

Dữ liệu:

| Ngày | NetSalesVND |
|---|---:|
| 2025-11-05 | 40.000.000 |
| 2025-11-20 | 60.000.000 |
| 2026-10-10 | 50.000.000 |
| 2026-10-25 | 70.000.000 |
| 2026-11-03 | 80.000.000 |
| 2026-11-18 | 70.000.000 |

Người dùng chọn YearMonth = 2026-11 và StoreCode = HN.

### 17.1. Yêu cầu

1. Viết measure Net Sales.
2. Dùng DATEADD để tính doanh thu tháng trước.
3. Dùng SAMEPERIODLASTYEAR để tính doanh thu cùng kỳ năm trước.
4. Viết measure chênh lệch và phần trăm thay đổi so với tháng trước.
5. Viết measure chênh lệch và phần trăm YoY.
6. Xác định doanh thu kỳ hiện tại, tháng trước và cùng kỳ năm trước.
7. Giải thích vì sao MoM và YoY có hai mẫu số khác nhau.
8. Nêu kết quả nếu doanh thu kỳ trước bằng 0 khi dùng DIVIDE mặc định.
9. Giải thích cách so sánh khi người dùng chỉ chọn ngày 01–15/11/2026.

### 17.2. Đáp án tự đối chiếu

Measure cơ sở:

~~~dax
Net Sales =
SUM ( FactSales[NetSalesVND] )
~~~

Kỳ trước:

~~~dax
Net Sales Previous Month =
CALCULATE (
    [Net Sales],
    DATEADD ( DimDate[Date], -1, MONTH )
)
~~~

Cùng kỳ năm trước:

~~~dax
Net Sales Same Period Last Year =
CALCULATE (
    [Net Sales],
    SAMEPERIODLASTYEAR ( DimDate[Date] )
)
~~~

Chênh lệch MoM:

~~~dax
Net Sales Change vs Previous Month =
[Net Sales] - [Net Sales Previous Month]
~~~

~~~dax
Net Sales Change vs Previous Month % =
DIVIDE (
    [Net Sales Change vs Previous Month],
    [Net Sales Previous Month]
)
~~~

Chênh lệch YoY:

~~~dax
Net Sales YoY Change =
[Net Sales] - [Net Sales Same Period Last Year]
~~~

~~~dax
Net Sales YoY % =
DIVIDE (
    [Net Sales YoY Change],
    [Net Sales Same Period Last Year]
)
~~~

Kết quả:

| Chỉ số | Giá trị |
|---|---:|
| Net Sales tháng 11/2026 | 150.000.000 |
| Net Sales tháng 10/2026 | 120.000.000 |
| Net Sales tháng 11/2025 | 100.000.000 |
| MoM Change | +30.000.000 |
| MoM % | +25% |
| YoY Change | +50.000.000 |
| YoY % | +50% |

MoM dùng doanh thu tháng 10/2026 làm mẫu số; YoY dùng doanh thu tháng 11/2025 làm mẫu số. Nếu doanh thu kỳ đối chiếu bằng 0 hoặc BLANK, DIVIDE mặc định trả BLANK cho phần trăm thay đổi.

Khi chỉ chọn 01–15/11/2026, cần kiểm tra tập ngày mà DATEADD và SAMEPERIODLASTYEAR trả về. So sánh phải là cùng khoảng ngày theo chính sách báo cáo, không lấy 15 ngày hiện tại so với toàn bộ tháng đã hoàn tất.

## 18. Checklist trước khi công bố báo cáo thời gian

- [ ] Date table có một dòng cho mỗi ngày, không trùng và không thiếu ngày.
- [ ] Date table bao phủ kỳ hiện tại, kỳ trước và năm trước.
- [ ] Đã đánh dấu Date table bằng cột ngày đúng.
- [ ] Relationship ngày từ dimension tới fact đúng cardinality và active.
- [ ] Cột ngày fact tương thích kiểu dữ liệu với Date table.
- [ ] Measure cơ sở được kiểm tra trước khi tạo measure thời gian.
- [ ] Đã xác định kỳ trước theo ngày, tháng hay quý.
- [ ] DATEADD dùng đúng số khoảng và interval.
- [ ] SAMEPERIODLASTYEAR dùng cột ngày của Date table.
- [ ] Đã phân biệt MoM/PoM với YoY.
- [ ] Đã kiểm tra filter context từ YearMonth, slicer và visual.
- [ ] Đã kiểm tra quan hệ ngày nếu fact có nhiều loại ngày.
- [ ] Đã xác định cách xử lý MTD/QTD/YTD và kỳ chưa đóng sổ.
- [ ] Đã kiểm tra ngày cuối tháng, tháng 2 và ngày nhuận.
- [ ] Đã kiểm tra mẫu số bằng 0/BLANK cho tỷ lệ thay đổi.
- [ ] Đã xác minh chênh lệch tuyệt đối và phần trăm bằng phép tính độc lập.
- [ ] Đã phân biệt điểm phần trăm với phần trăm tăng trưởng tương đối.
- [ ] Total trong Matrix phản ánh đúng định nghĩa ratio-of-totals hoặc average-of-ratios.
- [ ] Nhãn visual nêu rõ kỳ trước, MoM, cùng kỳ năm trước hoặc YoY.
- [ ] Query debug tái tạo đúng filter context của visual.
- [ ] Đã ghi rõ chính sách lịch tài chính nếu không dùng năm dương lịch.

## 19. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Microsoft hiện hành khi triển khai DAX time intelligence:

1. [DATEADD function (DAX)](https://learn.microsoft.com/dax/dateadd-function-dax) — dịch tập ngày theo số khoảng và interval.
2. [SAMEPERIODLASTYEAR function (DAX)](https://learn.microsoft.com/dax/sameperiodlastyear-function-dax) — trả về cùng kỳ của năm trước.
3. [CALCULATE function (DAX)](https://learn.microsoft.com/dax/calculate-function-dax) — đánh giá biểu thức trong filter context đã sửa đổi.
4. [Design guidance for date tables](https://learn.microsoft.com/power-bi/guidance/model-date-tables) — yêu cầu và cách thiết kế Date table.
5. [Mark as date table](https://learn.microsoft.com/power-bi/transform-model/desktop-date-tables) — đánh dấu bảng ngày trong Power BI Desktop.
6. [Time intelligence functions (DAX)](https://learn.microsoft.com/dax/time-intelligence-functions-dax) — tổng quan các hàm phân tích thời gian.
7. [DAX overview](https://learn.microsoft.com/dax/dax-overview) — tổng quan ngôn ngữ DAX.

**Ghi nhớ:** DATEADD dịch tập ngày hiện tại theo một interval được chỉ định, phù hợp để so sánh với kỳ liền trước. SAMEPERIODLASTYEAR lấy cùng tập ngày của năm trước. Hãy bắt đầu từ Date table đúng chuẩn, xác định rõ kỳ đang xem, tạo measure cơ sở, rồi đối chiếu rowset ngày và tổng giá trị. Đặc biệt với MTD/YTD, tháng cuối kỳ và ngày nhuận, phải kiểm tra khoảng ngày thực tế trước khi công bố MoM hoặc YoY.
