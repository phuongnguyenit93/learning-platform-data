# Xử lý năm nhuận, ngày cuối tháng và tháng không phát sinh giao dịch

> **Chương:** Phân tích thời gian với DAX  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao time intelligence cần một Date table liên tục, duy nhất và có relationship đúng với fact.
- Nhận diện năm nhuận, ngày 29/02 và số ngày thực tế của từng năm.
- Đánh giá cách so sánh cùng kỳ năm trước khi ngày hiện tại rơi vào 29/02.
- Dùng `SAMEPERIODLASTYEAR`, `DATEADD`, `DATESYTD`, `DATESMTD` và `DATESINPERIOD` đúng ngữ cảnh.
- Xác định ngày cuối tháng bằng `EOMONTH`, kể cả tháng 2 trong năm thường và năm nhuận.
- Phân biệt chỉ số dạng dòng chảy (flow) với chỉ số dạng số dư tại thời điểm (snapshot).
- Tính doanh thu tháng đầy đủ, lũy kế tháng và số dư cuối tháng mà không nhầm ngày quan sát.
- Hiển thị tháng không có giao dịch bằng Date dimension và measure phù hợp.
- Phân biệt tháng thực sự không có hoạt động với tháng dữ liệu chưa được nạp đầy đủ.
- Kiểm thử kết quả tại ngày 29/02, ngày cuối tháng, tháng 2 và tháng không phát sinh giao dịch.

## 2. Bài toán thời gian trong báo cáo kinh doanh

Báo cáo doanh thu thường cần so sánh tháng này với tháng trước, cùng kỳ năm trước và lũy kế từ đầu năm. Báo cáo tồn kho hoặc số dư lại cần chụp giá trị tại ngày cuối tháng. Hai loại báo cáo này dùng lịch giống nhau nhưng cách tổng hợp khác nhau.

Một số tình huống dễ tạo ra kết quả sai:

- Năm nhuận có ngày 29/02, còn năm liền trước không có ngày tương ứng.
- Tháng có 28, 29, 30 hoặc 31 ngày; không thể mặc định ngày 30 hoặc 31 luôn tồn tại.
- Ngày cuối tháng rơi vào cuối tuần hoặc không có snapshot.
- Một tháng không có dòng FactSales; visual có thể tự ẩn tháng nếu dùng trường từ fact làm trục.
- Dữ liệu tháng chưa được nạp xong; nếu tự động đổi BLANK thành 0, người xem có thể hiểu nhầm rằng doanh nghiệp không phát sinh giao dịch.

Bài học dùng ví dụ doanh thu và tồn kho để tách rõ logic ngày, logic kỳ và trạng thái dữ liệu.

## 3. Thiết lập Date table đúng trước khi viết time intelligence

Các hàm time intelligence cổ điển trong DAX hoạt động đáng tin cậy khi model có Date table được thiết kế đúng.

### 3.1. Yêu cầu của Date table

| Yêu cầu | Vì sao cần |
|---|---|
| Một dòng cho mỗi ngày | Mỗi ngày phải ánh xạ duy nhất |
| Không trùng ngày, không blank | Tránh quan hệ mơ hồ và thiếu ngày |
| Liên tục, không bỏ ngày | Khoảng thời gian phải bao gồm cả ngày không có giao dịch |
| Kiểu dữ liệu Date | Các phép dịch kỳ và so sánh ngày hoạt động đúng |
| Bao phủ đủ kỳ báo cáo | Có cả ngày trước/sau dữ liệu fact nếu báo cáo cần so sánh |
| Relationship một-nhiều đến fact | Date dimension lọc các dòng fact theo ngày |
| Đánh dấu Date table | Cho Power BI biết cột ngày chuẩn dùng cho time intelligence |

Date table nên bao phủ toàn bộ kỳ cần phân tích, không chỉ từ ngày giao dịch nhỏ nhất đến lớn nhất hiện tại. Nếu báo cáo phải so sánh với năm trước hoặc hiển thị tháng chưa có giao dịch, lịch cần có các ngày tương ứng.

### 3.2. Tạo Date table bằng DAX

Ví dụ tạo lịch từ năm 2020 đến hết năm 2030:

~~~dax
Date =
VAR StartDate = DATE ( 2020, 1, 1 )
VAR EndDate = DATE ( 2030, 12, 31 )
RETURN
    ADDCOLUMNS (
        CALENDAR ( StartDate, EndDate ),
        "Year", YEAR ( [Date] ),
        "MonthNo", MONTH ( [Date] ),
        "MonthName", FORMAT ( [Date], "mmmm" ),
        "MonthStart", DATE ( YEAR ( [Date] ), MONTH ( [Date] ), 1 ),
        "MonthEnd", EOMONTH ( [Date], 0 ),
        "MonthKey", YEAR ( [Date] ) * 100 + MONTH ( [Date] ),
        "DayOfMonth", DAY ( [Date] ),
        "IsLeapDay", MONTH ( [Date] ) = 2 && DAY ( [Date] ) = 29,
        "IsLeapYear",
            VAR Y = YEAR ( [Date] )
            RETURN
                MOD ( Y, 400 ) = 0
                    || ( MOD ( Y, 4 ) = 0 && MOD ( Y, 100 ) <> 0 )
    )
~~~

Sau khi tạo:

1. Chọn bảng Date.
2. Trong Table tools, chọn **Mark as date table**.
3. Chọn cột Date[Date].
4. Kiểm tra kiểu dữ liệu của cột là Date.
5. Tạo relationship một-nhiều từ Date[Date] đến cột ngày tương ứng của FactSales.
6. Đặt chiều lọc từ Date đến fact, thường là Single.
7. Sắp xếp MonthName theo MonthNo; sắp xếp nhãn YearMonth theo MonthKey.

Nếu có nhiều ngày nghiệp vụ khác nhau như OrderDate, ShipDate và InvoiceDate, hãy xác định một relationship active cho ngày phân tích mặc định và dùng relationship inactive có chủ đích cùng `USERELATIONSHIP` cho measure theo ngày khác. Không nối nhiều cột ngày vào cùng một Date table rồi giả định tất cả đều active.

### 3.3. Tạo nhãn tháng để hiển thị liên tục

Có thể thêm cột:

~~~dax
YearMonth =
FORMAT ( 'Date'[Date], "yyyy-MM" )
~~~

Dùng Sort by column để sắp xếp YearMonth theo MonthKey. Không sắp xếp nhãn tháng theo alphabet vì `2026-10` có thể đứng trước `2026-2` nếu nhãn không có định dạng nhất quán.

### 3.4. Kiểm tra lịch có ngày nhuận

Trong Date table vừa tạo:

- Năm 2024 có ngày 29/02.
- Năm 2025 không có ngày 29/02.
- Năm 2028 có ngày 29/02.
- Tháng 2/2024 kết thúc ngày 29/02.
- Tháng 2/2025 kết thúc ngày 28/02.

Nếu Date table được tạo từ danh sách ngày phát sinh giao dịch, ngày 29/02 có thể bị thiếu khi không có giao dịch đúng ngày đó. Đây là lý do cần lịch độc lập với fact.

## 4. Nhận diện năm nhuận và số ngày trong năm

Một năm nhuận theo lịch Gregory thỏa mãn:

- Chia hết cho 400; hoặc
- Chia hết cho 4 nhưng không chia hết cho 100.

Vì vậy, 2024 và 2028 là năm nhuận; 2025 và 2100 không phải năm nhuận; 2000 là năm nhuận.

### 4.1. Công thức kiểm tra năm nhuận

Calculated column trong Date table:

~~~dax
Is Leap Year =
VAR Y = YEAR ( 'Date'[Date] )
RETURN
    MOD ( Y, 400 ) = 0
        || ( MOD ( Y, 4 ) = 0 && MOD ( Y, 100 ) <> 0 )
~~~

Công thức kiểm tra ngày nhuận:

~~~dax
Is Leap Day =
MONTH ( 'Date'[Date] ) = 2
    && DAY ( 'Date'[Date] ) = 29
~~~

Nếu cần tạo cột cho ngày cuối tháng:

~~~dax
Is Month End =
'Date'[Date] = EOMONTH ( 'Date'[Date], 0 )
~~~

Mỗi ngày trong tháng có cùng giá trị MonthEnd; chỉ dòng có Date bằng MonthEnd mới có Is Month End = TRUE.

### 4.2. Đếm số ngày trong năm đang chọn

Measure sau phù hợp khi filter context xác định đúng một năm:

~~~dax
Days in Selected Year =
VAR SelectedYear =
    SELECTEDVALUE ( 'Date'[Year] )
RETURN
    IF (
        ISBLANK ( SelectedYear ),
        BLANK (),
        DATEDIFF (
            DATE ( SelectedYear, 1, 1 ),
            DATE ( SelectedYear + 1, 1, 1 ),
            DAY
        )
    )
~~~

Kết quả:

| Năm | Số ngày |
|---|---:|
| 2024 | 366 |
| 2025 | 365 |
| 2028 | 366 |
| 2100 | 365 |
| 2000 | 366 |

Nếu báo cáo đang chọn nhiều năm, `SELECTEDVALUE` trả BLANK. Khi đó cần định nghĩa rõ muốn đếm tổng ngày trong phạm vi chọn hay số ngày của từng năm; không lấy MAX(Year) rồi dùng làm đại diện cho toàn bộ giai đoạn.

### 4.3. Chọn mẫu số đúng cho KPI theo ngày

Để mẫu số cùng phạm vi với doanh thu đang hiển thị, đếm số ngày trong filter context hiện tại:

~~~dax
Calendar Days in Current Period =
COUNTROWS ( VALUES ( 'Date'[Date] ) )
~~~

~~~dax
Average Sales per Calendar Day =
DIVIDE (
    [Net Sales],
    [Calendar Days in Current Period]
)
~~~

Ở cấp năm, mẫu số là 365 hoặc 366; ở cấp tháng, mẫu số là 28, 29, 30 hoặc 31. Không dùng số ngày của cả năm để chia doanh thu tháng khi muốn tính bình quân ngày trong tháng.

Measure này dùng ngày lịch. Nếu doanh nghiệp muốn bình quân theo ngày làm việc hoặc ngày cửa hàng mở cửa, hãy đếm các ngày có cờ tương ứng trong Date table.

Hãy thống nhất mẫu số:

- Ngày lịch: bao gồm cả cuối tuần và ngày nghỉ.
- Ngày làm việc: loại ngày nghỉ theo lịch làm việc.
- Ngày hoạt động: chỉ tính ngày đơn vị kinh doanh thực sự mở cửa.
- Ngày có giao dịch: chỉ tính ngày có hoạt động; đây là định nghĩa khác và có thể làm bình quân cao hơn.

Năm nhuận không tự động làm tăng doanh thu. Nó chỉ thêm một ngày lịch; KPI phải dùng đúng định nghĩa ngày của nghiệp vụ.

## 5. So sánh cùng kỳ năm trước khi có ngày 29/02

Khi so sánh năm nhuận với năm thường, không tồn tại một câu trả lời duy nhất cho ngày 29/02. Chủ báo cáo phải xác định quy tắc so sánh phù hợp với KPI.

### 5.1. Dùng SAMEPERIODLASTYEAR

Measure doanh thu cùng kỳ năm trước:

~~~dax
Net Sales PY =
CALCULATE (
    [Net Sales],
    SAMEPERIODLASTYEAR ( 'Date'[Date] )
)
~~~

Chênh lệch và tỷ lệ:

~~~dax
Net Sales YoY Change =
[Net Sales] - [Net Sales PY]
~~~

~~~dax
Net Sales YoY % =
DIVIDE (
    [Net Sales YoY Change],
    [Net Sales PY]
)
~~~

`SAMEPERIODLASTYEAR` dịch tập ngày hiện tại lùi một năm theo quy tắc time intelligence của DAX. Với lịch cổ điển dùng date column, các tình huống chọn ngày cuối tháng có quy tắc mở rộng kỳ: nếu tập chọn bao gồm hai ngày cuối tháng, kết quả có thể được mở rộng đến ngày cuối của tháng tương ứng ở năm trước. Vì vậy, không nên suy luận kết quả chỉ từ việc trừ 365 ngày.

### 5.2. Ngày 29/02 cần có chính sách rõ ràng

Khi báo cáo so sánh theo ngày:

- Ngày 29/02/2024 không có ngày 29/02/2023.
- Một số báo cáo có thể so 29/02 với 28/02 năm trước.
- Nếu so theo thứ tự ngày trong năm, có thể so ngày nhuận với ngày thứ 60 của năm trước (01/03 trong năm thường).
- Báo cáo khác có thể loại ngày nhuận khỏi so sánh ngày tương đương.
- Phân tích theo tuần hoặc ngày thứ trong tuần có thể cần quy tắc khác.

Không thay đổi quy tắc giữa các trang báo cáo. Ghi chính sách trong định nghĩa KPI và kiểm thử riêng ngày 28/02, 29/02, 01/03.

| Chính sách | Ngày đối chiếu cho 29/02/2024 | Phù hợp khi |
|---|---|---|
| Clamp theo ngày trong tháng | 28/02/2023 | So sánh cùng tháng và giữ ngày trong tháng gần nhất có thể |
| Theo thứ tự ngày trong năm | 01/03/2023 | So sánh ngày thứ 60 của năm |
| Loại ngày nhuận khỏi tập so sánh | Không có ngày đối chiếu | KPI cần so sánh các ngày lịch tương ứng và loại ngày bổ sung |

Nếu loại ngày nhuận khỏi phép so sánh YoY, vẫn phải giữ doanh thu ngày 29/02 trong tổng tháng và tổng năm hiện tại. Quy tắc loại chỉ áp dụng cho tập ngày dùng làm mẫu so sánh, không xóa giao dịch.

### 5.3. Mẫu ánh xạ ngày 29/02 về ngày cuối tháng 2 năm trước

Nếu nghiệp vụ chọn quy tắc “cùng tháng, cùng ngày; nếu ngày đó không tồn tại thì dùng ngày cuối tháng trước đó”, có thể dùng measure ở cấp một ngày:

~~~dax
Net Sales PY - Clamp Month Day =
VAR CurrentDate =
    SELECTEDVALUE ( 'Date'[Date] )
VAR PriorYear =
    YEAR ( CurrentDate ) - 1
VAR PriorMonth =
    MONTH ( CurrentDate )
VAR PriorMonthEnd =
    EOMONTH ( DATE ( PriorYear, PriorMonth, 1 ), 0 )
VAR ComparableDate =
    DATE (
        PriorYear,
        PriorMonth,
        MIN ( DAY ( CurrentDate ), DAY ( PriorMonthEnd ) )
    )
RETURN
    IF (
        ISBLANK ( CurrentDate ),
        BLANK (),
        CALCULATE (
            [Net Sales],
            REMOVEFILTERS ( 'Date' ),
            'Date'[Date] = ComparableDate
        )
    )
~~~

Ví dụ:

- 29/02/2024 được ánh xạ về 28/02/2023.
- 31/03/2024 được ánh xạ về 31/03/2023.
- 30/04/2024 được ánh xạ về 30/04/2023.

Measure này dành cho visual ở grain một ngày; khi context chứa nhiều ngày, `SELECTEDVALUE` trả BLANK. Nếu cần so sánh ở cấp tháng hoặc quý, dùng measure theo kỳ thay vì áp dụng measure ngày này cho tổng kỳ.

### 5.4. Cách đọc kết quả so sánh

Giả sử:

| Ngày | Net Sales |
|---|---:|
| 28/02/2023 | 100 |
| 29/02/2024 | 120 |

Theo chính sách ánh xạ ngày nhuận về ngày cuối tháng 2 năm trước:

- Net Sales hiện tại = 120.
- Net Sales PY comparable = 100.
- Chênh lệch = 20.
- YoY = 20%.

Đây là ví dụ quy tắc so sánh đã chọn, không phải kết quả mặc định bắt buộc cho mọi báo cáo.


## 6. Ngày cuối tháng và cách xác định kỳ

Ngày cuối tháng thay đổi theo tháng và năm. Không nên tự tạo ngày bằng cách ghép năm, tháng và số ngày 30/31 vì có tháng ngắn hơn và năm nhuận.

### 6.1. Dùng EOMONTH

`EOMONTH` trả về ngày cuối tháng sau khi dịch một số tháng từ ngày bắt đầu:

~~~dax
Month End =
EOMONTH ( 'Date'[Date], 0 )
~~~

Ví dụ:

| Ngày đầu vào | EOMONTH(date, 0) |
|---|---|
| 10/02/2024 | 29/02/2024 |
| 10/02/2025 | 28/02/2025 |
| 15/04/2025 | 30/04/2025 |
| 15/12/2025 | 31/12/2025 |

Dịch về tháng trước:

~~~dax
Previous Month End =
EOMONTH ( 'Date'[Date], -1 )
~~~

Dịch sang tháng sau:

~~~dax
Next Month End =
EOMONTH ( 'Date'[Date], 1 )
~~~

`EOMONTH` hữu ích khi cần ranh giới kỳ, hạn thanh toán, ngày chốt sổ hoặc ngày snapshot. Nó trả ngày cuối tháng theo lịch, không tự tìm ngày làm việc cuối cùng.

### 6.2. Tính ngày cuối tháng trong measure

Trong visual theo tháng, có thể lấy ngày đại diện từ context rồi xác định cuối tháng:

~~~dax
Selected Month End =
VAR ContextDate =
    MAX ( 'Date'[Date] )
RETURN
    IF (
        ISBLANK ( ContextDate ),
        BLANK (),
        EOMONTH ( ContextDate, 0 )
    )
~~~

Ví dụ, nếu hàng của matrix là Date[YearMonth] = 2024-02, ContextDate có thể là 29/02/2024 và measure trả 29/02/2024. Nếu tháng là 2025-02, kết quả là 28/02/2025.

Dùng `MAX(Date[Date])` trong visual theo tháng là phù hợp khi context đã giới hạn vào một tháng. Nếu visual chứa nhiều tháng, measure trả cuối tháng của ngày lớn nhất trong context; khi đó cần quyết định rõ muốn một ngày cuối tháng hay một kết quả cho từng tháng.

### 6.3. Phân biệt chỉ số flow và snapshot

Đây là điểm quan trọng nhất khi xử lý ngày cuối tháng:

| Loại chỉ số | Ví dụ | Cách tổng hợp |
|---|---|---|
| Flow — phát sinh trong kỳ | Doanh thu, số đơn, số lượng bán | Cộng các giao dịch trong khoảng ngày |
| Snapshot — số dư tại thời điểm | Tồn kho, số dư tài khoản, số nhân sự đang làm | Lấy giá trị tại ngày chốt hoặc snapshot gần nhất hợp lệ |

Doanh thu tháng 2/2024 là tổng doanh thu của tất cả giao dịch trong tháng, từ 01/02 đến 29/02. Không chỉ lấy doanh thu ngày 29/02.

Tồn kho cuối tháng 2/2024 là số dư tại thời điểm chốt 29/02 hoặc snapshot gần nhất theo chính sách. Không cộng số tồn kho mỗi ngày vì đó là số dư lặp theo thời gian, không phải flow.

### 6.4. Doanh thu của cả tháng

Measure doanh thu thông thường:

~~~dax
Net Sales =
SUM ( FactSales[Net_kVND] )
~~~

Khi đặt Date[YearMonth] trên hàng của matrix và dùng [Net Sales], relationship lọc FactSales vào toàn bộ ngày thuộc tháng đó. Không cần ép filter về ngày cuối tháng đối với chỉ số flow.

### 6.5. Số dư tồn kho tại đúng ngày cuối tháng

Giả sử FactInventory có một dòng snapshot cho mỗi sản phẩm/kho/ngày, và measure tồn kho là:

~~~dax
Inventory Balance =
SUM ( FactInventory[QtyOnHand] )
~~~

Measure lấy snapshot đúng ngày cuối tháng:

~~~dax
Inventory at Calendar Month End =
VAR MonthEndDate =
    EOMONTH ( MAX ( 'Date'[Date] ), 0 )
RETURN
    CALCULATE (
        [Inventory Balance],
        REMOVEFILTERS ( 'Date' ),
        'Date'[Date] = MonthEndDate
    )
~~~

`REMOVEFILTERS(Date)` bỏ bộ lọc ngày hiện tại rồi áp dụng chính xác ngày chốt. Các bộ lọc khác như Product, Warehouse hoặc Region vẫn được giữ. Nếu không có snapshot đúng ngày cuối tháng, kết quả có thể là BLANK.

### 6.6. Số dư theo snapshot gần nhất trước hoặc tại ngày cuối tháng

Một số hệ thống không tạo snapshot vào ngày nghỉ hoặc cuối tuần. Nếu nghiệp vụ cho phép dùng snapshot gần nhất trước ngày chốt, có thể dùng:

~~~dax
Inventory at Last Available Snapshot =
VAR MonthEndDate =
    EOMONTH ( MAX ( 'Date'[Date] ), 0 )
VAR LastSnapshotDate =
    CALCULATE (
        MAX ( FactInventory[SnapshotDate] ),
        REMOVEFILTERS ( 'Date' ),
        FactInventory[SnapshotDate] <= MonthEndDate
    )
RETURN
    IF (
        ISBLANK ( LastSnapshotDate ),
        BLANK (),
        CALCULATE (
            [Inventory Balance],
            REMOVEFILTERS ( 'Date' ),
            'Date'[Date] = LastSnapshotDate
        )
    )
~~~

Measure này giữ filter Product/Warehouse hiện tại khi tìm ngày snapshot gần nhất, nếu các bộ lọc đó truyền được đến FactInventory. Cột SnapshotDate cần cùng quy ước ngày với Date[Date]; nếu nguồn có cả giờ/phút, hãy chuẩn hóa thành ngày nghiệp vụ trước khi tạo relationship và so sánh.

Chỉ dùng cách carry-forward này nếu chính sách cho phép. Nếu tồn kho cần snapshot chính xác vào thời điểm chốt sổ, không tự động lấy ngày gần nhất rồi coi là số liệu cuối tháng.

### 6.7. Ngày cuối tháng và ngày làm việc cuối cùng

`EOMONTH` trả ngày cuối theo lịch. Nếu quy trình kế toán chốt vào ngày làm việc cuối cùng, cần có cột lịch làm việc như Date[IsBusinessDay].

Có thể xác định ngày làm việc cuối trong tháng:

~~~dax
Last Business Day in Month =
VAR ContextDate =
    MAX ( 'Date'[Date] )
VAR MonthStart =
    DATE ( YEAR ( ContextDate ), MONTH ( ContextDate ), 1 )
VAR MonthEnd =
    EOMONTH ( ContextDate, 0 )
RETURN
    IF (
        ISBLANK ( ContextDate ),
        BLANK (),
        CALCULATE (
            MAX ( 'Date'[Date] ),
            REMOVEFILTERS ( 'Date' ),
            'Date'[Date] >= MonthStart,
            'Date'[Date] <= MonthEnd,
            'Date'[IsBusinessDay] = TRUE ()
        )
    )
~~~

Lịch làm việc phải phản ánh ngày nghỉ của quốc gia, doanh nghiệp hoặc đơn vị vận hành. Không suy ra ngày làm việc chỉ bằng cách loại thứ Bảy và Chủ nhật nếu lịch nghỉ có ngày lễ hoặc ca làm đặc thù.

## 7. Tháng không phát sinh giao dịch

Một tháng không có dòng FactSales vẫn là một tháng hợp lệ trên lịch. Nếu muốn báo cáo hiển thị tháng đó, trục thời gian phải đến từ Date dimension.

### 7.1. Dùng Date dimension làm trục

Ví dụ dữ liệu có giao dịch:

| Tháng | Net Sales |
|---|---:|
| 2025-01 | 1.000 |
| 2025-02 | 800 |
| 2025-04 | 1.200 |

Tháng 2025-03 không có giao dịch. Nếu trục visual dùng FactSales[OrderDate] hoặc FactSales[Month], tháng 3 có thể không xuất hiện vì không có dòng fact nào để tạo nhóm.

Cách làm đúng:

1. Dùng Date[YearMonth] làm trục hoặc hàng.
2. Dùng measure [Net Sales] trong Values.
3. Bật **Show items with no data** cho trường tháng nếu visual cần hiển thị đủ tháng.
4. Đảm bảo Date table có đủ ngày từ đầu đến cuối kỳ.
5. Kiểm tra relationship Date[Date] → FactSales[OrderDate] đang hoạt động.

Không dùng cột tháng lấy trực tiếp từ fact làm trục nếu yêu cầu là hiển thị cả tháng không phát sinh.

### 7.2. Phân biệt BLANK và 0

Measure tổng doanh thu:

~~~dax
Net Sales =
SUM ( FactSales[Net_kVND] )
~~~

Khi không có dòng phù hợp, measure có thể trả BLANK. Nếu nghiệp vụ xác nhận tháng đó đã nạp đủ dữ liệu và thực sự không phát sinh, có thể hiển thị 0:

~~~dax
Net Sales Display =
COALESCE ( [Net Sales], 0 )
~~~

`COALESCE` trả về biểu thức đầu tiên không phải BLANK. Nó không kiểm tra pipeline đã nạp xong hay chưa.

### 7.3. Không đổi BLANK thành 0 khi dữ liệu chưa hoàn tất

Một tháng có BLANK có thể là:

- Không có giao dịch thật.
- Dữ liệu tháng chưa được nạp.
- Refresh thất bại.
- Fact chưa nhận đủ file từ một hệ thống.
- Relationship ngày không khớp nên giao dịch không lọc được.

Nếu dùng COALESCE trong mọi trường hợp, các tình huống này đều hiển thị thành 0 và che giấu lỗi vận hành.

Nên có trạng thái hoàn tất nạp dữ liệu từ ETL, chẳng hạn measure [Sales Load Complete Flag] trả 1 khi toàn bộ nguồn bắt buộc của kỳ đã nạp và đối soát xong.

~~~dax
Net Sales Display =
VAR LoadIsComplete =
    [Sales Load Complete Flag] = 1
RETURN
    IF (
        LoadIsComplete,
        COALESCE ( [Net Sales], 0 ),
        BLANK ()
    )
~~~

`Sales Load Complete Flag` là measure/trạng thái vận hành do pipeline cung cấp, không phải hàm DAX có sẵn. Nó cần phản ánh trạng thái hoàn tất của đúng kỳ và phạm vi nguồn đang xem, không phải một cờ chung luôn bằng 1 cho toàn model. Quy tắc xác định hoàn tất phải được thống nhất với chủ dữ liệu. Nếu tháng chưa hoàn tất, giữ BLANK hoặc hiển thị nhãn “Đang cập nhật” ở visual riêng.

### 7.4. Đếm số giao dịch và phân biệt không có dòng

~~~dax
Sales Line Count =
COUNTROWS ( FactSales )
~~~

~~~dax
Sales Line Count Display =
COALESCE ( [Sales Line Count], 0 )
~~~

Nếu không có dòng fact trong filter context, số dòng hiển thị là 0. Tuy nhiên, số dòng bằng 0 vẫn cần được kết hợp với trạng thái load để phân biệt không hoạt động và chưa có dữ liệu.

### 7.5. Ví dụ bảng báo cáo có tháng trống

| YearMonth | Net Sales | Sales Line Count | Load Status |
|---|---:|---:|---|
| 2025-01 | 1.000 | 120 | Complete |
| 2025-02 | 800 | 95 | Complete |
| 2025-03 | 0 | 0 | Complete |
| 2025-04 | BLANK | BLANK | Incomplete |

Trong ví dụ:

- Tháng 3 đã nạp đầy đủ nhưng không có giao dịch; có thể hiển thị 0.
- Tháng 4 chưa hoàn tất nạp; giữ BLANK để tránh diễn giải sai.
- Các tháng vẫn xuất hiện vì trục lấy từ Date dimension.


## 8. Các mẫu time intelligence cần kiểm thử với ngày nhuận và tháng trống

Sau khi Date table và relationship đã đúng, có thể xây dựng các measure theo kỳ. Các measure dưới đây giả định `[Net Sales]` là measure doanh thu nền và `Date[Date]` là cột ngày liên tục.

### 8.1. Doanh thu lũy kế tháng (MTD)

~~~dax
Net Sales MTD =
TOTALMTD (
    [Net Sales],
    'Date'[Date]
)
~~~

`TOTALMTD` cộng doanh thu từ ngày đầu tháng đến ngày hiện tại trong context. Tháng 2/2024 có thể tích lũy đến ngày 29/02; tháng 2/2025 tích lũy đến ngày 28/02.

Nếu cần tự điều khiển tập ngày, có thể dùng `DATESMTD`:

~~~dax
Net Sales MTD - Calculate =
CALCULATE (
    [Net Sales],
    DATESMTD ( 'Date'[Date] )
)
~~~

`DATESMTD` trả về một bảng ngày từ đầu tháng đến ngày cuối cùng đang có trong context; nó không tự trả một con số.

### 8.2. Doanh thu lũy kế năm (YTD)

~~~dax
Net Sales YTD =
TOTALYTD (
    [Net Sales],
    'Date'[Date]
)
~~~

Measure tương đương dùng CALCULATE:

~~~dax
Net Sales YTD - Calculate =
CALCULATE (
    [Net Sales],
    DATESYTD ( 'Date'[Date] )
)
~~~

Với năm dương lịch, YTD bắt đầu từ 01/01. Trong năm nhuận, ngày 29/02 được tính nếu nằm trong phạm vi đến ngày đang chọn. Nếu đang xem 01/03/2024, YTD bao gồm cả ngày 29/02/2024.

Nếu doanh nghiệp dùng năm tài chính kết thúc vào ngày khác 31/12, phải cấu hình đúng ngày kết thúc năm tài chính và kiểm thử ở ranh giới năm. Ví dụ năm tài chính kết thúc ngày 30/06:

~~~dax
Net Sales Fiscal YTD =
TOTALYTD (
    [Net Sales],
    'Date'[Date],
    ,
    "6/30"
)
~~~

Tham số ngày kết thúc năm tài chính phải theo định dạng được DAX hỗ trợ trong môi trường model; nên kiểm tra locale và quy ước tài chính của tổ chức.

### 8.3. Doanh thu lũy kế quý (QTD)

~~~dax
Net Sales QTD =
TOTALQTD (
    [Net Sales],
    'Date'[Date]
)
~~~

QTD bắt đầu từ ngày đầu quý đến ngày hiện tại. Quý 1 của năm nhuận có 91 ngày; quý 1 của năm thường có 90 ngày. Không dùng số ngày cố định để tự tạo ranh giới quý nếu có thể dùng Date table và hàm time intelligence.

### 8.4. Doanh thu tháng trước

~~~dax
Net Sales Previous Month =
CALCULATE (
    [Net Sales],
    DATEADD ( 'Date'[Date], -1, MONTH )
)
~~~

Trong visual theo tháng, measure chuyển tập ngày đang chọn lùi một tháng. Khi phân tích theo ngày, kết quả phụ thuộc tập ngày được dịch và quy tắc xử lý ngày cuối tháng. Kiểm tra riêng tháng 3 so với tháng 2 ở cả năm nhuận và năm thường.

Với cú pháp cổ điển dùng cột ngày, tập ngày đầu vào của `DATEADD` phải liên tục. Nếu người dùng chọn một tập ngày rời rạc, truy vấn có thể báo lỗi; hãy kiểm tra lựa chọn ngày hoặc dùng một mẫu kỳ khác phù hợp.

Nếu cần so sánh toàn bộ tháng trước theo tháng hiện tại, có thể dùng:

~~~dax
Net Sales Full Previous Month =
CALCULATE (
    [Net Sales],
    PREVIOUSMONTH ( 'Date'[Date] )
)
~~~

`PREVIOUSMONTH` trả tập ngày của tháng ngay trước tháng đầu tiên trong context. Chọn hàm theo ý nghĩa báo cáo: dịch chính tập ngày đang chọn hay lấy toàn bộ tháng trước.

### 8.5. Rolling 12 months

~~~dax
Net Sales Rolling 12M =
CALCULATE (
    [Net Sales],
    DATESINPERIOD (
        'Date'[Date],
        MAX ( 'Date'[Date] ),
        -12,
        MONTH
    )
)
~~~

Measure này tính trên cửa sổ 12 tháng kết thúc ở ngày lớn nhất trong context. Nó hữu ích để làm mượt mùa vụ nhưng cần Date table bao phủ đủ ngày trước kỳ hiện tại.

Rolling 12 months không đồng nghĩa YTD:

- YTD bắt đầu từ đầu năm dương lịch hoặc năm tài chính.
- Rolling 12M luôn lùi 12 tháng từ ngày neo hiện tại.
- Ở ngày 29/02, cửa sổ 12 tháng có số ngày khác cửa sổ kết thúc ở ngày 28/02 năm thường.

### 8.6. So sánh số ngày và so sánh kỳ

Có hai cách đặt câu hỏi khác nhau:

- “Doanh thu của tháng 2 năm nay so với tháng 2 năm trước” — so sánh toàn bộ tháng.
- “Doanh thu đến hết ngày 15 tháng này so với cùng số ngày của tháng trước/năm trước” — so sánh kỳ lũy kế cùng độ dài.

Không dùng measure tháng đầy đủ để so với một kỳ mới chỉ có dữ liệu đến giữa tháng. Cần có cutoff date hoặc trạng thái load để hai phía dùng cùng phạm vi ngày.

## 9. Những lỗi thường gặp quanh năm nhuận, cuối tháng và tháng trống

| Tình huống | Nguyên nhân | Cách xử lý |
|---|---|---|
| Thiếu ngày 29/02 | Date table lấy từ fact nên chỉ chứa ngày có giao dịch | Tạo lịch liên tục độc lập |
| So sánh ngày 29/02 với năm trước ra BLANK | Năm trước không có ngày 29/02 hoặc chính sách so sánh chưa rõ | Chọn quy tắc clamp, loại ngày nhuận hoặc quy tắc lịch kinh doanh |
| Tháng 2 có ngày cuối tháng sai | Tự ghép ngày 30/31 | Dùng EOMONTH |
| Tồn kho cuối tháng bằng tổng tồn kho mỗi ngày | Nhầm snapshot với flow | Lấy snapshot đúng ngày chốt hoặc snapshot gần nhất theo chính sách |
| Tháng không có giao dịch biến mất | Trục visual lấy từ fact | Dùng Date[YearMonth] và Show items with no data |
| Tháng chưa nạp xong hiển thị 0 | Dùng COALESCE mà không kiểm tra load status | Kiểm tra completeness flag trước khi đổi BLANK thành 0 |
| YTD sai ở ngày 29/02 | Date table thiếu ngày hoặc measure dùng sai cột ngày | Kiểm tra Date table, relationship và ngày được chọn |
| Previous Month lệch số ngày | So sánh tập ngày dịch với toàn bộ tháng trước | Chọn DATEADD hoặc PREVIOUSMONTH theo định nghĩa KPI |
| YoY tháng chưa hoàn tất bị thấp giả tạo | Kỳ hiện tại và kỳ so sánh có cutoff khác nhau | So sánh cùng cutoff date hoặc chỉ công bố kỳ đã hoàn tất |
| Measure cuối tháng trả ngày của tháng khác | Context có nhiều tháng | Đặt visual ở grain tháng hoặc xác định rõ ngày neo |

### 9.1. Kiểm tra ngày neo và cutoff date

Với báo cáo tháng đang chạy, nên có một ngày dữ liệu hoàn tất gần nhất (Last Complete Date) do pipeline xác định. Dùng ngày này làm cutoff cho so sánh MTD và YoY, thay vì dùng ngày hệ thống hoặc ngày lớn nhất trong Date table.

Ví dụ:

- Hôm nay là 18/03.
- Dữ liệu bán hàng chỉ hoàn tất đến hết 16/03.
- So sánh MTD hiện tại đến 16/03 với MTD năm trước đến ngày tương đương theo chính sách.
- Không so doanh thu 01–16/03 với toàn bộ tháng 03 năm trước.

Ngày hệ thống, ngày cuối trong Date table và ngày dữ liệu hoàn tất là ba khái niệm khác nhau.

### 9.2. Kiểm tra relationship ngày

Nếu Date table có ngày đầy đủ nhưng visual vẫn không lọc đúng fact:

- Kiểm tra kiểu Date/DateTime của hai cột.
- Nếu FactSales[OrderDate] có giờ, tạo cột OrderDateOnly ở tầng Power Query/nguồn để nối với Date[Date].
- Kiểm tra relationship active và đúng cột nghiệp vụ.
- Kiểm tra các bộ lọc đến từ Date có đi đến fact không.
- Kiểm tra ngày fact nằm ngoài phạm vi Date table.
- Kiểm tra measure có dùng `REMOVEFILTERS` hoặc `ALL` làm mất filter ngày ngoài ý muốn.

Không dùng `FORMAT` để biến ngày thành text rồi tạo relationship; hãy giữ cột khóa ngày ở kiểu Date.


## 10. Bài tập thực hành độc lập

Một doanh nghiệp bán lẻ lập báo cáo doanh thu và tồn kho theo tháng. Model có Date table, FactSales và FactInventory. Date table phải bao phủ từ 01/01/2023 đến 31/12/2025, bao gồm mọi ngày lịch dù không có giao dịch.

### 10.1. Dữ liệu giao dịch

| OrderLineID | OrderDate | Net_kVND |
|---|---|---:|
| S001 | 28/02/2023 | 100 |
| S002 | 28/02/2024 | 110 |
| S003 | 29/02/2024 | 120 |
| S004 | 01/03/2024 | 80 |
| S005 | 28/02/2025 | 130 |
| S006 | 31/01/2025 | 200 |
| S007 | 30/04/2025 | 300 |

Tháng 03/2025 đã được pipeline xác nhận nạp hoàn tất nhưng không có giao dịch. Tháng 05/2025 chưa nhận đủ dữ liệu từ một nguồn nên trạng thái load là Incomplete.

### 10.2. Dữ liệu snapshot tồn kho

| SnapshotDate | Warehouse | QtyOnHand |
|---|---|---:|
| 27/02/2024 | WH01 | 50 |
| 28/02/2024 | WH01 | 55 |
| 01/03/2024 | WH01 | 58 |
| 30/04/2025 | WH01 | 62 |

Tháng 02/2024 không có snapshot đúng ngày 29/02. Theo chính sách của bài tập, số dư cuối tháng được lấy từ snapshot gần nhất trước hoặc tại ngày cuối tháng. Do đó, snapshot dùng cho tháng 02/2024 là ngày 28/02/2024.

### 10.3. Yêu cầu

1. Tạo Date table liên tục từ 01/01/2023 đến 31/12/2025 và thêm Year, MonthNo, MonthStart, MonthEnd, MonthKey, IsLeapDay.
2. Đánh dấu Date table và tạo relationship đúng đến FactSales và FactInventory.
3. Viết cột kiểm tra IsLeapYear và measure Days in Selected Year.
4. Viết measure Net Sales và Net Sales PY dùng SAMEPERIODLASTYEAR.
5. Viết measure so sánh ngày nhuận theo chính sách ánh xạ 29/02 về 28/02 năm trước.
6. Viết measure Net Sales MTD và Net Sales YTD.
7. Xác định ngày cuối tháng 02/2024 và 02/2025 bằng EOMONTH.
8. Viết measure tồn kho cuối tháng theo snapshot gần nhất được phép.
9. Hiển thị tháng 03/2025 với doanh thu 0 sau khi xác nhận load hoàn tất.
10. Giữ tháng 05/2025 ở trạng thái Incomplete; không tự đổi BLANK thành 0.
11. Tạo một visual theo Date[YearMonth] và bật Show items with no data.
12. Giải thích vì sao không dùng FactSales[OrderDate] làm trục nếu cần hiển thị tháng không giao dịch.

### 10.4. Kết quả tự đối chiếu

- Năm 2024 có 366 ngày; năm 2025 có 365 ngày.
- EOMONTH(10/02/2024, 0) = 29/02/2024.
- EOMONTH(10/02/2025, 0) = 28/02/2025.
- Ngày 29/02/2024 ánh xạ về 28/02/2023 theo chính sách clamp.
- Doanh thu 28/02/2023 là 100; doanh thu 29/02/2024 là 120; chênh lệch theo ngày tương đương là 20, tỷ lệ 20%.
- Tháng 03/2025 có doanh thu 0 và load status Complete.
- Tháng 05/2025 có load status Incomplete; giữ BLANK hoặc nhãn cập nhật.
- Tồn kho cuối tháng 02/2024 dùng snapshot WH01 ngày 28/02/2024 với QtyOnHand = 55.

Không cộng các snapshot 27/02 và 28/02 để tính tồn kho cuối tháng. Chỉ lấy số dư tại ngày chốt hoặc snapshot gần nhất theo chính sách.

## 11. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Date table có đủ ngày trong năm thường | Không thiếu ngày |
| **AC-02** | Date table có ngày 29/02/2024 | Ngày nhuận tồn tại đúng một lần |
| **AC-03** | Kiểm tra năm 2024 | IsLeapYear = TRUE và 366 ngày |
| **AC-04** | Kiểm tra năm 2025 | IsLeapYear = FALSE và 365 ngày |
| **AC-05** | Kiểm tra năm 2100 | Không phải năm nhuận |
| **AC-06** | Kiểm tra năm 2000 | Là năm nhuận |
| **AC-07** | EOMONTH cho tháng 2/2024 | Trả 29/02/2024 |
| **AC-08** | EOMONTH cho tháng 2/2025 | Trả 28/02/2025 |
| **AC-09** | IsMonthEnd | Chỉ ngày cuối tháng được đánh dấu TRUE |
| **AC-10** | SAMEPERIODLASTYEAR | Tập ngày được dịch theo quy tắc time intelligence và chính sách đã duyệt |
| **AC-11** | Ngày 29/02 so với năm trước | Ánh xạ đúng quy tắc clamp hoặc quy tắc đã phê duyệt |
| **AC-12** | Ngày 28/02 và 01/03 | Không bỏ sót hoặc tính trùng ngày khi so sánh |
| **AC-13** | Net Sales MTD ngày 29/02/2024 | Bao gồm giao dịch đến hết ngày 29/02 |
| **AC-14** | Net Sales YTD ngày 01/03/2024 | Bao gồm giao dịch 29/02 |
| **AC-15** | Fiscal YTD | Ranh giới năm tài chính đúng ngày kết thúc được cấu hình |
| **AC-16** | DATEADD với tập ngày liên tục | Trả kỳ dịch đúng theo định nghĩa |
| **AC-17** | Previous Month | Phân biệt dịch tập ngày và lấy toàn bộ tháng trước |
| **AC-18** | Rolling 12M | Có đủ 12 tháng theo ngày neo |
| **AC-19** | Snapshot đúng ngày cuối tháng | Chỉ lấy số dư tại ngày chốt |
| **AC-20** | Không có snapshot đúng ngày cuối tháng | Dùng BLANK hoặc snapshot gần nhất theo chính sách |
| **AC-21** | Snapshot cuối tuần/ngày nghỉ | Chọn ngày làm việc cuối hoặc snapshot gần nhất đúng quy định |
| **AC-22** | Tháng không có giao dịch nhưng load Complete | Hiển thị 0 khi nghiệp vụ xác nhận không phát sinh |
| **AC-23** | Tháng chưa load Complete | Giữ BLANK hoặc trạng thái Incomplete |
| **AC-24** | Visual dùng Date[YearMonth] | Tháng không có fact vẫn xuất hiện |
| **AC-25** | Visual dùng FactSales[OrderDate] | Nhận diện nguy cơ tháng trống bị ẩn |
| **AC-26** | Relationship Date đến FactSales | Lọc đúng ngày, không dùng DateTime lệch giờ |
| **AC-27** | Cutoff date khác ngày hệ thống | So sánh MTD cùng phạm vi dữ liệu hoàn tất |
| **AC-28** | Chọn nhiều năm trong Days in Selected Year | Không trả số ngày của một năm tùy tiện |

Mỗi ca kiểm thử cần lưu model version, ngày dữ liệu hoàn tất, filter context, chính sách ngày nhuận, kết quả kỳ vọng, kết quả thực tế và PASS/FAIL. Các ca 29/02 và tháng chưa hoàn tất phải được kiểm tra riêng, không chỉ kiểm tra tổng năm.

## 12. Checklist trước khi phát hành và ghi nhớ

### 12.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Date table** | Liên tục, duy nhất, không blank và bao phủ đủ kỳ |
| **Mark as date table** | Chọn đúng cột Date |
| **Relationship** | Đúng cột nghiệp vụ, active và lọc fact đúng |
| **Leap year** | Quy tắc năm nhuận được kiểm tra cả năm chia hết cho 100/400 |
| **Leap day** | Có chính sách so sánh ngày 29/02 được phê duyệt |
| **Month end** | Dùng EOMONTH thay cho ngày cố định |
| **Flow/Snapshot** | Doanh thu cộng theo kỳ; tồn kho lấy số dư tại thời điểm |
| **No transaction** | Dùng Date dimension làm trục và Show items with no data |
| **BLANK/0** | Chỉ đổi sang 0 khi load status xác nhận dữ liệu hoàn tất |
| **Cutoff date** | MTD và YoY so sánh cùng phạm vi ngày |
| **Fiscal year** | Cấu hình đúng ngày kết thúc năm tài chính |
| **Reconciliation** | Tổng tháng, quý, năm khớp với nguồn |
| **Approval** | Chủ nghiệp vụ xác nhận định nghĩa ngày và cách xử lý kỳ thiếu dữ liệu |

### 12.2. Ghi nhớ

Time intelligence cần Date table liên tục, duy nhất, có relationship đúng và được đánh dấu làm Date table. Năm nhuận thêm ngày 29/02; vì vậy, so sánh cùng kỳ năm trước phải có chính sách rõ cho ngày không tồn tại ở năm đối chiếu. `SAMEPERIODLASTYEAR`, `DATEADD`, `TOTALYTD`, `TOTALMTD` và `DATESINPERIOD` cần được kiểm thử tại ranh giới tháng/năm, không chỉ ở các ngày thông thường.

`EOMONTH` xác định ngày cuối tháng theo lịch. Với chỉ số flow như doanh thu, cộng giao dịch trong toàn bộ kỳ; với snapshot như tồn kho, lấy số dư tại ngày chốt hoặc snapshot gần nhất nếu nghiệp vụ cho phép. Tháng không có giao dịch vẫn phải xuất hiện nhờ Date dimension. Chỉ hiển thị 0 khi trạng thái nạp dữ liệu xác nhận kỳ đã hoàn tất; nếu chưa hoàn tất, giữ BLANK hoặc trạng thái cập nhật.

**Một báo cáo thời gian chỉ đáng tin khi lịch, ranh giới kỳ, chính sách ngày nhuận, trạng thái nạp và cách tổng hợp đều được định nghĩa và kiểm thử rõ ràng.**
