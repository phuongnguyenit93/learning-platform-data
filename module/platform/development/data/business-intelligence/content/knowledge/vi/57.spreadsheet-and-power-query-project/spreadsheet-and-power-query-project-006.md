# Kiểm tra số khách duy nhất trong Power Pivot khi lọc nhiều nhóm hàng

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt số khách hàng duy nhất với tổng lượt khách xuất hiện trong từng nhóm hàng.
2. Giải thích vì sao distinct count là chỉ số không cộng gộp được qua các nhóm có giao nhau.
3. Chuẩn bị bảng bán hàng và dimension sản phẩm bằng Excel Power Query.
4. Thiết kế Data Model trong Power Pivot với grain và relationship phù hợp.
5. Tạo measure DAX dùng DISTINCTCOUNT để đếm khách trong filter context hiện tại.
6. Thiết lập PivotTable, slicer và multi-select để phân tích nhiều nhóm hàng.
7. Kiểm tra Grand Total, blank key, duplicate key và filter propagation.
8. Phân biệt khách mua ít nhất một nhóm được chọn với khách mua tất cả nhóm được chọn.
9. Đối soát kết quả Power Pivot với dữ liệu nguồn hoặc phép tính độc lập.
10. Xây dựng báo cáo có định nghĩa chỉ số và cách diễn giải rõ ràng.

## 1. Bài toán: một khách có thể mua nhiều nhóm hàng

Một doanh nghiệp bán sản phẩm thuộc các nhóm Điện tử, Nội thất và Tạp hóa. Bộ phận kinh doanh muốn dùng Excel Power Pivot để trả lời:

- Có bao nhiêu khách hàng đã mua sản phẩm thuộc nhóm Điện tử?
- Có bao nhiêu khách đã mua nhóm Nội thất?
- Nếu chọn đồng thời Điện tử và Nội thất trong slicer, có bao nhiêu khách hàng duy nhất?
- Khi chọn tất cả nhóm hàng, Grand Total có phải bằng tổng số khách của từng nhóm không?

Điểm dễ nhầm là một khách hàng có thể mua nhiều nhóm hàng trong cùng kỳ. Nếu khách C001 mua cả Điện tử và Nội thất, khách đó xuất hiện trong kết quả của từng nhóm khi phân tích riêng. Nhưng khi hỏi tổng số khách duy nhất của cả hai nhóm, C001 chỉ được tính một lần.

Ví dụ:

| Nhóm hàng | Khách hàng duy nhất |
|---|---:|
| Điện tử | 3 |
| Nội thất | 2 |
| Tạp hóa | 2 |
| Tổng cộng số khách theo từng nhóm | 7 |
| Khách hàng duy nhất trên toàn bộ nhóm | 5 |

Số 7 là tổng số lượt hiện diện của khách hàng trong các nhóm. Số 5 là số người khác nhau trong hợp của các nhóm. Cả hai đều có thể đúng, nhưng trả lời hai câu hỏi khác nhau.

Trong module BUSINESS_INTELLIGENCE, mục tiêu là **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Bài học này tập trung vào việc bảo đảm chỉ số khách hàng duy nhất vẫn đúng khi người dùng tương tác với PivotTable và chọn nhiều nhóm hàng.

## 2. Chốt định nghĩa trước khi tính

Trước khi tạo measure, hãy viết rõ khách hàng nào được tính.

### 2.1. Định nghĩa chỉ số trong bài

Trong ví dụ này, **Khách hàng duy nhất** được định nghĩa là:

> Số CustomerKey khác rỗng, không trùng lặp, có ít nhất một dòng bán hàng hợp lệ thuộc các nhóm hàng đang được chọn và khoảng thời gian đang lọc.

Giả định:

- Chỉ tính đơn có trạng thái Complete.
- Một khách được nhận diện bằng CustomerKey đã chuẩn hóa.
- Một khách mua nhiều sản phẩm hoặc nhiều đơn vẫn chỉ tính một lần trong một kết quả tổng hợp.
- Khi chọn nhiều nhóm hàng, khách mua ít nhất một trong các nhóm được chọn sẽ được tính.
- Ngày bán được lọc qua DimDate.
- Dòng bán hàng không có CustomerKey hợp lệ không được tính là một khách đã xác định.

### 2.2. Phân biệt các cách đếm

| Câu hỏi | Chỉ số cần dùng |
|---|---|
| Có bao nhiêu dòng bán hàng? | COUNTROWS của fact |
| Có bao nhiêu đơn hàng? | DISTINCTCOUNT OrderID |
| Có bao nhiêu khách hàng duy nhất? | DISTINCTCOUNT CustomerKey |
| Có bao nhiêu khách xuất hiện trong từng nhóm rồi cộng các nhóm? | Tổng distinct customer count theo từng nhóm |
| Có bao nhiêu khách mua ít nhất một nhóm trong tập được chọn? | Distinct count trong filter context của tập nhóm |
| Có bao nhiêu khách mua tất cả nhóm đang chọn? | Measure giao các tập khách hàng, cần logic riêng |

Đừng dùng tên chung như “Customer Count” cho mọi chỉ số. Nên đặt tên rõ như Unique Customers, Customer-Category Memberships hoặc Customers in All Selected Categories.

## 3. Dữ liệu mẫu để kiểm tra

Giả sử FactSales có một dòng cho mỗi dòng hàng trong đơn. Dữ liệu đã chuẩn hóa trạng thái đơn và CustomerKey.

| OrderLineKey | OrderID | CustomerKey | ProductKey | Category | OrderDate | OrderStatus | NetSales |
|---|---|---|---|---|---|---|---:|
| L001 | O100 | C001 | P01 | Điện tử | 2026-03-01 | Complete | 180 |
| L002 | O100 | C001 | P02 | Điện tử | 2026-03-01 | Complete | 70 |
| L003 | O101 | C002 | P03 | Điện tử | 2026-03-02 | Complete | 90 |
| L004 | O102 | C003 | P04 | Nội thất | 2026-03-03 | Complete | 120 |
| L005 | O103 | C001 | P05 | Nội thất | 2026-03-04 | Complete | 60 |
| L006 | O104 | C004 | P06 | Tạp hóa | 2026-03-05 | Complete | 40 |
| L007 | O105 | C002 | P07 | Tạp hóa | 2026-03-06 | Complete | 30 |
| L008 | O106 | C005 | P08 | Điện tử | 2026-03-07 | Complete | 50 |

Mỗi khách có thể có nhiều dòng:

- C001 có ba dòng bán hàng và mua cả Điện tử lẫn Nội thất.
- C002 mua Điện tử và Tạp hóa.
- C003 chỉ mua Nội thất.
- C004 chỉ mua Tạp hóa.
- C005 chỉ mua Điện tử.

### 3.1. Kết quả kỳ vọng

| Bộ lọc nhóm hàng | Tập CustomerKey | Khách duy nhất |
|---|---|---:|
| Điện tử | C001, C002, C005 | 3 |
| Nội thất | C001, C003 | 2 |
| Tạp hóa | C002, C004 | 2 |
| Điện tử + Nội thất | C001, C002, C003, C005 | 4 |
| Tất cả nhóm | C001, C002, C003, C004, C005 | 5 |

Nếu cộng các số riêng lẻ, ta có 3 + 2 + 2 = 7. Nhưng số khách khác nhau trong toàn bộ ba nhóm chỉ là 5.

### 3.2. Minh họa bằng tập hợp

Gọi:

- E là tập khách mua Điện tử.
- F là tập khách mua Nội thất.
- G là tập khách mua Tạp hóa.

Khi chọn Điện tử và Nội thất, số khách duy nhất là:

\[
|E \cup F| = |E| + |F| - |E \cap F|
\]

Trong dữ liệu mẫu:

\[
3 + 2 - 1 = 4
\]

Khách C001 thuộc cả E và F nên phải trừ phần giao một lần. Với ba hoặc nhiều nhóm hàng, phép cộng đơn giản càng dễ đếm lặp vì có thể tồn tại nhiều giao nhau.

## 4. Xác định grain và thiết kế Data Model

Measure DAX chỉ cho kết quả đúng khi mô hình dữ liệu truyền filter đúng.

### 4.1. Grain của FactSales

Trong bài này:

**Một dòng FactSales đại diện cho một dòng sản phẩm trong một đơn hàng.**

Các trường chính:

- OrderLineKey: khóa duy nhất của dòng hàng.
- OrderID: mã đơn hàng.
- CustomerKey: khách hàng thực hiện giao dịch.
- ProductKey: sản phẩm được bán.
- OrderDate: ngày bán.
- OrderStatus: trạng thái đơn.
- Quantity: số lượng.
- NetSales: doanh thu thuần của dòng hàng.

Không loại bỏ các dòng bán hàng chỉ vì CustomerKey lặp lại. Nhiều dòng cùng khách là dữ liệu hợp lệ. Ta cần distinct count khi tính khách, không phải xóa các giao dịch hợp lệ.

### 4.2. Các dimension

| Bảng | Grain | Trường quan trọng |
|---|---|---|
| DimCustomer | Một dòng mỗi CustomerKey | CustomerKey, CustomerSegment |
| DimProduct | Một dòng mỗi ProductKey | ProductKey, ProductName, CategoryKey |
| DimCategory | Một dòng mỗi CategoryKey | CategoryKey, CategoryName |
| DimDate | Một dòng mỗi ngày | DateKey, Date, Month, Year |

Category có thể nằm trực tiếp trong DimProduct nếu mô hình nhỏ. Với mô hình chuẩn hóa hơn, DimProduct tham chiếu DimCategory.

### 4.3. Quan hệ một-nhiều

Mô hình cơ bản:

~~~mermaid
flowchart TD
    C[DimCustomer] -->|1 to many| F[FactSales]
    P[DimProduct] -->|1 to many| F
    D[DimDate] -->|1 to many| F
    G[DimCategory] -->|1 to many| P
~~~

Trong Excel Data Model:

- DimCustomer[CustomerKey] là phía một, FactSales[CustomerKey] là phía nhiều.
- DimProduct[ProductKey] là phía một, FactSales[ProductKey] là phía nhiều.
- DimDate[Date] là phía một, FactSales[OrderDate] là phía nhiều.
- Nếu dùng DimCategory, CategoryKey nối DimCategory với DimProduct.

Filter từ DimCategory truyền qua DimProduct rồi tới FactSales. Vì vậy, measure đếm CustomerKey trên FactSales sẽ nhìn thấy các dòng bán hàng thuộc nhóm hàng được chọn.

### 4.4. Vì sao không nên bật lọc hai chiều tùy tiện?

Một số người bật bidirectional filtering để slicer Category lọc DimCustomer, rồi dùng DISTINCTCOUNT trên DimCustomer. Cách này có thể tạo đường lọc mơ hồ khi mô hình có nhiều fact hoặc nhiều dimension liên quan.

Không thay đổi hướng lọc chỉ để làm một PivotTable hiển thị đúng. Trước hết hãy đặt measure trên cột CustomerKey của FactSales, nơi filter sản phẩm đã truyền tới. Nếu yêu cầu phân tích cần một mô hình bridge hoặc quan hệ nhiều-nhiều, hãy thiết kế và kiểm thử riêng.

## 5. Chuẩn bị dữ liệu bằng Excel Power Query

Power Query giúp chuẩn hóa dữ liệu trước khi nạp vào Data Model.

### 5.1. Nạp dữ liệu nguồn

1. Chuyển vùng dữ liệu bán hàng thành Excel Table.
2. Đặt tên bảng rõ ràng, ví dụ SalesSource.
3. Chọn Data → From Table/Range.
4. Trong Power Query, kiểm tra kiểu dữ liệu và tên cột.
5. Giữ một dòng cho mỗi OrderLineKey.
6. Chuẩn hóa CustomerKey và ProductKey.
7. Lọc hoặc đánh dấu trạng thái đơn theo quy tắc nghiệp vụ.
8. Load vào Data Model.

### 5.2. Chuẩn hóa khóa

Các lỗi phổ biến:

- C001 và " C001 " bị xem là hai mã khác nhau.
- Mã 00125 bị Excel chuyển thành số 125.
- Một nguồn dùng chữ thường, nguồn khác dùng chữ hoa.
- Giá trị null hoặc chuỗi rỗng bị hiểu như một khách hàng.
- Mã khách thay đổi nhưng chưa có bảng crosswalk.

Nên chuẩn hóa khóa theo quy tắc thống nhất tại bước ingestion hoặc Power Query. Chỉ loại khoảng trắng, chuẩn hóa chữ hoa/thường hoặc kiểu dữ liệu khi Data Owner xác nhận đó là cùng một định danh. Không tự ghép hai mã khách khác nhau chỉ vì tên hiển thị giống nhau.

### 5.3. Ví dụ Power Query M

Ví dụ sau chuẩn hóa khoảng trắng và kiểu text cho các khóa, đồng thời giữ nguyên các dòng giao dịch:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="SalesSource"]}[Content],
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"OrderLineKey", type text},
            {"OrderID", type text},
            {"CustomerKey", type text},
            {"ProductKey", type text},
            {"OrderDate", type date},
            {"OrderStatus", type text},
            {"NetSales", Currency.Type}
        }
    ),
    CleanKeys = Table.TransformColumns(
        Typed,
        {
            {"OrderLineKey", each if _ = null then null else Text.Trim(_), type text},
            {"OrderID", each if _ = null then null else Text.Trim(_), type text},
            {"CustomerKey", each if _ = null then null else if Text.Trim(_) = "" then null else Text.Upper(Text.Trim(_)), type text},
            {"ProductKey", each if _ = null then null else Text.Trim(_), type text}
        }
    )
in
    CleanKeys
~~~

Đây là ví dụ minh họa. Nếu mã khách có phân biệt chữ hoa/thường hoặc có quy tắc định danh đặc biệt, cần điều chỉnh theo chuẩn dữ liệu thực tế. Không thay null bằng một mã chung như "UNKNOWN" rồi đếm mã đó thành một khách hàng.

### 5.4. Kiểm tra dimension

DimProduct phải có một dòng duy nhất cho mỗi ProductKey. DimCustomer phải có một dòng duy nhất cho mỗi CustomerKey nếu dùng relationship một-nhiều. Nếu dimension có nhiều phiên bản lịch sử, phải chọn current record hoặc dùng surrogate key và effective dates theo mô hình SCD.

Không dùng Remove Duplicates trên FactSales theo CustomerKey. Thao tác đó sẽ xóa các giao dịch hợp lệ và làm sai doanh thu, số đơn cũng như phân tích sản phẩm.

## 6. Nạp vào Data Model và tạo relationship

### 6.1. Load to Data Model

Trong Power Query:

1. Chọn Close & Load To.
2. Chọn Only Create Connection nếu không cần đổ toàn bộ dữ liệu ra worksheet.
3. Chọn Add this data to the Data Model.
4. Lặp lại với DimCustomer, DimProduct và DimDate.

Nếu dữ liệu đã ở Excel Table, có thể thêm trực tiếp vào Data Model bằng tùy chọn tương ứng trong phiên bản Excel đang dùng.

### 6.2. Tạo relationship

1. Mở Power Pivot → Manage.
2. Chuyển sang Diagram View.
3. Kéo DimCustomer[CustomerKey] tới FactSales[CustomerKey].
4. Kéo DimProduct[ProductKey] tới FactSales[ProductKey].
5. Kéo DimDate[Date] tới FactSales[OrderDate].
6. Xác nhận mỗi dimension có khóa duy nhất.
7. Kiểm tra relationship active và hướng lọc.

Nếu Excel báo không thể tạo relationship, hãy kiểm tra duplicate/null ở phía dimension, kiểu dữ liệu không khớp và khóa tham chiếu không tồn tại.

### 6.3. Kiểm tra orphan key

Một dòng FactSales có ProductKey không tồn tại trong DimProduct có thể không được phân loại đúng khi dùng slicer. Tương tự, CustomerKey không khớp có thể làm số khách thiếu hoặc rơi vào nhóm blank.

Kiểm tra:

- Số CustomerKey null.
- Số CustomerKey không có trong DimCustomer.
- Số ProductKey không có trong DimProduct.
- Số OrderLineKey trùng.
- Số dòng có OrderStatus ngoài danh sách hợp lệ.

Ghi lại các dòng ngoại lệ và cách xử lý. Không âm thầm loại bỏ dữ liệu mà không có quy tắc được phê duyệt.

## 7. Tạo measure DISTINCTCOUNT trong Power Pivot

### 7.1. Measure cơ bản

Trong Power Pivot → Measures → New Measure, chọn bảng FactSales và tạo:

~~~dax
Unique Customers :=
DISTINCTCOUNT ( FactSales[CustomerKey] )
~~~

Measure này đếm số CustomerKey khác nhau trong filter context hiện tại. Filter theo Category, Date, OrderStatus hoặc các dimension có quan hệ sẽ giới hạn các dòng FactSales được xét.

### 7.2. Lưu ý giá trị blank

Trong DAX, DISTINCTCOUNT tính cả BLANK nếu cột có giá trị trống. Nếu CustomerKey trống không đại diện cho một khách hàng hợp lệ, dùng measure loại blank:

~~~dax
Unique Customers (Nonblank) :=
COUNTROWS (
    FILTER (
        VALUES ( FactSales[CustomerKey] ),
        NOT ISBLANK ( FactSales[CustomerKey] )
    )
)
~~~

Nếu đã có quy tắc chất lượng dữ liệu bảo đảm CustomerKey không null, measure cơ bản dễ đọc hơn. Dù chọn cách nào, hãy ghi rõ blank key được tính hay loại trừ.

### 7.3. Measure số lượt khách theo nhóm

Nếu nghiệp vụ muốn biết tổng số lượt xuất hiện của khách trong từng nhóm hàng, tạo measure khác:

~~~dax
Customer-Category Memberships :=
SUMX (
    VALUES ( DimProduct[Category] ),
    [Unique Customers]
)
~~~

Measure này cộng distinct customer count của từng Category trong phạm vi đang chọn. Một khách mua hai nhóm sẽ được tính hai lần. Đây là số lượt khách theo nhóm, không phải tổng số người duy nhất.

Đặt hai measure cạnh nhau và dùng tên rõ ràng để tránh người xem nhầm Grand Total.

### 7.4. Không đếm từ dimension khách hàng một cách máy móc

Trong star schema với hướng lọc một chiều từ dimension tới fact:

- DimProduct lọc FactSales.
- DimCustomer cũng lọc FactSales.
- Filter từ DimProduct không tự truyền ngược từ FactSales sang DimCustomer.

Vì vậy, measure DISTINCTCOUNT(DimCustomer[CustomerKey]) có thể trả về toàn bộ khách trong dimension thay vì chỉ khách mua sản phẩm thuộc nhóm đang chọn. Với mô hình cơ bản của bài này, dùng FactSales[CustomerKey] là phù hợp vì Category filter đã giới hạn fact rows.

Nếu cần đếm trên dimension Customer, hãy thiết kế bridge hoặc measure có logic truyền filter rõ ràng và kiểm thử. Không bật bidirectional filtering trên toàn mô hình một cách tùy tiện.

## 8. Tạo PivotTable và slicer chọn nhiều nhóm hàng

### 8.1. Tạo PivotTable từ Data Model

1. Chọn Insert → PivotTable.
2. Chọn Use this workbook's Data Model.
3. Đặt DimProduct[Category] vào Rows.
4. Đặt measure [Unique Customers] vào Values.
5. Thêm [Customer-Category Memberships] nếu cần so sánh số lượt khách theo nhóm.
6. Thêm DimDate[YearMonth] vào Filters hoặc Columns.
7. Định dạng số nguyên và đặt tên measure dễ hiểu.

### 8.2. Thêm slicer

1. Chọn PivotTable.
2. Chọn PivotTable Analyze → Insert Slicer.
3. Chọn DimProduct[Category].
4. Bật Multi-Select hoặc giữ Ctrl để chọn nhiều nhóm tùy giao diện Excel.
5. Chọn Điện tử và Nội thất.
6. Quan sát measure [Unique Customers].

Kết quả kỳ vọng là 4, vì C001 chỉ được tính một lần trong tập hai nhóm.

### 8.3. Filter context của Grand Total

Khi PivotTable có từng Category trên Rows:

- Dòng Điện tử có filter context Điện tử.
- Dòng Nội thất có filter context Nội thất.
- Grand Total có filter context của toàn bộ nhóm đang được chọn, không phải phép cộng máy móc các ô hiển thị.

Vì vậy, [Unique Customers] tại Grand Total được tính lại bằng DISTINCTCOUNT trên tập FactSales phù hợp với tất cả filter đang có. Đó là lý do tổng có thể là 5 trong khi các dòng nhóm cộng lại thành 7.

### 8.4. Bộ lọc kết hợp

Thử thêm:

- YearMonth.
- OrderStatus.
- CustomerSegment.
- Region.

Measure sẽ phản ánh giao của các filter hợp lệ trong model. Ví dụ chọn Điện tử + Nội thất và chỉ tháng 3, kết quả là khách duy nhất mua ít nhất một trong hai nhóm trong tháng 3, không phải khách đã mua trong toàn bộ lịch sử.

## 9. Hiểu rõ “ít nhất một nhóm” và “tất cả nhóm”

Slicer Category với DISTINCTCOUNT thông thường trả lời:

**Khách đã mua ít nhất một trong các nhóm được chọn là ai và có bao nhiêu người?**

Đây là phép hợp (union) các tập khách hàng.

Một câu hỏi khác là:

**Có bao nhiêu khách đã mua tất cả các nhóm đang chọn?**

Đây là phép giao (intersection), cần logic khác. Không được dùng measure Unique Customers mặc định rồi diễn giải thành “mua tất cả”.

Ví dụ chọn Điện tử + Nội thất:

- Ít nhất một nhóm: C001, C002, C003, C005 → 4 khách.
- Cả hai nhóm: chỉ C001 → 1 khách.

Nếu báo cáo cần cả hai câu hỏi, tạo hai measure riêng với tên rõ ràng, xác định chính xác tập Category được chọn và kiểm tra logic trên dữ liệu mẫu. Một cách triển khai là tạo bảng bridge Customer-Category có một dòng duy nhất cho mỗi cặp khách-nhóm, sau đó kiểm tra số nhóm đã mua của từng khách so với số nhóm đang chọn. Cần tính cả date/status filter và quy tắc “đã mua” trước khi triển khai.

## 10. Kiểm tra kết quả độc lập

Không chỉ nhìn PivotTable và kết luận measure đúng. Hãy đối chiếu với kết quả tính độc lập.

### 10.1. Ma trận test

| Test | Filter | Expected Unique Customers |
|---|---|---:|
| T01 | Điện tử | 3 |
| T02 | Nội thất | 2 |
| T03 | Tạp hóa | 2 |
| T04 | Điện tử + Nội thất | 4 |
| T05 | Tất cả nhóm | 5 |
| T06 | Điện tử + Nội thất + Tạp hóa | 5 |

### 10.2. Query SQL tham chiếu

Nếu có bản dữ liệu nguồn trong database, kiểm tra bằng COUNT DISTINCT:

~~~sql
SELECT
  COUNT(DISTINCT s.customer_key) AS unique_customers
FROM sales_order_lines AS s
JOIN dim_product AS p
  ON p.product_key = s.product_key
WHERE s.order_status = 'Complete'
  AND p.category IN ('Điện tử', 'Nội thất');
~~~

Kết quả với dữ liệu mẫu là 4. Query tham chiếu phải dùng cùng status, date range, currency/market scope và quy tắc CustomerKey như Power Pivot.

### 10.3. Kiểm tra từng CustomerKey

Trong môi trường kiểm thử được phép, có thể xuất danh sách CustomerKey giả lập hoặc mã đã được bảo vệ để so sánh tập hợp:

- Điện tử: C001, C002, C005.
- Nội thất: C001, C003.
- Hợp hai nhóm: C001, C002, C003, C005.

Đối chiếu cả số lượng lẫn tập khóa. Hai tập có cùng số dòng chưa chắc là cùng khách hàng.

### 10.4. Kiểm tra blank và duplicate

Chạy kiểm tra:

- CustomerKey null/blank.
- ProductKey không tồn tại trong DimProduct.
- Duplicate OrderLineKey.
- Duplicate CustomerKey ở dimension.
- OrderStatus không hợp lệ.
- Dòng giao dịch bị loại do filter.

Đừng sửa kết quả bằng cách xóa duplicate CustomerKey trong fact. Chỉ xử lý duplicate ở dimension khi khóa đó phải duy nhất theo grain đã định nghĩa.

## 11. Những lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| Tổng bằng 7 thay vì 5 | Đang cộng distinct count từng nhóm | Dùng DISTINCTCOUNT ở total context; xác định lại chỉ số |
| Chọn hai nhóm nhưng kết quả không đổi | Category slicer không lọc FactSales | Kiểm tra relationship, field dùng trong slicer và Pivot connections |
| Đếm tất cả khách trong DimCustomer | Filter không truyền ngược từ Product qua Fact tới Customer | Đếm CustomerKey ở FactSales hoặc thiết kế bridge/measure riêng |
| Kết quả có thêm một khách lạ | DISTINCTCOUNT tính BLANK | Kiểm tra blank key và dùng measure nonblank nếu phù hợp |
| Khách bị đếm thành hai người | CustomerKey chưa chuẩn hóa hoặc identity mapping sai | Chuẩn hóa khóa theo quy tắc Data Owner |
| Kết quả thiếu khách | Orphan key, status filter hoặc date relationship sai | Đối soát khóa và filter context |
| Category không lọc đúng | DimProduct có ProductKey trùng hoặc relationship lỗi | Kiểm tra unique key ở dimension |
| Grand Total khác tổng dòng | Distinct count không additive | Giải thích đây là hành vi đúng; hiển thị thêm membership measure nếu cần |
| Slicer chọn nhiều nhóm nhưng chỉ lấy một | Chế độ multi-select chưa bật hoặc thao tác chọn sai | Kiểm tra slicer và bộ lọc hiện hành |
| Refresh xong số khách thay đổi bất thường | Source mapping, duplicate load hoặc dữ liệu lịch sử thay đổi | Kiểm tra Power Query steps, batch và data-as-of |

### 11.1. Không dùng COUNTROWS để thay DISTINCTCOUNT

COUNTROWS(FactSales) đếm dòng bán hàng. Một khách có nhiều dòng sẽ bị đếm nhiều lần. COUNTROWS chỉ đúng nếu grain của bảng chính là một dòng cho mỗi khách trong phạm vi đang xét, điều mà FactSales order line không bảo đảm.

### 11.2. Không dùng SUM của từng Category làm tổng khách duy nhất

SUMX qua Category là một measure hợp lệ nếu mục tiêu là đếm lượt khách theo nhóm. Nhưng không được đặt nhãn “Unique Customers Total” cho kết quả đó.

### 11.3. Không dùng DISTINCTCOUNT trên sai cột

Đếm OrderID sẽ cho số đơn. Đếm ProductKey sẽ cho số sản phẩm. Đếm CustomerName có thể gộp nhầm hai người trùng tên hoặc tách cùng một người do khác cách viết. Dùng CustomerKey ổn định theo master data.

## 12. Tối ưu hiệu năng và khả năng bảo trì

### 12.1. Mô hình dạng star schema

- Giữ dimension nhỏ, khóa duy nhất.
- Giữ fact ở grain giao dịch.
- Dùng khóa số nguyên khi có thể.
- Tránh relationship mơ hồ và nhiều đường lọc hai chiều.
- Không đưa cột văn bản độ phân biệt cao vào fact nếu không cần.
- Dùng measure thay cho calculated column khi phép tính là tổng hợp theo filter context.

### 12.2. Giảm dung lượng Data Model

- Chỉ nạp các cột cần thiết.
- Loại cột debug hoặc free text không dùng.
- Đặt kiểu dữ liệu phù hợp.
- Chuẩn hóa khóa trước khi load.
- Tránh lặp mô tả Category dài trong hàng triệu dòng fact nếu có thể dùng dimension.
- Dùng Power Query để lọc phạm vi lịch sử theo yêu cầu báo cáo.

### 12.3. Kiểm tra refresh

Sau khi thay đổi query hoặc model:

1. Refresh Power Query.
2. Kiểm tra lỗi source/credential.
3. Kiểm tra row count và key quality.
4. Refresh Data Model/PivotTable.
5. Chạy lại bộ test T01–T06.
6. Ghi data-as-of và thời điểm refresh.

Nếu dữ liệu thay đổi do cập nhật nguồn, phải phân biệt thay đổi hợp lệ với lỗi duplicate hoặc mapping.

## 13. Thiết kế báo cáo để người dùng không hiểu sai

Một PivotTable tốt nên hiển thị:

- Unique Customers: số người duy nhất trong phạm vi filter.
- Customer-Category Memberships: tổng lượt khách xuất hiện theo nhóm, nếu nghiệp vụ cần.
- Category slicer có multi-select.
- Date slicer hoặc YearMonth.
- Ghi chú metric và cách xử lý blank.
- Data-as-of và thời điểm refresh.

Chú thích đề xuất:

> Grand Total của Unique Customers được tính lại trên toàn bộ nhóm hàng đang chọn. Một khách mua nhiều nhóm chỉ được tính một lần ở tổng chung. Tổng các dòng Category có thể lớn hơn Grand Total.

Nếu người dùng muốn biết “khách mua tất cả nhóm đang chọn”, hãy cung cấp chỉ số riêng và nêu rõ đó là giao của các nhóm, không phải measure distinct count thông thường.

## 14. Bài thực hành: kiểm tra khách hàng duy nhất trong Power Pivot

Sử dụng tám dòng FactSales ở phần 3 với các nhóm Điện tử, Nội thất và Tạp hóa.

Yêu cầu:

1. Nạp FactSales, DimProduct, DimCustomer và DimDate vào Data Model.
2. Xác minh grain FactSales là một dòng mỗi OrderLineKey.
3. Tạo relationship một-nhiều từ các dimension tới FactSales.
4. Tạo measure Unique Customers bằng DISTINCTCOUNT.
5. Tạo measure Unique Customers (Nonblank) nếu nguồn có CustomerKey trống.
6. Tạo PivotTable với Category ở Rows và Unique Customers ở Values.
7. Thêm slicer Category và bật multi-select.
8. Chọn Điện tử + Nội thất; ghi số khách và danh sách CustomerKey trong môi trường kiểm thử.
9. Chọn tất cả nhóm; so sánh Grand Total với tổng các dòng Category.
10. Tạo measure Customer-Category Memberships và giải thích vì sao kết quả khác.
11. Thử lọc thêm tháng và OrderStatus.
12. Đối chiếu kết quả với query SQL tham chiếu.
13. Ghi nhận lỗi blank, duplicate, orphan key nếu có.
14. Viết chú thích giải thích Grand Total cho người sử dụng báo cáo.

### Gợi ý tự đối chiếu

- Điện tử = 3 khách.
- Nội thất = 2 khách.
- Tạp hóa = 2 khách.
- Điện tử + Nội thất = 4 khách duy nhất.
- Tất cả nhóm = 5 khách duy nhất.
- Tổng số lượt khách theo từng nhóm = 7.
- Nếu chọn Điện tử + Nội thất, C001 chỉ tính một lần ở Unique Customers nhưng xuất hiện trong cả hai dòng Category.
- Nếu kết quả khác, kiểm tra filter propagation, CustomerKey, relationship, status và date filter trước khi sửa DAX.

## 15. Checklist trước khi công bố PivotTable

### Dữ liệu và mô hình

- [ ] Grain FactSales được ghi rõ.
- [ ] OrderLineKey duy nhất ở fact.
- [ ] CustomerKey được chuẩn hóa theo master data.
- [ ] DimProduct và DimCustomer có khóa duy nhất.
- [ ] Relationship một-nhiều hoạt động đúng.
- [ ] Không có orphan key chưa được xử lý.
- [ ] Power Query không xóa giao dịch hợp lệ.

### Measure và filter

- [ ] Unique Customers dùng DISTINCTCOUNT trên đúng CustomerKey.
- [ ] Quy tắc blank key được ghi rõ.
- [ ] Category slicer lọc được FactSales.
- [ ] Multi-select cho kết quả hợp (union) đúng.
- [ ] Grand Total được kiểm tra bằng dữ liệu độc lập.
- [ ] Customer-Category Memberships được đặt tên khác với Unique Customers.
- [ ] Không nhầm “ít nhất một nhóm” với “tất cả nhóm”.

### Trình bày và vận hành

- [ ] PivotTable dùng đúng Data Model.
- [ ] Slicer kết nối đúng PivotTable.
- [ ] Date/status filters có định nghĩa rõ.
- [ ] Chú thích giải thích Grand Total không cộng từ các dòng.
- [ ] Refresh và data-as-of được kiểm tra.
- [ ] Có test T01–T06 và lưu kết quả.

## Ghi nhớ

**Distinct count không cộng gộp được khi các nhóm có khách hàng giao nhau.** Trong Power Pivot, hãy đếm CustomerKey trên FactSales bằng DISTINCTCOUNT và để filter context của Category slicer giới hạn các dòng giao dịch. Khi chọn nhiều nhóm, measure trả về số khách mua ít nhất một nhóm trong tập được chọn; Grand Total được tính lại trên hợp các khách hàng, không phải cộng các dòng. Nếu cần đếm lượt khách theo từng nhóm hoặc khách mua tất cả nhóm, hãy tạo measure riêng và ghi đúng định nghĩa.

## Tài liệu tham khảo

- [Microsoft Learn — DISTINCTCOUNT function (DAX)](https://learn.microsoft.com/dax/distinctcount-function-dax)
- [Microsoft Learn — VALUES function (DAX)](https://learn.microsoft.com/dax/values-function-dax)
- [Microsoft Support — Create a Data Model in Excel](https://support.microsoft.com/office/create-a-data-model-in-excel-87e7a54c-87dc-488e-9410-5c75dbcb0f7b)
- [Microsoft Support — Create relationships in Diagram View in Power Pivot](https://support.microsoft.com/office/create-relationships-in-diagram-view-in-power-pivot-12e00cb6-cb4d-469c-97ce-caa08349ad76)
- [Microsoft Learn — Power Query overview](https://learn.microsoft.com/power-query/power-query-what-is-power-query)
- [Microsoft Learn — Star schema guidance for Power BI](https://learn.microsoft.com/power-bi/guidance/star-schema)
