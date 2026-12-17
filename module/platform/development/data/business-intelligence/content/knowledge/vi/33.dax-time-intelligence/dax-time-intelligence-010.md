# Kiểm tra số liệu khi bộ lọc ngày vượt quá ngày cuối cùng có dữ liệu

Bảng lịch trong Power BI thường bao phủ cả những ngày chưa phát sinh giao dịch, để slicer và biểu đồ có trục thời gian liên tục. Vì vậy người dùng có thể chọn tháng hiện tại hoặc một khoảng ngày kéo dài tới tương lai, trong khi nguồn bán hàng mới chỉ được nạp đầy đủ đến một ngày trước đó.

Nếu báo cáo không nhận biết ranh giới dữ liệu, người xem có thể hiểu nhầm những ngày chưa được nạp là ngày có doanh thu bằng 0, so sánh một kỳ chưa hoàn tất với kỳ đầy đủ, hoặc đọc sai KPI tháng hiện tại. Cần xác định ngày dữ liệu đã hoàn tất, kiểm tra phạm vi ngày đang chọn và giới hạn các phép tính theo đúng mốc dữ liệu.

Bài học thuộc chương **Phân tích thời gian với DAX** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn phân biệt ngày giao dịch cuối cùng với ngày nguồn đã được xác nhận nạp đầy đủ, xây measure kiểm tra coverage, giới hạn doanh thu theo mốc dữ liệu và đối chiếu các kỳ MTD/YTD.

Sau bài học, người học có thể:

1. Phân biệt ngày giao dịch cuối cùng với ngày dữ liệu đã nạp đầy đủ.
2. Tính mốc ngày cuối cùng trong phân khúc hiện tại và mốc chung toàn báo cáo.
3. Dùng bảng kiểm soát nạp dữ liệu (data coverage/watermark) làm căn cứ xác định ngày đầy đủ.
4. Nhận diện bộ lọc ngày nằm trong, vượt một phần hoặc nằm hoàn toàn ngoài phạm vi dữ liệu.
5. Giới hạn measure để không tính những ngày sau ngày dữ liệu hoàn tất.
6. Phân biệt BLANK, 0 và ngày không có giao dịch trong phạm vi đã xác nhận.
7. Tính MTD/YTD đến ngày dữ liệu hoàn tất và so sánh cùng kỳ hợp lý.
8. Kiểm thử kết quả khi thay đổi slicer ngày, khu vực và nhóm sản phẩm.

## 1. Vấn đề: bảng lịch dài hơn dữ liệu thực tế

### 1.1. Vì sao Date dimension có thể chứa ngày tương lai?

Một Date dimension thường được tạo theo năm tài chính hoặc phạm vi báo cáo, ví dụ từ 01/01/2026 đến 31/12/2026. Bảng này có thể chứa ngày chưa có giao dịch, vì:

- Người dùng cần xem đủ các tháng trên slicer.
- Biểu đồ cần trục thời gian liên tục.
- Báo cáo có thể kết hợp dữ liệu thực tế với ngân sách hoặc dự báo.
- Một số KPI cần tính theo lịch, kể cả ngày không phát sinh giao dịch.

Việc Date dimension có ngày tương lai không phải lỗi. Vấn đề xuất hiện khi người dùng chọn ngày vượt quá phạm vi nguồn đã nạp nhưng báo cáo không hiển thị trạng thái coverage.

### 1.2. Ba mốc ngày cần phân biệt

| Mốc | Ý nghĩa | Cách xác định |
|---|---|---|
| **Ngày giao dịch cuối cùng** (Last Transaction Date) | Ngày lớn nhất có bản ghi trong fact theo ngữ cảnh đang xét | MAX(FactSales[OrderDate]) |
| **Ngày dữ liệu đã nạp đầy đủ** (Last Complete Data Date) | Ngày cuối cùng mà chủ nguồn/ETL xác nhận dữ liệu đã hoàn tất | Watermark từ quy trình nạp dữ liệu |
| **Ngày cuối đang chọn** (Selected Date End) | Ngày lớn nhất trong filter context hiện tại của Date dimension | MAX(DimDate[Date]) |

Ba mốc này không nhất thiết giống nhau.

Ví dụ, ngày 17/11 không có đơn hàng mới nhưng nguồn đã xác nhận dữ liệu đầy đủ đến hết ngày 17/11. Khi đó Last Transaction Date có thể là 15/11 hoặc 17/11 tùy phân khúc, còn Last Complete Data Date vẫn là 17/11. Ngày cuối đang chọn có thể là 30/11 vì người xem chọn cả tháng.

### 1.3. Vì sao không nên chỉ dùng MAX(FactSales[OrderDate])?

Ngày giao dịch cuối cùng hữu ích để kiểm tra độ mới của dữ liệu, nhưng không chứng minh nguồn đã hoàn tất nạp đến ngày đó. Ví dụ:

- Ngày 17/11 không có giao dịch.
- File bán hàng ngày 17/11 đã được nạp và đối soát đầy đủ.
- MAX(FactSales[OrderDate]) trả về 15/11.
- Watermark của nguồn xác nhận dữ liệu đầy đủ đến 17/11.

Nếu dùng ngày giao dịch cuối cùng làm cutoff, báo cáo sẽ bỏ mất hai ngày 16–17/11 dù nguồn đã hoàn tất. Ngược lại, nếu một giao dịch ngày 17/11 được nạp sớm nhưng batch còn thiếu các giao dịch khác, MAX(FactSales[OrderDate]) có thể khiến báo cáo hiểu nhầm kỳ đã hoàn tất.

Với báo cáo vận hành, ưu tiên watermark do ETL hoặc chủ nguồn xác nhận. Chỉ dùng MAX trên fact như một chỉ báo giao dịch cuối cùng hoặc giải pháp thay thế khi nguồn không cung cấp trạng thái hoàn tất.

## 2. Dữ liệu mẫu và mô hình

### 2.1. FactSales

Dùng bảng FactSales có một dòng cho mỗi giao dịch. Dữ liệu giả định thuộc tháng 11/2026, đơn vị tiền VND.

| SaleID | OrderDate | Region | ProductGroup | SalesAmount |
|---|---|---|---|---:|
| S001 | 01/11/2026 | North | Electronics | 100.000 |
| S002 | 05/11/2026 | South | Furniture | 150.000 |
| S003 | 08/11/2026 | North | Electronics | 200.000 |
| S004 | 10/11/2026 | South | Furniture | 120.000 |
| S005 | 12/11/2026 | North | Furniture | 80.000 |
| S006 | 15/11/2026 | South | Electronics | 170.000 |
| S007 | 17/11/2026 | North | Electronics | 90.000 |
| S008 | 15/11/2026 | South | Furniture | 110.000 |

Tổng doanh thu là **1.020.000 VND**. North có 470.000 VND, South có 550.000 VND. Giao dịch cuối cùng toàn fact là 17/11/2026; giao dịch cuối cùng của South là 15/11/2026.

### 2.2. Date dimension

Tạo DimDate liên tục từ 01/11/2026 đến 30/11/2026 để slicer có thể chọn toàn tháng:

~~~dax
DimDate =
ADDCOLUMNS (
    CALENDAR (
        DATE ( 2026, 11, 1 ),
        DATE ( 2026, 11, 30 )
    ),
    "Year", YEAR ( [Date] ),
    "MonthNumber", MONTH ( [Date] ),
    "MonthName", FORMAT ( [Date], "MMM" ),
    "YearMonth", FORMAT ( [Date], "YYYY-MM" )
)
~~~

Trong mô hình thật, phạm vi lịch nên bao phủ các năm lịch sử và kỳ tương lai cần báo cáo, không chỉ tháng ví dụ này. Đánh dấu DimDate là Date Table bằng cột Date; bảo đảm cột ngày duy nhất, liên tục, không rỗng và có kiểu Date.

Tạo quan hệ active 1:* từ DimDate[Date] tới FactSales[OrderDate], hướng lọc Single từ DimDate sang FactSales. Nếu fact lưu DateTime có giờ, tạo cột Date-only trước khi liên kết.

### 2.3. Bảng DataCoverage

Để xác định ngày dữ liệu đã hoàn tất, tạo một bảng kiểm soát độc lập với các trường như:

| SourceName | DataThroughDate | RefreshedAt | LoadStatus |
|---|---|---|---|
| Sales | 17/11/2026 | 18/11/2026 07:00 | SUCCESS |

DataThroughDate là ngày cuối cùng mà quy trình nạp đã xác nhận dữ liệu đầy đủ. RefreshedAt là thời điểm batch chạy; hai trường này có ý nghĩa khác nhau. Trong bài này, DataCoverage là bảng lịch sử, mỗi lần chạy ghi một dòng: lần thành công lưu DataThroughDate và LoadStatus = SUCCESS; lần lỗi ghi LoadStatus = FAILED và không đẩy watermark lên ngày mới. Measure lấy MAX(DataThroughDate) trong các dòng SUCCESS, nhờ đó một lần chạy lỗi mới hơn không xóa mất mốc hoàn tất gần nhất.

Trong bài thực hành, DataCoverage là bảng rời (disconnected table), không tạo relationship với DimDate, DimRegion hoặc FactSales. Trong hệ thống thật, bảng này nên được cập nhật tự động từ ETL/orchestration sau khi kiểm tra batch thành công; không nhập watermark thủ công theo ngày hiện tại. Nếu hệ thống chỉ lưu một dòng trạng thái hiện tại cho mỗi nguồn, hãy tách LastSuccessfulDataThroughDate khỏi LatestRunStatus để lần chạy lỗi vẫn giữ được watermark thành công trước đó.

### 2.4. Tổng kiểm soát

| Phạm vi | Số giao dịch | Sales |
|---|---:|---:|
| Toàn bộ FactSales | 8 | **1.020.000 VND** |
| North | 4 | **470.000 VND** |
| South | 4 | **550.000 VND** |
| Từ 10/11 đến 17/11 | 5 | **570.000 VND** |
| Sau 17/11 | 0 | Chưa có dữ liệu trong mẫu |

DataCoverage xác nhận dữ liệu đầy đủ đến 17/11/2026. Do đó, bộ lọc 01–30/11 vượt phạm vi dữ liệu ở phần 18–30/11; bộ lọc 18–30/11 nằm hoàn toàn sau ngày dữ liệu hoàn tất.

## 3. Measure cơ sở và các mốc ngày

### 3.1. Measure doanh thu

~~~dax
Sales =
SUM ( FactSales[SalesAmount] )
~~~

Measure này trả về doanh thu theo filter context hiện tại. Nếu không có giao dịch phù hợp, SUM thường trả về BLANK; nếu có giao dịch nhưng tổng giá trị thực sự bằng 0, kết quả là 0.

### 3.2. Ngày giao dịch cuối cùng trong phân khúc hiện tại

~~~dax
Last Transaction Date (Current Segment) =
CALCULATE (
    MAX ( FactSales[OrderDate] ),
    REMOVEFILTERS ( DimDate )
)
~~~

Measure xóa bộ lọc từ DimDate để tìm ngày giao dịch lớn nhất trong phân khúc đang xét, nhưng vẫn giữ các bộ lọc khác như Region và ProductGroup.

Với bộ dữ liệu mẫu:

- Không lọc Region: 17/11/2026.
- Region = North: 17/11/2026.
- Region = South: 15/11/2026.

Đây là ngày có giao dịch cuối cùng trong phân khúc, không phải cam kết nguồn đã hoàn tất dữ liệu đến ngày đó.

### 3.3. Ngày giao dịch cuối cùng trên toàn bộ các phân khúc

Nếu cần một mốc giao dịch chung, bỏ bộ lọc từ các dimension đang chia fact:

~~~dax
Last Transaction Date (All Regions and Products) =
CALCULATE (
    MAX ( FactSales[OrderDate] ),
    REMOVEFILTERS ( DimDate ),
    REMOVEFILTERS ( DimRegion ),
    REMOVEFILTERS ( DimProductGroup )
)
~~~

Ví dụ này bỏ filter ngày, khu vực và nhóm sản phẩm. Nếu mô hình có thêm dimension như Channel, Customer hoặc Status, cần quyết định có bỏ các bộ lọc đó hay không và bổ sung REMOVEFILTERS tương ứng. Measure vẫn chịu Row-Level Security; DAX không dùng REMOVEFILTERS để vượt qua RLS.

### 3.4. Ngày dữ liệu đã hoàn tất từ watermark

~~~dax
Last Complete Data Date =
CALCULATE (
    MAX ( DataCoverage[DataThroughDate] ),
    REMOVEFILTERS ( DataCoverage ),
    DataCoverage[SourceName] = "Sales",
    DataCoverage[LoadStatus] = "SUCCESS"
)
~~~

Measure lấy watermark mới nhất đã xác nhận thành công của nguồn Sales. Vì DataCoverage là bảng rời, các slicer ngày, khu vực và nhóm sản phẩm không làm thay đổi ngày coverage.

Trong hệ thống có nhiều nguồn, dùng SourceName hoặc SourceKey đúng với fact đang đo. Nếu mỗi phân vùng dữ liệu có watermark riêng, phải xác định quy tắc tổng hợp coverage trước khi dùng một ngày chung.

### 3.5. Ngày cuối đang được chọn

~~~dax
Selected Date End =
MAX ( DimDate[Date] )
~~~

Có thể thêm ngày đầu:

~~~dax
Selected Date Start =
MIN ( DimDate[Date] )
~~~

Khi slicer chọn toàn tháng 11, Selected Date Start = 01/11/2026 và Selected Date End = 30/11/2026. Nếu visual đặt từng ngày trên trục, hai measure phản ánh ngày của từng điểm dữ liệu trong visual.

## 4. Kiểm tra phạm vi ngày được chọn

### 4.1. Measure trạng thái coverage

~~~dax
Date Coverage Status =
VAR CutoffDate =
    [Last Complete Data Date]
VAR StartDate =
    MIN ( DimDate[Date] )
VAR EndDate =
    MAX ( DimDate[Date] )
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( CutoffDate ),
            "Chưa có mốc dữ liệu đã xác nhận",
        ISBLANK ( StartDate ) || ISBLANK ( EndDate ),
            "Chưa có ngày được chọn",
        StartDate > CutoffDate,
            "Khoảng chọn nằm sau ngày dữ liệu đầy đủ "
                & FORMAT ( CutoffDate, "dd/MM/yyyy" ),
        EndDate > CutoffDate,
            "Dữ liệu đầy đủ đến "
                & FORMAT ( CutoffDate, "dd/MM/yyyy" )
                & "; phần ngày sau mốc này chưa được xác nhận",
        "Khoảng chọn nằm trong phạm vi dữ liệu đầy đủ đến "
            & FORMAT ( CutoffDate, "dd/MM/yyyy" )
    )
~~~

Measure chia phạm vi thành ba trường hợp:

- **Trong phạm vi:** ngày cuối được chọn không vượt cutoff.
- **Vượt một phần:** ngày đầu nằm trước hoặc bằng cutoff nhưng ngày cuối nằm sau cutoff.
- **Vượt hoàn toàn:** ngày đầu đã sau cutoff.

Đặt Date Coverage Status vào Card hoặc một visual thông báo ở đầu trang báo cáo. Khi không có watermark hợp lệ, hiển thị trạng thái chưa xác nhận thay vì giả định dữ liệu đã cập nhật đến ngày hiện tại.

### 4.2. Tách ngày giao dịch cuối cùng và ngày coverage trong báo cáo

Có thể hiển thị hai Card riêng:

- **Last Transaction Date:** ngày fact có giao dịch gần nhất trong phân khúc.
- **Last Complete Data Date:** ngày nguồn xác nhận đã nạp đầy đủ.

Ví dụ khi chọn South:

- Last Transaction Date (Current Segment) = 15/11/2026.
- Last Complete Data Date = 17/11/2026.

Không có giao dịch South vào ngày 16–17/11 không có nghĩa dữ liệu South bị thiếu; nguồn có thể đã hoàn tất và thực sự không phát sinh giao dịch trong hai ngày đó.

## 5. Giới hạn doanh thu theo ngày dữ liệu đã hoàn tất

### 5.1. Measure chỉ tính các ngày nằm trong coverage

~~~dax
Sales Through Complete Date =
VAR CutoffDate =
    [Last Complete Data Date]
VAR SelectedStart =
    MIN ( DimDate[Date] )
RETURN
    IF (
        ISBLANK ( CutoffDate )
            || ISBLANK ( SelectedStart )
            || SelectedStart > CutoffDate,
        BLANK (),
        CALCULATE (
            [Sales],
            KEEPFILTERS (
                DimDate[Date] <= CutoffDate
            )
        )
    )
~~~

Measure giữ các ngày đã được người dùng chọn và giao chúng với điều kiện Date <= CutoffDate:

- Chọn 01–30/11: chỉ tính 01–17/11.
- Chọn 10–30/11: chỉ tính 10–17/11.
- Chọn 18–30/11: trả về BLANK vì toàn bộ khoảng chọn nằm sau cutoff.
- Nếu visual có từng ngày trên trục, ngày 18–30/11 không hiển thị doanh thu từ measure này.

KEEPFILTERS quan trọng vì điều kiện cutoff cần giao với bộ lọc ngày hiện tại. Nếu dùng một điều kiện ngày thay thế bộ lọc hiện tại, kết quả có thể bỏ qua khoảng ngày mà người dùng đã chọn.

### 5.2. Vì sao cần kiểm tra ngày đầu trước khi tính?

Nếu người dùng chỉ chọn 18–30/11, điều kiện Date <= 17/11 có thể tạo tập ngày rỗng. Measure trả BLANK tự nhiên, nhưng kiểm tra SelectedStart > Cutoff giúp thể hiện rõ rằng toàn bộ lựa chọn nằm ngoài phạm vi dữ liệu.

Nếu không có watermark, measure cũng trả BLANK. Không tự dùng TODAY() thay watermark, vì ngày hiện tại không chứng minh batch đã nạp xong.

### 5.3. Hiển thị 0 cho ngày không có giao dịch nhưng vẫn nằm trong coverage

Trong một số biểu đồ, doanh nghiệp muốn ngày đã được xác nhận đầy đủ nhưng không có giao dịch hiển thị 0. Có thể tạo measure riêng:

~~~dax
Sales Through Complete Date (Show Zero) =
VAR CutoffDate =
    [Last Complete Data Date]
VAR SelectedStart =
    MIN ( DimDate[Date] )
VAR Amount =
    [Sales Through Complete Date]
RETURN
    IF (
        ISBLANK ( CutoffDate )
            || ISBLANK ( SelectedStart )
            || SelectedStart > CutoffDate,
        BLANK (),
        COALESCE ( Amount, 0 )
    )
~~~

Measure chỉ chuyển BLANK thành 0 trong phạm vi coverage. Ngày sau cutoff vẫn là BLANK, giúp phân biệt:

- **0:** ngày nằm trong phạm vi đã xác nhận nhưng không phát sinh giao dịch.
- **BLANK:** chưa có dữ liệu hoặc ngày nằm ngoài phạm vi đã xác nhận.

Không thay measure Sales gốc bằng COALESCE trên toàn bộ lịch, vì khi đó ngày tương lai chưa được nạp cũng có thể hiển thị 0 và gây hiểu nhầm.

### 5.4. Đếm giao dịch để kiểm tra chéo

~~~dax
Transaction Count =
COUNTROWS ( FactSales )
~~~

Có thể tạo thêm measure đếm giao dịch trong coverage:

~~~dax
Transactions Through Complete Date =
VAR CutoffDate =
    [Last Complete Data Date]
VAR SelectedStart =
    MIN ( DimDate[Date] )
RETURN
    IF (
        ISBLANK ( CutoffDate )
            || ISBLANK ( SelectedStart )
            || SelectedStart > CutoffDate,
        BLANK (),
        CALCULATE (
            [Transaction Count],
            KEEPFILTERS (
                DimDate[Date] <= CutoffDate
            )
        )
    )
~~~

Dùng cả Sales và Transaction Count để phân biệt ngày có giao dịch giá trị 0 với ngày không có dòng fact.

## 6. Tính MTD/YTD đến ngày dữ liệu hoàn tất

Khi tháng hiện tại mới được nạp một phần, MTD/YTD phải kết thúc tại ngày coverage. Nếu so sánh doanh thu thực tế đến 17/11 với cả tháng 11 năm trước, kết quả sẽ không cùng phạm vi thời gian.

### 6.1. Sales MTD through complete date

~~~dax
Sales MTD Through Complete Date =
VAR CutoffDate =
    [Last Complete Data Date]
VAR SelectedEnd =
    MAX ( DimDate[Date] )
VAR EffectiveEnd =
    MIN ( SelectedEnd, CutoffDate )
VAR SelectedStart =
    MIN ( DimDate[Date] )
RETURN
    IF (
        ISBLANK ( CutoffDate )
            || ISBLANK ( SelectedEnd )
            || SelectedStart > CutoffDate,
        BLANK (),
        CALCULATE (
            [Sales],
            REMOVEFILTERS ( DimDate ),
            DATESBETWEEN (
                DimDate[Date],
                DATE (
                    YEAR ( EffectiveEnd ),
                    MONTH ( EffectiveEnd ),
                    1
                ),
                EffectiveEnd
            )
        )
    )
~~~

Nếu người dùng chọn tháng 11/2026 và cutoff là 17/11, EffectiveEnd là 17/11. Measure tính từ 01/11 đến 17/11. Nếu người dùng chọn riêng khoảng 18–30/11, measure trả BLANK vì SelectedStart đã vượt cutoff.

MTD có định nghĩa từ đầu tháng đến ngày cuối hiệu lực; vì vậy nó có thể mở rộng về đầu tháng dù slicer chỉ chọn một phần tháng. Nếu yêu cầu nghiệp vụ là giữ chính xác khoảng ngày tùy chọn thay vì MTD chuẩn, dùng Sales Through Complete Date ở mục 5.1.

### 6.2. Sales YTD through complete date

~~~dax
Sales YTD Through Complete Date =
VAR CutoffDate =
    [Last Complete Data Date]
VAR SelectedEnd =
    MAX ( DimDate[Date] )
VAR EffectiveEnd =
    MIN ( SelectedEnd, CutoffDate )
VAR SelectedStart =
    MIN ( DimDate[Date] )
RETURN
    IF (
        ISBLANK ( CutoffDate )
            || ISBLANK ( SelectedEnd )
            || SelectedStart > CutoffDate,
        BLANK (),
        CALCULATE (
            [Sales],
            REMOVEFILTERS ( DimDate ),
            DATESBETWEEN (
                DimDate[Date],
                DATE ( YEAR ( EffectiveEnd ), 1, 1 ),
                EffectiveEnd
            )
        )
    )
~~~

YTD tính từ đầu năm tới ngày hiệu lực. Với dữ liệu ví dụ chỉ có tháng 11, kết quả bằng doanh thu từ 01–17/11; trong dữ liệu lịch sử nhiều tháng, measure sẽ cộng từ 01/01 đến cutoff của năm đó.

### 6.3. So sánh cùng kỳ năm trước

Khi so sánh YTD, dùng cùng ngày kết thúc tương ứng của năm trước. Ví dụ dữ liệu năm hiện tại đầy đủ đến 17/11/2026 thì kỳ so sánh là 01/01–17/11/2025.

~~~dax
Sales YTD Prior Year Through Complete Date =
VAR CutoffDate =
    [Last Complete Data Date]
VAR SelectedEnd =
    MAX ( DimDate[Date] )
VAR EffectiveEnd =
    MIN ( SelectedEnd, CutoffDate )
VAR SelectedStart =
    MIN ( DimDate[Date] )
VAR PriorYearEnd =
    EDATE ( EffectiveEnd, -12 )
RETURN
    IF (
        ISBLANK ( CutoffDate )
            || ISBLANK ( SelectedEnd )
            || SelectedStart > CutoffDate,
        BLANK (),
        CALCULATE (
            [Sales],
            REMOVEFILTERS ( DimDate ),
            DATESBETWEEN (
                DimDate[Date],
                DATE ( YEAR ( PriorYearEnd ), 1, 1 ),
                PriorYearEnd
            )
        )
    )
~~~

Cần bảo đảm DimDate bao phủ cả năm trước và FactSales có dữ liệu lịch sử. Với năm nhuận hoặc ngày 29/02, EDATE xử lý ngày tương ứng theo quy tắc lịch; nếu doanh nghiệp dùng lịch tài chính 4-4-5 hoặc kỳ so sánh đặc thù, cần thay logic ngày tương ứng bằng fiscal calendar đã thống nhất.
## 7. Đưa trạng thái coverage lên báo cáo

### 7.1. Bố trí visual

Một trang báo cáo doanh thu theo thời gian có thể bố trí:

- **Card 1 — Sales Through Complete Date:** doanh thu trong phạm vi đã xác nhận.
- **Card 2 — Last Complete Data Date:** ngày cuối nguồn xác nhận đầy đủ.
- **Card 3 — Last Transaction Date:** ngày có giao dịch gần nhất trong phân khúc.
- **Card 4 — Date Coverage Status:** thông báo khoảng chọn có vượt cutoff hay không.
- **Line chart:** Sales Through Complete Date (Show Zero) theo DimDate[Date].
- **Slicers:** Year/Month/Date, Region và ProductGroup.

Đặt trạng thái coverage gần slicer ngày để người xem nhìn thấy ngay khi chọn tháng chưa hoàn tất. Có thể dùng tiêu đề động để ghi rõ “Dữ liệu đầy đủ đến 17/11/2026”.

### 7.2. Cấu hình trục thời gian

Trong biểu đồ theo ngày:

1. Dùng DimDate[Date] trên trục, không dùng FactSales[OrderDate].
2. Bật Show items with no data nếu cần hiển thị cả ngày không phát sinh giao dịch.
3. Dùng measure Show Zero để ngày không có giao dịch trong coverage hiển thị 0.
4. Giữ BLANK cho ngày sau cutoff để không biến dữ liệu chưa nạp thành số 0.
5. Nếu không muốn hiển thị ngày tương lai, thêm visual-level filter bằng measure coverage hoặc lọc trục tới cutoff.

Không ẩn các ngày trống một cách máy móc. Ngày trống có thể là ngày đã được xác nhận nhưng không có giao dịch, ngày ngoài phạm vi dữ liệu, hoặc ngày nguồn chưa nạp; ba trường hợp này có ý nghĩa khác nhau.

### 7.3. Tiêu đề động thể hiện cutoff

~~~dax
Sales Chart Title =
VAR CutoffDate =
    [Last Complete Data Date]
RETURN
    IF (
        ISBLANK ( CutoffDate ),
        "Doanh thu — chưa có mốc dữ liệu xác nhận",
        "Doanh thu — dữ liệu đầy đủ đến "
            & FORMAT ( CutoffDate, "dd/MM/yyyy" )
    )
~~~

Dùng measure trong Title → fx của visual. Tiêu đề động nhắc người xem về ngày dữ liệu đã hoàn tất, kể cả khi slicer vẫn cho chọn cả tháng.

### 7.4. Không trộn Actual với Forecast

Nếu báo cáo có cả thực tế và dự báo:

- Actual chỉ tính đến DataThroughDate.
- Forecast bắt đầu từ ngày tiếp theo hoặc theo quy tắc forecast đã phê duyệt.
- Đánh dấu rõ series Actual và Forecast.
- Không cộng forecast vào measure Sales thực tế.
- Không diễn giải ngày sau cutoff là doanh thu thực tế bằng 0.

Nếu có ngân sách hoặc forecast trong cùng fact, cần có Scenario/Version dimension hoặc measure riêng để người xem phân biệt loại số liệu.

## 8. Quản lý watermark trong quy trình nạp dữ liệu

### 8.1. Cập nhật watermark sau khi kiểm tra batch

Một quy trình nạp dữ liệu nên:

1. Nhận dữ liệu từ nguồn.
2. Nạp các file/batch/partition cần thiết.
3. Kiểm tra schema, số dòng, khóa trùng, tổng kiểm soát và lỗi.
4. Chạy các bước đối soát theo quy tắc nghiệp vụ.
5. Chỉ khi tất cả kiểm tra bắt buộc đạt, cập nhật DataThroughDate.
6. Ghi RefreshedAt, LoadStatus, SourceName và batch/run identifier.
7. Publish/refresh semantic model rồi kiểm tra lại kết quả.

Nếu batch thất bại hoặc chỉ nạp được một phần, không đẩy watermark vượt ngày cuối cùng đã hoàn tất. Timestamp refresh mới không đồng nghĩa dữ liệu nghiệp vụ mới đã đầy đủ.

### 8.2. Watermark theo nguồn và nhiều fact table

Một dashboard có thể kết hợp Sales, Inventory và Returns. Mỗi nguồn có tiến độ nạp khác nhau:

| SourceName | DataThroughDate | LoadStatus |
|---|---|---|
| Sales | 17/11/2026 | SUCCESS |
| Inventory | 16/11/2026 | SUCCESS |
| Returns | 15/11/2026 | SUCCESS |

Nếu một KPI kết hợp cả ba nguồn và yêu cầu chúng cùng đầy đủ, cutoff chung phải là ngày nhỏ nhất trong các nguồn bắt buộc: **15/11/2026**. Nếu KPI chỉ dùng Sales, có thể dùng cutoff Sales là 17/11/2026.

Ví dụ measure cho ngày coverage chung của ba nguồn:

~~~dax
Common Complete Data Date =
VAR SalesDate =
    CALCULATE (
        MAX ( DataCoverage[DataThroughDate] ),
        REMOVEFILTERS ( DataCoverage ),
        DataCoverage[SourceName] = "Sales",
        DataCoverage[LoadStatus] = "SUCCESS"
    )
VAR InventoryDate =
    CALCULATE (
        MAX ( DataCoverage[DataThroughDate] ),
        REMOVEFILTERS ( DataCoverage ),
        DataCoverage[SourceName] = "Inventory",
        DataCoverage[LoadStatus] = "SUCCESS"
    )
VAR ReturnsDate =
    CALCULATE (
        MAX ( DataCoverage[DataThroughDate] ),
        REMOVEFILTERS ( DataCoverage ),
        DataCoverage[SourceName] = "Returns",
        DataCoverage[LoadStatus] = "SUCCESS"
    )
RETURN
    IF (
        ISBLANK ( SalesDate )
            || ISBLANK ( InventoryDate )
            || ISBLANK ( ReturnsDate ),
        BLANK (),
        MIN (
            SalesDate,
            MIN ( InventoryDate, ReturnsDate )
        )
    )
~~~

Nếu một nguồn bắt buộc không có watermark thành công, measure trả BLANK thay vì dùng ngày của nguồn khác để giả định mọi dữ liệu đã hoàn tất. Trong hệ thống lớn, nên quản lý danh sách nguồn bắt buộc bằng metadata và thực hiện phép MIN trên tập nguồn đã được phê duyệt.

### 8.3. Watermark theo partition hoặc đơn vị vận hành

Nếu ETL nạp theo ngày, cửa hàng, vùng hoặc partition, một số partition có thể chậm hơn. MAX(DataThroughDate) của một partition không chứng minh mọi partition đã hoàn tất.

Các cách quản lý:

- Ghi watermark theo từng partition và xác định tập partition bắt buộc.
- Chỉ công bố cutoff chung khi mọi partition cần thiết đã đạt.
- Dùng MIN của các watermark hợp lệ nếu quy tắc nghiệp vụ yêu cầu tất cả partition cùng hoàn tất.
- Nếu báo cáo chỉ phục vụ một vùng, dùng watermark riêng của vùng đó khi được quản trị dữ liệu xác nhận.

Không dùng ngày lớn nhất của một vùng nhanh nhất làm cutoff chung cho toàn bộ báo cáo nếu các vùng khác chưa nạp xong.

### 8.4. Dữ liệu đến muộn và điều chỉnh hồi tố

Một batch mới có thể bổ sung giao dịch cho ngày đã qua hoặc sửa dữ liệu lịch sử. Khi đó:

- DataThroughDate có thể giữ nguyên nhưng số liệu của các ngày trước cutoff thay đổi.
- RefreshedAt thay đổi để ghi nhận lần cập nhật mới.
- Ghi batch/run ID và trạng thái đối soát để truy vết.
- Nếu dữ liệu lịch sử chưa ổn định, cần phân biệt “đã nạp” với “đã chốt sổ”.
- Với báo cáo tài chính, dùng ngày chốt sổ hoặc trạng thái kỳ đã đóng thay cho watermark nạp kỹ thuật nếu nghiệp vụ yêu cầu.

Watermark phải phản ánh đúng định nghĩa đầy đủ đã thống nhất, không chỉ việc một file đã được đọc vào Power BI.

## 9. Khác biệt giữa cutoff toàn cục và cutoff theo phân khúc

### 9.1. Cutoff toàn cục

Last Complete Data Date từ DataCoverage thể hiện phạm vi dữ liệu đã được nguồn xác nhận. Nó thường không thay đổi khi người dùng lọc Region hoặc ProductGroup.

Ví dụ: dữ liệu Sales đầy đủ đến 17/11 cho toàn hệ thống. Khi chọn South, ngày giao dịch cuối cùng có thể là 15/11, nhưng coverage vẫn là 17/11 nếu nguồn xác nhận South không có giao dịch trong ngày 16–17.

### 9.2. Ngày giao dịch cuối trong phân khúc

Last Transaction Date (Current Segment) thay đổi theo Region/ProductGroup vì nó tính MAX của fact sau khi bỏ riêng bộ lọc DimDate. Dùng nó để phát hiện phân khúc lâu chưa phát sinh giao dịch, không dùng thay watermark toàn nguồn.

Ví dụ:

| Filter context | Last Transaction Date | Last Complete Data Date |
|---|---|---|
| Toàn hệ thống | 17/11/2026 | 17/11/2026 |
| North | 17/11/2026 | 17/11/2026 |
| South | 15/11/2026 | 17/11/2026 |

Nếu South không phát sinh giao dịch ngày 16–17, đó có thể là hoạt động kinh doanh bình thường. Chỉ kết luận thiếu dữ liệu khi watermark, kiểm tra nguồn hoặc quy tắc kỳ vọng giao dịch cho thấy batch chưa đầy đủ.

### 9.3. RLS và phạm vi người xem

Row-Level Security có thể khiến người dùng chỉ nhìn thấy một phần FactSales. Khi đó Last Transaction Date (Current Segment) phản ánh dữ liệu mà người dùng được phép xem. Một watermark toàn nguồn có thể cho biết batch đã hoàn tất đến ngày nào, nhưng không tiết lộ các dòng bị RLS ẩn.

Không dùng REMOVEFILTERS để cố vượt RLS. Nếu báo cáo cần hiển thị coverage riêng cho từng vùng, cung cấp watermark phân vùng đã được phê duyệt và áp dụng quyền tương ứng.





## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Ngày cuối dữ liệu luôn là hôm nay | Dùng TODAY() thay cho watermark | Lấy ngày hoàn tất từ ETL/DataCoverage |
| Last Transaction Date thấp hơn coverage | Có ngày hoàn tất nhưng không phát sinh giao dịch | Hiển thị hai mốc riêng; không tự kết luận thiếu dữ liệu |
| Bộ lọc tháng vượt cutoff vẫn hiện 0 cho cả tháng | COALESCE được áp dụng trên toàn bộ lịch | Chỉ chuyển BLANK thành 0 khi ngày nằm trong coverage |
| Chọn ngày sau cutoff nhưng Card vẫn có số | Measure Sales gốc không giới hạn theo watermark | Dùng measure Through Complete Date cho KPI yêu cầu cutoff |
| Chọn 18–30/11 nhưng measure trả số liệu tháng trước | Measure bỏ bộ lọc ngày quá rộng hoặc không kiểm tra SelectedStart | Kiểm tra SelectedStart và phạm vi REMOVEFILTERS |
| Chọn 10–30/11 nhưng doanh thu không bị cắt ở 17/11 | Thiếu KEEPFILTERS hoặc cutoff chưa đúng | Giao lựa chọn hiện tại với điều kiện Date <= CutoffDate |
| MTD/YTD bị giới hạn trong tháng đang chọn | Bộ lọc YearMonth còn tác động khi tạo dải ngày MTD/YTD | Lưu EffectiveEnd trước, rồi REMOVEFILTERS(DimDate) và áp dụng DATESBETWEEN |
| MTD/YTD tính cả ngày sau cutoff | Chưa giới hạn EffectiveEnd theo watermark | Dùng MIN(SelectedEnd, CutoffDate) |
| Kỳ năm trước so sánh với cả năm/tháng đầy đủ | Hai kỳ có ngày kết thúc khác nhau | Dùng cùng ngày kết thúc tương ứng ở năm trước |
| South có Last Transaction Date sớm hơn North | Phân khúc không phát sinh giao dịch ở những ngày sau | Kiểm tra watermark chung hoặc watermark vùng trước khi kết luận |
| Watermark nhảy qua ngày batch lỗi | ETL cập nhật DataThroughDate trước khi đối soát xong | Chỉ cập nhật sau khi tất cả kiểm tra bắt buộc thành công |
| Một nguồn mới cập nhật, nguồn khác còn cũ | KPI kết hợp nhiều nguồn nhưng chỉ dùng cutoff của nguồn nhanh nhất | Dùng cutoff chung theo MIN của các nguồn bắt buộc |
| Người dùng khác thấy ngày cuối khác nhau | RLS giới hạn dữ liệu fact theo quyền | Xác định measure phản ánh dữ liệu được phép xem và thiết kế watermark theo quyền |

### 10.1. Phân biệt ba kiểu kết quả

Khi kiểm tra một ngày trong biểu đồ, hãy hỏi:

1. Ngày đó có nằm trong coverage đã xác nhận không?
2. Ngày đó có giao dịch trong filter context hiện tại không?
3. Nếu có giao dịch, tổng giá trị có thực sự bằng 0 không?

| Trạng thái | Sales gốc | Sales Through Complete Date (Show Zero) |
|---|---:|---:|
| Trong coverage, có giao dịch | Giá trị thực | Giá trị thực |
| Trong coverage, không có giao dịch | BLANK | 0 |
| Trong coverage, có giao dịch tổng bằng 0 | 0 | 0 |
| Sau cutoff | BLANK nếu không có dòng fact | BLANK |
| Không có watermark hợp lệ | Có thể vẫn có số từ fact | BLANK |

Không suy ra dữ liệu đầy đủ chỉ từ việc measure Sales trả về BLANK hoặc 0. Trạng thái coverage phải đến từ watermark đã xác nhận.

### 10.2. Trình tự chẩn đoán

1. Xác định visual đang dùng DimDate hay cột ngày trực tiếp từ FactSales.
2. Kiểm tra ngày đầu/cuối đang chọn.
3. Kiểm tra Last Complete Data Date và LoadStatus.
4. Kiểm tra Last Transaction Date trong phân khúc để hiểu độ mới giao dịch.
5. Xác minh DataThroughDate chỉ được cập nhật sau batch thành công.
6. Kiểm tra measure có giữ lựa chọn ngày bằng KEEPFILTERS không.
7. Kiểm tra MTD/YTD đã giới hạn EffectiveEnd và loại bộ lọc Date dimension trước khi áp dải ngày chưa.
8. Đối chiếu số dòng và tổng tiền với nguồn dữ liệu.

## 11. Checklist nghiệm thu

### 11.1. Nguồn và watermark

- [ ] Đã phân biệt Last Transaction Date và Last Complete Data Date.
- [ ] DataCoverage có SourceName, DataThroughDate, RefreshedAt và LoadStatus.
- [ ] Watermark thể hiện ngày đã hoàn tất, không phải ngày chạy refresh.
- [ ] Watermark chỉ cập nhật sau khi batch và đối soát đạt.
- [ ] Các nguồn/partition bắt buộc có cutoff rõ ràng.
- [ ] Nếu thiếu watermark hoặc batch lỗi, báo cáo không tự giả định ngày hiện tại là ngày đầy đủ.

### 11.2. Mô hình và measure

- [ ] DimDate liên tục, duy nhất, được Mark as date table.
- [ ] Quan hệ DimDate → FactSales đúng cột ngày, kiểu Date và hướng lọc.
- [ ] Slicer và trục thời gian dùng cột từ DimDate.
- [ ] Date Coverage Status phân biệt trong phạm vi, vượt một phần và vượt hoàn toàn.
- [ ] Sales Through Complete Date giữ lựa chọn ngày bằng KEEPFILTERS.
- [ ] Ngày sau cutoff vẫn BLANK.
- [ ] Measure Show Zero chỉ hiển thị 0 trong coverage.
- [ ] MTD/YTD kết thúc tại EffectiveEnd.
- [ ] Kỳ so sánh năm trước dùng ngày kết thúc tương ứng.
- [ ] RLS và phạm vi người xem được đánh giá.

### 11.3. Visual và đối soát

- [ ] Card hiển thị ngày coverage và trạng thái dữ liệu.
- [ ] Ngày không có giao dịch trong coverage được phân biệt với ngày chưa nạp.
- [ ] Slicer toàn tháng không làm ngày sau cutoff bị hiểu thành doanh thu bằng 0.
- [ ] Lựa chọn nằm hoàn toàn sau cutoff trả BLANK hoặc thông báo phù hợp.
- [ ] Tổng Sales trong coverage khớp với nguồn.
- [ ] Lựa chọn Region/ProductGroup không làm watermark toàn nguồn thay đổi ngoài ý muốn.
- [ ] Nếu KPI kết hợp nhiều nguồn, cutoff chung phản ánh nguồn bắt buộc chậm nhất.

## 12. Bài tập thực hành

Dùng FactSales, DimDate và DataCoverage trong mục 2. Watermark Sales xác nhận dữ liệu đầy đủ đến 17/11/2026. Các bài tập độc lập, trừ khi đề bài nói rõ cùng filter context.

### Bài 1 — Phân biệt các mốc ngày

1. Last Transaction Date toàn hệ thống là ngày nào?
2. Last Transaction Date khi chọn South là ngày nào?
3. Last Complete Data Date là ngày nào?
4. Nếu chọn 01–30/11, Selected Date End là ngày nào?
5. Vì sao bốn giá trị này không nhất thiết giống nhau?

### Bài 2 — Tạo measure watermark

Viết measure Last Complete Data Date từ DataCoverage, chỉ lấy nguồn Sales có LoadStatus = SUCCESS. Giải thích vì sao bảng DataCoverage nên độc lập với slicer ngày/khu vực trong mẫu này.

### Bài 3 — Kiểm tra coverage của lựa chọn

Xác định Date Coverage Status cho từng lựa chọn:

1. 01–15/11.
2. 01–30/11.
3. 10–30/11.
4. 18–30/11.
5. Không có watermark hợp lệ.

### Bài 4 — Giới hạn doanh thu theo cutoff

1. Viết Sales Through Complete Date.
2. Khi chọn 01–30/11, doanh thu là bao nhiêu?
3. Khi chọn 10–30/11, doanh thu là bao nhiêu?
4. Khi chọn 18–30/11, kết quả là gì?
5. Giải thích vai trò của KEEPFILTERS.

### Bài 5 — Phân biệt BLANK và 0

1. Vì sao ngày 16/11 của South có thể hiển thị 0 dù không có giao dịch?
2. Vì sao ngày 20/11 phải giữ BLANK?
3. Viết measure Show Zero chỉ chuyển BLANK thành 0 trong coverage.
4. Nêu rủi ro nếu dùng COALESCE([Sales], 0) cho toàn bộ Date dimension.

### Bài 6 — MTD/YTD và so sánh cùng kỳ

1. Nếu chọn toàn tháng 11 và cutoff 17/11, MTD kết thúc ngày nào?
2. YTD kết thúc ngày nào?
3. Kỳ YTD năm trước cần kết thúc ngày nào?
4. Vì sao không so sánh YTD đến 17/11/2026 với cả năm 2025?
5. Vì sao measure MTD/YTD cần lưu EffectiveEnd trước khi bỏ filter DimDate?

### Bài 7 — Nhiều nguồn dữ liệu

Ba nguồn Sales, Inventory và Returns có watermark lần lượt 17/11, 16/11 và 15/11; cả ba đều SUCCESS.

1. Nếu một KPI cần đủ cả ba nguồn, cutoff chung là ngày nào?
2. Nếu KPI chỉ dùng Sales, cutoff là ngày nào?
3. Nếu Returns chưa có watermark thành công, nên xử lý thế nào?
4. Vì sao không dùng MAX của ba ngày làm cutoff chung?

### Bài 8 — Chẩn đoán báo cáo sai

Một dashboard chọn toàn tháng 11, hiển thị 0 cho các ngày 18–30/11 và tiêu đề ghi “Dữ liệu cập nhật hôm nay”. ETL có một batch lỗi sau ngày 17/11 nhưng trường RefreshedAt vẫn được cập nhật.

1. Hai lỗi trong cách hiển thị là gì?
2. Trường nào cần dùng để xác định coverage?
3. Khi batch lỗi, watermark nên thay đổi thế nào?
4. Measure và visual cần điều chỉnh ra sao?
5. Nêu bằng chứng cần có trước khi công bố dữ liệu đã đầy đủ.

## 13. Gợi ý tự đối chiếu

### Bài 1

- Toàn hệ thống: Last Transaction Date = **17/11/2026**.
- South: Last Transaction Date = **15/11/2026**.
- Last Complete Data Date = **17/11/2026**.
- Selected Date End khi chọn cả tháng = **30/11/2026**.
- Ngày giao dịch phản ánh dòng fact; watermark phản ánh ngày nguồn đã xác nhận đầy đủ; Selected Date End phản ánh slicer/visual.

### Bài 2

~~~dax
Last Complete Data Date =
CALCULATE (
    MAX ( DataCoverage[DataThroughDate] ),
    REMOVEFILTERS ( DataCoverage ),
    DataCoverage[SourceName] = "Sales",
    DataCoverage[LoadStatus] = "SUCCESS"
)
~~~

DataCoverage là bảng rời để slicer ngày/khu vực không làm thay đổi watermark toàn nguồn. Trong hệ thống có nhiều nguồn, cần lọc đúng SourceName và quy tắc coverage.

### Bài 3

- 01–15/11: **Trong phạm vi**.
- 01–30/11: **Vượt một phần**, vì dữ liệu đầy đủ đến 17/11.
- 10–30/11: **Vượt một phần**.
- 18–30/11: **Vượt hoàn toàn**.
- Không có watermark: trạng thái **Chưa có mốc dữ liệu đã xác nhận**; không giả định cutoff bằng ngày hiện tại.

### Bài 4

~~~dax
Sales Through Complete Date =
VAR CutoffDate =
    [Last Complete Data Date]
VAR SelectedStart =
    MIN ( DimDate[Date] )
RETURN
    IF (
        ISBLANK ( CutoffDate )
            || ISBLANK ( SelectedStart )
            || SelectedStart > CutoffDate,
        BLANK (),
        CALCULATE (
            [Sales],
            KEEPFILTERS (
                DimDate[Date] <= CutoffDate
            )
        )
    )
~~~

- 01–30/11: **1.020.000 VND**.
- 10–30/11: **570.000 VND** (S004–S008).
- 18–30/11: **BLANK**.
- KEEPFILTERS giao điều kiện ngày <= cutoff với các ngày đã chọn, không mở rộng ra ngoài lựa chọn hiện tại.

### Bài 5

- Ngày 16/11 của South nằm trong coverage đến 17/11 nhưng không có giao dịch, nên có thể hiển thị 0.
- Ngày 20/11 nằm sau cutoff, dữ liệu chưa được xác nhận; giữ BLANK.
- Dùng Sales Through Complete Date (Show Zero) ở mục 5.3.
- COALESCE trên toàn bộ lịch sẽ biến cả ngày tương lai/chưa nạp thành 0 và khiến người xem hiểu nhầm là ngày không phát sinh doanh thu.

### Bài 6

- MTD kết thúc **17/11/2026**.
- YTD kết thúc **17/11/2026**.
- Kỳ YTD năm trước kết thúc **17/11/2025**.
- So sánh kỳ chưa hoàn tất với cả năm đầy đủ sẽ không cùng phạm vi thời gian.
- Lưu EffectiveEnd trước khi REMOVEFILTERS(DimDate) để vẫn biết ngày kết thúc theo lựa chọn và cutoff, sau đó tạo dải MTD/YTD chính xác.

### Bài 7

- Cutoff chung = **15/11/2026**, là ngày nhỏ nhất trong các nguồn bắt buộc.
- KPI chỉ dùng Sales có cutoff = **17/11/2026**.
- Nếu Returns không có watermark thành công, cutoff chung trả BLANK hoặc trạng thái chưa xác nhận; không công bố KPI kết hợp là đầy đủ.
- MAX sẽ chọn nguồn nhanh nhất và che khuất nguồn chậm nhất.

### Bài 8

- Dashboard đang biến ngày chưa xác nhận thành 0 và dùng RefreshedAt như thể đó là ngày coverage.
- Dùng DataThroughDate cùng LoadStatus, không dùng RefreshedAt làm cutoff.
- Batch lỗi thì giữ watermark ở ngày cuối cùng đã hoàn tất thành công; ghi nhận lần refresh lỗi riêng.
- Dùng Date Coverage Status và Sales Through Complete Date; ngày sau cutoff giữ BLANK, chỉ dùng Show Zero trong coverage.
- Cần có batch thành công, kiểm tra schema/số dòng/khóa/tổng đối soát đạt, DataThroughDate được cập nhật sau kiểm tra và semantic model refresh thành công.

**Ghi nhớ:** Ngày giao dịch cuối cùng cho biết fact có bản ghi đến đâu; watermark cho biết nguồn đã được xác nhận đầy đủ đến ngày nào. Khi bộ lọc vượt cutoff, hãy thông báo phạm vi coverage, giao lựa chọn ngày với điều kiện cutoff, giữ BLANK cho ngày chưa xác nhận và chỉ hiển thị 0 trong phạm vi đã hoàn tất. MTD/YTD và kỳ so sánh phải kết thúc ở cùng mốc dữ liệu để kết quả có ý nghĩa.

