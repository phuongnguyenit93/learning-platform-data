# Bàn giao tham số và hướng dẫn khắc phục khi định dạng tệp nguồn thay đổi

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Thiết kế bộ tham số Power Query để tách đường dẫn, tên tệp, delimiter, encoding, locale và ngày chốt khỏi mã M.
2. Bàn giao truy vấn kèm hợp đồng tham số, kiểu dữ liệu, giá trị mẫu, người sở hữu và hướng dẫn thay đổi theo môi trường.
3. Dùng tham số trong kết nối Excel/CSV, lọc dữ liệu theo ngày và chọn chế độ chạy thử hoặc đầy đủ.
4. Kiểm tra schema trước khi chọn cột và chuyển kiểu; phân biệt cột bắt buộc với cột tùy chọn.
5. Chẩn đoán lỗi khi tệp đổi tên, worksheet/table đổi tên, header thay đổi, delimiter/encoding/locale khác hoặc dữ liệu mới sai kiểu.
6. Xử lý lỗi refresh có kiểm soát và đối soát dữ liệu trước khi công bố báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Vì sao phải bàn giao tham số cùng truy vấn?

Một truy vấn Power Query thường hoạt động tốt trên máy người tạo vì đường dẫn, tên tệp, định dạng ngày và quyền truy cập đều đang đúng. Khi chuyển workbook cho đồng nghiệp hoặc đưa báo cáo lên môi trường vận hành, các giả định này có thể không còn đúng:

- Tệp nguồn nằm ở thư mục khác.
- Người nhận dùng ổ đĩa hoặc tên người dùng Windows khác.
- Hệ thống xuất CSV đổi dấu phân cách từ dấu phẩy sang dấu chấm phẩy.
- File được lưu bằng UTF-8 thay vì Windows-1258.
- Ngày trong file thay đổi từ dd/MM/yyyy sang MM/dd/yyyy.
- Một cột được đổi tên, thêm cột mới hoặc bị bỏ.
- Workbook nguồn đổi tên Excel Table hoặc worksheet.

Nếu các giá trị này được viết cố định trong mã M, người nhận phải mở Advanced Editor để sửa nhiều chỗ. Việc đó dễ gây lỗi và khiến các bản sao báo cáo dùng cấu hình khác nhau.

**Tham số (parameter)** là giá trị được khai báo riêng, sau đó được truy vấn M sử dụng. Thay đổi tham số có thể điều chỉnh nguồn hoặc phạm vi chạy mà không phải sửa toàn bộ logic biến đổi.

Một gói bàn giao tốt không chỉ có file Power Query. Nó cần có:

- Danh sách tham số và kiểu dữ liệu.
- Giá trị hiện tại cho môi trường người nhận.
- Mô tả nguồn và schema mong đợi.
- Quy tắc thay đổi an toàn.
- Hướng dẫn chẩn đoán lỗi.
- Các số kiểm soát để xác nhận refresh đúng.

## 2. Phân biệt parameter, query và credential

| Thành phần | Chức năng | Ví dụ |
|---|---|---|
| **Parameter** | Giá trị cấu hình được truy vấn tham chiếu | `pSourceFilePath`, `pDelimiter`, `pAsOfDate` |
| **Query** | Các bước M đọc và biến đổi dữ liệu | `src_Sales`, `stg_Sales`, `out_Sales` |
| **Function** | Logic M có thể gọi lại với đối số | `fnNormalizeCustomerName` |
| **Credential** | Thông tin xác thực tới nguồn | Tài khoản database, OAuth, Windows credentials |
| **Gateway** | Cầu nối cho dịch vụ đám mây truy cập nguồn cần gateway | On-premises data gateway |

Không đưa mật khẩu, access token hoặc secret vào parameter dạng text hay viết thẳng trong M. Dùng cơ chế credentials/data source settings của Power Query hoặc nền tảng triển khai. Parameter giúp cấu hình nguồn, không phải kho bí mật.

### 2.1. Khi nào nên tạo parameter?

Nên tạo parameter khi giá trị:

- Có thể thay đổi giữa Dev, Test và Production.
- Người vận hành cần thay đổi mà không sửa logic M.
- Được dùng ở nhiều bước hoặc nhiều query.
- Cần có kiểu dữ liệu và giá trị hợp lệ rõ ràng.
- Cần bàn giao, ghi nhận và kiểm soát thay đổi.

Không cần tạo parameter cho mọi hằng số trong truy vấn. Các quy tắc nghiệp vụ ổn định như tên trạng thái VALID hoặc số cột cố định có thể để trong M nếu không phải cấu hình vận hành.

## 3. Thiết kế hợp đồng tham số

Ví dụ một truy vấn nhập dữ liệu bán hàng từ CSV:

| Tên parameter | Kiểu | Ví dụ | Mục đích |
|---|---|---|---|
| `pSourceFilePath` | Text | `D:\BI\Input\sales.csv` | Đường dẫn đầy đủ tới tệp |
| `pDelimiter` | Text | `;` | Ký tự phân cách trường CSV |
| `pEncoding` | Whole Number | `65001` | Mã encoding, ví dụ UTF-8 |
| `pCulture` | Text | `vi-VN` | Quy tắc diễn giải ngày và số |
| `pAsOfDate` | Date | 30/11/2026 | Ngày chốt dữ liệu cần lấy |
| `pRunMode` | Text | Preview hoặc Full | Chế độ xem thử hay xử lý đầy đủ |

Tên tham số nên có tiền tố nhất quán như `p`. Không đặt tên chung chung như Path, Date hoặc Value vì khó phân biệt khi workbook có nhiều nguồn.

### 3.1. Ghi rõ giá trị, kiểu và người chịu trách nhiệm

Hợp đồng bàn giao có thể dùng bảng sau:

| Thuộc tính | Nội dung cần ghi |
|---|---|
| Parameter name | Tên chính xác trong Power Query |
| Data type | Text, Date, Whole Number, Decimal Number, Logical |
| Current value | Giá trị đang cấu hình ở môi trường bàn giao |
| Allowed values/range | Các giá trị được phép |
| Required? | Bắt buộc hay không |
| Owner | Người/nhóm được phép thay đổi |
| Used by | Các query hoặc function sử dụng tham số |
| Change procedure | Cách thay đổi và kiểm tra sau thay đổi |
| Last verified | Thời điểm xác nhận gần nhất |

Ví dụ: `pEncoding` hiện dùng 65001 (UTF-8); chỉ đổi khi nhóm cung cấp dữ liệu xác nhận encoding mới và người vận hành đã kiểm tra ký tự tiếng Việt sau khi nhập.

## 4. Tạo parameter trong Power Query Editor

Trong Excel Power Query hoặc Power BI Desktop:

1. Mở Power Query Editor.
2. Chọn **Home → Manage Parameters → New Parameter**.
3. Nhập tên parameter, ví dụ `pSourceFilePath`.
4. Chọn Data Type phù hợp, ví dụ Text.
5. Chọn giá trị hiện tại (Current Value).
6. Nếu có danh sách giá trị hợp lệ, chọn Suggested Values và khai báo theo phiên bản ứng dụng hỗ trợ.
7. Xác nhận và kiểm tra parameter xuất hiện trong Queries pane.

Tạo các parameter còn lại theo hợp đồng ở mục 3:

- `pSourceFilePath`: Text.
- `pDelimiter`: Text.
- `pEncoding`: Whole Number.
- `pCulture`: Text.
- `pAsOfDate`: Date.
- `pRunMode`: Text.

Nếu báo cáo lọc một khoảng thời gian thay vì chỉ chốt đến một ngày, tạo thêm hai parameter kiểu Date là `pStartDate` và `pEndDate`; ghi rõ chúng có bao gồm ngày đầu và ngày cuối hay không.

Tên mục và vị trí giao diện có thể thay đổi nhẹ theo phiên bản. Sau khi tạo, có thể chỉnh Current Value trong Manage Parameters mà không cần sửa từng biểu thức sử dụng tham số.

### 4.1. Kiểm tra giá trị parameter

Parameter phải có giá trị đúng kiểu và đúng miền cho phép:

- `pSourceFilePath` không được là chuỗi rỗng.
- `pDelimiter` phải là một ký tự phân cách mà file thực sự sử dụng.
- `pEncoding` phải tương ứng encoding nguồn.
- `pCulture` phải phù hợp định dạng ngày/số trong file.
- `pAsOfDate` phải là kiểu Date, không phải chuỗi hiển thị giống ngày.
- `pRunMode` chỉ nhận `Preview` hoặc `Full` theo quy ước.

Không giả định rằng giá trị hiển thị 30/11/2026 luôn được lưu như chuỗi. Parameter kiểu Date là giá trị ngày; định dạng hiển thị phụ thuộc môi trường.

## 5. Dùng tham số cho nguồn Excel

Giả sử file nguồn có Excel Table tên `SalesRaw`. Tạo query `src_Sales`:

~~~powerquery
let
    CheckedPath =
        if Text.Trim(pSourceFilePath) = "" then
            error "pSourceFilePath is empty."
        else
            pSourceFilePath,

    Workbook =
        Excel.Workbook(
            File.Contents(CheckedPath),
            null,
            true
        ),

    MatchingTables =
        Table.SelectRows(
            Workbook,
            each [Kind] = "Table" and [Item] = "SalesRaw"
        ),

    SourceData =
        if Table.RowCount(MatchingTables) = 0 then
            error Error.Record(
                "SourceTableNotFound",
                "The expected Excel table SalesRaw was not found.",
                [FilePath = CheckedPath, ExpectedTable = "SalesRaw"]
            )
        else
            MatchingTables{0}[Data]
in
    SourceData
~~~

Điểm cần hiểu:

1. `pSourceFilePath` chứa đường dẫn đầy đủ của file.
2. `File.Contents` đọc nội dung file tại đường dẫn đó.
3. `Excel.Workbook` liệt kê các sheet, table và object trong workbook.
4. Query tìm đúng object có `Kind = "Table"` và `Item = "SalesRaw"`.
5. Nếu không tìm thấy, trả lỗi có thông tin file và tên bảng mong đợi.

Dùng Excel Table ổn định thường bền hơn đọc theo vị trí sheet hoặc tên tab hiển thị. Nếu người cung cấp đổi tên Excel Table, cần cập nhật hợp đồng hoặc yêu cầu họ giữ tên object đã thống nhất.

### 5.1. Khi nguồn Excel đổi tên worksheet hoặc table

Phân biệt:

- Đổi tên worksheet nhưng Excel Table `SalesRaw` vẫn giữ nguyên: query tìm Table theo Item và Kind thường vẫn hoạt động.
- Đổi tên Excel Table từ `SalesRaw` sang `Sales_Export`: bước tìm object không còn kết quả.
- Xóa Table và chỉ để dữ liệu trên worksheet: query không còn object có `Kind = "Table"` để lấy.

Khi lỗi xảy ra, kiểm tra danh sách object trước khi sửa M:

~~~powerquery
let
    Workbook =
        Excel.Workbook(
            File.Contents(pSourceFilePath),
            null,
            true
        ),
    Objects =
        Table.SelectColumns(
            Workbook,
            {"Name", "Item", "Kind", "Hidden"}
        )
in
    Objects
~~~

Truy vấn chẩn đoán này cho biết workbook đang có object nào. Sau khi xác nhận tên mới và được chủ nguồn chấp thuận, cập nhật tên object mong đợi trong hợp đồng và query.

## 6. Dùng tham số cho nguồn CSV

CSV có thể thay đổi delimiter, encoding và cách ghi ngày/số. Tạo query `src_SalesCsv`:

~~~powerquery
let
    CheckedPath =
        if Text.Trim(pSourceFilePath) = "" then
            error "pSourceFilePath is empty."
        else
            pSourceFilePath,

    RawCsv =
        Csv.Document(
            File.Contents(CheckedPath),
            [
                Delimiter = pDelimiter,
                Encoding = pEncoding,
                QuoteStyle = QuoteStyle.Csv
            ]
        ),

    PromotedHeaders =
        Table.PromoteHeaders(
            RawCsv,
            [PromoteAllScalars = true]
        )
in
    PromotedHeaders
~~~

`QuoteStyle.Csv` giúp parser xử lý dấu phân cách nằm bên trong trường được bao bởi dấu nháy kép theo quy tắc CSV. Nếu nguồn có dấu nháy hoặc xuống dòng bất thường, cần kiểm tra mẫu file thực tế.

### 6.1. Encoding

Một số mã encoding thường gặp:

| Encoding | Mã ví dụ | Khi gặp |
|---|---:|---|
| UTF-8 | 65001 | Nguồn xuất hiện đại, thường dùng cho CSV |
| Windows-1258 | 1258 | Một số tệp tiếng Việt từ hệ thống Windows cũ |
| Windows-1252 | 1252 | Một số nguồn Tây Âu |

Đây là ví dụ phổ biến, không phải danh sách đầy đủ. Phải xác nhận encoding với hệ thống xuất file. Nếu chọn sai, ký tự tiếng Việt có thể thành chuỗi lỗi như `CÃ´ng ty` hoặc ký tự thay thế.

Đổi encoding không phải cách sửa mọi lỗi ký tự. Nếu dữ liệu đã bị hỏng trước khi lưu, cần lấy lại file từ nguồn.

### 6.2. Delimiter

Các delimiter thường gặp:

- Dấu phẩy `,`.
- Dấu chấm phẩy `;`.
- Tab.
- Ký tự `|`.

Nếu delimiter sai, dấu hiệu thường thấy là:

- Toàn bộ header và dòng dữ liệu nằm trong một cột.
- Số cột ít hơn hoặc nhiều hơn mong đợi.
- Giá trị bị tách giữa chừng.

Hãy mở một vài dòng raw của file bằng trình soạn thảo văn bản hoặc công cụ kiểm tra phù hợp để xác nhận ký tự phân cách thực tế. Không đổi delimiter chỉ dựa trên việc bảng preview trông lạ.

## 7. Dùng tham số ngày chốt và chế độ chạy

### 7.1. Ngày chốt pAsOfDate

Sau khi cột `OrderDate` đã được chuyển thành Date, có thể lọc đến ngày chốt:

~~~powerquery
Table.SelectRows(
    TypedSales,
    each [OrderDate] <= pAsOfDate
)
~~~

Đây là cách dùng một tham số Date để kiểm soát phạm vi dữ liệu. Nếu báo cáo cần một kỳ tháng cụ thể, có thể dùng hai tham số `pStartDate` và `pEndDate` rồi lọc:

~~~powerquery
Table.SelectRows(
    TypedSales,
    each [OrderDate] >= pStartDate
        and [OrderDate] <= pEndDate
)
~~~

Định nghĩa rõ ngày biên có bao gồm hay không. Với cột DateTime, nên xác định mốc cuối kỳ là thời điểm trước ngày kế tiếp hoặc dùng khoảng nửa mở [start, end) để tránh bỏ sót giờ trong ngày cuối.

### 7.2. Chế độ Preview và Full

Trong lúc phát triển, có thể chỉ lấy một phần dữ liệu để kiểm tra:

~~~powerquery
let
    Source = TypedSales,
    ValidMode =
        if List.Contains({"Preview", "Full"}, pRunMode) then
            pRunMode
        else
            error "pRunMode must be Preview or Full.",
    Result =
        if ValidMode = "Preview" then
            Table.FirstN(Source, 1000)
        else
            Source
in
    Result
~~~

Chế độ Preview chỉ phù hợp kiểm tra cấu trúc, công thức và một số trường hợp mẫu. Nó không chứng minh toàn bộ dữ liệu không có lỗi. Trước khi phát hành, phải chuyển sang `Full`, refresh hoàn tất và chạy các kiểm soát toàn bộ phạm vi.

Nên ghi chế độ chạy trong mô tả hoặc bảng điều khiển refresh. Tránh để người vận hành tưởng rằng báo cáo Preview là số liệu đầy đủ.

## 8. Kiểm tra schema trước khi biến đổi

Định dạng tệp nguồn thay đổi thường làm hỏng các bước sau:

- `Table.SelectColumns` không tìm thấy cột.
- `Table.TransformColumnTypes` không chuyển được kiểu.
- `Table.RenameColumns` không tìm thấy tên cũ.
- `Table.Group` tham chiếu cột không tồn tại.

Trước khi biến đổi, hãy xác định cột nào bắt buộc và cột nào tùy chọn.

### 8.1. Kiểm tra cột bắt buộc

Giả sử báo cáo cần các cột:

`OrderID`, `OrderDate`, `StoreID`, `Qty`, `UnitPriceVND`, `DiscountVND`.

Mẫu kiểm tra:

~~~powerquery
let
    Source = src_SalesCsv,
    RequiredColumns = {
        "OrderID",
        "OrderDate",
        "StoreID",
        "Qty",
        "UnitPriceVND",
        "DiscountVND"
    },
    ActualColumns = Table.ColumnNames(Source),
    MissingColumns =
        List.Difference(RequiredColumns, ActualColumns),
    CheckedSource =
        if List.Count(MissingColumns) > 0 then
            error Error.Record(
                "SchemaMismatch",
                "Required columns are missing from the source file.",
                [
                    MissingColumns = MissingColumns,
                    ActualColumns = ActualColumns,
                    FilePath = pSourceFilePath
                ]
            )
        else
            Source
in
    CheckedSource
~~~

Nếu thiếu cột bắt buộc, query dừng với thông báo có danh sách cột thiếu. Đây là hành vi an toàn hơn việc tiếp tục và âm thầm tạo KPI sai.

### 8.2. Cột tùy chọn

Nếu một cột không bắt buộc có thể vắng mặt, dùng `MissingField.UseNull` khi chọn cột:

~~~powerquery
Table.SelectColumns(
    CheckedSource,
    {
        "OrderID",
        "OrderDate",
        "StoreID",
        "Qty",
        "UnitPriceVND",
        "DiscountVND",
        "SalesChannel"
    },
    MissingField.UseNull
)
~~~

Khi `SalesChannel` không có trong file mới, Power Query tạo cột null thay vì báo lỗi. Chỉ làm vậy nếu trường này thực sự tùy chọn và người dùng biết rằng dữ liệu kênh sẽ trống. Không biến cột KPI bắt buộc thành tùy chọn để refresh qua lỗi.

### 8.3. Bỏ qua cột mới ngoài hợp đồng

Nếu nguồn thêm cột không dùng tới, `Table.SelectColumns` với danh sách rõ ràng giúp chỉ giữ các trường cần thiết. Cách này tránh việc cột mới vô tình làm thay đổi cấu trúc đầu ra.

Tuy nhiên, nếu cột mới có thể chứa trường nghiệp vụ quan trọng hoặc thay thế trường cũ, cần rà soát thay đổi schema với chủ nguồn trước khi bỏ qua.

### 8.4. Mapping tên cột thay thế đã được xác nhận

Giả sử chủ nguồn xác nhận tên `Unit Price` là trường đơn giá cũ `UnitPriceVND`, cùng đơn vị và cùng định nghĩa. Có thể chuẩn hóa tên trước khi kiểm tra schema:

~~~powerquery
let
    Source = Headers,
    Names = Table.ColumnNames(Source),
    HasCanonical = List.Contains(Names, "UnitPriceVND"),
    HasAlias = List.Contains(Names, "Unit Price"),
    Normalized =
        if HasCanonical and HasAlias then
            error "Both UnitPriceVND and Unit Price exist; resolve the duplicate mapping."
        else if HasCanonical then
            Source
        else if HasAlias then
            Table.RenameColumns(
                Source,
                {{"Unit Price", "UnitPriceVND"}}
            )
        else
            error "Neither UnitPriceVND nor the approved alias Unit Price exists."
in
    Normalized
~~~

Ví dụ này xử lý ba tình huống rõ ràng: tên chuẩn còn nguyên, chỉ có alias đã duyệt, hoặc schema mâu thuẫn/thiếu cả hai. Không tự động chọn một cột nếu cả hai tên cùng xuất hiện vì chúng có thể chứa dữ liệu khác nhau.

## 9. Mẫu truy vấn CSV có tham số và kiểm tra schema

Ví dụ kết hợp tham số đường dẫn, delimiter, encoding, culture, ngày chốt và chế độ chạy:

~~~powerquery
let
    CheckedPath =
        if Text.Trim(pSourceFilePath) = "" then
            error "pSourceFilePath is empty."
        else
            pSourceFilePath,

    RawCsv =
        Csv.Document(
            File.Contents(CheckedPath),
            [
                Delimiter = pDelimiter,
                Encoding = pEncoding,
                QuoteStyle = QuoteStyle.Csv
            ]
        ),

    Headers =
        Table.PromoteHeaders(
            RawCsv,
            [PromoteAllScalars = true]
        ),

    RequiredColumns = {
        "OrderID",
        "OrderDate",
        "StoreID",
        "Qty",
        "UnitPriceVND",
        "DiscountVND"
    },

    MissingColumns =
        List.Difference(
            RequiredColumns,
            Table.ColumnNames(Headers)
        ),

    SchemaChecked =
        if List.Count(MissingColumns) > 0 then
            error Error.Record(
                "SchemaMismatch",
                "The source file does not match the required schema.",
                [MissingColumns = MissingColumns]
            )
        else
            Headers,

    Selected =
        Table.SelectColumns(
            SchemaChecked,
            RequiredColumns
        ),

    Typed =
        Table.TransformColumnTypes(
            Selected,
            {
                {"OrderID", type text},
                {"OrderDate", type date},
                {"StoreID", type text},
                {"Qty", Int64.Type},
                {"UnitPriceVND", Int64.Type},
                {"DiscountVND", Int64.Type}
            },
            pCulture
        ),

    FilteredByCutoff =
        Table.SelectRows(
            Typed,
            each [OrderDate] <= pAsOfDate
        ),

    ValidMode =
        if List.Contains({"Preview", "Full"}, pRunMode) then
            pRunMode
        else
            error "pRunMode must be Preview or Full.",

    Result =
        if ValidMode = "Preview" then
            Table.FirstN(FilteredByCutoff, 1000)
        else
            FilteredByCutoff
in
    Result
~~~

Đây là khung mẫu. Nó giả định header, tên cột và định dạng dữ liệu đúng như hợp đồng. Nếu file mới đổi tên cột, hãy cập nhật mapping sau khi được xác nhận; không sửa tên cột theo phỏng đoán.

## 10. Khi chuyển kiểu bị lỗi: giữ giá trị gốc và phân loại

Nếu chuyển trực tiếp bằng `Table.TransformColumnTypes`, một giá trị không hợp lệ có thể trở thành Error và làm bước sau thất bại. Đối với dữ liệu quan trọng, nên tạo cột raw, cột parse và trạng thái để biết lỗi nằm ở dòng nào.

Ví dụ parse Amount:

~~~powerquery
let
    Source = Headers,
    AddedAmountParse = Table.AddColumn(
        Source,
        "AmountParse",
        each
            let
                RawValue = [AmountRaw],
                RawText =
                    if RawValue = null then
                        null
                    else
                        Text.Trim(Text.From(RawValue, pCulture)),
                Parsed =
                    if RawText = null or RawText = "" then
                        [HasError = false, Value = null]
                    else
                        try Number.FromText(
                            RawText,
                            pCulture
                        )
            in
                Parsed,
        type record
    ),
    ExpandedParse = Table.ExpandRecordColumn(
        AddedAmountParse,
        "AmountParse",
        {"HasError", "Value"},
        {"AmountHasError", "AmountValue"}
    ),
    AddedStatus = Table.AddColumn(
        ExpandedParse,
        "AmountStatus",
        each
            if [AmountHasError] then "INVALID"
            else if [AmountValue] = null then "EMPTY"
            else "VALID",
        type text
    )
in
    AddedStatus
~~~

Mẫu trên minh họa cách giữ raw value và phân loại. Trong triển khai thật, cần kiểm tra kiểu của `AmountRaw`, xử lý chuỗi rỗng/khoảng trắng như EMPTY theo quy tắc, và xác minh rằng phép chuyển số phù hợp locale nguồn. Không thay lỗi bằng 0 chỉ để tổng hợp.

## 11. Hướng dẫn khắc phục khi định dạng tệp nguồn thay đổi

Khi refresh lỗi sau khi nhà cung cấp thay file, không nên sửa ngay nhiều bước M. Hãy khoanh vùng từ nguồn đến đầu ra.

### 11.1. Tệp bị đổi tên hoặc chuyển thư mục

**Triệu chứng**

- File.Contents không tìm thấy file.
- Refresh báo đường dẫn không hợp lệ hoặc không tồn tại.

**Kiểm tra**

1. Xác nhận file hiện tại có tồn tại và người chạy refresh có quyền đọc.
2. So sánh đường dẫn trong `pSourceFilePath` với đường dẫn thật.
3. Kiểm tra phần mở rộng `.csv`, `.xlsx` hoặc `.xlsb`.
4. Xác nhận người cung cấp không chuyển file sang thư mục lưu trữ khác.

**Cách xử lý**

- Cập nhật parameter theo đường dẫn được chủ nguồn xác nhận.
- Nếu file được luân chuyển định kỳ, cân nhắc tham số thư mục + tên file hoặc connector thư mục có quy tắc chọn file rõ ràng.
- Không trỏ sang một file gần giống chỉ vì tên tương tự.

### 11.2. Tên worksheet hoặc Excel Table thay đổi

**Triệu chứng**

- Không tìm thấy `SalesRaw`.
- Query trả về bảng rỗng khi lọc object.
- Bước Navigation báo key không khớp.

**Kiểm tra**

- Dùng truy vấn liệt kê object trong mục 5.1.
- Xác định object hiện là Sheet, Table hay Defined Name.
- Hỏi chủ nguồn xem đổi tên là chủ ý hay vô tình.

**Cách xử lý**

- Ưu tiên yêu cầu giữ tên Excel Table ổn định.
- Nếu đổi tên có chủ đích, cập nhật object name trong query và hợp đồng bàn giao.
- Kiểm tra header và schema bên trong object sau khi đổi.

### 11.3. Header bị đổi tên hoặc thay đổi

**Triệu chứng**

- `Table.SelectColumns` báo thiếu cột.
- `Table.TransformColumnTypes` không tìm thấy cột.
- Các bước AddColumn/Group lỗi do field không tồn tại.

**Kiểm tra**

1. Xem kết quả ngay sau `Table.PromoteHeaders`.
2. Dùng `Table.ColumnNames` để lấy tên cột thực tế.
3. Kiểm tra khoảng trắng đầu/cuối, dấu câu, chữ hoa/thường và dòng header.
4. So sánh với hợp đồng schema.

**Cách xử lý**

- Nếu chỉ đổi nhãn nhưng ý nghĩa và định nghĩa trường không đổi, lập mapping tên cũ → tên mới đã được chủ nguồn xác nhận.
- Nếu trường bị bỏ hoặc thay đổi ý nghĩa, dừng refresh đầu ra KPI cho tới khi có định nghĩa thay thế.
- Nếu chỉ thêm cột không dùng, có thể giữ danh sách cột đầu ra cố định.
- Không ánh xạ một trường mới vào trường cũ chỉ vì tên gần giống.

### 11.4. Delimiter thay đổi

**Triệu chứng**

- Toàn bộ dòng nằm trong một cột.
- Header có dấu phân cách nhưng không được tách.
- Số cột không đúng hợp đồng.

**Kiểm tra**

- Mở raw file và xác nhận delimiter thực tế.
- Kiểm tra `pDelimiter`.
- Xem một số dòng có trường text chứa delimiter bên trong dấu nháy kép.

**Cách xử lý**

- Cập nhật `pDelimiter` sau khi xác nhận.
- Kiểm tra `QuoteStyle.Csv`.
- Đối chiếu số cột và tên header sau khi promote.

### 11.5. Encoding thay đổi

**Triệu chứng**

- Tên tiếng Việt bị lỗi dấu.
- Ký tự đặc biệt biến thành dấu hỏi hoặc ký tự thay thế.
- Header có dấu bị đọc sai nên bước chọn cột thất bại.

**Kiểm tra**

- Xác nhận encoding với hệ thống xuất file.
- Thử đọc bằng encoding được xác nhận trên một bản sao kiểm thử.
- So sánh một số tên/địa chỉ tiếng Việt đã biết.

**Cách xử lý**

- Cập nhật `pEncoding`.
- Đọc lại file và kiểm tra chuỗi trước khi chạy toàn bộ query.
- Nếu dữ liệu đã bị hỏng trong file, yêu cầu xuất lại từ nguồn; không thể khôi phục chắc chắn chỉ bằng đổi encoding.

### 11.6. Locale ngày hoặc số thay đổi

**Triệu chứng**

- Ngày bị đảo tháng và ngày.
- Một số giá trị ngày báo Error.
- Số tiền bị hiểu sai dấu thập phân hoặc phân cách hàng nghìn.

**Kiểm tra**

- Xác nhận định dạng thực tế: dd/MM/yyyy hay MM/dd/yyyy.
- Xác nhận dấu thập phân và dấu hàng nghìn.
- Kiểm tra `pCulture` và kiểu dữ liệu sau khi parse.
- Thử các giá trị biên có ngày/tháng dễ nhầm, ví dụ 04/05/2026.

**Cách xử lý**

- Cập nhật culture theo định dạng thực tế đã được chủ nguồn xác nhận.
- Giữ raw value để truy vết.
- Đối chiếu min/max ngày, số lượng lỗi và tổng tiền sau chuyển kiểu.
- Không dùng locale máy tính của người nhận làm bằng chứng cho locale nguồn.

### 11.7. Schema có thêm hoặc thiếu cột

**Triệu chứng**

- Số cột tăng/giảm.
- Query lỗi tại bước chọn cột hoặc đổi kiểu.
- Một cột tùy chọn trả null sau refresh.

**Cách xử lý**

- Kiểm tra `RequiredColumns` và `OptionalColumns`.
- Dùng `MissingField.UseNull` chỉ cho cột thực sự tùy chọn.
- Ghi nhận cột mới và quyết định có đưa vào mô hình hay không.
- Nếu cột bắt buộc thiếu, dừng và yêu cầu chủ nguồn sửa hoặc phê duyệt mapping mới.

## 12. Kiểm soát sau khi thay parameter hoặc sửa schema

Mỗi thay đổi cấu hình đều có thể làm thay đổi phạm vi hoặc ý nghĩa dữ liệu. Sau khi sửa parameter hay mapping, cần chạy lại các kiểm soát:

| Kiểm soát | Câu hỏi |
|---|---|
| File identity | Có đúng file, kỳ và hệ thống nguồn không? |
| Row count | Số dòng sau nhập có hợp lý so với file nguồn không? |
| Column count/names | Header có đúng hợp đồng schema không? |
| Type errors | Có bao nhiêu dòng lỗi chuyển kiểu? |
| Null/empty | Các trường bắt buộc có phát sinh thiếu dữ liệu không? |
| Date range | Min/Max ngày có nằm trong kỳ cần báo cáo không? |
| Numeric range | Số lượng, đơn giá và doanh thu có giá trị bất thường không? |
| Reconciliation | Tổng số dòng, tổng tiền và số giao dịch có khớp nguồn không? |
| Refresh timestamp | Refresh đã hoàn tất vào thời điểm nào? |

Không công bố báo cáo chỉ vì trạng thái refresh là Success. Cần kiểm tra số liệu sau refresh, đặc biệt khi thay delimiter, encoding, locale hoặc mapping cột.

### 12.1. Ví dụ đối soát

Giả sử file nguồn có 5 dòng hợp lệ:

| OrderID | Qty | UnitPriceVND | DiscountVND |
|---|---:|---:|---:|
| O001 | 2 | 120.000 | 10.000 |
| O002 | 1 | 350.000 | 0 |
| O003 | 3 | 80.000 | 20.000 |
| O004 | 1 | 600.000 | 50.000 |
| O005 | 2 | 50.000 | 0 |

Tổng doanh thu thuần:

~~~text
230.000 + 350.000 + 220.000 + 550.000 + 100.000
= 1.450.000 VND
~~~

Sau refresh, kiểm tra:

- Số dòng = 5.
- Số OrderID duy nhất = 5.
- Tổng Qty = 9.
- Tổng NetRevenueVND = 1.450.000 VND.
- Không có lỗi chuyển kiểu.

Đây là dữ liệu minh họa để kiểm tra truy vấn; khi bàn giao thực tế, thay bằng số kiểm soát từ nguồn được chủ dữ liệu xác nhận.

## 13. Bàn giao refresh cho người vận hành

Một tài liệu bàn giao nên có các phần sau:

### 13.1. Thông tin nguồn

- Tên hệ thống cung cấp dữ liệu.
- Chủ sở hữu dữ liệu và người liên hệ khi thay đổi schema.
- Loại file và định dạng.
- Đường dẫn hoặc connector.
- Tên Excel Table/worksheet hoặc tên object trong database.
- Lịch cung cấp file và múi giờ.

### 13.2. Bảng tham số

| Parameter | Giá trị bàn giao | Người được phép thay đổi |
|---|---|---|
| `pSourceFilePath` | Đường dẫn của môi trường triển khai | BI operator / data owner |
| `pDelimiter` | `;` theo file CSV đã xác nhận | Data owner |
| `pEncoding` | `65001` (UTF-8) | Data owner |
| `pCulture` | `vi-VN` | BI developer sau xác nhận format |
| `pAsOfDate` | Ngày chốt kỳ hiện tại | BI operator |
| `pRunMode` | `Full` khi phát hành | BI operator theo checklist |

Giá trị trong bảng chỉ là ví dụ. Không dùng nguyên các giá trị này nếu file thực tế có định dạng khác.

### 13.3. Quy trình refresh chuẩn

1. Nhận file và xác nhận kỳ dữ liệu.
2. Kiểm tra tên file, đường dẫn, dung lượng và ngày cập nhật.
3. Kiểm tra parameter có đúng môi trường.
4. Chạy Preview khi nguồn mới hoặc có thay đổi định dạng.
5. Kiểm tra header, kiểu, lỗi và một số dòng mẫu.
6. Chuyển `pRunMode` sang `Full`.
7. Refresh tất cả query cần thiết.
8. Chờ refresh hoàn tất; kiểm tra trạng thái từng connection/query.
9. Chạy đối soát số dòng, tổng tiền, số đơn và ngoại lệ.
10. Ghi thời điểm refresh, người thực hiện và kết quả kiểm tra.
11. Chỉ phát hành báo cáo khi các kiểm soát bắt buộc đạt.

### 13.4. Quy trình rollback

Nếu thay parameter hoặc mapping mới khiến kết quả sai:

1. Dừng phát hành bản báo cáo mới.
2. Khôi phục giá trị parameter và mapping đã biết là đúng, nếu nguồn vẫn giữ định dạng cũ.
3. Lưu thông báo lỗi, file mẫu và phiên bản cấu hình gây lỗi.
4. Yêu cầu chủ nguồn xác nhận thay đổi.
5. Kiểm thử trên bản sao hoặc môi trường thử nghiệm.
6. Chỉ cập nhật môi trường chính sau khi đối soát đạt.

Không rollback bằng cách xóa dữ liệu nguồn hoặc xóa lịch sử báo cáo. Giữ dấu vết thay đổi để giải thích số liệu của các kỳ đã phát hành.

## 14. Refresh trên máy cá nhân, Power BI Service và gateway

Tham số đường dẫn local như `D:\BI\Input\sales.csv` chỉ có ý nghĩa trên máy hoặc môi trường có đúng đường dẫn và quyền truy cập.

Khi publish Power BI:

- Nếu nguồn là file local hoặc network share cần truy cập từ Power BI Service, thường phải cấu hình On-premises data gateway phù hợp và bảo đảm tài khoản dịch vụ gateway có quyền đọc.
- Nếu nguồn nằm trên SharePoint/OneDrive hoặc dịch vụ đám mây, ưu tiên connector cloud phù hợp và cấu hình credentials theo chính sách.
- Thay đổi parameter sau publish cần được kiểm tra trong semantic model/dataset settings và refresh thử.
- Parameter không tự tải file local lên dịch vụ và không thay thế gateway.

Không dùng đường dẫn ổ đĩa của máy phát triển làm cấu hình production nếu gateway hoặc người vận hành không truy cập được đường dẫn đó.

## 15. Bài thực hành: bàn giao truy vấn CSV có tham số

Một nhóm BI nhận file `sales_nov_2026.csv` từ hệ thống bán hàng. File có 5 dòng:

| OrderID | OrderDate | Qty | UnitPriceVND | DiscountVND |
|---|---|---:|---:|---:|
| O001 | 02/11/2026 | 2 | 120.000 | 10.000 |
| O002 | 03/11/2026 | 1 | 350.000 | 0 |
| O003 | 04/11/2026 | 3 | 80.000 | 20.000 |
| O004 | 05/11/2026 | 1 | 600.000 | 50.000 |
| O005 | 06/11/2026 | 2 | 50.000 | 0 |

Định dạng nguồn ban đầu:

- Encoding UTF-8 (65001).
- Delimiter dấu chấm phẩy `;`.
- Ngày theo dd/MM/yyyy.
- Locale `vi-VN`.
- Báo cáo chốt đến 30/11/2026.
- Chế độ vận hành cuối cùng là `Full`.

**Tình huống thay đổi:** tháng sau, nhà cung cấp đổi delimiter sang dấu phẩy và đổi tên `UnitPriceVND` thành `Unit Price`. Các cột còn lại giữ nguyên.

**Yêu cầu:**

1. Khai báo sáu parameter `pSourceFilePath`, `pDelimiter`, `pEncoding`, `pCulture`, `pAsOfDate`, `pRunMode`.
2. Viết truy vấn CSV sử dụng các parameter thay vì hard-code đường dẫn, delimiter, encoding và ngày chốt.
3. Kiểm tra các cột bắt buộc trước khi đổi kiểu.
4. Đề xuất mapping có kiểm soát cho `Unit Price` sang `UnitPriceVND`; không sửa theo phỏng đoán nếu chưa được chủ nguồn xác nhận.
5. Nêu các bước kiểm tra sau khi đổi delimiter và tên cột.
6. Tính tổng doanh thu thuần và xác định số dòng, số đơn cần đối soát.
7. Viết hướng dẫn cho người vận hành khi Preview thành công nhưng Full refresh thất bại.

### Gợi ý tự đối chiếu

- Parameter ban đầu: đường dẫn tới file hiện tại; `pDelimiter = ";"`; `pEncoding = 65001`; `pCulture = "vi-VN"`; `pAsOfDate` là Date 30/11/2026; `pRunMode = "Full"` khi phát hành.
- Khi nhà cung cấp đổi delimiter, cập nhật `pDelimiter = ","` sau khi kiểm tra raw file.
- Khi đổi tên cột, kiểm tra header sau `Table.PromoteHeaders`; chỉ thêm mapping `Unit Price` → `UnitPriceVND` sau khi chủ nguồn xác nhận đây vẫn là đơn giá cùng đơn vị và cùng ý nghĩa.
- Năm dòng có doanh thu thuần lần lượt 230.000; 350.000; 220.000; 550.000; 100.000 VND.
- Tổng doanh thu thuần = **1.450.000 VND**; số dòng = **5**; số OrderID duy nhất = **5**; tổng Qty = **9**.
- Nếu Preview đạt nhưng Full lỗi, kiểm tra dữ liệu ngoài 1.000 dòng đầu, giá trị ngày/số hiếm, schema drift và quota/credential; không kết luận toàn bộ file sạch từ Preview.

## 16. Checklist trước khi bàn giao

### Parameter contract

- [ ] Mỗi parameter có tên, kiểu, giá trị hiện tại và mục đích.
- [ ] Có giới hạn giá trị và người được phép thay đổi.
- [ ] Đường dẫn và object nguồn được xác nhận.
- [ ] Delimiter, encoding và culture được xác nhận từ nguồn.
- [ ] Ngày chốt có kiểu Date và quy tắc biên rõ ràng.
- [ ] Preview/Full được mô tả và có kiểm soát trước khi phát hành.
- [ ] Không lưu mật khẩu hoặc token trong parameter.

### Schema và truy vấn

- [ ] Có danh sách cột bắt buộc và tùy chọn.
- [ ] Có kiểm tra schema trước bước đổi kiểu.
- [ ] Cột mới/thiếu được xử lý theo chính sách.
- [ ] Giá trị raw được giữ khi cần điều tra.
- [ ] Lỗi chuyển kiểu được thống kê, không tự đổi thành 0.
- [ ] Tên Excel Table/worksheet hoặc object nguồn đã được xác nhận.

### Vận hành và đối soát

- [ ] Có hướng dẫn cập nhật parameter.
- [ ] Có hướng dẫn chẩn đoán path, object, header, delimiter, encoding và locale.
- [ ] Credentials/gateway có người sở hữu và quyền phù hợp.
- [ ] Refresh Full hoàn tất thành công.
- [ ] Số dòng, số khóa, tổng tiền và phạm vi ngày khớp nguồn.
- [ ] Có người thực hiện, thời điểm refresh và kết quả kiểm tra.
- [ ] Có phương án rollback và lưu dấu vết cấu hình.

## Ghi nhớ

**Bàn giao một truy vấn Power Query là bàn giao cả cấu hình, schema và cách xử lý khi nguồn thay đổi.** Đưa đường dẫn, delimiter, encoding, culture, ngày chốt và chế độ chạy vào parameter có kiểu rõ ràng; kiểm tra cột bắt buộc trước khi biến đổi; giữ dữ liệu gốc và phân loại lỗi; xác minh mọi thay đổi với chủ nguồn. Sau mỗi lần sửa parameter hoặc schema, chạy refresh đầy đủ và đối soát số dòng, khóa, ngày và tổng KPI trước khi phát hành báo cáo BUSINESS_INTELLIGENCE.
