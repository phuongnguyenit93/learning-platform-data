# Tham chiếu bước trước và tên cột có khoảng trắng trong biểu thức M

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Đọc cấu trúc truy vấn M với `let`, các bước biến đổi và `in`.
2. Tham chiếu chính xác một bước trước đó, kể cả khi tên bước có khoảng trắng hoặc ký tự đặc biệt.
3. Truy cập cột có khoảng trắng, dấu ngoặc hoặc dấu câu bằng cú pháp quoted identifier trong biểu thức M.
4. Phân biệt tên bước, tên cột dạng identifier và tên cột dạng chuỗi văn bản truyền vào hàm.
5. Sửa lỗi tham chiếu do sai tên, sai chữ hoa/thường, thiếu bước hoặc nhầm identifier với string.
6. Xây dựng truy vấn Power Query có thể đọc, bảo trì và đối soát trong quy trình báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Mỗi bước trong Power Query là một biểu thức có tên

Power Query sử dụng ngôn ngữ **M** để mô tả quá trình lấy dữ liệu và biến đổi dữ liệu. Một truy vấn thường có dạng:

~~~powerquery
let
    Source = ...,
    #"Changed Type" = ...,
    #"Filtered Rows" = ...
in
    #"Filtered Rows"
~~~

Hai phần chính:

- `let` khai báo các bước (bindings). Mỗi bước có tên và biểu thức tạo ra giá trị của bước đó.
- `in` chỉ định giá trị cuối cùng mà truy vấn trả về.

Ví dụ, `Source` đọc bảng nguồn, `#"Changed Type"` đổi kiểu dữ liệu, `#"Filtered Rows"` lọc các dòng cần thiết. Bước sau tham chiếu bước trước để tiếp tục biến đổi.

### 1.1. Một bước không phải là một lệnh độc lập chạy theo kiểu macro

M mô tả một chuỗi biểu thức có quan hệ phụ thuộc. Một bước có thể dùng kết quả của bước trước, nhưng về cú pháp phải tham chiếu đúng tên:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="SalesRaw"]}[Content],
    #"Changed Type" = Table.TransformColumnTypes(
        Source,
        {{"Qty", Int64.Type}}
    ),
    #"Filtered Rows" = Table.SelectRows(
        #"Changed Type",
        each [Qty] > 0
    )
in
    #"Filtered Rows"
~~~

Ở đây:

1. `Source` là bước đầu tiên.
2. `#"Changed Type"` nhận bảng từ `Source`.
3. `#"Filtered Rows"` nhận bảng từ `#"Changed Type"`.
4. `in #"Filtered Rows"` trả kết quả của bước cuối.

Power Query Editor thường tạo các bước trong **Applied Steps** và tự điền tham chiếu khi người dùng thao tác bằng giao diện. Khi sửa trong Formula Bar hoặc Advanced Editor, người viết cần dùng đúng tên bước.

## 2. Cú pháp tham chiếu bước trước

### 2.1. Tên bước đơn giản

Nếu tên bước là một identifier đơn giản, có thể tham chiếu trực tiếp:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="SalesRaw"]}[Content],
    Filtered = Table.SelectRows(Source, each [Qty] > 0)
in
    Filtered
~~~

`Source` và `Filtered` không có khoảng trắng hay ký tự đặc biệt nên không cần quoted identifier.

### 2.2. Tên bước có khoảng trắng hoặc ký tự đặc biệt

Tên bước như **Changed Type**, **Filtered Rows**, **Added Custom** cần được viết dưới dạng quoted identifier:

~~~powerquery
#"Changed Type"
#"Filtered Rows"
#"Added Custom"
~~~

Ví dụ:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="SalesRaw"]}[Content],
    #"Changed Type" = Table.TransformColumnTypes(
        Source,
        {{"Qty", Int64.Type}}
    ),
    #"Filtered Rows" = Table.SelectRows(
        #"Changed Type",
        each [Qty] > 0
    ),
    #"Added Custom" = Table.AddColumn(
        #"Filtered Rows",
        "Line Amount",
        each [Qty] * [UnitPrice],
        Currency.Type
    )
in
    #"Added Custom"
~~~

**`#"Changed Type"` là một tên bước (identifier), không phải chuỗi văn bản.** Dấu `#` cùng cặp dấu ngoặc kép tạo cú pháp quoted identifier của M.

### 2.3. Dấu phẩy giữa các bước và biểu thức in

Trong khối `let`:

- Mỗi binding có dạng `TênBước = BiểuThức`.
- Các binding được phân cách bằng dấu phẩy.
- Binding cuối cùng đứng ngay trước `in` không cần dấu phẩy.
- `in` phải trả về một binding đã được định nghĩa hoặc một biểu thức hợp lệ.

Ví dụ đúng:

~~~powerquery
let
    Source = SomeSource,
    #"Changed Type" = SomeTransformation(Source),
    #"Filtered Rows" = SomeFilter(#"Changed Type")
in
    #"Filtered Rows"
~~~

Nếu thiếu dấu phẩy giữa `Source` và `#"Changed Type"`, M không thể phân tích cấu trúc `let`. Nếu `in` trỏ tới một tên chưa được khai báo, truy vấn báo lỗi tham chiếu.

## 3. Truy cập tên cột có khoảng trắng

Trong biểu thức xử lý từng dòng, Power Query thường dùng cú pháp field access:

- Cột có tên đơn giản: `[Qty]`, `[Store]`, `[Amount]`.
- Cột có khoảng trắng, dấu ngoặc hoặc dấu câu: `[#"Unit Price (VND)"]`, `[#"Order ID"]`, `[#"Discount Amount (VND)"]`.

Ví dụ:

~~~powerquery
each [Qty] * [#"Unit Price (VND)"]
~~~

`each` tạo hàm ngắn nhận một dòng (record) làm đầu vào. Biểu thức `[Qty]` lấy trường Qty của dòng hiện tại; `[#"Unit Price (VND)"]` lấy trường có tên chứa khoảng trắng và dấu ngoặc.

### 3.1. Vì sao không viết [Unit Price (VND)]?

Trong cú pháp field access, phần tên trường phải là identifier hợp lệ. Tên `Unit Price (VND)` có khoảng trắng và dấu ngoặc nên cần quoted identifier:

~~~powerquery
[#"Unit Price (VND)"]
~~~

Các cách sau không tương đương:

| Cách viết | Ý nghĩa/kết quả |
|---|---|
| `[Qty]` | Đúng với cột tên Qty |
| `[#"Unit Price (VND)"]` | Đúng với cột có tên chứa khoảng trắng và dấu ngoặc |
| `[Unit Price (VND)]` | Sai cú pháp field identifier |
| `["Unit Price (VND)"]` | Không phải cú pháp quoted identifier của M |
| `"Unit Price (VND)"` | Chuỗi văn bản; dùng trong tham số hàm, không phải field access |

### 3.2. Cột có dấu câu hoặc bắt đầu bằng số

Quy tắc tương tự áp dụng với các tên như:

~~~powerquery
[#"Gross Margin %"]
[#"Order-Date"]
[#"2026 Target"]
[#"Region/Store"]
~~~

Nếu có thể thiết kế nguồn mới, tên cột đơn giản như `GrossMarginPct`, `OrderDate`, `Target2026` thường dễ viết và bảo trì hơn. Nhưng khi nguồn đã được chuẩn hóa theo nhãn nghiệp vụ có khoảng trắng, quoted identifier cho phép tham chiếu mà không cần đổi tên cột.

## 4. Phân biệt ba dạng tên trong M

Đây là phần quan trọng nhất khi đọc hoặc sửa biểu thức.

| Ngữ cảnh | Ví dụ | Cách viết |
|---|---|---|
| Tên bước có khoảng trắng | Changed Type | `#"Changed Type"` |
| Tên cột trong một dòng | Unit Price (VND) | `[#"Unit Price (VND)"]` |
| Tên cột truyền vào hàm | Unit Price (VND) | `"Unit Price (VND)"` |

Ví dụ cùng một tên cột xuất hiện trong hai cú pháp:

~~~powerquery
Table.AddColumn(
    #"Changed Type",
    "Net Revenue (VND)",
    each [Qty] * [#"Unit Price (VND)"],
    Currency.Type
)
~~~

Giải thích:

- `#"Changed Type"` là bảng đầu vào lấy từ bước trước.
- `"Net Revenue (VND)"` là chuỗi tên cột mới mà `Table.AddColumn` sẽ tạo.
- `[#"Unit Price (VND)"]` là cách lấy giá trị cột từ dòng hiện tại.
- `Currency.Type` là kiểu dữ liệu của cột mới.

Đừng thay tất cả tên cột bằng quoted identifier trong mọi ngữ cảnh. Hàm như `Table.AddColumn`, `Table.SelectColumns`, `Table.RenameColumns`, `Table.TransformColumnTypes` và `Table.Group` thường nhận **tên cột dưới dạng chuỗi** trong danh sách tham số.

## 5. Ví dụ nghiệp vụ: tính doanh thu thuần theo cửa hàng

### 5.1. Bảng dữ liệu nguồn

Giả sử Excel có Table tên `SalesRaw`, mỗi dòng là một đơn hàng. Dữ liệu minh họa:

| Order ID | Order Date | Store Name | Qty | Unit Price (VND) | Discount Amount (VND) |
|---|---|---|---:|---:|---:|
| S001 | 01/11/2026 | North | 2 | 120.000 | 10.000 |
| S002 | 02/11/2026 | South | 1 | 350.000 | 0 |
| S003 | 03/11/2026 | North | 3 | 80.000 | 20.000 |
| S004 | 04/11/2026 | South | 1 | 600.000 | 50.000 |

Quy tắc:

`Net Revenue (VND) = Qty × Unit Price (VND) − Discount Amount (VND)`

Tính từng dòng:

| Order ID | Phép tính | Net Revenue (VND) |
|---|---|---:|
| S001 | 2 × 120.000 − 10.000 | **230.000** |
| S002 | 1 × 350.000 − 0 | **350.000** |
| S003 | 3 × 80.000 − 20.000 | **220.000** |
| S004 | 1 × 600.000 − 50.000 | **550.000** |
| **Tổng** | | **1.350.000** |

Tổng theo cửa hàng:

- North: 230.000 + 220.000 = **450.000 VND**.
- South: 350.000 + 550.000 = **900.000 VND**.

### 5.2. Truy vấn M hoàn chỉnh

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="SalesRaw"]}[Content],

    #"Changed Type" = Table.TransformColumnTypes(
        Source,
        {
            {"Order ID", type text},
            {"Order Date", type date},
            {"Store Name", type text},
            {"Qty", Int64.Type},
            {"Unit Price (VND)", Currency.Type},
            {"Discount Amount (VND)", Currency.Type}
        },
        "vi-VN"
    ),

    #"Added Net Revenue" = Table.AddColumn(
        #"Changed Type",
        "Net Revenue (VND)",
        each
            [Qty] * [#"Unit Price (VND)"]
            - [#"Discount Amount (VND)"],
        Currency.Type
    ),

    #"Filtered Valid Orders" = Table.SelectRows(
        #"Added Net Revenue",
        each
            [#"Order ID"] <> null
            and Text.Trim([#"Order ID"]) <> ""
            and [#"Order Date"] <> null
    ),

    #"Grouped by Store" = Table.Group(
        #"Filtered Valid Orders",
        {"Store Name"},
        {
            {
                "Net Revenue Total (VND)",
                each List.Sum([#"Net Revenue (VND)"]),
                Currency.Type
            },
            {
                "Order Count",
                each Table.RowCount(_),
                Int64.Type
            }
        }
    )
in
    #"Grouped by Store"
~~~

### 5.3. Đọc truy vấn theo quan hệ bước

| Bước | Đầu vào | Công việc | Điểm cần chú ý |
|---|---|---|---|
| `Source` | Excel Table SalesRaw | Đọc dữ liệu nguồn | Tên Table là chuỗi `"SalesRaw"` |
| `#"Changed Type"` | `Source` | Chuyển kiểu cho từng cột | Tên cột trong danh sách là chuỗi |
| `#"Added Net Revenue"` | `#"Changed Type"` | Tạo doanh thu thuần | Field access dùng `[#"Unit Price (VND)"]` |
| `#"Filtered Valid Orders"` | `#"Added Net Revenue"` | Loại dòng thiếu mã hoặc ngày | `[#"Order ID"]` là field access |
| `#"Grouped by Store"` | `#"Filtered Valid Orders"` | Tổng hợp theo cửa hàng | Tên nhóm và tên cột đầu ra là chuỗi |
| `in` | `#"Grouped by Store"` | Trả kết quả cuối | Dùng đúng tên bước có quoted identifier |

### 5.4. Kết quả dự kiến

| Store Name | Net Revenue Total (VND) | Order Count |
|---|---:|---:|
| North | **450.000** | 2 |
| South | **900.000** | 2 |
| **Tổng đối soát** | **1.350.000** | **4** |

Kết quả tổng hợp phải khớp với tổng từng dòng trước khi nạp vào mô hình dữ liệu hoặc dùng trong báo cáo Excel, Power BI, Tableau hoặc Looker.

## 6. Tên cột trong các hàm Table.* thường là chuỗi

Không phải mọi vị trí xuất hiện tên cột đều dùng `[#"Column Name"]`. Nhiều hàm nhận tên cột dưới dạng text.

### 6.1. Chọn cột: Table.SelectColumns

~~~powerquery
Table.SelectColumns(
    Source,
    {"Order ID", "Store Name", "Unit Price (VND)"}
)
~~~

Danh sách tên cột là các chuỗi văn bản. Không viết `[#"Order ID"]` trong danh sách này vì chưa ở ngữ cảnh record của từng dòng.

### 6.2. Đổi tên cột: Table.RenameColumns

~~~powerquery
Table.RenameColumns(
    Source,
    {
        {"Unit Price", "Unit Price (VND)"},
        {"Store", "Store Name"}
    }
)
~~~

Sau khi đổi tên, biểu thức truy cập cột mới phải dùng tên mới:

~~~powerquery
[#"Unit Price (VND)"]
~~~

Nếu một bước sau vẫn dùng `[Unit Price]`, M sẽ không tìm thấy trường đó.

### 6.3. Đổi kiểu: Table.TransformColumnTypes

~~~powerquery
Table.TransformColumnTypes(
    Source,
    {
        {"Order ID", type text},
        {"Unit Price (VND)", Currency.Type},
        {"Order Date", type date}
    },
    "vi-VN"
)
~~~

Tên cột là chuỗi; kiểu dữ liệu là giá trị kiểu M như `type text`, `type date`, `Int64.Type` hoặc `Currency.Type`.

### 6.4. Nhóm dữ liệu: Table.Group

~~~powerquery
Table.Group(
    Source,
    {"Store Name"},
    {
        {
            "Net Revenue Total (VND)",
            each List.Sum([#"Net Revenue (VND)"]),
            Currency.Type
        }
    }
)
~~~

Ở đây:

- `"Store Name"` là tên cột khóa nhóm dạng chuỗi.
- `"Net Revenue Total (VND)"` là tên cột đầu ra dạng chuỗi.
- `[#"Net Revenue (VND)"]` truy cập cột doanh thu trong bảng con của nhóm để tính tổng.

## 7. Khi tên cột được lưu trong một biến

Khi xây dựng hàm dùng lại cho nhiều cột, tên trường có thể được lưu trong biến. Khi đó, dùng `Record.Field` hoặc `Record.FieldOrDefault`:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="SalesRaw"]}[Content],
    columnName = "Unit Price (VND)",
    #"Added Selected Value" = Table.AddColumn(
        Source,
        "Selected Value",
        each Record.Field(_, columnName),
        type any
    )
in
    #"Added Selected Value"
~~~

`_` là dòng hiện tại (record) trong hàm `each`. `Record.Field(_, columnName)` lấy trường có tên được lưu trong biến `columnName`.

Nếu trường có thể không tồn tại và muốn trả giá trị mặc định:

~~~powerquery
Record.FieldOrDefault(_, columnName, null)
~~~

Điều này hữu ích khi xử lý nhiều tệp có schema gần giống nhau. Tuy nhiên, không nên dùng mặc định null để che giấu việc nguồn thiếu một cột bắt buộc. Với trường KPI bắt buộc, cần kiểm tra schema và phát cảnh báo rõ ràng.

## 8. Lỗi tham chiếu thường gặp

| Biểu hiện | Nguyên nhân | Cách sửa |
|---|---|---|
| Không nhận diện `Changed Type` | Tên bước có khoảng trắng nhưng thiếu quoted identifier | Dùng `#"Changed Type"` |
| Không tìm thấy field `Unit Price (VND)` | Dùng `[Unit Price (VND)]` thay vì quoted field identifier | Dùng `[#"Unit Price (VND)"]` |
| Không tìm thấy tên bước | Bước đã đổi tên hoặc viết sai | Kiểm tra Applied Steps và dùng đúng tên hiện tại |
| Truy vấn lỗi tại `in` | `in` trỏ tới tên không tồn tại hoặc trả sai biểu thức | Trả về binding cuối hợp lệ |
| Lỗi cú pháp trong `let` | Thiếu dấu phẩy giữa các binding hoặc đặt dấu phẩy sai | Kiểm tra dấu phẩy ở cuối từng bước |
| Cột không tồn tại sau RenameColumns | Bước sau vẫn dùng tên cột cũ | Cập nhật mọi field access và danh sách tên cột |
| Sai kết quả sau đổi tên | Tham chiếu một cột khác có tên gần giống | Kiểm tra chính tả, khoảng trắng và chữ hoa/thường |
| Dùng chuỗi thay cho bước | Viết `"Changed Type"` thay vì `#"Changed Type"` | Dùng quoted identifier để tham chiếu bước |
| Dùng field access thay cho tham số tên cột | Viết `[#"Store Name"]` trong danh sách `Table.SelectColumns` | Dùng chuỗi `"Store Name"` |

### 8.1. Phân biệt lỗi thiếu field và lỗi sai kiểu

Lỗi thiếu field thường xảy ra khi:

- Tên cột bị đổi hoặc xóa ở bước trước.
- Tên cột có khoảng trắng đầu/cuối không như dự kiến.
- Một tệp trong thư mục nguồn có schema khác.
- Biểu thức dùng sai tên hoặc sai chữ hoa/thường.

Lỗi sai kiểu xảy ra khi field có tồn tại nhưng giá trị không chuyển được sang kiểu đích, ví dụ `"không rõ"` trong cột số. Hai loại lỗi cần cách xử lý khác nhau: kiểm tra schema cho lỗi thiếu field; kiểm tra giá trị và locale cho lỗi chuyển kiểu.

### 8.2. Kiểm tra tên cột đang có

Có thể xem danh sách tên cột của một bước:

~~~powerquery
Table.ColumnNames(#"Changed Type")
~~~

Hoặc kiểm tra cột bắt buộc:

~~~powerquery
Table.HasColumns(
    #"Changed Type",
    {"Order ID", "Unit Price (VND)", "Discount Amount (VND)"}
)
~~~

`Table.HasColumns` trả về true/false. Có thể dùng để kiểm tra schema trước khi chạy biến đổi phức tạp. Nếu thiếu cột bắt buộc, nên phát lỗi có nội dung rõ thay vì tiếp tục với dữ liệu thiếu.

## 9. Quy tắc đặt tên bước để dễ bảo trì

Tên mặc định như `Changed Type1`, `Added Custom2` có thể khó hiểu khi truy vấn dài. Nên đặt tên theo mục đích:

- `#"Promoted Headers"`
- `#"Typed Source Columns"`
- `#"Filtered Valid Orders"`
- `#"Added Net Revenue"`
- `#"Grouped by Store"`
- `#"Sorted by Revenue"`

Một số nguyên tắc:

1. Dùng tên ngắn nhưng mô tả được hành động.
2. Giữ quy tắc nhất quán giữa các truy vấn trong cùng dự án.
3. Không dùng cùng một tên cho hai bước.
4. Khi đổi tên một bước, kiểm tra mọi bước phía sau đang tham chiếu nó.
5. Với cột nghiệp vụ có khoảng trắng, dùng quoted identifier khi truy cập trong biểu thức.
6. Nếu có quyền thiết kế schema nguồn, cân nhắc tên kỹ thuật ổn định; giữ tên hiển thị thân thiện ở lớp báo cáo.

Tên bước là tên biến trong môi trường `let`, còn tên cột là tên field trong record/table. Hai loại có cú pháp tham chiếu khác nhau, dù cùng có thể chứa khoảng trắng.

## 10. Quy trình đọc và sửa truy vấn M

Khi nhận một truy vấn khó hiểu hoặc báo lỗi:

1. Mở **Advanced Editor** và xác định khối `let` cùng biểu thức `in`.
2. Đọc từ `Source` xuống dưới, ghi lại tên từng bước.
3. Với mỗi bước, xác định bảng đầu vào được lấy từ binding nào.
4. Kiểm tra các tên có khoảng trắng: bước phải dùng `#"Changed Type"`; field access phải dùng `[#"Column Name"]`.
5. Xem các hàm Table.* đang nhận tên cột dạng chuỗi hay đang truy cập giá trị của dòng.
6. Kiểm tra tên cột trước và sau các bước RenameColumns/SelectColumns.
7. Đối chiếu kết quả của từng bước trong Applied Steps, không chỉ nhìn kết quả cuối.
8. Sau khi sửa, kiểm tra số dòng, kiểu cột, tổng tiền và các khóa quan trọng.

Không sửa nhiều bước cùng lúc khi chưa biết bước nào gây lỗi. Có thể chọn từng bước trong Applied Steps để xác định thời điểm tên cột hoặc kiểu dữ liệu thay đổi.

## 11. Checklist trước khi dùng truy vấn trong báo cáo

### Cú pháp và tham chiếu

- [ ] `let` có đầy đủ binding và dấu phẩy phân cách.
- [ ] `in` trả về đúng bước cuối.
- [ ] Tên bước có khoảng trắng được tham chiếu bằng `#"..."`.
- [ ] Tên cột có khoảng trắng trong row context được tham chiếu bằng `[#"Column Name"]`.
- [ ] Tên cột truyền vào hàm Table.* được viết thành chuỗi.
- [ ] Không còn tham chiếu tới tên bước hoặc tên cột cũ.

### Chất lượng và logic nghiệp vụ

- [ ] Kiểu dữ liệu được xác định đúng.
- [ ] Các trường bắt buộc tồn tại trước khi biến đổi.
- [ ] Giá trị null và lỗi được xử lý theo quy tắc, không tự thay bằng 0.
- [ ] Phép tính doanh thu dùng đúng đơn giá, số lượng và chiết khấu.
- [ ] Mức hạt trước/sau Group By được xác nhận.
- [ ] Tổng sau biến đổi khớp tổng đối soát độc lập.

### Bảo trì

- [ ] Tên bước thể hiện mục đích.
- [ ] Các bước được chia nhỏ theo chức năng.
- [ ] Tên cột có dấu câu/khoảng trắng được viết nhất quán.
- [ ] Có thể xác định nhanh bước gây lỗi trong Applied Steps.

## 12. Bài thực hành: tham chiếu bước và cột trong truy vấn doanh thu

Một Excel Table tên `OrdersRaw` có các cột:

| Order ID | Store Name | Qty | Unit Price (VND) | Discount Amount (VND) |
|---|---|---:|---:|---:|
| O201 | East | 2 | 100.000 | 5.000 |
| O202 | West | 1 | 250.000 | 0 |
| O203 | East | 3 | 80.000 | 10.000 |
| O204 | West | 2 | 120.000 | 20.000 |
| O205 | Central | 1 | 400.000 | 40.000 |

Mỗi dòng là một đơn hàng. Các giá trị số đã ở kiểu Number/Currency; không có dòng thiếu trường. Công thức:

`Net Revenue (VND) = Qty × Unit Price (VND) − Discount Amount (VND)`

**Yêu cầu:**

1. Viết các bước `Source`, `#"Changed Type"`, `#"Added Net Revenue"` và `#"Grouped by Store"` trong một truy vấn M.
2. Dùng đúng field access cho `Order ID`, `Store Name`, `Unit Price (VND)` và `Discount Amount (VND)`.
3. Dùng chuỗi tên cột khi gọi `Table.TransformColumnTypes`, `Table.AddColumn` và `Table.Group`.
4. Giải thích vì sao `#"Changed Type"` khác `"Changed Type"`.
5. Nêu cách tham chiếu cột nếu tên `Unit Price (VND)` được lưu trong biến `columnName`.
6. Tính tổng doanh thu theo cửa hàng và tổng toàn bộ.

### Gợi ý tự đối chiếu

- O201: 2 × 100.000 − 5.000 = **195.000 VND**.
- O202: 1 × 250.000 − 0 = **250.000 VND**.
- O203: 3 × 80.000 − 10.000 = **230.000 VND**.
- O204: 2 × 120.000 − 20.000 = **220.000 VND**.
- O205: 1 × 400.000 − 40.000 = **360.000 VND**.
- East = 195.000 + 230.000 = **425.000 VND**.
- West = 250.000 + 220.000 = **470.000 VND**.
- Central = **360.000 VND**.
- Tổng = **1.255.000 VND**.
- Trong row context, dùng `[#"Unit Price (VND)"]`; khi truyền tên cột cho hàm, dùng chuỗi `"Unit Price (VND)"`; nếu tên được lưu trong biến, dùng `Record.Field(_, columnName)`.
- `#"Changed Type"` là quoted identifier tham chiếu binding; `"Changed Type"` là text literal.

## Ghi nhớ

**Tên bước và tên cột có thể chứa khoảng trắng, nhưng cú pháp tham chiếu phụ thuộc vào ngữ cảnh.** Trong `let`, tham chiếu bước có tên phức tạp bằng `#"Step Name"`; trong biểu thức của từng dòng, truy cập cột bằng `[#"Column Name"]`; khi truyền tên cột cho hàm Table.*, dùng chuỗi `"Column Name"`. Giữ đúng quan hệ bước trước, tên cột sau mỗi lần đổi tên và biểu thức `in` cuối cùng sẽ giúp truy vấn M dễ đọc, dễ sửa và tạo dữ liệu đáng tin cậy cho báo cáo BUSINESS_INTELLIGENCE.
