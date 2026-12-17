# Tính lũy kế tháng, quý và năm theo lịch kinh doanh

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt lũy kế tháng (MTD), lũy kế quý (QTD) và lũy kế năm (YTD).
2. Chuẩn bị Date dimension và quan hệ ngày cần thiết cho các phép tính thời gian trong DAX.
3. Viết measure MTD, QTD, YTD bằng TOTALMTD, TOTALQTD, TOTALYTD hoặc CALCULATE kết hợp DATESMTD, DATESQTD, DATESYTD.
4. Thiết lập YTD theo năm tài chính khác năm dương lịch.
5. Xử lý lịch kinh doanh tùy chỉnh như 4-4-5 bằng các khóa kỳ trong Date dimension.
6. Đọc đúng kết quả ở cấp ngày, tháng, quý và tổng cộng; đối soát số liệu trước khi phát hành báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Lũy kế tháng, quý và năm là gì?

Trong báo cáo kinh doanh, người quản lý thường muốn biết doanh thu từ đầu kỳ đến ngày đang xem, thay vì chỉ biết doanh thu riêng của ngày hoặc tháng đó.

Module **BUSINESS_INTELLIGENCE** hướng tới: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh.** Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker. Các phép tính MTD, QTD, YTD và FYTD giúp thống nhất cách đo tiến độ doanh thu theo lịch báo cáo mà doanh nghiệp đang áp dụng.

- **MTD (Month to Date):** tổng từ ngày đầu tháng đến ngày hiện tại trong ngữ cảnh báo cáo.
- **QTD (Quarter to Date):** tổng từ ngày đầu quý đến ngày hiện tại.
- **YTD (Year to Date):** tổng từ ngày đầu năm đến ngày hiện tại.
- **FYTD (Fiscal Year to Date):** tổng từ ngày đầu năm tài chính đến ngày hiện tại.

Các phép tính này đều có điểm bắt đầu theo kỳ và kết thúc tại ngày đang được đánh giá. Khi sang kỳ mới, phép tính lũy kế bắt đầu lại:

~~~text
MTD: ngày 01 của tháng ───────────► ngày đang xem
QTD: ngày đầu quý ────────────────► ngày đang xem
YTD: ngày đầu năm ────────────────► ngày đang xem
FYTD: ngày đầu năm tài chính ─────► ngày đang xem
~~~

MTD/QTD/YTD không giống tổng lũy kế từ đầu lịch sử dữ liệu. Một measure running total toàn thời gian có thể tiếp tục tăng qua nhiều năm; MTD, QTD và YTD đặt lại tại ranh giới tháng, quý hoặc năm.

## 2. Dữ liệu mẫu và quy tắc lịch

Giả sử bảng Sales lưu doanh thu thuần theo ngày:

| OrderDate | NetSales |
|---|---:|
| 10/01/2026 | 100.000 |
| 20/01/2026 | 150.000 |
| 31/01/2026 | 50.000 |
| 05/02/2026 | 200.000 |
| 28/02/2026 | 100.000 |
| 10/03/2026 | 250.000 |
| 31/03/2026 | 150.000 |
| 05/04/2026 | 200.000 |
| 15/04/2026 | 100.000 |
| 30/04/2026 | 50.000 |
| 12/05/2026 | 300.000 |
| 20/06/2026 | 200.000 |
| 02/07/2026 | 250.000 |
| 15/07/2026 | 150.000 |
| 31/07/2026 | 100.000 |
| 05/08/2026 | 200.000 |
| 15/08/2026 | 100.000 |

Mỗi dòng là doanh thu của một ngày. Bảng này dùng để minh họa cách tính lũy kế; trong mô hình thật, Sales có thể có nhiều dòng giao dịch cùng ngày.

Tổng doanh thu theo tháng:

| Tháng | Doanh thu tháng |
|---|---:|
| Tháng 1 | 300.000 |
| Tháng 2 | 300.000 |
| Tháng 3 | 400.000 |
| Tháng 4 | 350.000 |
| Tháng 5 | 300.000 |
| Tháng 6 | 200.000 |
| Tháng 7 | 500.000 |
| Tháng 8 | 300.000 |

Tổng từ tháng 1 đến tháng 6 là **1.850.000 VND**. Tổng từ tháng 1 đến tháng 8 là **2.650.000 VND**.

Quy ước lịch trong ví dụ:

- Năm dương lịch bắt đầu ngày 01/01 và kết thúc ngày 31/12.
- Quý dương lịch: Q1 = tháng 1–3, Q2 = tháng 4–6, Q3 = tháng 7–9, Q4 = tháng 10–12.
- Năm tài chính bắt đầu ngày 01/07 và kết thúc ngày 30/06 năm sau.
- Ví dụ dùng đơn vị VND, không có hoàn tiền hoặc điều chỉnh âm.

## 3. Chuẩn bị Date dimension

Các hàm time intelligence cần một bảng ngày có cấu trúc rõ ràng. Không nên dựa trực tiếp vào cột ngày rời rạc trong fact nếu muốn tính lũy kế ổn định.

### 3.1. Yêu cầu đối với Date table

Date dimension nên đáp ứng:

- Có đúng một dòng cho mỗi ngày.
- Cột Date có kiểu dữ liệu Date, không chứa phần giờ.
- Không có giá trị ngày trùng hoặc BLANK.
- Bao phủ toàn bộ ngày trong fact và phạm vi báo cáo cần phân tích.
- Có quan hệ một-nhiều, active từ Date tới Sales.
- Có các thuộc tính năm, tháng, quý và năm tài chính theo lịch doanh nghiệp.

Trong Power BI Desktop, sau khi tạo bảng Date, chọn **Table tools → Mark as date table** và chỉ định cột Date. Dùng cột ngày từ Date dimension trên slicer, trục và hàng của visual.

### 3.2. Tạo Date table cho năm dương lịch và năm tài chính bắt đầu tháng 7

Ví dụ dưới đây tạo lịch liên tục cho hai năm, từ đầu 2026 đến cuối 2027. Năm tài chính được đặt tên theo năm kết thúc: FY2027 bắt đầu 01/07/2026 và kết thúc 30/06/2027.

~~~dax
Date =
VAR StartDate = DATE(2026, 1, 1)
VAR EndDate = DATE(2027, 12, 31)
RETURN
    ADDCOLUMNS(
        CALENDAR(StartDate, EndDate),
        "Calendar Year", YEAR([Date]),
        "Calendar Month Number", MONTH([Date]),
        "Calendar Month", FORMAT([Date], "MMM"),
        "Calendar Year Month", FORMAT([Date], "yyyy-MM"),
        "Calendar Year Month Key", YEAR([Date]) * 100 + MONTH([Date]),
        "Calendar Quarter Number", QUARTER([Date]),
        "FiscalYearKey",
            YEAR([Date]) + IF(MONTH([Date]) >= 7, 1, 0),
        "FiscalMonthNumber",
            MOD(MONTH([Date]) + 5, 12) + 1,
        "FiscalQuarterNumber",
            INT(MOD(MONTH([Date]) + 5, 12) / 3) + 1,
        "FiscalPeriodKey",
            (YEAR([Date]) + IF(MONTH([Date]) >= 7, 1, 0)) * 100
                + MOD(MONTH([Date]) + 5, 12) + 1,
        "FiscalQuarterKey",
            (YEAR([Date]) + IF(MONTH([Date]) >= 7, 1, 0)) * 10
                + INT(MOD(MONTH([Date]) + 5, 12) / 3) + 1
    )
~~~

Các cột quan trọng:

- Calendar Year và Calendar Month Number: xác định kỳ theo năm dương lịch.
- FiscalYearKey: năm kết thúc của năm tài chính.
- FiscalMonthNumber: tháng tài chính, tháng 7 = 1, tháng 8 = 2, ..., tháng 6 = 12.
- FiscalQuarterNumber: quý tài chính, mỗi ba tháng.
- FiscalPeriodKey và FiscalQuarterKey: khóa duy nhất để xác định kỳ trong nhiều năm.

Trong ví dụ này, tháng 7/2026 thuộc FY2027, fiscal month 1 và fiscal quarter 1. Tháng 8/2026 thuộc FY2027, fiscal month 2 và fiscal quarter 1.

Đặt Calendar Month sắp xếp theo Calendar Month Number; nếu tạo nhãn tháng tài chính, sắp xếp theo Fiscal Month Number. Không sắp xếp tên tháng theo alphabet.

Khi báo cáo có nhiều năm, dùng Calendar Year cùng Calendar Month hoặc Calendar Year Month làm hàng/trục. Không dùng riêng tên tháng Jan, Feb... làm trục cho nhiều năm vì các tháng cùng tên của nhiều năm sẽ bị gộp vào một nhóm.

### 3.3. Tạo quan hệ

Trong Model view:

~~~text
Date[Date]  1 ───────── *  Sales[OrderDate]
~~~

Thiết lập:

1. Date[Date] ở phía một và duy nhất.
2. Sales[OrderDate] ở phía nhiều.
3. Hai cột cùng kiểu Date; nếu nguồn có DateTime, tạo cột ngày thuần trước.
4. Quan hệ Active.
5. Cross-filter direction Single từ Date sang Sales.

Measure doanh thu cơ sở:

~~~dax
Net Sales =
    SUM(Sales[NetSales])
~~~

Nếu Sales chưa có cột NetSales và cần tính trực tiếp từ dòng hàng:

~~~dax
Net Sales =
    SUMX(
        Sales,
        Sales[Quantity] * Sales[UnitPrice] - Sales[Discount]
    )
~~~

Chỉ tạo một measure cơ sở phù hợp với cấu trúc dữ liệu thực tế. Các measure MTD/QTD/YTD phía sau sẽ dùng lại measure này.

## 4. Tính lũy kế tháng (MTD)

MTD cộng doanh thu từ ngày đầu tháng đến ngày cuối cùng đang có trong filter context.

### 4.1. Dùng TOTALMTD

~~~dax
Net Sales MTD =
    TOTALMTD(
        [Net Sales],
        'Date'[Date]
    )
~~~

Đối số thứ nhất là measure cần tổng hợp. Đối số thứ hai là cột ngày của Date dimension.

### 4.2. Dùng CALCULATE và DATESMTD

~~~dax
Net Sales MTD (DATES) =
    CALCULATE(
        [Net Sales],
        DATESMTD('Date'[Date])
    )
~~~

DATESMTD trả về tập ngày từ đầu tháng đến ngày hiện tại trong ngữ cảnh. CALCULATE đánh giá lại Net Sales trên tập ngày đó.

Hai cách trên là hai cách viết thay thế cho cùng mẫu tính MTD. Chọn một measure làm chuẩn để tránh tạo các KPI trùng lặp không cần thiết.

### 4.3. Ví dụ MTD

Nếu visual đang xem ngày 15/04/2026:

~~~text
MTD = doanh thu ngày 05/04 + doanh thu ngày 15/04
    = 200.000 + 100.000
    = 300.000 VND
~~~

Ngày 30/04/2026:

~~~text
MTD = 200.000 + 100.000 + 50.000
    = 350.000 VND
~~~

Khi sang 01/05, MTD bắt đầu lại từ ngày 01/05; nó không mang theo doanh thu tháng 4.

## 5. Tính lũy kế quý (QTD)

QTD cộng doanh thu từ ngày đầu quý đến ngày cuối cùng đang có trong filter context.

### 5.1. Dùng TOTALQTD

~~~dax
Net Sales QTD =
    TOTALQTD(
        [Net Sales],
        'Date'[Date]
    )
~~~

Hoặc:

~~~dax
Net Sales QTD (DATES) =
    CALCULATE(
        [Net Sales],
        DATESQTD('Date'[Date])
    )
~~~

Với lịch dương lịch, quý bắt đầu vào tháng 1, 4, 7 và 10. QTD tự đặt lại khi chuyển sang quý mới.

### 5.2. Ví dụ QTD

Ngày 15/04/2026 nằm trong quý 2. QTD chỉ cộng từ ngày 01/04 đến 15/04:

~~~text
QTD = 200.000 + 100.000
    = 300.000 VND
~~~

Ngày 12/05/2026:

~~~text
QTD = doanh thu tháng 4 + doanh thu đến 12/05
    = 350.000 + 300.000
    = 650.000 VND
~~~

QTD tại ngày 12/05 không bao gồm doanh thu quý 1. Nếu cần lũy kế từ đầu năm đến 12/05, dùng YTD.

## 6. Tính lũy kế năm dương lịch (YTD)

YTD cộng doanh thu từ ngày 01/01 đến ngày cuối cùng đang có trong filter context.

### 6.1. Dùng TOTALYTD

~~~dax
Net Sales YTD =
    TOTALYTD(
        [Net Sales],
        'Date'[Date]
    )
~~~

Hoặc:

~~~dax
Net Sales YTD (DATES) =
    CALCULATE(
        [Net Sales],
        DATESYTD('Date'[Date])
    )
~~~

Nếu không truyền ngày kết thúc năm tài chính, mẫu này sử dụng năm dương lịch.

### 6.2. Ví dụ YTD

Ngày 15/04/2026:

~~~text
YTD = tháng 1 + tháng 2 + tháng 3 + doanh thu đến 15/04
    = 300.000 + 300.000 + 400.000 + 300.000
    = 1.300.000 VND
~~~

Ngày 12/05/2026:

~~~text
YTD = 300.000 + 300.000 + 400.000 + 350.000 + 300.000
    = 1.650.000 VND
~~~

Ngày 15/07/2026:

~~~text
YTD = doanh thu tháng 1 đến tháng 6 + doanh thu đến 15/07
    = 1.850.000 + 400.000
    = 2.250.000 VND
~~~

Khi sang ngày 01/01/2027, YTD bắt đầu lại theo năm dương lịch mới.

## 7. Tính lũy kế theo năm tài chính

Nhiều doanh nghiệp không dùng năm dương lịch. Ví dụ năm tài chính bắt đầu 01/07 và kết thúc 30/06 năm sau.

### 7.1. Dùng TOTALYTD với ngày kết thúc năm tài chính

TOTALYTD có đối số tùy chọn year_end_date. Ví dụ năm tài chính kết thúc ngày 30/06:

~~~dax
Net Sales FYTD =
    TOTALYTD(
        [Net Sales],
        'Date'[Date],
        ,
        "6/30"
    )
~~~

Chuỗi ngày kết thúc năm phải được diễn giải đúng theo locale của môi trường tạo mô hình. Ví dụ `"6/30"` là dạng tháng/ngày thường gặp trong locale en-US; với locale khác, xác nhận cách nhập ngày mà DAX chấp nhận. Năm trong chuỗi không có ý nghĩa đối với quy tắc kết thúc năm.

Với năm tài chính 01/07–30/06:

- 15/07/2026 thuộc FY2027.
- FYTD ngày 15/07/2026 = 250.000 + 150.000 = **400.000 VND**.
- 31/07/2026, FYTD = **500.000 VND**.
- Ngày 01/07/2027, FYTD bắt đầu lại cho FY2028.

### 7.2. Phân biệt YTD và FYTD

Tại ngày 15/07/2026:

| Chỉ số | Khoảng thời gian | Kết quả |
|---|---|---:|
| MTD | 01/07–15/07/2026 | 400.000 |
| QTD dương lịch | 01/07–15/07/2026 | 400.000 |
| YTD dương lịch | 01/01–15/07/2026 | 2.250.000 |
| FYTD (FY kết thúc 30/06) | 01/07–15/07/2026 | 400.000 |

Trong trường hợp này QTD và FYTD có cùng ngày bắt đầu vì quý 3 dương lịch và quý 1 tài chính đều bắt đầu ngày 01/07. Điều đó không có nghĩa hai chỉ số luôn giống nhau.

## 8. Lịch kinh doanh tùy chỉnh: 4-4-5 hoặc kỳ không theo tháng dương lịch

Một số doanh nghiệp dùng lịch 4-4-5, 4-5-4, 13 kỳ hoặc lịch tuần. Khi đó:

- Một kỳ tài chính có thể không trùng với tháng dương lịch.
- Quý có thể được xác định theo nhóm kỳ, không theo ba tháng lịch.
- Ngày bắt đầu và kết thúc kỳ cần theo lịch do doanh nghiệp quản trị.
- TOTALMTD/TOTALQTD theo lịch dương lịch có thể không phản ánh đúng kỳ kinh doanh.

Với lịch tùy chỉnh, Date dimension cần được bổ sung các cột được xác định từ bảng lịch chính thức:

| Cột | Ý nghĩa |
|---|---|
| FiscalYearKey | Khóa năm tài chính |
| FiscalPeriodKey | Khóa duy nhất của kỳ tài chính |
| FiscalQuarterKey | Khóa duy nhất của quý tài chính |
| FiscalPeriodNumber | Số thứ tự kỳ trong năm |
| FiscalPeriodStart | Ngày đầu kỳ |
| FiscalPeriodEnd | Ngày cuối kỳ |

Với lịch 4-4-5, không tự suy ra FiscalPeriodNumber chỉ bằng MONTH([Date]). Hãy nạp bảng lịch đã được chủ sở hữu tài chính phê duyệt hoặc tạo mapping ngày → kỳ từ quy tắc lịch đã xác nhận.

### 8.1. Fiscal MTD theo FiscalPeriodKey

Giả sử mỗi ngày trong Date có FiscalPeriodKey và khóa này chỉ đại diện một kỳ trong toàn bộ lịch:

~~~dax
Net Sales Fiscal MTD =
VAR AsOfDate =
    MAX('Date'[Date])
VAR CurrentPeriod =
    SELECTEDVALUE('Date'[FiscalPeriodKey])
RETURN
    IF(
        ISBLANK(AsOfDate) || ISBLANK(CurrentPeriod),
        BLANK(),
        CALCULATE(
            [Net Sales],
            FILTER(
                ALL('Date'),
                'Date'[FiscalPeriodKey] = CurrentPeriod
                    && 'Date'[Date] <= AsOfDate
            )
        )
    )
~~~

Measure lấy ngày cuối cùng trong ngữ cảnh hiện tại, xác định kỳ tài chính tương ứng, bỏ các bộ lọc ngày hiện tại rồi áp dụng lại toàn bộ ngày từ đầu kỳ đến AsOfDate.

### 8.2. Fiscal QTD theo FiscalQuarterKey

~~~dax
Net Sales Fiscal QTD =
VAR AsOfDate =
    MAX('Date'[Date])
VAR CurrentQuarter =
    SELECTEDVALUE('Date'[FiscalQuarterKey])
RETURN
    IF(
        ISBLANK(AsOfDate) || ISBLANK(CurrentQuarter),
        BLANK(),
        CALCULATE(
            [Net Sales],
            FILTER(
                ALL('Date'),
                'Date'[FiscalQuarterKey] = CurrentQuarter
                    && 'Date'[Date] <= AsOfDate
            )
        )
    )
~~~

Measure dùng FiscalQuarterKey để lấy ngày từ đầu quý tài chính đến ngày đang xem. Điều này hỗ trợ quý theo lịch 4-4-5 nếu khóa kỳ được gán đúng cho từng ngày.

### 8.3. Fiscal YTD theo FiscalYearKey

~~~dax
Net Sales Fiscal YTD (Custom) =
VAR AsOfDate =
    MAX('Date'[Date])
VAR CurrentFiscalYear =
    SELECTEDVALUE('Date'[FiscalYearKey])
RETURN
    IF(
        ISBLANK(AsOfDate) || ISBLANK(CurrentFiscalYear),
        BLANK(),
        CALCULATE(
            [Net Sales],
            FILTER(
                ALL('Date'),
                'Date'[FiscalYearKey] = CurrentFiscalYear
                    && 'Date'[Date] <= AsOfDate
            )
        )
    )
~~~

Các công thức custom này giữ bộ lọc trên các dimension khác như Product, Store hoặc Channel; chỉ gỡ và tái áp dụng bộ lọc trên bảng Date.

### 8.4. Vì sao có thể trả BLANK ở Grand Total?

Các measure trên dùng SELECTEDVALUE cho khóa kỳ. Nếu Grand Total bao gồm nhiều FiscalPeriodKey, FiscalQuarterKey hoặc FiscalYearKey, SELECTEDVALUE trả BLANK và measure trả BLANK có chủ đích.

Đây thường là lựa chọn hợp lý vì MTD/QTD/YTD là chỉ số lũy kế, không phải số có thể cộng các hàng lại. Nếu doanh nghiệp cần một giá trị ở Grand Total, hãy định nghĩa rõ đó là số lũy kế đến ngày nào hoặc tạo measure tổng riêng. Không cộng MTD của nhiều tháng để gọi là YTD.

Với lựa chọn ngày không liên tục, AsOfDate là ngày lớn nhất trong filter context; công thức custom cộng toàn bộ ngày trong kỳ đến ngày đó. Nếu nghiệp vụ cần chỉ cộng đúng những ngày được chọn rời rạc, đó là một phép tính khác và phải được mô tả riêng.

## 9. Đọc kết quả trên visual

Trong bộ dữ liệu mẫu chỉ có một năm, Matrix dùng Date[Calendar Month] ở Rows và các measure Net Sales, Net Sales MTD, Net Sales QTD, Net Sales YTD ở Values có thể cho kết quả:

| Tháng | Net Sales tháng | MTD tại cuối tháng | QTD tại cuối tháng | YTD tại cuối tháng |
|---|---:|---:|---:|---:|
| Tháng 1 | 300.000 | 300.000 | 300.000 | 300.000 |
| Tháng 2 | 300.000 | 300.000 | 600.000 | 600.000 |
| Tháng 3 | 400.000 | 400.000 | 1.000.000 | 1.000.000 |
| Tháng 4 | 350.000 | 350.000 | 350.000 | 1.350.000 |
| Tháng 5 | 300.000 | 300.000 | 650.000 | 1.650.000 |
| Tháng 6 | 200.000 | 200.000 | 850.000 | 1.850.000 |

Tại cấp tháng, MTD ở ngày cuối tháng thường bằng doanh thu tháng. QTD và YTD tiếp tục cộng dồn trong quý/năm tương ứng.

Lưu ý:

- QTD đặt lại ở tháng 4 vì bắt đầu quý 2.
- YTD không đặt lại ở tháng 4; chỉ đặt lại vào đầu năm dương lịch.
- Grand Total của một measure lũy kế được tính lại trong ngữ cảnh tổng, không nhất thiết bằng tổng các giá trị MTD/QTD/YTD đang hiển thị theo từng hàng.
- Nếu cần biểu đồ tiến độ theo ngày, dùng Date[Date] trên trục để quan sát đường lũy kế tăng trong từng kỳ.

## 10. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| MTD/QTD/YTD trả BLANK hoặc sai | Thiếu Date table, quan hệ ngày không active hoặc cột Date sai kiểu | Kiểm tra Date dimension, quan hệ và kiểu Date |
| Lũy kế không đặt lại đầu tháng/quý/năm | Dùng running total toàn lịch sử thay cho MTD/QTD/YTD | Dùng TOTALMTD, TOTALQTD hoặc TOTALYTD đúng mục đích |
| FYTD bắt đầu tháng 1 | Chưa truyền year_end_date hoặc lịch tài chính cấu hình sai | Xác nhận ngày kết thúc năm tài chính |
| Quý kinh doanh khác quý lịch | Dùng TOTALQTD trên lịch dương lịch | Dùng FiscalQuarterKey và công thức custom |
| Tháng hiển thị sai thứ tự | Tên tháng được sắp xếp alphabet | Sort Month label by Month Number |
| YTD thiếu các ngày không phát sinh giao dịch | Dùng cột ngày từ Sales làm trục | Dùng Date dimension liên tục |
| Tổng cộng không bằng tổng các hàng lũy kế | Lũy kế không phải chỉ số cộng được qua các kỳ | Xác định ý nghĩa Grand Total và tạo measure riêng nếu cần |
| FYTD nhầm năm kết thúc với năm bắt đầu | Quy ước đặt tên FY không thống nhất | Ghi rõ FY2027 bắt đầu/kết thúc ngày nào |
| Custom MTD/QTD trả BLANK ở tổng | Có nhiều khóa kỳ trong context, SELECTEDVALUE không có một khóa | Thiết kế tổng riêng hoặc dùng measure lũy kế theo ngày cuối được quy định |

## 11. Quy trình xây dựng và kiểm tra

1. Xác nhận doanh nghiệp dùng năm dương lịch, năm tài chính hay lịch 4-4-5.
2. Xác định ngày bắt đầu/kết thúc năm, quý và kỳ tài chính với chủ sở hữu báo cáo.
3. Tạo Date dimension liên tục, không trùng ngày và bao phủ toàn bộ dữ liệu.
4. Bổ sung Calendar Year/Quarter/Month hoặc Fiscal Year/Quarter/Period keys.
5. Tạo quan hệ Date (1) → Sales (*) active, Single direction.
6. Viết measure Net Sales cơ sở và đối soát với nguồn.
7. Tạo MTD, QTD, YTD hoặc FYTD theo lịch đã thống nhất.
8. Kiểm tra ngày đầu kỳ, giữa kỳ, ngày cuối kỳ và ngày đầu kỳ tiếp theo.
9. Kiểm tra kết quả theo ngày, tháng, quý, năm và Grand Total.
10. Ghi lại quy tắc lịch, quy ước FY và thời điểm chốt số liệu trong tài liệu bàn giao.

## 12. Bài thực hành: báo cáo lũy kế theo lịch kinh doanh

Một báo cáo bán hàng có doanh thu thuần theo ngày:

| Ngày | Doanh thu |
|---|---:|
| 10/01/2026 | 100.000 |
| 20/01/2026 | 150.000 |
| 31/01/2026 | 50.000 |
| 05/02/2026 | 200.000 |
| 28/02/2026 | 100.000 |
| 10/03/2026 | 250.000 |
| 31/03/2026 | 150.000 |
| 05/04/2026 | 200.000 |
| 15/04/2026 | 100.000 |
| 30/04/2026 | 50.000 |
| 12/05/2026 | 300.000 |
| 20/06/2026 | 200.000 |
| 02/07/2026 | 250.000 |
| 15/07/2026 | 150.000 |
| 31/07/2026 | 100.000 |
| 05/08/2026 | 200.000 |
| 15/08/2026 | 100.000 |

Quy ước:

- Năm dương lịch từ 01/01 đến 31/12.
- Quý dương lịch gồm ba tháng liên tiếp, bắt đầu tháng 1, 4, 7 và 10.
- Năm tài chính bắt đầu 01/07, kết thúc 30/06 năm sau.
- Doanh thu đã là số thuần, đơn vị VND.

**Yêu cầu:**

1. Thiết kế Date dimension có Calendar Year, Calendar Month, Calendar Quarter và FiscalYearKey.
2. Tạo quan hệ Date[Date] với Sales[OrderDate].
3. Viết measure Net Sales, Net Sales MTD, Net Sales QTD và Net Sales YTD.
4. Viết measure FYTD cho năm tài chính kết thúc ngày 30/06.
5. Tính MTD, QTD, YTD tại ngày 15/04/2026.
6. Tính QTD và YTD tại ngày 12/05/2026.
7. Tính YTD và FYTD tại ngày 15/07/2026.
8. Giải thích vì sao Grand Total của các measure lũy kế không được tính bằng cách cộng các hàng tháng.

### Gợi ý tự đối chiếu

- Tháng 4 có tổng 350.000 VND; tại 15/04, MTD = **300.000 VND**.
- Quý 2 tại 15/04 bắt đầu từ 01/04; QTD = **300.000 VND**.
- YTD tại 15/04 = 300.000 + 300.000 + 400.000 + 300.000 = **1.300.000 VND**.
- QTD tại 12/05 = 350.000 + 300.000 = **650.000 VND**.
- YTD tại 12/05 = **1.650.000 VND**.
- YTD tại 15/07 = 1.850.000 + 400.000 = **2.250.000 VND**.
- FYTD tại 15/07, với FY bắt đầu 01/07 = **400.000 VND**.
- FY2027 là năm tài chính 01/07/2026–30/06/2027 theo quy ước năm kết thúc.

## 13. Checklist trước khi phát hành

### Lịch và mô hình

- [ ] Đã xác nhận năm dương lịch, năm tài chính hoặc lịch kinh doanh tùy chỉnh.
- [ ] Date dimension có ngày duy nhất, liên tục, không BLANK.
- [ ] Date dimension bao phủ toàn bộ phạm vi dữ liệu.
- [ ] Date table được đánh dấu và dùng trong slicer/visual.
- [ ] Quan hệ Date (1) → Sales (*) active, Single direction.
- [ ] Cột ngày trong fact cùng kiểu Date và không chứa phần giờ ngoài dự kiến.

### Công thức

- [ ] Measure Net Sales cơ sở đã được đối soát.
- [ ] MTD bắt đầu lại đầu mỗi tháng.
- [ ] QTD bắt đầu lại đầu mỗi quý.
- [ ] YTD bắt đầu lại đầu năm dương lịch.
- [ ] FYTD dùng đúng ngày kết thúc năm tài chính.
- [ ] Lịch 4-4-5 dùng FiscalPeriodKey/FiscalQuarterKey/FiscalYearKey đã được xác nhận.

### Kiểm tra kết quả

- [ ] Đã thử ngày đầu kỳ, giữa kỳ, cuối kỳ và ngày đầu kỳ kế tiếp.
- [ ] Đã kiểm tra ở cấp ngày, tháng, quý, năm và Grand Total.
- [ ] Không cộng các giá trị lũy kế qua nhiều kỳ như thể chúng là số phát sinh độc lập.
- [ ] Đã đối soát với nguồn và ghi rõ quy tắc FY.
- [ ] Đã kiểm tra hành vi khi người dùng chọn ngày không liên tục.

## Ghi nhớ

**MTD, QTD và YTD cộng số liệu từ đầu kỳ đến ngày đang xem; chúng đặt lại khi sang kỳ mới.** TOTALMTD, TOTALQTD và TOTALYTD là cách viết ngắn cho các mẫu time intelligence phổ biến trên Date dimension chuẩn. Với năm tài chính khác năm dương lịch, cấu hình year_end_date đúng quy ước; với lịch 4-4-5 hoặc kỳ tùy chỉnh, dùng khóa kỳ được quản trị trong Date dimension và công thức custom. Luôn kiểm tra ngày biên, Grand Total và tổng số liệu với nguồn trước khi phát hành báo cáo BUSINESS_INTELLIGENCE.
