# Dùng try để ghi nhận lỗi và otherwise để trả về giá trị thay thế có kiểm soát

Trong **Business Intelligence (BI)**, dữ liệu nhập từ CSV, Excel, API hoặc hệ thống nghiệp vụ có thể chứa ngày sai định dạng, số tiền ghi bằng văn bản, ô trống hoặc giá trị không phù hợp với kiểu dữ liệu mong đợi. Khi Power Query chuyển kiểu, một giá trị không hợp lệ có thể tạo ra **Error** và làm bước biến đổi hoặc toàn bộ lần refresh thất bại.

Ngôn ngữ M của Power Query cung cấp biểu thức **`try`** để xử lý lỗi có chủ đích. Kết hợp với **`otherwise`**, bạn có thể chọn giá trị thay thế khi một biểu thức lỗi. Nếu cần kiểm toán và sửa dữ liệu, hãy dùng dạng `try` trả về record để giữ lại trạng thái lỗi, thông điệp và dữ liệu gốc.

Bài học thuộc chương **Ngôn ngữ M trong Power Query** của module `BUSINESS_INTELLIGENCE`. Trọng tâm là phân biệt hai cách dùng:

- **`try expression otherwise fallback`**: trả về giá trị dự phòng khi biểu thức phát sinh lỗi.
- **`try expression`**: trả về record có `HasError` và `Value` hoặc `Error`, giúp phân loại, ghi nhận và điều tra lỗi.

Sau bài học, bạn có thể:

- Hiểu lỗi trong Power Query M và cách `try` bắt lỗi biểu thức.
- Dùng `otherwise` với giá trị thay thế được quy định theo nghiệp vụ.
- Giữ lại thông tin lỗi để tạo bảng ngoại lệ và truy nguyên dữ liệu nguồn.
- Phân biệt ô trống, số 0, giá trị sai định dạng và lỗi chuyển kiểu.
- Viết query M để tách dữ liệu hợp lệ và dữ liệu cần rà soát.
- Đối soát số dòng và tổng sau xử lý trước khi nạp vào mô hình BI.

## 1. Lỗi trong Power Query M

Power Query M là ngôn ngữ biểu thức dùng để mô tả các bước lấy và biến đổi dữ liệu. Một biểu thức có thể phát sinh lỗi khi:

- Chuyển chuỗi không phải ngày thành kiểu `date`.
- Chuyển văn bản không phải số thành kiểu `number`.
- Truy cập trường không tồn tại trong record.
- Gọi hàm với đối số sai kiểu hoặc không đáp ứng điều kiện.
- Đọc nguồn dữ liệu không còn tồn tại hoặc không có quyền.

Ví dụ:

```powerquery
Date.FromText("32/07/2026", [Format = "dd/MM/yyyy", Culture = "vi-VN"])
```

Ngày 32/07/2026 không tồn tại nên phép chuyển đổi phát sinh lỗi. Nếu một cột chứa cả ngày đúng và ngày sai, một bước chuyển kiểu trực tiếp có thể tạo các ô Error. Nếu query sau đó dùng cột này để lọc, nối hoặc tổng hợp, lỗi có thể lan sang các bước phụ thuộc.

**Nguyên tắc:** xử lý lỗi tại nơi bạn hiểu ý nghĩa của dữ liệu và có quy tắc rõ. Không xóa lỗi chỉ để bảng trông sạch.

## 2. Cú pháp try và otherwise

### 2.1. Dùng try ... otherwise

Cú pháp:

```powerquery
try expression otherwise fallback
```

- `expression`: biểu thức cần thực hiện.
- `fallback`: giá trị trả về nếu `expression` phát sinh lỗi.

Ví dụ chuyển ngày:

```powerquery
try
    Date.FromText(
        [OrderDateRaw],
        [Format = "dd/MM/yyyy", Culture = "vi-VN"]
    )
otherwise
    null
```

Nếu ngày hợp lệ, kết quả là giá trị `date`. Nếu chuyển đổi lỗi, kết quả là `null`.

Ví dụ chuyển số:

```powerquery
try Number.FromText([AmountRaw], "vi-VN") otherwise null
```

Với locale `vi-VN`, chuỗi `1.250,5` được hiểu là 1.250,5 theo cách viết số Việt Nam, tức 1250.5 theo giá trị số. Chuỗi `không rõ` không chuyển thành số được và trả về `null` theo nhánh `otherwise`.

### 2.2. otherwise không tự ghi nhật ký lỗi

Khi dùng:

```powerquery
try Number.FromText([AmountRaw], "vi-VN") otherwise null
```

giá trị lỗi được thay bằng `null`. Bạn không còn record lỗi ban đầu trong cột kết quả để xem `Reason`, `Message` hoặc `Detail`. Nếu cần biết vì sao dữ liệu bị loại, hãy lưu thêm cột trạng thái/lỗi hoặc dùng dạng `try` không có `otherwise`.

Không thay tất cả lỗi bằng `0` theo thói quen. `0` là một giá trị nghiệp vụ có nghĩa; `null` thường biểu thị thiếu hoặc chưa xác định. Hai trạng thái này có thể ảnh hưởng khác nhau đến KPI, trung bình, tỷ lệ và đối soát.

## 3. Dạng try trả về record

Khi viết `try` mà không có `otherwise`, M trả về một record:

```powerquery
try Number.FromText("1.250,5", "vi-VN")
```

Với phép chuyển đổi thành công, record có dạng khái niệm:

```powerquery
[
    HasError = false,
    Value = 1250.5
]
```

Với phép chuyển đổi lỗi, record có dạng:

```powerquery
[
    HasError = true,
    Error = [
        Reason = "DataFormat.Error",
        Message = "The input could not be recognized as a valid number.",
        Detail = "không rõ"
    ]
]
```

Thông điệp cụ thể phụ thuộc biểu thức, nguồn, locale và phiên bản. Các trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| `HasError` | `true` nếu biểu thức phát sinh lỗi; `false` nếu thành công. |
| `Value` | Kết quả biểu thức khi thành công. |
| `Error` | Record lỗi khi thất bại. |
| `Error[Reason]` | Mã/nhóm lỗi. |
| `Error[Message]` | Thông điệp mô tả lỗi. |
| `Error[Detail]` | Chi tiết bổ sung nếu có. |

Bạn có thể kiểm tra `HasError` để quyết định dòng nào được chấp nhận. Khi có lỗi, trích `Error[Message]` vào cột riêng để người phụ trách biết cần sửa gì.

## 4. Tình huống thực hành: kiểm tra ngày và doanh số từ file bán hàng

Toàn bộ mã đơn, dữ liệu và số liệu trong bài là **giả định để học**. Đơn vị doanh số là **nghìn VND**. Nguồn gửi ngày theo định dạng `dd/MM/yyyy`, số tiền theo locale `vi-VN`.

Bảng nguồn `Sales_Raw`:

| OrderID | OrderDateRaw | NetSalesRaw | Region |
|---|---|---|---|
| ORD-001 | 31/07/2026 | 1.250,5 | North |
| ORD-002 | 30/07/2026 | 2.400,0 | South |
| ORD-003 | 32/07/2026 | không rõ | North |
| ORD-004 | *(trống)* | 0 | South |

Quy tắc nghiệp vụ của bài:

1. `OrderID` phải có giá trị.
2. `OrderDateRaw` phải là ngày hợp lệ theo định dạng `dd/MM/yyyy`.
3. `NetSalesRaw` phải chuyển được thành số theo locale `vi-VN`; số 0 là hợp lệ.
4. Một dòng chỉ được đưa vào dữ liệu bán hàng đã duyệt khi **cả ngày và doanh số đều hợp lệ**.
5. Dòng không đạt phải được giữ trong bảng ngoại lệ cùng lý do; không xóa âm thầm.

Kết quả dự kiến:

- ORD-001: ngày hợp lệ, doanh số 1.250,5 nghìn VND → **ACCEPT**.
- ORD-002: ngày hợp lệ, doanh số 2.400,0 nghìn VND → **ACCEPT**.
- ORD-003: ngày sai và doanh số không chuyển được → **REVIEW**.
- ORD-004: ngày trống, doanh số bằng 0 hợp lệ → **REVIEW** vì thiếu ngày.

Tổng doanh số của hai dòng được chấp nhận là **3.650,5 nghìn VND**. ORD-004 có số tiền bằng 0 hợp lệ về kiểu dữ liệu, nhưng vẫn chưa được đưa vào dữ liệu đã duyệt do thiếu ngày.

## 5. Dùng try ... otherwise cho giá trị thay thế

Nếu nghiệp vụ cho phép giữ một dòng và chỉ đánh dấu ngày lỗi là thiếu, có thể thêm cột ngày đã chuyển:

```powerquery
Table.AddColumn(
    Source,
    "OrderDate",
    each
        if [OrderDateRaw] = null then
            null
        else
            try
                Date.FromText(
                    [OrderDateRaw],
                    [Format = "dd/MM/yyyy", Culture = "vi-VN"]
                )
            otherwise
                null,
    type nullable date
)
```

Biểu thức này bảo đảm query không dừng chỉ vì một ngày sai. Tuy nhiên, ngày trống và ngày không hợp lệ đều trở thành `null`; nếu cần phân biệt hai tình huống, hãy thêm cột trạng thái hoặc dùng record `try`.

### 5.1. Khi nào dùng giá trị thay thế?

| Trường hợp | Giá trị thay thế có thể phù hợp | Điều kiện |
|---|---|---|
| Ghi chú tùy chọn bị thiếu | `null` hoặc chuỗi rỗng | Được xác nhận là trường không bắt buộc. |
| Mã vùng tùy chọn chưa ánh xạ | `"UNKNOWN"` | Có danh mục/nhãn Unknown rõ ràng và được báo cáo riêng. |
| Ngày giao dịch sai | `null` | Chỉ khi giữ dòng trong khu vực ngoại lệ và không đưa vào KPI thời gian. |
| Doanh số không parse được | `null` | Phải đánh dấu lỗi; không coi là doanh số bằng 0. |
| Số lượng thực tế không được gửi | Không tự mặc định `0` | Chỉ dùng 0 nếu nguồn/nghiệp vụ xác nhận không phát sinh. |

`otherwise` là một lựa chọn xử lý kỹ thuật. Quy tắc thay thế phải đến từ định nghĩa dữ liệu và nghiệp vụ, không phải từ việc chọn giá trị nào giúp refresh chạy qua.

## 6. Dùng try record để lưu trạng thái và thông điệp lỗi

Để kiểm toán, thêm cột record `DateTry` và `SalesTry`. Mỗi cột giữ kết quả thành công hoặc record lỗi:

```powerquery
let
    Source = #table(
        type table [
            OrderID = text,
            OrderDateRaw = nullable text,
            NetSalesRaw = nullable text,
            Region = text
        ],
        {
            {"ORD-001", "31/07/2026", "1.250,5", "North"},
            {"ORD-002", "30/07/2026", "2.400,0", "South"},
            {"ORD-003", "32/07/2026", "không rõ", "North"},
            {"ORD-004", null, "0", "South"}
        }
    ),

    #"Added DateTry" =
        Table.AddColumn(
            Source,
            "DateTry",
            each
                if [OrderDateRaw] = null then
                    null
                else if Text.Trim([OrderDateRaw]) = "" then
                    null
                else
                    try Date.FromText(
                        Text.Trim([OrderDateRaw]),
                        [Format = "dd/MM/yyyy", Culture = "vi-VN"]
                    ),
            type any
        ),

    #"Added SalesTry" =
        Table.AddColumn(
            #"Added DateTry",
            "SalesTry",
            each
                if [NetSalesRaw] = null then
                    null
                else if Text.Trim([NetSalesRaw]) = "" then
                    null
                else
                    try Number.FromText(
                        Text.Trim([NetSalesRaw]),
                        "vi-VN"
                    ),
            type any
        ),

    #"Added OrderDate" =
        Table.AddColumn(
            #"Added SalesTry",
            "OrderDate",
            each
                if [DateTry] = null then
                    null
                else if [DateTry][HasError] then
                    null
                else
                    [DateTry][Value],
            type nullable date
        ),

    #"Added NetSales" =
        Table.AddColumn(
            #"Added OrderDate",
            "NetSales",
            each
                if [SalesTry] = null then
                    null
                else if [SalesTry][HasError] then
                    null
                else
                    [SalesTry][Value],
            type nullable number
        ),

    #"Added DateStatus" =
        Table.AddColumn(
            #"Added NetSales",
            "DateStatus",
            each
                if [DateTry] = null then
                    "MISSING"
                else if [DateTry][HasError] then
                    "INVALID"
                else
                    "OK",
            type text
        ),

    #"Added SalesStatus" =
        Table.AddColumn(
            #"Added DateStatus",
            "SalesStatus",
            each
                if [SalesTry] = null then
                    "MISSING"
                else if [SalesTry][HasError] then
                    "INVALID"
                else
                    "OK",
            type text
        ),

    #"Added DateError" =
        Table.AddColumn(
            #"Added SalesStatus",
            "DateError",
            each
                if [DateTry] = null then
                    null
                else if [DateTry][HasError] then
                    [DateTry][Error][Message]
                else
                    null,
            type nullable text
        ),

    #"Added SalesError" =
        Table.AddColumn(
            #"Added DateError",
            "SalesError",
            each
                if [SalesTry] = null then
                    null
                else if [SalesTry][HasError] then
                    [SalesTry][Error][Message]
                else
                    null,
            type nullable text
        ),

    #"Added LoadStatus" =
        Table.AddColumn(
            #"Added SalesError",
            "LoadStatus",
            each
                if [DateStatus] = "OK" and [SalesStatus] = "OK" then
                    "ACCEPT"
                else
                    "REVIEW",
            type text
        ),

    #"Removed Try Records" =
        Table.RemoveColumns(
            #"Added LoadStatus",
            {"DateTry", "SalesTry"}
        )
in
    #"Removed Try Records"
```

Đây là query minh họa đầy đủ, có thể dán vào **Advanced Editor** để thử. Dữ liệu nguồn được tạo bằng `#table`; khi dùng thực tế, thay bước `Source` bằng bước đọc Excel/CSV/API của bạn và giữ các bước xử lý phía sau nếu tên cột phù hợp.

### 6.1. Ý nghĩa các cột kết quả

| Cột | Vai trò |
|---|---|
| `OrderDateRaw`, `NetSalesRaw` | Giá trị nguồn để truy nguyên. |
| `OrderDate`, `NetSales` | Giá trị đã chuyển kiểu; null nếu thiếu hoặc chuyển đổi lỗi. |
| `DateStatus`, `SalesStatus` | Phân loại `OK`, `MISSING` hoặc `INVALID`. |
| `DateError`, `SalesError` | Thông điệp lỗi từ record `try`, nếu có. |
| `LoadStatus` | `ACCEPT` khi cả ngày và số hợp lệ; ngược lại `REVIEW`. |

Với ORD-003, `DateStatus` và `SalesStatus` là `INVALID`; hai cột Error có thông điệp giải thích lỗi chuyển đổi. Với ORD-004, `DateStatus` là `MISSING`, `SalesStatus` là `OK`, `NetSales` bằng 0 và `LoadStatus` là `REVIEW`.

Không phải mọi trường hợp thiếu đều là Error. `null` ở nguồn có thể là giá trị thiếu có chủ đích; `try` chỉ ghi nhận lỗi phát sinh khi biểu thức được đánh giá.

## 7. Tách bảng dữ liệu hợp lệ và bảng ngoại lệ

Sau khi có `LoadStatus`, tạo hai query bằng **Reference**:

- `Sales_Accepted`: lọc `LoadStatus = "ACCEPT"` để nạp vào mô hình hoặc bảng fact.
- `Sales_Exceptions`: lọc `LoadStatus = "REVIEW"` để nhân viên dữ liệu kiểm tra.

Ví dụ M cho query hợp lệ:

```powerquery
Table.SelectRows(
    #"Removed Try Records",
    each [LoadStatus] = "ACCEPT"
)
```

Ví dụ M cho query ngoại lệ:

```powerquery
Table.SelectRows(
    #"Removed Try Records",
    each [LoadStatus] = "REVIEW"
)
```

Kết quả mong đợi:

| OrderID | DateStatus | SalesStatus | LoadStatus | Nguyên nhân |
|---|---|---|---|---|
| ORD-001 | OK | OK | ACCEPT | Dữ liệu hợp lệ |
| ORD-002 | OK | OK | ACCEPT | Dữ liệu hợp lệ |
| ORD-003 | INVALID | INVALID | REVIEW | Ngày 32/07 không hợp lệ; số tiền không parse được |
| ORD-004 | MISSING | OK | REVIEW | Thiếu ngày; số tiền 0 hợp lệ |

Không xóa `Sales_Exceptions` sau khi đã tạo `Sales_Accepted`. Bảng ngoại lệ là bằng chứng để sửa nguồn hoặc xác nhận quy tắc nghiệp vụ. Khi nguồn được sửa, Refresh để kiểm tra dòng đó có chuyển sang ACCEPT hay không.

## 8. Phân biệt Error, null và số 0

Ba trạng thái này không giống nhau:

| Trạng thái | Ví dụ | Ý nghĩa |
|---|---|---|
| **Error** | `Date.FromText("32/07/2026", ...)` | Biểu thức không thể tính được theo quy tắc đã gọi. |
| **null** | Ô ngày nguồn để trống | Không có giá trị; không tự cho biết nguyên nhân. |
| **0** | `NetSalesRaw = "0"` | Giá trị số hợp lệ bằng không. |

Trong Power Query:

- `try ... otherwise null` có thể biến Error thành null; cần thêm trạng thái nếu muốn giữ dấu vết.
- `try ... otherwise 0` có thể làm sai tổng và KPI nếu lỗi bị hiểu nhầm là giá trị bằng không.
- `null` không nhất thiết là lỗi; hãy phân loại theo quy tắc bắt buộc/không bắt buộc của từng trường.
- `Table.RemoveRowsWithErrors()` loại các dòng có Error trong vùng được chỉ định; nó không thay thế cho quy trình ghi nhận ngoại lệ.

**Không dùng 0 để thay một số tiền không parse được** trừ khi nghiệp vụ đã xác nhận rõ rằng trường hợp đó có nghĩa là không phát sinh. Nếu chưa xác định, giữ null, trạng thái INVALID và đưa dòng vào bảng kiểm tra.

## 9. Ghi nhận lỗi khi chuyển kiểu hàng loạt

Bạn có thể bọc riêng từng phép chuyển đổi thay vì bọc toàn bộ query. Ví dụ:

```powerquery
Table.AddColumn(
    Source,
    "AmountTry",
    each try Number.FromText([AmountRaw], "vi-VN"),
    type record
)
```

Sau đó mở rộng record `AmountTry` hoặc thêm cột dựa trên `HasError`, `Value` và `Error`. Cách này giúp phân biệt:

- Dòng chuyển đổi thành công.
- Dòng thiếu giá trị.
- Dòng có giá trị nhưng không parse được.

Không nên viết:

```powerquery
try
    Table.TransformColumnTypes(Source, {{"AmountRaw", type number}})
otherwise
    #table({"Amount"}, {})
```

cho một query nghiệp vụ quan trọng. Nếu một dòng lỗi làm toàn bộ bước thất bại, fallback này có thể trả về bảng rỗng và khiến báo cáo trông như không có doanh số. Lỗi nguồn bị che khuất, người dùng khó biết lần refresh đã thất bại về chất lượng dữ liệu.

Thay vào đó, chuyển đổi ở cấp dòng bằng `try`, giữ lại bản ghi lỗi và chỉ công bố tập hợp dòng hợp lệ khi kiểm tra số lượng ngoại lệ đạt tiêu chí.

## 10. Ghi chú về Error record và cách điều tra

Khi `HasError = true`, có thể đọc:

```powerquery
[DateTry][Error][Reason]
```

```powerquery
[DateTry][Error][Message]
```

```powerquery
[DateTry][Error][Detail]
```

`Detail` có thể là null hoặc một giá trị có cấu trúc tùy lỗi. Không giả định mọi lỗi đều có cùng trường chi tiết hoặc thông điệp giống nhau. Dùng `Message` để hỗ trợ người vận hành, còn phân loại ổn định nên dựa vào cột trạng thái do query định nghĩa và điều kiện nghiệp vụ.

### 10.1. Lỗi chuyển ngày

| Dữ liệu gốc | Kết quả kiểm tra | Cách xử lý |
|---|---|---|
| `31/07/2026` | OK | Chuyển thành Date. |
| `32/07/2026` | INVALID | Giữ raw value, ghi thông điệp và đưa vào REVIEW. |
| null | MISSING | Xử lý theo quy tắc trường bắt buộc. |
| chuỗi rỗng | MISSING | Có thể chuẩn hóa thành thiếu trước khi parse. |

### 10.2. Lỗi chuyển số

| Dữ liệu gốc | Culture | Kết quả |
|---|---|---:|
| `1.250,5` | `vi-VN` | 1250.5 |
| `2.400,0` | `vi-VN` | 2400 |
| `không rõ` | `vi-VN` | INVALID |
| `0` | `vi-VN` | 0 |
| null | — | MISSING |

Nếu nguồn có nhiều locale, cần xác định locale theo từng file hoặc từng dòng. Không dùng một culture tùy tiện cho toàn bộ dữ liệu vì chuỗi `1,250` có thể mang ý nghĩa khác nhau giữa các quy ước số.

## 11. Đối soát sau khi xử lý

Với dữ liệu mẫu:

| Chỉ tiêu | Kết quả mong đợi |
|---|---:|
| Tổng số dòng nguồn | **4** |
| Dòng ACCEPT | **2** |
| Dòng REVIEW | **2** |
| Số ngày hợp lệ | **2** |
| Số doanh số chuyển kiểu thành công | **3** |
| Tổng doanh số của dòng ACCEPT | **3.650,5 nghìn VND** |
| Doanh số 0 hợp lệ nhưng chưa ACCEPT | **0 nghìn VND**, ORD-004 |

Tổng ba giá trị số chuyển thành công là 3.650,5 nghìn VND, gồm 1.250,5 + 2.400 + 0. Nhưng tổng đưa vào fact đã duyệt cũng là 3.650,5 vì dòng có giá trị 0 bị REVIEW do thiếu ngày. Nếu dòng thiếu ngày có doanh số khác 0, tổng số đã parse và tổng ACCEPT sẽ khác nhau; cần thể hiện phần chênh lệch để người đọc không nhầm.

Nên theo dõi tối thiểu:

- `SourceRows`: tổng số dòng đầu vào.
- `AcceptedRows`: số dòng được công bố.
- `ReviewRows`: số dòng cần xử lý.
- `AcceptedNetSales`: tổng tiền của dòng ACCEPT.
- `InvalidDateRows`, `MissingDateRows`, `InvalidAmountRows`, `MissingAmountRows`: số dòng theo từng nhóm lỗi/thiếu.

Các số đếm có thể giao nhau: một dòng có cả ngày và số tiền lỗi sẽ được tính trong cả `InvalidDateRows` và `InvalidAmountRows`, nhưng chỉ tính một lần trong `ReviewRows`. Không cộng các nhóm lỗi để suy ra tổng số dòng REVIEW nếu chưa loại trừ giao nhau.

## 12. Lỗi thường gặp khi dùng try

| Dấu hiệu | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Mọi lỗi đều biến thành null, không biết lý do | Dùng `try ... otherwise null` và bỏ mất record lỗi. | Dùng `try expression`, lưu `HasError` và `Error[Message]`. |
| Tổng tiền thấp hơn nguồn | Giá trị lỗi bị đổi thành null hoặc bị lọc mà không đối soát. | Tạo bảng ngoại lệ, đếm dòng bị loại và so sánh tổng trước/sau. |
| Số 0 bị loại khỏi báo cáo | Dùng điều kiện lọc nhầm 0 với null. | Kiểm tra riêng `null`, `0` và Error. |
| Ngày hợp lệ thành Error | Dùng sai culture/format. | Chỉ định `Format` và `Culture` theo hợp đồng dữ liệu nguồn. |
| Query vẫn lỗi dù đã dùng try | Lỗi phát sinh ở bước khác ngoài biểu thức được bọc. | Xác định chính xác bước gây lỗi và bọc biểu thức tại đúng phạm vi. |
| Fallback trả bảng rỗng | Bọc cả bước biến đổi lớn bằng `try ... otherwise` với bảng rỗng. | Xử lý theo dòng, giữ lỗi và chỉ công bố khi kiểm tra đạt. |
| Cột Error không có Message | Biểu thức không lỗi hoặc giá trị là null nên không có record Error. | Kiểm tra `HasError` và `MISSING` trước khi truy cập trường Error. |
| Refresh thành công nhưng dữ liệu thiếu | Lỗi đã bị thay thế hoặc lọc đi mà không có cảnh báo. | Theo dõi số dòng ACCEPT/REVIEW và đặt ngưỡng chất lượng. |

## 13. Bài tập thực hành

Dùng đúng bốn dòng `Sales_Raw` tại mục 4. Locale số là `vi-VN`, định dạng ngày là `dd/MM/yyyy`, đơn vị doanh số là nghìn VND. Quy tắc chấp nhận yêu cầu cả ngày và doanh số hợp lệ.

Tự giải trước khi xem đáp án:

1. Viết biểu thức `try ... otherwise` để chuyển `OrderDateRaw` thành Date; khi lỗi thì trả null.
2. Viết biểu thức chuyển `NetSalesRaw` thành số theo culture `vi-VN`, trả null nếu lỗi.
3. Phân biệt kết quả của `try Number.FromText(...) otherwise null` với `try Number.FromText(...)`.
4. ORD-003 và ORD-004 khác nhau thế nào về INVALID và MISSING?
5. Vì sao ORD-004 có doanh số 0 hợp lệ nhưng vẫn có `LoadStatus = REVIEW`?
6. Viết điều kiện tạo `LoadStatus = ACCEPT` khi cả `DateStatus` và `SalesStatus` đều bằng `OK`.
7. Tính số dòng nguồn, ACCEPT, REVIEW và tổng doanh số ACCEPT.
8. Vì sao không nên thay doanh số không parse được bằng 0?
9. Nếu dùng `try ... otherwise null`, cần thêm thông tin gì để truy nguyên lỗi?
10. Nêu cách tổ chức hai query `Sales_Accepted` và `Sales_Exceptions` từ một query chuẩn hóa.

### Đáp án tự đối chiếu

1. `try Date.FromText([OrderDateRaw], [Format = "dd/MM/yyyy", Culture = "vi-VN"]) otherwise null`. Trong thực tế cần xử lý riêng null/chuỗi rỗng nếu muốn phân biệt MISSING với INVALID.
2. `try Number.FromText([NetSalesRaw], "vi-VN") otherwise null`.
3. Dạng `otherwise null` trả trực tiếp giá trị hoặc null; dạng chỉ `try` trả record có `HasError` và `Value` hoặc `Error`.
4. ORD-003 có giá trị nhưng ngày sai và số tiền không parse được nên INVALID ở cả hai trường. ORD-004 thiếu ngày nên MISSING; số tiền `"0"` chuyển thành số 0 thành công.
5. Vì quy tắc chấp nhận yêu cầu cả ngày và doanh số hợp lệ; ngày bị thiếu nên dòng phải REVIEW dù số tiền là số hợp lệ.
6. `if [DateStatus] = "OK" and [SalesStatus] = "OK" then "ACCEPT" else "REVIEW"`.
7. Nguồn **4 dòng**; ACCEPT **2**; REVIEW **2**; tổng ACCEPT = 1.250,5 + 2.400,0 = **3.650,5 nghìn VND**.
8. Vì 0 có nghĩa không phát sinh doanh số, còn giá trị không parse được là chưa xác định. Thay lỗi bằng 0 sẽ làm giảm sai doanh số và che chất lượng nguồn.
9. Giữ cột raw, trạng thái `INVALID`/`MISSING`, và thông điệp từ `try` record (`Error[Message]`, có thể thêm Reason/Detail).
10. Tạo hai query **Reference** từ query chuẩn hóa; một query lọc `LoadStatus = "ACCEPT"`, query kia lọc `LoadStatus = "REVIEW"`.

## 14. Checklist trước khi công bố dữ liệu đã xử lý

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Biểu thức** | `try` chỉ bao quanh phép chuyển đổi/công đoạn có thể lỗi và đã xác định. |
| **Fallback** | Giá trị `otherwise` có ý nghĩa nghiệp vụ; không mặc định lỗi số tiền thành 0. |
| **Record lỗi** | Nếu cần kiểm toán, giữ `HasError`, `Error[Message]` và dữ liệu raw. |
| **Missing vs invalid** | Phân biệt null/chuỗi rỗng với giá trị không parse được. |
| **Kiểu dữ liệu** | Ngày, số và locale được chỉ định rõ theo hợp đồng nguồn. |
| **Phân loại** | Mỗi dòng có trạng thái ACCEPT/REVIEW theo quy tắc minh bạch. |
| **Bảng ngoại lệ** | Dòng REVIEW có mã bản ghi, dữ liệu gốc và lý do. |
| **Đối soát** | 4 dòng nguồn, 2 ACCEPT, 2 REVIEW; tổng ACCEPT 3.650,5 nghìn VND. |
| **Refresh** | Nguồn được sửa có thể làm dòng chuyển từ REVIEW sang ACCEPT sau refresh. |
| **Công bố** | Chỉ đưa dữ liệu đạt tiêu chí vào fact/KPI; theo dõi số dòng và tổng bị loại. |

**Ghi nhớ:** `try ... otherwise` giúp thay một kết quả lỗi bằng giá trị dự phòng, còn `try` không có `otherwise` trả về record để bạn kiểm tra `HasError`, `Value` hoặc `Error`. Hãy phân biệt lỗi với null và số 0, giữ dữ liệu gốc cùng lý do ngoại lệ, chỉ thay thế theo quy tắc nghiệp vụ và đối soát số dòng/tổng trước khi đưa dữ liệu vào báo cáo BI.
