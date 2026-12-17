# Truy vấn kết quả theo nhóm trong DAX query view để đối chiếu với SQL

Nhóm BI vừa cập nhật measure doanh thu trong Power BI. Báo cáo hiển thị tổng doanh thu theo chi nhánh và tháng, nhưng bộ phận dữ liệu muốn xác nhận kết quả có khớp với truy vấn SQL trên kho dữ liệu hay không. So sánh hai con số tổng toàn công ty chưa đủ: một chi nhánh có thể bị thiếu doanh thu trong khi chi nhánh khác bị cộng thừa, khiến tổng cuối cùng vẫn trùng nhau.

Trong chương **DAX nâng cao và kiểm thử** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn chạy truy vấn nhóm trong **DAX query view** và đối chiếu kết quả với SQL GROUP BY. Người học sẽ dùng DEFINE để khai báo measure phục vụ kiểm thử, EVALUATE để trả bảng kết quả và SUMMARIZECOLUMNS để nhóm theo chi nhánh, tháng hoặc sản phẩm. Bài học cũng trình bày cách căn chỉnh độ hạt, bộ lọc, phép đếm, BLANK/NULL và quan hệ mô hình trước khi kết luận hai kết quả có khớp.

> **Nguyên tắc:** Đối chiếu đúng nghĩa là so sánh cùng một chỉ số, cùng độ hạt, cùng khoảng thời gian, cùng bộ lọc và cùng quy tắc xử lý dữ liệu. DAX và SQL có cú pháp khác nhau; điều cần khớp là định nghĩa nghiệp vụ và tập bản ghi được tính.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của DAX query view trong kiểm thử semantic model.
2. Phân biệt truy vấn DAX với measure được lưu trong mô hình.
3. Dùng DEFINE, EVALUATE và ORDER BY trong một DAX query.
4. Dùng SUMMARIZECOLUMNS để tạo kết quả theo nhóm.
5. Viết truy vấn SQL GROUP BY tương ứng với truy vấn DAX.
6. Căn chỉnh bộ lọc trạng thái, thời gian, chi nhánh và sản phẩm.
7. Đối chiếu tổng tiền và số lượng đơn hàng theo từng nhóm.
8. Nhận biết sai lệch do quan hệ, khóa trùng, join fan-out, BLANK/NULL và khác biệt độ hạt.
9. Thiết kế quy trình kiểm thử có expected result, edge cases và bằng chứng truy vấn.

## 2. DAX query view dùng để làm gì?

DAX query view là nơi viết và chạy truy vấn DAX trực tiếp trên semantic model trong Power BI. Truy vấn trả về một bảng kết quả để kiểm tra logic measure, nhóm dữ liệu hoặc xác minh kết quả trước khi dùng trong visual.

Truy vấn DAX trong query view có thể:

- Đọc các bảng và cột trong semantic model.
- Gọi measure đã tồn tại trong model.
- Khai báo measure tạm trong phạm vi truy vấn bằng DEFINE MEASURE.
- Trả về bảng bằng EVALUATE.
- Sắp xếp kết quả bằng ORDER BY.

Measure khai báo trong truy vấn chỉ phục vụ lần chạy query đó; nó không tự được thêm thành measure lưu trong model. Nếu logic kiểm thử đã được xác nhận và cần dùng trong báo cáo, hãy tạo hoặc cập nhật measure ở model theo quy trình phát triển.

### 2.1. Mở DAX query view

Trong Power BI Desktop:

1. Mở semantic model cần kiểm thử.
2. Chọn DAX query view ở thanh điều hướng hoặc từ menu View, tùy phiên bản Power BI Desktop.
3. Tạo một truy vấn mới.
4. Dán câu lệnh DAX và chọn Run.
5. Đọc bảng kết quả trong vùng Results.

Tên và vị trí lệnh có thể thay đổi theo phiên bản. DAX query view chạy truy vấn DAX trên model đang mở; truy vấn SQL đối chiếu phải được chạy riêng trên nguồn dữ liệu bằng công cụ SQL phù hợp.

### 2.2. Cấu trúc truy vấn DAX cơ bản

~~~dax
DEFINE
    MEASURE 'FactSales'[Sales Revenue - Test] =
        SUM ( 'FactSales'[NetSalesVND] )

EVALUATE
    SUMMARIZECOLUMNS (
        'DimBranch'[BranchName],
        "Sales Revenue", [Sales Revenue - Test]
    )

ORDER BY
    'DimBranch'[BranchName]
~~~

Ý nghĩa:

- DEFINE khai báo measure hoặc biến dùng trong truy vấn.
- MEASURE tạo measure ở phạm vi query.
- EVALUATE bắt đầu biểu thức trả về một bảng.
- SUMMARIZECOLUMNS tạo kết quả theo nhóm.
- ORDER BY sắp xếp các dòng kết quả.

Một DAX query cần ít nhất một câu lệnh EVALUATE. Có thể có DEFINE ở phía trước để chuẩn bị measure hoặc biến.

## 3. Tình huống và mô hình dữ liệu mẫu

Một nhà bán lẻ muốn đối chiếu doanh thu hoàn tất và số đơn hàng theo chi nhánh, tháng giữa Power BI và SQL.

### 3.1. Bảng DimBranch

| BranchKey | BranchName |
|---|---|
| B01 | HCM |
| B02 | Hanoi |

### 3.2. Bảng DimDate

| Date (một dòng cho mỗi ngày) | YearMonth |
|---|---|
| 01/01/2025, 02/01/2025, ..., 31/01/2025 | 2025-01 |
| 01/02/2025, 02/02/2025, ..., 28/02/2025 | 2025-02 |

Trong model thực tế, DimDate có một dòng cho mỗi ngày và cột YearMonth được tính từ Date. Bảng được đánh dấu là Date table và có quan hệ một–nhiều tới FactSales.

### 3.3. Bảng FactSales

Mỗi dòng là một dòng giao dịch bán hàng. OrderID là mã đơn; một đơn có thể có nhiều dòng hàng trong hệ thống thật.

| SalesLineKey | OrderID | OrderDate | BranchKey | NetSalesVND | OrderStatus |
|---|---|---|---|---:|---|
| L001 | O1001 | 05/01/2025 | B01 | 100.000 | COMPLETED |
| L002 | O1002 | 10/01/2025 | B01 | 200.000 | COMPLETED |
| L003 | O1003 | 12/01/2025 | B01 | 150.000 | COMPLETED |
| L004 | O1004 | 15/01/2025 | B02 | 120.000 | COMPLETED |
| L005 | O1005 | 20/01/2025 | B02 | 180.000 | COMPLETED |
| L006 | O1006 | 21/01/2025 | B02 | 50.000 | CANCELLED |
| L007 | O1007 | 02/02/2025 | B01 | 250.000 | COMPLETED |
| L008 | O1008 | 03/02/2025 | B01 | 100.000 | COMPLETED |
| L009 | O1009 | 05/02/2025 | B02 | 130.000 | COMPLETED |
| L010 | O1010 | 08/02/2025 | B02 | 220.000 | COMPLETED |

Các số tiền được ghi bằng VND; dấu chấm là dấu phân tách hàng nghìn.

### 3.4. Quan hệ trong semantic model

Mô hình có hai quan hệ active:

| Bảng phía một | Bảng phía nhiều | Cardinality | Hướng lọc |
|---|---|---|---|
| DimBranch[BranchKey] | FactSales[BranchKey] | 1:* | Single |
| DimDate[Date] | FactSales[OrderDate] | 1:* | Single |

~~~mermaid
flowchart LR
    Branch["DimBranch<br/>một dòng / chi nhánh"] -->|"1 : *"| Fact["FactSales<br/>một dòng / dòng bán hàng"]
    Date["DimDate<br/>một dòng / ngày"] -->|"1 : *"| Fact
~~~

Khóa ở phía dimension phải duy nhất. Nếu DimBranch có hai dòng cùng BranchKey hoặc DimDate có hai dòng cùng Date, quan hệ không còn đúng độ hạt và kết quả tổng hợp có thể sai.

## 4. Chuẩn hóa định nghĩa measure trước khi đối chiếu

Định nghĩa KPI của bài thực hành:

- Doanh thu chỉ tính dòng có OrderStatus = COMPLETED.
- Doanh thu là tổng NetSalesVND ở độ hạt dòng bán hàng.
- Số đơn hàng là số OrderID phân biệt trong các dòng COMPLETED.
- Ngày phân nhóm là OrderDate, liên kết với DimDate[Date].
- Kết quả được nhóm theo BranchName và YearMonth.

### 4.1. Measure doanh thu

~~~dax
Sales Revenue =
CALCULATE (
    SUM ( 'FactSales'[NetSalesVND] ),
    'FactSales'[OrderStatus] = "COMPLETED"
)
~~~

### 4.2. Measure số đơn hàng hoàn tất

~~~dax
Completed Orders =
CALCULATE (
    DISTINCTCOUNT ( 'FactSales'[OrderID] ),
    'FactSales'[OrderStatus] = "COMPLETED",
    'FactSales'[OrderID] <> BLANK ()
)
~~~

Điều kiện OrderID khác BLANK được thêm để tương đương với COUNT(DISTINCT OrderID) của SQL, vốn không đếm giá trị NULL. Nếu hệ thống quy định OrderID không được trống, đây cũng là một kiểm tra chất lượng dữ liệu cần thực hiện.

### 4.3. Lưu ý về bộ lọc trạng thái

Điều kiện FactSales[OrderStatus] = COMPLETED trong CALCULATE là định nghĩa cố định của measure. Nếu có filter context trên chính cột OrderStatus, điều kiện này mặc định thay thế bộ lọc đó.

Nếu yêu cầu là giữ lựa chọn trạng thái hiện tại và chỉ lấy phần giao với COMPLETED, có thể dùng:

~~~dax
Sales Revenue (Intersect Status) =
CALCULATE (
    SUM ( 'FactSales'[NetSalesVND] ),
    KEEPFILTERS (
        'FactSales'[OrderStatus] = "COMPLETED"
    )
)
~~~

Khi đối chiếu SQL, phải chọn cùng một chính sách. Truy vấn SQL ở bài này dùng WHERE OrderStatus = 'COMPLETED', nghĩa là kết quả được giới hạn cố định ở trạng thái hoàn tất.

## 5. Viết truy vấn nhóm bằng SUMMARIZECOLUMNS

SUMMARIZECOLUMNS tạo bảng kết quả bằng cách nhóm theo các cột được chỉ định và tính biểu thức cho từng nhóm. Đây là mẫu phù hợp để đối chiếu với GROUP BY trong SQL.

### 5.1. Truy vấn DAX đầy đủ

Mở DAX query view và chạy:

~~~dax
DEFINE
    MEASURE 'FactSales'[Sales Revenue - Query] =
        CALCULATE (
            SUM ( 'FactSales'[NetSalesVND] ),
            'FactSales'[OrderStatus] = "COMPLETED"
        )

    MEASURE 'FactSales'[Completed Orders - Query] =
        CALCULATE (
            DISTINCTCOUNT ( 'FactSales'[OrderID] ),
            'FactSales'[OrderStatus] = "COMPLETED",
            'FactSales'[OrderID] <> BLANK ()
        )

EVALUATE
    SUMMARIZECOLUMNS (
        'DimBranch'[BranchKey],
        'DimBranch'[BranchName],
        'DimDate'[YearMonth],
        "Sales Revenue", [Sales Revenue - Query],
        "Completed Orders", [Completed Orders - Query]
    )

ORDER BY
    'DimBranch'[BranchKey],
    'DimBranch'[BranchName],
    'DimDate'[YearMonth]
~~~

Truy vấn trả về một dòng cho mỗi tổ hợp chi nhánh và tháng có ít nhất một biểu thức không BLANK.

### 5.2. Cách đọc từng phần

1. DEFINE MEASURE khai báo hai measure tạm để kết quả kiểm thử độc lập với tên measure đã có trong model.
2. Các cột group-by là BranchKey, BranchName và YearMonth.
3. Các biểu thức sau cặp tên/giá trị tạo cột Sales Revenue và Completed Orders.
4. SUMMARIZECOLUMNS nhận filter context của query và các quan hệ trong semantic model.
5. ORDER BY giúp kết quả dễ so sánh với bảng SQL.

Nếu model đã có measure chuẩn Sales Revenue và Completed Orders, có thể bỏ phần DEFINE và gọi trực tiếp measure đã lưu. Khi kiểm thử một measure mới, query-scoped measure giúp cô lập logic đang thử nghiệm.

### 5.3. Kết quả kỳ vọng

| BranchKey | BranchName | YearMonth | Sales Revenue (VND) | Completed Orders |
|---|---|---|---:|---:|
| B01 | HCM | 2025-01 | 450.000 | 3 |
| B01 | HCM | 2025-02 | 350.000 | 2 |
| B02 | Hanoi | 2025-01 | 300.000 | 2 |
| B02 | Hanoi | 2025-02 | 350.000 | 2 |
| **Tổng kiểm tra** | | | **1.450.000** | **9** |

Dòng tổng trong bảng là số đối chiếu tính tay; truy vấn DAX ở trên trả các nhóm chi tiết, không tự thêm dòng tổng.

## 6. Viết truy vấn SQL tương ứng

Truy vấn SQL cần dùng cùng bảng nguồn, khóa nối, điều kiện trạng thái, độ hạt và biểu thức tổng hợp:

~~~sql
SELECT
    b.BranchKey,
    b.BranchName,
    d.YearMonth,
    SUM ( f.NetSalesVND ) AS SalesRevenue,
    COUNT ( DISTINCT f.OrderID ) AS CompletedOrders
FROM dbo.FactSales AS f
INNER JOIN dbo.DimBranch AS b
    ON b.BranchKey = f.BranchKey
INNER JOIN dbo.DimDate AS d
    ON d.[Date] = f.OrderDate
WHERE
    f.OrderStatus = 'COMPLETED'
    AND f.OrderID IS NOT NULL
GROUP BY
    b.BranchKey,
    b.BranchName,
    d.YearMonth
ORDER BY
    b.BranchKey,
    b.BranchName,
    d.YearMonth;
~~~

Tên schema và bảng trong ví dụ là minh họa; thay bằng tên thực tế ở kho dữ liệu. Truy vấn SQL chạy trên nguồn bằng công cụ SQL, không chạy bên trong DAX query view.

### 6.1. Đối chiếu từng thành phần

| Ý nghĩa | DAX | SQL |
|---|---|---|
| Bảng giao dịch | FactSales | dbo.FactSales |
| Khóa và tên chi nhánh | DimBranch[BranchKey], DimBranch[BranchName] qua quan hệ | JOIN DimBranch |
| Tháng | DimDate[YearMonth] qua quan hệ | JOIN DimDate |
| Lọc trạng thái | CALCULATE với OrderStatus = COMPLETED | WHERE OrderStatus = 'COMPLETED' |
| Tổng doanh thu | SUM(NetSalesVND) | SUM(NetSalesVND) |
| Đếm đơn phân biệt | DISTINCTCOUNT(OrderID) | COUNT(DISTINCT OrderID) |
| Nhóm kết quả | SUMMARIZECOLUMNS | GROUP BY |
| Sắp xếp | ORDER BY trong DAX query | ORDER BY trong SQL |

### 6.2. Kết quả SQL kỳ vọng

| BranchKey | BranchName | YearMonth | SalesRevenue | CompletedOrders |
|---|---|---|---:|---:|
| B01 | HCM | 2025-01 | 450.000 | 3 |
| B01 | HCM | 2025-02 | 350.000 | 2 |
| B02 | Hanoi | 2025-01 | 300.000 | 2 |
| B02 | Hanoi | 2025-02 | 350.000 | 2 |

Tổng doanh thu SQL là 1.450.000 VND và tổng số đơn hoàn tất là 9. Hai bảng nhóm cần khớp theo từng cặp BranchName–YearMonth, không chỉ khớp tổng toàn bộ.

## 7. Lọc truy vấn nhóm theo một chi nhánh hoặc khoảng thời gian

Khi cần kiểm tra một phần dữ liệu, có thể thêm filter argument vào SUMMARIZECOLUMNS.

### 7.1. Lọc chi nhánh bằng TREATAS

~~~dax
DEFINE
    MEASURE 'FactSales'[Sales Revenue - Query] =
        CALCULATE (
            SUM ( 'FactSales'[NetSalesVND] ),
            'FactSales'[OrderStatus] = "COMPLETED"
        )

EVALUATE
    SUMMARIZECOLUMNS (
        'DimBranch'[BranchKey],
        'DimBranch'[BranchName],
        'DimDate'[YearMonth],
        TREATAS (
            { "B01" },
            'DimBranch'[BranchKey]
        ),
        "Sales Revenue", [Sales Revenue - Query]
    )

ORDER BY
    'DimDate'[YearMonth]
~~~

TREATAS áp tập khóa B01 lên cột BranchKey. Dùng khóa ổn định giúp tránh trường hợp nhiều chi nhánh có cùng tên hiển thị.

SQL tương ứng:

~~~sql
SELECT
    b.BranchKey,
    b.BranchName,
    d.YearMonth,
    SUM ( f.NetSalesVND ) AS SalesRevenue
FROM dbo.FactSales AS f
INNER JOIN dbo.DimBranch AS b
    ON b.BranchKey = f.BranchKey
INNER JOIN dbo.DimDate AS d
    ON d.[Date] = f.OrderDate
WHERE
    f.OrderStatus = 'COMPLETED'
    AND b.BranchKey = 'B01'
GROUP BY
    b.BranchKey,
    b.BranchName,
    d.YearMonth
ORDER BY
    d.YearMonth;
~~~

### 7.2. Lọc khoảng thời gian

Trong DAX query, có thể áp bộ lọc ngày bằng DATESBETWEEN:

~~~dax
EVALUATE
    CALCULATETABLE (
        SUMMARIZECOLUMNS (
            'DimBranch'[BranchKey],
            'DimBranch'[BranchName],
            'DimDate'[YearMonth],
            "Sales Revenue", [Sales Revenue]
        ),
        DATESBETWEEN (
            'DimDate'[Date],
            DATE ( 2025, 1, 1 ),
            DATE ( 2025, 2, 28 )
        )
    )

ORDER BY
    'DimBranch'[BranchKey],
    'DimBranch'[BranchName],
    'DimDate'[YearMonth]
~~~

SQL tương ứng dùng cùng hai mốc ngày:

~~~sql
WHERE
    f.OrderStatus = 'COMPLETED'
    AND f.OrderDate >= '2025-01-01'
    AND f.OrderDate <  '2025-03-01'
~~~

Dùng điều kiện nhỏ hơn ngày đầu tháng kế tiếp giúp bao gồm trọn ngày cuối kỳ nếu cột nguồn là DateTime. Nếu cột nguồn đã là Date, có thể dùng BETWEEN '2025-01-01' AND '2025-02-28'. Trong ví dụ này OrderDate là Date nên hai cách đều cho cùng tập ngày.

## 8. Hiểu độ hạt và vì sao tổng có thể lệch

Độ hạt là mức chi tiết mà mỗi dòng kết quả đại diện. Trước khi so sánh, phải chắc chắn DAX và SQL đang nhóm ở cùng độ hạt.

### 8.1. Độ hạt của bài thực hành

| Bảng | Một dòng đại diện cho |
|---|---|
| FactSales | Một dòng bán hàng |
| DimBranch | Một chi nhánh |
| DimDate | Một ngày |
| Kết quả DAX/SQL | Một chi nhánh trong một tháng |

Nếu DAX nhóm theo BranchName và YearMonth nhưng SQL chỉ nhóm theo BranchName, hai kết quả không thể so sánh từng dòng trực tiếp. Một bên có nhiều dòng hơn vì chi tiết hơn.

### 8.2. Đếm dòng bán hàng khác đếm đơn hàng

FactSales có thể chứa nhiều dòng hàng cho một OrderID:

| OrderID | SalesLineKey | NetSalesVND |
|---|---|---:|
| O2001 | L101 | 100.000 |
| O2001 | L102 | 200.000 |

Trong ví dụ này:

- Số dòng bán hàng = 2.
- Số đơn hàng phân biệt = 1.
- Doanh thu = 300.000 VND.

COUNTROWS(FactSales) không tương đương DISTINCTCOUNT(FactSales[OrderID]). SQL COUNT(*) cũng không tương đương COUNT(DISTINCT OrderID).

### 8.3. Join fan-out làm nhân doanh thu

Nếu SQL join FactSales với một bảng bridge có nhiều dòng cho mỗi ProductKey, một dòng bán hàng có thể xuất hiện nhiều lần sau join. SUM khi đó bị nhân theo số dòng bridge.

Ví dụ một sản phẩm thuộc hai nhóm:

| ProductKey | Segment |
|---|---|
| P01 | Online |
| P01 | Retail |

Một dòng FactSales của P01 có thể được nhân thành hai dòng sau join. Nếu mục tiêu chỉ là lọc sản phẩm thuộc một nhóm, hãy dùng EXISTS, lọc qua khóa duy nhất hoặc thiết kế phép phân bổ rõ ràng. Không cộng doanh thu đã nhân bản như thể đó là doanh thu gốc.

Trong Power BI, quan hệ many-to-many hoặc bridge cũng có thể tạo kết quả không như dự kiến nếu hướng lọc và độ hạt chưa được xác định. Đối chiếu phải kiểm tra cả logic quan hệ trong model và các JOIN trong SQL.

## 9. Khác biệt ngữ nghĩa cần kiểm soát

Ngay cả khi hai truy vấn có cùng tên cột và cùng phép SUM, kết quả vẫn có thể khác do ngữ nghĩa của DAX model và SQL source.

### 9.1. BLANK trong DAX và NULL trong SQL

| Tình huống | DAX | SQL |
|---|---|---|
| SUM bỏ qua giá trị trống | SUM thường bỏ qua BLANK | SUM bỏ qua NULL |
| Đếm mã đơn khác trống | DISTINCTCOUNT có thể tính BLANK là một giá trị phân biệt | COUNT(DISTINCT) bỏ qua NULL |
| Không có dòng phù hợp | Measure SUM thường trả BLANK | SUM sau WHERE không tạo nhóm; trong một nhóm có dòng nhưng tất cả giá trị NULL, SUM trả NULL |

Nếu muốn DAX đếm đơn tương đương SQL, lọc OrderID khác BLANK. Nếu muốn hiển thị 0 thay cho BLANK, phải áp dụng cùng quy tắc ở cả hai phía và ghi rõ ý nghĩa.

Nếu nguồn lưu mã đơn trống dưới dạng chuỗi rỗng thay vì NULL, điều kiện IS NOT NULL của SQL vẫn giữ chuỗi rỗng. Cần chuẩn hóa chuỗi rỗng thành NULL ở bước nạp hoặc thêm điều kiện loại chuỗi rỗng ở cả DAX và SQL trước khi đối chiếu.

### 9.2. Nhóm không có dữ liệu

SUMMARIZECOLUMNS thường loại các tổ hợp nhóm mà tất cả biểu thức đầu ra đều BLANK. Đây là hành vi non-empty. Truy vấn SQL dùng INNER JOIN và WHERE trên FactSales cũng chỉ trả các nhóm có bản ghi phù hợp.

Nếu measure dùng COALESCE([Sales Revenue], 0), biểu thức không còn BLANK; các tổ hợp nhóm có thể xuất hiện với giá trị 0. Khi đó cần quyết định SQL có tạo đủ tổ hợp bằng bảng dimension/calendar và LEFT JOIN hay chỉ trả nhóm có giao dịch.

### 9.3. Khác biệt do quan hệ mô hình

DAX dùng quan hệ trong semantic model để truyền filter context. SQL cần viết JOIN tường minh. Hãy kiểm tra:

- Khóa dimension có duy nhất không?
- Quan hệ có active không?
- Hướng lọc có phù hợp không?
- Cột ngày nối có cùng kiểu Date không?
- Có khóa không khớp hoặc unknown member không?
- Có bridge hoặc quan hệ nhiều–nhiều không?

Nếu DAX dùng một relationship inactive qua USERELATIONSHIP, SQL cũng phải join và lọc theo đúng cột ngày nghiệp vụ đó.

### 9.4. Row-level security

Kết quả DAX có thể chịu ảnh hưởng của vai trò bảo mật hàng (RLS) đang áp dụng cho semantic model. Truy vấn SQL trực tiếp không tự động kế thừa RLS của Power BI. Khi đối chiếu:

- Hoặc chạy hai phía trên toàn bộ dữ liệu với quyền quản trị phù hợp.
- Hoặc áp dụng bộ lọc tương đương trong SQL cho đúng chi nhánh/người dùng.
- Ghi lại vai trò và phạm vi quyền dùng trong lần kiểm thử.

Không kết luận DAX sai chỉ vì SQL trả nhiều dòng hơn khi hai truy vấn đang chạy dưới hai phạm vi quyền khác nhau.

### 9.5. Độ mới của dữ liệu

Với semantic model ở chế độ Import, DAX query view đọc dữ liệu đã được nạp ở lần refresh gần nhất. Truy vấn SQL có thể đọc dữ liệu mới hơn nếu nguồn tiếp tục nhận giao dịch sau lần refresh đó. Khi ấy hai kết quả có thể lệch dù logic tính toán giống nhau.

Trước khi đối chiếu:

- Ghi lại thời điểm refresh gần nhất của semantic model.
- Chốt mốc dữ liệu chung hoặc điều kiện as-of cho cả hai phía.
- Nếu phù hợp, refresh model rồi chạy lại cả truy vấn DAX và SQL trong cùng khoảng thời gian.
- Với DirectQuery hoặc mô hình composite, kiểm tra thêm cache, nguồn dữ liệu và thời điểm truy vấn.

Không dùng kết quả SQL mới nhất để kết luận measure sai nếu semantic model đang phản ánh một snapshot cũ hơn.

### 9.6. Kiểu dữ liệu, tiền tệ và làm tròn

- Kiểm tra kiểu Decimal, Fixed Decimal/Currency và độ chính xác ở nguồn.
- Không làm tròn từng dòng ở một phía nếu phía kia chỉ làm tròn sau khi SUM.
- Thống nhất đơn vị VND, nghìn VND hoặc triệu VND.
- Với phép tính tỷ lệ, so sánh cả tử số và mẫu số trước khi so sánh tỷ lệ đã format.
- Nếu có chuyển đổi múi giờ, xác nhận ngày giao dịch được quy về cùng múi giờ trước khi nhóm tháng.

## 10. Quy trình đối chiếu có thể lặp lại

Thực hiện theo thứ tự sau để tìm sai lệch nhanh:

1. **Chốt định nghĩa KPI:** doanh thu gộp hay thuần, trạng thái nào được tính, đếm dòng hay đếm đơn.
2. **Chốt độ hạt:** một dòng là dòng bán hàng, đơn hàng hay chi nhánh-tháng.
3. **Chốt phạm vi:** cùng ngày bắt đầu/kết thúc, mốc dữ liệu, chi nhánh, sản phẩm và trạng thái.
4. **Kiểm tra khóa và quan hệ:** dimension duy nhất, fact grain, khóa nối, quan hệ active.
5. **Chạy DAX query:** dùng DEFINE/EVALUATE/SUMMARIZECOLUMNS để lấy bảng nhóm.
6. **Chạy SQL:** dùng cùng nguồn và cùng điều kiện WHERE/JOIN/GROUP BY.
7. **So sánh từng nhóm:** ghép theo khóa nhóm, không chỉ so tổng chung.
8. **Tính chênh lệch:** DAX trừ SQL; tính tỷ lệ chênh lệch nếu mẫu số SQL khác 0.
9. **Điều tra nhóm lệch:** kiểm tra trạng thái, ngày, khóa mồ côi, duplicate, join fan-out, BLANK/NULL và RLS.
10. **Lưu bằng chứng:** lưu câu truy vấn, thời điểm chạy, lần refresh model, bộ lọc, vai trò và bảng kết quả.

### 10.1. Bảng đối chiếu mẫu

| BranchKey | Chi nhánh | Tháng | DAX | SQL | Chênh lệch |
|---|---|---|---:|---:|---:|
| B01 | HCM | 2025-01 | 450.000 | 450.000 | 0 |
| B01 | HCM | 2025-02 | 350.000 | 350.000 | 0 |
| B02 | Hanoi | 2025-01 | 300.000 | 300.000 | 0 |
| B02 | Hanoi | 2025-02 | 350.000 | 350.000 | 0 |
| **Tổng** | | | **1.450.000** | **1.450.000** | **0** |

Nếu doanh thu là số nguyên VND và cả hai phía dùng cùng kiểu dữ liệu, tolerance có thể bằng 0. Nếu nguồn dùng số thập phân hoặc quy đổi tiền tệ, hãy xác định tolerance theo chính sách kế toán; không tự đặt một mức sai lệch để làm cho kết quả trông như khớp.

### 10.2. Công thức chênh lệch

~~~text
Difference = DAX Result - SQL Result

Difference % =
    Difference / SQL Result
~~~

Nếu SQL Result bằng 0, Difference % không xác định; chỉ báo cáo chênh lệch tuyệt đối hoặc ghi N/A. Trước khi tính chênh lệch, cần FULL OUTER JOIN hai tập kết quả theo khóa nhóm hoặc dùng bước so sánh tương đương để phát hiện nhóm chỉ có ở một phía.

## 11. Truy vấn nhóm bổ sung và subtotal

### 11.1. Nhóm theo sản phẩm

Nếu muốn kiểm tra doanh thu theo sản phẩm thay vì tháng, DAX query có thể đổi cột nhóm:

~~~dax
EVALUATE
    SUMMARIZECOLUMNS (
        'DimProduct'[ProductKey],
        'DimProduct'[ProductName],
        "Sales Revenue", [Sales Revenue]
    )

ORDER BY
    [Sales Revenue] DESC,
    'DimProduct'[ProductKey]
~~~

SQL tương ứng:

~~~sql
SELECT
    p.ProductKey,
    p.ProductName,
    SUM ( f.NetSalesVND ) AS SalesRevenue
FROM dbo.FactSales AS f
INNER JOIN dbo.DimProduct AS p
    ON p.ProductKey = f.ProductKey
WHERE
    f.OrderStatus = 'COMPLETED'
GROUP BY
    p.ProductKey,
    p.ProductName
ORDER BY
    SalesRevenue DESC,
    p.ProductKey ASC;
~~~

Nếu ProductName không duy nhất, hãy nhóm theo ProductKey và ProductName ở cả hai phía để tránh gộp hai sản phẩm khác nhau có cùng tên.

### 11.2. Subtotal và Grand Total

SUMMARIZECOLUMNS có thể tạo subtotal bằng ROLLUPADDISSUBTOTAL. Ví dụ:

~~~dax
EVALUATE
    SUMMARIZECOLUMNS (
        ROLLUPADDISSUBTOTAL (
            'DimBranch'[BranchName],
            "IsBranchSubtotal",
            'DimDate'[YearMonth],
            "IsGrandTotal"
        ),
        "Sales Revenue", [Sales Revenue]
    )
~~~

Các cột cờ cho biết dòng có phải subtotal hoặc grand total theo cấp rollup hay không. Khi đối chiếu với SQL, cần tạo subtotal tương ứng bằng GROUPING SETS, ROLLUP hoặc chạy truy vấn tổng riêng. Không so dòng subtotal DAX với dòng chi tiết SQL.

## 12. Lỗi thường gặp khi đối chiếu DAX với SQL

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ so tổng toàn công ty | Sai lệch giữa các nhóm có thể triệt tiêu nhau. | So theo từng khóa nhóm trước. |
| Khác độ hạt | Số dòng và tổng không thể so sánh trực tiếp. | Thống nhất nhóm theo chi nhánh-tháng, sản phẩm hoặc đơn. |
| Khác điều kiện trạng thái | DAX tính COMPLETED nhưng SQL tính mọi trạng thái. | Chuẩn hóa WHERE và filter argument. |
| Dùng COUNTROWS thay DISTINCTCOUNT | Đếm dòng hàng thay vì đơn hàng. | Dùng COUNT(DISTINCT OrderID) ở SQL và DISTINCTCOUNT ở DAX. |
| SQL join dimension có khóa trùng | Fact bị nhân bản sau join. | Kiểm tra uniqueness và cardinality. |
| Join bridge làm fan-out | Doanh thu bị cộng nhiều lần. | Dùng EXISTS hoặc quy tắc phân bổ phù hợp. |
| Không xử lý BLANK/NULL giống nhau | Số đếm hoặc nhóm rỗng khác nhau. | Nêu rõ cách xử lý giá trị trống ở cả hai phía. |
| Bỏ qua RLS | DAX và SQL thấy các tập dữ liệu khác nhau. | Chạy cùng phạm vi quyền hoặc mô phỏng filter tương đương. |
| Dùng ngày DateTime khác múi giờ | Giao dịch rơi vào tháng khác. | Chuẩn hóa ngày và múi giờ trước khi nhóm. |
| Dùng measure có filter ghi đè ngoài dự kiến | Bộ lọc visual bị thay thế. | Kiểm tra CALCULATE và KEEPFILTERS. |
| So sánh số đã format | Sai lệch bị che do làm tròn hiển thị. | So sánh giá trị gốc với tolerance được duyệt. |
| Không ghi lại truy vấn và thời điểm chạy | Không thể lặp lại kiểm thử. | Lưu query, bộ lọc, vai trò và thời điểm. |

## 13. Bài thực hành có đáp án

Một doanh nghiệp có hai chi nhánh HCM và Hanoi. Bảng FactSales có các giao dịch:

| SalesLineKey | OrderID | Tháng | Chi nhánh | NetSalesVND | Status |
|---|---|---|---|---:|---|
| L001 | O1001 | 2025-01 | HCM | 100.000 | COMPLETED |
| L002 | O1002 | 2025-01 | HCM | 200.000 | COMPLETED |
| L003 | O1003 | 2025-01 | HCM | 150.000 | COMPLETED |
| L004 | O1004 | 2025-01 | Hanoi | 120.000 | COMPLETED |
| L005 | O1005 | 2025-01 | Hanoi | 180.000 | COMPLETED |
| L006 | O1006 | 2025-01 | Hanoi | 50.000 | CANCELLED |
| L007 | O1007 | 2025-02 | HCM | 250.000 | COMPLETED |
| L008 | O1008 | 2025-02 | HCM | 100.000 | COMPLETED |
| L009 | O1009 | 2025-02 | Hanoi | 130.000 | COMPLETED |
| L010 | O1010 | 2025-02 | Hanoi | 220.000 | COMPLETED |

Định nghĩa: doanh thu chỉ tính COMPLETED; số đơn là DISTINCTCOUNT OrderID trong các dòng COMPLETED; nhóm theo chi nhánh và tháng. Mỗi OrderID trong dữ liệu thực hành là duy nhất.

### Yêu cầu

1. Viết measure doanh thu bằng CALCULATE và SUM.
2. Viết measure đếm đơn hoàn tất bằng DISTINCTCOUNT.
3. Viết DAX query dùng SUMMARIZECOLUMNS để nhóm theo BranchName và YearMonth.
4. Viết SQL GROUP BY tương ứng.
5. Tính doanh thu và số đơn của HCM tháng 01/2025.
6. Tính doanh thu và số đơn của Hanoi tháng 01/2025 sau khi loại đơn CANCELLED.
7. Tính tổng doanh thu và số đơn hoàn tất của toàn bộ dữ liệu.
8. Nêu ba nguyên nhân khiến DAX và SQL có thể lệch dù hai biểu thức đều dùng SUM.

### Đáp án tự đối chiếu

**1. Measure doanh thu:**

~~~dax
Sales Revenue =
CALCULATE (
    SUM ( 'FactSales'[NetSalesVND] ),
    'FactSales'[OrderStatus] = "COMPLETED"
)
~~~

**2. Measure số đơn:**

~~~dax
Completed Orders =
CALCULATE (
    DISTINCTCOUNT ( 'FactSales'[OrderID] ),
    'FactSales'[OrderStatus] = "COMPLETED",
    'FactSales'[OrderID] <> BLANK ()
)
~~~

**3. DAX query:**

~~~dax
EVALUATE
    SUMMARIZECOLUMNS (
        'DimBranch'[BranchKey],
        'DimBranch'[BranchName],
        'DimDate'[YearMonth],
        "Sales Revenue", [Sales Revenue],
        "Completed Orders", [Completed Orders]
    )

ORDER BY
    'DimBranch'[BranchKey],
    'DimBranch'[BranchName],
    'DimDate'[YearMonth]
~~~

**4. SQL query:**

~~~sql
SELECT
    b.BranchKey,
    b.BranchName,
    d.YearMonth,
    SUM ( f.NetSalesVND ) AS SalesRevenue,
    COUNT ( DISTINCT f.OrderID ) AS CompletedOrders
FROM dbo.FactSales AS f
INNER JOIN dbo.DimBranch AS b
    ON b.BranchKey = f.BranchKey
INNER JOIN dbo.DimDate AS d
    ON d.[Date] = f.OrderDate
WHERE
    f.OrderStatus = 'COMPLETED'
    AND f.OrderID IS NOT NULL
GROUP BY
    b.BranchKey,
    b.BranchName,
    d.YearMonth
ORDER BY
    b.BranchKey,
    b.BranchName,
    d.YearMonth;
~~~

**5. HCM tháng 01/2025:** 100.000 + 200.000 + 150.000 = **450.000 VND**, có **3 đơn hoàn tất**.

**6. Hanoi tháng 01/2025:** 120.000 + 180.000 = **300.000 VND**, có **2 đơn hoàn tất**. Đơn O1006 trị giá 50.000 VND bị loại vì CANCELLED.

**7. Toàn bộ dữ liệu:**

- HCM tháng 01: 450.000 VND, 3 đơn.
- HCM tháng 02: 350.000 VND, 2 đơn.
- Hanoi tháng 01: 300.000 VND, 2 đơn.
- Hanoi tháng 02: 350.000 VND, 2 đơn.
- Tổng doanh thu: **1.450.000 VND**.
- Tổng số đơn hoàn tất: **9**.

**8. Nguyên nhân lệch:** Khác điều kiện trạng thái hoặc ngày; quan hệ/khóa dimension không duy nhất gây nhân dòng; SQL join bridge tạo fan-out; khác độ hạt; khác cách xử lý BLANK/NULL; RLS khác nhau; kiểu dữ liệu hoặc múi giờ khác nhau.

## 14. Checklist trước khi xác nhận DAX khớp SQL

- [ ] Định nghĩa KPI được chuẩn hóa và cùng phiên bản.
- [ ] Độ hạt FactSales và độ hạt kết quả nhóm được xác định.
- [ ] Hai truy vấn dùng cùng khoảng ngày và cùng cột ngày nghiệp vụ.
- [ ] Điều kiện trạng thái, loại giao dịch và điều kiện loại trừ giống nhau.
- [ ] Khóa dimension duy nhất và quan hệ model được kiểm tra.
- [ ] SQL JOIN không làm nhân dòng fact.
- [ ] DAX dùng đúng measure và filter context.
- [ ] DISTINCTCOUNT và COUNT(DISTINCT) được căn chỉnh về BLANK/NULL.
- [ ] Các nhóm không có dữ liệu được xử lý nhất quán.
- [ ] RLS và quyền truy cập hai phía được ghi nhận.
- [ ] Thời điểm refresh semantic model và mốc dữ liệu SQL tương ứng được ghi nhận.
- [ ] Đơn vị tiền tệ, kiểu số và quy tắc làm tròn giống nhau.
- [ ] Kết quả được so sánh theo từng khóa nhóm, không chỉ tổng chung.
- [ ] Chênh lệch tuyệt đối và tỷ lệ chênh lệch được tính đúng.
- [ ] Tolerance được chủ sở hữu dữ liệu phê duyệt.
- [ ] Truy vấn, thời điểm chạy, bộ lọc và vai trò được lưu làm bằng chứng.

**Kết luận:** DAX query view cho phép kiểm tra trực tiếp kết quả nhóm từ semantic model bằng EVALUATE và SUMMARIZECOLUMNS. Để đối chiếu với SQL GROUP BY, phải căn chỉnh định nghĩa KPI, độ hạt, quan hệ, bộ lọc, cách đếm và xử lý giá trị trống. So sánh từng nhóm giúp phát hiện sai lệch mà tổng toàn công ty có thể che khuất; lưu truy vấn và bối cảnh chạy giúp lần kiểm thử có thể lặp lại và giải trình.
