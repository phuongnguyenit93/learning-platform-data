# Gộp thư mục báo cáo tháng và bỏ qua tệp tạm hoặc tệp đã tổng hợp

Bộ phận BI thường nhận báo cáo tháng từ nhiều chi nhánh hoặc hệ thống nguồn. Mỗi đơn vị gửi một tệp Excel theo cùng cấu trúc; cuối tháng, một người có thể tạo thêm tệp tổng hợp để xem nhanh. Trong thư mục còn có tệp nháp, bản lưu, tệp ẩn và tệp khóa tạm do Excel tạo khi workbook đang mở.

Nếu dùng Power Query để gộp mọi tệp trong thư mục mà không lọc trước, dữ liệu có thể bị nhân đôi. Ví dụ, ba tệp chi nhánh chứa chín giao dịch; tệp tổng hợp chứa lại đúng chín giao dịch đó. Nếu nạp cả bốn tệp, số dòng và doanh thu bị nhân đôi dù query không báo lỗi.

Bài học này hướng dẫn tạo quy trình **From Folder** có kiểm soát: chọn đúng thư mục và kỳ báo cáo, loại tệp tạm/ẩn/tệp tổng hợp, biến đổi từng workbook theo một hợp đồng schema, gộp dữ liệu, lưu dấu vết nguồn và đối soát trước khi phát hành.

Bài học thuộc chương **Power Query nâng cao** của mô-đun **BUSINESS_INTELLIGENCE**. Sau khi hoàn thành, người học có thể:

1. Phân biệt Folder.Contents và Folder.Files.
2. Lọc đúng kỳ, định dạng, tên file và trạng thái ẩn trước khi đọc nội dung workbook.
3. Bỏ qua tệp khóa tạm có tên bắt đầu bằng ~$; đồng thời loại tệp nháp và tệp tổng hợp theo quy ước tên an toàn.
4. Tạo function Power Query để xử lý từng workbook cùng cấu trúc.
5. Chỉ lấy đúng Excel Table cần thiết, không nhập nhầm sheet hoặc bảng tổng hợp bên trong workbook.
6. Tách file thành công và file lỗi, giữ tên file nguồn để truy vết.
7. Kiểm tra số file, số dòng, khóa giao dịch và tổng tiền sau khi gộp.

## 1. Hiểu bài toán gộp thư mục

### 1.1. Ví dụ cấu trúc thư mục

Giả sử nhóm BI nhận dữ liệu tháng 11/2026 tại:

~~~text
D:\BI\MonthlyReports\
    Sales_2026-11_CN01.xlsx
    Sales_2026-11_CN02.xlsx
    Sales_2026-11_CN03.xlsx
    Sales_2026-11_TongHop.xlsx
    ~$Sales_2026-11_CN01.xlsx
    Sales_2026-11_Draft.xlsx
    Archive\
        Sales_2026-10_CN01.xlsx
~~~

Quy ước:

- Ba file CN01, CN02, CN03 là báo cáo chi nhánh được duyệt.
- File _TongHop_ chứa dữ liệu đã cộng gộp từ ba chi nhánh.
- File bắt đầu bằng ~$ là tệp khóa tạm của Excel.
- File _Draft_ là bản nháp chưa được phê duyệt.
- Thư mục Archive chứa kỳ cũ.

Trong bài này, chỉ ba file báo cáo chi nhánh của tháng 11 được nhập. Không nhập tệp tổng hợp, tệp khóa, bản nháp hoặc kỳ tháng 10.

### 1.2. Tại sao nhập cả tệp tổng hợp gây sai?

Nếu ba file chi nhánh có tổng cộng 9 giao dịch và file TongHop chứa lại 9 giao dịch đó, kết quả gộp sai sẽ có 18 dòng. Tổng doanh thu cũng tăng gấp đôi.

| Nguồn | Số dòng giao dịch | Tổng tiền mọi trạng thái |
|---|---:|---:|
| CN01 | 3 | 380.000 VND |
| CN02 | 3 | 450.000 VND |
| CN03 | 3 | 500.000 VND |
| **Ba file chi nhánh** | **9** | **1.330.000 VND** |
| File TongHop (bản sao của ba file) | 9 | 1.330.000 VND |
| **Nếu nhập cả bốn file** | **18** | **2.660.000 VND** |

Đây là lỗi dữ liệu nguy hiểm vì Power Query có thể hoàn tất bình thường. Vấn đề nằm ở **chọn sai tập file**, không phải ở phép nối bảng.

### 1.3. Phân biệt các loại tệp cần lọc

| Loại tệp | Dấu hiệu | Xử lý |
|---|---|---|
| Báo cáo nguồn hợp lệ | Đúng kỳ, đúng đơn vị, đúng mẫu tên | Giữ |
| Tệp khóa tạm | Tên bắt đầu ~$ | Bỏ qua |
| Tệp ẩn | Thuộc tính Hidden = true | Bỏ qua nếu không có quy định riêng |
| Tệp tổng hợp | Có token _TongHop_ hoặc _Summary_ | Bỏ qua khi dữ liệu đã có trong file chi nhánh |
| Tệp nháp | Có token _Draft_ hoặc trạng thái nháp | Bỏ qua |
| Tệp kỳ cũ | Nằm ngoài kỳ hoặc sai mã tháng | Bỏ qua |
| File sai cấu trúc | Thiếu bảng/cột bắt buộc | Ghi vào danh sách lỗi, không âm thầm nhập một phần |

Không lọc bằng một từ chung chung nếu tên đó có thể xuất hiện trong file hợp lệ. Hãy thống nhất quy ước tên file với chủ dữ liệu, ví dụ Sales_YYYY-MM_CNxx.xlsx cho file nguồn và Sales_YYYY-MM_TongHop.xlsx cho file tổng hợp.

## 2. Chuẩn hóa cấu trúc file nguồn trước khi gộp

Power Query gộp nhiều file hiệu quả nhất khi chúng tuân theo một **hợp đồng dữ liệu** ổn định.

### 2.1. Quy ước Excel Table

Trong mỗi workbook chi nhánh, dữ liệu cần nằm trong Excel Table có cùng tên:

**tblSales**

Các cột bắt buộc:

| Cột | Kiểu dữ liệu | Ý nghĩa |
|---|---|---|
| OrderID | Text | Mã giao dịch duy nhất theo phạm vi đã thống nhất |
| BusinessDate | Date | Ngày nghiệp vụ |
| StoreID | Text | Mã chi nhánh |
| Category | Text | Nhóm hàng |
| AmountVND | Whole Number | Số tiền VND |
| Status | Text | PAID, CANCELLED hoặc trạng thái hợp lệ khác |

Không chỉ dựa vào vị trí cột A, B, C...; nên dùng tên trường để tránh sai khi nguồn đổi thứ tự cột. Mỗi file phải có một bảng tblSales, không có hai bảng cùng tên trong một workbook.

Nếu dùng worksheet thay cho Excel Table, cần xác định tên sheet và vị trí header thống nhất. Bài học này chọn Excel Table vì phạm vi tự mở rộng khi thêm dòng và header được lưu trong cấu trúc bảng.

### 2.2. Dữ liệu mẫu trong ba workbook

Các giao dịch dưới đây là **dữ liệu giả định để thực hành**, kỳ 01–06/11/2026, múi giờ Asia/Ho_Chi_Minh.

**Sales_2026-11_CN01.xlsx**

| OrderID | BusinessDate | StoreID | Category | AmountVND | Status |
|---|---|---|---|---:|---|
| O001 | 01/11/2026 | CN01 | Thời trang | 120.000 | PAID |
| O002 | 02/11/2026 | CN01 | Phụ kiện | 80.000 | CANCELLED |
| O003 | 03/11/2026 | CN01 | Gia dụng | 180.000 | PAID |

**Sales_2026-11_CN02.xlsx**

| OrderID | BusinessDate | StoreID | Category | AmountVND | Status |
|---|---|---|---|---:|---|
| O004 | 01/11/2026 | CN02 | Gia dụng | 200.000 | PAID |
| O005 | 02/11/2026 | CN02 | Phụ kiện | 90.000 | PAID |
| O006 | 04/11/2026 | CN02 | Thời trang | 160.000 | PAID |

**Sales_2026-11_CN03.xlsx**

| OrderID | BusinessDate | StoreID | Category | AmountVND | Status |
|---|---|---|---|---:|---|
| O007 | 03/11/2026 | CN03 | Gia dụng | 250.000 | PAID |
| O008 | 05/11/2026 | CN03 | Phụ kiện | 110.000 | PAID |
| O009 | 06/11/2026 | CN03 | Thời trang | 140.000 | PAID |

File Sales_2026-11_TongHop.xlsx chứa bản sao của cả chín dòng trên. File ~$Sales_2026-11_CN01.xlsx và Sales_2026-11_Draft.xlsx không phải nguồn được duyệt.

### 2.3. Mốc kiểm soát trước khi gộp

| Chỉ tiêu | Kết quả mong đợi |
|---|---:|
| Số file chi nhánh hợp lệ | **3** |
| Tổng số giao dịch | **9** |
| Số giao dịch PAID | **8** |
| Số giao dịch CANCELLED | **1** |
| Tổng tiền mọi trạng thái | **1.330.000 VND** |
| Doanh thu PAID | **1.250.000 VND** |
| Tiền CANCELLED | **80.000 VND** |

Đây là mốc để kiểm tra sau khi gộp. Nếu kết quả có 18 dòng hoặc 2.660.000 VND, nhiều khả năng file tổng hợp đã bị nhập thêm. Nếu chỉ có sáu dòng, hãy kiểm tra xem có một file chi nhánh bị lọc nhầm hoặc lỗi schema.

## 3. Chọn nguồn bằng Folder.Contents hoặc Folder.Files

Trong Excel, mở **Data → Get Data → From File → From Folder**, chọn thư mục báo cáo và bấm **Transform Data** để vào Power Query Editor.

Có hai hàm M thường dùng:

| Hàm | Phạm vi | Khi nào dùng |
|---|---|---|
| Folder.Contents(path) | Các mục trực tiếp trong một thư mục | Chỉ lấy file ở thư mục kỳ hiện tại |
| Folder.Files(path) | File trong thư mục và các thư mục con | Cần quét cấu trúc thư mục nhiều tầng |

Với ví dụ này, dùng Folder.Contents để không tự động quét Archive. Nếu dùng Folder.Files, cần lọc thêm Folder Path hoặc quy tắc thư mục để loại các bản lưu cũ.

### 3.1. Xem metadata trước khi mở nội dung

Kết quả Folder.Contents thường có các trường như:

- **Name:** tên file hoặc thư mục.
- **Extension:** phần mở rộng.
- **Date accessed / modified / created:** mốc thời gian hệ thống file.
- **Attributes:** thuộc tính như Hidden hoặc Directory.
- **Content:** binary của file.

Trước tiên hãy lọc trên metadata. Chỉ sau khi đã chọn đúng file mới đọc cột Content bằng Excel.Workbook. Điều này giảm số workbook phải mở và làm rõ lý do file nào được chọn.

### 3.2. Không nhầm ngày sửa file với kỳ dữ liệu

Date modified cho biết thời điểm file được sửa trên hệ thống file. Nó không chứng minh file chứa dữ liệu đầy đủ đến ngày đó. Kỳ báo cáo phải lấy từ tên file đã quy ước, trường metadata hoặc xác nhận của chủ nguồn; không suy ra từ Date modified.
## 4. Lọc tệp trước khi đọc nội dung

Trong Power Query Editor, nên lọc theo thứ tự:

1. Loại các mục là thư mục nếu chỉ muốn file trực tiếp.
2. Giữ phần mở rộng được chấp nhận, ví dụ .xlsx và .xlsm.
3. Loại file có thuộc tính Hidden.
4. Loại file khóa bắt đầu bằng ~$.
5. Chỉ giữ file có prefix kỳ báo cáo cần nhập.
6. Loại token tên file dành cho TongHop, Summary, Draft hoặc bản không được duyệt.
7. Sau đó mới gọi Excel.Workbook trên cột Content.

Lọc trước khi mở binary giúp tránh đọc các workbook không liên quan và giảm thời gian refresh.

### 4.1. M code tạo danh sách file hợp lệ

Tạo một Blank Query, đặt tên **qMonthlyFiles_Filtered**, mở Advanced Editor và dùng mẫu:

~~~powerquery
let
    FolderPath = "D:\BI\MonthlyReports",
    ReportMonth = "2026-11",
    FilePrefix = "sales_" & ReportMonth & "_",

    Source = Folder.Contents(FolderPath),

    FilesOnly = Table.SelectRows(
        Source,
        each [Attributes]?[Directory]? <> true
    ),

    ExcelOnly = Table.SelectRows(
        FilesOnly,
        each List.Contains(
            {".xlsx", ".xlsm"},
            Text.Lower([Extension])
        )
    ),

    VisibleOnly = Table.SelectRows(
        ExcelOnly,
        each [Attributes]?[Hidden]? <> true
    ),

    ApprovedNamesOnly = Table.SelectRows(
        VisibleOnly,
        each
            let
                FileName = Text.Lower([Name])
            in
                Text.StartsWith(FileName, FilePrefix)
                and not Text.StartsWith(FileName, "~$")
                and not Text.Contains(FileName, "_tonghop")
                and not Text.Contains(FileName, "_summary")
                and not Text.Contains(FileName, "_draft")
    ),

    KeepMetadata = Table.SelectColumns(
        ApprovedNamesOnly,
        {
            "Name",
            "Extension",
            "Folder Path",
            "Date modified",
            "Content"
        }
    )
in
    KeepMetadata
~~~

Với bộ mẫu, qMonthlyFiles_Filtered chỉ còn:

| Name | Kết quả |
|---|---|
| Sales_2026-11_CN01.xlsx | Giữ |
| Sales_2026-11_CN02.xlsx | Giữ |
| Sales_2026-11_CN03.xlsx | Giữ |
| Sales_2026-11_TongHop.xlsx | Loại bởi token _tonghop |
| ~$Sales_2026-11_CN01.xlsx | Loại bởi prefix ~$ và không khớp quy ước tên |
| Sales_2026-11_Draft.xlsx | Loại bởi token _draft |

Số file hợp lệ phải là **3**.

### 4.2. Dùng tham số cho thư mục và kỳ

Trong triển khai thật, không nên sửa chuỗi đường dẫn và kỳ trong M code mỗi tháng. Tạo hai Parameter trong Power Query:

- **pFolderPath:** kiểu Text, ví dụ D:\BI\MonthlyReports.
- **pReportMonth:** kiểu Text, ví dụ 2026-11.

Sau đó thay các dòng khai báo trong query bằng:

~~~powerquery
FolderPath = pFolderPath,
ReportMonth = pReportMonth,
FilePrefix = "sales_" & ReportMonth & "_",
~~~

Khi chuyển sang kỳ mới, chỉ thay pReportMonth sau khi xác nhận các file thuộc kỳ đó đã đầy đủ.

### 4.3. Lọc theo quy ước tên, không đoán theo từ khóa tùy tiện

Điều kiện contains "_summary" phù hợp khi nhóm đã thống nhất token này chỉ dành cho file tổng hợp. Nếu tên file hợp lệ có thể chứa từ Summary, điều kiện đó sẽ loại nhầm nguồn.

Các phương án chắc chắn hơn:

- Quy định tên file nguồn và file tổng hợp khác prefix.
- Đưa file tổng hợp sang thư mục Output riêng.
- Dùng bảng manifest có cột FileRole = SOURCE / CONSOLIDATED / DRAFT.
- Chỉ chọn danh sách file được phê duyệt trong một kỳ.

Không dùng ngày sửa file để chọn “file mới nhất” nếu không có quy tắc xử lý phiên bản. Hai file cùng chi nhánh có thể là bản nháp mới hơn và bản duyệt cũ hơn.

### 4.4. Khi cần quét cả thư mục con

Nếu dùng Folder.Files, Power Query sẽ đi xuống cả các thư mục con. Có thể gây nhập nhầm file trong Archive, Backup hoặc Output.

Có hai cách kiểm soát:

- Dùng Folder.Contents nếu chỉ cần file trực tiếp trong một thư mục.
- Nếu cần Folder.Files, lọc Folder Path để chỉ lấy đúng nhánh được phép, hoặc loại các đường dẫn chứa Archive, Backup, Output.

Chỉ dùng Folder.Files khi có nhu cầu quét nhiều tầng rõ ràng. Không quét toàn bộ thư mục gốc ổ đĩa hoặc thư mục đồng bộ rộng nếu không cần thiết.

## 5. Tạo function biến đổi một workbook

Sau khi lọc file, mỗi dòng có cột Content chứa binary của workbook. Thay vì viết thao tác Excel.Workbook lặp lại cho từng file, tạo một **function** để đọc đúng bảng dữ liệu và kiểm tra schema.

### 5.1. Tạo function fxTransformMonthlyFile

Trong Power Query:

1. Chọn **New Source → Blank Query**.
2. Đổi tên query thành **fxTransformMonthlyFile**.
3. Mở Advanced Editor.
4. Thay nội dung bằng function sau.

~~~powerquery
(fileContent as binary, sourceFile as text) as table =>
let
    WorkbookObjects = Excel.Workbook(
        fileContent,
        null,
        true
    ),

    SalesTables = Table.SelectRows(
        WorkbookObjects,
        each [Kind] = "Table" and [Item] = "tblSales"
    ),

    SalesData =
        if Table.RowCount(SalesTables) = 1 then
            SalesTables{0}[Data]
        else
            error Error.Record(
                "SourceSchema.Error",
                "Expected exactly one Excel Table named tblSales.",
                [
                    File = sourceFile,
                    MatchCount = Table.RowCount(SalesTables)
                ]
            ),

    RequiredColumns = {
        "OrderID",
        "BusinessDate",
        "StoreID",
        "Category",
        "AmountVND",
        "Status"
    },

    MissingColumns = List.Difference(
        RequiredColumns,
        Table.ColumnNames(SalesData)
    ),

    ValidatedData =
        if List.Count(MissingColumns) = 0 then
            SalesData
        else
            error Error.Record(
                "SourceSchema.Error",
                "Required columns are missing.",
                [
                    File = sourceFile,
                    MissingColumns = MissingColumns
                ]
            ),

    WithSourceFile =
        if List.Contains(Table.ColumnNames(ValidatedData), "SourceFile") then
            error Error.Record(
                "SourceSchema.Error",
                "Source contains the reserved metadata column SourceFile.",
                [File = sourceFile]
            )
        else
            Table.AddColumn(
                ValidatedData,
                "SourceFile",
                each sourceFile,
                type text
            )
in
    WithSourceFile
~~~

Function này:

- Mở workbook từ binary.
- Chỉ tìm object có Kind = Table và Item = tblSales.
- Yêu cầu đúng một bảng tblSales.
- Kiểm tra sáu trường bắt buộc.
- Báo lỗi có tên file nếu bảng hoặc cột bắt buộc bị thiếu.
- Thêm SourceFile để truy vết từng giao dịch sau khi gộp.

Vì dữ liệu lấy từ Excel Table, header đã được nhận diện trong cấu trúc bảng. Không Promote Headers lần nữa; thao tác đó có thể biến dòng giao dịch đầu tiên thành tiêu đề.

### 5.2. Nếu nguồn là worksheet thay vì Excel Table

Nếu workbook dùng một worksheet tên RawData, cần lọc object theo Kind = Sheet và Item = RawData, sau đó mới xử lý Data:

~~~powerquery
Sheets = Table.SelectRows(
    WorkbookObjects,
    each [Kind] = "Sheet" and [Item] = "RawData"
),
RawSheet =
    if Table.RowCount(Sheets) = 1 then
        Sheets{0}[Data]
    else
        error "Expected exactly one sheet named RawData",
Promoted = Table.PromoteHeaders(
    RawSheet,
    [PromoteAllScalars=true]
)
~~~

Chỉ dùng PromoteHeaders khi Data thực sự bắt đầu bằng một hàng tiêu đề. Nếu worksheet có tiêu đề báo cáo ở các hàng đầu, ghi chú hoặc dòng tổng cộng, cần loại/chuẩn hóa các hàng đó theo quy tắc rõ ràng trước khi PromoteHeaders.

### 5.3. Vì sao cần kiểm tra schema trong function?

Nếu một file bị đổi tên cột AmountVND thành Revenue, thao tác mở workbook vẫn có thể thành công. Lỗi chỉ xuất hiện ở bước sau khi query cố truy cập AmountVND, hoặc tệ hơn, một cột null được tạo ra khi Combine.

Kiểm tra trong function giúp xác định chính xác file gây lỗi. Giữ lỗi có tên file giúp người vận hành yêu cầu đúng chi nhánh gửi lại báo cáo.

## 6. Gọi function cho từng file và gộp dữ liệu

### 6.1. Tạo query qMonthlyFiles_Attempt

Tạo một Blank Query, đặt tên **qMonthlyFiles_Attempt**:

~~~powerquery
let
    Source = qMonthlyFiles_Filtered,

    WithAttempt = Table.AddColumn(
        Source,
        "Attempt",
        each try fxTransformMonthlyFile(
            [Content],
            [Name]
        )
    )
in
    WithAttempt
~~~

Mỗi dòng trong Attempt chứa một record kết quả của try:

- HasError = false và Value chứa bảng đã biến đổi nếu thành công.
- HasError = true và Error chứa thông tin lỗi nếu function thất bại.

Đặt qMonthlyFiles_Attempt ở chế độ **Connection Only** vì đây là query trung gian chứa binary và record lỗi; không cần nạp toàn bộ vào worksheet.

### 6.2. Tạo query qMonthlySales_Combined

Tạo query tham chiếu từ qMonthlyFiles_Attempt, đặt tên **qMonthlySales_Combined**:

~~~powerquery
let
    Source = qMonthlyFiles_Attempt,

    SuccessfulFiles = Table.SelectRows(
        Source,
        each [Attempt][HasError] = false
    ),

    TransformedTables = List.Transform(
        SuccessfulFiles[Attempt],
        each _[Value]
    ),

    Combined =
        if List.Count(TransformedTables) = 0 then
            error "No valid monthly workbook was found."
        else
            Table.Combine(TransformedTables),

    Typed = Table.TransformColumnTypes(
        Combined,
        {
            {"OrderID", type text},
            {"BusinessDate", type date},
            {"StoreID", type text},
            {"Category", type text},
            {"AmountVND", Int64.Type},
            {"Status", type text},
            {"SourceFile", type text}
        },
        "vi-VN"
    ),

    FileCheckStatus = qMonthlyFileControl{0}[FileCheckStatus],
    GuardedOutput =
        if FileCheckStatus = "PASS" then
            Typed
        else
            error "File control failed. Review qMonthlyFileControl and qMonthlyFiles_Errors."
in
    GuardedOutput
~~~

Table.Combine nối các bảng thành một bảng. Cột SourceFile cho biết mỗi dòng đến từ workbook nào. Nếu một file có thêm cột, Table.Combine có thể tạo hợp của các cột và điền null cho file không có trường đó; vì vậy schema cần được kiểm soát trước khi nạp.

### 6.3. Tạo query qMonthlyFiles_Errors

Tạo một query tham chiếu khác từ qMonthlyFiles_Attempt:

~~~powerquery
let
    Source = qMonthlyFiles_Attempt,

    FailedFiles = Table.SelectRows(
        Source,
        each [Attempt][HasError] = true
    ),

    AddErrorMessage = Table.AddColumn(
        FailedFiles,
        "ErrorMessage",
        each [Attempt][Error][Message],
        type text
    ),

    KeepErrorDetails = Table.SelectColumns(
        AddErrorMessage,
        {
            "Name",
            "Folder Path",
            "Date modified",
            "ErrorMessage"
        }
    )
in
    KeepErrorDetails
~~~

Query này tạo danh sách file không xử lý được. Ví dụ một file thiếu tblSales hoặc thiếu cột Status sẽ xuất hiện với tên file và thông báo lỗi tương ứng.

Không xóa các dòng lỗi khỏi danh sách để làm query tổng hợp trông sạch hơn. Nếu chỉ hai trong ba chi nhánh được đọc, doanh thu tổng có thể thiếu một phần nhưng vẫn có vẻ hợp lệ.

### 6.4. Kiểm tra số file được chọn và số file lỗi

Với bộ mẫu, cần có đúng ba file được chọn và không có file lỗi. Có thể tạo query kiểm soát:

~~~powerquery
let
    SelectedFileCount = Table.RowCount(qMonthlyFiles_Attempt),
    FailedFileCount = Table.RowCount(qMonthlyFiles_Errors),
    ExpectedFileCount = 3,

    Status =
        if SelectedFileCount <> ExpectedFileCount then
            "BLOCK"
        else if FailedFileCount > 0 then
            "BLOCK"
        else
            "PASS",

    Result = #table(
        type table [
            SelectedFiles = Int64.Type,
            ExpectedFiles = Int64.Type,
            FailedFiles = Int64.Type,
            FileCheckStatus = text
        ],
        {
            {
                SelectedFileCount,
                ExpectedFileCount,
                FailedFileCount,
                Status
            }
        }
    )
in
    Result
~~~

Đặt tên query là **qMonthlyFileControl**. Nếu số file thực tế thay đổi theo số chi nhánh, ExpectedFileCount nên lấy từ danh sách chi nhánh được duyệt hoặc manifest thay vì hardcode số 3.

## 7. Dùng Combine Files wizard sau khi lọc

Power Query có nút **Combine Files** để tự tạo function và các query phụ trợ. Đây là cách nhanh khi các workbook có cấu trúc giống nhau.

### 7.1. Thứ tự thao tác an toàn

1. Mở From Folder và chọn **Transform Data**.
2. Hoàn tất các bước lọc ở mục 4: extension, Hidden, tệp khóa có tên bắt đầu bằng ~$; kỳ báo cáo và token tên file.
3. Kiểm tra danh sách chỉ còn đúng ba workbook chi nhánh.
4. Chọn biểu tượng Combine ở cột Content hoặc chọn **Combine Files**.
5. Chọn một workbook chi nhánh hợp lệ làm **Sample File**.
6. Chọn đúng object tblSales nếu wizard hỏi bảng hoặc sheet.
7. Xác nhận preview có đúng cột và đúng dòng dữ liệu.
8. Hoàn tất wizard, sau đó kiểm tra các query phụ trợ được sinh ra.

Không bấm Combine Files trên danh sách chưa lọc. Nếu sample file là TongHop hoặc Draft, các bước được tạo từ file đó có thể không phù hợp với báo cáo chi nhánh.

### 7.2. Các query phụ trợ thường được tạo

Tùy phiên bản Excel/Power BI, Power Query thường tạo các thành phần có tên gần như:

- **Sample File:** file được dùng làm mẫu.
- **Transform Sample File:** các bước biến đổi áp dụng cho một workbook mẫu.
- **Transform File:** function nhận binary và trả về bảng.
- **Parameter:** tham số binary trỏ đến sample file.
- **Main query:** gọi function cho từng dòng file và mở rộng dữ liệu.

Tên có thể khác theo phiên bản hoặc tên query. Hãy xem **Query Dependencies** để hiểu mối quan hệ giữa các query.

### 7.3. Kiểm tra các bước wizard sinh ra

Mở Transform Sample File và xác minh:

- Chọn đúng Kind = Table, Item = tblSales.
- Không chọn sheet tổng hợp hoặc object khác cùng workbook.
- Không Promote Headers hai lần khi nguồn là Excel Table.
- Các bước Changed Type dùng đúng kiểu và locale.
- Không có bước Remove Top Rows/Filtered Rows loại nhầm giao dịch.
- Function vẫn giữ metadata Source.Name hoặc SourceFile.

Wizard tạo khung tự động; người làm BI vẫn phải kiểm tra từng bước. Không coi preview của một sample file là bằng chứng tất cả file còn lại có cùng schema.

### 7.4. Giữ tên file nguồn khi mở rộng dữ liệu

Khi dùng wizard, thường có cột Name hoặc Source.Name trước khi mở rộng cột Data. Đổi tên thành SourceFile và giữ lại trong bảng cuối.

Ví dụ:

| OrderID | StoreID | AmountVND | SourceFile |
|---|---|---:|---|
| O001 | CN01 | 120.000 | Sales_2026-11_CN01.xlsx |
| O004 | CN02 | 200.000 | Sales_2026-11_CN02.xlsx |
| O007 | CN03 | 250.000 | Sales_2026-11_CN03.xlsx |

Khi có dòng bất thường, SourceFile giúp xác định chi nhánh cần kiểm tra. Nếu xóa tên file quá sớm, việc truy tìm nguồn gốc giao dịch sẽ khó hơn.

## 8. Kiểm tra kết quả gộp và phát hiện dữ liệu trùng

Sau khi qMonthlySales_Combined được tạo, cần kiểm tra số dòng, số file, khóa giao dịch, trạng thái và tổng tiền.

### 8.1. Mốc kết quả sau gộp

Với ba workbook mẫu:

| Chỉ tiêu | Kết quả |
|---|---:|
| Số file nguồn | **3** |
| Tổng dòng | **9** |
| Số dòng PAID | **8** |
| Số dòng CANCELLED | **1** |
| Tổng tiền mọi trạng thái | **1.330.000 VND** |
| Tổng tiền PAID | **1.250.000 VND** |

Có thể tạo query tham chiếu **qMonthlySales_Paid**:

~~~powerquery
let
    Source = qMonthlySales_Combined,
    PaidRows = Table.SelectRows(
        Source,
        each [Status] = "PAID"
    )
in
    PaidRows
~~~

Kết quả PAID có 8 dòng và tổng AmountVND là 1.250.000 VND. Dòng CANCELLED vẫn nằm trong bảng gộp nguồn; chỉ bị loại khỏi query KPI PAID.

### 8.2. Tổng hợp theo chi nhánh

~~~powerquery
let
    Source = qMonthlySales_Paid,
    ByStore = Table.Group(
        Source,
        {"StoreID"},
        {
            {"PaidRows", each Table.RowCount(_), Int64.Type},
            {"PaidVND", each List.Sum([AmountVND]), Int64.Type}
        }
    )
in
    ByStore
~~~

Kết quả:

| StoreID | PaidRows | PaidVND |
|---|---:|---:|
| CN01 | **2** | **300.000** |
| CN02 | **3** | **450.000** |
| CN03 | **3** | **500.000** |
| **Tổng** | **8** | **1.250.000** |

Tổng theo chi nhánh phải bằng tổng PaidVND ở bảng PAID.

### 8.3. Phát hiện OrderID trùng

Nếu OrderID duy nhất trên toàn tập dữ liệu, tạo query kiểm tra:

~~~powerquery
let
    Source = qMonthlySales_Combined,
    GroupedOrders = Table.Group(
        Source,
        {"OrderID"},
        {
            {"RowCount", each Table.RowCount(_), Int64.Type},
            {
                "SourceFiles",
                each Text.Combine(
                    List.Distinct([SourceFile]),
                    ", "
                ),
                type text
            }
        }
    ),
    Duplicates = Table.SelectRows(
        GroupedOrders,
        each [RowCount] > 1
    )
in
    Duplicates
~~~

Với bộ mẫu, query Duplicates phải rỗng. Nếu nhập thêm TongHop, mỗi OrderID có thể xuất hiện hai lần và danh sách duplicate sẽ chỉ ra các file liên quan.

Nếu OrderID chỉ duy nhất trong từng chi nhánh, dùng khóa ghép StoreID + OrderID để kiểm tra. Xác định grain và phạm vi khóa từ nghiệp vụ trước khi kết luận duplicate.

Không dùng Remove Duplicates để chữa việc nhập nhầm file tổng hợp. Nếu hai bản ghi cùng OrderID có AmountVND hoặc Status khác nhau, việc giữ một dòng tùy ý có thể làm mất giao dịch hợp lệ. Hãy sửa quy tắc chọn file ở nguồn.

### 8.4. Kiểm tra file thiếu hoặc file bị chọn nhầm

Số file được chọn cần khớp danh sách chi nhánh dự kiến. Ngoài SelectedFiles và FailedFiles, có thể tạo manifest:

| ReportMonth | StoreID | ExpectedFileName | Required |
|---|---|---|---|
| 2026-11 | CN01 | Sales_2026-11_CN01.xlsx | Yes |
| 2026-11 | CN02 | Sales_2026-11_CN02.xlsx | Yes |
| 2026-11 | CN03 | Sales_2026-11_CN03.xlsx | Yes |

So sánh danh sách file thực tế với manifest để phát hiện:

- Thiếu file của một chi nhánh.
- Có hai phiên bản của cùng một chi nhánh.
- Sai kỳ báo cáo.
- File Draft được đặt tên giống file nguồn.
- File tổng hợp nằm trong tập được chọn.

Đếm đúng ba file là cần thiết nhưng chưa đủ; cần xác nhận đúng ba **đơn vị nguồn**.
## 9. Tổ chức thư mục và vận hành refresh an toàn

Một quy trình From Folder bền vững bắt đầu từ cách tổ chức file trước khi Power Query đọc chúng.

### 9.1. Tách thư mục nhận nguồn, đầu ra và lưu trữ

Cấu trúc gợi ý:

~~~text
D:\BI\
    Incoming\
        2026-11\
            Sales_2026-11_CN01.xlsx
            Sales_2026-11_CN02.xlsx
            Sales_2026-11_CN03.xlsx
    Output\
        Sales_2026-11_TongHop.xlsx
    Archive\
        2026-10\
        2026-09\
~~~

Query chỉ trỏ đến Incoming\2026-11. File tổng hợp được lưu ở Output; các kỳ đã khóa được chuyển sang Archive. Cách tách này giảm rủi ro query tự nhập lại output của chính nó hoặc dữ liệu cũ.

Nếu buộc phải để tất cả trong một thư mục, phải có quy tắc tên và bộ lọc rõ ràng. Không dựa vào người vận hành nhớ xóa file tổng hợp trước mỗi lần Refresh.

### 9.2. Chỉ đưa file vào Incoming khi đã hoàn tất

Tệp khóa ~$ giúp nhận biết một số workbook Excel đang mở, nhưng không phải cơ chế xác nhận file đã được tải lên hoặc ghi xong. Với file gửi qua email, đồng bộ đám mây hoặc sao chép từ mạng:

1. Người gửi tạo file ở thư mục tạm.
2. Kiểm tra file mở được, đủ dữ liệu và đúng kỳ.
3. Sau khi hoàn tất, chuyển file vào Incoming bằng tên chính thức.
4. Không ghi đè file đang được Power Query đọc.
5. Ghi nhận người gửi và thời điểm nhận.

Nếu file đang được đồng bộ dở dang, Power Query có thể đọc một file chưa hoàn chỉnh. Cần quy trình bàn giao file hoàn tất, không chỉ lọc ~$.

### 9.3. Xử lý nhiều phiên bản của cùng chi nhánh

Ví dụ thư mục có:

- Sales_2026-11_CN01.xlsx
- Sales_2026-11_CN01_v2.xlsx
- Sales_2026-11_CN01_Final.xlsx

Không nên nhập cả ba. Cần thống nhất cách quản lý phiên bản:

- Dùng một tên chính thức duy nhất sau khi phê duyệt.
- Hoặc dùng manifest ghi Version, ApprovedAt và IsCurrent.
- Lưu bản cũ trong Archive hoặc thư mục riêng.
- Chỉ một file được chọn cho mỗi ReportMonth + StoreID.

Không chọn file có Date modified mới nhất nếu chưa xác minh đó là bản đã duyệt; một bản nháp có thể được sửa sau bản chính thức.

### 9.4. Refresh và xác nhận kết quả

Khi làm mới:

1. Kiểm tra các file nguồn đã được bàn giao đủ.
2. Mở workbook báo cáo và chọn **Data → Refresh All**.
3. Kiểm tra qMonthlyFileControl có FileCheckStatus = PASS.
4. Kiểm tra qMonthlyFiles_Errors không có file lỗi.
5. Kiểm tra số dòng và tổng tiền trong qMonthlySales_Combined.
6. Kiểm tra query PAID, PivotTable và dashboard phụ thuộc.
7. Ghi thời điểm refresh và kỳ nguồn đã xác nhận.

Nếu dùng Power BI Service với thư mục nội bộ/on-premises, cần cấu hình data source credentials và gateway phù hợp. Refresh trong Power BI Desktop thành công không tự chứng minh scheduled refresh trên Service đã được cấu hình.

### 9.5. Metadata cần giữ sau mỗi lần refresh

Bảng kiểm soát báo cáo nên ghi:

| Trường | Ý nghĩa |
|---|---|
| ReportMonth | Kỳ báo cáo, ví dụ 2026-11 |
| ExpectedFiles | Số file nguồn theo manifest |
| SelectedFiles | Số file được bộ lọc chọn |
| FailedFiles | Số file function không xử lý được |
| InputRows | Tổng dòng sau khi gộp |
| PaidRows | Số giao dịch PAID |
| PaidVND | Tổng doanh thu PAID |
| SourceFiles | Danh sách hoặc mã các file nguồn |
| RefreshCompletedAt | Thời điểm refresh hoàn tất |
| FileCheckStatus | PASS / BLOCK |

RefreshCompletedAt là thời điểm query hoàn tất; nó không thay thế ReportMonth hoặc xác nhận rằng tất cả chi nhánh đã gửi đủ dữ liệu.

## 10. Tối ưu hiệu năng và độ tin cậy

### 10.1. Lọc metadata trước khi gọi function

Thứ tự có ảnh hưởng trực tiếp đến hiệu năng:

- Lọc thư mục/kỳ.
- Lọc extension.
- Lọc Hidden và file khóa.
- Lọc tên file.
- Chỉ sau đó mới gọi Excel.Workbook.

Nếu mở 100 workbook rồi mới loại 90 file tổng hợp/nháp, refresh tốn thời gian đọc binary không cần thiết.

### 10.2. Chỉ đọc object cần thiết

Trong function, chọn đúng Kind = Table và Item = tblSales. Tránh mở rộng toàn bộ sheet, named range và table trong workbook nếu chỉ cần một bảng.

Nếu file có nhiều bảng nghiệp vụ, tạo function riêng hoặc quy tắc chọn rõ ràng cho từng bảng. Không Combine tất cả object chỉ vì cùng nằm trong workbook.

### 10.3. Hạn chế dữ liệu không cần thiết

Sau khi đã xác nhận schema và giữ SourceFile, chỉ giữ các trường cần thiết cho báo cáo. Không xóa trường khóa hoặc trường dùng đối soát quá sớm.

Với file rất lớn, cân nhắc:

- Lọc kỳ và trạng thái ở nguồn nếu điều đó không làm mất dữ liệu kiểm toán.
- Chỉ đọc các cột cần thiết sau khi xác minh schema.
- Chuyển dữ liệu lịch sử lớn sang Data Warehouse/Lakehouse.
- Dùng incremental refresh khi nền tảng và nguồn hỗ trợ phù hợp.
- Tách staging và curated query, tắt load cho query trung gian.

Không thêm Table.Buffer theo thói quen. Buffer có thể tăng tiêu thụ bộ nhớ và không cải thiện mọi query; chỉ dùng khi đã đo được vấn đề đánh giá lặp và hiểu tác động.

### 10.4. Theo dõi thay đổi schema

Khi một chi nhánh thêm cột DiscountRate hoặc đổi StoreID thành Branch, function cần phát hiện thay đổi. Có thể chấp nhận cột mới nếu không ảnh hưởng mô hình; nhưng trường bắt buộc đổi tên phải được xác minh và cập nhật mapping.

Không dùng MissingField.Ignore để bỏ qua lỗi thiếu OrderID, BusinessDate, StoreID, AmountVND hoặc Status. Nếu một trường bắt buộc biến mất, file đó phải được đưa vào qMonthlyFiles_Errors.

### 10.5. Quyền truy cập và bảo vệ dữ liệu

Folder connector dùng quyền của tài khoản đang refresh. Người vận hành cần có quyền đọc thư mục và file nguồn. Nếu file chứa dữ liệu nhạy cảm, hạn chế quyền truy cập thư mục, workbook đầu ra và người được phép refresh.

Không cấp quyền rộng cho cả thư mục chỉ để một báo cáo chạy. Dùng thư mục nguồn đã lọc theo nhu cầu BI và tuân thủ chính sách chia sẻ của tổ chức.

## 11. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không có file sau bộ lọc | Sai FolderPath, ReportMonth hoặc prefix | Kiểm tra đường dẫn và tên file thực tế |
| File ~$ vẫn xuất hiện | Bộ lọc tên hoặc extension chưa đúng | Loại tên bắt đầu ~$ trước khi gọi function |
| File TongHop bị nhập | Token tên không đúng quy ước hoặc file nằm trong thư mục nguồn | Tách Output folder và cập nhật bộ lọc |
| File Draft được nhập | Tên không tuân theo quy ước hoặc manifest không kiểm tra trạng thái | Bổ sung token Draft hoặc manifest phê duyệt |
| Function báo thiếu tblSales | File dùng tên table khác hoặc chỉ có worksheet | Xác minh workbook; chuẩn hóa tên table hoặc viết nhánh xử lý sheet riêng |
| Thiếu cột bắt buộc | Schema drift | Yêu cầu nguồn sửa; cập nhật mapping sau khi duyệt |
| Một file lỗi làm thiếu dữ liệu | Chỉ xem bảng Combined mà không xem Errors/Control | Kiểm tra qMonthlyFiles_Errors và qMonthlyFileControl |
| Số dòng gấp đôi | Nhập file tổng hợp hoặc nhiều version cùng chi nhánh | Kiểm tra SourceFile, manifest và khóa OrderID |
| Số dòng ít hơn dự kiến | Thiếu file, file bị lọc nhầm hoặc function không đọc đúng table | So ExpectedFiles, SelectedFiles và danh sách lỗi |
| Ngày/số tiền báo Error | Kiểu dữ liệu hoặc locale không đồng nhất | Dùng Using Locale và giữ raw để xử lý |
| Refresh chậm | Quét nhiều thư mục con, mở nhiều workbook không cần thiết | Dùng Folder.Contents hoặc lọc Folder Path và metadata trước |
| Refresh Desktop chạy, Service thất bại | Credentials/gateway hoặc đường dẫn không khả dụng | Kiểm tra cấu hình nguồn dữ liệu trên Service |

### 11.1. Trình tự cô lập lỗi

1. Kiểm tra đường dẫn và danh sách file thô từ Folder.Contents.
2. Kiểm tra danh sách sau từng bộ lọc metadata.
3. Kiểm tra số file được chọn và tên từng file.
4. Kiểm tra qMonthlyFiles_Errors.
5. Mở một file lỗi và kiểm tra table/schema.
6. Kiểm tra qMonthlySales_Combined, SourceFile và số dòng.
7. Đối soát khóa, Status và tổng AmountVND.

Không sửa function trước khi biết file nào bị lỗi và lỗi nằm ở bước nào.

## 12. Checklist nghiệm thu và điều kiện phát hành

### 12.1. Checklist nguồn và bộ lọc

- [ ] FolderPath trỏ đúng thư mục Incoming.
- [ ] ReportMonth đúng kỳ cần xử lý.
- [ ] Chỉ giữ extension được phê duyệt.
- [ ] Loại thư mục con không thuộc phạm vi, file Hidden và file ~$.
- [ ] Loại TongHop, Summary, Draft và file không được duyệt.
- [ ] Số file chọn khớp manifest hoặc danh sách chi nhánh.
- [ ] Không có hai phiên bản cùng một chi nhánh.

### 12.2. Checklist function và dữ liệu

- [ ] Mỗi workbook có đúng một table tblSales.
- [ ] Sáu cột bắt buộc tồn tại.
- [ ] Không Promote Headers hai lần với Excel Table.
- [ ] SourceFile được giữ trong kết quả.
- [ ] qMonthlyFiles_Errors được kiểm tra.
- [ ] qMonthlyFileControl có FileCheckStatus = PASS.
- [ ] Không có OrderID trùng ngoài quy tắc nghiệp vụ.
- [ ] Ngày, số tiền và trạng thái được chuyển đúng kiểu.

### 12.3. Mốc kiểm soát bộ mẫu

| Chỉ tiêu | Giá trị |
|---|---:|
| SelectedFiles | **3** |
| FailedFiles | **0** |
| InputRows | **9** |
| PaidRows | **8** |
| CancelledRows | **1** |
| AllStatusAmount | **1.330.000 VND** |
| PaidVND | **1.250.000 VND** |
| CN01 PaidVND | **300.000 VND** |
| CN02 PaidVND | **450.000 VND** |
| CN03 PaidVND | **500.000 VND** |

### 12.4. Trạng thái phát hành

- **PASS:** đúng tập file, đủ số đơn vị nguồn, không có file lỗi, schema đạt, không có duplicate bất thường và tổng kiểm soát khớp.
- **PROVISIONAL:** một nguồn chưa xác nhận nhưng được chính sách cho phép phát hành sơ bộ; phải ghi rõ chi nhánh/kỳ thiếu và phạm vi ảnh hưởng.
- **BLOCK:** sai kỳ, thiếu file bắt buộc, file lỗi, có file tổng hợp bị nhập, schema không đạt hoặc số dòng/tổng tiền chưa đối soát.

Không phát hành chỉ vì nút Refresh All không báo lỗi. Bảng qMonthlyFileControl và các mốc số liệu phải đạt trước khi công bố.
## 13. Bài tập thực hành

Dùng cấu trúc thư mục và bộ dữ liệu ở mục 1–2. Các bài tập độc lập, trừ khi đề bài nói rõ đang xét cùng một tình huống.

### Bài 1 — Chọn đúng phạm vi thư mục

Một thư mục có file tháng 11, thư mục con Archive và file tổng hợp trong Output.

1. Khi nào nên dùng Folder.Contents?
2. Khi nào cần Folder.Files?
3. Nếu dùng Folder.Files, cần lọc gì để không nhập Archive?
4. Vì sao Date modified không đủ để xác định kỳ báo cáo?

### Bài 2 — Lọc tệp theo metadata

Danh sách có:

- Sales_2026-11_CN01.xlsx
- Sales_2026-11_CN02.xlsx
- Sales_2026-11_CN03.xlsx
- Sales_2026-11_TongHop.xlsx
- ~$Sales_2026-11_CN01.xlsx
- Sales_2026-11_Draft.xlsx
- Sales_2026-10_CN01.xlsx

1. Nêu bộ lọc để chỉ giữ ba file nguồn tháng 11.
2. Viết điều kiện loại tệp khóa, tệp tổng hợp và tệp nháp.
3. Vì sao cần lọc trước khi gọi Excel.Workbook?
4. Nếu tên file hợp lệ có chứa từ Summary thì cần làm gì?

### Bài 3 — Kiểm tra hợp đồng dữ liệu

Mỗi workbook cần có table tblSales với sáu cột bắt buộc. File CN02 bị đổi tên AmountVND thành Revenue.

1. Function nên xử lý file CN02 như thế nào?
2. Vì sao không nên dùng MissingField.Ignore cho AmountVND?
3. Nên ghi thông tin gì trong qMonthlyFiles_Errors?
4. Có nên tiếp tục phát hành dữ liệu chỉ từ CN01 và CN03 không?

### Bài 4 — Combine Files wizard

1. Vì sao phải lọc file trước khi bấm Combine Files?
2. Sample File nên chọn workbook nào?
3. Nêu vai trò của Transform Sample File và function được wizard tạo.
4. Vì sao cần giữ Source.Name hoặc SourceFile?

### Bài 5 — Tính kết quả sau gộp

1. Có bao nhiêu file nguồn hợp lệ?
2. Tổng số giao dịch, PAID và CANCELLED là bao nhiêu?
3. Tổng tiền mọi trạng thái và doanh thu PAID là bao nhiêu?
4. Tính PaidVND theo CN01, CN02 và CN03.

### Bài 6 — Phát hiện nhập nhầm file tổng hợp

Sau refresh, qMonthlySales_Combined có 18 dòng và tổng tiền 2.660.000 VND. Ba file chi nhánh vẫn có đúng dữ liệu mẫu.

1. Nguyên nhân có khả năng nhất là gì?
2. Trường nào giúp truy vết các dòng bị nhân?
3. Nên sửa bộ lọc hay dùng Remove Duplicates?
4. Nêu hai kiểm tra cần chạy sau khi sửa.

### Bài 7 — Thiết kế kiểm soát file

Một kỳ có 12 chi nhánh. Query chỉ chọn 11 file, không có file nào báo lỗi.

1. Vì sao qMonthlyFiles_Errors rỗng không chứng minh dữ liệu đầy đủ?
2. qMonthlyFileControl cần so sánh những gì?
3. Có thể lấy ExpectedFiles từ đâu?
4. Trạng thái phát hành nên là gì nếu một chi nhánh bắt buộc chưa gửi file?

### Bài 8 — Tổ chức thư mục và refresh

Một nhóm lưu file nguồn, file tổng hợp, bản nháp và bản lưu trong cùng một thư mục; nhân viên thường mở Excel khi Power Query refresh.

1. Đề xuất cấu trúc thư mục.
2. Nêu quy trình đưa file vào Incoming sau khi được duyệt.
3. Vì sao lọc ~$ chưa đủ để xác nhận file hoàn chỉnh?
4. Metadata nào cần lưu sau refresh?
5. Đề xuất điều kiện PASS/PROVISIONAL/BLOCK.

## 14. Gợi ý tự đối chiếu

### Bài 1

- Folder.Contents lấy các mục trực tiếp trong thư mục, phù hợp khi một folder đại diện một kỳ.
- Folder.Files quét cả thư mục con, dùng khi cấu trúc nhiều tầng cần thiết.
- Nếu dùng Folder.Files, lọc Folder Path hoặc loại Archive, Output, Backup theo quy ước.
- Date modified là thời điểm sửa file, không chứng minh kỳ dữ liệu bên trong.

### Bài 2

- Giữ extension .xlsx/.xlsm, file Hidden = false, prefix sales_2026-11_ và loại token _tonghop, _summary, _draft cùng prefix ~$.
- Lọc theo tên file sau khi chuyển về chữ thường; kết hợp prefix kỳ và token vai trò.
- Lọc trước giúp không mở binary của file không liên quan, giảm thời gian và tránh sample file sai.
- Thống nhất token tên file hoặc dùng manifest/FileRole; không loại bằng từ khóa chung nếu có thể loại nhầm.

### Bài 3

- Function báo lỗi SourceSchema.Error kèm tên file CN02 và cột thiếu AmountVND.
- AmountVND là trường KPI bắt buộc; Ignore có thể làm file đi qua nhưng doanh thu thiếu hoặc null.
- Ghi Name, Folder Path, Date modified và ErrorMessage.
- Không phát hành một phần dữ liệu nếu CN02 là nguồn bắt buộc; qMonthlyFileControl phải BLOCK.

### Bài 4

- Lọc trước để summary, draft, temp và file kỳ cũ không trở thành sample hoặc đầu vào.
- Chọn một file chi nhánh điển hình, đã được duyệt, có đầy đủ schema.
- Transform Sample File mô tả các bước đọc/biến đổi; function áp dụng các bước đó cho từng binary.
- Source.Name/SourceFile giữ lineage để xác định file gây lỗi hoặc dòng giao dịch đến từ chi nhánh nào.

### Bài 5

- **3 file** nguồn hợp lệ.
- **9 giao dịch**, gồm **8 PAID** và **1 CANCELLED**.
- Tổng mọi trạng thái **1.330.000 VND**; doanh thu PAID **1.250.000 VND**.
- CN01 **300.000 VND**; CN02 **450.000 VND**; CN03 **500.000 VND**.

### Bài 6

- Có khả năng file TongHop đã bị nhập cùng ba file chi nhánh.
- SourceFile cho biết các dòng đến từ file nào; OrderID giúp nhận diện giao dịch lặp.
- Sửa bộ lọc tên file hoặc tách Output folder; không dùng Remove Duplicates để che nguyên nhân.
- Kiểm tra SelectedFiles = 3, DuplicateOrders rỗng, InputRows = 9 và tổng mọi trạng thái = 1.330.000 VND.

### Bài 7

- Query Errors rỗng chỉ nói các file được chọn xử lý không lỗi; nó không phát hiện file bắt buộc chưa được chọn.
- So SelectedFiles với ExpectedFiles và đối chiếu StoreID/file thực tế với manifest.
- ExpectedFiles lấy từ danh sách chi nhánh hoạt động trong kỳ hoặc manifest đã được chủ báo cáo duyệt.
- Nếu một chi nhánh bắt buộc chưa gửi, trạng thái phải BLOCK; chỉ PROVISIONAL nếu chính sách cho phép công bố sơ bộ và ghi rõ phạm vi thiếu.

### Bài 8

- Tách Incoming, Output và Archive; mỗi kỳ có folder riêng nếu phù hợp.
- Chỉ chuyển file vào Incoming sau khi người gửi xác nhận hoàn tất, đúng kỳ, đúng mẫu và được duyệt.
- ~$ là tệp khóa Excel trong một số tình huống; file tải lên dở dang hoặc file đang được đồng bộ vẫn có thể chưa hoàn chỉnh.
- Lưu ReportMonth, ExpectedFiles, SelectedFiles, FailedFiles, InputRows, PaidRows, PaidVND, SourceFiles, RefreshCompletedAt và FileCheckStatus.
- PASS khi đủ nguồn và đối soát đạt; PROVISIONAL khi thiếu nguồn nhưng được phép phát hành sơ bộ có cảnh báo; BLOCK khi thiếu file bắt buộc, sai schema hoặc tổng chưa khớp.

**Ghi nhớ:** Gộp thư mục an toàn bắt đầu bằng việc chọn đúng tập file. Lọc metadata trước khi mở binary, chuẩn hóa cấu trúc Excel Table, dùng function kiểm tra schema cho từng workbook, giữ SourceFile và tách lỗi khỏi dữ liệu thành công. Cuối cùng, đối chiếu manifest, số dòng, khóa và tổng tiền. Một query chạy xong nhưng nhập cả file tổng hợp hoặc thiếu một chi nhánh vẫn có thể tạo báo cáo sai.








