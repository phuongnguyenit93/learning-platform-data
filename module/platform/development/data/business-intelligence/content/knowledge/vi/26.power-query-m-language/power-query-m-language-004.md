# Viết điều kiện xử lý null và phân biệt null với chuỗi rỗng

## Mục tiêu bài học

Trong Power Query, một ô không có nội dung có thể được biểu diễn bằng **null**, chuỗi rỗng **""**, một chuỗi chỉ có khoảng trắng hoặc một giá trị lỗi. Những trạng thái này trông giống nhau trong bảng xem trước nhưng mang ý nghĩa khác nhau và cần được xử lý theo quy tắc riêng.

Nếu gộp tất cả thành null hoặc 0, báo cáo có thể mất thông tin về dữ liệu thiếu, dữ liệu nhập sai và giá trị hợp lệ. Nếu dùng điều kiện sai, phép lọc có thể loại nhầm giao dịch, phép tính có thể tạo KPI không chính xác hoặc phép nối có thể tạo các nhóm khóa không mong muốn.

Bài học này hướng dẫn cách **viết điều kiện xử lý null và phân biệt null với chuỗi rỗng** bằng ngôn ngữ M trong Power Query.

Sau bài học, bạn có thể:

- Phân biệt null, chuỗi rỗng, chuỗi chỉ có khoảng trắng và Error.
- Viết điều kiện if ... then ... else để kiểm tra giá trị thiếu và giá trị rỗng.
- Dùng Text.Trim, Table.TransformColumns, Table.ReplaceValue để chuẩn hóa văn bản.
- Giữ riêng trạng thái NULL, EMPTY, WHITESPACE, VALID và INVALID.
- Dùng try để xử lý lỗi chuyển kiểu mà không biến lỗi thành giá trị thiếu.
- Phân biệt trường có tồn tại nhưng giá trị null với trường không tồn tại trong Record.
- Hiểu tác động của null đến lọc, nhóm, nối bảng, tổng hợp và điền giá trị.
- Xây quy tắc bắt buộc/không bắt buộc theo ý nghĩa nghiệp vụ.
- Đối soát số dòng hợp lệ, số dòng thiếu, số dòng lỗi và KPI sau biến đổi.

Bài thuộc chương **Ngôn ngữ M trong Power Query** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Dữ liệu minh họa:** Bảng khách hàng và đơn hàng trong bài là dữ liệu giả định. Giá trị amount_raw dùng quy ước số en-US để minh họa chuyển kiểu; amount_vnd là giá trị VND. Mọi quy tắc coi null là được phép hay là lỗi phải dựa trên định nghĩa trường và quy trình nghiệp vụ.

## 1. Bốn trạng thái không nên đánh đồng

Trong M, null là giá trị biểu diễn sự vắng mặt của dữ liệu. Chuỗi rỗng "" là một giá trị văn bản có độ dài bằng 0. Chuỗi "   " là văn bản có ký tự khoảng trắng. Error là trạng thái lỗi khi đánh giá một biểu thức hoặc đọc/chuyển đổi giá trị.

| Trạng thái | Ví dụ | Ý nghĩa |
|---|---|---|
| Null | null | Không có giá trị |
| Chuỗi rỗng | "" | Có giá trị text, nhưng không có ký tự |
| Chỉ có khoảng trắng | "   " | Có ký tự, nhưng không có nội dung sau khi trim |
| Error | DataFormat.Error | Không thể thực hiện phép tính/chuyển đổi theo quy tắc hiện tại |

Ví dụ:

- email = null: nguồn không cung cấp email.
- email = "": trường email được truyền dưới dạng text rỗng.
- email = "   ": người dùng có thể đã nhập khoảng trắng thay cho email.
- email báo Error: giá trị không đọc hoặc chuyển đổi được theo bước hiện tại.

Các trạng thái này có thể có cùng cách hiển thị trống trong một số giao diện. Hãy kiểm tra ở query staging và giữ giá trị nguồn trước khi chuẩn hóa.

### 1.1. Null khác với số 0

null không có nghĩa là 0.

- amount = 0: đã biết giá trị bằng 0.
- amount = null: chưa có giá trị hoặc không xác định được giá trị.
- amount lỗi parse: có dữ liệu đầu vào nhưng không hiểu được.

Ví dụ, đơn hàng có amount bằng 0 có thể là đơn miễn phí hoặc điều chỉnh hợp lệ. Đơn hàng không có amount có thể chưa được cập nhật. Nếu thay cả hai bằng 0, tổng tiền có thể không đổi nhưng chất lượng dữ liệu và số lượng giao dịch bị thiếu sẽ bị che khuất.

### 1.2. Null khác với chuỗi "null"

null là giá trị đặc biệt của M. Chuỗi "null" là bốn ký tự văn bản. Tương tự, chuỗi "N/A", "NA", "-" hoặc "unknown" không tự động trở thành null. Chỉ chuyển các mã này thành null khi hợp đồng dữ liệu quy định rõ ý nghĩa của chúng.

### 1.3. Hành vi nhập dữ liệu có thể khác nhau

Excel, CSV, JSON, cơ sở dữ liệu và các connector có thể biểu diễn ô trống theo cách khác nhau. Một trường công thức trả "" cũng có thể được connector xử lý khác với ô chưa nhập. Không giả định mọi ô nhìn trống đều là cùng một giá trị M; hãy kiểm tra dữ liệu ở bước nguồn và ghi nhận connector đang dùng.

## 2. Bộ dữ liệu thực hành

Tạo một query nguồn có tên Source. Bảng có các trường:

| Trường | Kiểu dự kiến | Ý nghĩa |
|---|---|---|
| customer_id | Text | Mã khách hàng |
| email_raw | Nullable Text | Email nguyên gốc |
| amount_raw | Nullable Text | Giá trị đơn ở dạng văn bản |
| region_raw | Nullable Text | Miền từ nguồn |
| discount_raw | Nullable Text | Giá trị giảm giá dạng văn bản |

Dùng M để tạo dữ liệu minh họa:

~~~powerquery
let
    Source = #table(
        type table [
            customer_id = text,
            email_raw = nullable text,
            amount_raw = nullable text,
            region_raw = nullable text,
            discount_raw = nullable text
        ],
        {
            {"C001", "an@example.com", "1200000", "Bắc", "0"},
            {"C002", null, "850000", "Nam", null},
            {"C003", "", "0", "Bắc", ""},
            {"C004", "   ", "abc", "", "15000"},
            {"C005", "lan@example.com", null, "Nam", "5000"},
            {"C006", "binh@example.com", "450000", null, "0"},
            {"C007", "  hoa@example.com  ", "250000", "Bắc", null},
            {"C008", "huy@example.com", "125000", "Nam", "n/a"}
        }
    )
in
    Source
~~~

Trong bảng này:

- C002 có email null.
- C003 có email rỗng "".
- C004 có email chỉ gồm khoảng trắng.
- C007 có email có khoảng trắng ở đầu/cuối.
- C004 có amount không chuyển được thành số.
- C005 có amount null.
- C003 có amount "0"; đây là số 0 hợp lệ sau khi parse.
- C008 có discount "n/a"; đây là mã văn bản cần quy tắc nghiệp vụ, không phải số.

### 2.1. Bộ số đối soát cho amount

Nếu parse amount theo en-US và chỉ giữ số hợp lệ:

| Trạng thái amount | Số dòng | Giá trị |
|---|---:|---:|
| Hợp lệ | 6 | Tổng 2.875.000 VND |
| Null | 1 | C005 |
| Lỗi parse | 1 | C004 |
| Chuỗi rỗng | 0 | Không có |
| **Tổng số dòng** | **8** | |

Sáu giá trị hợp lệ là 1.200.000, 850.000, 0, 450.000, 250.000 và 125.000 VND. Số 0 vẫn là một giá trị hợp lệ và được tính vào số dòng có amount hợp lệ.

### 2.2. Bộ số đối soát cho email

| Trạng thái email thô | Số dòng |
|---|---:|
| Null | 1 |
| Chuỗi rỗng | 1 |
| Chỉ có khoảng trắng | 1 |
| Có nội dung | 5 |
| **Tổng** | **8** |

Sau khi trim và chuẩn hóa email rỗng thành null, có 3 dòng thiếu email theo cách hiểu “không có nội dung”.

## 3. Kiểm tra null trong M

### 3.1. Dùng phép so sánh với null

Trong M, có thể kiểm tra giá trị null bằng:

~~~powerquery
if [email_raw] = null then
    "MISSING"
else
    "HAS_VALUE"
~~~

Điều kiện này kiểm tra null. Nó không coi "" hoặc "   " là null.

### 3.2. Kiểm tra chuỗi rỗng

Với cột text:

~~~powerquery
if [email_raw] = "" then
    "EMPTY"
else
    "NOT_EMPTY"
~~~

Nếu email_raw có thể là null, hãy kiểm tra null trước để biểu thức dễ đọc và tránh gọi thao tác text trên giá trị không phải text:

~~~powerquery
if [email_raw] = null then
    "NULL"
else if [email_raw] = "" then
    "EMPTY"
else
    "VALUE"
~~~

### 3.3. Phân biệt rỗng chính xác và chỉ có khoảng trắng

Dùng Text.Trim để loại khoảng trắng ở hai đầu trước khi đánh giá nội dung:

~~~powerquery
if [email_raw] = null then
    "NULL"
else if [email_raw] = "" then
    "EMPTY"
else if Text.Trim([email_raw]) = "" then
    "WHITESPACE"
else
    "VALUE"
~~~

Kết quả:

| customer_id | email_raw | email_state |
|---|---|---|
| C001 | an@example.com | VALUE |
| C002 | null | NULL |
| C003 | "" | EMPTY |
| C004 | "   " | WHITESPACE |
| C005 | lan@example.com | VALUE |
| C006 | binh@example.com | VALUE |
| C007 | "  hoa@example.com  " | VALUE |
| C008 | huy@example.com | VALUE |

Text.Trim loại ký tự khoảng trắng ở đầu và cuối. Nó không tự xóa khoảng trắng bên trong chuỗi và không thay thế một quy tắc chuẩn hóa Unicode đầy đủ. Nếu nguồn có non-breaking space hoặc ký tự điều khiển, cần xác định và làm sạch theo đặc điểm dữ liệu.

## 4. Tạo cột phân loại null, empty và whitespace

Có thể thêm cột trạng thái để giữ bằng chứng trước khi chuẩn hóa:

~~~powerquery
let
    AddedEmailState = Table.AddColumn(
        Source,
        "email_state",
        each
            let
                raw = [email_raw]
            in
                if raw = null then "NULL"
                else if raw = "" then "EMPTY"
                else if Text.Trim(raw) = "" then "WHITESPACE"
                else "VALUE",
        type text
    )
in
    AddedEmailState
~~~

Trong query thật, Source là bước nguồn trước đó, ví dụ Excel.CurrentWorkbook(){[Name="Customers"]}[Content]. Không đặt tên bước nguồn tự tham chiếu chính nó.

### 4.1. Dùng trạng thái để đo chất lượng

Sau khi thêm email_state, có thể nhóm đếm:

~~~powerquery
Table.Group(
    AddedEmailState,
    {"email_state"},
    {
        {"row_count", each Table.RowCount(_), Int64.Type}
    }
)
~~~

Với bộ dữ liệu mẫu, kết quả phải có:

- NULL: 1.
- EMPTY: 1.
- WHITESPACE: 1.
- VALUE: 5.

Đây là cách nhìn chất lượng dữ liệu rõ hơn việc chỉ đếm số ô không trống.

### 4.2. Không vội chuyển mọi trạng thái thành null

Nếu chỉ tạo email_state rồi lập tức thay cả NULL, EMPTY và WHITESPACE thành null, nhóm BI sẽ mất thông tin về cách nguồn gửi dữ liệu. Giữ trạng thái hoặc giữ cột raw cho đến khi quy tắc xử lý đã được xác nhận.

## 5. Chuẩn hóa text nhưng vẫn giữ null

### 5.1. Trim văn bản có điều kiện

Dùng Table.TransformColumns để trim một cột mà không gọi Text.Trim trên null:

~~~powerquery
let
    Trimmed = Table.TransformColumns(
        Source,
        {
            {
                "email_raw",
                each if _ = null then null else Text.Trim(_),
                type nullable text
            }
        }
    )
in
    Trimmed
~~~

Sau bước này:

- null vẫn là null.
- "" vẫn là "".
- "   " trở thành "".
- "  hoa@example.com  " trở thành "hoa@example.com".

### 5.2. Chuyển chuỗi rỗng thành null sau khi trim

Nếu định nghĩa nghiệp vụ coi text rỗng và chỉ có khoảng trắng đều là “không có nội dung”, có thể chuẩn hóa:

~~~powerquery
let
    Trimmed = Table.TransformColumns(
        Source,
        {
            {
                "email_raw",
                each if _ = null then null else Text.Trim(_),
                type nullable text
            }
        }
    ),
    EmptyToNull = Table.TransformColumns(
        Trimmed,
        {
            {
                "email_raw",
                each if _ = "" then null else _,
                type nullable text
            }
        }
    )
in
    EmptyToNull
~~~

Cách này tạo cùng một trạng thái null cho C002, C003 và C004. Chỉ áp dụng sau khi đã ghi nhận trạng thái nguồn nếu cần kiểm toán.

### 5.3. Chuẩn hóa chữ hoa/thường

Với email, mã phân nhóm hoặc tên cần chuẩn hóa, có thể kết hợp trim và chữ thường:

~~~powerquery
let
    Normalized = Table.TransformColumns(
        Source,
        {
            {
                "email_raw",
                each
                    if _ = null then null
                    else
                        let
                            cleaned = Text.Trim(_)
                        in
                            if cleaned = "" then null
                            else Text.Lower(cleaned),
                type nullable text
            }
        }
    )
in
    Normalized
~~~

Chỉ chuẩn hóa chữ hoa/thường nếu quy tắc khóa cho phép. Không tự động thay đổi mã định danh phân biệt hoa/thường hoặc giá trị có quy tắc so khớp riêng.

### 5.4. Phân biệt trim và clean

- Text.Trim loại khoảng trắng ở đầu và cuối.
- Text.Clean loại các ký tự điều khiển không in được trong văn bản.
- Hai hàm có mục đích khác nhau và không thay thế nhau.

Ví dụ:

~~~powerquery
Text.Trim(Text.Clean([email_raw]))
~~~

Chỉ dùng biểu thức này sau khi kiểm tra null và xác định kiểu text. Không xóa ký tự khỏi dữ liệu thô mà không lưu cột gốc hoặc quy tắc biến đổi.

## 6. Chuyển chuỗi rỗng thành null có kiểm soát

Có thể dùng Table.ReplaceValue để thay chuỗi rỗng chính xác:

~~~powerquery
Table.ReplaceValue(
    Source,
    "",
    null,
    Replacer.ReplaceValue,
    {"email_raw", "region_raw"}
)
~~~

Lệnh trên thay "", nhưng không thay "   " vì chuỗi có khoảng trắng không bằng chuỗi rỗng. Muốn xử lý khoảng trắng, trim trước rồi mới replace.

### 6.1. Replace null thành nhãn hiển thị

Nếu báo cáo cần hiển thị nhãn "Chưa cung cấp", có thể tạo cột trình bày:

~~~powerquery
Table.AddColumn(
    Source,
    "email_display",
    each if [email_raw] = null then "Chưa cung cấp" else [email_raw],
    type text
)
~~~

Không ghi nhãn này đè lên cột dữ liệu gốc. "Chưa cung cấp" là văn bản trình bày, không phải null và không phải email hợp lệ.

### 6.2. Vì sao không nên dùng Replace Values để xử lý mọi trường hợp?

Một bước Replace Values chỉ thay đúng giá trị đã chọn. Nó không tự hiểu khoảng trắng, lỗi parse, ký hiệu "N/A" hay quy tắc nghiệp vụ. Hãy phân loại trước, sau đó áp dụng từng quy tắc cụ thể.

## 7. Xử lý null khi chuyển kiểu số

### 7.1. Null, empty và invalid cần ba nhánh riêng

Với amount_raw:

- null: không có giá trị đầu vào.
- "" hoặc "   ": chuỗi không có nội dung.
- "abc": có văn bản nhưng không thể chuyển thành số.
- "0": số 0 hợp lệ.
- "1200000": số hợp lệ.

Không nên dùng một biểu thức đơn giản try Number.FromText(...) otherwise 0, vì cả giá trị thiếu và dữ liệu sai định dạng sẽ bị biến thành 0.

### 7.2. Parse và giữ trạng thái

Mẫu sau dùng culture en-US cho chuỗi số và tạo record thống nhất:

~~~powerquery
let
    AddedParse = Table.AddColumn(
        Source,
        "amount_parse",
        each
            let
                raw = [amount_raw],
                txt = if raw = null then null else Text.Trim(raw)
            in
                if raw = null then
                    [state = "NULL", value = null, error = null]
                else if txt = "" then
                    [state = "EMPTY", value = null, error = null]
                else
                    let
                        parsed = try Number.FromText(txt, "en-US")
                    in
                        if parsed[HasError] then
                            [
                                state = "INVALID",
                                value = null,
                                error = parsed[Error]
                            ]
                        else
                            [
                                state = "VALID",
                                value = parsed[Value],
                                error = null
                            ],
        type record
    ),
    Expanded = Table.ExpandRecordColumn(
        AddedParse,
        "amount_parse",
        {"state", "value", "error"},
        {"amount_state", "amount_vnd", "amount_error"}
    )
in
    Expanded
~~~

Trong bộ mẫu:

| customer_id | amount_raw | amount_state | amount_vnd |
|---|---|---|---:|
| C001 | 1200000 | VALID | 1.200.000 |
| C002 | 850000 | VALID | 850.000 |
| C003 | 0 | VALID | 0 |
| C004 | abc | INVALID | null |
| C005 | null | NULL | null |
| C006 | 450000 | VALID | 450.000 |
| C007 | 250000 | VALID | 250.000 |
| C008 | 125000 | VALID | 125.000 |

amount_error giữ chi tiết lỗi chuyển đổi của C004. Với NULL và EMPTY, trường error là null vì không có lỗi parse; đây là hai trạng thái thiếu/không có nội dung đã được phân loại riêng.

### 7.3. Tách các query hợp lệ, thiếu và lỗi

Sau khi mở rộng record, tạo các query tham chiếu hoặc bước lọc:

~~~powerquery
ValidRows = Table.SelectRows(
    Expanded,
    each [amount_state] = "VALID"
)
~~~

~~~powerquery
MissingRows = Table.SelectRows(
    Expanded,
    each [amount_state] = "NULL" or [amount_state] = "EMPTY"
)
~~~

~~~powerquery
InvalidRows = Table.SelectRows(
    Expanded,
    each [amount_state] = "INVALID"
)
~~~

Nếu muốn xem riêng một nhóm trong query hiện tại, biểu thức cuối có thể là in InvalidRows. Trong quy trình thật, nên giữ Expanded làm staging và tạo query tham chiếu cho từng nhóm để không phải sao chép logic parse.

### 7.4. Vì sao try ... otherwise null có thể làm mất thông tin?

Ví dụ:

~~~powerquery
try Number.FromText([amount_raw], "en-US") otherwise null
~~~

Công thức ngắn này trả null khi chuyển đổi lỗi. Nhưng sau bước đó, không thể biết giá trị null đến từ nguồn vốn đã thiếu hay do "abc" không parse được. Chỉ dùng cách này nếu nghiệp vụ chủ động coi mọi lỗi chuyển đổi là thiếu và có một kiểm soát khác ghi nhận lỗi.

## 8. Lọc dòng null, empty và whitespace

### 8.1. Lọc khóa bắt buộc

Nếu customer_id bắt buộc, loại dòng null hoặc chỉ có khoảng trắng:

~~~powerquery
ValidCustomerIds = Table.SelectRows(
    Source,
    each
        if [customer_id] = null then false
        else Text.Trim([customer_id]) <> ""
)
~~~

Nếu cột có thể không phải text, hãy chuẩn hóa kiểu trước hoặc dùng một bước kiểm tra kiểu riêng. Không gọi Text.Trim trên một số, record hoặc list.

### 8.2. Giữ lại dòng thiếu để kiểm tra

Thay vì chỉ lọc bỏ, có thể phân loại:

~~~powerquery
AddedIdState = Table.AddColumn(
    Source,
    "customer_id_state",
    each
        if [customer_id] = null then "NULL"
        else if Text.Trim([customer_id]) = "" then "EMPTY_OR_WHITESPACE"
        else "VALID",
    type text
)
~~~

Sau đó tạo ValidRows và RejectedRows từ cột trạng thái. Giữ customer_id, giá trị nguồn và thông tin file để owner có thể xử lý.

### 8.3. Không coi dòng thiếu khóa là dòng không tồn tại

Một dòng có customer_id null vẫn là một dòng trong nguồn. Khi đếm chất lượng, phân biệt:

- Tổng số dòng.
- Số dòng có khóa hợp lệ.
- Số dòng thiếu khóa.
- Số dòng trùng khóa.

Nếu chỉ đếm distinct customer_id hoặc lọc null trước khi ghi nhận số dòng, bạn có thể không biết đã mất bao nhiêu bản ghi.

## 9. Null và trường không tồn tại trong Record

Trong dữ liệu JSON hoặc cấu trúc Record, cần phân biệt:

1. Trường có tồn tại và giá trị là null.
2. Trường không có trong Record.
3. Trường có giá trị rỗng.
4. Trường có giá trị nhưng sai kiểu.

Truy cập trực tiếp một trường không tồn tại có thể gây lỗi. Dùng Record.HasFields hoặc Record.FieldOrDefault khi schema có thể thay đổi.

### 9.1. Kiểm tra trường tồn tại

~~~powerquery
if Record.HasFields(row, "discount_raw") then
    Record.Field(row, "discount_raw")
else
    null
~~~

Đoạn trên trả null nếu trường không tồn tại, nhưng nó gộp trường vắng mặt với trường có giá trị null. Nếu cần phân biệt, tạo trạng thái riêng:

~~~powerquery
if not Record.HasFields(row, "discount_raw") then
    "FIELD_MISSING"
else if Record.Field(row, "discount_raw") = null then
    "NULL_VALUE"
else if Record.Field(row, "discount_raw") = "" then
    "EMPTY"
else
    "VALUE"
~~~

### 9.2. Dùng Record.FieldOrDefault

~~~powerquery
Record.FieldOrDefault(row, "discount_raw", null)
~~~

Hàm này cung cấp giá trị mặc định khi trường không có. Nếu cần audit schema, hãy kiểm tra Record.HasFields trước khi lấy giá trị để biết trường nào đã bị thiếu khỏi nguồn.

### 9.3. Vì sao schema drift cần được phát hiện?

Giả sử hệ thống nguồn bỏ cột discount_raw trong một lần export. Nếu query tự thay trường không tồn tại bằng null, báo cáo có thể tiếp tục refresh nhưng mất một trường nghiệp vụ. Chỉ dùng mặc định null khi đó là quyết định có chủ đích; đồng thời ghi nhận schema version hoặc cảnh báo thiếu cột.

## 10. Null trong tổng hợp, nhóm và nối bảng

### 10.1. Tổng hợp số

Sau khi parse, chỉ cộng các giá trị số hợp lệ:

~~~powerquery
List.Sum(ValidRows[amount_vnd])
~~~

Với bộ mẫu, tổng là **2.875.000 VND**.

Không gộp amount null hoặc invalid thành 0 chỉ để làm phép tổng chạy. Bên cạnh tổng tiền, nên hiển thị số lượng:

- 6 amount hợp lệ.
- 1 amount null.
- 1 amount invalid.
- 8 dòng nguồn.

Một tổng hợp có thể đúng về số học nhưng chưa đủ để kết luận dữ liệu đầy đủ.

### 10.2. Đếm null và chuỗi rỗng trong List

Ví dụ:

~~~powerquery
List.Count({null, "", " "})
~~~

Kết quả: **3** phần tử.

~~~powerquery
List.NonNullCount({null, "", " "})
~~~

Kết quả: **2** phần tử không null. Chuỗi rỗng và chuỗi khoảng trắng vẫn là giá trị.

~~~powerquery
List.RemoveNulls({null, "", " "})
~~~

Kết quả là danh sách gồm "" và " ". List.RemoveNulls chỉ loại null; nó không tự loại chuỗi rỗng hoặc khoảng trắng.

### 10.3. Nhóm null và empty

Table.Group có thể tạo các nhóm riêng cho null và chuỗi rỗng. Nếu chúng cần được coi như cùng một nhóm nghiệp vụ, chuẩn hóa trước khi Group:

~~~powerquery
NormalizedRegion = Table.TransformColumns(
    Source,
    {
        {
            "region_raw",
            each
                if _ = null then null
                else
                    let cleaned = Text.Trim(_)
                    in if cleaned = "" then null else cleaned,
            type nullable text
        }
    }
)
~~~

Chỉ gộp như vậy khi cả null và empty đều có cùng ý nghĩa nghiệp vụ. Nếu null có nghĩa “chưa nhận được dữ liệu” còn empty có nghĩa “nguồn đã gửi trường rỗng”, hãy giữ hai trạng thái riêng trong bảng kiểm soát.

### 10.4. Khóa null khi Merge

Trước khi Merge hai bảng theo customer_id hoặc order_id:

- Kiểm tra null.
- Kiểm tra chuỗi rỗng và khoảng trắng.
- Chuẩn hóa kiểu và quy tắc trim ở cả hai phía.
- Kiểm tra uniqueness/cardinality.
- Cách ly khóa không hợp lệ.

Không dùng khóa null hoặc empty như một mã thực thể hợp lệ. Nếu nhiều dòng có khóa thiếu, việc ghép theo khóa đó có thể tạo kết quả không mong muốn hoặc khiến người kiểm tra khó truy vết. Hãy loại chúng khỏi nhánh Merge hợp lệ và giữ trong nhánh ngoại lệ.

## 11. Fill Down và ý nghĩa của ô trống

Trong một số báo cáo dạng ma trận, nguồn chỉ ghi tên miền ở dòng đầu của nhóm rồi để các dòng dưới trống. Khi đó, ô trống có thể có nghĩa “lặp lại giá trị phía trên”.

Ví dụ:

| Dòng | region_raw | amount |
|---:|---|---:|
| 1 | Bắc | 100 |
| 2 | "" | 200 |
| 3 | "" | 300 |
| 4 | Nam | 400 |

Nếu hợp đồng nguồn xác nhận ô trống có nghĩa là tiếp tục miền phía trên, có thể trim, đổi empty thành null rồi Fill Down:

~~~powerquery
let
    Trimmed = Table.TransformColumns(
        Source,
        {
            {
                "region_raw",
                each if _ = null then null else Text.Trim(_),
                type nullable text
            }
        }
    ),
    EmptyToNull = Table.ReplaceValue(
        Trimmed,
        "",
        null,
        Replacer.ReplaceValue,
        {"region_raw"}
    ),
    Filled = Table.FillDown(
        EmptyToNull,
        {"region_raw"}
    )
in
    Filled
~~~

Kết quả: hai dòng rỗng nhận miền Bắc; dòng Nam giữ nguyên.

**Không dùng Fill Down cho dữ liệu giao dịch thông thường nếu ô trống có nghĩa là chưa biết miền.** Trong bảng fact, việc điền miền từ giao dịch trước có thể gán sai cửa hàng hoặc khu vực cho một đơn hàng.

## 12. Viết quy tắc null theo định nghĩa nghiệp vụ

Không có một quy tắc null đúng cho tất cả cột. Cần phân loại trường:

| Nhóm trường | Ví dụ | Quy tắc thường gặp |
|---|---|---|
| Khóa bắt buộc | order_id, customer_id | Null/empty là lỗi, cách ly |
| Thuộc tính tùy chọn | email phụ, ghi chú | Null có thể hợp lệ |
| Measure bắt buộc | amount_vnd | Null cần điều tra; không tự đổi thành 0 |
| Measure có thể bằng 0 | discount_vnd | 0 là giá trị hợp lệ |
| Thuộc tính phân nhóm | region, channel | Null cần nhóm Unknown/Unassigned theo quy tắc |
| Trường kỹ thuật | source_file, batch_id | Thường bắt buộc để truy vết |

### 12.1. Tách null kỹ thuật và Unknown nghiệp vụ

Có thể tạo nhãn hiển thị Unknown, Chưa phân loại hoặc Không cung cấp từ null, nhưng không nên ghi đè raw value.

Ví dụ:

~~~powerquery
Table.AddColumn(
    Source,
    "region_display",
    each if [region_raw] = null then "Chưa phân loại" else [region_raw],
    type text
)
~~~

Nhãn này phục vụ báo cáo. Nó không chứng minh rằng nguồn thực sự đã gửi giá trị "Chưa phân loại".

### 12.2. Không tự suy luận null là không áp dụng

Một discount null có thể có nghĩa:

- Chưa được tính.
- Không có chương trình giảm giá.
- Không áp dụng.
- Nguồn không gửi trường.
- Lỗi chuyển đổi.

Cần một định nghĩa trường hoặc trạng thái riêng. Nếu nghiệp vụ xác nhận null nghĩa là không giảm giá, có thể quy đổi thành 0 trong measure sau khi kiểm tra. Nếu không, giữ null và hiển thị độ đầy đủ.

### 12.3. Dùng trạng thái dữ liệu thay vì một giá trị thay thế duy nhất

Một cách thiết kế tốt là có hai cột:

- amount_vnd: giá trị số nullable.
- amount_state: VALID, NULL, EMPTY, INVALID.

Nhờ vậy, measure có thể dùng số hợp lệ còn quy trình chất lượng vẫn biết dòng nào cần xử lý.

## 13. Các lỗi thường gặp khi xử lý null

### 13.1. Chỉ kiểm tra = ""

Điều kiện này không bắt được null và chuỗi khoảng trắng. Hãy kiểm tra null trước, sau đó trim và kiểm tra chuỗi rỗng.

### 13.2. Chỉ kiểm tra = null

Điều kiện này không phát hiện chuỗi rỗng hoặc whitespace. Dùng thêm Text.Trim khi cột là text.

### 13.3. Dùng try ... otherwise 0

Dữ liệu sai định dạng bị biến thành số 0 hợp lệ. Giữ trạng thái lỗi hoặc record từ try để phân biệt.

### 13.4. Dùng List.RemoveNulls để xóa mọi ô trống

Hàm này không xóa "" hoặc " ". Trim và chuẩn hóa empty riêng nếu nghiệp vụ cho phép.

### 13.5. Replace null bằng 0 cho mọi measure

Việc này có thể làm sai KPI và che dữ liệu chưa được nạp. Chỉ thay khi định nghĩa nghiệp vụ xác nhận null tương đương 0.

### 13.6. Dùng Fill Down trên bảng giao dịch

Giá trị phía trên có thể thuộc khách hàng/đơn hàng khác. Chỉ Fill Down khi cấu trúc nguồn thực sự dùng ô trống làm dấu lặp nhóm.

### 13.7. Loại dòng null trước khi đếm chất lượng

Khi lọc bỏ dòng thiếu trước, bạn có thể không còn biết có bao nhiêu bản ghi bị loại. Hãy tạo số liệu kiểm soát trước khi lọc.

### 13.8. Gộp field missing với field null

Một cột biến mất khỏi schema là thay đổi cấu trúc nguồn; một cột tồn tại nhưng giá trị null là thiếu dữ liệu ở từng dòng. Dùng Record.HasFields để kiểm tra schema khi làm việc với Record động.

### 13.9. Coi Error giống null

Error là vấn đề xử lý hoặc dữ liệu không hợp lệ; null là trạng thái thiếu. Giữ lỗi trong nhánh riêng để tìm nguyên nhân.

## 14. Quy trình xử lý null sau mỗi lần refresh

Một quy trình có thể gồm:

1. **Giữ dữ liệu raw:** không ghi đè giá trị nguồn trước khi phân loại.
2. **Kiểm tra schema:** trường bắt buộc có tồn tại không, kiểu dữ liệu có đúng không.
3. **Phân loại trạng thái:** NULL, EMPTY, WHITESPACE, VALUE và INVALID.
4. **Chuẩn hóa có điều kiện:** trim, clean hoặc empty-to-null theo quy tắc được duyệt.
5. **Ép kiểu:** dùng culture đúng và giữ lỗi chuyển đổi.
6. **Tạo nhánh dữ liệu:** hợp lệ, thiếu, lỗi định dạng và lỗi schema.
7. **Đối soát:** tổng dòng nguồn = hợp lệ + thiếu + bị cách ly theo quy tắc phân loại.
8. **Kiểm tra KPI:** số dòng, số khóa, tổng tiền và nhóm phân tích.
9. **Xử lý ngoại lệ:** giao owner xác nhận các dòng thiếu/lỗi.
10. **Nạp mô hình:** chỉ đưa dữ liệu đạt điều kiện vào bảng fact/dimension và dashboard.
11. **Ghi nhận:** thời điểm refresh, quy tắc null, số dòng bị cách ly và người phê duyệt.

Nếu nguồn thay đổi cách biểu diễn ô trống, hãy coi đó là thay đổi hợp đồng dữ liệu. Kiểm tra lại staging và cập nhật quy tắc sau khi owner xác nhận.

## 15. Bài tập thực hành

Dùng bảng Source ở mục 2. amount_raw là văn bản số theo en-US; chỉ các giá trị parse thành số mới được tính vào tổng amount.

### Bài 1 — Phân biệt trạng thái

1. Nêu điểm khác nhau giữa null, "", "   " và Error.
2. customer_id C002, C003, C004 có trạng thái email nào?
3. Vì sao số 0 trong amount_raw của C003 không phải dữ liệu thiếu?
4. Sau trim, email của C004 trở thành gì?

### Bài 2 — Viết điều kiện M

Viết biểu thức phân loại email_raw thành:

- NULL.
- EMPTY.
- WHITESPACE.
- VALUE.

Giải thích thứ tự các nhánh.

### Bài 3 — Chuẩn hóa văn bản

1. Viết Table.TransformColumns để trim email_raw nhưng giữ null.
2. Viết bước chuyển "" thành null sau trim.
3. Vì sao cần giữ cột raw hoặc trạng thái trước khi chuẩn hóa?

### Bài 4 — Parse amount

1. Viết công thức M phân biệt NULL, EMPTY, VALID và INVALID.
2. Giá trị nào trong bộ mẫu là INVALID?
3. Giá trị nào là NULL?
4. Vì sao try Number.FromText(...) otherwise 0 không phù hợp cho kiểm soát BI?

### Bài 5 — Đếm và đối soát

1. Có bao nhiêu dòng nguồn?
2. Có bao nhiêu amount hợp lệ?
3. Có bao nhiêu amount null?
4. Có bao nhiêu amount parse lỗi?
5. Tổng amount hợp lệ là bao nhiêu?
6. Vì sao phải hiển thị số dòng thiếu/lỗi cạnh tổng tiền?

### Bài 6 — Record và schema

Một Record có trường discount_raw bằng null; một Record khác không có trường discount_raw.

1. Hai trường hợp khác nhau thế nào?
2. Dùng Record.HasFields để phân biệt.
3. Record.FieldOrDefault có thể dùng vào tình huống nào?
4. Vì sao không nên mặc định mọi trường thiếu đều là null mà không ghi nhận?

### Bài 7 — Fill Down

Một file báo cáo ghi region ở dòng đầu mỗi nhóm và để các dòng tiếp theo rỗng.

1. Khi nào Fill Down hợp lệ?
2. Cần làm gì với chuỗi khoảng trắng trước Fill Down?
3. Vì sao không áp dụng Fill Down cho mọi bảng giao dịch?

### Bài 8 — Thiết kế quy tắc nghiệp vụ

Đề xuất quy tắc null cho:

- order_id.
- email phụ.
- amount_vnd.
- discount_vnd.
- region.
- source_file.

Phân biệt trường bắt buộc, trường tùy chọn và measure có thể bằng 0.

## 16. Gợi ý tự đối chiếu

### Bài 1

- null: không có giá trị.
- "": chuỗi text rỗng.
- "   ": chuỗi chỉ có khoảng trắng.
- Error: biểu thức hoặc chuyển đổi thất bại.
- C002: NULL; C003: EMPTY; C004: WHITESPACE.
- C003 có amount "0" nên parse thành số 0 hợp lệ.
- Sau trim, email C004 là ""; nếu quy tắc coi empty là thiếu, bước tiếp theo có thể chuyển thành null.

### Bài 2

~~~powerquery
if [email_raw] = null then
    "NULL"
else if [email_raw] = "" then
    "EMPTY"
else if Text.Trim([email_raw]) = "" then
    "WHITESPACE"
else
    "VALUE"
~~~

Kiểm tra null trước, rồi empty chính xác, rồi whitespace sau trim. Cột phải là text hoặc nullable text.

### Bài 3

~~~powerquery
Trimmed = Table.TransformColumns(
    Source,
    {
        {
            "email_raw",
            each if _ = null then null else Text.Trim(_),
            type nullable text
        }
    }
)
~~~

~~~powerquery
EmptyToNull = Table.TransformColumns(
    Trimmed,
    {
        {
            "email_raw",
            each if _ = "" then null else _,
            type nullable text
        }
    }
)
~~~

Giữ raw/state để biết nguồn ban đầu gửi null, empty hay whitespace; nếu ghi đè ngay, bằng chứng có thể mất.

### Bài 4

Mẫu parse có trạng thái:

~~~powerquery
let
    raw = [amount_raw],
    txt = if raw = null then null else Text.Trim(raw)
in
    if raw = null then
        [state = "NULL", value = null, error = null]
    else if txt = "" then
        [state = "EMPTY", value = null, error = null]
    else
        let parsed = try Number.FromText(txt, "en-US")
        in
            if parsed[HasError] then
                [state = "INVALID", value = null, error = parsed[Error]]
            else
                [state = "VALID", value = parsed[Value], error = null]
~~~

C004 (abc) là INVALID; C005 là NULL. Dùng otherwise 0 biến dữ liệu sai thành một số hợp lệ và làm sai tổng.

### Bài 5

- Tổng số dòng: 8.
- Amount hợp lệ: 6.
- Amount null: 1.
- Amount parse lỗi: 1.
- Tổng amount hợp lệ: **2.875.000 VND**.

Hiển thị số dòng thiếu/lỗi giúp người xem biết tổng đang được tính từ dữ liệu đầy đủ hay chỉ từ một phần nguồn.

### Bài 6

Trường tồn tại với giá trị null khác với trường không tồn tại trong Record. Dùng:

~~~powerquery
if Record.HasFields(row, "discount_raw") then
    if Record.Field(row, "discount_raw") = null then "NULL_VALUE" else "PRESENT"
else
    "FIELD_MISSING"
~~~

Record.FieldOrDefault(row, "discount_raw", null) lấy giá trị mặc định khi trường không tồn tại. Nếu schema drift quan trọng, phải ghi nhận FIELD_MISSING riêng trước khi thay mặc định.

### Bài 7

Fill Down hợp lệ khi tài liệu nguồn xác nhận ô trống là dấu hiệu lặp lại giá trị nhóm phía trên. Trim và đổi chuỗi rỗng thành null trước khi Fill Down. Không áp dụng trên bảng giao dịch nếu null có nghĩa là chưa biết region; làm vậy có thể gán sai dữ liệu.

### Bài 8

- order_id: bắt buộc; null/empty là ngoại lệ cần cách ly.
- email phụ: tùy chọn; null có thể hợp lệ.
- amount_vnd: thường bắt buộc; null cần điều tra, 0 có thể hợp lệ.
- discount_vnd: 0 là không giảm nếu được xác nhận; null cần định nghĩa là chưa tính hay không áp dụng.
- region: tùy quy trình; null có thể chuyển sang Unknown ở lớp hiển thị nhưng phải giữ trạng thái nguồn.
- source_file: bắt buộc nếu cần truy vết nguồn; thiếu file nguồn là lỗi kiểm soát.

## Ghi nhớ để áp dụng

Trong M, **null, chuỗi rỗng, khoảng trắng và Error là những trạng thái khác nhau**. Hãy kiểm tra null trước, trim văn bản khi cần, phân loại empty/whitespace, rồi mới chuẩn hóa hoặc chuyển kiểu. Với số liệu, giữ riêng giá trị hợp lệ, giá trị thiếu và lỗi parse; không thay tất cả bằng 0.

Trước khi nạp dữ liệu vào mô hình BI, hãy xác nhận: **trường có tồn tại không? Giá trị có thực sự null hay chỉ là chuỗi rỗng? Khoảng trắng đã được xử lý theo quy tắc nào? Lỗi chuyển kiểu có được giữ lại không? Số dòng hợp lệ, thiếu và lỗi có đối soát với nguồn không? Null có ý nghĩa nghiệp vụ gì đối với từng measure và dimension?**

Khi các trạng thái được phân biệt rõ và quy tắc được ghi nhận, Power Query có thể xử lý dữ liệu thiếu một cách nhất quán, bảo toàn khả năng truy vết và giúp KPI phản ánh đúng dữ liệu đầu vào.
