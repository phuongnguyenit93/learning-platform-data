# Xử lý tệp thiếu cột, thừa cột hoặc đổi thứ tự cột trước khi Append

> **Chương:** Power Query nâng cao  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích cách Power Query ghép (Append) nhiều bảng và cách `Table.Combine` xử lý tên cột.
- Phân biệt cột bị thiếu, cột thừa, cột đổi thứ tự, cột đổi tên và cột đổi kiểu dữ liệu.
- Xây dựng hợp đồng schema chuẩn cho dữ liệu BI trước khi ghép.
- Chuẩn hóa tên cột và ánh xạ các tên thay thế về tên chuẩn.
- Bổ sung cột tùy chọn bị thiếu bằng `null`, đồng thời chặn hoặc đưa vào vùng cách ly tệp thiếu cột bắt buộc.
- Ghi nhận cột thừa để kiểm tra schema drift trước khi loại khỏi bảng đầu ra.
- Dùng `Table.SelectColumns`, `Table.ReorderColumns`, `Table.Combine` và `MissingField` đúng mục đích.
- Viết hàm M tái sử dụng để chuẩn hóa từng tệp trong thư mục.
- Tách tệp thành công, tệp lỗi và báo cáo kiểm tra schema.
- Đối soát số dòng, khóa, tổng KPI và kết quả refresh trước khi phát hành báo cáo.

## 2. Bài toán: các tệp cùng loại nhưng không cùng cấu trúc

Nhóm BI nhận báo cáo bán hàng hàng tháng từ nhiều cửa hàng. Các tệp được xuất từ những phiên bản POS khác nhau:

**Tệp A — `Sales_HCM_2026-11.xlsx`**

| OrderID | OrderDate | StoreCode | ProductCode | Qty | Net_kVND | Status |
|---|---|---|---|---:|---:|---|
| O301 | 2026-11-03 | HCM01 | P01 | 2 | 180 | COMPLETED |
| O302 | 2026-11-04 | HCM01 | P02 | 1 | 120 | COMPLETED |

**Tệp B — `Sales_HN_2026-11.xlsx`**

| StoreCode | OrderID | ProductCode | OrderDate | Net_kVND | Qty | Status | Channel |
|---|---|---|---|---:|---:|---|---|
| HN01 | O401 | P01 | 2026-11-05 | 200 | 2 | COMPLETED | ONLINE |
| HN01 | O402 | P02 | 2026-11-06 | 150 | 1 | COMPLETED | STORE |

**Tệp C — `Sales_DN_2026-11.xlsx`**

| OrderID | OrderDate | StoreCode | ProductCode | Qty | Net_kVND | Status | CampaignCode |
|---|---|---|---|---:|---:|---|---|
| O501 | 2026-11-07 | DN01 | P01 | 1 | 90 | COMPLETED | NOV-A |
| O502 | 2026-11-08 | DN01 | P02 | 3 | 210 | COMPLETED | NOV-B |

Ba tệp có cùng dữ liệu nghiệp vụ cốt lõi nhưng cấu trúc khác nhau:

- Tệp B đổi thứ tự cột và có thêm `Channel`.
- Tệp C có thêm `CampaignCode`.
- Tệp A không có hai cột tùy chọn này.

Nếu Append trực tiếp, Power Query có thể tạo bảng gồm hợp các tên cột. Các ô không có giá trị tương ứng trở thành `null`. Tuy nhiên, nếu tên cột không thống nhất, cùng một thông tin có thể bị tách thành nhiều cột; nếu thiếu cột bắt buộc, bảng kết quả có thể chứa dữ liệu không đủ điều kiện phân tích.

Mục tiêu là đưa mọi tệp về **một schema chuẩn**, sau đó mới Append.

## 3. Thiết kế hợp đồng schema trước khi ghép

Không nên bắt đầu bằng thao tác Append. Trước tiên, thống nhất cấu trúc đích với chủ dữ liệu và chủ nghiệp vụ.

### 3.1. Schema chuẩn của ví dụ

| Cột chuẩn | Bắt buộc? | Kiểu dữ liệu | Quy tắc |
|---|---|---|---|
| `OrderID` | Có | Text | Mã đơn hàng, không rỗng |
| `OrderDate` | Có | Date | Ngày nghiệp vụ |
| `StoreCode` | Có | Text | Mã cửa hàng chuẩn |
| `ProductCode` | Có | Text | Mã sản phẩm chuẩn |
| `Qty` | Có | Whole Number | Số lượng nguyên dương |
| `Net_kVND` | Có | Fixed Decimal/Currency | Doanh thu thuần, nghìn VND |
| `Status` | Có | Text | COMPLETED/PENDING/CANCELLED theo danh mục |
| `Channel` | Không | Text | Kênh bán; thiếu thì null |
| `CampaignCode` | Không | Text | Mã chiến dịch; thiếu thì null |
| `SourceFile` | Hệ thống thêm | Text | Tên tệp nguồn để truy vết |

Các cột bắt buộc đại diện cho dữ liệu cần có để xác định giao dịch và tính KPI. Cột tùy chọn có thể không xuất hiện ở một số tệp; việc thiếu chúng không làm thay đổi grain của dữ liệu cốt lõi.

### 3.2. Bốn chính sách schema

| Trường hợp | Cách xử lý | Ví dụ |
|---|---|---|
| Cột chuẩn bị thiếu, nhưng là tùy chọn | Thêm cột với giá trị null | Tệp A thiếu Channel |
| Cột chuẩn bị thiếu, nhưng là bắt buộc | Đánh dấu tệp lỗi/cách ly | Tệp thiếu Net_kVND |
| Có cột ngoài schema chuẩn | Ghi nhận trong audit, sau đó loại khỏi bảng chuẩn nếu đã được duyệt | `LegacyNote` |
| Cột đổi thứ tự | Sắp lại theo danh sách cột chuẩn | Tệp B |

Cần phân biệt **không có cột** với **có cột nhưng giá trị null**:

- Không có cột: cấu trúc tệp không cung cấp trường đó.
- Có cột nhưng null: trường tồn tại nhưng dòng cụ thể không có giá trị.

Hai trường hợp có thể có ý nghĩa nghiệp vụ khác nhau. Nếu cần, lưu `MissingOptionalColumns` trong audit để biết null xuất hiện do thiếu schema hay do bản ghi không có dữ liệu.

### 3.3. Không tự động coi mọi cột thiếu là tùy chọn

Nếu thiếu OrderDate hoặc Net_kVND, việc tự thêm null rồi tiếp tục có thể làm sai báo cáo doanh thu hoặc phân tích theo kỳ. Tệp thiếu trường bắt buộc phải được:

1. Đưa vào query lỗi/cách ly.
2. Ghi rõ tên tệp, cột thiếu và lý do.
3. Yêu cầu nguồn gửi lại hoặc được chủ dữ liệu phê duyệt phương án thay thế.
4. Chỉ đưa vào luồng chuẩn sau khi đạt kiểm tra.

Không thay giá trị thiếu bằng 0 hoặc suy đoán từ tên tệp nếu chưa có quy tắc được phê duyệt.

## 4. Hiểu đúng Append và Table.Combine

Append nối các bảng theo **tên cột**, không dựa đơn thuần vào vị trí cột trong từng bảng. Khi ghép nhiều bảng, Power Query có thể tạo tập hợp các cột xuất hiện trong các bảng đầu vào.

Ví dụ:

- Tệp A có `OrderID`, `OrderDate`, `StoreCode`.
- Tệp B có `StoreCode`, `OrderID`, `OrderDate`, `Channel`.

Power Query ghép giá trị theo tên cột; việc cột StoreCode đứng trước OrderID ở tệp B không khiến StoreCode bị đưa vào cột OrderID.

Tuy nhiên:

- `Store Code` và `StoreCode` là hai tên khác nhau nếu chưa chuẩn hóa.
- `Net Sales` và `Net_kVND` có thể cùng mang nghĩa doanh thu nhưng sẽ tạo hai cột nếu không ánh xạ.
- Một cột mới xuất hiện ở một tệp có thể trở thành cột mới trong kết quả Append.
- Cột thiếu ở một tệp sẽ có giá trị null cho những dòng đến từ tệp đó.

### 4.1. Ví dụ Table.Combine

~~~powerquery
let
    TableA = #table(
        {"OrderID", "StoreCode", "Net_kVND"},
        {
            {"O301", "HCM01", 180},
            {"O302", "HCM01", 120}
        }
    ),

    TableB = #table(
        {"StoreCode", "OrderID", "Net_kVND", "Channel"},
        {
            {"HN01", "O401", 200, "ONLINE"}
        }
    ),

    Combined = Table.Combine({TableA, TableB})
in
    Combined
~~~

Kết quả ghép theo tên cột:

| OrderID | StoreCode | Net_kVND | Channel |
|---|---|---:|---|
| O301 | HCM01 | 180 | null |
| O302 | HCM01 | 120 | null |
| O401 | HN01 | 200 | ONLINE |

`Table.Combine` xử lý việc nối bảng, nhưng không tự hiểu ý nghĩa nghiệp vụ của cột, không kiểm tra trường bắt buộc và không xác định liệu một cột mới có được phép xuất hiện hay không.

### 4.2. Vì sao vẫn cần chuẩn hóa trước Append?

Một quy trình BI cần bảo đảm:

- Tên cột nhất quán.
- Kiểu dữ liệu nhất quán.
- Các trường bắt buộc có mặt.
- Cột tùy chọn có mặt trong schema đích, kể cả khi nguồn thiếu.
- Cột ngoài danh sách được ghi nhận và xử lý theo chính sách.
- Thứ tự cột đầu ra ổn định.
- Có thông tin nguồn để truy vết từng dòng.

Hãy coi `Table.Combine` là bước nối các bảng đã được kiểm tra, không phải bước sửa dữ liệu nguồn.

## 5. Chuẩn hóa tên cột và tên thay thế

Tên cột có thể khác nhau do khoảng trắng, dấu gạch dưới, chữ hoa/thường, tên hiển thị hoặc phiên bản phần mềm.

Ví dụ:

| Tên nhận từ nguồn | Tên chuẩn |
|---|---|
| `Order ID` | `OrderID` |
| `Order Date` | `OrderDate` |
| `Store Code` | `StoreCode` |
| `Product Code` | `ProductCode` |
| `Quantity` | `Qty` |
| `Net Revenue (kVND)` | `Net_kVND` |

### 5.1. Làm sạch tên cột

Có thể dùng:

~~~powerquery
CleanHeaders = Table.TransformColumnNames(
    SourceTable,
    each Text.Trim(Text.Clean(_))
)
~~~

- `Text.Clean` loại ký tự điều khiển không in được.
- `Text.Trim` bỏ khoảng trắng ở đầu và cuối.
- Bước này không tự ánh xạ `Order ID` thành `OrderID`; vẫn cần bảng alias rõ ràng.

Không tự xóa mọi dấu cách hoặc ký tự trong tên cột nếu có nguy cơ hai tên khác nhau trở thành cùng một tên. Việc chuẩn hóa tên phải có quy tắc và kiểm tra xung đột.

### 5.2. Ánh xạ alias

Ví dụ ánh xạ tên cũ về tên chuẩn:

~~~powerquery
AliasPairs = {
    {"Order ID", "OrderID"},
    {"Order Date", "OrderDate"},
    {"Store Code", "StoreCode"},
    {"Product Code", "ProductCode"},
    {"Quantity", "Qty"},
    {"Net Revenue (kVND)", "Net_kVND"}
}
~~~

Dùng `Table.RenameColumns` để đổi tên. Với `MissingField.Ignore`, Power Query bỏ qua alias không có trong tệp:

~~~powerquery
Renamed = Table.RenameColumns(
    CleanHeaders,
    AliasPairs,
    MissingField.Ignore
)
~~~

Đây là cách ngắn gọn khi alias đã được kiểm soát. Nếu một tệp đồng thời có cả tên alias và tên chuẩn, việc đổi tên có thể tạo xung đột. Trong hàm thực tế ở mục 9, ta kiểm tra xung đột trước khi rename.

### 5.3. Không đoán alias bằng tên gần giống

Không nên tự động ánh xạ mọi cột có tên chứa chữ Revenue thành Net_kVND. Một tệp có thể có GrossRevenue, NetRevenue, TaxAmount và RefundAmount; chúng mang ý nghĩa khác nhau.

Chỉ thêm alias khi chủ dữ liệu xác nhận hai tên có cùng định nghĩa, đơn vị, grain và quy tắc tính.

## 6. Bổ sung cột thiếu bằng MissingField

Power Query có các tùy chọn xử lý trường không tồn tại trong một số hàm thao tác cột.

### 6.1. Table.SelectColumns với MissingField.UseNull

~~~powerquery
CanonicalColumns = {
    "OrderID",
    "OrderDate",
    "StoreCode",
    "ProductCode",
    "Qty",
    "Net_kVND",
    "Status",
    "Channel",
    "CampaignCode"
},

Selected = Table.SelectColumns(
    SourceTable,
    CanonicalColumns,
    MissingField.UseNull
)
~~~

Nếu cột không tồn tại, `MissingField.UseNull` tạo cột đó với giá trị null. Cột thừa bị loại khỏi kết quả vì không nằm trong danh sách `CanonicalColumns`.

Điều này phù hợp sau khi đã kiểm tra cột bắt buộc. Nếu không kiểm tra trước, trường bắt buộc bị thiếu cũng sẽ biến thành null và lỗi nguồn có thể bị che đi.

### 6.2. Table.ReorderColumns với MissingField.Ignore

~~~powerquery
Reordered = Table.ReorderColumns(
    SourceTable,
    CanonicalColumns,
    MissingField.Ignore
)
~~~

`MissingField.Ignore` bỏ qua tên cột không tồn tại khi sắp xếp. Nó **không tạo cột thiếu**. Vì vậy, nếu muốn schema đầy đủ, hãy bổ sung cột trước rồi mới Reorder.

### 6.3. Table.AddColumn để thêm cột tùy chọn

~~~powerquery
WithChannel =
    if Table.HasColumns(SourceTable, "Channel") then
        SourceTable
    else
        Table.AddColumn(
            SourceTable,
            "Channel",
            each null,
            type nullable text
        )
~~~

Với nhiều cột tùy chọn, có thể dùng `List.Accumulate` để thêm lần lượt những cột chưa có. Cách này hữu ích khi schema đích có nhiều trường tùy chọn.

## 7. Xử lý cột thừa và schema drift

Cột thừa không phải lúc nào cũng vô hại. Nó có thể là trường mới có giá trị nghiệp vụ, cột nội bộ do hệ thống xuất thêm hoặc lỗi do nguồn đổi cấu trúc.

### 7.1. Ba nhóm cột thừa

| Nhóm | Ví dụ | Hướng xử lý |
|---|---|---|
| Trường mới có ý nghĩa | `SalesRegion`, `SalesRep` | Đánh giá và cập nhật hợp đồng schema nếu cần |
| Trường kỹ thuật | `ExportTimestamp`, `RowNumber` | Giữ trong audit hoặc bỏ khỏi bảng phân tích theo chính sách |
| Trường ngoài phạm vi/không rõ | `TempField`, `LegacyFlag` | Ghi nhận và hỏi chủ dữ liệu trước khi loại |

### 7.2. Phát hiện cột thừa

~~~powerquery
ExtraColumns = List.Difference(
    Table.ColumnNames(Renamed),
    CanonicalColumns
)
~~~

Danh sách này nên được ghi vào bảng audit theo từng tệp. Nếu có cột thừa mới, người vận hành biết tệp nào thay đổi và có thể quyết định:

- Chấp nhận và thêm vào schema chuẩn.
- Giữ ở vùng staging nhưng không đưa vào mô hình phân tích.
- Loại bỏ sau khi xác nhận không cần thiết.
- Cách ly tệp nếu thay đổi làm sai định nghĩa dữ liệu.

Không âm thầm bỏ cột mới mà không lưu dấu vết. Một cột `RefundAmount` xuất hiện có thể ảnh hưởng trực tiếp đến cách tính Net Revenue.

## 8. Chuẩn hóa thứ tự và kiểu dữ liệu

### 8.1. Thứ tự cột

Sau khi mọi cột chuẩn đã tồn tại, sắp xếp theo một danh sách duy nhất:

~~~powerquery
Ordered = Table.ReorderColumns(
    Selected,
    CanonicalColumns,
    MissingField.UseNull
)
~~~

Thứ tự cột giúp bảng dễ đọc và giảm lỗi ở những bước downstream có tham chiếu cấu trúc. Tuy vậy, thứ tự cột không thay thế việc kiểm tra tên cột; các phép ghép vẫn cần dựa trên tên.

### 8.2. Kiểu dữ liệu

Sau khi Append hoặc trước khi Append, thống nhất kiểu dữ liệu cho từng cột:

| Cột | Kiểu đích | Lỗi cần chú ý |
|---|---|---|
| OrderID | Text | Mất số 0 đầu nếu tự chuyển thành số |
| OrderDate | Date | Ngày text khác locale |
| StoreCode | Text | Mã cửa hàng bị chuyển kiểu |
| ProductCode | Text | Mã có số 0 đầu |
| Qty | Whole Number | Chuỗi số, số thập phân hoặc ký tự |
| Net_kVND | Fixed Decimal/Currency | Dấu thập phân, dấu phân cách hàng nghìn |
| Status | Text | Khoảng trắng, chữ hoa/thường, giá trị ngoài danh mục |
| Channel | Text | Giá trị null do thiếu cột hoặc thiếu dữ liệu |
| CampaignCode | Text | Mã không tồn tại trong danh mục |

Không dùng `Changed Type` tự động mà không kiểm tra locale. Ví dụ `1.234,50` và `1,234.50` có thể được hiểu khác nhau. Chọn culture theo định dạng nguồn đã xác nhận, không theo ngôn ngữ máy đang refresh.


## 9. Xây dựng hàm chuẩn hóa một tệp

Để không lặp lại các bước cho từng tệp, tạo một query function tên `fxNormalizeSales`. Hàm nhận binary của tệp và tên tệp, sau đó trả về một record gồm:

- `Data`: bảng đã chuẩn hóa theo schema chuẩn.
- `Audit`: thông tin cột thiếu, cột thừa và số dòng của tệp.

Ví dụ dùng workbook Excel có **Excel Table tên Sales** trong từng tệp. Dùng Table thay vì chọn vị trí cột cố định giúp nguồn ổn định hơn khi người dùng đổi thứ tự cột trên worksheet.

### 9.1. Khai báo schema và alias

Trong Power Query, tạo Blank Query, mở Advanced Editor và đặt tên query là `fxNormalizeSales`. Dán toàn bộ hàm sau:

~~~powerquery
(fileContent as binary, fileName as text) as record =>
let
    RequiredColumns = {
        "OrderID",
        "OrderDate",
        "StoreCode",
        "ProductCode",
        "Qty",
        "Net_kVND",
        "Status"
    },

    OptionalColumns = {
        "Channel",
        "CampaignCode"
    },

    CanonicalColumns =
        List.Combine({RequiredColumns, OptionalColumns}),

    AliasPairs = {
        {"Order ID", "OrderID"},
        {"Order Date", "OrderDate"},
        {"Store Code", "StoreCode"},
        {"Product Code", "ProductCode"},
        {"Quantity", "Qty"},
        {"Net Revenue (kVND)", "Net_kVND"}
    },

    Workbook = Excel.Workbook(fileContent, null, true),

    SalesTables = Table.SelectRows(
        Workbook,
        each [Kind] = "Table" and [Item] = "Sales"
    ),

    Raw =
        if Table.IsEmpty(SalesTables) then
            error Error.Record(
                "Source.MissingSalesTable",
                "Không tìm thấy Excel Table tên Sales.",
                [FileName = fileName]
            )
        else
            SalesTables{0}[Data],

    CleanHeaders = Table.TransformColumnNames(
        Raw,
        each Text.Trim(Text.Clean(_))
    ),

    AliasTargets = List.Distinct(
        List.Transform(AliasPairs, each _{1})
    ),

    AliasCollisions = List.Select(
        AliasTargets,
        (target) =>
            let
                AliasSources = List.Transform(
                    List.Select(AliasPairs, each _{1} = target),
                    each _{0}
                ),

                PresentAliases = List.Select(
                    AliasSources,
                    each Table.HasColumns(CleanHeaders, _)
                ),

                HasCanonical = Table.HasColumns(CleanHeaders, target)
            in
                (HasCanonical and not List.IsEmpty(PresentAliases))
                    or List.Count(PresentAliases) > 1
    ),

    CheckedHeaders =
        if not List.IsEmpty(AliasCollisions) then
            error Error.Record(
                "Schema.AliasCollision",
                "Tệp có nhiều cột cùng ánh xạ về một tên chuẩn.",
                [
                    FileName = fileName,
                    ConflictingTargets = AliasCollisions
                ]
            )
        else
            CleanHeaders,

    Renamed = List.Accumulate(
        AliasPairs,
        CheckedHeaders,
        (state, pair) =>
            if Table.HasColumns(state, pair{0}) then
                Table.RenameColumns(state, {pair})
            else
                state
    ),

    MissingRequired = List.Difference(
        RequiredColumns,
        Table.ColumnNames(Renamed)
    ),

    Validated =
        if not List.IsEmpty(MissingRequired) then
            error Error.Record(
                "Schema.MissingRequiredColumns",
                "Tệp thiếu cột bắt buộc theo hợp đồng schema.",
                [
                    FileName = fileName,
                    MissingColumns = MissingRequired
                ]
            )
        else
            Renamed,

    MissingOptional = List.Difference(
        OptionalColumns,
        Table.ColumnNames(Validated)
    ),

    WithOptionalColumns = List.Accumulate(
        MissingOptional,
        Validated,
        (state, columnName) =>
            Table.AddColumn(
                state,
                columnName,
                each null,
                type nullable text
            )
    ),

    ExtraColumns = List.Difference(
        Table.ColumnNames(WithOptionalColumns),
        CanonicalColumns
    ),

    Selected = Table.SelectColumns(
        WithOptionalColumns,
        CanonicalColumns,
        MissingField.UseNull
    ),

    Typed = Table.TransformColumnTypes(
        Selected,
        {
            {"OrderID", type text},
            {"OrderDate", type date},
            {"StoreCode", type text},
            {"ProductCode", type text},
            {"Qty", Int64.Type},
            {"Net_kVND", Currency.Type},
            {"Status", type text},
            {"Channel", type text},
            {"CampaignCode", type text}
        },
        "vi-VN"
    ),

    WithSourceFile = Table.AddColumn(
        Typed,
        "SourceFile",
        each fileName,
        type text
    ),

    OutputColumns =
        List.Combine({CanonicalColumns, {"SourceFile"}}),

    Ordered = Table.ReorderColumns(
        WithSourceFile,
        OutputColumns
    ),

    Audit = [
        FileName = fileName,
        Status = "OK",
        RowCount = Table.RowCount(Ordered),
        MissingOptionalColumns = Text.Combine(MissingOptional, "; "),
        ExtraColumns = Text.Combine(ExtraColumns, "; "),
        OutputColumns = Text.Combine(OutputColumns, "; ")
    ]
in
    [
        Data = Ordered,
        Audit = Audit
    ]
~~~

### 9.2. Hàm thực hiện những gì?

| Bước | Mục đích | Khi có vấn đề |
|---|---|---|
| Đọc workbook | Tìm Excel Table tên Sales | Không có bảng thì báo lỗi tệp |
| Làm sạch header | Bỏ ký tự điều khiển và khoảng trắng thừa | Header vẫn phải ánh xạ được |
| Kiểm tra alias collision | Ngăn hai tên cùng đổ vào một cột chuẩn | Cách ly tệp để xử lý |
| Rename | Đổi tên thay thế về tên chuẩn | Alias không tồn tại được bỏ qua |
| Kiểm cột bắt buộc | Xác nhận đủ trường cốt lõi | Tệp bị đánh dấu lỗi |
| Thêm cột tùy chọn | Bổ sung cột thiếu bằng null | Không làm mất dòng nguồn |
| Phát hiện cột thừa | Ghi danh sách ngoài schema | Đưa vào audit để xem xét |
| Select Columns | Chọn đúng schema chuẩn | Cột thừa không đi vào bảng chuẩn |
| Transform Types | Chuẩn hóa kiểu dữ liệu | Giá trị không chuyển được sẽ thành cell error |
| Thêm SourceFile | Truy vết nguồn của từng dòng | Giữ lại tên tệp |
| Reorder | Đưa cột về thứ tự chuẩn | Đầu ra có cấu trúc ổn định |

Hàm dùng `Table.HasColumns` để kiểm tra sự tồn tại của cột. Phần AliasCollisions phát hiện trường hợp một tệp có cả tên chuẩn và tên thay thế, hoặc có nhiều alias cùng trỏ về một cột chuẩn. Không tự chọn một trong hai cột vì có thể làm mất dữ liệu.

### 9.3. Điều chỉnh hàm theo nguồn thực tế

- Nếu mỗi tệp dùng tên Excel Table khác nhau, thay điều kiện `[Item] = "Sales"` bằng quy tắc chọn bảng đã được thống nhất.
- Nếu nguồn là worksheet thay vì Excel Table, chọn đúng sheet theo `Kind` và `Item`, rồi dùng `Table.PromoteHeaders` một lần.
- Nếu dữ liệu CSV, dùng `Csv.Document` với delimiter, encoding và culture đã xác nhận; không áp dụng `Excel.Workbook`.
- Nếu tên alias thay đổi, cập nhật `AliasPairs` và kiểm thử trên một bản sao đại diện.
- Nếu Channel hoặc CampaignCode trở thành bắt buộc, chuyển chúng từ OptionalColumns sang RequiredColumns và cập nhật quy trình phê duyệt.

Culture `vi-VN` trong ví dụ phù hợp khi dữ liệu số/ngày được xuất theo quy ước Việt Nam. Nếu nguồn dùng định dạng khác, chọn culture đúng với nguồn và kiểm tra bằng dữ liệu thực. Đừng đổi culture chỉ để loại bỏ lỗi.


## 10. Đọc các tệp trong thư mục và bắt lỗi từng tệp

Sau khi có function `fxNormalizeSales`, tạo một query đọc thư mục. Trong ví dụ, tạo parameter dạng Text tên `pFolderPath` chứa đường dẫn thư mục dữ liệu đầu vào.

### 10.1. Query staging: stgSalesFileAttempts

~~~powerquery
let
    Source = Folder.Files(pFolderPath),

    EligibleFiles = Table.SelectRows(
        Source,
        each
            Text.Lower([Extension]) = ".xlsx" and
            not Text.StartsWith([Name], "~$") and
            [Attributes]?[Hidden]? <> true
    ),

    WithAttempt = Table.AddColumn(
        EligibleFiles,
        "Attempt",
        each
            try
                let
                    Normalized = fxNormalizeSales(
                        [Content],
                        [#"Folder Path"] & [Name]
                    ),
                    Data = Normalized[Data],
                    RowCount = Table.RowCount(Data)
                in
                    if RowCount >= 0 then
                        Normalized
                    else
                        error Error.Record(
                            "Source.InvalidRowCount",
                            "Không xác định được số dòng của tệp.",
                            [FileName = [Name]]
                        )
    ),

    Result = Table.SelectColumns(
        WithAttempt,
        {"Folder Path", "Name", "Extension", "Attempt"}
    )
in
    Result
~~~

`Folder.Files` đọc tệp trong thư mục và các thư mục con. Nếu chỉ muốn đọc đúng một thư mục, không đi sâu vào thư mục con, có thể cân nhắc `Folder.Contents`.

Bước lọc loại:

- Tệp không phải XLSX.
- Tệp tạm do Excel tạo có tên bắt đầu bằng `~$`.
- Tệp được đánh dấu hidden.

`try ...` giữ lỗi của từng tệp trong cột Attempt. Nhờ vậy, một tệp lỗi không nhất thiết làm mất khả năng xem kết quả của các tệp hợp lệ khác.

Trong query mẫu, `Table.RowCount(Data)` buộc bước chuẩn hóa phải xác định được cấu trúc và số dòng ngay trong phạm vi `try`, để lỗi thiếu bảng hoặc thiếu cột bắt buộc được ghi vào Attempt. Lỗi chuyển kiểu ở từng ô vẫn được kiểm tra riêng bằng SalesTypeErrors. Hàm nhận đường dẫn thư mục ghép với tên tệp làm SourceFile để phân biệt hai tệp trùng tên ở các thư mục con.

### 10.2. Vì sao phải giữ query staging?

`stgSalesFileAttempts` là điểm kiểm soát chung cho ba đầu ra:

1. Bảng dữ liệu đã Append từ các tệp thành công.
2. Bảng audit về cột thiếu/cột thừa.
3. Bảng lỗi cho các tệp không đọc hoặc không đạt schema.

Không xóa query staging sau khi tạo bảng Append. Các query đầu ra nên tham chiếu cùng một staging query để quy trình có thể kiểm tra và tái hiện.

## 11. Tạo bảng Append chỉ từ tệp hợp lệ

Tạo query mới tên `SalesCombined` và tham chiếu `stgSalesFileAttempts`.

~~~powerquery
let
    Attempts = stgSalesFileAttempts,

    SuccessfulFiles = Table.SelectRows(
        Attempts,
        each [Attempt][HasError] = false
    ),

    NormalizedTables = List.Transform(
        SuccessfulFiles[Attempt],
        each _[Value][Data]
    ),

    CanonicalOutputColumns = {
        "OrderID",
        "OrderDate",
        "StoreCode",
        "ProductCode",
        "Qty",
        "Net_kVND",
        "Status",
        "Channel",
        "CampaignCode",
        "SourceFile"
    },

    Combined =
        if List.IsEmpty(NormalizedTables) then
            #table(CanonicalOutputColumns, {})
        else
            Table.Combine(NormalizedTables),

    Selected = Table.SelectColumns(
        Combined,
        CanonicalOutputColumns,
        MissingField.UseNull
    ),

    Ordered = Table.ReorderColumns(
        Selected,
        CanonicalOutputColumns,
        MissingField.UseNull
    )
in
    Ordered
~~~

Kết quả có schema cố định dù một số tệp không có Channel hoặc CampaignCode. Các dòng từ tệp thiếu hai cột đó sẽ có null ở những trường tương ứng.

Nếu không có tệp nào hợp lệ, query trả về bảng rỗng với đúng tên cột chuẩn. Điều này giúp các query phụ thuộc có cấu trúc nhất quán, nhưng báo cáo phát hành vẫn phải kiểm tra số tệp thành công; bảng rỗng không được hiểu nhầm là doanh thu bằng 0.


## 12. Tạo bảng SchemaAudit để theo dõi thay đổi từng tệp

Tạo query mới tên `SchemaAudit`. Query này chỉ lấy record audit từ các tệp chuẩn hóa thành công.

~~~powerquery
let
    Attempts = stgSalesFileAttempts,

    SuccessfulFiles = Table.SelectRows(
        Attempts,
        each [Attempt][HasError] = false
    ),

    AuditRecords = List.Transform(
        SuccessfulFiles[Attempt],
        each _[Value][Audit]
    ),

    Result =
        if List.IsEmpty(AuditRecords) then
            #table(
                {
                    "FileName",
                    "Status",
                    "RowCount",
                    "MissingOptionalColumns",
                    "ExtraColumns",
                    "OutputColumns"
                },
                {}
            )
        else
            Table.FromRecords(AuditRecords)
in
    Result
~~~

### 12.1. Audit kỳ vọng với ba tệp mẫu

| FileName | Status | RowCount | MissingOptionalColumns | ExtraColumns |
|---|---|---:|---|---|
| Sales_HCM_2026-11.xlsx | OK | 2 | Channel; CampaignCode | |
| Sales_HN_2026-11.xlsx | OK | 2 | CampaignCode | |
| Sales_DN_2026-11.xlsx | OK | 2 | Channel | |

Audit cho biết tệp nào thiếu trường tùy chọn và tệp nào có cột ngoài hợp đồng. Cột bị thiếu đã được thêm null vào dữ liệu chuẩn; audit giữ lại lý do để người vận hành phân biệt với null của từng giao dịch.

Nếu xuất hiện ExtraColumns như `RefundAmount` hoặc `TaxAmount`, không nên xóa dấu vết. Chủ dữ liệu cần xác nhận trường mới có làm thay đổi cách định nghĩa doanh thu thuần hay không.

## 13. Tạo bảng FileErrors để cách ly tệp không đạt schema

Tạo query `FileErrors` để hiển thị các tệp mà hàm chuẩn hóa trả về lỗi.

~~~powerquery
let
    Attempts = stgSalesFileAttempts,

    FailedFiles = Table.SelectRows(
        Attempts,
        each [Attempt][HasError] = true
    ),

    WithErrorReason = Table.AddColumn(
        FailedFiles,
        "ErrorReason",
        each [Attempt][Error][Reason],
        type text
    ),

    WithErrorMessage = Table.AddColumn(
        WithErrorReason,
        "ErrorMessage",
        each [Attempt][Error][Message],
        type text
    ),

    Result = Table.SelectColumns(
        WithErrorMessage,
        {"Folder Path", "Name", "Extension", "ErrorReason", "ErrorMessage"}
    )
in
    Result
~~~

Ví dụ, nếu tệp `Sales_DN_2026-11.xlsx` thiếu cột bắt buộc Net_kVND, nó sẽ không xuất hiện trong SalesCombined. FileErrors hiển thị tên tệp và lý do `Schema.MissingRequiredColumns`.

### 13.1. Quy trình xử lý tệp lỗi

1. Mở FileErrors và xác định tệp lỗi.
2. Đọc ErrorMessage để biết cột bắt buộc hoặc cấu trúc bị thiếu.
3. Mở tệp nguồn trên bản sao hoặc môi trường kiểm tra.
4. Xác minh liệu cột bị đổi tên, bị xóa hay chưa được xuất.
5. Yêu cầu nguồn gửi lại hoặc xin chủ dữ liệu phê duyệt mapping.
6. Chỉ refresh lại khi đã sửa nguồn hoặc cập nhật hợp đồng schema có kiểm soát.
7. Kiểm tra tệp chuyển từ FileErrors sang SchemaAudit và xuất hiện trong SalesCombined.

Không tự tạo cột bắt buộc bằng null chỉ để tệp vượt qua bước kiểm tra. Cách đó khiến dữ liệu thiếu vẫn đi vào KPI.

## 14. Kiểm tra lỗi kiểu dữ liệu sau khi Append

Có đủ cột chưa đồng nghĩa giá trị đã đúng kiểu. Ví dụ, cột Net_kVND tồn tại nhưng một dòng có chuỗi `"N/A"`; bước đổi kiểu có thể tạo cell error.

Tạo query `SalesTypeErrors`:

~~~powerquery
let
    Source = SalesCombined,

    ErrorRows = Table.SelectRowsWithErrors(
        Source,
        {
            "OrderDate",
            "Qty",
            "Net_kVND"
        }
    )
in
    ErrorRows
~~~

Query này giữ các dòng có lỗi ở cột kiểu dữ liệu quan trọng để người vận hành điều tra. Có thể mở rộng danh sách kiểm tra sang StoreCode, ProductCode, Status hoặc các cột khác theo hợp đồng dữ liệu.

### 14.1. Chặn phát hành khi còn lỗi kiểu

Query `SalesReady` được định nghĩa đầy đủ ở mục 17.1 để kiểm tra đồng thời tệp lỗi schema, cột thừa chưa duyệt, lỗi kiểu dữ liệu và trường hợp không có tệp hợp lệ. Chỉ tạo **một** query mang tên này; dùng SalesReady làm nguồn cho mô hình dữ liệu hoặc PivotTable sau khi cổng phát hành đạt.

FileErrors và SalesTypeErrors nên được load ra vùng kiểm tra riêng hoặc theo dõi trong quy trình vận hành; không ẩn lỗi chỉ để refresh thành công.

### 14.2. Chọn culture và xử lý giá trị không hợp lệ

Ví dụ `"1.234,50"` và `"1,234.50"` có thể biểu diễn cùng một số nhưng theo hai quy ước phân cách khác nhau.

- Dùng culture theo hệ thống nguồn đã xác nhận.
- Kiểm thử một số giá trị đại diện: số nguyên, số thập phân, số âm, null và chuỗi lỗi.
- Không dùng Replace Errors with 0 cho doanh thu nếu 0 không phải giá trị thật.
- Giữ dòng lỗi cùng SourceFile để truy vết.
- Nếu một tệp có định dạng locale khác, xử lý ở hàm dành riêng cho nguồn đó hoặc chuẩn hóa upstream; không đổi culture toàn bộ thư mục theo một tệp ngoại lệ.

## 15. Kiểm tra kết quả Append với dữ liệu mẫu

Sau khi ba tệp mẫu được chuẩn hóa và ghép, SalesCombined có sáu dòng.

| OrderID | OrderDate | StoreCode | ProductCode | Qty | Net_kVND | Status | Channel | CampaignCode | SourceFile |
|---|---|---|---|---:|---:|---|---|---|---|
| O301 | 2026-11-03 | HCM01 | P01 | 2 | 180 | COMPLETED | null | null | Sales_HCM_2026-11.xlsx |
| O302 | 2026-11-04 | HCM01 | P02 | 1 | 120 | COMPLETED | null | null | Sales_HCM_2026-11.xlsx |
| O401 | 2026-11-05 | HN01 | P01 | 2 | 200 | COMPLETED | ONLINE | null | Sales_HN_2026-11.xlsx |
| O402 | 2026-11-06 | HN01 | P02 | 1 | 150 | COMPLETED | STORE | null | Sales_HN_2026-11.xlsx |
| O501 | 2026-11-07 | DN01 | P01 | 1 | 90 | COMPLETED | null | NOV-A | Sales_DN_2026-11.xlsx |
| O502 | 2026-11-08 | DN01 | P02 | 3 | 210 | COMPLETED | null | NOV-B | Sales_DN_2026-11.xlsx |

Trong bảng minh họa, SourceFile được rút gọn còn tên tệp; query thực tế lưu cả đường dẫn thư mục và tên tệp. Thứ tự dòng do Folder.Files/Table.Combine trả về không phải hợp đồng; nếu cần thứ tự hiển thị cố định, tạo bước Sort riêng sau khi dữ liệu đã đạt kiểm tra.

### 15.1. Đối soát số dòng và KPI

| Chỉ tiêu | Tệp A | Tệp B | Tệp C | Sau Append |
|---|---:|---:|---:|---:|
| Số dòng | 2 | 2 | 2 | 6 |
| Tổng Qty | 3 | 3 | 4 | 10 |
| Tổng Net_kVND | 300 | 350 | 300 | 950 |

Tổng sau Append:

- Số dòng: 2 + 2 + 2 = **6**.
- Tổng Qty: 3 + 3 + 4 = **10**.
- Tổng Net: 300 + 350 + 300 = **950 nghìn VND**.

Nếu số dòng đúng nhưng tổng Net không khớp, kiểm tra kiểu dữ liệu, dòng lỗi, cột bị ánh xạ sai, file trùng và các bước lọc trước Append.

### 15.2. Kiểm tra khóa và nguồn

Ngoài tổng KPI, kiểm tra:

- OrderID có rỗng hoặc trùng giữa các tệp không?
- Một tệp có bị đưa vào thư mục hai lần hoặc có bản sao tên khác không?
- SourceFile có ghi đúng nguồn cho mọi dòng không?
- Status có nằm trong danh mục hợp lệ không?
- Có tệp nào nằm trong FileErrors mà người vận hành chưa xử lý không?
- Có cột mới trong SchemaAudit chưa được phê duyệt không?

Không chỉ kiểm tổng tiền: hai tệp bị trùng và một tệp bị thiếu có thể làm số dòng/tổng sai nhưng đôi khi tổng vẫn gần nhau, khiến lỗi khó nhận biết.

## 16. Quy trình thao tác bằng giao diện Power Query

Với các tệp đã có schema đồng nhất, có thể dùng giao diện:

1. Đưa các tệp vào cùng một thư mục nguồn.
2. Chọn **Data → Get Data → From File → From Folder**.
3. Chọn đúng thư mục và bấm **Transform Data**.
4. Lọc extension, loại tệp tạm và tệp hidden.
5. Mở nội dung tệp và chọn đúng Excel Table hoặc worksheet.
6. Tạo query function để chuẩn hóa từng tệp nếu schema khác nhau.
7. Thêm cột chứa kết quả `try` cho từng tệp.
8. Tách tệp thành công, audit và lỗi.
9. Append các bảng đã chuẩn hóa.
10. Kiểm tra kiểu dữ liệu, số dòng, khóa và tổng KPI.
11. Load dữ liệu chuẩn vào Data Model hoặc worksheet theo nhu cầu.
12. Lưu quy tắc cập nhật và kiểm tra lại sau lần refresh tiếp theo.

Nếu các tệp hoàn toàn giống nhau về schema, tính năng **Combine & Transform** có thể tự sinh hàm mẫu. Khi schema thay đổi, hãy xem lại hàm mẫu và các bước tự động sinh; không mặc định rằng query kết hợp tự thích nghi với mọi cột mới.

## 17. Cổng kiểm soát trước khi phát hành

Một quy trình Append nên phân biệt ba trạng thái:

- **Refresh kỹ thuật thành công:** query chạy xong.
- **Schema đạt:** tệp có cấu trúc phù hợp với hợp đồng đã duyệt.
- **Dữ liệu đạt:** kiểu dữ liệu, khóa và KPI vượt qua đối soát.

Chỉ trạng thái cuối cùng mới đủ điều kiện đưa dữ liệu vào báo cáo quản trị.

### 17.1. Cập nhật SalesReady để chặn các lỗi chưa xử lý

Sử dụng query SalesReady làm cổng phát hành:

~~~powerquery
let
    Source = SalesCombined,

    SchemaErrors = FileErrors,
    TypeErrors = SalesTypeErrors,

    SuccessfulFileCount = Table.RowCount(SchemaAudit),
    SchemaErrorCount = Table.RowCount(SchemaErrors),
    TypeErrorCount = Table.RowCount(TypeErrors),

    ExtraSchemaFiles = Table.SelectRows(
        SchemaAudit,
        each
            [ExtraColumns] <> null and
            Text.Trim([ExtraColumns]) <> ""
    ),

    ExtraSchemaCount = Table.RowCount(ExtraSchemaFiles),

    Result =
        if SuccessfulFileCount = 0 then
            error Error.Record(
                "Release.NoValidFiles",
                "Không có tệp nào đạt schema để phát hành.",
                []
            )
        else if SchemaErrorCount > 0 then
            error Error.Record(
                "Release.SchemaErrors",
                "Còn tệp lỗi schema chưa được xử lý.",
                [FileErrorCount = SchemaErrorCount]
            )
        else if ExtraSchemaCount > 0 then
            error Error.Record(
                "Release.UnapprovedColumns",
                "Có cột ngoài schema chưa được xem xét.",
                [FileCount = ExtraSchemaCount]
            )
        else if TypeErrorCount > 0 then
            error Error.Record(
                "Release.TypeErrors",
                "Còn lỗi kiểu dữ liệu trong dữ liệu đã Append.",
                [ErrorRowCount = TypeErrorCount]
            )
        else
            Source
in
    Result
~~~

Đây là chính sách strict mode: mọi tệp lỗi hoặc cột mới chưa duyệt đều chặn phát hành. Nếu tổ chức cho phép một số tệp được cách ly mà vẫn phát hành phần dữ liệu hợp lệ, cần có phê duyệt rõ về phạm vi thiếu dữ liệu và ghi trạng thái cảnh báo trên báo cáo. Không tự bỏ qua FileErrors mà không thông báo.

### 17.2. Cột thừa đã được phê duyệt

Khi chủ dữ liệu xác nhận một trường mới không cần cho mô hình, có thể:

- Giữ trường đó trong staging/audit để truy vết.
- Cập nhật danh sách cột được phép bỏ qua trong hợp đồng schema.
- Ghi người phê duyệt, ngày áp dụng và lý do.
- Kiểm thử refresh sau khi cập nhật mapping.

Không xóa tên cột khỏi audit chỉ để SalesReady chuyển sang PASS. Audit cần phản ánh schema nguồn thực tế.

## 18. Kiểm tra khóa nghiệp vụ và bản ghi trùng sau Append

Chuẩn hóa schema không tự bảo đảm các dòng không bị trùng. Một tệp có thể được copy hai lần vào thư mục, hoặc một dòng POS có thể xuất hiện ở nhiều lần export.

### 18.1. Kiểm tra OrderID

Nếu mỗi OrderID chỉ xuất hiện một lần trong dữ liệu đầu ra, tạo query kiểm tra:

~~~powerquery
let
    Source = SalesReady,

    Grouped = Table.Group(
        Source,
        {"OrderID"},
        {
            {"RowCount", each Table.RowCount(_), Int64.Type},
            {
                "SourceFiles",
                each Text.Combine(
                    List.Distinct([SourceFile]),
                    "; "
                ),
                type text
            }
        }
    ),

    DuplicateOrders = Table.SelectRows(
        Grouped,
        each [OrderID] = null or [RowCount] > 1
    )
in
    DuplicateOrders
~~~

Nếu grain nguồn thực tế là order line, OrderID có thể lặp hợp lệ. Khi đó, kiểm tra bằng khóa dòng như OrderLineID hoặc khóa kết hợp đã được chủ dữ liệu phê duyệt. Không áp dụng quy tắc duy nhất của OrderID cho bảng chi tiết đơn hàng.

### 18.2. Kiểm tra tệp bị nạp lặp

Có thể kiểm tra danh sách tệp và số dòng theo nguồn:

~~~powerquery
let
    Source = SalesReady,

    ByFile = Table.Group(
        Source,
        {"SourceFile"},
        {
            {"Rows", each Table.RowCount(_), Int64.Type},
            {
                "NetTotal_kVND",
                each List.Sum(List.RemoveNulls([Net_kVND])),
                Currency.Type
            }
        }
    )
in
    ByFile
~~~

So sánh với danh mục tệp kỳ vọng hoặc manifest từ quy trình nhận dữ liệu. Tên tệp khác nhau không chứng minh nội dung khác nhau; nếu cần phát hiện bản sao nội dung, hãy dùng checksum/hash ở bước tiếp nhận ngoài Power Query hoặc khóa nghiệp vụ thích hợp.

## 19. Hiệu năng và vận hành thư mục

### 19.1. Giữ query staging gọn

- Chỉ giữ các cột cần thiết từ Folder.Files sau khi đã chọn Content, Name và metadata cần kiểm tra.
- Lọc extension và tệp tạm trước khi gọi function.
- Tránh đọc lại workbook nhiều lần trong cùng một nhánh query.
- Dùng Excel Table có tên ổn định thay vì chọn cột theo vị trí.
- Tránh thêm định dạng hoặc bước biến đổi không cần thiết trong từng tệp.
- Chỉ dùng Table.Buffer khi đã đo và có lý do cụ thể; buffer có thể tăng bộ nhớ và không phải cách mặc định để làm query nhanh hơn.

### 19.2. Không để file tạm lọt vào luồng

Thư mục nguồn có thể chứa:

- Tệp Excel tạm bắt đầu bằng ~$.
- File archive hoặc file khác extension.
- Bản xuất nháp chưa hoàn tất.
- Tệp cũ được giữ lại để đối chiếu.
- File đặt trong thư mục con.

Xác định quy tắc tiếp nhận: thư mục Incoming chỉ chứa file sẵn sàng, file đã xử lý được chuyển sang Archive, và mỗi kỳ có manifest danh sách file mong đợi. Nếu dùng Folder.Files, nhớ rằng hàm đọc cả thư mục con.

### 19.3. Refresh có thể lặp lại

Một quy trình tốt cần cho phép refresh nhiều lần mà không thay đổi kết quả ngoài dự kiến:

- Không tự cộng dồn dữ liệu từ lần refresh trước; query phải đọc lại nguồn theo quy tắc đã định.
- Không để output cũ hoặc bản append thủ công nằm chung với kết quả query.
- Kiểm tra file bị thêm, xóa, đổi tên hoặc sửa nội dung.
- Giữ SourceFile và thời điểm tiếp nhận nếu cần audit theo lần nạp.
- Kiểm tra các query downstream, Data Model, PivotTable và dashboard sau khi schema thay đổi.

Nếu thư mục là nguồn lịch sử, việc xóa file có thể làm dữ liệu biến mất khỏi lần refresh sau. Cần có chính sách lưu trữ và retention rõ ràng.

## 20. Lỗi thường gặp và cách phòng tránh

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Nghĩ Append ghép theo vị trí cột | Hiểu sai kết quả khi cột đổi thứ tự | Nhớ rằng ghép theo tên cột; chuẩn hóa tên trước |
| Không chuẩn hóa alias | Một trường bị tách thành hai cột | Dùng alias map được duyệt |
| Dùng MissingField.UseNull cho mọi cột | Cột bắt buộc thiếu bị che thành null | Kiểm RequiredColumns trước |
| Bỏ cột thừa ngay mà không audit | Không nhận ra nguồn vừa thêm trường nghiệp vụ | Ghi ExtraColumns theo từng file |
| Rename khi cả alias và tên chuẩn cùng tồn tại | Xung đột hoặc mất thông tin | Kiểm AliasCollisions trước rename |
| Chỉ ReorderColumns | Cột thiếu vẫn không được tạo | Thêm cột trước, sau đó mới Reorder |
| Chọn worksheet theo vị trí cột | Đổi thứ tự cột làm mapping sai | Dùng tên cột và Excel Table ổn định |
| Đổi mọi lỗi số thành 0 | Sai doanh thu và che dữ liệu bẩn | Giữ lỗi trong query kiểm tra |
| Bỏ qua FileErrors | Phát hành dữ liệu thiếu một phần nguồn | Có cổng phát hành và phê duyệt |
| Không giữ SourceFile | Khó truy ngược dòng sai | Thêm metadata nguồn |
| Đưa file tạm vào Folder.Files | Đọc file chưa hoàn tất hoặc file lock | Loại hidden và tên bắt đầu bằng ~$ |
| Không kiểm tệp trùng | Doanh thu bị nhân đôi | Manifest, khóa dòng và kiểm tra nguồn |
| Dùng một culture cho nguồn khác định dạng | Ngày/số bị parse sai | Culture theo hợp đồng từng nguồn |
| Cho phép cột mới đi thẳng vào mô hình | Schema downstream thay đổi bất ngờ | Audit và phê duyệt schema drift |
| Coi refresh thành công là dữ liệu đạt | KPI sai nhưng báo cáo vẫn load | Đối soát dòng, khóa, kiểu và tổng |

## 21. Bài tập thực hành độc lập

Một nhóm BI nhận ba tệp bán hàng trong cùng một thư mục. Mỗi tệp có hai dòng dữ liệu:

**Tệp A — HCM**

| OrderID | OrderDate | StoreCode | ProductCode | Qty | Net_kVND | Status |
|---|---|---|---|---:|---:|---|
| O301 | 2026-11-03 | HCM01 | P01 | 2 | 180 | COMPLETED |
| O302 | 2026-11-04 | HCM01 | P02 | 1 | 120 | COMPLETED |

**Tệp B — HN**

| StoreCode | OrderID | ProductCode | OrderDate | Net_kVND | Qty | Status | Channel |
|---|---|---|---|---:|---:|---|---|
| HN01 | O401 | P01 | 2026-11-05 | 200 | 2 | COMPLETED | ONLINE |
| HN01 | O402 | P02 | 2026-11-06 | 150 | 1 | COMPLETED | STORE |

**Tệp C — DN**

| OrderID | OrderDate | StoreCode | ProductCode | Qty | Net_kVND | Status | CampaignCode |
|---|---|---|---|---:|---:|---|---|
| O501 | 2026-11-07 | DN01 | P01 | 1 | 90 | COMPLETED | NOV-A |
| O502 | 2026-11-08 | DN01 | P02 | 3 | 210 | COMPLETED | NOV-B |

Hợp đồng schema quy định OrderID, OrderDate, StoreCode, ProductCode, Qty, Net_kVND và Status là bắt buộc; Channel và CampaignCode là tùy chọn. Có thêm một tệp D bị thiếu Net_kVND và một tệp E có cột mới RefundAmount.

### Yêu cầu

1. Giải thích vì sao tệp B có thứ tự cột khác vẫn có thể Append đúng theo tên.
2. Xây dựng schema chuẩn và phân loại cột bắt buộc/tùy chọn.
3. Viết bước thêm Channel và CampaignCode với null khi thiếu.
4. Viết alias map cho Order ID, Store Code và Net Revenue (kVND).
5. Xác định hành vi với tệp D và E.
6. Tạo function trả về Data và Audit.
7. Tạo staging query dùng Folder.Files và try để tách tệp thành công/lỗi.
8. Viết query SchemaAudit, FileErrors và SalesCombined.
9. Đối soát số dòng, Qty và Net_kVND sau Append.
10. Nêu điều kiện để SalesReady được phép phát hành.

### Gợi ý tự đối chiếu

- Ba tệp A/B/C có 6 dòng hợp lệ.
- Tổng Qty = 10.
- Tổng Net_kVND = 950 nghìn VND.
- Tệp A thiếu Channel và CampaignCode; tệp B thiếu CampaignCode; tệp C thiếu Channel.
- Tệp D thiếu trường bắt buộc Net_kVND nên phải vào FileErrors.
- Tệp E có RefundAmount nên ghi nhận ExtraColumns; chặn phát hành cho đến khi chủ dữ liệu xác nhận và cập nhật schema hoặc phê duyệt cách xử lý.
- Sau chuẩn hóa, các cột đầu ra theo đúng thứ tự hợp đồng; Channel/CampaignCode thiếu được điền null; SourceFile cho phép truy vết.
- SalesReady chỉ PASS khi có ít nhất một tệp hợp lệ, không còn file lỗi chưa xử lý, không có cột mới chưa duyệt và không có lỗi kiểu dữ liệu trọng yếu.

## 22. Bộ kiểm thử nghiệm thu và checklist phát hành

### 22.1. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Append hai bảng có thứ tự cột khác nhau | Giá trị khớp theo tên cột |
| **AC-02** | Tệp thiếu Channel | Cột Channel được tạo với null |
| **AC-03** | Tệp thiếu CampaignCode | Cột CampaignCode được tạo với null |
| **AC-04** | Tệp thiếu OrderID | Tệp bị đưa vào FileErrors |
| **AC-05** | Tệp thiếu Net_kVND | Tệp bị đưa vào FileErrors |
| **AC-06** | Header có khoảng trắng đầu/cuối | CleanHeaders chuẩn hóa được |
| **AC-07** | Header là Order ID | Alias map đổi về OrderID |
| **AC-08** | Có cả StoreCode và Store Code | Alias collision được phát hiện |
| **AC-09** | Có hai alias cùng trỏ một cột | Tệp bị cách ly để xử lý |
| **AC-10** | Có cột RefundAmount ngoài hợp đồng | SchemaAudit ghi nhận ExtraColumns |
| **AC-11** | Tệp Excel không có Table Sales | FileErrors ghi nhận lỗi nguồn |
| **AC-12** | File tạm bắt đầu bằng ~$ | Không được đưa vào danh sách xử lý |
| **AC-13** | Tệp hidden | Không được đưa vào luồng |
| **AC-14** | Tệp không phải XLSX | Bị loại theo filter extension |
| **AC-15** | Net_kVND có chuỗi N/A | SalesTypeErrors giữ dòng lỗi |
| **AC-16** | Ngày theo locale khác | Lỗi parse được phát hiện, không âm thầm đổi ngày |
| **AC-17** | Ba tệp mẫu A/B/C | Sáu dòng được Append |
| **AC-18** | Đối soát tổng Qty | 10 |
| **AC-19** | Đối soát tổng Net_kVND | 950 nghìn VND |
| **AC-20** | Một tệp thiếu cột bắt buộc | SalesReady chặn phát hành |
| **AC-21** | Có cột thừa chưa duyệt | SalesReady chặn phát hành |
| **AC-22** | Không có tệp hợp lệ | SalesReady báo lỗi, không coi bảng rỗng là doanh thu 0 |
| **AC-23** | Refresh sau khi thêm tệp mới | Audit và Combined cập nhật đúng |
| **AC-24** | Một tệp bị xóa khỏi thư mục nguồn | Phát hiện thay đổi số tệp và đánh giá ảnh hưởng lịch sử |

Mỗi ca lưu tên tệp, phiên bản query, thời điểm refresh, kết quả mong đợi, kết quả thực tế và PASS/FAIL. Kiểm thử lỗi nên thực hiện trên bản sao thư mục, không làm thay đổi tệp nguồn sản xuất.

### 22.2. Checklist trước khi phát hành

| Hạng mục | Điều kiện đạt |
|---|---|
| **Schema contract** | Cột bắt buộc, tùy chọn, kiểu và alias được duyệt |
| **Header** | Đã clean và chuẩn hóa tên |
| **Required columns** | Không có tệp thiếu trường bắt buộc chưa xử lý |
| **Optional columns** | Cột thiếu được thêm null và có audit |
| **Extra columns** | Được ghi nhận và phê duyệt trước khi bỏ |
| **Column order** | Đầu ra theo thứ tự chuẩn |
| **Data types** | Culture và kiểu dữ liệu đúng nguồn |
| **File errors** | Không còn tệp lỗi chưa xử lý hoặc có phê duyệt cách ly |
| **Type errors** | Không còn lỗi trọng yếu |
| **Lineage** | Có SourceFile và manifest nguồn |
| **Duplicates** | Khóa nghiệp vụ được kiểm tra theo grain |
| **Reconciliation** | Số dòng, Qty và Net khớp nguồn |
| **Downstream** | Data Model, PivotTable và dashboard refresh đúng |
| **Approval** | Chủ dữ liệu xác nhận schema drift và kết quả |

### 22.3. Ghi nhớ

Append trong Power Query ghép dữ liệu theo **tên cột**. Cột đổi thứ tự thường không gây lệch giá trị; cột thiếu sẽ tạo null và cột mới có thể xuất hiện trong kết quả. Rủi ro lớn nằm ở tên cột không thống nhất, trường bắt buộc bị thiếu, kiểu dữ liệu khác nhau và schema drift không được kiểm soát.

Hãy định nghĩa schema chuẩn trước, làm sạch header, ánh xạ alias có kiểm tra xung đột, thêm null chỉ cho cột tùy chọn, ghi nhận cột thừa và sắp xếp theo danh sách chuẩn. Dùng function để chuẩn hóa từng tệp, staging query để giữ kết quả try, rồi tạo riêng SalesCombined, SchemaAudit và FileErrors.

**Chỉ phát hành khi dữ liệu đạt schema, kiểu dữ liệu, khóa và đối soát KPI.** Một query refresh thành công chưa đủ chứng minh các tệp nguồn đã được ghép đúng.
