# Đóng gói quy tắc làm sạch một tệp thành hàm có đầu vào và đầu ra rõ ràng

Một nhóm BI nhận mỗi ngày nhiều tệp Excel từ các chi nhánh. Các tệp có cùng ý nghĩa dữ liệu nhưng đôi khi khác kiểu ngày, số tiền có dấu phân cách theo locale, tên tệp và một vài dòng thiếu mã đơn. Nếu sao chép các bước làm sạch cho từng tệp, mỗi lần thay đổi quy tắc phải sửa nhiều query; rất dễ để chi nhánh này được chuẩn hóa khác chi nhánh khác.

Trong chương **Ngôn ngữ M trong Power Query** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn đóng gói quy tắc làm sạch một tệp thành **hàm M có hợp đồng đầu vào và đầu ra rõ ràng**. Hàm nhận nội dung tệp dạng binary, tên tệp và tên bảng cần đọc; kiểm tra cấu trúc; chuẩn hóa kiểu dữ liệu; giữ cột nguồn để truy vết; gắn cờ dữ liệu lỗi; và trả về một bảng có schema ổn định. Sau đó có thể gọi hàm cho từng tệp trong một thư mục, kết hợp các kết quả hợp lệ và theo dõi riêng tệp lỗi.

> **Nguyên tắc:** Một hàm dùng lại được cần xác định rõ nó nhận gì, yêu cầu nguồn có cấu trúc nào, trả ra những cột nào và xử lý lỗi ra sao. Hàm không nên âm thầm bỏ dòng sai hoặc biến dữ liệu không đọc được thành số 0.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích hàm M và cách gọi hàm bằng đối số.
2. Thiết kế chữ ký hàm có kiểu đầu vào, tham số tùy chọn và kiểu đầu ra.
3. Đọc một Excel Table từ binary bằng Excel.Workbook.
4. Kiểm tra tên bảng và các cột bắt buộc trước khi biến đổi.
5. Chuẩn hóa text, ngày và số theo locale được xác định.
6. Giữ giá trị nguồn, thêm cột sạch và cờ chất lượng để truy vết.
7. Trả lỗi có cấu trúc khi tệp hoặc schema không hợp lệ.
8. Gọi hàm trên từng tệp bằng Folder.Files, dùng try để tách tệp thành công và tệp lỗi.
9. Kiểm tra số dòng, schema, kết quả và khả năng tái sử dụng của hàm.

## 2. Hàm M và hợp đồng đầu vào/đầu ra

Trong Power Query M, hàm là một giá trị có thể được gọi bằng các đối số. Cú pháp khái quát:

~~~powerquery
(Input as type, optional Option as type) as outputType =>
    expression
~~~

Trong đó:

- Phần trước dấu => khai báo tham số và kiểu dữ liệu.
- Từ khóa optional cho phép người gọi bỏ qua tham số.
- as outputType mô tả kiểu kết quả.
- Phần sau dấu => là biểu thức trả về giá trị.

Ví dụ hàm cộng hai số:

~~~powerquery
(A as number, B as number) as number =>
    A + B
~~~

Gọi hàm:

~~~powerquery
AddNumbers(10, 20)
~~~

Kết quả là 30 nếu query hàm được đặt tên AddNumbers.

### 2.1. Hợp đồng của hàm làm sạch tệp

Trong bài học, hàm có tên **fnCleanSalesFile**:

| Thành phần | Quy định |
|---|---|
| **FileContent** | Binary của một tệp Excel, thường lấy từ cột Content của Folder.Files hoặc File.Contents. |
| **FileName** | Tên tệp dạng text để ghi nguồn và đưa vào thông tin lỗi. |
| **TableName** | Tham số text tùy chọn, mặc định là tblSales. |
| **Đầu ra** | Một table có schema chuẩn hóa, cột nguồn, cột sạch và trạng thái chất lượng. |
| **Điều kiện nguồn** | Tệp phải đọc được và có đúng một Excel Table mang tên được chỉ định. |
| **Cột bắt buộc** | OrderID, OrderDate, Channel, Quantity, NetSalesVND, Status. |
| **Quy tắc locale** | Text ngày và số được diễn giải theo vi-VN. |
| **Xử lý lỗi** | Tệp không đọc được hoặc thiếu bảng/cột bắt buộc trả Error.Record; giá trị lỗi ở từng dòng được đánh dấu để rà soát. |

Thiết kế hợp đồng trước khi viết code giúp người gọi biết chính xác dữ liệu cần chuẩn bị và kết quả có thể dùng ở bước sau.

### 2.2. Đầu vào là binary, không phải đường dẫn tệp

Hàm nhận **FileContent as binary** để có thể dùng cho nhiều nguồn:

- File.Contents("C:\BI\Incoming\sales.xlsx")
- Cột [Content] của Folder.Files("C:\BI\Incoming")
- Binary do một query khác trả về.

Nhờ vậy, quy tắc làm sạch không bị gắn cứng với một đường dẫn trên máy. FileName được truyền riêng để ghi nguồn và chẩn đoán lỗi.

### 2.3. Đầu ra là table có schema ổn định

Hàm trả các nhóm cột:

| Nhóm | Cột đầu ra | Ý nghĩa |
|---|---|---|
| **Nguồn** | SourceFile | Tên tệp đã xử lý. |
| **Giá trị sạch** | OrderID, OrderDate, Channel, Quantity, NetSalesVND, Status | Trường đã chuẩn hóa kiểu và nội dung. |
| **Cờ chất lượng** | OrderIDIssue, OrderDateIssue, ChannelIssue, QuantityIssue, NetSalesIssue, StatusIssue, DataQualityStatus | Phân biệt OK, MISSING, INVALID và REVIEW. |
| **Giá trị gốc** | OrderID_Raw, OrderDate_Raw, Channel_Raw, Quantity_Raw, NetSalesVND_Raw, Status_Raw | Giữ dữ liệu nguồn để điều tra. |

Đầu ra có cùng tên và thứ tự cột cho mọi tệp hợp lệ. Đây là điều kiện quan trọng để Table.Combine ghép các kết quả.

Các cột sạch có kiểu được khai báo trong hàm. Các cột _Raw được giữ theo kiểu nguồn để bảo toàn bằng chứng; khi ghép nhiều tệp, chúng có thể được Power Query biểu diễn ở kiểu any nếu nguồn không đồng nhất. Không dùng cột _Raw để tính KPI.

## 3. Chuẩn bị cấu trúc tệp nguồn

Giả sử mỗi tệp Excel có một Excel Table tên **tblSales** với các cột:

| Cột | Kiểu mong muốn | Ví dụ |
|---|---|---|
| OrderID | Text | ORD-0001 |
| OrderDate | Date | 05/11/2026 |
| Channel | Text | WEB |
| Quantity | Number | 2 |
| NetSalesVND | Number | 450.000 |
| Status | Text | COMPLETED |

Tệp cần có đúng một Excel Table tên tblSales. Các cột khác có thể tồn tại nhưng hàm chỉ chọn các cột bắt buộc trên. Nếu một cột bắt buộc không có, hàm sẽ báo lỗi schema thay vì tự tạo cột rỗng rồi tiếp tục.

### 3.1. Dữ liệu ví dụ

| OrderID | OrderDate nguồn | Channel | Quantity nguồn | NetSalesVND nguồn | Status nguồn |
|---|---|---|---|---|---|
| ORD-0001 | 01/11/2026 (giá trị Date của Excel) | web | 2 | 300000 | completed |
| ORD-0002 | 05/11/2026 (text) | POS | "3" (text) | "450.000" (text) | " completed " |
| ORD-0003 | 31/13/2026 (text) | APP | "hai" (text) | "Chưa chốt" (text) | pending |
| (trống) | (trống) | WEB | 1 | 120000 | COMPLETED |

Hàm cần:

- Chuẩn hóa channel và status thành chữ hoa, bỏ khoảng trắng đầu/cuối.
- Chuyển ngày và số dạng text theo locale vi-VN.
- Không biến "hai" hoặc "Chưa chốt" thành 0.
- Đánh dấu ngày/số không chuyển được là INVALID.
- Đánh dấu khóa OrderID thiếu là INVALID_KEY.
- Giữ giá trị gốc để người phụ trách dữ liệu truy lại.

**Lưu ý về mã có số 0 ở đầu:** OrderID phải được lưu dạng text ngay từ nguồn. Nếu Excel đã lưu mã 000123 thành số 123, các số 0 đầu đã mất; Text.From không thể khôi phục chúng nếu không có quy tắc độ dài mã được xác nhận.

### 3.2. Vì sao dùng Excel Table thay vì chọn Sheet đầu tiên?

Một workbook có thể chứa nhiều sheet, bảng tổng hợp hoặc ghi chú. Đọc một đối tượng theo tên bảng giúp hàm không phụ thuộc thứ tự sheet hoặc tên tab thay đổi. Excel Table còn cung cấp tên cột ổn định và phạm vi dữ liệu rõ ràng.

Nếu nguồn chỉ có worksheet, cần quy định riêng tên sheet, hàng header và vùng dữ liệu; không nên trộn logic đó vào hàm dành cho Excel Table mà không thay đổi hợp đồng.

## 4. Tạo hàm trong Power Query Editor

Trong Excel:

1. Chọn **Data → Get Data → From Other Sources → Blank Query** (tên menu có thể khác theo phiên bản).
2. Mở **Home → Advanced Editor**.
3. Dán biểu thức hàm ở mục 5.
4. Đặt tên query là **fnCleanSalesFile**.
5. Xác nhận query hiển thị biểu tượng Function (fx) trong danh sách Queries.
6. Không bật Load cho query hàm; đây là logic được query khác gọi.

Hàm có thể được gọi từ query khác hoặc dùng thao tác **Invoke Custom Function** trên một bảng có cột binary.

## 5. M code hoàn chỉnh cho fnCleanSalesFile

Đoạn code dưới đây:

- Nhận binary, tên tệp và tên Excel Table tùy chọn.
- Mặc định tìm bảng tblSales.
- Báo lỗi nếu tệp không đọc được, bảng không tồn tại hoặc thiếu cột bắt buộc.
- Giữ cột nguồn với hậu tố _Raw.
- Tạo cột sạch với kiểu dữ liệu rõ ràng.
- Gắn cờ từng trường và trạng thái chất lượng tổng thể.

~~~powerquery
(FileContent as binary, FileName as text, optional TableName as nullable text) as table =>
let
    EffectiveFileName =
        if Text.Trim(FileName) = "" then
            error Error.Record(
                "Input.FileName",
                "Tên tệp không được để trống.",
                [FileName = FileName]
            )
        else
            Text.Trim(FileName),

    EffectiveTableName =
        if TableName = null then
            "tblSales"
        else if Text.Trim(TableName) = "" then
            "tblSales"
        else
            Text.Trim(TableName),

    RequiredColumns = {
        "OrderID",
        "OrderDate",
        "Channel",
        "Quantity",
        "NetSalesVND",
        "Status"
    },

    WorkbookAttempt = try Excel.Workbook(
        FileContent,
        null,
        true
    ),

    Workbook =
        if WorkbookAttempt[HasError] then
            error Error.Record(
                "Input.Workbook",
                "Không đọc được workbook.",
                [
                    FileName = EffectiveFileName,
                    Cause = WorkbookAttempt[Error]
                ]
            )
        else
            WorkbookAttempt[Value],

    MatchingTables = Table.SelectRows(
        Workbook,
        each [Kind] = "Table" and [Item] = EffectiveTableName
    ),

    SourceTable =
        if Table.RowCount(MatchingTables) <> 1 then
            error Error.Record(
                "Input.Table",
                "Không tìm thấy đúng một Excel Table theo tên yêu cầu.",
                [
                    FileName = EffectiveFileName,
                    TableName = EffectiveTableName,
                    MatchCount = Table.RowCount(MatchingTables)
                ]
            )
        else
            MatchingTables{0}[Data],

    MissingColumns = List.Difference(
        RequiredColumns,
        Table.ColumnNames(SourceTable)
    ),

    CheckedSource =
        if List.Count(MissingColumns) > 0 then
            error Error.Record(
                "Schema.MissingColumns",
                "Tệp thiếu cột bắt buộc.",
                [
                    FileName = EffectiveFileName,
                    MissingColumns = MissingColumns
                ]
            )
        else
            Table.SelectColumns(SourceTable, RequiredColumns),

    RawColumns = Table.RenameColumns(
        CheckedSource,
        {
            {"OrderID", "OrderID_Raw"},
            {"OrderDate", "OrderDate_Raw"},
            {"Channel", "Channel_Raw"},
            {"Quantity", "Quantity_Raw"},
            {"NetSalesVND", "NetSalesVND_Raw"},
            {"Status", "Status_Raw"}
        }
    ),

    IsBlank = (InputValue as any) as logical =>
        let
            Attempt = try Text.Trim(
                Text.From(InputValue, "vi-VN")
            )
        in
            if Attempt[HasError] then
                false
            else
                Attempt[Value] = null or Attempt[Value] = "",

    NormalizeText = (InputValue as any) as nullable text =>
        let
            Attempt = try Text.Trim(
                Text.From(InputValue, "vi-VN")
            )
        in
            if Attempt[HasError] then
                null
            else if Attempt[Value] = null or Attempt[Value] = "" then
                null
            else
                Attempt[Value],

    NormalizeStatus = (InputValue as any) as nullable text =>
        let
            CleanValue = NormalizeText(InputValue)
        in
            if CleanValue = null then
                null
            else
                Text.Upper(CleanValue),

    ParseDate = (InputValue as any) as nullable date =>
        if IsBlank(InputValue) then
            null
        else
            let
                Attempt = try Date.From(InputValue, "vi-VN")
            in
                if Attempt[HasError] then
                    null
                else
                    Attempt[Value],

    ParseNumber = (InputValue as any) as nullable number =>
        if IsBlank(InputValue) then
            null
        else
            let
                Attempt = try Number.From(InputValue, "vi-VN")
            in
                if Attempt[HasError] then
                    null
                else
                    Attempt[Value],

    AddOrderID = Table.AddColumn(
        RawColumns,
        "OrderID",
        each NormalizeText([OrderID_Raw]),
        type nullable text
    ),

    AddOrderDate = Table.AddColumn(
        AddOrderID,
        "OrderDate",
        each ParseDate([OrderDate_Raw]),
        type nullable date
    ),

    AddChannel = Table.AddColumn(
        AddOrderDate,
        "Channel",
        each
            let
                CleanValue = NormalizeText([Channel_Raw])
            in
                if CleanValue = null then
                    null
                else
                    Text.Upper(CleanValue),
        type nullable text
    ),

    AddQuantity = Table.AddColumn(
        AddChannel,
        "Quantity",
        each ParseNumber([Quantity_Raw]),
        type nullable number
    ),

    AddNetSales = Table.AddColumn(
        AddQuantity,
        "NetSalesVND",
        each ParseNumber([NetSalesVND_Raw]),
        type nullable number
    ),

    AddStatus = Table.AddColumn(
        AddNetSales,
        "Status",
        each NormalizeStatus([Status_Raw]),
        type nullable text
    ),

    AddSourceFile = Table.AddColumn(
        AddStatus,
        "SourceFile",
        each EffectiveFileName,
        type text
    ),

    AddOrderIDIssue = Table.AddColumn(
        AddSourceFile,
        "OrderIDIssue",
        each
            if IsBlank([OrderID_Raw]) then
                "MISSING"
            else if [OrderID] = null then
                "INVALID"
            else
                "OK",
        type text
    ),

    AddOrderDateIssue = Table.AddColumn(
        AddOrderIDIssue,
        "OrderDateIssue",
        each
            if IsBlank([OrderDate_Raw]) then
                "MISSING"
            else if [OrderDate] = null then
                "INVALID"
            else
                "OK",
        type text
    ),

    AddChannelIssue = Table.AddColumn(
        AddOrderDateIssue,
        "ChannelIssue",
        each
            if IsBlank([Channel_Raw]) then
                "MISSING"
            else if [Channel] = null then
                "INVALID"
            else
                "OK",
        type text
    ),

    AddQuantityIssue = Table.AddColumn(
        AddChannelIssue,
        "QuantityIssue",
        each
            if IsBlank([Quantity_Raw]) then
                "MISSING"
            else if [Quantity] = null then
                "INVALID"
            else
                "OK",
        type text
    ),

    AddNetSalesIssue = Table.AddColumn(
        AddQuantityIssue,
        "NetSalesIssue",
        each
            if IsBlank([NetSalesVND_Raw]) then
                "MISSING"
            else if [NetSalesVND] = null then
                "INVALID"
            else
                "OK",
        type text
    ),

    AddStatusIssue = Table.AddColumn(
        AddNetSalesIssue,
        "StatusIssue",
        each
            if IsBlank([Status_Raw]) then
                "MISSING"
            else if [Status] = null then
                "INVALID"
            else
                "OK",
        type text
    ),

    AddDataQualityStatus = Table.AddColumn(
        AddStatusIssue,
        "DataQualityStatus",
        each
            if [OrderIDIssue] <> "OK" then
                "INVALID_KEY"
            else if List.Contains(
                {
                    [OrderDateIssue],
                    [ChannelIssue],
                    [QuantityIssue],
                    [NetSalesIssue],
                    [StatusIssue]
                },
                "INVALID"
            ) or List.Contains(
                {
                    [OrderDateIssue],
                    [ChannelIssue],
                    [QuantityIssue],
                    [NetSalesIssue],
                    [StatusIssue]
                },
                "MISSING"
            ) then
                "REVIEW"
            else
                "OK",
        type text
    ),

    Output = Table.ReorderColumns(
        AddDataQualityStatus,
        {
            "SourceFile",
            "OrderID",
            "OrderDate",
            "Channel",
            "Quantity",
            "NetSalesVND",
            "Status",
            "DataQualityStatus",
            "OrderIDIssue",
            "OrderDateIssue",
            "ChannelIssue",
            "QuantityIssue",
            "NetSalesIssue",
            "StatusIssue",
            "OrderID_Raw",
            "OrderDate_Raw",
            "Channel_Raw",
            "Quantity_Raw",
            "NetSalesVND_Raw",
            "Status_Raw"
        }
    )
in
    Output
~~~

Đây là một hàm trả về table. Tạo query mới và đặt tên **fnCleanSalesFile**. Các tên trường và tên bảng trong code phải khớp với Excel Table nguồn.

### 5.1. Vì sao giữ cả cột Raw và cột sạch?

Ví dụ Quantity_Raw có giá trị text "hai", trong khi Quantity trả null và QuantityIssue = INVALID. Nếu chỉ ghi đè cột nguồn bằng null, người kiểm tra sẽ không biết giá trị ban đầu là gì.

Giữ hai lớp dữ liệu giúp:

- Truy nguyên giá trị đầu vào.
- Xác định dòng nào bị lỗi chuyển đổi.
- Sửa quy tắc parse khi nguồn thay đổi.
- So sánh dữ liệu trước/sau chuẩn hóa.

Trong Data Model hoặc báo cáo cuối, có thể chỉ đưa các cột sạch và SourceFile vào mô hình; giữ raw fields ở query kiểm toán hoặc vùng staging nếu không cần hiển thị rộng.

### 5.2. Vì sao lỗi schema dừng cả tệp?

Thiếu OrderID hoặc NetSalesVND có thể khiến các chỉ số không còn ý nghĩa. Hàm trả Error.Record với tên tệp và danh sách cột thiếu để người vận hành xử lý. Không tự tạo cột rỗng rồi tiếp tục, vì điều đó dễ tạo báo cáo có vẻ thành công nhưng thiếu dữ liệu trọng yếu.

Ngược lại, một giá trị ngày hoặc số sai ở một dòng không nhất thiết phải làm hỏng cả tệp. Hàm chuyển giá trị đó thành null trong cột sạch, giữ nguyên raw value và gắn cờ REVIEW để có thể cách ly dòng lỗi.

### 5.3. Giới hạn của phép chuyển đổi theo locale

Date.From và Number.From nhận culture để diễn giải chuỗi. Với locale vi-VN, ví dụ chuỗi ngày DD/MM/YYYY và số có dấu chấm phân tách hàng nghìn có thể được diễn giải theo quy ước Việt Nam.

Không dùng một culture cho mọi nguồn nếu các chi nhánh gửi định dạng khác nhau. Nếu nguồn gửi MM/DD/YYYY hoặc số theo quy ước khác, hãy tạo hàm/parameter culture riêng hoặc chuẩn hóa ở lớp nhập. Một chuỗi mơ hồ như 03/04/2026 không thể tự xác định ý nghĩa nếu không biết hợp đồng định dạng.

## 6. Gọi hàm trực tiếp với một tệp

Để thử một tệp cụ thể:

~~~powerquery
let
    FileBinary = File.Contents(
        "C:\BI\Incoming\sales_november.xlsx"
    ),
    Cleaned = fnCleanSalesFile(
        FileBinary,
        "sales_november.xlsx"
    )
in
    Cleaned
~~~

Nếu Excel Table trong tệp có tên SalesData thay vì tblSales:

~~~powerquery
fnCleanSalesFile(
    File.Contents("C:\BI\Incoming\sales_november.xlsx"),
    "sales_november.xlsx",
    "SalesData"
)
~~~

Tham số thứ ba là tùy chọn. Khi bỏ qua hoặc truyền null/chuỗi rỗng, hàm dùng tblSales.

### 6.1. Kết quả minh họa

Với bốn dòng mẫu ở mục 3, kết quả chính:

| SourceFile | OrderID | OrderDate | Channel | Quantity | NetSalesVND | Status | DataQualityStatus |
|---|---|---|---|---:|---:|---|---|
| sales_november.xlsx | ORD-0001 | 01/11/2026 | WEB | 2 | 300.000 | COMPLETED | OK |
| sales_november.xlsx | ORD-0002 | 05/11/2026 | POS | 3 | 450.000 | COMPLETED | OK |
| sales_november.xlsx | ORD-0003 | null | APP | null | null | PENDING | REVIEW |
| sales_november.xlsx | null | null | WEB | 1 | 120.000 | COMPLETED | INVALID_KEY |

Chi tiết cờ:

| OrderID | OrderDateIssue | QuantityIssue | NetSalesIssue | OrderIDIssue |
|---|---|---|---|---|
| ORD-0001 | OK | OK | OK | OK |
| ORD-0002 | OK | OK | OK | OK |
| ORD-0003 | INVALID | INVALID | INVALID | OK |
| null | MISSING | OK | OK | MISSING |

Hàm không tự loại ORD-0003 hoặc dòng thiếu khóa. Nó trả trạng thái để query gọi hàm quyết định có cách ly hay đưa vào báo cáo. Đây là lựa chọn có chủ đích: quy tắc làm sạch không nên âm thầm xóa dữ liệu mà không để lại dấu vết.

## 7. Gọi hàm cho tất cả tệp trong thư mục

Khi có nhiều tệp cùng cấu trúc, có thể dùng Folder.Files để lấy danh sách tệp và gọi hàm cho từng dòng.

### 7.1. Tạo query FolderTransformStaging

~~~powerquery
let
    Source = Folder.Files("C:\BI\Incoming"),

    ExcelFiles = Table.SelectRows(
        Source,
        each
            List.Contains(
                {".xlsx", ".xlsm"},
                Text.Lower([Extension])
            )
            and not Text.StartsWith([Name], "~$")
    ),

    AddedTransformResult = Table.AddColumn(
        ExcelFiles,
        "TransformResult",
        each try Table.Buffer(
            fnCleanSalesFile([Content], [Folder Path] & [Name])
        ),
        type record
    ),

    AddedTransformStatus = Table.AddColumn(
        AddedTransformResult,
        "TransformStatus",
        each
            if [TransformResult][HasError] then
                "ERROR"
            else
                "OK",
        type text
    ),

    Output = Table.SelectColumns(
        AddedTransformStatus,
        {
            "Name",
            "Folder Path",
            "Date modified",
            "TransformResult",
            "TransformStatus"
        }
    )
in
    Output
~~~

Đặt tên query là **FolderTransformStaging** và không load cột Content binary vào bảng báo cáo. Query này giữ record trả về từ try để các query sau có thể tách thành công và thất bại. Hàm nhận đường dẫn đầy đủ ghép từ Folder Path và Name để SourceFile phân biệt được hai tệp trùng tên ở các thư mục con. Table.Buffer trong ví dụ buộc bảng kết quả của từng tệp được đánh giá trước khi ghi nhận HasError; nhờ vậy lỗi phát sinh khi đọc hoặc đánh giá dữ liệu có cơ hội được bắt ở đúng tệp. Buffer cũng giữ dữ liệu trong bộ nhớ, nên chỉ dùng khi kích thước từng tệp phù hợp; với tệp lớn cần cân nhắc bộ nhớ và chiến lược xử lý lỗi khác.

Folder.Files tìm tệp trong thư mục và các thư mục con. Nếu chỉ muốn lấy tệp ở đúng một thư mục, không quét thư mục con, cân nhắc Folder.Contents và điều chỉnh logic tương ứng.

### 7.2. Tạo query qSalesCombined

Query này chỉ ghép kết quả của những tệp được xử lý thành công:

~~~powerquery
let
    SuccessfulFiles = Table.SelectRows(
        FolderTransformStaging,
        each [TransformStatus] = "OK"
    ),

    SuccessfulTables = List.Transform(
        SuccessfulFiles[TransformResult],
        each [Value]
    ),

    Combined =
        if List.Count(SuccessfulTables) = 0 then
            error Error.Record(
                "Folder.NoValidFiles",
                "Không có tệp hợp lệ để kết hợp.",
                [
                    FileCount = Table.RowCount(FolderTransformStaging)
                ]
            )
        else
            Table.Combine(SuccessfulTables)
in
    Combined
~~~

Đặt tên qSalesCombined. Vì mọi lần gọi fnCleanSalesFile trả cùng schema, Table.Combine có thể ghép các bảng theo tên cột. Nếu một tệp thiếu bảng hoặc cột bắt buộc, nó nằm ở danh sách lỗi thay vì âm thầm làm biến đổi schema chung.

### 7.3. Tạo query qFileErrors

Query này hiển thị tệp không xử lý được và thông báo lỗi:

~~~powerquery
let
    FailedFiles = Table.SelectRows(
        FolderTransformStaging,
        each [TransformStatus] = "ERROR"
    ),

    AddedErrorMessage = Table.AddColumn(
        FailedFiles,
        "ErrorMessage",
        each [TransformResult][Error][Message],
        type text
    ),

    Output = Table.SelectColumns(
        AddedErrorMessage,
        {
            "Name",
            "Folder Path",
            "Date modified",
            "ErrorMessage"
        }
    )
in
    Output
~~~

Đặt tên qFileErrors. Đây là bảng kiểm soát vận hành: người phụ trách biết tệp nào lỗi và cần kiểm tra tên bảng, schema, quyền truy cập hay nội dung tệp.

### 7.4. Không bỏ qua tệp lỗi mà không ghi nhận

try giúp một lỗi xử lý tệp không nhất thiết làm mất khả năng liệt kê các tệp khác. Tuy nhiên:

- qSalesCombined chỉ gồm các tệp thành công.
- qFileErrors phải được kiểm tra sau mỗi lần refresh.
- Nếu có tệp lỗi, tổng hợp không được công bố như thể đã nhận đủ mọi chi nhánh.
- Cần có số tệp kỳ vọng và số tệp thành công để phát hiện thiếu nguồn.

Nếu qFileErrors có dòng, trạng thái refresh nghiệp vụ nên là REVIEW cho đến khi tệp được xử lý hoặc được chủ sở hữu dữ liệu xác nhận loại trừ.

## 8. Gắn cờ chất lượng và cách ly dòng

Hàm đã trả DataQualityStatus. Query gọi hàm có thể tạo hai nhánh:

~~~powerquery
let
    Source = qSalesCombined,
    ValidRows = Table.SelectRows(
        Source,
        each [DataQualityStatus] = "OK"
    )
in
    ValidRows
~~~

Đặt tên qSalesValid.

Nhánh ngoại lệ:

~~~powerquery
let
    Source = qSalesCombined,
    ReviewRows = Table.SelectRows(
        Source,
        each [DataQualityStatus] <> "OK"
    )
in
    ReviewRows
~~~

Đặt tên qSalesReview.

Không xóa qSalesReview sau khi lọc qSalesValid. Hai query phục vụ hai mục tiêu:

- qSalesValid cấp dữ liệu cho chỉ số cần trường hợp lệ.
- qSalesReview giữ các dòng cần sửa hoặc xác nhận.

### 8.1. Không đồng nhất MISSING, INVALID và 0

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| **MISSING** | Không có giá trị đầu vào cần thiết. | OrderID trống. |
| **INVALID** | Có giá trị nhưng không chuyển đổi được theo quy tắc. | Quantity = "hai". |
| **0** | Giá trị số hợp lệ bằng không. | NetSalesVND = 0. |
| **OK** | Giá trị đã qua kiểm tra cơ bản. | Quantity = 2. |

Nếu thay mọi null bằng 0, báo cáo có thể biến tiền chưa chốt thành doanh thu bằng không hoặc biến số lượng lỗi thành 0. Chỉ tạo cột thay null bằng 0 khi có mục đích tính toán rõ, và giữ cờ chất lượng gốc.

### 8.2. DataQualityStatus không thay thế quy tắc nghiệp vụ

Trong hàm mẫu, DataQualityStatus = OK nghĩa là các trường bắt buộc có thể được chuyển đổi theo kiểu mong muốn. Nó không chứng minh:

- Status có thuộc nhóm được tính doanh thu hay không.
- NetSalesVND có dương hoặc nằm trong giới hạn nghiệp vụ không.
- OrderID có duy nhất hay không.
- Ngày đặt có nằm trong kỳ cho phép không.
- Một đơn có bị trùng ở tệp khác không.

Các quy tắc đó cần được kiểm tra ở bước nghiệp vụ tiếp theo. Tách kiểm tra kỹ thuật kiểu dữ liệu khỏi kiểm tra nghiệp vụ giúp hàm dễ dùng lại.

## 9. Thay đổi schema và quản lý phiên bản hàm

Hàm được viết theo một hợp đồng schema cụ thể. Nếu nguồn thay đổi, cần xử lý có kiểm soát.

### 9.1. Nguồn thêm một cột mới

Nếu tệp có thêm SalesRep nhưng cột này không bắt buộc, hàm hiện tại bỏ qua vì chỉ chọn RequiredColumns. Đây là hành vi ổn định: cột mới không làm query hỏng và cũng không tự động đi vào mô hình.

Nếu SalesRep trở thành trường bắt buộc, hãy:

1. Cập nhật hợp đồng đầu vào.
2. Thêm SalesRep vào RequiredColumns.
3. Xác định kiểu và quy tắc làm sạch.
4. Thêm cột đầu ra.
5. Kiểm tra các tệp cũ có trường này hay không.
6. Cập nhật version hoặc tên hàm nếu cần chạy song song hai schema.

### 9.2. Nguồn đổi tên cột

Nếu NetSalesVND đổi thành SalesAfterDiscount, hàm sẽ báo MissingColumns. Không nên thêm fallback tùy tiện cho nhiều tên cột gần giống nếu chưa có mapping được duyệt. Có thể dùng một bước mapping schema rõ ràng trước khi chọn cột bắt buộc.

### 9.3. Tham số culture

Nếu các nguồn có nhiều locale, có thể mở rộng chữ ký:

~~~powerquery
(FileContent as binary, FileName as text, Culture as text) as table =>
    ...
~~~

Sau đó truyền Culture vào Date.From và Number.From. Tuy nhiên, culture không nên là tham số người dùng tùy ý nếu không biết định dạng thực của nguồn. Hãy quản lý mapping SourceSystem → Culture hoặc cấu hình được chủ sở hữu dữ liệu xác nhận.

### 9.4. Tham số TableName

Hàm mẫu cho phép truyền TableName tùy chọn. Điều này hữu ích khi các tệp có cùng schema nhưng tên Excel Table khác nhau theo một cấu hình đã biết. Không nên tự động lấy bảng đầu tiên trong workbook: tệp có thể có nhiều bảng và chọn sai bảng sẽ tạo dữ liệu sai mà không báo lỗi.

## 10. Lỗi thường gặp khi đóng gói hàm M

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Gắn cứng File.Contents vào hàm | Không gọi được cho từng binary từ Folder.Files. | Nhận FileContent as binary làm đầu vào. |
| Không truyền tên tệp | Khó truy vết dòng về tệp nguồn. | Nhận FileName và thêm SourceFile. |
| Chọn sheet đầu tiên thay vì bảng theo tên | Có thể đọc nhầm vùng ghi chú hoặc báo cáo. | Chọn đúng Excel Table theo tên và Kind. |
| Không kiểm tra cột bắt buộc | Thiếu cột có thể tạo kết quả thiếu mà không rõ lý do. | Dùng List.Difference và Error.Record. |
| Đổi kiểu trực tiếp không dùng try | Một giá trị sai có thể làm hỏng toàn query. | Dùng hàm parse an toàn và cờ INVALID. |
| Dùng culture mặc định của máy | Cùng dữ liệu có thể được diễn giải khác nhau. | Chỉ định culture theo hợp đồng nguồn. |
| Thay dữ liệu lỗi bằng 0 | Che dữ liệu thiếu hoặc sai kiểu. | Trả null ở cột sạch và giữ cờ chất lượng. |
| Xóa cột gốc sau khi chuẩn hóa | Mất khả năng truy vết. | Giữ raw fields ở staging/audit. |
| Tên đầu ra khác nhau giữa các tệp | Table.Combine có thể tạo nhiều cột null hoặc schema lệch. | Cố định danh sách và thứ tự cột đầu ra. |
| Bỏ qua lỗi file khi combine | Báo cáo thiếu tệp nhưng vẫn trông như thành công. | Tạo qFileErrors và đối chiếu số tệp kỳ vọng. |
| Hàm vừa parse vừa áp dụng mọi KPI | Khó tái sử dụng và khó kiểm tra. | Tách chuẩn hóa kỹ thuật khỏi quy tắc nghiệp vụ. |
| Không thử tệp thiếu schema | Lỗi chỉ xuất hiện khi refresh sản xuất. | Tạo test case hợp lệ, thiếu bảng, thiếu cột và sai kiểu. |

## 11. Kiểm thử hàm trước khi đưa vào refresh định kỳ

Một hàm M cần được kiểm thử với các tình huống đại diện, không chỉ một tệp sạch.

| Ca thử | Đầu vào | Kết quả mong đợi |
|---|---|---|
| **Tệp hợp lệ** | Có tblSales và đủ sáu cột. | Trả table đúng schema. |
| **Tệp có thêm cột** | Có thêm SalesRep. | Vẫn trả schema chuẩn; cột ngoài hợp đồng bị bỏ qua. |
| **Thiếu cột bắt buộc** | Không có NetSalesVND. | Error.Record Schema.MissingColumns, nêu tên tệp và cột thiếu. |
| **Không có tblSales** | Có workbook nhưng chỉ có bảng khác. | Error.Record Input.Table. |
| **Có sheet và table cùng workbook** | Có nhiều đối tượng. | Chỉ chọn Kind = Table và Item đúng tên. |
| **Ngày text đúng locale** | 05/11/2026. | Chuyển thành Date 05/11/2026. |
| **Ngày sai** | 31/13/2026. | OrderDate = null, OrderDateIssue = INVALID. |
| **Số text đúng locale** | "450.000". | Chuyển thành 450000 theo vi-VN. |
| **Số text sai** | "Chưa chốt". | NetSalesVND = null, NetSalesIssue = INVALID. |
| **Khóa rỗng** | OrderID trống. | OrderIDIssue = MISSING, DataQualityStatus = INVALID_KEY. |
| **Tệp Excel tạm** | Tên bắt đầu ~$ . | Bị loại trước khi gọi hàm trong folder query. |
| **Tệp hỏng hoặc không phải Excel** | Binary không đọc được bằng Excel.Workbook. | Lỗi được bắt ở TransformResult và hiện trong qFileErrors. |

### 11.1. Kiểm tra schema đầu ra

Sau khi gọi hàm, xác nhận:

- Tên cột giống nhau giữa các tệp.
- OrderDate có kiểu date.
- Quantity và NetSalesVND có kiểu number.
- Các cột Issue và DataQualityStatus có kiểu text.
- SourceFile có giá trị để truy vết.
- Raw fields còn giữ nguyên dữ liệu nguồn.

### 11.2. Kiểm tra số dòng

Hàm mẫu không lọc dòng. Vì vậy, nếu tệp có 100 dòng trong tblSales, đầu ra của fnCleanSalesFile phải có **100 dòng**. Dòng thiếu hoặc sai kiểu vẫn được giữ với cờ chất lượng.

Nếu số dòng đầu ra ít hơn đầu vào, kiểm tra lại hàm có bước lọc hoặc nguồn Excel Table có bao gồm đủ dòng hay không. Nếu số dòng tăng, kiểm tra thao tác Expand hoặc cấu trúc bảng nguồn.

### 11.3. Kiểm tra tính lặp lại

Với cùng binary, FileName, TableName và culture cố định, hàm phải trả cùng nội dung và schema. SourceFile không nên chứa thời điểm refresh hoặc giá trị ngẫu nhiên; những giá trị biến đổi theo lần chạy làm kết quả khó so sánh.

## 12. Hiệu năng, query folding và bảo trì

### 12.1. Hàm trên tệp binary thường xử lý tại Power Query

Excel.Workbook đọc nội dung workbook thành các đối tượng bảng. Các bước như đổi kiểu, thêm cột và kiểm tra schema được thực hiện trong Power Query. Với tệp Excel local, không có query folding như khi truy vấn cơ sở dữ liệu quan hệ; cần cân nhắc dung lượng tệp, số tệp và bộ nhớ.

### 12.2. Lọc tệp trước khi gọi hàm

Trong folder query, lọc extension, loại tệp tạm và giới hạn thư mục trước khi chạy fnCleanSalesFile. Đừng đọc mọi binary rồi mới lọc sau nếu có thể lọc metadata trước.

### 12.3. Chỉ giữ cột cần thiết

Hàm dùng Table.SelectColumns với RequiredColumns trước khi xử lý. Điều này giới hạn dữ liệu được đưa qua logic làm sạch. Raw fields vẫn được giữ cho các cột thuộc hợp đồng để phục vụ audit.

### 12.4. Tránh lặp cùng một phép biến đổi

Đặt quy tắc chung trong một hàm. Nếu cần thay đổi logic, sửa một nơi và kiểm thử lại với tập tệp đại diện. Không sao chép code vào từng query chi nhánh rồi để các phiên bản lệch nhau.

### 12.5. Quản lý lỗi ở cấp tệp và cấp dòng riêng biệt

- **Lỗi cấp tệp:** không đọc được workbook, không có bảng, thiếu cột bắt buộc. Ghi vào qFileErrors.
- **Lỗi cấp dòng:** ngày/số không chuyển được, khóa thiếu. Giữ trong kết quả hàm và gắn cờ DataQualityStatus.

Hai loại lỗi cần hai quy trình xử lý khác nhau. Một tệp thiếu schema có thể cần gửi lại toàn bộ; một vài dòng sai ngày có thể được data owner sửa riêng.

## 13. Bài thực hành có đáp án

Một nhóm BI nhận các tệp Excel hàng ngày. Mỗi tệp có Excel Table tên tblSales và sáu cột bắt buộc: OrderID, OrderDate, Channel, Quantity, NetSalesVND, Status. Dữ liệu ngày/số dạng text tuân theo locale vi-VN. Có thể có cột bổ sung và một số dòng sai kiểu.

### Yêu cầu

1. Viết chữ ký hàm nhận binary, tên tệp và TableName tùy chọn; đầu ra là table.
2. Mô tả cách chọn đúng tblSales trong Excel.Workbook và báo lỗi nếu thiếu cột.
3. Nêu cách chuyển OrderDate, Quantity và NetSalesVND mà không làm hỏng toàn query khi một dòng sai.
4. Giải thích vì sao phải giữ cột raw và cờ chất lượng.
5. Mô tả cách gọi fnCleanSalesFile cho từng dòng của Folder.Files.
6. Nếu một tệp thiếu NetSalesVND nhưng các tệp khác hợp lệ, qSalesCombined và qFileErrors nên thể hiện thế nào?
7. Với một tệp có 100 dòng nguồn, trong đó 3 dòng sai kiểu và 1 dòng thiếu OrderID, số dòng đầu ra dự kiến là bao nhiêu?
8. Nêu các kiểm tra trước khi bật refresh định kỳ.

### Đáp án tự đối chiếu

**1. Chữ ký:**

~~~powerquery
(FileContent as binary, FileName as text, optional TableName as nullable text) as table =>
    ...
~~~

TableName mặc định là tblSales khi bỏ qua, null hoặc chuỗi rỗng.

**2. Chọn bảng và kiểm tra schema:** Dùng Excel.Workbook(FileContent, null, true), lọc Kind = Table và Item = tên bảng; yêu cầu đúng một kết quả. Dùng List.Difference giữa RequiredColumns và Table.ColumnNames để tìm cột thiếu, sau đó trả Error.Record có FileName và MissingColumns.

**3. Chuyển kiểu:** Dùng các hàm ParseDate/ParseNumber bọc try Date.From(value, "vi-VN") và try Number.From(value, "vi-VN"). Giá trị không chuyển được thành null trong cột sạch và được gắn cờ INVALID.

**4. Raw và cờ:** Raw giữ bằng chứng đầu vào; cờ phân biệt MISSING với INVALID và ngăn người dùng hiểu null là 0.

**5. Gọi hàm folder:** Tạo cột mới bằng each try fnCleanSalesFile([Content], [Name]), sau đó tách record HasError thành danh sách thành công và lỗi.

**6. Tệp thiếu NetSalesVND:** Tệp đó xuất hiện trong qFileErrors với thông tin schema thiếu. Nó không được đưa vào qSalesCombined; các tệp thành công vẫn được kết hợp. Báo cáo chỉ được công bố sau khi xác nhận tệp lỗi đã được sửa hoặc loại trừ có phê duyệt.

**7. Số dòng:** Đầu ra vẫn có **100 dòng**. Ba dòng sai kiểu và một dòng thiếu OrderID được giữ với trạng thái REVIEW hoặc INVALID_KEY. Hàm không tự lọc dòng.

**8. Kiểm tra:** Tệp hợp lệ/thiếu bảng/thiếu cột/hỏng, kiểu dữ liệu, locale, schema đầu ra, số dòng, raw values, cờ chất lượng, số tệp thành công/thất bại và quy trình xử lý qFileErrors.

## 14. Checklist trước khi dùng hàm trong quy trình BI

- [ ] Đầu vào có kiểu và ý nghĩa rõ ràng: binary, tên tệp và tham số tùy chọn.
- [ ] Tên bảng hoặc sheet nguồn được chỉ định tường minh.
- [ ] Danh sách cột bắt buộc được kiểm tra trước khi xử lý.
- [ ] Tệp thiếu bảng hoặc cột trả lỗi có thông tin truy vết.
- [ ] Culture dùng để parse ngày và số phù hợp với hợp đồng nguồn.
- [ ] Cột sạch có kiểu nhất quán giữa mọi tệp.
- [ ] Raw fields được giữ ở staging/audit.
- [ ] Dữ liệu MISSING, INVALID và số 0 được phân biệt.
- [ ] Hàm không tự loại dòng nếu hợp đồng không yêu cầu.
- [ ] SourceFile được gắn vào từng dòng.
- [ ] Mọi tệp được gọi qua cùng một function, không sao chép logic.
- [ ] Folder query lọc file tạm và extension trước khi gọi hàm.
- [ ] Tệp lỗi được tách vào qFileErrors và có người xử lý.
- [ ] Số tệp thành công được đối chiếu với số tệp kỳ vọng.
- [ ] Schema, số dòng và tổng chỉ số được kiểm tra trước khi công bố.
- [ ] Đã thử các tình huống tệp hợp lệ, thiếu cột, sai ngày, sai số và khóa rỗng.
- [ ] Thay đổi schema có phiên bản hoặc quy trình cập nhật được quản lý.

**Kết luận:** Đóng gói quy tắc làm sạch thành hàm M giúp nhiều tệp được xử lý theo cùng một hợp đồng. Hàm cần nhận binary và metadata nguồn, kiểm tra schema, chuẩn hóa kiểu theo locale, giữ raw values, gắn cờ chất lượng và trả về table có cấu trúc ổn định. Khi được gọi từ Folder.Files với try và có bảng lỗi riêng, quy trình vừa tái sử dụng được logic vừa tránh bỏ qua tệp hoặc dòng dữ liệu có vấn đề. Đây là nền tảng để xây pipeline Power Query dễ bảo trì, truy vết và mở rộng khi số lượng nguồn tăng.
# Đóng gói quy tắc làm sạch một tệp thành hàm có đầu vào và đầu ra rõ ràng

## Mục tiêu bài học

Khi một nhóm BI nhận hàng chục tệp bán hàng mỗi ngày, các bước làm sạch thường lặp lại: đọc CSV, kiểm tra tiêu đề, chuẩn hóa mã, ép kiểu ngày và tiền, đánh dấu lỗi rồi đưa dữ liệu vào mô hình. Nếu sao chép các bước này vào từng query, quy tắc dễ lệch nhau. Một tệp có thể được trim mã đơn, tệp khác lại quên; một query parse ngày theo vi-VN, query khác vô tình dùng en-US.

Power Query M cho phép đóng gói chuỗi biến đổi thành **hàm có tham số đầu vào và kết quả đầu ra xác định**. Một hàm được thiết kế tốt giúp áp dụng cùng quy tắc cho nhiều tệp, kiểm tra lỗi theo từng nguồn và bảo trì tập trung.

Bài học này hướng dẫn xây dựng hàm làm sạch một tệp CSV bán hàng. Hàm nhận nội dung tệp cùng metadata cần thiết, kiểm tra schema, chuẩn hóa các trường, ép kiểu theo locale được truyền vào và trả về bảng có cấu trúc ổn định.

Sau bài học, bạn có thể:

- Phân biệt query thông thường với function trong Power Query M.
- Xác định hợp đồng đầu vào, đầu ra và các tham số bắt buộc.
- Tạo hàm nhận binary, tên tệp, dấu phân cách, culture và định dạng ngày.
- Kiểm tra cột bắt buộc trước khi biến đổi.
- Giữ cột raw, thêm cột đã chuẩn hóa và trạng thái parse.
- Dùng try để giữ chi tiết lỗi theo từng dòng.
- Gọi hàm cho một tệp để kiểm thử.
- Kết hợp hàm với Folder.Files để xử lý nhiều tệp có cùng cấu trúc nhưng khác locale.
- Cách ly tệp sai schema hoặc không có cấu hình nguồn.
- Kiểm tra đầu ra, đối soát số liệu và quản lý phiên bản quy tắc làm sạch.

Bài thuộc chương **Ngôn ngữ M trong Power Query** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Dữ liệu minh họa:** Các tệp Sales_VN và Sales_US là dữ liệu giả định. Cả hai dùng VND nhưng có quy ước ngày, số và dấu phân cách CSV khác nhau. Measure Giá trị đơn đủ điều kiện chỉ cộng các dòng COMPLETED. Đây là KPI quản trị minh họa, không mặc định là doanh thu kế toán.

## 1. Vì sao nên đóng gói quy tắc làm sạch thành hàm?

Giả sử mỗi ngày có 20 tệp CSV từ các chi nhánh. Mỗi query cần:

1. Đọc nội dung tệp.
2. Đưa hàng đầu thành tiêu đề.
3. Kiểm tra các cột bắt buộc.
4. Chuẩn hóa mã đơn và trạng thái.
5. Chuyển ngày và số theo locale của nguồn.
6. Giữ lại dòng lỗi để kiểm tra.
7. Thêm tên tệp và số thứ tự bản ghi.
8. Trả về schema chung để Append.

Nếu sao chép 8 bước này 20 lần, một thay đổi như bổ sung kiểm tra cột hoặc điều chỉnh cách parse ngày sẽ phải sửa ở nhiều nơi. Một query có thể bị bỏ sót.

### 1.1. Trước và sau khi đóng gói

| Cách làm | Đặc điểm | Rủi ro |
|---|---|---|
| Sao chép các bước cho từng tệp | Mỗi query có logic riêng | Dễ lệch quy tắc, sửa nhiều nơi |
| Dùng một function chung | Mỗi tệp gọi cùng một hàm với tham số riêng | Cần thiết kế hợp đồng và kiểm thử hàm |
| Dùng function và cấu hình nguồn | Metadata quyết định locale, delimiter, format | Cần quản lý cấu hình và tệp chưa được ánh xạ |

Function không làm dữ liệu tự nhiên sạch hơn. Nó chỉ đóng gói một quy tắc. Nếu quy tắc sai, hàm sẽ áp dụng sai nhất quán cho tất cả tệp. Vì vậy, phải kiểm thử đầu ra và quản lý thay đổi như một thành phần của pipeline BI.

### 1.2. Một hàm nên làm một nhiệm vụ rõ

Hàm trong bài chỉ làm sạch **một tệp CSV bán hàng**:

- Nhận nội dung tệp và thông tin định dạng.
- Kiểm tra schema tối thiểu.
- Giữ dữ liệu raw.
- Chuẩn hóa mã và trạng thái.
- Parse ngày, tiền và ghi nhận lỗi.
- Trả về bảng có schema cố định.

Hàm không tự gửi báo cáo, không tự ghi dữ liệu ra workbook khác, không quyết định đơn nào được ghi nhận vào doanh thu và không tự xóa bản ghi trùng. Những việc đó thuộc các bước nghiệp vụ hoặc kiểm soát tiếp theo.

## 2. Thiết kế hợp đồng đầu vào và đầu ra

Trước khi viết M, hãy xác định rõ hàm cần nhận gì và phải trả gì.

### 2.1. Tham số đầu vào

Hàm có tên ví dụ **fnCleanSalesFile** và nhận năm tham số:

| Tham số | Kiểu M | Ý nghĩa | Ví dụ |
|---|---|---|---|
| FileContent | binary | Nội dung tệp CSV | Cột Content từ Folder.Files |
| FileName | text | Tên tệp để truy vết | Sales_VN_2026.csv |
| Delimiter | text | Dấu phân cách cột CSV | ; hoặc , |
| Culture | text | Locale để parse số/ngày | vi-VN hoặc en-US |
| DateFormat | text | Thứ tự thành phần ngày | dd/MM/yyyy hoặc MM/dd/yyyy |

Không suy luận Culture từ một vài giá trị trong cột. Hãy lấy nó từ cấu hình export, metadata nguồn hoặc hợp đồng dữ liệu đã được xác nhận.

### 2.2. Bảng đầu vào chuẩn

Hai tệp có cùng cấu trúc nghiệp vụ nhưng khác quy ước trình bày:

| Cột nguồn | Ý nghĩa | Kiểu lúc nhập |
|---|---|---|
| order_id | Mã đơn | Text |
| order_date_raw | Ngày đặt hàng | Text |
| amount_raw | Giá trị đơn | Text |
| status | Trạng thái | Text |

Hàm kiểm tra đủ bốn cột này. Nếu thiếu một cột, hàm trả lỗi schema ở cấp tệp để người vận hành xử lý. Hàm không tự đoán cột tương đương hoặc tự tạo một cột thiếu.

### 2.3. Hợp đồng đầu ra

Hàm trả về một bảng với các trường:

| Cột đầu ra | Kiểu | Ý nghĩa |
|---|---|---|
| source_file | Text | Tên tệp nguồn |
| source_record | Whole Number | Số thứ tự bản ghi dữ liệu trong tệp |
| order_id_raw | Nullable Text | Mã đơn nguyên gốc |
| order_id | Nullable Text | Mã đơn sau trim |
| order_date_raw | Nullable Text | Chuỗi ngày nguyên gốc |
| order_date | Nullable Date | Ngày đã parse |
| date_state | Text | VALID, NULL, EMPTY hoặc INVALID |
| date_error | Any | Chi tiết lỗi ngày nếu có |
| amount_raw | Nullable Text | Chuỗi tiền nguyên gốc |
| amount_vnd | Nullable Number | Giá trị tiền đã parse |
| amount_state | Text | VALID, NULL, EMPTY hoặc INVALID |
| amount_error | Any | Chi tiết lỗi tiền nếu có |
| status_raw | Nullable Text | Trạng thái nguyên gốc |
| status | Nullable Text | Trạng thái đã trim và viết hoa |

Các cột raw giúp truy vết dữ liệu gốc. Các cột state phân biệt thiếu dữ liệu với lỗi định dạng. Hàm không xóa các dòng lỗi parse; nó giữ chúng trong kết quả với giá trị chuẩn hóa là null và trạng thái INVALID.

### 2.4. Quy tắc đầu ra cần ổn định

Dù tệp có 4 dòng hay 40.000 dòng, hàm phải trả cùng tên cột và kiểu dữ liệu. Nếu một tệp có lỗi parse, các dòng lỗi vẫn nằm trong bảng. Nếu thiếu cột bắt buộc, hàm báo lỗi rõ ràng.

Sự ổn định này giúp Append các bảng sau khi làm sạch và giúp các bước downstream không phải đoán schema theo từng tệp.

## 3. Bộ tệp thực hành

### 3.1. Tệp Sales_VN.csv

Tệp dùng dấu chấm phẩy làm delimiter, ngày dd/MM/yyyy và số theo culture vi-VN:

~~~csv
order_id;order_date_raw;amount_raw;status
VN001;05/01/2026;1.250.000,50;COMPLETED
VN002;12/01/2026;2.000.000,00;COMPLETED
VN003;03/02/2026;850.000,00;CANCELLED
VN004;15/02/2026;975.500,75;COMPLETED
VN005;31/02/2026;abc;COMPLETED
~~~

Dòng VN005 có ngày không hợp lệ và amount không parse được. Hàm cần giữ dòng này và đánh dấu hai trường là INVALID.

### 3.2. Tệp Sales_US.csv

Tệp dùng dấu phẩy làm delimiter, ngày MM/dd/yyyy và số theo culture en-US. Giá trị tiền có dấu phẩy bên trong được bao bằng dấu nháy kép:

~~~csv
order_id,order_date_raw,amount_raw,status
US001,01/05/2026,"1,250,000.50",COMPLETED
US002,01/12/2026,"2,000,000.00",COMPLETED
US003,02/03/2026,"850,000.00",CANCELLED
US004,02/15/2026,"975,500.75",COMPLETED
US005,02/31/2026,"abc",COMPLETED
~~~

US005 cũng là bản ghi có ngày và amount không hợp lệ. Cả hai tệp có cùng schema logic nhưng khác culture và delimiter.

### 3.3. Kết quả chuẩn cho phần dữ liệu hợp lệ

Mỗi tệp có 5 bản ghi, trong đó 4 bản ghi có amount hợp lệ và 1 bản ghi lỗi parse. Trong 4 bản ghi hợp lệ, có 3 đơn COMPLETED và 1 đơn CANCELLED.

| Chỉ số | Sales_VN | Sales_US |
|---|---:|---:|
| Tổng bản ghi | 5 | 5 |
| Ngày parse hợp lệ | 4 | 4 |
| Ngày parse lỗi | 1 | 1 |
| Amount parse hợp lệ | 4 | 4 |
| Amount parse lỗi | 1 | 1 |
| Số đơn COMPLETED có amount hợp lệ | 3 | 3 |
| Giá trị COMPLETED (VND) | 4.225.501,25 | 4.225.501,25 |

Khi kết hợp hai tệp:

- Tổng bản ghi: 10.
- Bản ghi có amount parse hợp lệ: 8.
- Bản ghi amount lỗi: 2.
- Đơn COMPLETED có amount hợp lệ: 6.
- Giá trị COMPLETED: 8.451.002,50 VND.
- Tổng amount hợp lệ mọi trạng thái: 10.151.002,50 VND.

Các số liệu này dùng để kiểm tra function và query gọi hàm.

## 4. Tạo function trong Power Query Editor

Trong Excel Power Query hoặc Power BI Desktop:

1. Mở Power Query Editor.
2. Chọn **Home → New Source → Blank Query** (tên menu có thể khác đôi chút theo phiên bản).
3. Đổi tên query thành **fnCleanSalesFile**.
4. Mở **Home → Advanced Editor**.
5. Thay nội dung bằng biểu thức function ở mục 5.
6. Chọn Done.
7. Kiểm tra query hiển thị biểu tượng function (fx) hoặc giao diện yêu cầu tham số.
8. Không load function như một bảng dữ liệu thông thường; nó là logic được gọi bởi query khác.

Một function M có dạng tổng quát:

~~~powerquery
(parameter1 as type, parameter2 as type) as outputType =>
let
    Step1 = ...,
    Step2 = ...
in
    Step2
~~~

Phần trước dấu mũi tên khai báo tham số và kiểu đầu ra. Phần let chứa các bước biến đổi. Biểu thức sau in là kết quả cuối cùng mà hàm trả về.

## 5. Viết hàm fnCleanSalesFile

Dán toàn bộ mã sau vào Advanced Editor của query function:

~~~powerquery
(
    FileContent as binary,
    FileName as text,
    Delimiter as text,
    Culture as text,
    DateFormat as text
) as table =>
let
    Csv = Csv.Document(
        FileContent,
        [
            Delimiter = Delimiter,
            Encoding = 65001,
            QuoteStyle = QuoteStyle.Csv
        ]
    ),

    Promoted = Table.PromoteHeaders(
        Csv,
        [PromoteAllScalars = true]
    ),

    RequiredColumns = {
        "order_id",
        "order_date_raw",
        "amount_raw",
        "status"
    },

    MissingColumns = List.Difference(
        RequiredColumns,
        Table.ColumnNames(Promoted)
    ),

    CheckedSchema =
        if List.Count(MissingColumns) > 0 then
            error Error.Record(
                "Schema.Error",
                "Tệp không có đủ các cột bắt buộc.",
                [
                    FileName = FileName,
                    MissingColumns = MissingColumns
                ]
            )
        else
            Promoted,

    Indexed = Table.AddIndexColumn(
        CheckedSchema,
        "source_record",
        1,
        1,
        Int64.Type
    ),

    RenamedRaw = Table.RenameColumns(
        Indexed,
        {
            {"order_id", "order_id_raw"},
            {"status", "status_raw"}
        }
    ),

    WithSourceFile = Table.AddColumn(
        RenamedRaw,
        "source_file",
        each FileName,
        type text
    ),

    WithOrderId = Table.AddColumn(
        WithSourceFile,
        "order_id",
        each
            if [order_id_raw] = null then
                null
            else
                Text.Trim(Text.From([order_id_raw])),
        type nullable text
    ),

    WithStatus = Table.AddColumn(
        WithOrderId,
        "status",
        each
            if [status_raw] = null then
                null
            else
                Text.Upper(Text.Trim(Text.From([status_raw]))),
        type nullable text
    ),

    WithDateParse = Table.AddColumn(
        WithStatus,
        "date_parse",
        each
            let
                raw = [order_date_raw],
                txt =
                    if raw = null then
                        null
                    else
                        Text.Trim(Text.From(raw))
            in
                if raw = null then
                    [
                        state = "NULL",
                        value = null,
                        detail = null
                    ]
                else if txt = "" then
                    [
                        state = "EMPTY",
                        value = null,
                        detail = null
                    ]
                else
                    let
                        parsed = try Date.FromText(
                            txt,
                            [
                                Format = DateFormat,
                                Culture = Culture
                            ]
                        )
                    in
                        if parsed[HasError] then
                            [
                                state = "INVALID",
                                value = null,
                                detail = parsed[Error]
                            ]
                        else
                            [
                                state = "VALID",
                                value = parsed[Value],
                                detail = null
                            ],
        type record
    ),

    WithAmountParse = Table.AddColumn(
        WithDateParse,
        "amount_parse",
        each
            let
                raw = [amount_raw],
                txt =
                    if raw = null then
                        null
                    else
                        Text.Trim(Text.From(raw))
            in
                if raw = null then
                    [
                        state = "NULL",
                        value = null,
                        detail = null
                    ]
                else if txt = "" then
                    [
                        state = "EMPTY",
                        value = null,
                        detail = null
                    ]
                else
                    let
                        parsed = try Number.FromText(
                            txt,
                            Culture
                        )
                    in
                        if parsed[HasError] then
                            [
                                state = "INVALID",
                                value = null,
                                detail = parsed[Error]
                            ]
                        else
                            [
                                state = "VALID",
                                value = parsed[Value],
                                detail = null
                            ],
        type record
    ),

    ExpandedDate = Table.ExpandRecordColumn(
        WithAmountParse,
        "date_parse",
        {"state", "value", "detail"},
        {"date_state", "order_date", "date_error"}
    ),

    ExpandedAmount = Table.ExpandRecordColumn(
        ExpandedDate,
        "amount_parse",
        {"state", "value", "detail"},
        {"amount_state", "amount_vnd", "amount_error"}
    ),

    SelectedColumns = Table.SelectColumns(
        ExpandedAmount,
        {
            "source_file",
            "source_record",
            "order_id_raw",
            "order_id",
            "order_date_raw",
            "order_date",
            "date_state",
            "date_error",
            "amount_raw",
            "amount_vnd",
            "amount_state",
            "amount_error",
            "status_raw",
            "status"
        }
    ),

    TypedOutput = Table.TransformColumnTypes(
        SelectedColumns,
        {
            {"source_file", type text},
            {"source_record", Int64.Type},
            {"order_id_raw", type nullable text},
            {"order_id", type nullable text},
            {"order_date_raw", type nullable text},
            {"order_date", type nullable date},
            {"date_state", type text},
            {"amount_raw", type nullable text},
            {"amount_vnd", type nullable number},
            {"amount_state", type text},
            {"status_raw", type nullable text},
            {"status", type nullable text}
        },
        Culture
    )
in
    TypedOutput
~~~

### 5.1. Vì sao hàm nhận binary?

Folder.Files trả về một bảng metadata tệp. Cột Content chứa nội dung tệp dưới dạng binary. Nhận binary giúp hàm tự chịu trách nhiệm đọc CSV, phân tích delimiter và chuyển đổi các cột.

Nếu hàm chỉ nhận một bảng đã nhập, phần đọc CSV sẽ nằm bên ngoài hàm. Cả hai thiết kế đều có thể dùng; trong bài này, hàm nhận binary để đóng gói trọn quy trình từ nội dung tệp đến bảng đã làm sạch.

### 5.2. Kiểm tra schema trước khi truy cập cột

List.Difference so sánh danh sách cột bắt buộc với tên cột thực tế. Nếu thiếu cột, Error.Record trả một lỗi có:

- Reason: Schema.Error.
- Message: tệp không có đủ cột bắt buộc.
- Detail: tên tệp và danh sách cột thiếu.

Việc kiểm tra sớm giúp tránh lỗi khó hiểu xuất hiện ở bước Text.Trim hoặc Date.FromText phía sau. Không tự tạo cột thiếu bằng null nếu trường đó là bắt buộc theo hợp đồng dữ liệu.

### 5.3. Giữ dữ liệu raw và tạo cột chuẩn hóa

Hàm đổi tên cột nguồn thành order_id_raw và status_raw, sau đó tạo order_id và status mới:

- order_id được trim nhưng vẫn là Text để giữ số 0 đầu.
- status được trim và viết hoa để chuẩn hóa cách ghi.
- order_date_raw và amount_raw được giữ nguyên.
- order_date và amount_vnd là cột đã parse.

Không ghi đè cột raw. Khi một dòng bị lỗi, người kiểm tra có thể xem chính xác chuỗi nguồn đã gây lỗi.

### 5.4. Mỗi phép parse trả về record cùng cấu trúc

date_parse và amount_parse đều trả về record gồm ba trường:

- state: NULL, EMPTY, VALID hoặc INVALID.
- value: giá trị đã parse, hoặc null.
- detail: chi tiết lỗi nếu parse thất bại.

Tất cả nhánh đều trả đủ ba trường. Điều này quan trọng vì Table.ExpandRecordColumn cần một cấu trúc ổn định.

### 5.5. Vì sao dùng try?

Date.FromText và Number.FromText có thể phát sinh lỗi khi chuỗi không đúng định dạng. try biến kết quả đánh giá thành một record có HasError và Value hoặc Error. Hàm kiểm tra HasError rồi tạo record trạng thái.

Cách làm này giữ dòng lỗi trong bảng. Người vận hành có thể lọc amount_state = INVALID hoặc date_state = INVALID để điều tra, trong khi các dòng hợp lệ vẫn có giá trị typed.

### 5.6. source_record có ý nghĩa gì?

source_record là số thứ tự bản ghi sau khi CSV đã được đọc và hàng tiêu đề đã được đưa thành tên cột. Nó bắt đầu từ 1 cho bản ghi dữ liệu đầu tiên. Nếu một trường CSV chứa xuống dòng bên trong dấu nháy kép, source_record vẫn đếm bản ghi CSV chứ không phải số dòng vật lý trong trình soạn thảo văn bản.

### 5.7. Vì sao chọn cột cuối cùng tường minh?

Table.SelectColumns cố định danh sách và thứ tự cột đầu ra. Nhờ vậy, một thay đổi vô tình ở query nguồn không làm output tự xuất hiện thêm cột hoặc thay đổi thứ tự. Nếu muốn mở rộng schema, hãy sửa hợp đồng đầu ra, function và các query downstream cùng lúc.

## 6. Gọi hàm với một tệp để kiểm thử

Trước khi áp dụng cho cả thư mục, tạo một query kiểm thử nhỏ.

### 6.1. Kiểm thử với tệp Việt Nam

Tạo Blank Query tên Test_Sales_VN và dùng:

~~~powerquery
let
    SampleText =
        "order_id;order_date_raw;amount_raw;status#(cr,lf)" &
        "VN001;05/01/2026;1.250.000,50;COMPLETED#(cr,lf)" &
        "VN002;12/01/2026;2.000.000,00;COMPLETED#(cr,lf)" &
        "VN003;03/02/2026;850.000,00;CANCELLED#(cr,lf)" &
        "VN004;15/02/2026;975.500,75;COMPLETED#(cr,lf)" &
        "VN005;31/02/2026;abc;COMPLETED",

    FileBinary = Text.ToBinary(
        SampleText,
        TextEncoding.Utf8
    ),

    Result = fnCleanSalesFile(
        FileBinary,
        "Sales_VN.csv",
        ";",
        "vi-VN",
        "dd/MM/yyyy"
    )
in
    Result
~~~

Kết quả mong đợi:

| order_id | order_date | date_state | amount_vnd | amount_state | status |
|---|---|---|---:|---|---|
| VN001 | 05/01/2026 | VALID | 1.250.000,50 | VALID | COMPLETED |
| VN002 | 12/01/2026 | VALID | 2.000.000,00 | VALID | COMPLETED |
| VN003 | 03/02/2026 | VALID | 850.000,00 | VALID | CANCELLED |
| VN004 | 15/02/2026 | VALID | 975.500,75 | VALID | COMPLETED |
| VN005 | null | INVALID | null | INVALID | COMPLETED |

Ngày trong bảng hiển thị theo dd/MM/yyyy. Bên trong Power Query, order_date là Date, không còn là chuỗi.

### 6.2. Kiểm thử với tệp Hoa Kỳ

Tạo query Test_Sales_US:

~~~powerquery
let
    SampleText =
        "order_id,order_date_raw,amount_raw,status#(cr,lf)" &
        "US001,01/05/2026,""1,250,000.50"",COMPLETED#(cr,lf)" &
        "US002,01/12/2026,""2,000,000.00"",COMPLETED#(cr,lf)" &
        "US003,02/03/2026,""850,000.00"",CANCELLED#(cr,lf)" &
        "US004,02/15/2026,""975,500.75"",COMPLETED#(cr,lf)" &
        "US005,02/31/2026,""abc"",COMPLETED",

    FileBinary = Text.ToBinary(
        SampleText,
        TextEncoding.Utf8
    ),

    Result = fnCleanSalesFile(
        FileBinary,
        "Sales_US.csv",
        ",",
        "en-US",
        "MM/dd/yyyy"
    )
in
    Result
~~~

US001 có ngày 01/05/2026 theo en-US, tức ngày 5 tháng 1 năm 2026. US005 có ngày 02/31/2026 không tồn tại và amount abc không parse được. Hàm giữ dòng này với hai trạng thái INVALID.

### 6.3. Kiểm tra kết quả bằng bộ lọc

Sau khi gọi hàm, kiểm tra:

- Mã đơn raw và mã đã trim.
- Ngày raw và ngày typed.
- Amount raw và amount typed.
- date_state và amount_state.
- source_file và source_record.
- Tổng dòng và số dòng có trạng thái INVALID.

Không chỉ nhìn biểu tượng kiểu dữ liệu. Một chuỗi ngày có thể được parse thành Date hợp lệ nhưng sai ngày do truyền nhầm Culture hoặc DateFormat.

## 7. Đóng gói quy tắc theo tham số thay vì hardcode

Một lợi ích quan trọng của function là một logic có thể áp dụng cho nhiều nguồn bằng tham số.

### 7.1. Cùng hàm, tham số khác nhau

| Tệp | Delimiter | Culture | DateFormat |
|---|---|---|---|
| Sales_VN.csv | ; | vi-VN | dd/MM/yyyy |
| Sales_US.csv | , | en-US | MM/dd/yyyy |

Hàm không chứa một culture cố định. Người gọi quyết định culture phù hợp với từng tệp.

### 7.2. Không suy luận locale bằng heuristic

Không nên viết logic kiểu:

- Nếu chuỗi có dấu phẩy thì dùng vi-VN.
- Nếu chuỗi có dấu chấm thì dùng en-US.
- Nếu ngày có số đầu lớn hơn 12 thì tự suy ra định dạng.

Một số chuỗi không đủ thông tin để xác định locale. Ví dụ 01/02/2026 có thể là ngày 1 tháng 2 hoặc 2 tháng 1. Dùng metadata nguồn đã được xác nhận.

### 7.3. Tham số hóa những gì thực sự thay đổi

Các tham số hữu ích là những thuộc tính thay đổi giữa nguồn:

- Delimiter.
- Culture.
- DateFormat.
- Có thể thêm Encoding nếu các hệ thống nguồn dùng encoding khác.
- Có thể thêm tên cột nếu các hệ thống có schema được ánh xạ rõ.

Không biến mọi bước thành tham số nếu chúng không thay đổi. Quá nhiều tham số làm hàm khó gọi và khó kiểm thử.

## 8. Gọi hàm cho nhiều tệp bằng Folder.Files

Sau khi kiểm thử từng tệp, có thể gọi function cho các tệp trong thư mục.

### 8.1. Tạo query FilesWithConfig

Ví dụ dưới đây giả định tên tệp tuân theo quy ước Sales_VN_ và Sales_US_. Trong triển khai thực tế, có thể thay quy tắc tên tệp bằng bảng metadata nguồn được quản lý.

~~~powerquery
let
    Files = Folder.Files("C:\BI\Incoming"),

    CsvFiles = Table.SelectRows(
        Files,
        each Text.Lower([Extension]) = ".csv"
    ),

    WithCulture = Table.AddColumn(
        CsvFiles,
        "Culture",
        each
            if Text.StartsWith([Name], "Sales_VN_") then
                "vi-VN"
            else if Text.StartsWith([Name], "Sales_US_") then
                "en-US"
            else
                null,
        type nullable text
    ),

    WithDelimiter = Table.AddColumn(
        WithCulture,
        "Delimiter",
        each
            if [Culture] = "vi-VN" then ";"
            else if [Culture] = "en-US" then ","
            else null,
        type nullable text
    ),

    WithDateFormat = Table.AddColumn(
        WithDelimiter,
        "DateFormat",
        each
            if [Culture] = "vi-VN" then "dd/MM/yyyy"
            else if [Culture] = "en-US" then "MM/dd/yyyy"
            else null,
        type nullable text
    )
in
    WithDateFormat
~~~

Đổi đường dẫn thư mục theo môi trường. Query này chỉ gắn cấu hình theo prefix; nó chưa gọi function.

### 8.2. Tạo query UnknownFiles

Tạo một query tham chiếu đến FilesWithConfig:

~~~powerquery
Table.SelectRows(
    FilesWithConfig,
    each [Culture] = null
)
~~~

Đây là danh sách file CSV chưa có mapping locale. Không bỏ qua chúng âm thầm. Owner nguồn cần xác nhận delimiter, culture và date format trước khi đưa file vào pipeline.

### 8.3. Tạo query ParsedFiles

Tạo một query khác tham chiếu FilesWithConfig. Chỉ gọi hàm cho các tệp đã có cấu hình:

~~~powerquery
let
    ConfiguredFiles = Table.SelectRows(
        FilesWithConfig,
        each [Culture] <> null
    ),

    WithParseResult = Table.AddColumn(
        ConfiguredFiles,
        "ParseResult",
        each try fnCleanSalesFile(
            [Content],
            [Name],
            [Delimiter],
            [Culture],
            [DateFormat]
        ),
        type record
    )
in
    WithParseResult
~~~

Cột ParseResult là record từ try. Nếu function chạy thành công, record có HasError = false và Value chứa bảng kết quả. Nếu function lỗi, record có HasError = true và Error chứa chi tiết lỗi.

### 8.4. Tạo query FailedFiles

Tạo query tham chiếu ParsedFiles:

~~~powerquery
Table.SelectRows(
    ParsedFiles,
    each [ParseResult][HasError] = true
)
~~~

FailedFiles chứa các tệp không thể xử lý, ví dụ thiếu cột bắt buộc hoặc lỗi đọc file. Dùng tên file và trường Error để điều tra.

### 8.5. Tạo query Sales_All

Query cuối chỉ Append các file đã xử lý thành công:

~~~powerquery
let
    SuccessfulFiles = Table.SelectRows(
        ParsedFiles,
        each [ParseResult][HasError] = false
    ),

    Tables = List.Transform(
        SuccessfulFiles[ParseResult],
        each _[Value]
    ),

    Combined =
        if List.IsEmpty(Tables) then
            error Error.Record(
                "NoValidFiles",
                "Không có tệp hợp lệ để kết hợp.",
                null
            )
        else
            Table.Combine(Tables)
in
    Combined
~~~

Query này cho kết quả kết hợp. Trong quy trình phát hành chính thức, cần có bước kiểm soát FailedFiles và UnknownFiles. Nếu có file lỗi hoặc chưa mapping, không nên công bố báo cáo như thể toàn bộ nguồn đã được nạp đủ. Có thể đặt điều kiện chặn refresh ở query kiểm soát hoặc quy trình orchestration của tổ chức.

### 8.6. Vì sao tách UnknownFiles, FailedFiles và Sales_All?

Ba query phục vụ ba mục đích khác nhau:

| Query | Câu hỏi trả lời |
|---|---|
| UnknownFiles | Có tệp nào chưa biết locale/format không? |
| FailedFiles | Tệp nào đã có cấu hình nhưng function không xử lý được? |
| Sales_All | Các bảng đã xử lý thành công có thể kết hợp ra sao? |

Nếu gộp cả ba thành một query và chỉ trả về Combined, người vận hành có thể không nhận ra một tệp đã bị loại khỏi kết quả.

## 9. Kiểm thử hàm theo từng loại tình huống

Một function cần được kiểm tra cả trường hợp thành công lẫn lỗi.

### 9.1. Kiểm thử dữ liệu hợp lệ

Dùng Test_Sales_VN và Test_Sales_US:

- Mỗi tệp có 5 bản ghi.
- Bốn bản ghi có ngày và amount hợp lệ.
- Một bản ghi có ngày và amount INVALID.
- Cả hai nguồn có cùng tổng tiền COMPLETED hợp lệ.

### 9.2. Kiểm thử thiếu cột bắt buộc

Tạo CSV chỉ có:

~~~csv
order_id,order_date_raw,amount_raw
X001,01/05/2026,"100.00"
~~~

Gọi hàm với delimiter comma, culture en-US và format MM/dd/yyyy. Kết quả phải là lỗi Schema.Error vì thiếu status. Hàm không tự tạo status bằng null.

### 9.3. Kiểm thử chuỗi rỗng và null

Một số nguồn có thể có:

- order_date_raw null.
- order_date_raw là chuỗi rỗng.
- amount_raw null.
- amount_raw là chuỗi chỉ có khoảng trắng.

Hàm phân loại NULL và EMPTY sau khi trim. Nếu CSV không có cách biểu diễn null riêng, ô trống trong tệp có thể được đọc thành empty text hoặc null tùy connector và bước nguồn. Kiểm tra kết quả thực tế trước khi quy định expected state.

### 9.4. Kiểm thử sai locale

Thử gọi Sales_VN.csv với Culture en-US và DateFormat MM/dd/yyyy. Một số ngày có thể lỗi; một số chuỗi ngày có thể parse thành ngày khác nhưng vẫn hợp lệ. Đây là kiểm thử quan trọng để chứng minh rằng không thể chỉ đếm lỗi parse.

### 9.5. Kiểm thử số có dấu phân nhóm và phần thập phân

Kiểm tra các giá trị:

| Chuỗi | Culture | Giá trị kỳ vọng |
|---|---|---:|
| 1.250.000,50 | vi-VN | 1.250.000,50 |
| 1,250,000.50 | en-US | 1.250.000,50 |
| 0 | cả hai | 0 |
| abc | cả hai | INVALID |
| chuỗi rỗng | cả hai | EMPTY |

### 9.6. Kiểm thử đầu ra cố định

Sau mỗi thay đổi function, xác nhận:

- Tên và thứ tự cột không đổi ngoài thay đổi đã phê duyệt.
- Kiểu dữ liệu đúng.
- source_file và source_record được điền.
- Dòng INVALID vẫn còn.
- Không có bước loại trùng ngoài ý muốn.
- Kết quả tổng hợp khớp bộ số chuẩn.

## 10. Đối soát sau khi gọi hàm và Append

### 10.1. Kiểm tra từng tệp

| Chỉ số | Sales_VN | Sales_US |
|---|---:|---:|
| Bản ghi | 5 | 5 |
| Amount VALID | 4 | 4 |
| Amount INVALID | 1 | 1 |
| COMPLETED có amount hợp lệ | 3 | 3 |
| Giá trị COMPLETED | 4.225.501,25 | 4.225.501,25 |

### 10.2. Kiểm tra sau Append

| Chỉ số | Kết quả |
|---|---:|
| Tổng bản ghi | 10 |
| Amount VALID | 8 |
| Amount INVALID | 2 |
| Đơn COMPLETED có amount hợp lệ | 6 |
| Giá trị COMPLETED | 8.451.002,50 VND |
| Tổng amount hợp lệ mọi trạng thái | 10.151.002,50 VND |

Không cộng amount INVALID như 0 để làm báo cáo có vẻ đầy đủ. Hiển thị số dòng lỗi cạnh KPI để người dùng hiểu phạm vi dữ liệu đã được tính.

### 10.3. Kiểm tra ngày theo tháng

Với tám bản ghi có ngày hợp lệ, kết quả:

| Tháng | Đơn COMPLETED | Giá trị COMPLETED (VND) |
|---|---:|---:|
| 01/2026 | 4 | 6.500.001,00 |
| 02/2026 | 2 | 1.951.001,50 |
| **Tổng** | **6** | **8.451.002,50** |

Hai dòng lỗi có ngày không hợp lệ không được tự gán vào tháng. Chúng phải được xử lý trong nhánh ngoại lệ.

## 11. Tối ưu function để dễ bảo trì

### 11.1. Đọc một lần, biến đổi theo cột và ghi theo lô

Trong Power Query, ưu tiên các thao tác theo bảng/cột thay vì lặp từng ô hoặc tạo nhiều query độc lập quét cùng một nguồn. Function trong bài đọc binary một lần và thực hiện các bước theo chuỗi.

Power Query có thể đánh giá lại query theo cơ chế riêng; không nên khẳng định một function luôn chạy đúng một lần. Hãy thiết kế query theo dependency, tránh tạo nhiều tham chiếu không cần thiết và kiểm tra hiệu năng trên dữ liệu thực tế.

### 11.2. Giữ function tập trung

Không nhồi các bước sau vào hàm làm sạch tệp nếu chúng không thuộc trách nhiệm của nó:

- Join danh mục sản phẩm.
- Tính KPI.
- Tạo bảng Calendar.
- Phân quyền người dùng.
- Gửi email.
- Phát hành dashboard.
- Xóa giao dịch trùng theo phán đoán.

Hàm nên trả dữ liệu đã chuẩn hóa và trạng thái kiểm tra. Các query sau chịu trách nhiệm áp dụng quy tắc mô hình và nghiệp vụ.

### 11.3. Dùng tham số có ý nghĩa

Tên tham số nên phản ánh nội dung:

- FileContent rõ hơn p1.
- DateFormat rõ hơn format.
- Culture rõ hơn locale1.

Một người bảo trì cần hiểu cách gọi hàm mà không phải mở toàn bộ thân hàm.

### 11.4. Quản lý thay đổi schema

Nếu nguồn bổ sung cột sales_rep, quyết định xem cột đó có thuộc hợp đồng đầu ra hay không. Nếu là cột bắt buộc mới, cập nhật:

1. RequiredColumns.
2. Logic chuẩn hóa hoặc parse.
3. SelectedColumns.
4. TypedOutput.
5. Kiểm thử cho tất cả nguồn.
6. Các query downstream dùng schema mới.

Không thêm cột vào đầu ra một cách ngẫu nhiên vì có thể làm thay đổi mô hình dữ liệu hoặc các báo cáo phụ thuộc.

## 12. Lỗi thường gặp khi viết và gọi function

### 12.1. Quên khai báo kiểu đầu vào

Không khai báo FileContent là binary hoặc DateFormat là text khiến người gọi khó biết cần truyền giá trị gì. Khai báo kiểu giúp giao diện gọi hàm và thông báo lỗi rõ hơn.

### 12.2. Hardcode culture trong hàm

Một function cố định vi-VN không dùng được trực tiếp cho file en-US. Truyền culture như tham số và kiểm thử từng nguồn.

### 12.3. Dùng sai delimiter

Tệp US dùng dấu phẩy và có amount đặt trong dấu nháy kép. Nếu delimiter hoặc QuoteStyle không đúng, cột có thể bị tách sai trước cả khi parse số.

### 12.4. Không kiểm tra cột bắt buộc

Lỗi thiếu cột thường chỉ xuất hiện ở bước phía sau với thông báo khó hiểu. Kiểm tra schema ngay sau PromoteHeaders.

### 12.5. Ghi đè cột raw

Nếu thay amount_raw bằng số typed, người kiểm tra mất chuỗi nguồn đã gây lỗi. Giữ raw và tạo cột chuẩn hóa riêng.

### 12.6. Dùng try ... otherwise null mà không có state

Cách này làm lỗi parse và dữ liệu thiếu cùng trở thành null. Tạo state và error detail để phân biệt.

### 12.7. Tự xóa dòng lỗi trong function

Nếu hàm chỉ trả dòng hợp lệ, người gọi không còn biết có bao nhiêu dòng đã bị loại. Giữ dòng và trạng thái; lọc ở nhánh curated sau khi đã ghi nhận chất lượng.

### 12.8. Không truy vết tên file và số bản ghi

Khi Append nhiều tệp, lỗi một dòng sẽ khó truy ngược. Thêm source_file và source_record từ đầu.

### 12.9. Dùng một function cho các schema hoàn toàn khác nhau

Function chung không có nghĩa là ép mọi nguồn vào cùng logic. Nếu schema khác nhau đáng kể, hãy viết adapter riêng cho từng nguồn rồi chuyển về schema chuẩn, hoặc dùng function khác có hợp đồng rõ.

### 12.10. Append file chưa có mapping

Tệp chưa xác định delimiter, culture hoặc format ngày phải ở trạng thái REVIEW. Không đoán rồi đưa vào Sales_All.

### 12.11. Không kiểm tra đầu ra sau khi sửa hàm

Một thay đổi nhỏ có thể làm đổi kiểu cột, tên cột hoặc thứ tự. Chạy bộ kiểm thử cho từng locale và đối soát lại tổng, số dòng, ngày theo tháng.

## 13. Quy trình triển khai function trong pipeline BI

Một quy trình vận hành có thể gồm:

1. **Xác nhận hợp đồng nguồn:** schema, delimiter, culture, date format, currency và encoding.
2. **Giữ tệp raw:** lưu theo batch hoặc chính sách lưu trữ đã thống nhất.
3. **Cập nhật cấu hình:** ánh xạ tên nguồn/tệp đến tham số function.
4. **Kiểm thử đơn tệp:** gọi function cho mỗi định dạng nguồn.
5. **Kiểm tra schema:** tệp thiếu cột phải vào nhánh lỗi.
6. **Chạy trên folder:** gọi function cho từng binary.
7. **Cách ly ngoại lệ:** lưu UnknownFiles, FailedFiles và các dòng INVALID.
8. **Append bảng thành công:** chỉ khi schema đầu ra tương thích.
9. **Đối soát:** số dòng, trạng thái parse, tổng tiền và nhóm thời gian.
10. **Nạp mô hình:** áp dụng quy tắc nghiệp vụ và kiểm soát chất lượng.
11. **Ghi phiên bản:** function version, cấu hình nguồn, thời điểm refresh và người chịu trách nhiệm.

Nếu một nguồn đổi delimiter hoặc format ngày, coi đó là thay đổi hợp đồng dữ liệu. Cập nhật cấu hình sau khi owner nguồn xác nhận và chạy lại bộ kiểm thử.

## 14. Bài tập thực hành

Dùng hai tệp Sales_VN.csv và Sales_US.csv ở mục 3. Hàm cần giữ mọi dòng, chuẩn hóa ngày/tiền theo locale và ghi lại lỗi. Chỉ amount VALID cùng status COMPLETED được tính vào KPI Giá trị đơn đủ điều kiện.

### Bài 1 — Thiết kế hợp đồng hàm

1. Nêu năm tham số đầu vào của fnCleanSalesFile.
2. Vì sao FileContent có kiểu binary?
3. Vì sao Culture và DateFormat phải là tham số?
4. Nêu ít nhất sáu cột trong đầu ra cần giữ để truy vết và kiểm tra.

### Bài 2 — Kiểm tra schema

1. Vì sao kiểm tra RequiredColumns ngay sau PromoteHeaders?
2. Nếu thiếu status, function nên làm gì?
3. Vì sao không tự tạo status = null?
4. Error.Record có thể chứa những thông tin nào giúp điều tra?

### Bài 3 — Hiểu các bước parse

1. Vì sao cần giữ order_date_raw và amount_raw?
2. date_state và amount_state có những giá trị nào?
3. Vì sao mọi nhánh parse phải trả cùng tên trường trong record?
4. source_record khác số dòng vật lý trong tệp ở điểm nào?

### Bài 4 — Gọi hàm đúng locale

Viết lời gọi function cho:

1. Sales_VN.csv: delimiter semicolon, culture vi-VN, date format dd/MM/yyyy.
2. Sales_US.csv: delimiter comma, culture en-US, date format MM/dd/yyyy.
3. Nêu kết quả parse mong đợi cho ngày 05/01/2026 ở nguồn VN và 01/05/2026 ở nguồn US.

### Bài 5 — Đối soát kết quả

1. Mỗi tệp có bao nhiêu bản ghi?
2. Mỗi tệp có bao nhiêu amount VALID và INVALID?
3. Tổng COMPLETED của một nguồn là bao nhiêu?
4. Tổng COMPLETED sau Append là bao nhiêu?
5. Vì sao hai dòng INVALID không được gán vào một tháng bất kỳ?

### Bài 6 — Thiết kế Folder.Files

Viết các bước để:

1. Đọc CSV từ thư mục.
2. Ánh xạ tên tệp đến Culture, Delimiter và DateFormat.
3. Tách file chưa có cấu hình.
4. Gọi fnCleanSalesFile cho từng file.
5. Tách file gọi hàm thành công và thất bại.
6. Append các bảng thành công.

### Bài 7 — Kiểm thử thay đổi

Một nguồn bổ sung cột sales_rep và đổi tên amount_raw thành gross_amount.

1. Bạn cần sửa những phần nào của function?
2. Có nên chỉ thêm một bước RenameColumns không?
3. Cần kiểm thử những nguồn nào trước khi triển khai?
4. Làm sao biết query downstream có bị ảnh hưởng?

### Bài 8 — Quyết định xử lý ngoại lệ

Một batch có 10 file:
- 7 file chạy thành công.
- 2 file thiếu cột status.
- 1 file chưa xác định locale.

Đề xuất trạng thái của UnknownFiles, FailedFiles và Sales_All. Nêu điều kiện trước khi công bố dashboard.

## 15. Gợi ý tự đối chiếu

### Bài 1

Năm tham số: FileContent (binary), FileName (text), Delimiter (text), Culture (text), DateFormat (text). Binary là nội dung tệp từ cột Content của Folder.Files. Culture và DateFormat thay đổi theo nguồn. Đầu ra cần giữ source_file, source_record, order_id_raw, order_id, order_date_raw, order_date, date_state, amount_raw, amount_vnd, amount_state, status_raw và status.

### Bài 2

Kiểm tra ngay sau PromoteHeaders để dừng sớm trước khi truy cập cột. Nếu thiếu status, trả Schema.Error với tên tệp và danh sách cột thiếu. Không tự tạo null vì status là trường bắt buộc. Error.Record có Reason, Message và Detail.

### Bài 3

Raw columns giữ bằng chứng đầu vào. State phân biệt NULL, EMPTY, VALID và INVALID. Record phải có cùng trường state/value/detail ở mọi nhánh để ExpandRecordColumn hoạt động ổn định. source_record đếm bản ghi CSV sau khi đọc, không phải số dòng văn bản vật lý nếu có field chứa newline.

### Bài 4

~~~powerquery
fnCleanSalesFile(
    FileBinary,
    "Sales_VN.csv",
    ";",
    "vi-VN",
    "dd/MM/yyyy"
)
~~~

~~~powerquery
fnCleanSalesFile(
    FileBinary,
    "Sales_US.csv",
    ",",
    "en-US",
    "MM/dd/yyyy"
)
~~~

05/01/2026 theo vi-VN và 01/05/2026 theo en-US đều là ngày 5 tháng 1 năm 2026.

### Bài 5

Mỗi tệp có 5 bản ghi, 4 amount VALID và 1 amount INVALID. Có 3 đơn COMPLETED hợp lệ, tổng 4.225.501,25 VND mỗi nguồn. Sau Append có 10 bản ghi, 8 amount VALID, 2 INVALID, 6 đơn COMPLETED và 8.451.002,50 VND. Ngày INVALID không có tháng đáng tin cậy nên không được tự gán kỳ.

### Bài 6

Dùng Folder.Files, lọc Extension .csv, ánh xạ prefix đã được quản lý sang tham số, tách file Culture null, gọi function với Content và tham số, dùng try để lưu ParseResult, tạo FailedFiles từ HasError = true, tạo danh sách bảng từ Value của các file thành công rồi Table.Combine. Không bỏ qua file lỗi hoặc file chưa có cấu hình.

### Bài 7

Cập nhật RequiredColumns theo tên mới, đổi tên cột nguồn sang tên raw chuẩn trước khi dùng, kiểm tra logic đầu ra, và cập nhật adapter/cấu hình nếu schema khác. Kiểm thử mọi locale và tất cả query downstream. Chạy đối soát cột, kiểu dữ liệu, tổng và số dòng trên bản sao trước khi thay pipeline.

### Bài 8

UnknownFiles có 1 file chưa mapping; FailedFiles có 2 file thiếu status; 7 file thành công có thể tạo bảng kỹ thuật Sales_All nhưng batch chưa đầy đủ. Không công bố dashboard như một lần refresh hoàn tất nếu hợp đồng yêu cầu đủ 10 file. Ghi rõ batch chưa hoàn chỉnh, yêu cầu owner xử lý 3 file ngoại lệ và chạy lại đối soát sau khi có cấu hình/sửa schema.

## Ghi nhớ để áp dụng

Một function làm sạch tốt có **hợp đồng đầu vào rõ, schema đầu ra ổn định và trạng thái lỗi có thể truy vết**. Truyền những thuộc tính thay đổi theo nguồn như delimiter, culture và date format; giữ dữ liệu raw; kiểm tra schema trước khi xử lý; parse theo từng trường; không âm thầm bỏ dòng hoặc tệp lỗi.

Trước khi dùng function trong pipeline BI, hãy xác nhận: **tham số có phản ánh đúng hợp đồng nguồn không? Các cột bắt buộc đã được kiểm tra chưa? Dữ liệu raw còn được giữ không? Lỗi parse và lỗi schema có phân biệt không? Mọi tệp đã có cấu hình chưa? Kết quả sau Append có cùng schema và đối soát được không?**

Khi những câu hỏi này được trả lời rõ ràng, một quy tắc làm sạch có thể được tái sử dụng trên nhiều tệp mà vẫn giữ được độ chính xác, khả năng bảo trì và trách nhiệm dữ liệu.
