# Tách dòng lỗi vào bảng riêng và đối chiếu tổng số dòng nhận được

## 1. Vì sao phải tách dòng lỗi thay vì xóa chúng?

Khi nhập dữ liệu bán hàng, Power Query có thể gặp ngày không hợp lệ, số tiền chứa chữ, mã giao dịch bị thiếu, trạng thái ngoài danh mục hoặc khóa không tìm thấy trong bảng tham chiếu. Nếu người làm báo cáo chỉ chọn **Remove Errors** hoặc lọc bỏ các dòng không hợp lệ để query chạy được, dữ liệu bị loại khỏi kết quả mà không còn dấu vết rõ ràng.

Điều này tạo ra rủi ro trực tiếp cho báo cáo BI:

- Số dòng đầu vào và số dòng đầu ra không còn giải thích được.
- Doanh thu có thể giảm vì giao dịch lỗi bị xóa.
- Người quản lý không biết có bao nhiêu bản ghi cần sửa.
- Không xác định được file nguồn, dòng nguồn và nguyên nhân lỗi.
- Khi Refresh, lỗi mới có thể xuất hiện nhưng báo cáo vẫn chỉ hiển thị một tổng đã bị thiếu.

Cách làm có thể kiểm toán là **giữ toàn bộ bản ghi đã nhận, phân loại từng dòng, tách dòng hợp lệ và dòng lỗi thành hai query riêng, rồi đối chiếu số lượng**.

Một quy trình cơ bản:

1. Đọc dữ liệu nguồn và gắn định danh dòng.
2. Giữ lại giá trị gốc của các trường cần chuyển đổi.
3. Dùng `try` để thử chuyển kiểu và lưu thông tin lỗi.
4. Tạo trạng thái dòng cùng danh sách lý do lỗi.
5. Tạo query dữ liệu hợp lệ.
6. Tạo query ngoại lệ chứa dòng lỗi và thông tin giải thích.
7. Tạo query kiểm soát để xác minh: **Số dòng nhận được = Số dòng hợp lệ + Số dòng lỗi**.

Bài thuộc chương **Power Query nâng cao** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật bằng Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt lỗi chuyển kiểu, lỗi cấu trúc nguồn và ngoại lệ nghiệp vụ.
2. Xác định đúng điểm đếm số dòng nhận được trước khi lọc dữ liệu.
3. Giữ giá trị thô và tạo định danh để truy vết từng dòng.
4. Dùng `try` để ghi nhận lỗi mà không làm dừng toàn bộ query.
5. Tạo cột lý do lỗi và trạng thái VALID/ERROR.
6. Tách dữ liệu hợp lệ và ngoại lệ thành hai query riêng.
7. Tạo bảng đối soát số dòng tổng, hợp lệ và lỗi.
8. Đối chiếu theo từng file hoặc từng batch.
9. Phân biệt đối soát số dòng với đối soát giá trị tiền.
10. Thiết kế quy trình Refresh và xử lý lỗi có thể kiểm toán.

## 2. Phân biệt các loại lỗi trước khi thiết kế query

Không phải mọi vấn đề dữ liệu đều là cùng một loại lỗi. Cần xác định lỗi xảy ra ở tầng nào để chọn cách xử lý.

| Loại vấn đề | Ví dụ | Cách kiểm soát |
|---|---|---|
| **Lỗi cấp file/nguồn** | File không tồn tại, không có quyền đọc, CSV hỏng, workbook không mở được. | Ghi nhận trạng thái file/batch; xử lý ở bước nhập nguồn. |
| **Lỗi cấu trúc** | Thiếu cột bắt buộc, header đổi tên, số cột không đúng schema. | Kiểm tra schema trước khi biến đổi dòng. |
| **Lỗi chuyển kiểu** | Ngày `31/13/2026`, số tiền `abc`. | Dùng `try`, lưu giá trị gốc và thông tin lỗi. |
| **Ngoại lệ nghiệp vụ** | TransactionID trống, trạng thái không thuộc danh mục, mã sản phẩm chưa ánh xạ. | Tạo quy tắc validation và lý do ngoại lệ. |
| **Vi phạm khóa/chất lượng** | TransactionID trùng, khóa danh mục không duy nhất. | Kiểm tra uniqueness và tạo báo cáo kiểm soát riêng. |
| **Lỗi KPI/đối soát** | Tổng nguồn khác tổng đã phân loại, số dòng sau Merge tăng bất thường. | So sánh row count, control total và quan hệ join. |

**Bài này tập trung vào việc tách lỗi ở cấp dòng sau khi nguồn đã được đọc thành bảng.** Nếu một file không thể mở hoặc thiếu cột khiến query không thể tạo bảng dòng, cần có kiểm soát cấp file/schema riêng. Không thể đưa một dòng vào bảng lỗi nếu connector chưa đọc được dòng đó.

### 2.1. Lỗi kỹ thuật và ngoại lệ nghiệp vụ

Ví dụ:

- Ngày bán có chuỗi không chuyển được thành Date: lỗi chuyển kiểu.
- Ngày bán để trống: dữ liệu thiếu, có thể không phát sinh lỗi M nhưng vẫn vi phạm quy tắc.
- Trạng thái `PENDING_REVIEW` không nằm trong danh mục cho phép: ngoại lệ nghiệp vụ.
- Mã sản phẩm đúng mẫu nhưng không có trong danh mục: ngoại lệ mapping.
- TransactionID trùng: vi phạm khóa nếu hợp đồng dữ liệu yêu cầu duy nhất.

Vì vậy, chỉ dùng `Table.SelectRowsWithErrors` sẽ không đủ. Hàm này chọn các dòng có **cell error** trong cột được chỉ định; nó không tự phát hiện ô trống, giá trị ngoài danh mục hoặc khóa trùng. Những quy tắc đó phải được bổ sung bằng validation.

## 3. Kiến trúc query: staging, valid, errors và reconciliation

Nên chia quy trình thành các lớp có trách nhiệm rõ:

| Query | Vai trò | Load gợi ý |
|---|---|---|
| `stg_Sales_Classified` | Đọc nguồn, gắn row key, chuyển kiểu có kiểm soát, tạo lý do lỗi và trạng thái dòng. | Connection only hoặc staging tùy môi trường. |
| `fact_Sales_ValidRows` | Chỉ chứa các dòng vượt qua quy tắc validation. | Load vào Data Model/semantic model nếu dùng phân tích. |
| `audit_Sales_ErrorRows` | Chứa dòng lỗi, giá trị gốc và thông tin giải thích. | Load vào bảng audit riêng hoặc vùng kiểm tra có quyền phù hợp. |
| `audit_Sales_Reconciliation` | Đối chiếu số dòng nhận, hợp lệ, lỗi và trạng thái cân bằng. | Load để theo dõi chất lượng/refresh. |
| `audit_SourceFiles` | Theo dõi file kỳ vọng, file thực nhận và lỗi cấp file. | Load vào khu vực kiểm soát nếu dùng folder. |

Sơ đồ:

~~~mermaid
flowchart TD
    A["Nguồn Excel / CSV / Folder"] --> B["Đọc và đếm dòng nhận được"]
    B --> C["stg_Sales_Classified"]
    C --> D{"RowStatus"}
    D -- "VALID" --> E["fact_Sales_ValidRows"]
    D -- "ERROR" --> F["audit_Sales_ErrorRows"]
    E --> G["audit_Sales_Reconciliation"]
    F --> G
    B --> H["Kiểm soát file / schema"]
    H --> G
    G --> I{"Received = Valid + Error?"}
    I -- "Đúng" --> J["Cho phép bước công bố tiếp theo"]
    I -- "Sai" --> K["Giữ trạng thái FAIL và điều tra"]
~~~

Không nên tạo hai query bằng cách sao chép hai phiên bản logic làm sạch khác nhau. Hãy tạo **một query staging phân loại**, sau đó tạo query hợp lệ và query lỗi bằng thao tác **Reference** hoặc tham chiếu cùng query nền. Như vậy hai nhánh sử dụng chung quy tắc phân loại.

Lưu ý: query tham chiếu không đồng nghĩa dữ liệu đã được materialize thành một snapshot vật lý duy nhất. Tùy connector và cách host đánh giá query, nguồn có thể được đọc lại. Nếu nguồn thay đổi giữa các lần đánh giá, hai nhánh có thể không cùng một snapshot. Với quy trình kiểm toán nghiêm ngặt, hãy dùng file/batch bất biến, snapshot nguồn hoặc vùng staging được lưu cố định cho cùng một lần chạy.

## 4. Chọn điểm đếm số dòng nhận được

Đây là bước quyết định để phép đối soát có ý nghĩa.

**ReceivedRows** nên được đếm sau khi connector đã đọc được các bản ghi dữ liệu và xử lý cấu trúc header cần thiết, nhưng **trước khi lọc theo trạng thái, loại bỏ dòng lỗi, loại trùng hoặc áp dụng điều kiện nghiệp vụ**.

Ví dụ luồng:

1. Kết nối file.
2. Xác định header và tạo bảng dữ liệu.
3. Giữ tên file nguồn.
4. Gắn số thứ tự dòng nguồn.
5. Ghi nhận số dòng nhận được.
6. Bắt đầu chuyển kiểu và validation.
7. Chia VALID/ERROR.

Không đếm sau bước lọc PAID nếu mục tiêu là đối chiếu toàn bộ bản ghi nhận được. Không đếm sau `Remove Errors` vì các dòng lỗi đã bị loại khỏi mẫu số.

### 4.1. Quy ước về dòng trống và dòng tiêu đề

Cần ghi rõ định nghĩa “dòng nhận được”:

- Header không được tính là bản ghi dữ liệu.
- Dòng tiêu đề lặp bên trong file phải được phát hiện và phân loại hoặc loại theo quy tắc có ghi nhận.
- Dòng trắng do parser bỏ qua có thể không xuất hiện trong bảng mà Power Query nhận được.
- Nếu dòng trắng có ý nghĩa hoặc cần kiểm toán, phải giữ chúng và phân loại thành EMPTY_ROW.
- Dòng subtotal/tổng cộng trong file nguồn phải được nhận diện rõ, không để lẫn với giao dịch.

Số dòng Power Query đọc được là số record mà connector trả về sau bước parse/header. Nó không mặc nhiên bằng số dòng vật lý trong file văn bản. Nếu hợp đồng yêu cầu so với số dòng vật lý, cần có kiểm tra ở tầng file hoặc quy trình nhận file riêng.

### 4.2. Gắn định danh dòng nguồn

Một dòng lỗi cần trả lời được: **nó đến từ file nào, vị trí nào, giao dịch nào?**

Nên giữ:

- `SourceFile`: tên file hoặc mã nguồn.
- `SourceRowNumber`: số thứ tự dòng trong file/bảng.
- `SourceRowKey`: khóa truy vết kết hợp file và số dòng.
- `TransactionID`: khóa nghiệp vụ nếu có.

Ví dụ tạo index cho một bảng nguồn đơn:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name = "tblSalesRaw"]}[Content],
    WithRowNumber = Table.AddIndexColumn(
        Source,
        "SourceRowNumber",
        1,
        1,
        Int64.Type
    ),
    WithRowKey = Table.AddColumn(
        WithRowNumber,
        "SourceRowKey",
        each [SourceFile] & "|" & Text.From([SourceRowNumber]),
        type text
    )
in
    WithRowKey
~~~

Với nguồn Folder chứa nhiều file, hãy giữ `Source.Name` và tạo số dòng **bên trong từng file trước khi Append/Combine**. Nếu chỉ thêm index sau khi ghép toàn bộ folder, số thứ tự có thể thay đổi khi danh sách file hoặc thứ tự dòng thay đổi.

Index chỉ ổn định trong cùng một snapshot và thứ tự nguồn. Nếu hệ thống nguồn cung cấp row ID bất biến, hãy ưu tiên row ID đó. Không dùng riêng TransactionID làm row key nếu TransactionID có thể trống hoặc trùng.

## 5. Bộ dữ liệu minh họa

Một nhóm BI nhận file `Sales_2026_10.csv`. Mỗi dòng là một giao dịch. Dữ liệu thô được đưa vào Excel Table `tblSalesRaw` với các cột text:

| SourceFile | TransactionID | OrderDateRaw | AmountRaw | StatusRaw |
|---|---|---|---|---|
| Sales_2026_10.csv | T001 | 01/10/2026 | 300000 | PAID |
| Sales_2026_10.csv | T002 | 02/10/2026 | 200000 | PAID |
| Sales_2026_10.csv | T003 | 03/10/2026 | abc | PAID |
| Sales_2026_10.csv | T004 | 31/13/2026 | 90000 | PAID |
| Sales_2026_10.csv | T005 | 04/10/2026 | 150000 | CANCELLED |
| Sales_2026_10.csv | T006 | 05/10/2026 | 400000 | PAID |
| Sales_2026_10.csv | T007 | 06/10/2026 |  | PAID |

Quy tắc của ví dụ:

- Ngày được đọc theo locale `vi-VN` với định dạng ngày/tháng/năm.
- Amount phải chuyển được thành số.
- TransactionID không được để trống.
- Status chỉ nhận PAID, CANCELLED hoặc REFUNDED.
- Dòng có ít nhất một lỗi validation được xếp vào ERROR.
- CANCELLED là một trạng thái nghiệp vụ hợp lệ, không phải lỗi dữ liệu.
- Dòng ERROR vẫn được giữ lại trong bảng audit.

Kết quả dự kiến:

| TransactionID | Vấn đề | Phân loại |
|---|---|---|
| T001 | Không có | VALID |
| T002 | Không có | VALID |
| T003 | Amount là abc, không chuyển được thành số | ERROR |
| T004 | Ngày 31/13/2026 không hợp lệ | ERROR |
| T005 | CANCELLED là trạng thái được chấp nhận | VALID |
| T006 | Không có | VALID |
| T007 | Amount bị thiếu | ERROR |

Có **7 dòng nhận được**, **4 dòng hợp lệ** và **3 dòng lỗi**. CANCELLED vẫn thuộc 4 dòng hợp lệ vì đây là dữ liệu giao dịch có trạng thái hợp lệ; việc có tính vào KPI doanh thu hay không là một quy tắc phân tích ở bước sau.

## 6. Tạo query staging và dùng try để giữ lỗi

Tạo query mới, đặt tên `stg_Sales_Classified`. M code sau minh họa nguồn là Excel Table `tblSalesRaw`. Các cột raw trong bảng nguồn được giữ dạng text để có thể thử chuyển kiểu mà không làm mất biểu diễn ban đầu.

~~~powerquery
let
    // 1. Đọc nguồn và gắn số dòng ngay sau khi nhận dữ liệu.
    Source = Excel.CurrentWorkbook(){[Name = "tblSalesRaw"]}[Content],

    WithRowNumber = Table.AddIndexColumn(
        Source,
        "SourceRowNumber",
        1,
        1,
        Int64.Type
    ),

    // 2. Giữ các trường nguồn ở dạng text.
    TypedRaw = Table.TransformColumnTypes(
        WithRowNumber,
        {
            {"SourceFile", type text},
            {"TransactionID", type text},
            {"OrderDateRaw", type text},
            {"AmountRaw", type text},
            {"StatusRaw", type text}
        }
    ),

    // 3. Tạo khóa truy vết cho từng dòng.
    WithRowKey = Table.AddColumn(
        TypedRaw,
        "SourceRowKey",
        each [SourceFile] & "|" & Text.From([SourceRowNumber]),
        type text
    ),

    // 4. Thử chuyển ngày. Giữ lại record do try trả về.
    WithDateTry = Table.AddColumn(
        WithRowKey,
        "DateTry",
        each
            if [OrderDateRaw] = null then
                [HasError = false, Value = null]
            else if Text.Trim([OrderDateRaw]) = "" then
                [HasError = false, Value = null]
            else
                try Date.FromText(
                    Text.Trim([OrderDateRaw]),
                    [Culture = "vi-VN"]
                ),
        type record
    ),

    // 5. Thử chuyển số tiền theo locale Việt Nam.
    WithAmountTry = Table.AddColumn(
        WithDateTry,
        "AmountTry",
        each
            if [AmountRaw] = null then
                [HasError = false, Value = null]
            else if Text.Trim([AmountRaw]) = "" then
                [HasError = false, Value = null]
            else
                try Number.FromText(
                    Text.Trim([AmountRaw]),
                    "vi-VN"
                ),
        type record
    ),

    // 6. Tách cờ lỗi từ record try.
    WithDateHasError = Table.AddColumn(
        WithAmountTry,
        "DateHasError",
        each [DateTry][HasError],
        type logical
    ),

    WithAmountHasError = Table.AddColumn(
        WithDateHasError,
        "AmountHasError",
        each [AmountTry][HasError],
        type logical
    ),

    // 7. Lấy giá trị đã chuyển đổi; lỗi được để null và có cờ riêng.
    WithOrderDate = Table.AddColumn(
        WithAmountHasError,
        "OrderDate",
        each if [DateHasError] then null else [DateTry][Value],
        type nullable date
    ),

    WithAmount = Table.AddColumn(
        WithOrderDate,
        "Amount",
        each if [AmountHasError] then null else [AmountTry][Value],
        type nullable number
    ),

    // 8. Giữ thông báo lỗi kỹ thuật nếu chuyển kiểu thất bại.
    WithDateErrorMessage = Table.AddColumn(
        WithAmount,
        "DateErrorMessage",
        each
            if [DateHasError] then [DateTry][Error][Message]
            else null,
        type nullable text
    ),

    WithAmountErrorMessage = Table.AddColumn(
        WithDateErrorMessage,
        "AmountErrorMessage",
        each
            if [AmountHasError] then [AmountTry][Error][Message]
            else null,
        type nullable text
    ),

    // 9. Chuẩn hóa trạng thái nhưng vẫn giữ StatusRaw.
    WithNormalizedStatus = Table.AddColumn(
        WithAmountErrorMessage,
        "StatusNormalized",
        each
            if [StatusRaw] = null then null
            else Text.Upper(Text.Trim([StatusRaw])),
        type nullable text
    ),

    // 10. Tạo danh sách lý do lỗi cho từng dòng.
    WithErrorReasons = Table.AddColumn(
        WithNormalizedStatus,
        "ErrorReasons",
        each
            List.RemoveNulls(
                {
                    if [TransactionID] = null then
                        "MISSING_TRANSACTION_ID"
                    else if Text.Trim([TransactionID]) = "" then
                        "MISSING_TRANSACTION_ID"
                    else
                        null,

                    if [OrderDateRaw] = null then
                        "MISSING_ORDER_DATE"
                    else if Text.Trim([OrderDateRaw]) = "" then
                        "MISSING_ORDER_DATE"
                    else if [DateHasError] then
                        "INVALID_ORDER_DATE"
                    else
                        null,

                    if [AmountRaw] = null then
                        "MISSING_AMOUNT"
                    else if Text.Trim([AmountRaw]) = "" then
                        "MISSING_AMOUNT"
                    else if [AmountHasError] then
                        "INVALID_AMOUNT"
                    else
                        null,

                    if [StatusNormalized] = null then
                        "MISSING_STATUS"
                    else if [StatusNormalized] = "" then
                        "MISSING_STATUS"
                    else if not List.Contains(
                        {"PAID", "CANCELLED", "REFUNDED"},
                        [StatusNormalized]
                    ) then
                        "UNKNOWN_STATUS"
                    else
                        null
                }
            ),
        type list
    ),

    // 11. Tạo chuỗi lý do để dễ đọc trong bảng audit.
    WithErrorReasonText = Table.AddColumn(
        WithErrorReasons,
        "ErrorReasonText",
        each
            if List.IsEmpty([ErrorReasons]) then null
            else Text.Combine([ErrorReasons], "; "),
        type nullable text
    ),

    // 12. Phân loại dòng.
    WithRowStatus = Table.AddColumn(
        WithErrorReasonText,
        "RowStatus",
        each
            if List.IsEmpty([ErrorReasons]) then "VALID"
            else "ERROR",
        type text
    ),

    // 13. Giữ raw, giá trị đã parse và thông tin audit.
    Result = Table.SelectColumns(
        WithRowStatus,
        {
            "SourceFile",
            "SourceRowNumber",
            "SourceRowKey",
            "TransactionID",
            "OrderDateRaw",
            "AmountRaw",
            "StatusRaw",
            "OrderDate",
            "Amount",
            "StatusNormalized",
            "DateErrorMessage",
            "AmountErrorMessage",
            "ErrorReasons",
            "ErrorReasonText",
            "RowStatus"
        }
    )
in
    Result
~~~

### 6.1. Vì sao lưu record từ try?

Một biểu thức `try` không chỉ trả về giá trị. Nó trả về một record mô tả kết quả:

- Nếu thành công: có `HasError = false` và `Value`.
- Nếu thất bại: có `HasError = true` và `Error` chứa thông tin lỗi.

Ví dụ:

~~~powerquery
try Number.FromText("1250000", "vi-VN")
~~~

trả record thành công có giá trị số 1250000.

~~~powerquery
try Number.FromText("abc", "vi-VN")
~~~

trả record có HasError bằng true và thông tin lỗi. Nhờ đó, query có thể tiếp tục phân loại các dòng khác thay vì dừng toàn bộ khi gặp một giá trị không chuyển được.

### 6.2. Đừng dùng otherwise null nếu cần audit

Cách viết ngắn:

~~~powerquery
try Number.FromText([AmountRaw], "vi-VN") otherwise null
~~~

giữ query chạy tiếp, nhưng bỏ thông tin cho biết phép chuyển đổi thất bại. Sau đó khó phân biệt:

- Nguồn thật sự để trống.
- Giá trị không hợp lệ.
- Giá trị đã chuyển thành null theo quy tắc.

Khi cần tách lỗi, hãy giữ record từ `try` hoặc tạo cờ lỗi và thông báo riêng. Chỉ dùng `otherwise null` khi nghiệp vụ cho phép mất chi tiết lỗi và đã có một cơ chế audit khác.

### 6.3. Lỗi chuyển kiểu và giá trị thiếu được kiểm tra riêng

Trong code, ngày/amount trống được tạo record thành công có Value null, không gắn HasError. Sau đó validation đánh dấu MISSING_ORDER_DATE hoặc MISSING_AMOUNT.

Điều này có chủ đích: **trống không đồng nghĩa với lỗi parse**. Nếu chỉ nhìn HasError, các giá trị thiếu có thể bị coi là hợp lệ. Quy tắc validation phải kiểm tra cả null/blank lẫn lỗi chuyển kiểu.

## 7. Tạo query chỉ chứa dòng hợp lệ

Sau khi lưu query `stg_Sales_Classified`, trong Power Query Editor:

1. Nhấp phải query `stg_Sales_Classified`.
2. Chọn **Reference** để tạo query mới tham chiếu kết quả staging.
3. Đổi tên thành `fact_Sales_ValidRows`.
4. Mở Advanced Editor hoặc dùng giao diện để lọc `RowStatus = VALID`.
5. Chọn các cột cần dùng cho fact table.

M code:

~~~powerquery
let
    Source = stg_Sales_Classified,

    ValidRows = Table.SelectRows(
        Source,
        each [RowStatus] = "VALID"
    ),

    Result = Table.SelectColumns(
        ValidRows,
        {
            "SourceFile",
            "SourceRowNumber",
            "SourceRowKey",
            "TransactionID",
            "OrderDate",
            "Amount",
            "StatusNormalized"
        }
    )
in
    Result
~~~

**Dòng hợp lệ không nhất thiết là dòng được tính vào doanh thu.** Trong ví dụ, T005 có trạng thái CANCELLED nhưng dữ liệu vẫn hợp lệ về cấu trúc và kiểu. Có thể giữ nó trong fact table rồi dùng measure hoặc quy tắc báo cáo để loại khỏi KPI PAID. Không trộn khái niệm “dòng dữ liệu hợp lệ” với “dòng đủ điều kiện tính một chỉ số”.

## 8. Tạo query riêng chứa dòng lỗi

Tương tự, Reference query `stg_Sales_Classified`:

1. Chọn **Reference**.
2. Đặt tên `audit_Sales_ErrorRows`.
3. Lọc `RowStatus = ERROR`.
4. Giữ nguyên raw values, row key, thông báo lỗi và lý do.

M code:

~~~powerquery
let
    Source = stg_Sales_Classified,

    ErrorRows = Table.SelectRows(
        Source,
        each [RowStatus] = "ERROR"
    ),

    Result = Table.SelectColumns(
        ErrorRows,
        {
            "SourceFile",
            "SourceRowNumber",
            "SourceRowKey",
            "TransactionID",
            "OrderDateRaw",
            "AmountRaw",
            "StatusRaw",
            "OrderDate",
            "Amount",
            "StatusNormalized",
            "DateErrorMessage",
            "AmountErrorMessage",
            "ErrorReasonText",
            "RowStatus"
        }
    )
in
    Result
~~~

Trong bảng audit dùng để Load, đoạn query trên giữ `ErrorReasonText` dạng text để dễ lọc, xuất và giao việc. Danh sách `ErrorReasons` vẫn có trong staging để phục vụ xử lý trong M; nếu cần phân tích từng lần xuất hiện lỗi, hãy tạo một query riêng và Expand list có chủ đích.

### 8.1. Bảng lỗi nên có những trường nào?

| Trường | Mục đích |
|---|---|
| SourceFile | Truy vết file nguồn. |
| SourceRowNumber | Xác định dòng nguồn. |
| SourceRowKey | Định danh bản ghi trong snapshot. |
| TransactionID | Tra cứu giao dịch ở hệ thống nguồn. |
| OrderDateRaw / AmountRaw / StatusRaw | Giữ dữ liệu gốc để sửa hoặc yêu cầu gửi lại. |
| DateErrorMessage / AmountErrorMessage | Thông tin lỗi kỹ thuật khi chuyển kiểu. |
| ErrorReasons (staging) | Danh sách mã lỗi có thể dùng để lọc/nhóm trong M. |
| ErrorReasonText | Chuỗi dễ đọc cho người xử lý. |
| RowStatus | Trạng thái phân loại. |

Có thể bổ sung Owner, ResolutionStatus, ResolutionNote và ResolvedAt trong một quy trình quản lý ngoại lệ riêng. Không nên ghi sửa trực tiếp vào bảng audit do query tạo ra vì Refresh có thể ghi đè kết quả. Hãy lưu thông tin xử lý ở bảng theo dõi riêng và nối bằng SourceRowKey hoặc khóa nghiệp vụ phù hợp.

### 8.2. Một dòng có thể có nhiều lý do lỗi

Ví dụ một dòng có cả TransactionID trống và Amount không hợp lệ. Danh sách ErrorReasons có thể chứa hai mã:

~~~text
MISSING_TRANSACTION_ID
INVALID_AMOUNT
~~~

Khi đó:

- Số dòng lỗi vẫn là **1**.
- Số lượng lý do lỗi là **2**.

Không cộng số lần xuất hiện của từng mã lỗi để suy ra số dòng lỗi; một dòng có thể xuất hiện ở nhiều nhóm nguyên nhân. Khi làm báo cáo lỗi, phân biệt **distinct error rows** và **error occurrences**.

## 9. Tạo query đối chiếu tổng số dòng

Tạo query mới tên `audit_Sales_Reconciliation`. Query này tham chiếu staging, valid rows và error rows.

~~~powerquery
let
    Classified = stg_Sales_Classified,
    Valid = fact_Sales_ValidRows,
    Errors = audit_Sales_ErrorRows,

    ReceivedRows = Table.RowCount(Classified),
    ValidRows = Table.RowCount(Valid),
    ErrorRows = Table.RowCount(Errors),

    ClassifiedRows = ValidRows + ErrorRows,
    IsBalanced = ReceivedRows = ClassifiedRows,

    Result = #table(
        type table [
            ReceivedRows = Int64.Type,
            ValidRows = Int64.Type,
            ErrorRows = Int64.Type,
            ClassifiedRows = Int64.Type,
            IsBalanced = logical,
            CheckStatus = text
        ],
        {
            {
                ReceivedRows,
                ValidRows,
                ErrorRows,
                ClassifiedRows,
                IsBalanced,
                if IsBalanced then "PASS" else "FAIL"
            }
        }
    )
in
    Result
~~~

Kết quả với bộ dữ liệu minh họa:

| ReceivedRows | ValidRows | ErrorRows | ClassifiedRows | IsBalanced | CheckStatus |
|---:|---:|---:|---:|---|---|
| 7 | 4 | 3 | 7 | TRUE | PASS |

Công thức kiểm soát:

**ReceivedRows = ValidRows + ErrorRows**

Nếu kết quả FAIL, cần dừng bước công bố hoặc đánh dấu batch chưa đạt để điều tra. Không tự điều chỉnh số đếm để ép về PASS.

### 9.1. Kiểm tra thêm số dòng bị phân loại trùng

Phép cộng số dòng chưa phát hiện một dòng xuất hiện ở cả hai nhánh và một dòng bị bỏ sót nếu hai lỗi triệt tiêu nhau. Vì vậy nên kiểm tra thêm khóa:

- SourceRowKey trong staging phải duy nhất.
- ValidRows và ErrorRows không được giao nhau.
- Mỗi SourceRowKey trong staging phải xuất hiện đúng một lần trong hợp của hai nhánh.

Ví dụ có thể tạo query kiểm tra uniqueness:

~~~powerquery
let
    Source = stg_Sales_Classified,

    Grouped = Table.Group(
        Source,
        {"SourceRowKey"},
        {
            {
                "RowCount",
                each Table.RowCount(_),
                Int64.Type
            }
        }
    ),

    DuplicateKeys = Table.SelectRows(
        Grouped,
        each [RowCount] > 1
    )
in
    DuplicateKeys
~~~

Query này phải trả về 0 dòng. Nếu SourceRowKey trùng, cần sửa cách tạo định danh hoặc điều tra việc nguồn bị lặp.

Để kiểm tra giao nhau giữa hai nhánh, dùng Merge với JoinKind.Inner trên SourceRowKey; kết quả phải rỗng. Để kiểm tra dòng bị thiếu khỏi cả hai nhánh, dùng Left Anti từ staging tới bảng hợp của hai nhánh; kết quả cũng phải rỗng. Các kiểm tra này bổ sung cho phép cộng tổng.

## 10. Đối chiếu theo từng file trong Folder

Khi nhập nhiều file, tổng số dòng toàn batch có thể đúng nhưng một file riêng bị thiếu. Vì vậy cần đối soát theo SourceFile.

Ví dụ query nhóm số dòng:

~~~powerquery
let
    Source = stg_Sales_Classified,

    Grouped = Table.Group(
        Source,
        {"SourceFile"},
        {
            {
                "ReceivedRows",
                each Table.RowCount(_),
                Int64.Type
            },
            {
                "ValidRows",
                each Table.RowCount(
                    Table.SelectRows(
                        _,
                        (r) => r[RowStatus] = "VALID"
                    )
                ),
                Int64.Type
            },
            {
                "ErrorRows",
                each Table.RowCount(
                    Table.SelectRows(
                        _,
                        (r) => r[RowStatus] = "ERROR"
                    )
                ),
                Int64.Type
            }
        }
    ),

    WithCheck = Table.AddColumn(
        Grouped,
        "IsBalanced",
        each [ReceivedRows] = [ValidRows] + [ErrorRows],
        type logical
    )
in
    WithCheck
~~~

Bảng kết quả có một dòng cho mỗi file. Có thể thêm:

- Kỳ dữ liệu.
- Mã cửa hàng.
- Số file dự kiến.
- Số file thực nhận.
- Số dòng dự kiến theo manifest.
- Số dòng thực nhận.
- Số dòng lỗi.
- Tổng Amount parse được.

### 10.1. Dùng manifest để phát hiện file bị thiếu

Nếu tổ chức biết trước mỗi ngày phải nhận 12 file cửa hàng, hãy tạo manifest hoặc danh sách file kỳ vọng. So sánh danh sách kỳ vọng với danh sách file thực tế trong Folder:

- **Expected but missing:** file dự kiến nhưng chưa nhận.
- **Received but unexpected:** file có mặt nhưng không nằm trong manifest.
- **Received and expected:** file nhận đúng kế hoạch.
- **Duplicate delivery:** một nội dung được gửi nhiều lần hoặc có tên file biến thể.

Một query chỉ đếm file hiện có không thể phát hiện file bị thiếu nếu không biết số lượng hoặc danh sách file kỳ vọng.

### 10.2. Lỗi cấp file phải được theo dõi riêng

Nếu file bị hỏng hoặc không có quyền đọc, query có thể dừng trước khi tạo các dòng của file đó. Không đưa file không đọc được thành “0 dòng lỗi” rồi coi batch đã cân bằng.

Tạo trạng thái file riêng như RECEIVED, READ_SUCCESS, SCHEMA_ERROR, FILE_ERROR, MISSING. Báo cáo batch cần thể hiện cả **file status** và **row status**. Một batch chỉ được công bố khi các file bắt buộc đã được nhận và đọc thành công hoặc có quyết định ngoại lệ được phê duyệt.

## 11. Lỗi cell trong Power Query và hàm Table.SelectRowsWithErrors

Power Query có hàm:

~~~powerquery
Table.SelectRowsWithErrors(
    PreviousStep,
    {"OrderDate", "Amount"}
)
~~~

Hàm này chọn các dòng có lỗi trong một hoặc nhiều cột được chỉ định. Nó hữu ích khi một bước chuyển kiểu đã tạo cell error trong table.

Tuy nhiên, cần hiểu giới hạn:

- Nó không phát hiện giá trị null nếu null không phải error.
- Nó không tự phát hiện trạng thái ngoài danh mục.
- Nó không tự phát hiện mã chưa ánh xạ nếu Merge chỉ tạo null.
- Nó không kiểm tra khóa trùng.
- Nó không cung cấp toàn bộ quy trình phân loại theo quy tắc nghiệp vụ.

Nếu đã dùng `try` và chuyển lỗi thành record/flag, các cell không còn là Error ở bước sau; khi đó lọc theo RowStatus hoặc cờ lỗi. Không gọi `Table.SelectRowsWithErrors` rồi mong nó tìm các lỗi đã được chuyển thành giá trị thông thường.

### 11.1. Remove Errors có thể làm mất dấu dữ liệu

`Table.RemoveRowsWithErrors` loại bỏ các dòng có cell error. Dùng nó chỉ khi quy tắc nghiệp vụ cho phép loại dòng và có cơ chế ghi nhận số dòng bị loại. Trong quy trình audit, nên tách lỗi ra trước, lưu lại raw values và lý do rồi mới tạo bảng fact sạch.

## 12. Đối soát số dòng khác với đối soát tổng tiền

Số dòng cho biết mọi bản ghi nhận được đã được phân loại. Nó **không chứng minh tổng doanh thu đúng**.

Với ví dụ:

- T001: Amount 300.000, VALID, PAID.
- T002: Amount 200.000, VALID, PAID.
- T003: Amount không parse được, ERROR, PAID.
- T004: Amount 90.000 parse được nhưng ngày lỗi, ERROR, PAID.
- T005: Amount 150.000, VALID, CANCELLED.
- T006: Amount 400.000, VALID, PAID.
- T007: Amount thiếu, ERROR, PAID.

Tổng các Amount parse được trong staging là:

~~~text
300.000 + 200.000 + 90.000 + 150.000 + 400.000
= 1.140.000 VND
~~~

Tổng Amount trong valid rows là:

~~~text
300.000 + 200.000 + 150.000 + 400.000
= 1.050.000 VND
~~~

Tổng Amount đã parse được trong error rows là **90.000 VND**. Hai dòng lỗi còn lại có Amount không parse được hoặc bị thiếu. Vì vậy không thể khẳng định tổng tiền nguồn đầy đủ chỉ từ số 1.140.000 VND.

Đối soát tiền phải có trạng thái riêng:

- Số dòng có Amount parse được.
- Số dòng Amount lỗi/thiếu.
- Tổng Amount parse được.
- Tổng Amount trong valid rows.
- Tổng Amount của error rows nhưng đã parse được.
- Giá trị chưa thể xác định do dữ liệu nguồn lỗi.

**Không thay Amount lỗi bằng 0 để ép tổng tiền khớp.** 0 là giá trị số đã xác nhận; null hoặc error thể hiện chưa có giá trị tin cậy. Nếu cần ước tính hoặc tạm ghi nhận, phải có trường và quy tắc riêng, không ghi đè giá trị gốc.

### 12.1. Đối soát KPI theo trạng thái

Nếu KPI doanh thu chỉ tính PAID, có thể lọc trạng thái sau khi dòng đã qua kiểm tra. Trong ví dụ, các dòng PAID hợp lệ là T001, T002 và T006, tổng 900.000 VND. T004 có Amount 90.000 nhưng ngày không hợp lệ; T003 và T007 có Amount không xác định. Không nên công bố 900.000 VND như tổng PAID đầy đủ mà không nêu rằng còn ba dòng PAID trong bảng lỗi.

Bảng quản trị có thể hiển thị song song:

| Chỉ số kiểm soát | Kết quả |
|---|---:|
| Tổng dòng nhận được | 7 |
| Dòng hợp lệ | 4 |
| Dòng lỗi | 3 |
| PAID hợp lệ đã parse Amount | 3 dòng |
| PAID lỗi | 3 dòng |
| Amount parse được trong PAID hợp lệ | 900.000 VND |
| Amount parse được trong dòng lỗi | 90.000 VND |
| PAID có Amount không xác định | 2 dòng |

Bảng này giúp người ra quyết định thấy cả kết quả tạm tính và mức độ chưa hoàn chỉnh của dữ liệu.

## 13. Thiết kế mã lỗi và quy trình xử lý ngoại lệ

Không nên chỉ ghi một thông báo chung như “Invalid row”. Mã lỗi nên ổn định để có thể nhóm, thống kê và giao việc.

| Mã lỗi | Ý nghĩa | Hành động gợi ý |
|---|---|---|
| MISSING_TRANSACTION_ID | Thiếu mã giao dịch | Yêu cầu nguồn bổ sung hoặc tra cứu theo khóa khác. |
| MISSING_ORDER_DATE | Thiếu ngày | Kiểm tra hệ thống nguồn và kỳ ghi nhận. |
| INVALID_ORDER_DATE | Không chuyển được ngày | Xác minh định dạng/locale hoặc giá trị ngày. |
| MISSING_AMOUNT | Thiếu số tiền | Đối chiếu chứng từ nguồn. |
| INVALID_AMOUNT | Số tiền không parse được | Kiểm tra delimiter, locale và ký tự ngoài dự kiến. |
| MISSING_STATUS | Thiếu trạng thái | Xác minh trạng thái trong hệ thống nguồn. |
| UNKNOWN_STATUS | Trạng thái ngoài danh mục | Cập nhật mapping sau khi chủ nghiệp vụ phê duyệt. |
| UNMAPPED_PRODUCT | Mã sản phẩm không có trong danh mục | Bổ sung danh mục hoặc xác minh mã. |
| DUPLICATE_TRANSACTION_ID | Mã giao dịch trùng | Kiểm tra khóa nghiệp vụ và quy tắc dedup. |

### 13.1. Một dòng, nhiều lỗi

Nên lưu danh sách ErrorReasons để một dòng có thể có nhiều mã lỗi. Nếu cần báo cáo theo mã lỗi, có thể tạo query riêng bằng cách Expand List thành nhiều dòng. Khi làm vậy, số dòng của bảng lỗi đã expand là **số lần xuất hiện lỗi**, không còn là số dòng giao dịch lỗi duy nhất.

Giữ bảng audit gốc ở grain một dòng nguồn. Tạo bảng error occurrences riêng cho phân tích nguyên nhân nếu cần.

### 13.2. Không sửa bảng audit do query sinh ra

Query audit là kết quả tái tạo từ nguồn và quy tắc. Khi Refresh, các thay đổi thủ công trong bảng nạp có thể mất. Nên tách:

- Query lỗi: dữ liệu lỗi được phát hiện tự động.
- Bảng xử lý ngoại lệ: người phụ trách, trạng thái xử lý, ghi chú, ngày giải quyết.
- Query kết hợp: nối bảng lỗi với thông tin xử lý theo SourceRowKey hoặc khóa nghiệp vụ.

Nhờ vậy, dữ liệu gốc, phát hiện tự động và quyết định xử lý được lưu riêng.

## 14. Trùng khóa và chống loại dòng âm thầm

Một dòng có thể hợp lệ về kiểu dữ liệu nhưng trùng TransactionID với dòng khác. Nếu hợp đồng nguồn yêu cầu ID duy nhất, duplicate là một ngoại lệ cần báo cáo.

Ví dụ kiểm tra:

~~~powerquery
let
    Source = stg_Sales_Classified,

    NonBlankIDs = Table.SelectRows(
        Source,
        each [TransactionID] <> null
            and Text.Trim([TransactionID]) <> ""
    ),

    Grouped = Table.Group(
        NonBlankIDs,
        {"TransactionID"},
        {
            {
                "Occurrences",
                each Table.RowCount(_),
                Int64.Type
            }
        }
    ),

    Duplicates = Table.SelectRows(
        Grouped,
        each [Occurrences] > 1
    )
in
    Duplicates
~~~

Không dùng `Table.Distinct` ngay đầu quy trình nếu chưa xác định bản ghi nào là đúng. Nếu loại trùng, phải có quy tắc ưu tiên (ví dụ phiên bản mới nhất, trạng thái cuối cùng, nguồn có thẩm quyền) và lưu số dòng bị loại cùng lý do.

Nếu duplicate được tính là lỗi dòng, cần xác định rõ cả hai dòng cùng TransactionID sẽ bị đưa vào error hay chỉ dòng xuất hiện sau. Quy tắc phải nhất quán và có thể giải thích.

## 15. Load và hiển thị kết quả ở Excel hoặc Power BI

Tổ chức Load theo vai trò:

| Query | Excel | Power BI |
|---|---|---|
| stg_Sales_Classified | Only Create Connection hoặc vùng staging có kiểm soát. | Tắt Enable Load nếu chỉ là query trung gian. |
| fact_Sales_ValidRows | Table hoặc Excel Data Model. | Load vào semantic model nếu dùng phân tích. |
| audit_Sales_ErrorRows | Worksheet audit có quyền phù hợp. | Bảng audit riêng; phân quyền người xem phù hợp. |
| audit_Sales_Reconciliation | Worksheet/control sheet hoặc PivotTable. | Bảng kiểm soát, visual trạng thái hoặc trang giám sát refresh. |
| audit_SourceFiles | Bảng manifest/file status. | Bảng kiểm soát nguồn trong model hoặc pipeline giám sát. |

Không đưa raw data nhạy cảm vào dashboard công khai chỉ vì cần hiển thị lỗi. Bảng audit có thể chứa mã khách hàng, số tiền hoặc thông tin giao dịch; chỉ người xử lý có quyền mới nên xem chi tiết.

### 15.1. Trạng thái công bố

Một quy trình có thể định nghĩa:

- **PASS:** số dòng cân bằng, file bắt buộc đã đọc, kiểm tra schema đạt.
- **PASS_WITH_EXCEPTIONS:** số dòng cân bằng nhưng còn lỗi dòng đã được ghi nhận; việc công bố KPI phụ thuộc ngưỡng được phê duyệt.
- **FAIL:** mất dòng, phân loại trùng, file bắt buộc thiếu, schema lỗi hoặc phép đối soát không cân bằng.
- **NOT_RUN:** chưa có batch hoặc chưa chạy kiểm tra.

Không tự quy định tỷ lệ lỗi chấp nhận được. Ngưỡng phải do chủ sở hữu báo cáo/nghiệp vụ phê duyệt theo mức độ trọng yếu.

## 16. Refresh, snapshot và tính nhất quán giữa các nhánh

Khi Refresh, staging, valid, error và reconciliation cần cùng phản ánh một phiên bản dữ liệu. Nếu nguồn bị ghi đè trong lúc các query được đánh giá, các nhánh có thể đọc những trạng thái khác nhau.

Biện pháp:

1. Mỗi lần nhận dữ liệu có BatchID hoặc kỳ nguồn rõ ràng.
2. Không ghi đè file đã nhận; lưu file theo phiên bản/batch bất biến.
3. Giữ SourceFile, source timestamp và thời điểm nhận.
4. Tạo các nhánh Reference từ một staging query thống nhất.
5. Đối chiếu row count và distinct SourceRowKey.
6. Chỉ đánh dấu batch hoàn tất sau khi reconciliation PASS.
7. Nếu nguồn thay đổi, chạy lại toàn bộ batch theo cùng snapshot.

Với Folder, kiểm tra file count và danh sách file thực nhận. Refresh thành công không chứng minh đã nhận đủ file kỳ vọng. Dùng manifest hoặc danh sách kỳ vọng để phát hiện thiếu file.

## 17. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Query dừng khi gặp một giá trị ngày lỗi | Chuyển kiểu trực tiếp mà không dùng try. | Dùng try, giữ Error record và tạo cờ lỗi. |
| Dòng trống được coi là hợp lệ | Chỉ kiểm tra HasError, không kiểm tra null/blank. | Validation riêng cho trường bắt buộc. |
| Error query không có dòng | Đang lọc cell error sau khi lỗi đã được chuyển thành record/flag hoặc null. | Lọc RowStatus = ERROR hoặc cờ lỗi tương ứng. |
| Số dòng nhận được thấp bất thường | Đếm sau filter/remove errors hoặc parser bỏ dòng trống. | Đặt điểm đếm trước row-level filter; xác định quy ước dòng. |
| Received không bằng Valid + Error | Có dòng chưa phân loại, phân loại trùng hoặc hai nhánh dùng snapshot khác nhau. | Kiểm tra SourceRowKey, giao nhau và anti join. |
| Tổng tiền giảm sau khi tách lỗi | Amount lỗi/thiếu không có giá trị tin cậy hoặc dòng lỗi bị bỏ. | Báo số tiền parse được và số tiền chưa xác định riêng. |
| Một dòng xuất hiện nhiều lần trong error report | Một dòng có nhiều ErrorReasons và list đã được Expand. | Phân biệt distinct error rows với error occurrences. |
| Một file không xuất hiện trong bảng lỗi | File không đọc được trước khi tạo row table. | Dùng file manifest và file-level status. |
| Duplicate transaction bị xóa | Remove Duplicates/Distinct chạy trước khi kiểm tra. | Kiểm tra khóa trước, ghi nhận duplicate và áp dụng quy tắc được duyệt. |
| Refresh các nhánh cho số khác nhau | Nguồn thay đổi trong lúc query được đánh giá hoặc các nhánh có logic khác nhau. | Dùng snapshot bất biến, cùng staging và cùng BatchID. |
| Người dùng sửa bảng audit nhưng thay đổi biến mất | Bảng là output của query và bị ghi lại khi Refresh. | Lưu resolution ở bảng riêng, nối theo khóa. |
| Báo cáo PASS dù thiếu file | Chỉ kiểm tra số dòng đã đọc, không kiểm tra file kỳ vọng. | So sánh manifest expected với danh sách received. |

## 18. Bài tập độc lập: tách lỗi và đối chiếu dòng nhận được

Một nhóm BI nhận một file bán hàng với các bản ghi sau. Mỗi dòng là một giao dịch. Ngày dùng định dạng dd/MM/yyyy; Amount là VND; trạng thái hợp lệ gồm PAID và CANCELLED. TransactionID bắt buộc, ngày bắt buộc, Amount bắt buộc và phải chuyển được thành số.

| SourceRow | TransactionID | OrderDateRaw | AmountRaw | StatusRaw |
|---:|---|---|---:|---|
| 1 | X001 | 01/11/2026 | 120000 | PAID |
| 2 | X002 | 02/11/2026 | 80000 | PAID |
| 3 | X003 | 31/11/2026 | 50000 | PAID |
| 4 | X004 | 04/11/2026 | abc | PAID |
| 5 | X005 | 05/11/2026 | 40000 | CANCELLED |
| 6 | X006 | 06/11/2026 | 70000 | PENDING |
| 7 | X007 | 07/11/2026 | 30000 | PAID |
| 8 | X008 | 08/11/2026 |  | PAID |

### 18.1. Yêu cầu

1. Đếm tổng số dòng nhận được trước khi lọc.
2. Xác định dòng nào VALID và dòng nào ERROR.
3. Gán mã lý do lỗi cho từng dòng ERROR.
4. Tính ReceivedRows, ValidRows, ErrorRows và ClassifiedRows.
5. Kiểm tra phép đối soát số dòng.
6. Tính tổng Amount của các dòng hợp lệ đã parse được, không tự thay Amount lỗi bằng 0.
7. Giải thích vì sao X005 là VALID dù trạng thái là CANCELLED.
8. Giải thích vì sao PENDING là lỗi validation trong bài tập này.
9. Nêu cách giữ SourceRow để truy vết sau khi tách thành hai query.

### 18.2. Đáp án tự đối chiếu

**Phân loại:**

| SourceRow | TransactionID | Kết quả | Lý do |
|---:|---|---|---|
| 1 | X001 | VALID | Dữ liệu bắt buộc hợp lệ. |
| 2 | X002 | VALID | Dữ liệu bắt buộc hợp lệ. |
| 3 | X003 | ERROR | INVALID_ORDER_DATE vì 31/11/2026 không tồn tại. |
| 4 | X004 | ERROR | INVALID_AMOUNT vì abc không chuyển được thành số. |
| 5 | X005 | VALID | CANCELLED là trạng thái hợp lệ. |
| 6 | X006 | ERROR | UNKNOWN_STATUS vì PENDING không nằm trong danh sách cho phép. |
| 7 | X007 | VALID | Dữ liệu bắt buộc hợp lệ. |
| 8 | X008 | ERROR | MISSING_AMOUNT. |

**Đối soát số dòng:**

~~~text
ReceivedRows = 8
ValidRows = 4
ErrorRows = 4
ClassifiedRows = 4 + 4 = 8

ReceivedRows = ValidRows + ErrorRows
8 = 4 + 4
CheckStatus = PASS
~~~

**Tổng Amount ở các dòng VALID:**

~~~text
X001 = 120.000 VND
X002 = 80.000 VND
X005 = 40.000 VND
X007 = 30.000 VND

Valid parsed amount = 120.000 + 80.000 + 40.000 + 30.000
                    = 270.000 VND
~~~

Không cộng Amount của X003, X004, X006 hoặc X008 vào tổng dòng hợp lệ. X003 có ngày không hợp lệ; X004 Amount không parse được; X006 trạng thái không được chấp nhận; X008 Amount bị thiếu. Nếu cần đối soát tiền toàn nguồn, phải báo riêng phần Amount đã parse được ở dòng lỗi và phần không thể xác định; không dùng 0 thay cho dữ liệu thiếu.

## 19. Checklist triển khai và kiểm soát

- [ ] Định nghĩa rõ “dòng nhận được” và điểm đếm trước khi lọc.
- [ ] Xác định header, dòng tiêu đề lặp, dòng trắng và subtotal theo hợp đồng nguồn.
- [ ] Giữ SourceFile, SourceRowNumber và SourceRowKey.
- [ ] Giữ nguyên các cột raw để truy vết.
- [ ] Dùng try để bắt lỗi chuyển kiểu và giữ Error record khi cần.
- [ ] Phân biệt lỗi parse với null/blank và ngoại lệ nghiệp vụ.
- [ ] Tạo ErrorReasons và RowStatus có quy tắc rõ ràng.
- [ ] Dòng hợp lệ và dòng lỗi được tạo từ cùng staging query.
- [ ] Bảng lỗi giữ raw value, mã lỗi và thông báo lỗi.
- [ ] Một dòng có nhiều lỗi không bị đếm thành nhiều error rows.
- [ ] ReceivedRows = ValidRows + ErrorRows.
- [ ] SourceRowKey trong staging là duy nhất.
- [ ] Hai nhánh valid/error không giao nhau và không bỏ sót row key.
- [ ] Có đối soát theo file và manifest file kỳ vọng khi dùng Folder.
- [ ] Lỗi cấp file/schema được theo dõi riêng với lỗi cấp dòng.
- [ ] Duplicate transaction được kiểm tra trước khi loại trùng.
- [ ] Đối soát số dòng và đối soát số tiền là hai kiểm soát riêng.
- [ ] Không thay lỗi/blank/null thành 0 nếu chưa có quy tắc nghiệp vụ.
- [ ] Bảng audit không bị dùng làm nơi nhập ghi chú thủ công.
- [ ] Thông tin xử lý ngoại lệ được lưu ở bảng riêng và nối bằng khóa.
- [ ] Refresh dùng cùng BatchID/snapshot cho các nhánh.
- [ ] Trạng thái PASS/FAIL và ngưỡng ngoại lệ được chủ sở hữu phê duyệt.
- [ ] Dashboard không công bố khi file bắt buộc thiếu hoặc đối soát thất bại.

## 20. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Microsoft hiện hành khi triển khai:

1. [Errors in Power Query](https://learn.microsoft.com/power-query/dealing-with-errors) — cách phát hiện, xử lý và quản lý lỗi trong Power Query.
2. [M language error handling](https://learn.microsoft.com/powerquery-m/m-spec-error-handling) — biểu thức lỗi, try và cách xử lý lỗi trong M.
3. [Try expression](https://learn.microsoft.com/powerquery-m/m-spec-error-handling) — cấu trúc try và record kết quả.
4. [Table.SelectRowsWithErrors](https://learn.microsoft.com/powerquery-m/table-selectrowswitherrors) — chọn các dòng có cell error.
5. [Table.AddIndexColumn](https://learn.microsoft.com/powerquery-m/table-addindexcolumn) — tạo số thứ tự dòng để truy vết.
6. [Table.Group](https://learn.microsoft.com/powerquery-m/table-group) — nhóm dữ liệu để kiểm tra số dòng và khóa trùng.

**Ghi nhớ:** Đừng để một dòng lỗi biến mất khỏi báo cáo mà không có dấu vết. Hãy giữ dữ liệu gốc, gắn định danh, phân loại VALID/ERROR, đưa ngoại lệ vào bảng riêng và kiểm tra **ReceivedRows = ValidRows + ErrorRows**. Khi đối soát theo file, khóa và giá trị tiền cũng đạt, nhóm BI mới có cơ sở giải thích dữ liệu nào được đưa vào báo cáo và phần nào vẫn cần xử lý.
