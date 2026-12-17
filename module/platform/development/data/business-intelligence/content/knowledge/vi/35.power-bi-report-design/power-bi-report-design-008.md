# Thiết kế tooltip hiển thị mẫu số, kỳ so sánh và độ mới của chỉ số

Một con số trên biểu đồ thường chưa đủ để người quản lý ra quyết định. Khi rê chuột vào thanh doanh thu hoặc tỷ trọng sản phẩm, người xem cần biết con số được chia cho mẫu số nào, đang so sánh với kỳ thời gian nào và dữ liệu được nạp đầy đủ đến ngày nào.

Power BI cho phép thiết kế report-page tooltip (trang tooltip) để hiển thị những thông tin này ngay tại điểm dữ liệu mà người xem đang xem. Tooltip tốt giúp giải thích KPI trong đúng filter context của visual, giảm việc phải mở trang chi tiết và tránh hiểu nhầm tỷ lệ, mức tăng trưởng hoặc độ mới dữ liệu.

Bài học thuộc chương **Thiết kế báo cáo Power BI** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn thiết kế tooltip có ngữ cảnh, xây measure cho tử số/mẫu số, kỳ so sánh và trạng thái nạp dữ liệu, sau đó gắn tooltip vào visual và kiểm thử theo slicer.

Sau khi hoàn thành, người học có thể:

1. Giải thích vai trò của tooltip mặc định và report-page tooltip.
2. Thiết kế tooltip giải thích tử số, mẫu số và tỷ trọng của một chỉ số.
3. Hiển thị kỳ so sánh và kết quả so sánh cùng kỳ năm trước.
4. Hiển thị ngày dữ liệu đã hoàn tất, thời điểm refresh gần nhất và trạng thái lần nạp gần nhất.
5. Giữ đúng filter context của điểm dữ liệu, slicer và visual.
6. Tạo trang tooltip gọn, dễ đọc, có nhãn và định dạng nhất quán.
7. Kiểm thử tooltip trong Card, Matrix, biểu đồ và các tình huống không có dữ liệu.
8. Phát hiện lỗi khi mẫu số, kỳ so sánh hoặc watermark không khớp với chỉ số.

## 1. Tooltip trả lời câu hỏi nào?

### 1.1. Tooltip mặc định và report-page tooltip

Khi rê chuột vào một điểm dữ liệu, Power BI có thể hiển thị tooltip mặc định với tên danh mục, giá trị và một số trường liên quan. Đây là cách nhanh để xem chi tiết cơ bản.

**Report-page tooltip** là một trang báo cáo riêng được cấu hình để dùng làm tooltip. Trang này có thể chứa Card, text, measure, bảng nhỏ và biểu đồ mini. Khi người dùng rê chuột lên một điểm dữ liệu của visual đã gán tooltip, Power BI truyền filter context của điểm đó sang trang tooltip.

Ví dụ, người xem rê chuột vào cột Electronics trên biểu đồ doanh thu tháng 11, tooltip có thể hiển thị:

- Doanh thu Electronics trong phạm vi ngày đang chọn.
- Tổng doanh thu của tất cả nhóm sản phẩm trong cùng kỳ và khu vực.
- Tỷ trọng Electronics trên tổng danh mục trong bối cảnh đó.
- Doanh thu Electronics cùng kỳ năm trước.
- Mức tăng/giảm so với cùng kỳ.
- Ngày dữ liệu được xác nhận đầy đủ.
- Thời điểm refresh thành công gần nhất và trạng thái lần chạy mới nhất.

### 1.2. Ba lớp thông tin cần giải thích

| Lớp thông tin | Câu hỏi người xem cần trả lời | Ví dụ |
|---|---|---|
| **Mẫu số** | Tỷ lệ được chia cho tổng nào? | Electronics 490.000 / tổng tất cả nhóm trong cùng kỳ và khu vực 1.020.000 = 48,04% |
| **Kỳ so sánh** | So với giai đoạn nào? | 01–17/11/2025 so với 01–17/11/2026 |
| **Độ mới dữ liệu** | Số liệu đã đầy đủ đến đâu? | Watermark 17/11/2026; lần nạp gần nhất thất bại |

Tooltip cần trình bày nhãn rõ ràng. Một tỷ lệ 48,04% mà không nói mẫu số là tổng nào có thể bị hiểu là tỷ lệ trên toàn công ty, trên khu vực hay trên các nhóm đang được chọn.

### 1.3. Tooltip không thay thế trang phân tích chi tiết

Tooltip phù hợp để giải thích nhanh một KPI ngay tại điểm dữ liệu. Dùng trang chi tiết khi người xem cần:

- Xem nhiều dòng giao dịch.
- Phân tích nguyên nhân theo nhiều chiều.
- So sánh nhiều kỳ hoặc nhiều kịch bản.
- Thực hiện drill-through tới khách hàng, đơn hàng hoặc cửa hàng.
- Xem lịch sử refresh và lỗi ETL chi tiết.

Không nhồi toàn bộ bảng giao dịch vào tooltip. Một tooltip nên tập trung vào những thông tin giúp giải thích con số mà người xem vừa trỏ tới.

## 2. Bộ dữ liệu và định nghĩa chỉ số

### 2.1. FactSales

Dùng bảng FactSales với một dòng cho mỗi dòng hàng bán hợp lệ. Dữ liệu hiện tại dưới đây là ví dụ cho kỳ tháng 11/2026, đơn vị VND.

| SaleLineID | OrderDate | Region | ProductGroup | SalesAmount |
|---|---|---|---|---:|
| L001 | 01/11/2026 | North | Electronics | 100.000 |
| L002 | 01/11/2026 | North | Furniture | 150.000 |
| L003 | 02/11/2026 | South | Electronics | 200.000 |
| L004 | 02/11/2026 | South | Furniture | 120.000 |
| L005 | 03/11/2026 | North | Electronics | 80.000 |
| L006 | 04/11/2026 | South | Furniture | 170.000 |
| L007 | 04/11/2026 | North | Furniture | 90.000 |
| L008 | 05/11/2026 | South | Electronics | 110.000 |

Tổng doanh thu trong dữ liệu hiện tại là **1.020.000 VND**:

- Electronics: **490.000 VND**.
- Furniture: **530.000 VND**.
- North: **420.000 VND**.
- South: **600.000 VND**.

### 2.2. Dữ liệu so sánh

Giả sử FactSales có dữ liệu lịch sử năm trước và tổng hợp cho cùng kỳ 01–17/11/2025 như sau:

| ProductGroup | Sales cùng kỳ 2025 |
|---|---:|
| Electronics | 420.000 |
| Furniture | 480.000 |
| **Tổng** | **900.000** |

Các giá trị năm trước là số liệu giả định phục vụ bài tập. Trong mô hình thực tế, measure sẽ lấy các giao dịch từ FactSales theo khoảng ngày tương ứng của năm trước.

### 2.3. Bảng lịch và quan hệ

Mô hình star schema đề xuất:

- FactSales: SaleLineID, OrderDate, RegionKey, ProductGroupKey, SalesAmount.
- DimDate: Date, Year, MonthNumber, MonthName, YearMonth.
- DimRegion: RegionKey, Region.
- DimProductGroup: ProductGroupKey, ProductGroupName.
- DataCoverage: SourceName, RunSequence, RunFinishedAt, DataThroughDate, LoadStatus.

Tạo quan hệ active 1:* từ DimDate, DimRegion và DimProductGroup tới FactSales, hướng lọc Single từ dimension sang fact. DataCoverage là bảng kiểm soát rời trong ví dụ này, không nối với FactSales hoặc DimDate.

Đánh dấu DimDate là Date Table bằng cột Date. Dùng các trường từ dimension trong slicer và visual để filter context được truyền nhất quán.

### 2.4. Dữ liệu kiểm soát độ mới

Giả sử bảng DataCoverage lưu lịch sử các lần chạy:

| SourceName | RunSequence | RunFinishedAt | DataThroughDate | LoadStatus |
|---|---:|---|---|---|
| Sales | 105 | 18/11/2026 07:00 | 17/11/2026 | SUCCESS |
| Sales | 106 | 19/11/2026 07:00 | *(trống)* | FAILED |

RunSequence là số thứ tự duy nhất tăng dần theo từng lần chạy. Lần chạy 106 mới hơn nhưng thất bại; watermark thành công gần nhất vẫn là 17/11/2026.

Tooltip nên hiển thị đồng thời:

- **Dữ liệu đầy đủ đến:** 17/11/2026.
- **Refresh thành công gần nhất:** 18/11/2026 07:00.
- **Trạng thái lần chạy gần nhất:** FAILED.
- **Thông điệp:** lần nạp gần nhất thất bại; số liệu hiện tại vẫn dựa trên watermark thành công 17/11/2026.

Không dùng thời điểm chạy gần nhất để suy ra ngày dữ liệu đầy đủ. Một lần refresh mới có thể thất bại hoặc chỉ nạp một phần.

### 2.5. Định nghĩa KPI dùng trong tooltip

Trong bài này:

- **Sales:** tổng SalesAmount của các giao dịch trong filter context hiện tại.
- **All Product Groups Sales:** tổng Sales của tất cả nhóm sản phẩm trong cùng khoảng ngày và khu vực, bỏ filter nhóm hiện tại.
- **Product Group Share:** Sales của nhóm hiện tại chia All Product Groups Sales.
- **Sales Prior Comparable Period:** Sales của nhóm hiện tại trong cùng khoảng ngày năm trước.
- **Sales Change %:** phần trăm thay đổi doanh thu hiện tại so với cùng kỳ năm trước.
- **Share Change (pp):** chênh lệch tỷ trọng hiện tại và tỷ trọng cùng kỳ năm trước, tính theo điểm phần trăm.

Tỷ trọng và tăng trưởng phải có mẫu số rõ ràng. Tăng trưởng doanh thu dùng doanh thu kỳ trước làm mẫu số; tỷ trọng nhóm dùng tổng tất cả nhóm sản phẩm trong cùng kỳ và khu vực làm mẫu số. Ví dụ chính không dùng slicer ProductGroup; filter nhóm từ điểm hover được loại khỏi mẫu số để luôn so sánh nhóm đang xem với toàn danh mục.

## 3. Tạo các measure nền

### 3.1. Doanh thu

~~~dax
Sales =
SUM ( FactSales[SalesAmount] )
~~~

Đây là measure cơ sở. Các dimension ngày, khu vực và nhóm sản phẩm lọc FactSales thông qua relationships.

### 3.2. Ngày dữ liệu hoàn tất gần nhất

Bảng DataCoverage lưu lịch sử từng lần chạy. Lấy watermark của lần SUCCESS mới nhất, không lấy MAX RunFinishedAt hay ngày của lần chạy lỗi.

~~~dax
Last Complete Data Date =
VAR SuccessfulRuns =
    TOPN (
        1,
        FILTER (
            ALL ( DataCoverage ),
            DataCoverage[SourceName] = "Sales"
                && DataCoverage[LoadStatus] = "SUCCESS"
        ),
        DataCoverage[RunSequence], DESC
    )
RETURN
    MAXX (
        SuccessfulRuns,
        DataCoverage[DataThroughDate]
    )
~~~

### 3.3. Thời điểm refresh thành công gần nhất

~~~dax
Last Successful Refresh At =
VAR SuccessfulRuns =
    TOPN (
        1,
        FILTER (
            ALL ( DataCoverage ),
            DataCoverage[SourceName] = "Sales"
                && DataCoverage[LoadStatus] = "SUCCESS"
        ),
        DataCoverage[RunSequence], DESC
    )
RETURN
    MAXX (
        SuccessfulRuns,
        DataCoverage[RunFinishedAt]
    )
~~~

### 3.4. Trạng thái lần chạy mới nhất

~~~dax
Latest Load Status =
VAR LatestRuns =
    TOPN (
        1,
        FILTER (
            ALL ( DataCoverage ),
            DataCoverage[SourceName] = "Sales"
        ),
        DataCoverage[RunSequence], DESC
    )
RETURN
    CONCATENATEX (
        LatestRuns,
        DataCoverage[LoadStatus],
        ""
    )
~~~

### 3.5. Thông điệp độ mới dữ liệu

~~~dax
Data Freshness Message =
VAR StatusNow =
    [Latest Load Status]
VAR CompleteDate =
    [Last Complete Data Date]
VAR SuccessfulAt =
    [Last Successful Refresh At]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( CompleteDate ),
            "Chưa có lần nạp thành công được xác nhận",
        StatusNow = "FAILED",
            "Lần nạp gần nhất thất bại; dữ liệu đầy đủ đến "
                & FORMAT ( CompleteDate, "dd/MM/yyyy" )
                & "; refresh thành công gần nhất lúc "
                & FORMAT ( SuccessfulAt, "dd/MM/yyyy HH:mm" ),
        StatusNow = "RUNNING",
            "Đang có lần nạp dữ liệu; mốc thành công gần nhất là "
                & FORMAT ( CompleteDate, "dd/MM/yyyy" )
                & "; refresh thành công gần nhất lúc "
                & FORMAT ( SuccessfulAt, "dd/MM/yyyy HH:mm" ),
        StatusNow = "SUCCESS",
            "Nạp thành công; dữ liệu đầy đủ đến "
                & FORMAT ( CompleteDate, "dd/MM/yyyy" )
                & "; refresh thành công lúc "
                & FORMAT ( SuccessfulAt, "dd/MM/yyyy HH:mm" ),
        "Trạng thái lần nạp chưa xác định; dữ liệu đầy đủ đến "
            & FORMAT ( CompleteDate, "dd/MM/yyyy" )
    )
~~~

Với bảng mẫu, thông điệp phải cảnh báo lần chạy mới nhất FAILED và vẫn giữ ngày coverage thành công 17/11/2026. Có thể hiển thị riêng Last Successful Refresh At để người xem biết thời điểm lần nạp thành công gần nhất.

Không tự đặt ngưỡng “dữ liệu cũ” nếu chưa có SLA. Nếu tổ chức quy định nguồn phải hoàn tất trước một giờ cụ thể, hãy so sánh watermark hoặc thời điểm refresh với SLA đã phê duyệt và ghi rõ ngưỡng trong tooltip.

## 4. Tính tử số, mẫu số và tỷ trọng

### 4.1. Doanh thu trong khoảng ngày đã chọn và đã xác nhận

Tooltip phải dùng cùng một khoảng ngày cho tử số và mẫu số. Nếu slicer chọn 01–30/11 nhưng watermark là 17/11, kỳ hiện tại được giới hạn tới 17/11.

~~~dax
Sales Current Period Through Coverage =
VAR CutoffDate =
    [Last Complete Data Date]
VAR PeriodStart =
    MIN ( DimDate[Date] )
VAR SelectedEnd =
    MAX ( DimDate[Date] )
VAR EffectiveEnd =
    MIN ( SelectedEnd, CutoffDate )
RETURN
    IF (
        ISBLANK ( CutoffDate )
            || ISBLANK ( PeriodStart )
            || ISBLANK ( SelectedEnd )
            || PeriodStart > CutoffDate,
        BLANK (),
        CALCULATE (
            [Sales],
            REMOVEFILTERS ( DimDate ),
            DATESBETWEEN (
                DimDate[Date],
                PeriodStart,
                EffectiveEnd
            )
        )
    )
~~~

Measure lưu ngày đầu và ngày cuối theo filter context hiện tại, cắt ngày cuối ở cutoff rồi áp dụng lại khoảng ngày. REMOVEFILTERS(DimDate) giúp tạo dải ngày chính xác sau khi đã lưu hai mốc; các bộ lọc Region và ProductGroup vẫn được giữ.

### 4.2. Mẫu số: tổng tất cả nhóm sản phẩm trong cùng kỳ và khu vực

~~~dax
All Product Groups Sales Current Period =
CALCULATE (
    [Sales Current Period Through Coverage],
    REMOVEFILTERS ( DimProductGroup )
)
~~~

REMOVEFILTERS(DimProductGroup) loại filter nhóm do điểm dữ liệu hiện tại tạo ra để tính tổng toàn danh mục. Filter ngày và khu vực vẫn được giữ. Ví dụ chính không đặt slicer ProductGroup; nếu báo cáo có slicer này, mẫu số vẫn là toàn bộ danh mục theo định nghĩa KPI và nhãn phải nói rõ điều đó.

### 4.3. Tỷ trọng của nhóm đang xem

~~~dax
Product Group Share =
DIVIDE (
    [Sales Current Period Through Coverage],
    [All Product Groups Sales Current Period]
)
~~~

Với dữ liệu mẫu và chọn toàn bộ nhóm, Electronics có tỷ trọng 490.000 / 1.020.000 = **48,04%**; Furniture có tỷ trọng 530.000 / 1.020.000 = **51,96%**.

### 4.4. Nhãn giải thích mẫu số

Tooltip không nên chỉ ghi “Tỷ trọng 48,04%”. Hãy nói rõ mẫu số:

~~~dax
Product Group Count All =
CALCULATE (
    DISTINCTCOUNT ( DimProductGroup[ProductGroupKey] ),
    REMOVEFILTERS ( DimProductGroup )
)
~~~

~~~dax
Denominator Explanation =
"Mẫu số: tổng doanh thu của "
    & FORMAT ( [Product Group Count All], "0" )
    & " nhóm sản phẩm trong cùng kỳ và khu vực."
~~~

Nhãn giải thích giúp người xem biết mẫu số là toàn danh mục. Nếu KPI yêu cầu mẫu số chỉ gồm nhóm được chọn trên slicer, hãy thiết kế một lựa chọn rời riêng và kiểm tra filter context của tooltip; không giả định ALLSELECTED luôn phân biệt được slicer với filter nhóm được truyền từ điểm hover.

### 4.5. Hiển thị cả tử số và mẫu số

Có thể đưa hai Card vào tooltip:

- **Doanh thu nhóm đang xem:** [Sales Current Period Through Coverage].
- **Tổng doanh thu tất cả nhóm:** [All Product Groups Sales Current Period].
- **Tỷ trọng:** [Product Group Share].

Định dạng tiền tệ VND không có chữ số thập phân; tỷ trọng định dạng Percentage với hai chữ số thập phân. Không hiển thị mẫu số ở dạng 1,02 triệu nếu tử số là 490.000 mà không ghi đơn vị hoặc định dạng thống nhất.

## 5. Tính kỳ so sánh và mức thay đổi

### 5.1. Xác định kỳ tương ứng năm trước

Trong bài này, kỳ so sánh là **cùng khoảng ngày năm trước**. Nếu kỳ hiện tại sau khi giới hạn coverage là 01–17/11/2026, kỳ so sánh là 01–17/11/2025.

~~~dax
Sales Prior Comparable Period =
VAR CutoffDate =
    [Last Complete Data Date]
VAR PeriodStart =
    MIN ( DimDate[Date] )
VAR SelectedEnd =
    MAX ( DimDate[Date] )
VAR EffectiveEnd =
    MIN ( SelectedEnd, CutoffDate )
VAR PriorStart =
    EDATE ( PeriodStart, -12 )
VAR PriorEnd =
    EDATE ( EffectiveEnd, -12 )
RETURN
    IF (
        ISBLANK ( CutoffDate )
            || ISBLANK ( PeriodStart )
            || ISBLANK ( SelectedEnd )
            || PeriodStart > CutoffDate,
        BLANK (),
        CALCULATE (
            [Sales],
            REMOVEFILTERS ( DimDate ),
            DATESBETWEEN (
                DimDate[Date],
                PriorStart,
                PriorEnd
            )
        )
    )
~~~

Measure giữ bộ lọc nhóm sản phẩm và khu vực của điểm dữ liệu, nhưng thay dải ngày hiện tại bằng cùng dải ngày năm trước. DimDate phải bao phủ cả hai năm và FactSales phải có lịch sử cần so sánh.

### 5.2. Mẫu số của kỳ so sánh

~~~dax
All Product Groups Sales Prior Comparable Period =
CALCULATE (
    [Sales Prior Comparable Period],
    REMOVEFILTERS ( DimProductGroup )
)
~~~

Mẫu số năm trước dùng toàn bộ danh mục nhóm sản phẩm trong cùng kỳ so sánh. Nhờ vậy tỷ trọng hiện tại và tỷ trọng năm trước được tính trên hai tổng có cùng phạm vi nhóm, khu vực và khoảng ngày tương ứng.

### 5.3. Tăng trưởng doanh thu so với cùng kỳ

~~~dax
Sales Change vs Prior Year % =
DIVIDE (
    [Sales Current Period Through Coverage]
        - [Sales Prior Comparable Period],
    [Sales Prior Comparable Period]
)
~~~

Nếu doanh thu Electronics hiện tại là 490.000 VND và cùng kỳ năm trước là 420.000 VND:

\[
(490.000 - 420.000) / 420.000 = 16,67\%
\]

Nếu mẫu số kỳ trước bằng 0 hoặc BLANK, DIVIDE trả BLANK theo mặc định. Không tự hiển thị 0% vì tăng trưởng không xác định khi không có mẫu số hợp lệ.

### 5.4. Tỷ trọng kỳ trước và thay đổi điểm phần trăm

~~~dax
Product Group Share Prior Year =
DIVIDE (
    [Sales Prior Comparable Period],
    [All Product Groups Sales Prior Comparable Period]
)
~~~

~~~dax
Share Change (pp) =
(
    [Product Group Share]
        - [Product Group Share Prior Year]
) * 100
~~~

Với Electronics:

- Tỷ trọng hiện tại: 490.000 / 1.020.000 = **48,04%**.
- Tỷ trọng cùng kỳ trước: 420.000 / 900.000 = **46,67%**.
- Thay đổi: **+1,37 điểm phần trăm**.

Không gọi +1,37 điểm phần trăm là tăng trưởng 1,37%. Tăng trưởng doanh thu là 16,67%; thay đổi tỷ trọng là 1,37 điểm phần trăm. Đây là hai chỉ số khác nhau.

### 5.5. Nhãn kỳ hiện tại và kỳ so sánh

~~~dax
Current Period Label =
VAR CutoffDate =
    [Last Complete Data Date]
VAR PeriodStart =
    MIN ( DimDate[Date] )
VAR SelectedEnd =
    MAX ( DimDate[Date] )
VAR EffectiveEnd =
    MIN ( SelectedEnd, CutoffDate )
RETURN
    IF (
        ISBLANK ( CutoffDate )
            || ISBLANK ( PeriodStart )
            || ISBLANK ( SelectedEnd )
            || PeriodStart > CutoffDate,
        "Không có kỳ hiện tại hợp lệ",
        FORMAT ( PeriodStart, "dd/MM/yyyy" )
            & " – "
            & FORMAT ( EffectiveEnd, "dd/MM/yyyy" )
    )
~~~

~~~dax
Comparison Period Label =
VAR CutoffDate =
    [Last Complete Data Date]
VAR PeriodStart =
    MIN ( DimDate[Date] )
VAR SelectedEnd =
    MAX ( DimDate[Date] )
VAR EffectiveEnd =
    MIN ( SelectedEnd, CutoffDate )
VAR PriorStart =
    EDATE ( PeriodStart, -12 )
VAR PriorEnd =
    EDATE ( EffectiveEnd, -12 )
RETURN
    IF (
        ISBLANK ( CutoffDate )
            || ISBLANK ( PeriodStart )
            || ISBLANK ( SelectedEnd )
            || PeriodStart > CutoffDate,
        "Không có kỳ so sánh hợp lệ",
        FORMAT ( PriorStart, "dd/MM/yyyy" )
            & " – "
            & FORMAT ( PriorEnd, "dd/MM/yyyy" )
            & " (cùng kỳ năm trước)"
    )
~~~

Trong tooltip, hiển thị nhãn kỳ so sánh ngay cạnh Sales Prior Comparable Period và Sales Change vs Prior Year %. Người xem sẽ biết mức tăng trưởng đang so sánh 01–17/11/2026 với 01–17/11/2025, không phải cả tháng với một phần tháng.

## 6. Hoàn thiện thông tin độ mới cho tooltip

### 6.1. Thời điểm lần chạy mới nhất

Last Successful Refresh At cho biết thời điểm batch thành công gần nhất. Cần thêm thời điểm lần chạy mới nhất để người xem hiểu trạng thái FAILED là một lần thử mới hơn lần thành công:

~~~dax
Latest Run Finished At =
VAR LatestRuns =
    TOPN (
        1,
        FILTER (
            ALL ( DataCoverage ),
            DataCoverage[SourceName] = "Sales"
        ),
        DataCoverage[RunSequence], DESC
    )
RETURN
    MAXX (
        LatestRuns,
        DataCoverage[RunFinishedAt]
    )
~~~

Với dữ liệu mẫu:

- Latest Run Finished At = 19/11/2026 07:00.
- Last Successful Refresh At = 18/11/2026 07:00.
- Last Complete Data Date = 17/11/2026.
- Latest Load Status = FAILED.

Ba thông tin thời gian/trạng thái này giải thích vì sao lần chạy mới nhất không làm watermark tăng lên.

### 6.2. Nhãn trạng thái lần chạy

~~~dax
Latest Load Status Label =
SWITCH (
    [Latest Load Status],
    "SUCCESS", "Lần nạp mới nhất: thành công",
    "FAILED", "Lần nạp mới nhất: thất bại",
    "RUNNING", "Đang nạp dữ liệu",
    "Chưa có trạng thái nạp"
)
~~~

### 6.3. Số ngày kể từ watermark

~~~dax
Coverage Age (Days) =
VAR CompleteDate =
    [Last Complete Data Date]
RETURN
    IF (
        ISBLANK ( CompleteDate ),
        BLANK (),
        DATEDIFF ( CompleteDate, TODAY (), DAY )
    )
~~~

Measure này chỉ hiển thị số ngày từ watermark đến ngày hiện tại. Nó không tự kết luận dữ liệu đạt hay vi phạm SLA. Muốn gắn trạng thái “đúng hạn” hoặc “quá hạn”, phải có ngưỡng cập nhật do chủ dữ liệu/đơn vị vận hành xác nhận.
TODAY() được đánh giá theo ngày hệ thống của môi trường Power BI; nếu báo cáo vận hành theo múi giờ riêng, cần thống nhất timezone trước khi diễn giải số ngày này.

### 6.4. Nhãn độ mới tổng hợp

Dùng measure **Data Freshness Message** ở mục 3.5 làm nhãn trạng thái tổng hợp. Measure này giữ riêng ngày coverage thành công và thời điểm refresh thành công, đồng thời cảnh báo nếu lần chạy mới nhất thất bại hoặc đang chạy. Dùng **Latest Run Finished At** làm Card riêng để người xem biết thời điểm của lần thử mới nhất.

Với bảng mẫu, nhãn cần nói dữ liệu đầy đủ đến 17/11/2026, refresh thành công 18/11/2026 07:00 và lần nạp mới nhất thất bại. Nếu cần, đặt thêm Card riêng cho Latest Run Finished At để hiển thị thời điểm 19/11/2026 07:00.

Nếu RunFinishedAt được lưu UTC, chuyển sang múi giờ báo cáo ở tầng dữ liệu hoặc trong quy tắc hiển thị đã thống nhất. Không hiển thị giờ UTC mà ghi nhãn giờ Việt Nam.

## 7. Tạo report-page tooltip trong Power BI

### 7.1. Tạo trang tooltip

Trong Power BI Desktop:

1. Tạo một report page mới.
2. Đổi tên thành **Tooltip – Product Group**.
3. Mở Format page.
4. Trong **Page information**, bật **Allow use as tooltip**.
5. Trong **Canvas settings** hoặc **Page size**, đặt Type = **Tooltip**.
6. Nếu giao diện có vùng **Tooltip fields**, thêm trường nhận diện cần truyền vào, ví dụ DimProductGroup[ProductGroupName]. Chỉ thêm những field cần để xác định ngữ cảnh tooltip.
7. Ẩn trang tooltip khỏi thanh điều hướng nếu không muốn người dùng mở như một trang báo cáo thông thường.

Tên nhóm lệnh có thể thay đổi nhẹ theo phiên bản Power BI Desktop. Điều kiện quan trọng là trang được bật cho phép dùng làm tooltip và kích thước canvas được đặt thành Tooltip.

### 7.2. Gắn trang tooltip vào visual nguồn

Chọn visual doanh thu theo ProductGroup:

1. Mở Format visual.
2. Mở **General → Tooltips** và bật tooltip.
3. Chọn Type = **Report page**.
4. Chọn Page = **Tooltip – Product Group**.
5. Kiểm tra visual có trường ProductGroupName trên Axis/Category để Power BI truyền đúng điểm dữ liệu đang rê chuột.
6. Nếu visual có trường ngày hoặc khu vực làm ngữ cảnh, xác nhận các bộ lọc đó cũng được truyền sang trang tooltip.

Nếu tooltip không xuất hiện, kiểm tra tooltip có bị tắt ở visual, trang có Allow use as tooltip hay chưa, canvas type có đúng không và visual có hỗ trợ loại tooltip đã chọn không.

### 7.3. Field context và Tooltip fields

Report-page tooltip nhận filter context từ điểm dữ liệu của visual nguồn. Ví dụ, khi rê vào Electronics trong biểu đồ doanh thu theo ProductGroup, trang tooltip cần nhận filter ProductGroup = Electronics. Slicer Date và Region ở trang nguồn cũng cần được giữ.

Tooltip fields giúp xác định các trường mà trang tooltip dùng để nhận diện ngữ cảnh. Chọn trường đúng với grain của visual:

- Biểu đồ theo ProductGroup: ProductGroupName.
- Biểu đồ theo Region: Region.
- Biểu đồ theo Month: YearMonth hoặc Date phù hợp với grain.
- Biểu đồ kết hợp ProductGroup và Region: cả hai trường nếu cần phân biệt điểm dữ liệu.

Không thêm một trường có mức chi tiết thấp hơn hoặc cao hơn không phù hợp. Nếu visual có một thanh cho từng nhóm trong từng tháng, tooltip phải nhận đủ ProductGroup và tháng; chỉ nhận ProductGroup có thể khiến các measure ngày không khớp kỳ người xem đang xem.

### 7.4. Không nhầm tooltip page với drill-through

Tooltip xuất hiện khi rê chuột và biến mất khi con trỏ rời điểm dữ liệu. Drill-through là hành động điều hướng sang trang khác theo ngữ cảnh của dòng/điểm đang chọn.

- Dùng tooltip để giải thích nhanh KPI, mẫu số, kỳ so sánh và độ mới.
- Dùng drill-through để xem chi tiết giao dịch, khách hàng, sản phẩm hoặc cửa hàng.
- Có thể dùng cả hai trên cùng báo cáo, nhưng không cần nhồi các bảng chi tiết vào tooltip.

## 8. Bố trí nội dung tooltip

### 8.1. Thứ tự đọc đề xuất

Một tooltip sản phẩm có thể bố trí theo thứ tự:

1. Tên nhóm sản phẩm và kỳ hiện tại.
2. Doanh thu nhóm đang xem (tử số).
3. Tổng doanh thu tất cả nhóm (mẫu số).
4. Tỷ trọng nhóm trên tổng.
5. Kỳ so sánh và doanh thu cùng kỳ năm trước.
6. Tăng trưởng doanh thu và thay đổi điểm phần trăm.
7. Ngày coverage, thời điểm refresh thành công và trạng thái lần nạp mới nhất.

Thông tin quan trọng nhất là KPI hiện tại và mẫu số. Độ mới dữ liệu nên đặt ở cuối nhưng vẫn đọc được, hoặc hiển thị thành dải trạng thái ở đầu nếu nguồn đang có lỗi.

### 8.2. Measure tiêu đề động

~~~dax
Tooltip Title =
VAR GroupName =
    SELECTEDVALUE (
        DimProductGroup[ProductGroupName],
        "Tổng nhóm sản phẩm"
    )
RETURN
    GroupName
        & " | "
        & [Current Period Label]
~~~

~~~dax
Tooltip Context Label =
"Khu vực: "
    & SELECTEDVALUE ( DimRegion[Region], "Nhiều khu vực hoặc tất cả" )
    & " | Kỳ so sánh: "
    & [Comparison Period Label]
~~~

Đặt Tooltip Title làm tiêu đề động của Card hoặc visual Text/Card phù hợp. Tooltip Context Label giúp người xem hiểu khu vực và kỳ so sánh đang được dùng.

### 8.3. Cấu trúc các Card

| Card | Measure | Định dạng |
|---|---|---|
| Doanh thu nhóm | Sales Current Period Through Coverage | VND, 0 chữ số thập phân |
| Tổng tất cả nhóm | All Product Groups Sales Current Period | VND, 0 chữ số thập phân |
| Tỷ trọng | Product Group Share | Percentage, 2 chữ số |
| Doanh thu cùng kỳ | Sales Prior Comparable Period | VND, 0 chữ số |
| Tăng trưởng | Sales Change vs Prior Year % | Percentage, 2 chữ số |
| Thay đổi tỷ trọng | Share Change (pp) | Số thập phân, đơn vị điểm phần trăm |
| Dữ liệu đầy đủ đến | Last Complete Data Date | dd/MM/yyyy |
| Số ngày kể từ watermark | Coverage Age (Days) | Số nguyên, ngày |
| Refresh thành công | Last Successful Refresh At | dd/MM/yyyy HH:mm |
| Lần chạy mới nhất | Latest Run Finished At | dd/MM/yyyy HH:mm |
| Trạng thái lần nạp mới nhất | Latest Load Status Label | Text |
| Thông điệp độ mới | Data Freshness Message | Text |

Nếu trang tooltip nhỏ, có thể gom các chỉ số so sánh vào một Card nhiều dòng hoặc dùng visual nhỏ gọn. Không giảm cỡ chữ đến mức không đọc được.

### 8.4. Ví dụ nội dung tooltip mong đợi

Khi rê vào Electronics, với kỳ hiện tại 01–17/11/2026, khu vực tất cả:

| Thông tin | Giá trị |
|---|---:|
| Doanh thu Electronics | **490.000 VND** |
| Mẫu số: tổng tất cả nhóm | **1.020.000 VND** |
| Tỷ trọng Electronics | **48,04%** |
| Kỳ so sánh | 01–17/11/2025 |
| Doanh thu cùng kỳ | **420.000 VND** |
| Tăng trưởng doanh thu | **+16,67%** |
| Tỷ trọng cùng kỳ | **46,67%** |
| Thay đổi tỷ trọng | **+1,37 điểm phần trăm** |
| Dữ liệu đầy đủ đến | 17/11/2026 |
| Refresh thành công | 18/11/2026 07:00 |
| Lần chạy mới nhất | 19/11/2026 07:00 |
| Lần nạp mới nhất | **FAILED** |

Tooltip phải cho thấy ngay rằng số liệu hiện tại đã được xác nhận đầy đủ đến 17/11, nhưng lần chạy mới hơn đã thất bại. Người xem không nên hiểu nhầm rằng dữ liệu đã đầy đủ đến 19/11 chỉ vì có một lần chạy vào ngày đó.

## 9. Giữ đúng filter context của tooltip

### 9.1. Filter từ điểm dữ liệu được truyền sang trang tooltip

Khi rê chuột vào một thanh Electronics trên visual doanh thu:

- ProductGroup được lọc thành Electronics.
- Region giữ lựa chọn trên slicer hoặc filter của visual nguồn.
- Date giữ khoảng thời gian được chọn.
- Các bộ lọc khác như Channel hoặc Customer tiếp tục tác động nếu mô hình và visual truyền chúng vào context.

Measure Sales Current Period Through Coverage dùng context này cho tử số. Measure All Product Groups Sales Current Period loại filter DimProductGroup nhưng giữ Date, Region và các chiều khác.

### 9.2. Vì sao mẫu số dùng REMOVEFILTERS?

Trong ví dụ này, câu hỏi nghiệp vụ là: “Electronics chiếm bao nhiêu phần trăm tổng doanh thu tất cả nhóm trong cùng kỳ và khu vực?”. Vì vậy:

~~~dax
All Product Groups Sales Current Period =
CALCULATE (
    [Sales Current Period Through Coverage],
    REMOVEFILTERS ( DimProductGroup )
)
~~~

REMOVEFILTERS loại filter nhóm do điểm hover tạo ra, nhờ đó mẫu số là tổng danh mục. Nó cũng loại filter từ slicer ProductGroup nếu có; vì vậy trang nguồn trong ví dụ không dùng slicer nhóm sản phẩm. Nhãn Denominator Explanation phải nói rõ mẫu số là tất cả nhóm.

Nếu yêu cầu nghiệp vụ là tỷ trọng trên tập nhóm được chọn, hãy thiết kế một bộ chọn nhóm rời (disconnected selector) hoặc một measure selection riêng, rồi kiểm thử rõ cách lựa chọn slicer được áp dụng bằng TREATAS. Không đổi sang ALLSELECTED một cách máy móc; trong report-page tooltip, filter của điểm hover có thể được truyền như filter context bên ngoài và cần xác minh trên visual thực tế.

### 9.3. Kiểm tra trường nhận diện tooltip

Nếu biểu đồ có ProductGroup trên Axis và Month trên Legend, tooltip cần nhận cả ProductGroup và Month để xác định đúng điểm. Nếu chỉ truyền ProductGroup, kỳ ngày có thể rộng hơn điểm dữ liệu đang xem.

Đối với visual theo ngày, dùng Date từ DimDate. Đối với visual theo tháng, dùng YearMonth duy nhất, không dùng MonthName đơn lẻ nếu dữ liệu có nhiều năm. Đối với visual theo khu vực, truyền Region đúng với điểm đang rê.

### 9.4. RLS và quyền truy cập

Tooltip page chạy trong cùng mô hình và quyền của người xem. REMOVEFILTERS không vượt Row-Level Security. Nếu người xem chỉ được phép xem North, tooltip cũng chỉ được tính trên dữ liệu họ được phép truy cập.

Không đưa thông tin nhạy cảm như tên khách hàng, giá vốn hoặc chi tiết đơn hàng vào tooltip nếu người xem không có quyền xem các trường đó. Quyền truy cập phải được kiểm tra ở model và report, không dựa vào việc ẩn visual.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tooltip không xuất hiện | Visual tắt Tooltips, trang chưa Allow use as tooltip hoặc canvas chưa đặt Tooltip | Kiểm tra cả trang tooltip và visual nguồn |
| Tooltip hiện sai nhóm | Thiếu ProductGroupName trong Axis/Tooltip fields hoặc field không cùng dimension | Truyền đúng field nhận diện từ DimProductGroup |
| Mẫu số bằng đúng tử số, tỷ trọng luôn 100% | Mẫu số chưa loại filter nhóm hiện tại | Dùng REMOVEFILTERS(DimProductGroup) theo định nghĩa tổng toàn danh mục |
| Mẫu số không đổi khi người dùng chọn nhóm | REMOVEFILTERS đang bỏ cả lựa chọn ProductGroup | Xác nhận đây là KPI toàn danh mục; nếu cần mẫu số theo tập chọn, thiết kế selection riêng |
| Mẫu số thay đổi theo Region ngoài dự kiến | Filter Region không được truyền hoặc measure xóa filter quá rộng | Kiểm tra relationship và phạm vi REMOVEFILTERS |
| Kỳ so sánh bị lệch một tháng/năm | Dùng tháng hiện tại đầy đủ trong khi kỳ hiện tại chỉ có dữ liệu một phần | Tính EffectiveEnd theo watermark rồi dịch cùng khoảng ngày |
| Kỳ so sánh trống | DimDate không bao phủ năm trước hoặc fact thiếu lịch sử | Mở rộng Date table và xác nhận dữ liệu lịch sử |
| Tăng trưởng hiện 0% khi kỳ trước không có doanh thu | Đã thay BLANK bằng 0 không đúng định nghĩa | Dùng DIVIDE và giữ BLANK khi mẫu số không hợp lệ |
| Watermark nhảy tới ngày của lần chạy lỗi | Lấy MAX(DataThroughDate) hoặc MAX(RefreshAt) không lọc SUCCESS | Lấy DataThroughDate của lần SUCCESS mới nhất theo RunSequence |
| Trạng thái FAILED nhưng refresh thành công gần nhất cũng thành FAILED | Dùng Latest Run thay cho Last Successful Run | Tách measure latest attempt và latest successful run |
| Giờ refresh lệch so với giờ vận hành | Dữ liệu lưu UTC nhưng tooltip ghi giờ địa phương | Chuẩn hóa timezone và ghi rõ múi giờ hiển thị |
| Tooltip quá dài hoặc phải cuộn | Quá nhiều visual/measure hoặc nhãn dài | Giữ KPI cốt lõi, rút gọn nhãn, chuyển chi tiết sang drill-through |
| Tooltip hiện ngày rộng hơn điểm đang rê | Không truyền đủ trường Date/YearMonth vào tooltip | Thêm field nhận diện đúng grain của visual |
| Tooltip hiển thị số khác Card trên trang | Hai visual dùng measure hoặc filter context khác nhau | So sánh measure, date range, filter và cutoff |
| Số liệu bị lộ khi dùng RLS | Đưa trường nhạy cảm vào tooltip mà không kiểm tra quyền | Kiểm thử bằng từng role; không xem tooltip là lớp bảo mật |

### 10.1. Kiểm tra nhanh mẫu số

Tạm thêm ba Card vào trang tooltip:

1. Sales Current Period Through Coverage.
2. All Product Groups Sales Current Period.
3. Product Group Share.

Rê qua từng nhóm và đối chiếu. Với toàn bộ nhóm và kỳ 01–17/11/2026:

- Electronics: tử số 490.000, mẫu số 1.020.000, tỷ trọng 48,04%.
- Furniture: tử số 530.000, mẫu số 1.020.000, tỷ trọng 51,96%.

Mẫu số phải giống nhau giữa các nhóm trong cùng một kỳ/khu vực nếu định nghĩa là tổng toàn danh mục.

### 10.2. Kiểm tra nhanh kỳ so sánh

Thêm các Card:

- Current Period Label.
- Comparison Period Label.
- Sales Current Period Through Coverage.
- Sales Prior Comparable Period.
- Sales Change vs Prior Year %.

Khi chọn 01–30/11/2026 với watermark 17/11, nhãn hiện tại phải là 01–17/11/2026 và nhãn so sánh phải là 01–17/11/2025. Nếu nhãn hiển thị cả tháng 11, kiểm tra EffectiveEnd và DataCoverage.

### 10.3. Kiểm tra nhanh độ mới

Thêm các Card:

- Last Complete Data Date.
- Last Successful Refresh At.
- Latest Run Finished At.
- Latest Load Status Label.
- Data Freshness Message.

Với dữ liệu mẫu, Last Complete Data Date là 17/11/2026, Last Successful Refresh At là 18/11/2026 07:00, Latest Run Finished At là 19/11/2026 07:00 và Latest Load Status là FAILED.

## 11. Checklist nghiệm thu tooltip

### 11.1. Nội dung và định nghĩa KPI

- [ ] Tooltip nói rõ tử số là measure nào.
- [ ] Tooltip ghi nhãn mẫu số, phạm vi nhóm sản phẩm, ngày và khu vực.
- [ ] Tỷ trọng dùng đúng mẫu số theo định nghĩa nghiệp vụ.
- [ ] Kỳ so sánh ghi rõ ngày bắt đầu, ngày kết thúc và loại so sánh.
- [ ] Tăng trưởng doanh thu được phân biệt với thay đổi điểm phần trăm.
- [ ] Trạng thái dữ liệu phân biệt ngày coverage, thời điểm refresh và lần chạy mới nhất.
- [ ] BLANK được giữ khi không có mẫu số hợp lệ.

### 11.2. Trang tooltip và visual nguồn

- [ ] Trang được bật Allow use as tooltip.
- [ ] Canvas Type = Tooltip.
- [ ] Visual nguồn bật Tooltips và chọn đúng Report page.
- [ ] Tooltip fields/field context khớp grain của visual.
- [ ] Slicer Date và Region được truyền đúng.
- [ ] Trang tooltip không có page filter vô tình loại điểm đang xem.
- [ ] Tooltip gọn, không cần cuộn để đọc các KPI cốt lõi.
- [ ] Nhãn, đơn vị, định dạng tiền và tỷ lệ nhất quán.

### 11.3. Độ mới, quyền và đối soát

- [ ] Watermark lấy từ lần SUCCESS mới nhất.
- [ ] Lần chạy FAILED không làm watermark thành công tăng lên.
- [ ] Thời điểm refresh hiển thị đúng timezone.
- [ ] Tooltip không tự kết luận stale khi chưa có SLA.
- [ ] RLS được kiểm thử bằng các role đại diện.
- [ ] Tử số, mẫu số và tỷ trọng khớp phép tính độc lập.
- [ ] Kỳ hiện tại và kỳ so sánh có cùng số ngày/phạm vi.
- [ ] Tooltip được kiểm thử trên mọi visual sử dụng nó.

## 12. Bài tập thực hành

Dùng FactSales, DimDate, DimProductGroup và DataCoverage ở mục 2. Kỳ hiện tại là 01–17/11/2026; dữ liệu đầy đủ đến 17/11/2026. Lần refresh thành công gần nhất là 18/11/2026 07:00; lần chạy mới nhất là 19/11/2026 07:00 và FAILED.

### Bài 1 — Xác định nội dung tooltip

Thiết kế nội dung tooltip khi rê vào Electronics. Liệt kê tử số, mẫu số, tỷ trọng, kỳ so sánh, doanh thu kỳ trước và thông tin độ mới.

### Bài 2 — Tạo mẫu số

Viết measure All Product Groups Sales Current Period để tính tổng toàn bộ nhóm sản phẩm trong cùng kỳ và khu vực, loại filter của nhóm đang rê. Giải thích vì sao dùng REMOVEFILTERS(DimProductGroup).

### Bài 3 — Tính tỷ trọng

1. Tính Product Group Share cho Electronics.
2. Tính Product Group Share cho Furniture.
3. Vì sao mẫu số của hai nhóm phải giống nhau trong cùng filter context ngày/khu vực?
4. Nếu mẫu số bằng 0, tooltip nên hiển thị gì?

### Bài 4 — Kỳ so sánh

1. Nếu slicer chọn 01–30/11/2026 nhưng cutoff là 17/11, kỳ hiện tại hợp lệ là khoảng nào?
2. Kỳ cùng thời gian năm trước là khoảng nào?
3. Viết nhãn Comparison Period Label.
4. Vì sao không so sánh 01–17/11/2026 với cả tháng 11/2025?

### Bài 5 — Tăng trưởng và điểm phần trăm

Với Electronics:

1. Tính tăng trưởng doanh thu so với cùng kỳ.
2. Tính tỷ trọng Electronics năm trước.
3. Tính Share Change (pp).
4. Giải thích khác biệt giữa +16,67% và +1,37 điểm phần trăm.

### Bài 6 — Độ mới dữ liệu

Từ hai dòng DataCoverage:

1. Ngày dữ liệu đầy đủ gần nhất là ngày nào?
2. Thời điểm refresh thành công gần nhất là khi nào?
3. Thời điểm lần chạy mới nhất là khi nào?
4. Trạng thái lần chạy mới nhất là gì?
5. Viết thông điệp cảnh báo nhưng vẫn giữ watermark thành công.

### Bài 7 — Cấu hình report-page tooltip

Nêu các bước tạo trang Tooltip – Product Group, bật Allow use as tooltip, đặt Canvas Type = Tooltip và gắn trang vào biểu đồ doanh thu theo ProductGroup. Nêu trường nào cần được truyền vào Tooltip fields.

### Bài 8 — Chẩn đoán tooltip sai

Tooltip hiển thị tỷ trọng 100% cho mọi nhóm, kỳ so sánh là cả tháng 11/2025, và độ mới ghi “Refresh thành công 19/11/2026” dù batch đó FAILED.

1. Xác định ba lỗi trong measure hoặc thiết kế.
2. Nêu cách sửa mẫu số.
3. Nêu cách giới hạn kỳ hiện tại và kỳ so sánh.
4. Nêu cách lấy watermark và refresh thành công.
5. Nêu các Card cần thêm để kiểm tra.

## 13. Gợi ý tự đối chiếu

### Bài 1

Tooltip Electronics nên hiển thị:

- Tử số: **490.000 VND**.
- Mẫu số: **1.020.000 VND**, tổng tất cả nhóm trong cùng kỳ/khu vực.
- Tỷ trọng: **48,04%**.
- Kỳ hiện tại: **01–17/11/2026**.
- Kỳ so sánh: **01–17/11/2025**.
- Sales cùng kỳ: **420.000 VND**.
- Tăng trưởng doanh thu: **+16,67%**.
- Tỷ trọng cùng kỳ: **46,67%**.
- Thay đổi tỷ trọng: **+1,37 điểm phần trăm**.
- Coverage: **17/11/2026**; refresh thành công **18/11/2026 07:00**; lần chạy mới nhất **FAILED** lúc **19/11/2026 07:00**.

### Bài 2

~~~dax
All Product Groups Sales Current Period =
CALCULATE (
    [Sales Current Period Through Coverage],
    REMOVEFILTERS ( DimProductGroup )
)
~~~

REMOVEFILTERS loại filter ProductGroup của điểm hover để mẫu số cộng toàn bộ nhóm, nhưng giữ Date và Region. Đây là định nghĩa mẫu số toàn danh mục của bài tập.

### Bài 3

- Electronics: 490.000 / 1.020.000 = **48,04%**.
- Furniture: 530.000 / 1.020.000 = **51,96%**.
- Cùng một kỳ và khu vực, tổng tất cả nhóm là như nhau nên mẫu số phải giống nhau.
- DIVIDE trả BLANK khi mẫu số bằng 0 hoặc không hợp lệ; tooltip có thể hiển thị “Không có tỷ trọng hợp lệ” bằng measure trạng thái riêng.

### Bài 4

- Kỳ hiện tại: **01–17/11/2026**.
- Kỳ so sánh: **01–17/11/2025**.
- Dùng PeriodStart, EffectiveEnd và EDATE(EffectiveEnd, -12) để tạo nhãn.
- So sánh một phần tháng với cả tháng sẽ lệch số ngày và không cùng phạm vi.

### Bài 5

- Tăng trưởng: (490.000 - 420.000) / 420.000 = **16,67%**.
- Tỷ trọng năm trước: 420.000 / 900.000 = **46,67%**.
- Tỷ trọng hiện tại: 490.000 / 1.020.000 = **48,04%**.
- Share Change = 48,04% - 46,67% = **+1,37 điểm phần trăm**.
- +16,67% đo tốc độ tăng doanh thu; +1,37 điểm phần trăm đo mức thay đổi tỷ trọng trong tổng danh mục.

### Bài 6

- Last Complete Data Date = **17/11/2026**.
- Last Successful Refresh At = **18/11/2026 07:00**.
- Latest Run Finished At = **19/11/2026 07:00**.
- Latest Load Status = **FAILED**.
- Thông điệp: “Lần nạp gần nhất thất bại; dữ liệu đầy đủ đến 17/11/2026”. Không nâng watermark lên 19/11.

### Bài 7

- Tạo trang mới, đặt tên Tooltip – Product Group.
- Bật Page information → Allow use as tooltip.
- Đặt Canvas settings/Page size → Type = Tooltip.
- Thêm ProductGroupName vào Tooltip fields nếu giao diện yêu cầu; thêm YearMonth/Date hoặc Region nếu visual dùng các trường đó để tạo điểm dữ liệu.
- Chọn visual nguồn, bật General → Tooltips, chọn Report page và trang Tooltip – Product Group.
- Rê qua Electronics, Furniture và thay đổi slicer để xác minh context.

### Bài 8

- Tỷ trọng 100%: mẫu số vẫn bị filter của nhóm đang hover; sửa bằng REMOVEFILTERS(DimProductGroup) theo định nghĩa tổng toàn danh mục.
- Kỳ so sánh cả tháng: measure chưa cắt EffectiveEnd theo watermark hoặc chưa dùng cùng khoảng ngày năm trước.
- Độ mới ghi lần FAILED là thành công: measure lấy lần chạy mới nhất thay vì lần SUCCESS mới nhất cho Last Successful Refresh At.
- Dùng TOPN theo RunSequence trên các dòng SUCCESS để lấy watermark và refresh thành công; dùng TOPN trên tất cả lần chạy để lấy Latest Load Status và Latest Run Finished At.
- Thêm Card tử số, mẫu số, tỷ trọng, Current Period Label, Comparison Period Label, Last Complete Data Date, Last Successful Refresh At, Latest Run Finished At và Latest Load Status Label.

**Ghi nhớ:** Tooltip có giá trị khi nó giải thích đúng con số tại điểm người xem đang rê: tử số là gì, mẫu số gồm những gì, đang so sánh với kỳ nào và dữ liệu đã hoàn tất đến đâu. Hãy truyền đúng filter context, ghi rõ định nghĩa mẫu số, dùng cùng phạm vi ngày cho kỳ hiện tại/kỳ so sánh, tách lần refresh thành công khỏi lần chạy mới nhất và kiểm thử bằng số liệu độc lập.
