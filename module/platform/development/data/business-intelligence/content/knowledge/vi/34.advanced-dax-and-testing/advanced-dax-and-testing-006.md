# Kiểm tra thứ tự áp dụng khi một báo cáo dùng nhiều nhóm tính toán

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích vai trò của thuộc tính Precedence khi một truy vấn sử dụng nhiều calculation group.
2. Dự đoán biểu thức DAX sau khi các calculation item được lồng qua `SELECTEDMEASURE()`.
3. Phân biệt thứ tự hiển thị calculation item (Ordinal) với thứ tự kết hợp calculation group (Precedence).
4. Kiểm tra tương tác giữa nhóm Time Intelligence và nhóm Averages bằng công thức đối chiếu độc lập.
5. Phát hiện KPI sai do precedence, filter context, mẫu số hoặc calculation item được chọn không đúng.
6. Kiểm thử dynamic format string, lựa chọn nhiều item và các measure không phù hợp với một calculation group trước khi phát hành báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Vì sao cần kiểm tra thứ tự áp dụng?

Calculation group giúp áp dụng một mẫu tính chung cho nhiều measure. Ví dụ, thay vì tạo riêng các measure Doanh thu MTD, Số đơn MTD, Lợi nhuận MTD, rồi tiếp tục tạo các phiên bản QTD/YTD cho từng chỉ số, ta có thể tạo một nhóm Time Intelligence với các calculation item như Current, MTD, QTD và YTD.

Module **BUSINESS_INTELLIGENCE** tập trung vào **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Kiểm thử thứ tự áp dụng calculation group giúp bảo đảm các KPI dùng chung vẫn giữ đúng định nghĩa khi người dùng kết hợp nhiều lựa chọn trên báo cáo.

Một báo cáo có thể dùng đồng thời nhiều nhóm tính toán:

- **Time Intelligence:** Current, MTD, QTD, YTD, Prior Year.
- **Averages:** No Average, Daily Average, Monthly Average.
- **Currency Conversion:** Local Currency, USD, EUR.
- **Scenario:** Actual, Budget, Forecast.

Khi chỉ có một calculation group, việc thay `SELECTEDMEASURE()` thường dễ theo dõi. Khi hai hoặc nhiều nhóm cùng tác động lên một measure, biểu thức có thể được lồng vào nhau. Đổi thứ tự lồng có thể thay đổi phạm vi của bộ lọc, mẫu số, tỷ giá hoặc định dạng kết quả.

Do đó, một báo cáo có vẻ đúng khi chỉ chọn một calculation item vẫn có thể sai khi người dùng kết hợp hai slicer. Cần kiểm tra cả từng nhóm riêng lẻ lẫn các tổ hợp có ý nghĩa nghiệp vụ.

## 2. Calculation group và Precedence

Calculation group là một đối tượng trong tabular model. Mỗi calculation group có một cột lựa chọn và một hoặc nhiều calculation item. Calculation item thường dùng `SELECTEDMEASURE()` làm chỗ giữ để áp dụng biểu thức cho measure đang được truy vấn.

Ví dụ calculation item YTD:

~~~dax
CALCULATE(
    SELECTEDMEASURE(),
    DATESYTD('Date'[Date])
)
~~~

Khi người dùng chọn item YTD, biểu thức được áp dụng lên measure hiện tại, chẳng hạn `[Net Sales]`.

### 2.1. Precedence là gì?

**Precedence** là thuộc tính số nguyên của calculation group, quy định cách các calculation group được kết hợp với measure nền khi nhiều nhóm cùng có một calculation item trong filter context.

- Giá trị Precedence càng cao thì calculation group có mức ưu tiên càng cao.
- Khi kết hợp, bắt đầu từ calculation item có Precedence cao nhất, sau đó thay `SELECTEDMEASURE()` của nó bằng biểu thức của nhóm có Precedence thấp hơn tiếp theo, cho đến measure nền.
- Vì vậy, biểu thức có Precedence cao thường trở thành lớp bên ngoài trong biểu thức cuối cùng.
- Với các phép biến đổi đơn giản, hiệu ứng được thực hiện từ nhóm có Precedence thấp lên nhóm có Precedence cao.

Không nên hiểu Precedence như thứ tự người dùng bấm slicer. Nó là quy tắc kết hợp biểu thức của mô hình.

### 2.2. Precedence khác Ordinal

| Thuộc tính | Điều khiển điều gì? | Ví dụ |
|---|---|---|
| Precedence | Cách nhiều calculation group được lồng khi cùng áp dụng | Time Intelligence = 20, Averages = 10 |
| Ordinal | Thứ tự các calculation item xuất hiện trong slicer/visual | Current, MTD, QTD, YTD |

Đổi Ordinal không thay đổi kết quả kết hợp calculation group. Đổi Precedence có thể làm thay đổi biểu thức và kết quả KPI.

### 2.3. Tạo calculation group và đặt Precedence

Với Power BI Desktop phiên bản hỗ trợ calculation groups:

1. Mở Model view và chọn lệnh **Calculation group** trong ribbon hoặc Model explorer.
2. Tạo calculation group, đặt tên cột lựa chọn và thêm các calculation item.
3. Nhập DAX expression cho từng item; dùng `SELECTEDMEASURE()` để tham chiếu measure đang được áp dụng.
4. Chọn calculation group và đặt thuộc tính **Precedence** trong Properties pane.
5. Tạo nhóm tiếp theo, nhập item và đặt Precedence theo thứ tự nghiệp vụ.
6. Lưu model, tạo visual có measure tường minh và slicer cho từng calculation group để kiểm tra.

Calculation group cũng có thể được tạo hoặc chỉnh sửa qua TMDL, Tabular Editor hoặc công cụ quản trị tabular phù hợp. Calculation groups được hỗ trợ trong tabular model ở compatibility level 1500 trở lên. Giao diện cụ thể có thể khác theo phiên bản Power BI Desktop.

## 3. Ví dụ số học để hiểu cách lồng biểu thức

Giả sử measure nền trả về 10.

Calculation group A có Precedence = 100, item Add 2:

~~~dax
SELECTEDMEASURE() + 2
~~~

Calculation group B có Precedence = 200, item Multiply 2:

~~~dax
SELECTEDMEASURE() * 2
~~~

Khi cả hai item được chọn, nhóm B có Precedence cao nhất. Thay `SELECTEDMEASURE()` trong biểu thức B bằng biểu thức của nhóm A:

~~~dax
(SELECTEDMEASURE() + 2) * 2
~~~

Tiếp tục thay `SELECTEDMEASURE()` bằng measure nền:

~~~text
(10 + 2) × 2 = 24
~~~

Kết quả là **24**, không phải `10 + (2 × 2) = 14`.

Ví dụ này cho thấy calculation item có Precedence cao hơn bao quanh biểu thức có Precedence thấp hơn. Với phép cộng và nhân, hiệu ứng được thực hiện từ thấp lên cao: cộng 2 trước, sau đó nhân 2.

## 4. Ví dụ nghiệp vụ: YTD và bình quân doanh thu mỗi ngày

Đây là tình huống thường gặp khi người quản lý muốn xem doanh thu bình quân mỗi ngày tính từ đầu năm đến ngày đang xem.

### 4.1. Dữ liệu mẫu

Bảng Date liên tục từ 01/01/2026 đến 05/01/2026. Fact Sales chỉ có giao dịch trong ba ngày; bảng dưới đây là kết quả tổng hợp theo Date, nên các ngày không có giao dịch hiển thị doanh thu bằng 0:

| Date | Net Sales |
|---|---:|
| 01/01/2026 | 100.000 |
| 02/01/2026 | 0 |
| 03/01/2026 | 200.000 |
| 04/01/2026 | 0 |
| 05/01/2026 | 300.000 |
| **Tổng** | **600.000 VND** |

Quy ước của ví dụ: bình quân được tính theo **ngày lịch**, kể cả ngày không có giao dịch. Date[Date] là bảng ngày liên tục và có quan hệ active một-nhiều tới Sales[OrderDate].

Tại ngày 05/01/2026:

- Doanh thu riêng ngày 05/01: 300.000 VND.
- Doanh thu YTD từ 01/01 đến 05/01: 600.000 VND.
- Số ngày lịch trong khoảng YTD: 5.
- Doanh thu bình quân mỗi ngày YTD đúng: 600.000 / 5 = **120.000 VND/ngày**.

### 4.2. Measure nền

Tạo measure rõ ràng, không dùng implicit measure:

~~~dax
Net Sales =
    SUM(Sales[NetSales])
~~~

### 4.3. Calculation group Time Intelligence

Tạo calculation group `Time Intelligence`, cột `Time Calculation`, Precedence = **20**.

Calculation item `Current`:

~~~dax
SELECTEDMEASURE()
~~~

Calculation item `YTD`:

~~~dax
CALCULATE(
    SELECTEDMEASURE(),
    DATESYTD('Date'[Date])
)
~~~

### 4.4. Calculation group Averages

Tạo calculation group `Averages`, cột `Average Calculation`, Precedence = **10**.

Calculation item `No Average`:

~~~dax
SELECTEDMEASURE()
~~~

Calculation item `Daily Average`:

~~~dax
DIVIDE(
    SELECTEDMEASURE(),
    COUNTROWS('Date')
)
~~~

Mẫu này tính bình quân theo số ngày đang có trong Date table và filter context. Nó phù hợp với ví dụ bình quân ngày lịch. Nếu nghiệp vụ cần bình quân theo ngày làm việc, cần dùng cột IsBusinessDay hoặc lịch làm việc được doanh nghiệp phê duyệt để tính mẫu số.

### 4.5. Đặt Time Intelligence có Precedence cao hơn Averages

Thiết lập:

| Calculation group | Precedence |
|---|---:|
| Time Intelligence | 20 |
| Averages | 10 |

Khi chọn YTD và Daily Average, nhóm Time Intelligence có mức ưu tiên cao hơn. Biểu thức kết hợp tương đương:

~~~dax
CALCULATE(
    DIVIDE(
        [Net Sales],
        COUNTROWS('Date')
    ),
    DATESYTD('Date'[Date])
)
~~~

DATESYTD mở rộng filter context ngày từ đầu năm đến ngày đang xem cho toàn bộ biểu thức bên trong CALCULATE. Vì vậy cả tử số và mẫu số đều được tính trên khoảng 01/01–05/01:

~~~text
600.000 VND / 5 ngày = 120.000 VND/ngày
~~~

Đây là kết quả đúng với định nghĩa bình quân doanh thu mỗi ngày từ đầu năm.

### 4.6. Nếu đảo Precedence

Giả sử đặt Averages = 20 và Time Intelligence = 10. Khi đó biểu thức tương đương:

~~~dax
DIVIDE(
    CALCULATE(
        [Net Sales],
        DATESYTD('Date'[Date])
    ),
    COUNTROWS('Date')
)
~~~

Ở hàng ngày 05/01, filter context ban đầu của Date chỉ có ngày 05/01. DATESYTD chỉ được áp dụng bên trong tử số; mẫu số COUNTROWS(Date) vẫn được đánh giá trong ngữ cảnh ngày 05/01, nên bằng 1:

~~~text
600.000 VND / 1 ngày = 600.000 VND/ngày
~~~

Kết quả cao gấp năm lần vì mẫu số không được mở rộng theo YTD. Công thức có thể chạy thành công và không báo lỗi DAX, nhưng ý nghĩa KPI đã sai.

## 5. Kiểm tra bằng công thức đối chiếu độc lập

Không nên chỉ nhìn kết quả calculation group rồi kết luận đúng. Hãy viết một measure đối chiếu có biểu thức rõ ràng, không phụ thuộc Precedence của hai nhóm:

~~~dax
YTD Daily Average - Baseline =
    CALCULATE(
        DIVIDE(
            [Net Sales],
            COUNTROWS('Date')
        ),
        DATESYTD('Date'[Date])
    )
~~~

Measure baseline phải trả **120.000 VND/ngày** tại 05/01/2026. Kết quả của tổ hợp calculation item YTD + Daily Average phải bằng baseline.

Để minh họa công thức sai khi đảo thứ tự, có thể tạo measure kiểm tra:

~~~dax
YTD Sales Divided by Current Date Count - Wrong =
    DIVIDE(
        CALCULATE(
            [Net Sales],
            DATESYTD('Date'[Date])
        ),
        COUNTROWS('Date')
    )
~~~

Measure này trả 600.000 tại hàng ngày 05/01 vì mẫu số chỉ đếm ngày hiện tại. Chỉ giữ measure sai trong trang kiểm thử hoặc xóa trước khi phát hành; không đưa nó vào KPI chính thức.

## 6. Kiểm thử theo ma trận tổ hợp

Một nhóm tính toán nên được kiểm thử độc lập trước khi kiểm thử kết hợp. Với ví dụ Time Intelligence và Averages, tại ngày 05/01/2026, kết quả kỳ vọng:

| Time Calculation | Average Calculation | Kết quả kỳ vọng | Giải thích |
|---|---|---:|---|
| Current | No Average | 300.000 VND | Doanh thu riêng ngày 05/01 |
| YTD | No Average | 600.000 VND | Tổng doanh thu từ 01/01 đến 05/01 |
| Current | Daily Average | 300.000 VND/ngày | 300.000 / 1 ngày |
| YTD | Daily Average | 120.000 VND/ngày | 600.000 / 5 ngày, nếu Time có Precedence cao hơn |

Ma trận giúp xác định lỗi thuộc calculation item riêng hay chỉ xuất hiện khi hai nhóm được áp dụng cùng lúc.

### 6.1. Các trạng thái cần thử

- Chỉ chọn một item trong Time Intelligence.
- Chỉ chọn một item trong Averages.
- Chọn đồng thời một item ở mỗi nhóm.
- Bỏ chọn một nhóm để xác nhận hành vi mặc định.
- Chọn nhiều item trong cùng một calculation group.
- Dùng một measure cộng được, một measure không cộng được và một measure có đơn vị khác.
- Thử ở ngày đầu kỳ, ngày giữa kỳ, ngày cuối kỳ và Grand Total.

Mỗi calculation group thường chỉ áp dụng một calculation item cho một lần đánh giá. Nếu filter context có nhiều item hoặc không có item hợp lệ, hành vi phụ thuộc `multipleOrEmptySelectionExpression` và cấu hình `selectionExpressionBehavior` của model. Không mặc định rằng hai item trong cùng một nhóm sẽ được xếp nối tiếp như hai calculation group khác nhau.

### 6.2. Dùng DAX query để kiểm tra

Có thể dùng DAX Query View hoặc DAX Studio để kiểm tra một ngày cụ thể:

~~~dax
EVALUATE
CALCULATETABLE(
    SUMMARIZECOLUMNS(
        'Date'[Date],
        "Net Sales", [Net Sales],
        "YTD", CALCULATE(
            [Net Sales],
            'Time Intelligence'[Time Calculation] = "YTD"
        ),
        "YTD Daily Average", CALCULATE(
            [Net Sales],
            'Time Intelligence'[Time Calculation] = "YTD",
            'Averages'[Average Calculation] = "Daily Average"
        ),
        "Baseline", [YTD Daily Average - Baseline]
    ),
    'Date'[Date] = DATE(2026, 1, 5)
)
~~~

So sánh cột `YTD Daily Average` với `Baseline`. Nếu hai giá trị khác nhau, kiểm tra Precedence, filter context, cách tính mẫu số và lựa chọn calculation item. Tên bảng/cột trong query phải khớp chính xác với model.

## 7. Dynamic format string khi có nhiều calculation group

Thứ tự áp dụng không chỉ ảnh hưởng giá trị số. Nó còn ảnh hưởng dynamic format string.

Khi nhiều calculation group cùng cung cấp format string expression, format string của calculation group có Precedence cao nhất được dùng cho biểu thức kết hợp. Dynamic format string riêng của measure được xem như mức ưu tiên thấp hơn calculation group.

Ví dụ:

- Calculation group Currency có format string `$#,##0.00` khi hiển thị USD.
- Calculation group Time có format string giữ nguyên format của measure bằng `SELECTEDMEASUREFORMATSTRING()`.

Nếu Time có Precedence cao hơn Currency và format string của Time chỉ trả format gốc của measure, định dạng USD do Currency cung cấp có thể không còn là định dạng cuối cùng. Vì vậy cần kiểm tra cả giá trị lẫn format string khi thay đổi Precedence.

Checklist định dạng:

- Measure tiền tệ vẫn hiển thị đúng ký hiệu và số chữ số thập phân.
- Measure phần trăm vẫn hiển thị `%`.
- Measure số lượng không bị định dạng thành tiền.
- Calculation item không làm mất format string gốc ngoài ý muốn.
- Khi kết hợp hai nhóm, format string cuối cùng khớp với đơn vị của giá trị sau biến đổi.

## 8. Những lỗi thường gặp khi dùng nhiều calculation group

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| YTD Daily Average lớn bất thường | YTD chỉ áp dụng cho tử số, mẫu số vẫn theo ngày hiện tại | Viết baseline CALCULATE(DIVIDE(...), DATESYTD(...)) và so sánh |
| Kết quả thay đổi sau khi sửa Precedence | Biểu thức được lồng theo thứ tự mới | Viết biểu thức đã khai triển từ các calculation item |
| Một measure không phản hồi calculation group | Dùng implicit measure hoặc measure không tương thích với calculation item | Tạo explicit measure và kiểm tra SELECTEDMEASURE() |
| Một số measure trả BLANK hoặc lỗi kiểu | Calculation item giả định measure có kiểu/đơn vị cụ thể | Kiểm tra applicability, SELECTEDMEASURENAME và kiểu dữ liệu |
| Slicer calculation group không chọn item nhưng measure vẫn bị biến đổi | Có noSelectionExpression | Kiểm tra biểu thức no-selection và hành vi model |
| Chọn nhiều item trong một group cho kết quả lạ | Multiple/empty selection behavior chưa được xác định | Kiểm tra multipleOrEmptySelectionExpression và selectionExpressionBehavior |
| Số đúng nhưng format sai | Format string expression có Precedence khác | Kiểm tra dynamic format string của tất cả nhóm |
| Người dùng thấy item sai thứ tự trong slicer | Nhầm Ordinal với Precedence | Sắp xếp item bằng Ordinal; giữ Precedence cho phép kết hợp |
| Kết quả đúng ở Card nhưng sai trong Matrix | Filter context theo hàng làm thay đổi Date hoặc mẫu số | Kiểm thử theo ngày, tổng nhóm và Grand Total |

### 8.1. Bảo vệ calculation group khỏi measure không phù hợp

Không phải calculation item nào cũng áp dụng đúng cho mọi measure. Ví dụ Daily Average có thể hợp lý với doanh thu, số lượng hoặc chi phí theo ngày, nhưng chưa chắc phù hợp với tỷ lệ phần trăm hoặc distinct count.

Có thể dùng `SELECTEDMEASURENAME()` trong calculation item để giới hạn measure được áp dụng, hoặc tạo logic applicability/format string phù hợp với thiết kế model. Nếu measure không thuộc phạm vi, trả `SELECTEDMEASURE()` để giữ nguyên giá trị hoặc trả BLANK theo quy tắc nghiệp vụ đã thống nhất.

Ví dụ minh họa chỉ áp dụng Daily Average cho measure Net Sales:

~~~dax
IF(
    SELECTEDMEASURENAME() = "Net Sales",
    DIVIDE(
        SELECTEDMEASURE(),
        COUNTROWS('Date')
    ),
    SELECTEDMEASURE()
)
~~~

Đây là chính sách mẫu. Trong mô hình thật, xác định rõ measure nào được phép đi qua từng calculation group và kiểm thử toàn bộ measure được hỗ trợ.

## 9. Quy trình kiểm thử và phê duyệt Precedence

1. Liệt kê tất cả calculation group đang có trong model.
2. Ghi lại Precedence hiện tại và mục đích của từng nhóm.
3. Liệt kê các calculation item được phép kết hợp.
4. Chọn measure nền đại diện cho từng kiểu dữ liệu và ý nghĩa nghiệp vụ.
5. Viết công thức đối chiếu độc lập không phụ thuộc calculation group.
6. Khai triển biểu thức lồng theo đúng Precedence và kiểm tra phạm vi CALCULATE/filter.
7. Chạy ma trận một nhóm và nhiều nhóm ở ngày, tháng, quý, năm và Grand Total.
8. Kiểm tra lựa chọn rỗng, nhiều item, no-selection expression và format string.
9. Đối soát số liệu với nguồn hoặc phép tính độc lập.
10. Ghi nhận lý do chọn Precedence, kết quả kỳ vọng và người phê duyệt.

Khi đổi Precedence trong model, phải chạy lại các tổ hợp bị ảnh hưởng. Một thay đổi có thể tác động đến nhiều measure và visual dù không sửa công thức của measure nền.

## 10. Bài thực hành: phát hiện thứ tự áp dụng sai

Một báo cáo có bảng Date liên tục từ 01/01/2026 đến 05/01/2026. Fact Sales có giao dịch vào ngày 01/01, 03/01 và 05/01; bảng sau là doanh thu tổng hợp theo ngày từ Date và Sales:

| Ngày | Net Sales |
|---|---:|
| 01/01/2026 | 100.000 |
| 02/01/2026 | 0 |
| 03/01/2026 | 200.000 |
| 04/01/2026 | 0 |
| 05/01/2026 | 300.000 |

Date có quan hệ active một-nhiều với Sales. Báo cáo có measure `[Net Sales]`, calculation group `Time Intelligence` với item YTD và calculation group `Averages` với item Daily Average.

**Yêu cầu:**

1. Viết biểu thức cho calculation item YTD và Daily Average.
2. Thiết lập Time Intelligence Precedence = 20, Averages Precedence = 10.
3. Khai triển biểu thức khi hai item cùng được chọn.
4. Tính kết quả YTD Daily Average tại 05/01/2026.
5. Đảo Precedence và giải thích vì sao kết quả thay đổi.
6. Viết measure baseline độc lập để xác minh kết quả.
7. Lập ma trận kiểm thử cho Current/YTD kết hợp No Average/Daily Average.
8. Nêu các kiểm tra bổ sung với multiple selection và dynamic format string.

### Gợi ý tự đối chiếu

- Tổng YTD đến 05/01 = 100.000 + 0 + 200.000 + 0 + 300.000 = **600.000 VND**.
- Số ngày lịch YTD = **5**.
- Khi Time Intelligence có Precedence cao hơn Averages, biểu thức tương đương `CALCULATE(DIVIDE([Net Sales], COUNTROWS('Date')), DATESYTD('Date'[Date]))`; kết quả = **120.000 VND/ngày**.
- Khi Averages có Precedence cao hơn Time Intelligence, biểu thức tương đương `DIVIDE(CALCULATE([Net Sales], DATESYTD('Date'[Date])), COUNTROWS('Date'))`; tại hàng 05/01, mẫu số là 1 nên kết quả = **600.000 VND/ngày**.
- Baseline độc lập phải trả **120.000 VND/ngày**.
- Current + No Average = 300.000 VND; YTD + No Average = 600.000 VND; Current + Daily Average = 300.000 VND/ngày; YTD + Daily Average với thứ tự đúng = 120.000 VND/ngày.
- Ordinal điều khiển thứ tự hiển thị calculation item; Precedence điều khiển cách các calculation group được kết hợp.

## 11. Checklist trước khi phát hành

### Model và cấu hình

- [ ] Tất cả calculation group có tên, mục đích và Precedence được ghi nhận.
- [ ] Các nhóm có Precedence khác nhau nếu cần thứ tự rõ ràng.
- [ ] Calculation item được sắp xếp bằng Ordinal khi cần.
- [ ] Chỉ dùng explicit measure trong các visual cần calculation group.
- [ ] Hành vi no selection và multiple selection đã được xác định.

### Biểu thức và kết quả

- [ ] Đã khai triển biểu thức theo Precedence thực tế.
- [ ] Đã xác nhận phạm vi filter của CALCULATE bao phủ đúng tử số và mẫu số.
- [ ] Đã so sánh tổ hợp calculation group với baseline độc lập.
- [ ] Đã kiểm thử từng nhóm riêng và các tổ hợp được hỗ trợ.
- [ ] Đã thử ngày biên, tháng/quý/năm và Grand Total.
- [ ] Các measure không phù hợp được loại trừ hoặc xử lý rõ ràng.

### Định dạng và nghiệm thu

- [ ] Dynamic format string đúng với đơn vị sau biến đổi.
- [ ] Đã kiểm tra format string khi nhiều calculation group cùng áp dụng.
- [ ] Kết quả số được đối soát với nguồn hoặc phép tính độc lập.
- [ ] Thay đổi Precedence có ghi lý do và người phê duyệt.
- [ ] Không còn measure kiểm thử sai trong báo cáo phát hành.

## Ghi nhớ

**Precedence quyết định cách các calculation group được lồng qua `SELECTEDMEASURE()`; nó có thể thay đổi phạm vi của bộ lọc và ý nghĩa KPI.** Nhóm có Precedence cao hơn bao quanh biểu thức của nhóm thấp hơn. Hãy khai triển biểu thức, kiểm tra tử số và mẫu số, so sánh với baseline độc lập, thử các tổ hợp và xác minh dynamic format string trước khi phát hành báo cáo BUSINESS_INTELLIGENCE.

## Tài liệu tham khảo

- [Microsoft Learn — Calculation groups in Analysis Services tabular models](https://learn.microsoft.com/analysis-services/tabular-models/calculation-groups)
- [Microsoft Learn — Create calculation groups in Power BI](https://learn.microsoft.com/power-bi/transform-model/calculation-groups)
