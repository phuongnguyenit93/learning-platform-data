# Giữ tên tệp và chỉ số dòng để truy vết từng giao dịch bị lỗi

> **Chương:** Power Query nâng cao  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Nhóm BI thường gộp hàng chục file CSV hoặc Excel thành một bảng giao dịch. Khi một dòng có ngày không hợp lệ, mã đơn trống hoặc số tiền không chuyển đổi được, Power Query có thể báo lỗi ở bước biến đổi. Nếu đã bỏ tên file, lọc dòng trống, sắp xếp hoặc gộp dữ liệu trước khi thêm chỉ số, người vận hành sẽ khó biết lỗi xuất phát từ file nào và dòng nào trong nguồn.

Để truy vết được một giao dịch, hãy giữ **dấu vết nguồn ngay từ lúc đọc từng tệp**:

- **SourceFile:** tên tệp gốc.
- **SourcePath:** đường dẫn đầy đủ để phân biệt hai file trùng tên ở thư mục khác nhau.
- **SourceRow:** chỉ số bản ghi trong tệp nguồn, được tạo trước khi lọc hoặc biến đổi dữ liệu.
- **Raw values:** giá trị gốc trước khi chuyển kiểu.
- **ErrorFields / ErrorMessage:** trường nào lỗi và thông tin lỗi tương ứng.

Bài học xây dựng một quy trình Power Query M cho nhiều file CSV: đọc từng file, giữ metadata nguồn, thêm chỉ số dòng, chuyển đổi ngày và số bằng `try`, tách bảng giao dịch lỗi khỏi bảng sạch, đồng thời theo dõi lỗi cấp tệp khi file không đọc được hoặc thiếu cột bắt buộc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao cần giữ tên tệp và chỉ số dòng trước khi gộp nhiều nguồn.
2. Dùng `Folder.Files` để lấy danh sách file và metadata của từng file.
3. Dùng `Table.PromoteHeaders` và `Table.AddIndexColumn` đúng thứ tự để tạo chỉ số bản ghi.
4. Viết hàm M xử lý từng file, thêm SourceFile, SourceFolder và SourcePath vào mọi dòng.
5. Dùng `try` để bắt lỗi chuyển kiểu ở từng giao dịch và giữ lại thông tin lỗi.
6. Phân biệt lỗi cấp tệp (file-level) với lỗi cấp dòng (row-level).
7. Tạo riêng các truy vấn dữ liệu đầy đủ, dữ liệu sạch, dòng lỗi và file lỗi.
8. Hiểu giới hạn của chỉ số dòng khi nguồn có dòng tiêu đề, dòng mở đầu, bộ lọc, sắp xếp hoặc trường văn bản chứa xuống dòng.
9. Thiết lập cổng chất lượng dữ liệu để không phát hành KPI khi còn lỗi chưa được xử lý.

## 2. Tình huống BI: gộp file bán hàng theo tháng

Một nhóm BI nhận các file CSV từ cửa hàng. Mỗi file có các cột:

| Cột | Ý nghĩa | Ví dụ |
|---|---|---|
| OrderID | Mã đơn hàng | O-101 |
| OrderDate | Ngày giao dịch, dạng dd/MM/yyyy | 01/04/2026 |
| AmountText | Số tiền được xuất dưới dạng text | 1250000 |
| Status | Trạng thái đơn | COMPLETED |

Nhóm cần tổng hợp số tiền của các đơn COMPLETED. Nguồn có thể chứa lỗi:

- Số tiền là chuỗi `abc` thay vì số.
- Ngày là `31/02/2026`, một ngày không hợp lệ.
- Một file thiếu cột bắt buộc.
- Một file không thể đọc do định dạng hoặc nội dung hỏng.

Nếu chỉ dùng bước Changed Type và xóa lỗi, giao dịch có thể biến mất khỏi báo cáo mà không còn thông tin để người vận hành tìm lại. Ta cần giữ nguyên dữ liệu gốc và tạo một bảng lỗi có thể truy ngược.

## 3. Bộ dữ liệu mẫu

Thư mục nguồn:

`C:\BI\Incoming\`

**Sales_April.csv**

~~~csv
OrderID,OrderDate,AmountText,Status
O-101,01/04/2026,1250000,COMPLETED
O-102,02/04/2026,abc,COMPLETED
O-103,03/04/2026,800000,PENDING
~~~

**Sales_May.csv**

~~~csv
OrderID,OrderDate,AmountText,Status
O-201,05/05/2026,950000,COMPLETED
O-202,31/02/2026,400000,COMPLETED
O-203,06/05/2026,150000,COMPLETED
~~~

Kết quả mong muốn:

- Tổng số bản ghi nguồn: **6**.
- Dòng có lỗi chuyển đổi: **2**.
- Dòng không có lỗi chuyển đổi: **4**.
- Hai lỗi cần truy vết:
  - Sales_April.csv, bản ghi nguồn 3, OrderID O-102: AmountText = abc.
  - Sales_May.csv, bản ghi nguồn 3, OrderID O-202: OrderDate = 31/02/2026.

Chỉ có ba giao dịch COMPLETED sạch để dùng tính tổng tạm thời:

\[
1.250.000+950.000+150.000
=\boxed{2.350.000\ \text{VND}}
\]

Đây là **subtotal từ các dòng hợp lệ**, chưa phải KPI được phép phát hành. Vì vẫn còn hai dòng lỗi, trạng thái chất lượng của đợt nạp phải là BLOCKED cho đến khi xử lý hoặc được chủ sở hữu dữ liệu phê duyệt ngoại lệ.

## 4. Hai loại lỗi cần tách biệt

### 4.1. Lỗi cấp tệp

Lỗi xảy ra trước khi có thể tạo bảng giao dịch:

- File không đọc được hoặc binary hỏng.
- File không đúng định dạng được mong đợi.
- File thiếu OrderID, OrderDate, AmountText hoặc Status.
- File có cấu trúc khác với hợp đồng schema.

Khi không tạo được bảng dòng, ta không có SourceRow đáng tin cậy. Vẫn có thể truy vết bằng SourceFile, SourcePath và thông tin lỗi cấp tệp.

### 4.2. Lỗi cấp dòng

File đọc được và có schema đúng, nhưng một giá trị trong một giao dịch không hợp lệ:

- OrderDate không chuyển thành date được.
- AmountText không chuyển thành number được.
- Mã giao dịch không hợp lệ theo quy tắc nghiệp vụ.
- Trạng thái nằm ngoài danh mục cho phép.

Lỗi cấp dòng phải giữ được tên file, chỉ số bản ghi, khóa giao dịch và giá trị gốc. Không loại dòng lỗi trước khi tạo bảng kiểm tra.

## 5. Thêm chỉ số dòng đúng thời điểm

Hàm `Table.AddIndexColumn` thêm một cột chỉ số với giá trị bắt đầu và bước tăng do người dùng chỉ định:

~~~powerquery
Table.AddIndexColumn(
    table,
    "SourceRow",
    2,
    1,
    Int64.Type
)
~~~

Với CSV có header ở bản ghi đầu tiên, dữ liệu bắt đầu ở dòng 2. Vì vậy chỉ số bắt đầu là 2:

| Bản ghi | SourceRow |
|---|---:|
| Header | Không được tính |
| O-101 | 2 |
| O-102 | 3 |
| O-103 | 4 |

**Thứ tự rất quan trọng:** thêm chỉ số ngay sau khi đã xác định hàng tiêu đề và trước khi lọc dòng, loại dòng trống, sắp xếp, loại trùng hoặc biến đổi làm thay đổi thứ tự.

Không thêm một chỉ số duy nhất sau `Table.Combine` rồi gọi đó là dòng nguồn. Chỉ số sau khi gộp chỉ phản ánh vị trí trong bảng kết quả tổng hợp; nó không chỉ ra vị trí trong từng file ban đầu.

### 5.1. Chỉ số dòng nguồn không phải số dòng hiển thị sau lọc

Ví dụ:

1. File có header ở dòng 1.
2. O-101 ở dòng 2.
3. O-102 ở dòng 3.
4. O-103 ở dòng 4.
5. Sau đó truy vấn lọc bỏ O-101.

Nếu thêm index sau khi lọc, O-102 có thể mang index 2. Chỉ số này không còn khớp vị trí gốc là dòng 3. Vì vậy phải giữ SourceRow trước bước lọc.

### 5.2. Chọn giá trị bắt đầu theo vị trí header

Nếu file có 4 dòng tiêu đề/phần giới thiệu trước header:

~~~powerquery
let
    Skipped = Table.Skip(Source, 4),
    Promoted = Table.PromoteHeaders(Skipped, [PromoteAllScalars = true]),
    Indexed = Table.AddIndexColumn(
        Promoted,
        "SourceRow",
        6,
        1,
        Int64.Type
    )
in
    Indexed
~~~

Nếu header ở dòng 5, bản ghi dữ liệu đầu tiên là dòng 6, nên initialValue là 6. Không dùng mặc định 2 khi nguồn có phần mở đầu.

## 6. Định nghĩa hàm đọc một file CSV

Tạo một Blank Query, đặt tên `fnParseCsv`, mở Advanced Editor và nhập hàm:

~~~powerquery
(content as binary, sourceFile as text, sourceFolder as text) as table =>
let
    CsvRows =
        Csv.Document(
            content,
            [
                Delimiter = ",",
                Encoding = 65001,
                QuoteStyle = QuoteStyle.Csv
            ]
        ),

    Promoted =
        Table.PromoteHeaders(
            CsvRows,
            [PromoteAllScalars = true, Culture = "en-US"]
        ),

    RequiredColumns = {"OrderID", "OrderDate", "AmountText", "Status"},
    MissingColumns =
        List.Difference(
            RequiredColumns,
            Table.ColumnNames(Promoted)
        ),

    Checked =
        if List.IsEmpty(MissingColumns) then
            Promoted
        else
            error Error.Record(
                "Schema.Error",
                "Tệp thiếu cột bắt buộc.",
                [
                    File = sourceFile,
                    MissingColumns = MissingColumns
                ]
            ),

    Indexed =
        Table.AddIndexColumn(
            Checked,
            "SourceRow",
            2,
            1,
            Int64.Type
        ),

    WithFile =
        Table.AddColumn(
            Indexed,
            "SourceFile",
            each sourceFile,
            type text
        ),

    WithFolder =
        Table.AddColumn(
            WithFile,
            "SourceFolder",
            each sourceFolder,
            type text
        ),

    WithPath =
        Table.AddColumn(
            WithFolder,
            "SourcePath",
            each sourceFolder & sourceFile,
            type text
        ),

    DateTry =
        Table.AddColumn(
            WithPath,
            "DateTry",
            each
                if [OrderDate] = null or Text.Trim(Text.From([OrderDate])) = "" then
                    [HasError = false, Value = null]
                else
                    try
                        Date.FromText(
                            Text.Trim(Text.From([OrderDate])),
                            [Format = "dd/MM/yyyy", Culture = "vi-VN"]
                        ),
            type record
        ),

    AmountTry =
        Table.AddColumn(
            DateTry,
            "AmountTry",
            each
                if [AmountText] = null or Text.Trim(Text.From([AmountText])) = "" then
                    [HasError = false, Value = null]
                else
                    try
                        Number.FromText(
                            Text.Trim(Text.From([AmountText])),
                            "en-US"
                        ),
            type record
        ),

    WithDateValue =
        Table.AddColumn(
            AmountTry,
            "OrderDateValue",
            each
                if [DateTry][HasError] then
                    null
                else
                    [DateTry][Value],
            type nullable date
        ),

    WithAmountValue =
        Table.AddColumn(
            WithDateValue,
            "AmountValue",
            each
                if [AmountTry][HasError] then
                    null
                else
                    [AmountTry][Value],
            type nullable number
        ),

    WithDateError =
        Table.AddColumn(
            WithAmountValue,
            "DateError",
            each
                if [DateTry][HasError] then
                    Text.From(
                        Record.FieldOrDefault(
                            [DateTry][Error],
                            "Message",
                            "Không phân tích được ngày."
                        )
                    )
                else
                    null,
            type nullable text
        ),

    WithAmountError =
        Table.AddColumn(
            WithDateError,
            "AmountError",
            each
                if [AmountTry][HasError] then
                    Text.From(
                        Record.FieldOrDefault(
                            [AmountTry][Error],
                            "Message",
                            "Không phân tích được số tiền."
                        )
                    )
                else
                    null,
            type nullable text
        ),

    WithErrorFields =
        Table.AddColumn(
            WithAmountError,
            "ErrorFields",
            each
                let
                    Fields =
                        List.RemoveNulls(
                            {
                                if [DateTry][HasError] then "OrderDate" else null,
                                if [AmountTry][HasError] then "AmountText" else null
                            }
                        )
                in
                    if List.IsEmpty(Fields) then
                        null
                    else
                        Text.Combine(Fields, ", "),
            type nullable text
        ),

    WithErrorMessage =
        Table.AddColumn(
            WithErrorFields,
            "ErrorMessage",
            each
                let
                    Messages =
                        List.RemoveNulls(
                            {[DateError], [AmountError]}
                        )
                in
                    if List.IsEmpty(Messages) then
                        null
                    else
                        Text.Combine(Messages, " | "),
            type nullable text
        ),

    WithErrorFlag =
        Table.AddColumn(
            WithErrorMessage,
            "HasError",
            each [DateTry][HasError] or [AmountTry][HasError],
            type logical
        ),

    WithCleanOrderID =
        Table.AddColumn(
            WithErrorFlag,
            "OrderID_Clean",
            each
                if [OrderID] = null then
                    null
                else
                    Text.Trim(Text.From([OrderID])),
            type nullable text
        ),

    WithCleanStatus =
        Table.AddColumn(
            WithCleanOrderID,
            "Status_Clean",
            each
                if [Status] = null then
                    null
                else
                    Text.Upper(Text.Trim(Text.From([Status]))),
            type nullable text
        ),

    Result =
        Table.RemoveColumns(
            WithCleanStatus,
            {"DateTry", "AmountTry"}
        )
in
    Result
~~~

Hàm giữ lại các trường gốc OrderDate và AmountText; các giá trị đã chuyển kiểu nằm trong OrderDateValue và AmountValue. Nhờ vậy người kiểm tra có thể so sánh giá trị nguồn với giá trị chuẩn hóa.

### 6.1. Tại sao dùng try cho từng cột?

`try expression` trả về một record:

- Nếu thành công: `[HasError = false, Value = kết_quả]`.
- Nếu thất bại: `[HasError = true, Error = error_record]`.

Hàm không dừng toàn bộ bảng khi một giá trị ngày hoặc tiền bị lỗi. Nó ghi kết quả thành các cột DateError, AmountError, ErrorFields, ErrorMessage và HasError.

Giá trị null hoặc chuỗi rỗng trong ví dụ được giữ thành null, không tự xem là lỗi chuyển kiểu. Nếu nghiệp vụ yêu cầu ngày và tiền bắt buộc không được trống, hãy thêm cờ RequiredValueMissing riêng và đưa nó vào ErrorFields; đừng nhầm null với lỗi parse.

Đặt `try` sát biểu thức có khả năng lỗi — ở đây là từng lời gọi Date.FromText và Number.FromText bên trong hàm tạo cột. M không đánh giá mọi biểu thức ngay khi khai báo bước; nếu chỉ bọc `try` quanh một bước bảng rồi lỗi chỉ phát sinh khi một ô được đọc ở bước sau, lỗi có thể thoát khỏi vị trí bắt lỗi dự kiến. Vì vậy, hãy bắt lỗi tại trường/cột gây lỗi và dùng bước kiểm tra rõ ràng ở cấp tệp.

Trong hàm mẫu, HasError chỉ đại diện cho lỗi chuyển đổi ngày và tiền. Nếu muốn kiểm tra cả khóa trống hoặc trạng thái ngoài danh mục, có thể thêm bước kiểm tra nghiệp vụ sau khi gộp:

~~~powerquery
let
    Source = Orders_AllRows,
    WithValidationError =
        Table.AddColumn(
            Source,
            "ValidationError",
            each
                let
                    Issues =
                        List.RemoveNulls(
                            {
                                if [OrderID_Clean] = null or [OrderID_Clean] = "" then
                                    "OrderID trống"
                                else
                                    null,
                                if [Status_Clean] = null or
                                    not List.Contains(
                                        {"COMPLETED", "PENDING", "CANCELLED"},
                                        [Status_Clean]
                                    ) then
                                    "Status không hợp lệ"
                                else
                                    null
                            }
                        )
                in
                    if List.IsEmpty(Issues) then
                        null
                    else
                        Text.Combine(Issues, "; "),
            type nullable text
        ),
    WithAnyError =
        Table.AddColumn(
            WithValidationError,
            "HasAnyError",
            each [HasError] or [ValidationError] <> null,
            type logical
        )
in
    WithAnyError
~~~

Nếu dùng bước mở rộng này, hãy lọc bảng lỗi bằng HasAnyError thay vì chỉ HasError. Danh mục trạng thái phải lấy từ hợp đồng dữ liệu được chủ sở hữu nghiệp vụ phê duyệt; ví dụ trên chỉ dùng ba trạng thái của bộ dữ liệu học tập.

## 7. Đọc toàn bộ thư mục và bắt lỗi cấp tệp

Tạo Blank Query tên `FilePackage`. Query này đọc danh sách CSV, gọi `fnParseCsv` cho từng file và giữ riêng các file lỗi:

~~~powerquery
let
    FolderPath = "C:\BI\Incoming",

    Source = Folder.Files(FolderPath),

    CsvFiles =
        Table.SelectRows(
            Source,
            each
                Text.Lower([Extension]) = ".csv"
                and not Text.StartsWith([Name], "~$")
        ),

    Selected =
        Table.SelectColumns(
            CsvFiles,
            {"Content", "Name", "Folder Path"}
        ),

    WithParseResult =
        Table.AddColumn(
            Selected,
            "ParseResult",
            each
                try
                    Table.Buffer(
                        fnParseCsv(
                            [Content],
                            [Name],
                            [Folder Path]
                        )
                    ),
            type record
        ),

    SuccessfulFiles =
        Table.SelectRows(
            WithParseResult,
            each [ParseResult][HasError] = false
        ),

    ParsedTables =
        List.Transform(
            SuccessfulFiles[ParseResult],
            each [Value]
        ),

    AllRows =
        if List.IsEmpty(ParsedTables) then
            error Error.Record(
                "Files.Error",
                "Không có tệp CSV nào đọc thành công.",
                FolderPath
            )
        else
            Table.Combine(ParsedTables),

    FailedFiles =
        Table.SelectRows(
            WithParseResult,
            each [ParseResult][HasError] = true
        ),

    WithFileError =
        Table.AddColumn(
            FailedFiles,
            "FileError",
            each
                Text.From(
                    Record.FieldOrDefault(
                        [ParseResult][Error],
                        "Message",
                        "Không đọc được tệp."
                    )
                ),
            type text
        ),

    WithFileErrorDetail =
        Table.AddColumn(
            WithFileError,
            "FileErrorDetail",
            each
                Record.FieldOrDefault(
                    [ParseResult][Error],
                    "Detail",
                    null
                ),
            type any
        ),

    FileErrors =
        Table.SelectColumns(
            WithFileErrorDetail,
            {"Name", "Folder Path", "FileError", "FileErrorDetail"}
        )
in
    [
        AllRows = AllRows,
        FileErrors = FileErrors
    ]
~~~

Query FilePackage trả về một **record** có hai thành phần:

- AllRows: tất cả dòng từ những file đọc thành công, bao gồm cả dòng có lỗi dữ liệu.
- FileErrors: danh sách file không thể phân tích, thiếu cột bắt buộc hoặc gặp lỗi ở cấp tệp.

`Table.Buffer` trong ví dụ buộc các giá trị scalar của bảng mỗi file được đánh giá trong phạm vi `try`, giúp lỗi phát sinh trong lúc đọc/chuyển đổi được ghi nhận ở cấp file. Buffer là thao tác nạp bảng vào bộ nhớ; nó có thể tăng thời gian và bộ nhớ sử dụng. Chỉ dùng cách này khi kích thước file phù hợp và cần cô lập lỗi từng file. Buffer có tính chất nông: nó ép đánh giá ô scalar, không tự đánh giá sâu mọi record/list/table lồng bên trong.

### 7.1. Tạo các query đầu ra từ FilePackage

Tạo query `Orders_AllRows`:

~~~powerquery
FilePackage[AllRows]
~~~

Tạo query `Orders_FileErrors`:

~~~powerquery
FilePackage[FileErrors]
~~~

Nếu không có file nào đọc thành công, Orders_AllRows báo Files.Error; Orders_FileErrors vẫn là nơi xem các file bị lỗi. Không biến tình huống không đọc được nguồn thành bảng rỗng có vẻ hợp lệ.

## 8. Tạo bảng giao dịch lỗi và bảng giao dịch sạch

### 8.1. Orders_RowErrors

Tạo query mới:

~~~powerquery
let
    Source = Orders_AllRows,
    Errors =
        Table.SelectRows(
            Source,
            each [HasError] = true
        ),
    Output =
        Table.SelectColumns(
            Errors,
            {
                "SourceFile",
                "SourceFolder",
                "SourcePath",
                "SourceRow",
                "OrderID",
                "OrderDate",
                "AmountText",
                "Status",
                "ErrorFields",
                "ErrorMessage"
            }
        )
in
    Output
~~~

Kết quả mong đợi:

| SourceFile | SourceRow | OrderID | ErrorFields | Giá trị nguồn lỗi |
|---|---:|---|---|---|
| Sales_April.csv | 3 | O-102 | AmountText | abc |
| Sales_May.csv | 3 | O-202 | OrderDate | 31/02/2026 |

Đây là bảng giao cho người phụ trách dữ liệu điều tra. SourcePath giúp phân biệt file trùng tên nằm trong các thư mục con khác nhau.

### 8.2. Orders_Valid

Tạo query:

~~~powerquery
let
    Source = Orders_AllRows,
    Valid =
        Table.SelectRows(
            Source,
            each [HasError] = false
        )
in
    Valid
~~~

Orders_Valid chỉ chứa dòng đã chuyển đổi ngày và số tiền thành công. Các dòng lỗi vẫn còn trong Orders_AllRows và Orders_RowErrors; không xóa chúng khỏi dấu vết kiểm toán.

### 8.3. File lỗi không giống dòng lỗi

Nếu Sales_June.csv thiếu cột AmountText, hàm fnParseCsv dừng ở bước kiểm tra schema trước khi tạo bảng giao dịch. File đó xuất hiện trong Orders_FileErrors, không xuất hiện trong Orders_RowErrors vì chưa có các dòng hợp lệ để gắn SourceRow.

Khi file lỗi cấp tệp, dùng tên file, đường dẫn và FileErrorDetail để sửa nguồn. Khi file đọc được nhưng một dòng lỗi, dùng SourceRow và OrderID để tìm giao dịch.

## 9. Đối soát trước khi tính KPI

Với hai file mẫu:

| Kiểm tra | Kết quả |
|---|---:|
| Số file đầu vào | 2 |
| Số dòng tổng hợp | 6 |
| Số dòng có lỗi | 2 |
| Số dòng hợp lệ | 4 |
| Số lỗi AmountText | 1 |
| Số lỗi OrderDate | 1 |

Trong Orders_Valid:

| OrderID | Status_Clean | AmountValue |
|---|---|---:|
| O-101 | COMPLETED | 1.250.000 |
| O-103 | PENDING | 800.000 |
| O-201 | COMPLETED | 950.000 |
| O-203 | COMPLETED | 150.000 |

Subtotal COMPLETED sạch:

\[
1.250.000+950.000+150.000
=2.350.000\ \text{VND}
\]

Có thể tạo query kiểm tra:

~~~powerquery
let
    Source = Orders_Valid,
    Completed =
        Table.SelectRows(
            Source,
            each [Status_Clean] = "COMPLETED"
        ),
    CompletedCount = Table.RowCount(Completed),
    CompletedAmount =
        if CompletedCount = 0 then
            0
        else
            List.Sum(Completed[AmountValue]),
    Result =
        #table(
            type table [
                ValidCompletedCount = Int64.Type,
                ValidCompletedAmount = number
            ],
            {{CompletedCount, CompletedAmount}}
        )
in
    Result
~~~

Kết quả là 3 đơn COMPLETED sạch và 2.350.000 VND. Tuy nhiên, vì Orders_RowErrors còn hai dòng, cần có cổng phát hành:

~~~powerquery
let
    FileErrorCount = Table.RowCount(Orders_FileErrors),
    RowErrorCount = Table.RowCount(Orders_RowErrors),
    ReleaseStatus =
        if FileErrorCount > 0 or RowErrorCount > 0 then
            "BLOCKED"
        else
            "READY",
    Result =
        #table(
            type table [
                FileErrorCount = Int64.Type,
                RowErrorCount = Int64.Type,
                ReleaseStatus = text
            ],
            {{FileErrorCount, RowErrorCount, ReleaseStatus}}
        )
in
    Result
~~~

Với dữ liệu mẫu, trạng thái là **BLOCKED** vì có 2 dòng lỗi. Subtotal 2.350.000 VND chỉ phục vụ điều tra và đối soát tạm thời; không tự coi đó là tổng cuối cùng của kỳ.

## 10. Hiểu đúng try và Table.SelectRowsWithErrors

Có hai cách quản lý lỗi.

**Cách A — bắt lỗi bằng try và tạo cột trạng thái.**

Trong bài này, DateTry và AmountTry giữ lỗi dưới dạng record. Các cột OrderDateValue và AmountValue trả null khi parse thất bại, đồng thời ErrorFields/HasError ghi nhận nguyên nhân. Vì lỗi đã được bắt, các ô giá trị đầu ra không còn là error cell; cần lọc bằng `[HasError] = true`.

**Cách B — để lỗi tồn tại trong ô và lọc bằng Table.SelectRowsWithErrors.**

Nếu chuyển kiểu trực tiếp mà không bắt lỗi:

~~~powerquery
let
    Typed =
        Table.TransformColumns(
            Source,
            {
                {
                    "AmountText",
                    each Number.FromText(Text.Trim(_), "en-US"),
                    type number
                }
            }
        ),
    ErrorRows =
        Table.SelectRowsWithErrors(
            Typed,
            {"AmountText"}
        )
in
    ErrorRows
~~~

Table.SelectRowsWithErrors trả các dòng có lỗi trong một hoặc nhiều cột được chỉ định. Cách này hữu ích khi muốn giữ error cell để kiểm tra trong Power Query. Tuy nhiên, nếu đã dùng try để chuyển lỗi thành record và cờ HasError, Table.SelectRowsWithErrors sẽ không phát hiện những lỗi đã được bắt; hãy dùng cờ HasError.

Không dùng `try ... otherwise 0` cho số tiền nếu 0 là giá trị nghiệp vụ hợp lệ. Làm vậy sẽ biến dữ liệu sai thành số 0 và che mất giao dịch cần điều tra.

## 11. Giữ tên file và index khi nguồn là Excel

Nếu thư mục chứa file Excel, quy trình tương tự nhưng dùng Excel.Workbook để lấy sheet hoặc table:

~~~powerquery
let
    Workbook = Excel.Workbook(content, null, true),
    SheetData = Workbook{[Item = "Orders", Kind = "Sheet"]}[Data],
    Promoted =
        Table.PromoteHeaders(
            SheetData,
            [PromoteAllScalars = true, Culture = "en-US"]
        ),
    Indexed =
        Table.AddIndexColumn(
            Promoted,
            "SourceRow",
            2,
            1,
            Int64.Type
        ),
    WithSource =
        Table.AddColumn(
            Indexed,
            "SourceFile",
            each sourceFile,
            type text
        )
in
    WithSource
~~~

Đây là đoạn bên trong hàm nhận binary, với các tham số content và sourceFile. Nếu workbook có Excel Table, hãy chọn đúng đối tượng theo Item/Kind thay vì mặc định chọn worksheet.

Microsoft khuyến nghị dùng Table.PromoteHeaders thay cho việc đặt useHeaders = true trong Excel.Workbook, vì việc chuyển số/ngày thành header text có thể phụ thuộc culture của môi trường. Thêm SourceRow ngay sau khi chọn đúng bảng và promote header, trước khi lọc dòng.

## 12. Giới hạn của SourceRow

SourceRow là chỉ số **bản ghi trong bảng đã được parser đọc**, không phải lúc nào cũng là số dòng vật lý trên màn hình.

### 12.1. CSV có trường chứa xuống dòng

CSV cho phép một trường text được đặt trong dấu ngoặc kép và chứa ký tự xuống dòng. Csv.Document với QuoteStyle.Csv xử lý xuống dòng nằm trong trường có quote như một phần dữ liệu. Khi đó SourceRow đếm bản ghi CSV logic; nó không nhất thiết bằng số dòng vật lý trong trình soạn thảo text.

Nếu cần chỉ ra chính xác số dòng vật lý của file text, phải dùng bộ parser có khả năng giữ offset/dòng nguồn và tuân thủ quy tắc quote của CSV. Không gọi index logic là số dòng vật lý khi dữ liệu có multiline fields.

### 12.2. Excel có tiêu đề hoặc dòng trống phía trên bảng

Nếu header nằm ở dòng 5, sau khi bỏ 4 dòng đầu và promote header, bắt đầu index từ 6. Nếu lọc bỏ dòng trống trước khi index, chỉ số sẽ không còn trùng dòng gốc. Khi cần vị trí worksheet chính xác, giữ các dòng gốc và thêm index trước bước lọc.

Với Excel Table có tên, index thường là thứ tự bản ghi trong Table; nó không tự phản ánh số hàng worksheet nếu bảng không bắt đầu ở hàng 1.

### 12.3. Không sort trước khi tạo index

Nếu sort theo OrderDate trước khi tạo index, SourceRow phản ánh thứ tự đã sắp xếp chứ không phải thứ tự gốc. Hãy thêm index trước sort. Nếu cần sort để xử lý nghiệp vụ, giữ SourceRow và SourceFile như metadata bất biến.

### 12.4. Ghép nhiều file

Mỗi file bắt đầu lại SourceRow theo vị trí trong file đó. Hai file đều có SourceRow = 2 là bình thường. Khóa truy vết nên là tổ hợp:

\[
\text{SourcePath}+\text{SourceRow}
\]

OrderID giúp nhận diện nghiệp vụ, nhưng SourcePath + SourceRow giúp truy lại đúng vị trí vật lý/logical record trong nguồn đã nhập.

## 13. Xử lý file thiếu schema hoặc sai cấu trúc

Hàm fnParseCsv kiểm tra các cột bắt buộc trước khi thêm index:

~~~powerquery
RequiredColumns = {"OrderID", "OrderDate", "AmountText", "Status"},
MissingColumns =
    List.Difference(
        RequiredColumns,
        Table.ColumnNames(Promoted)
    ),
Checked =
    if List.IsEmpty(MissingColumns) then
        Promoted
    else
        error Error.Record(
            "Schema.Error",
            "Tệp thiếu cột bắt buộc.",
            [
                File = sourceFile,
                MissingColumns = MissingColumns
            ]
        )
~~~

Nếu file thiếu AmountText, lỗi có:

- File: tên tệp nguồn.
- MissingColumns: danh sách cột thiếu.
- Message: thông báo schema không đạt.

Đây là lỗi cấp tệp, không nên tự thêm cột AmountText = 0. Nếu trường là tùy chọn, chủ sở hữu schema phải quy định rõ MissingField.UseNull hoặc giá trị mặc định được phê duyệt; không tự coi cột tiền bắt buộc là tùy chọn.

## 14. Thiết kế bảng lỗi để người khác xử lý được

Một bảng lỗi hữu ích cần có đủ thông tin:

| Trường | Mục đích |
|---|---|
| SourceFile | Tên file gốc |
| SourcePath | Đường dẫn phân biệt file trùng tên |
| SourceRow | Vị trí bản ghi trong file |
| OrderID | Khóa nghiệp vụ để tìm giao dịch |
| ErrorFields | Danh sách trường lỗi |
| ErrorMessage | Thông báo kỹ thuật để chẩn đoán |
| OrderDate / AmountText | Giá trị gốc cần sửa |
| Refresh timestamp | Lần truy vấn phát hiện lỗi |
| ResolutionStatus | OPEN, FIXED, ACCEPTED_EXCEPTION |
| ResolutionOwner | Người chịu trách nhiệm xử lý |

Power Query có thể tạo các cột truy vết và lỗi trong lúc refresh. Trạng thái xử lý thủ công nên được lưu trong một bảng quản lý riêng có khóa ổn định, rồi merge vào bảng lỗi; không nhập tay trực tiếp vào kết quả query vì lần refresh tiếp theo sẽ ghi lại kết quả truy vấn.

### 14.1. Không dùng số dòng làm khóa duy nhất dài hạn

SourceRow chỉ ổn định trong cùng phiên bản file và cùng quy tắc parse. Nếu nguồn được sắp xếp lại hoặc thêm một dòng phía trên, số dòng của giao dịch có thể đổi.

Ưu tiên dùng OrderID hoặc event ID làm khóa nghiệp vụ. Dùng SourcePath + SourceRow làm dấu vết của **một snapshot nguồn cụ thể**. Nếu file có thể bị thay thế, hãy lưu thêm tên phiên bản, thời gian modified, batch ID hoặc checksum theo quy trình dữ liệu.

## 15. Hiệu năng và vận hành

- Lọc đúng extension và loại file tạm trước khi đọc nội dung.
- Chỉ chọn các cột metadata cần dùng từ Folder.Files.
- Không buffer toàn bộ dữ liệu lớn nếu không cần cô lập lỗi cấp tệp.
- Thêm index một lần cho từng file, trước khi gộp.
- Giữ raw columns đến khi đối soát xong; chỉ loại bỏ khi có quy trình lưu dấu vết khác.
- Không tạo nhiều query đọc lại cùng một thư mục mà không hiểu chi phí refresh; Power Query có thể đánh giá lại nguồn cho các query tham chiếu.
- Với hàng triệu dòng, cân nhắc đưa log lỗi và dữ liệu vào data warehouse/lakehouse thay vì tải mọi bảng vào workbook.
- Bảo vệ SourcePath nếu đường dẫn chứa tên khách hàng, thư mục nhạy cảm hoặc thông tin nội bộ; chỉ hiển thị cho nhóm được phép.

Table.Buffer có thể giúp cô lập việc đánh giá một bảng và buộc các ô scalar được đọc trong bộ nhớ, nhưng không phải mẹo tăng tốc mặc định. Nó có thể làm query chậm hơn và tăng memory pressure; chỉ buffer khi có lý do rõ ràng và kích thước dữ liệu phù hợp.

## 16. Các lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| SourceRow bắt đầu từ 0 | Dùng giá trị mặc định của Table.AddIndexColumn | Chọn initialValue phù hợp, ví dụ 2 khi header ở dòng 1 |
| Mọi file đều có SourceRow giống nhau | Index được tạo riêng trong từng file | Đây là đúng; kết hợp SourcePath + SourceRow |
| Không tìm được dòng nguồn sau khi lọc | Index được tạo sau bước lọc/sort | Chuyển bước AddIndexColumn lên trước các thao tác đổi thứ tự |
| Hai file trùng tên | Chỉ giữ SourceFile | Giữ cả SourceFolder và SourcePath |
| File lỗi nhưng không có SourceRow | Lỗi xảy ra trước khi parse thành bảng | Dùng bảng FileErrors với SourceFile, SourcePath và FileError |
| Lỗi parse không xuất hiện trong bảng lỗi | Lỗi chưa được bắt ở đúng biểu thức hoặc đánh giá lười | Đặt try gần phép chuyển đổi; khi cần cô lập file, cân nhắc Table.Buffer có kiểm soát |
| Bảng lỗi không chứa lỗi đã bắt bằng try | Đang dùng Table.SelectRowsWithErrors | Lọc bằng cột HasError do truy vấn tạo |
| Ngày tháng bị đảo | Format/Culture không khớp | Dùng Date.FromText với Format và Culture rõ ràng |
| AmountText thành null sau chuyển kiểu | Dùng try otherwise null nhưng không lưu lỗi | Giữ ErrorFields, ErrorMessage và giá trị gốc |
| Tổng KPI vẫn được phát hành khi có dòng lỗi | Chưa có cổng chất lượng | Kiểm tra FileErrors và RowErrors trước khi đặt trạng thái READY |
| Index lệch số dòng Excel | Bảng có title rows, blank rows hoặc Excel Table không ở hàng đầu | Xác định hàng header và vị trí bản ghi đầu tiên |

## 17. Tiêu chí chấp nhận có thể kiểm thử

Dùng hai file CSV ở mục 3 và các truy vấn ở mục 6–9:

| Mã | Tình huống | Kết quả chấp nhận |
|---|---|---|
| **AC-01** | Đọc Sales_April.csv và Sales_May.csv | Nhận diện đúng hai file CSV |
| **AC-02** | Thêm SourceFile trước khi gộp | Mọi dòng giữ đúng tên file nguồn |
| **AC-03** | Tạo SourcePath | Phân biệt được file trùng tên ở các thư mục khác nhau |
| **AC-04** | Header ở dòng 1, thêm SourceRow từ 2 | Bản ghi dữ liệu đầu tiên có index 2 |
| **AC-05** | O-102 ở bản ghi thứ hai của Sales_April.csv | SourceRow = 3 |
| **AC-06** | O-202 ở bản ghi thứ hai của Sales_May.csv | SourceRow = 3 |
| **AC-07** | Parse AmountText = abc | HasError = true, ErrorFields chứa AmountText |
| **AC-08** | Parse OrderDate = 31/02/2026 | HasError = true, ErrorFields chứa OrderDate |
| **AC-09** | Tách Orders_RowErrors | Có đúng 2 dòng lỗi, kèm SourceFile và SourceRow |
| **AC-10** | Tách Orders_Valid | Có đúng 4 dòng không lỗi |
| **AC-11** | Đếm số dòng sau gộp | 6 dòng |
| **AC-12** | Tính subtotal COMPLETED từ dòng sạch | 3 đơn, 2.350.000 VND |
| **AC-13** | Kiểm tra trạng thái phát hành | BLOCKED khi còn 2 dòng lỗi |
| **AC-14** | File thiếu AmountText | File xuất hiện trong Orders_FileErrors, không âm thầm tạo AmountText = 0 |
| **AC-15** | File CSV không đọc được | Có FileError và tên/đường dẫn nguồn; không bịa SourceRow |
| **AC-16** | CSV có trường text chứa newline trong quote | SourceRow được hiểu là chỉ số bản ghi logic, không tuyên bố là số dòng vật lý |
| **AC-17** | Sort hoặc filter sau khi thêm index | SourceRow vẫn giữ giá trị nguồn ban đầu |
| **AC-18** | Refresh lại cùng snapshot | SourcePath, SourceRow và các lỗi tương ứng vẫn truy vết được |

Với mỗi AC, lưu tên file, snapshot/phiên bản nguồn, SourceRow, giá trị gốc, kết quả parse, ErrorFields và PASS/FAIL. Các AC-07, AC-08, AC-14, AC-15 là kiểm thử lỗi; PASS nghĩa là lỗi được giữ và truy vết, không phải ép dữ liệu lỗi thành số 0.

## 18. Bài tập độc lập: truy vết lỗi trong file dịch vụ

**Bộ dữ liệu riêng**, không cộng với Sales_April.csv và Sales_May.csv. Nhóm BI nhận hai file:

**Service_June.csv**

~~~csv
TicketID,TicketDate,FeeText,Status
T-301,01/06/2026,600000,COMPLETED
T-302,02/06/2026,wrong,COMPLETED
~~~

**Service_July.csv**

~~~csv
TicketID,TicketDate,FeeText,Status
T-401,03/07/2026,300000,COMPLETED
T-402,31/06/2026,200000,PENDING
T-403,04/07/2026,100000,PENDING
~~~

**Yêu cầu:**

1. Giữ tên file, đường dẫn và SourceRow cho từng phiếu.
2. Thêm index ngay sau khi promote header, bắt đầu từ 2.
3. Dùng try để chuyển TicketDate thành date và FeeText thành number.
4. Tạo ErrorFields và ErrorMessage cho từng dòng.
5. Tách bảng lỗi và bảng sạch.
6. Tính subtotal FeeText của phiếu COMPLETED sạch.
7. Quyết định trạng thái phát hành khi vẫn còn lỗi.

### 18.1. Gợi ý tự đối chiếu

| SourceFile | SourceRow | TicketID | Trường lỗi |
|---|---:|---|---|
| Service_June.csv | 3 | T-302 | FeeText |
| Service_July.csv | 3 | T-402 | TicketDate |

Kết quả:

- Tổng bản ghi: **5**.
- Dòng lỗi: **2**.
- Dòng sạch: **3**.
- Phiếu COMPLETED sạch: **2**.
- Tổng phí COMPLETED sạch: **900.000 VND**.
- Trạng thái phát hành: **BLOCKED** cho đến khi xử lý lỗi hoặc có phê duyệt ngoại lệ.

T-302 là COMPLETED nhưng FeeText không chuyển thành số; T-402 có ngày không hợp lệ. Không được đưa hai dòng đó vào subtotal sạch.

## 19. Checklist trước khi phát hành bảng giao dịch đã làm sạch

- [ ] SourceFile được thêm trước khi gộp nhiều file?
- [ ] SourcePath được giữ để phân biệt file trùng tên?
- [ ] SourceRow được thêm ngay sau khi xác định header và trước filter/sort?
- [ ] InitialValue phản ánh đúng vị trí bản ghi đầu tiên trong nguồn?
- [ ] Raw values được giữ để so sánh với giá trị đã chuẩn hóa?
- [ ] Lỗi ngày, số tiền và trường bắt buộc được bắt gần nơi phát sinh?
- [ ] Có bảng lỗi cấp dòng và bảng lỗi cấp tệp riêng?
- [ ] Bảng lỗi có khóa giao dịch, tên file, đường dẫn và chỉ số nguồn?
- [ ] Các dòng lỗi không bị xóa trước khi xuất bảng kiểm tra?
- [ ] Không dùng try otherwise 0 để che lỗi tiền?
- [ ] Phân biệt chỉ số bản ghi CSV với số dòng vật lý khi có quoted newlines?
- [ ] Đã kiểm tra schema, số file, số dòng, khóa và tổng trước/sau?
- [ ] Có cổng BLOCKED/READY dựa trên cả file-level errors và row-level errors?
- [ ] Có quy trình người phụ trách sửa nguồn và refresh lại?
- [ ] Có lưu snapshot/phiên bản nguồn để SourceRow còn ý nghĩa khi truy vết?

**Ghi nhớ:** Hãy thêm **SourceFile, SourcePath và SourceRow ngay trong từng file trước khi gộp**. Giữ giá trị gốc, bắt lỗi gần nơi chuyển đổi bằng try và tạo bảng lỗi riêng. SourceRow là vị trí bản ghi trong snapshot đã parse; nó không phải khóa giao dịch và cũng không luôn là số dòng vật lý. Khi còn lỗi chưa xử lý, giữ trạng thái BLOCKED để subtotal sạch không bị hiểu nhầm thành KPI cuối cùng.

**Tài liệu tham khảo chính thức:**

- [Folder.Files — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/folder-files)
- [Csv.Document — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/csv-document)
- [Excel.Workbook — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/excel-workbook)
- [Table.PromoteHeaders — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/table-promoteheaders)
- [Table.AddIndexColumn — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/table-addindexcolumn)
- [Table.Combine — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/table-combine)
- [Table.AddColumn — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/table-addcolumn)
- [Table.SelectRowsWithErrors — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/table-selectrowswitherrors)
- [Error handling in the M language — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/m-spec-error-handling)
- [Date.FromText — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/date-fromtext)
- [Number.FromText — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/number-fromtext)
- [Record.FieldOrDefault — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/record-fieldordefault)
- [Table.Buffer — Microsoft Learn](https://learn.microsoft.com/en-us/powerquery-m/table-buffer)
