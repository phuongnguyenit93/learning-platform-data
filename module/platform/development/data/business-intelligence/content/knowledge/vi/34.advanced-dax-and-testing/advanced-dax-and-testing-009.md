# So sánh kết quả trước và sau khi tối ưu công thức trên cùng tập ca thử

## Mục tiêu bài học

Tối ưu DAX nhằm giảm thời gian tính toán, số lần quét dữ liệu hoặc độ phức tạp của biểu thức trong khi vẫn giữ đúng ý nghĩa nghiệp vụ. Một công thức mới có thể ngắn hơn nhưng trả về kết quả khác khi người dùng lọc báo cáo, xem subtotal, chọn nhiều giá trị hoặc truy cập dưới một vai trò bảo mật. Vì vậy, không thể đánh giá tối ưu chỉ bằng cách nhìn vào cú pháp hoặc đo một lần trên một visual.

Cách làm đáng tin cậy là tạo một tập ca thử cố định, chạy công thức cũ và công thức mới trên cùng mô hình, cùng dữ liệu, cùng filter context và cùng điều kiện thực thi. Trước tiên xác nhận tính tương đương về kết quả; sau đó mới đo hiệu năng và quyết định có chấp nhận thay đổi hay không.

Bài học này hướng dẫn **so sánh kết quả trước và sau khi tối ưu công thức trên cùng tập ca thử**. Bạn sẽ xây dựng baseline, thiết kế test case, viết các cặp công thức DAX, dùng truy vấn DAX để so sánh kết quả, kiểm tra các ngữ cảnh dễ phát sinh sai khác, đo hiệu năng bằng Power BI Performance Analyzer hoặc DAX Studio, phân tích kết quả và xây dựng regression test pack.

Sau bài học, bạn có thể:

- Xác định mục tiêu tối ưu và chỉ số hiệu năng cần cải thiện.
- Đóng băng cùng một tập dữ liệu, mô hình và filter context cho hai phiên bản.
- Phân biệt semantic equivalence với performance improvement.
- Kiểm tra kết quả ở detail, subtotal, grand total và nhiều filter context.
- Kiểm tra BLANK, zero, giá trị âm, không có dòng và nhiều lựa chọn.
- Nhận diện khác biệt giữa Boolean filter, FILTER, ALL, KEEPFILTERS và REMOVEFILTERS.
- So sánh công thức SUMX trên một cột với SUM khi điều kiện tương đương.
- Viết DAX query để chạy baseline và optimized trong cùng một truy vấn.
- Đo thời gian, Formula Engine, Storage Engine và số truy vấn liên quan.
- Kiểm soát cache, số lần chạy và cách tổng hợp benchmark.
- Đặt tiêu chí PASS/FAIL và lưu bằng chứng kiểm thử.
- Phát hiện regression khi mô hình hoặc dữ liệu thay đổi.

Bài thuộc chương **DAX nâng cao và kiểm thử** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Báo cáo doanh thu bán hàng có một measure tính doanh thu theo màu sản phẩm. Nhóm BI muốn thay biểu thức FILTER trên toàn bộ danh sách màu bằng Boolean filter trực tiếp. Đồng thời, một measure tổng số lượng đang dùng SUMX dù chỉ trả về một cột số. Nhóm phải chứng minh hai phiên bản cho cùng kết quả trên bộ ca thử đã thống nhất và đo xem thay đổi có cải thiện thời gian truy vấn hay không.

## 1. Phân biệt tính đúng và hiệu năng

### 1.1. Hai câu hỏi độc lập

Mỗi lần tối ưu cần trả lời theo thứ tự:

1. **Kết quả có tương đương không?** Công thức mới có giữ nguyên định nghĩa metric, filter behavior, BLANK, total và security behavior không?
2. **Hiệu năng có tốt hơn không?** Công thức mới có giảm thời gian truy vấn hoặc chi phí tính toán trong điều kiện đo có thể lặp lại không?

Nếu công thức nhanh hơn nhưng thay đổi kết quả, đó là thay đổi nghiệp vụ chứ không phải tối ưu tương đương. Nếu kết quả giống nhau nhưng thời gian không cải thiện, thay đổi có thể vẫn có ích cho khả năng đọc hoặc bảo trì, nhưng không nên báo cáo là tăng tốc.

### 1.2. Định nghĩa mục tiêu trước khi sửa

Ghi lại:
- Measure hoặc calculation cần tối ưu.
- Visual hoặc truy vấn đang chậm.
- Filter context thường dùng.
- Kết quả hiện tại được xem là chuẩn từ đâu.
- Mục tiêu thời gian hoặc mức cải thiện kỳ vọng.
- Các ràng buộc về security, refresh và compatibility.

Không chọn một công thức chỉ vì nó ít dòng hơn. DAX engine có thể tối ưu một số biểu thức tương đương theo cách nội bộ; cú pháp ngắn hơn không bảo đảm query nhanh hơn.

### 1.3. Semantic equivalence

Hai công thức tương đương về ngữ nghĩa khi chúng trả về cùng giá trị và cùng trạng thái rỗng trong mọi ngữ cảnh thuộc phạm vi hỗ trợ đã xác định.

So sánh cần xét:
- Giá trị số hoặc text.
- BLANK so với zero.
- Kiểu dữ liệu và định dạng.
- Filter context.
- Row context và context transition.
- Relationship đang hoạt động.
- Subtotal và grand total.
- RLS/OLS nếu áp dụng.
- Kỳ thời gian và date selection.

Không thể chứng minh tương đương cho mọi ngữ cảnh có thể tưởng tượng. Phải công bố phạm vi test và các giả định.

## 2. Đóng băng môi trường kiểm thử

### 2.1. Cùng một model

Baseline và optimized phải dùng:
- Cùng semantic model hoặc cùng bản sao model.
- Cùng relationship và cardinality.
- Cùng measure phụ thuộc.
- Cùng calculation group, role và relationship activation.
- Cùng phiên bản engine khi benchmark.

Nếu thay cả model lẫn measure, không thể xác định phần cải thiện đến từ thay đổi nào.

### 2.2. Cùng một tập dữ liệu

Ghi lại:
- Dataset version hoặc snapshot ID.
- Ngày giờ refresh.
- Số dòng fact và dimension.
- Tổng kiểm tra cho các measure nền.
- Các giá trị null/blank và duplicate quan trọng.
- Phạm vi ngày và các partition có trong model.

Nếu dữ liệu thay đổi giữa hai lần chạy, chênh lệch kết quả hoặc thời gian có thể do data volume chứ không phải công thức.

### 2.3. Cùng filter context

Ghi cụ thể:
- Slicer selection.
- Page/report/visual filters.
- Cross-filter từ visual khác.
- Drill level.
- Date range.
- User role hoặc RLS identity.
- Các filter do DAX query áp dụng.

Cùng một measure có thể trả về kết quả khác nếu một filter được thay thế, giữ lại hoặc xóa đi.

### 2.4. Baseline và optimized phải chạy trên cùng điều kiện

Đặt hai measure cạnh nhau trong cùng một DAX query là cách hữu ích để so sánh kết quả. Khi benchmark thời gian, vẫn cần kiểm soát cache và số lần chạy vì hai biểu thức trong cùng truy vấn có thể chia sẻ một phần công việc hoặc bị ảnh hưởng bởi thứ tự thực thi.

## 3. Chuẩn bị bộ dữ liệu thử minh họa

### 3.1. Mô hình

Dùng mô hình sao đơn giản:

- Sales: bảng fact, một dòng mỗi giao dịch bán.
- Product: dimension sản phẩm, một dòng mỗi ProductKey.
- Date: dimension ngày, một dòng mỗi ngày.
- Region: dimension khu vực, một dòng mỗi RegionKey.

Relationship:
- Product[ProductKey] 1 → * Sales[ProductKey].
- 'Date'[Date] 1 → * Sales[OrderDate].
- Region[RegionKey] 1 → * Sales[RegionKey].

Các relationship một chiều từ dimension sang fact được giả định trong ví dụ.

### 3.2. Dữ liệu Product

| ProductKey | ProductName | Color |
|---:|---|---|
| 1 | Alpha | Blue |
| 2 | Beta | Red |
| 3 | Gamma | Blue |
| 4 | Delta | Black |

### 3.3. Dữ liệu Region

| RegionKey | RegionName |
|---:|---|
| 1 | North |
| 2 | South |

### 3.4. Dữ liệu Sales

| SalesID | ProductKey | OrderDate | RegionKey | Quantity | NetAmount |
|---|---:|---|---:|---:|---:|
| S001 | 1 | 2026-01-05 | 1 | 2 | 100 |
| S002 | 2 | 2026-01-12 | 1 | 1 | 200 |
| S003 | 3 | 2026-02-03 | 2 | 1 | 50 |
| S004 | 1 | 2026-02-10 | 2 | 3 | 150 |
| S005 | 4 | 2026-02-12 | 1 | 1 | 25 |

Giả định:
- NetAmount là số tiền thuần đã được xác nhận theo định nghĩa của bài.
- Không có refund hoặc adjustment trong tập nhỏ này.
- Product, Date và Region đều có relationship hợp lệ tới Sales.
- Không có RLS trong phép tính cơ bản; RLS sẽ được kiểm tra riêng ở phần test mở rộng.

### 3.5. Kết quả chuẩn cần biết

Từ dữ liệu trên:
- Tổng NetAmount: 525.
- Tổng Quantity: 8.
- Blue NetAmount: 100 + 50 + 150 = 300.
- Blue Quantity: 2 + 1 + 3 = 6.
- Blue NetAmount tháng 01/2026: 100.
- Blue NetAmount tháng 02/2026: 200.
- Blue NetAmount tại North: 100.
- Blue NetAmount tại South: 200.

Các con số này là expected result để kiểm tra logic. Không dùng dataset nhỏ để kết luận performance trên mô hình sản xuất; benchmark hiệu năng cần dữ liệu có quy mô đại diện.

## 4. Cặp tối ưu thứ nhất: FILTER trên một cột và Boolean filter

### 4.1. Measure nền

Measure cơ sở:

~~~dax
Sales Amount =
SUM ( Sales[NetAmount] )
~~~

Phiên bản baseline lọc màu bằng FILTER trên toàn bộ các giá trị màu:

~~~dax
Blue Sales - Baseline =
CALCULATE (
    [Sales Amount],
    FILTER (
        ALL ( Product[Color] ),
        Product[Color] = "Blue"
    )
)
~~~

Biểu thức ALL chỉ xóa filter trên cột Product[Color]. Các filter khác, ví dụ ProductKey, Date hoặc Region, vẫn có thể tiếp tục tác động đến kết quả.

### 4.2. Phiên bản optimized

~~~dax
Blue Sales - Optimized =
CALCULATE (
    [Sales Amount],
    Product[Color] = "Blue"
)
~~~

Boolean filter argument của CALCULATE áp dụng điều kiện lên Product[Color] và thay thế filter hiện có trên chính cột đó. Với mục tiêu và phạm vi này, nó tương đương với FILTER(ALL(Product[Color]), Product[Color] = "Blue").

### 4.3. Khi nào hai biểu thức không còn tương đương?

Không được thay FILTER(ALL(Product[Color]), ...) bằng FILTER(ALL(Product), ...) một cách máy móc. ALL(Product) tác động đến toàn bộ bảng Product, trong khi Boolean filter ở trên chỉ thay filter của cột Color. Điều đó có thể làm thay đổi kết quả khi người dùng lọc ProductKey, Brand, Category hoặc thuộc tính khác.

Cũng không tự thêm KEEPFILTERS vào phiên bản optimized. KEEPFILTERS thay đổi cách filter mới kết hợp với filter hiện có: giao nhau thay vì thay thế filter trên cột tương ứng. Đây là thay đổi semantics nếu baseline đang chủ động ghi đè lựa chọn Color.

### 4.4. Bảng ngữ nghĩa cần xác nhận

| Ngữ cảnh | Baseline | Optimized | Expected |
|---|---:|---:|---:|
| Không có filter | 300 | 300 | 300 |
| Color = Red | 300 | 300 | 300 |
| Tháng 01/2026 | 100 | 100 | 100 |
| Region = North | 100 | 100 | 100 |
| Region = South | 200 | 200 | 200 |
| Region = East không có dòng | BLANK | BLANK | BLANK |
| ProductKey = 2 (Red) | BLANK | BLANK | BLANK |

Điểm quan trọng: filter Color = Red bị measure thay thế bằng Blue; filter ProductKey = 2 vẫn còn và giao với Color = Blue nên không có sản phẩm phù hợp.

## 5. Cặp tối ưu thứ hai: SUMX trên một cột và SUM

### 5.1. Baseline

~~~dax
Total Quantity - Baseline =
SUMX (
    Sales,
    Sales[Quantity]
)
~~~

SUMX lặp qua từng dòng Sales, lấy giá trị Quantity và cộng kết quả.

### 5.2. Optimized

~~~dax
Total Quantity - Optimized =
SUM ( Sales[Quantity] )
~~~

Khi biểu thức của SUMX chỉ là một cột số trực tiếp, SUM thể hiện cùng phép tổng hợp rõ ràng hơn và có thể được Storage Engine xử lý hiệu quả. Đây là trường hợp phù hợp để thử tối ưu.

### 5.3. Giới hạn tương đương

Không thay SUMX bằng SUM nếu biểu thức đang tính toán theo từng dòng, ví dụ Quantity nhân UnitPrice trừ Discount. Khi đó SUMX thực hiện phép tính row-level trước khi cộng; SUM trên một cột khác không tương đương trừ khi mô hình đã có cột kết quả được định nghĩa đúng.

Cũng cần kiểm tra kiểu dữ liệu và cách xử lý BLANK. Ví dụ này giả định Quantity là cột số và cả hai measure được tính trên cùng bảng, cùng filter context.

### 5.4. Expected result

Trên dataset thử:
- Total Quantity = 8.
- Blue Quantity = 6.
- North Quantity = 4.
- South Quantity = 4.

Hai phiên bản phải cho cùng kết quả ở tất cả các ngữ cảnh này.

## 6. Thiết kế test case có hệ thống

### 6.1. Nhóm test theo filter context

Tập ca thử tối thiểu nên có:

| Nhóm | Ca thử | Mục tiêu |
|---|---|---|
| Default | Không filter | Kết quả tổng |
| Dimension | Một Color | Hành vi ghi đè filter |
| Dimension | ProductKey | Filter thuộc tính khác còn hiệu lực |
| Date | Một tháng | Filter thời gian còn hiệu lực |
| Geography | Một Region | Filter dimension khác còn hiệu lực |
| Multi-select | Nhiều Region | Tổng hợp khi chọn nhiều giá trị |
| No rows | Region không có dữ liệu | BLANK behavior |
| Detail | Một Product/Order | Kết quả ở grain thấp |
| Total | Subtotal và grand total | Tính đúng ở các cấp tổng hợp |
| Security | Role khác nhau | Không làm thay đổi phạm vi RLS |

### 6.2. Nhóm test theo dữ liệu biên

Kiểm tra:
- Không có dòng fact.
- Giá trị BLANK trong cột được tổng hợp.
- Giá trị 0.
- Giá trị âm nếu nghiệp vụ cho phép.
- Số rất lớn.
- Nhiều dòng cùng dimension key.
- Dimension key không mapping.
- Ngày nằm ngoài phạm vi.
- Nhiều giao dịch trong cùng ngày.
- Kỳ có dữ liệu thiếu.

Không cần mọi measure đều có mọi loại giá trị; ghi rõ test case nào áp dụng và lý do.

### 6.3. Nhóm test theo cấu trúc báo cáo

Chạy measure tại:
- Card.
- Table detail.
- Matrix theo tháng và Region.
- Subtotal.
- Grand total.
- Tooltip.
- Drill-down.
- Drill-through nếu measure được dùng ở trang đích.

Một measure có thể đúng ở card tổng nhưng sai ở subtotal do cách tổng hợp hoặc filter context thay đổi.

### 6.4. Nhóm test theo bảo mật

Nếu model dùng Row-Level Security:
- Chạy baseline và optimized dưới cùng role.
- Dùng cùng identity giả lập hoặc test account.
- Kiểm tra từng Region được phép xem.
- Kiểm tra role không có dòng.
- Xác nhận measure không mở rộng dữ liệu ngoài phạm vi RLS.

Không bỏ qua RLS chỉ vì công thức mới không sửa trực tiếp relationship hoặc role. Mọi thay đổi DAX trong measure cần được kiểm tra trong bối cảnh bảo mật của báo cáo.

## 7. Chạy hai phiên bản trong cùng DAX query

### 7.1. Định nghĩa measure thử

Có thể dùng DAX query trong DAX Studio hoặc môi trường hỗ trợ truy vấn model:

~~~dax
DEFINE
    MEASURE Sales[Sales Amount Test] =
        SUM ( Sales[NetAmount] )

    MEASURE Sales[Blue Sales - Baseline Test] =
        CALCULATE (
            [Sales Amount Test],
            FILTER (
                ALL ( Product[Color] ),
                Product[Color] = "Blue"
            )
        )

    MEASURE Sales[Blue Sales - Optimized Test] =
        CALCULATE (
            [Sales Amount Test],
            Product[Color] = "Blue"
        )

    MEASURE Sales[Quantity - Baseline Test] =
        SUMX ( Sales, Sales[Quantity] )

    MEASURE Sales[Quantity - Optimized Test] =
        SUM ( Sales[Quantity] )

EVALUATE
    SUMMARIZECOLUMNS (
        'Date'[YearMonth],
        Region[RegionName],
        "Blue Baseline", [Blue Sales - Baseline Test],
        "Blue Optimized", [Blue Sales - Optimized Test],
        "Quantity Baseline", [Quantity - Baseline Test],
        "Quantity Optimized", [Quantity - Optimized Test]
    )
ORDER BY
    'Date'[YearMonth],
    Region[RegionName]
~~~

Truy vấn trên trả về hai phiên bản trong cùng các nhóm YearMonth và Region. Nếu model không có cột YearMonth hoặc tên bảng khác, thay bằng cột tương ứng nhưng giữ cùng grain và filter context cho cả hai measure.

### 7.2. So sánh khi có filter được mô phỏng

Có thể dùng TREATAS để mô phỏng lựa chọn slicer:

~~~dax
DEFINE
    MEASURE Sales[Sales Amount Test] =
        SUM ( Sales[NetAmount] )

    MEASURE Sales[Blue Baseline Test] =
        CALCULATE (
            [Sales Amount Test],
            FILTER (
                ALL ( Product[Color] ),
                Product[Color] = "Blue"
            )
        )

    MEASURE Sales[Blue Optimized Test] =
        CALCULATE (
            [Sales Amount Test],
            Product[Color] = "Blue"
        )

EVALUATE
    UNION (
        ROW (
            "TestCase", "No additional filter",
            "Baseline",
                CALCULATE ( [Blue Baseline Test] ),
            "Optimized",
                CALCULATE ( [Blue Optimized Test] )
        ),
        ROW (
            "TestCase", "Existing Color = Red",
            "Baseline",
                CALCULATE (
                    [Blue Baseline Test],
                    TREATAS ( { "Red" }, Product[Color] )
                ),
            "Optimized",
                CALCULATE (
                    [Blue Optimized Test],
                    TREATAS ( { "Red" }, Product[Color] )
                )
        ),
        ROW (
            "TestCase", "January 2026",
            "Baseline",
                CALCULATE (
                    [Blue Baseline Test],
                    TREATAS ( { "2026-01" }, 'Date'[YearMonth] )
                ),
            "Optimized",
                CALCULATE (
                    [Blue Optimized Test],
                    TREATAS ( { "2026-01" }, 'Date'[YearMonth] )
                )
        ),
        ROW (
            "TestCase", "Region North",
            "Baseline",
                CALCULATE (
                    [Blue Baseline Test],
                    TREATAS ( { "North" }, Region[RegionName] )
                ),
            "Optimized",
                CALCULATE (
                    [Blue Optimized Test],
                    TREATAS ( { "North" }, Region[RegionName] )
                )
        ),
        ROW (
            "TestCase", "Region East - no rows",
            "Baseline",
                CALCULATE (
                    [Blue Baseline Test],
                    TREATAS ( { "East" }, Region[RegionName] )
                ),
            "Optimized",
                CALCULATE (
                    [Blue Optimized Test],
                    TREATAS ( { "East" }, Region[RegionName] )
                )
        )
    )
~~~

TREATAS tạo filter context tương đương một lựa chọn trên dimension. Truy vấn chỉ là harness minh họa; cần dùng đúng cột và giá trị tồn tại trong model thực tế.

### 7.3. Thêm cột Delta và kiểm tra BLANK

Khi so sánh, không chỉ nhìn Delta. Nếu cả hai measure trả BLANK, phép trừ có thể bị diễn giải như 0 trong biểu thức số học. Cần kiểm tra trạng thái BLANK riêng:

~~~dax
DEFINE
    MEASURE Sales[Sales Amount Test] =
        SUM ( Sales[NetAmount] )

    MEASURE Sales[Blue Baseline Test] =
        CALCULATE (
            [Sales Amount Test],
            FILTER (
                ALL ( Product[Color] ),
                Product[Color] = "Blue"
            )
        )

    MEASURE Sales[Blue Optimized Test] =
        CALCULATE (
            [Sales Amount Test],
            Product[Color] = "Blue"
        )

EVALUATE
    ROW (
        "Baseline",
            CALCULATE ( [Blue Baseline Test] ),
        "Optimized",
            CALCULATE ( [Blue Optimized Test] ),
        "Delta",
            CALCULATE ( [Blue Optimized Test] )
                - CALCULATE ( [Blue Baseline Test] ),
        "SameBlankState",
            ISBLANK ( CALCULATE ( [Blue Baseline Test] ) )
                = ISBLANK ( CALCULATE ( [Blue Optimized Test] ) )
    )
~~~

Nếu cần kiểm tra bằng nhau cho số thập phân, định nghĩa tolerance phù hợp với precision và policy nghiệp vụ. Không dùng một tolerance tùy tiện để che sai khác thực.

## 8. Kiểm tra kết quả ở detail, subtotal và total

### 8.1. Detail rows

Ở detail, filter context thường hẹp. Kiểm tra từng Product, Region hoặc Month để phát hiện công thức mới vô tình xóa một filter cần giữ.

### 8.2. Subtotal

Subtotal được tính trong context của nhóm cha. Không giả định subtotal luôn bằng tổng các dòng đã hiển thị, đặc biệt với measure non-additive như distinct count, tỷ lệ hoặc average.

So sánh baseline và optimized trên cùng matrix layout, cùng cấp drill và cùng subtotal settings.

### 8.3. Grand total

Grand total thường tính measure lại trong context tổng, không nhất thiết cộng các kết quả detail. Cần so sánh hai measure tại grand total riêng biệt.

### 8.4. Non-additive measures

Với tỷ lệ, average, distinct count hoặc ranking, không cộng kết quả từng nhóm để suy ra total nếu định nghĩa measure không cho phép. Tối ưu phải giữ nguyên cách measure được đánh giá tại total context.

## 9. Kiểm tra BLANK, zero và phép chia

### 9.1. BLANK không luôn bằng zero

BLANK có thể biểu thị:
- Không có dòng dữ liệu.
- Không có giá trị được ghi nhận.
- Phép tính không áp dụng.
- Dữ liệu chưa sẵn sàng.

Zero là một giá trị số thực. Thay BLANK bằng 0 có thể làm thay đổi chart, average, tỷ lệ và cách người dùng diễn giải.

### 9.2. COALESCE có thay đổi semantics không?

Ví dụ:

~~~dax
Sales Amount - Keep Blank =
SUM ( Sales[NetAmount] )
~~~

~~~dax
Sales Amount - Return Zero =
COALESCE (
    SUM ( Sales[NetAmount] ),
    0
)
~~~

Hai measure không tương đương khi không có dòng phù hợp. Chỉ dùng COALESCE nếu định nghĩa nghiệp vụ yêu cầu hiển thị 0 thay cho BLANK và mọi visual/consumer đã được kiểm tra.

### 9.3. DIVIDE và toán tử chia

DIVIDE có thể trả BLANK hoặc alternate result khi mẫu số bằng 0/BLANK. Toán tử / có hành vi lỗi hoặc kết quả khác tùy trường hợp và cách biểu thức được viết. Không thay thế chỉ để ngắn hơn.

Khi tối ưu tỷ lệ, ghi rõ:
- Mẫu số bằng 0.
- Mẫu số BLANK.
- Tử số BLANK.
- Không có dòng.
- Alternate result có được dùng không.

### 9.4. Precision và tolerance

Với số tiền và tỷ lệ, thống nhất:
- Decimal precision.
- Quy tắc rounding.
- Tolerance so sánh.
- Đơn vị hiển thị.
- Cách so sánh giá trị BLANK.

Một chênh lệch nhỏ có thể do floating-point hoặc rounding, nhưng phải xác định nguồn gốc thay vì tự bỏ qua.

## 10. Kiểm tra filter semantics

### 10.1. CALCULATE và Boolean filter

Boolean filter trong CALCULATE có thể thay filter hiện tại trên cột được chỉ định. Đây là điểm quan trọng khi tối ưu biểu thức có ALL.

### 10.2. KEEPFILTERS

KEEPFILTERS làm điều kiện mới giao với filter hiện có trên cùng cột hoặc bảng liên quan trong biểu thức. Dùng nó khi nghiệp vụ muốn tôn trọng lựa chọn người dùng, không phải thêm vào một cách mặc định.

### 10.3. REMOVEFILTERS và ALL

REMOVEFILTERS và ALL có thể được dùng để loại bỏ filter, nhưng phạm vi cần được xác định chính xác:
- Một cột.
- Một dimension.
- Nhiều cột.
- Toàn bộ filter context theo thiết kế.

Không thay ALL(Table) bằng ALL(Column) hoặc ngược lại mà không có test case bao phủ các thuộc tính dimension khác.

### 10.4. ALLSELECTED

ALLSELECTED thường được dùng cho các phép tính giữ lại một phần filter bên ngoài visual, chẳng hạn percent of selected total. Việc thay nó bằng ALL hoặc REMOVEFILTERS có thể làm thay đổi ý nghĩa theo slicer và visual context.

### 10.5. USERELATIONSHIP và TREATAS

Nếu measure kích hoạt relationship không hoạt động hoặc truyền filter qua TREATAS, cần giữ nguyên:
- Relationship được sử dụng.
- Cột nguồn và đích.
- Hướng filter.
- Hành vi khi giá trị không mapping.
- Filter context đang có.

Đây là nhóm công thức cần test riêng, không suy luận tương đương từ một tổng duy nhất.

## 11. Đo hiệu năng có kiểm soát

### 11.1. Power BI Performance Analyzer

Trong Power BI Desktop:
1. Mở View → Performance Analyzer.
2. Bắt đầu recording.
3. Refresh visual hoặc thực hiện cùng thao tác.
4. Ghi thời gian từng visual.
5. Copy query nếu cần phân tích sâu.
6. Lặp lại với cùng trạng thái filter và model.

Performance Analyzer giúp xác định visual hoặc truy vấn cần điều tra. Nó không thay thế kiểm tra tính đúng của measure.

### 11.2. DAX Studio

DAX Studio có thể hỗ trợ:
- Chạy cùng DAX query nhiều lần.
- Server Timings.
- Query Plan.
- Thời gian tổng.
- Số truy vấn Storage Engine.
- Thời gian Formula Engine và Storage Engine theo phiên bản/cấu hình.

Dùng cùng một query shape cho baseline và optimized. Đọc Server Timings để xem thay đổi đến từ Formula Engine, Storage Engine, số lần quét hay cache.

### 11.3. Cache

Phân biệt:
- Cold cache: kết quả chưa có trong cache liên quan.
- Warm cache: truy vấn được chạy khi một phần kết quả đã được cache.

Không so baseline cold cache với optimized warm cache. Có thể chạy theo hai nhóm riêng:
- Đo cold-cache theo quy trình được kiểm soát.
- Đo warm-cache sau một số lượt warm-up giống nhau.

Nếu không thể xóa cache một cách kiểm soát, ghi rõ phương pháp và giới hạn benchmark.

### 11.4. Số lần chạy

Một quy trình benchmark thực tế:
1. Chạy warm-up cho cả hai phiên bản.
2. Chạy baseline và optimized nhiều lần trong cùng điều kiện.
3. Luân phiên thứ tự hoặc dùng cùng quy tắc thứ tự để giảm bias.
4. Ghi từng lần chạy.
5. Dùng median để giảm ảnh hưởng outlier.
6. Ghi cả min/max hoặc phân vị nếu cần.

Không kết luận từ một lần chạy đơn lẻ.

### 11.5. Các yếu tố gây nhiễu

Ghi nhận:
- CPU/memory và tải máy.
- Dataset size và model state.
- Concurrent users.
- Refresh hoặc background operation.
- Cache state.
- Query result cache.
- Network và service load.
- Visual rendering time so với query execution time.

Một visual chậm không nhất thiết do measure; có thể do render, network, model size hoặc nhiều visual cùng truy vấn.

## 12. Phân tích kết quả benchmark

### 12.1. Bảng ghi nhận

| Phiên bản | Lần chạy | Query duration | Formula Engine | Storage Engine | Ghi chú |
|---|---:|---:|---:|---:|---|
| Baseline | 1 | ... | ... | ... | Warm/cold |
| Baseline | 2 | ... | ... | ... | Warm/cold |
| Optimized | 1 | ... | ... | ... | Warm/cold |
| Optimized | 2 | ... | ... | ... | Warm/cold |

Điền số đo thực tế. Không tự tạo benchmark giả định rồi trình bày như kết quả đã chạy.

### 12.2. Tính mức cải thiện

Improvement (%) = (Baseline Median − Optimized Median) / Baseline Median × 100%, nếu baseline median lớn hơn 0.

Nếu kết quả âm, phiên bản optimized chậm hơn theo phép đo đó. Nếu chênh lệch nằm trong nhiễu đo, kết luận là chưa thấy cải thiện đáng tin cậy.

### 12.3. Median thay vì chỉ average

Median ít bị một lần chạy bất thường chi phối hơn. Có thể báo cáo median cùng min/max và số lần chạy. Nếu phân bố thời gian rất rộng, điều tra nguồn biến động trước khi đưa ra kết luận.

### 12.4. Không nhầm thời gian visual và thời gian DAX

Performance Analyzer có thể cho thấy các thành phần như DAX query, DirectQuery, visual display. DAX Studio tập trung vào truy vấn model. So sánh đúng cùng loại thời gian và nêu rõ metric đang dùng.

## 13. Tiêu chí PASS/FAIL cho tối ưu

### 13.1. Correctness gate

PASS khi:
- Tất cả test case bắt buộc có kết quả tương đương.
- BLANK/zero behavior giống nhau.
- Filter context và totals đúng.
- RLS không bị thay đổi.
- Kiểu dữ liệu và format không gây hiểu nhầm.
- Không có lỗi truy vấn hoặc cảnh báo mới.

FAIL khi có bất kỳ khác biệt không được phê duyệt nào trong phạm vi semantics.

### 13.2. Performance gate

PASS khi:
- Median query duration cải thiện theo mục tiêu hoặc có lợi ích vận hành được chấp nhận.
- Không tăng đáng kể chi phí ở context khác.
- Không gây regression cho visual hoặc measure phụ thuộc.
- Kết quả có thể lặp lại trong cùng điều kiện.

Nếu hiệu năng không cải thiện nhưng tính đúng vẫn đạt, có thể giữ thay đổi vì lý do readability/maintainability, nhưng ghi đúng mục tiêu.

### 13.3. Regression gate

Sau khi thay đổi:
- Chạy lại toàn bộ test pack.
- Kiểm tra report pages liên quan.
- Kiểm tra measure phụ thuộc.
- Kiểm tra role.
- Kiểm tra total và drill.
- Lưu phiên bản trước và sau.

Không publish chỉ dựa trên việc một card tổng trả về cùng số.

## 14. Ví dụ báo cáo kết quả thử nghiệm

### 14.1. Kết quả tính đúng trên dataset minh họa

| Ca thử | Baseline Blue Sales | Optimized Blue Sales | Delta | Kết quả |
|---|---:|---:|---:|---|
| Không filter | 300 | 300 | 0 | PASS |
| Color = Red | 300 | 300 | 0 | PASS |
| January 2026 | 100 | 100 | 0 | PASS |
| Region North | 100 | 100 | 0 | PASS |
| Region South | 200 | 200 | 0 | PASS |
| Region East | BLANK | BLANK | — | PASS |
| ProductKey = 2 | BLANK | BLANK | — | PASS |

Delta để trống khi cả hai kết quả BLANK. Cột trạng thái BLANK được kiểm tra riêng.

### 14.2. Kết quả hiệu năng

Bảng benchmark cần được điền sau khi chạy trên model đại diện. Ví dụ cách viết báo cáo:

- Môi trường: ghi phiên bản Power BI/engine và cấu hình.
- Dataset: ghi snapshot ID và số dòng.
- Query: ghi DAX query và filter context.
- Cache: ghi cold/warm.
- Repetitions: ghi số lần.
- Baseline median: ghi số đo.
- Optimized median: ghi số đo.
- Improvement: tính từ median.
- Kết luận: nhanh hơn, tương đương trong sai số đo hoặc chậm hơn.

Không điền số giả định vào báo cáo kết quả thật.

### 14.3. Quyết định chấp nhận

Chấp nhận công thức mới khi:
1. Correctness gate PASS.
2. Performance gate đạt mục tiêu hoặc lý do thay đổi được ghi rõ.
3. Regression pack PASS.
4. Reviewer xác nhận DAX và định nghĩa metric.
5. Có rollback path về phiên bản trước.

## 15. Tổ chức regression test pack

### 15.1. Test inventory

Mỗi test case nên có:
- Test ID.
- Measure.
- Phiên bản baseline.
- Phiên bản optimized.
- Dataset snapshot.
- Filter context.
- Role.
- Expected result.
- Actual result.
- Tolerance.
- Status.
- Evidence link hoặc query.

### 15.2. Test data và expected results

Lưu bộ dữ liệu nhỏ với kết quả expected đã được tính độc lập. Với dữ liệu lớn, lưu snapshot ID và checksum hoặc aggregate control totals.

Expected result không nên được tạo bằng chính công thức đang kiểm thử; nếu không, cùng một lỗi có thể xuất hiện ở cả hai phía và test vẫn PASS giả.

### 15.3. Chạy lại khi có thay đổi

Chạy regression test khi:
- Measure được sửa.
- Relationship thay đổi.
- Dimension thêm cột hoặc đổi key.
- Data type thay đổi.
- Calculation group thay đổi.
- Power BI/Analysis Services engine được nâng cấp.
- RLS hoặc role được cập nhật.
- Dataset được chuyển sang Import/DirectQuery hoặc composite model thay đổi.

### 15.4. Versioning

Lưu:
- DAX baseline.
- DAX optimized.
- Ngày sửa.
- Người review.
- Lý do tối ưu.
- Test pack version.
- Benchmark evidence.
- Quyết định publish/rollback.

## 16. Lỗi thường gặp khi so sánh trước và sau

- Chạy hai phiên bản trên hai dataset khác nhau.
- Chỉ kiểm tra grand total.
- Không test filter hiện có trên cột bị thay đổi.
- Dùng ALL(Table) thay cho ALL(Column) mà không đánh giá semantics.
- Thêm KEEPFILTERS khiến filter behavior đổi.
- Coi BLANK bằng zero.
- So sánh một lần chạy cold với một lần warm.
- Đo cả visual rendering ở một phía nhưng chỉ đo DAX query ở phía còn lại.
- Dùng dataset nhỏ để kết luận hiệu năng sản xuất.
- Chỉ so sánh average và bỏ qua outlier.
- Không kiểm tra RLS.
- Viết expected result từ chính công thức optimized.
- Publish mà không có rollback hoặc regression pack.

## 17. Checklist kiểm thử tối ưu DAX

### Chuẩn bị

- [ ] Có mục tiêu tối ưu và measure cụ thể.
- [ ] Baseline DAX được lưu.
- [ ] Dataset snapshot được cố định.
- [ ] Model, relationship và engine giống nhau.
- [ ] Filter context và role được ghi.
- [ ] Expected result được xác định độc lập.

### Correctness

- [ ] Default context.
- [ ] Dimension filters.
- [ ] Multi-select.
- [ ] Date filters.
- [ ] Detail/subtotal/grand total.
- [ ] No rows.
- [ ] BLANK và zero.
- [ ] Negative/edge values khi phù hợp.
- [ ] Relationship và context transition.
- [ ] RLS.
- [ ] Data type và formatting.

### Performance

- [ ] Dùng cùng query shape.
- [ ] Cache state được ghi.
- [ ] Có warm-up.
- [ ] Có nhiều lần chạy.
- [ ] Median được tính.
- [ ] Formula Engine và Storage Engine được xem xét.
- [ ] Visual rendering không bị nhầm với DAX query time.
- [ ] Dataset có quy mô đại diện.

### Quyết định

- [ ] Correctness gate PASS.
- [ ] Performance result được diễn giải đúng.
- [ ] Regression pack PASS.
- [ ] Có reviewer và evidence.
- [ ] Có rollback path.

## 18. Bài tập thực hành

Dùng mô hình Sales, Product, Date và Region ở mục 3.

### Bài 1 — Xác định semantics

Giải thích vì sao FILTER(ALL(Product[Color]), Product[Color] = "Blue") có thể được thay bằng Boolean filter Product[Color] = "Blue" trong CALCULATE ở ví dụ này. Nêu ít nhất hai trường hợp thay đổi phạm vi ALL có thể làm kết quả khác.

### Bài 2 — Tính expected result

Tính Blue Sales khi:
- Không filter.
- Color = Red.
- Date = January 2026.
- Region = South.
- Region = East.
- ProductKey = 2.

Giải thích trường hợp nào trả BLANK.

### Bài 3 — So sánh SUMX và SUM

Viết hai measure tổng Quantity, một dùng SUMX trên cột Quantity và một dùng SUM. Nêu điều kiện để hai measure tương đương và một trường hợp không thể thay trực tiếp.

### Bài 4 — Thiết kế test matrix

Tạo ít nhất tám test case gồm default, dimension, date, multi-select, no rows, detail, total và RLS. Với mỗi ca ghi filter context và expected result.

### Bài 5 — Viết DAX query

Viết truy vấn DAX dùng DEFINE và SUMMARIZECOLUMNS để hiển thị baseline, optimized và delta theo YearMonth và RegionName.

### Bài 6 — BLANK và zero

Giải thích vì sao chỉ so sánh Delta có thể bỏ sót khác biệt BLANK/zero. Viết một phép kiểm tra SameBlankState.

### Bài 7 — Thiết kế benchmark

Đề xuất quy trình benchmark bằng Performance Analyzer hoặc DAX Studio, gồm cache, warm-up, số lần chạy, median và các yếu tố gây nhiễu.

### Bài 8 — Quyết định publish

Baseline median là 420 ms, optimized median là 390 ms, nhưng một test case RLS trả kết quả khác. Nêu quyết định và điều kiện để được publish.

## 19. Gợi ý tự đối chiếu

### Bài 1

Trong ví dụ, ALL chỉ xóa filter trên Product[Color]. Boolean filter trong CALCULATE cũng thay filter hiện có trên cột Color. Các filter trên ProductKey, Date và Region vẫn còn. Nếu đổi thành ALL(Product), các filter khác trên dimension Product có thể bị xóa; nếu thêm KEEPFILTERS, filter Color hiện có được giao với Blue thay vì bị thay thế.

### Bài 2

- Không filter: 300.
- Color = Red: 300 vì measure thay filter Color bằng Blue.
- January 2026: 100.
- Region South: 200.
- Region East: BLANK vì không có dòng fact phù hợp.
- ProductKey = 2: BLANK vì ProductKey 2 là Red, không giao với Color Blue.

### Bài 3

Baseline: SUMX(Sales, Sales[Quantity]). Optimized: SUM(Sales[Quantity]). Hai công thức tương đương khi biểu thức iterator chỉ là một cột số trực tiếp và cùng filter context. Không thể thay bằng SUM trên một cột khác nếu SUMX đang tính Quantity nhân UnitPrice trừ Discount theo từng dòng.

### Bài 4

Một bộ test hợp lý gồm không filter, Color = Red, ProductKey = 2, January 2026, Region South, nhiều Region, Region không có dữ liệu, matrix subtotal/grand total và từng RLS role. Ghi expected result độc lập cho từng test.

### Bài 5

Dùng DEFINE để khai báo hai measure test và SUMMARIZECOLUMNS theo 'Date'[YearMonth], Region[RegionName]. Đặt cả baseline và optimized trong cùng query để hai measure được đánh giá dưới cùng grouping context.

### Bài 6

Khi cả hai kết quả BLANK, phép trừ có thể cho Delta tương đương 0 trong biểu thức số. Kiểm tra thêm ISBLANK(Baseline) = ISBLANK(Optimized) để xác nhận trạng thái rỗng giống nhau.

### Bài 7

Cố định model, data snapshot, query và filter. Warm-up cả hai, chạy nhiều lần, giữ cache protocol nhất quán, ghi từng lần và dùng median. Dùng Performance Analyzer để tìm visual chậm; dùng DAX Studio Server Timings/Query Plan để phân tích query engine. Ghi cấu hình, tải máy và thời gian rendering riêng.

### Bài 8

Không publish. Correctness gate thất bại vì RLS cho kết quả khác, dù optimized median nhanh hơn khoảng 7,1%. Phải điều tra filter/security semantics, sửa công thức và chạy lại toàn bộ regression pack. Tính đúng và security là điều kiện bắt buộc trước khi chấp nhận cải thiện hiệu năng.

## Ghi nhớ để áp dụng

Tối ưu DAX phải bắt đầu từ baseline có thể tái lập. Giữ nguyên model, dataset, filter context và role; xác định expected result độc lập; chạy baseline và optimized trên cùng tập ca thử. Kiểm tra detail, subtotal, grand total, filter semantics, BLANK, zero, relationship và RLS trước khi đo tốc độ.

Chỉ thay đổi biểu thức khi hiểu rõ phạm vi filter. Boolean filter, FILTER, ALL, KEEPFILTERS, REMOVEFILTERS, ALLSELECTED, USERELATIONSHIP và TREATAS có hành vi khác nhau theo context. Một rewrite đúng trong một card có thể sai ở matrix hoặc dưới role khác.

Đo hiệu năng bằng quy trình có kiểm soát: cùng query, cùng cache protocol, warm-up, nhiều lần chạy và median. Dùng Performance Analyzer để định vị visual; dùng DAX Studio để xem Server Timings và Query Plan. Không tuyên bố cải thiện nếu số đo nằm trong nhiễu hoặc dataset không đại diện.

Trước khi publish công thức tối ưu, hãy xác nhận: **kết quả có tương đương ở mọi ca bắt buộc không? BLANK có được giữ đúng không? filter và RLS có còn đúng không? median hiệu năng có cải thiện đáng tin không? regression pack và rollback đã sẵn sàng chưa?**
