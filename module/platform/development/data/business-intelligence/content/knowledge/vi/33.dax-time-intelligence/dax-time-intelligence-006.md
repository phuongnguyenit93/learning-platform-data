# So sánh tháng chưa chốt với cùng số ngày đã qua của tháng trước

## 1. Vì sao không nên so tháng chưa chốt với cả tháng trước?

Giả sử hôm nay là ngày 12/03 và dữ liệu bán hàng đã được xác nhận đầy đủ đến hết ngày này. Doanh thu tháng 3 mới phản ánh 12 ngày, trong khi tháng 2 đã có đủ 28 ngày. Nếu lấy doanh thu 12 ngày đầu tháng 3 so với toàn bộ tháng 2, kết quả sẽ cho cảm giác doanh thu giảm mạnh dù hai khoảng thời gian không cùng độ dài.

Để so sánh công bằng hơn, hãy dùng **cùng số ngày lịch đã qua**: từ ngày đầu tháng hiện tại đến ngày dữ liệu hoàn tất, so với từ ngày đầu tháng trước đến cùng số ngày tương ứng. Với mốc 12/03/2026, ta so sánh 01–12/03 với 01–12/02.

Trong **BUSINESS_INTELLIGENCE**, báo cáo cần chuẩn hóa kỳ đo lường và kiểm tra số liệu trước khi đưa ra quyết định. Bài học thuộc chương **Phân tích thời gian với DAX**, tập trung tạo measure so sánh tháng đang xem với cùng số ngày đã qua của tháng liền trước, đồng thời giữ các bộ lọc vùng, kênh và chiều phân tích khác.

Sau bài học, người học có thể:

1. Phân biệt MTD (month-to-date) với tổng cả tháng.
2. Xác định ngày dữ liệu hoàn tất bằng một mốc kiểm soát rõ ràng.
3. Chọn duy nhất một tháng qua slicer và xác định số ngày đã qua.
4. Tính doanh thu từ đầu tháng đến ngày dữ liệu hoàn tất.
5. Tính doanh thu tháng trước với cùng số ngày lịch đã qua.
6. Tính chênh lệch tuyệt đối và tỷ lệ tăng/giảm.
7. Xử lý tháng trước ngắn hơn tháng đang so sánh.
8. Kiểm tra kết quả bằng dữ liệu mẫu và phân biệt BLANK với 0.

## 2. Dữ liệu mẫu và quy ước kỳ so sánh

Tình huống: báo cáo bán hàng có dữ liệu đến hết ngày **12/03/2026**. Mỗi dòng trong FactSales là một giao dịch; NetSalesVND là doanh thu thuần VND.

```csv
OrderID,OrderDate,RegionCode,ChannelCode,NetSalesVND
SO-011,2026-01-02,BAC,WEB,90000
SO-012,2026-01-05,NAM,STORE,110000
SO-013,2026-01-15,TRUNG,WEB,80000
SO-014,2026-01-28,BAC,MOBILE,120000
SO-001,2026-02-01,BAC,WEB,100000
SO-002,2026-02-03,NAM,STORE,150000
SO-003,2026-02-08,BAC,WEB,200000
SO-004,2026-02-12,TRUNG,WEB,50000
SO-005,2026-02-15,NAM,STORE,300000
SO-006,2026-02-28,BAC,MOBILE,200000
SO-007,2026-03-01,BAC,WEB,120000
SO-008,2026-03-04,NAM,WEB,180000
SO-009,2026-03-07,TRUNG,STORE,100000
SO-010,2026-03-12,BAC,WEB,200000
```

Quy ước:

- Ngày giao dịch là ngày nghiệp vụ, kiểu Date.
- Dữ liệu nguồn đã hoàn tất đến hết 12/03/2026.
- Tháng được chọn là 03/2026.
- Số ngày đã qua được đếm theo **ngày lịch**, tính cả ngày đầu tháng và ngày dữ liệu hoàn tất.
- Kỳ hiện tại: 01/03–12/03/2026.
- Kỳ so sánh: 01/02–12/02/2026.
- Các bộ lọc khác như vùng và kênh vẫn được giữ nguyên ở cả hai kỳ.

### 2.1. Kết quả kiểm soát bằng tay

| Kỳ | Các giao dịch | Doanh thu |
| --- | --- | ---: |
| 01–12/02/2026 | 100.000 + 150.000 + 200.000 + 50.000 | 500.000 |
| 01–12/03/2026 | 120.000 + 180.000 + 100.000 + 200.000 | 600.000 |
| **Chênh lệch** | 600.000 − 500.000 | **+100.000** |
| **Tăng trưởng** | 100.000 / 500.000 | **+20,00%** |

Tháng 2 có thêm giao dịch ngày 15 và 28, tổng doanh thu cả tháng là 1.000.000 VND. Không dùng con số cả tháng này làm mẫu số so sánh với 12 ngày tháng 3.

| Tháng | Khoảng được tính khi DataThroughDate = 12/03/2026 | Doanh thu |
| --- | --- | ---: |
| 01/2026 | 01–31/01 | 400.000 |
| 02/2026 | 01–28/02 | 1.000.000 |
| 03/2026 | 01–12/03 | 600.000 |

## 3. Chuẩn bị Date table và mốc dữ liệu hoàn tất

### 3.1. Date table

Mô hình cần một Date table liên tục, có quan hệ active một-nhiều tới FactSales:

```dax
DimDate =
ADDCOLUMNS (
    CALENDAR ( DATE ( 2025, 12, 1 ), DATE ( 2026, 12, 31 ) ),
    "MonthStart",
        DATE ( YEAR ( [Date] ), MONTH ( [Date] ), 1 ),
    "YearMonth",
        FORMAT ( [Date], "yyyy-MM" ),
    "MonthNo",
        MONTH ( [Date] )
)
```

Tạo quan hệ:

- DimDate[Date] (1) → FactSales[OrderDate] (*).
- Đặt quan hệ active và hướng lọc từ DimDate sang FactSales.
- Đánh dấu DimDate là Date table bằng cột Date.
- Sắp xếp YearMonth theo MonthStart để tháng hiển thị đúng thứ tự.
- Date table phải bao phủ cả tháng trước của tháng đầu tiên người dùng được phép chọn. Ví dụ nếu cho chọn từ 01/2026, lịch cần bắt đầu ít nhất từ 01/12/2025 để kỳ so sánh của tháng 1 không nằm ngoài dimension.

Slicer tháng trong bài dùng DimDate[YearMonth] và bật **Single select**. Nhờ đó measure biết chính xác tháng cần phân tích. Không dùng một slicer khoảng ngày tùy ý cho mẫu này vì measure cần lấy trọn tháng được chọn rồi tự xây dựng hai khoảng so sánh.

### 3.2. Các dimension vùng và kênh

Tạo bảng DimRegion bằng **Modeling → New table**:

```dax
DimRegion =
DATATABLE (
    "RegionCode", STRING,
    "RegionName", STRING,
    {
        { "BAC", "Bắc" },
        { "NAM", "Nam" },
        { "TRUNG", "Trung" }
    }
)
```

Tạo bảng DimChannel:

```dax
DimChannel =
DATATABLE (
    "ChannelCode", STRING,
    "ChannelName", STRING,
    {
        { "WEB", "Web" },
        { "STORE", "Cửa hàng" },
        { "MOBILE", "Ứng dụng" }
    }
)
```

Tạo hai quan hệ active one-to-many, lọc một chiều từ dimension sang fact:

- DimRegion[RegionCode] (1) → FactSales[RegionCode] (*).
- DimChannel[ChannelCode] (1) → FactSales[ChannelCode] (*).

Khi người dùng lọc vùng hoặc kênh, các filter này sẽ tiếp tục tác động lên measure hiện tại và measure tháng trước. Các measure chỉ thay bộ lọc trên DimDate.

### 3.3. Bảng RefreshControl

Không nên mặc định ngày hiện tại của máy là ngày dữ liệu đã hoàn tất. Một hệ thống có thể refresh chậm, nhận giao dịch muộn hoặc chưa nạp xong tất cả nguồn.

Tạo một bảng điều khiển dữ liệu tên RefreshControl có đúng một dòng:

| DataThroughDate |
| --- |
| 2026-03-12 |

Trong bài thực hành, có thể tạo bằng **Home → Enter data**. Trong môi trường thật, nên lấy mốc này từ watermark của ETL hoặc bảng kiểm soát refresh. Ý nghĩa của DataThroughDate là: dữ liệu đã được xác nhận đầy đủ đến hết ngày này.

Đặt kiểu dữ liệu của cột DataThroughDate là **Date**. Bảng cần đúng một dòng cho bộ dữ liệu đang được so sánh.

RefreshControl là bảng disconnected, không tạo relationship với DimDate, DimRegion, DimChannel hoặc FactSales. Nếu nhiều nguồn có thời điểm hoàn tất khác nhau, mốc chung phải là ngày mà tất cả nguồn bắt buộc đều đã hoàn tất; nếu không thể xác định một mốc chung, cần quản lý watermark riêng cho từng nguồn.

Không dùng MAX(FactSales[OrderDate]) làm ngày hoàn tất nếu ngày không phát sinh giao dịch có thể bị hiểu nhầm là dữ liệu chưa đầy đủ. Ngày giao dịch lớn nhất và ngày dữ liệu đã hoàn tất là hai khái niệm khác nhau.

## 4. Measure doanh thu cơ sở

Tạo measure trong bảng FactSales:

```dax
Net Sales =
SUM ( FactSales[NetSalesVND] )
```

Measure cộng doanh thu trong filter context hiện tại. Khi người dùng chọn một vùng qua DimRegion hoặc kênh qua DimChannel, measure chỉ tính các giao dịch phù hợp; khi chọn một tháng, measure chịu bộ lọc ngày tương ứng.

## 5. Tính doanh thu tháng được chọn đến ngày dữ liệu hoàn tất

Tạo measure:

```dax
Net Sales Current Month Elapsed =
VAR SelectedMonthStart =
    SELECTEDVALUE ( DimDate[MonthStart] )
VAR DataThroughDate =
    MAX ( RefreshControl[DataThroughDate] )
RETURN
    IF (
        NOT HASONEVALUE ( DimDate[MonthStart] )
            || ISBLANK ( DataThroughDate )
            || DataThroughDate < SelectedMonthStart,
        BLANK (),
        VAR CurrentPeriodEnd =
            MIN (
                DataThroughDate,
                EOMONTH ( SelectedMonthStart, 0 )
            )
        RETURN
            CALCULATE (
                [Net Sales],
                FILTER (
                    ALL ( DimDate ),
                    DimDate[Date] >= SelectedMonthStart
                        && DimDate[Date] <= CurrentPeriodEnd
                )
            )
    )
```

Giải thích:

1. SELECTEDVALUE lấy MonthStart của tháng đang được chọn.
2. MAX lấy mốc dữ liệu hoàn tất từ bảng RefreshControl một dòng.
3. EOMONTH xác định ngày cuối tháng.
4. MIN chọn ngày sớm hơn giữa ngày dữ liệu hoàn tất và ngày cuối tháng.
5. FILTER(ALL(DimDate), ...) xóa bộ lọc hiện tại trên toàn Date table rồi áp dụng khoảng ngày từ đầu tháng đến ngày kết thúc đã xác định.
6. Các filter trên dimension khác như DimRegion hoặc DimChannel vẫn được giữ vì công thức chỉ thay bộ lọc của DimDate.

Với tháng 03/2026 và DataThroughDate = 12/03/2026, measure tính từ 01/03 đến hết 12/03.

## 6. Tính tháng trước với cùng số ngày đã qua

Tạo measure:

```dax
Net Sales Previous Month Same Elapsed Days =
VAR SelectedMonthStart =
    SELECTEDVALUE ( DimDate[MonthStart] )
VAR DataThroughDate =
    MAX ( RefreshControl[DataThroughDate] )
RETURN
    IF (
        NOT HASONEVALUE ( DimDate[MonthStart] )
            || ISBLANK ( DataThroughDate )
            || DataThroughDate < SelectedMonthStart,
        BLANK (),
        VAR CurrentPeriodEnd =
            MIN (
                DataThroughDate,
                EOMONTH ( SelectedMonthStart, 0 )
            )
        VAR ElapsedDays =
            DATEDIFF (
                SelectedMonthStart,
                CurrentPeriodEnd,
                DAY
            ) + 1
        VAR PreviousMonthStart =
            EDATE ( SelectedMonthStart, -1 )
        VAR PreviousMonthEnd =
            EOMONTH ( PreviousMonthStart, 0 )
        VAR PreviousPeriodEnd =
            MIN (
                PreviousMonthEnd,
                PreviousMonthStart + ElapsedDays - 1
            )
        RETURN
            CALCULATE (
                [Net Sales],
                FILTER (
                    ALL ( DimDate ),
                    DimDate[Date] >= PreviousMonthStart
                        && DimDate[Date] <= PreviousPeriodEnd
                )
            )
    )
```

Measure thực hiện các bước:

1. Tính số ngày đã qua của tháng được chọn, tính cả ngày đầu và ngày cuối.
2. Lùi một tháng từ MonthStart bằng EDATE.
3. Xác định ngày cuối tháng trước bằng EOMONTH.
4. Cộng cùng số ngày đã qua vào đầu tháng trước để tìm ngày kết thúc kỳ so sánh.
5. Dùng MIN để không vượt quá ngày cuối tháng trước.
6. Tính doanh thu trong khoảng tháng trước đã xác định, đồng thời giữ filter vùng, kênh và các dimension khác.

Với 12 ngày đã qua của tháng 3, kỳ so sánh là 01–12/02. Công thức không dùng toàn bộ tháng 2.

## 7. Tính chênh lệch và tỷ lệ tăng trưởng

Tạo hai measure:

```dax
Net Sales Change vs Previous =
VAR CurrentValue =
    [Net Sales Current Month Elapsed]
VAR PreviousValue =
    [Net Sales Previous Month Same Elapsed Days]
RETURN
    IF (
        ISBLANK ( CurrentValue ) || ISBLANK ( PreviousValue ),
        BLANK (),
        CurrentValue - PreviousValue
    )
```

```dax
Net Sales Change % vs Previous =
DIVIDE (
    [Net Sales Change vs Previous],
    [Net Sales Previous Month Same Elapsed Days]
)
```

Đặt measure chênh lệch ở định dạng Whole number/Currency VND và measure tăng trưởng ở định dạng Percentage với 2 chữ số thập phân.

DIVIDE trả BLANK nếu mẫu số bằng 0 hoặc blank khi không chỉ định kết quả thay thế. Điều này giúp tránh hiển thị tỷ lệ vô nghĩa khi kỳ trước không có doanh thu. Nếu nghiệp vụ muốn hiển thị một trạng thái riêng như "Không có cơ sở so sánh", hãy tạo measure trạng thái thay vì tự quy đổi tỷ lệ thành 0%.

Measure chênh lệch cũng trả BLANK nếu một trong hai kỳ không có dòng dữ liệu. Nếu có giao dịch hợp lệ với doanh thu bằng 0, SUM trả 0 và phép so sánh vẫn được thực hiện. Cách này phân biệt kỳ không có dữ liệu với kỳ có dữ liệu nhưng doanh thu bằng 0.

### 7.1. Hiển thị phạm vi ngày đang so sánh

Có thể tạo measure nhãn để người xem biết số ngày của hai kỳ:

```dax
Comparison Window Label =
VAR SelectedMonthStart =
    SELECTEDVALUE ( DimDate[MonthStart] )
VAR DataThroughDate =
    MAX ( RefreshControl[DataThroughDate] )
RETURN
    IF (
        NOT HASONEVALUE ( DimDate[MonthStart] )
            || ISBLANK ( DataThroughDate )
            || DataThroughDate < SelectedMonthStart,
        BLANK (),
        VAR CurrentPeriodEnd =
            MIN (
                DataThroughDate,
                EOMONTH ( SelectedMonthStart, 0 )
            )
        VAR ElapsedDays =
            DATEDIFF (
                SelectedMonthStart,
                CurrentPeriodEnd,
                DAY
            ) + 1
        VAR PreviousMonthStart =
            EDATE ( SelectedMonthStart, -1 )
        VAR PreviousMonthDays =
            DAY ( EOMONTH ( PreviousMonthStart, 0 ) )
        VAR PreviousDaysCompared =
            MIN ( ElapsedDays, PreviousMonthDays )
        RETURN
            FORMAT ( ElapsedDays, "0" )
                & " ngày hiện tại / "
                & FORMAT ( PreviousDaysCompared, "0" )
                & " ngày tháng trước"
    )
```

Với ví dụ tháng 3, nhãn hiển thị "12 ngày hiện tại / 12 ngày tháng trước". Nên đặt nhãn gần KPI so sánh để người xem hiểu rõ phạm vi.

## 8. Đối chiếu kết quả tháng 3 với tháng 2

Chọn duy nhất YearMonth = 2026-03. DataThroughDate là 12/03/2026.

| Chỉ tiêu | Kỳ hiện tại | Kỳ trước cùng số ngày |
| --- | --- | --- |
| Ngày bắt đầu | 01/03/2026 | 01/02/2026 |
| Ngày kết thúc | 12/03/2026 | 12/02/2026 |
| Số ngày lịch | 12 | 12 |
| Doanh thu | 600.000 | 500.000 |

Kết quả:

- Chênh lệch: 600.000 − 500.000 = **+100.000 VND**.
- Tăng trưởng: 100.000 / 500.000 = **+20,00%**.

Nếu so doanh thu 600.000 VND của 12 ngày tháng 3 với toàn bộ tháng 2 là 1.000.000 VND, kết quả sẽ là giảm 40%. Đó là phép so sánh hai khoảng có độ dài khác nhau, không phải kết quả của mẫu tính trong bài.

### 8.1. Đối chiếu theo vùng

Vì measure chỉ thay bộ lọc trên DimDate, filter vùng tiếp tục tác động lên cả hai kỳ:

| Vùng | 01–12/02 | 01–12/03 | Chênh lệch | Tăng trưởng |
| --- | ---: | ---: | ---: | ---: |
| Bắc | 300.000 | 320.000 | +20.000 | +6,67% |
| Nam | 150.000 | 180.000 | +30.000 | +20,00% |
| Trung | 50.000 | 100.000 | +50.000 | +100,00% |
| **Tổng** | **500.000** | **600.000** | **+100.000** | **+20,00%** |

Khi dùng Matrix theo DimRegion[RegionName], mỗi dòng có một filter vùng riêng. Hai measure doanh thu sẽ giữ filter đó nhưng tự thay khoảng ngày của từng kỳ.

Nếu chọn thêm kênh WEB qua DimChannel, kỳ 01–12/02 có 350.000 VND và kỳ 01–12/03 có 500.000 VND. Chênh lệch là **+150.000 VND**, tăng **42,86%**. Điều này xác nhận filter kênh được giữ nguyên trong cả hai measure.

## 9. Xử lý tháng có số ngày khác nhau

So sánh cùng số ngày đã qua có một giới hạn tự nhiên: tháng trước có thể ít ngày hơn số ngày đã qua của tháng đang chọn.

Ví dụ:

- Tháng 3 có 31 ngày; nếu dữ liệu hoàn tất đến 31/03, số ngày đã qua là 31.
- Tháng trước là tháng 2/2026 chỉ có 28 ngày.
- Không tồn tại ngày 29–31/02/2026, nên kỳ trước phải dừng ở 28/02.

Measure ở phần 6 dùng MIN để chặn ngày kết thúc tại ngày cuối tháng trước. Khi đó so sánh 31 ngày tháng 3 với 28 ngày tháng 2, và nhãn phạm vi sẽ cho biết "31 ngày hiện tại / 28 ngày tháng trước". Đây là so sánh gần nhất có thể trong lịch; cần ghi rõ giới hạn khi diễn giải.

Nếu doanh nghiệp yêu cầu so sánh cùng số **ngày làm việc** thay vì ngày lịch, không dùng DATEDIFF đơn thuần. Cần có cột IsWorkingDay hoặc thứ tự ngày làm việc trong Date table và đếm cùng số ngày làm việc ở hai kỳ.

## 10. Các lưu ý về filter context và dữ liệu

### 10.1. Vì sao dùng ALL(DimDate)?

Slicer YearMonth đang lọc toàn bộ Date table vào tháng được chọn. Khi tính kỳ trước, nếu chỉ thêm điều kiện ngày mà không xóa filter tháng hiện tại, bộ lọc tháng hiện tại có thể giao với khoảng ngày tháng trước và trả về blank.

`FILTER(ALL(DimDate), ...)` xóa các filter trên Date table rồi áp dụng khoảng ngày mới. Các filter vùng, sản phẩm, kênh hoặc dimension khác không bị xóa. Nếu mô hình có filter đặc biệt trên thuộc tính Date table như ngày làm việc hoặc ngày lễ và cần giữ thuộc tính đó, phải thiết kế cách áp dụng lại filter có chủ đích.

### 10.2. Chọn một tháng duy nhất

Measure dùng HASONEVALUE và SELECTEDVALUE trên DimDate[MonthStart]. Nếu người dùng chọn nhiều tháng hoặc không chọn tháng nào, measure trả BLANK thay vì tự lấy MAX rồi đưa ra kết quả có thể gây hiểu nhầm.

Sử dụng slicer YearMonth bật Single select. Nếu báo cáo cần so sánh nhiều tháng cùng lúc, hãy thiết kế measure theo từng hàng tháng hoặc dùng dimension tháng phù hợp, không bỏ guard này một cách tùy tiện.

### 10.3. DataThroughDate phải phản ánh độ đầy đủ

DataThroughDate là mốc dữ liệu đã hoàn tất, không phải ngày hệ thống hiện tại và cũng không nhất thiết là ngày có giao dịch cuối cùng. Nếu ETL chưa nạp hết dữ liệu ngày 12/03, không được đặt mốc hoàn tất là 12/03.

Với nhiều fact, ví dụ doanh thu và giao hàng, nếu KPI phụ thuộc cả hai nguồn thì ngày hoàn tất chung phải dựa trên nguồn chậm nhất. Nếu mỗi KPI phụ thuộc nguồn khác nhau, có thể cần watermark riêng cho từng measure.

### 10.4. Ngày và múi giờ

FactSales[OrderDate] và DimDate[Date] cần cùng kiểu Date. Nếu nguồn là datetime UTC nhưng báo cáo theo ngày Việt Nam, phải chuyển sang ngày nghiệp vụ theo múi giờ đã thống nhất trước khi tạo quan hệ. Nếu không, giao dịch gần nửa đêm có thể rơi vào ngày khác.

## 11. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Kỳ trước trả BLANK | Slicer chọn nhiều tháng hoặc không có một tháng duy nhất | Kiểm tra Single select và HASONEVALUE |
| Mẫu số kỳ trước là cả tháng | Công thức dùng EOMONTH mà không giới hạn số ngày đã qua | Kiểm tra PreviousPeriodEnd |
| Kỳ hiện tại vượt ngày dữ liệu hoàn tất | Dùng TODAY hoặc ngày cuối tháng thay cho DataThroughDate | Kiểm tra RefreshControl và watermark ETL |
| Chọn vùng làm kỳ hiện tại đúng nhưng kỳ trước sai | Measure xóa filter trên toàn model hoặc quan hệ vùng không đúng | Kiểm tra FILTER(ALL(DimDate)) và quan hệ DimRegion |
| Kết quả tháng trước rỗng | Filter YearMonth hiện tại chưa được xóa | Kiểm tra ALL(DimDate) trong CALCULATE |
| Tăng trưởng rất lớn khi kỳ trước bằng 0 | Không xác định được tỷ lệ phần trăm có cơ sở | Dùng DIVIDE và hiển thị trạng thái phù hợp |
| Ngày kết thúc kỳ sai một ngày | Quên tính bao gồm ngày đầu hoặc ngày cuối | Dùng DATEDIFF(..., DAY) + 1 |
| Ngày dữ liệu hoàn tất sai | Dùng MAX(OrderDate) thay watermark | Đối chiếu trạng thái ETL và độ đầy đủ nguồn |

Quy trình điều tra:

1. Xác nhận tháng duy nhất đang chọn.
2. Hiển thị DataThroughDate trên Card để kiểm tra mốc dữ liệu.
3. Kiểm tra ngày bắt đầu/kết thúc của kỳ hiện tại và kỳ trước.
4. Đối chiếu số ngày của hai kỳ.
5. So tổng doanh thu bằng bảng tính hoặc truy vấn nguồn.
6. Thử thêm filter vùng để xác nhận dimension khác vẫn được giữ.
7. Kiểm tra mẫu số kỳ trước có bị giới hạn bởi YearMonth hiện tại hay không.

## 12. Bài thực hành: so sánh tháng 3 chưa chốt với tháng 2

**Tình huống:** nhóm BI cần báo cáo doanh thu đến ngày dữ liệu hoàn tất 12/03/2026. Model có FactSales, DimDate, DimRegion, DimChannel và bảng điều khiển RefreshControl một dòng chứa DataThroughDate = 12/03/2026. Người quản lý chọn tháng 03/2026 và muốn so sánh với cùng số ngày đã qua của tháng trước.

**Yêu cầu:**

1. Nạp 14 dòng FactSales ở phần 2; kiểm tra OrderDate là Date và NetSalesVND là số nguyên.
2. Tạo DimDate có MonthStart và YearMonth; tạo quan hệ active tới FactSales.
3. Tạo DimRegion và DimChannel; tạo quan hệ one-to-many active tới FactSales.
4. Tạo RefreshControl với một dòng DataThroughDate = 12/03/2026, không tạo relationship.
5. Tạo slicer YearMonth bật Single select và chọn 2026-03.
6. Tạo measure Net Sales, Net Sales Current Month Elapsed và Net Sales Previous Month Same Elapsed Days.
7. Tạo measure chênh lệch, tỷ lệ tăng trưởng và nhãn số ngày so sánh.
8. Đặt các measure vào Card và Matrix theo vùng.
9. Đối chiếu kỳ 01–12/03 với 01–12/02 bằng phép cộng tay.
10. Thử chọn tháng 2 và giải thích vì sao measure phải so cả tháng 2 đến ngày cuối tháng với 28 ngày đầu tháng 1 khi DataThroughDate đã qua tháng 2.
11. Giải thích cách xử lý nếu chọn tháng 3 và dữ liệu hoàn tất đến 31/03, trong khi tháng trước chỉ có 28 ngày.

### 12.1. Phần tự đối chiếu

- DataThroughDate: **12/03/2026**.
- Kỳ hiện tại: **01–12/03/2026**, 12 ngày, doanh thu **600.000 VND**.
- Kỳ trước tương ứng: **01–12/02/2026**, 12 ngày, doanh thu **500.000 VND**.
- Chênh lệch: **+100.000 VND**.
- Tăng trưởng: **+20,00%**.
- Theo vùng: Bắc 300.000 → 320.000; Nam 150.000 → 180.000; Trung 50.000 → 100.000 VND.
- Nếu lọc kênh WEB, kỳ trước là **350.000 VND**, kỳ hiện tại là **500.000 VND**, tăng **+150.000 VND** tương đương **+42,86%**.
- Tháng 2 cả tháng có doanh thu 1.000.000 VND; đây không phải mẫu số phù hợp cho kỳ 12 ngày tháng 3.
- Nếu chọn tháng 2, kỳ hiện tại là 01–28/02 với doanh thu 1.000.000 VND; kỳ trước là 01–28/01 với doanh thu 400.000 VND.
- Khi chọn tháng 2, chênh lệch là **+600.000 VND** và tăng trưởng là **+150,00%**.
- Nếu tháng đang chọn có 31 ngày đã qua nhưng tháng trước chỉ có 28 ngày, kỳ trước được giới hạn đến ngày cuối tháng và nhãn so sánh phải thể hiện 31 ngày/28 ngày.

**Ghi nhớ:** So sánh tháng chưa chốt cần dùng cùng số ngày lịch đã qua, không lấy MTD chia cho toàn bộ tháng trước. Dùng mốc DataThroughDate được xác nhận từ quy trình nạp dữ liệu, chọn một tháng duy nhất, tính ngày kết thúc hiện tại và ngày kết thúc tháng trước có giới hạn theo EOMONTH. Khi thay filter trên DimDate bằng khoảng ngày mới, giữ các filter vùng và dimension khác; kiểm tra cả phạm vi ngày, tổng doanh thu và tỷ lệ tăng trưởng trước khi phát hành KPI.
