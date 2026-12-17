# Kết nối CSV, workbook, cơ sở dữ liệu và nguồn trực tuyến

## 1. Chọn đúng nguồn trước khi biến đổi dữ liệu

Một báo cáo kinh doanh thường nhận dữ liệu từ nhiều nơi: giao dịch xuất thành CSV, ngân sách nằm trong workbook Excel, danh mục vùng lưu ở cơ sở dữ liệu và thông tin chiến dịch được cung cấp qua API trực tuyến. Người làm BI cần đưa các nguồn này vào một mô hình thống nhất, có thể làm mới và kiểm tra được nguồn gốc.

**Power Query** là công cụ kết nối và biến đổi dữ liệu có trong Excel và Power BI. Người dùng chọn connector, chỉ định vị trí/đối tượng dữ liệu, xác thực, xem trước, áp dụng các bước biến đổi rồi tải kết quả vào bảng Excel, Data Model hoặc mô hình Power BI tùy sản phẩm.

Trong hệ thống **BUSINESS_INTELLIGENCE**, kết nối dữ liệu là bước đầu để chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế báo cáo và tổ chức cập nhật. Một kết nối thành công chỉ chứng minh công cụ đọc được nguồn; nó chưa chứng minh dữ liệu đúng kỳ, đúng grain, đủ dòng hoặc phù hợp để tính KPI.

Sau bài học, người học có thể:

1. Chọn connector phù hợp cho CSV, workbook Excel, thư mục tệp, cơ sở dữ liệu và nguồn trực tuyến.
2. Kết nối nguồn bằng giao diện Power Query và hiểu cấu trúc M cơ bản.
3. Chọn đúng file, sheet, table, schema hoặc endpoint thay vì lấy nhầm toàn bộ workbook/cơ sở dữ liệu.
4. Thiết lập kiểu dữ liệu, encoding, delimiter, locale và tham số đường dẫn.
5. Kết hợp nhiều nguồn, giữ thông tin truy xuất nguồn gốc và xử lý thay đổi schema.
6. Phân biệt credential, privacy level, quyền truy cập và gateway khi làm mới.
7. Kiểm tra refresh, lỗi kết nối, query folding và điều kiện vận hành trong Excel/Power BI.

## 2. Luồng kết nối trong Power Query

Một truy vấn Power Query thường có các phần:

1. **Source:** kết nối tới file, workbook, database hoặc dịch vụ trực tuyến.
2. **Navigation:** chọn đúng bảng, sheet, schema, endpoint hoặc đối tượng nguồn.
3. **Transformation:** đổi kiểu, lọc dòng, chuẩn hóa tên cột, ghép dữ liệu và áp dụng quy tắc nghiệp vụ.
4. **Load:** tải kết quả vào worksheet, Data Model hoặc mô hình dữ liệu của Power BI; có thể chỉ tạo connection để truy vấn khác dùng.
5. **Refresh:** chạy lại truy vấn với dữ liệu hiện tại theo credential và môi trường thực thi.

Sơ đồ tổng quát:

```mermaid
flowchart TD
    A["CSV / Text"] --> E["Power Query"]
    B["Excel workbook"] --> E
    C["SQL / Database"] --> E
    D["Web API / SharePoint / OData"] --> E
    E --> F["Source và Navigation"]
    F --> G["Transform bằng các bước M"]
    G --> H{"Kiểm tra schema, kiểu và số dòng"}
    H -->|Đạt| I["Load: Excel Table / Data Model / Power BI"]
    H -->|Lỗi| J["Review nguồn, credential hoặc quy tắc"]
    I --> K["Refresh và báo cáo BI"]
```

### 2.1. Connector và vị trí dữ liệu không giống nhau

Connector xác định **cách Power Query truy cập nguồn**; navigation xác định **đối tượng cụ thể** trong nguồn đó.

| Nguồn | Connector thường dùng | Đối tượng cần chọn |
| --- | --- | --- |
| CSV hoặc text | Text/CSV | Tệp và quy tắc delimiter/encoding |
| Một workbook Excel | Excel Workbook | Excel Table, named range hoặc worksheet |
| Nhiều file cùng cấu trúc | Folder | Thư mục và quy tắc kết hợp file |
| SQL Server | SQL Server database | Server, database, schema, table hoặc view |
| Cơ sở dữ liệu khác | Connector tương ứng | Database, schema, table/query |
| Website/API | Web, OData hoặc connector chuyên dụng | URL, endpoint, resource và phương thức xác thực |
| SharePoint/OneDrive | SharePoint Folder, SharePoint Online hoặc connector tương ứng | Site, document library, folder hoặc file |

Tên connector, tính năng và loại xác thực có thể khác giữa Excel, Power BI Desktop, Power BI Service, hệ điều hành, phiên bản Office và gói dịch vụ. Hãy chọn connector thực sự có trong môi trường đang sử dụng; không giả định mọi connector của Power BI đều có trong mọi phiên bản Excel.

### 2.2. M và Applied Steps

Power Query ghi lại các thao tác thành các bước (*Applied Steps*) và biểu diễn chúng bằng ngôn ngữ **M**. Một truy vấn M có cấu trúc phổ biến:

```powerquery
let
    Source = ...,
    Navigation = ...,
    ChangedType = ...
in
    ChangedType
```

- `let` khai báo các bước và biến.
- Mỗi bước thường tham chiếu bước trước.
- `in` chỉ ra kết quả cuối cùng trả về.
- Tên bước có thể có dấu cách; Power Query dùng cú pháp `#"Changed Type"` để tham chiếu tên bước có dấu cách.

Người mới có thể thao tác qua giao diện trước; khi cần tham số hóa đường dẫn, xử lý API hoặc tái sử dụng logic, có thể mở **Home → Advanced Editor** để xem và chỉnh M.

## 3. Kết nối CSV hoặc tệp text

CSV (*Comma-Separated Values*) thường được dùng để trao đổi dữ liệu giữa hệ thống bán hàng, CRM, ERP và công cụ BI. CSV là tệp văn bản có cấu trúc hàng/cột; nó không giữ công thức Excel, định dạng ô, quan hệ giữa sheet hay PivotTable.

### 3.1. Các bước kết nối bằng giao diện

Trong Excel hoặc Power BI Desktop:

1. Mở **Data → Get Data → From File → From Text/CSV** (tên menu có thể khác theo phiên bản).
2. Chọn tệp CSV.
3. Xem preview và xác nhận **File Origin/Encoding**, delimiter và cách nhận diện kiểu dữ liệu.
4. Kiểm tra các cột có bị tách đúng hay không; trường ghi chú chứa dấu phẩy phải vẫn nằm trong một cột nếu được quote đúng.
5. Chọn **Transform Data** để mở Power Query Editor khi cần kiểm tra, đổi kiểu hoặc chuẩn hóa trước khi tải.
6. Chọn **Close & Load** trong Excel hoặc **Close & Apply** trong Power BI Desktop để nạp kết quả.

Đừng bấm Load ngay chỉ vì preview trông hợp lý. Trước khi nạp, kiểm tra tên cột, số dòng, một vài giá trị đầu/cuối, ngày, số tiền và mã có số 0 ở đầu.

### 3.2. Delimiter, encoding và locale

| Thành phần | Ví dụ | Cần kiểm tra |
| --- | --- | --- |
| Delimiter | Dấu phẩy `,`, chấm phẩy `;`, tab | Một dòng có đúng số cột không? |
| Encoding | UTF-8, Windows code page | Dấu tiếng Việt có hiển thị đúng không? |
| Quote character | Dấu nháy kép `"` | Dấu phẩy nằm trong ghi chú có bị tách thành cột không? |
| Decimal separator | `1.25` hoặc `1,25` | Giá trị được hiểu là số đúng locale không? |
| Date format | `2026-11-02`, `02/11/2026` | Ngày/tháng có bị đảo không? |
| Header | `OrderID`, `NetRevenueVND` | Có header duy nhất, không lẫn dòng tổng? |

Với dữ liệu tiếng Việt, UTF-8 thường là lựa chọn phù hợp nếu hệ thống nguồn xuất đúng encoding. Với số và ngày, nên chuẩn hóa ở nguồn thành định dạng rõ ràng; nếu phải đọc chuỗi theo locale, chỉ định culture khi đổi kiểu.

### 3.3. Ví dụ M cho một CSV

Giả sử đã tạo parameter dạng Text tên `CsvPath`, chứa đường dẫn tới file CSV:

```powerquery
let
    Source = Csv.Document(
        File.Contents(CsvPath),
        [
            Delimiter = ",",
            Encoding = 65001,
            QuoteStyle = QuoteStyle.Csv
        ]
    ),
    PromotedHeaders = Table.PromoteHeaders(
        Source,
        [PromoteAllScalars = true]
    ),
    ChangedTypes = Table.TransformColumnTypes(
        PromotedHeaders,
        {
            {"OrderID", type text},
            {"OrderDate", type date},
            {"RegionCode", type text},
            {"ChannelCode", type text},
            {"NetRevenueVND", Int64.Type}
        },
        "vi-VN"
    )
in
    ChangedTypes
```

Giải thích:

- `File.Contents(CsvPath)` đọc nội dung tệp từ đường dẫn đã cấu hình.
- `Csv.Document` phân tích văn bản thành bảng; `Encoding = 65001` là UTF-8.
- `QuoteStyle.Csv` xử lý trường được quote theo quy tắc CSV.
- `Table.PromoteHeaders` chuyển hàng đầu thành tên cột.
- `Table.TransformColumnTypes` gán kiểu dữ liệu; `"vi-VN"` là culture cho chuyển đổi theo quy ước Việt Nam.

Nếu nguồn dùng chấm phẩy, đổi `Delimiter` thành `";"`. Nếu ngày được xuất theo ISO `yyyy-MM-dd`, kiểu `date` thường dễ diễn giải hơn chuỗi ngày mơ hồ. Giữ `OrderID` ở dạng text để không mất số 0 đầu hoặc thay đổi khóa.

### 3.4. Đường dẫn file và khả năng refresh

`File.Contents()` cần một đường dẫn mà môi trường refresh có thể truy cập. Đường dẫn `C:/Users/An/Downloads/sales.csv` trên máy của An có thể không tồn tại trên máy của Bình hoặc Power BI Service.

Với quy trình nhóm:

- Đặt file ở thư mục mạng dùng chung có quyền truy cập rõ, SharePoint hoặc OneDrive for Business nếu phù hợp.
- Dùng parameter cho đường dẫn thay vì sửa chuỗi trong nhiều bước M.
- Khi refresh qua gateway, bảo đảm tài khoản dịch vụ gateway có quyền đọc thư mục nguồn.
- Nếu file nằm trên máy cá nhân, refresh trên cloud thường không thể truy cập trực tiếp máy đó khi máy tắt hoặc đường dẫn không được chia sẻ.

## 4. Kết nối workbook Excel

Workbook có thể chứa nhiều worksheet, Excel Table, named range, công thức và định dạng. Khi dùng Power Query để đọc workbook, nên chọn **Excel Table có tên ổn định** thay vì dựa vào vị trí sheet hoặc phạm vi ô dễ thay đổi.

### 4.1. Kết nối qua Navigator

1. Chọn **Get Data → From File → From Excel Workbook**.
2. Chọn file `.xlsx` hoặc workbook được hỗ trợ.
3. Trong Navigator, xem danh sách sheet, table và named range.
4. Ưu tiên chọn Excel Table đã được đặt tên, ví dụ `tblBudget`.
5. Chọn **Transform Data** để kiểm tra header, kiểu và dữ liệu rỗng.
6. Chỉ tải đối tượng cần thiết; không nhập toàn bộ workbook nếu báo cáo chỉ cần một bảng.

Excel Table thường có header ổn định, tự mở rộng khi thêm dòng và ít phụ thuộc vào vị trí ô. Trước khi kết nối, chọn vùng dữ liệu trong workbook nguồn và dùng **Insert → Table**, đặt tên bảng trong **Table Design → Table Name**.

### 4.2. M code đọc Excel Table

Giả sử parameter `WorkbookPath` chứa đường dẫn file ngân sách:

```powerquery
let
    Source = Excel.Workbook(
        File.Contents(WorkbookPath),
        null,
        true
    ),
    BudgetTable = Source{
        [Item = "tblBudget", Kind = "Table"]
    }[Data],
    ChangedTypes = Table.TransformColumnTypes(
        BudgetTable,
        {
            {"MonthStart", type date},
            {"RegionCode", type text},
            {"BudgetVND", Int64.Type}
        },
        "vi-VN"
    )
in
    ChangedTypes
```

`Excel.Workbook` trả về danh mục các đối tượng trong workbook. Dòng navigation lấy đúng đối tượng có `Item = "tblBudget"` và `Kind = "Table"`. Vì Excel Table đã có header, không cần Promote Headers lần nữa.

Nếu chọn worksheet thay vì Table, navigation có thể dùng `Kind = "Sheet"`; dữ liệu sheet thường cần `Table.PromoteHeaders` và xử lý các dòng tiêu đề/trống phía trên. Hãy xác minh tên sheet và cấu trúc trước khi dựa vào nó.

### 4.3. Đọc workbook hiện tại và workbook bên ngoài

- `Excel.CurrentWorkbook()` đọc các Excel Table và named range trong **workbook đang chứa truy vấn**; nó không phải cách mở một file Excel khác.
- `Excel.Workbook(File.Contents(path), null, true)` đọc một **workbook bên ngoài** theo đường dẫn.

Đừng nhầm hai hàm này. Nếu người dùng nhập dữ liệu vào `tblInput` ngay trong file báo cáo, `Excel.CurrentWorkbook()` có thể phù hợp. Nếu cần lấy ngân sách từ một workbook riêng, dùng connector Excel Workbook hoặc `Excel.Workbook(File.Contents(...))`.

## 5. Kết hợp nhiều tệp trong một thư mục

Khi hệ thống xuất một CSV mỗi ngày hoặc mỗi chi nhánh, Power Query có thể đọc cả thư mục và kết hợp các tệp theo cùng cấu trúc.

### 5.1. Điều kiện trước khi Combine Files

Trước khi kết hợp:

1. Tất cả file thuộc cùng loại dữ liệu và cùng grain, ví dụ một dòng là một đơn hàng.
2. Header và tên cột nhất quán; kiểu dữ liệu và đơn vị không đổi.
3. Không để file tổng hợp, file backup, file tạm hoặc file khác kỳ trong cùng folder nếu không có quy tắc lọc.
4. Có quy ước tên file hoặc cột nguồn để xác định kỳ/chi nhánh.
5. Biết cách xử lý file thiếu cột, thêm cột hoặc có header khác.

Không Combine Files một thư mục chứa cả đơn hàng, ngân sách, file hướng dẫn và bản backup. Việc kết hợp file không cùng schema có thể làm lỗi truy vấn hoặc tạo dữ liệu sai mà không dễ nhận biết.

### 5.2. Dùng Combine Files

1. Chọn **Get Data → From File → From Folder**.
2. Chọn thư mục nguồn.
3. Kiểm tra danh sách file và lọc theo Extension, tên file hoặc Folder Path.
4. Chọn **Combine & Transform Data**.
5. Chọn sheet/table hoặc cách đọc nội dung trong file mẫu.
6. Power Query tạo các truy vấn hỗ trợ như Sample File, Transform Sample File và function dùng để áp dụng cùng logic lên từng file.
7. Kiểm tra dữ liệu sau khi mở rộng; giữ tên file nguồn để truy vết.

Khi file mẫu thay đổi, truy vấn kết hợp có thể thay đổi theo. Do đó, nên chọn một file mẫu ổn định và quản lý schema của các file phát sinh.

### 5.3. M code minh họa cho thư mục CSV cùng schema

Giả sử parameter `FolderPath` chứa thư mục chỉ có CSV giao dịch với cùng năm cột:

```powerquery
let
    Source = Folder.Files(FolderPath),
    CsvFiles = Table.SelectRows(
        Source,
        each [Extension] = ".csv"
            and not Text.StartsWith([Name], "~$")
    ),
    ParsedFiles = Table.AddColumn(
        CsvFiles,
        "Rows",
        each Table.PromoteHeaders(
            Csv.Document(
                [Content],
                [
                    Delimiter = ",",
                    Encoding = 65001,
                    QuoteStyle = QuoteStyle.Csv
                ]
            ),
            [PromoteAllScalars = true]
        )
    ),
    ExpandedRows = Table.ExpandTableColumn(
        ParsedFiles,
        "Rows",
        {
            "OrderID",
            "OrderDate",
            "RegionCode",
            "ChannelCode",
            "NetRevenueVND"
        },
        {
            "OrderID",
            "OrderDate",
            "RegionCode",
            "ChannelCode",
            "NetRevenueVND"
        }
    ),
    KeepLineage = Table.SelectColumns(
        ExpandedRows,
        {
            "Name",
            "Folder Path",
            "OrderID",
            "OrderDate",
            "RegionCode",
            "ChannelCode",
            "NetRevenueVND"
        }
    )
in
    KeepLineage
```

Ví dụ giả định mọi file đều có đúng các cột đã liệt kê. Nếu một file thiếu `ChannelCode` hoặc đổi tên `NetRevenueVND`, bước Expand có thể lỗi. Trong môi trường thực tế, kiểm tra schema từng file, chuẩn hóa header và đưa file không đạt vào danh sách ngoại lệ trước khi kết hợp.

Giữ `Name` và `Folder Path` giúp biết một dòng đến từ file nào. Khi xử lý lỗi, có thể lọc lại đúng file nguồn thay vì tìm kiếm thủ công trong cả folder.

## 6. Kết nối cơ sở dữ liệu

Power Query hỗ trợ nhiều hệ quản trị cơ sở dữ liệu qua connector chuyên dụng hoặc connector ODBC/OLE DB. Ví dụ thường gặp là SQL Server, PostgreSQL, Oracle, MySQL và các nền tảng dữ liệu đám mây; khả năng thực tế tùy sản phẩm, driver, phiên bản và quyền truy cập.

### 6.1. Kết nối SQL Server

Trong Excel/Power BI Desktop:

1. Chọn **Get Data → From Database → From SQL Server Database**.
2. Nhập server và database theo thông tin của quản trị dữ liệu.
3. Chọn phương thức xác thực được tổ chức cho phép, ví dụ Windows, Database hoặc tài khoản tổ chức tùy môi trường.
4. Trong Navigator, chọn schema và table/view được duyệt.
5. Chọn **Transform Data** để lọc kỳ, kiểm tra kiểu và quan hệ.
6. Chỉ tải các cột cần thiết; tránh lấy toàn bộ bảng giao dịch lớn nếu báo cáo chỉ dùng một phần.

Tên server, database và bảng phải do chủ dữ liệu cung cấp. Không suy đoán endpoint nội bộ hoặc dùng tài khoản cá nhân có quyền cao hơn mức cần thiết.

### 6.2. M code navigation đến SQL table

Ví dụ dùng hai parameters `ServerName` và `DatabaseName`:

```powerquery
let
    Source = Sql.Database(ServerName, DatabaseName),
    DimRegion = Source{
        [Schema = "dbo", Item = "DimRegion"]
    }[Data],
    SelectedColumns = Table.SelectColumns(
        DimRegion,
        {"RegionCode", "RegionName", "IsActive"}
    ),
    ActiveRegions = Table.SelectRows(
        SelectedColumns,
        each [IsActive] = true
    )
in
    ActiveRegions
```

Truy vấn này kết nối SQL Server, điều hướng tới `dbo.DimRegion`, chỉ giữ ba cột cần thiết và lọc vùng đang hoạt động. Nếu `IsActive` là kiểu text hoặc integer trong nguồn, điều kiện phải phù hợp kiểu thực tế; không mặc định mọi database lưu boolean giống nhau.

### 6.3. Import, DirectQuery và vai trò của Power Query

Trong Power BI Desktop, connector SQL Server có thể cung cấp lựa chọn **Import** hoặc **DirectQuery**:

| Chế độ | Cách hoạt động | Phù hợp khi |
| --- | --- | --- |
| **Import** | Nạp dữ liệu vào mô hình Power BI; cần refresh để cập nhật | Dữ liệu có thể lưu trong model và cần biến đổi/phân tích linh hoạt |
| **DirectQuery** | Truy vấn nguồn khi báo cáo cần dữ liệu; phụ thuộc hiệu năng và giới hạn nguồn | Cần giữ dữ liệu ở database hoặc có yêu cầu độ mới phù hợp |

Đây là lựa chọn của Power BI với các nguồn được hỗ trợ; không phải tùy chọn chung cho mọi connector và không phải chế độ load của Excel worksheet. Một số thao tác Power Query hoặc tính năng mô hình bị giới hạn khi dùng DirectQuery. Hãy xác minh khả năng folding và yêu cầu của báo cáo trước khi chọn.

### 6.4. Query folding

**Query folding** là khả năng Power Query chuyển một phần thao tác biến đổi thành truy vấn mà database thực thi. Ví dụ lọc ngày hoặc chỉ chọn vài cột có thể được đẩy xuống SQL Server, giúp giảm lượng dữ liệu truyền về.

Để giữ khả năng folding:

- Lọc kỳ và chọn cột sớm khi phù hợp.
- Dùng thao tác/connector hỗ trợ folding.
- Tránh chuyển đổi tùy ý sang xử lý cục bộ trước khi cần.
- Kiểm tra **View Native Query** hoặc chỉ báo folding nếu connector/giao diện hỗ trợ.

Không phải mọi bước đều fold được; một bước không fold không nhất thiết làm kết quả sai, nhưng có thể tăng thời gian refresh và lượng dữ liệu phải xử lý ở máy khách.

### 6.5. Native SQL và tham số

Có thể dùng SQL query được quản trị viên phê duyệt nếu cần lọc/join phức tạp ngay ở database. Tuy nhiên:

- Không ghép chuỗi đầu vào không tin cậy vào SQL.
- Không hard-code mật khẩu hoặc token trong M.
- Ưu tiên view được quản lý, parameter có kiểm soát và quyền đọc tối thiểu.
- Xác nhận native query có ảnh hưởng đến query folding hoặc refresh trong Power BI Service không.

## 7. Kết nối nguồn trực tuyến

Nguồn trực tuyến có thể là API REST, OData, SharePoint Online, OneDrive for Business, website hoặc dịch vụ dữ liệu chuyên dụng. Cần phân biệt **trang web có thể mở bằng trình duyệt** với **endpoint dữ liệu có cấu trúc mà Power Query đọc được**. Một trang HTML bất kỳ không nhất thiết cung cấp bảng dữ liệu ổn định.

### 7.1. Kết nối qua Web connector

1. Chọn **Get Data → From Web**.
2. Nhập URL của endpoint dữ liệu hoặc địa chỉ resource được tài liệu API công bố.
3. Chọn kiểu xác thực phù hợp, ví dụ Anonymous cho dữ liệu công khai, Organizational account hoặc OAuth theo connector.
4. Xem preview và chọn bảng/record/list cần đọc.
5. Chọn **Transform Data** để mở rộng JSON, đổi kiểu và lọc dữ liệu.
6. Kiểm tra điều khoản sử dụng, giới hạn API và quyền truy cập trước khi đưa vào báo cáo định kỳ.

Nếu dịch vụ cung cấp connector chuyên dụng hoặc OData, ưu tiên connector chính thức khi nó hỗ trợ xác thực và refresh tốt hơn cách đọc trang web tổng quát.

### 7.2. Ví dụ M đọc JSON từ REST API

Giả sử API minh họa trả về cấu trúc:

```json
{
  "data": [
    {"ChannelCode": "WEB", "ChannelName": "Website", "IsActive": true},
    {"ChannelCode": "STORE", "ChannelName": "Cửa hàng", "IsActive": true}
  ]
}
```

Ví dụ M dùng `Web.Contents` với URL gốc cố định, phần đường dẫn và query tách riêng:

```powerquery
let
    Response = Web.Contents(
        "https://api.example.com",
        [
            RelativePath = "v1/channel-directory",
            Query = [status = "active"],
            Headers = [Accept = "application/json"]
        ]
    ),
    Payload = Json.Document(Response),
    Records = Payload[data],
    Channels = Table.FromRecords(Records),
    ChangedTypes = Table.TransformColumnTypes(
        Channels,
        {
            {"ChannelCode", type text},
            {"ChannelName", type text},
            {"IsActive", type logical}
        }
    )
in
    ChangedTypes
```

`api.example.com` chỉ là domain minh họa, không phải dịch vụ thật. Thay bằng endpoint và schema do nhà cung cấp API công bố. Nếu API trả về danh sách JSON ở cấp cao nhất thay vì trường `data`, navigation phải thay đổi tương ứng.

### 7.3. Xác thực và bảo vệ bí mật

Không đặt API key, password, access token hoặc refresh token trực tiếp trong M code, query text hay file Excel chia sẻ. Cách quản lý credential phụ thuộc connector và môi trường:

- Dùng mục **Data source settings / Data credentials** để lưu credential theo nguồn khi connector hỗ trợ.
- Dùng OAuth/Organizational account hoặc phương thức được nhà cung cấp yêu cầu.
- Chỉ xin scope/quyền API cần thiết.
- Không ghi token vào cột, comment, log hoặc bảng dữ liệu báo cáo.
- Khi token hết hạn hoặc bị thu hồi, cập nhật credential theo quy trình của tổ chức.

Với API dùng pagination, một lần gọi endpoint có thể chỉ trả một trang dữ liệu. Cần đọc tài liệu để xử lý `nextLink`, cursor, offset/limit hoặc token trang tiếp theo; nếu chỉ đọc trang đầu, báo cáo có thể thiếu bản ghi mà không có lỗi kết nối.

### 7.4. SharePoint và OneDrive

Khi dữ liệu nằm trong thư viện tài liệu của tổ chức, dùng connector SharePoint/OneDrive phù hợp thay vì đường dẫn đồng bộ cục bộ trên một máy:

1. Kết nối tới URL site hoặc thư viện được quản trị cung cấp.
2. Xác thực bằng tài khoản tổ chức được cấp quyền.
3. Lọc đúng `Folder Path`, tên file hoặc phần mở rộng.
4. Kết hợp file nếu schema đồng nhất.
5. Kiểm tra quyền của tài khoản refresh trong Power BI Service hoặc Excel.

Không dùng URL chia sẻ tạm thời hoặc link có token cá nhân làm nguồn refresh lâu dài. Ưu tiên site/library ổn định và quyền được quản lý.

## 8. Credential, quyền truy cập và Privacy Levels

Kết nối có thể thành công trên máy người tạo nhưng thất bại khi đồng nghiệp hoặc dịch vụ cloud refresh. Lý do thường là credential, quyền nguồn hoặc cấu hình privacy khác nhau.

### 8.1. Credential là thông tin xác thực nguồn

Power Query có thể yêu cầu các loại xác thực như Anonymous, Windows, Database, Organizational account hoặc OAuth tùy connector. Cần:

1. Chọn đúng loại xác thực theo tài liệu hệ thống nguồn.
2. Dùng tài khoản được cấp quyền đọc đúng bảng/file/API.
3. Không lưu thông tin xác thực trong M query hoặc workbook.
4. Khi thay đổi tài khoản, cập nhật Data source settings và kiểm tra refresh lại.
5. Phân biệt credential của người mở Desktop với credential được cấu hình cho dataset/semantic model trong Power BI Service.

Credential không đồng nghĩa với quyền truy cập workbook đích. Tài khoản có thể đọc database nhưng không có quyền ghi vào thư mục chứa file Excel; hoặc ngược lại.

### 8.2. Privacy Levels khi kết hợp nguồn

Power Query có thể yêu cầu đặt mức riêng tư cho nguồn:

| Privacy level | Ý nghĩa khái quát | Ví dụ |
| --- | --- | --- |
| **Public** | Nguồn công khai, không chứa dữ liệu nội bộ cần bảo vệ | Dữ liệu công khai từ website |
| **Organizational** | Dữ liệu nội bộ của tổ chức | SharePoint nội bộ hoặc database doanh nghiệp |
| **Private** | Dữ liệu cá nhân/hạn chế, cần cô lập khỏi nguồn khác | File chứa thông tin khách hàng hạn chế |

Privacy Levels giúp Power Query kiểm soát cách dữ liệu từ các nguồn khác nhau được kết hợp và có thể ảnh hưởng query folding. Gán đúng mức theo chính sách dữ liệu; không đặt mọi nguồn thành Public chỉ để bỏ cảnh báo hoặc né Formula.Firewall.

### 8.3. Formula.Firewall

Lỗi `Formula.Firewall` có thể xuất hiện khi truy vấn kết hợp nguồn hoặc truyền giá trị từ một nguồn sang nguồn khác trong khi ranh giới privacy không cho phép. Cách xử lý:

- Kiểm tra nguồn nào đang được kết hợp và privacy level đã gán.
- Tách truy vấn staging và tham số theo cách phù hợp.
- Xác minh credential, privacy policy và cách connector hỗ trợ folding.
- Chỉ thay đổi thiết lập privacy khi hiểu rõ tác động bảo mật.

Không tắt kiểm tra privacy hoặc chọn “Ignore Privacy Levels” theo thói quen. Có thể làm lộ dữ liệu nội bộ qua truy vấn gửi sang một nguồn bên ngoài.

## 9. Thiết kế truy vấn nhiều nguồn có thể bảo trì

Một mô hình Power Query tốt nên có tên truy vấn và vai trò rõ ràng:

| Nhóm truy vấn | Ví dụ | Vai trò |
| --- | --- | --- |
| `Parameters` | `CsvPath`, `FolderPath`, `ServerName`, `DatabaseName`, `RangeStart`, `RangeEnd` | Cấu hình đường dẫn, server, kỳ và giới hạn |
| `Source_*` | `Source_SalesCsv`, `Source_BudgetWorkbook`, `Source_DimRegionSql`, `Source_ChannelApi` | Kết nối và navigation gần nguồn |
| `Stg_*` | `Stg_Sales`, `Stg_Budget` | Chuẩn hóa tên, kiểu, đơn vị và schema |
| `Dim_*` | `DimRegion`, `DimChannel` | Danh mục dùng chung |
| `Fact_*` | `FactSales`, `FactBudget` | Bảng dữ liệu theo grain đã xác định |
| `Audit_*` | `Audit_SourceRows`, `Audit_UnmatchedCodes` | Dòng lỗi, mã không khớp và đối soát |

### 9.1. Giữ staging query khi chưa cần load

Trong Excel, có thể dùng **Only Create Connection** hoặc bỏ chọn load vào worksheet; trong Power BI, dùng **Enable Load** để quyết định query nào được nạp vào model. Staging query chỉ làm nhiệm vụ chuẩn hóa có thể không cần tải ra model.

Điều này giảm bảng trung gian không cần thiết và làm rõ lớp dữ liệu được báo cáo sử dụng. Tuy nhiên, không tắt load một query nếu query đó chính là bảng cần dùng trong mô hình.

### 9.2. Append và Merge khác nhau

- **Append Queries:** nối các dòng của các bảng có cấu trúc tương tự, ví dụ doanh số tháng 10 và tháng 11.
- **Merge Queries:** ghép cột từ hai bảng theo khóa, ví dụ ghép `FactSales.RegionCode` với `DimRegion.RegionCode`.

Không dùng Append để ghép doanh thu với ngân sách nếu hai bảng khác grain. Không dùng Merge nếu khóa không duy nhất ở phía dimension, vì có thể làm nhân bản dòng fact.

### 9.3. Merge với dimension và kiểm tra mã không khớp

Ví dụ `SalesTyped` có `RegionCode`; `DimRegion` có `RegionCode` và `RegionName`:

```powerquery
let
    MergeRegion = Table.NestedJoin(
        SalesTyped,
        {"RegionCode"},
        DimRegion,
        {"RegionCode"},
        "RegionLookup",
        JoinKind.LeftOuter
    ),
    ExpandRegion = Table.ExpandTableColumn(
        MergeRegion,
        "RegionLookup",
        {"RegionName"},
        {"RegionName"}
    ),
    UnmatchedRegions = Table.SelectRows(
        ExpandRegion,
        each [RegionName] = null
    )
in
    UnmatchedRegions
```

Truy vấn cuối trả về các dòng chưa tìm được vùng tương ứng. Có thể tạo một query riêng `Audit_UnmatchedRegions` để người quản lý dữ liệu xác minh. Không tự gán vùng mặc định nếu điều đó làm sai phân tích.

Trước khi Merge, kiểm tra khóa dimension có duy nhất không. Nếu `DimRegion` chứa hai dòng cùng `RegionCode`, việc mở rộng có thể nhân bản giao dịch. Grain và tính duy nhất của khóa phải được xác nhận trước khi ghép.

### 9.4. Tham số hóa thay vì sửa M nhiều lần

Parameter hữu ích cho:

- Đường dẫn CSV/workbook.
- Folder nhận file theo kỳ.
- Server/database theo môi trường phát triển và sản xuất.
- Ngày bắt đầu/kết thúc kỳ báo cáo.
- Endpoint hoặc tên resource không chứa bí mật.

Tạo parameter qua **Manage Parameters** trong Power Query. Tránh để một người phải mở Advanced Editor sửa đường dẫn trong nhiều query khi đổi môi trường.

## 10. Làm mới dữ liệu trong Excel và Power BI

### 10.1. Refresh trên Desktop

Trong Excel, dùng **Data → Refresh All** hoặc refresh một query/connection. Trong Power BI Desktop, dùng **Home → Refresh**. Power Query chạy lại các truy vấn, đọc nguồn, áp dụng bước M và cập nhật đích load.

Sau refresh, kiểm tra:

- Thời điểm refresh gần nhất.
- Số dòng trước/sau.
- Kỳ dữ liệu nguồn đã bao phủ.
- Cột mới/mất hoặc thay đổi kiểu.
- Tổng số tiền và số khóa duy nhất.
- Lỗi ở từng query, không chỉ thông báo tổng thể.

Refresh thành công không đồng nghĩa nguồn đã gửi đủ dữ liệu của kỳ. Một CSV thiếu chi nhánh vẫn có thể nạp thành công; cần đối soát số dòng hoặc control total với hệ thống nguồn.

### 10.2. Refresh trong Power BI Service

Sau khi publish Power BI report/semantic model, cần cấu hình data source credentials và lịch refresh phù hợp trong Power BI Service. Nếu nguồn ở mạng nội bộ hoặc máy chủ không truy cập trực tiếp từ cloud, có thể cần **on-premises data gateway** ở chế độ được tổ chức quản lý.

Kiểm tra:

1. Gateway được cài đặt và online.
2. Nguồn trong Power BI Service ánh xạ tới đúng server/database hoặc đường dẫn.
3. Credential của dataset/semantic model có quyền đọc nguồn.
4. Tài khoản gateway có quyền truy cập file share nếu nguồn là file trên mạng.
5. Lịch refresh và giới hạn dịch vụ đáp ứng khối lượng dữ liệu.
6. Execution/refresh history không có lỗi credential, timeout hoặc schema.

Nguồn cloud như SharePoint Online có thể refresh trực tiếp nếu connector và credential hỗ trợ; không phải mọi nguồn đều cần gateway. Ngược lại, file local trên máy người dùng không tự trở thành nguồn cloud chỉ vì report đã publish.

### 10.3. Refresh trong Excel

Khi workbook được chia sẻ, người khác cần có quyền đọc nguồn và credential phù hợp. Các truy vấn phụ thuộc đường dẫn local có thể lỗi trên máy khác. Đối với báo cáo nhóm, dùng vị trí lưu trữ chung và quy định ai được phép refresh/chỉnh query.

Không yêu cầu tất cả người xem phải có quyền truy cập database nguồn nếu họ chỉ cần xem báo cáo đã được tải và chia sẻ theo chính sách. Phân tách quyền xem báo cáo với quyền kết nối trực tiếp nguồn.

## 11. Lỗi thường gặp khi kết nối nguồn

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| CSV thành một cột hoặc bị tách sai | Chọn delimiter sai | Kiểm tra preview và chọn đúng dấu phân cách |
| Tiếng Việt bị lỗi ký tự | Encoding không đúng | Xác định encoding nguồn; thử UTF-8 nếu file thực sự được xuất UTF-8 |
| Mã `00125` thành `125` | Cột bị suy luận thành số | Đặt cột mã là text ngay trong Power Query |
| Ngày tháng đảo ngày/tháng | Culture không đúng hoặc chuỗi mơ hồ | Dùng ISO date hoặc Change Type Using Locale |
| Workbook không thấy bảng cần đọc | Chọn nhầm file/sheet hoặc dữ liệu chưa là Table | Kiểm tra Navigator và tên Excel Table |
| Folder Combine Files lỗi | File không đồng nhất schema hoặc có file tạm | Lọc đúng file, chuẩn hóa header và kiểm tra file mẫu |
| SQL không kết nối | Server/database sai, firewall hoặc credential | Xác nhận endpoint, network route, quyền và driver |
| SQL refresh chậm | Lấy quá nhiều dòng/cột hoặc mất query folding | Lọc/chọn cột sớm và kiểm tra folding |
| Web/API trả 401 hoặc 403 | Credential hết hạn hoặc thiếu quyền | Cập nhật credential theo connector và kiểm tra scope |
| API chỉ trả một phần dữ liệu | Chưa xử lý pagination | Đọc tài liệu API và lấy mọi trang/cursor |
| `Formula.Firewall` | Privacy level hoặc cách kết hợp nguồn | Xem lại privacy và tách staging đúng cách; không bỏ qua cảnh báo |
| Refresh Desktop được nhưng Service lỗi | Credential, gateway, đường dẫn local hoặc quyền khác nhau | Cấu hình lại data source credentials/gateway trong Service |
| Query báo thiếu cột | Schema nguồn đổi tên/xóa cột | Đối chiếu schema, cập nhật mapping và ghi nhận ngoại lệ |
| Merge làm số dòng tăng | Khóa dimension không duy nhất | Kiểm tra khóa và loại bản ghi dimension trùng theo quy tắc |

## 12. Bài thực hành: kết nối bốn nguồn cho báo cáo doanh thu tháng

**Tình huống:** nhóm BI cần lập báo cáo doanh thu tháng 11/2026. Dữ liệu giao dịch ở CSV, ngân sách trong workbook Excel, danh mục vùng trong SQL Server và danh mục kênh bán hàng từ một API trực tuyến. Tất cả số tiền trong bài là VND. Dữ liệu giả định dùng để luyện tập; endpoint và server là ví dụ, không phải thông tin hệ thống thật.

### 12.1. Nguồn CSV: Sales_Nov_2026.csv

Tệp UTF-8, delimiter dấu phẩy, header ở dòng đầu:

```csv
OrderID,OrderDate,RegionCode,ChannelCode,NetRevenueVND
BI-001,2026-11-01,BAC,WEB,450000
BI-002,2026-11-02,NAM,STORE,700000
BI-003,2026-11-02,BAC,WEB,0
BI-004,2026-11-03,TRUNG,WEB,520000
BI-005,2026-11-04,BAC,MOBILE,300000
BI-006,2026-11-05,NAM,WEB,620000
```

Mỗi dòng là một đơn hàng; `OrderID` là khóa giao dịch duy nhất theo giả định. `NetRevenueVND` là số nguyên VND; 0 là giá trị hợp lệ.

### 12.2. Nguồn Excel: Budget_Nov_2026.xlsx

Workbook có Excel Table tên `tblBudget`, với ba cột:

| MonthStart | RegionCode | BudgetVND |
| --- | --- | ---: |
| 2026-11-01 | BAC | 900.000 |
| 2026-11-01 | NAM | 1.000.000 |
| 2026-11-01 | TRUNG | 600.000 |

Tổng ngân sách trong bảng là **2.500.000 VND**.

### 12.3. Nguồn SQL Server: dbo.DimRegion

Server và database được quản trị viên cung cấp. Table `dbo.DimRegion` có cấu trúc:

| RegionCode | RegionName | IsActive |
| --- | --- | --- |
| BAC | Bắc | true |
| NAM | Nam | true |
| TRUNG | Miền Trung | true |

Khóa `RegionCode` duy nhất. Dùng connector SQL Server và chỉ chọn các cột cần thiết.

### 12.4. Nguồn API: danh mục kênh

Endpoint minh họa `https://api.example.com/v1/channel-directory?status=active` trả về:

```json
{
  "data": [
    {"ChannelCode": "WEB", "ChannelName": "Website", "IsActive": true},
    {"ChannelCode": "STORE", "ChannelName": "Cửa hàng", "IsActive": true}
  ]
}
```

API hiện không có mã `MOBILE`. Người làm BI cần ghi nhận mã này là chưa khớp danh mục để chủ dữ liệu xác minh, không tự đổi thành WEB.

### 12.5. Yêu cầu thực hành

1. Tạo bốn truy vấn nguồn riêng: `Source_SalesCsv`, `Source_BudgetWorkbook`, `Source_DimRegionSql`, `Source_ChannelApi`.
2. Dùng Power Query kết nối từng nguồn và ghi rõ connector, credential, đối tượng navigation và kiểu dữ liệu.
3. Chuẩn hóa giao dịch thành `FactSales`, ngân sách thành `FactBudget`, vùng thành `DimRegion`, kênh thành `DimChannel`.
4. Merge `FactSales` với `DimRegion` bằng `RegionCode`, sau đó Merge với `DimChannel` bằng `ChannelCode`.
5. Tạo query audit cho mã vùng/kênh không khớp và giữ lại `OrderID`, mã nguồn cùng tên file/endpoint để truy vết.
6. Nêu query nào nên tắt load và query nào cần nạp vào model.
7. Mô tả cách refresh trong Power BI Service nếu CSV nằm ở file share nội bộ, workbook nằm trên SharePoint và SQL Server ở mạng nội bộ.
8. Đối soát số dòng, tổng doanh thu, tổng ngân sách và số mã kênh chưa khớp trước khi phát hành KPI.

### 12.6. Phần tự đối chiếu

- `FactSales` có **6 dòng** và 6 `OrderID` duy nhất.
- Tổng `NetRevenueVND` nguồn CSV là **2.590.000 VND** (450.000 + 700.000 + 0 + 520.000 + 300.000 + 620.000).
- `FactBudget` có **3 dòng**, tổng `BudgetVND` là **2.500.000 VND**.
- Cả sáu `RegionCode` trong CSV đều khớp một mã vùng trong `DimRegion`.
- Có **5 dòng** có `ChannelCode` khớp API (`WEB` hoặc `STORE`) và **1 dòng** `MOBILE` chưa khớp. Giữ dòng BI-005 trong audit; không âm thầm loại bỏ hoặc đổi mã.
- Tổng doanh thu chia tổng ngân sách theo số liệu thô là **103,6%**. Đây chỉ là tỷ lệ kiểm tra sơ bộ; cần xử lý mã kênh chưa khớp và xác nhận phạm vi kỳ trước khi công bố KPI chính thức.
- `Source_*` và `Stg_*` có thể để connection-only/disable load nếu chỉ phục vụ truy vấn sau; các bảng dimension/fact cần cho mô hình mới được load theo thiết kế.
- Với file share nội bộ và SQL Server on-premises, Power BI Service thường cần gateway được cấu hình đúng. Workbook trên SharePoint có thể dùng refresh cloud trực tiếp nếu connector, credential và chính sách tổ chức hỗ trợ.

**Ghi nhớ:** Power Query có thể kết nối CSV, workbook, database và nguồn trực tuyến qua các connector phù hợp; chất lượng báo cáo phụ thuộc vào việc chọn đúng đối tượng, xác thực đúng quyền, giữ schema và kiểu dữ liệu, quản lý privacy/refresh và đối soát sau khi nạp. Hãy tách truy vấn nguồn, staging, dimension, fact và audit để mỗi lần refresh đều có thể truy vết từ KPI về đúng nguồn dữ liệu.
