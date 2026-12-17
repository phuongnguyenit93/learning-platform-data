# Tính doanh thu 12 tháng gần nhất bằng DATESINPERIOD

Ban điều hành muốn theo dõi doanh thu 12 tháng gần nhất để nhận biết xu hướng kinh doanh mà không bị giới hạn bởi ranh giới năm dương lịch. Khi đang xem tháng 3, báo cáo cần tính doanh thu từ khoảng thời gian 12 tháng lùi về trước ngày kết thúc tháng 3; sang tháng 4, cửa sổ tính toán dịch chuyển theo. Chỉ cộng doanh thu của năm hiện tại hoặc dùng bộ lọc 12 tháng cố định sẽ không đáp ứng yêu cầu này.

Trong chương **Phân tích thời gian với DAX** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn xây measure doanh thu trượt 12 tháng bằng **DATESINPERIOD**. Người học sẽ chuẩn bị Date table, tạo measure doanh thu nền, xác định ngày neo, truyền khoảng ngày vào CALCULATE và đọc kết quả theo tháng, ngày, chi nhánh hoặc bộ lọc khác. Bài học cũng phân biệt cửa sổ 12 tháng với năm dương lịch, xử lý tháng hiện tại chưa hoàn tất và kiểm tra trường hợp ngày neo vượt quá ngày dữ liệu mới nhất.

> **Nguyên tắc:** DATESINPERIOD tạo tập ngày cho một khoảng thời gian kết thúc tại ngày neo. Ngày neo lấy từ filter context quyết định cửa sổ dịch chuyển như thế nào; vì vậy phải xác định rõ báo cáo đang tính đến ngày được chọn, ngày cuối tháng hay ngày giao dịch mới nhất.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích ý nghĩa của doanh thu trượt 12 tháng và phân biệt với doanh thu năm hiện tại.
2. Chuẩn bị Date table có ngày liên tục, duy nhất và được đánh dấu đúng trong Power BI.
3. Tạo quan hệ giữa Date table và bảng giao dịch theo cột ngày không chứa giờ.
4. Viết measure doanh thu nền và measure doanh thu 12 tháng gần nhất bằng DATESINPERIOD.
5. Xác định ngày neo từ filter context và hiểu hành vi ở cấp ngày, tháng và Grand Total.
6. Phân biệt cửa sổ kết thúc tại ngày đang chọn với cửa sổ kết thúc tại ngày giao dịch mới nhất.
7. Xử lý tháng hiện tại chưa hoàn tất và các kỳ tương lai trong Date table.
8. Đọc kết quả trên biểu đồ xu hướng và đối soát với dữ liệu theo tháng.
9. Nhận biết giới hạn của DATESINPERIOD khi sử dụng lịch tài chính không theo tháng dương lịch.

## 2. Doanh thu 12 tháng gần nhất là gì?

Doanh thu 12 tháng gần nhất (Rolling 12 Months, viết tắt R12M hoặc TTM trong một số báo cáo) là tổng doanh thu trong một cửa sổ thời gian kéo dài 12 tháng, kết thúc tại một ngày neo được xác định.

Ví dụ:

- Nếu ngày neo là 31/12/2025, cửa sổ tính toán lùi 12 tháng từ ngày đó.
- Khi ngày neo chuyển sang 31/01/2026, cửa sổ cũng dịch chuyển theo một tháng.
- Khi ngày neo là 15/02/2026, cửa sổ kết thúc tại ngày 15/02/2026, không tự động chuyển thành cả tháng 2.

R12M hữu ích khi:

- So sánh xu hướng kinh doanh qua các tháng mà không bị ngắt ở ngày đầu năm.
- Theo dõi doanh thu tích lũy trong một cửa sổ gần đây.
- Giảm ảnh hưởng của mùa vụ ngắn hạn khi đánh giá xu hướng.
- Theo dõi hiệu quả của chi nhánh, sản phẩm hoặc kênh bán trong cùng một khoảng thời gian trượt.

### 2.1. Phân biệt R12M với doanh thu năm hiện tại

| Chỉ số | Phạm vi ví dụ khi xem tháng 3/2026 |
|---|---|
| Doanh thu tháng 3/2026 | Chỉ ngày thuộc tháng 3/2026 |
| Year-to-Date (YTD) | Từ 01/01/2026 đến ngày neo trong tháng 3 |
| Rolling 12 Months | Từ khoảng ngày tương ứng 12 tháng trước đến ngày neo trong tháng 3 |
| Doanh thu năm 2025 | Từ 01/01/2025 đến 31/12/2025 |

R12M không đồng nghĩa với tổng doanh thu của năm hiện tại hoặc năm trước. Cửa sổ của nó có thể đi qua hai năm dương lịch.

### 2.2. Ví dụ về cửa sổ trượt

| Ngày neo | Cách hiểu |
|---|---|
| 31/12/2025 | Cửa sổ 12 tháng kết thúc vào cuối tháng 12/2025 |
| 31/01/2026 | Cửa sổ dịch chuyển tới cuối tháng 1/2026 |
| 28/02/2026 | Cửa sổ kết thúc vào ngày 28/02/2026 |
| 15/03/2026 | Cửa sổ kết thúc vào ngày 15/03/2026 |

Ngày neo có thể là ngày cuối tháng trên một Matrix theo tháng, hoặc ngày cụ thể trên biểu đồ theo ngày. Cùng một measure sẽ cho cửa sổ khác nhau theo ngữ cảnh đó.

## 3. Chuẩn bị mô hình dữ liệu thời gian

Các hàm Time Intelligence cổ điển như DATESINPERIOD cần một Date table được thiết kế đúng. Nếu dùng ngày giao dịch trực tiếp từ FactSales làm trục thời gian, ngày thiếu giao dịch có thể không xuất hiện và các phép tính theo lịch sẽ khó kiểm soát.

### 3.1. Cấu trúc bảng FactSales

Giả sử bảng FactSales có một dòng cho mỗi dòng giao dịch:

| SalesLineKey | OrderDate | BranchKey | NetSalesVND | OrderStatus |
|---|---|---|---:|---|
| L001 | 05/01/2025 | B01 | 100.000.000 | COMPLETED |
| L002 | 12/02/2025 | B01 | 110.000.000 | COMPLETED |
| L003 | 18/03/2025 | B02 | 120.000.000 | COMPLETED |

OrderDate trong ví dụ là kiểu Date, không chứa phần thời gian. Nếu nguồn có kiểu DateTime, nên tạo cột ngày chỉ chứa phần Date trong Power Query để nối với Date table.

### 3.2. Tạo Date table bằng CALENDAR

Có thể tạo calculated table trong Power BI bằng DAX:

~~~dax
DimDate =
VAR MinFactDate =
    MINX (
        ALL ( FactSales ),
        FactSales[OrderDate]
    )
VAR MaxFactDate =
    MAXX (
        ALL ( FactSales ),
        FactSales[OrderDate]
    )
VAR CalendarStartDate =
    DATE (
        YEAR ( EDATE ( MinFactDate, -12 ) ),
        1,
        1
    )
VAR CalendarEndDate =
    DATE (
        YEAR ( MaxFactDate ),
        12,
        31
    )
RETURN
    CALENDAR (
        CalendarStartDate,
        CalendarEndDate
    )
~~~

Cách này mở rộng lịch đến đầu năm của ngày nằm trước ngày giao dịch sớm nhất 12 tháng và cuối năm của ngày giao dịch muộn nhất. Nhờ vậy, cửa sổ đầu tiên vẫn có đủ ngày lịch sử để tính. Trong mô hình thật, Date table cần bao phủ mọi bảng fact có phân tích thời gian, đủ ít nhất 12 tháng lịch sử trước ngày bắt đầu báo cáo và bao phủ các ngày dự kiến cần xem. Nếu có FactBudget, FactTarget hoặc FactReturns với phạm vi ngày rộng hơn FactSales, hãy dùng phạm vi chung của các nguồn đó.

Nếu hệ thống có lịch tài chính hoặc cần kiểm soát ngày bắt đầu/kết thúc, có thể tạo Date table trong Power Query hoặc bằng CALENDAR với ngày bắt đầu và kết thúc do quản trị mô hình quy định.

### 3.3. Thêm cột năm và tháng

Trong DimDate, tạo các calculated column:

~~~dax
Year =
YEAR ( DimDate[Date] )
~~~

~~~dax
Month Number =
MONTH ( DimDate[Date] )
~~~

~~~dax
Month Name =
FORMAT ( DimDate[Date], "MMM" )
~~~

~~~dax
Year Month =
FORMAT ( DimDate[Date], "yyyy-MM" )
~~~

~~~dax
Year Month Sort =
YEAR ( DimDate[Date] ) * 100
    + MONTH ( DimDate[Date] )
~~~

Trong Model view:

1. Chọn cột Month Name và dùng Sort by column = Month Number.
2. Chọn cột Year Month và dùng Sort by column = Year Month Sort.
3. Đặt Date là kiểu dữ liệu Date.
4. Kiểm tra Date không có giá trị trùng hoặc bị thiếu ngày trong khoảng lịch.

### 3.4. Đánh dấu Date table

Trong Power BI Desktop:

1. Chọn bảng DimDate.
2. Mở Table tools.
3. Chọn Mark as date table.
4. Chọn cột DimDate[Date].
5. Xác nhận cột ngày có giá trị duy nhất, không null và liên tục theo lịch.

Đánh dấu Date table giúp Power BI nhận biết bảng lịch dùng cho các phép tính thời gian cổ điển. Không dùng cột Year Month hoặc Month Name thay cho cột Date trong DATESINPERIOD.

### 3.5. Tạo quan hệ ngày

Tạo quan hệ:

| Phía một | Phía nhiều | Cardinality | Hướng lọc |
|---|---|---|---|
| DimDate[Date] | FactSales[OrderDate] | One-to-many (1:*) | Single |

Quan hệ phải active cho ngày giao dịch đang được phân tích. Nếu FactSales có nhiều cột ngày như OrderDate, ShipDate và InvoiceDate, có thể cần quan hệ inactive cho các ngày phụ và dùng USERELATIONSHIP trong measure riêng.

~~~mermaid
flowchart LR
    Date["DimDate<br/>một dòng / ngày"] -->|"1 : *"| Sales["FactSales<br/>một dòng / dòng giao dịch"]
~~~

## 4. Tạo measure doanh thu nền

Trước khi tính cửa sổ thời gian, tạo measure doanh thu cơ bản:

~~~dax
Sales Revenue =
CALCULATE (
    SUM ( FactSales[NetSalesVND] ),
    FactSales[OrderStatus] = "COMPLETED"
)
~~~

Measure này chỉ cộng doanh thu giao dịch hoàn tất. Bộ lọc từ DimDate, DimBranch, DimProduct và các dimension khác vẫn được áp dụng qua quan hệ mô hình.

Nếu doanh nghiệp định nghĩa doanh thu theo cách khác, ví dụ doanh thu thuần sau hoàn trả, cần thay measure nền bằng KPI đã được chuẩn hóa. DATESINPERIOD chỉ xác định khoảng ngày; nó không định nghĩa doanh thu nghiệp vụ.

### 4.1. Kiểm tra measure nền

Đặt DimDate[Year Month] và Sales Revenue vào Table. Kiểm tra:

- Tháng có giao dịch trả về tổng đúng với nguồn.
- Tháng không có giao dịch có hành vi BLANK hoặc 0 đúng theo quy ước báo cáo.
- Chọn một chi nhánh hoặc sản phẩm làm thay đổi doanh thu đúng.
- Tổng các tháng khớp với tổng FactSales trong cùng phạm vi ngày.

Nếu measure nền sai, measure Rolling 12M cũng sai dù công thức DATESINPERIOD được viết đúng.

## 5. Dùng DATESINPERIOD để lấy cửa sổ 12 tháng

DATESINPERIOD trả về một bảng ngày trong khoảng thời gian được xác định bởi ngày neo, số khoảng và đơn vị thời gian. Bảng ngày này được truyền vào CALCULATE để tính lại measure doanh thu trong cửa sổ đó.

### 5.1. Cú pháp

~~~dax
DATESINPERIOD (
    <dates>,
    <start_date>,
    <number_of_intervals>,
    <interval>
)
~~~

| Tham số | Ý nghĩa |
|---|---|
| dates | Cột ngày của Date table, ví dụ DimDate[Date]. |
| start_date | Ngày neo dùng làm điểm kết thúc hoặc bắt đầu của cửa sổ. |
| number_of_intervals | Số khoảng thời gian; số âm đi lùi về quá khứ. |
| interval | DAY, MONTH, QUARTER hoặc YEAR. |

Trong bài này:

- Cột ngày là DimDate[Date].
- Ngày neo là ngày lớn nhất trong filter context hiện tại.
- Số khoảng là -12.
- Đơn vị là MONTH.

### 5.2. Measure Rolling 12 Months

~~~dax
Sales Revenue - Rolling 12M =
VAR AnchorDate =
    MAX ( DimDate[Date] )
VAR RollingDates =
    CALCULATETABLE (
        DATESINPERIOD (
            DimDate[Date],
            AnchorDate,
            -12,
            MONTH
        ),
        REMOVEFILTERS ( DimDate )
    )
RETURN
    IF (
        ISBLANK ( AnchorDate ),
        BLANK (),
        CALCULATE (
            [Sales Revenue],
            RollingDates
        )
    )
~~~

Đây là mẫu measure chính của bài học.

RollingDates được tạo trong CALCULATETABLE có REMOVEFILTERS(DimDate) để tập ngày có thể lùi ra ngoài tháng hoặc năm đang hiển thị. Ngày neo đã được lưu trước khi bỏ bộ lọc; khi bảng ngày được áp dụng vào CALCULATE, các bộ lọc chi nhánh, sản phẩm và kênh vẫn được giữ.

Giải thích:

1. AnchorDate lấy ngày lớn nhất trong Date table ở filter context hiện tại.
2. DATESINPERIOD tạo tập ngày lùi 12 tháng từ ngày neo.
3. CALCULATE tính lại Sales Revenue trong tập ngày do RollingDates trả về.
4. Các bộ lọc khác như chi nhánh, sản phẩm và kênh bán tiếp tục ảnh hưởng đến measure nếu không bị thay đổi.
5. Nếu không có ngày neo, measure trả BLANK.

Số âm -12 có nghĩa là đi lùi 12 tháng. Nếu dùng 12 dương, khoảng thời gian sẽ đi về phía trước kể từ ngày neo.

### 5.3. Vì sao dùng MAX(DimDate[Date])?

MAX lấy ngày cuối cùng trong ngữ cảnh đang xem:

- Trên visual theo ngày, đó là ngày của dòng hiện tại.
- Trên visual theo tháng, đó thường là ngày cuối cùng của tháng trong Date table.
- Khi chọn một khoảng ngày trên slicer, đó là ngày lớn nhất trong khoảng được chọn.
- Ở Grand Total, đó là ngày lớn nhất trong phạm vi ngày còn lại sau các bộ lọc.

Do đó, cùng một measure có thể tính R12M ở từng tháng trên biểu đồ. Mỗi tháng có một ngày neo riêng, làm cửa sổ 12 tháng dịch chuyển theo.

### 5.4. Cửa sổ thời gian là khoảng kết thúc tại ngày neo

DATESINPERIOD với -12 MONTH trả tập ngày kéo lùi 12 tháng từ ngày neo theo lịch. Ngày neo nằm ở phía cuối của khoảng khi đi lùi về quá khứ. Ngày đầu cụ thể phụ thuộc vào phép dịch chuyển lịch theo tháng và ngày neo, ví dụ các tháng có độ dài khác nhau hoặc ngày cuối tháng.

Vì vậy, cần dùng đúng cột Date liên tục và kiểm thử ngày neo ở cuối tháng, ngày 29/02 và những tháng có 28, 30 hoặc 31 ngày. Không tự giả định mọi cửa sổ luôn có đúng 365 ngày; đây là khoảng 12 tháng theo lịch, không phải phép trừ cố định 365 ngày.

## 6. Ví dụ tính tay và đối soát

Giả sử doanh thu tháng của doanh nghiệp trong năm 2025 như sau:

| Tháng | Doanh thu |
|---|---:|
| 01/2025 | 100.000.000 |
| 02/2025 | 110.000.000 |
| 03/2025 | 120.000.000 |
| 04/2025 | 130.000.000 |
| 05/2025 | 140.000.000 |
| 06/2025 | 150.000.000 |
| 07/2025 | 160.000.000 |
| 08/2025 | 170.000.000 |
| 09/2025 | 180.000.000 |
| 10/2025 | 190.000.000 |
| 11/2025 | 200.000.000 |
| 12/2025 | 210.000.000 |

Giả định trong khoảng cửa sổ đang xét không có giao dịch ở các ngày cuối năm 2024. Doanh thu được ghi nhận theo ngày giao dịch và bảng tháng chỉ là số liệu tổng hợp để đối chiếu.

### 6.1. Ngày neo 30/11/2025

Khi ngày neo là 30/11/2025, cửa sổ Rolling 12M lùi 12 tháng kết thúc tại ngày này. Trong dữ liệu ví dụ, doanh thu phát sinh từ tháng 01 đến hết tháng 11/2025:

~~~text
100 + 110 + 120 + 130 + 140 + 150
+ 160 + 170 + 180 + 190 + 200
= 1.650 triệu VND
~~~

Doanh thu Rolling 12M là **1.650.000.000 VND**.

### 6.2. Ngày neo 31/12/2025

Khi ngày neo là 31/12/2025, cửa sổ dịch chuyển tới cuối tháng 12/2025. Với dữ liệu mẫu:

~~~text
1.650 + 210 = 1.860 triệu VND
~~~

Doanh thu Rolling 12M là **1.860.000.000 VND**.

### 6.3. Kiểm tra kết quả

| Ngày neo | Rolling 12M theo dữ liệu mẫu |
|---|---:|
| 30/11/2025 | 1.650.000.000 |
| 31/12/2025 | 1.860.000.000 |

Kết quả tăng 210.000.000 VND vì cửa sổ ở tháng 12 bao gồm doanh thu tháng 12/2025. Trong dữ liệu thực, một phần doanh thu của kỳ cũ có thể rời cửa sổ khi cửa sổ dịch chuyển; cần đối chiếu cả phần được thêm vào và phần bị loại ra.

## 7. Ngày neo theo filter context

Ngày neo là một quyết định quan trọng của measure. MAX(DimDate[Date]) phù hợp khi người dùng muốn tính đến ngày cuối cùng của phạm vi đang xem. Nhưng không phải báo cáo nào cũng muốn lấy ngày neo theo cách này.

### 7.1. Ngày neo theo ngày đang chọn

Measure ở mục 5 dùng:

~~~dax
VAR AnchorDate =
    MAX ( DimDate[Date] )
~~~

Đây là lựa chọn phù hợp cho:

- Biểu đồ Rolling 12M theo tháng.
- Phân tích theo ngày.
- Báo cáo mà người dùng chọn một khoảng ngày và muốn tính đến cuối khoảng đó.

### 7.2. Ngày neo theo ngày giao dịch mới nhất

Nếu Date table kéo dài tới cuối năm hoặc xa hơn ngày dữ liệu mới nhất, một Card không có bộ lọc ngày có thể lấy MAX(DimDate[Date]) là ngày trong tương lai. Khi đó cửa sổ Rolling 12M bị neo sai về tương lai.

Có thể tạo measure riêng để neo tại ngày giao dịch mới nhất, bỏ bộ lọc Date table nhưng vẫn giữ các bộ lọc dimension khác:

~~~dax
Last Sales Date =
CALCULATE (
    MAX ( FactSales[OrderDate] ),
    REMOVEFILTERS ( DimDate )
)
~~~

Measure Rolling 12M mới nhất:

~~~dax
Sales Revenue - Rolling 12M Latest =
VAR AnchorDate =
    [Last Sales Date]
VAR RollingDates =
    CALCULATETABLE (
        DATESINPERIOD (
            DimDate[Date],
            AnchorDate,
            -12,
            MONTH
        ),
        REMOVEFILTERS ( DimDate )
    )
RETURN
    IF (
        ISBLANK ( AnchorDate ),
        BLANK (),
        CALCULATE (
            [Sales Revenue],
            REMOVEFILTERS ( DimDate ),
            RollingDates
        )
    )
~~~

Measure này được thiết kế cho KPI mới nhất trên Card: nó chủ động bỏ lựa chọn Date hiện tại và tính đến ngày giao dịch mới nhất trong phạm vi các dimension còn lại. Vì vậy, nếu người dùng chọn một tháng lịch sử trên slicer, measure vẫn có thể hiển thị R12M mới nhất thay vì R12M của tháng đã chọn. Hãy đặt tên rõ và chỉ dùng khi đúng yêu cầu.

### 7.3. Ngày neo bị giới hạn bởi lựa chọn ngày và dữ liệu mới nhất

Một báo cáo khác muốn tôn trọng ngày người dùng chọn nhưng không tính vượt ngày dữ liệu mới nhất. Có thể dùng:

~~~dax
Sales Revenue - Rolling 12M (Capped) =
VAR ContextEndDate =
    MAX ( DimDate[Date] )
VAR ContextStartDate =
    MIN ( DimDate[Date] )
VAR LastSalesDate =
    CALCULATE (
        MAX ( FactSales[OrderDate] ),
        REMOVEFILTERS ( DimDate )
    )
VAR AnchorDate =
    MIN ( ContextEndDate, LastSalesDate )
VAR RollingDates =
    CALCULATETABLE (
        DATESINPERIOD (
            DimDate[Date],
            AnchorDate,
            -12,
            MONTH
        ),
        REMOVEFILTERS ( DimDate )
    )
RETURN
    IF (
        ISBLANK ( ContextEndDate )
            || ISBLANK ( LastSalesDate )
            || ContextStartDate > LastSalesDate,
        BLANK (),
        CALCULATE (
            [Sales Revenue],
            RollingDates
        )
    )
~~~

Measure này:

- Giữ ngày kết thúc của ngữ cảnh nếu ngày đó không vượt ngày giao dịch mới nhất.
- Dùng ngày giao dịch mới nhất nếu ngữ cảnh đang kết thúc sau ngày dữ liệu.
- Trả BLANK cho một kỳ nằm hoàn toàn sau ngày giao dịch mới nhất.

LastSalesDate ở đây vẫn chịu các bộ lọc không phải ngày, ví dụ chi nhánh hoặc sản phẩm. Vì vậy, ngày giao dịch mới nhất có thể khác nhau theo từng chi nhánh/sản phẩm. Nếu doanh nghiệp cần một ngày chốt dữ liệu chung toàn công ty, phải xác định rõ phạm vi bỏ lọc trong measure ngày chốt.

## 8. Tháng hiện tại chưa hoàn tất và các kỳ tương lai

Một Date table chuẩn thường chứa toàn bộ ngày trong năm, kể cả ngày chưa phát sinh giao dịch. Điều này giúp biểu đồ có trục liên tục nhưng cũng tạo ra câu hỏi: báo cáo đang tính đến cuối tháng hay đến ngày dữ liệu mới nhất?

### 8.1. Rolling 12M kết thúc tại ngày được chọn

Measure cơ bản dùng MAX(DimDate[Date]). Nếu người dùng chọn ngày 15/03/2026 trên slicer ngày, ngày neo là 15/03/2026. Cửa sổ 12 tháng kết thúc tại ngày 15/03/2026.

### 8.2. Rolling 12M theo tháng

Nếu visual dùng DimDate[Year Month] làm trục và mỗi hàng đại diện một tháng đầy đủ, MAX(DimDate[Date]) thường là ngày cuối tháng. Với tháng hiện tại chưa kết thúc, measure có thể neo ở ngày cuối tháng trên lịch dù dữ liệu chỉ mới được nạp đến giữa tháng.

Doanh thu tương lai chưa có giao dịch không được cộng vào tổng, nhưng ngày neo vẫn là cuối tháng. Nếu cần tính chính xác đến ngày cuối cùng đã có dữ liệu, dùng measure capped hoặc latest phù hợp với yêu cầu báo cáo.

### 8.3. Chỉ hiển thị các tháng không vượt ngày dữ liệu mới nhất

Để ẩn các tháng tương lai trên biểu đồ, có thể dùng cờ hiển thị:

~~~dax
Show Month With Data =
VAR ContextStartDate =
    MIN ( DimDate[Date] )
VAR LastSalesDate =
    CALCULATE (
        MAX ( FactSales[OrderDate] ),
        REMOVEFILTERS ( DimDate )
    )
RETURN
    IF (
        NOT ISBLANK ( LastSalesDate )
            && ContextStartDate <= LastSalesDate,
        1,
        0
    )
~~~

Đặt measure vào visual-level filter và lọc bằng 1. Cờ này giữ tháng chứa ngày dữ liệu cuối cùng và ẩn những tháng bắt đầu sau ngày đó. Nếu cần chỉ hiển thị tháng đã hoàn tất, phải dùng quy tắc khác, ví dụ chỉ cho phép tháng có ngày kết thúc nhỏ hơn hoặc bằng ngày chốt dữ liệu.

### 8.4. Tháng đang chạy so với 12 tháng hoàn tất

Hai cách diễn giải thường gặp:

- **Rolling 12M as of selected date:** tính đến ngày neo hiện tại, có thể gồm một phần tháng đang chạy.
- **Rolling 12 completed months:** tính đến cuối tháng hoàn tất gần nhất, không gồm phần tháng hiện tại chưa hoàn tất.

Nếu người dùng đang xem một tháng và muốn kết thúc tại cuối tháng trước, có thể tạo ngày neo:

~~~dax
VAR AnchorDate =
    EOMONTH (
        MAX ( DimDate[Date] ),
        -1
    )
~~~

Sau đó truyền AnchorDate vào DATESINPERIOD. Đây là một chính sách khác với measure cơ bản; cần ghi rõ nhãn visual để người đọc biết tháng hiện tại có được bao gồm hay không.

## 9. Đặt measure lên biểu đồ xu hướng

### 9.1. Biểu đồ đường Rolling 12M

Trong Power BI:

1. Thêm Line chart.
2. Trục X: DimDate[Year Month].
3. Values: Sales Revenue - Rolling 12M.
4. Đặt Year Month sort theo Year Month Sort.
5. Thêm slicer chi nhánh hoặc danh mục sản phẩm nếu cần.

Đường biểu diễn sẽ cho thấy tổng doanh thu 12 tháng kết thúc ở từng tháng. Không dùng FactSales[OrderDate] làm trục thay cho Date table.

### 9.2. So sánh doanh thu tháng với Rolling 12M

Có thể thêm measure doanh thu tháng:

~~~dax
Sales Revenue - Month =
[Sales Revenue]
~~~

Khi visual có Year Month trên trục, filter context của từng tháng làm Sales Revenue chỉ tính tháng đó; measure Rolling 12M mở rộng khoảng ngày về 12 tháng. Hai đường biểu diễn trả lời hai câu hỏi khác nhau:

- Doanh thu tháng cho biết mức phát sinh trong riêng tháng đó.
- Rolling 12M cho biết tổng doanh thu trong cửa sổ 12 tháng kết thúc ở tháng đó.

### 9.3. Định dạng và đơn vị

- Định dạng doanh thu theo VND, có dấu phân tách hàng nghìn.
- Dùng đơn vị triệu hoặc tỷ trên trục nếu dữ liệu lớn.
- Đặt tên rõ là Doanh thu 12 tháng gần nhất.
- Ghi ngày chốt hoặc cách chọn ngày neo trong phụ đề nếu người xem cần giải thích.
- Tránh gọi measure là Doanh thu năm nếu cửa sổ có thể đi qua hai năm dương lịch.

## 10. Phân tích theo chi nhánh, sản phẩm và các chiều khác

Vì measure Rolling 12M dựa trên measure doanh thu nền, bộ lọc từ các dimension khác vẫn được áp dụng.

Ví dụ:

- Khi chọn chi nhánh B01, measure chỉ cộng doanh thu B01 trong cửa sổ 12 tháng.
- Khi chọn sản phẩm P01, measure chỉ cộng doanh thu P01 trong cùng cửa sổ.
- Khi chọn kênh Online, measure chỉ cộng các giao dịch Online trong cửa sổ.

Không cần viết một measure Rolling 12M riêng cho từng chi nhánh hoặc sản phẩm nếu mô hình quan hệ đã đúng. Chỉ cần dùng measure chung trong visual có chiều phân tích tương ứng.

Nếu một bảng fact có nhiều cột ngày, ví dụ OrderDate và ShipDate, measure theo ngày giao hàng cần kích hoạt quan hệ tương ứng bằng USERELATIONSHIP:

~~~dax
Sales Shipped - Rolling 12M =
VAR AnchorDate =
    MAX ( DimDate[Date] )
VAR RollingDates =
    DATESINPERIOD (
        DimDate[Date],
        AnchorDate,
        -12,
        MONTH
    )
RETURN
    CALCULATE (
        [Sales Revenue],
        USERELATIONSHIP (
            DimDate[Date],
            FactSales[ShipDate]
        ),
        RollingDates
    )
~~~

Ví dụ này giả định có một quan hệ inactive giữa DimDate[Date] và FactSales[ShipDate]. Measure doanh thu nền vẫn phải phù hợp với định nghĩa doanh thu theo ngày giao hàng.

## 11. So sánh với các mẫu Time Intelligence khác

| Mẫu DAX | Mục đích |
|---|---|
| DATESINPERIOD | Tạo cửa sổ ngày có độ dài xác định, ví dụ 12 tháng lùi từ ngày neo. |
| DATESYTD | Lấy ngày từ đầu năm đến ngày hiện tại trong ngữ cảnh. |
| SAMEPERIODLASTYEAR | Lấy cùng khoảng ngày của năm trước. |
| DATEADD | Dịch chuyển tập ngày theo số khoảng và đơn vị. |
| DATESMTD | Lấy ngày từ đầu tháng đến ngày hiện tại trong ngữ cảnh. |

Không thay DATESINPERIOD bằng DATESYTD nếu mục tiêu là cửa sổ 12 tháng trượt. YTD luôn bắt đầu từ đầu năm theo lịch hoặc năm tài chính được cấu hình; R12M đi lùi 12 tháng từ ngày neo.

## 12. Lịch tài chính và giới hạn của khoảng MONTH

DATESINPERIOD với interval MONTH đi theo tháng lịch. Nếu doanh nghiệp dùng năm tài chính lệch tháng, ví dụ bắt đầu từ tháng 4, cửa sổ 12 tháng vẫn có thể dùng nếu yêu cầu là 12 tháng lịch kết thúc tại ngày neo.

Tuy nhiên, nếu doanh nghiệp dùng lịch 4-4-5 hoặc kỳ tài chính không trùng tháng dương lịch:

- Một kỳ có thể dài 4 hoặc 5 tuần thay vì một tháng lịch.
- Dịch chuyển -12 MONTH không nhất thiết tương đương 12 kỳ tài chính.
- Cần có bảng lịch tài chính với FiscalYear, FiscalPeriod, PeriodIndex và quy tắc liên kết ngày.
- Có thể tạo tập ngày theo PeriodIndex hoặc dùng bảng kỳ tài chính thay vì giả định tháng lịch.

Hãy hỏi rõ “12 tháng” có nghĩa là 12 tháng dương lịch, 12 tháng tài chính hay 12 kỳ kế toán. Không dùng DATESINPERIOD với MONTH để mô phỏng lịch 4-4-5 mà không kiểm tra độ dài kỳ.

## 13. Lỗi thường gặp khi tính Rolling 12M

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng FactSales[OrderDate] thay Date table | Ngày thiếu giao dịch không có trên trục; time intelligence khó kiểm soát. | Dùng Date table liên tục, duy nhất và được đánh dấu. |
| Date table không đủ 12 tháng lịch sử | Cửa sổ bị thiếu ngày ở đầu khoảng. | Mở rộng lịch trước ngày bắt đầu báo cáo ít nhất 12 tháng. |
| Quan hệ ngày inactive hoặc nối sai cột | Bộ lọc thời gian không truyền đúng tới fact. | Kiểm tra quan hệ active hoặc dùng USERELATIONSHIP cho ngày phụ. |
| Dùng 12 dương thay vì -12 | Khoảng thời gian đi về phía trước. | Dùng số âm khi cần lùi về quá khứ. |
| Không xác định ngày neo | Measure thay đổi ngoài dự kiến theo visual. | Dùng MAX(Date) hoặc ngày chốt được nghiệp vụ xác nhận. |
| Date table kéo dài tới tương lai nhưng Card dùng MAX(Date) | Cửa sổ có thể neo vào ngày tương lai. | Dùng ngày giao dịch mới nhất hoặc measure capped phù hợp. |
| Nhầm Rolling 12M với YTD | Phạm vi ngày bị giới hạn từ đầu năm. | Dùng DATESINPERIOD cho cửa sổ trượt 12 tháng. |
| Dùng trục tháng không sắp xếp theo Year Month Sort | Tháng hiển thị sai thứ tự. | Sort Year Month theo khóa YYYYMM. |
| Không xác định tháng hiện tại có được tính một phần | Người dùng hiểu sai mức doanh thu đang chạy. | Ghi rõ ngày neo và chính sách tháng hoàn tất. |
| Cộng doanh thu tháng bằng cách lấy trung bình các tháng | Kết quả không phải tổng doanh thu 12 tháng. | Dùng CALCULATE với tập ngày DATESINPERIOD. |
| Dùng MONTH cho lịch 4-4-5 | Cửa sổ không khớp 12 kỳ tài chính. | Dùng PeriodIndex và lịch tài chính phù hợp. |
| Không kiểm tra ngày cuối tháng hoặc năm nhuận | Biên ngày có thể khác kỳ vọng. | Thử các ngày 28/02, 29/02 và ngày 30/31. |

## 14. Bài thực hành có đáp án

Một doanh nghiệp có doanh thu theo tháng như sau:

| Tháng | Doanh thu |
|---|---:|
| 01/2025 | 100.000.000 |
| 02/2025 | 110.000.000 |
| 03/2025 | 120.000.000 |
| 04/2025 | 130.000.000 |
| 05/2025 | 140.000.000 |
| 06/2025 | 150.000.000 |
| 07/2025 | 160.000.000 |
| 08/2025 | 170.000.000 |
| 09/2025 | 180.000.000 |
| 10/2025 | 190.000.000 |
| 11/2025 | 200.000.000 |
| 12/2025 | 210.000.000 |

Giả định không có giao dịch ở phần ngày còn lại của cửa sổ thuộc năm 2024. Date table có đủ ngày từ 01/01/2024 đến 31/12/2026 và quan hệ active với FactSales[OrderDate].

### Yêu cầu

1. Nêu ba điều kiện quan trọng của Date table dùng cho Time Intelligence cổ điển.
2. Viết measure Sales Revenue.
3. Viết measure Rolling 12M dùng DATESINPERIOD.
4. Nếu ngày neo là 30/11/2025, doanh thu Rolling 12M trong dữ liệu mẫu là bao nhiêu?
5. Nếu ngày neo là 31/12/2025, doanh thu Rolling 12M là bao nhiêu?
6. Nếu Card không lọc ngày nhưng Date table kéo dài đến 31/12/2026, vì sao MAX(DimDate[Date]) có thể không phải ngày dữ liệu mới nhất?
7. Nêu cách neo measure tại ngày giao dịch mới nhất.
8. Giải thích khác biệt giữa Rolling 12M và YTD.

### Đáp án tự đối chiếu

**1. Date table:** Cột Date có ngày duy nhất, không null, liên tục theo lịch; bảng bao phủ đầy đủ khoảng phân tích; bảng được Mark as date table bằng đúng cột Date và có quan hệ phù hợp tới fact.

**2. Measure doanh thu:**

~~~dax
Sales Revenue =
CALCULATE (
    SUM ( FactSales[NetSalesVND] ),
    FactSales[OrderStatus] = "COMPLETED"
)
~~~

**3. Measure Rolling 12M:**

~~~dax
Sales Revenue - Rolling 12M =
VAR AnchorDate =
    MAX ( DimDate[Date] )
VAR RollingDates =
    CALCULATETABLE (
        DATESINPERIOD (
            DimDate[Date],
            AnchorDate,
            -12,
            MONTH
        ),
        REMOVEFILTERS ( DimDate )
    )
RETURN
    IF (
        ISBLANK ( AnchorDate ),
        BLANK (),
        CALCULATE (
            [Sales Revenue],
            RollingDates
        )
    )
~~~

**4. Ngày neo 30/11/2025:** Cộng doanh thu tháng 01 đến tháng 11/2025:

100 + 110 + 120 + 130 + 140 + 150 + 160 + 170 + 180 + 190 + 200 = 1.650 triệu VND.

Kết quả là **1.650.000.000 VND**.

**5. Ngày neo 31/12/2025:** Cộng đủ 12 tháng năm 2025:

1.650 + 210 = 1.860 triệu VND.

Kết quả là **1.860.000.000 VND**.

**6. Ngày lớn nhất của Date table:** Date table có thể chứa các ngày tương lai để tạo trục liên tục; MAX(DimDate[Date]) khi không có bộ lọc ngày sẽ trả ngày cuối lịch, không phải ngày giao dịch mới nhất.

**7. Ngày giao dịch mới nhất:** Dùng CALCULATE(MAX(FactSales[OrderDate]), REMOVEFILTERS(DimDate)) làm ngày neo cho measure latest; cần ghi rõ measure đó bỏ bộ lọc ngày hiện tại.

**8. Rolling 12M và YTD:** Rolling 12M lùi 12 tháng từ ngày neo và có thể đi qua hai năm; YTD bắt đầu từ đầu năm đến ngày neo.

## 15. Checklist trước khi công bố doanh thu 12 tháng gần nhất

- [ ] Date table có cột Date duy nhất, không null và liên tục.
- [ ] Date table bao phủ ít nhất 12 tháng trước ngày đầu báo cáo và đủ tới ngày neo.
- [ ] Date table được đánh dấu bằng đúng cột Date.
- [ ] Quan hệ Date table tới FactSales dùng cột ngày không chứa phần giờ.
- [ ] Measure doanh thu nền đã được đối soát với nguồn.
- [ ] DATESINPERIOD dùng cột Date, ngày neo và -12 MONTH đúng yêu cầu.
- [ ] Đã xác định ngày neo lấy từ ngày chọn, cuối tháng hay ngày giao dịch mới nhất.
- [ ] Đã quyết định có bao gồm tháng hiện tại chưa hoàn tất hay không.
- [ ] Các kỳ tương lai được ẩn hoặc hiển thị theo chính sách báo cáo.
- [ ] Đã kiểm tra ngày cuối tháng, tháng 2 và năm nhuận.
- [ ] Đã kiểm tra kết quả khi lọc chi nhánh, sản phẩm và kênh.
- [ ] Grand Total được hiểu theo ngày neo trong filter context tổng.
- [ ] Không nhầm Rolling 12M với YTD hoặc doanh thu năm dương lịch.
- [ ] Nếu dùng lịch 4-4-5, đã xác định cách tính 12 kỳ tài chính riêng.
- [ ] Kết quả được đối chiếu bằng tổng doanh thu theo ngày/tháng và chủ sở hữu KPI.

**Kết luận:** DATESINPERIOD kết hợp CALCULATE tạo cửa sổ doanh thu trượt 12 tháng kết thúc tại ngày neo. Date table chuẩn và measure doanh thu nền là điều kiện để kết quả đáng tin cậy. Trước khi công bố, cần thống nhất ngày neo, cách xử lý tháng hiện tại và ngày dữ liệu mới nhất; đồng thời kiểm tra cửa sổ tại các biên lịch và dưới những bộ lọc kinh doanh khác nhau.
