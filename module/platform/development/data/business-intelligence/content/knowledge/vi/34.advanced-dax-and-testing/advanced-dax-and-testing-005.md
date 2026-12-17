# Dùng nhóm tính toán để tái sử dụng phép so sánh kỳ cho nhiều measure

Một báo cáo thường cần xem nhiều chỉ số theo cùng một cách: doanh thu kỳ hiện tại, doanh thu cùng kỳ năm trước, chênh lệch và phần trăm tăng trưởng. Người dùng cũng muốn xem số lượng bán, lợi nhuận và biên lợi nhuận theo đúng các phép so sánh đó. Nếu tạo riêng một bộ measure Current, Previous Year, YoY Change và YoY % cho từng chỉ số, mô hình sẽ nhanh chóng có hàng chục hoặc hàng trăm measure gần giống nhau.

**Calculation group** giải quyết sự lặp lại này bằng cách định nghĩa phép biến đổi một lần rồi áp dụng lên measure đang được đánh giá. Calculation item dùng SELECTEDMEASURE() để tham chiếu measure hiện hành, CALCULATE để thay đổi ngữ cảnh ngày và có thể dùng format string expression để giữ đúng đơn vị hiển thị.

Bài này xây dựng calculation group Period Comparison với bốn calculation item: Current, Previous Year, YoY Δ và YoY %. Cùng một nhóm được dùng cho Net Sales, Units Sold, Gross Profit, Gross Margin % và Order Count. Ta cũng phân biệt phần trăm thay đổi tương đối với điểm phần trăm, xử lý measure không phù hợp, và kiểm tra tương tác với date table, filter context và các calculation group khác.

Trong module **BUSINESS_INTELLIGENCE**, phép so sánh kỳ phải có định nghĩa thống nhất và có thể tái sử dụng giữa nhiều báo cáo. Bài thuộc chương **DAX nâng cao và kiểm thử**, hướng dẫn thiết kế, triển khai và kiểm chứng calculation group để giảm measure trùng lặp mà vẫn giữ đúng ý nghĩa KPI.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích calculation group, calculation item và SELECTEDMEASURE().
2. Phân biệt calculation group với measure thông thường.
3. Tạo phép so sánh Current, Previous Year, YoY Δ và YoY % bằng một nhóm tính toán.
4. Áp dụng cùng calculation item cho nhiều explicit measure.
5. Dùng SAMEPERIODLASTYEAR và date table để dịch ngữ cảnh thời gian.
6. Thiết lập dynamic format string để giữ đơn vị gốc và định dạng phần trăm thay đổi.
7. Phân biệt chênh lệch biên lợi nhuận theo điểm phần trăm với phần trăm thay đổi tương đối.
8. Giới hạn calculation item bằng ISSELECTEDMEASURE khi measure không tương thích.
9. Tổ chức calculation group trong report và kiểm soát precedence.
10. Kiểm thử kết quả ở nhiều cấp thời gian, filter, measure và trường hợp thiếu dữ liệu.

## 1. Vấn đề khi tạo measure so sánh riêng lẻ

### 1.1. Bộ measure bị nhân lên theo số KPI

Giả sử báo cáo cần năm chỉ số:

- Net Sales.
- Units Sold.
- Gross Profit.
- Gross Margin %.
- Order Count.

Mỗi chỉ số lại cần bốn cách xem:

- Current.
- Previous Year.
- YoY Δ.
- YoY %.

Nếu viết từng measure riêng, nhóm BI phải duy trì khoảng 20 measure, chưa kể YTD, Previous Year YTD, MoM và các biến thể khác.

Ví dụ với doanh thu:

~~~dax
Net Sales =
SUM ( FactSales[NetSalesVND] )

Net Sales PY =
CALCULATE (
    [Net Sales],
    SAMEPERIODLASTYEAR ( DimDate[Date] )
)

Net Sales YoY Delta =
[Net Sales] - [Net Sales PY]

Net Sales YoY % =
DIVIDE (
    [Net Sales] - [Net Sales PY],
    [Net Sales PY]
)
~~~

Với Units Sold, Gross Profit và các KPI khác, nhóm BI lại phải viết cùng cấu trúc. Khi định nghĩa phép so sánh thay đổi, mọi measure liên quan đều cần được cập nhật và kiểm tra.

### 1.2. Calculation group gom phép biến đổi dùng chung

Calculation group tách hai phần:

- **Measure cơ sở:** định nghĩa chỉ số nghiệp vụ, ví dụ Net Sales hoặc Gross Margin %.
- **Calculation item:** định nghĩa cách biến đổi measure theo ngữ cảnh, ví dụ Previous Year hoặc YoY %.

Calculation item gọi SELECTEDMEASURE() để lấy measure đang được đánh giá. Vì vậy, một item Previous Year có thể áp dụng cho nhiều measure mà không cần tạo một measure PY riêng cho từng KPI.

### 1.3. Khi nào nên dùng?

Calculation group phù hợp khi:

- Nhiều explicit measure cần cùng một phép biến đổi.
- Logic so sánh kỳ giống nhau giữa các KPI.
- Người dùng cần chọn cách xem từ slicer hoặc đặt các cách xem thành cột trong Matrix.
- Nhóm BI muốn chuẩn hóa logic và format string tại một nơi.

Không cần tạo calculation group chỉ để thay thế một hoặc hai measure đơn giản nếu điều đó làm mô hình khó hiểu hơn.

## 2. Mô hình dữ liệu thực hành

### 2.1. Mô hình sao

Bài dùng:

- DimDate: một dòng cho mỗi ngày liên tục.
- FactSales: một dòng cho mỗi dòng đơn hàng.
- Relationship active một-nhiều từ DimDate sang FactSales.

~~~text
DimDate (1)  --------  (*) FactSales
Date                    OrderDate
                        OrderID
                        NetSalesVND
                        Quantity
                        GrossProfitVND
~~~

Calculation group Period Comparison là bảng đặc biệt của semantic model. Nó không cần relationship với DimDate hoặc FactSales; calculation item biến đổi measure theo filter context của visual.

### 2.2. Dữ liệu FactSales

Dữ liệu minh họa tập trung vào tháng 11 của hai năm:

| OrderDate | OrderID | NetSalesVND | Quantity | GrossProfitVND |
|---|---|---:|---:|---:|
| 05/11/2025 | O2501 | 500.000 | 600 | 100.000 |
| 20/11/2025 | O2502 | 300.000 | 400 | 60.000 |
| 05/11/2026 | O2601 | 600.000 | 700 | 150.000 |
| 20/11/2026 | O2602 | 400.000 | 500 | 100.000 |

Đối với ví dụ này, mỗi OrderID chỉ có một dòng fact. Trong mô hình thực tế, FactSales có thể có nhiều dòng sản phẩm trên một đơn; vì vậy Order Count phải dùng DISTINCTCOUNT(OrderID).

### 2.3. Tạo DimDate

Trong Power BI Desktop, chọn Modeling → New table:

~~~dax
DimDate =
CALENDAR (
    DATE ( 2025, 1, 1 ),
    DATE ( 2026, 12, 31 )
)
~~~

Tạo một số calculated columns riêng:

~~~dax
Year =
YEAR ( DimDate[Date] )
~~~

~~~dax
Month No =
MONTH ( DimDate[Date] )
~~~

~~~dax
Month =
FORMAT ( DimDate[Date], "MMM" )
~~~

~~~dax
Year Month =
FORMAT ( DimDate[Date], "yyyy-MM" )
~~~

Đặt relationship active từ DimDate[Date] đến FactSales[OrderDate]. Đánh dấu DimDate là date table sau khi xác nhận Date duy nhất, không null và liên tục.

Nếu dữ liệu fact có OrderDate dạng DateTime, tạo cột ngày phù hợp ở nguồn hoặc Power Query để relationship khớp với DimDate[Date] kiểu Date.

### 2.4. Vì sao date table quan trọng?

SAMEPERIODLASTYEAR cần một tập ngày được xác định bởi ngữ cảnh hiện tại rồi dịch sang cùng kỳ năm trước. Date table nên:

- Có một dòng cho mỗi ngày trong phạm vi.
- Không có ngày trùng hoặc thiếu.
- Có relationship đúng đến fact.
- Được đánh dấu là date table khi phù hợp.
- Có đủ phạm vi ngày cho cả kỳ hiện tại và kỳ so sánh.

Nếu thiếu ngày ở DimDate hoặc fact relationship không đúng, kết quả so sánh kỳ có thể thiếu hoặc sai.

## 3. Tạo các measure cơ sở

Calculation group không thay thế định nghĩa KPI. Trước hết, hãy tạo explicit measure cho từng chỉ số.

### 3.1. Net Sales

~~~dax
Net Sales =
SUM ( FactSales[NetSalesVND] )
~~~

Measure trả doanh thu thuần trong filter context hiện tại.

### 3.2. Units Sold

~~~dax
Units Sold =
SUM ( FactSales[Quantity] )
~~~

Measure trả tổng số lượng bán trong ngữ cảnh hiện tại.

### 3.3. Gross Profit

~~~dax
Gross Profit =
SUM ( FactSales[GrossProfitVND] )
~~~

Measure trả tổng lợi nhuận gộp theo định nghĩa của dữ liệu nguồn.

### 3.4. Gross Margin %

~~~dax
Gross Margin % =
DIVIDE (
    [Gross Profit],
    [Net Sales]
)
~~~

Đặt format của measure là Percentage. Đây là tỷ lệ được tính lại từ tổng lợi nhuận gộp và doanh thu trong filter context, không phải tổng các tỷ lệ theo từng dòng.

### 3.5. Order Count

~~~dax
Order Count =
DISTINCTCOUNT ( FactSales[OrderID] )
~~~

Nếu FactSales có nhiều dòng cho một OrderID, DISTINCTCOUNT vẫn đếm mỗi đơn một lần.

### 3.6. Định dạng measure cơ sở

| Measure | Kết quả ví dụ năm 2026 | Format |
|---|---:|---|
| Net Sales | 1.000.000 | Currency/Whole number, VND |
| Units Sold | 1.200 | Whole number |
| Gross Profit | 250.000 | Currency/Whole number, VND |
| Gross Margin % | 25% | Percentage |
| Order Count | 2 | Whole number |

Format cơ sở là nguồn để calculation group giữ định dạng khi trả Current, Previous Year hoặc YoY Δ.

## 4. Calculation group hoạt động như thế nào?

### 4.1. Calculation group

Calculation group là một cấu trúc trong semantic model chứa một hoặc nhiều calculation item. Khi calculation item được áp dụng trong filter context, biểu thức của nó thay thế measure hiện hành bằng một phép biến đổi.

Ví dụ, khi visual đang tính [Net Sales] và calculation item Previous Year được chọn, SELECTEDMEASURE() tham chiếu [Net Sales]. Calculation item đặt measure đó vào CALCULATE với tập ngày của cùng kỳ năm trước.

Khi visual chuyển sang [Units Sold], cùng calculation item tham chiếu [Units Sold] mà không cần viết lại logic.

### 4.2. Calculation item

Mỗi calculation item có:

- Tên hiển thị, ví dụ Previous Year.
- Expression: biểu thức DAX biến đổi measure.
- Format String Expression tùy chọn: biểu thức xác định cách hiển thị kết quả.
- Ordinal: thứ tự sắp xếp trong calculation group.

Các item trong bài:

| Calculation item | Ý nghĩa |
|---|---|
| Current | Giá trị measure trong kỳ đang chọn |
| Previous Year | Measure trong cùng kỳ năm trước |
| YoY Δ | Giá trị hiện tại trừ giá trị cùng kỳ năm trước |
| YoY % | Chênh lệch chia cho giá trị cùng kỳ năm trước |

### 4.3. SELECTEDMEASURE()

SELECTEDMEASURE() trả về measure đang được tính trong ngữ cảnh calculation item. Hàm này được dùng trong calculation item expression và format string expression.

Không dùng SELECTEDMEASURE() như một hàm thông thường bên trong measure cơ sở. Nó dành cho calculation group và các ngữ cảnh được hỗ trợ.

### 4.4. Calculation group chủ yếu làm việc với explicit measure

Hãy tạo explicit measure như [Net Sales] hoặc [Units Sold] rồi dùng trong visual. Calculation group không phải cơ chế áp dụng chung cho phép tổng hợp implicit được tạo tự động khi kéo cột số vào visual.

Khi semantic model có calculation group, cần tổ chức các KPI thành explicit measure có tên, mô tả và format rõ ràng. Điều này giúp kiểm soát phép biến đổi và tránh người dùng tạo tổng hợp tùy ý.

## 5. Tạo calculation group trong Tabular Editor

### 5.1. Chuẩn bị

Trước khi tạo:

1. Lưu file PBIX hoặc phiên làm việc semantic model.
2. Xác nhận DimDate và các measure cơ sở hoạt động đúng.
3. Kiểm tra phiên bản Power BI Desktop và Tabular Editor đang dùng hỗ trợ calculation group.
4. Mở Tabular Editor từ External Tools hoặc kết nối đến model theo quy trình của tổ chức.

Tên menu có thể khác giữa các phiên bản Tabular Editor. Các bước dưới đây mô tả cấu trúc cần tạo, không phụ thuộc tuyệt đối vào vị trí nút.

### 5.2. Tạo nhóm

Trong Tabular Editor:

1. Tạo Calculation Group mới.
2. Đổi tên bảng calculation group thành Period Comparison.
3. Đổi tên calculation group column thành Period Comparison.
4. Đặt Precedence theo quy ước của model nếu có calculation group khác.
5. Tạo các calculation item theo thứ tự: Current, Previous Year, YoY Δ, YoY %.
6. Đặt Ordinal lần lượt 0, 1, 2, 3 để kiểm soát thứ tự hiển thị.
7. Nhập expression và format string expression cho từng item.
8. Lưu thay đổi vào model và quay lại Power BI Desktop.

Calculation group không cần tạo relationship đến các bảng dữ liệu.

### 5.3. Lưu ý công cụ và môi trường

Khả năng authoring và triển khai calculation group phụ thuộc phiên bản công cụ, loại semantic model, quyền chỉnh sửa và môi trường workspace. Nếu chỉnh sửa model đã publish qua XMLA endpoint, cần xác minh quyền ghi và năng lực workspace theo chính sách hiện hành.

Không thay đổi semantic model production trực tiếp khi chưa có quy trình versioning, kiểm thử và phát hành được tổ chức phê duyệt.

## 6. Viết calculation item Current và Previous Year

### 6.1. Current

Expression:

~~~dax
SELECTEDMEASURE()
~~~

Current trả về measure hiện hành trong filter context đang có. Item này hữu ích khi đặt calculation group vào cột của Matrix để hiển thị Current cạnh Previous Year và các phép so sánh.

Format String Expression:

~~~dax
SELECTEDMEASUREFORMATSTRING()
~~~

Biểu thức giữ format string của measure gốc, ví dụ VND, số nguyên hoặc phần trăm.

### 6.2. Previous Year

Expression:

~~~dax
CALCULATE (
    SELECTEDMEASURE(),
    SAMEPERIODLASTYEAR ( DimDate[Date] )
)
~~~

CALCULATE thay đổi filter context ngày sang cùng kỳ năm trước. SELECTEDMEASURE() vẫn là KPI hiện tại, ví dụ Net Sales hoặc Gross Profit.

Format String Expression:

~~~dax
SELECTEDMEASUREFORMATSTRING()
~~~

Kết quả Previous Year giữ đơn vị của measure gốc.

### 6.3. Ví dụ ngữ cảnh

Nếu visual đang lọc tháng 11/2026:

- Current tính measure trên các ngày tháng 11/2026.
- Previous Year tính cùng measure trên các ngày tháng 11/2025.

Nếu người dùng chọn ngày 01/11/2026 đến 15/11/2026, SAMEPERIODLASTYEAR dịch tập ngày đó sang khoảng tương ứng của năm trước, thay vì tự động lấy cả tháng 11.

### 6.4. Kiểm tra kỳ trước có dữ liệu

Nếu fact không có dữ liệu ở cùng kỳ năm trước, Previous Year có thể trả BLANK. Không tự thay BLANK thành 0 trừ khi định nghĩa nghiệp vụ yêu cầu coi không có dữ liệu là 0.

Cần phân biệt:
- Không có dữ liệu ở kỳ trước.
- Có dữ liệu nhưng giá trị bằng 0.
- Measure không xác định được do mẫu số bằng 0.

## 7. Viết calculation item YoY Δ và YoY %

### 7.1. YoY Δ

Expression:

~~~dax
VAR CurrentValue =
    SELECTEDMEASURE()
VAR PreviousValue =
    CALCULATE (
        SELECTEDMEASURE(),
        SAMEPERIODLASTYEAR ( DimDate[Date] )
    )
RETURN
    CurrentValue - PreviousValue
~~~

Format String Expression:

~~~dax
SELECTEDMEASUREFORMATSTRING()
~~~

YoY Δ giữ đơn vị gốc của measure:

- Net Sales: VND.
- Units Sold: đơn vị sản phẩm.
- Gross Profit: VND.
- Gross Margin %: chênh lệch tỷ lệ, cần diễn giải bằng điểm phần trăm.

### 7.2. YoY %

Expression:

~~~dax
VAR CurrentValue =
    SELECTEDMEASURE()
VAR PreviousValue =
    CALCULATE (
        SELECTEDMEASURE(),
        SAMEPERIODLASTYEAR ( DimDate[Date] )
    )
RETURN
    DIVIDE (
        CurrentValue - PreviousValue,
        PreviousValue
    )
~~~

Format String Expression:

~~~dax
"0.0%;-0.0%;0.0%"
~~~

YoY % đo mức thay đổi tương đối so với giá trị kỳ trước. Nó không phải chênh lệch tuyệt đối và cũng không phải điểm phần trăm.

### 7.3. Phân biệt YoY Δ và YoY %

Giả sử doanh thu tăng từ 800.000 lên 1.000.000 VND:

- YoY Δ = 200.000 VND.
- YoY % = 200.000 / 800.000 = 25%.

Với biên lợi nhuận tăng từ 20% lên 25%:

- YoY Δ = 25% - 20% = 5 điểm phần trăm.
- YoY % = (25% - 20%) / 20% = 25% thay đổi tương đối.

Hai con số 5 điểm phần trăm và 25% trả lời hai câu hỏi khác nhau. Khi báo cáo Gross Margin %, hãy ghi rõ nhãn và đơn vị để người dùng không diễn giải nhầm.

### 7.4. PreviousValue bằng 0 hoặc BLANK

DIVIDE trả BLANK khi mẫu số bằng 0 hoặc không hợp lệ, trừ khi có alternate result. Đây thường là hành vi phù hợp vì phần trăm tăng trưởng không xác định khi kỳ trước bằng 0.

Nếu doanh nghiệp muốn hiển thị một ký hiệu như “New” khi kỳ trước bằng 0 và kỳ hiện tại lớn hơn 0, nên thiết kế cách trình bày riêng. Không ép một tỷ lệ số học không xác định thành một con số tùy ý.

## 8. Dynamic format string và đơn vị hiển thị

### 8.1. Vì sao không dùng FORMAT()?

Không nên viết calculation item YoY % bằng:

~~~dax
FORMAT (
    DIVIDE ( CurrentValue - PreviousValue, PreviousValue ),
    "0.0%"
)
~~~

FORMAT() trả về Text. Khi measure biến thành text, visual có thể mất khả năng sắp xếp số, tổng hợp, conditional formatting hoặc xử lý trục số như một giá trị numeric.

Thay vào đó, giữ expression trả về số và cấu hình Format String Expression riêng.

### 8.2. Giữ định dạng gốc

SELECTEDMEASUREFORMATSTRING() lấy format string của measure đang được đánh giá. Dùng cho Current, Previous Year và YoY Δ để:

- Net Sales vẫn hiển thị VND.
- Units Sold vẫn hiển thị số nguyên.
- Gross Profit vẫn hiển thị VND.
- Gross Margin % vẫn hiển thị phần trăm.

### 8.3. Định dạng YoY %

YoY % luôn là một tỷ lệ thay đổi, nên format string có thể là:

~~~dax
"0.0%;-0.0%;0.0%"
~~~

Nếu tổ chức dùng số chữ số thập phân hoặc quy ước âm khác, hãy thay format string theo chuẩn báo cáo.

### 8.4. Format string không đổi giá trị

Format string chỉ thay cách hiển thị. Nó không nhân, chia hoặc chuyển đổi giá trị số.

Ví dụ giá trị 0,25 với format Percentage hiển thị 25%. Không nhân biểu thức với 100 rồi lại dùng format Percentage, nếu không kết quả hiển thị sẽ thành 2.500%.

## 9. Áp dụng calculation group cho nhiều measure

### 9.1. Dùng calculation group trong Matrix

Trong Power BI Desktop:

1. Tạo một Matrix visual.
2. Đưa measure Net Sales, Units Sold, Gross Profit, Gross Margin % và Order Count vào Values.
3. Đưa Period Comparison[Period Comparison] vào Columns.
4. Lọc DimDate[Year] = 2026 và DimDate[Month No] = 11.
5. Kiểm tra bốn calculation item xuất hiện theo Ordinal.

Mỗi measure được đánh giá qua từng calculation item. Một calculation group có thể tạo bảng so sánh cho nhiều KPI cùng lúc.

### 9.2. Dùng calculation group trong slicer

Có thể đưa Period Comparison[Period Comparison] vào slicer để người dùng chọn cách xem:

- Current.
- Previous Year.
- YoY Δ.
- YoY %.

Bật Single select nếu thiết kế chỉ cho phép một phép biến đổi tại một thời điểm. Nếu muốn hiển thị nhiều phép so sánh cùng lúc, dùng calculation group column trong Matrix hoặc thiết kế multi-selection có chủ đích.

### 9.3. Chọn mặc định và xử lý không chọn

Nếu calculation group không bị lọc bởi slicer hoặc visual, measure cơ sở được tính trong filter context hiện tại mà không có calculation item được chọn.

Nếu báo cáo yêu cầu mặc định Current, có thể đặt lựa chọn mặc định ở trải nghiệm report hoặc dùng item Current trong visual. Hãy kiểm tra hành vi khi xóa lựa chọn, chọn nhiều item và dùng bookmark.

### 9.4. Không cần measure PY riêng cho từng KPI

Sau khi tạo Period Comparison, không cần tạo thêm:
- Net Sales PY.
- Units Sold PY.
- Gross Profit PY.
- Gross Margin PY.
- Order Count PY.

Thay vào đó, giữ các measure cơ sở và dùng calculation item Previous Year. Điều này giảm số lượng measure trùng logic và tập trung việc bảo trì.

## 10. Giới hạn calculation item với ISSELECTEDMEASURE

### 10.1. Không phải measure nào cũng phù hợp

Một phép so sánh kỳ chung có thể không phù hợp với mọi measure.

Ví dụ:
- Net Sales và Gross Profit có thể dùng YoY Δ và YoY %.
- Units Sold có thể dùng YoY Δ và YoY %.
- Gross Margin % có thể dùng YoY Δ theo điểm phần trăm và YoY % theo thay đổi tương đối.
- Một measure dạng nhãn, trạng thái hoặc số dư tồn kho có thể cần logic riêng.

Không áp một phép biến đổi chỉ vì measure có thể được gọi bằng SELECTEDMEASURE().

### 10.2. Dùng ISSELECTEDMEASURE

ISSELECTEDMEASURE cho phép kiểm tra measure đang được áp dụng. Ví dụ, nếu calculation item YoY % chỉ được hỗ trợ cho nhóm measure đã duyệt:

~~~dax
VAR IsSupportedMeasure =
    ISSELECTEDMEASURE (
        [Net Sales],
        [Units Sold],
        [Gross Profit],
        [Gross Margin %],
        [Order Count]
    )
RETURN
    IF (
        IsSupportedMeasure,
        DIVIDE (
            SELECTEDMEASURE()
                - CALCULATE (
                    SELECTEDMEASURE(),
                    SAMEPERIODLASTYEAR ( DimDate[Date] )
                ),
            CALCULATE (
                SELECTEDMEASURE(),
                SAMEPERIODLASTYEAR ( DimDate[Date] )
            )
        ),
        BLANK ()
    )
~~~

Nếu measure không thuộc danh sách, item trả BLANK thay vì tạo một kết quả có vẻ hợp lệ nhưng không có ý nghĩa.

### 10.3. SELECTEDMEASURENAME

SELECTEDMEASURENAME() trả tên measure hiện tại. Hàm này có thể hỗ trợ logic ngoại lệ hoặc kiểm tra, nhưng khi cần nhận diện measure cụ thể, ISSELECTEDMEASURE thường rõ ràng và an toàn hơn với thao tác đổi tên measure trong công cụ mô hình.

### 10.4. Measure số dư và measure tỷ lệ

Với số dư tồn kho, doanh nghiệp có thể cần so sánh số dư tại ngày cuối kỳ thay vì cộng giá trị từng ngày. Measure cơ sở phải định nghĩa đúng logic semi-additive trước khi calculation group dịch ngữ cảnh thời gian.

Với tỷ lệ, phải xác định:
- YoY Δ là chênh lệch tuyệt đối của tỷ lệ, thường diễn giải bằng điểm phần trăm.
- YoY % là phần trăm thay đổi tương đối của tỷ lệ.

Nếu KPI không có phép so sánh hợp lý, loại khỏi calculation item bằng ISSELECTEDMEASURE hoặc tạo calculation item riêng.

## 11. Tương tác giữa calculation groups

### 11.1. Precedence

Một semantic model có thể có nhiều calculation group, ví dụ:
- Period Comparison.
- Currency Conversion.
- Scenario Selection.

Precedence xác định thứ tự các calculation group được kết hợp khi cùng tác động lên một measure. Nếu thứ tự thay đổi, kết quả cũng có thể thay đổi.

Hãy:
- Đặt Precedence theo quy ước của model.
- Ghi lại mục đích của từng nhóm.
- Kiểm thử các tổ hợp thường dùng.
- Tránh tạo nhiều nhóm cùng biến đổi một filter context mà không hiểu thứ tự.

Không sao chép một giá trị Precedence từ model khác mà không xem logic kết hợp.

### 11.2. Slicer và nhiều lựa chọn

Khi người dùng chọn nhiều calculation item, biểu thức có thể được kết hợp theo cách không như kỳ vọng hoặc phụ thuộc selection expression của calculation group. Nếu report chỉ cần một cách xem, bật Single select.

Khi cần nhiều cột Current/PY/YoY, đặt calculation group column vào Matrix để từng item được đánh giá riêng thay vì yêu cầu người dùng multi-select trong slicer.

### 11.3. Calculation group không phải dimension nghiệp vụ

Không nối Period Comparison với FactSales hoặc DimDate bằng relationship thông thường. Nó là cơ chế biến đổi measure, không phải một thuộc tính như sản phẩm, khách hàng hay khu vực.

Đưa cột calculation group vào visual hoặc filter context để áp item lên measure.

## 12. Các trường hợp thời gian cần lưu ý

### 12.1. Cùng kỳ năm trước không đồng nghĩa với cả năm trước

SAMEPERIODLASTYEAR dịch tập ngày đang được chọn sang cùng kỳ năm trước. Nếu visual đang ở tháng 11/2026, kết quả là tháng 11/2025. Nếu visual đang chọn ngày 01–15/11/2026, kết quả là ngày tương ứng năm trước.

Đừng thay đổi sang cả năm trước khi người dùng chỉ chọn một tháng hoặc một khoảng ngày.

### 12.2. Năm tài chính

Nếu doanh nghiệp dùng năm tài chính khác năm dương lịch, cần xác định rõ ngày bắt đầu/kết thúc kỳ và cách so sánh. Có thể dùng date table có Fiscal Year, Fiscal Period và logic dịch kỳ riêng.

Đối với lịch 4-4-5 hoặc lịch bán lẻ không theo tháng dương lịch, SAMEPERIODLASTYEAR có thể không phản ánh đúng “cùng kỳ” theo lịch nghiệp vụ. Cần dùng khóa kỳ và mapping ngày/kỳ do tổ chức quản trị.

### 12.3. Kỳ đầu tiên không có dữ liệu trước đó

Nếu model chỉ có dữ liệu từ 2025, Previous Year cho 2025 có thể BLANK vì 2024 không có dữ liệu. Đây không phải lỗi calculation group.

Cần nạp đủ lịch sử hoặc hiển thị BLANK có chủ đích. Không tự gán kỳ trước bằng 0 khi không có dữ liệu.

### 12.4. Ngày nhuận và biên kỳ

SAMEPERIODLASTYEAR có quy tắc xử lý ngày nhuận và dịch kỳ theo time intelligence. Nếu KPI cần so sánh ngày bán lẻ tương đương hoặc ngày làm việc tương đương, phải định nghĩa mapping riêng và kiểm thử các ngày biên.

### 12.5. Ngữ cảnh ngày rỗng hoặc không liên tục

Nếu visual không lọc ngày, Previous Year có thể tính trên toàn bộ tập ngày trong model theo ngữ cảnh hiện hành. Nếu date table không liên tục hoặc relationship sai, kết quả có thể không phản ánh cùng kỳ.

Kiểm tra date table và filter context trước khi kết luận calculation item sai.

## 13. Kiểm thử calculation group

### 13.1. Kết quả kỳ vọng của dữ liệu mẫu

Khi lọc DimDate vào tháng 11/2026, số liệu đối soát:

| Measure | Current 2026 | Previous Year 2025 | YoY Δ | YoY % |
|---|---:|---:|---:|---:|
| Net Sales | 1.000.000 | 800.000 | 200.000 | 25,0% |
| Units Sold | 1.200 | 1.000 | 200 | 20,0% |
| Gross Profit | 250.000 | 160.000 | 90.000 | 56,3% |
| Gross Margin % | 25,0% | 20,0% | +5 điểm phần trăm | 25,0% |
| Order Count | 2 | 2 | 0 | 0,0% |

Gross Margin % cho thấy hai cách diễn giải:
- YoY Δ = +5 điểm phần trăm.
- YoY % = +25% thay đổi tương đối so với mức 20% trước đó.

### 13.2. Kiểm tra từng calculation item

Tạo Matrix có:
- Rows: các measure cơ sở.
- Columns: Period Comparison.
- Filter: tháng 11/2026.

Kiểm:
- Current trùng measure cơ sở.
- Previous Year trùng kết quả measure khi lọc tháng 11/2025.
- YoY Δ bằng Current trừ Previous Year.
- YoY % bằng YoY Δ chia Previous Year.
- Format string giữ VND, số nguyên và phần trăm phù hợp.

### 13.3. Kiểm tra filter context

Thử:
- Toàn tháng 11/2026.
- Ngày 01–15/11/2026.
- Chọn năm 2025.
- Chọn một sản phẩm hoặc khu vực.
- Không có dữ liệu ở kỳ trước.
- Kỳ trước có giá trị bằng 0.

Calculation item phải giữ các filter không liên quan đến ngày, như sản phẩm hoặc khu vực, trong khi thay đổi tập ngày theo phép so sánh.

### 13.4. Kiểm tra format string

Xác nhận:
- Net Sales Current/PY/Δ hiển thị VND.
- Units Sold Current/PY/Δ hiển thị số nguyên.
- Gross Margin % Current/PY/Δ hiển thị tỷ lệ và được diễn giải đúng.
- Tất cả YoY % hiển thị Percentage.
- Visual vẫn xử lý kết quả như số, không phải text.

### 13.5. Kiểm tra measure không tương thích

Đưa một measure không nằm trong danh sách hỗ trợ vào Matrix. Nếu dùng ISSELECTEDMEASURE, xác nhận calculation item trả BLANK hoặc hành vi fallback đã được thiết kế.

Kiểm tra cả measure có mẫu số bằng 0 và measure số dư cuối kỳ để tránh áp dụng phép so sánh sai ngữ nghĩa.

### 13.6. Kiểm thử hiệu năng

So sánh:
- Model trước và sau khi tạo calculation group.
- Thời gian mở Matrix với nhiều measure.
- Số lượng calculation item được hiển thị.
- Các phép đo khi có nhiều calculation group.
- Query plan và thời gian bằng Performance Analyzer hoặc công cụ phù hợp.

Calculation group giảm trùng lặp logic nhưng không đảm bảo truy vấn luôn nhanh hơn. Mỗi cell trong visual vẫn cần đánh giá measure qua calculation item tương ứng.

## 14. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Tạo một bộ measure PY/YoY cho mọi KPI | Nhiều measure trùng logic | Dùng calculation group cho phép biến đổi dùng chung |
| Không tạo explicit measure | Calculation group không áp dụng như kỳ vọng | Tạo measure có tên cho KPI |
| Dùng SELECTEDMEASURE ngoài calculation item | DAX không hợp lệ trong ngữ cảnh đó | Chỉ dùng ở calculation item/format string expression được hỗ trợ |
| Date table thiếu ngày hoặc relationship sai | SAMEPERIODLASTYEAR trả kết quả sai/thiếu | Chuẩn hóa DimDate và relationship |
| Dùng FORMAT() trong expression | Kết quả thành Text | Dùng dynamic format string expression |
| Dùng YoY % cho mọi loại measure | Có thể tạo ý nghĩa nghiệp vụ sai | Dùng ISSELECTEDMEASURE và item riêng |
| Nhầm 5 điểm phần trăm với 5% tăng trưởng | Diễn giải sai biên lợi nhuận | Phân biệt YoY Δ và YoY % |
| Previous Year bằng BLANK nhưng tự đổi thành 0 | Che giấu thiếu dữ liệu lịch sử | Xác định rõ chính sách hiển thị |
| Chọn nhiều calculation item ngoài dự kiến | Kết quả kết hợp khó hiểu | Single select hoặc thiết kế selection expression |
| Không quản lý Precedence | Nhiều nhóm biến đổi theo thứ tự không mong muốn | Quy định và kiểm thử Precedence |
| Áp dụng cho measure số dư bằng phép cộng thời gian | Số liệu tồn kho sai | Thiết kế measure semi-additive phù hợp |
| Dùng lịch dương lịch cho lịch 4-4-5 | So sánh kỳ sai | Xây mapping fiscal period |
| Quên format string expression | VND, số lượng hoặc tỷ lệ hiển thị sai | Dùng SELECTEDMEASUREFORMATSTRING và format cho YoY % |
| Tưởng calculation group tạo measure mới | Fields pane khó hiểu | Đặt tên group/item rõ và mô tả cách dùng |

## 15. Bài tập thực hành

Dùng mô hình và dữ liệu FactSales ở mục 2. Tạo các measure cơ sở ở mục 3 và calculation group Period Comparison gồm Current, Previous Year, YoY Δ và YoY %.

**Câu 1.** Giải thích vì sao calculation group giảm số measure trùng lặp khi nhiều KPI cần cùng phép so sánh kỳ.

**Câu 2.** Viết calculation item Current và Previous Year. Vai trò của SELECTEDMEASURE() là gì?

**Câu 3.** Viết calculation item YoY Δ và YoY %. Vì sao cần VAR CurrentValue và PreviousValue?

**Câu 4.** Khi lọc tháng 11/2026, Previous Year phải sử dụng tập ngày nào?

**Câu 5.** Tính Net Sales YoY Δ và YoY % từ dữ liệu mẫu.

**Câu 6.** Tính Units Sold YoY Δ và YoY %.

**Câu 7.** Tính Gross Profit YoY Δ và YoY %.

**Câu 8.** Gross Margin % tăng từ 20% lên 25%. Phân biệt YoY Δ với YoY %.

**Câu 9.** Viết Format String Expression để giữ format gốc cho Current và YoY Δ, đồng thời hiển thị YoY % dưới dạng Percentage.

**Câu 10.** Vì sao không nên dùng FORMAT() trong calculation item YoY %?

**Câu 11.** Dùng ISSELECTEDMEASURE để chỉ cho phép một nhóm explicit measure được tính YoY %.

**Câu 12.** Giải thích Precedence khi model có thêm calculation group Currency Conversion.

**Câu 13.** Nêu các điều kiện của DimDate để SAMEPERIODLASTYEAR cho kết quả đúng.

**Câu 14.** Thiết kế Matrix để hiển thị nhiều KPI theo Current, Previous Year, YoY Δ và YoY %.

**Câu 15.** Đề xuất các trường hợp biên cần kiểm thử trước khi phát hành calculation group.

### Gợi ý tự đối chiếu

1. Calculation item dùng SELECTEDMEASURE() để áp một phép biến đổi lên measure hiện hành, nên không cần nhân bản cùng logic cho từng KPI.
2. Current = SELECTEDMEASURE(); Previous Year = CALCULATE(SELECTEDMEASURE(), SAMEPERIODLASTYEAR(DimDate[Date])).
3. YoY Δ là Current trừ Previous; YoY % là chênh lệch chia Previous. VAR giúp tránh viết lại biểu thức và làm rõ hai giá trị so sánh.
4. Các ngày tháng 11/2025 tương ứng với tập ngày tháng 11/2026 đang chọn.
5. Net Sales: 1.000.000 - 800.000 = 200.000 VND; YoY % = 200.000 / 800.000 = 25%.
6. Units Sold: 1.200 - 1.000 = 200; YoY % = 200 / 1.000 = 20%.
7. Gross Profit: 250.000 - 160.000 = 90.000 VND; YoY % = 90.000 / 160.000 = 56,25%.
8. YoY Δ = +5 điểm phần trăm; YoY % = 5% / 20% = 25% thay đổi tương đối.
9. Current/YoY Δ: SELECTEDMEASUREFORMATSTRING(); YoY %: "0.0%;-0.0%;0.0%".
10. FORMAT() chuyển kết quả thành Text; format string expression giữ giá trị numeric.
11. Dùng ISSELECTEDMEASURE với danh sách measure được duyệt; trả BLANK hoặc fallback đã định nghĩa nếu measure không tương thích.
12. Precedence xác định thứ tự các calculation group được kết hợp; cần ghi rõ và kiểm thử phép đổi tiền trước/sau dịch kỳ.
13. Date duy nhất, liên tục, không null, relationship active đến fact và đủ dữ liệu kỳ trước; đánh dấu date table theo yêu cầu.
14. Rows chứa measures; Columns chứa Period Comparison[Period Comparison]; filter DimDate[Year] = 2026 và DimDate[Month No] = 11.
15. Không có kỳ trước, kỳ trước bằng 0, tỷ lệ, số dư tồn kho, partial period, filter sản phẩm/khu vực, multi-select và kết hợp calculation group.

### Checklist nghiệm thu calculation group

- [ ] Measure cơ sở là explicit measure có định nghĩa và tên rõ.
- [ ] DimDate có ngày duy nhất, liên tục, không null.
- [ ] Relationship DimDate đến FactSales active và đúng kiểu dữ liệu.
- [ ] DimDate được đánh dấu là date table khi phù hợp.
- [ ] Calculation group có tên và column dễ hiểu.
- [ ] Calculation item Current trả SELECTEDMEASURE().
- [ ] Previous Year dịch đúng tập ngày bằng SAMEPERIODLASTYEAR.
- [ ] YoY Δ bằng Current trừ Previous Year.
- [ ] YoY % dùng DIVIDE và xử lý kỳ trước bằng 0.
- [ ] Format String Expression giữ format gốc cho Current, Previous Year và YoY Δ.
- [ ] YoY % có format Percentage.
- [ ] Biên lợi nhuận được diễn giải theo điểm phần trăm và thay đổi tương đối.
- [ ] Measure không tương thích được loại bằng ISSELECTEDMEASURE hoặc logic riêng.
- [ ] Calculation group được áp dụng trên Matrix/slicer đúng thiết kế.
- [ ] Single select hoặc hành vi multi-select được xác định.
- [ ] Precedence được ghi nhận nếu có nhiều calculation group.
- [ ] Đã kiểm tra kỳ rỗng, kỳ trước bằng 0 và partial period.
- [ ] Đã kiểm tra filter sản phẩm, khách hàng và khu vực.
- [ ] Đã đối soát Current, Previous Year, YoY Δ và YoY % với phép tính độc lập.
- [ ] Đã kiểm tra performance và quyền triển khai model.

**Ghi nhớ:** Calculation group tách measure nghiệp vụ khỏi phép biến đổi dùng chung. SELECTEDMEASURE() cho phép một calculation item áp dụng lên nhiều explicit measure; SAMEPERIODLASTYEAR dịch ngữ cảnh ngày; YoY Δ giữ đơn vị gốc còn YoY % là thay đổi tương đối. Dùng dynamic format string để giữ kết quả dạng số, kiểm soát measure tương thích và kiểm thử precedence trước khi phát hành.
