# Kiểm tra khóa và phép tổng hợp khi dùng Pivot Column

> **Chương:** Nhập và biến đổi với Power Query  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích cách Power Query xác định các cột khóa khi dùng **Pivot Column**.
- Phân biệt khóa nghiệp vụ, khóa dòng, cột dùng để pivot và cột giá trị.
- Nhận biết vì sao một tổ hợp khóa và giá trị pivot có nhiều dòng.
- Chọn phép tổng hợp phù hợp như Sum, Count, Min, Max hoặc Average theo ý nghĩa nghiệp vụ.
- Phân biệt bản ghi trùng thật với nhiều giao dịch hợp lệ cùng thuộc một nhóm.
- Dùng Group By, đếm số dòng theo khóa và tạo bảng ngoại lệ trước khi pivot.
- Viết và đọc công thức M với `Table.Pivot`, `Table.Group` và các hàm List.
- Kiểm tra tổng trước/sau pivot, giá trị null, kỳ bị thiếu, đơn vị và grain của bảng kết quả.
- Thiết kế query có thể refresh mà không làm thay đổi âm thầm cấu trúc hoặc ý nghĩa KPI.

## 2. Pivot Column giải quyết bài toán gì?

Trong dữ liệu nguồn, một chỉ tiêu thường nằm theo chiều dọc: mỗi dòng là một tổ hợp đối tượng, kỳ và chỉ tiêu. Người làm báo cáo có thể muốn đưa giá trị của một cột phân loại thành các cột riêng để so sánh.

Ví dụ dữ liệu giao dịch theo tháng:

| OrderLineID | OrderID | StoreCode | ProductCode | MonthStart | Net_kVND |
|---|---|---|---|---|---:|
| L001 | O301 | HCM01 | P01 | 2026-11-01 | 180 |
| L002 | O302 | HCM01 | P01 | 2026-11-01 | 240 |
| L003 | O303 | HCM01 | P02 | 2026-11-01 | 120 |
| L004 | O304 | HCM01 | P01 | 2026-12-01 | 300 |
| L005 | O305 | HN01 | P01 | 2026-11-01 | 200 |
| L006 | O306 | HN01 | P01 | 2026-11-01 | 70 |
| L007 | O307 | HN01 | P02 | 2026-12-01 | 150 |
| L008 | O308 | HN01 | P02 | 2026-12-01 | 50 |

Giả sử mỗi dòng là một dòng hàng của giao dịch, tiền tệ tính bằng **nghìn VND**. Nhóm BI muốn có một dòng cho mỗi cửa hàng và sản phẩm, với doanh thu từng tháng nằm ở các cột riêng:

| StoreCode | ProductCode | 2026-11 | 2026-12 |
|---|---|---:|---:|
| HCM01 | P01 | 420 | 300 |
| HCM01 | P02 | 120 | null |
| HN01 | P01 | 270 | null |
| HN01 | P02 | null | 200 |

Cột MonthStart trở thành các cột tháng; Net_kVND là giá trị được điền vào từng giao điểm. Vì một cửa hàng–sản phẩm có thể có nhiều giao dịch trong cùng tháng, cần cộng Net_kVND.

**Pivot Column không chỉ đổi cách trình bày. Nó còn xác định grain của bảng kết quả và có thể thực hiện phép tổng hợp.** Nếu chọn sai cột khóa hoặc sai phép tổng hợp, bảng vẫn có thể refresh thành công nhưng số liệu sẽ trả lời một câu hỏi khác.

## 3. Hiểu đúng các thành phần của Pivot Column

Khi pivot một cột, hãy xác định rõ bốn thành phần:

| Thành phần | Trong ví dụ | Vai trò |
|---|---|---|
| Cột khóa (row key) | StoreCode, ProductCode | Xác định một dòng kết quả đại diện cho đối tượng nào |
| Cột pivot (attribute) | MonthKey | Giá trị trong cột này trở thành tên cột mới |
| Cột giá trị (value) | Net_kVND | Giá trị được đưa vào giao điểm khóa × tháng |
| Phép tổng hợp | Sum | Cách gộp nhiều giá trị nếu một giao điểm có nhiều dòng nguồn |

### 3.1. Power Query lấy cột nào làm khóa?

Khi chọn một cột để Pivot Column và một cột Values Column, **các cột còn lại trong bảng đầu vào sẽ cùng xác định các dòng kết quả**. Chúng đóng vai trò khóa nhóm.

Trong ví dụ mong muốn, ta chỉ giữ:

- StoreCode
- ProductCode
- MonthKey
- Net_kVND

OrderID và OrderLineID không phải khóa của báo cáo cửa hàng–sản phẩm theo tháng. Nếu giữ chúng lại, mỗi đơn hàng/dòng hàng có thể trở thành một dòng riêng; phép Sum sẽ không còn cộng các giao dịch thành một dòng StoreCode × ProductCode.

Đây là nguyên nhân phổ biến khiến Pivot Column tạo ra quá nhiều dòng hoặc không gộp được dữ liệu như mong đợi.

### 3.2. Chọn cột khóa theo grain mong muốn

Grain là mức chi tiết của một dòng trong bảng đích.

| Grain mong muốn | Các cột khóa nên giữ | Cột pivot |
|---|---|---|
| Cửa hàng × sản phẩm | StoreCode, ProductCode | MonthKey |
| Cửa hàng × sản phẩm × kênh | StoreCode, ProductCode, Channel | MonthKey |
| Đơn hàng | OrderID | MetricName hoặc MonthKey tùy báo cáo |
| Cửa hàng × tháng | StoreCode | MonthKey |
| Cửa hàng × nhân viên × tháng | StoreCode, EmployeeID | MonthKey |

Không có danh sách khóa đúng cho mọi báo cáo. Khóa phải được suy ra từ câu hỏi nghiệp vụ và grain đã thống nhất.

### 3.3. Cột mô tả có thể vô tình trở thành khóa

Ví dụ, nếu giữ Region bên cạnh StoreCode:

- Nếu mỗi StoreCode chỉ thuộc đúng một Region và quan hệ được kiểm soát, kết quả vẫn có thể đúng nhưng grain có thêm thuộc tính mô tả.
- Nếu Region bị nhập sai hoặc thay đổi theo thời gian, cùng StoreCode có thể bị tách thành hai dòng.
- Nếu giữ OrderID, TransactionDate, SalesPerson hoặc Note, các dòng có thể bị tách nhỏ ngoài ý muốn.

Trước khi pivot, hãy dùng **Choose Columns** để chỉ giữ đúng các cột cần thiết. Không để các cột mô tả hoặc định danh dòng tự động trở thành một phần của khóa nếu chúng không thuộc grain đầu ra.

## 4. Khóa nghiệp vụ, khóa dòng và tổ hợp bị lặp

Ba khái niệm này cần được tách biệt.

### 4.1. Khóa dòng nguồn

Khóa dòng nhận diện một bản ghi ở grain nguồn, ví dụ OrderLineID. Nếu một đơn hàng có nhiều sản phẩm, OrderID có thể lặp hợp lệ nhưng OrderLineID phải duy nhất.

Khóa dòng giúp phát hiện:

- Dòng bị nạp lặp từ file nguồn.
- Một bản ghi bị nhân đôi khi ghép nhiều bảng.
- Một dòng bị thiếu định danh.
- Một dòng bị sửa hoặc thay thế ngoài quy trình.

### 4.2. Khóa nhóm ở bảng pivot

Trong ví dụ, khóa nhóm là StoreCode + ProductCode. Kết hợp với MonthKey, nó tạo ra một giao điểm:

`StoreCode + ProductCode + MonthKey`

Tổ hợp này có thể xuất hiện nhiều lần trong dữ liệu giao dịch vì một sản phẩm có nhiều đơn ở cùng cửa hàng và tháng. Đó không nhất thiết là lỗi; đó có thể là nhiều dòng hợp lệ cần cộng lại.

### 4.3. Khi nào tổ hợp lặp là lỗi?

Tổ hợp lặp là lỗi khi nghiệp vụ quy định tổ hợp đó phải duy nhất.

Ví dụ:

- Bảng Target phải có một dòng cho mỗi Month × Store × PlanVersion.
- Bảng tỷ giá phải có một dòng cho mỗi Currency × EffectiveDate.
- Bảng danh mục cửa hàng phải có một dòng hiện hành cho mỗi StoreCode.
- Bảng doanh số giao dịch có thể có nhiều dòng cho Store × Product × Month.

Vì vậy, **không xóa duplicate chỉ vì Group By cho thấy RowCount lớn hơn 1**. Trước tiên xác định grain nguồn và grain đầu ra.

## 5. Vì sao Pivot Column báo lỗi khi không tổng hợp?

Giả sử muốn pivot MonthKey với Values Column là Net_kVND, nhưng không chọn phép tổng hợp. Nếu cùng StoreCode + ProductCode + MonthKey có hai giá trị, Power Query không biết phải đặt giá trị nào vào một ô duy nhất.

Trong dữ liệu mẫu:

- HCM01 + P01 + 2026-11 có 180 và 240.
- HN01 + P01 + 2026-11 có 200 và 70.
- HN01 + P02 + 2026-12 có 150 và 50.

Nếu chọn **Don't Aggregate**, các giao điểm có nhiều giá trị không thể tạo thành một ô duy nhất và query có thể báo lỗi do có nhiều phần tử. Không nên chọn ngẫu nhiên một dòng để làm cho query chạy được.

### 5.1. Cách xử lý

Có ba lựa chọn:

1. **Aggregate:** chọn Sum nếu đây là số tiền có tính cộng gộp và grain đầu ra là cửa hàng–sản phẩm–tháng.
2. **Làm cho khóa duy nhất:** thêm khóa cần thiết nếu thực sự muốn mỗi dòng đầu ra đại diện cho một đối tượng chi tiết hơn, ví dụ thêm OrderID để báo cáo theo đơn.
3. **Xử lý ngoại lệ:** nếu nghiệp vụ yêu cầu duy nhất mà dữ liệu lại có nhiều dòng, tách các tổ hợp lặp thành bảng lỗi và xử lý tại nguồn.

Không dùng Remove Duplicates để xóa một trong các giá trị 180 hoặc 240; làm vậy sẽ mất doanh thu.

## 6. Kiểm tra khóa trước khi pivot bằng Group By

Một cách kiểm soát tốt là tạo bảng đếm số dòng theo tổ hợp khóa dự kiến trước khi pivot.

### 6.1. Bảng kiểm tra

Chọn Group By theo:

- StoreCode
- ProductCode
- MonthKey

Thêm phép tổng hợp:

- RowCount = Count Rows.
- NetTotal = Sum của Net_kVND.

Kết quả từ dữ liệu mẫu:

| StoreCode | ProductCode | MonthKey | RowCount | NetTotal_kVND |
|---|---|---|---:|---:|
| HCM01 | P01 | 2026-11 | 2 | 420 |
| HCM01 | P02 | 2026-11 | 1 | 120 |
| HCM01 | P01 | 2026-12 | 1 | 300 |
| HN01 | P01 | 2026-11 | 2 | 270 |
| HN01 | P02 | 2026-12 | 2 | 200 |

RowCount lớn hơn 1 cho biết tổ hợp có nhiều dòng nguồn. Với bảng giao dịch, đây có thể là điều bình thường; NetTotal cho biết số sẽ được đưa vào ô pivot khi chọn Sum.

### 6.2. Tạo bảng ngoại lệ

Nếu muốn kiểm tra các tổ hợp phải duy nhất, lọc RowCount > 1 và tải kết quả sang query riêng, ví dụ `DuplicateKeyAudit`.

Nếu nghiệp vụ cho phép nhiều giao dịch trong cùng Store × Product × Month, đây là bảng kiểm tra khối lượng nhóm, không phải danh sách lỗi. Đặt tên query rõ như `GroupCardinalityAudit` để tránh người vận hành hiểu nhầm mọi tổ hợp lặp là dữ liệu trùng.

### 6.3. M code dùng Table.Group

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="SalesLines"]}[Content],
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"StoreCode", type text},
            {"ProductCode", type text},
            {"MonthKey", type text},
            {"Net_kVND", Currency.Type}
        }
    ),
    Grouped = Table.Group(
        Typed,
        {"StoreCode", "ProductCode", "MonthKey"},
        {
            {"RowCount", each Table.RowCount(_), Int64.Type},
            {
                "NetTotal_kVND",
                each List.Sum(List.RemoveNulls([Net_kVND])),
                Currency.Type
            }
        }
    ),
    RepeatedGroups = Table.SelectRows(
        Grouped,
        each [RowCount] > 1
    )
in
    RepeatedGroups
~~~

Ví dụ giả định bảng Excel có tên `SalesLines` và đã có cột MonthKey. Nếu nguồn chưa có MonthKey, tạo cột từ ngày theo quy ước tháng trước khi Group By. Không chuyển ngày thành text theo locale mơ hồ; dùng định dạng `yyyy-MM` nhất quán.

## 7. Chọn phép tổng hợp theo ý nghĩa chỉ tiêu

Power Query có thể cung cấp các lựa chọn tổng hợp phổ biến như Sum, Count, Min, Max, Average và các tùy chọn khác tùy phiên bản/giao diện. M code cho phép truyền một hàm tổng hợp vào Table.Pivot.

Không chọn phép tổng hợp chỉ để làm mất lỗi. Phải xác định chỉ tiêu có ý nghĩa gì và phép tính có phù hợp với đơn vị/grain không.

| Loại chỉ tiêu | Phép tổng hợp thường phù hợp | Lưu ý |
|---|---|---|
| Doanh thu thuần | Sum | Chỉ cộng các dòng cùng đơn vị, cùng phạm vi và không trùng nguồn |
| Số lượng bán | Sum | Phải xác định đơn vị sản phẩm |
| Số giao dịch | Count Rows hoặc distinct count theo OrderID | Count Rows đếm dòng, không nhất thiết đếm đơn |
| Đơn giá | Average hoặc weighted average | Trung bình đơn giản có thể sai nếu số lượng mỗi dòng khác nhau |
| Tỷ lệ chiết khấu | Weighted average theo doanh số gộp hoặc quy tắc nghiệp vụ | Không cộng các tỷ lệ |
| Tỷ lệ chuyển đổi | Tổng số chuyển đổi / tổng số cơ hội đủ điều kiện | Không lấy trung bình các tỷ lệ nhóm nếu mẫu số khác nhau |
| Giá trị nhỏ nhất/lớn nhất | Min/Max | Cần hiểu thời điểm và phạm vi quan sát |
| Số khách hàng duy nhất | Distinct count theo CustomerID | Không dùng Count Rows nếu khách xuất hiện nhiều lần |

### 7.1. Sum

Dùng Sum cho chỉ tiêu cộng gộp như Net_kVND hoặc Qty nếu:

- Tất cả dòng dùng cùng đơn vị.
- Các dòng đại diện cho những phần không bị trùng lặp.
- Trạng thái nghiệp vụ đã được lọc đúng.
- Grain và phạm vi thời gian nhất quán.

Nếu một đơn hàng bị nhập hai lần, Sum sẽ cộng cả hai và làm sai báo cáo. Phải kiểm khóa dòng nguồn trước khi tổng hợp.

### 7.2. Count Rows và distinct count

Count Rows đếm số dòng trong nhóm. Nó không tự hiểu OrderID là một đơn hàng.

Nếu một đơn có ba dòng sản phẩm, Count Rows là 3 còn số đơn là 1. Để đếm đơn duy nhất, phải đếm số OrderID khác nhau trong từng nhóm hoặc tổng hợp về grain đơn trước.

### 7.3. Average và weighted average

Ví dụ hai dòng bán cùng sản phẩm:

| Qty | UnitPrice_kVND |
|---:|---:|
| 1 | 100 |
| 9 | 80 |

Average đơn giản của hai đơn giá là 90. Nhưng giá bán bình quân theo số lượng là:

`(1 × 100 + 9 × 80) / (1 + 9) = 82`

Nếu KPI là giá bán bình quân trên mỗi đơn vị, hãy tính weighted average bằng tổng doanh thu chia tổng số lượng. Không dùng Average của cột UnitPrice nếu mỗi dòng có Qty khác nhau.

### 7.4. Tỷ lệ và phần trăm

Tỷ lệ không phải chỉ tiêu cộng gộp. Ví dụ:

- Store A: 9 đơn hoàn tất / 10 đơn = 90%.
- Store B: 10 đơn hoàn tất / 100 đơn = 10%.

Trung bình hai tỷ lệ là 50%, nhưng tỷ lệ tổng là 19/110 ≈ 17,27%.

Để pivot tỷ lệ, nên pivot tử số và mẫu số riêng hoặc tổng hợp các thành phần rồi tính lại tỷ lệ ở bước sau. Không Sum hoặc Average phần trăm nếu chưa chứng minh được trọng số phù hợp.


## 8. Thực hiện Pivot Column trong Power Query Editor

Dùng ví dụ `SalesLines` đã nạp vào Power Query. Mỗi dòng là một order line; kết quả mong muốn là StoreCode × ProductCode, mỗi tháng một cột Net.

### 8.1. Chuẩn bị dữ liệu

1. Chọn nguồn và mở **Transform Data** để vào Power Query Editor.
2. Kiểm tra kiểu dữ liệu: StoreCode/ProductCode là Text; MonthStart là Date; Net_kVND là Decimal Number hoặc Currency theo chính sách.
3. Nếu nguồn có cột Status và báo cáo chỉ tính COMPLETED, lọc đúng trạng thái theo định nghĩa KPI đã duyệt. Bảng ví dụ ở mục 2 đã là tập dòng cần tổng hợp và không có cột Status.
4. Tạo MonthKey từ MonthStart theo định dạng `yyyy-MM` để giữ cả năm và tháng.
5. Dùng **Home → Choose Columns** và chỉ giữ StoreCode, ProductCode, MonthKey, Net_kVND.
6. Kiểm tra khóa trống, null và lỗi kiểu dữ liệu trước khi pivot.

### 8.2. Pivot Column

1. Chọn cột **MonthKey**.
2. Mở **Transform → Pivot Column**.
3. Trong **Values Column**, chọn **Net_kVND**.
4. Mở **Advanced options**.
5. Chọn **Sum** vì Net_kVND là số tiền cộng gộp theo StoreCode × ProductCode × MonthKey.
6. Xác nhận, kiểm tra bảng kết quả và đặt lại kiểu dữ liệu cho các cột tháng.
7. Đổi tên query theo grain, ví dụ `SalesByStoreProductMonth`.

Nếu chọn **Don't Aggregate**, Power Query chỉ có thể tạo một giá trị cho mỗi tổ hợp khóa và tháng. Nếu có nhiều dòng, query có thể báo lỗi. Chỉ dùng tùy chọn này sau khi kiểm tra tổ hợp khóa × MonthKey thực sự duy nhất.

### 8.3. Kết quả kỳ vọng

| StoreCode | ProductCode | 2026-11 | 2026-12 |
|---|---|---:|---:|
| HCM01 | P01 | 420 | 300 |
| HCM01 | P02 | 120 | null |
| HN01 | P01 | 270 | null |
| HN01 | P02 | null | 200 |
| **Tổng** | | **810** | **500** |

Tổng trước pivot là 1.310 nghìn VND. Tổng sau pivot cũng phải là 1.310 nghìn VND nếu không lọc bỏ dòng, không nhân đôi dữ liệu và không phát sinh lỗi chuyển kiểu.

## 9. Viết M code cho Pivot Column

Power Query ghi thao tác Pivot Column thành một bước M. Dạng tổng quát:

~~~powerquery
Table.Pivot(
    table,
    pivotValues,
    attributeColumn,
    valueColumn,
    aggregationFunction
)
~~~

- `table`: bảng đầu vào.
- `pivotValues`: danh sách giá trị sẽ trở thành tên cột.
- `attributeColumn`: cột chứa các giá trị pivot.
- `valueColumn`: cột chứa số liệu.
- `aggregationFunction`: hàm gộp nhiều giá trị trùng tổ hợp; có thể bỏ qua nếu mỗi giao điểm chỉ có một giá trị.

### 9.1. Query pivot hoàn chỉnh

Giả sử Excel Table tên `SalesLines` có StoreCode, ProductCode, MonthStart và Net_kVND. Query sau tạo MonthKey, loại dòng thiếu khóa/giá trị bắt buộc và cộng Net theo tháng:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="SalesLines"]}[Content],

    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"StoreCode", type text},
            {"ProductCode", type text},
            {"MonthStart", type date},
            {"Net_kVND", Currency.Type}
        }
    ),

    WithMonthKey = Table.AddColumn(
        Typed,
        "MonthKey",
        each
            if [MonthStart] = null then
                null
            else
                Date.ToText(Date.StartOfMonth([MonthStart]), "yyyy-MM"),
        type text
    ),

    IsBlankText = (value as nullable text) as logical =>
        if value = null then true else Text.Trim(value) = "",

    ValidRows = Table.SelectRows(
        WithMonthKey,
        each
            not IsBlankText([StoreCode]) and
            not IsBlankText([ProductCode]) and
            [MonthKey] <> null and
            [Net_kVND] <> null
    ),

    PivotInput = Table.SelectColumns(
        ValidRows,
        {"StoreCode", "ProductCode", "MonthKey", "Net_kVND"}
    ),

    PivotValues = List.Sort(List.Distinct(PivotInput[MonthKey])),

    Pivoted = Table.Pivot(
        PivotInput,
        PivotValues,
        "MonthKey",
        "Net_kVND",
        List.Sum
    ),

    MonthColumns = List.RemoveItems(
        Table.ColumnNames(Pivoted),
        {"StoreCode", "ProductCode"}
    ),

    TypedPivot = Table.TransformColumnTypes(
        Pivoted,
        List.Transform(MonthColumns, each {_, Currency.Type})
    ),

    Sorted = Table.Sort(
        TypedPivot,
        {
            {"StoreCode", Order.Ascending},
            {"ProductCode", Order.Ascending}
        }
    )
in
    Sorted
~~~

Các điểm cần chú ý:

- `Table.SelectColumns` loại OrderID và OrderLineID khỏi khóa nhóm.
- `List.Distinct` lấy danh sách tháng duy nhất; `List.Sort` sắp xếp tháng theo `yyyy-MM`.
- `List.Sum` cộng nhiều Net_kVND trong cùng StoreCode × ProductCode × MonthKey.
- `ValidRows` là dữ liệu đã lọc null; dòng bị loại phải được ghi vào query ngoại lệ riêng.
- Code giả định Net_kVND đã chuyển được sang Currency.Type. Nếu chuyển kiểu tạo lỗi, hãy kiểm tra và tách lỗi kiểu dữ liệu trước khi pivot; không thay lỗi thành 0 mặc định.

### 9.2. Pivot với danh sách cột cố định

Nếu báo cáo chỉ cho phép hai cột tháng 2026-11 và 2026-12, khai báo danh sách rõ:

~~~powerquery
PivotValues = {"2026-11", "2026-12"}
~~~

Cấu trúc kết quả ổn định hơn cho dashboard và công thức downstream, nhưng chủ sở hữu query phải cập nhật danh sách khi thêm kỳ. Nếu dùng danh sách động từ dữ liệu, query tự nhận tháng mới nhưng số cột có thể thay đổi khi refresh.

## 10. Tạo query kiểm tra tổ hợp khóa bị lặp

Nên có query audit riêng để thấy rõ những nhóm nào có nhiều dòng trước khi chọn phép tổng hợp.

### 10.1. Kiểm tra cardinality theo khóa pivot

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="SalesLines"]}[Content],

    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"StoreCode", type text},
            {"ProductCode", type text},
            {"MonthStart", type date},
            {"Net_kVND", Currency.Type}
        }
    ),

    WithMonthKey = Table.AddColumn(
        Typed,
        "MonthKey",
        each
            if [MonthStart] = null then
                null
            else
                Date.ToText(Date.StartOfMonth([MonthStart]), "yyyy-MM"),
        type text
    ),

    Grouped = Table.Group(
        WithMonthKey,
        {"StoreCode", "ProductCode", "MonthKey"},
        {
            {"RowCount", each Table.RowCount(_), Int64.Type},
            {
                "NetTotal_kVND",
                each List.Sum(List.RemoveNulls([Net_kVND])),
                Currency.Type
            }
        }
    ),

    RepeatedGroups = Table.SelectRows(
        Grouped,
        each [RowCount] > 1
    )
in
    RepeatedGroups
~~~

Query cho biết nhóm nào có hơn một dòng và tổng tiền của nhóm. Với dữ liệu giao dịch, nhóm lặp là điều dự kiến khi có nhiều order line trong tháng. Đặt tên query như `GroupCardinalityAudit`, tránh gọi tất cả là Duplicate nếu chưa chứng minh được trùng dữ liệu.

### 10.2. Kiểm khóa dòng nguồn riêng

Muốn phát hiện một dòng bị nạp lặp, kiểm tra OrderLineID độc lập:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="SalesLines"]}[Content],

    Grouped = Table.Group(
        Source,
        {"OrderLineID"},
        {
            {"RowCount", each Table.RowCount(_), Int64.Type}
        }
    ),

    DuplicateLineIDs = Table.SelectRows(
        Grouped,
        each [OrderLineID] = null or [RowCount] > 1
    )
in
    DuplicateLineIDs
~~~

Nếu OrderLineID là khóa duy nhất, mỗi mã phải xuất hiện đúng một lần và không được null. Nếu nguồn không có khóa dòng đáng tin cậy, cần thống nhất khóa nghiệp vụ hoặc định danh với chủ dữ liệu trước khi tự động xóa dòng.

### 10.3. Tách dòng không hợp lệ thành query ngoại lệ

Các dòng thiếu StoreCode, ProductCode, MonthStart hoặc Net_kVND không nên âm thầm biến mất khi lọc ValidRows. Có thể tạo query `PivotInputExceptions`:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="SalesLines"]}[Content],

    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"StoreCode", type text},
            {"ProductCode", type text},
            {"MonthStart", type date},
            {"Net_kVND", Currency.Type}
        }
    ),

    IsBlankText = (value as nullable text) as logical =>
        if value = null then true else Text.Trim(value) = "",

    Exceptions = Table.SelectRows(
        Typed,
        each
            IsBlankText([StoreCode]) or
            IsBlankText([ProductCode]) or
            [MonthStart] = null or
            [Net_kVND] = null
    )
in
    Exceptions
~~~

Nếu chuyển kiểu dữ liệu có lỗi, bổ sung bước **Keep Errors** hoặc `try ... otherwise` theo chính sách xử lý. Mục tiêu là truy ngược dòng bị loại, biết lý do và người chịu trách nhiệm sửa.


## 11. Các phép tổng hợp tùy chỉnh trong M

Danh sách tùy chọn trên giao diện có thể không đủ cho mọi định nghĩa KPI. M code cho phép truyền hàm tổng hợp vào `Table.Pivot`, nhưng phải kiểm tra kiểu dữ liệu và ý nghĩa phép tính. Các snippet dùng `ValidRows`, `PivotInput` và `PivotValues` giả định những bước này đã tồn tại trong cùng query hoặc được cung cấp từ query staging có tên tương ứng.

### 11.1. Sum và Average

~~~powerquery
// Cộng doanh thu
Table.Pivot(
    PivotInput,
    PivotValues,
    "MonthKey",
    "Net_kVND",
    List.Sum
)
~~~

~~~powerquery
// Trung bình đơn giá theo số dòng
let
    UnitPriceInput = Table.SelectColumns(
        ValidRows,
        {"StoreCode", "ProductCode", "MonthKey", "UnitPrice_kVND"}
    ),
    AveragePricePivot = Table.Pivot(
        UnitPriceInput,
        PivotValues,
        "MonthKey",
        "UnitPrice_kVND",
        List.Average
    )
in
    AveragePricePivot
~~~

Đoạn này giả định nguồn mở rộng có thêm UnitPrice_kVND và ValidRows vẫn giữ cột đó. Average là trung bình đơn giản của các dòng. Nếu mỗi dòng có Qty khác nhau và KPI là giá bán bình quân trên một đơn vị, phép tính đó không phù hợp.

### 11.2. Đếm dòng và đếm khóa duy nhất

Count Rows trả lời “có bao nhiêu dòng trong nhóm?”. Nếu muốn số OrderID duy nhất, phải tính distinct count:

~~~powerquery
GroupedOrders = Table.Group(
    ValidRows,
    {"StoreCode", "ProductCode", "MonthKey"},
    {
        {
            "DistinctOrders",
            each List.Count(List.Distinct(List.RemoveNulls([OrderID]))),
            Int64.Type
        }
    }
)
~~~

Nếu OrderID null hoặc rỗng cần được kiểm riêng; `List.RemoveNulls` loại null nhưng không tự loại chuỗi rỗng. Hãy chuẩn hóa chuỗi trống thành null hoặc lọc chúng trước khi distinct count.

### 11.3. Weighted average

Đây là ví dụ mở rộng khi nguồn có thêm cột Qty. Hãy thêm Qty vào bước đổi kiểu dữ liệu và giữ nó trong ValidRows. Đối với giá bán bình quân theo số lượng, tổng hợp doanh thu và số lượng trước:

~~~powerquery
let
    Grouped = Table.Group(
        ValidRows,
        {"StoreCode", "ProductCode", "MonthKey"},
        {
            {
                "NetTotal_kVND",
                each List.Sum(List.RemoveNulls([Net_kVND])),
                Currency.Type
            },
            {
                "QtyTotal",
                each List.Sum(List.RemoveNulls([Qty])),
                Int64.Type
            }
        }
    ),

    WithWeightedAverage = Table.AddColumn(
        Grouped,
        "WeightedUnitPrice_kVND",
        each
            if [QtyTotal] = null or [QtyTotal] = 0 then
                null
            else
                [NetTotal_kVND] / [QtyTotal],
        type number
    )
in
    WithWeightedAverage
~~~

Ở đây giả định NetTotal là tổng tiền thuần và QtyTotal là tổng số lượng cùng phạm vi. Nếu KPI là giá trước chiết khấu, tử số phải là Gross Sales thay vì Net Sales. Tên measure cần nói rõ quy tắc.

### 11.4. Không chọn Max/Min để che trùng

Nếu một Target phải duy nhất nhưng có hai giá trị 700 và 750, chọn Max sẽ cho 750 và che mất lỗi phiên bản mục tiêu. Trước khi dùng Min/Max, phải biết đó là KPI cực trị thật (ví dụ giá thấp nhất) hay dữ liệu lặp cần xử lý.

## 12. Xử lý null, kỳ thiếu và tên cột pivot

### 12.1. Null khác 0

Trong kết quả mẫu:

- HCM01 + P02 + 2026-12 là null vì không có dòng giao dịch trong tổ hợp đó.
- Giá trị 0 có nghĩa là có một giá trị đo lường bằng 0 hoặc quy tắc nghiệp vụ đã quy định no activity = 0.

Không thay mọi null thành 0 nếu null có thể biểu thị thiếu dữ liệu, chưa tải kỳ hoặc không có quan sát. Nếu dashboard yêu cầu hiển thị 0 cho trường hợp không phát sinh, hãy ghi rõ quy ước và chỉ thay null sau khi xác nhận nguồn đầy đủ.

### 12.2. Tháng bị thiếu trong danh sách pivot

Nếu dùng danh sách tháng động từ dữ liệu, một tháng không có bất kỳ dòng nào có thể không xuất hiện thành cột. Nếu dashboard cần luôn hiển thị đủ 12 tháng, tạo bảng lịch tháng chuẩn, xác định danh sách cột theo lịch rồi pivot theo danh sách đó.

Không tạo cột tháng từ tên viết tắt Jan, Feb nếu báo cáo nhiều năm; dùng `yyyy-MM` để không gộp tháng cùng tên của các năm khác nhau.

### 12.3. Tên cột phải ổn định

Cột pivot trở thành tên cột mới. Nếu dữ liệu chứa giá trị như `2026/11`, `Nov-26`, `11-2026`, chúng có thể tạo ra các cột khác nhau dù cùng kỳ. Chuẩn hóa thành một định dạng duy nhất trước khi pivot.

Sau Pivot, kiểm tra:

- Các cột tháng có đúng thứ tự không?
- Có giá trị null/blank trong tên cột không?
- Có tháng ngoài kỳ báo cáo không?
- Các cột kết quả có đúng kiểu tiền/số không?
- Các bước sau có tham chiếu tên cột cố định không?


## 13. Đối soát kết quả trước và sau Pivot

Pivot làm thay đổi số dòng và hình dạng bảng. Vì vậy, không thể chỉ so số dòng nguồn với số dòng đích để kết luận dữ liệu bị mất. Hãy đối soát theo các bất biến phù hợp với phép biến đổi.

### 13.1. Các kiểm tra cần có

| Kiểm tra | Trước Pivot | Sau Pivot | Kết quả mong đợi |
|---|---|---|---|
| Grain | Một dòng mỗi order line | Một dòng mỗi Store × Product | Grain thay đổi có chủ đích |
| Số dòng | 8 | 4 | 4 tổ hợp khóa duy nhất |
| Tổng Net | 1.310 | 1.310 | Bằng nhau sau khi áp dụng cùng bộ lọc |
| Tổng tháng 2026-11 | 810 | 810 | Bằng nhau |
| Tổng tháng 2026-12 | 500 | 500 | Bằng nhau |
| Khóa đầu ra | StoreCode + ProductCode + MonthKey | StoreCode + ProductCode | Không có dòng khóa trùng |
| Dòng ngoại lệ | Kiểm trước pivot | Query riêng | Không bị loại âm thầm |

Nếu query lọc Status = COMPLETED, tổng trước pivot phải được tính trên đúng tập COMPLETED, không so với tổng mọi trạng thái. Mọi đối chiếu phải dùng cùng kỳ, cùng đơn vị và cùng phạm vi.

### 13.2. M code đối chiếu tổng Net

Sau khi có query `PivotInput` và `Pivoted`, có thể tạo query kiểm tra:

~~~powerquery
let
    SourceTotal =
        List.Sum(List.RemoveNulls(PivotInput[Net_kVND])),

    MonthColumns = List.RemoveItems(
        Table.ColumnNames(Pivoted),
        {"StoreCode", "ProductCode"}
    ),

    PivotValuesByColumn = List.Transform(
        MonthColumns,
        (columnName) =>
            List.RemoveNulls(Table.Column(Pivoted, columnName))
    ),

    PivotTotal =
        List.Sum(List.Combine(PivotValuesByColumn)),

    Difference = PivotTotal - SourceTotal,

    Result = #table(
        {"SourceTotal_kVND", "PivotTotal_kVND", "Difference_kVND", "AuditStatus"},
        {
            {
                SourceTotal,
                PivotTotal,
                Difference,
                if Number.Round(Difference, 2) = 0 then "PASS" else "FAIL"
            }
        }
    )
in
    Result
~~~

Đây là query tham chiếu các query `PivotInput` và `Pivoted` đã được tạo trước. Nếu báo cáo dùng đơn vị tiền có nhiều chữ số thập phân, điều chỉnh mức làm tròn đối soát theo chính sách tiền tệ; không dùng tolerance tùy tiện để che sai lệch.

### 13.3. Kiểm tra khóa đầu ra có duy nhất

Sau pivot, mỗi cặp StoreCode + ProductCode phải chỉ có một dòng:

~~~powerquery
let
    Grouped = Table.Group(
        Pivoted,
        {"StoreCode", "ProductCode"},
        {
            {"OutputRowCount", each Table.RowCount(_), Int64.Type}
        }
    ),

    DuplicateOutputKeys = Table.SelectRows(
        Grouped,
        each [OutputRowCount] > 1
    )
in
    DuplicateOutputKeys
~~~

Kết quả mong đợi là bảng rỗng. Nếu vẫn có dòng, kiểm tra xem một cột ngoài ý muốn còn nằm trong khóa hoặc có bước sau pivot đã nhân dòng.

### 13.4. Kiểm tra tổng theo từng tháng

Đối soát grand total có thể che một sai lệch giữa hai tháng nếu một tháng tăng và tháng kia giảm cùng lượng. Vì vậy, hãy so tổng theo từng MonthKey trước pivot với tổng của cột tương ứng sau pivot.

Với ví dụ:

- 2026-11: 180 + 240 + 120 + 200 + 70 = **810 nghìn VND**.
- 2026-12: 300 + 150 + 50 = **500 nghìn VND**.
- Tổng: 810 + 500 = **1.310 nghìn VND**.

Ngoài tổng tiền, kiểm số nhóm, số dòng lỗi, số khóa null và số OrderLineID trùng. Một phép tổng đúng chưa chứng minh mọi dòng đều đúng.

## 14. Tối ưu query và duy trì schema khi refresh

### 14.1. Giảm cột trước khi pivot

Pivot trên bảng rộng có thể giữ nhiều cột ngoài ý muốn làm khóa, khiến kết quả có nhiều dòng hơn và query xử lý nhiều dữ liệu hơn.

- Dùng Choose Columns trước khi pivot.
- Loại định danh dòng không cần ở grain đầu ra.
- Giữ cột giá trị và các cột khóa cần thiết.
- Không xóa khóa nghiệp vụ cần cho đối soát.

### 14.2. Lọc đúng thời điểm

Có thể lọc Status hoặc kỳ trước pivot để giảm dữ liệu, nhưng phải xác nhận bộ lọc phù hợp với định nghĩa KPI. Nếu cần báo cáo so sánh COMPLETED và CANCELLED, không lọc bỏ Status; hãy đưa Status vào khóa hoặc tạo measure riêng.

Không lọc bỏ dòng null/invalid mà không tạo query ngoại lệ. Dòng lỗi phải có thể truy vết.

### 14.3. Pivot động và pivot cố định

| Cách tạo danh sách cột | Ưu điểm | Điểm cần kiểm |
|---|---|---|
| Danh sách động từ dữ liệu | Tự nhận kỳ/nhóm mới | Schema thay đổi khi giá trị mới xuất hiện |
| Danh sách cố định | Cấu trúc ổn định cho báo cáo định kỳ | Phải cập nhật khi thêm kỳ mới |
| Danh sách từ bảng Calendar/Dimension | Có thể giữ đủ kỳ kể cả tháng không có giao dịch | Cần kiểm bảng lịch và quy tắc kỳ |

Nếu workbook downstream dùng cột 2026-11 và 2026-12 cố định, tháng mới có thể làm query sau lỗi hoặc bỏ dữ liệu. Kiểm tra các bước Changed Type, Reorder Columns, Select Columns, Merge và biểu đồ sau mỗi thay đổi schema.

### 14.4. Tránh pivot quá sớm trong mô hình dữ liệu

Dữ liệu dạng dài (long format) thường phù hợp hơn cho mô hình dữ liệu, phân tích nhiều kỳ và BI semantic layer. Pivot thành cột rộng hữu ích cho báo cáo ma trận hoặc xuất bảng cho người dùng, nhưng có thể làm khó việc thêm kỳ và viết measure tổng quát.

Giữ query fact ở dạng dài làm nguồn chuẩn; tạo query pivot riêng cho báo cáo trình bày khi cần. Không dùng bảng đã pivot làm nguồn duy nhất nếu cần drill-through hoặc phân tích ở grain giao dịch.

## 15. Lỗi thường gặp khi dùng Pivot Column

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Giữ OrderID/OrderLineID trong bảng đầu vào | Mỗi đơn/dòng thành một dòng kết quả, không cộng theo cửa hàng–sản phẩm | Chọn đúng cột khóa trước khi pivot |
| Bỏ StoreCode khỏi khóa | Gộp các cửa hàng thành một kết quả | Xác định grain và giữ đủ khóa |
| Dùng Don't Aggregate khi một giao điểm có nhiều giá trị | Query lỗi vì không thể tạo một giá trị duy nhất | Kiểm tra cardinality, chọn aggregate đúng hoặc xử lý duplicate thật |
| Chọn Sum cho tỷ lệ | Phần trăm vô nghĩa | Tổng hợp tử số/mẫu số rồi tính tỷ lệ |
| Chọn Average cho đơn giá có Qty khác nhau | Sai giá bình quân theo đơn vị | Dùng weighted average |
| Remove Duplicates để query chạy | Mất giao dịch hợp lệ | Phân biệt dòng lặp thật với nhiều giao dịch |
| Đếm dòng thay vì OrderID duy nhất | Số đơn bị đếm thừa | Distinct count theo khóa đơn |
| Giữ Region/Note/Date ngoài ý muốn | Grain bị tách nhỏ | Choose Columns trước pivot |
| Null bị đổi thành 0 | Che thiếu dữ liệu hoặc tháng chưa tải | Giữ null đến khi quy ước được duyệt |
| Danh sách pivot động làm đổi schema | Công thức/biểu đồ downstream lỗi | Dùng danh sách kỳ chuẩn hoặc kiểm schema |
| Chỉ so Grand Total | Sai lệch giữa các tháng có thể triệt tiêu nhau | Đối soát tổng từng tháng và từng nhóm |
| Lọc dòng lỗi nhưng không lưu ngoại lệ | Mất khả năng truy vết | Tạo query Exceptions |
| Join làm nhân bản dòng trước Pivot | Sum tăng bất thường | Kiểm cardinality của join và khóa trước tổng hợp |


## 16. Bài tập thực hành độc lập

Một nhóm BI cần tạo báo cáo doanh thu theo cửa hàng và sản phẩm, so sánh hai tháng 11/2026 và 12/2026. Bảng `SalesLines` có đúng tám dòng như bảng dữ liệu ở mục 2; mỗi dòng là một order line, Net_kVND là doanh thu thuần tính bằng nghìn VND. Mục tiêu đầu ra là một dòng cho mỗi StoreCode × ProductCode, hai cột tháng và tổng Net.

### Yêu cầu

1. Xác định grain của nguồn và grain của bảng đích.
2. Chỉ ra cột nào là row key, pivot column và value column.
3. Giải thích vì sao OrderID và OrderLineID cần được loại khỏi bảng đầu vào trước khi pivot.
4. Tạo Group By theo StoreCode, ProductCode, MonthKey; tính RowCount và NetTotal.
5. Chọn phép tổng hợp phù hợp và giải thích vì sao Don't Aggregate không phù hợp với các nhóm có nhiều giao dịch.
6. Viết bước Table.Pivot với List.Sum.
7. Nêu cách phát hiện OrderLineID bị nạp trùng mà không nhầm với nhiều giao dịch hợp lệ cùng cửa hàng–sản phẩm–tháng.
8. Đối soát tổng theo từng tháng và tổng toàn bộ trước/sau pivot.
9. Giải thích ý nghĩa null ở tổ hợp không có giao dịch và khi nào được thay bằng 0.
10. Đề xuất ít nhất sáu ca nghiệm thu khi refresh nguồn có thêm tháng hoặc có lỗi khóa.

### Gợi ý tự đối chiếu

- Grain nguồn: một dòng mỗi order line.
- Grain đích: một dòng mỗi StoreCode × ProductCode.
- Row key: StoreCode, ProductCode.
- Pivot column: MonthKey; value column: Net_kVND.
- HCM01/P01/2026-11 có hai dòng 180 và 240; tổng là 420.
- HN01/P01/2026-11 có hai dòng 200 và 70; tổng là 270.
- HN01/P02/2026-12 có hai dòng 150 và 50; tổng là 200.
- Bảng đích có 4 dòng khóa; tổng tháng 11 là 810, tháng 12 là 500, tổng chung 1.310 nghìn VND.
- Count Rows > 1 ở Store × Product × Month là nhiều dòng giao dịch hợp lệ trong ví dụ; kiểm OrderLineID riêng mới phát hiện bản ghi dòng bị lặp.
- Null là không có dòng giao dịch trong giao điểm; chỉ thay thành 0 khi quy ước báo cáo xác nhận không phát sinh được biểu diễn bằng 0.

## 17. Bộ kiểm thử nghiệm thu và ghi nhớ

### 17.1. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Kiểm kiểu dữ liệu StoreCode/ProductCode | Text, không mất số 0 đầu |
| **AC-02** | Kiểm MonthStart | Date hợp lệ, không phải chuỗi ngày theo locale mơ hồ |
| **AC-03** | Tạo MonthKey | Định dạng yyyy-MM, có cả năm |
| **AC-04** | Chọn đúng cột trước pivot | Chỉ StoreCode, ProductCode, MonthKey, Net_kVND |
| **AC-05** | Giữ OrderID trong đầu vào | Nhận biết grain bị tách theo đơn |
| **AC-06** | Pivot không aggregate khi có nhiều giá trị | Query báo lỗi/không thể tạo một ô duy nhất |
| **AC-07** | Pivot với Sum | Các nhóm nhiều giao dịch được cộng đúng |
| **AC-08** | Group By theo tổ hợp khóa | RowCount và NetTotal đúng |
| **AC-09** | Kiểm OrderLineID trùng | Bản ghi lặp được đưa vào audit |
| **AC-10** | Khóa StoreCode/ProductCode bị null | Dòng được đưa vào query ngoại lệ |
| **AC-11** | MonthStart null | Không tạo cột tháng sai; dòng được kiểm tra |
| **AC-12** | Net_kVND không chuyển được sang Currency | Lỗi kiểu được giữ lại và xử lý |
| **AC-13** | Tổng tháng 2026-11 | 810 nghìn VND |
| **AC-14** | Tổng tháng 2026-12 | 500 nghìn VND |
| **AC-15** | Tổng Net trước/sau pivot | 1.310 nghìn VND |
| **AC-16** | Kiểm khóa sau pivot | Mỗi StoreCode × ProductCode chỉ một dòng |
| **AC-17** | Không có giao dịch ở một tháng | Ô là null theo mặc định, không tự đổi 0 |
| **AC-18** | Thêm kỳ mới với pivot động | Cột mới xuất hiện và bước downstream vẫn hoạt động |
| **AC-19** | Thêm kỳ mới với pivot cố định | Có cảnh báo cần cập nhật danh sách cột |
| **AC-20** | Refresh sau khi join nguồn | Không nhân bản dòng và làm tăng tổng ngoài ý muốn |

Mỗi ca kiểm thử cần ghi nguồn, kỳ, phiên bản query, thao tác, kết quả kỳ vọng, kết quả thực tế và PASS/FAIL. Khi một ca FAIL, giữ query ngoại lệ và không phát hành dashboard dựa trên kết quả chưa đối soát.

### 17.2. Checklist trước khi phát hành

| Hạng mục | Điều kiện đạt |
|---|---|
| **Grain** | Grain nguồn và grain đích được mô tả rõ |
| **Row key** | Chỉ giữ cột khóa cần thiết cho báo cáo |
| **Pivot column** | Giá trị phân loại chuẩn hóa và không null |
| **Value column** | Kiểu số/tiền đúng đơn vị |
| **Aggregation** | Sum/Count/Average/Min/Max đúng ý nghĩa nghiệp vụ |
| **Duplicate audit** | Phân biệt duplicate thật với nhiều giao dịch hợp lệ |
| **Exceptions** | Dòng thiếu khóa/giá trị được truy vết |
| **Null** | Có quy tắc rõ, không thay 0 tùy tiện |
| **Schema** | Danh sách cột động/cố định được kiểm soát |
| **Reconciliation** | Tổng toàn bộ và tổng từng kỳ khớp |
| **Downstream** | Merge, Changed Type, biểu đồ và dashboard refresh đúng |
| **Approval** | Chủ nghiệp vụ xác nhận định nghĩa và kết quả |

### 17.3. Ghi nhớ

Pivot Column biến các giá trị của một cột thành cột mới, nhưng **mọi cột còn lại ngoài cột pivot và cột giá trị cùng xác định khóa nhóm**. Vì vậy, phải chọn đúng grain và chỉ giữ những khóa cần thiết trước khi pivot.

Nếu một tổ hợp khóa × giá trị pivot có nhiều dòng, chọn phép tổng hợp theo ý nghĩa chỉ tiêu. Sum phù hợp với doanh thu cộng gộp; Count Rows khác distinct count; Average khác weighted average; tỷ lệ cần tổng hợp tử số và mẫu số rồi tính lại. Không xóa dòng lặp trước khi xác định đó là lỗi nguồn hay nhiều giao dịch hợp lệ.

Trước khi phát hành, kiểm khóa, dòng ngoại lệ, null, tổng từng kỳ, grand total và schema sau refresh. Một Pivot query chỉ đáng tin khi **grain rõ, phép tổng hợp đúng, dòng lỗi truy vết được và số liệu đối soát được với nguồn**.


