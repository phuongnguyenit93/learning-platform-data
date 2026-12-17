# Ép kiểu số và ngày theo thiết lập vùng của từng tệp

## Mục tiêu bài học

Một hệ thống BI thường nhận dữ liệu từ nhiều quốc gia, phòng ban hoặc phần mềm khác nhau. Cùng một số tiền có thể được ghi là `1.250.000,50` trong tệp dùng quy ước Việt Nam và `1,250,000.50` trong tệp dùng quy ước Hoa Kỳ. Ngày `05/01/2026` có thể là ngày 5 tháng 1 theo `vi-VN`, trong khi chuỗi `01/05/2026` biểu diễn cùng ngày theo `en-US`.

Nếu Power Query ép kiểu theo thiết lập vùng không đúng, số tiền có thể thành lỗi, ngày có thể bị đảo tháng/ngày hoặc một giá trị văn bản có thể bị diễn giải thành một con số khác. Sai lệch này đi vào mô hình dữ liệu, measure và dashboard mà người xem không dễ nhận ra.

Bài học này hướng dẫn cách **ép kiểu số và ngày theo thiết lập vùng (locale/culture) của từng tệp nguồn**, giữ lại dữ liệu gốc để truy vết và đối soát kết quả sau khi kết hợp các nguồn.

Sau bài học, bạn có thể:

- Phân biệt dữ liệu văn bản, số, ngày, ngày giờ và cách hiển thị theo vùng.
- Nhận diện dấu thập phân, dấu phân nhóm hàng nghìn và thứ tự ngày/tháng.
- Dùng **Change Type Using Locale** trong Power Query Editor.
- Viết M với `Table.TransformColumnTypes`, `Number.FromText` và `Date.FromText` có culture rõ ràng.
- Chuyển đổi từng tệp theo locale riêng trước khi Append.
- Phân biệt ô trống, giá trị thiếu và giá trị không parse được.
- Giữ danh sách lỗi để điều tra thay vì âm thầm biến lỗi thành null.
- Chọn Number, Whole Number, Fixed Decimal Number, Date, Date/Time và Date/Time/Timezone đúng mục đích.
- Kiểm tra tổng tiền, số dòng và khoảng ngày trước khi nạp vào mô hình BI.

Bài học thuộc chương **Nhập và biến đổi với Power Query** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

> **Dữ liệu minh họa:** Hai tệp bán hàng trong bài là dữ liệu giả định. Cả hai đều ghi giá trị bằng VND nhưng dùng quy ước định dạng khác nhau. Chỉ các đơn có status = COMPLETED được tính vào measure Giá trị đơn đủ điều kiện. Đây là KPI quản trị minh họa, không mặc định là doanh thu kế toán.

## 1. Vì sao locale ảnh hưởng đến ép kiểu?

Locale là quy ước vùng/ngôn ngữ mà công cụ dùng để diễn giải một số dạng văn bản, đặc biệt là số và ngày. Nó có thể quyết định dấu nào là dấu thập phân, dấu nào phân tách hàng nghìn và thứ tự ngày/tháng/năm.

### 1.1. Cùng giá trị, cách viết khác nhau

| Giá trị thực | Văn bản theo vi-VN | Văn bản theo en-US |
|---:|---|---|
| 1.250.000,50 | `1.250.000,50` | `1,250,000.50` |
| 12.500 | `12.500` | `12,500` |
| 1,25 | `1,25` | `1.25` |

Trong ví dụ:

- `vi-VN`: dấu chấm thường phân nhóm hàng nghìn, dấu phẩy biểu diễn phần thập phân.
- `en-US`: dấu phẩy thường phân nhóm hàng nghìn, dấu chấm biểu diễn phần thập phân.

Không thể áp dụng quy tắc thay dấu một cách máy móc. Chuỗi `1.250` có thể được hiểu là 1.250 (một nghìn hai trăm năm mươi) theo quy ước phân nhóm hàng nghìn, nhưng là 1,25 theo quy ước dấu thập phân.

### 1.2. Cùng một ngày, thứ tự khác nhau

| Ngày thực tế | Văn bản vi-VN | Văn bản en-US |
|---|---|---|
| 5 tháng 1 năm 2026 | `05/01/2026` | `01/05/2026` |
| 12 tháng 1 năm 2026 | `12/01/2026` | `01/12/2026` |
| 3 tháng 2 năm 2026 | `03/02/2026` | `02/03/2026` |
| 15 tháng 2 năm 2026 | `15/02/2026` | `02/15/2026` |

Chuỗi `04/05/2026` đặc biệt dễ gây nhầm:

- Theo `vi-VN`: 4 tháng 5.
- Theo `en-US`: 5 tháng 4.

Một chuỗi ngày có thể được parse thành một ngày hợp lệ nhưng sai nghiệp vụ. Vì vậy, **không chỉ kiểm tra có lỗi hay không; phải kiểm tra ngày kết quả có đúng với quy ước nguồn không**.

### 1.3. Locale khác với định dạng hiển thị

Cần phân biệt hai việc:

1. **Parsing/conversion:** chuyển văn bản `"1.250.000,50"` thành giá trị số 1250000,50; hoặc chuyển `"05/01/2026"` thành ngày 5/1/2026.
2. **Formatting/display:** hiển thị giá trị số hoặc ngày đã có kiểu dữ liệu theo cách người xem muốn, ví dụ `1.250.000,50 ₫` hoặc `05/01/2026`.

Power Query locale chủ yếu kiểm soát cách diễn giải văn bản khi chuyển kiểu. Sau khi dữ liệu đã là Number hoặc Date, định dạng hiển thị trong Excel/Power BI được thiết lập riêng. Đổi format hiển thị không sửa được một ngày đã parse sai.

## 2. Bộ dữ liệu thực hành: hai tệp, hai locale

Giả sử nhóm BI nhận hai tệp bán hàng. Cả hai đều dùng VND và có cùng cấu trúc nghiệp vụ:

| Trường | Kiểu đích | Ý nghĩa |
|---|---|---|
| order_id | Text | Mã đơn duy nhất |
| order_date_raw | Text lúc nhập | Ngày đặt hàng trong định dạng của tệp |
| amount_raw | Text lúc nhập | Giá trị đơn trong định dạng của tệp |
| status | Text | COMPLETED hoặc CANCELLED |

Không chuyển order_id thành số. Mã có thể chứa số 0 ở đầu, ký tự hoặc quy tắc định danh; giữ nó ở kiểu Text.

### 2.1. Tệp Sales_VN.csv — locale vi-VN

Tệp dùng dấu chấm phẩy làm dấu phân cách cột. Dấu phẩy trong amount là dấu thập phân:

~~~csv
order_id;order_date_raw;amount_raw;status
VN001;05/01/2026;1.250.000,50;COMPLETED
VN002;12/01/2026;2.000.000,00;COMPLETED
VN003;03/02/2026;850.000,00;CANCELLED
VN004;15/02/2026;975.500,75;COMPLETED
~~~

### 2.2. Tệp Sales_US.csv — locale en-US

Tệp dùng dấu phẩy làm dấu phân cách cột. Giá trị tiền có dấu phẩy bên trong nên được đặt trong dấu nháy kép theo quy tắc CSV:

~~~csv
order_id,order_date_raw,amount_raw,status
US001,01/05/2026,"1,250,000.50",COMPLETED
US002,01/12/2026,"2,000,000.00",COMPLETED
US003,02/03/2026,"850,000.00",CANCELLED
US004,02/15/2026,"975,500.75",COMPLETED
~~~

Hai tệp chứa những ngày tương ứng nhau:

- VN001 và US001: ngày 5/1/2026.
- VN002 và US002: ngày 12/1/2026.
- VN003 và US003: ngày 3/2/2026.
- VN004 và US004: ngày 15/2/2026.

### 2.3. Kết quả chuẩn sau khi parse

Mỗi tệp có 4 dòng, 3 đơn COMPLETED và 1 đơn CANCELLED.

| Nguồn | Đơn COMPLETED | Giá trị COMPLETED (VND) |
|---|---:|---:|
| Sales_VN | 3 | 4.225.501,25 |
| Sales_US | 3 | 4.225.501,25 |
| **Tổng** | **6** | **8.451.002,50** |

Theo tháng, sau khi Append:

| Tháng | Đơn COMPLETED | Giá trị COMPLETED (VND) |
|---|---:|---:|
| 01/2026 | 4 | 6.500.001,00 |
| 02/2026 | 2 | 1.951.001,50 |
| **Tổng** | **6** | **8.451.002,50** |

Tổng amount của cả 8 dòng, bao gồm CANCELLED, là **10.152.002,50 VND**. Không dùng tổng này làm measure COMPLETED.

## 3. Chuẩn bị Power Query trước khi ép kiểu

### 3.1. Giữ nguyên dữ liệu thô

Trong Excel hoặc Power BI Desktop:

1. Nhập Sales_VN.csv và Sales_US.csv thành hai query riêng.
2. Giữ các cột ngày và tiền ở dạng Text trong bước staging ban đầu.
3. Đặt tên query rõ ràng, ví dụ `Sales_VN_Raw` và `Sales_US_Raw`.
4. Giữ `order_id` là Text.
5. Thêm cột nhận diện nguồn nếu cần truy vết.
6. Tạo query chuyển đổi riêng cho từng locale.

Nếu Power Query tự thêm bước **Changed Type**, hãy xem lại bước này. Nếu nó đã parse ngày theo locale máy tính hoặc suy luận sai, quay về bước trước khi ép kiểu và chuyển đổi lại từ văn bản gốc. Không thể sửa một ngày đã bị hiểu sai chỉ bằng cách đổi định dạng hiển thị.

### 3.2. Vì sao không Append trước rồi mới ép kiểu?

Nếu Append hai cột văn bản chưa chuẩn hóa rồi áp một culture duy nhất, một trong hai nguồn có thể bị parse sai. Cách an toàn:

~~~text
Sales_VN_Raw
   └─ Parse date/amount bằng vi-VN
        └─ Sales_VN_Typed
                              \
                               └─ Append → Sales_All
                              /
Sales_US_Raw
   └─ Parse date/amount bằng en-US
        └─ Sales_US_Typed
~~~

Mỗi tệp được chuyển đổi theo quy ước của chính nó. Sau đó hai query có cùng tên cột và cùng kiểu dữ liệu mới được Append.

### 3.3. Xác định locale từ nguồn, không đoán theo giá trị

Hãy lấy locale từ:

- Tài liệu giao diện xuất dữ liệu của hệ thống nguồn.
- Cấu hình export đã được chủ nguồn xác nhận.
- Metadata/tên tệp theo quy tắc được quản lý.
- Hợp đồng dữ liệu của hệ thống.

Không đoán locale từ một vài dòng đầu. Một cột chỉ có giá trị `1.234` không đủ để biết dấu chấm là dấu thập phân hay phân nhóm hàng nghìn.

## 4. Dùng Change Type Using Locale trong giao diện

### 4.1. Các bước chuyển cột số

Ví dụ với query Sales_VN_Raw:

1. Mở **Power Query Editor**.
2. Chọn cột `amount_raw`.
3. Chọn **Transform → Data Type → Using Locale** (tên/vị trí có thể hơi khác theo phiên bản; cũng có thể mở menu kiểu dữ liệu của cột).
4. Chọn Data Type phù hợp, ví dụ **Fixed Decimal Number** nếu dữ liệu cần độ chính xác thập phân cố định.
5. Chọn Locale **Vietnamese (Vietnam)** hoặc culture `vi-VN`.
6. Xác nhận kết quả và kiểm tra lỗi.
7. Lặp lại với cột `order_date_raw`, chọn **Date** và cùng locale `vi-VN`.

Với Sales_US_Raw, thực hiện tương tự nhưng chọn **English (United States)** hoặc `en-US`.

### 4.2. Chọn kiểu dữ liệu đích

| Dữ liệu | Kiểu Power Query thường dùng | Khi nào |
|---|---|---|
| Mã đơn, mã cửa hàng | Text | Mã định danh, giữ số 0 đầu |
| Số lượng nguyên | Whole Number | Đếm đơn vị, số sản phẩm |
| Số đo có phần thập phân | Decimal Number | Phép tính số thực, chấp nhận đặc tính floating point |
| Tiền cần số thập phân cố định | Fixed Decimal Number / Currency | Giá trị tiền cần tối đa 4 chữ số thập phân cố định |
| Tiền VND nguyên | Whole Number nếu chắc chắn không có phần lẻ | Đơn vị tiền không có phần thập phân trong dữ liệu |
| Ngày lịch | Date | Không cần thành phần giờ |
| Ngày và giờ | Date/Time | Thời điểm không mang offset múi giờ |
| Ngày giờ có múi giờ | Date/Time/Timezone | Cần giữ offset/time-zone context |

Chọn kiểu dựa trên độ chính xác và cách dùng downstream. **Fixed Decimal Number** có độ chính xác cố định tới 4 chữ số thập phân; Decimal Number dùng biểu diễn số thực dấu phẩy động. Không chọn Currency chỉ vì tên cột là amount nếu dữ liệu cần độ chính xác hoặc quy mô khác với kiểu đó.

### 4.3. Kiểm tra sau khi Using Locale

Sau khi chuyển kiểu, xác nhận:

- Biểu tượng kiểu dữ liệu ở tiêu đề cột đúng (ABC, 123, lịch).
- Số tiền có giá trị đúng, không phải chỉ hiển thị đẹp.
- Ngày đầu/cuối kỳ nằm trong khoảng kỳ dự kiến.
- Số lỗi chuyển kiểu bằng 0 hoặc có danh sách ngoại lệ được xử lý.
- Tổng tiền và số dòng khớp số chuẩn.

Nếu kết quả là Error, đừng xóa lỗi hàng loạt ngay. Hãy mở một số dòng lỗi để xem dữ liệu nguồn có ký hiệu tiền tệ, khoảng trắng đặc biệt, định dạng khác hoặc dữ liệu bẩn không.

## 5. Ép kiểu bằng M với culture tường minh

Dùng M giúp ghi rõ quy tắc chuyển kiểu trong mã nguồn query, dễ kiểm tra và tái sử dụng.

### 5.1. Table.TransformColumnTypes với locale

Mẫu chuyển kiểu cho tệp Việt Nam:

~~~powerquery
let
    Source = Csv.Document(
        File.Contents("C:\Data\Sales_VN.csv"),
        [
            Delimiter = ";",
            Encoding = 65001,
            QuoteStyle = QuoteStyle.Csv
        ]
    ),
    Headers = Table.PromoteHeaders(
        Source,
        [PromoteAllScalars = true]
    ),
    Typed = Table.TransformColumnTypes(
        Headers,
        {
            {"order_id", type text},
            {"order_date_raw", type date},
            {"amount_raw", Currency.Type},
            {"status", type text}
        },
        "vi-VN"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {
            {"order_date_raw", "order_date"},
            {"amount_raw", "amount_vnd"}
        }
    )
in
    Renamed
~~~

Tham số thứ ba `"vi-VN"` là culture dùng cho các chuyển đổi kiểu có liên quan. Nó giúp Power Query diễn giải văn bản ngày và số theo quy ước Việt Nam.

### 5.2. Mẫu chuyển kiểu cho tệp Hoa Kỳ

~~~powerquery
let
    Source = Csv.Document(
        File.Contents("C:\Data\Sales_US.csv"),
        [
            Delimiter = ",",
            Encoding = 65001,
            QuoteStyle = QuoteStyle.Csv
        ]
    ),
    Headers = Table.PromoteHeaders(
        Source,
        [PromoteAllScalars = true]
    ),
    Typed = Table.TransformColumnTypes(
        Headers,
        {
            {"order_id", type text},
            {"order_date_raw", type date},
            {"amount_raw", Currency.Type},
            {"status", type text}
        },
        "en-US"
    ),
    Renamed = Table.RenameColumns(
        Typed,
        {
            {"order_date_raw", "order_date"},
            {"amount_raw", "amount_vnd"}
        }
    )
in
    Renamed
~~~

Tệp US dùng dấu phẩy làm delimiter CSV; giá trị tiền có dấu phẩy bên trong phải được bao trong dấu nháy kép. Đây là quy tắc phân tích cấu trúc CSV, tách biệt với locale dùng để parse giá trị.

### 5.3. Đổi tên và thống nhất schema trước khi Append

Hai query sau chuyển kiểu phải có cùng tên cột và cùng kiểu:

| Cột chuẩn | Sales_VN_Typed | Sales_US_Typed |
|---|---|---|
| order_id | Text | Text |
| order_date | Date | Date |
| amount_vnd | Fixed Decimal | Fixed Decimal |
| status | Text | Text |

Có thể thêm cột nguồn:

~~~powerquery
WithSource = Table.AddColumn(
    Renamed,
    "source_file",
    each "Sales_VN.csv",
    type text
)
~~~

Ở query US, dùng nhãn `Sales_US.csv`. Sau đó Append:

~~~powerquery
let
    SalesAll = Table.Combine({
        Sales_VN_Typed,
        Sales_US_Typed
    })
in
    SalesAll
~~~

Giữ `source_file` giúp truy vết một giá trị bất thường về đúng tệp và quy tắc locale.

## 6. Dùng Number.FromText và Date.FromText khi cần kiểm soát chi tiết

### 6.1. Parse số với Number.FromText

Có thể chuyển một chuỗi số cụ thể bằng culture:

~~~powerquery
Number.FromText("1.250.000,50", "vi-VN")
~~~

Kết quả là số **1250000,50**.

~~~powerquery
Number.FromText("1,250,000.50", "en-US")
~~~

Kết quả cũng là số **1250000,50**.

Culture là tham số quan trọng. Nếu bỏ qua hoặc dùng sai culture, chuỗi có thể thành lỗi hoặc được hiểu theo cách khác.

### 6.2. Parse ngày với Date.FromText

Có thể chỉ định rõ format và culture:

~~~powerquery
Date.FromText(
    "05/01/2026",
    [Format = "dd/MM/yyyy", Culture = "vi-VN"]
)
~~~

Kết quả: **05/01/2026** theo cách hiển thị dd/MM/yyyy, tức ngày 5 tháng 1.

~~~powerquery
Date.FromText(
    "01/05/2026",
    [Format = "MM/dd/yyyy", Culture = "en-US"]
)
~~~

Kết quả là cùng ngày 5 tháng 1 năm 2026.

Khi định dạng nguồn được cố định, chỉ định Format giúp quy tắc minh bạch hơn. Culture cung cấp quy ước vùng; Format xác định rõ thứ tự thành phần trong chuỗi.

### 6.3. Không thay dấu chấm/phẩy một cách toàn cục

Không nên dùng một bước Replace Values kiểu:

- Xóa tất cả dấu chấm.
- Thay mọi dấu phẩy bằng dấu chấm.

Ví dụ, nếu chuỗi US `1,250,000.50` bị xóa dấu chấm trước khi parse, phần thập phân sẽ mất. Nếu chuỗi vi-VN `1.250.000,50` bị thay dấu phẩy thành dấu chấm mà không bỏ đúng dấu phân nhóm, kết quả vẫn có thể sai.

Dùng culture đúng trước. Chỉ làm sạch ký hiệu bổ sung khi có quy tắc được xác nhận, ví dụ loại bỏ hậu tố VND hoặc khoảng trắng không chuẩn sau khi xác minh cột chỉ chứa một loại tiền.

## 7. Xử lý lỗi chuyển kiểu mà vẫn giữ bằng chứng

### 7.1. Phân biệt ba trạng thái

| Trạng thái | Ví dụ | Cách hiểu |
|---|---|---|
| Hợp lệ | `1.250.000,50` theo vi-VN | Parse thành số |
| Thiếu | null hoặc chuỗi rỗng | Không có giá trị |
| Không hợp lệ | `1.2.abc,50` | Không thể parse theo quy tắc |

Không biến lỗi parse thành 0. Không biến mọi lỗi thành null mà không ghi nhận. Giá trị thiếu và giá trị sai định dạng là hai vấn đề khác nhau.

### 7.2. Dùng try để tạo cột kết quả có trạng thái lỗi

Mẫu sau parse số theo vi-VN và giữ lại thông tin lỗi:

~~~powerquery
let
    AddedParse = Table.AddColumn(
        Source,
        "amount_parse",
        each
            let
                raw = [amount_raw],
                txt = if raw = null
                    then ""
                    else Text.Trim(Text.From(raw))
            in
                if txt = "" then
                    [HasError = false, Value = null, Error = null]
                else
                    let
                        parsed = try Number.FromText(txt, "vi-VN")
                    in
                        if parsed[HasError] then
                            [HasError = true, Value = null, Error = parsed[Error]]
                        else
                            [HasError = false, Value = parsed[Value], Error = null]
    ),
    Expanded = Table.ExpandRecordColumn(
        AddedParse,
        "amount_parse",
        {"HasError", "Value", "Error"},
        {"amount_has_error", "amount_vnd", "amount_error"}
    ),
    InvalidRows = Table.SelectRows(
        Expanded,
        each [amount_has_error] = true
    ),
    MissingRows = Table.SelectRows(
        Expanded,
        each [amount_has_error] = false and [amount_vnd] = null
    ),
    ValidRows = Table.SelectRows(
        Expanded,
        each [amount_has_error] = false and [amount_vnd] <> null
    )
in
    Expanded
~~~

Trong ví dụ, `Source` phải là query/bước đã có cột `amount_raw`. Cột `amount_has_error` phân biệt lỗi parse; `amount_vnd` chứa số đã parse hoặc null; `amount_error` giữ chi tiết lỗi để điều tra. `InvalidRows`, `MissingRows` và `ValidRows` lần lượt là dòng lỗi định dạng, dòng thiếu giá trị và dòng có số hợp lệ. Để xem một nhóm trong chính query này, đổi biểu thức cuối thành `in InvalidRows`, `in MissingRows` hoặc `in ValidRows`; hoặc giữ `Expanded` làm staging rồi tạo query tham chiếu theo quy trình nhóm.

### 7.3. Kiểm tra lỗi ngày tương tự

~~~powerquery
let
    AddedDateParse = Table.AddColumn(
        Source,
        "date_parse",
        each
            let
                raw = [order_date_raw],
                txt = if raw = null
                    then ""
                    else Text.Trim(Text.From(raw))
            in
                if txt = "" then
                    [HasError = false, Value = null, Error = null]
                else
                    let
                        parsed = try Date.FromText(
                            txt,
                            [Format = "dd/MM/yyyy", Culture = "vi-VN"]
                        )
                    in
                        if parsed[HasError] then
                            [HasError = true, Value = null, Error = parsed[Error]]
                        else
                            [HasError = false, Value = parsed[Value], Error = null]
    ),
    Expanded = Table.ExpandRecordColumn(
        AddedDateParse,
        "date_parse",
        {"HasError", "Value", "Error"},
        {"date_has_error", "order_date", "date_error"}
    )
in
    Expanded
~~~

Với nguồn US, đổi Format thành `MM/dd/yyyy` và Culture thành `en-US`.

### 7.4. Đếm và cách ly lỗi trước khi nạp

Tạo các chỉ số:

- Tổng dòng nguồn.
- Số amount thiếu.
- Số amount parse lỗi.
- Số ngày thiếu.
- Số ngày parse lỗi.
- Số dòng hợp lệ.
- Số dòng bị cách ly.

Điều kiện đối soát:

\[
\text{Source rows} =
\text{Valid rows} +
\text{Missing rows} +
\text{Rejected rows}
\]

nếu mọi dòng được phân loại đúng một lần. Nếu một dòng có thể có nhiều trường lỗi, cần phân biệt **số dòng bị cách ly** với **số lỗi theo trường** để không cộng đếm trùng. Một trường được phép null theo nghiệp vụ có thể được tính là hợp lệ sau khi kiểm tra quy tắc bắt buộc/không bắt buộc.

Không dùng Remove Errors trước khi lưu danh sách lỗi. Nếu xóa ngay, người kiểm tra sẽ mất mã đơn và nội dung gốc cần thiết để yêu cầu nguồn sửa.

## 8. Làm sạch dữ liệu trước và sau khi parse

### 8.1. Khoảng trắng và ký tự ẩn

Một số tệp chứa khoảng trắng đầu/cuối hoặc non-breaking space. Chúng có thể khiến parse thất bại dù chuỗi nhìn có vẻ đúng.

Có thể dùng:

~~~powerquery
Text.Trim([amount_raw])
~~~

Nếu nguồn dùng khoảng trắng đặc biệt làm dấu phân nhóm, cần xác định đúng mã ký tự và chuẩn hóa theo quy tắc của nguồn. Không xóa mọi khoảng trắng/ký tự một cách vô điều kiện vì chúng có thể mang ý nghĩa trong mã định danh.

### 8.2. Ký hiệu tiền tệ

Chuỗi `1.250.000,50 VND` không giống chuỗi số thuần. Trước khi parse:

1. Xác nhận cột chỉ chứa VND, không trộn USD/EUR.
2. Xác định vị trí và cách viết ký hiệu.
3. Loại bỏ đúng hậu tố/prefix đã được xác nhận.
4. Trim khoảng trắng.
5. Parse với culture nguồn.
6. Ghi nhận những dòng không tuân thủ mẫu.

Nếu một cột có nhiều loại tiền, cần giữ currency_code và quy tắc quy đổi riêng. Không bỏ ký hiệu tiền rồi cộng các đơn vị khác nhau.

### 8.3. Dấu âm và định dạng kế toán

Một số nguồn biểu diễn số âm bằng dấu trừ, dấu ngoặc đơn hoặc ký hiệu ở cuối. Hãy xác nhận mẫu thực tế và kiểm tra các trường hợp hoàn tiền/điều chỉnh. Không tự đổi dấu nếu chưa biết quy tắc nghiệp vụ.

### 8.4. Số phần trăm và hệ số

Chuỗi `12,5%` có thể cần được chuyển thành tỷ lệ 0,125 hoặc số phần trăm 12,5 tùy định nghĩa cột. Định dạng Percentage ở lớp báo cáo có thể hiển thị 0,125 thành 12,5%. Hãy xác định giá trị lưu trữ mong muốn và kiểm tra một vài dòng mẫu trước khi áp dụng toàn bộ.

## 9. Ngày, ngày giờ và múi giờ là các kiểu khác nhau

### 9.1. Date

Dùng Date khi chỉ quan tâm ngày lịch, ví dụ ngày đặt hàng hoặc ngày chốt kỳ. Không cần giữ giờ/phút.

### 9.2. Date/Time

Dùng Date/Time khi cần thời điểm ở dạng ngày và giờ nhưng dữ liệu không mang offset múi giờ rõ ràng. Cần biết múi giờ nghiệp vụ trước khi nhóm theo ngày.

### 9.3. Date/Time/Timezone

Nếu nguồn có timestamp kèm offset như `2026-01-05T09:30:00+07:00`, hãy giữ thông tin múi giờ/offset và dùng kiểu Date/Time/Timezone phù hợp. Locale không tự chuyển đổi múi giờ và không thay thế việc xác định timezone.

Với chuỗi ISO có offset, có thể parse trực tiếp bằng:

~~~powerquery
DateTimeZone.FromText("2026-01-05T09:30:00+07:00")
~~~

Một báo cáo theo ngày Việt Nam phải nhóm theo ngày tại múi giờ nghiệp vụ đã thống nhất. Nếu chuyển timestamp về UTC hoặc đổi offset không đúng, giao dịch gần nửa đêm có thể rơi sang ngày khác.

### 9.4. Ngày dạng ISO

Chuỗi `2026-01-05` ít mơ hồ hơn dạng `05/01/2026`. Khi nguồn có chuẩn ISO, vẫn nên chỉ định format rõ nếu cần:

~~~powerquery
Date.FromText(
    "2026-01-05",
    [Format = "yyyy-MM-dd", Culture = "en-US"]
)
~~~

Không nên dùng format ngày mơ hồ khi có thể yêu cầu nguồn xuất ISO 8601.

### 9.5. Ngày Excel dạng serial

Nếu nguồn cung cấp một số serial ngày thay vì chuỗi ngày, đó không phải trường hợp parse văn bản theo locale. Chỉ chuyển bằng logic serial-date sau khi xác nhận nguồn dùng hệ ngày nào và cột thực sự là serial date. Không biến một cột số giao dịch thành ngày chỉ vì giá trị có vẻ giống serial.

## 10. Append các nguồn đã chuẩn hóa và giữ nguồn gốc

### 10.1. Chuẩn hóa trước Append

Quy trình đề xuất:

1. Nhập từng tệp vào query riêng.
2. Giữ raw date và raw amount.
3. Parse ngày/tiền theo locale riêng.
4. Đổi tên cột về schema chuẩn.
5. Thêm source_file hoặc source_system.
6. Kiểm tra lỗi, số dòng và tổng từng nguồn.
7. Append các query đã typed.
8. Đối soát kết quả sau Append.

Không dùng một culture cho tất cả các tệp chỉ vì workbook hoặc máy tính đang đặt ngôn ngữ Việt Nam.

### 10.2. Thêm cột nguồn để truy vết

Sau khi chuẩn hóa:

| order_id | order_date | amount_vnd | status | source_file |
|---|---|---:|---|---|
| VN001 | 05/01/2026 | 1.250.000,50 | COMPLETED | Sales_VN.csv |
| VN002 | 12/01/2026 | 2.000.000,00 | COMPLETED | Sales_VN.csv |
| US001 | 05/01/2026 | 1.250.000,50 | COMPLETED | Sales_US.csv |
| US002 | 12/01/2026 | 2.000.000,00 | COMPLETED | Sales_US.csv |

Bảng này chỉ hiển thị một phần. Các dòng CANCELLED và các dòng tháng 2 vẫn phải được giữ nếu chúng thuộc phạm vi nguồn.

### 10.3. Đối soát sau Append

Với bộ dữ liệu mẫu, kết quả đúng là:

| Kiểm tra | Kết quả |
|---|---:|
| Số dòng sau Append | 8 |
| Số order_id phân biệt | 8 |
| Số đơn COMPLETED | 6 |
| Số đơn CANCELLED | 2 |
| Tổng tiền mọi trạng thái | 10.151.002,50 VND |
| Giá trị COMPLETED | 8.451.002,50 VND |
| Ngày nhỏ nhất | 05/01/2026 |
| Ngày lớn nhất | 15/02/2026 |

Nếu số dòng sau Append không bằng tổng số dòng hợp lệ của hai nguồn, kiểm tra lỗi chuyển kiểu, bước lọc và điều kiện loại dữ liệu.

## 11. Đối soát giá trị và ngày sau chuyển đổi

### 11.1. Kiểm tra từng nguồn trước khi Append

| Chỉ số | Sales_VN | Sales_US |
|---|---:|---:|
| Số dòng | 4 | 4 |
| COMPLETED | 3 | 3 |
| CANCELLED | 1 | 1 |
| Giá trị COMPLETED (VND) | 4.225.501,25 | 4.225.501,25 |
| Tổng mọi trạng thái (VND) | 5.075.501,25 | 5.075.501,25 |
| Ngày nhỏ nhất | 05/01/2026 | 05/01/2026 |
| Ngày lớn nhất | 15/02/2026 | 15/02/2026 |

Hai nguồn có số liệu giống nhau trong bài tập để việc so sánh ngày và tiền dễ kiểm tra. Mã đơn vẫn khác nhau và đại diện cho các giao dịch độc lập.

### 11.2. Kiểm tra theo tháng

| Tháng | Số đơn COMPLETED | Giá trị COMPLETED (VND) |
|---|---:|---:|
| 01/2026 | 4 | 6.500.001,00 |
| 02/2026 | 2 | 1.951.001,50 |
| **Tổng** | **6** | **8.451.002,50** |

Nếu một tệp parse ngày theo en-US nhưng thực tế là vi-VN, giao dịch có thể chuyển sang tháng khác mà không tạo lỗi kiểu dữ liệu. Vì vậy, so sánh min/max date và tổng theo tháng là kiểm tra quan trọng.

### 11.3. Kiểm tra các trường hợp biên

Ngoài tổng, nên kiểm tra:

- Một ngày đầu tháng và một ngày cuối tháng.
- Ngày có ngày/tháng đều nhỏ hơn hoặc bằng 12.
- Ngày có phần ngày lớn hơn 12 để phát hiện format bị đảo.
- Số nguyên lớn có dấu phân nhóm.
- Số có phần thập phân.
- Số âm nếu có hoàn/điều chỉnh.
- Ô trống, chuỗi chỉ có khoảng trắng và ký hiệu tiền.
- Mã định danh có số 0 ở đầu.

Một tập kiểm thử tốt phải có cả trường hợp thông thường và trường hợp dễ gây nhầm.

## 12. Tạo quy tắc kiểm soát locale cho nhiều tệp

Khi có nhiều nguồn, không nên để người lập báo cáo tự nhớ locale mỗi lần refresh.

### 12.1. Lập bảng cấu hình nguồn

Có thể quản lý metadata nguồn như sau:

| source_system | file_pattern | culture | date_format | delimiter | currency_code |
|---|---|---|---|---|---|
| SalesVN | Sales_VN*.csv | vi-VN | dd/MM/yyyy | ; | VND |
| SalesUS | Sales_US*.csv | en-US | MM/dd/yyyy | , | VND |
| SalesISO | Sales_ISO*.csv | en-US | yyyy-MM-dd | , | VND |

Đây là cấu hình ví dụ. Owner dữ liệu phải xác nhận trước khi áp dụng.

### 12.2. Một query cho mỗi nguồn hoặc một hàm có tham số

Nếu số nguồn ít, query riêng cho từng nguồn dễ đọc và dễ audit. Nếu có nhiều tệp cùng format, có thể tạo một function Power Query nhận culture và format làm tham số rồi gọi từ query tương ứng.

Không suy luận culture bằng cách dò xem chuỗi có dấu phẩy hay dấu chấm. Cùng một chuỗi có thể mơ hồ; metadata nguồn đáng tin cậy hơn heuristic.

### 12.3. Khi một thư mục chứa nhiều locale

Nếu một folder có nhiều loại file:

1. Lấy tên tệp và metadata trước khi Combine.
2. Ánh xạ tên tệp/nguồn tới culture đã duyệt.
3. Chạy function parse đúng locale cho từng file.
4. Ghi source_file và culture_used.
5. Cách ly file không có mapping hoặc mapping không hợp lệ.
6. Append chỉ các bảng đã chuẩn hóa.

Nếu không xác định được locale của một file, giữ file ở trạng thái **REVIEW**. Không đoán để tiếp tục refresh.

## 13. Các lỗi thường gặp khi ép kiểu theo locale

### 13.1. Dùng locale của máy thay cho locale của tệp

Power Query có thể tự tạo bước Changed Type theo thiết lập môi trường hoặc bước chuyển đổi mặc định. Tệp nguồn có thể dùng quy ước khác. Dùng Using Locale rõ ràng trên query của từng nguồn.

### 13.2. Đổi format hiển thị nhưng không sửa kiểu dữ liệu

Định dạng một cột text thành ngày trong giao diện Excel không biến nội dung thành Date thật. Hãy kiểm tra kiểu dữ liệu trong Power Query và mô hình sau khi load.

### 13.3. Parse đúng số nhưng sai đơn vị tiền

Locale không xác định currency. Một cột 1.000 có thể là 1.000 VND, 1.000 USD hoặc 1.000 nghìn đồng. Giữ currency_code, scale và quy tắc quy đổi riêng.

### 13.4. Dùng một culture sau khi Append

Một culture không thể parse chính xác hai định dạng ngày/số khác nhau nếu raw text còn giữ quy ước riêng. Chuẩn hóa từng nguồn trước Append.

### 13.5. Chuyển mã định danh thành số

Mã `000123` có thể bị biến thành `123`. Giữ ID ở kiểu Text; không dùng locale số cho mã định danh.

### 13.6. Xóa lỗi ngay sau khi parse

Remove Errors có thể làm số dòng giảm mà người kiểm tra không biết mã nào đã mất. Giữ query lỗi, đếm dòng và giao cho owner xử lý.

### 13.7. Thay dấu chấm/phẩy trên mọi giá trị

Replace Values không hiểu ngữ nghĩa dấu thập phân và dấu phân nhóm. Dùng culture; chỉ chuẩn hóa ký hiệu bổ sung khi có quy tắc được duyệt.

### 13.8. Gộp Date với Date/Time

Nếu cột nguồn có timestamp, chuyển thành Date có thể làm mất giờ. Chỉ bỏ phần thời gian sau khi xác nhận KPI cần nhóm theo ngày lịch và múi giờ nghiệp vụ.

### 13.9. Coi lỗi parse là 0

0 là một giá trị số hợp lệ; lỗi parse nghĩa là không hiểu được dữ liệu. Không thay lỗi bằng 0 để bảng tổng hợp chạy tiếp.

## 14. Quy trình vận hành khi refresh dữ liệu đa locale

Một quy trình có thể thực hiện sau mỗi lần nhận tệp:

1. **Nhận diện nguồn:** tên file, hệ thống, locale, delimiter, currency và format ngày.
2. **Giữ bản gốc:** lưu tệp raw theo chính sách lưu trữ.
3. **Nạp riêng:** tạo query staging cho từng nguồn.
4. **Ép kiểu có culture:** dùng Using Locale hoặc M culture rõ ràng.
5. **Kiểm tra lỗi:** đếm blank, parse error, dòng hợp lệ và dòng bị cách ly.
6. **Chuẩn hóa schema:** tên cột, kiểu dữ liệu, đơn vị, mã nguồn.
7. **Append:** chỉ kết hợp những query đã có schema chuẩn.
8. **Đối soát:** số dòng, số mã phân biệt, tổng tiền, min/max date và tổng theo tháng.
9. **Phê duyệt ngoại lệ:** owner xác nhận các dòng không parse hoặc khác quy ước.
10. **Nạp mô hình:** chỉ đưa dữ liệu đạt điều kiện vào Data Model/Power BI.
11. **Ghi nhận:** culture, format, query version, thời điểm refresh và người chịu trách nhiệm.

Nếu một nguồn thay đổi định dạng export mà không thông báo, refresh có thể thất bại hoặc parse sai. Hãy coi thay đổi locale/format là thay đổi hợp đồng dữ liệu và yêu cầu xác nhận trước khi sửa quy tắc.

## 15. Bài tập thực hành

Dùng Sales_VN.csv và Sales_US.csv ở mục 2. Hai nguồn cùng tiền tệ VND nhưng khác locale. Chỉ status = COMPLETED được tính vào measure Giá trị đơn đủ điều kiện.

### Bài 1 — Nhận diện locale

1. Trong Sales_VN, dấu nào là dấu thập phân? Dấu nào phân nhóm hàng nghìn?
2. Trong Sales_US, hai dấu đó thay đổi ra sao?
3. Chuỗi 05/01/2026 trong nguồn VN biểu diễn ngày nào?
4. Chuỗi 01/05/2026 trong nguồn US biểu diễn ngày nào?
5. Vì sao 04/05/2026 là chuỗi cần biết locale trước khi parse?

### Bài 2 — Chọn kiểu dữ liệu

Chọn kiểu Power Query cho các trường:

1. order_id.
2. order_date_raw sau khi chuyển đổi.
3. amount_raw có phần thập phân.
4. status.
5. quantity nếu là số nguyên.

Giải thích vì sao không chuyển order_id sang Whole Number.

### Bài 3 — Using Locale và M

1. Nêu các bước dùng Change Type Using Locale cho amount_raw của Sales_VN.
2. Viết Table.TransformColumnTypes chuyển order_date_raw sang Date và amount_raw sang Currency.Type với vi-VN.
3. Viết Number.FromText parse chuỗi 1,250,000.50 theo en-US.
4. Viết Date.FromText parse 02/15/2026 theo format MM/dd/yyyy và culture en-US.
5. Vì sao nên parse hai nguồn trước khi Append?

### Bài 4 — Đối soát kết quả

1. Giá trị COMPLETED của mỗi nguồn là bao nhiêu?
2. Tổng giá trị COMPLETED sau Append là bao nhiêu?
3. Tổng số dòng sau Append là bao nhiêu?
4. Tổng tiền của tất cả trạng thái là bao nhiêu?
5. Giá trị COMPLETED theo tháng 01 và tháng 02 là bao nhiêu?

### Bài 5 — Xử lý lỗi

Một tệp VN có thêm các giá trị amount_raw:

- `1.250.000,50`
- chuỗi rỗng
- `1.2.abc,50`
- `850.000,00`

1. Giá trị nào parse được?
2. Giá trị nào là missing?
3. Giá trị nào là parse error?
4. Vì sao không nên dùng `try ... otherwise 0` cho cả cột?
5. Nêu cách lưu danh sách lỗi để owner nguồn xử lý.

### Bài 6 — Ngày và múi giờ

1. Khi nào dùng Date?
2. Khi nào dùng Date/Time?
3. Khi nào cần Date/Time/Timezone?
4. Culture có tự chuyển UTC sang giờ Việt Nam không?
5. Vì sao ngày ISO 2026-01-05 ít mơ hồ hơn 05/01/2026?

### Bài 7 — Thiết kế nhiều nguồn

Một folder có ba loại file:

- File A: vi-VN, delimiter semicolon, date dd/MM/yyyy.
- File B: en-US, delimiter comma, date MM/dd/yyyy.
- File C: ISO 8601, delimiter comma.

Đề xuất cách phân loại nguồn, parse và Append. Nêu cách xử lý file không xác định được locale.

### Bài 8 — Nghiệm thu trước khi load

Lập checklist để xác nhận:

- Kiểu dữ liệu và locale.
- Số lỗi parse và giá trị thiếu.
- Số dòng nguồn/đích.
- Tổng tiền theo trạng thái.
- Ngày nhỏ nhất/lớn nhất.
- Tổng theo tháng.
- Truy vết về file nguồn.

Giải thích khi nào dữ liệu phải được cách ly và chưa đưa vào mô hình BI.

## 16. Gợi ý tự đối chiếu

### Bài 1

- Sales_VN: dấu phẩy là dấu thập phân; dấu chấm phân nhóm hàng nghìn.
- Sales_US: dấu chấm là dấu thập phân; dấu phẩy phân nhóm hàng nghìn.
- 05/01/2026 theo vi-VN là ngày 5 tháng 1.
- 01/05/2026 theo en-US cũng là ngày 5 tháng 1.
- 04/05/2026 có thể là 4 tháng 5 hoặc 5 tháng 4.

### Bài 2

- order_id: Text.
- order_date_raw sau parse: Date.
- amount_raw: Fixed Decimal Number/Currency nếu phù hợp độ chính xác, hoặc kiểu số được quy định.
- status: Text.
- quantity: Whole Number.

ID là khóa định danh, không phải đại lượng để cộng; giữ Text để bảo toàn số 0 đầu và ký tự.

### Bài 3

Mẫu:

~~~powerquery
Table.TransformColumnTypes(
    Headers,
    {
        {"order_date_raw", type date},
        {"amount_raw", Currency.Type}
    },
    "vi-VN"
)
~~~

~~~powerquery
Number.FromText("1,250,000.50", "en-US")
~~~

~~~powerquery
Date.FromText(
    "02/15/2026",
    [Format = "MM/dd/yyyy", Culture = "en-US"]
)
~~~

Parse riêng từng query bảo đảm mỗi chuỗi được diễn giải theo đúng quy ước tệp của nó trước khi hai bảng cùng kiểu được kết hợp.

### Bài 4

Mỗi nguồn:

- 3 đơn COMPLETED.
- 4.225.501,25 VND COMPLETED.
- 4 dòng tổng cộng.

Sau Append:

- 8 dòng.
- 6 đơn COMPLETED.
- 8.451.002,50 VND COMPLETED.
- 10.152.002,50 VND mọi trạng thái.

Theo tháng:

- 01/2026: 4 đơn, 6.500.001,00 VND.
- 02/2026: 2 đơn, 1.951.001,50 VND.

### Bài 5

- 1.250.000,50 và 850.000,00 parse được theo vi-VN.
- Chuỗi rỗng là missing, không phải lỗi định dạng.
- 1.2.abc,50 là parse error.
- `try ... otherwise 0` làm lỗi thành giá trị kinh doanh giả, có thể tăng/giảm KPI mà không ai biết.
- Giữ order_id, source_file, raw amount, error detail và trạng thái xử lý trong query ngoại lệ.

### Bài 6

- Date cho ngày lịch.
- Date/Time cho ngày và giờ không có offset.
- Date/Time/Timezone khi cần giữ offset/múi giờ.
- Culture không tự chuyển múi giờ; phải xử lý timezone riêng.
- ISO 8601 có thứ tự năm-tháng-ngày rõ ràng.

### Bài 7

Tạo staging query riêng cho từng nguồn. A dùng culture vi-VN và delimiter semicolon; B dùng en-US và comma; C dùng format ISO rõ ràng như yyyy-MM-dd. Thêm source_file, chuẩn hóa schema và kiểu dữ liệu, kiểm tra lỗi rồi mới Append. File không có mapping phải được giữ ở trạng thái REVIEW/cách ly cho đến khi owner xác nhận.

### Bài 8

Chỉ nạp mô hình khi đã xác nhận đúng locale, không còn lỗi chưa xử lý vượt chính sách, các dòng thiếu được phân loại, tổng và khoảng ngày đối soát được, schema ổn định và truy vết nguồn hoạt động. Nếu ngày/số parse sai, locale chưa xác định, hoặc lỗi làm thay đổi KPI trọng yếu, cách ly dữ liệu và yêu cầu nguồn xác nhận.

## Ghi nhớ để áp dụng

Khi dữ liệu đến từ nhiều tệp, **locale là thuộc tính của nguồn dữ liệu**, không phải giả định theo ngôn ngữ máy tính hay người đang mở workbook. Hãy giữ raw text, parse từng nguồn bằng culture đúng, chuẩn hóa kiểu và schema rồi mới Append.

Trước khi nạp mô hình, hãy xác nhận: **dấu thập phân và dấu phân nhóm có đúng không? Ngày có đúng thứ tự không? ID có còn nguyên không? Missing và parse error có được phân biệt không? Tổng tiền, số đơn và nhóm tháng có đối soát không? Mỗi dòng có truy vết được về tệp nguồn không?**

Làm đúng các bước này giúp Power Query tạo ra dữ liệu số và ngày có ý nghĩa thống nhất, để KPI và dashboard phản ánh đúng nghiệp vụ thay vì phản ánh nhầm quy ước định dạng của tệp.
