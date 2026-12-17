# Phân biệt giá trị đơn, list, record và table qua một phản hồi JSON

## 1. Đọc JSON là bước đầu; hiểu cấu trúc M mới giúp biến đổi đúng

Một API bán hàng có thể trả về phản hồi JSON gồm trạng thái yêu cầu, thông tin phân trang và danh sách đơn hàng. Mỗi đơn hàng lại chứa record vùng và list các dòng sản phẩm. Khi kết nối API bằng Power Query, hàm đọc JSON không tự động biến mọi thứ thành một bảng phẳng. Nó tạo ra các giá trị M có cấu trúc tương ứng với JSON.

Người làm BI cần nhận ra giá trị đang cầm là **scalar (giá trị đơn), list, record hay table** trước khi truy cập hoặc biến đổi. Nếu dùng sai toán tử, chẳng hạn truy cập field của list hoặc mở rộng list như record, truy vấn sẽ báo lỗi. Nếu mở rộng đúng cú pháp nhưng sai grain, báo cáo có thể nhân bản doanh thu hoặc đếm trùng đơn hàng.

Trong **BUSINESS_INTELLIGENCE**, ngôn ngữ M là nền tảng để kết nối, chuẩn hóa, lập mô hình dữ liệu và tổ chức refresh trong Power Query. Bài học thuộc chương **Ngôn ngữ M trong Power Query**, sử dụng một phản hồi JSON minh họa để phân biệt bốn cấu trúc và chuyển dữ liệu thành bảng có kiểm soát.

Sau bài học, người học có thể:

1. Phân biệt scalar, list, record và table theo cấu trúc và cách truy cập.
2. Giải thích JSON object, array và primitive được ánh xạ thành giá trị M như thế nào.
3. Truy cập field của record, phần tử của list, dòng/cột của table.
4. Chuyển list of records thành table và bung record/list lồng nhau.
5. Xử lý field bị thiếu, giá trị null, kiểu dữ liệu không đúng và schema thay đổi.
6. Nhận biết việc bung list có thể thay đổi grain từ một dòng mỗi đơn hàng sang một dòng mỗi sản phẩm.
7. Viết truy vấn M có bước kiểm tra cấu trúc trước khi dùng dữ liệu để tính KPI.

## 2. Bốn cấu trúc dữ liệu cơ bản trong M

M có nhiều kiểu dữ liệu. Với JSON và truy vấn Power Query, bốn cấu trúc cần nhận diện thường xuyên là scalar, list, record và table.

Các đoạn gồm nhiều phép gán tên bước trong bài là phần thân của biểu thức `let`; khi dùng độc lập, đặt chúng giữa `let` và `in` rồi trả về tên bước cuối cùng.

| Cấu trúc | Ý nghĩa | Cách hình dung | Cách truy cập phổ biến |
| --- | --- | --- | --- |
| **Scalar** | Một giá trị đơn như text, number, logical, date hoặc null | Một ô/giá trị | Dùng trực tiếp |
| **List** | Một dãy giá trị có thứ tự, có thể chứa nhiều kiểu | Danh sách phần tử | `{0}`, `{1}`, `List.Count`, `List.Transform` |
| **Record** | Tập các field có tên, mỗi field chứa một giá trị | Một đối tượng với thuộc tính | `[field]`, `Record.Field`, `Record.FieldNames` |
| **Table** | Cấu trúc hai chiều gồm cột có tên và các dòng | Bảng dữ liệu có schema | `Table.SelectRows`, `Table.Column`, `Table{0}` |

### 2.1. Scalar: một giá trị đơn

Scalar là giá trị không phải collection. Một số ví dụ:

| Giá trị M | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `"BI-001"` | `text` | Mã đơn |
| `2590000` | `number` | Số tiền |
| `true` | `logical` | Trạng thái đúng |
| `#date(2026, 11, 1)` | `date` | Ngày |
| `#datetime(2026, 11, 1, 9, 30, 0)` | `datetime` | Ngày và giờ không kèm offset |
| `#datetimezone(2026, 11, 1, 9, 30, 0, 7, 0)` | `datetimezone` | Ngày giờ có offset UTC+7 |
| `null` | `null` | Không có giá trị |

Một chuỗi ngày lấy từ JSON, ví dụ `"2026-11-01"`, ban đầu vẫn là **text**. Power Query không tự biết mọi chuỗi có hình dạng ngày đều là date. Cần chuyển kiểu rõ ràng và chọn culture phù hợp khi chuỗi có định dạng mơ hồ.

### 2.2. List: dãy phần tử có thứ tự

List trong M được viết bằng dấu ngoặc nhọn:

```powerquery
Codes = {"WEB", "STORE", "MOBILE"}
FirstCode = Codes{0}
SecondCode = Codes{1}
NumberOfCodes = List.Count(Codes)
```

Kết quả:

- `Codes` là list có ba phần tử.
- `Codes{0}` trả về `"WEB"`.
- `Codes{1}` trả về `"STORE"`.
- `List.Count(Codes)` trả về `3`.

**Chỉ số list bắt đầu từ 0.** `Codes{0}` là phần tử đầu tiên; `Codes{3}` gây lỗi vì list không có phần tử ở vị trí đó.

List có thể chứa các giá trị khác kiểu:

```powerquery
MixedValues = {"BI-001", 450000, true, null}
```

List không có tên field như record. Nó được truy cập theo vị trí hoặc qua các hàm xử lý list.

### 2.3. Record: các field có tên

Record chứa các cặp tên field và giá trị:

```powerquery
Order = [
    OrderID = "BI-001",
    NetRevenueVND = 450000,
    IsPaid = true
]

OrderID = Order[OrderID]
Revenue = Record.Field(Order, "NetRevenueVND")
FieldNames = Record.FieldNames(Order)
```

Kết quả:

- `Order` là record.
- `Order[OrderID]` trả về scalar `"BI-001"`.
- `Record.Field(Order, "NetRevenueVND")` trả về `450000`.
- `Record.FieldNames(Order)` trả về list tên field.

Record không có vị trí dòng như table. Field được truy cập theo tên; tên field phải tồn tại, trừ khi dùng hàm xử lý trường hợp thiếu.

### 2.4. Table: các dòng và cột có tên

Table là cấu trúc hai chiều. Mỗi cột có tên và kiểu dữ liệu; mỗi dòng chứa các giá trị theo schema:

```powerquery
Orders = #table(
    type table [
        OrderID = text,
        NetRevenueVND = Int64.Type
    ],
    {
        {"BI-001", 450000},
        {"BI-002", 700000}
    }
)

FirstRow = Orders{0}
FirstOrderID = Orders{0}[OrderID]
RevenueColumn = Table.Column(Orders, "NetRevenueVND")
RowCount = Table.RowCount(Orders)
ColumnNames = Table.ColumnNames(Orders)
```

Kết quả:

- `Orders` là table gồm hai dòng và hai cột.
- `Orders{0}` trả về **record của dòng đầu tiên**.
- `Orders{0}[OrderID]` trả về scalar `"BI-001"`.
- `Table.Column(Orders, "NetRevenueVND")` trả về list `{450000, 700000}`.
- `Table.RowCount(Orders)` trả về `2`.
- `Table.ColumnNames(Orders)` trả về list tên cột.

Một table không chỉ là list các giá trị. Nó có schema cột và các phép biến đổi riêng của table. M có thể chuyển qua lại giữa table, list và record, nhưng cần chọn đúng hàm.

## 3. JSON được ánh xạ thành cấu trúc M như thế nào?

JSON có object, array và các giá trị primitive. Khi dùng `Json.Document`, Power Query phân tích nội dung JSON thành các giá trị M tương ứng.

| Cấu trúc JSON | Giá trị M thường nhận được | Ví dụ |
| --- | --- | --- |
| Object `{...}` | Record | `{"id":"BI-001"}` |
| Array `[...]` | List | `["WEB","STORE"]` |
| String | Text | `"Website"` |
| Number | Number | `450000` |
| Boolean | Logical | `true`, `false` |
| `null` | `null` | `{"note":null}` |

JSON không có kiểu date riêng. Ngày giờ thường được gửi dưới dạng string; cần chuyển sang `date`, `datetime` hoặc `datetimezone` theo hợp đồng dữ liệu của API.
Ví dụ `generatedAt` có hậu tố `Z` là chuỗi thời gian UTC; có thể dùng `DateTimeZone.FromText` để chuyển thành `datetimezone`, giữ lại offset thay vì coi chuỗi đó là giờ địa phương.

### 3.1. Phản hồi JSON minh họa

Giả sử API đơn hàng trả về:

```json
{
  "status": "ok",
  "meta": {
    "source": "sales-api",
    "generatedAt": "2026-11-30T23:00:00Z",
    "total": 2
  },
  "data": [
    {
      "orderId": "BI-001",
      "orderDate": "2026-11-01",
      "region": {
        "code": "BAC",
        "name": "Bắc"
      },
      "items": [
        {"sku": "P-01", "qty": 2, "unitPriceVND": 150000},
        {"sku": "P-02", "qty": 1, "unitPriceVND": 150000}
      ],
      "netRevenueVND": 450000
    },
    {
      "orderId": "BI-002",
      "orderDate": "2026-11-02",
      "region": {
        "code": "NAM",
        "name": "Nam"
      },
      "items": [
        {"sku": "P-03", "qty": 2, "unitPriceVND": 350000}
      ],
      "netRevenueVND": 700000
    }
  ],
  "paging": {
    "page": 1,
    "pageSize": 100,
    "hasMore": false
  }
}
```

Phản hồi này có nhiều lớp:

- Toàn bộ JSON ngoài cùng là một **record**.
- `status` là scalar text.
- `meta` là record; `Payload[meta][total]` là scalar number.
- `data` là **list** gồm hai record đơn hàng.
- `region` bên trong mỗi đơn là record.
- `items` là list các record dòng sản phẩm.
- `paging` là record.

Chú ý: `data` chưa phải table. Nó là list các record. Phải chuyển đổi rõ ràng trước khi dùng các thao tác table.

### 3.2. Sơ đồ cấu trúc của phản hồi

```mermaid
flowchart TD
    A["JSON response"] --> B["Record ngoài cùng"]
    B --> C["status: scalar text"]
    B --> D["meta: record"]
    B --> E["data: list"]
    B --> F["paging: record"]
    E --> G["Record đơn hàng"]
    G --> H["orderId: scalar"]
    G --> I["region: record"]
    G --> J["items: list"]
    J --> K["Record dòng sản phẩm"]
    K --> L["sku / qty / unitPrice: scalar"]
```

## 4. Truy cập giá trị sau Json.Document

### 4.1. Đọc phản hồi từ API

Ví dụ M dùng Web connector. Domain và endpoint dưới đây chỉ minh họa:

```powerquery
let
    Response = Web.Contents(
        "https://api.example.com",
        [
            RelativePath = "v1/orders",
            Query = [month = "2026-11"],
            Headers = [Accept = "application/json"]
        ]
    ),
    Payload = Json.Document(Response)
in
    Payload
```

`Web.Contents` trả về binary; `Json.Document` phân tích nội dung thành giá trị M. Trong ví dụ, `Payload` là record vì JSON ngoài cùng là object.

`api.example.com` là domain dành cho ví dụ học tập, không phải endpoint dịch vụ thật. Khi triển khai, thay bằng URL và phương thức xác thực được chủ API cung cấp.

### 4.2. Truy cập field của record

Nếu `Payload` là record:

```powerquery
Status = Payload[status],
Meta = Payload[meta],
TotalOrders = Payload[meta][total],
OrderList = Payload[data],
PageInfo = Payload[paging]
```

Các dòng sau là các binding bên trong cùng một biểu thức `let`. Có thể đọc từng lớp:

- `Payload[meta]` trả về record metadata.
- `Payload[meta][total]` truy cập field `total` trong record `meta`.
- `Payload[data]` trả về list đơn hàng.
- `Payload[paging][hasMore]` trả về logical `false`.

Có thể dùng `Record.Field(Payload, "status")` thay cho cú pháp `Payload[status]`. Hai cách đều truy cập field theo tên.

### 4.3. Truy cập phần tử của list

Giả sử `OrderList = Payload[data]` đã được khai báo trong phần `let`:

```powerquery
FirstOrder = OrderList{0},
SecondOrder = OrderList{1},
FirstOrderID = OrderList{0}[orderId],
FirstRegion = OrderList{0}[region],
FirstRegionCode = OrderList{0}[region][code],
FirstItem = OrderList{0}[items]{0},
FirstSKU = OrderList{0}[items]{0}[sku]
```

Kết quả lần lượt là record đơn hàng thứ nhất, record thứ hai, mã `BI-001`, record vùng Bắc, mã vùng `BAC`, record sản phẩm đầu tiên và mã SKU `P-01`.

Đọc biểu thức từ trái sang phải:

1. `OrderList{0}` chọn phần tử đầu của list.
2. `[region]` lấy field `region` trong record đơn.
3. `[code]` lấy field `code` trong record vùng.

Toán tử `{}` dùng để lấy phần tử list theo vị trí. Toán tử `[]` dùng để lấy field record theo tên. Nhầm hai toán tử là nguyên nhân phổ biến gây lỗi khi đọc JSON.

### 4.4. Kiểm tra cấu trúc trước khi truy cập

Không nên giả định mọi API luôn trả đúng schema. Có thể kiểm tra kiểu:

```powerquery
PayloadIsRecord = Value.Is(Payload, type record),
OrderListValue =
    if PayloadIsRecord
    then Record.FieldOrDefault(Payload, "data", null)
    else null,
OrderListIsList = Value.Is(OrderListValue, type list),
FirstOrderIsRecord = if OrderListIsList then
    if List.Count(OrderListValue) > 0
    then Value.Is(OrderListValue{0}, type record)
    else false
    else false
```

`Value.Is(value, type ...)` trả về logical cho biết giá trị có phù hợp kiểu mong đợi hay không. Với dữ liệu rỗng, không truy cập phần tử `{0}` trước khi kiểm tra `List.Count`.

## 5. Chuyển list of records thành table

Đây là bước thường gặp khi xử lý API. `Json.Document` trả về giá trị M theo cấu trúc JSON; trong phản hồi minh họa, field `data` là list các record. `Table.FromRecords` biến list đó thành table.

### 5.1. Tạo bảng đơn hàng

```powerquery
let
    Response = Web.Contents(
        "https://api.example.com",
        [
            RelativePath = "v1/orders",
            Query = [month = "2026-11"],
            Headers = [Accept = "application/json"]
        ]
    ),
    Payload = Json.Document(Response),
    PayloadRecord = if Value.Is(Payload, type record)
        then Payload
        else error "Phản hồi JSON ngoài cùng phải là object.",
    DataValue = Record.FieldOrDefault(PayloadRecord, "data", null),
    Data = if Value.Is(DataValue, type list)
        then DataValue
        else error "Phản hồi API phải có field data dạng list.",
    InvalidRows = List.Select(
        Data,
        each not Value.Is(_, type record)
    ),
    CheckedData = if List.IsEmpty(InvalidRows)
        then Data
        else error "List data chứa phần tử không phải record.",
    OrdersTable = Table.FromRecords(
        CheckedData,
        {"orderId", "orderDate", "region", "items", "netRevenueVND"},
        MissingField.UseNull
    )
in
    OrdersTable
```

Giải thích:

- `Record.FieldOrDefault` đọc field `data`; nếu thiếu, trả về `null`.
- `Value.Is(DataValue, type list)` xác nhận `data` đúng là list.
- `List.Select` tìm phần tử không phải record để phát hiện sai cấu trúc.
- `Table.FromRecords` chuyển list record thành table.
- Danh sách tên cột giúp giữ schema dự kiến; `MissingField.UseNull` điền `null` cho field thiếu trong một record.

Việc dùng `MissingField.UseNull` không thay thế kiểm tra chất lượng. Nếu `netRevenueVND` bị thiếu, giá trị null phải được ghi nhận và xử lý trước khi tính doanh thu.

### 5.2. Gán kiểu dữ liệu cho table

Sau khi chuyển đổi, các cột vẫn cần được chuẩn hóa:

Giả sử query trước được lưu với tên `OrdersTable`. Nếu các bước vẫn nằm trong cùng một query, có thể thay tên query bằng tên bước `OrdersTable` trong phần `let` trước đó.

```powerquery
let
    TypedOrders = Table.TransformColumnTypes(
        OrdersTable,
        {
            {"orderId", type text},
            {"orderDate", type date},
            {"netRevenueVND", Int64.Type}
        },
        "en-US"
    )
in
    TypedOrders
```

Ngày ISO `yyyy-MM-dd` có thể được phân tích rõ ràng; với chuỗi ngày mơ hồ như `02/11/2026`, phải xác định đó là ngày 2 tháng 11 hay ngày 11 tháng 2 rồi dùng culture phù hợp. Không để Power Query tự đoán locale cho cột tài chính hoặc ngày nghiệp vụ quan trọng.

### 5.3. Bảng sau khi chuyển đổi

| orderId | orderDate | region | items | netRevenueVND |
| --- | --- | --- | --- | ---: |
| BI-001 | 2026-11-01 | Record | List (2 phần tử) | 450.000 |
| BI-002 | 2026-11-02 | Record | List (1 phần tử) | 700.000 |

Các cột `region` và `items` vẫn chứa cấu trúc lồng. Table không bắt buộc mọi cell đều là scalar; một cell có thể chứa record, list hoặc table con. Muốn phân tích các field lồng, phải mở rộng hoặc trích xuất chúng ở bước tiếp theo.

## 6. Bung record lồng và list lồng

### 6.1. Mở rộng record thành nhiều cột

Trong bảng đơn hàng, cột `region` chứa record như `[code = "BAC", name = "Bắc"]`. Dùng `Table.ExpandRecordColumn` để tạo hai cột:

```powerquery
ExpandedRegion = Table.ExpandRecordColumn(
    TypedOrders,
    "region",
    {"code", "name"},
    {"RegionCode", "RegionName"}
)
```

Kết quả có thêm `RegionCode` và `RegionName`. Việc bung record **không làm tăng số dòng** nếu mỗi đơn hàng chỉ có một record vùng.

### 6.2. Mở rộng list sản phẩm thành các dòng

Cột `items` chứa list record. Trình tự là:

1. Dùng `Table.ExpandListColumn` để mỗi phần tử list trở thành một dòng.
2. Dùng `Table.ExpandRecordColumn` để tách field của record sản phẩm thành các cột.

```powerquery
ExpandedItemList = Table.ExpandListColumn(
    ExpandedRegion,
    "items"
),
ExpandedItemFields = Table.ExpandRecordColumn(
    ExpandedItemList,
    "items",
    {"sku", "qty", "unitPriceVND"},
    {"SKU", "Quantity", "UnitPriceVND"}
),
TypedLines = Table.TransformColumnTypes(
    ExpandedItemFields,
    {
        {"SKU", type text},
        {"Quantity", Int64.Type},
        {"UnitPriceVND", Int64.Type}
    }
)
```

Sau khi bung:

| orderId | RegionCode | SKU | Quantity | UnitPriceVND | netRevenueVND |
| --- | --- | --- | ---: | ---: | ---: |
| BI-001 | BAC | P-01 | 2 | 150.000 | 450.000 |
| BI-001 | BAC | P-02 | 1 | 150.000 | 450.000 |
| BI-002 | NAM | P-03 | 2 | 350.000 | 700.000 |

### 6.3. Cẩn thận khi grain thay đổi

Trước khi bung `items`, grain của bảng là **một dòng mỗi đơn hàng**. Sau khi bung, grain là **một dòng mỗi sản phẩm trong đơn hàng**. Vì `netRevenueVND` là giá trị ở cấp đơn hàng, nó được lặp trên từng dòng sản phẩm.

Nếu cộng cột `netRevenueVND` sau khi bung, kết quả sẽ là:

- BI-001: 450.000 × 2 dòng = 900.000 VND.
- BI-002: 700.000 × 1 dòng = 700.000 VND.
- Tổng sai ở cấp dòng sản phẩm: 1.600.000 VND, trong khi doanh thu hai đơn hàng chỉ là 1.150.000 VND.

Không dùng tổng `netRevenueVND` từ bảng đã bung để báo cáo doanh thu đơn hàng. Hãy giữ một query `FactOrders` ở grain đơn hàng và tạo query `FactOrderLines` riêng ở grain dòng sản phẩm. Nếu cần doanh thu sản phẩm, tính từ số lượng × đơn giá hoặc dùng trường doanh thu dòng do nguồn cung cấp và đối soát với tổng đơn hàng.

## 7. Các hàm thường dùng cho scalar, list, record và table

| Cấu trúc | Hàm/toán tử | Tác dụng |
| --- | --- | --- |
| Scalar | `Value.Is`, `Number.From`, `Text.From`, `Date.From` | Kiểm tra hoặc chuyển kiểu giá trị |
| List | `{n}`, `List.Count`, `List.First`, `List.Transform`, `List.Select`, `List.Distinct` | Truy cập, đếm, biến đổi, lọc và loại trùng phần tử |
| Record | `[field]`, `Record.Field`, `Record.FieldOrDefault`, `Record.FieldNames`, `Record.ToTable` | Truy cập, kiểm tra và biến record thành bảng field/value |
| Table | `Table.FromRecords`, `Table.ToRecords`, `Table.Column`, `Table.RowCount`, `Table.SelectRows`, `Table.ExpandRecordColumn`, `Table.ExpandListColumn` | Tạo, đọc, lọc và mở rộng bảng |

### 7.1. List

```powerquery
OrderIDs = {"BI-001", "BI-002", "BI-003"},
CountIDs = List.Count(OrderIDs),
UpperIDs = List.Transform(OrderIDs, each Text.Upper(_)),
UniqueIDs = List.Distinct(OrderIDs),
FirstID = List.First(OrderIDs)
```

Trong `List.Transform`, dấu `_` đại diện cho phần tử hiện tại. Với list mã đơn, mỗi phần tử là text nên có thể dùng `Text.Upper`.

### 7.2. Record

```powerquery
Region = [code = "BAC", name = "Bắc"],
Names = Record.FieldNames(Region),
Code = Record.Field(Region, "code"),
AsTable = Record.ToTable(Region)
```

`Record.ToTable` chuyển record thành table gồm hai cột `Name` và `Value`. Nó hữu ích khi cần xem các field của record có cấu trúc động.

### 7.3. Table

```powerquery
OrderTable = #table(
    {"OrderID", "NetRevenueVND"},
    {
        {"BI-001", 450000},
        {"BI-002", 700000}
    }
),
RowsAsRecords = Table.ToRecords(OrderTable),
RevenueValues = Table.Column(OrderTable, "NetRevenueVND"),
HighValueOrders = Table.SelectRows(
    OrderTable,
    each [NetRevenueVND] >= 500000
)
```

`Table.ToRecords` chuyển table thành list of records. `Table.Column` trả về list giá trị của một cột. `Table.SelectRows` giữ những dòng thỏa điều kiện.

## 8. Xử lý field thiếu, null và kiểu dữ liệu không đúng

JSON thực tế có thể không ổn định. Một field có thể bị thiếu, trả về `null`, đổi kiểu hoặc chỉ xuất hiện trong một số record. Cần phân biệt các tình huống:

| Tình huống | Ví dụ JSON | Hành vi cần lưu ý |
| --- | --- | --- |
| Field có giá trị | `{"discount": 5000}` | Truy cập trả về number |
| Field có null | `{"discount": null}` | Truy cập trả về null |
| Field không tồn tại | `{"orderId": "BI-001"}` | `record[discount]` gây lỗi field không tồn tại |
| Sai kiểu | `{"items": "P-01"}` thay vì array | Hàm xử lý list có thể báo lỗi |
| List rỗng | `{"items": []}` | Không có phần tử để mở rộng |

### 8.1. Dùng Record.FieldOrDefault

Nếu field có thể không tồn tại:

```powerquery
Discount = Record.FieldOrDefault(Order, "discount", null)
```

Nếu field `discount` không có, biểu thức trả về `null` thay vì lỗi. Tuy nhiên, cả field thiếu và field có giá trị null đều có thể cho ra kết quả null; nếu cần phân biệt hai trường hợp, kiểm tra `Record.HasFields` trước:

```powerquery
HasDiscountField = Record.HasFields(Order, "discount"),
DiscountValue = Record.FieldOrDefault(Order, "discount", null)
```

### 8.2. Kiểm tra kiểu trước khi dùng list

```powerquery
ItemsValue = Record.FieldOrDefault(Order, "items", null),
Items = if Value.Is(ItemsValue, type list)
    then ItemsValue
    else {},
ItemCount = List.Count(Items)
```

Trong ví dụ này, field thiếu, null hoặc sai kiểu đều được thay bằng list rỗng. Chỉ áp dụng cách xử lý này nếu nghiệp vụ cho phép coi các trường hợp đó là không có sản phẩm. Nếu sai kiểu là lỗi nguồn cần điều tra, hãy tạo audit hoặc phát sinh lỗi thay vì âm thầm đổi thành list rỗng.

### 8.3. Kiểm tra kiểu phần tử trong list

```powerquery
InvalidItems = List.Select(
    Items,
    each not Value.Is(_, type record)
),
CheckedItems = if List.IsEmpty(InvalidItems)
    then Items
    else error "items phải là list các record sản phẩm."
```

Kiểm tra này bảo đảm các phần tử trước khi mở rộng đều là record. Nếu API trả về list text hoặc list number do schema thay đổi, lỗi được phát hiện tại bước kiểm tra thay vì xuất hiện khó hiểu ở bước `Table.ExpandRecordColumn`.

### 8.4. Phân biệt null và 0 trong chỉ số

`null` có nghĩa là không có giá trị hoặc chưa biết; `0` là một giá trị số xác định. Không thay tất cả null thành 0 nếu điều đó làm biến đổi ý nghĩa dữ liệu.

Ví dụ:

- `netRevenueVND = 0`: đơn hàng miễn phí hoặc doanh thu bằng 0 theo quy tắc nghiệp vụ.
- `netRevenueVND = null`: API không gửi doanh thu hoặc không xác định được.

Nếu chuyển null thành 0, báo cáo có thể hiểu nhầm dữ liệu thiếu thành doanh thu bằng 0. Hãy giữ cột audit cho giá trị thiếu và thống nhất chính sách xử lý với chủ KPI.

## 9. Ví dụ hoàn chỉnh: từ JSON đến hai bảng theo grain

Ví dụ dưới đây tạo bảng đơn hàng từ `data`, trích mã vùng, rồi có thể tạo bảng dòng sản phẩm riêng. Domain là placeholder cho API minh họa.

### 9.1. Query FactOrders

```powerquery
let
    Response = Web.Contents(
        "https://api.example.com",
        [
            RelativePath = "v1/orders",
            Query = [month = "2026-11"],
            Headers = [Accept = "application/json"]
        ]
    ),
    Payload = Json.Document(Response),
    PayloadRecord = if Value.Is(Payload, type record)
        then Payload
        else error "Phản hồi JSON ngoài cùng phải là object.",
    DataValue = Record.FieldOrDefault(PayloadRecord, "data", null),
    Data = if Value.Is(DataValue, type list)
        then DataValue
        else error "Trường data phải là list.",
    InvalidRows = List.Select(
        Data,
        each not Value.Is(_, type record)
    ),
    CheckedData = if List.IsEmpty(InvalidRows)
        then Data
        else error "data chứa phần tử không phải record.",
    Orders = Table.FromRecords(
        CheckedData,
        {"orderId", "orderDate", "region", "items", "netRevenueVND"},
        MissingField.UseNull
    ),
    WithRegionCode = Table.AddColumn(
        Orders,
        "RegionCode",
        each
            if Value.Is([region], type record)
            then Record.FieldOrDefault([region], "code", null)
            else null,
        type nullable text
    ),
    WithRegionName = Table.AddColumn(
        WithRegionCode,
        "RegionName",
        each
            if Value.Is([region], type record)
            then Record.FieldOrDefault([region], "name", null)
            else null,
        type nullable text
    ),
    TypedOrders = Table.TransformColumnTypes(
        WithRegionName,
        {
            {"orderId", type text},
            {"orderDate", type date},
            {"netRevenueVND", Int64.Type}
        },
        "en-US"
    ),
    FactOrders = Table.SelectColumns(
        TypedOrders,
        {
            "orderId",
            "orderDate",
            "RegionCode",
            "RegionName",
            "netRevenueVND",
            "items"
        }
    )
in
    FactOrders
```

`FactOrders` giữ một dòng mỗi đơn hàng. Cột `items` vẫn là list lồng để query khác có thể sử dụng; nếu không cần chi tiết sản phẩm trong bảng fact đơn hàng, có thể bỏ cột đó sau khi tạo query tham chiếu.

### 9.2. Query FactOrderLines

Tạo query tham chiếu từ `FactOrders`, sau đó bung list và record sản phẩm:

```powerquery
let
    Source = FactOrders,
    ExpandedItemList = Table.ExpandListColumn(
        Source,
        "items"
    ),
    ExpandedItemRecords = Table.ExpandRecordColumn(
        ExpandedItemList,
        "items",
        {"sku", "qty", "unitPriceVND"},
        {"SKU", "Quantity", "UnitPriceVND"}
    ),
    TypedLines = Table.TransformColumnTypes(
        ExpandedItemRecords,
        {
            {"SKU", type text},
            {"Quantity", Int64.Type},
            {"UnitPriceVND", Int64.Type}
        }
    ),
    FactOrderLines = Table.SelectColumns(
        TypedLines,
        {
            "orderId",
            "orderDate",
            "RegionCode",
            "SKU",
            "Quantity",
            "UnitPriceVND"
        }
    )
in
    FactOrderLines
```

Query `FactOrderLines` có một dòng mỗi sản phẩm trong đơn hàng. Không đưa `netRevenueVND` cấp đơn hàng vào tổng doanh thu từ bảng này nếu chưa phân bổ doanh thu xuống từng sản phẩm theo quy tắc được duyệt.

## 10. Lỗi thường gặp khi đọc JSON và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Expression.Error: không thể truy cập field | Đang dùng `[field]` trên list hoặc scalar | Kiểm tra kiểu bằng `Value.Is`; dùng `{n}` cho list và `[field]` cho record |
| Không tìm thấy field | API đổi schema hoặc field không có trong record | Dùng `Record.HasFields`/`Record.FieldOrDefault`, đồng thời audit field bắt buộc |
| Không thể chuyển List thành Table | Đang gọi hàm table trên list hoặc ngược lại | Dùng `Table.FromRecords` cho list of records |
| `Table.FromRecords` báo phần tử không hợp lệ | List chứa scalar hoặc record không đồng nhất | Kiểm tra từng phần tử bằng `Value.Is` và chuẩn hóa schema |
| Expand Record lỗi | Cột không chứa record hoặc có giá trị sai kiểu | Kiểm tra kiểu lồng trước khi bung |
| Expand List tạo nhiều dòng hơn dự kiến | Một record chứa nhiều phần tử list | Xác định grain trước/sau và kiểm tra số dòng |
| Doanh thu bị nhân đôi sau Expand | Cột doanh thu cấp đơn bị lặp trên từng dòng sản phẩm | Tách `FactOrders` và `FactOrderLines`; tính tổng theo đúng grain |
| Ngày JSON vẫn là text | JSON gửi ngày dưới dạng string | Chuyển kiểu date/datetime với culture và timezone đã xác định |
| Không có dòng sau khi truy cập `{0}` | List rỗng hoặc index vượt phạm vi | Kiểm tra `List.Count` trước khi truy cập |
| Dữ liệu thiếu bị đổi thành 0 | Quy tắc thay null chưa phù hợp | Giữ null, tạo audit và thống nhất định nghĩa KPI |

## 11. Bài thực hành: đọc phản hồi JSON danh mục sản phẩm

**Tình huống:** nhóm BI nhận JSON từ một API danh mục sản phẩm. Mục tiêu là tạo bảng sản phẩm, bảng nhãn và bảng thuộc tính; giữ được mã sản phẩm, nhóm hàng và giá niêm yết. Dữ liệu giả định:

```json
{
  "ok": true,
  "count": 2,
  "products": [
    {
      "productId": "P-001",
      "name": "Bình giữ nhiệt",
      "category": {"code": "HOME", "name": "Gia dụng"},
      "tags": ["hot", "online"],
      "priceVND": 250000,
      "attributes": [
        {"key": "capacity_ml", "value": "500"},
        {"key": "material", "value": "steel"}
      ]
    },
    {
      "productId": "P-002",
      "name": "Sổ tay",
      "category": {"code": "OFFICE", "name": "Văn phòng phẩm"},
      "tags": ["new"],
      "priceVND": 80000,
      "attributes": [
        {"key": "pages", "value": "120"}
      ]
    }
  ]
}
```

**Yêu cầu:**

1. Xác định kiểu M của `ok`, `count`, `products`, `category`, `tags` và `attributes`.
2. Truy cập tên sản phẩm đầu tiên, mã nhóm hàng đầu tiên và nhãn đầu tiên.
3. Chuyển `products` thành table có các cột `productId`, `name`, `category`, `tags`, `priceVND`, `attributes`.
4. Mở rộng `category` thành `CategoryCode` và `CategoryName`.
5. Tạo query riêng để bung `tags` thành một dòng mỗi sản phẩm/nhãn.
6. Tạo query riêng để bung `attributes` thành một dòng mỗi sản phẩm/thuộc tính.
7. Giải thích vì sao không nên cộng `priceVND` sau khi bung tags hoặc attributes.
8. Mô tả cách xử lý nếu sản phẩm thứ hai không có `tags`, hoặc API trả `attributes: null`.

### 11.1. Phần tự đối chiếu

- Toàn bộ JSON là record; `ok` là logical, `count` là number, `products` là list gồm hai record.
- `category` là record; `tags` là list text; `attributes` là list record.
- Sản phẩm đầu tiên là `P-001`, tên `Bình giữ nhiệt`, mã nhóm `HOME`, nhãn đầu tiên `hot`.
- Bảng sản phẩm có **2 dòng**, tổng `priceVND` là **330.000 VND**.
- Bảng nhãn có **3 dòng**: P-001/hot, P-001/online, P-002/new.
- Bảng thuộc tính có **3 dòng**: capacity_ml, material và pages.
- Nếu cộng `priceVND` sau khi bung tags hoặc attributes, tổng thành **580.000 VND** vì giá P-001 bị lặp hai lần; tổng đúng ở grain sản phẩm là **330.000 VND**.
- Nếu `tags` thiếu hoặc null, chỉ thay bằng list rỗng khi chính sách xác định đó là không có nhãn; nếu `attributes` null, cần giữ trạng thái thiếu hoặc audit theo yêu cầu chất lượng.

**Ghi nhớ:** JSON object thường trở thành record, JSON array trở thành list và giá trị primitive trở thành scalar. Table là cấu trúc có cột và dòng, thường được tạo từ list of records bằng `Table.FromRecords`. Dùng `[]` để truy cập field record, `{}` để lấy phần tử list/table, kiểm tra kiểu và field trước khi truy cập, và luôn xác định grain trước khi bung cấu trúc lồng để tránh nhân bản KPI.
