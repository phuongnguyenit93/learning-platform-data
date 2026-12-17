# Dùng chỉ số kỳ cho lịch tài chính không trùng tháng dương lịch

## 1. Vì sao báo cáo cần lịch tài chính riêng?

Nhiều doanh nghiệp không bắt đầu năm tài chính vào ngày 1 tháng 1. Ví dụ, năm tài chính có thể bắt đầu ngày 1 tháng 7 và kết thúc ngày 30 tháng 6 năm sau. Một số ngành bán lẻ còn dùng lịch 4-4-5, trong đó mỗi quý gồm ba kỳ có độ dài lần lượt bốn tuần, bốn tuần và năm tuần.

Nếu báo cáo chỉ dùng YEAR, MONTH, QUARTER theo lịch dương, người xem có thể đọc sai kỳ:

- Tháng 7 dương lịch có thể là kỳ 1 của năm tài chính mới.
- Quý 1 tài chính có thể là quý 3 dương lịch.
- Kỳ 12 tài chính có thể kết thúc vào tháng 6 năm sau.
- Lịch 4-4-5 có kỳ dài 4 hoặc 5 tuần, không trùng ranh giới tháng dương lịch.

Vì vậy, mô hình BI cần một **Date dimension có thuộc tính tài chính** và các chỉ số kỳ được tính theo quy ước chính thức của doanh nghiệp. Các measure YTD, QTD, so sánh kỳ trước và bộ lọc báo cáo phải dùng đúng lịch đó.

Bài này xây dựng ví dụ năm tài chính bắt đầu tháng 7, sau đó mở rộng sang lịch 4-4-5 và năm có 53 tuần. Nội dung tập trung vào cách tạo chỉ số Fiscal Year, Fiscal Quarter, Fiscal Period, sắp xếp nhãn kỳ và tính lũy kế theo năm tài chính.

Đây là bài thuộc chương **Phân tích thời gian với DAX** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Phân biệt năm tài chính với năm dương lịch.
2. Xác định và ghi rõ quy ước đặt tên năm tài chính.
3. Tạo Fiscal Year, Fiscal Quarter, Fiscal Month và khóa sắp xếp bằng DAX.
4. Đánh dấu và sử dụng Date dimension trong mô hình Power BI.
5. Tính Fiscal YTD và kỳ tài chính cùng kỳ năm trước.
6. Hiểu giới hạn của DATESYTD, DATESQTD và DATEADD với lịch tài chính đặc biệt.
7. Thiết kế Date dimension cho lịch 4-4-5 và năm 53 tuần bằng dữ liệu lịch chính thức.
8. Đối soát tổng theo kỳ và tránh trộn kỳ tài chính với tháng/quý dương lịch.

## 2. Xác định quy ước năm tài chính trước khi viết DAX

Giả sử doanh nghiệp dùng năm tài chính bắt đầu ngày 1 tháng 7 và kết thúc ngày 30 tháng 6 năm sau.

| Khoảng ngày | Năm tài chính | Quý tài chính | Kỳ tài chính |
|---|---|---|---:|
| 01/07/2025–31/07/2025 | FY2026 | Q1 | 1 |
| 01/08/2025–30/09/2025 | FY2026 | Q1 | 2–3 |
| 01/10/2025–31/12/2025 | FY2026 | Q2 | 4–6 |
| 01/01/2026–31/03/2026 | FY2026 | Q3 | 7–9 |
| 01/04/2026–30/06/2026 | FY2026 | Q4 | 10–12 |

Trong bài này, tên FY lấy theo **năm kết thúc**. Do đó:

- FY2026 bắt đầu ngày 01/07/2025.
- FY2026 kết thúc ngày 30/06/2026.
- FY2027 bắt đầu ngày 01/07/2026.

Một số doanh nghiệp đặt tên năm theo năm bắt đầu, ví dụ khoảng thời gian trên có thể gọi là FY2025. Cả hai quy ước đều có thể dùng, nhưng phải thống nhất trong toàn bộ báo cáo, kho dữ liệu, KPI và tài liệu tài chính.

### 2.1. Phân biệt fiscal month với calendar month

Trong ví dụ năm bắt đầu tháng 7, các kỳ tài chính vẫn có độ dài bằng tháng dương lịch, nhưng số thứ tự kỳ được dịch:

| Tháng dương lịch | Fiscal Period Number |
|---|---:|
| July | 1 |
| August | 2 |
| September | 3 |
| October | 4 |
| November | 5 |
| December | 6 |
| January | 7 |
| February | 8 |
| March | 9 |
| April | 10 |
| May | 11 |
| June | 12 |

Đây là lịch 12 kỳ theo tháng, không phải lịch 4-4-5. Với lịch 4-4-5, một kỳ có thể bắt đầu giữa tháng dương lịch và kéo dài bốn hoặc năm tuần.

## 3. Thiết kế Date dimension có chỉ số tài chính

Date dimension cần một dòng cho mỗi ngày, không trùng ngày và bao phủ toàn bộ phạm vi dữ liệu cần phân tích. Với năm tài chính bắt đầu tháng 7, có thể tạo calculated table như sau:

```dax
Date =
VAR CalendarStart =
    DATE ( 2024, 7, 1 )
VAR CalendarEnd =
    DATE ( 2027, 6, 30 )
RETURN
    ADDCOLUMNS (
        CALENDAR ( CalendarStart, CalendarEnd ),
        "Calendar Year",
            YEAR ( [Date] ),
        "Calendar Month Number",
            MONTH ( [Date] ),
        "Calendar Month",
            FORMAT ( [Date], "MMM" ),
        "Fiscal Year Number",
            YEAR ( [Date] )
                + IF ( MONTH ( [Date] ) >= 7, 1, 0 ),
        "Fiscal Year",
            "FY"
                & FORMAT (
                    YEAR ( [Date] )
                        + IF ( MONTH ( [Date] ) >= 7, 1, 0 ),
                    "0000"
                ),
        "Fiscal Quarter Number",
            INT (
                MOD ( MONTH ( [Date] ) - 7, 12 ) / 3
            ) + 1,
        "Fiscal Quarter",
            "Q"
                & FORMAT (
                    INT (
                        MOD ( MONTH ( [Date] ) - 7, 12 ) / 3
                    ) + 1,
                    "0"
                ),
        "Fiscal Year Quarter Label",
            "FY"
                & FORMAT (
                    YEAR ( [Date] )
                        + IF ( MONTH ( [Date] ) >= 7, 1, 0 ),
                    "0000"
                )
                & " Q"
                & FORMAT (
                    INT (
                        MOD ( MONTH ( [Date] ) - 7, 12 ) / 3
                    ) + 1,
                    "0"
                ),
        "Fiscal Month Number",
            MOD ( MONTH ( [Date] ) - 7, 12 ) + 1,
        "Fiscal Year Start Date",
            DATE (
                YEAR ( [Date] )
                    - IF ( MONTH ( [Date] ) < 7, 1, 0 ),
                7,
                1
            ),
        "Fiscal Year Month Sort",
            (
                YEAR ( [Date] )
                    + IF ( MONTH ( [Date] ) >= 7, 1, 0 )
            ) * 100
                + MOD ( MONTH ( [Date] ) - 7, 12 ) + 1,
        "Fiscal Period Index",
            (
                YEAR ( [Date] )
                    + IF ( MONTH ( [Date] ) >= 7, 1, 0 )
            ) * 12
                + MOD ( MONTH ( [Date] ) - 7, 12 ) + 1,
        "Fiscal Period Label",
            "FY"
                & FORMAT (
                    YEAR ( [Date] )
                        + IF ( MONTH ( [Date] ) >= 7, 1, 0 ),
                    "0000"
                )
                & " P"
                & FORMAT (
                    MOD ( MONTH ( [Date] ) - 7, 12 ) + 1,
                    "00"
                ),
        "Fiscal Year Quarter Sort",
            (
                YEAR ( [Date] )
                    + IF ( MONTH ( [Date] ) >= 7, 1, 0 )
            ) * 10
                + INT (
                    MOD ( MONTH ( [Date] ) - 7, 12 ) / 3
                ) + 1
    )
```

Khoảng ngày trong ví dụ chỉ minh họa cho FY2025–FY2027. Trong mô hình thật, phạm vi Date phải bao phủ ngày nhỏ nhất và lớn nhất của dữ liệu, cộng thêm phần lịch tương lai cần dùng cho kế hoạch và dự báo.

### 3.1. Ý nghĩa các cột tài chính

| Cột | Ví dụ | Mục đích |
|---|---|---|
| Fiscal Year Number | 2026 | Khóa số để lọc, so sánh và tính toán |
| Fiscal Year | FY2026 | Nhãn hiển thị |
| Fiscal Quarter Number | 1 | Sắp xếp quý trong năm tài chính |
| Fiscal Quarter | Q1 | Nhãn quý |
| Fiscal Year Quarter Label | FY2026 Q1 | Nhãn quý duy nhất qua nhiều FY |
| Fiscal Month Number | 1 | Kỳ tháng đầu tiên của FY |
| Fiscal Year Start Date | 01/07/2025 | Mốc bắt đầu năm tài chính |
| Fiscal Year Month Sort | 202601 | Khóa sắp xếp kỳ theo năm |
| Fiscal Period Index | 24313 | Khóa kỳ tăng liên tục qua FY |
| Fiscal Period Label | FY2026 P01 | Nhãn kỳ không lẫn giữa các năm |
| Fiscal Year Quarter Sort | 20261 | Khóa sắp xếp quý tài chính |

### 3.2. Kiểm tra công thức với một số ngày

| Date | Fiscal Year | Fiscal Quarter | Fiscal Month Number | Fiscal Year Start |
|---|---|---|---:|---|
| 30/06/2025 | FY2025 | Q4 | 12 | 01/07/2024 |
| 01/07/2025 | FY2026 | Q1 | 1 | 01/07/2025 |
| 30/09/2025 | FY2026 | Q1 | 3 | 01/07/2025 |
| 01/10/2025 | FY2026 | Q2 | 4 | 01/07/2025 |
| 01/01/2026 | FY2026 | Q3 | 7 | 01/07/2025 |
| 30/06/2026 | FY2026 | Q4 | 12 | 01/07/2025 |

Nếu một ngày 30/06/2025 bị gắn FY2026, hoặc ngày 01/07/2025 vẫn là FY2025, hãy kiểm tra quy ước đặt tên và điều kiện tháng trong công thức.

## 4. Sắp xếp nhãn Fiscal Year, Quarter và Period

Các cột nhãn là Text. Không nên dựa vào thứ tự chữ cái để sắp xếp:

- FY2026 P10 có thể đứng trước FY2026 P02 nếu sort theo Text.
- Q1, Q2, Q3, Q4 cần theo thứ tự số.
- Tháng Jul, Aug, Sep cần được sắp theo Fiscal Month Number thay vì alphabet.

Trong Power BI Desktop:

1. Chọn cột Date[Fiscal Period Label].
2. Chọn **Sort by column**.
3. Chọn Date[Fiscal Year Month Sort].
4. Chọn Date[Fiscal Year Quarter Label] và sort theo Date[Fiscal Year Quarter Sort].
5. Nếu dùng nhãn ngắn Date[Fiscal Quarter] (Q1–Q4) để so sánh các năm, sort theo Date[Fiscal Quarter Number]. Nhãn ngắn này lặp lại có chủ đích ở mỗi FY.
6. Chọn Date[Calendar Month] và sort theo Date[Calendar Month Number].

Không dùng Fiscal Month Number làm khóa duy nhất để sắp xếp một biểu đồ có nhiều năm. Giá trị 1 lặp ở mọi FY. Hãy dùng Fiscal Year Month Sort hoặc Fiscal Period Label có cả FY.

## 5. Đánh dấu Date table và tạo relationship

Sau khi tạo bảng Date:

1. Xác nhận Date[Date] có kiểu Date, duy nhất và liên tục.
2. Chọn **Mark as date table** và dùng Date[Date].
3. Tạo relationship one-to-many từ Date[Date] tới cột ngày của fact, ví dụ FactSales[OrderDate].
4. Đặt hướng lọc Single từ Date tới Fact.
5. Dùng các cột Fiscal Year, Fiscal Quarter và Fiscal Period từ Date dimension trong slicer, matrix và trục biểu đồ.

Nếu fact có nhiều vai trò ngày như OrderDate, ShipDate và PaymentDate, áp dụng mô hình role-playing date: một relationship active và các relationship còn lại inactive dùng với USERELATIONSHIP, hoặc dùng các Date dimension riêng khi người dùng cần bộ lọc độc lập.

## 6. Measure doanh thu cơ sở

Ví dụ bảng fact có một dòng cho mỗi dòng bán hàng:

```dax
Net Sales =
SUM ( FactSales[NetAmountVnd] )
```

Khi visual dùng Date[Fiscal Year], measure này tự được nhóm theo năm tài chính thông qua relationship. Khi visual dùng Date[Fiscal Period Label], measure được nhóm theo từng kỳ tài chính.

Không cần viết một measure riêng cho từng Fiscal Year nếu Date dimension đã mang thuộc tính tài chính đúng.

## 7. Tính Fiscal Year-to-Date bằng DATESYTD

Với năm tài chính bắt đầu ngày 1 tháng 7 và kết thúc ngày 30 tháng 6, có thể dùng:

```dax
Fiscal YTD Sales =
CALCULATE (
    [Net Sales],
    DATESYTD ( 'Date'[Date], "6/30" )
)
```

Tham số "6/30" chỉ ngày kết thúc năm tài chính. Vì năm kết thúc ngày 30 tháng 6, DATESYTD lấy ngày từ 1 tháng 7 đến ngày cuối cùng trong filter context hiện tại.

Ví dụ:

- Ngày trong context là 15/08/2025: lũy kế từ 01/07/2025 đến 15/08/2025.
- Ngày trong context là 30/09/2025: lũy kế từ 01/07/2025 đến 30/09/2025.
- Ngày trong context là 30/06/2026: lũy kế toàn FY2026.

Đảm bảo Date dimension được đánh dấu đúng. Chuỗi ngày kết thúc năm tài chính có thể phụ thuộc thiết lập locale của môi trường; xác minh cú pháp ngày theo locale của Power BI Desktop và quy ước mô hình.

### 7.1. Khi nào dùng DATESYTD?

DATESYTD phù hợp khi:

- Năm tài chính có ngày kết thúc cố định, ví dụ 30/06 hoặc 31/03.
- Lịch gồm các ngày liên tục theo lịch Gregorian.
- Fiscal year chỉ dịch điểm bắt đầu/kết thúc so với năm dương lịch.

Ví dụ doanh nghiệp kết thúc FY vào 31/03 có thể dùng:

```dax
Fiscal YTD Sales March Year End =
CALCULATE (
    [Net Sales],
    DATESYTD ( 'Date'[Date], "3/31" )
)
```

Không dùng DATESYTD với một chuỗi ngày kết thúc cố định để giả lập mọi cấu trúc lịch 4-4-5 hoặc quy tắc kỳ thay đổi theo năm. Những lịch đó cần ngày bắt đầu kỳ và chỉ số kỳ được cung cấp rõ trong Date dimension.

## 8. Tính Fiscal YTD bằng khoảng ngày tường minh

Với FY bắt đầu ngày 1 tháng 7, có thể tính ngày bắt đầu từ ngày đang được xem:

```dax
Fiscal YTD Sales Manual =
VAR AsOfDate =
    MAX ( 'Date'[Date] )
VAR FiscalYearStart =
    DATE (
        YEAR ( AsOfDate )
            - IF ( MONTH ( AsOfDate ) < 7, 1, 0 ),
        7,
        1
    )
RETURN
    IF (
        ISBLANK ( AsOfDate ),
        BLANK (),
        CALCULATE (
            [Net Sales],
            REMOVEFILTERS ( 'Date' ),
            DATESBETWEEN (
                'Date'[Date],
                FiscalYearStart,
                AsOfDate
            )
        )
    )
```

Measure lưu ngày cuối cùng của ngữ cảnh hiện tại vào AsOfDate, xác định ngày bắt đầu FY rồi xóa filter cũ trên Date dimension và áp dụng lại khoảng từ đầu FY tới ngày đó.

REMOVEFILTERS('Date') làm rõ rằng các filter Fiscal Period, Fiscal Month hoặc Calendar Month hiện tại không được cắt ngắn khoảng YTD. Những filter ở dimension khác như Product, Customer hoặc Region vẫn được giữ.

Đây là cách hữu ích khi muốn kiểm soát rõ khoảng ngày. Với lịch 4-4-5, thay công thức tự tính ngày đầu FY bằng cột Fiscal Year Start Date do lịch tài chính chính thức cung cấp.

## 9. So sánh Fiscal YTD với cùng kỳ năm tài chính trước

Với FY bắt đầu tháng 7, có thể dịch khoảng lũy kế về trước 12 tháng để so sánh cùng khoảng ngày:

```dax
Fiscal YTD Sales Previous FY =
VAR AsOfDate =
    MAX ( 'Date'[Date] )
VAR CurrentFiscalYearStart =
    DATE (
        YEAR ( AsOfDate )
            - IF ( MONTH ( AsOfDate ) < 7, 1, 0 ),
        7,
        1
    )
VAR PreviousFiscalYearStart =
    EDATE ( CurrentFiscalYearStart, -12 )
VAR PreviousComparableDate =
    EDATE ( AsOfDate, -12 )
RETURN
    IF (
        ISBLANK ( AsOfDate ),
        BLANK (),
        CALCULATE (
            [Net Sales],
            REMOVEFILTERS ( 'Date' ),
            DATESBETWEEN (
                'Date'[Date],
                PreviousFiscalYearStart,
                PreviousComparableDate
            )
        )
    )
```

Ví dụ, nếu ngày cuối đang xem là 30/09/2025:

- Fiscal YTD hiện tại: 01/07/2025–30/09/2025.
- Fiscal YTD cùng kỳ trước: 01/07/2024–30/09/2024.

Các measure chênh lệch:

```dax
Fiscal YTD Variance =
[Fiscal YTD Sales] - [Fiscal YTD Sales Previous FY]
```

```dax
Fiscal YTD Variance % =
DIVIDE (
    [Fiscal YTD Variance],
    [Fiscal YTD Sales Previous FY]
)
```

Measure tỷ lệ dùng DIVIDE để xử lý trường hợp kỳ trước bằng 0 hoặc blank. Định dạng kết quả dưới dạng phần trăm.

Phương pháp dịch 12 tháng phù hợp với lịch tháng tài chính có cùng cấu trúc ngày/tháng qua các năm. Nó không tự xử lý quy tắc so sánh tuần của lịch 4-4-5 hoặc năm có 53 tuần.

## 10. Fiscal Quarter-to-Date và Fiscal Period-to-Date

Với năm tài chính bắt đầu ngày 1 tháng 7, các quý vẫn bắt đầu vào ngày đầu tháng 1, 4, 7 và 10. Vì vậy, ranh giới quý tài chính trùng ranh giới quý dương lịch, dù nhãn Q1–Q4 bị dịch.

Có thể dùng:

```dax
Fiscal QTD Sales =
CALCULATE (
    [Net Sales],
    DATESQTD ( 'Date'[Date] )
)
```

Tương tự, nếu mỗi fiscal period là một tháng dương lịch đầy đủ:

```dax
Fiscal Period MTD Sales =
CALCULATE (
    [Net Sales],
    DATESMTD ( 'Date'[Date] )
)
```

Hai công thức này chỉ phù hợp vì ranh giới quý/tháng của ví dụ vẫn trùng với ranh giới lịch Gregorian. Nếu FY bắt đầu vào ngày không phải đầu quý hoặc dùng kỳ 4-4-5, không dùng DATESQTD/DATESMTD như thể chúng tự hiểu cấu trúc tài chính.

Với lịch có ngày bắt đầu kỳ riêng, tạo cột Fiscal Period Start Date và dùng DATESBETWEEN tương tự cách tính Fiscal YTD.

## 11. Dùng Fiscal Period trong slicer và báo cáo

Một báo cáo tài chính thường cần các trường:

- Fiscal Year.
- Fiscal Quarter.
- Fiscal Period.
- Fiscal Year Period Label.
- Fiscal Year-to-Date.
- Prior Fiscal Year-to-Date.
- Variance và Variance %.

Nên dùng nhãn có cả năm và kỳ, ví dụ FY2026 P01, thay vì chỉ dùng P01. Nếu chỉ có P01, người xem có thể vô tình gộp kỳ 1 của nhiều năm tài chính.

Ví dụ bảng matrix:

| Fiscal Year | Fiscal Period | Net Sales | Fiscal YTD Sales |
|---|---|---:|---:|
| FY2026 | P01 | 1.200.000 | 1.200.000 |
| FY2026 | P02 | 1.450.000 | 2.650.000 |
| FY2026 | P03 | 1.300.000 | 3.950.000 |

Các con số chỉ minh họa. Trong matrix, sort theo Fiscal Year Month Sort để P01 đến P12 xuất hiện đúng thứ tự.

### 11.1. Không trộn calendar month và fiscal period

Một slicer Calendar Month = Jan có nghĩa là tháng 1 dương lịch. Trong FY bắt đầu tháng 7, January là fiscal period 7. Nếu người dùng muốn chọn kỳ tài chính, phải dùng Fiscal Period Label hoặc trường Fiscal Period, không dùng tên tháng dương lịch.

Có thể hiển thị cả hai trong tooltip hoặc tiêu đề:

- Calendar Month: January 2026.
- Fiscal Period: FY2026 P07.

Điều này giúp người đọc báo cáo hiểu được hai cách gọi đang cùng trỏ tới một khoảng ngày.

## 12. Lịch 4-4-5 và năm tài chính có 53 tuần

Một số doanh nghiệp bán lẻ dùng lịch 4-4-5:

- Mỗi quý gồm 13 tuần.
- Kỳ thứ nhất dài 4 tuần.
- Kỳ thứ hai dài 4 tuần.
- Kỳ thứ ba dài 5 tuần.
- Một năm thông thường có 52 tuần, tức 364 ngày.
- Định kỳ có thể xuất hiện năm 53 tuần để đồng bộ lịch tài chính với năm thực tế.

Trong lịch này, fiscal period không còn đồng nhất với tháng dương lịch. Ví dụ, kỳ 1 có thể kéo dài từ đầu tháng 2 tới đầu tháng 3 và kỳ 2 tiếp tục qua tháng 3. Không thể tính số kỳ bằng MONTH(Date) hoặc dịch tháng bằng MOD.

### 12.1. Dùng lịch chính thức làm nguồn

Với 4-4-5, nên nhận Date dimension từ hệ thống tài chính/kho dữ liệu hoặc tạo bằng Power Query theo lịch được Finance phê duyệt. Mỗi ngày nên có các thuộc tính:

| Cột | Ý nghĩa |
|---|---|
| Date | Ngày dương lịch |
| FiscalYearKey | Khóa năm tài chính |
| FiscalYearLabel | Nhãn FY2026 |
| FiscalQuarterNumber | Quý 1–4 |
| FiscalPeriodNumber | Kỳ 1–12 hoặc kỳ theo quy ước tổ chức |
| FiscalWeekNumber | Tuần tài chính trong năm |
| FiscalYearStartDate | Ngày bắt đầu FY của ngày đó |
| FiscalPeriodStartDate | Ngày bắt đầu kỳ |
| FiscalPeriodEndDate | Ngày kết thúc kỳ |
| FiscalPeriodIndex | Chỉ số kỳ tăng liên tục qua các năm |
| FiscalWeekIndex | Chỉ số tuần tăng liên tục |
| PriorComparableDate | Ngày đối chiếu tương ứng ở năm trước theo quy tắc doanh nghiệp |

Các cột này phải đến từ một lịch được thống nhất, nhất là khi năm có 53 tuần. Không tự suy đoán ngày bắt đầu FY hoặc tự gán tuần 53 vào một kỳ nếu chưa có quy tắc của Finance.

### 12.2. Fiscal YTD với ngày bắt đầu năm được cung cấp

Khi Date dimension có cột FiscalYearStartDate chính thức, có thể tính YTD như sau:

```dax
Fiscal YTD Sales Custom Calendar =
VAR AsOfDate =
    MAX ( 'Date'[Date] )
VAR FiscalYearStart =
    CALCULATE (
        MAX ( 'Date'[FiscalYearStartDate] ),
        REMOVEFILTERS ( 'Date' ),
        'Date'[Date] = AsOfDate
    )
RETURN
    IF (
        ISBLANK ( AsOfDate )
            || ISBLANK ( FiscalYearStart ),
        BLANK (),
        CALCULATE (
            [Net Sales],
            REMOVEFILTERS ( 'Date' ),
            DATESBETWEEN (
                'Date'[Date],
                FiscalYearStart,
                AsOfDate
            )
        )
    )
```

Measure lấy ngày cuối trong ngữ cảnh hiện tại, tra ngày bắt đầu FY tương ứng từ lịch và cộng từ ngày đầu năm tài chính đến ngày đó. Cách này không cần giả định FY bắt đầu vào tháng 7.

### 12.3. Fiscal Period-to-Date

Nếu Date dimension có FiscalPeriodStartDate, có thể tạo measure:

```dax
Fiscal Period to Date Sales =
VAR AsOfDate =
    MAX ( 'Date'[Date] )
VAR PeriodStart =
    CALCULATE (
        MAX ( 'Date'[FiscalPeriodStartDate] ),
        REMOVEFILTERS ( 'Date' ),
        'Date'[Date] = AsOfDate
    )
RETURN
    IF (
        ISBLANK ( AsOfDate )
            || ISBLANK ( PeriodStart ),
        BLANK (),
        CALCULATE (
            [Net Sales],
            REMOVEFILTERS ( 'Date' ),
            DATESBETWEEN (
                'Date'[Date],
                PeriodStart,
                AsOfDate
            )
        )
    )
```

Measure này phù hợp cho kỳ 4 tuần hoặc 5 tuần vì ngày bắt đầu kỳ lấy từ lịch tài chính, không suy ra từ tháng dương lịch.

### 12.4. So sánh cùng kỳ năm trước với PriorComparableDate

Với năm 53 tuần, “cùng kỳ năm trước” cần một quy tắc rõ: so cùng số tuần, cùng thứ trong tuần, dịch đúng 52 tuần hay áp dụng cách xử lý tuần 53 do Finance quy định.

Nếu Date dimension có cột PriorComparableDate đã ánh xạ từng ngày sang ngày so sánh, có thể dùng:

```dax
Net Sales Prior Comparable Dates =
VAR PriorDates =
    FILTER (
        VALUES ( 'Date'[PriorComparableDate] ),
        NOT ISBLANK ( 'Date'[PriorComparableDate] )
    )
RETURN
    CALCULATE (
        [Net Sales],
        REMOVEFILTERS ( 'Date' ),
        TREATAS (
            PriorDates,
            'Date'[Date]
        )
    )
```

Measure lấy các ngày đối chiếu tương ứng với ngày hiện tại đang được chọn, xóa filter cũ trên Date rồi áp dụng tập ngày năm trước bằng TREATAS. Kết quả phụ thuộc hoàn toàn vào bảng mapping đã được phê duyệt.

Không dùng DATEADD(Date[Date], -1, YEAR) như một quy tắc tự động cho năm 53 tuần. Dịch 365 ngày có thể không giữ cùng thứ trong tuần hoặc cùng số tuần tài chính.

## 13. Phân biệt Fiscal Period Index với Fiscal Period Number

Fiscal Period Number chỉ nằm trong phạm vi một năm, thường từ 1 đến 12 hoặc 1 đến 13. Nó lặp lại ở mỗi FY.

Fiscal Period Index là số thứ tự tăng liên tục xuyên suốt các năm. Ví dụ:

| Fiscal Year | Fiscal Period Number | Fiscal Period Index |
|---|---:|---:|
| FY2025 | 11 | 24311 |
| FY2025 | 12 | 24312 |
| FY2026 | 1 | 24313 |
| FY2026 | 2 | 24314 |
| FY2026 | 3 | 24315 |

Chỉ số liên tục hữu ích để:

- Tìm kỳ liền trước bằng CurrentPeriodIndex - 1.
- Tính rolling 3/6/12 kỳ.
- Phát hiện kỳ bị thiếu.
- So sánh kỳ theo thứ tự tài chính.

Với lịch 12 kỳ đều nhau, công thức cột Fiscal Period Index trong Date table là Fiscal Year Number nhân 12 rồi cộng Fiscal Month Number. Với 4-4-5 hoặc năm có 53 tuần, index nên được tạo từ lịch chính thức để không bị sai khi có kỳ bổ sung.

Ví dụ rolling 3 fiscal periods khi mỗi dòng Date có FiscalPeriodIndex:

```dax
Rolling 3 Fiscal Period Sales =
VAR CurrentPeriodIndex =
    MAX ( 'Date'[FiscalPeriodIndex] )
VAR PeriodDates =
    CALCULATETABLE (
        VALUES ( 'Date'[Date] ),
        REMOVEFILTERS ( 'Date' ),
        'Date'[FiscalPeriodIndex] >= CurrentPeriodIndex - 2,
        'Date'[FiscalPeriodIndex] <= CurrentPeriodIndex
    )
RETURN
    CALCULATE (
        [Net Sales],
        REMOVEFILTERS ( 'Date' ),
        PeriodDates
    )
```

Measure xác định ba kỳ tài chính gần nhất, bao gồm kỳ hiện tại. Nó giả định FiscalPeriodIndex tăng liên tục và mỗi kỳ có một index duy nhất; khi hiển thị theo kỳ, lấy index đại diện duy nhất cho ngữ cảnh hiện tại.

## 14. Những lỗi thường gặp khi dùng lịch tài chính

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng YEAR(Date) làm Fiscal Year khi FY bắt đầu tháng 7 | Tháng 7–12 bị gắn sai năm tài chính | Tạo Fiscal Year Number theo quy ước kết thúc FY |
| Đặt tên FY không thống nhất | Cùng một khoảng ngày bị gọi bằng hai năm khác nhau | Chọn quy ước năm bắt đầu hoặc năm kết thúc |
| Dùng MONTH(Date) làm Fiscal Month Number | Tháng 7 không trở thành kỳ 1 | Tính Fiscal Month Number riêng |
| Sort FY2026 P10 theo Text | P10 có thể đứng trước P02 | Dùng Fiscal Year Month Sort |
| Dùng Calendar Quarter cho nhãn quý tài chính | Q1/Q2 bị lệch nhãn | Tạo Fiscal Quarter Number/Label |
| Dùng DATESYTD không có year-end date | Lũy kế bắt đầu từ 1/1 | Cung cấp ngày kết thúc FY đúng |
| Dùng DATESQTD cho lịch 4-4-5 | Ranh giới quý không đúng kỳ tài chính | Dùng FiscalPeriodStartDate/QuarterStartDate từ lịch |
| Dùng DATEADD một năm cho lịch 53 tuần | Kỳ so sánh lệch tuần | Dùng PriorComparableDate hoặc quy tắc Finance |
| Dùng Calendar Month trong slicer kỳ tài chính | Người xem chọn sai khoảng kỳ | Dùng Fiscal Period Label |
| Tự gán tuần 53 vào kỳ bất kỳ | Sai báo cáo và đối soát | Dùng lịch 53 tuần đã được duyệt |
| Date dimension thiếu ngày tương lai | Không lọc được kế hoạch hoặc ngày giao muộn | Mở rộng lịch theo phạm vi kế hoạch và vận hành |

## 15. Bài thực hành độc lập: xây dựng lịch FY bắt đầu tháng 7

**Tình huống giả định riêng:** doanh nghiệp bán lẻ dùng năm tài chính bắt đầu ngày 1 tháng 7, kết thúc ngày 30 tháng 6. Tên FY lấy theo năm kết thúc. Báo cáo doanh thu theo ngày, tháng tài chính và lũy kế FY. Bảng FactSales có một dòng cho mỗi dòng bán hàng; NetAmountVnd là giá trị doanh thu đã chuẩn hóa.

### 15.1. Dữ liệu mẫu

| Date | NetAmountVnd |
|---|---:|
| 03/07/2024 | 80.000 |
| 15/08/2024 | 100.000 |
| 10/09/2024 | 20.000 |
| 03/07/2025 | 120.000 |
| 15/08/2025 | 150.000 |
| 10/09/2025 | 30.000 |

Ngày chốt để so sánh là 30/09/2025.

### 15.2. Nhiệm vụ

1. Tạo Date dimension bao phủ từ 01/07/2024 đến 30/06/2027.
2. Tạo Fiscal Year Number, Fiscal Year Label, Fiscal Quarter Number, Fiscal Month Number và Fiscal Year Start Date.
3. Xác định ngày 30/06/2025, 01/07/2025 và 30/09/2025 thuộc FY/quý/kỳ nào.
4. Tạo Fiscal Period Label và khóa sắp xếp Fiscal Year Month Sort.
5. Mark as date table và tạo relationship tới FactSales.
6. Viết measure Net Sales.
7. Viết Fiscal YTD bằng DATESYTD(..., "6/30").
8. Viết Fiscal YTD cùng kỳ năm tài chính trước.
9. Tính variance và variance %.
10. Giải thích vì sao tháng 1/2026 là fiscal period 7 của FY2026.
11. Nêu các thay đổi cần thiết nếu doanh nghiệp chuyển sang lịch 4-4-5 có năm 53 tuần.

### 15.3. Gợi ý tự đối chiếu

| Ngày | Fiscal Year | Fiscal Quarter | Fiscal Period |
|---|---|---|---:|
| 30/06/2025 | FY2025 | Q4 | 12 |
| 01/07/2025 | FY2026 | Q1 | 1 |
| 30/09/2025 | FY2026 | Q1 | 3 |
| 01/01/2026 | FY2026 | Q3 | 7 |

Tại ngày chốt 30/09/2025:

| Chỉ tiêu | Kết quả |
|---|---:|
| FY2026 YTD (01/07–30/09/2025) | 300.000 VND |
| FY2025 cùng kỳ (01/07–30/09/2024) | 200.000 VND |
| Chênh lệch | 100.000 VND |
| Tăng trưởng | 50% |

Tính toán:

```text
FY2026 YTD = 120.000 + 150.000 + 30.000 = 300.000
FY2025 YTD = 80.000 + 100.000 + 20.000 = 200.000
Variance = 300.000 - 200.000 = 100.000
Variance % = 100.000 / 200.000 = 50%
```

## 16. Checklist trước khi công bố báo cáo tài chính

- [ ] Đã xác nhận ngày bắt đầu và kết thúc năm tài chính với Finance.
- [ ] Đã thống nhất FY được đặt tên theo năm bắt đầu hay năm kết thúc.
- [ ] Đã xác định lịch là 12 kỳ theo tháng, 4-4-5 hay cấu trúc khác.
- [ ] Date dimension có một dòng mỗi ngày, không trùng và liên tục.
- [ ] Date dimension bao phủ dữ liệu lịch sử, kỳ hiện tại và kỳ dự báo cần dùng.
- [ ] Có Fiscal Year Number, Fiscal Quarter Number và Fiscal Period Number.
- [ ] Có Fiscal Period Label và khóa sort số để tránh sắp xếp theo chữ.
- [ ] Date dimension đã được Mark as date table.
- [ ] Relationship từ Date tới Fact dùng đúng cột ngày.
- [ ] DATESYTD có year-end date đúng nếu FY là lịch tháng thông thường.
- [ ] Không dùng DATESQTD/DATESMTD cho kỳ 4-4-5 nếu ranh giới không trùng lịch dương.
- [ ] Lịch 4-4-5 lấy từ nguồn chính thức và có quy tắc xử lý tuần 53.
- [ ] So sánh cùng kỳ năm trước dùng đúng quy tắc ngày/tuần tài chính.
- [ ] Đã đối soát Net Sales theo FY, quý và kỳ với báo cáo Finance.
- [ ] Slicer dùng Fiscal Period khi câu hỏi yêu cầu kỳ tài chính.
- [ ] Tiêu đề/tooltip làm rõ Calendar Month và Fiscal Period khi cả hai cùng xuất hiện.

**Kết luận:** Lịch tài chính cần được mô hình hóa thành thuộc tính của Date dimension, không thể suy ra chỉ bằng nhãn tháng dương lịch. Với FY bắt đầu tháng 7, có thể tạo Fiscal Year, Quarter, Period và dùng DATESYTD với ngày kết thúc năm tài chính. Với lịch 4-4-5 hoặc năm 53 tuần, cần dùng ngày bắt đầu kỳ, chỉ số kỳ và ánh xạ so sánh do Finance phê duyệt. Khi các chỉ số kỳ và khóa sắp xếp nhất quán, measure lũy kế và so sánh kỳ sẽ phản ánh đúng lịch quản trị của doanh nghiệp.
