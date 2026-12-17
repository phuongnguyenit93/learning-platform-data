# Tạo measure tường minh và tái sử dụng trong nhiều biểu đồ

Trong **Business Intelligence (BI)**, một chỉ số như doanh số, số đơn hàng, lợi nhuận gộp hoặc tỷ suất lợi nhuận thường xuất hiện trên nhiều thành phần báo cáo: thẻ KPI, biểu đồ theo tháng, bảng theo khu vực và biểu đồ theo nhóm sản phẩm. Nếu mỗi biểu đồ tự tính một công thức riêng, định nghĩa chỉ số dễ bị lệch và việc sửa đổi trở nên khó kiểm soát.

Trong Power BI và Excel Power Pivot, **measure tường minh (explicit measure)** là một phép tính DAX được đặt tên và lưu trong mô hình dữ liệu. Sau khi tạo, cùng một measure có thể được kéo vào nhiều visual. Mỗi visual sẽ tính measure theo **ngữ cảnh bộ lọc (filter context)** của chính nó: cùng measure doanh số có thể trả về tổng toàn công ty, doanh số từng tháng hoặc doanh số của một khu vực đang được chọn.

Bài học thuộc chương **DAX cơ bản** của module `BUSINESS_INTELLIGENCE`. Trọng tâm là tạo measure tường minh, hiểu vì sao kết quả thay đổi theo filter context và sử dụng cùng một định nghĩa chỉ số trong nhiều biểu đồ.

Sau bài học, bạn có thể:

- Phân biệt measure tường minh với phép tổng hợp ngầm định và calculated column.
- Tạo measure bằng **Modeling → New measure** trong Power BI Desktop hoặc Excel Power Pivot.
- Viết measure cơ bản bằng `SUM`, `DISTINCTCOUNT`, `DIVIDE` và tham chiếu measure khác.
- Giải thích filter context và cách slicer, hàng, cột của visual ảnh hưởng kết quả.
- Tái sử dụng cùng measure trong KPI card, biểu đồ đường, biểu đồ cột và bảng.
- Chuẩn hóa tên, định dạng và cách kiểm tra measure trước khi chia sẻ báo cáo.

## 1. Measure tường minh là gì?

**Measure** là phép tính được đánh giá khi visual hoặc công thức yêu cầu một giá trị. Measure thường tổng hợp dữ liệu trong bảng fact và tự thay đổi theo ngữ cảnh lọc đang có.

Một measure tường minh có:

- **Tên rõ ràng:** ví dụ `Net Sales`, `Order Count`, `Gross Profit`.
- **Biểu thức DAX:** định nghĩa phép tính một lần trong mô hình.
- **Định dạng:** số tiền, số nguyên, phần trăm hoặc ngày tùy chỉ số.
- **Ngữ cảnh đánh giá:** kết quả được tính theo bộ lọc của visual, slicer, trang và báo cáo.

Ví dụ:

```dax
Net Sales :=
SUM(FactSales[NetSales])
```

Đây là định nghĩa doanh số thuần. Bạn không cần viết lại phép `SUM` trong từng biểu đồ. Chỉ cần dùng measure `Net Sales` ở những visual cần doanh số.

### 1.1. Measure tường minh và phép tổng hợp ngầm định

Khi kéo một cột số như `FactSales[NetSales]` vào visual, Power BI có thể tự chọn phép tổng hợp như Sum, Average, Min hoặc Max. Đây là **implicit measure** (phép tổng hợp ngầm định).

| Tiêu chí | Implicit aggregation | Explicit measure |
|---|---|---|
| Cách tạo | Kéo cột số vào visual và chọn phép tổng hợp. | Tạo một công thức DAX có tên trong mô hình. |
| Tái sử dụng | Cấu hình tổng hợp thường gắn với từng visual. | Cùng measure có thể dùng trong nhiều visual. |
| Định nghĩa KPI | Khó kiểm soát khi nhiều visual tự đặt phép tính. | Có một định nghĩa dùng chung trong mô hình. |
| Công thức nhiều bước | Hạn chế ở phép tổng hợp trực tiếp. | Có thể tham chiếu measure khác, dùng `CALCULATE`, `DIVIDE` và logic DAX. |
| Bảo trì | Phải rà soát nhiều visual nếu cách tính thay đổi. | Sửa định nghĩa measure một lần cho các visual đang dùng nó. |

Implicit aggregation vẫn hữu ích khi khám phá dữ liệu nhanh. Với KPI chính thức, measure tường minh giúp định nghĩa chỉ số được đặt tên, kiểm thử và tái sử dụng nhất quán.

### 1.2. Measure và calculated column khác nhau

| Measure | Calculated column |
|---|---|
| Tính khi được dùng trong visual hoặc biểu thức. | Tính cho từng dòng khi mô hình xử lý/làm mới. |
| Kết quả phụ thuộc filter context. | Giá trị từng dòng không thay đổi theo slicer. |
| Thường dùng cho tổng, tỷ lệ, số lượng, KPI. | Thường dùng để tạo thuộc tính phân loại hoặc giá trị cấp dòng. |
| Không tạo một giá trị lưu riêng cho từng dòng fact. | Chiếm dung lượng mô hình vì có giá trị theo từng dòng. |

Ví dụ, `Net Sales` là measure vì cần tổng hợp theo tháng/khu vực. Một cột `OrderMonth` có thể là calculated column hoặc tốt hơn là lấy từ dimension ngày, vì nó là thuộc tính của từng dòng.

## 2. Tình huống thực hành: một định nghĩa doanh số cho nhiều visual

Toàn bộ tên bảng, giao dịch và số liệu dưới đây là **giả định để học**. Đơn vị `NetSales` và `Cost` là **triệu VND**.

Nhóm BI có bảng fact bán hàng `FactSales`. Hạt dữ liệu là **một dòng sản phẩm trong một đơn hàng**. Một đơn hàng có thể có nhiều dòng sản phẩm.

### 2.1. Bảng FactSales

| OrderID | OrderDate | RegionKey | ProductKey | Quantity | NetSales | Cost |
|---|---|---|---|---:|---:|---:|
| ORD-001 | 2026-01-05 | N | P01 | 2 | 200 | 120 |
| ORD-001 | 2026-01-05 | N | P03 | 1 | 50 | 20 |
| ORD-002 | 2026-01-06 | S | P01 | 1 | 150 | 90 |
| ORD-003 | 2026-01-07 | N | P03 | 3 | 90 | 36 |
| ORD-004 | 2026-01-08 | S | P02 | 2 | 300 | 180 |
| ORD-004 | 2026-01-08 | S | P04 | 2 | 80 | 32 |

### 2.2. Các bảng dimension

`DimRegion`:

| RegionKey | RegionName |
|---|---|
| N | North |
| S | South |

`DimProduct`:

| ProductKey | ProductName | Category |
|---|---|---|
| P01 | Chair | Furniture |
| P02 | Table | Furniture |
| P03 | Lamp | Accessories |
| P04 | Organizer | Accessories |

`DimDate` có một dòng cho mỗi ngày, ít nhất bao phủ các ngày trong bảng fact. Các cột thường dùng gồm `Date`, `Year`, `MonthNumber`, `MonthName` và `YearMonth`.

### 2.3. Quan hệ trong mô hình

Tạo quan hệ một-nhiều:

```text
DimRegion[RegionKey]   (1) ─── (*) FactSales[RegionKey]
DimProduct[ProductKey] (1) ─── (*) FactSales[ProductKey]
DimDate[Date]          (1) ─── (*) FactSales[OrderDate]
```

Mỗi khóa ở dimension phải duy nhất. Các quan hệ này cho phép dùng tên khu vực, nhóm sản phẩm và thời gian làm bộ lọc cho measure trong bảng fact.

Mô hình dạng sao (star schema) thường giúp báo cáo dễ hiểu: dimension dùng để lọc và phân nhóm; fact lưu các giao dịch và giá trị cần tổng hợp.

### 2.4. Số liệu kiểm soát

Từ sáu dòng giao dịch:

- Tổng `NetSales`: **870 triệu VND**.
- Tổng `Cost`: **478 triệu VND**.
- `Gross Profit`: **392 triệu VND**.
- Số lượng sản phẩm bán: **11**.
- Số đơn hàng duy nhất: **4**.
- `Average Order Value`: **217,5 triệu VND/đơn**.
- `Gross Margin`: khoảng **45,06%**.

Theo khu vực:

| Khu vực | Net Sales | Gross Profit |
|---|---:|---:|
| North | 340 | 164 |
| South | 530 | 228 |
| **Tổng** | **870** | **392** |

Theo nhóm sản phẩm:

| Category | Net Sales |
|---|---:|
| Furniture | 650 |
| Accessories | 220 |
| **Tổng** | **870** |

Các số liệu này dùng làm kết quả chuẩn để kiểm tra measure.

## 3. Tạo measure tường minh trong Power BI

Trước khi tạo measure, kiểm tra `FactSales` đã được nạp vào Data Model và các quan hệ dimension đã hoạt động.

Trong Power BI Desktop:

1. Mở **Report** hoặc **Data** view.
2. Trong Fields/Data pane, chọn bảng `FactSales`.
3. Chọn **Modeling → New measure** (hoặc nhấp phải tên bảng rồi chọn **New measure**).
4. Nhập công thức DAX trên formula bar.
5. Nhấn Enter để lưu measure.
6. Chọn measure và đặt **Format** trong tab Measure tools/Modeling.

Measure được lưu trong mô hình dưới bảng đang chọn (Home table). Bạn có thể thay đổi Home table sau này để sắp xếp các measure dễ tìm hơn.

Trong Excel Power Pivot, mở **Power Pivot → Measures → New Measure**, chọn bảng chứa measure, nhập tên, công thức và định dạng. Tên menu có thể khác theo phiên bản Excel.

> DAX là ngôn ngữ công thức của Power BI và Excel Power Pivot. Tableau và Looker có cơ chế biểu thức riêng; không thể sao chép công thức DAX sang các công cụ đó mà không chuyển đổi.

Các công thức trong bài dùng dấu phẩy để phân cách đối số. Tùy thiết lập vùng và phiên bản, môi trường DAX của bạn có thể yêu cầu dấu chấm phẩy; hãy dùng dấu phân cách mà formula bar của mô hình đang chấp nhận.

## 4. Tạo bộ measure cơ bản

### 4.1. Doanh số thuần

```dax
Net Sales :=
SUM(FactSales[NetSales])
```

Measure này cộng doanh số của các dòng fact còn lại sau khi áp dụng filter context.

### 4.2. Tổng giá vốn

```dax
Total Cost :=
SUM(FactSales[Cost])
```

### 4.3. Lợi nhuận gộp

```dax
Gross Profit :=
[Net Sales] - [Total Cost]
```

Measure có thể tham chiếu measure khác bằng tên đặt trong dấu ngoặc vuông. Việc này giúp dùng lại định nghĩa doanh số và giá vốn thay vì viết lại hai phép `SUM` trong mỗi công thức.

### 4.4. Tỷ suất lợi nhuận gộp

```dax
Gross Margin % :=
DIVIDE(
    [Gross Profit],
    [Net Sales]
)
```

`DIVIDE` xử lý trường hợp mẫu số bằng 0 hoặc blank an toàn hơn phép chia `/` trực tiếp. Mặc định, `DIVIDE` trả blank khi mẫu số bằng 0; bạn có thể truyền đối số thứ ba nếu nghiệp vụ có giá trị thay thế được xác định rõ.

Đặt Format là **Percentage** và chọn số chữ số thập phân phù hợp, ví dụ 2.

### 4.5. Số đơn hàng

```dax
Order Count :=
DISTINCTCOUNT(FactSales[OrderID])
```

Không dùng `COUNTROWS(FactSales)` để đếm đơn hàng trong ví dụ này, vì một đơn có thể có nhiều dòng sản phẩm. `COUNTROWS` sẽ đếm dòng chi tiết, còn `DISTINCTCOUNT` đếm mã đơn duy nhất.

### 4.6. Số lượng sản phẩm

```dax
Units Sold :=
SUM(FactSales[Quantity])
```

### 4.7. Giá trị đơn hàng trung bình

```dax
Average Order Value :=
DIVIDE(
    [Net Sales],
    [Order Count]
)
```

Đây là doanh số trung bình trên mỗi đơn hàng trong filter context hiện tại. Nếu visual đang lọc theo khu vực North, tử số và mẫu số đều được tính trong phạm vi North.

## 5. Hiểu filter context

**Filter context** là tập hợp các bộ lọc đang tác động lên measure tại thời điểm nó được tính. Bộ lọc có thể đến từ:

- Trường được đặt trong Rows, Columns, Axis hoặc Legend của visual.
- Slicer trên trang hoặc báo cáo.
- Bộ lọc cấp visual, trang hoặc toàn báo cáo.
- Các bộ lọc được tạo trong biểu thức DAX, ví dụ bằng `CALCULATE`.

Measure `Net Sales` luôn có cùng định nghĩa:

```dax
Net Sales :=
SUM(FactSales[NetSales])
```

Nhưng kết quả có thể khác:

| Ngữ cảnh | Kết quả Net Sales |
|---|---:|
| Không lọc | 870 |
| `RegionName = North` | 340 |
| `RegionName = South` | 530 |
| `Category = Furniture` | 650 |
| `Category = Accessories` | 220 |

Không cần tạo các measure `Net Sales North`, `Net Sales South`, `Net Sales Furniture` riêng chỉ để hiển thị những nhóm này. Dùng một measure và đặt dimension phù hợp vào visual.

### 5.1. Cùng measure trong nhiều visual

Đặt `Net Sales` vào:

- **Card:** không có nhóm trên visual, nên hiển thị tổng trong filter context của trang.
- **Column chart:** `DimRegion[RegionName]` ở Axis, `Net Sales` ở Values; mỗi cột tính theo khu vực.
- **Line chart:** `DimDate[YearMonth]` ở Axis, `Net Sales` ở Values; mỗi điểm tính theo tháng.
- **Matrix:** `DimProduct[Category]` ở Rows, `DimRegion[RegionName]` ở Columns, `Net Sales` ở Values.

Các visual dùng cùng một định nghĩa. Slicer ngày hoặc khu vực sẽ lọc kết quả tương ứng trên các visual được cấu hình tương tác.

## 6. Dùng CALCULATE để thay đổi filter context

`CALCULATE` đánh giá một biểu thức trong filter context đã được điều chỉnh. Đây là một trong những hàm quan trọng nhất của DAX.

Ví dụ, tạo measure tỷ trọng doanh số theo khu vực:

```dax
Sales Share by Region :=
DIVIDE(
    [Net Sales],
    CALCULATE(
        [Net Sales],
        REMOVEFILTERS(DimRegion)
    )
)
```

Phần tử số là doanh số của khu vực hiện tại. Mẫu số tính lại doanh số sau khi bỏ bộ lọc từ `DimRegion`, nhưng vẫn giữ các bộ lọc khác như ngày và sản phẩm.

Kết quả trong ví dụ:

| Khu vực | Net Sales | Sales Share by Region |
|---|---:|---:|
| North | 340 | 39,08% |
| South | 530 | 60,92% |
| **Tổng** | **870** | **100,00%** |

Đặt measure này vào biểu đồ theo khu vực để thấy tỷ trọng. Nếu báo cáo đang lọc một khoảng ngày, mẫu số vẫn chỉ tính doanh số trong khoảng ngày đó vì measure chỉ loại bộ lọc `DimRegion`.

Nếu muốn tỷ trọng trên tổng toàn bộ dữ liệu, bất kể ngày và sản phẩm, cần xác định rõ các bộ lọc nào phải bỏ. Không dùng `ALL` hoặc `REMOVEFILTERS` rộng hơn yêu cầu, vì có thể khiến measure bỏ qua slicer mà người xem mong muốn có tác dụng.

## 7. Đưa measure vào các biểu đồ

### 7.1. KPI card

Tạo ba Card:

| Card | Measure | Kết quả toàn bộ dữ liệu |
|---|---|---:|
| Doanh số thuần | `Net Sales` | 870 triệu VND |
| Lợi nhuận gộp | `Gross Profit` | 392 triệu VND |
| Số đơn hàng | `Order Count` | 4 |

Card không cần tạo công thức riêng. Chọn visual Card rồi kéo measure vào trường Data/Values.

### 7.2. Biểu đồ cột theo khu vực

- Visual: Clustered column chart.
- X-axis: `DimRegion[RegionName]`.
- Y-axis: `[Net Sales]`.
- Tooltip: `[Gross Profit]`, `[Gross Margin %]`.

Kết quả doanh số: North = 340, South = 530. Nếu thêm slicer `DimDate[YearMonth]`, cùng biểu đồ tự thay đổi theo tháng được chọn.

### 7.3. Biểu đồ đường theo thời gian

- Visual: Line chart.
- X-axis: `DimDate[YearMonth]`.
- Y-axis: `[Net Sales]`.
- Tooltip: `[Order Count]`, `[Average Order Value]`.

Với ví dụ chỉ có tháng 01/2026, biểu đồ có một kỳ. Khi nguồn có thêm các tháng, cùng measure tiếp tục tính theo từng tháng mà không cần tạo measure mới cho từng kỳ.

### 7.4. Matrix theo nhóm sản phẩm và khu vực

- Rows: `DimProduct[Category]`.
- Columns: `DimRegion[RegionName]`.
- Values: `[Net Sales]`, `[Gross Profit]`.

Matrix dùng cùng measure nhưng chia nhỏ theo giao điểm giữa nhóm sản phẩm và khu vực. Tổng cuối bảng phải khớp Card doanh số và lợi nhuận gộp khi không có bộ lọc khác.

## 8. Quy tắc đặt tên và định dạng measure

Tên measure nên thể hiện chỉ số, không nên phụ thuộc vào một visual cụ thể:

| Tên nên dùng | Tránh dùng | Lý do |
|---|---|---|
| `Net Sales` | `Sales Card Value` | Measure có thể dùng cho Card, chart và matrix. |
| `Order Count` | `Count for North Chart` | Không gắn công thức với một visual/khu vực cố định. |
| `Gross Margin %` | `Margin Number` | Tên cho biết đây là tỷ lệ phần trăm. |
| `Average Order Value` | `Average Sales` | Nêu rõ mẫu số là số đơn hàng. |

Định dạng khuyến nghị:

- Tiền: Currency hoặc Decimal Number theo đơn vị báo cáo; ghi rõ triệu VND nếu measure đã chia đơn vị.
- Số đơn/số lượng: Whole Number.
- Tỷ lệ: Percentage.
- Trung bình: Decimal Number hoặc Currency tùy KPI.

Không đổi đơn vị trong công thức mà không thể hiện trong tên hoặc định dạng. Ví dụ nếu dữ liệu gốc lưu VND nhưng báo cáo hiển thị triệu VND, có thể tạo measure:

```dax
Net Sales (Million VND) :=
DIVIDE(
    [Net Sales],
    1000000
)
```

Trong ví dụ bài học, dữ liệu đã lưu sẵn theo triệu VND nên không cần chia thêm một triệu.

## 9. Tổ chức measure trong mô hình

Khi số measure tăng, người dùng cần tìm được định nghĩa đúng. Có thể:

- Đặt measure trong bảng fact có liên quan, ví dụ `FactSales`.
- Tạo một bảng chuyên chứa measure (measure table) để gom các chỉ số.
- Dùng Display Folder để nhóm measure như `Sales`, `Profitability`, `Operations`.
- Viết mô tả cho measure quan trọng, ghi rõ định nghĩa, đơn vị, nguồn và chủ sở hữu KPI.
- Ẩn các cột kỹ thuật không nên kéo trực tiếp vào visual, chẳng hạn khóa thay thế hoặc cột trung gian.

Nếu tạo measure table, bảng đó chỉ dùng để tổ chức measure; không thay thế bảng fact và dimension trong mô hình.

### 9.1. Một measure nền, nhiều measure dẫn xuất

Một mô hình có thể tạo các measure nền rồi dùng chúng để xây KPI:

Mỗi định nghĩa dưới đây là **một measure riêng**. Tạo và lưu từng measure bằng New measure; khối mã gom các công thức để bạn xem mối quan hệ giữa chúng.

```dax
Net Sales :=
SUM(FactSales[NetSales])

Total Cost :=
SUM(FactSales[Cost])

Gross Profit :=
[Net Sales] - [Total Cost]

Gross Margin % :=
DIVIDE([Gross Profit], [Net Sales])

Average Order Value :=
DIVIDE([Net Sales], [Order Count])
```

Cách tổ chức này giúp các measure dẫn xuất sử dụng lại định nghĩa nền. Nếu quy tắc doanh số thay đổi, sửa `[Net Sales]` ở một nơi rồi kiểm tra lại các KPI phụ thuộc.

## 10. Kiểm tra measure trước khi chia sẻ

Trước khi đưa measure vào dashboard, kiểm tra ít nhất:

1. **Tổng không lọc:** `[Net Sales]` phải bằng 870; `[Total Cost]` bằng 478; `[Gross Profit]` bằng 392.
2. **Theo dimension:** North = 340, South = 530; Furniture = 650, Accessories = 220.
3. **Đếm đơn:** `[Order Count]` phải bằng 4, không phải 6 dòng fact.
4. **Tỷ lệ:** `[Gross Margin %]` bằng 392 / 870, khoảng 45,06%.
5. **Giá trị trung bình:** `[Average Order Value]` bằng 870 / 4 = 217,5 triệu VND/đơn.
6. **Slicer:** chọn North thì doanh số còn 340 và lợi nhuận gộp còn 164.
7. **Tổng visual:** tổng các nhóm phải khớp với measure ở cùng filter context.

Nếu kết quả sai, kiểm tra theo thứ tự:

- Hạt dữ liệu của fact có đúng như định nghĩa không?
- Khóa dimension có duy nhất và quan hệ có đúng chiều không?
- Visual đang dùng cột dimension hay cột fact để lọc?
- Slicer và visual-level/page-level/report-level filters có đang tác động không?
- Measure có dùng `CALCULATE`, `REMOVEFILTERS` hoặc `ALL` làm thay đổi bộ lọc ngoài dự kiến không?

Không sửa measure chỉ để khớp một visual nếu lỗi nằm ở quan hệ mô hình hoặc dữ liệu nguồn.

## 11. Lỗi thường gặp khi tạo và tái sử dụng measure

| Dấu hiệu | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Số đơn hàng bằng 6 thay vì 4 | Dùng `COUNTROWS` trên bảng fact có nhiều dòng mỗi đơn. | Dùng `DISTINCTCOUNT(FactSales[OrderID])`. |
| Doanh số lặp giống nhau ở mọi khu vực | Dimension không có quan hệ đúng với fact hoặc visual dùng trường không liên kết. | Kiểm tra khóa, quan hệ và hướng lọc. |
| Tỷ suất lợi nhuận không đúng | Tính trung bình các tỷ lệ từng dòng thay vì chia tổng lợi nhuận cho tổng doanh số. | Dùng `DIVIDE([Gross Profit], [Net Sales])`. |
| AOV quá thấp hoặc cao | Mẫu số đếm dòng thay vì đơn hàng duy nhất. | Dùng measure `Order Count` dựa trên DISTINCTCOUNT. |
| Measure bỏ qua slicer | `CALCULATE`, `ALL` hoặc `REMOVEFILTERS` đã loại bộ lọc đó. | Chỉ xóa đúng bộ lọc cần bỏ. |
| Visual có công thức khác nhau cho cùng KPI | Mỗi visual dùng implicit aggregation hoặc công thức riêng. | Tạo explicit measure và dùng lại ở mọi visual. |
| Chia cho 0 tạo lỗi hoặc kết quả không mong muốn | Dùng toán tử `/` mà không xử lý mẫu số. | Dùng `DIVIDE` và quy định kết quả thay thế nếu cần. |
| Đơn vị hiển thị không nhất quán | Measure hoặc visual tự đổi đơn vị, không có định nghĩa chung. | Chuẩn hóa format string, đơn vị và tiêu đề KPI. |
| Sửa measure nhưng một số biểu đồ vẫn sai | Visual đang dùng cột hoặc measure khác có tên gần giống. | Kiểm tra trường trong từng visual và thay bằng measure chuẩn. |

## 12. Bài tập thực hành

Dùng mô hình và sáu dòng `FactSales` ở mục 2. Hãy tạo measure tường minh trong Power BI hoặc Excel Power Pivot, sau đó dùng lại trong ít nhất ba visual khác nhau.

Tự trả lời trước khi xem đáp án:

1. Viết measure `Net Sales` bằng `SUM`.
2. Viết measure `Order Count` sao cho một đơn có nhiều dòng sản phẩm chỉ được đếm một lần.
3. Viết measure `Gross Profit` dựa trên `Net Sales` và `Total Cost`.
4. Viết measure `Gross Margin %` bằng `DIVIDE`.
5. Vì sao cùng measure `Net Sales` có thể trả về 340 trong visual lọc North và 530 trong visual lọc South?
6. Nếu kéo `FactSales[NetSales]` trực tiếp vào Card và chọn Sum, khác gì so với dùng explicit measure `Net Sales`?
7. Viết measure `Sales Share by Region` sao cho mẫu số bỏ bộ lọc khu vực nhưng vẫn giữ bộ lọc ngày và sản phẩm.
8. Tính AOV của toàn bộ dữ liệu và giải thích vì sao không lấy tổng doanh số chia cho sáu dòng fact.
9. Nêu ba visual có thể dùng chung measure `Net Sales` và trường dimension tương ứng.
10. Nếu measure `Net Sales` đã đúng nhưng biểu đồ khu vực hiển thị cùng một số cho North và South, hãy kiểm tra những gì?

### Đáp án tự đối chiếu

1. `Net Sales := SUM(FactSales[NetSales])`.
2. `Order Count := DISTINCTCOUNT(FactSales[OrderID])`.
3. `Gross Profit := [Net Sales] - [Total Cost]`, trong đó `Total Cost := SUM(FactSales[Cost])`.
4. `Gross Margin % := DIVIDE([Gross Profit], [Net Sales])`.
5. Vì visual tạo filter context khác nhau; dimension khu vực lọc các dòng fact tương ứng trước khi measure được tính.
6. Sum trực tiếp là implicit aggregation được cấu hình trong visual; explicit measure là định nghĩa có tên trong mô hình và có thể tái sử dụng, kiểm soát định dạng và mở rộng bằng DAX.
7. `Sales Share by Region := DIVIDE([Net Sales], CALCULATE([Net Sales], REMOVEFILTERS(DimRegion)))`.
8. AOV = 870 / 4 = **217,5 triệu VND/đơn**. Sáu dòng là sáu dòng sản phẩm, nhưng chỉ có bốn OrderID duy nhất.
9. Card dùng tổng toàn bộ; column chart dùng `DimRegion[RegionName]` trên Axis; line chart dùng `DimDate[YearMonth]` trên Axis; matrix có thể dùng `DimProduct[Category]` và `DimRegion[RegionName]`.
10. Kiểm tra quan hệ `DimRegion` với `FactSales`, khóa dimension có duy nhất không, visual có dùng trường từ dimension đúng không và có bộ lọc nào đang bị measure loại bỏ không.

## 13. Checklist trước khi công bố measure

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Định nghĩa KPI** | Có tên, ý nghĩa, công thức, đơn vị và chủ sở hữu rõ ràng. |
| **Mô hình** | Fact có hạt dữ liệu xác định; dimension có khóa duy nhất và quan hệ đúng. |
| **Measure** | Tạo explicit measure, không để KPI chính phụ thuộc công thức riêng từng visual. |
| **Tái sử dụng** | Cùng measure được dùng trong các Card, chart, matrix cần chỉ số đó. |
| **Filter context** | Kiểm tra kết quả ở tổng, theo từng dimension và khi dùng slicer. |
| **DAX** | Dùng measure nền, `DIVIDE` và `CALCULATE` đúng mục đích. |
| **Định dạng** | Tiền, số lượng, phần trăm và đơn vị được chuẩn hóa. |
| **Đối soát** | Net Sales = 870; Gross Profit = 392; Order Count = 4; AOV = 217,5. |
| **Bảo trì** | Tên measure rõ, Home table/Display Folder hợp lý, có mô tả KPI quan trọng. |
| **Bàn giao** | Người dùng biết measure nào là KPI chính thức và cách filter ảnh hưởng kết quả. |

**Ghi nhớ:** Measure tường minh là một định nghĩa DAX có tên trong mô hình, có thể được tái sử dụng ở nhiều visual. Cùng một measure cho ra các kết quả khác nhau theo filter context, vì vậy hãy xây mô hình fact/dimension đúng, tạo measure nền có thể dùng lại, kiểm tra ở tổng và từng nhóm, rồi chuẩn hóa định dạng trước khi công bố dashboard.
