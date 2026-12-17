# Phát hiện tháng thiếu tệp hoặc lệch tổng trước khi làm mới báo cáo

Trong **Business Intelligence (BI)**, báo cáo tháng thường được cập nhật từ nhiều tệp: mỗi tháng một CSV, một workbook hoặc một bản trích xuất từ hệ thống nguồn. Chỉ cần thiếu một tệp, tải nhầm kỳ hoặc tổng doanh số không khớp với số kiểm soát, dashboard có thể hiển thị dữ liệu thiếu mà người xem không nhận ra.

Power Query có thể kiểm tra **danh sách kỳ cần có**, **tệp thực tế trong thư mục**, **số dòng**, **tháng nằm trong từng tệp** và **tổng giá trị** trước khi đưa dữ liệu vào query fact. Bài học này xây dựng một bước kiểm tra trước khi công bố báo cáo: tạo bảng trạng thái kiểm tra (preflight), chỉ cho phép query đầu ra được làm mới khi tất cả kỳ đều đạt yêu cầu.

Bài học thuộc chương **Làm mới truy vấn Power Query** của module `BUSINESS_INTELLIGENCE`. Trọng tâm là phát hiện tháng thiếu tệp hoặc lệch tổng trước khi làm mới báo cáo.

Sau bài học, bạn có thể:

- Thiết kế bảng kiểm soát kỳ báo cáo độc lập với thư mục dữ liệu giao dịch.
- So sánh tệp dự kiến với tệp thực tế để phát hiện tháng thiếu hoặc tệp trùng.
- Kiểm tra schema, tháng trong dữ liệu, số dòng và tổng doanh số của từng tệp.
- Tạo bảng Preflight Report để hiển thị lỗi trước khi công bố báo cáo.
- Dùng một query gate để chặn fact khi còn tháng thiếu tệp hoặc số liệu chưa khớp.
- Phân biệt lỗi nguồn, lỗi cấu trúc, lỗi số liệu và sai lệch do làm tròn.
- Tổ chức quy trình refresh có người chịu trách nhiệm, dấu thời gian và số kiểm soát.

## 1. Vì sao phải kiểm tra trước khi cập nhật báo cáo?

Giả sử báo cáo quý cần ba tệp tháng 01, 02 và 03. Người vận hành mở workbook và chọn **Refresh All**. Nếu thư mục chỉ có hai tệp, một quy trình gộp tệp đơn giản có thể nạp dữ liệu của hai tháng đang có mà không biết tháng còn lại bị thiếu. Dashboard vẫn có thể hiển thị số tổng, nhưng đó là số chưa đầy đủ.

Một rủi ro khác là tệp có đủ tên nhưng số liệu bên trong không đúng:

- Tệp tháng 02 chứa dữ liệu tháng 01 do người xuất chọn nhầm kỳ.
- Tệp tháng 02 có đủ số dòng nhưng thiếu một giao dịch, đồng thời một giao dịch khác có giá trị cao hơn nên tổng sai.
- Một cột số tiền bị đọc thành text hoặc null.
- Tệp được xuất lại hai lần và bị đưa vào thư mục với tên khác, làm dữ liệu bị cộng trùng.
- Tổng báo cáo khác sổ kiểm soát vì một giao dịch bị thiếu, trạng thái lọc sai hoặc đơn vị tiền không thống nhất.

Vì vậy, quy trình nên có hai bước:

1. **Preflight:** kiểm tra tính đầy đủ và đối soát dữ liệu nguồn; trình bày tháng nào đạt hoặc không đạt.
2. **Load có điều kiện:** chỉ cho query fact và các đầu ra báo cáo sử dụng dữ liệu đã qua kiểm tra.

Không nên coi việc query refresh không báo lỗi là bằng chứng dữ liệu đầy đủ. Power Query có thể đọc thành công một thư mục thiếu tệp; kiểm tra kỳ dự kiến phải được định nghĩa riêng.

## 2. Thiết kế tình huống thực hành

Toàn bộ tên tệp, giao dịch và số liệu dưới đây là **giả định để học**. Đơn vị `NetSales` là **triệu VND**.

Nhóm BI cần cập nhật báo cáo doanh số cho ba tháng đầu năm 2026. Mỗi tháng có một tệp CSV trong thư mục `C:\BI\SalesMonthly`.

### 2.1. Bảng kiểm soát kỳ

Tạo Excel Table tên `MonthlyControl` trên worksheet `Control`. Bảng này được lấy từ lịch đóng kỳ hoặc báo cáo kiểm soát đã được chủ sở hữu dữ liệu xác nhận, không tính từ danh sách tệp đang có.

| MonthStart | ExpectedFileName | ExpectedRows | ExpectedNetSales |
|---|---|---:|---:|
| 2026-01-01 | Sales_2026-01.csv | 2 | 300 |
| 2026-02-01 | Sales_2026-02.csv | 2 | 350 |
| 2026-03-01 | Sales_2026-03.csv | 1 | 150 |

`ExpectedRows` và `ExpectedNetSales` là số kiểm soát độc lập từ hệ thống nguồn hoặc báo cáo đóng kỳ đã được duyệt. Nếu lấy chúng từ chính các tệp cần kiểm tra, bạn có thể không phát hiện được lỗi thiếu hoặc sai dữ liệu.

### 2.2. Tệp thực tế trong thư mục

Giả sử thư mục hiện có:

```text
C:\BI\SalesMonthly\
    Sales_2026-01.csv
    Sales_2026-02.csv
```

Tệp `Sales_2026-03.csv` đang bị thiếu.

Nội dung mẫu của `Sales_2026-01.csv`:

```csv
OrderID,OrderDate,NetSales
ORD-001,2026-01-05,120
ORD-002,2026-01-20,180
```

Nội dung mẫu của `Sales_2026-02.csv`:

```csv
OrderID,OrderDate,NetSales
ORD-003,2026-02-03,200
ORD-004,2026-02-17,140
```

Tháng 01 có 2 dòng, tổng 300 triệu VND, khớp kiểm soát. Tháng 02 có 2 dòng, nhưng tổng thực tế là 340 triệu VND, thấp hơn kiểm soát 350 triệu VND. Tháng 03 chưa có tệp.

### 2.3. Kết quả preflight mong đợi

| Tháng | Tệp | Số dòng thực tế | Tổng thực tế | Kết quả |
|---|---|---:|---:|---|
| 2026-01 | Có | 2 | 300 | OK |
| 2026-02 | Có | 2 | 340 | TOTAL_MISMATCH |
| 2026-03 | Thiếu | — | — | MISSING_FILE |

Chênh lệch tháng 02 được tính theo `ActualNetSales - ExpectedNetSales`, tức **-10 triệu VND**. Tháng 03 chưa có tệp nên chưa thể tính tổng thực tế. Không ghi 0 vào `ActualNetSales` cho tháng thiếu; 0 là số liệu có nghĩa, còn null biểu thị chưa có kết quả kiểm tra.

Tổng kiểm soát ba tháng là **800 triệu VND**. Tổng từ các tệp hiện có là **640 triệu VND**. Khoảng thiếu 160 triệu VND gồm 10 triệu sai lệch tháng 02 và 150 triệu thuộc tệp tháng 03 bị thiếu.

## 3. Chuẩn bị workbook và tham số thư mục

Trong Excel:

1. Tạo worksheet `Control`.
2. Nhập bảng ở mục 2.1, chọn vùng dữ liệu và nhấn **Ctrl+T**.
3. Đặt tên Excel Table là `MonthlyControl`.
4. Đặt kiểu `MonthStart` là Date, `ExpectedRows` là số nguyên, `ExpectedNetSales` là số.
5. Đảm bảo mỗi tháng chỉ xuất hiện một lần và tên tệp được ghi chính xác.

Trong Power Query, tạo một **Blank Query** tên `pFolderPath`, mở Advanced Editor và nhập đường dẫn thư mục:

```powerquery
"C:\BI\SalesMonthly"
```

Đây là query tham số dạng text. Khi triển khai, thay đường dẫn bằng thư mục dùng thật; nên đặt nó trong một tham số có mô tả để người vận hành biết nguồn dữ liệu nằm ở đâu.

`Folder.Contents(pFolderPath)` đọc nội dung trực tiếp của thư mục được chỉ định. Nếu dữ liệu nằm trong các thư mục con, cần dùng `Folder.Files` và thêm điều kiện lọc `Folder Path` để tránh đọc nhầm tệp.

## 4. Tạo hàm đọc và kiểm tra từng tệp

Trước tiên tạo một **Blank Query** và đặt tên `fnReadSalesFile`. Hàm nhận nội dung nhị phân của tệp cùng tháng dự kiến, đọc CSV, đặt kiểu dữ liệu và đánh dấu những dòng có ngày thuộc sai tháng.

Mở **Advanced Editor** và nhập:

```powerquery
(fileContent as binary, expectedMonth as date) as table =>
let
    Raw =
        Csv.Document(
            fileContent,
            [
                Delimiter = ",",
                Encoding = 65001,
                QuoteStyle = QuoteStyle.Csv
            ]
        ),

    Headers =
        Table.PromoteHeaders(
            Raw,
            [PromoteAllScalars = true]
        ),

    Typed =
        Table.TransformColumnTypes(
            Headers,
            {
                {"OrderID", type text},
                {"OrderDate", type date},
                {"NetSales", type number}
            },
            "en-US"
        ),

    AddedMonth =
        Table.AddColumn(
            Typed,
            "MonthStart",
            each Date.StartOfMonth([OrderDate]),
            type date
        ),

    AddedMonthCheck =
        Table.AddColumn(
            AddedMonth,
            "MonthMatchesFile",
            each [MonthStart] = Date.StartOfMonth(expectedMonth),
            type logical
        )
in
    AddedMonthCheck
```

Hàm giả định CSV có đúng ba cột `OrderID`, `OrderDate`, `NetSales`; ngày theo định dạng ISO `yyyy-MM-dd`; doanh số là số theo locale `en-US`. Nếu nguồn thật dùng dấu chấm phẩy, ngày `dd/MM/yyyy` hoặc số theo locale Việt Nam, cần thay `Delimiter`, `Format`, `Culture` và bước chuyển kiểu theo hợp đồng nguồn.

Nếu tệp thiếu cột bắt buộc, sai header hoặc có giá trị không chuyển được thành ngày/số, hàm có thể phát sinh lỗi. Bước preflight sẽ bắt lỗi đọc tệp và hiển thị thông điệp để người vận hành sửa nguồn.

## 5. Tạo query kiểm tra từng tháng

Tạo một query mới tên `Monthly_Audit`. Query này:

1. Đọc danh sách kỳ từ `MonthlyControl`.
2. Đọc danh sách tệp CSV trong thư mục.
3. Tìm tệp tương ứng cho từng kỳ.
4. Đếm số tệp khớp.
5. Đọc tệp nếu có đúng một tệp.
6. Tính số dòng, tổng doanh số và số dòng có ngày thuộc sai tháng.
7. Gán trạng thái tổng thể cho mỗi kỳ.

Mã M:

```powerquery
let
    ControlRaw =
        Excel.CurrentWorkbook(){[Name = "MonthlyControl"]}[Content],

    Control =
        Table.TransformColumnTypes(
            ControlRaw,
            {
                {"MonthStart", type date},
                {"ExpectedFileName", type text},
                {"ExpectedRows", Int64.Type},
                {"ExpectedNetSales", type number}
            },
            "en-US"
        ),

    InvalidControlRows =
        Table.SelectRows(
            Control,
            each
                if [ExpectedFileName] = null then
                    true
                else if [MonthStart] = null then
                    true
                else if Date.StartOfMonth([MonthStart]) <> [MonthStart] then
                    true
                else if [ExpectedRows] = null then
                    true
                else if [ExpectedRows] < 0 then
                    true
                else if [ExpectedNetSales] = null then
                    true
                else
                    Text.Trim([ExpectedFileName]) = ""
        ),

    ControlCounts =
        Table.Group(
            Control,
            {"MonthStart"},
            {{"PeriodCount", each Table.RowCount(_), Int64.Type}}
        ),

    DuplicatePeriods =
        Table.SelectRows(
            ControlCounts,
            each [PeriodCount] > 1
        ),

    FileNameCounts =
        Table.Group(
            Control,
            {"ExpectedFileName"},
            {{"NameCount", each Table.RowCount(_), Int64.Type}}
        ),

    DuplicateFileNames =
        Table.SelectRows(
            FileNameCounts,
            each [NameCount] > 1
        ),

    CheckedControl =
        if Table.RowCount(Control) = 0 then
            error Error.Record(
                "Preflight.EmptyControl",
                "MonthlyControl không có kỳ báo cáo nào.",
                null
            )
        else if Table.RowCount(InvalidControlRows) > 0 then
            error Error.Record(
                "Preflight.InvalidControl",
                "MonthlyControl có dòng thiếu hoặc sai giá trị kiểm soát.",
                Table.ToRecords(InvalidControlRows)
            )
        else if Table.RowCount(DuplicatePeriods) > 0 then
            error Error.Record(
                "Preflight.DuplicateControlPeriod",
                "MonthlyControl có tháng bị khai báo nhiều lần.",
                Table.ToRecords(DuplicatePeriods)
            )
        else if Table.RowCount(DuplicateFileNames) > 0 then
            error Error.Record(
                "Preflight.DuplicateExpectedFile",
                "Một tên tệp được gán cho nhiều kỳ báo cáo.",
                Table.ToRecords(DuplicateFileNames)
            )
        else
            Control,

    FolderItems =
        Folder.Contents(pFolderPath),

    CsvFiles =
        Table.SelectRows(
            FolderItems,
            each
                [Extension] <> null and
                Text.Lower([Extension]) = ".csv"
        ),

    WithFileMatches =
        Table.AddColumn(
            CheckedControl,
            "FileMatches",
            each
                let
                    expectedName = [ExpectedFileName]
                in
                    Table.SelectRows(
                        CsvFiles,
                        each [Name] = expectedName
                    ),
            type table
        ),

    WithFileCount =
        Table.AddColumn(
            WithFileMatches,
            "FileCount",
            each Table.RowCount([FileMatches]),
            Int64.Type
        ),

    WithReadTry =
        Table.AddColumn(
            WithFileCount,
            "ReadTry",
            each
                if [FileCount] = 1 then
                    try
                        Table.Buffer(
                            fnReadSalesFile(
                                [FileMatches]{0}[Content],
                                [MonthStart]
                            )
                        )
                else
                    null,
            type any
        ),

    WithReadStatus =
        Table.AddColumn(
            WithReadTry,
            "ReadStatus",
            each
                if [FileCount] = 0 then
                    "MISSING_FILE"
                else if [FileCount] > 1 then
                    "DUPLICATE_FILE"
                else if [ReadTry][HasError] then
                    "FILE_READ_ERROR"
                else
                    "OK",
            type text
        ),

    WithReadError =
        Table.AddColumn(
            WithReadStatus,
            "ReadError",
            each
                if [ReadStatus] = "FILE_READ_ERROR" then
                    [ReadTry][Error][Message]
                else
                    null,
            type nullable text
        ),

    WithActualRows =
        Table.AddColumn(
            WithReadError,
            "ActualRows",
            each
                if [ReadStatus] <> "OK" then
                    null
                else
                    Table.RowCount([ReadTry][Value]),
            Int64.Type
        ),

    WithActualTotal =
        Table.AddColumn(
            WithActualRows,
            "ActualNetSales",
            each
                if [ReadStatus] <> "OK" then
                    null
                else
                    List.Sum(
                        Table.Column(
                            [ReadTry][Value],
                            "NetSales"
                        )
                    ),
            type nullable number
        ),

    WithWrongMonthRows =
        Table.AddColumn(
            WithActualTotal,
            "WrongMonthRows",
            each
                if [ReadStatus] <> "OK" then
                    null
                else
                    Table.RowCount(
                        Table.SelectRows(
                            [ReadTry][Value],
                            each [MonthMatchesFile] <> true
                        )
                    ),
            Int64.Type
        ),

    WithRowStatus =
        Table.AddColumn(
            WithWrongMonthRows,
            "RowStatus",
            each
                if [ReadStatus] <> "OK" then
                    "NOT_CHECKED"
                else if [ActualRows] <> [ExpectedRows] then
                    "ROW_COUNT_MISMATCH"
                else
                    "OK",
            type text
        ),

    WithMonthStatus =
        Table.AddColumn(
            WithRowStatus,
            "MonthStatus",
            each
                if [ReadStatus] <> "OK" then
                    "NOT_CHECKED"
                else if [WrongMonthRows] > 0 then
                    "WRONG_MONTH"
                else
                    "OK",
            type text
        ),

    WithDelta =
        Table.AddColumn(
            WithMonthStatus,
            "NetSalesDelta",
            each
                if [ActualNetSales] = null then
                    null
                else
                    [ActualNetSales] - [ExpectedNetSales],
            type nullable number
        ),

    Tolerance = 0.01,

    WithTotalStatus =
        Table.AddColumn(
            WithDelta,
            "TotalStatus",
            each
                if [ReadStatus] <> "OK" then
                    "NOT_CHECKED"
                else if [ActualNetSales] = null then
                    "TOTAL_NOT_AVAILABLE"
                else if Number.Abs([NetSalesDelta]) > Tolerance then
                    "TOTAL_MISMATCH"
                else
                    "OK",
            type text
        ),

    WithOverallStatus =
        Table.AddColumn(
            WithTotalStatus,
            "OverallStatus",
            each
                if [ReadStatus] <> "OK" then
                    [ReadStatus]
                else if [MonthStatus] <> "OK" then
                    [MonthStatus]
                else if [RowStatus] <> "OK" then
                    [RowStatus]
                else if [TotalStatus] <> "OK" then
                    [TotalStatus]
                else
                    "OK",
            type text
        )
in
    WithOverallStatus
```

`Table.Buffer` được dùng trong phép thử đọc để buộc Power Query đánh giá bảng đã parse trong phạm vi `try`, giúp lỗi đọc/kiểu dữ liệu được ghi nhận ở trạng thái `FILE_READ_ERROR` thay vì chỉ xuất hiện khi một bước sau mới duyệt qua bảng. Với dữ liệu lớn, Buffer có thể dùng thêm bộ nhớ; hãy kiểm tra dung lượng và hiệu năng trước khi áp dụng cho tệp rất lớn.

`Tolerance = 0.01` nghĩa là cho phép chênh lệch tối đa **0,01 triệu VND** (10.000 VND) trong ví dụ. Hãy đặt ngưỡng theo đơn vị, độ chính xác và chính sách đối soát thực tế. Nếu nguồn dùng số nguyên VND và yêu cầu khớp tuyệt đối, có thể đặt tolerance bằng 0.

## 6. Đọc bảng Monthly_Audit

Với dữ liệu mẫu, `Monthly_Audit` phải thể hiện:

| MonthStart | FileCount | ReadStatus | ExpectedRows | ActualRows | ExpectedNetSales | ActualNetSales | NetSalesDelta | OverallStatus |
|---|---:|---|---:|---:|---:|---:|---:|---|
| 2026-01-01 | 1 | OK | 2 | 2 | 300 | 300 | 0 | OK |
| 2026-02-01 | 1 | OK | 2 | 2 | 350 | 340 | -10 | TOTAL_MISMATCH |
| 2026-03-01 | 0 | MISSING_FILE | 1 | null | 150 | null | null | MISSING_FILE |

Các trạng thái có ý nghĩa:

| Trạng thái | Ý nghĩa | Hướng xử lý |
|---|---|---|
| `OK` | Có đúng một tệp, đọc được, đúng tháng, số dòng và tổng đạt. | Có thể tiếp tục kiểm tra/công bố. |
| `MISSING_FILE` | Không tìm thấy tên tệp dự kiến. | Yêu cầu xuất hoặc chuyển tệp còn thiếu. |
| `DUPLICATE_FILE` | Có nhiều hơn một tệp khớp tên dự kiến trong danh sách nguồn. | Kiểm tra cấu trúc thư mục và nguồn tệp. |
| `FILE_READ_ERROR` | Tệp tồn tại nhưng không đọc được hoặc sai schema/kiểu dữ liệu. | Kiểm tra header, delimiter, encoding, kiểu ngày/số và thông điệp ReadError. |
| `WRONG_MONTH` | Tệp được đặt tên đúng nhưng có dòng thuộc tháng khác. | Kiểm tra thao tác xuất, lọc kỳ và múi giờ/ngày nghiệp vụ. |
| `ROW_COUNT_MISMATCH` | Số dòng thực tế khác số kiểm soát. | Đối chiếu giao dịch bị thiếu/trùng hoặc quy tắc lọc. |
| `TOTAL_MISMATCH` | Tổng thực tế lệch tổng kiểm soát ngoài tolerance. | Đối chiếu số tiền, trạng thái, đơn vị và giao dịch. |

Thứ tự ưu tiên trong `OverallStatus` giúp hiển thị nguyên nhân chính đầu tiên. Bảng vẫn giữ các cột trạng thái riêng để điều tra thêm. Ví dụ, một tệp có thể đồng thời sai tháng và lệch tổng; `OverallStatus` báo `WRONG_MONTH`, còn `TotalStatus` vẫn cho biết có chênh lệch.

Trong ví dụ, `Folder.Contents` chỉ đọc một thư mục trực tiếp nên hệ thống tệp thông thường không cho phép hai tệp cùng tên ở cùng vị trí. Trạng thái `DUPLICATE_FILE` hữu ích khi mở rộng inventory sang nhiều thư mục con/nguồn hoặc khi danh sách file được hợp nhất từ nhiều vị trí; khi đó phải kiểm tra cả đường dẫn đầy đủ, không chỉ tên tệp.

## 7. Tạo Preflight Report dễ đọc cho người vận hành

Không nên đưa các cột nhị phân hoặc bảng lồng vào báo cáo kiểm soát. Tạo query mới tên `Preflight_Report` bằng **Reference** từ `Monthly_Audit`, sau đó chỉ giữ các trường cần hiển thị:

```powerquery
let
    Source = Monthly_Audit,

    Selected =
        Table.SelectColumns(
            Source,
            {
                "MonthStart",
                "ExpectedFileName",
                "FileCount",
                "ReadStatus",
                "ReadError",
                "ExpectedRows",
                "ActualRows",
                "RowStatus",
                "WrongMonthRows",
                "ExpectedNetSales",
                "ActualNetSales",
                "NetSalesDelta",
                "TotalStatus",
                "OverallStatus"
            }
        ),

    Sorted =
        Table.Sort(
            Selected,
            {{"MonthStart", Order.Ascending}}
        )
in
    Sorted
```

Nạp `Preflight_Report` ra worksheet thành Excel Table để người vận hành xem trước. Có thể thêm conditional formatting trong Excel cho `OverallStatus` khác `OK`, hoặc tạo PivotTable đếm số kỳ theo trạng thái.

Preflight Report là bảng điều khiển chất lượng nguồn. Nó cần cho biết kỳ nào chưa đủ điều kiện và vì sao; không chỉ hiện một thông báo chung như “Refresh failed”.

## 8. Tạo query gate để chặn dữ liệu chưa đạt

Preflight Report giúp người vận hành nhìn thấy lỗi. Để tránh query fact vẫn nạp dữ liệu thiếu, hãy tạo thêm query `Refresh_Gate`.

Mã M:

```powerquery
let
    Audit = Monthly_Audit,

    Failures =
        Table.SelectRows(
            Audit,
            each [OverallStatus] <> "OK"
        ),

    ControlPeriodFailures =
        Control_Period_Audit,

    FailureCount =
        Table.RowCount(Failures) +
        Table.RowCount(ControlPeriodFailures),

    FailureDetails =
        [
            FileChecks =
                Table.ToRecords(
                    Table.SelectColumns(
                        Failures,
                        {
                            "MonthStart",
                            "ExpectedFileName",
                            "OverallStatus",
                            "ExpectedRows",
                            "ActualRows",
                            "ExpectedNetSales",
                            "ActualNetSales",
                            "NetSalesDelta",
                            "ReadError"
                        }
                    )
                ),
            MissingControlMonths =
                Table.ToRecords(ControlPeriodFailures)
        ],

    Result =
        if FailureCount > 0 then
            error Error.Record(
                "Preflight.ValidationFailed",
                "Không nạp báo cáo: còn kỳ thiếu tệp hoặc dữ liệu chưa đạt kiểm tra.",
                FailureDetails
            )
        else
            #table(
                type table [
                    PreflightStatus = text,
                    CheckedMonths = Int64.Type
                ],
                {
                    {"OK", Table.RowCount(Audit)}
                }
            )
in
    Result
```

Khi có bất kỳ kỳ nào khác `OK`, `Refresh_Gate` phát sinh lỗi có chủ đích với mã `Preflight.ValidationFailed` và chi tiết các kỳ không đạt. Khi tất cả kỳ đạt, query trả về một dòng `PreflightStatus = OK`.

### 8.1. Làm cho query fact phụ thuộc vào gate

Tạo query `Sales_AllMonths` tham chiếu các bảng đã đọc thành công:

```powerquery
let
    Audit = Monthly_Audit,
    ReadableMonths =
        Table.SelectRows(
            Audit,
            each [ReadStatus] = "OK"
        ),
    DataTables =
        List.Transform(
            ReadableMonths[ReadTry],
            each _[Value]
        ),
    EmptySales =
        #table(
            type table [
                OrderID = text,
                OrderDate = date,
                NetSales = number,
                MonthStart = date,
                MonthMatchesFile = logical
            ],
            {}
        ),
    Combined =
        if List.IsEmpty(DataTables) then
            EmptySales
        else
            Table.Combine(DataTables)
in
    Combined
```

`Sales_AllMonths` là kết quả kỹ thuật sau khi đọc được tệp; chưa phải bảng được phép công bố. Tạo query cuối `Fact_Sales_Validated`:

```powerquery
let
    Gate = Refresh_Gate,
    GateStatus = Gate{0}[PreflightStatus],
    Sales = Sales_AllMonths,
    Result =
        if GateStatus = "OK" then
            Sales
        else
            error Error.Record(
                "Preflight.GateFailed",
                "Báo cáo chưa được phép cập nhật.",
                GateStatus
            )
in
    Result
```

`Fact_Sales_Validated` đọc trạng thái từ `Refresh_Gate`. Vì vậy, nếu còn tháng thiếu tệp hoặc sai tổng, query fact phát sinh lỗi và không trả về tập dữ liệu mới chưa đạt kiểm tra. Hãy để PivotTable, dashboard và các query báo cáo cuối cùng tham chiếu `Fact_Sales_Validated`, không tham chiếu trực tiếp `Sales_AllMonths`.

`Sales_AllMonths` và `Refresh_Gate` có thể được giữ ở dạng connection-only. `Preflight_Report` nên được nạp ra sheet để người vận hành thấy lỗi. Chỉ `Fact_Sales_Validated` được dùng làm nguồn cho đầu ra chính thức.

**Lưu ý về refresh:** Power Query/Excel không phải một giao dịch nguyên tử đảm bảo mọi query cùng thành công hoặc cùng thất bại. Khi Refresh All, Excel có thể hiển thị kết quả refresh riêng cho từng kết nối. Gate chỉ bảo vệ những đầu ra có phụ thuộc thực sự vào nó. Không để một dashboard khác nạp trực tiếp `Sales_AllMonths` hoặc nguồn thô và bỏ qua gate. Sau khi refresh lỗi, kiểm tra trạng thái và thời điểm dữ liệu đang hiển thị; không mặc định dashboard đã cập nhật.

## 9. Quy trình vận hành hai giai đoạn

Trong vận hành hàng tháng, nên tách rõ kiểm tra và công bố:

1. **Nhận tệp:** nhóm nguồn đưa tệp vào thư mục đúng quy ước, không ghi đè tệp kỳ trước khi có kiểm soát.
2. **Cập nhật control:** chủ sở hữu dữ liệu xác nhận kỳ, tên tệp, số dòng và tổng kiểm soát trong `MonthlyControl`.
3. **Refresh Preflight:** refresh `Preflight_Report` và xem tất cả tháng.
4. **Điều tra:** sửa tệp thiếu, sai tháng, schema, số dòng hoặc tổng lệch; yêu cầu chủ nguồn xác nhận nếu có điều chỉnh hợp lệ.
5. **Refresh lại Preflight:** chỉ tiếp tục khi mọi `OverallStatus` là `OK`.
6. **Refresh báo cáo:** refresh `Fact_Sales_Validated`, mô hình và dashboard phụ thuộc.
7. **Đối soát sau nạp:** xác nhận số dòng, tổng tháng và tổng kỳ trên báo cáo khớp Preflight.
8. **Lưu dấu vết:** lưu thời điểm refresh, người vận hành, số kỳ, trạng thái và kết quả kiểm soát.

Nếu quy trình chạy bằng một lần **Refresh All**, hãy cấu hình query cuối phụ thuộc vào `Refresh_Gate` như mục 8. Với quy trình có kiểm soát thủ công, vẫn nên refresh Preflight trước để người vận hành biết lỗi cụ thể trước khi chạy đầu ra báo cáo.

## 10. Kiểm tra bảng MonthlyControl và phạm vi kỳ

Một preflight chỉ phát hiện được những kỳ có trong bảng kiểm soát. Nếu người vận hành quên thêm tháng 03 vào `MonthlyControl`, Power Query không thể biết tháng 03 đáng lẽ phải có tệp chỉ bằng cách nhìn danh sách đó.

Để tránh thiếu kỳ trong chính bảng kiểm soát:

- Xác định ngày bắt đầu và ngày kết thúc của kỳ báo cáo từ lịch báo cáo đã phê duyệt.
- Tạo danh sách tháng liên tục từ kỳ đầu đến kỳ cuối.
- So sánh danh sách tháng kỳ vọng với `MonthlyControl[MonthStart]`.
- Chặn preflight nếu thiếu tháng, có tháng trùng hoặc tên tệp bị trùng.
- Không dùng danh sách tệp thực tế để tự tạo danh sách tháng kỳ vọng, vì khi một tệp bị thiếu thì tháng đó sẽ biến mất khỏi danh sách kiểm tra.

Nếu báo cáo yêu cầu từ tháng 01 đến tháng 03/2026, danh sách kỳ phải chứa đủ ba ngày đầu tháng: 01/01, 01/02 và 01/03/2026. Khi vận hành nhiều năm, có thể sinh danh sách tháng từ tham số `pStartMonth` và `pEndMonth`, sau đó Merge với `MonthlyControl` bằng Left Anti để tìm tháng chưa khai báo.

Tạo hai tham số Date tên `pStartMonth` và `pEndMonth`, lần lượt đặt là 01/01/2026 và 01/03/2026 trong ví dụ. Tạo query `Control_Period_Audit`:

```powerquery
let
    StartMonth = Date.StartOfMonth(pStartMonth),
    EndMonth = Date.StartOfMonth(pEndMonth),

    ExpectedMonths =
        if StartMonth > EndMonth then
            error Error.Record(
                "Preflight.InvalidPeriodRange",
                "Tháng bắt đầu phải nhỏ hơn hoặc bằng tháng kết thúc.",
                [StartMonth = StartMonth, EndMonth = EndMonth]
            )
        else
            List.Generate(
                () => StartMonth,
                each _ <= EndMonth,
                each Date.AddMonths(_, 1)
            ),

    ExpectedCalendar =
        Table.FromList(
            ExpectedMonths,
            Splitter.SplitByNothing(),
            {"MonthStart"}
        ),

    ControlRaw =
        Excel.CurrentWorkbook(){[Name = "MonthlyControl"]}[Content],

    Control =
        Table.TransformColumnTypes(
            ControlRaw,
            {{"MonthStart", type date}},
            "en-US"
        ),

    MissingControlMonths =
        Table.NestedJoin(
            ExpectedCalendar,
            {"MonthStart"},
            Control,
            {"MonthStart"},
            "ControlMatch",
            JoinKind.LeftAnti
        )
in
    MissingControlMonths
```

Kết quả là danh sách các tháng thuộc phạm vi báo cáo nhưng chưa có trong `MonthlyControl`. Trong ví dụ, nếu xóa dòng tháng 03 khỏi bảng kiểm soát, query này trả về `2026-03-01`. `Refresh_Gate` ở mục 8 cũng tham chiếu query này, vì vậy thiếu kỳ trong control sẽ chặn fact ngay cả khi tất cả tệp được liệt kê đều tồn tại.

Ngoài kiểm tra tháng trùng, nên kiểm tra `ExpectedFileName` không rỗng và không lặp. Nếu hai tháng cùng khai báo một tên tệp, một tệp có thể bị dùng cho hai kỳ và tạo kết quả sai.

## 11. Đặt ngưỡng đối soát và số kiểm soát

### 11.1. Tổng tiền và tolerance

Số tiền có thể chênh do quy tắc làm tròn, chuyển đổi tiền tệ hoặc độ chính xác lưu trữ. Tolerance phải được định nghĩa theo nghiệp vụ:

| Loại số liệu | Ví dụ quy tắc |
|---|---|
| Số tiền VND nguyên | Có thể yêu cầu khớp tuyệt đối hoặc cho phép sai lệch 1 VND theo chính sách. |
| Số tiền triệu VND có một chữ số thập phân | Tolerance 0,01 triệu VND tương đương 10.000 VND trong ví dụ. |
| Số lượng đơn hàng | Thường phải khớp tuyệt đối; không áp dụng tolerance thập phân. |
| Tỷ lệ phần trăm | Dùng tolerance theo điểm phần trăm nếu định nghĩa KPI cho phép. |

Không tăng tolerance để làm một tháng sai số trở thành `OK` nếu chưa có phê duyệt. Ghi rõ đơn vị ở tên cột và báo cáo.

### 11.2. Tổng không đủ để chứng minh dữ liệu đầy đủ

Một tháng có thể thiếu một giao dịch 100 triệu VND nhưng thừa một giao dịch 100 triệu VND khác. Tổng vẫn khớp. Vì vậy, cần kết hợp nhiều kiểm tra:

- Số dòng.
- Số khóa giao dịch duy nhất.
- Số dòng trùng `OrderID`.
- Ngày giao dịch thuộc đúng kỳ.
- Tổng doanh số.
- Trạng thái nghiệp vụ và currency.
- Có đủ file và đủ kỳ theo lịch.

Trong hệ thống quan trọng, nên so sánh danh sách ID hoặc checksum với nguồn kiểm soát, không chỉ so tổng. Ví dụ này dùng `ExpectedRows` và `ExpectedNetSales` để minh họa hai lớp kiểm tra cơ bản.

## 12. Các lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tháng không xuất hiện trong kết quả gộp | Không có tệp trong thư mục và query chỉ Combine các tệp tìm thấy. | So sánh `MonthlyControl` với file inventory trước khi Combine. |
| Tệp tồn tại nhưng báo MISSING_FILE | Sai chính tả tên, phần mở rộng hoặc đường dẫn. | Kiểm tra `ExpectedFileName`, tên thật và `pFolderPath`. |
| FILE_READ_ERROR | Sai delimiter, encoding, header, kiểu ngày/số hoặc tệp hỏng. | Đọc `ReadError`, kiểm tra schema và định dạng nguồn. |
| WRONG_MONTH | Tệp được xuất nhầm kỳ hoặc chứa dòng ngày ngoài tháng. | Kiểm tra bộ lọc nguồn và ngày nghiệp vụ của từng dòng. |
| ROW_COUNT_MISMATCH | Thiếu/trùng giao dịch hoặc số kiểm soát sai. | Đối chiếu ID giao dịch và nguồn kiểm soát. |
| TOTAL_MISMATCH | Sai giá trị, trạng thái, currency, đơn vị hoặc thiếu dòng. | So sánh chi tiết theo ID, không tự sửa bằng cách tăng tolerance. |
| Tổng đúng nhưng dữ liệu vẫn sai | Hai lỗi bù trừ nhau hoặc số dòng trùng/thiếu có tổng bằng nhau. | Thêm kiểm tra khóa duy nhất, số dòng và ngày kỳ. |
| Refresh All vẫn chạy query khác khi gate lỗi | Các query đó không phụ thuộc `Refresh_Gate`. | Cho mọi đầu ra báo cáo tham chiếu query đã qua gate. |
| Query báo lỗi nhưng dashboard vẫn hiện số cũ | Lần refresh mới thất bại; đầu ra cũ có thể vẫn còn trong workbook. | Kiểm tra refresh status và timestamp, không công bố như dữ liệu mới. |
| Preflight không phát hiện tháng cần có | Bảng control thiếu kỳ hoặc được sinh từ file inventory. | Dùng lịch kỳ độc lập, kiểm tra liên tục từ kỳ đầu đến kỳ cuối. |

## 13. Bài tập thực hành

Dùng bảng `MonthlyControl` ba tháng và hai tệp CSV ở mục 2. Đơn vị `NetSales` là triệu VND. Ngưỡng sai lệch tổng trong ví dụ là 0,01 triệu VND.

Tự trả lời trước khi xem đáp án:

1. Vì sao danh sách kỳ dự kiến phải đến từ `MonthlyControl` hoặc lịch đóng kỳ độc lập?
2. Tháng nào bị thiếu tệp? Tháng nào có tổng không khớp?
3. Tính `NetSalesDelta` của tháng 02 theo công thức Actual trừ Expected.
4. Vì sao tháng 03 phải để `ActualNetSales = null` thay vì 0?
5. Viết điều kiện M phân loại `MISSING_FILE`, `DUPLICATE_FILE` và `FILE_READ_ERROR`.
6. Vì sao phải kiểm tra ngày giao dịch có thuộc tháng ghi trong tên tệp?
7. Query `Refresh_Gate` cần trả về gì khi mọi tháng đạt và cần làm gì khi có lỗi?
8. Vì sao `Fact_Sales_Validated` phải tham chiếu gate trong biểu thức kết quả?
9. Nếu tổng khớp nhưng số dòng khác kiểm soát, có được công bố dữ liệu không? Giải thích.
10. Nêu ít nhất bốn kiểm tra ngoài tổng tiền cần có trước khi công bố báo cáo.

### Đáp án tự đối chiếu

1. Nếu lấy kỳ dự kiến từ các tệp đang có, tháng bị thiếu cũng biến mất khỏi danh sách và không thể bị phát hiện. Control phải độc lập với nguồn cần kiểm tra.
2. Tháng 03 thiếu tệp (`MISSING_FILE`); tháng 02 có tệp nhưng tổng thực tế 340 khác kỳ vọng 350 (`TOTAL_MISMATCH`).
3. `340 - 350 = -10 triệu VND`.
4. Vì chưa có dữ liệu để tính tổng; 0 có nghĩa tổng thực tế bằng không, còn null nghĩa là chưa thể kiểm tra.
5. `if [FileCount] = 0 then "MISSING_FILE" else if [FileCount] > 1 then "DUPLICATE_FILE" else if [ReadTry][HasError] then "FILE_READ_ERROR" else "OK"`.
6. Tệp có thể mang tên tháng 02 nhưng chứa ngày tháng 01. Kiểm tra tên tệp không chứng minh nội dung đúng kỳ.
7. Khi mọi tháng đạt, trả một dòng `PreflightStatus = "OK"`; nếu có lỗi, phát sinh `Error.Record` với chi tiết kỳ không đạt.
8. Để fact không nạp dữ liệu mới khi preflight thất bại. Nếu chỉ tạo gate riêng nhưng fact không phụ thuộc, fact vẫn có thể refresh độc lập.
9. Không. Sai số dòng có thể cho thấy giao dịch thiếu/trùng dù tổng được bù trừ. Phải điều tra và đạt tất cả tiêu chí đã thống nhất.
10. Số dòng, khóa giao dịch duy nhất, dòng trùng, ngày thuộc đúng kỳ, currency/trạng thái, schema, số kỳ và file, dấu thời gian refresh.

## 14. Checklist trước khi công bố báo cáo

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Kỳ dự kiến** | Có đủ mọi tháng trong phạm vi báo cáo; control độc lập với file inventory. |
| **Control table** | MonthStart duy nhất; ExpectedFileName không rỗng và không trùng. |
| **Thư mục** | Đường dẫn đúng; chỉ đọc đúng vùng chứa tệp của báo cáo. |
| **File inventory** | Mỗi kỳ có đúng một tệp; không thiếu, không trùng. |
| **Schema** | Header, delimiter, encoding và kiểu dữ liệu đúng hợp đồng. |
| **Kỳ dữ liệu** | Ngày trong từng tệp thuộc đúng tháng dự kiến. |
| **Số dòng** | ActualRows khớp ExpectedRows. |
| **Tổng** | ActualNetSales khớp ExpectedNetSales trong tolerance được duyệt. |
| **Chất lượng khóa** | Kiểm tra ID trùng, ID null và giao dịch thiếu. |
| **Preflight** | Mọi OverallStatus đều là OK trước khi nạp fact. |
| **Gate** | Mọi đầu ra báo cáo phụ thuộc Fact_Sales_Validated hoặc query đã qua gate. |
| **Sau refresh** | Kiểm tra trạng thái refresh, số dòng, tổng và timestamp. |
| **Bàn giao** | Có người sở hữu control, người vận hành refresh và quy trình xử lý ngoại lệ. |

**Ghi nhớ:** Muốn phát hiện tháng thiếu tệp, phải biết trước tháng nào cần có; muốn phát hiện lệch tổng, phải có số kiểm soát độc lập. Hãy so sánh lịch kỳ với file inventory, kiểm tra nội dung và số liệu từng tệp, trình bày kết quả trong Preflight Report rồi buộc query fact phụ thuộc vào gate. Chỉ công bố báo cáo khi tất cả kỳ đạt số dòng, tháng dữ liệu và tổng đã được phê duyệt.
