# Phân biệt cột tính toán trong mô hình với measure dùng lại trong PivotTable

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **calculated column (cột tính toán)** và **measure (chỉ số tính toán)** trong Data Model/Power Pivot của Excel theo **đối tượng được tính**, **ngữ cảnh DAX**, **thời điểm đánh giá** và **cách sử dụng trên PivotTable**.
2. Tạo cột tính toán cho doanh thu hoặc lợi nhuận **ở cấp dòng**; tạo **explicit measure** để tính tổng, tỷ lệ, số đơn duy nhất và các KPI theo bộ lọc.
3. Hiểu khác biệt giữa **row context** và **filter context**, lý do measure thay đổi khi chọn tháng/cửa hàng và lý do không nên cộng hoặc lấy trung bình các tỷ lệ từng dòng.
4. Dùng một measure trên **nhiều PivotTable, PivotChart và các cách cắt dữ liệu**, tránh lặp lại công thức riêng cho từng bảng.
5. Kiểm tra quan hệ mô hình, mức hạt, tổng cộng, tình huống lọc và thời điểm refresh trước khi đưa KPI vào quy trình **BUSINESS_INTELLIGENCE**.

## 1. Vấn đề thường gặp: cùng một công thức nhưng hai ý nghĩa khác nhau

Giả sử nhóm kinh doanh có dữ liệu ở mức **một dòng sản phẩm của đơn hàng**. Người phân tích cần tính tiền mỗi dòng, rồi xem **doanh thu thuần và biên lợi nhuận gộp** theo tháng, cửa hàng hoặc nhóm sản phẩm trên PivotTable.

Hai nhu cầu nhìn giống nhau nhưng không đồng nhất:

- “**Dòng giao dịch L01** có doanh thu thuần bao nhiêu?” → tính từ số lượng, đơn giá và chiết khấu **ngay trên dòng L01**.
- “**Tháng 11 tại cửa hàng A** có tổng doanh thu thuần bao nhiêu?” → cộng **những dòng thuộc tháng 11 và cửa hàng A**; đổi slicer thì tập dòng được cộng cũng đổi.

Trong Excel thông thường, người dùng có thể thêm cột công thức ở worksheet rồi kéo vào PivotTable. Với **Power Pivot**, ta có hai công cụ DAX chuyên biệt:

| Tiêu chí | Cột tính toán trong mô hình | Measure |
|---|---|---|
| Đơn vị đánh giá | **Từng dòng** của bảng chứa cột, có row context | **Một ngữ cảnh lọc** khi báo cáo truy vấn measure |
| Kết quả lưu trữ | Một giá trị cho **mỗi dòng**, thường được lưu trong Data Model | Không tạo cột giá trị cho mọi dòng; kết quả được tính theo truy vấn/ngữ cảnh |
| Thời điểm thay đổi kết quả | Khi dữ liệu hoặc mô hình được xử lý/tính lại; chọn slicer không viết lại giá trị dòng | Được đánh giá lại khi hàng/cột PivotTable, slicer hay bộ lọc thay đổi |
| Ví dụ | Doanh thu thuần của dòng = số lượng × (giá − giảm giá/chiếc) | Tổng doanh thu thuần = SUM doanh thu các dòng đang được lọc |
| Sử dụng trong PivotTable | Là trường dữ liệu; có thể dùng trong **Rows, Columns, Filters, Values** tùy kiểu | Thường dùng trong **Values** để trả về KPI |
| Dùng lại | Dùng lại dữ liệu cột ở nhiều phân tích, nhưng mỗi cách tổng hợp cần được xác định | Cùng **một định nghĩa measure** dùng lại ở nhiều PivotTable/PivotChart cùng Data Model |
| Tác động bộ nhớ | Cột bổ sung cần lưu giá trị cho các dòng, có thể tăng kích thước mô hình | Không lưu một cột giá trị dòng tương ứng; vẫn có chi phí tính truy vấn |

**Điểm quan trọng:** một cột tính toán có giá trị dòng **không đổi vì slicer** nhưng **SUM của cột ấy trong PivotTable vẫn thay đổi vì slicer lọc những dòng được cộng**. Đừng diễn giải sai thành “cột tính toán không chịu ảnh hưởng của bộ lọc”. Bộ lọc tác động lên **phép tổng hợp**, không tính lại **giá trị của từng dòng đã lưu**.

Trong hệ thống BI, chuẩn hóa measure ở lớp mô hình giúp các báo cáo Excel và dashboard **Power BI, Tableau hoặc Looker** có định nghĩa kinh doanh nhất quán về doanh thu, biên lợi nhuận và số đơn. Tuy nhiên, cú pháp/cơ chế của mỗi công cụ không giống nhau; các ví dụ DAX dưới đây dành cho **Power Pivot trong Excel** và môi trường tương thích.

## 2. Xác định mức hạt trước khi tạo công thức

Một mô hình hình sao đơn giản:

~~~mermaid
flowchart TB
    DATE["DimDate: một dòng/ngày"] -->|"1 → nhiều"| SALES["FactSales: một dòng sản phẩm trong đơn"]
    STORE["DimStore: một dòng/cửa hàng"] -->|"1 → nhiều"| SALES
    PROD["DimProduct: một dòng/sản phẩm"] -->|"1 → nhiều"| SALES
~~~

| Bảng | Mức hạt | Khóa phải kiểm tra | Vai trò |
|---|---|---|---|
| `DimDate` | Một ngày | `DateKey` duy nhất | Cho lọc và nhóm theo tháng/năm |
| `DimStore` | Một cửa hàng | `StoreKey` duy nhất | Cho lọc và nhóm theo cửa hàng |
| `DimProduct` | Một sản phẩm | `ProductKey` duy nhất | Cho lọc và nhóm theo sản phẩm/nhóm hàng |
| `FactSales` | Một **dòng hàng của đơn** | `LineID` duy nhất; `OrderID` có thể lặp | Chứa lượng, giá, giảm giá, giá vốn và khóa tham chiếu |

**Lưu ý về mức hạt:** một đơn có thể có hai sản phẩm và do đó có hai dòng `FactSales`. `COUNTROWS(FactSales)` đếm **số dòng hàng**, không phải **số đơn duy nhất**. Muốn đếm đơn, dùng khóa `OrderID` và measure đếm distinct.

Các quan hệ dự kiến: `DimDate[DateKey]` → `FactSales[DateKey]`, `DimStore[StoreKey]` → `FactSales[StoreKey]` và `DimProduct[ProductKey]` → `FactSales[ProductKey]`, theo chiều lọc dimension sang fact. Cột phía “một” cần **duy nhất** trong phạm vi mô hình; mã không có trong dimension cần được phát hiện, không tự gán nhãn tùy tiện.

Nếu bảng dimension có khóa trùng hoặc quan hệ không được thiết lập, PivotTable có thể hiện **cùng tổng doanh thu cho mọi cửa hàng** hoặc bỏ sót dòng không ánh xạ. Không thể chữa lỗi quan hệ chỉ bằng cách chuyển công thức sang measure.

## 3. Dữ liệu tình huống xuyên suốt

Giả sử doanh nghiệp có hai cửa hàng **A, B** và ba sản phẩm **P1, P2, P3** trong tháng 11 và tháng 12 năm **2026**. Tất cả dữ liệu dưới đây là **giả định để học**, không phản ánh giao dịch thật.

Quy tắc:

- Mỗi `LineID` là một dòng hàng đã hoàn tất; `OrderID` lặp khi một đơn có nhiều dòng.
- `UnitPriceVND`, `DiscountPerUnitVND` và `UnitCostVND` đều tính theo **VND/chiếc**. `Qty` là **chiếc** và dương ở ví dụ.
- `DiscountPerUnitVND` là mức giảm cho **mỗi chiếc**, không phải giảm giá của cả đơn.
- Doanh thu thuần một dòng = `Qty × (UnitPriceVND − DiscountPerUnitVND)`; giá vốn dòng = `Qty × UnitCostVND`.
- Chưa có thuế, phí, hoàn trả hoặc dữ liệu đến muộn; giá vốn trong ví dụ được coi là phù hợp với số lượng bán.
- Cả ba dimension được nạp đầy đủ và có quan hệ hợp lệ với fact; không có `OrderID` hoặc `LineID` trống.

### 3.1. Dimension cho bộ lọc

| Bảng | Khóa | Thuộc tính |
|---|---|---|
| `DimStore` | A | Cửa hàng A |
| `DimStore` | B | Cửa hàng B |
| `DimProduct` | P1 | Nhóm **Phụ kiện** |
| `DimProduct` | P2 | Nhóm **Phụ kiện** |
| `DimProduct` | P3 | Nhóm **Thiết bị** |
| `DimDate` | D01 | 05/11/2026; tháng `2026-11` |
| `DimDate` | D02 | 18/11/2026; tháng `2026-11` |
| `DimDate` | D03 | 03/12/2026; tháng `2026-12` |
| `DimDate` | D04 | 12/12/2026; tháng `2026-12` |

### 3.2. FactSales nguyên liệu

Các giá trị tiền trong bảng tính bằng **nghìn VND** để dễ nhìn; khi tạo Data Model thực tế, các cột tiền lưu **số VND**, ví dụ 100 nghìn VND được lưu là số `100000`.

| LineID | OrderID | DateKey | StoreKey | ProductKey | Qty | Giá/chiếc (nghìn) | Giảm/chiếc (nghìn) | Giá vốn/chiếc (nghìn) |
|---|---|---|---|---|---:|---:|---:|---:|
| L01 | O101 | D01 | A | P1 | 2 | 100 | 10 | 60 |
| L02 | O101 | D01 | A | P2 | 1 | 200 | 0 | 120 |
| L03 | O102 | D02 | A | P1 | 3 | 100 | 0 | 60 |
| L04 | O103 | D02 | B | P3 | 1 | 500 | 50 | 350 |
| L05 | O104 | D03 | A | P3 | 2 | 500 | 0 | 350 |
| L06 | O105 | D03 | B | P2 | 2 | 200 | 20 | 120 |
| L07 | O105 | D03 | B | P1 | 1 | 100 | 0 | 60 |
| L08 | O106 | D04 | B | P3 | 1 | 500 | 0 | 350 |

Trong mô hình, `OrderID` **O101** xuất hiện trên L01 và L02; `O105` xuất hiện trên L06 và L07. Có **8 dòng hàng** nhưng chỉ **6 đơn duy nhất**: O101, O102, O103, O104, O105, O106.

## 4. Tạo cột tính toán trong Power Pivot

### 4.1. Cột tính toán hoạt động theo row context

**Row context** là “dòng hiện tại” mà biểu thức DAX đang xử lý. Trong calculated column của `FactSales`, tham chiếu `[Qty]` nghĩa là số lượng trên **chính dòng đang được tính**, không phải tổng lượng sau lọc.

Trong cửa sổ **Power Pivot → Manage → Data View**, mở bảng `FactSales`, chọn cột trống **Add Column** và nhập:

~~~dax
=[Qty] * ([UnitPriceVND] - [DiscountPerUnitVND])
~~~

Đổi tên cột thành **`NetRevenueVND`**. DAX ở đây đang đánh giá từng dòng của bảng `FactSales`. Ví dụ L01:

~~~text
L01: 2 × (100.000 - 10.000) = 180.000 VND
L02: 1 × (200.000 - 0)      = 200.000 VND
L06: 2 × (200.000 - 20.000) = 360.000 VND
~~~

Tạo thêm cột **`LineCostVND`**:

~~~dax
=[Qty] * [UnitCostVND]
~~~

Và cột **`LineGrossProfitVND`**:

~~~dax
=[NetRevenueVND] - [LineCostVND]
~~~

### 4.2. Đọc và đối soát kết quả ở cấp dòng

| LineID | Doanh thu gộp (nghìn VND) | Giảm giá (nghìn VND) | `NetRevenueVND` (nghìn VND) | `LineCostVND` (nghìn VND) | `LineGrossProfitVND` (nghìn VND) |
|---|---:|---:|---:|---:|---:|
| L01 | 200 | 20 | **180** | 120 | **60** |
| L02 | 200 | 0 | **200** | 120 | **80** |
| L03 | 300 | 0 | **300** | 180 | **120** |
| L04 | 500 | 50 | **450** | 350 | **100** |
| L05 | 1.000 | 0 | **1.000** | 700 | **300** |
| L06 | 400 | 40 | **360** | 240 | **120** |
| L07 | 100 | 0 | **100** | 60 | **40** |
| L08 | 500 | 0 | **500** | 350 | **150** |
| **Tổng** | **3.200** | **110** | **3.090** | **2.120** | **970** |

Kiểm tra đồng nhất thức:

~~~text
Tổng tiền trước giảm giá = 3.200.000 VND
Tổng giảm giá            =   110.000 VND
Doanh thu thuần          = 3.090.000 VND
Giá vốn                 = 2.120.000 VND
Lợi nhuận gộp           =   970.000 VND

3.200.000 - 110.000 = 3.090.000
3.090.000 - 2.120.000 = 970.000
~~~

**Một dòng sai sẽ ảnh hưởng tổng:** nếu L06 dùng nhầm `DiscountPerUnitVND` làm giảm giá cho **toàn dòng** thay vì mỗi chiếc, doanh thu L06 có thể bị tính thành 380.000 VND thay vì 360.000 VND. Công thức DAX không thể tự hiểu chính sách giảm giá; phải xác nhận mức hạt và ý nghĩa trường nguồn.

### 4.3. Cột tính toán có thể dùng làm nhãn phân loại

Ví dụ tạo cờ nhận diện dòng có chiết khấu:

~~~dax
=IF([DiscountPerUnitVND] > 0, "Có giảm giá", "Không giảm giá")
~~~

Cột này có **một nhãn cho từng dòng hàng**; có thể đặt vào **Rows** hoặc **Filters** của PivotTable. Trên dữ liệu mẫu, L01, L04 và L06 thuộc nhóm có giảm giá; năm dòng còn lại không giảm. Nhưng nếu nghiệp vụ hỏi **“đơn hàng nào có ít nhất một dòng giảm giá?”**, phải xét ở **cấp đơn**, không đếm ba dòng như ba đơn một cách máy móc.

Khi cần **nhóm sản phẩm**, hãy ưu tiên kéo trực tiếp `DimProduct[Category]` vào Rows: đó là thuộc tính được quản lý ở dimension. Nếu có quan hệ nhiều-về-một hợp lệ từ fact sang dimension, calculated column cũng có thể đọc thuộc tính qua:

~~~dax
=RELATED(DimProduct[Category])
~~~

Tuy nhiên, việc sao chép nhóm sản phẩm xuống từng dòng fact chỉ để dùng Pivot có thể **dư thừa** và tốn bộ nhớ. Cần cân nhắc dùng dimension, đặc biệt khi nhãn nhóm đổi theo thời gian hoặc quản lý dữ liệu chủ có phiên bản.

### 4.4. Cột tính toán không phải công thức PivotTable theo từng ô

Sau khi mô hình được xử lý hoặc refresh, mỗi dòng `FactSales` có một giá trị `NetRevenueVND`. Khi người dùng lọc **tháng 11**, L05–L08 không còn trong **tập dòng đem cộng**, nhưng giá trị 1.000.000 VND của L05 **không bị tính lại** thành một con số mới chỉ vì slicer thay đổi.

Nếu người dùng thay đổi đơn giá trong **nguồn dữ liệu**, giá trị cột có thể cập nhật sau khi dữ liệu được nạp/tính lại theo cơ chế Data Model. Thay đổi slicer **không sửa dữ liệu nguồn và không ghi lại cột tính toán**.

## 5. Measure: một công thức KPI được đánh giá lại theo filter context

### 5.1. Filter context là gì?

**Filter context** là tập điều kiện áp dụng khi một biểu thức DAX được đánh giá. Ví dụ:

- Hàng PivotTable `DimStore[StoreName]="A"` lọc về những dòng fact có `StoreKey=A`.
- Cột PivotTable tháng `2026-11` tiếp tục giới hạn về tháng 11.
- Slicer nhóm `Phụ kiện` giữ những dòng có P1 hoặc P2 theo quan hệ `DimProduct`.

Nếu measure là **tổng doanh thu thuần**, mỗi ô trên PivotTable có thể tính ra con số khác nhau dù cùng một công thức DAX.

### 5.2. Tạo explicit measure

Trong Power Pivot, có thể sử dụng **Calculation Area** hoặc thao tác **New Measure** trong Excel/Power Pivot tùy phiên bản. Đặt tên rõ **`NetRevenue`**, gắn với bảng `FactSales` và viết:

~~~dax
NetRevenue := SUM(FactSales[NetRevenueVND])
~~~

Đoạn trên là **ký pháp DAX minh họa tên measure và biểu thức**. Khi giao diện có trường riêng **Measure name**, chỉ nhập `NetRevenue` vào trường tên, còn ô **Formula** thường nhập:

~~~dax
=SUM(FactSales[NetRevenueVND])
~~~

Không nhập cả phần `NetRevenue :=` vào một ô giao diện vốn chỉ nhận công thức bắt đầu bằng dấu `=`. Tên menu có thể thay đổi theo phiên bản Excel và cách người dùng mở Power Pivot.

Tạo các measure bổ sung:

~~~dax
Cost := SUM(FactSales[LineCostVND])

GrossProfit := [NetRevenue] - [Cost]

GrossMarginPct := DIVIDE([GrossProfit], [NetRevenue])

SalesLines := COUNTROWS(FactSales)

OrderCount := DISTINCTCOUNT(FactSales[OrderID])

RevenuePerOrder := DIVIDE([NetRevenue], [OrderCount])
~~~

- `SUM` cộng những dòng **đang nằm trong filter context**.
- `DIVIDE(numerator,denominator)` trả **BLANK** khi mẫu số bằng 0 hoặc BLANK (nếu không chỉ định kết quả thay thế), giúp tránh lỗi chia cho 0. BLANK nên được giải thích riêng trên dashboard, không tự gắn 0%.
- `DISTINCTCOUNT(OrderID)` đếm mã đơn khác nhau trong ngữ cảnh. Bộ dữ liệu này **không có OrderID trống**; với dữ liệu thật, cần quy định cách xử lý BLANK và khóa đơn không hợp lệ.
- `RevenuePerOrder` dùng **doanh thu thuần / số đơn duy nhất**, không lấy trung bình tiền ở cấp dòng rồi gọi là doanh thu trung bình mỗi đơn.

Nên định dạng `NetRevenue`, `Cost` và `GrossProfit` theo **VND**, còn `GrossMarginPct` theo **Percentage**, hai chữ số thập phân, trong phần định nghĩa measure hoặc Value Field Settings tùy môi trường.

### 5.3. Measure tái sử dụng qua nhiều PivotTable

Giả sử cả hai PivotTable đều tạo từ **cùng Data Model**:

- **PivotTable 1:** Rows = `DimStore[StoreName]`; Values = `NetRevenue`, `GrossProfit`, `GrossMarginPct`.
- **PivotTable 2:** Rows = `DimProduct[Category]`; Columns = `DimDate[MonthKey]`; Values = `NetRevenue`, `OrderCount`.

Chỉ cần **định nghĩa measure một lần** trong mô hình. Khi đổi bảng, cột hoặc slicer, measure tự sử dụng ngữ cảnh lọc của PivotTable hiện tại. Không phải sao chép công thức Excel bên ngoài cho từng Pivot rồi cố giữ nhất quán.

Việc chia sẻ cùng measure **không bảo đảm hai Pivot có cùng số** nếu bộ lọc hoặc quan hệ của chúng khác nhau. Muốn so chúng, phải đối chiếu **kỳ, cửa hàng, nhóm sản phẩm, phiên bản dữ liệu và tương tác slicer**.

## 6. Ví dụ: cùng measure cho các kết quả khác nhau

### 6.1. Phân tích theo cửa hàng

Đặt `DimStore[StoreName]` vào Rows; `NetRevenue`, `GrossProfit`, `GrossMarginPct`, `SalesLines`, `OrderCount` vào Values:

| Cửa hàng | Doanh thu thuần (nghìn VND) | Lợi nhuận gộp (nghìn VND) | Biên gộp | Dòng hàng | Đơn duy nhất |
|---|---:|---:|---:|---:|---:|
| **A** | **1.680** | **560** | **33,33%** | 4 | 3 |
| **B** | **1.410** | **410** | **29,08%** | 4 | 3 |
| **Grand Total** | **3.090** | **970** | **31,39%** | **8** | **6** |

Đối soát:

~~~text
A = L01 180 + L02 200 + L03 300 + L05 1.000 = 1.680 nghìn VND
B = L04 450 + L06 360 + L07 100 + L08 500  = 1.410 nghìn VND
Tổng doanh thu = 1.680 + 1.410 = 3.090 nghìn VND

Lợi nhuận gộp A = 60 + 80 + 120 + 300 = 560 nghìn VND
Lợi nhuận gộp B = 100 + 120 + 40 + 150 = 410 nghìn VND
Tổng lợi nhuận gộp = 560 + 410 = 970 nghìn VND

Biên gộp tổng = 970 / 3.090 × 100% ≈ 31,39%
~~~

Điều này thể hiện rõ **measure giống nhau, filter context khác nhau**. Với hàng A, SUM chỉ cộng các dòng của A; hàng B cộng dòng B; Grand Total tính lại trên **toàn bộ tập**.

### 6.2. Phân tích đồng thời theo tháng và cửa hàng

Đặt `DimDate[MonthKey]` vào Columns, `DimStore[StoreName]` vào Rows, measure `NetRevenue` vào Values:

| Cửa hàng | 2026-11 (nghìn VND) | 2026-12 (nghìn VND) | Tổng (nghìn VND) |
|---|---:|---:|---:|
| **A** | **680** | **1.000** | **1.680** |
| **B** | **450** | **960** | **1.410** |
| **Grand Total** | **1.130** | **1.960** | **3.090** |

Ví dụ **ô A, tháng 11**: measure `NetRevenue` cộng L01, L02, L03: `180 + 200 + 300 = 680` (nghìn VND). Nếu chọn slicer **tháng 12**, bảng A/B chỉ còn 1.000/960; DAX measure không cần đổi.

Một bảng chéo khác dùng `GrossProfit`:

| Cửa hàng | 2026-11 (nghìn VND) | 2026-12 (nghìn VND) | Tổng (nghìn VND) |
|---|---:|---:|---:|
| **A** | **260** | **300** | **560** |
| **B** | **100** | **310** | **410** |
| **Grand Total** | **360** | **610** | **970** |

Từ hai bảng, **biên gộp tháng 11** = `360/1.130 ≈ 31,86%`; **tháng 12** = `610/1.960 ≈ 31,12%`. Measure `GrossMarginPct` thực hiện lại tỷ lệ ở cấp tháng thay vì lấy bình quân tỷ lệ các cửa hàng.

### 6.3. Phân tích theo nhóm sản phẩm

Với quan hệ `DimProduct` đúng:

| Nhóm | Doanh thu thuần (nghìn VND) | Lợi nhuận gộp (nghìn VND) | Biên gộp |
|---|---:|---:|---:|
| **Phụ kiện** (P1, P2) | **1.140** | **420** | **36,84%** |
| **Thiết bị** (P3) | **1.950** | **550** | **28,21%** |
| **Grand Total** | **3.090** | **970** | **31,39%** |

Tổng doanh thu và lợi nhuận gộp theo nhóm khớp bảng theo cửa hàng vì **cùng nguồn và cùng phạm vi**. Đây cũng là phép thử hữu ích để phát hiện **dimension lọc sai hoặc thiếu khóa tham chiếu**.

## 7. Vì sao tỷ lệ là measure, không phải “tổng cột tỷ lệ”?

Giả sử thêm cột tính toán **`LineMarginPct`**:

~~~dax
=DIVIDE([LineGrossProfitVND], [NetRevenueVND])
~~~

Mỗi dòng có tỷ lệ hợp lệ, ví dụ L01 = `60/180 = 33,33%`, L02 = `80/200 = 40%`. Cột này có thể hữu ích để **phát hiện giao dịch có biên bất thường ở cấp dòng**.

Nhưng **không** nên kéo `LineMarginPct` vào Values rồi dùng **Sum** để gọi là “biên gộp công ty”. Tổng các phần trăm dòng không có ý nghĩa kinh doanh trong trường hợp này. Dùng **Average** cũng không nhất thiết đúng vì các dòng có doanh thu khác nhau:

~~~text
Biên từng dòng (%), xấp xỉ:
L01 33,33; L02 40,00; L03 40,00; L04 22,22;
L05 30,00; L06 33,33; L07 40,00; L08 30,00.

AVERAGE tỷ lệ 8 dòng ≈ 33,61%
Biên gộp đúng toàn công ty = 970 / 3.090 ≈ 31,39%
~~~

Ngay cả khi lấy **AVERAGE hai tỷ lệ của cửa hàng**: `(33,33% + 29,08%)/2 ≈ 31,21%` cũng khác 31,39% do doanh thu hai cửa hàng không bằng nhau.

**Đúng:** measure `GrossMarginPct := DIVIDE([GrossProfit], [NetRevenue])`. Ở mỗi ô Pivot, DAX lấy **tổng lợi nhuận gộp** và **tổng doanh thu thuần của cùng ngữ cảnh**, rồi chia. Grand Total tự đánh giá lại biểu thức trên toàn bộ phạm vi, không mặc nhiên cộng/average những tỷ lệ đang nhìn thấy.

Áp dụng tương tự cho tỷ lệ hoàn đơn, biên lợi nhuận, tỷ lệ đạt SLA và tỷ lệ chuyển đổi: cần tính **tử số và mẫu số theo cùng ngữ cảnh**, có quy định rõ cách xử lý mẫu số 0 và dữ liệu thiếu.

## 8. Không phải phép tính theo dòng nào cũng cần cột tính toán

Một cách khác để tính doanh thu thuần mà **không tạo `NetRevenueVND` làm cột lưu** là dùng iterator `SUMX` trong measure:

~~~dax
NetRevenueDirect :=
SUMX(
    FactSales,
    FactSales[Qty] *
      (FactSales[UnitPriceVND] - FactSales[DiscountPerUnitVND])
)
~~~

`SUMX` duyệt các dòng `FactSales` thuộc ngữ cảnh hiện tại, tạo **row context trong quá trình lặp**, tính tiền cho mỗi dòng rồi cộng. Trong dữ liệu mẫu, measure `NetRevenueDirect` phải bằng `NetRevenue` ở mọi phạm vi:

| Phạm vi | `NetRevenue` dùng cột | `NetRevenueDirect` dùng SUMX |
|---|---:|---:|
| Toàn công ty | 3.090.000 | **3.090.000** |
| Cửa hàng A | 1.680.000 | **1.680.000** |
| Tháng 11 | 1.130.000 | **1.130.000** |
| Tháng 12, cửa hàng B | 960.000 | **960.000** |

**Quy tắc chọn giải pháp:**

- Chọn **cột tính toán** khi cần giữ hoặc sử dụng **giá trị ở cấp dòng** như một thuộc tính có thể kiểm tra, lọc, phân nhóm hoặc khi mô hình cần cột đó ở nhiều nơi.
- Chọn **measure với SUMX** khi chỉ cần **tổng động** của biểu thức theo dòng, không cần lưu riêng cột kết quả.
- Cân nhắc xử lý phép tính **ở Power Query hoặc kho dữ liệu** nếu nhiều công cụ và quy trình đều cần cùng trường chuẩn hóa, hoặc cần kiểm toán nghiệp vụ ngoài Excel.
- Không khẳng định “cột luôn nhanh hơn measure” hay “SUMX luôn nhanh hơn SUM”: hiệu năng còn tùy dữ liệu, bộ nhớ, mô hình, nén, công thức và workload thực. Đo hiệu năng khi có vấn đề.

### 8.1. Một lỗi tính tổng thường gặp

Không viết:

~~~dax
WrongGrossRevenue :=
SUM(FactSales[Qty]) * SUM(FactSales[UnitPriceVND])
~~~

Vì phép nhân **tổng số chiếc** với **tổng đơn giá trên các dòng** không bằng tổng `Qty × UnitPrice`. Trong ví dụ, tổng lượng = **13 chiếc**, tổng các đơn giá dòng = **2.200.000 VND/chiếc nếu cộng cơ học**, tích ra **28.600.000** nhưng tổng doanh thu trước giảm giá đúng là **3.200.000 VND**. Kết quả sai vì đã phá vỡ quan hệ **từng dòng** giữa số lượng và đơn giá.

Phép tổng đúng:

~~~dax
GrossRevenue :=
SUMX(
    FactSales,
    FactSales[Qty] * FactSales[UnitPriceVND]
)
~~~

Đây là ví dụ tại sao **row context trong iterator** và **filter context của measure** cần được hiểu cùng nhau.

### 8.2. Cẩn thận dùng measure bên trong cột tính toán

Một calculated column không nên được dùng để lưu **“Tổng doanh thu cửa hàng hiện tại”** bằng cách gọi một measure tổng, rồi cộng lại cột đó trên PivotTable. Khi measure được gọi trong row context, DAX có những quy tắc **chuyển ngữ cảnh (context transition)** và có thể tạo kết quả khác với dự đoán; giá trị tổng/nhóm còn có thể bị **lặp trên nhiều dòng**, khiến SUM tăng giả tạo.

Nếu cần tổng doanh thu theo cửa hàng, cách đúng cho báo cáo là:

1. Tạo quan hệ `DimStore` → `FactSales`.
2. Dùng **measure `NetRevenue`** trong Values.
3. Dùng `DimStore[StoreName]` trong Rows.

Không tạo một cột “StoreRevenue” gắn lặp giá trị doanh thu cửa hàng lên mọi dòng chỉ để Pivot dễ dùng. Điều này gây dư thừa dữ liệu và nguy cơ đếm nhiều lần.

## 9. Explicit measure và implicit aggregation trong PivotTable

### 9.1. Hai cách tạo số tổng

Nếu kéo cột số `FactSales[NetRevenueVND]` trực tiếp vào **Values**, Excel có thể tạo cách tổng hợp ngầm như **Sum of NetRevenueVND**, tùy kiểu nguồn và cấu hình. Đây là **implicit aggregation** của trường dữ liệu (cách tổng hợp gắn với thao tác báo cáo).

Nếu bạn tạo **measure `NetRevenue`** trong Data Model và kéo nó vào Values, đây là **explicit measure** có công thức DAX và tên nghiệp vụ rõ, dùng lại ở các PivotTable cùng mô hình.

| Vấn đề | Cột số kéo trực tiếp vào Values | Explicit measure |
|---|---|---|
| Quy tắc tổng hợp | Thường được chọn trong **Value Field Settings** như Sum/Count/Average | Được xác định bởi **biểu thức DAX** |
| Tái sử dụng logic | Người làm từng Pivot có thể chọn phép tổng hợp khác | Dùng lại cùng định nghĩa `NetRevenue` hoặc `GrossMarginPct` |
| Công thức tỷ lệ, distinct, time intelligence | Khó bảo đảm bằng một phép tổng hợp đơn giản | Có thể biểu diễn và kết hợp nhiều measure |
| Khả năng kiểm toán | Cần xem cấu hình từng Pivot | Có một công thức đặt tên trong model; vẫn cần kiểm tra từng Pivot có lọc giống nhau |
| Khi nào phù hợp | Khám phá dữ liệu hoặc phép tổng hợp đơn giản đã kiểm tra | **KPI BI dùng chung và cần quản trị** |

**Không đồng nhất hai khái niệm:** cột tính toán **vẫn có thể** được SUM trong PivotTable; nhưng “Sum of cột tính toán” **không tự trở thành explicit measure** chỉ vì ra kết quả đúng ở một Pivot.

### 9.2. Đặt tên và quản lý measure

Nên thống nhất:

- `NetRevenue` — doanh thu thuần đã chốt theo quy tắc nguồn.
- `Cost` — giá vốn cùng tập giao dịch.
- `GrossProfit` — lợi nhuận gộp = doanh thu thuần − giá vốn.
- `GrossMarginPct` — tỷ lệ lợi nhuận gộp / doanh thu thuần.
- `OrderCount` — số đơn duy nhất theo `OrderID`.

Thêm phần mô tả vào tài liệu KPI: định nghĩa nguồn, phạm vi trạng thái, đơn vị, kỳ, xử lý giảm giá/hoàn và mẫu số. Đổi một công thức measure có thể ảnh hưởng **nhiều PivotTable**, nên cần kiểm tra tác động trước khi phát hành file cập nhật.

## 10. Thiết lập Power Pivot trong Excel theo trình tự

Quy trình khuyến nghị cho một workbook mới:

### Bước 1 — Chuẩn bị nguồn

Nhập bảng sự kiện và các bảng dimension ở dạng **Excel Table** hoặc dùng Power Query. Kiểm tra:

- `Qty` là số; giá/chiết khấu/giá vốn đều là **Number** và cùng đơn vị VND.
- `DateKey`, `StoreKey`, `ProductKey` đúng kiểu, không mất số 0 đầu của mã.
- `LineID` duy nhất trong fact; khóa phía dimension duy nhất; `OrderID` lặp là hợp lệ ở mức dòng hàng.
- Không tự biến ô trống, mã `N/A` hoặc tiền văn bản thành 0 để “tránh lỗi”.

### Bước 2 — Nạp vào Data Model

Sử dụng **Power Pivot → Add to Data Model** hoặc một luồng **Get & Transform/Power Query → Load To → Add this data to the Data Model**, tùy phiên bản Excel. Kiểm tra thực sự có **bốn bảng** trong cùng một mô hình, không chỉ bốn worksheet rời.

### Bước 3 — Tạo quan hệ

Trong **Diagram View** hoặc **Relationships**, liên kết dimension vào fact trên các khóa tương ứng. Kiểm tra hướng ngữ nghĩa bộ lọc từ dimension đến fact. Thử lọc cửa hàng A và tháng 11; nếu tất cả cửa hàng đều ra cùng số tổng, nghi ngờ quan hệ hoặc trường Rows đang đặt sai bảng.

### Bước 4 — Tạo cột tính toán ở cấp dòng

Trong **Power Pivot Manage → Data View**, chọn `FactSales`, nhập công thức vào cột mới, đổi tên rõ, kiểm tra L01, L04 và L06 theo dữ liệu chuẩn. Nếu có đủ nhu cầu, tạo `NetRevenueVND`, `LineCostVND`, `LineGrossProfitVND`. Nếu chỉ cần tổng, có thể chọn measure `SUMX` ở mục 8.

### Bước 5 — Tạo explicit measures

Trong **Calculation Area** hoặc **New Measure**, tạo `NetRevenue`, `Cost`, `GrossProfit`, `GrossMarginPct`, `OrderCount`. Chọn định dạng VND, % hoặc số nguyên đúng chỉ số; khi kiểm tra code DAX, phân biệt phần **tên** và phần **formula** trong hộp thoại.

### Bước 6 — Tạo PivotTable và PivotChart

Tạo Pivot từ **This Workbook's Data Model/Power Pivot** (tên tùy phiên bản). Dùng:

- **Rows:** `DimStore[StoreName]`.
- **Columns:** `DimDate[MonthKey]`.
- **Values:** các **measure** được đặt tên, chẳng hạn `NetRevenue`, `GrossProfit`, `GrossMarginPct`.
- **Filters/Slicer:** trường dimension, tránh dùng một cột fact không cần thiết nếu muốn các báo cáo lọc theo cùng phân cấp.

Tạo PivotChart từ PivotTable để so doanh thu theo tháng/cửa hàng. Chú giải và trục phải thể hiện **VND**, không nhầm tổng tiền với tỷ lệ hoặc số dòng.

### Bước 7 — Refresh và kiểm tra

Khi có dữ liệu mới: **Refresh All**, xác nhận Power Query/Data Model/PivotTable đã nhận nguồn và ngày mới; kiểm tra số dòng, công thức, measure và các bộ lọc. Giữ riêng **ngày dữ liệu chốt**, **lần nạp dữ liệu** và **lần làm mới thành công**. Không coi giờ mở workbook là ngày chốt số liệu.

**Lưu ý triển khai:** một số phiên bản/giấy phép Excel khác nhau về khả năng Power Pivot, giao diện Calculation Area và thao tác tạo measure. Hãy dùng tên menu tương ứng trên phiên bản đang có; ngữ nghĩa DAX và phép kiểm tra dữ liệu mới là điều cần giữ nhất quán.

## 11. Bộ kiểm tra nghiệm thu BI

| Kiểm tra | Kỳ vọng trên dữ liệu giả định |
|---|---|
| `LineID` trong `FactSales` | **8** giá trị duy nhất, không thiếu |
| `OrderID` | **6 đơn duy nhất**; O101 và O105 mỗi đơn có hai dòng |
| Quan hệ dimension–fact | Mọi khóa đã ánh xạ; dimension có khóa duy nhất |
| Cột `NetRevenueVND` ở L01 | **180.000 VND** |
| Cột `NetRevenueVND` ở L06 | **360.000 VND** |
| Doanh thu gộp toàn tập | **3.200.000 VND** |
| Giảm giá toàn tập | **110.000 VND** |
| Measure `NetRevenue` toàn tập | **3.090.000 VND** |
| Measure `Cost` toàn tập | **2.120.000 VND** |
| Measure `GrossProfit` toàn tập | **970.000 VND** |
| Measure `GrossMarginPct` toàn tập | **31,39%** (tính trên số chưa làm tròn) |
| Pivot theo cửa hàng | A **1.680.000**, B **1.410.000**, tổng **3.090.000 VND** |
| Pivot theo tháng | 11/2026 **1.130.000**, 12/2026 **1.960.000 VND** |
| Pivot theo sản phẩm | Phụ kiện **1.140.000**, Thiết bị **1.950.000 VND** |
| `SUMX` trực tiếp so với `SUM` trên cột | **Khớp ở mọi ngữ cảnh thử** |
| Tỷ lệ biên theo tháng/cửa hàng | Measure chia **tổng lợi nhuận / tổng doanh thu** trong cùng filter context |
| Refresh | Dữ liệu và báo cáo nhận phiên bản nguồn đúng, ghi mốc cập nhật |

### 11.1. Các lỗi phổ biến cần tránh

1. **Gọi cột tính toán là measure:** cột `LineGrossProfitVND` tạo từng giá trị dòng; `GrossProfit` là công thức tính KPI theo filter context.
2. **Lấy trung bình tỷ lệ dòng:** trung bình 33,61% từ tám dòng không bằng biên gộp tổng 31,39%.
3. **Cộng tổng số lượng với tổng đơn giá:** không bảo toàn quan hệ lượng–giá từng dòng; dùng công thức cột hoặc `SUMX`.
4. **Đếm dòng thay cho đơn:** `COUNTROWS=8`, `DISTINCTCOUNT(OrderID)=6` trong ví dụ.
5. **Lặp doanh thu cửa hàng vào mọi dòng fact:** cột sẽ nhân tổng nếu SUM; dùng measure với dimension Rows.
6. **Quên quan hệ mô hình:** dimension không lọc fact đúng, số bị lặp hoặc thiếu.
7. **Không kiểm tra dữ liệu số:** cột tiền dạng text hoặc đơn vị lệch khiến `SUM` sai hoặc lỗi.
8. **Gắn một cột nhóm vào fact không cần thiết:** vừa dư thừa vừa dễ lệch với danh mục có quản lý.
9. **Đổi slicer nhưng so số giữa hai Pivot khác phạm vi:** measure giống nhau không xóa được khác biệt về bộ lọc.
10. **Sửa measure mà không kiểm thử hồi quy:** nhiều Pivot dùng chung một định nghĩa sẽ thay đổi đồng thời.
11. **Đánh đồng BLANK với 0%:** không có doanh thu để chia khác với biên gộp thực bằng 0%.
12. **Nhầm calculated column của Data Model với công thức worksheet:** cách tính lại, cách lưu trữ, quan hệ và tái sử dụng không giống nhau.

## 12. Bài thực hành độc lập: chọn đúng cột hay measure

Xét một bộ dữ liệu **giả định khác**, không cộng với dữ liệu ở mục 3. Một dòng fact là **một dòng hàng của đơn**; tiền tính bằng **nghìn VND** trong bảng nhưng khi nhập Power Pivot lưu số VND. Hai tháng 11/2026 và 12/2026 đã được xác minh; mỗi mã dòng duy nhất.

| LineID | OrderID | Tháng | Store | Product | Qty | Giá/chiếc (nghìn) | Giảm/chiếc (nghìn) | Vốn/chiếc (nghìn) |
|---|---|---|---|---|---:|---:|---:|---:|
| S01 | O201 | 11/2026 | A | X | 2 | 150 | 10 | 90 |
| S02 | O202 | 11/2026 | B | Y | 1 | 400 | 0 | 300 |
| S03 | O202 | 11/2026 | B | X | 1 | 150 | 0 | 90 |
| S04 | O203 | 12/2026 | A | Y | 1 | 400 | 50 | 300 |
| S05 | O204 | 12/2026 | B | X | 3 | 150 | 0 | 90 |
| S06 | O205 | 12/2026 | A | X | 1 | 150 | 0 | 90 |

**Đề bài:**

1. Viết DAX cho **một calculated column** tính doanh thu thuần cấp dòng và một cột giá vốn cấp dòng. Viết thêm **hai measure** tổng doanh thu và lợi nhuận gộp.
2. Tính thủ công doanh thu thuần và lợi nhuận gộp của từng dòng; từ đó tính tổng, biên gộp tổng và số đơn duy nhất.
3. Lập PivotTable theo **cửa hàng**: tính doanh thu, lợi nhuận gộp và biên gộp mỗi cửa hàng, rồi đối soát Grand Total.
4. Lập PivotTable theo **tháng**: tính doanh thu tháng 11 và tháng 12. Giải thích vì sao measure không phải viết lại hai công thức cho hai tháng.
5. Một người chọn **Average of LineMarginPct** trên Pivot. Giải thích vì sao có thể không đúng và nêu DAX measure thay thế.
6. Viết measure dùng `SUMX` tính trực tiếp doanh thu thuần từ các cột lượng, giá và chiết khấu. Nêu một tình huống nên dùng measure thay vì thêm cột lưu giá trị.
7. Nếu dim cửa hàng A/B không nối với fact nhưng vẫn dùng `DimStore[StoreName]` trong Rows, dấu hiệu nào cho thấy báo cáo sai? Bạn kiểm tra gì trước khi kết luận KPI?

### Gợi ý tự đối chiếu

**Công thức mẫu trong `FactSales`:**

~~~dax
-- Calculated column (nhập vào ô công thức cột mới):
=[Qty] * ([UnitPriceVND] - [DiscountPerUnitVND])

-- Cột giá vốn:
=[Qty] * [UnitCostVND]
~~~

**Explicit measures** (sau khi đặt tên cột là `NetRevenueVND` và `LineCostVND`):

~~~dax
NetRevenue := SUM(FactSales[NetRevenueVND])
Cost := SUM(FactSales[LineCostVND])
GrossProfit := [NetRevenue] - [Cost]
GrossMarginPct := DIVIDE([GrossProfit], [NetRevenue])
OrderCount := DISTINCTCOUNT(FactSales[OrderID])
~~~

**Tính tay từng dòng**, đơn vị nghìn VND:

| Dòng | NetRevenue | LineCost | GrossProfit |
|---|---:|---:|---:|
| S01 | 2 × (150−10) = **280** | 180 | **100** |
| S02 | 1 × 400 = **400** | 300 | **100** |
| S03 | 1 × 150 = **150** | 90 | **60** |
| S04 | 1 × (400−50) = **350** | 300 | **50** |
| S05 | 3 × 150 = **450** | 270 | **180** |
| S06 | 1 × 150 = **150** | 90 | **60** |
| **Tổng** | **1.780** | **1.230** | **550** |

Số **đơn duy nhất = 5** (O201, O202, O203, O204, O205), dù có **6 dòng**. Biên gộp toàn tập = `550/1.780 × 100% ≈ 30,90%`.

Theo cửa hàng:

| Store | NetRevenue (nghìn) | GrossProfit (nghìn) | GrossMarginPct |
|---|---:|---:|---:|
| **A** | 280 + 350 + 150 = **780** | 100 + 50 + 60 = **210** | **26,92%** |
| **B** | 400 + 150 + 450 = **1.000** | 100 + 60 + 180 = **340** | **34,00%** |
| **Tổng** | **1.780** | **550** | **30,90%** |

Theo tháng: **11/2026 = 280 + 400 + 150 = 830 nghìn VND**; **12/2026 = 350 + 450 + 150 = 950 nghìn VND**. Hai tháng cộng về **1.780 nghìn VND**.

Measure trực tiếp không cần cột trung gian:

~~~dax
NetRevenueDirect :=
SUMX(
    FactSales,
    FactSales[Qty] *
      (FactSales[UnitPriceVND] - FactSales[DiscountPerUnitVND])
)
~~~

`GrossMarginPct` phải chia **tổng lợi nhuận gộp theo ngữ cảnh** cho **tổng doanh thu theo ngữ cảnh**; không SUM/AVERAGE tỷ lệ các dòng để mặc định ra tỷ lệ tổng. Nếu quan hệ `DimStore` bị thiếu, cả A và B có thể cùng hiển thị **1.780 nghìn** hoặc kết quả không phản ánh đúng từng cửa hàng; phải kiểm tra quan hệ, khóa và trường Rows trước khi phát hành.

## Ghi nhớ

**Calculated column tạo giá trị theo từng dòng; measure tạo kết quả theo ngữ cảnh lọc và tái sử dụng được trên nhiều PivotTable cùng mô hình.** Có thể tính doanh thu mỗi dòng bằng cột `NetRevenueVND` rồi SUM qua explicit measure, hoặc dùng `SUMX` trực tiếp khi không cần lưu cột trung gian. Với các tỷ lệ như biên lợi nhuận gộp, measure phải chia **tổng tử số** cho **tổng mẫu số** trong cùng ngữ cảnh, không cộng hay trung bình những phần trăm đã tính trước. Khi chốt mức hạt, quan hệ, định nghĩa KPI, thời điểm refresh và bộ kiểm tra đối soát, Power Pivot trong Excel mới hỗ trợ báo cáo kinh doanh nhất quán, có thể truy vết và đủ tin cậy để ra quyết định.
