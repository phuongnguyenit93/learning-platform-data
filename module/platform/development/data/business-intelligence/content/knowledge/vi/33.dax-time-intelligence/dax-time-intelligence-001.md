# Kiểm tra bảng ngày trước khi sử dụng hàm phân tích thời gian

> **Chương:** Phân tích thời gian với DAX  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Các hàm phân tích thời gian kiểu cổ điển (classic time intelligence) như TOTALYTD, SAMEPERIODLASTYEAR, DATEADD và DATESINPERIOD phụ thuộc vào một lịch ngày được thiết kế đúng. Nếu bảng ngày thiếu một ngày, có ngày trùng, chứa BLANK hoặc chỉ có những ngày xuất hiện trong bảng bán hàng, kết quả YTD và so sánh cùng kỳ có thể sai hoặc khó giải thích.

Trước khi viết measure time intelligence, hãy kiểm tra bảng ngày như kiểm tra một dimension quan trọng của mô hình BI: ngày phải duy nhất, không trống, liên tục, bao phủ trọn năm; cột ngày phải đúng kiểu dữ liệu; quan hệ tới bảng fact phải hoạt động; và bảng phải được đánh dấu là Date table trong Power BI khi dùng classic time intelligence.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao bảng ngày phải có một dòng cho mỗi ngày lịch.
2. Phân biệt ngày thiếu trong Date table với ngày không có giao dịch trong fact table.
3. Tạo DimDate bằng CALENDAR và bổ sung các thuộc tính lịch.
4. Kiểm tra ngày trùng, BLANK, ngày bị thiếu và phạm vi năm.
5. Kiểm tra kiểu dữ liệu Date và quan hệ một-nhiều với bảng Sales.
6. Đánh dấu bảng ngày bằng Mark as date table.
7. Sắp xếp MonthName và YearMonth đúng thứ tự thời gian.
8. Kiểm tra các ngày trong fact có khớp với lịch hay không.
9. Chạy thử một measure time intelligence sau khi các điều kiện đã đạt.
10. Nhận biết những trường hợp cần lịch tài chính hoặc nhiều vai trò ngày.

## 2. Vì sao phải kiểm tra bảng ngày trước?

Một báo cáo thường cần trả lời:

- Doanh thu từ đầu năm đến ngày hiện tại (YTD).
- Doanh thu cùng kỳ năm trước.
- Tăng trưởng theo tháng hoặc năm.
- Doanh thu lũy kế theo quý tài chính.
- Tổng doanh thu trong 12 tháng gần nhất.

Các phép tính này dựa trên một trục thời gian có thứ tự và liên tục. Nếu ngày 29/02/2024 bị thiếu, khoảng thời gian 2024 không còn là một chuỗi ngày đầy đủ. Nếu bảng ngày chỉ chứa ngày có bán hàng, cuối tuần hoặc ngày nghỉ không có giao dịch sẽ biến mất khỏi trục thời gian.

Một Date table chuẩn phải mô tả **lịch**, không phải chỉ liệt kê những ngày có giao dịch.

## 3. Phân biệt Date table và Sales fact

Date table và bảng fact có vai trò khác nhau:

| Đặc điểm | DimDate | Sales |
|---|---|---|
| Grain | Một dòng cho mỗi ngày lịch | Một dòng cho mỗi giao dịch hoặc dòng bán hàng |
| Ngày cuối tuần không có giao dịch | Vẫn phải có | Có thể không có dòng |
| Ngày lễ không có giao dịch | Vẫn phải có | Có thể không có dòng |
| Ngày trùng | Không được phép trong cột Date khóa | Có thể nhiều giao dịch cùng ngày |
| Ngày BLANK | Không được phép trong cột Date | Cần kiểm tra và xử lý theo nghiệp vụ |
| Vai trò | Cung cấp ngữ cảnh lịch | Lưu số liệu cần tổng hợp |

Ví dụ: nếu cửa hàng không bán hàng vào Chủ nhật, DimDate vẫn có tất cả các ngày Chủ nhật. Sales không cần tạo một dòng doanh thu bằng 0 cho từng ngày Chủ nhật. Khi đặt ngày lên trục biểu đồ, dimension sẽ cung cấp chuỗi ngày đầy đủ.

## 4. Điều kiện của một bảng ngày đạt chuẩn

Với classic DAX time intelligence trong Power BI, hãy xác nhận các điều kiện sau:

| Điều kiện | Ý nghĩa | Cách kiểm tra |
|---|---|---|
| Một dòng cho mỗi ngày | Không có hai dòng cùng ngày | DISTINCTCOUNT(Date) = COUNTROWS(DimDate) |
| Không có BLANK | Cột Date không có giá trị trống | Đếm BLANK bằng 0 |
| Liên tục | Không thiếu bất kỳ ngày lịch nào giữa ngày đầu và cuối | Số dòng bằng số ngày theo DATEDIFF + 1 |
| Phủ trọn năm | Bao phủ trọn các năm lịch hoặc năm tài chính theo quy ước model | Kiểm tra MIN(Date), MAX(Date) và ranh giới năm |
| Kiểu dữ liệu đúng | Cột khóa lịch có kiểu Date | Kiểm tra Data type |
| Được đánh dấu Date table | Power BI nhận diện rõ bảng ngày | Table tools → Mark as date table |
| Quan hệ đúng | Date dimension lọc được fact | Kiểm tra relationship trong Model view |

Ngày phải duy nhất trong DimDate, nhưng ngày trong Sales có thể lặp lại vì nhiều giao dịch phát sinh cùng ngày.

## 5. Ví dụ ngày nhuận và ngày bị thiếu

Giả sử DimDate cần bao phủ từ 01/01/2024 đến 31/12/2026:

- Năm 2024 có 366 ngày vì là năm nhuận.
- Năm 2025 có 365 ngày.
- Năm 2026 có 365 ngày.
- Tổng cộng phải có **1.096 ngày**.

Nếu bảng chỉ có 1.095 dòng vì thiếu 29/02/2024, số ngày không đạt yêu cầu dù ngày đầu và ngày cuối vẫn đúng.

Ví dụ lỗi:

| Date | Trạng thái |
|---|---|
| 2024-02-27 | Có |
| 2024-02-28 | Có |
| 2024-02-29 | **Thiếu** |
| 2024-03-01 | Có |

Một kiểm tra chỉ nhìn MIN(Date) và MAX(Date) sẽ không phát hiện được lỗi này. Phải kiểm tra số lượng ngày và tính duy nhất.

## 6. Tạo DimDate bằng CALENDAR

Trong Power BI Desktop, chọn Modeling → New table và nhập:

~~~dax
DimDate =
VAR StartDate =
    DATE ( 2024, 1, 1 )
VAR EndDate =
    DATE ( 2026, 12, 31 )
RETURN
    ADDCOLUMNS (
        CALENDAR ( StartDate, EndDate ),
        "Year", YEAR ( [Date] ),
        "QuarterNo", QUARTER ( [Date] ),
        "Quarter", "Q" & FORMAT ( QUARTER ( [Date] ), "0" ),
        "MonthNo", MONTH ( [Date] ),
        "MonthName", FORMAT ( [Date], "MMMM", "vi-VN" ),
        "YearMonth", FORMAT ( [Date], "yyyy-MM" ),
        "YearMonthSort", YEAR ( [Date] ) * 100 + MONTH ( [Date] ),
        "DayOfMonth", DAY ( [Date] ),
        "WeekdayNo", WEEKDAY ( [Date], 2 )
    )
~~~

CALENDAR tạo một dòng cho mỗi ngày trong khoảng ngày bắt đầu và kết thúc, bao gồm cả hai đầu. Với phạm vi ví dụ, DimDate phải có 1.096 dòng.

### 6.1. Các cột lịch được tạo thêm

| Cột | Ví dụ | Công dụng |
|---|---|---|
| Date | 2024-02-29 | Khóa ngày và tham số cho hàm time intelligence |
| Year | 2024 | Lọc theo năm |
| QuarterNo | 1 | Sắp xếp quý |
| Quarter | Q1 | Hiển thị quý |
| MonthNo | 2 | Sắp xếp tháng |
| MonthName | tháng 2 | Hiển thị tên tháng |
| YearMonth | 2024-02 | Trục tháng xuyên nhiều năm |
| YearMonthSort | 202402 | Khóa sắp xếp năm-tháng |
| DayOfMonth | 29 | Phân tích theo ngày trong tháng |
| WeekdayNo | 4 | Thứ trong tuần, với 1 = Thứ Hai |

### 6.2. Sắp xếp tên tháng và năm-tháng

Trong Data view:

1. Chọn cột DimDate[MonthName].
2. Chọn Column tools → Sort by column → MonthNo.
3. Chọn DimDate[YearMonth].
4. Chọn Sort by column → YearMonthSort.

Nếu không sắp xếp, tên tháng có thể hiện theo thứ tự chữ cái, ví dụ April trước August, thay vì tháng 1 đến tháng 12. Không dùng riêng MonthName làm trục khi biểu đồ chứa nhiều năm vì tháng January của các năm sẽ bị gộp chung; hãy dùng YearMonth hoặc hierarchy Year → Month.

## 7. CALENDAR và CALENDARAUTO

CALENDAR nhận ngày bắt đầu và ngày kết thúc do người thiết kế chỉ định:

~~~dax
DimDate =
CALENDAR (
    DATE ( 2024, 1, 1 ),
    DATE ( 2026, 12, 31 )
)
~~~

CALENDARAUTO tự tìm phạm vi ngày trong model rồi tạo lịch bao phủ các năm liên quan:

~~~dax
DimDate =
CALENDARAUTO ()
~~~

CALENDARAUTO tiện khi model có các cột ngày hợp lệ và muốn tạo nhanh một lịch theo năm. Tuy nhiên, nó có thể lấy phạm vi từ cột ngày không phải ngày nghiệp vụ chính, ví dụ ngày tạo hồ sơ hoặc ngày cập nhật kỹ thuật. Vì vậy hãy kiểm tra cột ngày nào đang ảnh hưởng đến phạm vi và xác nhận kết quả có đúng hợp đồng dữ liệu.

Với năm tài chính kết thúc tháng 6, có thể truyền tháng kết thúc năm:

~~~dax
DimDate =
CALENDARAUTO ( 6 )
~~~

Với model cần kiểm soát chính xác năm bắt đầu, năm kết thúc hoặc phạm vi ngày nghiệp vụ, CALENDAR thường dễ kiểm soát hơn.

## 8. Kiểm tra số dòng, ngày duy nhất và BLANK

Tạo các measure kiểm tra. Dùng REMOVEFILTERS(DimDate) để các slicer hoặc visual không làm thay đổi kết quả kiểm tra toàn bộ bảng ngày.

~~~dax
Date Row Count =
CALCULATE (
    COUNTROWS ( DimDate ),
    REMOVEFILTERS ( DimDate )
)

Date Distinct Count =
CALCULATE (
    DISTINCTCOUNT ( DimDate[Date] ),
    REMOVEFILTERS ( DimDate )
)

Date Blank Count =
CALCULATE (
    COUNTROWS ( DimDate ),
    REMOVEFILTERS ( DimDate ),
    ISBLANK ( DimDate[Date] )
)
~~~

Diễn giải:

- Date Row Count: tổng số dòng trong DimDate.
- Date Distinct Count: số giá trị Date khác nhau. DISTINCTCOUNT tính cả BLANK nếu cột có BLANK.
- Date Blank Count: số dòng có Date trống.

Với bảng ngày mẫu đạt chuẩn:

| Measure | Kết quả |
|---|---:|
| Date Row Count | 1.096 |
| Date Distinct Count | 1.096 |
| Date Blank Count | 0 |

Nếu Date Row Count lớn hơn Date Distinct Count, có ngày trùng cần điều tra. Vì DISTINCTCOUNT có tính BLANK như một giá trị riêng, một dòng BLANK có thể vẫn được tính là một giá trị khác nhau; luôn kiểm tra Date Blank Count độc lập.

## 9. Kiểm tra ngày đầu, ngày cuối và số ngày kỳ vọng

Tạo measure:

~~~dax
Date Expected Count =
VAR FirstDate =
    CALCULATE (
        MIN ( DimDate[Date] ),
        REMOVEFILTERS ( DimDate )
    )
VAR LastDate =
    CALCULATE (
        MAX ( DimDate[Date] ),
        REMOVEFILTERS ( DimDate )
    )
RETURN
    IF (
        ISBLANK ( FirstDate ) || ISBLANK ( LastDate ),
        BLANK (),
        DATEDIFF ( FirstDate, LastDate, DAY ) + 1
    )
~~~

Với khoảng 01/01/2024 đến 31/12/2026:

- FirstDate = 01/01/2024.
- LastDate = 31/12/2026.
- Date Expected Count = 1.096.

Nếu Date Row Count = Date Distinct Count = Date Expected Count và Date Blank Count = 0, bảng không có ngày trùng, ngày trống hoặc ngày thiếu trong phạm vi đó.

### 9.1. Kiểm tra phạm vi có phủ trọn năm dương lịch

Số ngày liên tục chưa đủ nếu bảng bắt đầu từ 15/01 hoặc kết thúc ở 30/12. Với yêu cầu phủ trọn các năm:

~~~dax
Date Full Year Bounds =
VAR FirstDate =
    CALCULATE (
        MIN ( DimDate[Date] ),
        REMOVEFILTERS ( DimDate )
    )
VAR LastDate =
    CALCULATE (
        MAX ( DimDate[Date] ),
        REMOVEFILTERS ( DimDate )
    )
RETURN
    IF (
        NOT ISBLANK ( FirstDate )
            && NOT ISBLANK ( LastDate )
            && FirstDate = DATE ( YEAR ( FirstDate ), 1, 1 )
            && LastDate = DATE ( YEAR ( LastDate ), 12, 31 ),
        "PASS",
        "FAIL"
    )
~~~

Đây là quy tắc cho lịch năm dương lịch. Measure này không tự kiểm tra ranh giới của năm tài chính. Nếu nghiệp vụ dùng năm tài chính, vẫn cần một dải ngày liên tục và đủ độ phủ; hãy kiểm tra mốc bắt đầu/kết thúc theo lịch tài chính của doanh nghiệp thay vì mặc định 01/01 và 31/12.

Ví dụ năm tài chính bắt đầu ngày 01/07 và kết thúc ngày 30/06 năm sau:

~~~dax
Fiscal Year Bounds =
VAR FirstDate =
    CALCULATE ( MIN ( DimDate[Date] ), REMOVEFILTERS ( DimDate ) )
VAR LastDate =
    CALCULATE ( MAX ( DimDate[Date] ), REMOVEFILTERS ( DimDate ) )
RETURN
    IF (
        NOT ISBLANK ( FirstDate )
            && NOT ISBLANK ( LastDate )
            && MONTH ( FirstDate ) = 7
            && DAY ( FirstDate ) = 1
            && MONTH ( LastDate ) = 6
            && DAY ( LastDate ) = 30,
        "PASS",
        "FAIL"
    )
~~~

## 10. Measure tổng hợp kiểm tra Date table

Có thể đưa một measure PASS/FAIL lên Card:

~~~dax
Date Table QA =
VAR DateRows =
    CALCULATE (
        COUNTROWS ( DimDate ),
        REMOVEFILTERS ( DimDate )
    )
VAR DistinctDates =
    CALCULATE (
        DISTINCTCOUNT ( DimDate[Date] ),
        REMOVEFILTERS ( DimDate )
    )
VAR BlankDates =
    CALCULATE (
        COUNTROWS ( DimDate ),
        REMOVEFILTERS ( DimDate ),
        ISBLANK ( DimDate[Date] )
    )
VAR FirstDate =
    CALCULATE (
        MIN ( DimDate[Date] ),
        REMOVEFILTERS ( DimDate )
    )
VAR LastDate =
    CALCULATE (
        MAX ( DimDate[Date] ),
        REMOVEFILTERS ( DimDate )
    )
VAR ExpectedDates =
    IF (
        NOT ISBLANK ( FirstDate )
            && NOT ISBLANK ( LastDate ),
        DATEDIFF ( FirstDate, LastDate, DAY ) + 1,
        -1
    )
VAR FullYearBounds =
    NOT ISBLANK ( FirstDate )
        && NOT ISBLANK ( LastDate )
        && FirstDate = DATE ( YEAR ( FirstDate ), 1, 1 )
        && LastDate = DATE ( YEAR ( LastDate ), 12, 31 )
RETURN
    IF (
        DateRows > 0
            && DateRows = DistinctDates
            && BlankDates = 0
            && DateRows = ExpectedDates
            && FullYearBounds,
        "PASS",
        "FAIL"
    )
~~~

Measure này kiểm tra toàn bộ DimDate bất kể người xem đang lọc năm/tháng nào. Công thức FullYearBounds bên trong đang kiểm tra năm dương lịch; với bảng 2024–2026 được tạo bằng CALENDAR, kết quả phải là PASS. Nếu model dùng năm tài chính, thay phần FullYearBounds bằng điều kiện ranh giới năm tài chính như mục 9.1; không dùng nguyên công thức lịch dương để đánh giá lịch tài chính.

Nếu cần xác định ngày thiếu để sửa dữ liệu, có thể dùng một calculated table kiểm tra:

~~~dax
Missing Calendar Dates =
VAR FirstDate =
    MINX ( ALL ( DimDate ), DimDate[Date] )
VAR LastDate =
    MAXX ( ALL ( DimDate ), DimDate[Date] )
VAR ExpectedDates =
    CALENDAR ( FirstDate, LastDate )
VAR ExistingDates =
    SELECTCOLUMNS (
        ALL ( DimDate ),
        "Date", DimDate[Date]
    )
RETURN
    EXCEPT ( ExpectedDates, ExistingDates )
~~~

Nếu kết quả có dòng, các ngày đó nằm trong khoảng MIN–MAX nhưng không tồn tại trong DimDate. Calculated table được cập nhật khi model refresh; nó không phải measure thay đổi theo slicer.
Chỉ tạo calculated table này sau khi DimDate đã có ít nhất một ngày; nếu bảng ngày rỗng thì cần xử lý nguồn trước.

## 11. Kiểm tra kiểu dữ liệu của cột ngày

Cột DimDate[Date] nên có Data type = Date.

Các lỗi thường gặp:

- Ngày lưu dạng Text, ví dụ "31/12/2026".
- Ngày lưu dạng số nguyên YYYYMMDD nhưng chưa chuyển thành Date.
- Cột có kiểu Date/Time và chứa giờ khác 00:00:00.
- Fact date có giờ phút giây trong khi DimDate chỉ có ngày.

Ví dụ:

| Sales[SalesDateTime] | DimDate[Date] | Khớp trực tiếp? |
|---|---|---|
| 2026-04-30 00:00:00 | 2026-04-30 00:00:00 | Có thể khớp nếu kiểu tương thích |
| 2026-04-30 14:35:00 | 2026-04-30 00:00:00 | Không khớp chính xác theo giá trị ngày-giờ |

Nếu nguồn có timestamp, tạo cột ngày chuẩn hóa trong Power Query:

~~~powerquery
Date.From ( [SalesDateTime] )
~~~

Đặt kiểu dữ liệu của cột mới thành Date và dùng cột đó để tạo relationship. Không cắt chuỗi ngày bằng LEFT hoặc thao tác text tùy tiện nếu định dạng nguồn có thể thay đổi.

Ví dụ fact nhỏ để kiểm tra quan hệ:

| SalesID | SalesDate | NetSales (VND) |
|---|---|---:|
| S-001 | 2024-02-29 | 1.000.000 |
| S-002 | 2025-04-30 | 2.000.000 |
| S-003 | 2026-04-30 | 2.500.000 |
| S-004 | 2026-05-01 | 1.200.000 |

Cả bốn ngày đều phải tồn tại trong DimDate. DimDate còn chứa các ngày khác, kể cả ngày không xuất hiện trong bảng Sales.

## 12. Tạo relationship đúng giữa DimDate và Sales

Trong Model view, tạo quan hệ:

~~~text
DimDate[Date] (1)  --->  (*) Sales[SalesDate]
~~~

Thiết lập:

- Cardinality: One-to-many (1:*).
- DimDate[Date] nằm ở phía 1 và phải duy nhất.
- Sales[SalesDate] nằm ở phía nhiều và có thể lặp.
- Relationship được Active.
- Cross-filter direction thường là Single từ DimDate sang Sales trong mô hình sao.

Sơ đồ:

~~~mermaid
erDiagram
    DimDate ||--o{ Sales : "Date"
    DimProduct ||--o{ Sales : "Product"
    DimRegion ||--o{ Sales : "Region"
    DimDate {
        date Date PK
        int Year
        int MonthNo
        string YearMonth
    }
    Sales {
        int SalesID PK
        date SalesDate FK
        int ProductKey FK
        int RegionKey FK
        decimal NetSales
    }
~~~

Nếu relationship không active hoặc nối nhầm cột, filter từ DimDate có thể không tới Sales. Một measure time intelligence có thể trả số liệu giống nhau ở mọi năm hoặc BLANK dù công thức không có lỗi cú pháp.

## 13. Kiểm tra ngày giao dịch có khớp Date table

Sau khi tạo relationship active, dùng measure:

~~~dax
Sales Rows Without Date Match =
COUNTROWS (
    FILTER (
        ALL ( Sales ),
        ISBLANK ( RELATED ( DimDate[Date] ) )
    )
)
~~~

Measure giả định Sales ở phía nhiều và DimDate ở phía một của relationship đang hoạt động. Kết quả mong muốn là 0.

Nếu kết quả lớn hơn 0, kiểm tra:

- Sales[SalesDate] có BLANK không?
- Fact có ngày sớm hơn FirstDate hoặc muộn hơn LastDate không?
- Sales[SalesDate] có chứa phần thời gian không?
- Cột ngày có cùng kiểu Date không?
- Có giá trị ngày lỗi hoặc ngày ngoài hợp đồng nguồn không?

**Không yêu cầu mọi ngày trong DimDate phải xuất hiện trong Sales.** Một ngày không có giao dịch là bình thường. Điều cần kiểm tra là mọi ngày giao dịch hợp lệ đều ánh xạ được vào lịch.

## 14. Đánh dấu bảng ngày trong Power BI

Sau khi Date table đạt các kiểm tra:

1. Chọn bảng DimDate trong Data hoặc Model view.
2. Mở Table tools.
3. Chọn Mark as date table.
4. Chọn cột Date.
5. Xác nhận Power BI chấp nhận bảng.

Power BI kiểm tra các giá trị ngày có duy nhất, không null và liên tục hay không; nếu cột là Date/Time, các giá trị phải có cùng timestamp. Yêu cầu phủ trọn năm là tiêu chí thiết kế Date table cần kiểm tra riêng, không chỉ dựa vào việc thao tác Mark as date table thành công.

Đối với classic time intelligence, cần đánh dấu Date table. Power BI cũng có calendar-based time intelligence; cách này không bắt buộc Mark as date table trong mọi trường hợp. Bài học này tập trung vào classic time intelligence để thống nhất với các hàm và measure mẫu ở trên. Đánh dấu Date table giúp model dùng một lịch ngày rõ ràng thay vì phụ thuộc vào các bảng ngày ẩn do Auto date/time tạo ra.

## 15. Kiểm tra bộ lọc ngày truyền tới fact

Sau khi tạo relationship, tạo measure đơn giản:

~~~dax
Sales Amount =
SUM ( Sales[NetSales] )

Sales Row Count =
COUNTROWS ( Sales )
~~~

Đặt DimDate[Year] vào Rows của một Table visual, thêm hai measure vào Values. Kết quả phải phản ánh đúng các giao dịch theo từng năm. Nếu mọi năm đều lặp lại cùng một tổng, kiểm tra relationship, kiểu dữ liệu và hướng truyền filter.

Có thể chạy thử một measure time intelligence đơn giản sau khi Date table đã đạt:

~~~dax
Sales YTD =
TOTALYTD (
    [Sales Amount],
    DimDate[Date]
)
~~~

Đặt YearMonth vào Rows và Sales YTD vào Values. YTD phải tăng lũy kế trong từng năm và bắt đầu lại khi sang năm mới. Measure này chỉ là smoke test; kết quả cần được đối soát với tổng nguồn và phạm vi ngày đang chọn.

## 16. Các trường hợp lịch cần thiết kế riêng

### 16.1. Năm tài chính không bắt đầu vào tháng 1

Nếu năm tài chính kết thúc ngày 30/06, Date table vẫn cần đủ mọi ngày liên tục. Bổ sung FiscalYear, FiscalQuarter và FiscalMonth để người xem lọc theo lịch doanh nghiệp.

Ví dụ measure YTD theo năm tài chính:

~~~dax
Sales Fiscal YTD =
TOTALYTD (
    [Sales Amount],
    DimDate[Date],
    "6/30"
)
~~~

Chuỗi ngày kết thúc năm tài chính phải được viết theo định dạng được hàm DAX chấp nhận và cần được kiểm tra theo locale của model. Nếu doanh nghiệp dùng lịch 4-4-5, tuần tài chính hoặc lịch bán lẻ đặc thù, hãy xây dựng các cột và logic kỳ tài chính phù hợp; không giả định lịch tháng dương lịch có thể đại diện chính xác.

### 16.2. Một fact có nhiều cột ngày

Ví dụ Sales có OrderDate, ShipDate và DeliveryDate. Một bảng ngày có thể đóng vai trò ngày đặt hàng; các phân tích theo ngày giao hàng cần:

- Dùng một Date dimension riêng cho từng vai trò (DimOrderDate, DimShipDate, DimDeliveryDate), hoặc
- Giữ một quan hệ active và dùng USERELATIONSHIP trong measure cho quan hệ inactive phù hợp.

Không tạo nhiều quan hệ active mơ hồ giữa cùng các bảng mà không có chủ đích.

### 16.3. Dữ liệu tương lai và kỳ chưa hoàn tất

Date table có thể phủ tới cuối năm dù Sales mới nạp dữ liệu đến tháng 4. Đây không phải lỗi Date table. Tuy nhiên, nếu measure so sánh YTD của năm hiện tại với toàn bộ năm trước, kết quả có thể không cùng phạm vi thời gian.

Hãy xác định ngày dữ liệu cuối cùng đã nạp và so sánh các kỳ tương đương, ví dụ YTD đến hết tháng 4 năm nay với YTD đến hết tháng 4 năm trước. Đây là kiểm soát độ đầy đủ dữ liệu fact, tách biệt với kiểm tra tính liên tục của DimDate.

## 17. Lỗi thường gặp khi chuẩn bị Date table

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| TOTALYTD hoặc SAMEPERIODLASTYEAR cho kết quả bất thường | Date table thiếu ngày hoặc chưa được đánh dấu | Kiểm tra tính liên tục, full-year bounds và Mark as date table |
| Tháng hiển thị theo thứ tự chữ cái | MonthName chưa Sort by MonthNo | Thiết lập Sort by column |
| Tháng 1 của nhiều năm bị gộp chung | Dùng MonthName làm trục duy nhất | Dùng YearMonth hoặc hierarchy Year → Month |
| Fact có ngày nhưng không lọc được từ DimDate | Relationship sai, inactive hoặc khác kiểu | Kiểm tra cột nối, active status và data type |
| Ngày 29/02 bị thiếu | Lịch tự tạo chỉ dùng 365 ngày mỗi năm | Dùng CALENDAR và kiểm tra leap year |
| Date Row Count = Date Distinct Count nhưng lịch vẫn thiếu ngày | Ngày đầu/cuối đúng nhưng có gap ở giữa và số dòng chưa được đối chiếu với khoảng ngày | So sánh với Date Expected Count hoặc Missing Calendar Dates |
| Mark as date table không thành công | Có ngày trùng, BLANK, gap hoặc kiểu dữ liệu không phù hợp | Sửa dữ liệu trước khi đánh dấu |
| Sales Rows Without Date Match lớn hơn 0 | Fact có ngày ngoài lịch, BLANK hoặc timestamp | Chuẩn hóa fact date và mở rộng lịch nếu hợp lệ |
| YTD năm hiện tại so với cả năm trước | Fact hiện tại mới có dữ liệu một phần năm | Dùng cutoff ngày dữ liệu và so sánh cùng kỳ |
| Ngày giao hàng bị tính theo ngày đặt hàng | Measure dùng nhầm role-playing date | Tạo date dimension/USERELATIONSHIP theo vai trò ngày |

## 18. Tiêu chí chấp nhận có thể kiểm thử

Dùng Date table từ 01/01/2024 đến 31/12/2026:

| Mã | Tình huống | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Tạo DimDate bằng CALENDAR với hai mốc đã cho | Có 1.096 dòng |
| **AC-02** | Kiểm tra năm 2024 | Có 366 ngày |
| **AC-03** | Kiểm tra năm 2025 | Có 365 ngày |
| **AC-04** | Kiểm tra năm 2026 | Có 365 ngày |
| **AC-05** | Đếm Date Row Count | 1.096 |
| **AC-06** | Đếm Date Distinct Count | 1.096 |
| **AC-07** | Đếm Date Blank Count | 0 |
| **AC-08** | So sánh Date Row Count với Date Expected Count | Bằng nhau, đều là 1.096 |
| **AC-09** | Kiểm tra Date Full Year Bounds | PASS, bắt đầu 01/01/2024 và kết thúc 31/12/2026 |
| **AC-10** | Xóa ngày 29/02/2024 khỏi lịch | Date Table QA phải FAIL |
| **AC-11** | Thêm một dòng trùng ngày vào DimDate | Date Row Count lớn hơn Date Distinct Count; QA FAIL |
| **AC-12** | Thêm một dòng Date = BLANK | Date Blank Count lớn hơn 0; QA FAIL |
| **AC-13** | Sales có SalesDate = 2026-04-30 và DimDate có ngày đó | Dòng fact ánh xạ được tới DimDate |
| **AC-14** | Sales có timestamp 2026-04-30 14:35 | Cần chuẩn hóa về Date trước khi nối với DimDate |
| **AC-15** | Một ngày trong DimDate không có giao dịch Sales | Không xem là lỗi Date table |
| **AC-16** | Quan hệ DimDate (1) → Sales (*) active | Bộ lọc Year truyền tới Sales |
| **AC-17** | Mark as date table bằng DimDate[Date] | Power BI chấp nhận bảng sau khi QA PASS |
| **AC-18** | Sort MonthName theo MonthNo | Tháng hiển thị từ tháng 1 đến tháng 12 |
| **AC-19** | Sort YearMonth theo YearMonthSort | Các tháng sắp xếp theo thứ tự thời gian |
| **AC-20** | Chạy thử Sales YTD theo YearMonth | Lũy kế tăng trong năm và reset khi sang năm mới |

Với mỗi AC, lưu tên model, phạm vi ngày, số dòng, số ngày duy nhất, số BLANK, ngày đầu/cuối, trạng thái relationship, kiểu dữ liệu và PASS/FAIL. AC-10 đến AC-14 là ca lỗi hoặc ngoại lệ; PASS nghĩa là lỗi được phát hiện và xử lý đúng, không phải bỏ qua.

## 19. Checklist trước khi viết measure time intelligence

- [ ] DimDate có một dòng cho mỗi ngày lịch?
- [ ] Cột Date không có BLANK?
- [ ] Không có ngày trùng?
- [ ] Không có ngày bị thiếu giữa MIN(Date) và MAX(Date)?
- [ ] Phạm vi lịch bao phủ trọn các năm cần phân tích?
- [ ] Ngày nhuận 29/02 được xử lý đúng?
- [ ] Cột Date có kiểu dữ liệu Date?
- [ ] Cột ngày trong fact đã bỏ phần thời gian nếu nguồn là timestamp?
- [ ] Relationship DimDate (1) → Sales (*) đã active?
- [ ] Visual và slicer sử dụng thuộc tính từ đúng Date dimension?
- [ ] DimDate đã được Mark as date table bằng cột Date?
- [ ] MonthName và YearMonth đã được sắp xếp theo cột số?
- [ ] Ngày giao dịch trong fact đều ánh xạ được vào Date table?
- [ ] Đã phân biệt ngày không có giao dịch với ngày thiếu trong lịch?
- [ ] Đã xác định ngày dữ liệu cuối cùng để so sánh các kỳ chưa hoàn tất?
- [ ] Nếu có OrderDate, ShipDate và DeliveryDate, đã thiết kế vai trò ngày rõ ràng?
- [ ] Nếu dùng năm tài chính hoặc lịch 4-4-5, đã tạo thuộc tính lịch riêng?

**Ghi nhớ:** Date table là lịch đầy đủ, không phải danh sách ngày có giao dịch. Hãy bảo đảm cột Date duy nhất, không BLANK, liên tục và phủ trọn phạm vi năm; chuẩn hóa kiểu Date, tạo relationship active tới fact và đánh dấu bảng ngày trong Power BI. Chỉ sau khi các kiểm tra này đạt mới bắt đầu viết và đối soát các measure time intelligence.

**Tài liệu tham khảo chính thức:**

- [Create date tables in Power BI Desktop — Microsoft Learn](https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-date-tables)
- [Design guidance for date tables in Power BI Desktop — Microsoft Learn](https://learn.microsoft.com/en-us/power-bi/guidance/model-date-tables)
- [CALENDAR — Microsoft Learn](https://learn.microsoft.com/en-us/dax/calendar-function-dax)
- [CALENDARAUTO — Microsoft Learn](https://learn.microsoft.com/en-us/dax/calendarauto-function-dax)
- [Set and use date tables in Power BI Desktop — Microsoft Learn](https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-date-tables)
- [TOTALYTD — Microsoft Learn](https://learn.microsoft.com/en-us/dax/totalytd-function-dax)
- [SAMEPERIODLASTYEAR — Microsoft Learn](https://learn.microsoft.com/en-us/dax/sameperiodlastyear-function-dax)
- [RELATED — Microsoft Learn](https://learn.microsoft.com/en-us/dax/related-function-dax)
- [REMOVEFILTERS — Microsoft Learn](https://learn.microsoft.com/en-us/dax/removefilters-function-dax)
