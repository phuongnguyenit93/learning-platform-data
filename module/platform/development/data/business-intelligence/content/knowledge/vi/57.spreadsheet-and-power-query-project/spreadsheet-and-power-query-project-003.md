# Chuẩn hóa tệp tháng bằng Power Query và tách riêng dòng sai kiểu

## Mục tiêu bài học

Nhiều bộ phận kinh doanh nhận dữ liệu theo tháng dưới dạng các tệp Excel riêng. Mỗi tệp có thể được tạo bởi một người khác nhau, dùng cách đặt tên cột, định dạng ngày, dấu phân cách số hoặc kiểu dữ liệu không hoàn toàn giống nhau. Nếu ghép các tệp trực tiếp rồi tải vào báo cáo, lỗi có thể xuất hiện muộn trong công thức, PivotTable hoặc dashboard và làm sai kết quả mà người dùng không biết nguồn gốc.

Power Query giúp tự động hóa việc đọc nhiều tệp, chuẩn hóa cấu trúc, chuyển kiểu dữ liệu và ghi nhận các dòng không chuyển đổi được. Một quy trình tốt cần giữ dấu vết tệp nguồn, tách dòng sai kiểu ra khỏi tập dữ liệu đủ điều kiện, đồng thời cho phép người phụ trách xem lại và sửa nguyên nhân ở nguồn. Không nên âm thầm xóa các dòng lỗi vì điều đó có thể làm thiếu doanh thu, số lượng hoặc giao dịch.

Bài học này hướng dẫn **chuẩn hóa tệp tháng bằng Power Query và tách riêng dòng sai kiểu**. Bạn sẽ tổ chức thư mục nguồn, kết hợp nhiều workbook, chuẩn hóa tên cột và schema, chuyển kiểu theo locale, phân biệt lỗi đọc tệp với lỗi kiểu ở cấp dòng, tạo bảng dữ liệu hợp lệ và bảng quarantine, đối soát số liệu, xử lý file mới khi refresh và bàn giao quy trình cho người vận hành.

Sau bài học, bạn có thể:

- Thiết kế cấu trúc thư mục và quy ước đặt tên tệp tháng.
- Dùng Folder connector để đọc nhiều workbook.
- Loại file tạm, file ẩn và file không thuộc phạm vi.
- Chọn Excel Table hoặc Sheet phù hợp để lấy dữ liệu.
- Chuẩn hóa tên cột, cột thiếu, cột thừa và schema drift.
- Giữ tên tệp và số dòng nguồn để truy vết.
- Chuyển ngày, số lượng và tiền tệ theo culture phù hợp.
- Nhận biết lỗi kiểu dữ liệu khác với giá trị null hoặc lỗi nghiệp vụ.
- Dùng Keep Errors, Remove Errors và các hàm M để tách dòng lỗi.
- Tạo bảng dữ liệu hợp lệ, bảng lỗi kiểu và bảng lỗi đọc tệp riêng.
- Đối soát số dòng, khóa, tổng tiền và kỳ dữ liệu sau khi combine.
- Thiết kế refresh, xử lý file tháng mới và kiểm soát thay đổi schema.
- Tổ chức quy trình sửa lỗi, nạp lại và nghiệm thu dữ liệu.

Bài thuộc chương **Dự án bảng tính và Power Query** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Nhóm Sales nhận một workbook cho mỗi tháng. Mỗi workbook có một Excel Table tên SalesData với các cột mã đơn, ngày đơn, mã khách, số lượng và thành tiền. Một số tháng ghi ngày theo định dạng ngày Excel, một số tháng lưu ngày dạng text; cột số lượng đôi khi chứa chữ “chưa rõ”; cột thành tiền có lúc dùng dấu chấm phân tách hàng nghìn và dấu phẩy thập phân. Nhóm cần hợp nhất dữ liệu, giữ lại dòng không chuyển đổi được để kiểm tra và chỉ đưa dòng đạt chuẩn vào báo cáo.

## 1. Thiết kế đầu vào trước khi dùng Power Query

### 1.1. Chuẩn hóa thư mục nguồn

Tạo một thư mục riêng cho các tệp tháng, ví dụ:

~~~text
SalesInput/
  2026/
    Sales_2026-01.xlsx
    Sales_2026-02.xlsx
    Sales_2026-03.xlsx
  Archive/
  Quarantine/
~~~

Quy ước:
- Mỗi tệp đại diện cho một kỳ hoặc một phạm vi được xác định.
- Tên tệp chứa kỳ dữ liệu theo định dạng nhất quán.
- Không để file kết quả đầu ra trong thư mục nguồn đang được Folder.Files đọc.
- Không lưu file tạm, bản nháp hoặc bản backup cùng thư mục nếu không có quy tắc lọc.
- Tách archive và quarantine khỏi folder input.

Nếu thư mục nguồn có cả file đầu vào và file kết quả, refresh có thể đọc lại output như một input mới, dẫn đến nhân đôi dữ liệu.

### 1.2. Chọn định dạng workbook

Ưu tiên Excel Table có tên ổn định, ví dụ SalesData, thay vì dựa vào vị trí Sheet1 hoặc vùng ô cố định. Excel Table tự mở rộng khi người dùng thêm dòng và giữ tên cột rõ ràng.

Quy ước cho người cung cấp:
- Mỗi bảng chỉ chứa một loại dữ liệu.
- Một dòng tiêu đề duy nhất.
- Không merge cell trong vùng dữ liệu.
- Không chèn subtotal hoặc dòng ghi chú vào giữa bảng.
- Không dùng màu hoặc định dạng ô làm dữ liệu nghiệp vụ.
- Không đặt tiêu đề cột trùng nhau.
- Không thay đổi tên bảng nếu chưa thông báo.

### 1.3. Data contract cho tệp tháng

Data contract cần ghi:

| Thuộc tính | Quy ước ví dụ |
|---|---|
| Table name | SalesData |
| Order ID | Mã đơn duy nhất ở grain order |
| Order Date | Ngày nghiệp vụ của đơn |
| Customer ID | Mã khách hàng dạng text |
| Quantity | Số lượng nguyên dương theo policy |
| Net Amount | Thành tiền theo VND |
| Period | Kỳ tháng trong tên tệp hoặc cột riêng |
| Header | Một dòng, tên cột theo danh mục |
| Encoding/locale | Theo chuẩn tổ chức công bố |
| Owner | Nhóm cung cấp dữ liệu |

Data contract giúp phân biệt thay đổi hợp lệ với schema drift ngoài dự kiến.

## 2. Hiểu quy trình combine files

### 2.1. Các bước chính

Quy trình Power Query từ folder thường gồm:

1. Đọc danh sách file trong thư mục.
2. Lọc extension và loại file không hợp lệ.
3. Đọc nội dung từng workbook.
4. Chọn đúng Table hoặc Sheet.
5. Chuẩn hóa tên và cấu trúc cột.
6. Thêm metadata như tên file và số dòng nguồn.
7. Ghép các bảng thành một tập dữ liệu.
8. Chuyển kiểu dữ liệu.
9. Tách dòng có lỗi kiểu.
10. Đối soát và nạp dữ liệu hợp lệ.

### 2.2. Vì sao cần staging query?

Staging query giữ dữ liệu sau khi đọc và chuẩn hóa cấu trúc nhưng trước khi công bố. Từ staging có thể tạo nhiều query tham chiếu:

- Sales_Typed: dữ liệu sau khi chuyển kiểu.
- Sales_Valid: dòng không có lỗi kiểu.
- Sales_TypeErrors: dòng có lỗi kiểu.
- Sales_FileErrors: file không đọc được hoặc thiếu bảng.
- Sales_BusinessExceptions: dòng chuyển kiểu được nhưng vi phạm quy tắc nghiệp vụ.

Cách tổ chức này giúp người vận hành xem lỗi mà không làm mất dữ liệu nguồn. Chỉ query đầu ra đã qua kiểm tra mới được tải vào Data Model hoặc báo cáo.

### 2.3. Sơ đồ luồng dữ liệu

~~~mermaid
flowchart TD
    A["Folder chứa tệp tháng"] --> B["Lọc file hợp lệ"]
    B --> C["Đọc workbook / SalesData"]
    C --> D{"Đọc file thành công?"}
    D -->|Không| E["Sales_FileErrors"]
    D -->|Có| F["Chuẩn hóa schema và thêm SourceFile"]
    F --> G["Combine các bảng"]
    G --> H["Chuyển kiểu theo locale"]
    H --> I{"Có lỗi kiểu?"}
    I -->|Có| J["Sales_TypeErrors / Quarantine"]
    I -->|Không| K["Sales_Valid"]
    K --> L{"Đạt quy tắc nghiệp vụ?"}
    L -->|Không| M["Sales_BusinessExceptions"]
    L -->|Có| N["Sales_ReadyForModel"]
    N --> O["Data Model / Dashboard"]
~~~

Lỗi đọc file và lỗi kiểu dữ liệu là hai tầng khác nhau. Nếu workbook không mở được hoặc thiếu Table, Power Query chưa có các dòng để kiểm tra kiểu. Nếu file đọc được nhưng một ô không thể chuyển thành ngày hoặc số, đó là lỗi ở cấp dòng.

## 3. Kết nối Folder và lọc tệp

### 3.1. Dùng giao diện Power Query

Trong Excel:

1. Mở Data.
2. Chọn Get Data.
3. Chọn From File → From Folder.
4. Chọn thư mục chỉ chứa các file tháng cần đọc.
5. Chọn Transform Data để xem danh sách file.
6. Lọc extension, tên file và thuộc tính Hidden.
7. Chọn Combine Files hoặc tự tạo function để kiểm soát từng file.

Trong Power BI Desktop, thao tác tương tự qua Get Data → Folder. Tên menu có thể thay đổi theo phiên bản.

### 3.2. Lọc file tạm và file ngoài phạm vi

Folder.Files có thể trả về cả file ẩn, file tạm Excel có tiền tố ~$ và các định dạng không mong muốn. Cần lọc trước khi đọc workbook.

Ví dụ:

~~~powerquery
let
    Source = Folder.Files("C:\BI\SalesInput\2026"),
    Filtered = Table.SelectRows(
        Source,
        each
            Text.Lower([Extension]) = ".xlsx"
            and not Text.StartsWith([Name], "~$")
            and ([Attributes]?[Hidden]? <> true)
    )
in
    Filtered
~~~

Đường dẫn là ví dụ; thay bằng vị trí được quản trị và có quyền truy cập. Nếu nguồn có .xlsm hoặc .xlsb, chỉ thêm extension khi đã xác nhận quy trình đọc và bảo mật phù hợp.

### 3.3. Giữ metadata tệp

Nên giữ tối thiểu:
- Name hoặc SourceFile.
- Folder Path nếu cần truy nguyên.
- Date modified để kiểm tra file mới.
- Kỳ dữ liệu được xác định từ tên file hoặc cột nguồn.
- SourceRowNumber trong bảng sau khi đọc.

Không dùng Date modified thay cho ngày nghiệp vụ. Một file cũ được sửa lại hôm nay không có nghĩa dữ liệu trong file thuộc kỳ hôm nay.

## 4. Đọc đúng Table hoặc Sheet trong workbook

### 4.1. Excel.Workbook

Hàm Excel.Workbook đọc nội dung workbook và trả về danh sách object như Sheet, Table hoặc Defined Name. Mỗi object có thể có:
- Name.
- Item.
- Kind.
- Hidden.
- Data.

Nếu data contract yêu cầu Table SalesData, hãy chọn đúng object theo Item và Kind. Không lấy object đầu tiên một cách tùy tiện vì workbook có thể có sheet hướng dẫn, pivot hoặc bảng phụ.

### 4.2. Function đọc từng tệp

Tạo một Blank Query, mở Advanced Editor và đặt tên function là fnReadSalesFile:

~~~powerquery
(fileContent as binary) as table =>
let
    Workbook = Excel.Workbook(fileContent, null, true),
    Matches = Table.SelectRows(
        Workbook,
        each [Item] = "SalesData" and [Kind] = "Table"
    ),
    RawData =
        if Table.RowCount(Matches) = 0 then
            error Error.Record(
                "MissingTable",
                "Không tìm thấy Excel Table SalesData",
                null
            )
        else
            Matches{0}[Data],
    Renamed = Table.RenameColumns(
        RawData,
        {
            {"Mã đơn", "OrderID"},
            {"Ngày đơn", "OrderDate"},
            {"Mã khách", "CustomerID"},
            {"Số lượng", "Quantity"},
            {"Thành tiền", "NetAmount"}
        },
        MissingField.Ignore
    ),
    RequiredColumns = {
        "OrderID",
        "OrderDate",
        "CustomerID",
        "Quantity",
        "NetAmount"
    },
    MissingRequired = List.Difference(
        RequiredColumns,
        Table.ColumnNames(Renamed)
    ),
    ValidatedSchema =
        if List.Count(MissingRequired) > 0 then
            error Error.Record(
                "MissingColumns",
                "Thiếu cột bắt buộc: " & Text.Combine(MissingRequired, ", "),
                MissingRequired
            )
        else
            Renamed,
    Selected = Table.SelectColumns(
        ValidatedSchema,
        RequiredColumns
    ),
    WithSourceRow = Table.AddIndexColumn(
        Selected,
        "SourceRowNumber",
        1,
        1,
        Int64.Type
    )
in
    WithSourceRow
~~~

Function giả định mỗi file có một Table tên SalesData và header tiếng Việt như ví dụ. Nếu nguồn đã dùng tên cột chuẩn, điều chỉnh bước Renamed. Function kiểm tra các cột bắt buộc trước khi chọn cột; file thiếu cột sẽ đi vào Sales_FileErrors với mã MissingColumns thay vì âm thầm tạo cột null. Nếu cấu trúc khác, sửa data contract hoặc tạo mapping riêng cho từng nguồn; không tự đoán cột chỉ dựa vào vị trí.

### 4.3. Thiếu bảng hoặc sai cấu trúc

Function phát sinh lỗi MissingTable nếu không tìm thấy SalesData. Lỗi này sẽ được giữ ở tầng file để người vận hành biết workbook nào cần xử lý.

Không trả về bảng rỗng thay cho file lỗi nếu điều đó khiến số dòng bị thiếu mà không có cảnh báo. Một file không đọc được phải xuất hiện trong danh sách lỗi và ảnh hưởng trạng thái kiểm tra đầu vào.

## 5. Tạo query staging cho toàn bộ folder

### 5.1. Query Sales_Files_Staging

Tạo query riêng tham chiếu function:

~~~powerquery
let
    Source = Folder.Files("C:\BI\SalesInput\2026"),
    Filtered = Table.SelectRows(
        Source,
        each
            Text.Lower([Extension]) = ".xlsx"
            and not Text.StartsWith([Name], "~$")
            and ([Attributes]?[Hidden]? <> true)
    ),
    WithReadResult = Table.AddColumn(
        Filtered,
        "ReadResult",
        each try fnReadSalesFile([Content])
    )
in
    WithReadResult
~~~

Cột ReadResult là kết quả của try. Nếu đọc thành công, record có HasError = false và Value là bảng. Nếu lỗi, HasError = true và Error chứa thông tin lỗi.

### 5.2. Query Sales_Combined_Raw

Tạo query tham chiếu Sales_Files_Staging:

~~~powerquery
let
    Source = Sales_Files_Staging,
    ReadableFiles = Table.SelectRows(
        Source,
        each [ReadResult][HasError] = false
    ),
    WithData = Table.ExpandRecordColumn(
        ReadableFiles,
        "ReadResult",
        {"Value"},
        {"Data"}
    ),
    WithSourceFile = Table.AddColumn(
        WithData,
        "SourceFile",
        each [Name],
        type text
    ),
    Combined = Table.ExpandTableColumn(
        WithSourceFile,
        "Data",
        {
            "OrderID",
            "OrderDate",
            "CustomerID",
            "Quantity",
            "NetAmount",
            "SourceRowNumber"
        },
        {
            "OrderID",
            "OrderDate",
            "CustomerID",
            "Quantity",
            "NetAmount",
            "SourceRowNumber"
        }
    ),
    Selected = Table.SelectColumns(
        Combined,
        {
            "SourceFile",
            "OrderID",
            "OrderDate",
            "CustomerID",
            "Quantity",
            "NetAmount",
            "SourceRowNumber"
        }
    )
in
    Selected
~~~

SourceFile và SourceRowNumber giúp truy ngược dòng lỗi về đúng workbook. SourceRowNumber là số thứ tự trong Excel Table sau khi đọc, không nhất thiết là số dòng worksheet hiển thị trên Excel.

### 5.3. Query Sales_FileErrors

Tạo query tham chiếu để liệt kê workbook không đọc được:

~~~powerquery
let
    Source = Sales_Files_Staging,
    Errors = Table.SelectRows(
        Source,
        each [ReadResult][HasError] = true
    ),
    Selected = Table.SelectColumns(
        Errors,
        {"Name", "Folder Path", "Date modified", "ReadResult"}
    ),
    WithErrorMessage = Table.AddColumn(
        Selected,
        "FileErrorMessage",
        each [ReadResult][Error][Message],
        type text
    ),
    Result = Table.RemoveColumns(WithErrorMessage, {"ReadResult"})
in
    Result
~~~

Bảng này giúp phát hiện file bị hỏng, sai định dạng, thiếu Table hoặc không đủ quyền đọc. Nếu có file lỗi, không nên công bố kỳ dữ liệu là đầy đủ chỉ vì các file còn lại đã combine thành công.

## 6. Chuẩn hóa schema và tên cột

### 6.1. Chuẩn hóa tên

Tên cột nên:
- Có một tên chuẩn cho mỗi khái niệm.
- Không có khoảng trắng thừa.
- Không phụ thuộc dấu tiếng Việt nếu hệ thống downstream yêu cầu tên kỹ thuật ổn định.
- Không dùng cùng một tên cho hai ý nghĩa khác nhau.
- Có data dictionary giải thích.

Ví dụ mapping:

| Tên nguồn | Tên chuẩn |
|---|---|
| Mã đơn | OrderID |
| Số đơn | OrderID |
| Ngày đơn | OrderDate |
| Ngày bán | OrderDate |
| Mã khách | CustomerID |
| SL | Quantity |
| Số lượng | Quantity |
| Thành tiền | NetAmount |

Không nên gộp alias chỉ vì tên giống nhau nếu business definition khác nhau. Ví dụ Order Date và Invoice Date có thể là hai ngày nghiệp vụ khác nhau.

Nếu một workbook đồng thời có cả hai alias của cùng một trường, ví dụ Mã đơn và Số đơn, không đổi tên cả hai thành OrderID một cách mù quáng. Hãy xác định cột authoritative hoặc quy tắc đối chiếu; nếu chưa rõ, đưa workbook vào lỗi schema để owner xác nhận. Việc tự chọn một cột có thể làm mất dữ liệu hoặc che giấu mâu thuẫn.

### 6.2. Cột thiếu

Dùng MissingField.UseNull khi cột optional có thể vắng mặt và null là cách biểu diễn được chấp nhận. Nếu cột bắt buộc bị thiếu, nên ghi nhận lỗi schema thay vì âm thầm tạo cột null.

Ví dụ:
- Customer Note có thể optional.
- OrderID, OrderDate và NetAmount thường là required.
- Thiếu OrderID cần được báo là schema/data contract exception.

### 6.3. Cột thừa

Không nhất thiết xóa ngay mọi cột thừa. Cần:
- Ghi nhận cột mới.
- Xác định có chứa dữ liệu nhạy cảm không.
- Xác định có phải thay đổi contract không.
- Chỉ giữ cột cần thiết trong model sau khi review.

Nếu dùng Table.SelectColumns với danh sách chuẩn, cột ngoài danh sách sẽ không được đưa vào output; vẫn nên theo dõi schema drift ở tầng source để không bỏ qua thay đổi có ý nghĩa.

### 6.4. Kiểm soát schema drift

Schema drift gồm:
- Cột bị đổi tên.
- Cột bị xóa hoặc thêm.
- Kiểu dữ liệu thay đổi.
- Grain thay đổi.
- Giá trị enum mới.
- Tên Table thay đổi.

Đặt cảnh báo hoặc test so sánh schema thực tế với contract. Không để việc tự động chọn cột biến thay đổi nguồn thành một kết quả trống mà không ai nhận biết.

## 7. Chuyển kiểu dữ liệu theo locale

### 7.1. Vì sao locale quan trọng?

Cùng một chuỗi có thể được hiểu khác nhau theo locale:

| Chuỗi | Cách hiểu có thể gặp |
|---|---|
| 1.234,56 | Một nghìn hai trăm ba mươi tư phẩy năm sáu theo vi-VN |
| 1,234.56 | Một nghìn hai trăm ba mươi tư phẩy năm sáu theo en-US |
| 05/06/2026 | Có thể là ngày 5 tháng 6 hoặc 6 tháng 5 |
| 1 234,56 | Có thể dùng khoảng trắng làm dấu nhóm |

Không chuyển text sang number/date theo locale mặc định mà không xác nhận nguồn.

### 7.2. Change Type Using Locale

Trong Power Query:
1. Chọn cột cần đổi kiểu.
2. Chọn Data Type → Using Locale.
3. Chọn kiểu đích.
4. Chọn locale khớp định dạng nguồn.
5. Kiểm tra các dòng chuyển đổi thất bại.

Với dữ liệu ngày dd/MM/yyyy thường cần locale phù hợp như Vietnamese (Vietnam), nhưng phải xác nhận format thực tế của nhà cung cấp.

### 7.3. M code chuyển kiểu

Ví dụ dùng locale vi-VN:

~~~powerquery
let
    Source = Sales_Combined_Raw,
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"OrderID", type text},
            {"OrderDate", type date},
            {"CustomerID", type text},
            {"Quantity", Int64.Type},
            {"NetAmount", Currency.Type}
        },
        "vi-VN"
    )
in
    Typed
~~~

Locale áp dụng cho việc diễn giải giá trị text khi chuyển kiểu. Giá trị số/date vốn đã được lưu dưới dạng kiểu dữ liệu Excel có thể không phụ thuộc cùng cách diễn giải như text. Cần kiểm tra nguồn có trộn kiểu hay không.

### 7.4. Mã định danh phải là text

OrderID, CustomerID, PostalCode và các mã có số 0 ở đầu thường phải lưu dạng text. Nếu Excel đã lưu mã 00125 thành số 125, chuyển ngược sang text không khôi phục được số 0 đã mất.

Sửa định dạng và data contract ở nguồn. Không dùng định dạng hiển thị của Excel làm bằng chứng rằng giá trị underlying đã giữ nguyên.

### 7.5. Kiểu số nguyên và thập phân

- Quantity có thể là số nguyên nếu nghiệp vụ không cho phép phần lẻ.
- Unit Price hoặc Net Amount cần kiểu decimal/currency phù hợp.
- Không dùng floating-point để đối soát tiền nếu yêu cầu chính xác theo decimal.
- Làm tròn theo policy ở lớp metric, không tự làm tròn sớm trong staging.

## 8. Phân biệt lỗi kiểu, null và lỗi nghiệp vụ

### 8.1. Lỗi kiểu dữ liệu

Lỗi kiểu xảy ra khi giá trị không thể chuyển sang kiểu đích theo quy tắc đã chọn.

Ví dụ:
- Quantity chứa “chưa rõ”.
- OrderDate chứa “31/02/2026”.
- NetAmount chứa “không xác định”.
- Ngày dùng định dạng khác locale khiến parser không hiểu.

### 8.2. Null hoặc ô trống

Null là không có giá trị. Null không tự động là type error.

Ví dụ Customer Note có thể để trống hợp lệ. Ngược lại, OrderID trống có thể là lỗi nghiệp vụ dù không phải lỗi chuyển kiểu.

### 8.3. Lỗi nghiệp vụ

Giá trị có kiểu đúng nhưng vi phạm quy tắc:

- Quantity bằng 0 trong bảng chỉ chứa đơn bán hợp lệ.
- OrderDate nằm ngoài kỳ được phép.
- OrderID trùng ở grain order.
- CustomerID không tồn tại trong dimension theo quy tắc.
- NetAmount âm trong bảng không cho phép điều chỉnh/refund.

Một số giá trị âm hoặc bằng 0 có thể hợp lệ ở quy trình refund, return hoặc adjustment. Chỉ áp dụng rule sau khi owner xác nhận.

### 8.4. Lỗi file

Lỗi file xảy ra trước bước row-level:
- Workbook không mở được.
- Thiếu Table bắt buộc.
- Sheet/Table đổi tên.
- File bị khóa hoặc không có quyền.
- File có định dạng không nằm trong contract.

Cần có bảng lỗi file riêng; không trộn lỗi này vào bảng lỗi kiểu.

## 9. Giữ bản gốc trước khi chuyển kiểu

### 9.1. Vì sao cần raw columns?

Khi Table.TransformColumnTypes biến một ô thành error, người vận hành cần biết giá trị nguồn ban đầu là gì. Nên giữ bản raw trước khi đổi kiểu hoặc giữ staging query không thay đổi.

Ví dụ:
- OrderDate_Raw.
- Quantity_Raw.
- NetAmount_Raw.

Bảng lỗi cần giữ SourceFile, SourceRowNumber, OrderID nếu đọc được, raw value, tên cột lỗi và thông báo lỗi.

### 9.2. Query Sales_Typed

Tạo query tham chiếu Sales_Combined_Raw:

~~~powerquery
let
    Source = Sales_Combined_Raw,
    WithRawDate = Table.DuplicateColumn(
        Source,
        "OrderDate",
        "OrderDate_Raw"
    ),
    WithRawQuantity = Table.DuplicateColumn(
        WithRawDate,
        "Quantity",
        "Quantity_Raw"
    ),
    WithRawAmount = Table.DuplicateColumn(
        WithRawQuantity,
        "NetAmount",
        "NetAmount_Raw"
    ),
    Typed = Table.TransformColumnTypes(
        WithRawAmount,
        {
            {"OrderID", type text},
            {"OrderDate", type date},
            {"CustomerID", type text},
            {"Quantity", Int64.Type},
            {"NetAmount", Currency.Type}
        },
        "vi-VN"
    )
in
    Typed
~~~

Query này giữ các cột raw để điều tra. Có thể ẩn hoặc loại raw columns khỏi query publish sau khi đã tách quarantine, nhưng không nên xóa chúng trước khi lưu bằng chứng lỗi.

### 9.3. Lưu ý với raw values

Nếu nguồn đã tự chuyển một giá trị thành số hoặc date trước khi Power Query đọc, raw column chỉ giữ kiểu/value mà connector nhận được, không khôi phục được định dạng gốc từng hiển thị trong Excel. Với mã định danh hoặc chuỗi ngày mơ hồ, cần sửa data contract và kiểu lưu ở nguồn.

## 10. Tách dòng lỗi bằng Keep Errors và Remove Errors

### 10.1. Keep Errors

Trong giao diện Power Query:
1. Chọn query Sales_Typed.
2. Chọn toàn bộ cột bắt buộc có thể phát sinh lỗi chuyển kiểu: OrderID, OrderDate, CustomerID, Quantity và NetAmount.
3. Chọn Home → Keep Rows → Keep Errors.
4. Đổi tên query tham chiếu thành Sales_TypeErrors.

Keep Errors giữ những dòng có error trong cột được chọn. Đây là bảng để điều tra và sửa lỗi.

### 10.2. Remove Errors

Tạo query tham chiếu Sales_Typed:
1. Chọn cùng các cột kiểm tra.
2. Chọn Home → Remove Rows → Remove Errors.
3. Đổi tên query thành Sales_Valid.

Remove Errors loại dòng có lỗi trong các cột được chọn. Chỉ tải Sales_Valid vào model sau khi kiểm tra rằng các cột khác và business rules cũng đạt.

### 10.3. Dùng M để tách lỗi

Sales_Valid:

~~~powerquery
let
    Source = Sales_Typed,
    ValidRows = Table.RemoveRowsWithErrors(
        Source,
        {"OrderID", "OrderDate", "CustomerID", "Quantity", "NetAmount"}
    )
in
    ValidRows
~~~

Sales_TypeErrors:

~~~powerquery
let
    Source = Sales_Typed,
    ErrorRows = Table.SelectRowsWithErrors(
        Source,
        {"OrderID", "OrderDate", "CustomerID", "Quantity", "NetAmount"}
    )
in
    ErrorRows
~~~

Hai query đều tham chiếu cùng Sales_Typed. Không xóa dòng khỏi query staging dùng chung. Điều này giữ được khả năng điều tra và giúp output hợp lệ được tái tạo khi refresh.

### 10.4. Chỉ rõ cột nào bị lỗi

Có thể thêm danh sách cột lỗi để người vận hành không phải mở từng ô:

~~~powerquery
let
    Source = Sales_TypeErrors,
    CriticalColumns = {"OrderID", "OrderDate", "CustomerID", "Quantity", "NetAmount"},
    WithErrorColumns = Table.AddColumn(
        Source,
        "ErrorColumns",
        (row as record) =>
            Text.Combine(
                List.Select(
                    CriticalColumns,
                    (columnName as text) =>
                        (try Record.Field(row, columnName))[HasError]
                ),
                ", "
            ),
        type text
    )
in
    WithErrorColumns
~~~

Cột ErrorColumns cho biết dòng gặp lỗi ở một hay nhiều trường. Tùy yêu cầu vận hành, có thể tạo thêm ErrorMessages để lấy nội dung thông báo từ error record.

### 10.5. Lấy thông báo lỗi

~~~powerquery
let
    Source = Sales_TypeErrors,
    CriticalColumns = {"OrderID", "OrderDate", "CustomerID", "Quantity", "NetAmount"},
    WithErrorMessages = Table.AddColumn(
        Source,
        "ErrorMessages",
        (row as record) =>
            Text.Combine(
                List.Transform(
                    List.Select(
                        CriticalColumns,
                        (columnName as text) =>
                            (try Record.Field(row, columnName))[HasError]
                    ),
                    (columnName as text) =>
                        let
                            Attempt = try Record.Field(row, columnName)
                        in
                            columnName & ": " & Attempt[Error][Message]
                ),
                " | "
            ),
        type text
    )
in
    WithErrorMessages
~~~

Nếu phiên bản connector hoặc loại error record có cấu trúc khác, kiểm tra trực tiếp Error details trong Power Query và điều chỉnh trường hiển thị. Không giả định mọi connector cung cấp cùng một message.

## 11. Ví dụ dữ liệu và cách tách lỗi

### 11.1. Dữ liệu sau khi combine

Giả sử Sales_Combined_Raw có:

| SourceFile | OrderID | OrderDate | Quantity | NetAmount |
|---|---|---|---|---|
| Sales_2026-01.xlsx | SO001 | 15/01/2026 | 2 | 1.250.000,00 |
| Sales_2026-01.xlsx | SO002 | 16/01/2026 | chưa rõ | 980.000,00 |
| Sales_2026-02.xlsx | SO003 | 31/02/2026 | 1 | 450.000,00 |
| Sales_2026-02.xlsx | SO004 | 18/02/2026 | 3 | không rõ |
| Sales_2026-02.xlsx | SO005 | 19/02/2026 | 1 | 720.000,00 |

Đây là dữ liệu minh họa. Các giá trị ngày và số tiền có thể là text trong nguồn, dù bảng trình bày cho dễ đọc.

### 11.2. Kết quả chuyển kiểu

Với locale và kiểu đích phù hợp:
- SO001 có thể chuyển thành công nếu ngày và tiền tuân thủ format.
- SO002 lỗi ở Quantity vì “chưa rõ” không phải số nguyên.
- SO003 lỗi ở OrderDate vì ngày 31/02 không tồn tại.
- SO004 lỗi ở NetAmount vì “không rõ” không phải số.
- SO005 có thể hợp lệ.

### 11.3. Bảng hợp lệ

Sales_Valid chỉ chứa dòng không có lỗi trong các cột đã chọn. Với ví dụ này, SO001 và SO005 được giữ lại.

### 11.4. Bảng lỗi kiểu

Sales_TypeErrors chứa SO002, SO003 và SO004, cùng SourceFile, SourceRowNumber và raw values. Người phụ trách có thể phân loại:
- Sửa nguồn nếu giá trị thực đã biết.
- Yêu cầu owner xác nhận nếu không rõ.
- Giữ dòng ở quarantine nếu chưa thể xác minh.
- Nạp lại sau khi nguồn được sửa và refresh.

Không tự thay “chưa rõ” thành 0 hoặc “không rõ” thành null rồi coi dữ liệu hợp lệ. Thay thế chỉ được thực hiện khi có quy tắc nghiệp vụ và owner phê duyệt.

## 12. Phân biệt type error với business exception

### 12.1. Business exception query

Sau khi tách type errors, kiểm tra các dòng chuyển kiểu thành công nhưng vi phạm rule. Ví dụ bảng này chỉ dành cho đơn bán thông thường, quantity phải lớn hơn 0 và OrderID không được trống:

~~~powerquery
let
    Source = Sales_Valid,
    Exceptions = Table.SelectRows(
        Source,
        each
            [OrderID] = null
            or Text.Trim([OrderID]) = ""
            or [Quantity] = null
            or [Quantity] <= 0
    )
in
    Exceptions
~~~

Nếu bảng có return/refund hoặc adjustment, điều kiện Quantity <= 0 có thể không phù hợp. Tách rule theo transaction type và policy thay vì loại bỏ mọi giá trị âm.

### 12.2. Ready-for-model

Có thể tạo Sales_ReadyForModel bằng cách loại các business exceptions đã được xác định và giữ lại các trường cần thiết. Điều kiện publish cần ghi rõ trong data contract.

Không nên dùng tên Sales_Valid cho dữ liệu đã qua mọi kiểm soát nếu thực tế nó chỉ loại lỗi kiểu. Tên query phải phản ánh đúng mức kiểm tra đã hoàn thành.

### 12.3. Quarantine workflow

Bảng quarantine nên có:
- SourceFile.
- SourceRowNumber.
- Business key.
- Raw value.
- Error column.
- Error message.
- Incident/Batch ID.
- Error category.
- Owner xử lý.
- Resolution status.
- Resolution note.
- Reprocess date.

Bảng lỗi không chỉ để xem; nó phải có quy trình xử lý, người chịu trách nhiệm và trạng thái đóng.

## 13. Đối soát sau khi combine

### 13.1. Đối soát số lượng tệp

Kiểm tra:
- Số file trong folder.
- Số file đủ điều kiện.
- Số file đọc thành công.
- Số file lỗi.
- File kỳ nào bị thiếu hoặc trùng.
- File có ngày sửa đổi bất thường.

Nếu kỳ cần 12 file nhưng chỉ có 11 file, dữ liệu có thể vẫn load thành công nhưng chưa đầy đủ.

### 13.2. Đối soát số dòng

Có thể lập bảng kiểm soát:

| Chỉ tiêu | Ý nghĩa |
|---|---|
| Source row count | Tổng dòng trong các bảng nguồn đọc được |
| Valid row count | Dòng không lỗi kiểu |
| Type error row count | Dòng có lỗi chuyển kiểu |
| Business exception count | Dòng chuyển kiểu được nhưng vi phạm rule |
| Ready row count | Dòng đủ điều kiện publish |
| File error count | Workbook không đọc được |

Tùy thiết kế, các nhóm có thể chồng lấn nếu business exceptions được tính từ valid rows; cần định nghĩa cách cộng để tránh double count.

### 13.3. Kiểm tra khóa và trùng lặp

- OrderID có duy nhất ở grain order không?
- Có duplicate giữa các tháng không?
- Có đơn được điều chỉnh hoặc gửi lại ở file kỳ sau không?
- Nếu cùng OrderID xuất hiện lại, quy tắc chọn version nào?
- Có CustomerID null hoặc không mapping không?

Không xóa duplicate theo OrderID một cách tự động nếu nguồn có nhiều dòng order line hoặc giao dịch cập nhật.

### 13.4. Đối soát tổng tiền và số lượng

So sánh tổng NetAmount và Quantity giữa:
- File nguồn đã đọc.
- Dòng hợp lệ.
- Dòng quarantine.
- Bảng publish.
- Báo cáo nguồn chuẩn.

Đối soát cùng kỳ, currency, transaction type và grain. Nếu dòng lỗi bị loại khỏi output, phải ghi rõ tổng tiền bị treo trong quarantine để người dùng biết mức ảnh hưởng.

### 13.5. Kiểm tra phân bố

Ngoài tổng toàn bộ, kiểm tra theo:
- Tháng.
- Region.
- Channel.
- Product.
- Order Status.
- SourceFile.

Một tổng toàn hệ thống có thể gần đúng trong khi một tháng hoặc một Region bị thiếu dữ liệu.

## 14. Xử lý lỗi và nạp lại

### 14.1. Phân loại nguyên nhân

- Lỗi nhập liệu: người tạo file gõ sai.
- Lỗi format: locale hoặc kiểu ô không nhất quán.
- Lỗi schema: đổi tên/xóa cột hoặc đổi Table.
- Lỗi nguồn: file thiếu hoặc không đầy đủ.
- Lỗi logic: giá trị đúng kiểu nhưng sai nghiệp vụ.
- Lỗi connector: workbook không đọc được hoặc thiếu quyền.

### 14.2. Quy trình xử lý

1. Ghi nhận kỳ, file và dòng lỗi.
2. Xác định cột và raw value.
3. Phân loại type error, business exception hay file error.
4. Liên hệ owner nguồn để xác nhận giá trị đúng.
5. Sửa ở nguồn hoặc áp dụng transformation đã được duyệt.
6. Lưu resolution note và người phê duyệt.
7. Refresh query hoặc xử lý lại file liên quan.
8. Xác nhận dòng đã rời quarantine đúng cách.
9. Đối soát row count, totals và KPI.
10. Đóng lỗi khi có bằng chứng.

### 14.3. Không sửa bằng phỏng đoán

Không tự:
- Chuyển text không rõ thành 0.
- Thay ngày lỗi bằng ngày đầu hoặc cuối tháng.
- Bỏ dấu phân cách hàng nghìn tùy tiện.
- Xóa toàn bộ file có một dòng lỗi.
- Bỏ qua dòng lỗi mà không ghi nhận tác động.

Nếu nghiệp vụ cho phép default hoặc mapping, ghi rule, owner, effective date và test case.

### 14.4. Idempotent refresh

Refresh lặp lại phải cho kết quả nhất quán. Nếu mỗi lần refresh lại append toàn bộ file vào một bảng mà không kiểm soát, dữ liệu có thể bị nhân đôi.

Với Power Query lấy dữ liệu từ Folder, thường query được tính lại từ các file hiện tại; tuy nhiên downstream load, append hoặc quy trình lưu kết quả bên ngoài có thể có semantics khác. Kiểm tra khóa và số dòng sau nhiều lần refresh.

## 15. Refresh và xử lý file tháng mới

### 15.1. Quy trình tháng mới

1. Nhà cung cấp đặt file vào folder input.
2. Kiểm tra tên file và kỳ.
3. Xác nhận Table SalesData tồn tại.
4. Refresh Sales_Files_Staging.
5. Kiểm tra Sales_FileErrors.
6. Kiểm tra schema và số file đã đọc.
7. Refresh Sales_Typed.
8. Kiểm tra Sales_TypeErrors và Sales_BusinessExceptions.
9. Đối soát số dòng, tổng tiền và kỳ.
10. Chỉ refresh/publish model sau khi điều kiện chất lượng đạt.

### 15.2. Gate trước khi công bố

Có thể đặt điều kiện:
- Tất cả file bắt buộc có mặt.
- Không có file lỗi chưa được chấp nhận.
- Type error count bằng 0 hoặc nằm trong quy trình quarantine được phê duyệt.
- Business exceptions được phân loại.
- Key integrity đạt.
- Tổng tiền đối soát trong tolerance.
- Data As Of và kỳ dữ liệu rõ.

Nếu có lỗi, hiển thị trạng thái PARTIAL hoặc NOT READY theo quy ước, không gắn nhãn dữ liệu đầy đủ.

### 15.3. Incremental refresh

Với tập dữ liệu lớn, cân nhắc incremental refresh nếu nền tảng và nguồn hỗ trợ. Cần xác định:
- Date column để partition.
- RangeStart/RangeEnd.
- Late-arriving data window.
- Cách xử lý correction và delete.
- Backfill khi logic thay đổi.

Không bật incremental refresh chỉ để tăng tốc nếu dữ liệu cũ có thể được cập nhật mà không có cơ chế reprocess.

## 16. Tối ưu và vận hành query

### 16.1. Giảm dữ liệu sớm

- Lọc extension và file trước khi mở workbook.
- Chỉ chọn object cần thiết.
- Chỉ giữ cột cần dùng.
- Loại dòng tiêu đề phụ hoặc ghi chú theo quy tắc rõ.
- Đẩy filter về source nếu query folding được hỗ trợ.

Với Excel files, query folding thường hạn chế hơn so với database source; vẫn nên giảm số file và cột không cần thiết.

### 16.2. Tránh combine quá nhiều object

Nếu mỗi workbook có nhiều sheet/table, chọn đúng object theo contract. Không combine mọi sheet rồi hy vọng các cột sẽ khớp.

### 16.3. Tách query theo trách nhiệm

Một cấu trúc dễ bảo trì:

- fnReadSalesFile: đọc một file.
- Sales_Files_Staging: liệt kê và thử đọc file.
- Sales_Combined_Raw: combine dữ liệu đọc được.
- Sales_FileErrors: lỗi ở cấp file.
- Sales_Typed: giữ raw values và chuyển kiểu.
- Sales_Valid: loại type errors.
- Sales_TypeErrors: quarantine lỗi kiểu.
- Sales_BusinessExceptions: lỗi quy tắc nghiệp vụ.
- Sales_ReadyForModel: dữ liệu đã qua gate.

Có thể tắt Enable Load cho query trung gian để giảm dung lượng model, nhưng vẫn giữ chúng trong Power Query để kiểm tra. Các bảng lỗi có thể load vào sheet kiểm soát hoặc lưu theo quy trình quản trị riêng.

### 16.4. Privacy levels và credentials

Power Query có thể kết hợp nhiều nguồn. Cần cấu hình privacy level và credential theo policy. Không đặt mật khẩu trong M code hoặc ghi token vào workbook. Nếu nguồn folder nằm trên network share, xác nhận identity refresh có quyền đọc khi chạy theo lịch.

## 17. Checklist nghiệm thu dự án

### Nguồn và contract

- [ ] Folder input không chứa output/archive.
- [ ] Quy ước tên file và kỳ rõ ràng.
- [ ] Table name và header được chuẩn hóa.
- [ ] Required/optional columns được phân loại.
- [ ] Locale và đơn vị được xác nhận.

### Combine và schema

- [ ] File tạm/ẩn/ngoài phạm vi được lọc.
- [ ] Đọc đúng Table/Sheet.
- [ ] File lỗi được tách riêng.
- [ ] SourceFile và SourceRowNumber được giữ.
- [ ] Cột thiếu/thừa được kiểm soát.
- [ ] Schema drift được phát hiện.

### Type errors và business rules

- [ ] Raw values được giữ để điều tra.
- [ ] Date, number và currency dùng locale phù hợp.
- [ ] TypeErrors được tách riêng.
- [ ] Valid output không chứa error ở cột kiểm soát.
- [ ] Business exceptions được kiểm tra độc lập.
- [ ] Không thay lỗi bằng giá trị mặc định khi chưa duyệt.

### Đối soát và refresh

- [ ] Số file và kỳ dữ liệu đầy đủ.
- [ ] Source/valid/error row counts được đối soát.
- [ ] Key uniqueness và duplicate rules đạt.
- [ ] Tổng tiền và quantity được kiểm tra.
- [ ] Refresh lặp lại không tạo duplicate.
- [ ] Có gate trước khi publish.
- [ ] Owner và runbook xử lý lỗi được xác định.

## 18. Bài tập thực hành

Dùng tình huống SalesInput với các file tháng ở phần mở đầu.

### Bài 1 — Thiết kế folder

Đề xuất cấu trúc thư mục cho file đầu vào, archive, quarantine và output. Giải thích vì sao output không nên nằm trong folder được Folder.Files đọc.

### Bài 2 — Data contract

Viết data contract cho SalesData gồm tên bảng, cột bắt buộc, kiểu dữ liệu, locale, grain và owner.

### Bài 3 — Chọn object workbook

Giải thích vì sao cần chọn đúng Item và Kind trong Excel.Workbook. Nêu rủi ro khi lấy object đầu tiên trong workbook.

### Bài 4 — Chuẩn hóa schema

Một file dùng “Mã đơn”, file khác dùng “Số đơn”. Đề xuất mapping về tên chuẩn và cách phát hiện cột bắt buộc bị thiếu.

### Bài 5 — Chuyển kiểu

Xác định locale phù hợp cho ngày dd/MM/yyyy và số 1.234,56. Giải thích vì sao không nên áp dụng một locale nếu nguồn trộn format không có quy tắc.

### Bài 6 — Tách lỗi

Với dữ liệu SO001 đến SO005 ở mục 11, xác định dòng nào vào Sales_Valid và dòng nào vào Sales_TypeErrors. Nêu raw value cần giữ.

### Bài 7 — Đối soát

Thiết kế bảng control gồm số file, số dòng nguồn, số dòng hợp lệ, số dòng lỗi kiểu, lỗi nghiệp vụ, tổng NetAmount và kỳ dữ liệu.

### Bài 8 — Refresh tháng mới

Viết runbook ngắn cho người vận hành khi nhận file tháng mới, bao gồm file lỗi, schema drift, quarantine và điều kiện publish.

## 19. Gợi ý tự đối chiếu

### Bài 1

Ví dụ:

~~~text
SalesInput/
  2026/
SalesArchive/
SalesQuarantine/
SalesOutput/
~~~

Folder.Files chỉ đọc SalesInput. Archive, quarantine và output nằm ngoài phạm vi để tránh đọc lại file cũ hoặc file kết quả.

### Bài 2

SalesData có grain một dòng mỗi order. Required columns: OrderID, OrderDate, CustomerID, Quantity, NetAmount. OrderID và CustomerID là text; OrderDate là date; Quantity là số nguyên theo policy; NetAmount là decimal/currency. Locale được xác nhận theo format nguồn, owner là nhóm cung cấp Sales.

### Bài 3

Excel.Workbook trả nhiều object gồm Table, Sheet và các object khác. Chọn Item = SalesData và Kind = Table bảo đảm lấy đúng dữ liệu. Lấy object đầu tiên có thể đọc nhầm sheet hướng dẫn hoặc bảng phụ.

### Bài 4

Map cả “Mã đơn” và “Số đơn” thành OrderID sau khi xác nhận cùng business meaning. Sau rename, kiểm tra danh sách required columns. Nếu OrderID không tồn tại, ghi file/schema error thay vì tạo null rồi công bố dữ liệu.

### Bài 5

Dùng locale phù hợp như vi-VN nếu nguồn thực sự theo dd/MM/yyyy và 1.234,56. Nếu cùng folder trộn vi-VN và en-US, cần chuẩn hóa ở nguồn hoặc tạo parser theo source contract. Không đoán locale từng dòng nếu giá trị mơ hồ.

### Bài 6

- SO001: hợp lệ nếu date và amount tuân thủ locale.
- SO002: TypeErrors tại Quantity; giữ raw “chưa rõ”.
- SO003: TypeErrors tại OrderDate; giữ raw “31/02/2026”.
- SO004: TypeErrors tại NetAmount; giữ raw “không rõ”.
- SO005: hợp lệ nếu các trường còn lại đạt.

### Bài 7

Bảng control nên có kỳ, expected file count, actual file count, file errors, source rows, valid rows, type error rows, business exception rows, ready rows, total source amount, valid amount, quarantined amount và reconciliation status. Cần nêu rõ nhóm lỗi có chồng lấn hay không.

### Bài 8

Runbook: kiểm tra tên file và kỳ; xác nhận Table; refresh staging; kiểm tra file errors và schema; refresh typed query; review type/business exceptions; xác nhận sửa lỗi; đối soát số dòng và tổng tiền; kiểm tra Data As Of; chỉ publish khi gate đạt; lưu kết quả và người phê duyệt.

## Ghi nhớ để áp dụng

Một quy trình Power Query ổn định bắt đầu từ data contract và thư mục nguồn được kiểm soát. Hãy đọc đúng Table, chuẩn hóa tên cột, giữ SourceFile và SourceRowNumber, xác định locale trước khi chuyển kiểu và giữ raw values để điều tra.

Tách lỗi thành ít nhất ba loại: lỗi đọc file, lỗi chuyển kiểu và lỗi quy tắc nghiệp vụ. Dùng Keep Errors hoặc Table.SelectRowsWithErrors để tạo quarantine; dùng Remove Errors hoặc Table.RemoveRowsWithErrors để tạo tập không có lỗi kiểu. Không nhầm tập không có type error với tập đã được xác nhận đúng nghiệp vụ.

Trước khi publish, đối soát file count, row count, key, tổng tiền, kỳ dữ liệu và trạng thái quarantine. Quy trình xử lý phải có owner, resolution note, refresh và bằng chứng nghiệm thu. Không tự thay giá trị lỗi bằng 0, null hoặc ngày giả định khi chưa có quy tắc được phê duyệt.

Trước khi kết thúc refresh tháng, hãy xác nhận: **đã đọc đủ file chưa? schema có đúng contract không? lỗi kiểu đã được tách chưa? raw values có thể truy vết không? dòng hợp lệ đã qua business checks chưa? số dòng và tổng tiền đã đối soát chưa? dữ liệu đã đủ điều kiện publish chưa?**
