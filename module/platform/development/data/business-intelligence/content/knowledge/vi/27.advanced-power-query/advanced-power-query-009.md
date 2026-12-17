# Mở rộng list và record lồng nhau mà không làm sai mức chi tiết

## 1. Vì sao mở rộng dữ liệu lồng nhau dễ làm sai báo cáo?

Một nguồn đơn hàng có thể trả về mỗi đơn dưới dạng một record chứa thông tin khách hàng, một list các dòng sản phẩm và một list nhãn phân loại. Power Query có thể mở rộng những cấu trúc này thành các cột và hàng để lập mô hình phân tích. Tuy nhiên, mỗi thao tác mở rộng có thể thay đổi số hàng và **grain** của bảng.

Ví dụ, đơn O101 có hai dòng sản phẩm và hai nhãn. Nếu mở rộng cả list sản phẩm lẫn list nhãn trong cùng một bảng, mỗi sản phẩm sẽ kết hợp với mỗi nhãn. Kết quả có bốn hàng cho một đơn; doanh thu dòng hàng bị lặp hai lần. Nếu tiếp tục cộng doanh thu, báo cáo có thể tăng gấp đôi mà không có lỗi kỹ thuật nào xuất hiện.

Trong chương **Power Query nâng cao** của module **BUSINESS_INTELLIGENCE**, bài này tập trung vào cách mở rộng record và list có kiểm soát. Mục tiêu là chuyển dữ liệu lồng nhau thành các bảng có grain rõ ràng, bảo toàn khóa, tính tổng đúng và tạo mô hình có thể phân tích theo sản phẩm hoặc nhãn.

Sau bài học, bạn có thể:

- Phân biệt Table.ExpandRecordColumn và Table.ExpandListColumn.
- Nhận biết khi nào mở rộng chỉ tạo thêm cột và khi nào làm tăng số hàng.
- Xác định grain của bảng đơn hàng, dòng sản phẩm và nhãn.
- Tạo bảng Orders, OrderLines và OrderTags mà không nhân bản doanh thu.
- Xử lý list rỗng, null, record thiếu trường và khóa trùng.
- Đối soát số hàng, số khóa và tổng doanh thu trước khi tải dữ liệu.

## 2. Record và list trong Power Query M

Trong M, hai cấu trúc thường gặp khi đọc JSON, API hoặc dữ liệu lồng trong một cột:

| Cấu trúc | Ý nghĩa | Ví dụ |
|---|---|---|
| **Record** | Một tập trường có tên và giá trị | [CustomerID = "C01", Segment = "Retail"] |
| **List** | Một dãy giá trị có thứ tự; mỗi phần tử có thể là scalar, record hoặc list khác | { "VIP", "ONLINE" } hoặc {[SKU="P01"], [SKU="P02"]} |

Một bảng có thể chứa cột Customer kiểu record và cột Lines kiểu list. Khi xem preview, Power Query hiển thị giá trị dạng **Record** hoặc **List** trong từng ô. Đó là dữ liệu lồng nhau, chưa phải các cột/hàng phẳng để phân tích trực tiếp.

### 2.1. Mở rộng record thành cột

Ví dụ cột Customer chứa:

~~~powerquery
[CustomerID = "C01", Segment = "Retail", City = "Ha Noi"]
~~~

Dùng Table.ExpandRecordColumn để tạo các cột CustomerID, Segment, City. Mỗi hàng nguồn vẫn tương ứng một hàng đầu ra, miễn là thao tác chỉ mở rộng record:

~~~powerquery
ExpandedCustomer =
    Table.ExpandRecordColumn(
        Source,
        "Customer",
        {"CustomerID", "Segment", "City"},
        {"CustomerID", "CustomerSegment", "CustomerCity"}
    )
~~~

Record không tạo thêm hàng vì mỗi ô record cung cấp các giá trị cho những cột mới của chính hàng đó. Tên cột đầu ra được đặt riêng để tránh trùng với tên trường đã có.

### 2.2. Mở rộng list thành nhiều hàng

Ví dụ cột Lines chứa hai record:

~~~powerquery
{
    [LineID = 1, SKU = "P01", Qty = 2],
    [LineID = 2, SKU = "P02", Qty = 1]
}
~~~

Dùng Table.ExpandListColumn để tạo một hàng cho mỗi phần tử list:

~~~powerquery
ExpandedLines =
    Table.ExpandListColumn(
        Source,
        "Lines"
    )
~~~

Các cột khác của hàng nguồn, như OrderID hoặc OrderDate, được lặp lại cho mỗi phần tử. Nếu một đơn có ba dòng hàng, sau bước này đơn đó xuất hiện ba hàng. Grain đã chuyển từ **một hàng mỗi đơn** sang **một hàng mỗi dòng sản phẩm**.

Nếu list chứa record, cần thêm bước Table.ExpandRecordColumn trên cột Lines để lấy LineID, SKU, Qty và các trường khác thành cột.

### 2.3. Hai thao tác, hai tác động khác nhau

| Thao tác | Tác động lên số hàng | Tác động lên số cột | Grain |
|---|---|---|---|
| Table.ExpandRecordColumn | Thông thường giữ nguyên | Tăng theo các trường được chọn | Giữ grain của hàng nguồn |
| Table.ExpandListColumn | Tăng theo số phần tử list; list rỗng có thể làm hàng không còn trong kết quả mở rộng | Thêm cột list đã mở rộng | Chuyển sang grain của phần tử list |
| Expand list rồi expand record | Tăng theo số phần tử; record trở thành cột | Tăng theo trường record | Một hàng mỗi phần tử record |

Đừng đánh giá thao tác chỉ bằng việc preview có còn lỗi hay không. Sau mỗi lần expand list, hãy đếm hàng và kiểm tra khóa để xác nhận grain mới đúng như dự định.

## 3. Bộ dữ liệu thực hành

Tạo một Blank Query trong Power Query Editor, mở **Advanced Editor** và đặt tên qOrdersNested. M code sau tạo bốn đơn hàng giả định có record khách hàng, list dòng hàng và list nhãn:

~~~powerquery
let
    Source =
        #table(
            {
                "OrderID",
                "OrderDate",
                "Customer",
                "Lines",
                "Tags"
            },
            {
                {
                    "O101",
                    #date(2026, 6, 1),
                    [CustomerID = "C01", Segment = "Retail", City = "Ha Noi"],
                    {
                        [LineID = 1, SKU = "P01", Qty = 2, UnitPrice = 100000],
                        [LineID = 2, SKU = "P02", Qty = 1, UnitPrice = 200000]
                    },
                    {"VIP", "ONLINE"}
                },
                {
                    "O102",
                    #date(2026, 6, 2),
                    [CustomerID = "C02", Segment = "Business", City = "Da Nang"],
                    {
                        [LineID = 1, SKU = "P03", Qty = 3, UnitPrice = 50000]
                    },
                    {"PROMO"}
                },
                {
                    "O103",
                    #date(2026, 6, 3),
                    [CustomerID = "C01", Segment = "Retail", City = "Ha Noi"],
                    {
                        [LineID = 1, SKU = "P01", Qty = 1, UnitPrice = 100000]
                    },
                    {}
                },
                {
                    "O104",
                    #date(2026, 6, 4),
                    [CustomerID = "C03", Segment = "Retail", City = "Can Tho"],
                    {},
                    {"VIP", "PROMO"}
                }
            }
        )
in
    Source
~~~

Trong ví dụ:

- O101 có **2 dòng hàng** và **2 nhãn**.
- O102 có **1 dòng hàng** và **1 nhãn**.
- O103 có **1 dòng hàng** và **0 nhãn**.
- O104 có **0 dòng hàng** và **2 nhãn**.

Tổng số đơn là **4**; tổng số dòng hàng là **4**; tổng số quan hệ đơn-nhãn là **5**. Đơn O104 vẫn là một đơn hợp lệ dù chưa có dòng hàng. Đây là ca quan trọng để kiểm tra việc mở rộng list rỗng.

### 3.1. Tính tổng dòng hàng chuẩn để đối soát

| OrderID | LineID | SKU | Qty | UnitPrice (VND) | LineAmount (VND) |
|---|---:|---|---:|---:|---:|
| O101 | 1 | P01 | 2 | 100.000 | 200.000 |
| O101 | 2 | P02 | 1 | 200.000 | 200.000 |
| O102 | 1 | P03 | 3 | 50.000 | 150.000 |
| O103 | 1 | P01 | 1 | 100.000 | 100.000 |
| **Tổng** | **4 dòng** | | | | **650.000** |

Doanh thu dòng hàng chuẩn là **650.000 VND**. O104 không có dòng hàng nên không đóng góp vào tổng này. Không được nhân thêm doanh thu chỉ vì một đơn có nhiều nhãn.

## 4. Mở rộng Customer record mà vẫn giữ grain đơn hàng

Tạo Blank Query tên qOrdersCustomer. Dùng qOrdersNested làm nguồn và mở rộng ba trường trong Customer:

~~~powerquery
let
    Source = qOrdersNested,
    InvalidCustomerRows =
        Table.SelectRows(
            Source,
            each
                if not Value.Is([Customer], type record) then
                    true
                else
                    not Record.HasFields(
                        [Customer],
                        {"CustomerID", "Segment", "City"}
                    )
        ),

    CheckedCustomers =
        if Table.RowCount(InvalidCustomerRows) > 0 then
            error Error.Record(
                "Data.InvalidCustomerRecord",
                "Customer phải là một record.",
                [InvalidRows = Table.RowCount(InvalidCustomerRows)]
            )
        else
            Source,

    ExpandedCustomer =
        Table.ExpandRecordColumn(
            CheckedCustomers,
            "Customer",
            {"CustomerID", "Segment", "City"},
            {"CustomerID", "CustomerSegment", "CustomerCity"}
        )
in
    ExpandedCustomer
~~~

Kết quả vẫn có **4 hàng**, tương ứng O101–O104. Thêm ba cột CustomerID, CustomerSegment và CustomerCity; OrderID vẫn duy nhất. Nếu số hàng thay đổi sau bước mở rộng record, hãy kiểm tra xem query có vô tình chứa thêm bước lọc, loại lỗi hoặc mở rộng list hay không.

### 4.1. Record null hoặc thiếu trường

Nguồn thực tế có thể trả Customer = null, hoặc record thiếu CustomerID. Không nên mặc định mọi record có cùng cấu trúc. Có thể kiểm tra các trường bắt buộc trước khi expand:

~~~powerquery
CustomerShapeIssues =
    Table.SelectRows(
        Source,
        each
            if not Value.Is([Customer], type record) then
                true
            else
                not Record.HasFields(
                    [Customer],
                    {"CustomerID", "Segment", "City"}
                )
    )
~~~

Nếu CustomerShapeIssues có dòng, hãy quyết định theo quy tắc nghiệp vụ: dừng refresh, đưa dòng sang bảng ngoại lệ, hoặc cho phép một số trường optional. Trường bắt buộc như CustomerID cần được kiểm tra rõ ràng; đừng để việc expand thất bại ở giữa refresh mà không biết record nào sai.

Nếu City là optional, có thể thêm trường mặc định khi record chưa có City:

~~~powerquery
CustomerNormalized =
    Table.TransformColumns(
        Source,
        {
            {
                "Customer",
                each
                    if Value.Is(_, type record) then
                        if Record.HasFields(_, "City") then
                            _
                        else
                            Record.AddField(_, "City", null)
                    else
                        _,
                type any
            }
        }
    )
~~~

Đoạn này chỉ minh họa chuẩn hóa một trường optional; nhánh kiểm tra giúp không thêm City lần thứ hai nếu trường đã tồn tại. Với schema phức tạp, nên viết hàm chuẩn hóa record có kiểm tra từng trường và kiểu dữ liệu trước khi expand.

## 5. Mở rộng Lines list thành bảng chi tiết

Tạo Blank Query tên qOrderLines. Đây là bảng có grain **một hàng cho mỗi dòng sản phẩm trong đơn**. Giữ OrderID làm khóa ngoại để truy về bảng Orders.

~~~powerquery
let
    Source = qOrdersNested,
    InvalidLineLists =
        Table.SelectRows(
            Source,
            each not Value.Is([Lines], type list)
        ),
    CheckedSource =
        if Table.RowCount(InvalidLineLists) > 0 then
            error Error.Record(
                "Data.InvalidLinesList",
                "Lines phải là list; dùng list rỗng nếu đơn chưa có dòng hàng.",
                [InvalidRows = Table.RowCount(InvalidLineLists)]
            )
        else
            Source,
    InvalidLineItems =
        Table.SelectRows(
            CheckedSource,
            each
                List.AnyTrue(
                    List.Transform(
                        [Lines],
                        (line) =>
                            if not Value.Is(line, type record) then
                                true
                            else
                                not Record.HasFields(
                                    line,
                                    {"LineID", "SKU", "Qty", "UnitPrice"}
                                )
                    )
                )
        ),
    CheckedLineItems =
        if Table.RowCount(InvalidLineItems) > 0 then
            error "Lines chứa phần tử không phải record hoặc thiếu trường bắt buộc."
        else
            CheckedSource,
    InvalidLineValues =
        Table.SelectRows(
            CheckedLineItems,
            each
                List.AnyTrue(
                    List.Transform(
                        [Lines],
                        (line) =>
                            if not Value.Is(line[LineID], type number) then
                                true
                            else if not Value.Is(line[Qty], type number) then
                                true
                            else if not Value.Is(line[UnitPrice], type number) then
                                true
                            else
                                line[Qty] <= 0 or
                                Number.RoundDown(line[Qty]) <> line[Qty] or
                                line[UnitPrice] < 0 or
                                Number.RoundDown(line[LineID]) <> line[LineID]
                    )
                )
        ),
    CheckedLineValues =
        if Table.RowCount(InvalidLineValues) > 0 then
            error "Qty phải là số nguyên dương; UnitPrice không âm; LineID là số nguyên."
        else
            CheckedLineItems,
    Selected =
        Table.SelectColumns(
            CheckedLineValues,
            {"OrderID", "Lines"}
        ),
    ExpandedList =
        Table.ExpandListColumn(
            Selected,
            "Lines"
        ),
    ExpandedLineRecord =
        Table.ExpandRecordColumn(
            ExpandedList,
            "Lines",
            {"LineID", "SKU", "Qty", "UnitPrice"},
            {"LineID", "SKU", "Qty", "UnitPrice"}
        ),
    Typed =
        Table.TransformColumnTypes(
            ExpandedLineRecord,
            {
                {"OrderID", type text},
                {"LineID", Int64.Type},
                {"SKU", type text},
                {"Qty", Int64.Type},
                {"UnitPrice", type number}
            },
            "vi-VN"
        ),
    WithLineAmount =
        Table.AddColumn(
            Typed,
            "LineAmount",
            each [Qty] * [UnitPrice],
            type number
        )
in
    WithLineAmount
~~~

Kết quả qOrderLines có bốn hàng:

| OrderID | LineID | SKU | Qty | UnitPrice | LineAmount |
|---|---:|---|---:|---:|---:|
| O101 | 1 | P01 | 2 | 100.000 | 200.000 |
| O101 | 2 | P02 | 1 | 200.000 | 200.000 |
| O102 | 1 | P03 | 3 | 50.000 | 150.000 |
| O103 | 1 | P01 | 1 | 100.000 | 100.000 |

O104 có Lines = list rỗng nên không tạo dòng trong qOrderLines. Đây là hành vi đúng với grain dòng sản phẩm: đơn chưa có dòng hàng thì không có dòng chi tiết để phân tích.

### 5.1. Vì sao phải kiểm tra list trước khi expand?

- **List hợp lệ, có phần tử:** tạo một hàng cho mỗi phần tử.
- **List rỗng:** không có phần tử để tạo hàng; đơn có thể biến mất khỏi bảng chi tiết.
- **Null hoặc scalar:** không phải list; cần phân loại rõ, không âm thầm biến thành list rỗng.
- **List chứa phần tử không phải record:** bước ExpandRecordColumn có thể lỗi; cần kiểm tra từng phần tử hoặc chuẩn hóa schema.

Nếu cần giữ các đơn không có dòng hàng trong báo cáo đơn hàng, hãy giữ chúng ở qOrders. Không dùng qOrderLines làm bảng đếm số đơn; bảng chi tiết chỉ chứa đơn có ít nhất một dòng hàng.

### 5.2. Kiểm tra record trong list và trường bắt buộc

Trước khi mở rộng, có thể kiểm tra list có phần tử nào không phải record hoặc thiếu trường:

~~~powerquery
InvalidLineItems =
    Table.SelectRows(
        CheckedSource,
        each
            List.AnyTrue(
                List.Transform(
                    [Lines],
                    (line) =>
                        if not Value.Is(line, type record) then
                            true
                        else
                            not Record.HasFields(
                                line,
                                {"LineID", "SKU", "Qty", "UnitPrice"}
                            )
                )
            )
    )
~~~

Sau đó kiểm tra kiểu và miền giá trị: Qty phải là số nguyên lớn hơn 0, UnitPrice là số không âm, LineID duy nhất trong phạm vi OrderID. Khóa dòng có thể là cặp OrderID + LineID.

## 6. Không mở rộng hai list độc lập trên cùng một bảng chi tiết

O101 có hai Lines và hai Tags. Nếu lần lượt expand cả hai list trên cùng một bảng:

~~~powerquery
ExpandedLines =
    Table.ExpandListColumn(
        qOrdersNested,
        "Lines"
    ),
ExpandedLineRecords =
    Table.ExpandRecordColumn(
        ExpandedLines,
        "Lines",
        {"LineID", "SKU", "Qty", "UnitPrice"},
        {"LineID", "SKU", "Qty", "UnitPrice"}
    ),
WithLineAmount =
    Table.AddColumn(
        ExpandedLineRecords,
        "LineAmount",
        each [Qty] * [UnitPrice],
        type number
    ),
ExpandedBoth =
    Table.ExpandListColumn(
        WithLineAmount,
        "Tags"
    )
~~~

hai dòng sản phẩm của O101 sẽ kết hợp với cả hai nhãn. Kết quả O101 có **2 × 2 = 4 hàng**:

| OrderID | LineID | SKU | LineAmount | Tag |
|---|---:|---|---:|---|
| O101 | 1 | P01 | 200.000 | VIP |
| O101 | 1 | P01 | 200.000 | ONLINE |
| O101 | 2 | P02 | 200.000 | VIP |
| O101 | 2 | P02 | 200.000 | ONLINE |

Doanh thu O101 là 400.000 VND nhưng bảng sau khi mở rộng có tổng 800.000 VND. Tổng LineAmount của bảng kết hợp trên toàn fixture là **950.000 VND** (800.000 của O101 cộng 150.000 của O102), trong khi tổng đúng của bốn dòng hàng là **650.000 VND**. O103 có Lines nhưng Tags rỗng nên mất 100.000 VND khỏi bảng; O104 có Tags nhưng Lines rỗng nên cũng không xuất hiện. Khi mở rộng cả hai list, các hàng có list rỗng không còn cặp phần tử để tạo ra. Kết quả vừa nhân bản doanh thu O101, vừa làm mất đơn khỏi một số phân tích.

### 6.1. Tác động nhân bản theo số phần tử

Với mỗi đơn i có Li dòng hàng và Ti nhãn, số hàng sau khi mở rộng liên tiếp hai list là Li × Ti. Mỗi LineAmount bị lặp Ti lần; mỗi nhãn bị lặp Li lần. Nếu có list rỗng, tích bằng 0 và đơn không tạo hàng trong kết quả mở rộng.

| Đơn | Số Lines | Số Tags | Số hàng sau khi expand cả hai |
|---|---:|---:|---:|
| O101 | 2 | 2 | 4 |
| O102 | 1 | 1 | 1 |
| O103 | 1 | 0 | 0 |
| O104 | 0 | 2 | 0 |
| **Tổng** | **4** | **5** | **5** |

Không dùng tổng từ bảng kết hợp này để tính doanh thu dòng hàng. Nếu nghiệp vụ thật sự cần phân tích từng tổ hợp dòng hàng-nhãn, hãy xác định đó là một bảng fact ở grain **một dòng hàng × một nhãn** và chấp nhận rõ phép nhân bản đó; các measure doanh thu phải được thiết kế riêng để không cộng lặp.

## 7. Tách Orders, OrderLines và OrderTags theo đúng grain

Một thiết kế dễ kiểm soát là tạo các query tham chiếu chung qOrdersNested, mỗi query chỉ mở rộng list cần thiết cho grain đích:

| Query | Grain | Khóa | Mục đích |
|---|---|---|---|
| **qOrders** | Một hàng mỗi đơn | OrderID | Thuộc tính đơn, khách hàng và chỉ tiêu ở cấp đơn. |
| **qOrderLines** | Một hàng mỗi dòng sản phẩm | OrderID + LineID | Số lượng, đơn giá, doanh thu dòng và phân tích SKU. |
| **qOrderTags** | Một hàng mỗi quan hệ đơn-nhãn | OrderID + Tag | Phân tích đơn theo nhãn, không lặp doanh thu dòng. |

### 7.1. Bảng Orders giữ nguyên một hàng mỗi đơn

Tạo query qOrders:

~~~powerquery
let
    Source = qOrdersCustomer,
    WithLineRevenue =
        Table.AddColumn(
            Source,
            "OrderLineRevenue",
            each
                let
                    Amounts =
                        List.Transform(
                            [Lines],
                            (line) => line[Qty] * line[UnitPrice]
                        ),
                    Total = List.Sum(Amounts)
                in
                    if Total = null then 0 else Total,
            type number
        ),
    WithLineCount =
        Table.AddColumn(
            WithLineRevenue,
            "LineCount",
            each List.Count([Lines]),
            Int64.Type
        ),
    WithTagSummary =
        Table.AddColumn(
            WithLineCount,
            "TagSummary",
            each Text.Combine([Tags], ", "),
            type text
        ),
    Orders =
        Table.RemoveColumns(
            WithTagSummary,
            {"Lines", "Tags"}
        )
in
    Orders
~~~

qOrders vẫn có **4 hàng**. OrderLineRevenue lần lượt là O101 = 400.000, O102 = 150.000, O103 = 100.000 và O104 = 0 VND. Tổng OrderLineRevenue = **650.000 VND**. O104 vẫn tồn tại với LineCount = 0.

Đoạn code giả định Lines và Tags luôn là list hợp lệ, Customer luôn là record đúng schema như fixture. Khi dùng nguồn thật, hãy áp dụng bước kiểm tra container và trường bắt buộc ở mục 4–5 trước khi tính hoặc mở rộng.

### 7.2. Bảng OrderLines chỉ mở rộng Lines

qOrderLines dùng code ở mục 5. Nó không mang Tags sang bảng dòng hàng, nên mỗi LineAmount chỉ xuất hiện một lần. Tổng LineAmount được đối soát với tổng OrderLineRevenue trong qOrders:

| Kiểm tra | Kết quả |
|---|---:|
| Số dòng qOrderLines | **4** |
| Số khóa ghép OrderID + LineID duy nhất | **4** |
| Tổng LineAmount | **650.000 VND** |
| Tổng OrderLineRevenue trong qOrders | **650.000 VND** |
| Chênh lệch | **0 VND** |

### 7.3. Bảng OrderTags chỉ mở rộng Tags

Tạo query qOrderTags:

~~~powerquery
let
    Source = qOrdersNested,
    InvalidTagLists =
        Table.SelectRows(
            Source,
            each not Value.Is([Tags], type list)
        ),
    CheckedSource =
        if Table.RowCount(InvalidTagLists) > 0 then
            error "Tags phải là list; dùng list rỗng nếu đơn không có nhãn."
        else
            Source,
    Selected =
        Table.SelectColumns(
            CheckedSource,
            {"OrderID", "Tags"}
        ),
    ExpandedTags =
        Table.ExpandListColumn(
            Selected,
            "Tags"
        ),
    Renamed =
        Table.RenameColumns(
            ExpandedTags,
            {{"Tags", "Tag"}}
        )
in
    Renamed
~~~

qOrderTags có **5 hàng**: O101-VIP, O101-ONLINE, O102-PROMO, O104-VIP, O104-PROMO. O103 không có tag nên không xuất hiện trong bảng quan hệ; O104 vẫn xuất hiện vì có hai tag dù không có dòng sản phẩm.

### 7.4. Mô hình dữ liệu sau khi tách

~~~mermaid
erDiagram
    Orders ||--o{ OrderLines : "OrderID"
    Orders ||--o{ OrderTags : "OrderID"
    Orders {
        string OrderID PK
        date OrderDate
        string CustomerID
        number OrderLineRevenue
    }
    OrderLines {
        string OrderID FK
        number LineID
        string SKU
        number Qty
        number UnitPrice
        number LineAmount
    }
    OrderTags {
        string OrderID FK
        string Tag
    }
~~~

Trong Power BI Model view, tạo quan hệ một-nhiều từ Orders[OrderID] tới OrderLines[OrderID] và Orders[OrderID] tới OrderTags[OrderID]. Đảm bảo OrderID duy nhất trong Orders; phía nhiều có thể lặp. Nếu phân tích theo Tag, có thể tạo thêm DimTag với mỗi Tag một lần và quan hệ tới OrderTags. Thiết kế hướng lọc cần được kiểm tra để tránh đường lọc mơ hồ; không nối hai bảng detail trực tiếp với nhau chỉ vì chúng cùng có OrderID.

Measure doanh thu dòng hàng nên tính trên OrderLines:

~~~dax
Line Revenue =
SUM ( OrderLines[LineAmount] )
~~~

Measure số đơn nên đếm trên bảng Orders:

~~~dax
Order Count =
COUNTROWS ( Orders )
~~~

Không dùng SUM(OrderLineRevenue) từ một bảng đã mở rộng theo Tag; tổng ở bảng detail đã có grain khác.

## 8. Giữ đơn hàng không có dòng chi tiết

Một lỗi thiết kế phổ biến là dùng bảng đã expand Lines làm nguồn duy nhất cho mọi báo cáo. Khi đó O104 bị mất vì Lines là list rỗng. Nếu quản lý muốn xem cả đơn chưa có dòng sản phẩm, cần giữ bảng Orders ở grain đơn hàng và nối tổng hợp dòng hàng bằng **Left Outer Join**.

Tạo query qOrderLineTotals:

~~~powerquery
let
    Source = qOrderLines,
    Grouped =
        Table.Group(
            Source,
            {"OrderID"},
            {
                {
                    "FactLineRevenue",
                    each List.Sum([LineAmount]),
                    type number
                },
                {
                    "FactLineCount",
                    each Table.RowCount(_),
                    Int64.Type
                }
            }
        )
in
    Grouped
~~~

Nối kết quả vào bảng Orders:

~~~powerquery
let
    Orders = qOrders,
    Merged =
        Table.NestedJoin(
            Orders,
            {"OrderID"},
            qOrderLineTotals,
            {"OrderID"},
            "LineTotals",
            JoinKind.LeftOuter
        ),
    Expanded =
        Table.ExpandTableColumn(
            Merged,
            "LineTotals",
            {"FactLineRevenue", "FactLineCount"},
            {"FactLineRevenue", "FactLineCount"}
        ),
    NullsToZero =
        Table.TransformColumns(
            Expanded,
            {
                {
                    "FactLineRevenue",
                    each if _ = null then 0 else _,
                    type number
                },
                {
                    "FactLineCount",
                    each if _ = null then 0 else _,
                    Int64.Type
                }
            }
        )
in
    NullsToZero
~~~

Sau phép nối, qOrders vẫn có **4 hàng**. O104 có FactLineRevenue = 0 và FactLineCount = 0. Ba đơn còn lại lần lượt có 400.000, 150.000 và 100.000 VND. Tổng FactLineRevenue vẫn là **650.000 VND**.

Left Outer Join giữ mọi đơn bên trái; nếu không có dòng tương ứng trong bảng tổng hợp, các cột bên phải là null. Chuyển null thành 0 chỉ phù hợp ở đây vì nghiệp vụ đã xác định “không có dòng hàng” tương đương doanh thu dòng hàng bằng 0. Không áp dụng mặc định này cho trường hợp dữ liệu bị lỗi hoặc chưa tải đủ.

## 9. Kiểm soát grain và đối soát sau mỗi lần mở rộng

Trước khi tải bảng vào Excel hoặc mô hình Power BI, hãy ghi lại các kiểm soát tối thiểu:

| Bảng | Grain | Số hàng kỳ vọng | Khóa duy nhất cần kiểm tra |
|---|---|---:|---|
| qOrdersNested | Một hàng mỗi đơn | 4 | OrderID |
| qOrders | Một hàng mỗi đơn | 4 | OrderID |
| qOrderLines | Một hàng mỗi dòng sản phẩm | 4 | OrderID + LineID |
| qOrderTags | Một hàng mỗi quan hệ đơn-nhãn | 5 | OrderID + Tag |
| qOrderLineTotals | Một hàng mỗi đơn có dòng hàng | 3 | OrderID |

### 9.1. Kiểm tra số lượng khóa trùng

Trước khi kiểm tra trùng, hãy phát hiện khóa null hoặc rỗng. Group By một khóa null duy nhất có thể trả về nhóm chỉ có một hàng; vì vậy kiểm tra duplicate không thay thế kiểm tra missing key:

~~~powerquery
MissingOrderKeys =
    Table.SelectRows(
        qOrders,
        each [OrderID] = null or Text.Trim([OrderID]) = ""
    )
~~~

Áp dụng cùng quy tắc cho OrderID/LineID trong qOrderLines và OrderID/Tag trong qOrderTags. Sau khi khóa bắt buộc đã có giá trị, với bảng qOrders, Group By OrderID và đếm số hàng. Mọi OrderID phải có Count = 1:

~~~powerquery
let
    Grouped =
        Table.Group(
            qOrders,
            {"OrderID"},
            {{"RowCount", each Table.RowCount(_), Int64.Type}}
        ),
    Duplicates =
        Table.SelectRows(
            Grouped,
            each [RowCount] <> 1
        )
in
    Duplicates
~~~

Với qOrderLines, khóa phải là cặp OrderID + LineID:

~~~powerquery
let
    Grouped =
        Table.Group(
            qOrderLines,
            {"OrderID", "LineID"},
            {{"RowCount", each Table.RowCount(_), Int64.Type}}
        ),
    DuplicateLineKeys =
        Table.SelectRows(
            Grouped,
            each [RowCount] <> 1
        )
in
    DuplicateLineKeys
~~~

Với qOrderTags, kiểm tra khóa OrderID + Tag để mỗi nhãn chỉ xuất hiện một lần trong một đơn:

~~~powerquery
let
    Grouped =
        Table.Group(
            qOrderTags,
            {"OrderID", "Tag"},
            {{"RowCount", each Table.RowCount(_), Int64.Type}}
        ),
    DuplicateOrderTags =
        Table.SelectRows(
            Grouped,
            each [RowCount] <> 1
        )
in
    DuplicateOrderTags
~~~

Ba query kiểm tra phải trả về **0 hàng**. Nếu có hàng, dừng tải hoặc chuyển ngoại lệ cho người quản lý nguồn; không tự xóa duplicate bằng Remove Duplicates trước khi xác định nguyên nhân.

### 9.2. Đối soát tổng doanh thu

So sánh hai cách tính độc lập:

1. Tính OrderLineRevenue từ list Lines ngay trong qOrders.
2. Tính LineAmount trên qOrderLines, sau đó Group By OrderID và cộng.

Các tổng phải khớp:

| Kiểm soát | Kết quả |
|---|---:|
| Tổng OrderLineRevenue từ Orders | **650.000 VND** |
| Tổng LineAmount từ OrderLines | **650.000 VND** |
| Chênh lệch | **0 VND** |
| Số đơn Orders | **4** |
| Số đơn có ít nhất một dòng hàng | **3** |
| Số dòng sản phẩm | **4** |
| Số quan hệ đơn-nhãn | **5** |

Nếu hai tổng lệch nhau, kiểm tra null, phần tử list không hợp lệ, trường Qty/UnitPrice thiếu, dòng bị mất do list rỗng hoặc thao tác expand list độc lập.

### 9.3. Đếm hàng trước và sau expand

Có thể thêm bước tạm thời:

~~~powerquery
RowCountBefore = Table.RowCount(Source),
RowCountAfter = Table.RowCount(ExpandedLines)
~~~

Không kỳ vọng hai số bằng nhau sau khi expand list. So sánh số hàng thực tế với tổng số phần tử trong các list hợp lệ:

~~~powerquery
ExpectedLineRows =
    List.Sum(
        List.Transform(
            Source[Lines],
            each List.Count(_)
        )
    )
~~~

Với fixture, ExpectedLineRows = **4** và RowCountAfter của qOrderLines phải bằng **4**. Nếu chênh lệch, kiểm tra phần tử sai kiểu, bước lọc hoặc list đã bị biến đổi trước expand.

## 10. Những tình huống lồng nhau thường gặp

### 10.1. List chứa scalar

Tags là list text như {"VIP", "ONLINE"}. Sau Table.ExpandListColumn, cột Tag là text; không cần ExpandRecordColumn:

~~~powerquery
TagsAsRows =
    Table.ExpandListColumn(
        Table.SelectColumns(qOrdersNested, {"OrderID", "Tags"}),
        "Tags"
    )
~~~

### 10.2. Record chứa list lồng nhau

Một record có thể chứa trường Addresses là list. Trước tiên mở rộng record thành cột Addresses, sau đó mở rộng list địa chỉ thành hàng. Mỗi lần mở rộng cần xác định grain mới: một hàng mỗi đơn hay một hàng mỗi địa chỉ của khách hàng. Nếu địa chỉ thuộc Customer, nên cân nhắc bảng CustomerAddress riêng với khóa CustomerID + AddressID.

### 10.3. List chứa list

Nếu một list chứa các list con, có thể cần hai lần Table.ExpandListColumn. Sau mỗi lần, số hàng có thể tăng theo số phần tử con. Hãy đặt tên cột theo ý nghĩa nghiệp vụ trước khi expand, rồi kiểm tra khóa của grain cuối cùng.

### 10.4. Record có trường optional hoặc schema thay đổi

API có thể trả record có City ở một số dòng và thiếu City ở dòng khác. Hãy xác định trường bắt buộc và optional:

- Trường bắt buộc thiếu: tạo lỗi hoặc dòng ngoại lệ.
- Trường optional thiếu: chuẩn hóa thành null theo quy ước.
- Trường đổi kiểu: phân loại và kiểm tra, không âm thầm ép kiểu sai.
- Trường mới xuất hiện: chỉ đưa vào mô hình sau khi đánh giá ý nghĩa và tác động.

Nếu nguồn thay đổi schema thường xuyên, nên có bước chuẩn hóa record/list riêng để những query phía sau dùng cùng một cấu trúc.

## 11. Hiệu năng và khả năng bảo trì

- **Chỉ giữ cột cần thiết trước khi expand:** giảm dữ liệu phải lặp lại khi list tạo nhiều hàng.
- **Lọc sớm khi an toàn:** nếu chỉ phân tích kỳ tháng 6, lọc đơn theo ngày trước khi expand Lines; bảo đảm điều kiện lọc không phụ thuộc trường ở phần tử list.
- **Tách query tham chiếu:** tạo qOrdersNested làm staging, rồi reference thành qOrders, qOrderLines và qOrderTags. Tránh copy/paste logic nguồn ở nhiều query.
- **Đọc list một lần theo đúng grain:** không expand cùng list lặp lại nhiều lần nếu có thể reference một query đã chuẩn hóa.
- **Kiểm soát số hàng:** theo dõi row count trước/sau expand để phát hiện bùng nổ dữ liệu.
- **Đặt tên cột rõ:** dùng CustomerCity, LineAmount, Tag thay cho tên chung như City1 hoặc Value.
- **Tắt load cho staging nếu phù hợp:** qOrdersNested có thể chỉ là query trung gian, không cần load vào worksheet/model.
- **Không xóa duplicate mù quáng:** Remove Duplicates có thể che lỗi khóa hoặc làm mất giao dịch hợp lệ.

Query folding phụ thuộc nguồn và connector. Với file Excel/JSON, thường không có cùng khả năng đẩy phép biến đổi về máy chủ như nguồn SQL. Nếu nguồn hỗ trợ folding, hãy kiểm tra View Native Query sau các bước lọc và biến đổi; đừng mặc định expand list có thể được đẩy về nguồn.

## 12. Quy trình thực hành và kiểm thử

Thực hiện theo thứ tự:

1. Tạo qOrdersNested từ fixture ở mục 3.
2. Mở Customer bằng Table.ExpandRecordColumn và xác nhận số hàng vẫn là 4.
3. Tạo qOrderLines bằng cách expand Lines rồi expand record; xác nhận 4 dòng và tổng LineAmount 650.000 VND.
4. Tạo qOrderTags bằng cách expand Tags; xác nhận 5 quan hệ đơn-nhãn.
5. Tạo thử query mở rộng cả Lines và Tags trên cùng bảng. Xác nhận O101 thành 4 hàng và tổng LineAmount của bảng kết hợp bị nhân lên.
6. Tạo qOrders và qOrderLineTotals; Left Outer Join để giữ O104 với doanh thu dòng hàng bằng 0.
7. Chạy kiểm tra khóa và đối soát tổng trước khi load.

### 12.1. Ma trận kiểm thử

| Test | Hành động | Kết quả mong đợi |
|---|---|---|
| T01 — Expand record | Mở Customer | 4 hàng, OrderID vẫn duy nhất. |
| T02 — Expand Lines | Mở Lines rồi record | 4 hàng, grain OrderID + LineID. |
| T03 — Empty Lines | Quan sát O104 | Không có dòng trong qOrderLines; vẫn còn trong qOrders. |
| T04 — Expand Tags | Mở Tags riêng | 5 hàng quan hệ đơn-nhãn. |
| T05 — Cross product | Expand Lines và Tags trên cùng bảng | O101 có 4 hàng; doanh thu O101 bị lặp. |
| T06 — Line amount | Tính Qty × UnitPrice | Tổng 650.000 VND. |
| T07 — Order aggregate | Tính LineRevenue theo đơn | O101 400.000; O102 150.000; O103 100.000; O104 0. |
| T08 — Left join | Nối tổng dòng hàng vào Orders | Vẫn 4 đơn; O104 có tổng 0. |
| T09 — Duplicate line key | Tạo LineID trùng trong cùng OrderID | Query kiểm tra trả dòng lỗi. |
| T10 — Missing nested field | Xóa SKU khỏi một record Lines | Validation phát hiện thiếu trường bắt buộc trước expand. |
| T11 — Invalid container | Đổi Lines từ list thành text | Query dừng với lỗi Lines không phải list. |
| T12 — Reconcile | So tổng Orders và OrderLines | Cả hai 650.000 VND; chênh lệch 0. |

## 13. Bài tập thực hành

Dùng bốn đơn O101–O104 ở mục 3. Grain nguồn là một hàng mỗi đơn; Lines là list record, Tags là list text, Customer là record. Không cộng thêm dữ liệu ngoài fixture trừ khi đề yêu cầu.

**Yêu cầu:**

1. Giải thích sự khác nhau giữa Table.ExpandRecordColumn và Table.ExpandListColumn.
2. Sau khi mở rộng Customer, số hàng qOrdersNested thay đổi thế nào? Vì sao?
3. Tính LineAmount của bốn dòng hàng và tổng doanh thu dòng hàng.
4. O104 có Lines rỗng. O104 có còn trong qOrderLines không? Có còn trong qOrders không?
5. Nếu expand Lines rồi Tags trên cùng bảng, có bao nhiêu hàng cho O101? Doanh thu O101 bị ghi nhận bao nhiêu?
6. Vì sao không nên cộng LineAmount trong bảng đã expand đồng thời Lines và Tags?
7. Nêu grain và khóa của qOrders, qOrderLines và qOrderTags.
8. Dùng JoinKind.LeftOuter để nối tổng dòng hàng về Orders. O104 cần có giá trị nào ở FactLineRevenue và FactLineCount?
9. Nếu Tags là list rỗng, có nên xem đơn đó là lỗi không? Nêu điều kiện để kết luận.
10. Đề xuất bốn kiểm soát cần chạy trước khi load các bảng vào Power BI.

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | ExpandRecordColumn đưa trường record thành cột, thông thường không đổi số hàng. ExpandListColumn tạo một hàng cho mỗi phần tử list và làm thay đổi grain. |
| 2 | Vẫn **4 hàng** vì mỗi Customer record được chuyển thành các cột trên cùng hàng đơn. |
| 3 | O101: 200.000 + 200.000; O102: 150.000; O103: 100.000. Tổng **650.000 VND**. |
| 4 | O104 không có hàng trong qOrderLines vì list rỗng; vẫn có một hàng trong qOrders. |
| 5 | O101 có **2 × 2 = 4 hàng**. LineAmount O101 bị cộng thành **800.000 VND** thay vì 400.000. |
| 6 | Vì mỗi dòng hàng bị lặp theo số nhãn; bảng có grain dòng hàng × nhãn và không còn thích hợp để cộng doanh thu dòng trực tiếp. |
| 7 | qOrders: một hàng/đơn, khóa OrderID. qOrderLines: một hàng/dòng hàng, khóa OrderID + LineID. qOrderTags: một hàng/quan hệ đơn-nhãn, khóa OrderID + Tag nếu mỗi nhãn chỉ xuất hiện một lần trên mỗi đơn. |
| 8 | O104 có FactLineRevenue = **0** và FactLineCount = **0**, sau khi thay null bằng 0 theo quy tắc không có dòng hàng. |
| 9 | Không nhất thiết. Nếu Tags là optional và list rỗng có nghĩa đơn không gắn nhãn thì hợp lệ; nếu hệ thống bắt buộc có tag, phải đưa vào validation. |
| 10 | Kiểm tra row count theo grain; khóa OrderID/OrderID+LineID không trùng; tổng LineAmount khớp OrderLineRevenue; list/record đúng kiểu và đủ trường bắt buộc. |

## 14. Checklist trước khi tải dữ liệu

- [ ] Đã viết rõ grain của từng query.
- [ ] Record được mở rộng thành đúng các cột và không làm mất trường bắt buộc.
- [ ] List được mở rộng trong bảng có grain phù hợp.
- [ ] Không expand hai list độc lập trên cùng bảng nếu không chủ ý tạo tổ hợp.
- [ ] List rỗng và null được phân biệt theo quy tắc nghiệp vụ.
- [ ] Mọi dòng chi tiết có khóa ổn định, ví dụ OrderID + LineID.
- [ ] Đã kiểm tra record/list có phần tử sai kiểu hoặc thiếu trường.
- [ ] Đã đối soát số hàng và tổng tiền độc lập.
- [ ] Bảng Orders giữ được đơn không có dòng chi tiết.
- [ ] Các quan hệ trong mô hình Power BI không tạo đường lọc mơ hồ.

## 15. Ghi nhớ

Record thường được mở rộng thành cột và giữ nguyên số hàng; list được mở rộng thành nhiều hàng và làm thay đổi grain. Khi một đơn có nhiều dòng sản phẩm và nhiều nhãn, mở rộng cả hai list trong cùng bảng sẽ tạo tích Descartes, nhân bản LineAmount và có thể làm mất các đơn có list rỗng. Hãy tách bảng Orders, OrderLines và OrderTags theo đúng grain; giữ OrderID làm khóa liên kết, dùng OrderID + LineID cho dòng hàng; kiểm tra kiểu và trường lồng nhau; dùng Left Outer Join để giữ đơn không có chi tiết; và đối soát số hàng, khóa, tổng doanh thu trước khi tải vào mô hình BI. Mỗi thao tác expand phải có một lý do nghiệp vụ và một kiểm tra chứng minh kết quả vẫn đúng.
