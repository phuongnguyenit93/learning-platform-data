# Tạo tham số cho đường dẫn, ngày chốt và chế độ chạy thử

## 1. Vì sao truy vấn Power Query cần tham số?

Một nhóm BI nhận file đơn hàng mỗi ngày. Bản báo cáo tháng cần đọc file từ thư mục dữ liệu, chỉ lấy giao dịch đến ngày chốt và cho phép người phát triển thử truy vấn trên một file mẫu trước khi chuyển sang nguồn sản xuất. Nếu đường dẫn, ngày chốt và file nguồn được ghi cứng trong nhiều truy vấn, mỗi lần đổi kỳ hoặc môi trường phải sửa M code ở nhiều nơi. Rủi ro tăng lên khi người khác nhận bàn giao.

Trong **Ngôn ngữ M trong Power Query** của module **BUSINESS_INTELLIGENCE**, tham số giúp tách giá trị có thể thay đổi khỏi các bước biến đổi dữ liệu. Bài này tập trung vào ba điều khiển:

- **Đường dẫn nguồn:** file dữ liệu đang đọc ở môi trường thử nghiệm hoặc sản xuất.
- **Ngày chốt:** giới hạn dữ liệu theo một ngày nghiệp vụ xác định.
- **Chế độ chạy thử:** chọn bộ dữ liệu nhỏ, có kết quả kỳ vọng, trước khi dùng nguồn sản xuất.

Sau bài học, bạn có thể tạo tham số kiểu Text, Date và Logical; dùng chúng trong M query; chuyển giữa file test và production; kiểm tra ngày chốt có bao gồm đúng ngày hay không; và thiết kế quy trình refresh có thể kiểm soát, bàn giao.

## 2. Tham số trong Power Query là gì?

Tham số (*parameter*) là một giá trị có tên được quản lý riêng trong Power Query. Truy vấn có thể tham chiếu tham số thay vì viết trực tiếp đường dẫn, ngày hoặc cờ chế độ vào từng bước. Khi giá trị tham số đổi, lần refresh tiếp theo sẽ đánh giá lại các truy vấn phụ thuộc.

| Kiểu tham số | Ví dụ | Vai trò trong bài |
|---|---|---|
| **Text** | `C:\BI\Production\Orders.xlsx` | Đường dẫn tới file nguồn. |
| **Date** | `#date(2026, 6, 30)` | Ngày cuối cùng được tính vào báo cáo. |
| **Logical** | `true` hoặc `false` | Chọn nguồn thử nghiệm hay sản xuất. |
| **Number** | `1000` | Có thể dùng cho số dòng mẫu hoặc ngưỡng, nếu quy trình cần. |

Tham số không phải một ô Excel thông thường. Trong Power Query Editor, bạn tạo và quản lý nó bằng **Manage Parameters**. M code đọc giá trị theo tên tham số; người vận hành thay giá trị qua giao diện hoặc cấu hình phù hợp với nền tảng.

### 2.1. Phân biệt tham số với biến `let`

M query thường có dạng:

~~~powerquery
let
    Source = ...,
    FilteredRows = ...,
    Result = ...
in
    Result
~~~

Các tên `Source`, `FilteredRows` và `Result` là **bước/biến cục bộ** trong biểu thức `let`. Chúng được tính trong phạm vi truy vấn. Tham số như `pCutoffDate` là giá trị cấu hình riêng, có thể được nhiều truy vấn dùng chung.

Nếu ghi ngày trực tiếp trong query:

~~~powerquery
Table.SelectRows(Source, each [OrderDate] <= #date(2026, 6, 30))
~~~

thì ngày chốt bị gắn cứng trong logic. Khi tham chiếu tham số:

~~~powerquery
Table.SelectRows(Source, each [OrderDate] <= pCutoffDate)
~~~

người dùng có thể đổi ngày chốt mà không sửa bước lọc.

### 2.2. Đặt tên tham số nhất quán

Trong bài, dùng tiền tố `p` để nhận biết tham số:

- `pDataFilePath`: đường dẫn file sản xuất.
- `pTestFilePath`: đường dẫn file dữ liệu thử.
- `pCutoffDate`: ngày chốt báo cáo.
- `pTestMode`: bật/tắt chế độ thử.

M phân biệt chữ hoa và chữ thường trong tên định danh. Khi tạo tham số, hãy dùng đúng tên và cách viết trong M code. Tránh các tên chung như `Path`, `Date` hoặc `Value` vì khó nhận ra ý nghĩa và dễ nhầm với bước hoặc trường dữ liệu.

## 3. Bộ dữ liệu thực hành và quy ước nguồn

Tạo hai workbook Excel có cùng cấu trúc:

1. **Orders_Test.xlsx**: file nhỏ, có dữ liệu cố định để kiểm thử.
2. **Orders_Production.xlsx**: file dữ liệu nghiệp vụ đầy đủ hoặc bản sao kiểm thử có cùng schema.

Trong cả hai workbook, tạo một Excel Table tên chính xác **tblOrders** với sáu cột:

`OrderID | OrderDate | Region | Channel | RevenueVND | Status`

Mỗi dòng đại diện cho **một đơn hàng duy nhất**. `OrderID`, `Region`, `Channel`, `Status` là Text; `OrderDate` là Date thật của Excel; `RevenueVND` là Number theo VND. Không để subtotal hoặc dòng ghi chú trong Table.

File test có năm dòng giả định:

| OrderID | OrderDate | Region | Channel | RevenueVND | Status |
|---|---|---|---|---:|---|
| T001 | 2026-06-01 | BAC | WEB | 1.200.000 | PAID |
| T002 | 2026-06-03 | NAM | QUAY | 600.000 | PAID |
| T003 | 2026-06-05 | BAC | QUAY | 300.000 | CANCELLED |
| T004 | 2026-07-01 | NAM | WEB | 900.000 | PAID |
| T005 | 2026-07-03 | BAC | WEB | 500.000 | PAID |

Với ngày chốt **30/06/2026**, kết quả kỳ vọng là ba dòng T001, T002, T003; tổng doanh thu mọi trạng thái **2.100.000 VND**, trong đó PAID **1.800.000 VND** và CANCELLED **300.000 VND**. Hai đơn tháng 7 không được xuất hiện.

### 3.1. Quy tắc nghiệp vụ

- Ngày chốt là **bao gồm cả ngày đó** (*inclusive cutoff*).
- Giao dịch có `OrderDate` sau ngày chốt không được đưa vào kết quả.
- Bài thực hành giữ cả PAID và CANCELLED để minh họa cách lọc theo ngày; chỉ tiêu doanh thu đã thanh toán phải tính riêng PAID ở bước báo cáo.
- File test và production phải có cùng tên Table, header và kiểu cột.
- Chế độ thử chọn file test riêng; không chỉ lấy vài dòng đầu của file production, vì cách đó vẫn có thể đọc dữ liệu thật và không bảo đảm có ca kiểm thử ổn định.

## 4. Tạo bốn tham số trong Power Query Editor

Mở Excel → **Data → Get Data → Launch Power Query Editor** (tên menu có thể khác nhẹ theo phiên bản). Trong Power Query Editor:

1. Chọn **Home → Manage Parameters → New Parameter**.
2. Tạo tham số theo bảng dưới.
3. Đặt **Type** đúng với kiểu dữ liệu; không lưu ngày chốt thành Text.
4. Đặt Current Value cho môi trường hiện tại.
5. Lặp lại cho đủ bốn tham số.

| Name | Type | Current Value ví dụ | Suggested Values |
|---|---|---|---|
| `pDataFilePath` | Text | `C:\BI\Production\Orders_Production.xlsx` | Any value |
| `pTestFilePath` | Text | `C:\BI\Test\Orders_Test.xlsx` | Any value |
| `pCutoffDate` | Date | 30/06/2026 | Any value |
| `pTestMode` | Logical | `true` | Any value |

Các đường dẫn trên chỉ là ví dụ. Thay bằng đường dẫn thực tế có thể truy cập từ máy đang refresh. Với file test, đặt `pTestMode = true`; khi chạy nguồn nghiệp vụ, chỉ chuyển sang `false` sau khi xác minh đường dẫn production, schema và quyền truy cập.

### 4.1. Kiểm tra giá trị và kiểu tham số

Sau khi tạo:

- Mở **Manage Parameters** và kiểm tra tên, kiểu, giá trị hiện tại.
- Chọn `pCutoffDate` để chắc chắn giao diện hiển thị kiểu Date.
- Chọn `pTestMode` để chắc chắn chỉ nhận Logical `true`/`false`, không phải Text `"true"`/`"false"`.
- Kiểm tra hai đường dẫn là Text và không có khoảng trắng thừa ở đầu/cuối.
- Không nhập dấu nháy bao quanh đường dẫn vào Current Value; dấu nháy được dùng trong M code khi biểu diễn literal, không phải một phần của giá trị đường dẫn.

Tham số Text có thể chứa đường dẫn Windows như `C:\BI\Test\Orders_Test.xlsx`. Trong chuỗi M, dấu gạch chéo ngược không cần escape như một số ngôn ngữ lập trình khác.

## 5. Dùng tham số để chọn đường dẫn và đọc file Excel

Tạo **Blank Query**, mở **Advanced Editor** và dán M code dưới đây. Đặt tên query là `qOrdersToDate`.

~~~powerquery
let
    SelectedPath =
        if pTestMode then pTestFilePath else pDataFilePath,

    CheckedPath =
        if Text.Trim(SelectedPath) = "" then
            error Error.Record(
                "Parameter.EmptyPath",
                "Đường dẫn file đang để trống.",
                [TestMode = pTestMode]
            )
        else
            Text.Trim(SelectedPath),

    SourceBinary =
        try File.Contents(CheckedPath)
        otherwise
            error Error.Record(
                "Source.FileReadFailed",
                "Không đọc được file theo đường dẫn đã chọn.",
                [Path = CheckedPath, TestMode = pTestMode]
            ),

    Workbook = Excel.Workbook(SourceBinary, null, true),

    OrdersRaw =
        try Workbook{[Item = "tblOrders", Kind = "Table"]}[Data]
        otherwise
            error Error.Record(
                "Source.TableMissing",
                "Không tìm thấy Excel Table tên tblOrders.",
                [Path = CheckedPath]
            ),

    RequiredColumns = {
        "OrderID",
        "OrderDate",
        "Region",
        "Channel",
        "RevenueVND",
        "Status"
    },

    SelectedColumns =
        Table.SelectColumns(
            OrdersRaw,
            RequiredColumns,
            MissingField.Error
        ),

    TypedColumns =
        Table.TransformColumnTypes(
            SelectedColumns,
            {
                {"OrderID", type text},
                {"OrderDate", type date},
                {"Region", type text},
                {"Channel", type text},
                {"RevenueVND", type number},
                {"Status", type text}
            },
            "vi-VN"
        ),

    InvalidDateRows =
        Table.SelectRows(
            TypedColumns,
            each [OrderDate] = null
        ),

    CheckedDates =
        if Table.RowCount(InvalidDateRows) > 0 then
            error Error.Record(
                "Data.MissingOrderDate",
                "Có giao dịch thiếu OrderDate.",
                [InvalidRows = Table.RowCount(InvalidDateRows)]
            )
        else
            TypedColumns,

    CutoffRows =
        Table.SelectRows(
            CheckedDates,
            each [OrderDate] <= pCutoffDate
        ),

    SortedRows =
        Table.Sort(
            CutoffRows,
            {
                {"OrderDate", Order.Ascending},
                {"OrderID", Order.Ascending}
            }
        )
in
    SortedRows
~~~

### 5.1. Đọc luồng xử lý

| Bước | M code | Mục đích |
|---|---|---|
| Chọn môi trường | `if pTestMode then ... else ...` | Chỉ một tham số Logical quyết định file được đọc. |
| Kiểm tra đường dẫn | `Text.Trim` và `error Error.Record` | Dừng sớm nếu đường dẫn trống. |
| Đọc file | `File.Contents` | Mở file theo đường dẫn đã chọn. |
| Đọc workbook | `Excel.Workbook` | Truy cập các sheet/Table bên trong file. |
| Chọn Table | `Item = "tblOrders", Kind = "Table"` | Chọn đúng đối tượng có tên đã quy ước. |
| Chọn cột và đổi kiểu | `Table.SelectColumns`, `Table.TransformColumnTypes` | Bảo đảm schema và kiểu cột cần dùng. |
| Kiểm tra ngày thiếu | `InvalidDateRows`, `CheckedDates` | Không âm thầm bỏ giao dịch không có ngày. |
| Lọc ngày chốt | `OrderDate <= pCutoffDate` | Giữ giao dịch đến hết ngày chốt. |
| Sắp xếp | `Table.Sort` | Cho kết quả dễ kiểm tra và trình bày. |

Nếu Table bị đổi tên, query dừng với lỗi `Source.TableMissing`. Nếu thiếu cột, `MissingField.Error` làm refresh thất bại để người quản lý biết schema đã đổi. Không thay lỗi thiếu cột bằng giá trị rỗng nếu trường đó bắt buộc cho KPI.

## 6. Ngày chốt: Date, DateTime và điều kiện bao gồm ngày

Tham số `pCutoffDate` có kiểu **Date**, ví dụ 30/06/2026. Với cột `OrderDate` cũng có kiểu Date, điều kiện:

~~~powerquery
[OrderDate] <= pCutoffDate
~~~

giữ mọi dòng có ngày nhỏ hơn hoặc bằng ngày chốt. Đây là bộ lọc **inclusive**: giao dịch ngày 30/06 vẫn được đưa vào kết quả.

Nếu nguồn lưu thời điểm giao dịch theo kiểu **DateTime** (ví dụ 30/06/2026 23:45), không so sánh trực tiếp DateTime với Date mà không xác định quy tắc. Có hai cách thường dùng:

**Cách A — Chuyển timestamp thành ngày nghiệp vụ**

~~~powerquery
WithOrderDate =
    Table.AddColumn(
        Source,
        "OrderDate",
        each Date.From([OrderDateTime]),
        type date
    ),
Filtered =
    Table.SelectRows(
        WithOrderDate,
        each [OrderDate] <= pCutoffDate
    )
~~~

Cách này phù hợp khi báo cáo nhóm theo ngày và múi giờ nguồn đã được chuẩn hóa trước khi chuyển.

**Cách B — Giữ DateTime và lọc nhỏ hơn ngày kế tiếp**

~~~powerquery
CutoffExclusive =
    DateTime.From(Date.AddDays(pCutoffDate, 1)),
Filtered =
    Table.SelectRows(
        Source,
        each [OrderDateTime] < CutoffExclusive
    )
~~~

Ví dụ ngày chốt 30/06/2026 tạo mốc loại trừ là 01/07/2026 00:00. Cách này giữ cả giao dịch trong ngày 30/06, kể cả 23:59:59, mà không cần đoán giờ cuối ngày. Nếu nguồn dùng UTC còn báo cáo dùng Asia/Ho_Chi_Minh, phải chuyển múi giờ theo quy tắc nghiệp vụ trước khi tính ngày; Power Query DateTime không tự biết múi giờ địa phương của dữ liệu.

### 6.1. Đừng nhầm ngày chốt với ngày refresh

`pCutoffDate` là **mốc nghiệp vụ** để xác định dữ liệu thuộc kỳ báo cáo. Thời điểm refresh là lúc query được chạy. Hai giá trị có thể khác nhau:

- Refresh ngày 01/07 nhưng ngày chốt vẫn là 30/06 để đóng báo cáo tháng.
- Refresh lại ngày 05/07 nhưng vẫn dùng ngày chốt 30/06 để tái lập cùng một kỳ.
- Báo cáo vận hành hằng ngày có thể dùng ngày chốt hôm qua, tùy thời gian hoàn tất dữ liệu.

Không tự đặt `Date.From(DateTime.LocalNow())` làm ngày chốt nếu quy trình cần ngày khóa sổ do kế toán hoặc quản lý xác nhận. Một giá trị ngày chốt tường minh giúp lần refresh sau tái lập được cùng kết quả.

## 7. Chạy thử bằng file fixture

Đặt bốn tham số:

| Parameter | Giá trị khi chạy thử |
|---|---|
| `pTestMode` | `true` |
| `pTestFilePath` | Đường dẫn thật tới `Orders_Test.xlsx` |
| `pDataFilePath` | Đường dẫn production, có thể giữ nguyên nhưng chưa được chọn |
| `pCutoffDate` | 30/06/2026 |

Trong Power Query Editor, chọn query `qOrdersToDate` → **Refresh Preview**. Khi `pTestMode = true`, biểu thức `SelectedPath` chọn `pTestFilePath`; query chỉ đọc workbook test.

### 7.1. Kết quả phải quan sát

| OrderID | OrderDate | RevenueVND | Status | Giữ lại? |
|---|---|---:|---|---|
| T001 | 2026-06-01 | 1.200.000 | PAID | Có |
| T002 | 2026-06-03 | 600.000 | PAID | Có |
| T003 | 2026-06-05 | 300.000 | CANCELLED | Có |
| T004 | 2026-07-01 | 900.000 | PAID | Không |
| T005 | 2026-07-03 | 500.000 | PAID | Không |

Preview cuối cùng có **3 dòng**:

- Tổng doanh thu mọi trạng thái: **2.100.000 VND**.
- Số đơn PAID: **2**.
- Doanh thu PAID: **1.800.000 VND**.
- Doanh thu CANCELLED: **300.000 VND**.
- Không có đơn nào có OrderDate sau 30/06/2026.

Tổng doanh thu trong query là tổng của cả PAID và CANCELLED. Nếu KPI được định nghĩa là doanh thu đã thanh toán, hãy lọc `Status = "PAID"` ở query chỉ tiêu hoặc measure riêng; không đổi tổng nguồn thành 1.800.000 mà không ghi rõ phạm vi.

### 7.2. Thử biên ngày

Để xác minh điều kiện inclusive, thay đổi một bản sao fixture:

1. Thêm đơn T006 ngày **2026-06-30**, RevenueVND 250.000, Status PAID.
2. Refresh khi `pCutoffDate = 30/06/2026`.
3. Kết quả phải có T006; số dòng tăng từ 3 lên **4**; tổng mọi trạng thái tăng lên **2.350.000 VND**; doanh thu PAID tăng lên **2.050.000 VND**.
4. Đổi ngày chốt thành 29/06/2026 và refresh lại; T006 không còn trong kết quả.

Đây là kiểm thử ranh giới quan trọng. Nếu dùng `< pCutoffDate` thay vì `<= pCutoffDate`, toàn bộ giao dịch đúng ngày chốt sẽ bị loại.

## 8. Chuyển từ test sang production có kiểm soát

Sau khi preview test đạt kết quả kỳ vọng:

1. Xác nhận `pDataFilePath` trỏ tới đúng file production và tài khoản refresh có quyền đọc.
2. Xác nhận file production có Excel Table tên `tblOrders`, đúng sáu header và đúng kiểu dữ liệu.
3. Giữ nguyên `pCutoffDate` của kỳ cần báo cáo; không tự đổi ngày chỉ vì chuyển nguồn.
4. Chuyển `pTestMode` từ `true` sang `false`.
5. Refresh Preview và kiểm tra đường dẫn nguồn/metadata trong Query Dependencies hoặc bước Source.
6. Đối chiếu số dòng, tổng doanh thu và số đơn PAID với nguồn kiểm soát độc lập.
7. Chỉ sau khi kiểm tra đạt mới **Close & Load** hoặc cập nhật mô hình dữ liệu.

### 8.1. Ma trận chế độ chạy

| `pTestMode` | File được chọn | Mục đích | Điều kiện trước khi dùng |
|---|---|---|---|
| `true` | `pTestFilePath` | Phát triển, kiểm tra thay đổi M, thử biên ngày và lỗi schema | Fixture nhỏ, ổn định, có kết quả mong đợi. |
| `false` | `pDataFilePath` | Refresh dữ liệu nghiệp vụ | Đường dẫn, quyền, schema, ngày chốt và đối soát đã được xác nhận. |

Không dựa vào tên file hiển thị trên preview để suy đoán nguồn. Hãy kiểm tra giá trị `SelectedPath` trong query hoặc thêm một query chẩn đoán chỉ hiển thị chế độ/đường dẫn hiện tại khi cần vận hành.

### 8.2. Tạo query chẩn đoán cấu hình

Có thể tạo một Blank Query tên `qRunConfiguration`:

~~~powerquery
let
    SelectedPath =
        if pTestMode then pTestFilePath else pDataFilePath,
    Configuration =
        #table(
            type table [
                Mode = text,
                SelectedPath = text,
                CutoffDate = date
            ],
            {
                {
                    if pTestMode then "TEST" else "PRODUCTION",
                    SelectedPath,
                    pCutoffDate
                }
            }
        )
in
    Configuration
~~~

Query này hữu ích khi rà soát cấu hình và ghi nhận kỳ chạy. Nếu load ra worksheet hoặc mô hình, hãy kiểm soát ai được xem đường dẫn nội bộ. Không đưa thông tin nhạy cảm vào tham số đường dẫn hoặc log.

## 9. Dùng tham số thư mục và tên file khi nguồn có cấu trúc ổn định

Nếu các file thay đổi theo kỳ nhưng nằm trong cùng thư mục, có thể tách thành hai tham số:

- `pFolderPath`: thư mục chứa file.
- `pFileName`: tên file cần đọc, ví dụ `Orders_2026_06.xlsx`.

Tạo đường dẫn đầy đủ trong M:

~~~powerquery
let
    FolderPath = Text.Trim(pFolderPath),
    CheckedFolderPath =
        if FolderPath = "" then
            error Error.Record(
                "Parameter.EmptyFolderPath",
                "Thư mục nguồn đang để trống.",
                null
            )
        else
            FolderPath,
    Separator =
        if Text.End(CheckedFolderPath, 1) = "\" or
           Text.End(CheckedFolderPath, 1) = "/"
        then
            ""
        else
            "\",
    FullPath = CheckedFolderPath & Separator & pFileName,
    Source = Excel.Workbook(File.Contents(FullPath), null, true)
in
    Source
~~~

Kiểm tra `pFolderPath` không rỗng trước khi gọi `Text.End`. Cách tách folder và filename giúp thay file theo kỳ mà không phải sửa toàn bộ chuỗi đường dẫn. Tuy nhiên, nếu nguồn có nhiều file cần gộp, nên cân nhắc `Folder.Files` hoặc connector thư mục thay vì gọi một file đơn.

Đối với thư mục SharePoint/OneDrive, không mặc định đường dẫn đồng bộ cục bộ giống nhau trên mọi máy. Dùng connector SharePoint Folder/OneDrive phù hợp và lọc theo Folder Path, Name; điều đó thường dễ triển khai refresh trên dịch vụ hơn đường dẫn ổ đĩa cá nhân.

## 10. Phân biệt tham số Power Query và tham số của hàm M

Tham số tạo bằng **Manage Parameters** là giá trị cấu hình có thể dùng chung giữa các query. M cũng hỗ trợ **function parameters**: giá trị được truyền vào khi gọi một hàm.

Ví dụ hàm nhận đường dẫn và ngày chốt:

~~~powerquery
(FilePath as text, CutoffDate as date) as table =>
let
    Source = Excel.Workbook(File.Contents(FilePath), null, true),
    Orders = Source{[Item = "tblOrders", Kind = "Table"]}[Data],
    Typed =
        Table.TransformColumnTypes(
            Orders,
            {
                {"OrderID", type text},
                {"OrderDate", type date},
                {"RevenueVND", type number},
                {"Status", type text}
            },
            "vi-VN"
        ),
    Filtered =
        Table.SelectRows(
            Typed,
            each [OrderDate] <= CutoffDate
        )
in
    Filtered
~~~

Lưu biểu thức trên thành function `fnLoadOrders`. Sau đó tạo query gọi hàm:

~~~powerquery
fnLoadOrders(
    if pTestMode then pTestFilePath else pDataFilePath,
    pCutoffDate
)
~~~

Hàm giúp tái sử dụng cùng logic cho nhiều file hoặc nhiều kỳ. Tham số Manage Parameters vẫn là nơi lưu cấu hình môi trường và ngày chốt. Với dự án nhỏ, query đơn như `qOrdersToDate` dễ theo dõi hơn; chỉ tách function khi có nhiều nơi cần dùng chung logic.

## 11. Refresh, quyền truy cập và triển khai trên Excel/Power BI

Tham số không cấp quyền đọc file. `pDataFilePath` có thể đúng nhưng refresh vẫn thất bại nếu tài khoản không có quyền, file đang bị di chuyển hoặc môi trường chạy không nhìn thấy đường dẫn đó.

| Môi trường | Điều cần kiểm tra |
|---|---|
| **Excel Desktop** | Đường dẫn tồn tại trên máy hiện tại; tài khoản có quyền đọc file; Data Source Settings có credential phù hợp. |
| **Power BI Desktop** | File path truy cập được từ máy phát triển; kiểm tra parameter values và Data source settings trước refresh. |
| **Power BI Service** | Nguồn local/network thường cần gateway có quyền truy cập; SharePoint/OneDrive nên dùng connector cloud phù hợp; cấu hình credential và refresh sau khi publish. |
| **Nhiều người phát triển** | Không giả định mọi máy có cùng ký tự ổ đĩa hoặc folder sync; quản lý giá trị parameter theo môi trường. |

Power BI Service có giới hạn với một số **dynamic data source** khi lập lịch refresh. Nếu đường dẫn được ghép hoặc thay đổi bằng logic M, hãy kiểm tra khả năng refresh của connector cụ thể trong môi trường đích. Với SharePoint, ưu tiên URL site ổn định rồi lọc file theo thư mục/tên bằng tham số, thay vì tạo URL động tùy ý.

### 11.1. Tham số không phải kho lưu mật khẩu

- Không đặt username, password, token hoặc API key trong parameter Text.
- Quản lý credential qua **Data source settings**, OAuth hoặc cơ chế credential/gateway được nền tảng hỗ trợ.
- Privacy Levels quyết định cách Power Query kết hợp dữ liệu từ các nguồn có mức riêng tư khác nhau; không tắt privacy checks chỉ để làm refresh chạy qua khi chưa hiểu luồng dữ liệu.
- Đường dẫn file và tên máy chủ có thể tiết lộ cấu trúc nội bộ; chỉ chia sẻ query/configuration với người cần biết.

### 11.2. Ghi nhận ngày chốt và chế độ chạy

Trong báo cáo vận hành, nên lưu metadata gồm:

- Tên kỳ hoặc ngày chốt `pCutoffDate`.
- Chế độ TEST/PRODUCTION.
- Thời điểm refresh thực tế.
- Tên nguồn hoặc mã extract.
- Số dòng đầu ra và tổng kiểm soát.

Một bảng metadata nhỏ giúp người đọc phân biệt báo cáo chạy thử với số liệu sản xuất và biết dữ liệu được khóa đến ngày nào. Đừng chỉ dựa vào màu sắc hoặc tên tab để biểu thị trạng thái môi trường.

## 12. Xử lý lỗi và chẩn đoán tham số

Tham số làm cấu hình linh hoạt hơn nhưng cũng tạo thêm các trường hợp phải kiểm tra. Hãy giữ thông báo lỗi đủ cụ thể để biết lỗi nằm ở giá trị tham số, quyền truy cập, cấu trúc file hay dữ liệu.

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| `Parameter.EmptyPath` | Tham số đường dẫn đang rỗng hoặc chỉ có khoảng trắng | Mở Manage Parameters, kiểm tra `pTestFilePath`/`pDataFilePath`. |
| `Source.FileReadFailed` | Sai đường dẫn, file đã di chuyển, thiếu quyền hoặc file đang không khả dụng | Mở đúng file bằng cùng tài khoản; kiểm tra đường dẫn và Data Source Settings. |
| `Source.TableMissing` | File không có Table `tblOrders` hoặc Table bị đổi tên | Mở workbook nguồn, kiểm tra Table Design → Table Name. |
| Lỗi thiếu cột ở `Table.SelectColumns` | Header bị đổi, viết sai hoặc thiếu trường bắt buộc | So sánh sáu header với schema đã thỏa thuận. |
| Lỗi chuyển kiểu ở `Table.TransformColumnTypes` | Ngày/số lưu dưới dạng text không chuyển đổi được theo culture | Xem dòng có Error trong Power Query, kiểm tra giá trị gốc và culture. |
| `Data.MissingOrderDate` | Có dòng OrderDate rỗng sau bước chuyển kiểu | Xác minh giao dịch thiếu ngày; không tự điền ngày hiện tại. |
| Không thấy đơn đúng ngày chốt | Dùng `<` thay vì `<=`, hoặc nguồn là DateTime và cutoff chưa xử lý thời gian | Kiểm tra kiểu cột và thử bản ghi đúng ngày/giờ biên. |
| Kết quả vẫn lấy file test | `pTestMode` còn `true` | Kiểm tra parameter value và query chẩn đoán `qRunConfiguration`. |
| Desktop chạy được nhưng Service refresh lỗi | Gateway không truy cập đường dẫn, credential khác hoặc dynamic source không được hỗ trợ | Kiểm tra gateway, data source mapping và quy tắc connector trong Service. |
| Máy khác không refresh được | Đường dẫn ổ đĩa hoặc thư mục sync chỉ tồn tại trên máy phát triển | Dùng vị trí dùng chung hoặc connector cloud phù hợp. |

### 12.1. Không che lỗi chuyển kiểu bằng giá trị mặc định

Tránh mẫu như:

~~~powerquery
Table.ReplaceErrorValues(
    TypedColumns,
    {{"RevenueVND", 0}}
)
~~~

Việc thay doanh thu lỗi thành 0 có thể làm tổng KPI thấp đi mà không còn dấu vết dữ liệu sai. Nếu nghiệp vụ có quy tắc xử lý lỗi, hãy giữ cột lỗi/ngoại lệ, ghi nhận số dòng bị ảnh hưởng và chỉ thay thế sau khi có phê duyệt.

Trong query ở mục 5, `InvalidDateRows` phát hiện các giá trị OrderDate là null sau khi chuyển kiểu. Nếu một chuỗi ngày không thể chuyển thành Date, `Table.TransformColumnTypes` có thể tạo Error ở ô và refresh dừng ngay tại bước đó. Người kiểm tra cần chọn Error để xem chi tiết, sửa dữ liệu nguồn hoặc tạo một query staging riêng để phân loại giá trị sai kiểu.

### 12.2. Tham số và query folding

Khi nguồn là SQL hoặc connector hỗ trợ query folding, bộ lọc ngày có thể được đẩy về nguồn để giảm lượng dữ liệu tải về. Tuy nhiên, việc dùng tham số và cách viết M có thể ảnh hưởng khả năng folding tùy connector.

- Kiểm tra **View Native Query** khi tùy chọn có sẵn.
- Giữ bước lọc ngày gần nguồn và trước các bước biến đổi nặng nếu có thể.
- Không giả định `File.Contents` hoặc `Excel.Workbook` có query folding như nguồn cơ sở dữ liệu.
- Đo thời gian refresh trên dữ liệu thực; tham số không tự làm query nhanh hơn.

## 13. Ma trận kiểm thử trước khi phát hành

Chạy các ca dưới đây trên file test, sau đó xác nhận nguồn production trong một lượt kiểm tra có kiểm soát:

| Test | Thiết lập | Kết quả mong đợi |
|---|---|---|
| **T01 — Test mode** | `pTestMode = true`, ngày chốt 30/06/2026 | Chọn đúng `pTestFilePath`, trả 3 dòng T001–T003. |
| **T02 — Inclusive cutoff** | Có giao dịch ngày 30/06/2026 | Giao dịch đúng ngày chốt được giữ lại. |
| **T03 — Before cutoff** | Đổi ngày chốt thành 29/06/2026 | Giao dịch ngày 30/06 bị loại. |
| **T04 — After cutoff** | Giữ ngày chốt 30/06/2026 | T004 và T005 không xuất hiện. |
| **T05 — Production mode** | `pTestMode = false` | Chọn `pDataFilePath`; không dùng file test. |
| **T06 — Empty path** | Xóa đường dẫn đang được chọn | Query dừng với `Parameter.EmptyPath`. |
| **T07 — Missing file** | Đổi đường dẫn đang được chọn sang file không tồn tại | Query dừng với `Source.FileReadFailed`. |
| **T08 — Missing table** | File tồn tại nhưng không có `tblOrders` | Query dừng với `Source.TableMissing`. |
| **T09 — Missing column** | Đổi `RevenueVND` thành header khác | Query báo thiếu cột, không âm thầm tạo giá trị rỗng. |
| **T10 — Invalid date** | Để OrderDate trống hoặc nhập text không chuyển được | Lỗi được phát hiện; không tự thay bằng ngày refresh. |
| **T11 — Totals** | Test mode, cutoff 30/06/2026 | 3 dòng; tổng 2.100.000; PAID 1.800.000; CANCELLED 300.000 VND. |
| **T12 — Repeat refresh** | Refresh lại không đổi tham số/fixture | Số dòng và tổng giữ nguyên. |

Không chuyển sang production chỉ vì T01 đạt. T05 phải xác nhận đúng file production; T09–T11 phải chứng minh schema, lỗi và số liệu được kiểm soát. Ghi lại giá trị tham số, ngày chốt, thời điểm refresh và kết quả đối soát.

## 14. Bài tập thực hành

Dùng hai file Orders_Test.xlsx và Orders_Production.xlsx có cùng Table `tblOrders` như mục 3. File test có năm giao dịch. Định nghĩa ngày chốt là inclusive; giữ tất cả trạng thái trong query kết quả. Không thay đổi dữ liệu fixture trừ khi câu hỏi yêu cầu.

**Yêu cầu:**

1. Tạo bốn tham số `pDataFilePath`, `pTestFilePath`, `pCutoffDate`, `pTestMode`. Nêu kiểu dữ liệu của từng tham số.
2. Giải thích tại sao `pTestMode` phải là Logical thay vì Text.
3. Khi `pTestMode = true` và `pCutoffDate = 30/06/2026`, file nào được đọc? Có bao nhiêu dòng được trả về?
4. Tính tổng doanh thu mọi trạng thái, doanh thu PAID và doanh thu CANCELLED trong kết quả test.
5. Nếu có giao dịch lúc 23:45 ngày 30/06/2026 và cột nguồn là DateTime, viết điều kiện để bao gồm giao dịch đó nhưng loại từ 01/07/2026 00:00.
6. Khi đổi `pTestMode` thành false, những điều kiện nào phải được kiểm tra trước khi refresh dữ liệu nghiệp vụ?
7. Phân biệt tham số Manage Parameters với tham số của một function M.
8. Vì sao không nên dùng `Table.ReplaceErrorValues` để đổi doanh thu lỗi thành 0 mà không ghi nhận ngoại lệ?
9. Excel Desktop đọc được file ở ổ D: nhưng Power BI Service không refresh được. Nêu các nguyên nhân và hướng xử lý.
10. Một báo cáo tháng được refresh vào ngày 05/07 nhưng phải khóa đến ngày 30/06. Tham số nào cần giữ và vì sao không nên tự dùng ngày hiện tại?

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | `pDataFilePath`: Text; `pTestFilePath`: Text; `pCutoffDate`: Date; `pTestMode`: Logical. |
| 2 | Logical chỉ nhận true/false, dùng trực tiếp trong biểu thức `if`. Text cần so sánh chuỗi, dễ sai do viết hoa/thường hoặc khoảng trắng. |
| 3 | Đọc `pTestFilePath` (Orders_Test.xlsx); trả 3 dòng T001, T002, T003. |
| 4 | Mọi trạng thái **2.100.000 VND**; PAID **1.800.000 VND**; CANCELLED **300.000 VND**. |
| 5 | Tạo `CutoffExclusive = DateTime.From(Date.AddDays(pCutoffDate, 1))`, lọc `each [OrderDateTime] < CutoffExclusive`. |
| 6 | Đường dẫn production tồn tại; tài khoản có quyền; schema/table/header/kiểu dữ liệu đúng; ngày chốt được xác nhận; nguồn và tổng đối soát độc lập khớp. |
| 7 | Manage Parameters là cấu hình có tên dùng chung giữa query; function parameter là đối số được truyền khi gọi hàm. |
| 8 | Giá trị 0 có thể làm sai tổng và che mất lỗi nguồn. Phải giữ lỗi/ngoại lệ, đếm dòng và xử lý theo quy tắc nghiệp vụ. |
| 9 | Service không có ổ D: của máy cá nhân; gateway có thể chưa cài hoặc không có quyền; credential khác; connector/đường dẫn động có thể không hỗ trợ lịch refresh. Dùng gateway với quyền phù hợp hoặc connector SharePoint/OneDrive ổn định. |
| 10 | Giữ `pCutoffDate = 30/06/2026` để tái lập kỳ tháng 6. Ngày refresh chỉ là thời điểm chạy, không phải ngày khóa sổ. |

## 15. Ghi nhớ

Tham số Power Query giúp tách cấu hình khỏi logic biến đổi: dùng **Text** cho đường dẫn, **Date** cho ngày chốt và **Logical** cho chế độ test/production. Một file test riêng có cùng schema và kết quả kỳ vọng giúp kiểm tra truy vấn mà không đọc nhầm dữ liệu nghiệp vụ. Bộ lọc `OrderDate <= pCutoffDate` bao gồm ngày chốt; nếu nguồn là DateTime, dùng mốc loại trừ đầu ngày kế tiếp để giữ trọn ngày. Trước khi chuyển production, xác minh đường dẫn, quyền, schema, ngày chốt và tổng đối soát. Tham số không thay thế credential, không bảo đảm query folding và không tự giải quyết giới hạn refresh của Power BI Service; hãy ghi lại cấu hình và kết quả mỗi lần chạy để báo cáo có thể tái lập.
