# Tạo bảng ngày liên tục và kiểm tra phạm vi ngày của các bảng giao dịch

## 1. Vì sao mô hình Power BI cần bảng ngày liên tục?

Một báo cáo doanh thu thường cần phân tích theo ngày, tuần, tháng, quý và năm. Nếu chỉ dùng cột ngày có sẵn trong bảng giao dịch, những ngày không phát sinh đơn hàng sẽ không xuất hiện trong danh mục ngày; việc so sánh theo thời gian, hiển thị ngày không có giao dịch và tính các chỉ số lũy kế cũng trở nên khó kiểm soát.

**Bảng ngày (Date table)** là một dimension chứa một dòng cho mỗi ngày trong một khoảng liên tục. Bảng này cung cấp thuộc tính lịch như năm, quý, tháng, tuần và thứ trong tuần. Nó cho phép báo cáo hiển thị đầy đủ trục thời gian, kể cả ngày không có giao dịch, và tạo nền tảng cho các phép tính time intelligence.

Trong **BUSINESS_INTELLIGENCE**, mô hình dữ liệu cần chuẩn hóa grain, khóa, quan hệ và định nghĩa KPI để báo cáo có thể kiểm chứng. Bài học thuộc chương **Mô hình dữ liệu Power BI**, tập trung tạo bảng ngày liên tục và kiểm tra xem các bảng fact có ngày hợp lệ nằm trong phạm vi lịch hay không.

Sau bài học, người học có thể:

1. Giải thích vì sao Date table cần một dòng cho mỗi ngày, không trùng và không có ngày trống.
2. Tạo bảng ngày bằng DAX hoặc Power Query M.
3. Chọn phạm vi ngày bao phủ tất cả bảng giao dịch cần phân tích.
4. Kiểm tra min/max, ngày null, ngày ngoài phạm vi và số dòng theo từng bảng fact.
5. Phân biệt ngày thiếu trong Date table với ngày không có giao dịch trong fact.
6. Tạo quan hệ một-nhiều giữa Date table và các cột ngày trong fact.
7. Xử lý cột datetime, nhiều vai trò ngày và kiểm tra kết quả sau refresh.

## 2. Date table cần đáp ứng những điều kiện nào?

Một Date table dùng làm dimension ngày nên đáp ứng các điều kiện:

- **Liên tục:** có đủ mọi ngày giữa ngày đầu và ngày cuối, không bỏ qua cuối tuần hoặc ngày lễ.
- **Duy nhất:** mỗi ngày chỉ xuất hiện một lần.
- **Không trống:** cột ngày không có giá trị null/blank.
- **Kiểu dữ liệu đúng:** cột dùng làm khóa quan hệ có kiểu Date, không phải text ngày tháng.
- **Phạm vi đủ rộng:** bao phủ ngày hợp lệ nhỏ nhất và lớn nhất của mọi bảng fact cần phân tích.
- **Thuộc tính lịch rõ ràng:** có các cột năm, tháng, quý, tuần hoặc ngày làm việc theo nhu cầu báo cáo.

Ví dụ Date table từ ngày 01/01/2026 đến 31/03/2026 phải có đủ 90 ngày vì năm 2026 không phải năm nhuận: 31 ngày tháng 1, 28 ngày tháng 2 và 31 ngày tháng 3.

### 2.1. Phân biệt ngày trong Date table và ngày phát sinh giao dịch

Date table liên tục không có nghĩa mọi ngày đều phải có giao dịch. Một ngày Chủ nhật hoặc ngày nghỉ có thể không có đơn hàng, nhưng vẫn cần xuất hiện trong Date table để trục thời gian không bị đứt.

| Hiện tượng | Có phải lỗi không? | Cách xử lý |
| --- | --- | --- |
| Date table thiếu một ngày giữa khoảng | Có | Bổ sung ngày bị thiếu |
| Date table có ngày trùng | Có | Loại trùng và kiểm tra cách tạo bảng |
| Date table có blank | Có | Sửa nguồn tạo dimension |
| FactSales không có đơn hàng vào một ngày | Không nhất thiết | Giữ ngày trong Date table; measure có thể trả 0 hoặc blank theo yêu cầu |
| FactSales có OrderDate nằm ngoài Date table | Có | Mở rộng lịch hoặc xác minh dữ liệu ngoài kỳ |
| FactSales có OrderDate null | Cần điều tra | Ghi nhận thành dòng thiếu ngày, không tự gán ngày giả |

### 2.2. Mối quan hệ giữa Date table và Fact table

```mermaid
erDiagram
    DimDate ||--o{ FactSales : "Date"
    DimDate ||--o{ FactBudget : "MonthStart"
    DimRegion ||--o{ FactSales : "RegionKey"
    DimChannel ||--o{ FactSales : "ChannelKey"
```

Đây là mô hình sao minh họa. Một dòng trong DimDate đại diện cho một ngày; nhiều dòng FactSales có thể cùng tham chiếu một ngày. FactBudget có thể lưu ngân sách ở grain tháng, dùng ngày đầu tháng làm khóa ngày nếu đó là quy ước của mô hình. Cần thống nhất ý nghĩa khóa trước khi tạo quan hệ.

Lưu ý về grain của ngân sách: nếu FactBudget lưu một dòng cho mỗi vùng/tháng và nối bằng MonthStart, visual theo tháng có thể tổng hợp ngân sách đúng theo quy ước đó; visual theo ngày sẽ chỉ hiển thị giá trị ở ngày đầu tháng. Không tự chia ngân sách tháng cho từng ngày nếu chưa có quy tắc phân bổ được phê duyệt. Nếu cần phân tích ngân sách theo tháng là chính, có thể cân nhắc DimMonth riêng hoặc measure giữ đúng grain tháng.

## 3. Xác định phạm vi ngày từ các bảng giao dịch

Trước khi tạo Date table, cần xác định các bảng fact nào sẽ dùng chung lịch. Ví dụ:

| Bảng | Cột ngày | Ý nghĩa |
| --- | --- | --- |
| FactSales | OrderDate | Ngày ghi nhận đơn hàng |
| FactShipment | ShipDate | Ngày giao hàng |
| FactBudget | MonthStart | Ngày đại diện cho tháng ngân sách |
| FactPayment | PaymentDate | Ngày ghi nhận thanh toán |

Không chỉ xem một bảng FactSales rồi mặc định khoảng ngày đó đủ cho toàn mô hình. FactShipment có thể có ngày giao sau ngày đặt hàng; FactBudget có thể chứa ngân sách cho các tháng tương lai; FactPayment có thể có giao dịch đến muộn.

### 3.1. Min date và max date của từng fact

Với từng bảng, xác định:

- Số dòng tổng.
- Số dòng có ngày hợp lệ.
- Số dòng có ngày null.
- Ngày nhỏ nhất (min date).
- Ngày lớn nhất (max date).
- Số ngày khác nhau (distinct dates).

Min/max cho biết biên dữ liệu; số dòng null và số ngày khác nhau giúp phát hiện vấn đề mà chỉ nhìn min/max không thể thấy.

### 3.2. Chọn phạm vi chung

Nếu một Date table dùng cho nhiều fact, phạm vi chung phải bao phủ tất cả các ngày hợp lệ của các bảng đó:

`StartDate = MIN(MinDate của từng fact)`

`EndDate = MAX(MaxDate của từng fact)`

Ví dụ, FactSales có ngày từ 03/01/2026 đến 02/03/2026, trong khi FactBudget có ngày đại diện từ 01/01/2026 đến 01/03/2026. Date table chung phải bắt đầu từ 01/01/2026 và kết thúc ít nhất vào 02/03/2026.

Trong thực tế, nhóm BI có thể chọn khoảng ngày rộng hơn biên hiện tại, ví dụ bắt đầu từ đầu năm tài chính và kết thúc đến cuối năm kế hoạch. Khi đó cần ghi rõ đây là phạm vi lịch được hoạch định, không phải min/max dữ liệu đang có.

### 3.3. Kiểm tra ngày null và ngày ngoài phạm vi

Ngày null không tham gia phép tính min/max. Nếu bỏ qua số dòng null, người làm BI có thể tưởng rằng mọi giao dịch đều được gắn ngày hợp lệ. Vì vậy, cần kiểm tra riêng số dòng thiếu ngày.

Sau khi tạo Date table, kiểm tra:

1. Mọi ngày hợp lệ trong fact đều lớn hơn hoặc bằng ngày nhỏ nhất của Date table.
2. Mọi ngày hợp lệ trong fact đều nhỏ hơn hoặc bằng ngày lớn nhất của Date table.
3. Không có fact date bị null nếu trường ngày là bắt buộc.
4. Ngày được so sánh ở cùng độ chi tiết và cùng kiểu dữ liệu.

Nếu fact chứa datetime có giờ, cần chuyển về Date theo quy tắc nghiệp vụ trước khi so với dimension ngày. Không cắt giờ một cách tùy tiện nếu giờ hoặc múi giờ ảnh hưởng đến ngày nghiệp vụ.

## 4. Tạo Date table bằng DAX với khoảng ngày cố định

Với một khoảng lịch đã được xác định, dùng hàm DAX `CALENDAR`. Hàm tạo một bảng gồm cột `Date` với mọi ngày từ start date đến end date, bao gồm cả hai đầu mút.

Trong Power BI Desktop:

1. Mở **Modeling → New table**.
2. Nhập biểu thức DAX.
3. Đặt tên bảng là `DimDate`.
4. Kiểm tra kiểu cột Date và số dòng.

Ví dụ tạo lịch cho năm 2026:

```dax
DimDate =
ADDCOLUMNS (
    CALENDAR ( DATE ( 2026, 1, 1 ), DATE ( 2026, 12, 31 ) ),
    "Year", YEAR ( [Date] ),
    "Quarter", "Q" & QUARTER ( [Date] ),
    "MonthNo", MONTH ( [Date] ),
    "MonthName", FORMAT ( [Date], "mmmm" ),
    "YearMonth", FORMAT ( [Date], "yyyy-MM" ),
    "DayOfMonth", DAY ( [Date] ),
    "WeekdayNo", WEEKDAY ( [Date], 2 ),
    "WeekdayName", FORMAT ( [Date], "dddd" )
)
```

`CALENDAR` bao gồm cả ngày bắt đầu và ngày kết thúc. Năm 2026 có 365 ngày; nếu khoảng lịch từ 01/01/2026 đến 31/12/2026, bảng phải có 365 dòng.

### 4.1. Sắp xếp tên tháng

`MonthName` là text, vì vậy có thể được sắp xếp theo alphabet thay vì thứ tự tháng. Trong Power BI Desktop:

1. Chọn cột `MonthName` trong Data view hoặc Model view.
2. Chọn **Column tools → Sort by column**.
3. Chọn `MonthNo`.

Nếu visual hiển thị nhiều năm, dùng `YearMonth` hoặc khóa sắp xếp kết hợp năm và tháng để tránh gộp tháng 1 của các năm khác nhau.

### 4.2. Đánh dấu Date table

1. Chọn bảng `DimDate`.
2. Chọn **Table tools → Mark as date table**.
3. Chọn cột `Date`.
4. Xác nhận cột ngày duy nhất, không blank và liên tục.

Đánh dấu Date table giúp Power BI nhận diện bảng ngày cho các tính năng time intelligence cổ điển. Cột được chọn phải đáp ứng điều kiện của Power BI; nếu có ngày trùng, blank hoặc khoảng ngày bị đứt, cần sửa trước khi đánh dấu.

## 5. Tạo Date table có phạm vi động từ nhiều fact

Khi phạm vi dữ liệu thay đổi theo mỗi lần refresh, có thể tạo bảng ngày dựa trên ngày nhỏ nhất và lớn nhất từ nhiều bảng fact.

Ví dụ DAX dưới đây giả định FactSales và FactBudget đã được load, các cột ngày đã được chuẩn hóa và có ít nhất một ngày hợp lệ:

```dax
DimDate =
VAR SalesDates =
    SELECTCOLUMNS (
        FILTER (
            FactSales,
            NOT ISBLANK ( FactSales[OrderDate] )
        ),
        "DateValue",
            DATE (
                YEAR ( FactSales[OrderDate] ),
                MONTH ( FactSales[OrderDate] ),
                DAY ( FactSales[OrderDate] )
            )
    )
VAR BudgetDates =
    SELECTCOLUMNS (
        FILTER (
            FactBudget,
            NOT ISBLANK ( FactBudget[MonthStart] )
        ),
        "DateValue",
            DATE (
                YEAR ( FactBudget[MonthStart] ),
                MONTH ( FactBudget[MonthStart] ),
                DAY ( FactBudget[MonthStart] )
            )
    )
VAR AllFactDates =
    UNION ( SalesDates, BudgetDates )
VAR MinDate =
    MINX ( AllFactDates, [DateValue] )
VAR MaxDate =
    MAXX ( AllFactDates, [DateValue] )
RETURN
    ADDCOLUMNS (
        CALENDAR ( MinDate, MaxDate ),
        "Year", YEAR ( [Date] ),
        "MonthNo", MONTH ( [Date] ),
        "MonthName", FORMAT ( [Date], "mmmm" ),
        "YearMonth", FORMAT ( [Date], "yyyy-MM" )
    )
```

Giải thích:

- `SalesDates` lấy ngày không blank từ FactSales và bỏ phần giờ nếu cột nguồn là datetime.
- `BudgetDates` lấy ngày đại diện tháng từ FactBudget.
- `UNION` kết hợp các ngày của hai fact.
- `MINX` và `MAXX` tìm biên nhỏ nhất/lớn nhất của tập ngày kết hợp.
- `CALENDAR` tạo toàn bộ ngày ở giữa hai biên.

Ví dụ này giả định tập `AllFactDates` có ít nhất một giá trị hợp lệ. Nếu mọi bảng fact đều rỗng hoặc toàn ngày null, phải xử lý tình huống đó theo chính sách mô hình: dùng khoảng lịch được cấu hình trước hoặc dừng refresh với thông báo rõ ràng. Không để một khoảng ngày mặc định che giấu việc nguồn dữ liệu bị mất.

### 5.1. Khi nào nên dùng phạm vi cố định?

Chọn phạm vi cố định nếu báo cáo theo năm tài chính hoặc kế hoạch đã được xác định, kể cả khi chưa phát sinh giao dịch ở các tháng tương lai. Cách này giúp slicer và báo cáo kế hoạch luôn hiển thị đủ kỳ.

Chọn phạm vi động nếu lịch cần mở rộng theo ngày dữ liệu thực tế. Tuy nhiên, nếu chỉ dựa trên max date của giao dịch, các ngày tương lai chưa phát sinh sẽ không có trong Date table; cân nhắc kéo dài đến cuối năm hoặc cuối kỳ kế hoạch.

## 6. Tạo Date table bằng Power Query M

Có thể tạo bảng ngày ngay trong Power Query, đặc biệt khi nhóm muốn xử lý lịch trong luồng ETL trước khi load vào model.

Ví dụ dưới đây lấy ngày từ FactSales và FactBudget, loại null, chuyển về kiểu Date, tìm min/max rồi tạo list liên tục:

```powerquery
let
    SalesDates =
        List.Transform(
            List.RemoveNulls(FactSales[OrderDate]),
            each Date.From(_)
        ),
    BudgetDates =
        List.Transform(
            List.RemoveNulls(FactBudget[MonthStart]),
            each Date.From(_)
        ),
    AllDates = List.Combine({SalesDates, BudgetDates}),
    CheckedDates =
        if List.IsEmpty(AllDates) then
            error "Không có ngày hợp lệ để tạo Date table."
        else
            AllDates,
    StartDate = List.Min(CheckedDates),
    EndDate = List.Max(CheckedDates),
    DayCount = Duration.Days(EndDate - StartDate) + 1,
    DateList = List.Dates(
        StartDate,
        DayCount,
        #duration(1, 0, 0, 0)
    ),
    DateTable = Table.FromList(
        DateList,
        Splitter.SplitByNothing(),
        {"Date"}
    ),
    TypedDate = Table.TransformColumnTypes(
        DateTable,
        {{"Date", type date}}
    )
in
    TypedDate
```

`List.Dates` tạo list bắt đầu tại `StartDate` với số phần tử `DayCount` và bước tăng một ngày. Công thức cộng 1 để bao gồm cả ngày đầu và ngày cuối. `Date.From` giúp đưa giá trị datetime về ngày trước khi tính phạm vi.

Đây là query phụ thuộc vào các query `FactSales` và `FactBudget` đã tồn tại. Nếu đặt trong cùng một query độc lập, cần thay các tên đó bằng tên query thực tế của mô hình. Trước khi chạy, bảo đảm cột ngày đã được làm sạch; giá trị text sai định dạng cần được tách thành lỗi nguồn thay vì làm refresh dừng ngoài dự kiến.

## 7. Kiểm tra tính liên tục, duy nhất và phạm vi của Date table

Sau khi tạo bảng, không chỉ nhìn vài dòng đầu/cuối. Cần kiểm tra số dòng kỳ vọng, số ngày phân biệt, blank và ngày thiếu.

### 7.1. Kiểm tra min, max và số dòng kỳ vọng

Tạo các measure DAX:

```dax
Date Row Count =
COUNTROWS ( ALL ( DimDate ) )

Date Min =
CALCULATE ( MIN ( DimDate[Date] ), REMOVEFILTERS ( DimDate ) )

Date Max =
CALCULATE ( MAX ( DimDate[Date] ), REMOVEFILTERS ( DimDate ) )

Date Expected Rows =
DATEDIFF ( [Date Min], [Date Max], DAY ) + 1
```

Nếu lịch từ 01/01/2026 đến 31/12/2026, `Date Row Count` và `Date Expected Rows` đều phải là 365.

### 7.2. Kiểm tra ngày trùng, blank và ngày thiếu

```dax
Date Distinct Nonblank =
CALCULATE (
    COUNTROWS (
        FILTER (
            VALUES ( DimDate[Date] ),
            NOT ISBLANK ( DimDate[Date] )
        )
    ),
    REMOVEFILTERS ( DimDate )
)

Date Blank Rows =
COUNTROWS (
    FILTER (
        ALL ( DimDate ),
        ISBLANK ( DimDate[Date] )
    )
)

Date Duplicate Rows =
[Date Row Count] - [Date Distinct Nonblank] - [Date Blank Rows]

Date Missing Days =
IF (
    ISBLANK ( [Date Min] ) || ISBLANK ( [Date Max] ),
    BLANK (),
    [Date Expected Rows] - [Date Distinct Nonblank]
)
```

Kết quả kỳ vọng cho Date table đúng:

- `Date Blank Rows` = 0.
- `Date Duplicate Rows` = 0.
- `Date Missing Days` = 0.

Các measure trên loại ảnh hưởng của filter trên DimDate để kiểm tra toàn bảng. Nếu cần hiển thị kết quả theo một tập ngày được chọn, hãy tạo measure riêng có chủ đích thay vì dùng measure kiểm soát toàn bảng.

### 7.3. Kiểm tra quan hệ và cột ngày

Trong Model view:

1. Tạo quan hệ `DimDate[Date]` tới `FactSales[OrderDate]`.
2. Xác nhận quan hệ one-to-many, phía DimDate là phía 1.
3. Kiểm tra quan hệ active nếu đây là ngày phân tích chính.
4. Lặp lại với các fact khác theo đúng cột ngày cần phân tích.
5. Kiểm tra kiểu dữ liệu hai cột tương thích.

Nếu fact dùng `OrderDateTime` kiểu Date/Time, nên tạo cột `OrderDate` kiểu Date ở Power Query hoặc nguồn. Ví dụ trong M: `Date.From([OrderDateTime])`. Không nối cột Date với DateTime có giờ khác 00:00 vì giá trị có thể không khớp dù hiển thị cùng ngày.

## 8. Kiểm tra phạm vi ngày của từng bảng fact

Date table có thể liên tục nhưng vẫn chưa bao phủ hết dữ liệu fact nếu phạm vi được tạo sai. Hãy lập kiểm tra riêng cho từng bảng.

### 8.1. Bảng audit phạm vi ngày bằng DAX

Có thể tạo calculated table để ghi nhận phạm vi và số dòng có/không có ngày của mỗi fact:

```dax
DateCoverage =
UNION (
    ROW (
        "FactTable", "FactSales",
        "MinDate",
            MINX (
                FILTER ( FactSales, NOT ISBLANK ( FactSales[OrderDate] ) ),
                FactSales[OrderDate]
            ),
        "MaxDate",
            MAXX (
                FILTER ( FactSales, NOT ISBLANK ( FactSales[OrderDate] ) ),
                FactSales[OrderDate]
            ),
        "RowsWithDate",
            COUNTROWS (
                FILTER ( FactSales, NOT ISBLANK ( FactSales[OrderDate] ) )
            ),
        "RowsWithoutDate",
            COUNTROWS (
                FILTER ( FactSales, ISBLANK ( FactSales[OrderDate] ) )
            )
    ),
    ROW (
        "FactTable", "FactBudget",
        "MinDate",
            MINX (
                FILTER ( FactBudget, NOT ISBLANK ( FactBudget[MonthStart] ) ),
                FactBudget[MonthStart]
            ),
        "MaxDate",
            MAXX (
                FILTER ( FactBudget, NOT ISBLANK ( FactBudget[MonthStart] ) ),
                FactBudget[MonthStart]
            ),
        "RowsWithDate",
            COUNTROWS (
                FILTER ( FactBudget, NOT ISBLANK ( FactBudget[MonthStart] ) )
            ),
        "RowsWithoutDate",
            COUNTROWS (
                FILTER ( FactBudget, ISBLANK ( FactBudget[MonthStart] ) )
            )
    )
)
```

Đây là calculated table được cập nhật khi model refresh. Nếu có thêm FactShipment hoặc FactPayment, thêm một ROW tương ứng với đúng cột ngày của bảng đó. Kiểm tra kiểu dữ liệu cột MinDate/MaxDate nhất quán giữa các nhánh.

### 8.2. Điều kiện bao phủ

Với mỗi fact, so sánh:

- `FactMinDate >= DateMin`.
- `FactMaxDate <= DateMax`.
- `RowsWithoutDate` theo chính sách chất lượng dữ liệu.

Nếu fact có ngày ngoài phạm vi, mở rộng Date table hoặc xác minh đó là dữ liệu sai kỳ. Không xóa giao dịch chỉ để làm cho quan hệ ngày khớp.

### 8.3. Ngày thiếu trong fact không đồng nghĩa với ngày thiếu trong lịch

Ví dụ FactSales chỉ có đơn vào ngày 03/01, 10/01 và 01/02. Các ngày khác không có giao dịch. Điều đó không làm Date table sai. Date table vẫn phải có đủ ngày giữa min và max để visual theo ngày/tháng không bị đứt.

Nếu báo cáo cần hiển thị ngày không có doanh thu là 0, có thể dùng measure:

```dax
Net Revenue =
SUM ( FactSales[NetRevenueVND] )

Net Revenue Display =
COALESCE ( [Net Revenue], 0 )
```

Chỉ dùng measure hiển thị 0 khi quy ước KPI cho phép. Blank có thể mang ý nghĩa chưa có dữ liệu hoặc không áp dụng; đổi blank thành 0 sẽ thay đổi ý nghĩa phân tích.

## 9. Nhiều cột ngày trong một fact table

Một bảng giao dịch có thể có nhiều vai trò ngày:

- OrderDate: ngày đặt hàng.
- ShipDate: ngày giao hàng.
- InvoiceDate: ngày xuất hóa đơn.
- PaymentDate: ngày thanh toán.

Một Date table có thể có nhiều quan hệ tới cùng một fact, nhưng thông thường chỉ một quan hệ giữa cùng hai bảng được active tại một thời điểm. Các quan hệ còn lại có thể để inactive và kích hoạt trong measure bằng `USERELATIONSHIP`.

Ví dụ:

```dax
Sales by Order Date =
[Net Revenue]

Sales by Ship Date =
CALCULATE (
    [Net Revenue],
    USERELATIONSHIP ( DimDate[Date], FactSales[ShipDate] )
)
```

Nếu cần phân tích đồng thời nhiều vai trò ngày trên cùng trang, có thể dùng các role-playing date dimensions riêng như DimOrderDate và DimShipDate. Cách thiết kế phụ thuộc nhu cầu filter, độ phức tạp model và quy ước của nhóm BI.

## 10. Lỗi thường gặp khi tạo và kiểm tra Date table

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Slicer tháng thiếu kỳ | Date table chỉ tạo từ ngày có giao dịch hoặc phạm vi quá hẹp | Tạo lịch liên tục và mở rộng theo kỳ báo cáo |
| Mark as date table báo lỗi | Có ngày trùng, blank hoặc khoảng ngày bị đứt | Kiểm tra distinct, blank và số ngày kỳ vọng |
| Quan hệ ngày không khớp | Một phía Date, phía kia DateTime có giờ | Tạo cột date-only nhất quán |
| Ngày mới trong fact không xuất hiện trên report | Date table chưa mở rộng đến max date mới | Kiểm tra lại min/max sau refresh và cập nhật lịch |
| Tháng sắp xếp alphabet | MonthName là text và chưa sort theo MonthNo | Dùng Sort by column |
| Báo cáo mất ngày không có giao dịch | Dùng cột ngày từ fact làm trục | Dùng DimDate làm trục và bật hiển thị mục không có dữ liệu khi phù hợp |
| Tất cả ngày tương lai biến mất | Lịch động chỉ dựa vào max date hiện có | Dùng phạm vi lịch kế hoạch hoặc ngày kết thúc cấu hình |
| Một số giao dịch không có ngày | Nguồn null, parse lỗi hoặc quy tắc timezone | Tạo audit, sửa nguồn và xác định ngày nghiệp vụ |
| Doanh thu theo ngày bị nhân bản | Quan hệ nhiều-nhiều hoặc khóa ngày không duy nhất | Kiểm tra grain, uniqueness và cardinality |
| FactBudget không khớp lịch ngày | Ngân sách ở grain tháng nhưng quan hệ dùng ngày bất kỳ | Thống nhất ngày đại diện tháng hoặc mô hình hóa dimension tháng phù hợp |

## 11. Bài thực hành: tạo lịch chung cho doanh thu và ngân sách

**Tình huống:** nhóm BI xây dựng model Import cho báo cáo doanh thu và ngân sách quý I/2026. Có hai bảng:

**FactSales** — mỗi dòng là một đơn hàng:

| OrderID | OrderDate | NetRevenueVND |
| --- | --- | ---: |
| SO-001 | 2026-01-03 | 450.000 |
| SO-002 | 2026-01-03 | 700.000 |
| SO-003 | 2026-01-10 | 0 |
| SO-004 | 2026-02-01 | 520.000 |
| SO-005 | 2026-02-28 | 300.000 |
| SO-006 | 2026-03-02 | 620.000 |
| SO-007 | null | 100.000 |

**FactBudget** — mỗi dòng là ngân sách của một vùng trong tháng:

| MonthStart | RegionCode | BudgetVND |
| --- | --- | ---: |
| 2026-01-01 | BAC | 900.000 |
| 2026-02-01 | BAC | 950.000 |
| 2026-03-01 | BAC | 1.000.000 |

Tất cả giá trị tiền là VND. FactSales có một dòng thiếu OrderDate; không tự gán ngày cho dòng SO-007.

**Yêu cầu:**

1. Tạo Date table liên tục từ phạm vi ngày của cả FactSales và FactBudget.
2. Xác định min/max date riêng của mỗi fact và phạm vi chung.
3. Tạo các cột Year, Quarter, MonthNo, MonthName và YearMonth.
4. Kiểm tra số dòng kỳ vọng, ngày distinct, blank, duplicate và missing days của DimDate.
5. Kiểm tra số dòng FactSales có ngày và không có ngày; giữ SO-007 trong bảng audit.
6. Tạo quan hệ giữa DimDate với FactSales[OrderDate] và FactBudget[MonthStart]; giải thích grain của hai fact.
7. Kiểm tra vì sao không cần có giao dịch FactSales ở mọi ngày trong Date table.
8. Đối soát tổng NetRevenueVND và kiểm tra ngày mới nhất có được lịch bao phủ.

### 11.1. Phần tự đối chiếu

- FactSales có 7 dòng; 6 dòng có ngày và 1 dòng không có ngày.
- Min/max FactSales có ngày: 2026-01-03 đến 2026-03-02.
- FactBudget có 3 dòng; min/max: 2026-01-01 đến 2026-03-01.
- Phạm vi chung của Date table: 2026-01-01 đến 2026-03-02, bao gồm **61 ngày**.
- FactSales có 6 dòng có ngày nhưng chỉ có 5 ngày phân biệt vì SO-001 và SO-002 cùng ngày 2026-01-03.
- FactBudget có 3 ngày phân biệt. Các ngày không có ngân sách hoặc giao dịch vẫn tồn tại trong DimDate.
- Tổng doanh thu của sáu dòng có ngày là **2.590.000 VND**; dòng SO-007 có 100.000 VND nhưng thiếu ngày nên cần được audit riêng trước khi đưa vào phân tích theo thời gian.
- Tổng giá trị cả bảy dòng nguồn là **2.690.000 VND**; chênh lệch 100.000 VND chính là dòng SO-007 chưa có ngày. Không được bỏ mất dòng này khi đối soát tổng nguồn.
- Date table đạt yêu cầu khi có 61 dòng, 61 ngày phân biệt, không blank, không trùng và không thiếu ngày.

**Ghi nhớ:** Date table phải liên tục, duy nhất, không blank và bao phủ phạm vi ngày hợp lệ của tất cả fact cần phân tích. Tạo bảng bằng CALENDAR hoặc List.Dates, kiểm tra min/max và các dòng ngày null của từng fact, rồi tạo quan hệ theo cột Date tương thích. Ngày không có giao dịch không phải lỗi của Date table; ngày fact bị null hoặc nằm ngoài phạm vi mới cần được điều tra.
