# Đọc tham chiếu bảng, cột và measure trong biểu thức DAX

> **Chương:** DAX cơ bản  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện tham chiếu bảng, tham chiếu cột, tham chiếu measure, biến và chuỗi văn bản trong biểu thức DAX.
- Viết đúng cú pháp tham chiếu bảng và cột, kể cả khi tên có khoảng trắng hoặc ký tự đặc biệt.
- Phân biệt cột dữ liệu với measure dù cả hai đều được đặt trong dấu ngoặc vuông ở một phần cú pháp.
- Hiểu vì sao tham chiếu cột thường cần phép tổng hợp khi dùng trong measure.
- Giải thích vai trò của row context và filter context khi DAX đánh giá tham chiếu.
- Sử dụng measure trong các measure khác mà không nhầm với tham chiếu cột.
- Dùng tên bảng, cột và measure nhất quán trong `SUM`, `COUNTROWS`, `FILTER`, `CALCULATE`, `RELATED` và các hàm thường gặp.
- Đọc lỗi do tham chiếu sai đối tượng hoặc sai kiểu giá trị và biết cách sửa.
- Kiểm tra công thức bằng Formula bar, IntelliSense và dữ liệu mẫu.

## 2. Ba loại tham chiếu cốt lõi trong DAX

Một biểu thức DAX thường kết hợp ba loại đối tượng:

1. **Bảng (table):** một tập hợp các dòng và cột, ví dụ `Sales`, `Product`, `Date`.
2. **Cột (column):** một trường dữ liệu nằm trong bảng, ví dụ `Sales[Net Amount]`, `Product[Category]`.
3. **Measure:** một phép tính trả về một giá trị vô hướng (scalar), ví dụ `[Net Sales]`, `[Order Count]`.

Ví dụ:

~~~dax
Net Sales =
SUM ( Sales[Net Amount] )
~~~

Trong biểu thức trên:

- `Sales` là tên bảng.
- `[Net Amount]` là tên cột trong bảng Sales.
- `Sales[Net Amount]` là tham chiếu đầy đủ đến cột.
- `SUM` là hàm tổng hợp.
- `Net Sales` là tên measure đang được định nghĩa; khi measure này được dùng ở biểu thức khác, tham chiếu là `[Net Sales]`.

Ví dụ tiếp theo:

~~~dax
Sales vs Budget % =
DIVIDE (
    [Net Sales] - [Budget],
    [Budget]
)
~~~

`[Net Sales]` và `[Budget]` là measure đã được định nghĩa trong model. Chúng trả về giá trị theo filter context hiện tại; DAX không cần biết người viết đặt measure ở bảng hiển thị nào để gọi bằng tên measure.

### 2.1. Nhìn cú pháp để nhận diện đối tượng

| Cú pháp | Đối tượng | Ví dụ |
|---|---|---|
| `Sales` | Bảng có tên đơn giản | `COUNTROWS(Sales)` |
| `'Sales Detail'` | Bảng có tên cần đặt trong dấu nháy đơn | `COUNTROWS('Sales Detail')` |
| `Sales[Net Amount]` | Cột Net Amount trong bảng Sales | `SUM(Sales[Net Amount])` |
| `'Sales Detail'[Net Amount]` | Cột trong bảng có tên chứa khoảng trắng | `SUM('Sales Detail'[Net Amount])` |
| `[Net Sales]` | Measure tên Net Sales | `[Net Sales] * 1.1` |
| `"COMPLETED"` | Chuỗi văn bản | `Sales[Status] = "COMPLETED"` |
| `CurrentYear` | Biến DAX | `VAR CurrentYear = 2026` |

Điểm cần nhớ: **tham chiếu cột thường có tên bảng đứng trước; tham chiếu measure dùng tên measure trong ngoặc vuông.** Tên bảng không nằm trong ngoặc vuông. Dấu ngoặc vuông chứa tên cột hoặc tên measure tùy cú pháp.

## 3. Tham chiếu bảng

Tên bảng được dùng khi một hàm cần một bảng hoặc một biểu thức trả về bảng.

Ví dụ:

~~~dax
Sales Row Count =
COUNTROWS ( Sales )
~~~

`COUNTROWS` nhận một bảng. Vì vậy, đối số `Sales` là tham chiếu bảng, không phải cột hoặc measure.

Một số hàm thường nhận bảng hoặc biểu thức trả về bảng:

| Hàm | Đối số dạng bảng | Mục đích |
|---|---|---|
| `COUNTROWS` | `Sales` | Đếm số dòng |
| `FILTER` | `Sales` | Lọc các dòng thỏa điều kiện |
| `SUMX` | `Sales` | Duyệt từng dòng của bảng rồi cộng biểu thức |
| `ADDCOLUMNS` | `Product` | Tạo bảng mới có thêm cột tính toán |
| `VALUES` | `Product[Category]` | Trả bảng một cột chứa các giá trị khác nhau |
| `CALCULATETABLE` | `Sales` | Trả bảng sau khi áp dụng filter context |

Ví dụ:

~~~dax
Completed Sales Rows =
COUNTROWS (
    FILTER (
        Sales,
        Sales[Status] = "COMPLETED"
    )
)
~~~

Cách đọc:

1. `FILTER` nhận bảng Sales.
2. Với từng dòng trong bảng đang được xét, điều kiện kiểm tra `Sales[Status]`.
3. `FILTER` trả về một bảng chỉ chứa dòng có Status là COMPLETED.
4. `COUNTROWS` đếm số dòng của bảng kết quả.

### 3.1. Khi nào cần dấu nháy đơn quanh tên bảng?

Tên bảng đơn giản, không có khoảng trắng hoặc ký tự cần phân định, thường có thể viết không cần nháy đơn:

~~~dax
COUNTROWS ( Sales )
~~~

Nếu tên bảng có khoảng trắng, ký tự đặc biệt hoặc trùng từ khóa cần phân định, đặt tên bảng trong dấu nháy đơn:

~~~dax
COUNTROWS ( 'Sales Detail' )
~~~

Tên cột vẫn nằm trong ngoặc vuông:

~~~dax
SUM ( 'Sales Detail'[Net Amount] )
~~~

Có thể dùng dấu nháy đơn cho cả tên bảng đơn giản để công thức nhất quán:

~~~dax
SUM ( 'Sales'[Net Amount] )
~~~

Dấu nháy đơn ở đây bao quanh **tên bảng**. Không dùng dấu nháy đơn để bao quanh tên cột hoặc tên measure.

### 3.2. Tham chiếu bảng không đồng nghĩa với tham chiếu cột

Hai biểu thức sau nhận hai kiểu đối số khác nhau:

~~~dax
COUNTROWS ( Sales )
~~~

~~~dax
SUM ( Sales[Net Amount] )
~~~

- `COUNTROWS` cần một bảng.
- `SUM` cần một cột số.

Các cách viết sai thường gặp:

~~~dax
-- Sai: SUM cần một cột, không phải cả bảng
Wrong Sales Total =
SUM ( Sales )
~~~

~~~dax
-- Sai: COUNTROWS cần một bảng, không phải một cột
Wrong Sales Count =
COUNTROWS ( Sales[Net Amount] )
~~~

Hãy xem chữ ký của hàm trước khi viết đối số. Nếu hàm yêu cầu table expression, truyền bảng hoặc hàm trả về bảng. Nếu hàm yêu cầu column reference, truyền cột đúng kiểu dữ liệu.

## 4. Tham chiếu cột

Tham chiếu cột chỉ ra một trường cụ thể trong bảng:

~~~dax
Sales[Net Amount]
~~~

Dạng đầy đủ gồm:

- Tên bảng: `Sales`.
- Tên cột trong ngoặc vuông: `[Net Amount]`.

Nếu tên bảng hoặc cột có khoảng trắng, vẫn dùng cùng cấu trúc:

~~~dax
'Sales Detail'[Net Amount]
'Product Catalog'[Product Name]
'Date'[Month Start]
~~~

Không đặt toàn bộ biểu thức `Sales[Net Amount]` trong dấu ngoặc vuông. Dấu ngoặc vuông chỉ bao quanh tên cột.

### 4.1. Tham chiếu cột thường cần ngữ cảnh

Một cột có thể có nhiều giá trị. Trong bảng Sales, `Sales[Net Amount]` có thể chứa một giá trị cho mỗi order line. Khi viết measure, DAX cần biết phải lấy một giá trị nào hay tổng hợp nhiều dòng.

Ví dụ, công thức sau không xác định cách gộp nhiều giá trị:

~~~dax
-- Sai trong trường hợp measure cần một scalar nhưng cột có thể có nhiều dòng
Net Sales Wrong =
Sales[Net Amount]
~~~

Nếu cần tổng doanh thu, dùng phép tổng hợp:

~~~dax
Net Sales =
SUM ( Sales[Net Amount] )
~~~

Nếu cần giá trị duy nhất trong ngữ cảnh hiện tại và muốn trả về blank khi không có giá trị hoặc có nhiều giá trị, dùng `SELECTEDVALUE`:

~~~dax
Selected Store =
SELECTEDVALUE ( Store[Store Name] )
~~~

Nếu cần một giá trị cực đại hoặc cực tiểu, dùng `MAX` hoặc `MIN` khi điều đó đúng với ý nghĩa nghiệp vụ:

~~~dax
Latest Order Date =
MAX ( Sales[Order Date] )
~~~

Không dùng `MAX` chỉ để làm biến mất lỗi nhiều giá trị. Chọn hàm scalar hóa theo câu hỏi nghiệp vụ: tổng, trung bình, lớn nhất, nhỏ nhất hay giá trị duy nhất.

### 4.2. Tham chiếu cột trong row context

Một calculated column được tính cho từng dòng của bảng. Trong ngữ cảnh đó, DAX biết dòng hiện tại và có thể đọc giá trị cột của dòng ấy.

Ví dụ tạo cột mở rộng giá trị đơn hàng:

~~~dax
Line Gross Amount =
Sales[Qty] * Sales[Unit Price]
~~~

Với mỗi order line, DAX lấy Qty và Unit Price trên dòng hiện tại rồi nhân chúng.

Calculated column được lưu trong model sau khi tính toán/refresh; nó không giống measure được tính lại theo filter context khi người dùng tương tác. Chỉ tạo calculated column khi cần thuộc tính theo từng dòng, khóa, phân loại hoặc giá trị phục vụ relationship. Nếu mục tiêu là tổng doanh thu động theo slicer, hãy dùng measure.

### 4.3. Tham chiếu cột ở bảng khác

Khi cần lấy thuộc tính từ dimension, hãy dùng relationship và hàm phù hợp. Ví dụ calculated column trong Sales lấy tên nhóm sản phẩm:

~~~dax
Product Category =
RELATED ( Product[Category] )
~~~

`RELATED` lấy giá trị từ bảng Product ở phía một của relationship tương ứng. Khóa và relationship phải hợp lệ; nếu quan hệ không tồn tại hoặc không thể xác định một dòng liên quan, công thức sẽ không hoạt động như mong đợi.

Trong measure, nếu cần một giá trị dimension duy nhất trong filter context, có thể dùng:

~~~dax
Selected Product Category =
SELECTEDVALUE ( Product[Category], "Multiple or none" )
~~~

Tham chiếu `Product[Category]` vẫn là cột. `SELECTEDVALUE` trả về một scalar nếu chỉ có một giá trị phù hợp; nếu không, trả về giá trị thay thế đã chỉ định hoặc BLANK khi không chỉ định.

## 5. Tham chiếu measure

Measure là một biểu thức có tên, trả về một giá trị scalar theo filter context hiện tại.

Ví dụ:

~~~dax
Net Sales =
SUM ( Sales[Net Amount] )
~~~

Khi gọi measure ở một biểu thức khác, viết tên measure trong ngoặc vuông:

~~~dax
Net Sales Including Tax =
[Net Sales] * 1.1
~~~

Không thêm tên bảng vào trước measure như cách tham chiếu cột. Measure được gọi bằng tên trong ngoặc vuông:

~~~dax
Sales Margin =
[Net Sales] - [Total Cost]
~~~

Tên bảng chứa measure trong Model view chỉ là **Home table** để tổ chức measure. Nó không biến measure thành cột của bảng đó và không làm thay đổi cách gọi measure.

### 5.1. Measure được đánh giá theo filter context

Nếu người dùng chọn StoreCode = HCM01 và Month = 2026-11, measure `[Net Sales]` sẽ được đánh giá trong phạm vi cửa hàng và tháng đó, miễn là các relationship truyền filter đúng.

Ví dụ:

~~~dax
Net Sales =
SUM ( Sales[Net Amount] )

Net Sales All Stores =
CALCULATE (
    [Net Sales],
    REMOVEFILTERS ( Store )
)
~~~

- `[Net Sales]` tính tổng theo filter context đang có.
- `CALCULATE` đánh giá lại measure sau khi thay đổi filter context.
- `REMOVEFILTERS(Store)` loại bộ lọc đến từ bảng Store theo phạm vi của biểu thức này.

Measure không phải một cột lưu sẵn một giá trị cố định cho mọi dòng. Cùng một measure có thể trả kết quả khác nhau trên từng dòng của matrix vì mỗi dòng tạo filter context khác nhau.

### 5.2. Measure có thể gọi measure khác

Nên tách logic thành các measure nhỏ, có tên rõ ràng:

~~~dax
Net Sales =
SUM ( Sales[Net Amount] )

Total Cost =
SUM ( Sales[Cost Amount] )

Gross Profit =
[Net Sales] - [Total Cost]

Gross Margin % =
DIVIDE ( [Gross Profit], [Net Sales] )
~~~

Lợi ích:

- Định nghĩa KPI chỉ cần quản lý ở một nơi.
- Measure khác có thể tái sử dụng.
- Dễ kiểm tra kết quả từng bước.
- Tên measure thể hiện ý nghĩa nghiệp vụ thay vì lặp lại công thức dài.

Nếu `[Net Sales]` thay đổi định nghĩa, các measure phụ thuộc sẽ sử dụng logic mới khi được đánh giá lại. Vì vậy, thay đổi measure cốt lõi cần có kiểm thử tác động.

### 5.3. Measure khác calculated column

| Tiêu chí | Measure | Calculated column |
|---|---|---|
| Kết quả | Scalar theo filter context | Một giá trị cho mỗi dòng |
| Thời điểm tính | Khi truy vấn/visual cần kết quả | Khi model refresh hoặc tính toán lại |
| Phụ thuộc slicer | Có, qua filter context | Giá trị lưu trong cột không đổi theo slicer |
| Dùng trong Values của visual | Rất phổ biến | Có thể dùng để nhóm hoặc tổng hợp |
| Ví dụ | `[Net Sales]` | `Sales[Line Gross Amount]` |

Không tạo calculated column chỉ để thay thế một measure tổng hợp. Cũng không dùng measure thay cho một khóa hoặc thuộc tính cần có trên từng dòng.

## 6. Phân biệt dấu ngoặc vuông và dấu nháy

DAX dùng nhiều loại dấu với mục đích khác nhau:

| Ký hiệu | Vai trò | Ví dụ |
|---|---|---|
| `'...'` | Bao quanh tên bảng cần phân định | `'Sales Detail'` |
| `[...]` sau tên bảng | Tên cột | `'Sales Detail'[Net Amount]` |
| `[...]` độc lập trong biểu thức | Tên measure | `[Net Sales]` |
| `"..."` | Chuỗi văn bản | `"COMPLETED"` |
| `(...)` | Danh sách đối số hoặc nhóm biểu thức | `SUM(Sales[Net Amount])` |

Ví dụ kết hợp:

~~~dax
Completed Net Sales =
CALCULATE (
    [Net Sales],
    Sales[Status] = "COMPLETED"
)
~~~

- `[Net Sales]` là measure.
- `Sales[Status]` là cột.
- `"COMPLETED"` là giá trị văn bản.
- `CALCULATE(...)` là lời gọi hàm.

Không viết `Sales["Status"]` để tham chiếu cột. Dấu nháy kép biểu diễn chuỗi văn bản; tên cột nằm trong dấu ngoặc vuông mà không cần nháy kép.


## 7. Row context và filter context ảnh hưởng cách đọc tham chiếu

Hai loại context thường gặp quyết định DAX đánh giá cột và measure như thế nào.

### 7.1. Row context — ngữ cảnh dòng

Row context tồn tại khi DAX đang xử lý một dòng cụ thể. Nó thường xuất hiện trong calculated column và các hàm iterator như `SUMX`, `AVERAGEX`, `FILTER`, `ADDCOLUMNS`.

~~~dax
Net Sales by Line =
SUMX (
    Sales,
    Sales[Qty] * Sales[Unit Price]
)
~~~

Cách đánh giá:

1. `SUMX` nhận bảng Sales.
2. Hàm đi qua từng dòng Sales và tạo row context cho dòng đang xét.
3. `Sales[Qty]` và `Sales[Unit Price]` lấy giá trị của dòng hiện tại.
4. Hai giá trị được nhân với nhau.
5. `SUMX` cộng kết quả của tất cả dòng và trả về một scalar.

Trong biểu thức iterator, tham chiếu cột không cần tự tổng hợp từng dòng vì row context đã xác định dòng hiện tại.

### 7.2. Filter context — ngữ cảnh lọc

Filter context là tập hợp điều kiện lọc đang áp dụng lên phép tính. Nó có thể đến từ slicer, filter pane, hàng/cột của matrix, trục chart, relationship hoặc đối số filter của `CALCULATE`.

~~~dax
Net Sales =
SUM ( Sales[Net Amount] )
~~~

Khi đặt measure vào visual có Store[Store Name] ở hàng, mỗi cửa hàng tạo một filter context khác nhau. Measure vẫn là một công thức, nhưng kết quả được tính trên các dòng Sales thuộc cửa hàng tương ứng nếu relationship truyền filter đúng.

### 7.3. Cùng tham chiếu cột nhưng khác context

| Biểu thức | Context | Ý nghĩa |
|---|---|---|
| `Sales[Qty] * Sales[Unit Price]` trong calculated column | Row context | Tính cho dòng hiện tại |
| `SUM(Sales[Net Amount])` trong measure | Filter context | Cộng các dòng đang được lọc |
| `SUMX(Sales, Sales[Qty] * Sales[Unit Price])` | Iterator tạo row context bên trong filter context hiện có | Tính từng dòng rồi cộng |
| `SELECTEDVALUE(Store[Store Name])` | Filter context | Trả tên cửa hàng nếu có một giá trị |

Không nhầm row context với filter context. Row context xác định dòng đang được xử lý; nó không tự động lọc toàn bộ model giống filter context.

### 7.4. CALCULATE và chuyển đổi context

`CALCULATE` đánh giá một biểu thức trong filter context đã sửa đổi. Khi có row context, `CALCULATE` còn có thể thực hiện context transition — chuyển các giá trị của dòng hiện tại thành filter context.

~~~dax
Net Sales 2026 =
CALCULATE (
    [Net Sales],
    'Date'[Year] = 2026
)
~~~

- `[Net Sales]` là measure scalar được tính lại.
- `'Date'[Year]` là tham chiếu cột dùng làm điều kiện lọc.
- `2026` là giá trị số.
- `CALCULATE` áp dụng điều kiện năm 2026 trước khi đánh giá measure.

Đối số filter có thể là điều kiện trên cột hoặc một biểu thức bảng như `FILTER`. Không truyền một measure thay cho cột ở vị trí yêu cầu column filter.

## 8. Phân biệt hàm trả bảng và hàm trả scalar

Nhiều nhầm lẫn xảy ra vì một hàm trả về bảng nhưng người viết lại dùng nó như một giá trị đơn.

### 8.1. VALUES và SELECTEDVALUE

`VALUES` trả về một bảng gồm các giá trị khác nhau của cột trong context hiện tại:

~~~dax
Visible Category Count =
COUNTROWS (
    VALUES ( Product[Category] )
)
~~~

Trong ví dụ này, `VALUES(Product[Category])` là table expression được truyền vào `COUNTROWS`; measure `Visible Category Count` trả về một scalar là số category đang hiển thị. Bản thân `VALUES` không phải biểu thức scalar để gán trực tiếp cho một measure.

`SELECTEDVALUE` trả về một scalar khi context có đúng một giá trị:

~~~dax
Selected Category =
SELECTEDVALUE ( Product[Category], "Multiple or none" )
~~~

| Hàm | Kiểu kết quả | Dùng khi |
|---|---|---|
| `VALUES(Product[Category])` | Bảng một cột | Cần danh sách giá trị để truyền cho hàm nhận table |
| `SELECTEDVALUE(Product[Category])` | Scalar | Cần một giá trị duy nhất trong context |

### 8.2. FILTER và CALCULATE

`FILTER` trả về một bảng:

~~~dax
EVALUATE
FILTER (
    Sales,
    Sales[Status] = "COMPLETED"
)
~~~

Đây là truy vấn DAX trả về table expression, không phải một measure độc lập vì measure phải trả scalar. Trong measure, có thể đưa kết quả của `FILTER` vào hàm nhận bảng như `COUNTROWS`, `SUMX` hoặc `CALCULATE`.

~~~dax
Completed Net Sales =
CALCULATE (
    [Net Sales],
    FILTER (
        Sales,
        Sales[Status] = "COMPLETED"
    )
)
~~~

`CALCULATE` trả scalar vì biểu thức đầu tiên là measure `[Net Sales]`; `FILTER` cung cấp tập dòng dùng để thay đổi filter context.

### 8.3. SUM và SUMX

| Hàm | Đối số | Kết quả |
|---|---|---|
| `SUM(Sales[Net Amount])` | Một cột số | Tổng giá trị cột |
| `SUMX(Sales, Sales[Qty] * Sales[Unit Price])` | Một bảng và biểu thức scalar | Tổng kết quả tính trên từng dòng |

Dùng `SUM` khi cần cộng một cột đã tồn tại. Dùng `SUMX` khi cần tính một biểu thức cho từng dòng rồi cộng các kết quả.

Không viết `SUM(Sales)` vì hàm SUM không nhận cả bảng. Cũng không viết `SUMX(Sales[Net Amount], ...)` vì đối số đầu tiên của SUMX phải là bảng.

## 9. Biến DAX và tham chiếu đến biến

Biến giúp công thức dễ đọc và tránh tính lặp lại biểu thức. Biến được khai báo bằng `VAR` và trả kết quả bằng `RETURN`.

### 9.1. Biến scalar

~~~dax
Sales Variance =
VAR ActualSales = [Net Sales]
VAR BudgetAmount = [Budget]
RETURN
    ActualSales - BudgetAmount
~~~

- `ActualSales` và `BudgetAmount` là tên biến.
- `[Net Sales]` và `[Budget]` là measure.
- `ActualSales - BudgetAmount` là biểu thức scalar được trả về.

Khi tham chiếu biến, viết tên biến trực tiếp, không đặt trong ngoặc vuông:

~~~dax
Sales Variance =
VAR ActualSales = [Net Sales]
RETURN
    ActualSales - [Budget]
~~~

`ActualSales` là biến; `[Budget]` là measure. Hai cách viết không thể thay thế cho nhau.

### 9.2. Biến table

Biến cũng có thể chứa một bảng:

~~~dax
Completed Sales Amount =
VAR CompletedRows =
    FILTER (
        Sales,
        Sales[Status] = "COMPLETED"
    )
RETURN
    SUMX (
        CompletedRows,
        Sales[Qty] * Sales[Unit Price]
    )
~~~

`CompletedRows` là biến chứa bảng đã lọc. `SUMX` nhận biến bảng đó, duyệt các dòng và tính biểu thức cho từng dòng.

Tên biến không phải tên bảng vật lý. Không viết `'CompletedRows'` hoặc `[CompletedRows]` để gọi biến.

### 9.3. Biến được đánh giá trong context nơi khai báo

Giá trị biến được tính khi biến được khai báo và giữ giá trị đó trong phần còn lại của biểu thức. Nó không tự chạy lại khi một `CALCULATE` phía sau thay đổi context.

Ví dụ sau không tính lại Net Sales trên tất cả cửa hàng như ý định:

~~~dax
-- Sai mục đích: biến đã giữ giá trị trước khi CALCULATE thay đổi filter
All Stores Wrong =
VAR CurrentSales = [Net Sales]
RETURN
    CALCULATE (
        CurrentSales,
        REMOVEFILTERS ( Store )
    )
~~~

Cách đúng là đặt measure vào bên trong `CALCULATE`:

~~~dax
All Stores Sales =
CALCULATE (
    [Net Sales],
    REMOVEFILTERS ( Store )
)
~~~

Hoặc khai báo biến sau khi đã áp dụng context mong muốn:

~~~dax
All Stores Sales =
VAR SalesWithoutStoreFilter =
    CALCULATE (
        [Net Sales],
        REMOVEFILTERS ( Store )
    )
RETURN
    SalesWithoutStoreFilter
~~~

Quy tắc này đặc biệt quan trọng khi dùng biến để lưu measure trước/sau khi thay đổi filter context.

## 10. Quy tắc đặt tên và tham chiếu nhất quán

Tên bảng, cột và measure cần dễ đọc và phân biệt được trong model lớn.

### 10.1. Quy ước tham chiếu

| Đối tượng | Quy ước ví dụ | Khi viết trong DAX |
|---|---|---|
| Bảng giao dịch | `Sales` hoặc `Sales Detail` | `Sales` hoặc `'Sales Detail'` |
| Bảng dimension | `Product`, `Date`, `Store` | `Product`, `'Date'`, `Store` |
| Cột | `Net Amount`, `Order Date` | `Sales[Net Amount]`, `'Sales Detail'[Order Date]` |
| Measure | `Net Sales`, `Gross Margin %` | `[Net Sales]`, `[Gross Margin %]` |
| Biến | `CurrentSales`, `SelectedYear` | `CurrentSales`, `SelectedYear` |

Tên measure nên thể hiện KPI và đơn vị khi cần. Ví dụ `[Net Sales (kVND)]` rõ hơn `[Sales]` nếu model có nhiều loại doanh thu hoặc đơn vị tiền.

### 10.2. Home table không phải tiền tố tham chiếu

Trong Power BI Desktop, measure có thể được đặt trong một bảng chuyên dùng như `Measures`. Việc chọn Home table giúp sắp xếp model và tìm measure thuận tiện.

Ví dụ measure `[Net Sales]` nằm trong bảng Measures vẫn được gọi như sau:

~~~dax
Gross Profit =
[Net Sales] - [Total Cost]
~~~

Không cần viết `Measures[Net Sales]`. Tên bảng chứa measure không phải một phần của cú pháp gọi measure.

### 10.3. Tránh tên gây nhầm lẫn

Không nên đặt cùng một tên hoặc tên gần giống cho cột và measure nếu người đọc khó phân biệt.

Ví dụ:

- Cột: `Sales[Net Sales]`
- Measure: `[Net Sales]`

Dù tham chiếu đầy đủ có thể phân biệt được hai đối tượng, tên trùng làm công thức và tooltip khó đọc. Nên đặt cột là `Net Amount` và measure là `Net Sales`, hoặc dùng quy ước tên rõ ràng khác.

Giữ tên measure duy nhất trong model và tên cột có ý nghĩa trong bảng chứa nó. Khi đổi tên bảng/cột/measure, kiểm tra các measure, calculated column, visual, tooltip và tài liệu phụ thuộc.

### 10.4. Dùng IntelliSense thay vì đoán tên

Trong Formula bar hoặc DAX editor:

1. Gõ một phần tên bảng.
2. Chọn bảng từ danh sách gợi ý.
3. Gõ dấu ngoặc vuông mở để chọn cột.
4. Với measure, gõ dấu ngoặc vuông mở và chọn measure từ gợi ý.
5. Kiểm tra đối tượng được chèn có đúng bảng, cột hoặc measure không.
6. Đọc lại toàn bộ công thức và kiểm tra dấu ngoặc đóng.

IntelliSense giúp giảm lỗi chính tả nhưng không xác nhận định nghĩa nghiệp vụ. Một cột có tên gần giống vẫn có thể không phải trường cần dùng.

## 11. Các lỗi tham chiếu thường gặp

| Cách viết hoặc tình huống | Vấn đề | Cách sửa |
|---|---|---|
| `SUM(Sales)` | SUM nhận bảng thay vì cột | `SUM(Sales[Net Amount])` |
| `COUNTROWS(Sales[Net Amount])` | COUNTROWS nhận cột thay vì bảng | `COUNTROWS(Sales)` |
| `Sales[Net Amount]` trong measure khi có nhiều dòng | Không có một scalar duy nhất | Dùng `SUM`, `AVERAGE`, `MIN`, `MAX` hoặc `SELECTEDVALUE` đúng nghiệp vụ |
| `'Sales Detail'[Net Amount]` nhưng bảng tên Sales | Sai tên bảng | Chọn đúng tên trong model |
| `Sales["Net Amount"]` | Dùng dấu nháy kép sai vị trí | `Sales[Net Amount]` |
| `'Sales Detail'[Net Amount]` nhưng bỏ dấu nháy quanh tên bảng có khoảng trắng | Parser không nhận diện đúng tên bảng | `'Sales Detail'[Net Amount]` |
| `[Net Amount]` khi muốn gọi measure Net Sales | Nhầm tên cột với tên measure | `[Net Sales]` |
| `Measures[Net Sales]` | Dùng Home table như tiền tố của measure | `[Net Sales]` |
| `[CurrentSales]` khi CurrentSales là biến | Nhầm biến với measure | `CurrentSales` |
| `VALUES(Product[Category])` ở nơi cần scalar | VALUES trả bảng | Dùng `SELECTEDVALUE` nếu cần một giá trị |
| `SELECTEDVALUE(Product[Category])` ở nơi cần danh sách | SELECTEDVALUE trả scalar | Dùng `VALUES` nếu hàm đích cần bảng |
| Dùng cột không đúng đơn vị hoặc grain | Công thức chạy nhưng KPI sai | Xác nhận định nghĩa, kiểu và grain của cột |

### 11.1. Lỗi do sai tên đối tượng

Nếu DAX báo không tìm thấy bảng hoặc cột:

- Xác nhận bảng/cột đã được load vào model.
- Kiểm tra tên trong Model view, kể cả khoảng trắng và dấu gạch dưới.
- Xác nhận tên bảng có cần dấu nháy đơn hay không.
- Kiểm tra cột có bị đổi tên hoặc ẩn/xóa trong Power Query không.
- Dùng IntelliSense để chèn lại tên chính xác.

Một cột bị ẩn khỏi Report view vẫn có thể tồn tại trong model và được DAX tham chiếu. Ẩn cột không đồng nghĩa xóa cột.

### 11.2. Lỗi do sai kiểu kết quả

DAX phân biệt table expression và scalar expression. Khi hàm yêu cầu một scalar mà công thức trả bảng, hoặc ngược lại, sẽ phát sinh lỗi kiểu đối số.

Trước khi lồng hàm, hãy xác định:

1. Hàm ngoài cần table hay scalar?
2. Biểu thức bên trong trả table hay scalar?
3. Nếu là cột, context hiện tại có xác định một dòng hay cần tổng hợp?
4. Nếu là measure, measure có trả scalar phù hợp không?

Đọc chữ ký hàm và kiểm tra kiểu kết quả của từng phần sẽ giúp tìm lỗi nhanh hơn.

## 12. Ví dụ tổng hợp: một measure có đủ bảng, cột, measure và biến

Giả sử model có:

- Bảng `Sales` ở grain order line.
- Cột `Sales[Qty]`, `Sales[Unit Price]`, `Sales[Status]`, `Sales[Net Amount]`.
- Bảng `Product` có `Product[Category]`.
- Bảng `Date` có `Date[Year]`.
- Measure `[Net Sales]` và `[Budget]`.

### 12.1. Measure doanh thu hoàn tất theo năm

~~~dax
Completed Net Sales by Year =
VAR SelectedYear =
    SELECTEDVALUE ( 'Date'[Year] )
VAR CompletedSales =
    CALCULATE (
        [Net Sales],
        Sales[Status] = "COMPLETED",
        'Date'[Year] = SelectedYear
    )
RETURN
    CompletedSales
~~~

Nhận diện các tham chiếu:

- `'Date'` là bảng.
- `'Date'[Year]` là cột.
- `Sales[Status]` là cột.
- `[Net Sales]` là measure.
- `SelectedYear` và `CompletedSales` là biến.
- `"COMPLETED"` là chuỗi văn bản.

Nếu không có đúng một năm trong context, `SELECTEDVALUE` trả BLANK. Trong tình huống đó, điều kiện năm có thể không tạo kết quả như người dùng mong muốn. Có thể bổ sung nhánh kiểm tra:

~~~dax
Completed Net Sales by Year =
VAR SelectedYear =
    SELECTEDVALUE ( 'Date'[Year] )
RETURN
    IF (
        ISBLANK ( SelectedYear ),
        BLANK (),
        CALCULATE (
            [Net Sales],
            Sales[Status] = "COMPLETED",
            'Date'[Year] = SelectedYear
        )
    )
~~~

### 12.2. Measure doanh thu theo nhóm sản phẩm

~~~dax
Beverages Net Sales =
CALCULATE (
    [Net Sales],
    KEEPFILTERS ( Product[Category] = "Beverages" )
)
~~~

Trong biểu thức này:

- `[Net Sales]` là measure cần đánh giá.
- `Product[Category] = "Beverages"` là điều kiện lọc trên cột.
- `KEEPFILTERS` giữ giao của filter hiện tại và filter được áp dụng.

Nếu chỉ muốn measure `[Net Sales]` hoạt động theo category đang đặt trên visual, thường không cần viết measure riêng; relationship từ Product đến Sales đã truyền filter. Chỉ dùng `CALCULATE` khi cần thay đổi hoặc điều khiển filter context có chủ đích.

### 12.3. Kiểm tra doanh thu và ngân sách

~~~dax
Budget Variance =
VAR ActualAmount = [Net Sales]
VAR BudgetAmount = [Budget]
RETURN
    ActualAmount - BudgetAmount
~~~

~~~dax
Budget Variance % =
DIVIDE (
    [Budget Variance],
    [Budget]
)
~~~

Hai measure này cần cùng filter context về cửa hàng, kỳ và phiên bản ngân sách. Nếu Sales và Budget không được lọc bởi cùng dimension, hãy kiểm tra relationship và khóa trước khi thay đổi công thức.

## 13. Bài tập thực hành độc lập

Một nhóm BI đang xây dựng model bán hàng với bảng Sales và các bảng dimension Date, Product, Store. Sales có các cột:

| Cột | Ý nghĩa |
|---|---|
| `OrderID` | Mã đơn |
| `Qty` | Số lượng trên order line |
| `Unit Price` | Đơn giá |
| `Net Amount` | Doanh thu thuần trên order line |
| `Status` | Trạng thái đơn |

Model có các measure `[Net Sales]`, `[Total Cost]` và `[Budget]`. Người dùng cần xem doanh thu theo cửa hàng, tháng, nhóm sản phẩm và trạng thái đơn.

### Yêu cầu

1. Viết một tham chiếu bảng hợp lệ dùng trong `COUNTROWS`.
2. Viết tham chiếu cột đầy đủ cho Net Amount.
3. Viết measure tổng doanh thu bằng `SUM`.
4. Viết measure lợi nhuận gộp bằng hai measure đã có.
5. Viết điều kiện lọc Status = COMPLETED trong `CALCULATE`.
6. Viết công thức `SUMX` tính Qty × Unit Price theo từng order line.
7. Giải thích khác biệt giữa `VALUES(Product[Category])` và `SELECTEDVALUE(Product[Category])`.
8. Viết một biến scalar lưu `[Net Sales]` rồi trả về giá trị đó.
9. Giải thích vì sao không cần viết `Measures[Net Sales]` nếu measure nằm trong bảng Measures.
10. Nêu cách kiểm tra khi một tham chiếu cột báo lỗi không tìm thấy tên.

### Dữ kiện tự đối chiếu

Giả sử hai order line có:

| Order line | Qty | Unit Price | Net Amount |
|---|---:|---:|---:|
| L001 | 2 | 100 | 200 |
| L002 | 3 | 80 | 240 |

Tổng Qty × Unit Price = 2 × 100 + 3 × 80 = 440. Tổng Net Amount cũng bằng 440 nếu không có chiết khấu, thuế hoặc điều chỉnh khác trong dữ liệu mẫu.

## 14. Bộ kiểm thử nghiệm thu và ghi nhớ

### 14.1. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Tham chiếu bảng Sales trong COUNTROWS | Công thức nhận đúng table |
| **AC-02** | Tham chiếu cột Sales[Net Amount] | IntelliSense nhận đúng cột |
| **AC-03** | Tham chiếu bảng có khoảng trắng | Dùng dấu nháy đơn quanh tên bảng |
| **AC-04** | Tham chiếu cột có khoảng trắng | Tên cột nằm trong ngoặc vuông |
| **AC-05** | Gọi measure Net Sales | Dùng `[Net Sales]` |
| **AC-06** | Measure đặt trong Home table Measures | Không dùng `Measures[Net Sales]` |
| **AC-07** | Dùng chuỗi Status | Đặt giá trị text trong dấu nháy kép |
| **AC-08** | Dùng biến CurrentSales | Gọi tên biến không có ngoặc vuông |
| **AC-09** | SUM nhận đối số là bảng | Phát hiện sai kiểu đối số |
| **AC-10** | COUNTROWS nhận đối số là cột | Phát hiện sai kiểu đối số |
| **AC-11** | Tham chiếu cột trong measure có nhiều dòng | Dùng phép tổng hợp hoặc scalar hóa đúng nghiệp vụ |
| **AC-12** | Calculated column Qty × Unit Price | Tính đúng theo từng dòng |
| **AC-13** | SUMX tính Qty × Unit Price | Tổng đúng qua tất cả dòng trong context |
| **AC-14** | RELATED lấy Product[Category] | Relationship và phía one hợp lệ |
| **AC-15** | SELECTEDVALUE với một category | Trả category duy nhất |
| **AC-16** | SELECTEDVALUE với nhiều category | Trả alternate result hoặc BLANK |
| **AC-17** | VALUES(Product[Category]) | Trả table expression |
| **AC-18** | Measure lồng measure | Kết quả đúng trong filter context |
| **AC-19** | CALCULATE lọc năm | Measure được đánh giá trong năm đã chọn |
| **AC-20** | Biến lưu measure trước CALCULATE | Hiểu biến giữ giá trị tại context khai báo |
| **AC-21** | Đổi tên cột trong model | Kiểm tra và cập nhật các biểu thức phụ thuộc |
| **AC-22** | Tên bảng/cột sai | Dùng Model view và IntelliSense để xác định |
| **AC-23** | Measure Sales vs Budget | Hai measure cùng phạm vi cửa hàng, tháng và version |
| **AC-24** | Tổng Qty × Unit Price của hai dòng mẫu | Kết quả 440 |

Mỗi ca nên ghi công thức, model snapshot, filter context, kết quả kỳ vọng, kết quả thực tế và PASS/FAIL. Với measure, hãy kiểm tra ít nhất ở tổng toàn bộ, theo một cửa hàng và theo một tháng để phát hiện lỗi context.

### 14.2. Checklist trước khi lưu công thức

| Kiểm tra | Điều kiện đạt |
|---|---|
| **Object type** | Biết đối tượng đang tham chiếu là bảng, cột hay measure |
| **Table name** | Đúng tên và có nháy đơn khi cần |
| **Column name** | Nằm trong ngoặc vuông và thuộc đúng bảng |
| **Measure name** | Gọi bằng `[Measure Name]` |
| **Variable name** | Gọi trực tiếp, không dùng ngoặc vuông |
| **String literal** | Dùng dấu nháy kép |
| **Function signature** | Đối số đúng kiểu table, column hoặc scalar |
| **Context** | Xác định row context và filter context |
| **Relationship** | Cột dimension truyền filter đến fact đúng |
| **Business meaning** | Phép tổng hợp đúng grain, đơn vị và định nghĩa KPI |
| **Validation** | Công thức khớp dữ liệu mẫu và kết quả nguồn |

### 14.3. Ghi nhớ

Trong DAX, bảng, cột và measure là những loại đối tượng khác nhau. Tham chiếu bảng thường được dùng làm đối số cho hàm nhận table expression; tham chiếu cột thường viết theo dạng `Table[Column]`; measure được gọi bằng tên trong ngoặc vuông như `[Net Sales]`. Tên bảng có khoảng trắng hoặc ký tự cần phân định được bao quanh bằng dấu nháy đơn, còn chuỗi văn bản dùng dấu nháy kép.

Một tham chiếu cột không tự động là một giá trị đơn. Trong calculated column hoặc iterator, row context xác định dòng hiện tại; trong measure, filter context xác định tập dữ liệu được tính và cột thường cần phép tổng hợp như SUM, MIN, MAX hoặc SELECTEDVALUE. Measure có thể gọi measure khác; biến được gọi bằng tên trực tiếp và giữ giá trị tại context nơi khai báo.

**Trước khi sửa một công thức DAX, hãy xác định kiểu đối tượng mà hàm đang cần, kiểm tra cú pháp tham chiếu và xác nhận context.** Khi bảng, cột, measure và biến được phân biệt rõ, công thức dễ đọc, dễ kiểm thử và ít lỗi hơn.
