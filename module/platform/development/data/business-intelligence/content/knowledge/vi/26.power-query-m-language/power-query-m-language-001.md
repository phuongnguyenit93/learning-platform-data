# Đọc cấu trúc let và in trong Advanced Editor

## 1. Advanced Editor hiển thị điều gì?

Trong Power Query, mỗi truy vấn (query) được mô tả bằng ngôn ngữ **M**. Khi thao tác qua giao diện, người dùng chọn nguồn, đổi kiểu dữ liệu, lọc dòng, đổi tên cột hoặc thêm cột tính toán. Power Query ghi các thao tác đó thành những biểu thức M và xếp chúng thành các bước trong **Applied Steps**.

**Advanced Editor** hiển thị toàn bộ biểu thức M của query. Đây là nơi người làm BI có thể:

- Đọc nguồn dữ liệu và các bước biến đổi đang chạy.
- Hiểu bước sau tham chiếu kết quả của bước nào.
- Đổi tên bước, chỉnh tham số hoặc sửa logic.
- Thêm bước M mà giao diện không tạo thuận tiện.
- Kiểm tra biểu thức cuối cùng mà query trả về.

Một query Power Query thường có cấu trúc:

~~~powerquery
let
    StepOne = ExpressionOne,
    StepTwo = ExpressionTwo,
    StepThree = ExpressionThree
in
    StepThree
~~~

Hai từ khóa **let** và **in** tạo nên khung chính:

- **let** bắt đầu phần khai báo các binding (tên bước gắn với biểu thức).
- Mỗi binding có dạng **TênBước = BiểuThức**.
- Dấu phẩy phân cách các binding.
- **in** kết thúc phần khai báo và chỉ ra biểu thức kết quả mà query trả về.

Trong query xử lý báo cáo, biểu thức sau **in** thường là tên bước cuối cùng, nhưng không bắt buộc phải như vậy. Nó có thể là một biểu thức M khác, miễn là kết quả phù hợp với mục đích sử dụng.

Bài thuộc chương **Ngôn ngữ M trong Power Query** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật bằng Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Mở Advanced Editor trong Excel hoặc Power BI Desktop và nhận diện cấu trúc query M.
2. Giải thích vai trò của **let**, binding, dấu phẩy và **in**.
3. Đọc một chuỗi bước và xác định bước nào tham chiếu kết quả của bước nào.
4. Phân biệt tên bước, biểu thức, giá trị và biểu thức kết quả.
5. Đọc identifier thông thường và identifier có dấu cách như **#"Changed Type"**.
6. Hiểu cách dùng dấu ngoặc tròn, ngoặc vuông và ngoặc nhọn trong các biểu thức M phổ biến.
7. Chỉnh sửa query theo từng bước và tìm lỗi cú pháp thường gặp.
8. Viết một query hoàn chỉnh, dễ đọc và có thể duy trì trong quy trình báo cáo BI.

## 2. Mở Advanced Editor

### 2.1. Trong Excel

Tùy phiên bản Excel, thực hiện theo luồng phổ biến:

1. Chọn **Data → Get Data** để tạo query hoặc **Data → Queries & Connections** để mở query hiện có.
2. Mở query bằng **Edit** để vào Power Query Editor.
3. Trên ribbon **Home**, chọn **Advanced Editor**.
4. Đọc hoặc chỉnh sửa nội dung M.
5. Chọn **Done** để xác nhận thay đổi; nếu có lỗi cú pháp, Power Query hiển thị thông báo để sửa.

Trong Excel, kết quả query có thể được nạp thành Table trên worksheet, chỉ tạo connection hoặc đưa vào Excel Data Model tùy cấu hình Load.

### 2.2. Trong Power BI Desktop

1. Mở file PBIX.
2. Chọn **Home → Transform data** để mở Power Query Editor.
3. Chọn query cần kiểm tra ở Queries pane.
4. Chọn **Home → Advanced Editor**.
5. Xem hoặc chỉnh sửa M code rồi chọn **Done**.

Trong Power BI Desktop, query được bật **Enable Load** có thể đưa kết quả vào semantic model khi áp dụng thay đổi. Query trung gian có thể tắt Enable Load nếu chỉ được query khác tham chiếu.

### 2.3. Advanced Editor và Formula Bar khác nhau

| Thành phần | Nội dung hiển thị | Khi dùng |
|---|---|---|
| **Formula Bar** | Biểu thức của bước đang chọn trong Applied Steps. | Xem nhanh hoặc chỉnh sửa một bước. |
| **Advanced Editor** | Toàn bộ biểu thức M của query, từ nguồn đến kết quả. | Đọc cấu trúc, đổi nhiều bước, thêm logic và kiểm tra dependency. |
| **Applied Steps** | Danh sách bước theo tên, theo thứ tự phụ thuộc. | Chọn, đổi tên, xóa hoặc kiểm tra từng bước qua giao diện. |
| **Data Preview** | Kết quả xem trước của bước đang chọn. | Kiểm tra dữ liệu sau biến đổi. |

Nếu người dùng chỉ cần đổi một điều kiện lọc đơn giản, Formula Bar hoặc giao diện có thể đủ. Khi cần hiểu toàn bộ luồng xử lý, Advanced Editor cho thấy query hoàn chỉnh trong một nơi.

## 3. Cấu trúc let ... in

Cú pháp khái quát:

~~~powerquery
let
    Identifier1 = Expression1,
    Identifier2 = Expression2,
    Identifier3 = Expression3
in
    ResultExpression
~~~

Đọc theo bốn thành phần:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| **let** | Bắt đầu phần khai báo binding. | let |
| Identifier | Tên của một binding/bước. | Source, #"Changed Type" |
| **=** | Gắn tên với biểu thức ở bên phải. | Source = Excel.CurrentWorkbook() |
| **,** | Phân cách binding này với binding tiếp theo. | Dấu phẩy sau biểu thức của Source. |
| **in** | Bắt đầu biểu thức trả về. | in #"Changed Type" |

**Không dùng dấu chấm phẩy để phân cách các binding M.** Trong M, dấu phẩy là dấu phân cách ở cấu trúc **let**. Dấu chấm phẩy thường gặp trong công thức Excel theo locale không phải quy tắc phân cách binding của M.

### 3.1. Một query nhỏ nhất

~~~powerquery
let
    Result = 1 + 2
in
    Result
~~~

Query này có một binding:

- Tên là **Result**.
- Biểu thức là **1 + 2**.
- Phần sau **in** tham chiếu **Result**.
- Kết quả cuối là số **3**.

Query M có thể trả về số, text, logical, list, record hoặc table. Query dùng làm nguồn báo cáo thường trả về table, nhưng bản thân **in** không bắt buộc phải trả table.

### 3.2. Nhiều binding

~~~powerquery
let
    Quantity = 3,
    UnitPrice = 100000,
    LineAmount = Quantity * UnitPrice
in
    LineAmount
~~~

Kết quả là **300000**. Binding **LineAmount** tham chiếu hai binding khác:

1. Đặt tên **Quantity** cho giá trị 3.
2. Đặt tên **UnitPrice** cho giá trị 100000.
3. Tính **LineAmount** bằng tích của hai giá trị.
4. Trả về **LineAmount**.

Tên binding là cách đặt tên cho biểu thức, giúp query dễ đọc và cho phép tái sử dụng kết quả trong những biểu thức khác.

### 3.3. in không phải một bước biến đổi

**in** không tự lọc, đổi kiểu hay tính toán dữ liệu. Nó chỉ chỉ ra **biểu thức kết quả** của toàn bộ let expression.

Ví dụ:

~~~powerquery
let
    Quantity = 3,
    UnitPrice = 100000,
    LineAmount = Quantity * UnitPrice
in
    Quantity
~~~

Kết quả query là **3**, không phải **300000**, vì biểu thức sau **in** là **Quantity**.

Nếu đổi thành:

~~~powerquery
in
    LineAmount
~~~

kết quả là **300000**.

Đây là lỗi dễ gặp khi query có nhiều bước: các binding được viết đúng, nhưng biểu thức sau **in** lại trỏ về bước cũ. Hãy luôn kiểm tra dòng cuối trước khi chọn Done.

## 4. Binding là gì và các bước liên hệ với nhau ra sao?

Trong một **let**, mỗi dòng khai báo có dạng:

~~~powerquery
TenBuoc = BieuThuc
~~~

Binding gồm tên và biểu thức. Trong Power Query, người dùng thường gọi nó là **step** (bước).

Ví dụ:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name = "tblSales"]}[Content],
    FilteredRows = Table.SelectRows(Source, each [TrangThai] = "PAID"),
    SelectedColumns = Table.SelectColumns(
        FilteredRows,
        {"MaGD", "MaSP", "SoLuong", "DonGiaVND"}
    )
in
    SelectedColumns
~~~

Quan hệ giữa các bước:

~~~mermaid
flowchart TD
    A["Source: đọc tblSales"] --> B["FilteredRows: chỉ giữ PAID"]
    B --> C["SelectedColumns: chọn các cột cần dùng"]
    C --> D["in SelectedColumns: kết quả query"]
~~~

- **Source** tạo bảng đầu vào.
- **FilteredRows** dùng bảng **Source**.
- **SelectedColumns** dùng bảng **FilteredRows**.
- **in SelectedColumns** trả về bảng đã lọc và chọn cột.

Tên bước được đặt ở bên trái dấu bằng. Biểu thức bên phải có thể gọi hàm, dùng giá trị, tham chiếu binding trước đó hoặc kết hợp nhiều thành phần.

### 4.1. Tên bước không phải tên hàm

Trong ví dụ:

- **Source** là tên binding do người viết đặt.
- **Excel.CurrentWorkbook** là hàm có sẵn trong M.
- **Table.SelectRows** là hàm có sẵn trong M.
- **FilteredRows** là tên binding khác.
- **each [TrangThai] = "PAID"** là biểu thức hàm rút gọn dùng để kiểm tra từng dòng.

Không cần tạo tên binding trùng tên hàm. Nên đặt tên theo kết quả hoặc mục đích của bước, ví dụ **FilteredPaidRows**, **TypedColumns**, **MergedProduct**.

### 4.2. Bước sau tham chiếu tên bước trước

Ví dụ đúng:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name = "tblSales"]}[Content],
    Filtered = Table.SelectRows(Source, each [TrangThai] = "PAID"),
    Selected = Table.SelectColumns(Filtered, {"MaGD", "MaSP"})
in
    Selected
~~~

Ví dụ sai vì tên được tham chiếu không tồn tại:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name = "tblSales"]}[Content],
    Filtered = Table.SelectRows(Source, each [TrangThai] = "PAID"),
    Selected = Table.SelectColumns(FilterRows, {"MaGD", "MaSP"})
in
    Selected
~~~

Binding được khai báo là **Filtered**, nhưng biểu thức sau lại dùng **FilterRows**. Power Query không tự đoán rằng hai tên này có ý nghĩa giống nhau. Sửa tham chiếu thành **Filtered**.

### 4.3. Tên binding phải nhất quán

M không tự sửa tên sai chính tả. Nếu đổi tên một bước trong Advanced Editor, cần tìm mọi biểu thức khác đang tham chiếu tên cũ, kể cả dòng sau **in**.

Một cách an toàn là đổi tên từ Applied Steps nếu phù hợp; Power Query thường tự cập nhật tham chiếu trong query. Khi sửa trực tiếp M, hãy tìm toàn bộ tên bước cũ và kiểm tra preview sau thay đổi.

## 5. Biểu thức sau dấu bằng có thể là gì?

Mỗi binding gắn một tên với **một biểu thức**. Biểu thức có thể đơn giản hoặc phức tạp:

| Loại biểu thức | Ví dụ | Giá trị/kết quả |
|---|---|---|
| Hằng số | Count = 10 | Số 10. |
| Text | Status = "PAID" | Chuỗi PAID. |
| Logical | IsValid = true | Giá trị đúng. |
| Phép toán | Amount = 2 * 150000 | Số 300000. |
| Gọi hàm | Rows = Table.RowCount(Source) | Số dòng của bảng. |
| Tham chiếu bước | Filtered = Table.SelectRows(Source, ...) | Bảng mới từ Source. |
| Record | Config = [StartDate = #date(2026, 1, 1)] | Record có trường StartDate. |
| List | Codes = {"SP-0001", "SP-0002"} | Danh sách hai mã. |
| Function | Normalize = (x) => Text.Upper(Text.Trim(x)) | Một hàm có thể gọi lại. |

Không phải mọi biểu thức đều là một bước biến đổi bảng. Một binding có thể giữ cấu hình, danh sách, record, hàm hoặc giá trị trung gian. Chỉ biểu thức cuối được chọn sau **in** quyết định kiểu kết quả query.

### 5.1. Gọi hàm và truyền đối số

Ví dụ:

~~~powerquery
let
    Numbers = {10, 20, 30},
    Total = List.Sum(Numbers),
    Average = List.Average(Numbers)
in
    [Total = Total, Average = Average]
~~~

Kết quả là một record có hai trường:

- **Total** bằng 60.
- **Average** bằng 20.

Dòng sau **in** có thể tạo record mới, không nhất thiết trả về tên binding cuối cùng.

### 5.2. Hàm ẩn danh và từ khóa each

Trong M, **each** là cú pháp rút gọn thường dùng để tạo hàm ẩn danh với một tham số ngầm định **_**.

Hai biểu thức sau tương đương trong ngữ cảnh này:

~~~powerquery
each [TrangThai] = "PAID"
~~~

~~~powerquery
(_) => _[TrangThai] = "PAID"
~~~

Ví dụ trong **Table.SelectRows**, hàm được gọi cho từng dòng; **_** đại diện cho record của dòng hiện tại. Vì vậy:

~~~powerquery
Table.SelectRows(Source, each [TrangThai] = "PAID")
~~~

có nghĩa là giữ những dòng có trường **TrangThai** bằng **PAID**.

Không nhầm **each** với một bước đặc biệt của **let**; nó là biểu thức hàm nằm bên trong một binding.

## 6. Hiểu identifier: Source, Changed Type và #"Changed Type"

Tên binding là **identifier**. Identifier đơn giản có thể viết như:

~~~powerquery
let
    Source = 1,
    FilteredRows = Source + 1
in
    FilteredRows
~~~

Khi tên có dấu cách, dấu câu hoặc ký tự cần escape, M có thể dùng **quoted identifier** theo dạng **#"..."**.

Ví dụ:

~~~powerquery
let
    Source = 1,
    #"Added Custom" = Source + 1,
    #"Changed Type" = #"Added Custom" * 2
in
    #"Changed Type"
~~~

### 6.1. Vì sao có dấu # và dấu ngoặc kép?

- **AddedCustom** là identifier đơn giản.
- **#"Added Custom"** là quoted identifier vì tên có khoảng trắng.
- **#** là một phần của cú pháp quoted identifier; không phải ký tự thuộc tên hiển thị của bước.
- Dấu ngoặc kép bao tên identifier; tên được tham chiếu phải viết đúng như khai báo.

Tên do giao diện Power Query sinh ra thường có dạng **#"Changed Type"** hoặc **#"Filtered Rows"** vì giao diện dùng tên bước dễ đọc có khoảng trắng.

### 6.2. Hai cách đặt tên đều hợp lệ

Dùng tên không có khoảng trắng:

~~~powerquery
let
    Source = 10,
    AddedCustom = Source + 5,
    FinalResult = AddedCustom * 2
in
    FinalResult
~~~

Dùng tên có khoảng trắng:

~~~powerquery
let
    Source = 10,
    #"Added Custom" = Source + 5,
    #"Final Result" = #"Added Custom" * 2
in
    #"Final Result"
~~~

Cả hai đều trả về **30**. Chọn một quy ước nhất quán trong cùng dự án; không đổi tên chỉ để làm đẹp nếu chưa cập nhật các tham chiếu.

### 6.3. Phân biệt identifier và text literal

Hai dòng sau không giống nhau:

~~~powerquery
StepName = Source
~~~

~~~powerquery
StepName = "Source"
~~~

- **Source** ở dòng đầu là tham chiếu tới binding tên Source.
- **"Source"** ở dòng sau là chuỗi ký tự gồm sáu chữ cái.

Nếu viết **in "Source"**, query trả về text **Source** chứ không trả về bảng của bước Source.

## 7. Vai trò của dấu phẩy, dấu ngoặc và comment

### 7.1. Dấu phẩy phân cách binding

Đúng:

~~~powerquery
let
    Source = 10,
    Result = Source + 5
in
    Result
~~~

Sai vì thiếu dấu phẩy giữa hai binding:

~~~powerquery
let
    Source = 10
    Result = Source + 5
in
    Result
~~~

Sai vì có dấu phẩy thừa ngay trước **in**:

~~~powerquery
let
    Source = 10,
    Result = Source + 5,
in
    Result
~~~

Dấu phẩy phải phân cách các binding. Không đặt dấu phẩy sau binding cuối cùng trước **in**.

### 7.2. Dấu ngoặc tròn ()

Dùng để gọi hàm và nhóm biểu thức:

~~~powerquery
Table.RowCount(Source)
~~~

~~~powerquery
(Quantity * UnitPrice) - Discount
~~~

### 7.3. Dấu ngoặc vuông []

Dùng để truy cập trường của record hoặc cột trong ngữ cảnh dòng:

~~~powerquery
[ProductCode]
~~~

~~~powerquery
[Quantity] * [UnitPrice]
~~~

Trong biểu thức **each [TrangThai] = "PAID"**, các trường được đọc từ record của dòng hiện tại.

### 7.4. Dấu ngoặc nhọn {}

Dùng để truy cập phần tử theo vị trí trong list hoặc dòng trong table:

~~~powerquery
Numbers{0}
~~~

Lấy phần tử đầu tiên của list vì chỉ số bắt đầu từ 0.

~~~powerquery
Source{0}
~~~

Với một table, biểu thức này lấy dòng đầu tiên dưới dạng record. Có thể lấy trường của record đó bằng:

~~~powerquery
Source{0}[MaGD]
~~~

Đừng nhầm **{0}** với **[MaGD]**: một bên chọn phần tử/dòng theo vị trí, bên kia chọn trường/cột theo tên.

### 7.5. Comment một dòng và nhiều dòng

M hỗ trợ comment:

~~~powerquery
// Comment một dòng

/*
   Comment nhiều dòng.
   Dùng để ghi lý do hoặc giải thích logic.
*/
~~~

Comment không phải binding và không cần dấu phẩy. Dùng comment để giải thích quyết định nghiệp vụ, ví dụ vì sao chỉ PAID được tính vào doanh thu trong một báo cáo cụ thể. Không ghi credential, token hoặc thông tin bí mật vào comment.

## 8. Đọc một query Power Query hoàn chỉnh

Giả sử Excel workbook có Table tên **tblSales** với các cột:

| Cột | Ý nghĩa | Kiểu mong muốn |
|---|---|---|
| MaGD | Mã giao dịch | Text |
| NgayBan | Ngày bán | Date |
| MaSP | Mã sản phẩm | Text |
| SoLuong | Số lượng | Whole Number |
| DonGiaVND | Đơn giá | Currency/Fixed Decimal |
| TrangThai | Trạng thái | Text |

Mục tiêu: đọc Table, đặt kiểu dữ liệu, chuẩn hóa mã sản phẩm, tạo giá trị dòng và giữ lại giao dịch PAID.

### 8.1. M code đầy đủ

~~~powerquery
let
    // 1. Kết nối tới Excel Table có tên tblSales.
    Source = Excel.CurrentWorkbook(){[Name = "tblSales"]}[Content],

    // 2. Đặt kiểu dữ liệu cho từng cột.
    #"Changed Type" = Table.TransformColumnTypes(
        Source,
        {
            {"MaGD", type text},
            {"NgayBan", type date},
            {"MaSP", type text},
            {"SoLuong", Int64.Type},
            {"DonGiaVND", Currency.Type},
            {"TrangThai", type text}
        },
        "vi-VN"
    ),

    // 3. Chuẩn hóa khoảng trắng đầu/cuối và chữ hoa trong mã.
    #"Normalized Product Code" = Table.TransformColumns(
        #"Changed Type",
        {
            {
                "MaSP",
                each if _ = null then null
                     else Text.Upper(Text.Trim(_)),
                type text
            }
        }
    ),

    // 4. Tính giá trị dòng.
    #"Added Line Amount" = Table.AddColumn(
        #"Normalized Product Code",
        "ThanhTienVND",
        each [SoLuong] * [DonGiaVND],
        Currency.Type
    ),

    // 5. Chỉ giữ giao dịch PAID theo quy tắc của ví dụ.
    #"Filtered Paid" = Table.SelectRows(
        #"Added Line Amount",
        each [TrangThai] = "PAID"
    )
in
    #"Filtered Paid"
~~~

M code trên là ví dụ cho một Excel Table đã có đúng tên cột. Nếu tên bảng hoặc header thực tế khác, cần sửa bước Source hoặc danh sách kiểu dữ liệu tương ứng. **Text.Trim** loại khoảng trắng đầu/cuối; nó không tự giải quyết mọi ký tự Unicode ẩn. Quy tắc chuẩn hóa mã phải phù hợp hợp đồng khóa của nguồn.

### 8.2. Đọc từng binding

| Binding | Biểu thức | Vai trò |
|---|---|---|
| Source | Excel.CurrentWorkbook(){[Name = "tblSales"]}[Content] | Lấy nội dung Table. |
| #"Changed Type" | Table.TransformColumnTypes(...) | Đặt kiểu dữ liệu. |
| #"Normalized Product Code" | Table.TransformColumns(...) | Chuẩn hóa mã sản phẩm. |
| #"Added Line Amount" | Table.AddColumn(...) | Thêm cột giá trị dòng. |
| #"Filtered Paid" | Table.SelectRows(...) | Giữ các dòng PAID. |
| in #"Filtered Paid" | Trả về binding cuối. | Kết quả query. |

### 8.3. Giải thích dòng Source

~~~powerquery
Source = Excel.CurrentWorkbook(){[Name = "tblSales"]}[Content],
~~~

Có ba phần:

1. **Excel.CurrentWorkbook()** lấy danh sách các bảng/named item trong workbook hiện tại mà connector hỗ trợ.
2. **{[Name = "tblSales"]}** chọn record có trường Name bằng tblSales.
3. **[Content]** lấy trường Content chứa dữ liệu của Table.

Dòng này trả về table dữ liệu. Nếu không tồn tại Table tên tblSales, query sẽ báo lỗi ở bước Source. Tên Excel Table phải khớp chính xác với tên đang dùng.

### 8.4. Giải thích bước đổi kiểu

~~~powerquery
#"Changed Type" = Table.TransformColumnTypes(
    Source,
    {
        {"MaGD", type text},
        {"NgayBan", type date},
        {"MaSP", type text},
        {"SoLuong", Int64.Type},
        {"DonGiaVND", Currency.Type},
        {"TrangThai", type text}
    },
    "vi-VN"
),
~~~

- Đối số đầu tiên là table đầu vào **Source**.
- Đối số thứ hai là list các cặp **{TênCột, KiểuDữLiệu}**.
- Đối số culture **"vi-VN"** hướng dẫn cách diễn giải giá trị văn bản khi chuyển kiểu; nếu dữ liệu nguồn có locale khác, chọn culture phù hợp với nguồn.
- Dấu phẩy sau dấu đóng ngoặc của bước này phân cách binding kế tiếp trong **let**.

Nếu cột đã là Date/Number từ nguồn, bước đổi kiểu vẫn giúp hợp đồng schema rõ ràng. Nếu giá trị nguồn không thể chuyển, Power Query có thể tạo Error; phải kiểm tra lỗi và quyết định xử lý, không thay tất cả bằng 0.

### 8.5. Giải thích bước TransformColumns

~~~powerquery
#"Normalized Product Code" = Table.TransformColumns(
    #"Changed Type",
    {
        {
            "MaSP",
            each if _ = null then null
                 else Text.Upper(Text.Trim(_)),
            type text
        }
    }
),
~~~

**Table.TransformColumns** nhận table, list cấu hình chuyển đổi và kiểu kết quả tùy chọn.

Với cột MaSP:

- Nếu giá trị là null, giữ null.
- Nếu có giá trị, bỏ khoảng trắng đầu/cuối bằng **Text.Trim**.
- Đưa chữ về uppercase bằng **Text.Upper**.
- Đặt kiểu cột là **type text**.

**each** tạo hàm áp dụng cho từng giá trị trong cột; dấu gạch dưới **_** là giá trị hiện tại của cột. Bước này chỉ bỏ khoảng trắng đầu/cuối, không xóa khoảng trắng bên trong. Nếu hợp đồng mã cấm khoảng trắng ở giữa, hãy bổ sung quy tắc riêng và kiểm thử va chạm.

### 8.6. Giải thích bước AddColumn

~~~powerquery
#"Added Line Amount" = Table.AddColumn(
    #"Normalized Product Code",
    "ThanhTienVND",
    each [SoLuong] * [DonGiaVND],
    Currency.Type
),
~~~

- Đầu vào là bảng đã chuẩn hóa mã.
- **"ThanhTienVND"** là tên cột mới.
- **each [SoLuong] * [DonGiaVND]** là hàm tính theo từng record.
- **Currency.Type** là kiểu dữ liệu kết quả.

Công thức này chỉ đúng nếu giá trị dòng được định nghĩa là số lượng nhân đơn giá. Nếu doanh thu cần trừ chiết khấu, thuế, phí hoặc xử lý trả hàng, phải đưa quy tắc đó vào biểu thức theo định nghĩa KPI đã được duyệt.

### 8.7. Giải thích bước Filter và biểu thức in

~~~powerquery
#"Filtered Paid" = Table.SelectRows(
    #"Added Line Amount",
    each [TrangThai] = "PAID"
)
in
    #"Filtered Paid"
~~~

**Table.SelectRows** giữ lại những record mà hàm điều kiện trả về true. Ở đây chỉ giữ trạng thái PAID. Biểu thức sau **in** trả về bảng **#"Filtered Paid"**.

Nếu thay **in** bằng **#"Added Line Amount"**, query sẽ trả về cả PAID lẫn CANCELLED. Nếu thay bằng **Table.RowCount(#"Filtered Paid")**, query trả về một số đếm thay vì table. Đó là lý do phải xác minh biểu thức cuối cùng.

## 9. Binding và đồ thị phụ thuộc

Trong một let expression, các binding tạo một scope chung. Biểu thức của một binding có thể tham chiếu binding khác trong cùng scope; M xác định việc tính toán theo quan hệ phụ thuộc. Các binding được đánh giá theo cơ chế lazy: biểu thức chỉ cần được tính khi giá trị của nó được truy cập để tạo kết quả.

Các query do giao diện Power Query sinh thường được trình bày theo thứ tự nguồn → đổi kiểu → làm sạch → tính toán → lọc để dễ đọc. Đây là quy ước trình bày hữu ích, **không có nghĩa M là macro chạy tuần tự từng dòng từ trên xuống**.

~~~powerquery
let
    Source = ...,
    Typed = Table.TransformColumnTypes(Source, ...),
    Cleaned = Table.TransformColumns(Typed, ...),
    AddedAmount = Table.AddColumn(Cleaned, ...),
    Final = Table.SelectRows(AddedAmount, ...)
in
    Final
~~~

Có thể hình dung đây là một đồ thị phụ thuộc:

~~~mermaid
flowchart TD
    A["Source"] --> B["Typed"]
    B --> C["Cleaned"]
    C --> D["AddedAmount"]
    D --> E["Final"]
    E --> F["in Final"]
~~~

### 9.1. Một binding có thể được dùng ở nhiều nơi

~~~powerquery
let
    Source = {10, 20, 30},
    Total = List.Sum(Source),
    Average = List.Average(Source),
    Summary = [TotalAmount = Total, AverageValue = Average]
in
    Summary
~~~

**Total** và **Average** cùng tham chiếu **Source**. **Summary** dùng cả hai kết quả. Không cần tạo một nhánh dữ liệu riêng chỉ để tính hai phép tổng hợp đơn giản.

### 9.2. Có thể tham chiếu binding được khai báo ở phía sau

Ví dụ sau đặt biểu thức **LineAmount** trước hai binding mà nó sử dụng:

~~~powerquery
let
    LineAmount = Quantity * UnitPrice,
    UnitPrice = 100000,
    Quantity = 3
in
    LineAmount
~~~

Kết quả vẫn là **300000**. Các binding cùng nằm trong scope của let expression; M theo dõi tham chiếu để xác định giá trị cần tính. Vì vậy, thứ tự dòng không phải thứ tự thực thi bắt buộc.

Trong tài liệu vận hành, vẫn nên đặt binding nguồn và cấu hình trước binding sử dụng chúng. Cách sắp xếp này giúp người đọc theo dõi luồng dữ liệu và review thay đổi nhanh hơn.

Vì binding được đánh giá khi cần, một binding không được tham chiếu có thể không được đánh giá. Không đặt một bước kiểm tra quan trọng ở binding không được dùng rồi giả định rằng chỉ cần khai báo là kiểm tra đã chạy.

### 9.3. Tránh tham chiếu vòng

Ví dụ sai:

~~~powerquery
let
    A = B + 1,
    B = A + 1
in
    A
~~~

A phụ thuộc B và B lại phụ thuộc A. Không có giá trị đầu vào độc lập để giải quyết vòng lặp; query báo lỗi cyclic reference.

Hãy thiết kế luồng phụ thuộc một chiều, có nguồn hoặc giá trị khởi tạo rõ ràng. Nếu cần tính lặp, đó là một bài toán khác và phải dùng cấu trúc phù hợp thay vì tạo vòng tham chiếu giữa các binding.

### 9.4. Đổi thứ tự dòng và đổi tên binding là hai việc khác nhau

Đổi vị trí một binding mà vẫn giữ nguyên identifier và biểu thức tham chiếu không tự làm mất dependency. Đổi tên binding thì khác: mọi biểu thức đang tham chiếu tên cũ phải được cập nhật. Khi refactor, hãy kiểm tra toàn bộ identifier và biểu thức sau **in**.

Không dựa vào thứ tự tình cờ mà nguồn bên ngoài được đọc để tạo tính đúng đắn. Nếu một query gọi nguồn ngoài, hãy thể hiện dependency dữ liệu rõ ràng và tránh để kết quả phụ thuộc vào thứ tự đánh giá không được bảo đảm.

## 10. Biểu thức sau in có thể khác tên bước cuối

**in** nhận một biểu thức. Một số cách dùng thường gặp:

**Trả về bảng:**

~~~powerquery
in
    FinalTable
~~~

**Trả về số dòng:**

~~~powerquery
in
    Table.RowCount(FinalTable)
~~~

**Trả về một record tổng hợp:**

~~~powerquery
in
    [
        RowCount = Table.RowCount(FinalTable),
        TotalAmount = List.Sum(FinalTable[ThanhTienVND])
    ]
~~~

**Trả về một cột dưới dạng list:**

~~~powerquery
in
    FinalTable[MaGD]
~~~

Những kết quả khác nhau có ích khi kiểm tra/debug hoặc tạo query tham số. Với query cần Load thành bảng báo cáo, hãy trả về table đúng grain và đúng schema. Một query trả scalar hoặc record có thể không phù hợp với đích nạp mà người dùng mong đợi.

## 11. Cách chỉnh sửa an toàn trong Advanced Editor

Khi nhận một query đã chạy ổn định, không nên viết lại toàn bộ chỉ để thay một điều kiện. Hãy chỉnh theo từng thay đổi có thể kiểm tra.

Quy trình gợi ý:

1. Mở Advanced Editor và đọc từ **let** xuống **in**.
2. Xác định binding nguồn và binding đang cần thay đổi.
3. Kiểm tra binding sau có tham chiếu tên bước đó không.
4. Thực hiện một thay đổi nhỏ.
5. Kiểm tra dấu phẩy, ngoặc, tên cột và tên bước.
6. Chọn Done và xem thông báo lỗi.
7. Chọn từng Applied Step để xem preview thay đổi ở đâu.
8. Kiểm tra số dòng, kiểu dữ liệu và một vài giá trị mẫu.
9. Xác minh biểu thức sau **in** vẫn trả về đúng đối tượng.
10. Sau khi hoàn tất, đối soát tổng hoặc số dòng với nguồn.

### 11.1. Đổi biểu thức nhưng giữ nguyên tên bước

Nếu một bước đang được các bước khác tham chiếu, giữ tên bước thường giúp giảm thay đổi dây chuyền.

Ví dụ trước:

~~~powerquery
Filtered = Table.SelectRows(Source, each [TrangThai] = "PAID")
~~~

Cần thêm điều kiện cửa hàng HN:

~~~powerquery
Filtered = Table.SelectRows(
    Source,
    each [TrangThai] = "PAID" and [CuaHang] = "HN"
)
~~~

Tên binding vẫn là **Filtered**; chỉ logic biểu thức thay đổi. Kiểm tra xem báo cáo downstream có thực sự chỉ cần HN hay không trước khi áp dụng filter vào query dùng chung.

### 11.2. Thêm một binding mới

Nếu muốn tạo bước sau **Filtered**:

~~~powerquery
let
    Source = ...,
    Filtered = ...,
    SelectedColumns = Table.SelectColumns(
        Filtered,
        {"MaGD", "MaSP", "ThanhTienVND"}
    )
in
    SelectedColumns
~~~

Cần thêm dấu phẩy sau binding **Filtered** và đặt biểu thức sau **in** thành **SelectedColumns** nếu muốn trả bảng mới.

### 11.3. Tạm thời đổi in để kiểm tra

Khi query có nhiều bước, có thể tạm đổi:

~~~powerquery
in
    #"Normalized Product Code"
~~~

để xem dữ liệu sau bước chuẩn hóa. Sau khi kiểm tra, phải khôi phục biểu thức **in** về bước kết quả chính thức trước khi lưu và Load. Ghi chú hoặc kiểm tra lại dòng cuối giúp tránh phát hành nhầm query debug.

## 12. Các lỗi cú pháp và lỗi tham chiếu thường gặp

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| Token Eof expected hoặc lỗi cú pháp gần in | Thiếu dấu phẩy, thừa dấu phẩy hoặc ngoặc chưa đóng. | Kiểm tra binding ngay trước vị trí lỗi và đếm cặp ngoặc. |
| Token ',' expected | Thiếu dấu phẩy giữa các binding hoặc các phần tử list. | Thêm dấu phẩy đúng vị trí. |
| Token 'in' expected | Phần khai báo chưa được kết thúc đúng hoặc thiếu in. | Kiểm tra biểu thức và thêm in trước kết quả. |
| Expression.Error: The name ... wasn't recognized | Tên binding/hàm được tham chiếu không tồn tại hoặc viết sai. | Kiểm tra spelling, chữ hoa/thường và quoted identifier. |
| The field ... of the record wasn't found | Tên cột/field không tồn tại trong record hiện tại. | Kiểm tra header và bước trước. |
| The column ... wasn't found | Query đã đổi/xóa cột trước bước tham chiếu. | Kiểm tra Applied Steps và schema nguồn. |
| We cannot convert the value ... to type ... | Giá trị không phù hợp kiểu dữ liệu. | Kiểm tra locale, null, text và dữ liệu ngoại lệ. |
| A cyclic reference was encountered | Các binding hoặc query tham chiếu vòng. | Thiết kế lại dependency theo một hướng. |
| Query trả về số thay vì bảng | in đang trả về RowCount hoặc biểu thức scalar. | Đổi in về binding table cần Load. |
| Query chạy nhưng kết quả rỗng | Điều kiện Filter quá chặt hoặc nguồn không có dòng. | Kiểm tra preview trước và sau bước Filter. |

### 12.1. Cách tìm lỗi theo thứ tự

Khi Advanced Editor báo lỗi:

1. Đọc vị trí dòng/cột trong thông báo nếu có.
2. Kiểm tra **let** và **in** có đủ và đúng vị trí.
3. Kiểm tra dấu phẩy giữa các binding.
4. Kiểm tra dấu ngoặc tròn, vuông, nhọn có cặp.
5. Kiểm tra tên binding và quoted identifier.
6. Kiểm tra tên cột ở bước đang lỗi.
7. Chọn Applied Step ngay trước bước lỗi để xác minh đầu vào.
8. Kiểm tra kiểu dữ liệu và null trước khi gọi hàm.

Đừng xóa một bước chỉ để hết lỗi nếu chưa biết bước đó đang thực hiện quy tắc nghiệp vụ nào.

## 13. Tên bước, chữ hoa/thường và cách trình bày M

M phân biệt chữ hoa và chữ thường trong identifier. **Source** và **source** không phải cùng một tên binding. Tên hàm và tên field cũng cần được viết chính xác theo API và schema.

Quy ước đặt tên gợi ý:

| Loại | Quy ước | Ví dụ |
|---|---|---|
| Nguồn | Source | Source = ... |
| Đổi kiểu | ChangedType hoặc #"Changed Type" | ChangedType = ... |
| Làm sạch | Tên mô tả thao tác | NormalizedCode = ... |
| Kết hợp | Tên mô tả bảng | MergedProduct = ... |
| Kết quả cuối | Final hoặc tên nghiệp vụ | FinalSales = ... |

### 13.1. Thụt lề và xuống dòng

M không yêu cầu một kiểu thụt lề cụ thể, nhưng code nhiều dòng dễ đọc hơn:

~~~powerquery
let
    Source = ...,
    Filtered = Table.SelectRows(
        Source,
        each [TrangThai] = "PAID"
    ),
    Selected = Table.SelectColumns(
        Filtered,
        {"MaGD", "MaSP", "ThanhTienVND"}
    )
in
    Selected
~~~

Đặt mỗi binding trên một dòng. Với lời gọi hàm nhiều đối số, xuống dòng từng đối số hoặc từng cấu trúc list. Người review có thể nhanh chóng nhìn thấy nguồn, điều kiện và kết quả.

### 13.2. Comment giải thích quyết định nghiệp vụ

Ví dụ:

~~~powerquery
let
    Source = ...,

    // Chỉ tính trạng thái đã thanh toán theo định nghĩa báo cáo vận hành.
    #"Filtered Paid" = Table.SelectRows(
        Source,
        each [TrangThai] = "PAID"
    )
in
    #"Filtered Paid"
~~~

Comment nên giải thích **vì sao** có bước, nhất là filter loại giao dịch, cách xử lý hoàn tiền hoặc quy tắc chọn ngày. Không cần comment lại điều mà tên bước đã thể hiện rõ.

## 14. Dùng let để tách cấu hình khỏi logic

Với query có tham số kỳ báo cáo, có thể đặt giá trị cấu hình thành binding ở đầu:

~~~powerquery
let
    StartDate = #date(2026, 10, 1),
    EndDate = #date(2026, 10, 31),
    Source = Excel.CurrentWorkbook(){[Name = "tblSales"]}[Content],
    Typed = Table.TransformColumnTypes(
        Source,
        {{"NgayBan", type date}}
    ),
    FilteredPeriod = Table.SelectRows(
        Typed,
        each [NgayBan] >= StartDate and [NgayBan] <= EndDate
    )
in
    FilteredPeriod
~~~

Đặt cấu hình ở đầu giúp người duy trì thấy kỳ báo cáo ngay. Với quy trình vận hành dài hạn, có thể chuyển các giá trị này thành **Power Query Parameters** để người dùng thay đổi trong giao diện quản lý tham số thay vì sửa trực tiếp code.

Không nhúng password, access token hoặc bí mật kết nối vào binding. Credential cần được quản lý qua cơ chế kết nối và quyền truy cập của host.

## 15. let/in với nhiều loại dữ liệu M

Hiểu kiểu giá trị giúp người đọc không nhầm kết quả của một binding.

### 15.1. List

~~~powerquery
let
    ProductCodes = {"SP-0001", "SP-0002", "SP-0003"},
    ProductCount = List.Count(ProductCodes)
in
    ProductCount
~~~

Kết quả là số 3. List dùng dấu ngoặc nhọn và phần tử phân cách bằng dấu phẩy.

### 15.2. Record

~~~powerquery
let
    Product = [
        ProductCode = "SP-0001",
        ProductName = "Laptop A",
        Category = "Máy tính"
    ],
    Code = Product[ProductCode]
in
    Code
~~~

Kết quả là text **SP-0001**. Record chứa các cặp tên trường và giá trị.

### 15.3. Table

~~~powerquery
let
    Source = #table(
        {"MaGD", "SoLuong", "DonGiaVND"},
        {
            {"T001", 2, 150000},
            {"T002", 1, 200000}
        }
    ),
    AddedAmount = Table.AddColumn(
        Source,
        "ThanhTien",
        each [SoLuong] * [DonGiaVND],
        Currency.Type
    )
in
    AddedAmount
~~~

Kết quả là table có hai dòng và thêm cột **ThanhTien**. **#table** là hàm M tạo table từ danh sách tên cột và danh sách dòng; hữu ích để minh họa hoặc tạo bảng nhỏ cố định.

### 15.4. Function

~~~powerquery
let
    NormalizeCode = (value as nullable text) as nullable text =>
        if value = null then null
        else Text.Upper(Text.Trim(value)),

    Sample = NormalizeCode(" sp-0001 ")
in
    Sample
~~~

Kết quả là **SP-0001**. Binding **NormalizeCode** chứa một hàm; binding **Sample** gọi hàm đó.

Khi một quy tắc được dùng nhiều lần trong query, tách thành function có thể làm code rõ hơn. Với quy trình dùng chung nhiều query, cân nhắc query function riêng và kiểm tra dependency.

## 16. Phân biệt let/in với các khái niệm khác

| Khái niệm | Ý nghĩa |
|---|---|
| **Query** | Toàn bộ biểu thức M được host thực thi để tạo kết quả. |
| **let** | Mở phần khai báo binding trong một let expression. |
| **Binding/step** | Tên được gắn với một biểu thức. |
| **in** | Chỉ ra biểu thức kết quả của let expression. |
| **Applied Step** | Cách giao diện Power Query thể hiện các bước trong query. |
| **Formula Bar** | Hiển thị biểu thức của một bước đang chọn. |
| **Advanced Editor** | Hiển thị toàn bộ mã M của query. |
| **M function** | Hàm có sẵn hoặc do người dùng định nghĩa, được gọi trong biểu thức. |
| **DAX measure** | Công thức trong semantic model Power BI; không phải M và không nằm trong Advanced Editor của Power Query. |

M xử lý dữ liệu trước khi nạp vào mô hình. DAX thường được dùng để định nghĩa measure và phép tính trong mô hình Power BI sau khi dữ liệu được nạp. Không đặt công thức DAX vào Advanced Editor; hai ngôn ngữ có cú pháp và mục đích khác nhau.

## 17. Bài tập thực hành: đọc và sửa một query M

Một nhóm BI có Excel Table tên **tblSales** gồm các cột:

| MaGD | TrangThai | SoLuong | DonGiaVND |
|---|---|---:|---:|
| T001 | PAID | 2 | 150.000 |
| T002 | PAID | 1 | 200.000 |
| T003 | CANCELLED | 1 | 150.000 |
| T004 | PAID | 3 | 100.000 |

Đoạn query:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name = "tblSales"]}[Content],
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"MaGD", type text},
            {"TrangThai", type text},
            {"SoLuong", Int64.Type},
            {"DonGiaVND", Currency.Type}
        }
    ),
    AddedAmount = Table.AddColumn(
        Typed,
        "ThanhTien",
        each [SoLuong] * [DonGiaVND],
        Currency.Type
    ),
    PaidRows = Table.SelectRows(
        AddedAmount,
        each [TrangThai] = "PAID"
    )
in
    PaidRows
~~~

### 17.1. Câu hỏi

1. **let** bắt đầu phần nào của query?
2. Có bao nhiêu binding trong phần khai báo?
3. Binding nào đọc dữ liệu từ Excel Table?
4. **Typed** tham chiếu binding nào?
5. Vì sao **PaidRows** có thể tham chiếu **AddedAmount**?
6. **each [TrangThai] = "PAID"** có ý nghĩa gì?
7. Biểu thức sau **in** trả về kiểu kết quả nào?
8. Nếu đổi **in PaidRows** thành **in AddedAmount**, dòng CANCELLED có còn trong kết quả không?
9. Nếu đổi tên **AddedAmount** thành **WithAmount**, cần sửa chỗ nào?
10. Viết lại query để chỉ giữ các cột **MaGD** và **ThanhTien** sau khi lọc PAID.

### 17.2. Đáp án tự đối chiếu

1. **let** mở phần khai báo binding của biểu thức M.
2. Có bốn binding: **Source**, **Typed**, **AddedAmount**, **PaidRows**.
3. **Source** đọc nội dung Table **tblSales**.
4. **Typed** nhận table từ **Source** và đặt kiểu dữ liệu.
5. Vì **AddedAmount** là binding đã được khai báo và tạo bảng có cột tính tiền; **PaidRows** dùng bảng đó làm đầu vào.
6. Hàm điều kiện kiểm tra trường TrangThai của từng record; chỉ record có giá trị PAID trả về true.
7. Một table gồm các dòng PAID, có cột ThanhTien.
8. Có. **AddedAmount** chưa lọc trạng thái, nên kết quả sẽ gồm cả CANCELLED.
9. Đổi tên binding và sửa tham chiếu trong **PaidRows** từ **AddedAmount** sang **WithAmount**; nếu biểu thức **in** tham chiếu tên cũ thì cũng phải cập nhật.
10. Một cách viết:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name = "tblSales"]}[Content],
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"MaGD", type text},
            {"TrangThai", type text},
            {"SoLuong", Int64.Type},
            {"DonGiaVND", Currency.Type}
        }
    ),
    AddedAmount = Table.AddColumn(
        Typed,
        "ThanhTien",
        each [SoLuong] * [DonGiaVND],
        Currency.Type
    ),
    PaidRows = Table.SelectRows(
        AddedAmount,
        each [TrangThai] = "PAID"
    ),
    SelectedColumns = Table.SelectColumns(
        PaidRows,
        {"MaGD", "ThanhTien"}
    )
in
    SelectedColumns
~~~

Tổng PAID trong bộ dữ liệu là:

~~~text
T001 = 2 × 150.000 = 300.000 VND
T002 = 1 × 200.000 = 200.000 VND
T004 = 3 × 100.000 = 300.000 VND

PAID total = 300.000 + 200.000 + 300.000
           = 800.000 VND

CANCELLED = 1 × 150.000 = 150.000 VND
All statuses = 800.000 + 150.000 = 950.000 VND
~~~

Khi chọn **in PaidRows** hoặc **in SelectedColumns**, tổng PAID phải là **800.000 VND**. Nếu **in AddedAmount**, tổng mọi trạng thái là **950.000 VND**.

## 18. Lỗi tư duy khi đọc Advanced Editor

| Cách hiểu sai | Cách hiểu đúng |
|---|---|
| **let** là lệnh chạy một dòng rồi sang dòng kế như macro. | **let** tạo các binding trong một biểu thức; các binding liên hệ bằng tham chiếu. |
| **in** là bước lọc cuối. | **in** chỉ chọn biểu thức kết quả. |
| Tên step là tên hàm M. | Tên step do người viết đặt; hàm M là hàm được gọi trong biểu thức. |
| **"Source"** tương đương **Source**. | Một bên là text literal, một bên là identifier. |
| **#"Changed Type"** là tên hàm. | Đó là quoted identifier thường dùng làm tên step. |
| Dấu phẩy và dấu chấm phẩy đều có thể phân cách binding. | Binding trong **let** được phân cách bằng dấu phẩy. |
| Query luôn trả table. | Query có thể trả nhiều loại giá trị; query báo cáo thường cần table. |
| Dòng cuối trong Applied Steps luôn là kết quả. | Biểu thức sau **in** quyết định kết quả thực tế. |
| Sửa một tên step chỉ cần sửa dòng khai báo. | Phải cập nhật tất cả tham chiếu và biểu thức **in**. |
| Query chạy được nghĩa là KPI đúng. | Vẫn cần xác minh nghiệp vụ, schema, số dòng và tổng đối soát. |

## 19. Checklist review một query M

- [ ] Có đúng cấu trúc **let ... in** ở cấp query cần kiểm tra.
- [ ] Mỗi binding có tên rõ và một biểu thức hợp lệ.
- [ ] Các binding được phân cách bằng dấu phẩy, không có dấu phẩy thừa trước **in**.
- [ ] Mọi tên binding được tham chiếu đều tồn tại và viết đúng chữ hoa/thường.
- [ ] Quoted identifier như **#"Changed Type"** có dấu #, dấu ngoặc kép và tham chiếu chính xác.
- [ ] Biểu thức sau **in** trả về đúng bảng/list/record/scalar theo mục đích.
- [ ] Các hàm và tên cột tồn tại trong schema thực tế.
- [ ] Dấu ngoặc tròn, vuông và nhọn được đóng đúng cặp.
- [ ] **each** và **_** được dùng đúng ngữ cảnh record hoặc giá trị.
- [ ] Comment giải thích quy tắc nghiệp vụ quan trọng, không chứa bí mật.
- [ ] Query được xem qua Applied Steps và Data Preview sau chỉnh sửa.
- [ ] Kiểu dữ liệu, locale, null và lỗi được kiểm tra.
- [ ] Số dòng, khóa và tổng KPI được đối soát với nguồn.
- [ ] Nếu query được tham chiếu bởi query khác, dependency đã được kiểm tra trước khi đổi tên/xóa binding.
- [ ] Biểu thức debug tạm thời sau **in** đã được khôi phục trước khi Load/publish.

## 20. Tài liệu tham khảo

Đối chiếu tài liệu Microsoft hiện hành khi cần tra cứu cú pháp và hàm M:

1. [M language specification](https://learn.microsoft.com/powerquery-m/power-query-m-language-specification) — đặc tả ngôn ngữ M, biểu thức và cấu trúc.
2. [Let expression](https://learn.microsoft.com/powerquery-m/m-spec-let) — cú pháp và ý nghĩa của let expression.
3. [M formula language](https://learn.microsoft.com/powerquery-m/power-query-m-formula-language) — tổng quan về ngôn ngữ công thức Power Query.
4. [Power Query M function reference](https://learn.microsoft.com/powerquery-m/power-query-m-function-reference) — danh mục hàm M.
5. [Power Query documentation](https://learn.microsoft.com/power-query/) — hướng dẫn sử dụng Power Query trong các sản phẩm Microsoft.

**Ghi nhớ:** Trong Advanced Editor, hãy đọc query như một biểu thức M: **let** mở phần khai báo, mỗi binding đặt tên cho một biểu thức, dấu phẩy phân cách các binding và **in** chọn kết quả trả về. Khi hiểu được tên bước, biểu thức và quan hệ tham chiếu, bạn có thể sửa query có kiểm soát, tìm lỗi nhanh hơn và duy trì quy trình biến đổi dữ liệu đáng tin cậy cho báo cáo kinh doanh.
