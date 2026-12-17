# Nhận diện ngữ cảnh hàng trong cột tính toán và hàm lặp

Trong **Business Intelligence (BI)**, một bảng fact thường có nhiều dòng cho cùng một đơn hàng: mỗi dòng có thể là một sản phẩm, một khoản phí hoặc một giao dịch chi tiết. Khi cần tính giá trị cho từng dòng rồi cộng lại, DAX phải biết đang xử lý dòng nào. Khi cần tính tổng theo khu vực hoặc tháng, DAX lại phải biết những bộ lọc nào đang áp dụng lên mô hình.

Hai khái niệm nền tảng để hiểu cách DAX tính toán là **ngữ cảnh hàng (row context)** và **ngữ cảnh bộ lọc (filter context)**. Row context cho biết dòng hiện tại khi công thức chạy qua từng dòng; filter context xác định tập dữ liệu được phép tham gia phép tính. Cột tính toán có row context tự nhiên. Các hàm lặp như `SUMX` và `AVERAGEX` tạo row context cho từng dòng của bảng được truyền vào. `CALCULATE` có thể chuyển row context thành filter context, một cơ chế gọi là **context transition**.

Bài học thuộc chương **Ngữ cảnh tính toán DAX** của module `BUSINESS_INTELLIGENCE`. Mục tiêu là nhận diện row context trong calculated column và iterator, phân biệt nó với filter context, rồi hiểu cách hai ngữ cảnh phối hợp trong mô hình BI.

Sau bài học, bạn có thể:

- Giải thích row context và filter context bằng ví dụ trên bảng fact.
- Nhận biết row context có sẵn trong calculated column.
- Dùng `RELATED` để lấy thuộc tính từ bảng dimension trong row context.
- Dùng `SUMX` và `AVERAGEX` để tính biểu thức theo từng dòng.
- Phân biệt `SUM` với `SUMX` và `AVERAGE` với `AVERAGEX`.
- Hiểu context transition khi dùng `CALCULATE` hoặc gọi measure bên trong row context.
- Chọn calculated column hay measure/iterator theo yêu cầu báo cáo.

## 1. Hai ngữ cảnh quan trọng trong DAX

### 1.1. Row context: dòng hiện tại

**Row context** là ngữ cảnh cho biết công thức đang đọc giá trị của dòng nào trong một bảng. Có thể hình dung như một con trỏ đang đứng ở một dòng cụ thể.

Row context xuất hiện tự nhiên trong:

- Công thức của **calculated column**: DAX tính biểu thức cho từng dòng của bảng.
- Các hàm lặp (iterator) như `SUMX`, `AVERAGEX`, `MINX`, `MAXX` và `FILTER`: hàm duyệt một bảng và đánh giá biểu thức trên từng dòng.

Ví dụ, trong một calculated column của `FactSales`:

```dax
Line Net Sales =
    FactSales[Quantity] *
    FactSales[UnitPrice] *
    (1 - FactSales[DiscountPct])
```

Khi tính dòng thứ nhất, DAX đọc `Quantity`, `UnitPrice` và `DiscountPct` của chính dòng thứ nhất. Sau đó chuyển sang dòng tiếp theo. Mỗi dòng có một row context riêng trong lúc biểu thức được đánh giá.

### 1.2. Filter context: tập dòng được phép tham gia phép tính

**Filter context** là tập hợp các điều kiện lọc đang áp dụng lên mô hình khi measure được tính. Bộ lọc có thể đến từ:

- Slicer và filter của báo cáo.
- Trường được đặt trên hàng, cột, trục hoặc legend của visual.
- Bộ lọc ở cấp visual, page hoặc report.
- Các hàm DAX như `CALCULATE`, `FILTER`, `ALL` và `REMOVEFILTERS`.

Ví dụ measure:

```dax
Net Sales :=
SUM(FactSales[Line Net Sales])
```

Khi không có bộ lọc, measure cộng toàn bộ dòng fact. Khi visual lọc `DimRegion[RegionName] = "North"`, quan hệ mô hình truyền bộ lọc đó đến `FactSales`, nên measure chỉ cộng doanh số của North.

### 1.3. So sánh

| Tiêu chí | Row context | Filter context |
|---|---|---|
| Câu hỏi trả lời | Công thức đang ở dòng nào? | Những dòng nào được đưa vào phép tính? |
| Xuất hiện ở đâu? | Calculated column và iterator. | Measure, visual, slicer và `CALCULATE`. |
| Tác động | Cho phép đọc giá trị cột của dòng hiện tại. | Giới hạn tập dữ liệu được tổng hợp. |
| Tự động lọc bảng? | Không. Row context tự nó không biến thành bộ lọc cho toàn mô hình. | Có. Filter context quyết định dòng nào được tính. |
| Ví dụ | `FactSales[Quantity] * FactSales[UnitPrice]` trong `SUMX`. | `SUM(FactSales[Line Net Sales])` khi visual đang lọc North. |

**Điểm dễ nhầm:** row context không đồng nghĩa với filter context. Việc đang đứng trên một dòng trong iterator không tự động làm cho mọi measure hoặc bảng liên quan bị lọc theo dòng đó. Muốn chuyển row context thành filter context, cần context transition.

## 2. Tình huống thực hành: tính doanh số ở cấp dòng đơn hàng

Toàn bộ bảng, mã, giao dịch và số liệu dưới đây là **giả định để học**. Đơn vị `UnitPrice` và doanh số là **triệu VND**; `DiscountPct` lưu dạng tỷ lệ thập phân, ví dụ 10% được lưu là `0.10`.

Hệ thống bán hàng có bảng fact `FactSales`. Mỗi dòng đại diện cho **một sản phẩm trong một đơn hàng**, không phải một đơn hàng hoàn chỉnh.

### 2.1. Bảng FactSales

| LineID | OrderID | OrderDate | RegionKey | ProductKey | Quantity | UnitPrice | DiscountPct |
|---|---|---|---|---|---:|---:|---:|
| L001 | ORD-001 | 2026-01-05 | N | P01 | 2 | 100 | 0.10 |
| L002 | ORD-001 | 2026-01-05 | N | P03 | 1 | 50 | 0 |
| L003 | ORD-002 | 2026-01-06 | S | P01 | 1 | 150 | 0.10 |
| L004 | ORD-003 | 2026-01-07 | N | P03 | 3 | 30 | 0 |
| L005 | ORD-004 | 2026-01-08 | S | P02 | 2 | 150 | 0 |
| L006 | ORD-004 | 2026-01-08 | S | P04 | 2 | 40 | 0 |

### 2.2. Bảng dimension

`DimProduct`:

| ProductKey | ProductName | Category |
|---|---|---|
| P01 | Chair | Furniture |
| P02 | Table | Furniture |
| P03 | Lamp | Accessories |
| P04 | Organizer | Accessories |

`DimRegion`:

| RegionKey | RegionName |
|---|---|
| N | North |
| S | South |

Tạo quan hệ một-nhiều từ `DimProduct[ProductKey]` đến `FactSales[ProductKey]` và từ `DimRegion[RegionKey]` đến `FactSales[RegionKey]`. Khóa ở phía dimension phải duy nhất.

### 2.3. Tính doanh số từng dòng bằng tay

Công thức nghiệp vụ:

\[
\text{Line Net Sales}
= \text{Quantity} \times \text{UnitPrice} \times (1-\text{DiscountPct})
\]

| LineID | Phép tính | Line Net Sales (triệu VND) |
|---|---|---:|
| L001 | 2 × 100 × (1 − 0.10) | 180 |
| L002 | 1 × 50 × (1 − 0) | 50 |
| L003 | 1 × 150 × (1 − 0.10) | 135 |
| L004 | 3 × 30 × (1 − 0) | 90 |
| L005 | 2 × 150 × (1 − 0) | 300 |
| L006 | 2 × 40 × (1 − 0) | 80 |
| **Tổng** | | **835** |

Tổng doanh số thuần là **835 triệu VND**. Có sáu dòng chi tiết nhưng chỉ có bốn đơn hàng duy nhất.

## 3. Row context trong calculated column

Calculated column là cột được tính cho từng dòng khi mô hình được xử lý hoặc làm mới. Khi tạo cột trong `FactSales`, DAX tự có row context cho dòng đang tính.

Trong Power BI Desktop:

1. Mở **Data view** hoặc **Model view**.
2. Chọn bảng `FactSales`.
3. Chọn **Table tools/Modeling → New column**.
4. Nhập công thức.
5. Đặt kiểu dữ liệu và định dạng phù hợp.

Tạo calculated column:

```dax
Line Net Sales =
    FactSales[Quantity] *
    FactSales[UnitPrice] *
    (1 - FactSales[DiscountPct])
```

Khi DAX tính `L001`, các tham chiếu cột lấy `2`, `100` và `0.10` từ dòng L001. Khi tính `L002`, chúng lấy `1`, `50` và `0`. Không cần viết `FILTER` để tìm dòng hiện tại; row context đã được cung cấp bởi calculated column.

Sau khi tính, bảng có thêm cột:

| LineID | Line Net Sales |
|---|---:|
| L001 | 180 |
| L002 | 50 |
| L003 | 135 |
| L004 | 90 |
| L005 | 300 |
| L006 | 80 |

### 3.1. Calculated column được lưu theo dòng

Giá trị calculated column được lưu trong mô hình. Nó được tính lại khi dữ liệu/mô hình được refresh hoặc xử lý lại; slicer không tính lại cột theo lựa chọn của người xem.

Ví dụ `Line Net Sales` vẫn là 180 ở dòng L001 dù người xem chọn slicer North, South hay một tháng cụ thể. Slicer lọc những dòng được đưa vào measure; nó không thay đổi giá trị đã lưu của calculated column.

### 3.2. Dùng RELATED trong row context

Trong bảng fact, mỗi dòng có `ProductKey`. Khi quan hệ từ `DimProduct` đến `FactSales` được thiết lập đúng, có thể tạo calculated column:

```dax
Product Name =
RELATED(DimProduct[ProductName])
```

`RELATED` lấy một giá trị ở phía “một” của quan hệ cho dòng hiện tại ở phía “nhiều”. Vì calculated column có row context, DAX biết đang cần tìm sản phẩm của dòng fact nào.

Ví dụ:

| LineID | ProductKey | Product Name |
|---|---|---|
| L001 | P01 | Chair |
| L002 | P03 | Lamp |
| L003 | P01 | Chair |
| L004 | P03 | Lamp |
| L005 | P02 | Table |
| L006 | P04 | Organizer |

Nếu khóa ở `DimProduct` bị trùng hoặc quan hệ không phù hợp, mô hình sẽ không đáp ứng điều kiện tra cứu một giá trị duy nhất. Hãy kiểm tra khóa dimension trước khi dùng `RELATED`.

## 4. Row context trong hàm lặp

Các hàm lặp nhận một bảng và một biểu thức. Hàm duyệt từng dòng của bảng đó, tạo row context cho biểu thức rồi kết hợp các kết quả theo chức năng của hàm.

Một số iterator phổ biến:

| Hàm | Hành vi |
|---|---|
| `SUMX(table, expression)` | Tính biểu thức trên từng dòng rồi cộng các kết quả. |
| `AVERAGEX(table, expression)` | Tính biểu thức trên từng dòng rồi lấy trung bình các kết quả không blank. |
| `MINX(table, expression)` | Tìm giá trị nhỏ nhất của biểu thức qua các dòng. |
| `MAXX(table, expression)` | Tìm giá trị lớn nhất của biểu thức qua các dòng. |
| `COUNTX(table, expression)` | Đếm các kết quả không blank của biểu thức qua các dòng. |

### 4.1. SUMX: tính rồi cộng theo dòng

Tạo measure:

```dax
Net Sales (Iterator) :=
SUMX(
    FactSales,
    FactSales[Quantity] *
    FactSales[UnitPrice] *
    (1 - FactSales[DiscountPct])
)
```

`SUMX` lấy `FactSales` làm bảng cần duyệt. Trong mỗi lần lặp, biểu thức đọc Quantity, UnitPrice và DiscountPct của dòng hiện tại. Sau đó cộng sáu kết quả lại.

Kết quả là **835 triệu VND** nếu không có bộ lọc.

Nếu đã có calculated column `Line Net Sales`, có thể viết measure ngắn hơn:

```dax
Net Sales from Column :=
SUMX(
    FactSales,
    FactSales[Line Net Sales]
)
```

Trong trường hợp này, `SUM` cũng đủ:

```dax
Net Sales :=
SUM(FactSales[Line Net Sales])
```

`SUMX` hữu ích khi cần tính một biểu thức động theo dòng hoặc kết hợp nhiều cột. Nếu chỉ cộng một cột đã có, `SUM` thường đơn giản và trực tiếp hơn.

### 4.2. AVERAGEX: lấy trung bình kết quả từng dòng

Measure:

```dax
Average Line Sales :=
AVERAGEX(
    FactSales,
    FactSales[Quantity] *
    FactSales[UnitPrice] *
    (1 - FactSales[DiscountPct])
)
```

Measure này tính doanh số của từng dòng trước, sau đó lấy trung bình:

\[
\frac{180+50+135+90+300+80}{6}
=139.1667
\]

Kết quả xấp xỉ **139,17 triệu VND/dòng**. Đây là giá trị trung bình của một dòng sản phẩm, không phải giá trị trung bình một đơn hàng.

Để tính giá trị đơn hàng trung bình (AOV), dùng doanh số chia số đơn hàng duy nhất:

```dax
Order Count :=
DISTINCTCOUNT(FactSales[OrderID])

Average Order Value :=
DIVIDE(
    [Net Sales],
    [Order Count]
)
```

Với dữ liệu mẫu, AOV = 835 / 4 = **208,75 triệu VND/đơn**. Không lấy tổng doanh số chia cho sáu dòng fact vì sáu dòng là sáu dòng sản phẩm, không phải sáu đơn hàng.

## 5. Phân biệt SUM và SUMX

Hai hàm có cách dùng khác nhau:

| Hàm | Cú pháp | Khi phù hợp |
|---|---|---|
| `SUM` | `SUM(FactSales[Line Net Sales])` | Cộng một cột số đã tồn tại. |
| `SUMX` | `SUMX(FactSales, FactSales[Quantity] * FactSales[UnitPrice])` | Cần tính biểu thức cho mỗi dòng rồi cộng. |

Ví dụ sau không hợp lệ về cú pháp vì `SUM` chỉ nhận một cột, không nhận biểu thức nhân nhiều cột:

```dax
-- Không dùng cú pháp này:
SUM(FactSales[Quantity] * FactSales[UnitPrice])
```

Hãy dùng `SUMX`:

```dax
Sales Before Discount :=
SUMX(
    FactSales,
    FactSales[Quantity] * FactSales[UnitPrice]
)
```

Với dữ liệu mẫu, doanh số trước chiết khấu là 870 triệu VND; tổng chiết khấu là 35 triệu VND; doanh số sau chiết khấu là 835 triệu VND.

## 6. Row context không tự lọc measure

Đây là điểm quan trọng khi dùng iterator. Một row context cho phép biểu thức đọc giá trị cột của dòng hiện tại, nhưng nó không tự trở thành filter context.

Ví dụ, measure:

```dax
Net Sales :=
SUM(FactSales[Line Net Sales])
```

Nếu gọi measure trong một iterator:

```dax
Sales by Category (Iterator) :=
SUMX(
    VALUES(DimProduct[Category]),
    [Net Sales]
)
```

`VALUES(DimProduct[Category])` trả về danh sách category trong filter context hiện tại. `SUMX` duyệt từng category, tạo row context cho category đó. Khi biểu thức gọi measure `[Net Sales]`, DAX tự thực hiện context transition cho lời gọi measure, chuyển row context hiện tại thành filter context để doanh số được tính cho category tương ứng.

Kết quả với dữ liệu mẫu:

| Category | Net Sales |
|---|---:|
| Furniture | 615 |
| Accessories | 220 |
| **Tổng** | **835** |

Nếu muốn viết rõ bước chuyển ngữ cảnh, có thể dùng `CALCULATE`:

```dax
Sales by Category (Explicit Transition) :=
SUMX(
    VALUES(DimProduct[Category]),
    CALCULATE([Net Sales])
)
```

Hai measure cho kết quả tương đương trong tình huống này. Gọi một measure bên trong row context đã kích hoạt context transition ngầm định; `CALCULATE` làm cơ chế đó hiển thị rõ trong công thức.

### 6.1. Context transition là gì?

**Context transition** là quá trình `CALCULATE` chuyển row context hiện tại thành filter context. Sau khi chuyển, các giá trị cột của dòng hiện tại trở thành điều kiện lọc khi biểu thức được đánh giá.

Context transition thường gặp:

- Khi gọi `CALCULATE(expression)` bên trong một calculated column hoặc iterator.
- Khi gọi một measure trong row context; measure có cơ chế context transition ngầm định.

`CALCULATE` còn có thể thêm, thay thế hoặc xóa bộ lọc. Trong ví dụ trên, mục đích là chuyển category hiện tại thành bộ lọc để `[Net Sales]` trả về doanh số của category đó.

## 7. RELATED và iterator cùng sử dụng row context

Trong calculated column ở `FactSales`, `RELATED` lấy tên sản phẩm cho dòng hiện tại:

```dax
Product Name =
RELATED(DimProduct[ProductName])
```

Trong iterator, cũng có thể đọc thuộc tính dimension theo dòng đang duyệt:

```dax
Sales for Furniture :=
SUMX(
    FILTER(
        FactSales,
        RELATED(DimProduct[Category]) = "Furniture"
    ),
    FactSales[Quantity] *
    FactSales[UnitPrice] *
    (1 - FactSales[DiscountPct])
)
```

`FILTER` duyệt `FactSales` và tạo row context cho từng dòng. `RELATED` dùng row context đó để lấy category của sản phẩm tương ứng. Các dòng có category Furniture được giữ lại; `SUMX` tiếp tục tính doanh số từng dòng và cộng kết quả.

Với ví dụ, `Sales for Furniture` bằng **615 triệu VND**.

Đối với truy vấn báo cáo thông thường, có thể đơn giản hơn bằng cách đặt `DimProduct[Category]` làm slicer/axis và dùng measure `[Net Sales]`. Ví dụ `FILTER` ở trên chủ yếu minh họa việc iterator và row context có thể đọc thuộc tính từ bảng liên quan.

## 8. Calculated column hay measure dùng iterator?

Chọn theo mục đích sử dụng:

| Nhu cầu | Cách thường phù hợp | Lý do |
|---|---|---|
| Lưu giá trị doanh số cho từng dòng để lọc, phân loại hoặc xuất chi tiết | Calculated column | Mỗi dòng có một giá trị được lưu trong mô hình. |
| Tính tổng doanh số thay đổi theo slicer | Measure với `SUM` hoặc `SUMX` | Kết quả được tính theo filter context hiện tại. |
| Tính doanh số từ nhiều cột mà không cần lưu cột trung gian | Measure với `SUMX` | Tính biểu thức trên từng dòng trong lúc measure được đánh giá. |
| Lấy tên sản phẩm từ dimension vào từng dòng fact | Calculated column với `RELATED` nếu thực sự cần lưu | Thuộc tính sản phẩm gắn với từng dòng fact. |
| Tính trung bình doanh số mỗi dòng theo bộ lọc | Measure với `AVERAGEX` | Mẫu dữ liệu được đánh giá theo filter context. |
| Tính AOV | Measure với `DIVIDE([Net Sales], [Order Count])` | Đây là tỷ lệ tổng doanh số trên số đơn duy nhất, không phải trung bình từng dòng. |

Calculated column có thể làm tăng dung lượng mô hình và không thay đổi theo slicer. Measure thường tiết kiệm bộ nhớ hơn và linh hoạt theo bộ lọc, nhưng phải được thiết kế đúng công thức và mô hình.

Không tạo calculated column chỉ vì có thể viết được công thức. Nếu giá trị chỉ cần để tổng hợp trong báo cáo và không cần lưu theo dòng, measure có thể là lựa chọn phù hợp hơn.

## 9. Các hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Row context tự lọc toàn bộ bảng fact. | Row context chỉ xác định dòng hiện tại; cần context transition để biến nó thành filter context. |
| Measure luôn có row context. | Measure thường được tính trong filter context; iterator mới tạo row context cho biểu thức. |
| `SUMX` giống hệt `SUM`. | `SUM` cộng một cột; `SUMX` duyệt bảng, tính biểu thức từng dòng rồi cộng. |
| Calculated column thay đổi theo slicer. | Giá trị cột được lưu khi xử lý mô hình; slicer chỉ lọc các dòng dùng trong measure. |
| `RELATED` là một hàm lặp. | `RELATED` tra cứu giá trị phía “một” của quan hệ trong row context; nó không tự lặp qua bảng. |
| `CALCULATE` chỉ dùng để thêm bộ lọc. | `CALCULATE` còn thực hiện context transition khi có row context. |
| `AVERAGEX(FactSales, ...)` là AOV. | Nó lấy trung bình theo dòng fact; AOV cần chia doanh số cho số đơn hàng duy nhất. |
| Một đơn hàng luôn tương ứng một dòng fact. | Hạt dữ liệu phụ thuộc thiết kế nguồn; một đơn có thể có nhiều dòng sản phẩm. |

## 10. Kiểm tra kết quả theo filter context

Sau khi tạo các calculated column và measure, kiểm tra các số liệu:

| Kiểm tra | Kết quả mong đợi |
|---|---:|
| Tổng `Line Net Sales` | 835 triệu VND |
| `Net Sales (Iterator)` | 835 triệu VND |
| `Average Line Sales` | 139,17 triệu VND/dòng |
| `Order Count` | 4 |
| `Average Order Value` | 208,75 triệu VND/đơn |
| Furniture | 615 triệu VND |
| Accessories | 220 triệu VND |
| North | 320 triệu VND |
| South | 515 triệu VND |

Khi kiểm tra:

1. Tạo Card dùng `[Net Sales]`, không đặt dimension trên visual.
2. Tạo Table với `DimProduct[Category]` và `[Net Sales]`.
3. Tạo Table với `DimRegion[RegionName]` và `[Net Sales]`.
4. Thêm slicer category hoặc region và quan sát cùng measure thay đổi.
5. So sánh `[Net Sales]` với `[Net Sales (Iterator)]`; hai measure phải khớp trong cùng filter context.

Nếu tổng toàn bộ đúng nhưng số theo category hoặc region sai, kiểm tra quan hệ dimension-fact và khóa dimension trước khi sửa công thức.

## 11. Bài tập thực hành

Dùng sáu dòng `FactSales` ở mục 2. Đơn vị tiền là triệu VND; DiscountPct là tỷ lệ thập phân. Hãy tạo calculated column và các measure trong Power BI hoặc Excel Power Pivot.

Tự giải trước khi xem đáp án:

1. Viết calculated column `Line Net Sales` từ Quantity, UnitPrice và DiscountPct.
2. Giải thích row context cung cấp giá trị nào khi công thức tính dòng L001.
3. Viết measure `Net Sales (Iterator)` bằng `SUMX`.
4. Viết measure `Average Line Sales` bằng `AVERAGEX`.
5. Viết measure `Order Count` đếm đơn duy nhất và `Average Order Value`.
6. Vì sao `AVERAGEX(FactSales, ...)` không phải AOV?
7. Viết calculated column `Product Name` dùng `RELATED`.
8. Viết measure tổng doanh số Furniture bằng `SUMX` và `FILTER`, dùng `RELATED` để kiểm tra category.
9. Giải thích vì sao measure `[Net Sales]` gọi bên trong `SUMX(VALUES(DimProduct[Category]), [Net Sales])` được tính theo từng category.
10. Nêu một trường hợp nên dùng calculated column và một trường hợp nên dùng measure với iterator.

### Đáp án tự đối chiếu

1. `Line Net Sales = FactSales[Quantity] * FactSales[UnitPrice] * (1 - FactSales[DiscountPct])`.
2. Ở L001, row context cung cấp Quantity = 2, UnitPrice = 100, DiscountPct = 0.10; kết quả là 180 triệu VND.
3. `Net Sales (Iterator) := SUMX(FactSales, FactSales[Quantity] * FactSales[UnitPrice] * (1 - FactSales[DiscountPct]))`.
4. `Average Line Sales := AVERAGEX(FactSales, FactSales[Quantity] * FactSales[UnitPrice] * (1 - FactSales[DiscountPct]))`.
5. `Order Count := DISTINCTCOUNT(FactSales[OrderID])`; `Average Order Value := DIVIDE([Net Sales], [Order Count])`.
6. AVERAGEX lấy trung bình sáu dòng fact, còn AOV chia tổng doanh số cho bốn OrderID duy nhất.
7. `Product Name = RELATED(DimProduct[ProductName])`.
8. `Sales for Furniture := SUMX(FILTER(FactSales, RELATED(DimProduct[Category]) = "Furniture"), FactSales[Quantity] * FactSales[UnitPrice] * (1 - FactSales[DiscountPct]))`.
9. Iterator tạo row context cho từng category; khi gọi measure, context transition biến category hiện tại thành filter context, nên `[Net Sales]` tính cho đúng category đó.
10. Calculated column phù hợp để lưu tên sản phẩm hoặc doanh số từng dòng cần hiển thị/lọc; measure với iterator phù hợp để tính tổng doanh số theo biểu thức từng dòng nhưng thay đổi theo slicer.

## 12. Checklist trước khi công bố phép tính DAX

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Hạt dữ liệu** | Biết rõ một dòng fact đại diện cho đơn hàng, dòng sản phẩm hay giao dịch nào. |
| **Row context** | Xác định công thức chạy theo dòng trong calculated column hay iterator. |
| **Filter context** | Kiểm tra slicer, visual, page và report filters đang tác động. |
| **Calculated column** | Chỉ dùng khi cần giá trị cấp dòng được lưu; đặt kiểu dữ liệu đúng. |
| **Iterator** | Chọn đúng bảng cần duyệt và biểu thức theo từng dòng. |
| **RELATED** | Quan hệ nhiều-một đúng và khóa dimension duy nhất. |
| **Context transition** | Hiểu nơi `CALCULATE` hoặc lời gọi measure chuyển row context thành filter context. |
| **Measure** | Dùng `SUM` khi cộng một cột; dùng `SUMX` khi cần tính biểu thức theo dòng. |
| **Đếm đơn** | Dùng DISTINCTCOUNT nếu một đơn có nhiều dòng fact. |
| **Đối soát** | Net Sales = 835; Order Count = 4; AOV = 208,75; Furniture = 615; Accessories = 220. |

**Ghi nhớ:** Row context cho biết dòng hiện tại; filter context xác định tập dòng được đưa vào phép tính. Calculated column có row context tự nhiên, còn `SUMX` và `AVERAGEX` tạo row context khi duyệt bảng. Row context không tự lọc mô hình; `CALCULATE` hoặc lời gọi measure trong row context thực hiện context transition. Hãy chọn calculated column cho thuộc tính cấp dòng cần lưu, dùng measure/iterator cho phép tính cần phản ứng theo filter context, và luôn đối soát với hạt dữ liệu của fact.
