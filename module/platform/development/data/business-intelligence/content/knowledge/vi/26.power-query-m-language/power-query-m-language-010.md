# Kiểm thử hàm M bằng bảng mẫu nhỏ chứa dữ liệu hợp lệ và dòng lỗi

## 1. Vì sao cần kiểm thử hàm M trước khi dùng cho báo cáo?

Một truy vấn Power Query có thể chạy thành công nhưng vẫn biến đổi sai dữ liệu. Ví dụ, hàm chuyển ngày có thể hiểu nhầm ngày/tháng; hàm chuyển số có thể biến chuỗi lỗi thành null; hoặc một quy tắc kiểm tra số lượng chỉ hoạt động với dữ liệu đẹp mà bỏ lọt giá trị âm. Khi các hàm này được dùng cho hàng trăm nghìn giao dịch, một lỗi nhỏ có thể làm sai KPI trên toàn báo cáo.

**Kiểm thử hàm M** là việc đưa những đầu vào có chủ đích vào hàm, so sánh kết quả thực tế với kết quả mong đợi và xác nhận cả trường hợp hợp lệ lẫn trường hợp lỗi. Một bảng mẫu nhỏ giúp người làm BI kiểm tra quy tắc nhanh, lặp lại được và dễ giải thích trước khi áp dụng lên dữ liệu thật.

Trong công việc **BUSINESS_INTELLIGENCE**, hàm M thường được dùng để chuẩn hóa mã, chuyển kiểu, kiểm tra giao dịch, tách dữ liệu lồng và chuẩn bị bảng fact/dimension. Bài học thuộc chương **Ngôn ngữ M trong Power Query**, tập trung vào cách xây dựng bộ test nhỏ cho một hàm kiểm tra đơn hàng.

Sau bài học, người học có thể:

1. Tách hàm M thành các bước dễ kiểm tra và tái sử dụng.
2. Tạo bảng mẫu gồm dữ liệu hợp lệ, dữ liệu biên, dữ liệu thiếu và dữ liệu sai định dạng.
3. Dùng `try ... otherwise` và giá trị `try` để bắt lỗi có kiểm soát.
4. Viết hàm trả về kết quả chuẩn hóa, trạng thái hợp lệ và danh sách lỗi.
5. Tạo bảng kết quả kiểm thử, so sánh expected với actual và xác định test thất bại.
6. Phân biệt lỗi nghiệp vụ được hàm phát hiện với lỗi thực thi ngoài dự kiến.
7. Giữ lại dòng lỗi để audit và tránh đưa dữ liệu không đạt vào KPI.

## 2. Một bài kiểm thử M có những thành phần nào?

Một test nhỏ thường gồm năm phần:

1. **Input:** giá trị hoặc bảng mẫu đưa vào hàm.
2. **Function under test:** hàm M cần kiểm tra.
3. **Expected result:** kết quả mong đợi đã xác định trước.
4. **Actual result:** kết quả hàm trả về khi chạy với input.
5. **Assertion:** phép so sánh expected với actual; test chỉ PASS khi điều kiện đúng.

| Thành phần | Ví dụ trong bài |
| --- | --- |
| Input | Một record đơn hàng có ngày, số lượng, giá và mã vùng |
| Function | `fxValidateOrder(row, validRegions)` |
| Expected | Đơn BI-001 hợp lệ, không có lỗi |
| Actual | `IsValid = true` và `Errors = {}` |
| Assertion | `ActualIsValid = ExpectedIsValid` và số lỗi bằng số lỗi kỳ vọng |

**Không viết expected bằng cách gọi chính hàm đang kiểm thử.** Nếu hàm sai mà expected cũng được tạo từ cùng logic, test có thể PASS giả. Expected phải được xác định độc lập từ quy tắc nghiệp vụ và dữ liệu mẫu.

## 3. Xác định quy tắc cần kiểm thử

Tình huống: một báo cáo BI nhận dữ liệu đơn hàng từ API/CSV. Trước khi nạp vào mô hình, mỗi dòng cần được kiểm tra:

| Trường | Quy tắc |
| --- | --- |
| `OrderID` | Bắt buộc, sau khi trim không được rỗng |
| `OrderDate` | Bắt buộc, chuỗi theo định dạng ISO `yyyy-MM-dd` và phải là ngày hợp lệ |
| `Quantity` | Số nguyên lớn hơn 0 |
| `UnitPriceVND` | Số nguyên không âm; 0 được chấp nhận |
| `RegionCode` | Bắt buộc và phải thuộc danh mục `BAC`, `NAM`, `TRUNG` |

Hàm kiểm thử sẽ trả về một record gồm:

- Các giá trị đã chuẩn hóa.
- `IsValid`: true nếu không có lỗi.
- `Errors`: list thông báo lỗi, có thể rỗng.

Trong bài thực hành, một dòng có nhiều lỗi sẽ giữ tất cả thông báo lỗi để người phụ trách sửa đúng nguyên nhân. Một dòng lỗi không bị âm thầm loại bỏ.

## 4. Tạo bảng mẫu nhỏ có cả dòng hợp lệ và dòng lỗi

Tạo một query trống trong Power Query, mở **Advanced Editor** và nhập:

```powerquery
let
    SampleRows = #table(
        type table [
            OrderID = nullable text,
            OrderDate = nullable text,
            Quantity = nullable text,
            UnitPriceVND = nullable text,
            RegionCode = nullable text
        ],
        {
            {"BI-001", "2026-11-01", "2", "150000", "BAC"},
            {"BI-002", "2026-11-02", "0", "700000", "NAM"},
            {"BI-003", "2026-11-31", "two", "-500", "UNK"},
            {"BI-004", null, "3", "250000", "TRUNG"},
            {"BI-005", "2026-11-05", "1", "0", "BAC"}
        }
    )
in
    SampleRows
```

`#table` tạo bảng mẫu ngay trong M, không cần file ngoài. Các cột được để kiểu text có chủ ý để hàm tự kiểm tra và chuyển kiểu; như vậy có thể thử cả chuỗi số hợp lệ lẫn chuỗi sai định dạng.

### 4.1. Ý nghĩa từng dòng

| OrderID | Đặc điểm | Kết quả mong đợi |
| --- | --- | --- |
| BI-001 | Ngày ISO, số lượng 2, giá 150.000, vùng BAC | Hợp lệ |
| BI-002 | Số lượng bằng 0 | Không hợp lệ: số lượng phải lớn hơn 0 |
| BI-003 | Ngày không tồn tại, số lượng không phải số, giá âm, vùng không có trong danh mục | Không hợp lệ: 4 lỗi |
| BI-004 | Ngày bị thiếu | Không hợp lệ: 1 lỗi |
| BI-005 | Số lượng bằng 1, giá bằng 0, vùng BAC | Hợp lệ; kiểm tra giá trị biên |

Kỳ vọng trước khi chạy hàm: **5 dòng**, trong đó **2 hợp lệ**, **3 không hợp lệ** và tổng cộng **6 lỗi trường**. BI-005 chứng minh quy tắc cho phép giá bằng 0; BI-002 chứng minh số lượng bằng 0 bị từ chối.

## 5. Quy tắc khi dùng try

M có hai cách bắt lỗi thường gặp:

```powerquery
let
    ParsedDate = try Date.FromText("2026-11-01"),
    SafeDate = try Date.FromText("not-a-date") otherwise null
in
    [ParsedDate = ParsedDate, SafeDate = SafeDate]
```

- `try expression` trả về một record. Khi thành công, record có `HasError = false` và `Value`. Khi thất bại, record có `HasError = true` và `Error`.
- `try expression otherwise fallback` trả về kết quả của expression nếu thành công, hoặc giá trị fallback nếu xảy ra lỗi.

Khi cần hiển thị lý do lỗi, nên dùng dạng `try expression` để giữ thông tin lỗi. Dạng `otherwise null` ngắn gọn nhưng làm mất chi tiết lỗi nếu không ghi nhận riêng.

## 6. Viết các bước kiểm tra thành hàm M có thể tái sử dụng

### 6.1. Hàm fxValidateOrder

Tạo query mới, đặt tên `fxValidateOrder`. Dán toàn bộ hàm sau vào Advanced Editor:

```powerquery
(row as record, validRegions as list) as record =>
let
    OrderIDRaw = Record.FieldOrDefault(row, "OrderID", null),
    OrderIDTry = try Text.Trim(Text.From(OrderIDRaw)),
    OrderIDResult =
        if OrderIDTry[HasError] then
            [Value = null, Error = "OrderID không chuyển được thành text."]
        else if OrderIDTry[Value] = null or OrderIDTry[Value] = "" then
            [Value = null, Error = "OrderID bị thiếu hoặc rỗng."]
        else
            [Value = OrderIDTry[Value], Error = null],

    DateRaw = Record.FieldOrDefault(row, "OrderDate", null),
    DateTextTry = try Text.Trim(Text.From(DateRaw)),
    DateResult =
        if DateTextTry[HasError] then
            [Value = null, Error = "OrderDate không chuyển được thành text."]
        else if DateTextTry[Value] = null or DateTextTry[Value] = "" then
            [Value = null, Error = "OrderDate bị thiếu."]
        else
            let
                ParsedDate = try Date.FromText(
                    DateTextTry[Value],
                    [Format = "yyyy-MM-dd", Culture = "en-US"]
                )
            in
                if ParsedDate[HasError] then
                    [Value = null, Error = "OrderDate không phải ngày ISO hợp lệ."]
                else
                    [Value = ParsedDate[Value], Error = null],

    QuantityRaw = Record.FieldOrDefault(row, "Quantity", null),
    QuantityTextTry = try Text.Trim(Text.From(QuantityRaw)),
    QuantityResult =
        if QuantityTextTry[HasError] then
            [Value = null, Error = "Quantity không chuyển được thành text."]
        else if QuantityTextTry[Value] = null or QuantityTextTry[Value] = "" then
            [Value = null, Error = "Quantity bị thiếu."]
        else
            let
                ParsedQuantity = try Number.FromText(
                    QuantityTextTry[Value],
                    "en-US"
                )
            in
                if ParsedQuantity[HasError] then
                    [Value = null, Error = "Quantity không phải số."]
                else if ParsedQuantity[Value] <= 0 then
                    [Value = null, Error = "Quantity phải lớn hơn 0."]
                else if Number.RoundDown(ParsedQuantity[Value]) <> ParsedQuantity[Value] then
                    [Value = null, Error = "Quantity phải là số nguyên."]
                else
                    [Value = Int64.From(ParsedQuantity[Value]), Error = null],

    PriceRaw = Record.FieldOrDefault(row, "UnitPriceVND", null),
    PriceTextTry = try Text.Trim(Text.From(PriceRaw)),
    PriceResult =
        if PriceTextTry[HasError] then
            [Value = null, Error = "UnitPriceVND không chuyển được thành text."]
        else if PriceTextTry[Value] = null or PriceTextTry[Value] = "" then
            [Value = null, Error = "UnitPriceVND bị thiếu."]
        else
            let
                ParsedPrice = try Number.FromText(
                    PriceTextTry[Value],
                    "en-US"
                )
            in
                if ParsedPrice[HasError] then
                    [Value = null, Error = "UnitPriceVND không phải số."]
                else if ParsedPrice[Value] < 0 then
                    [Value = null, Error = "UnitPriceVND không được âm."]
                else if Number.RoundDown(ParsedPrice[Value]) <> ParsedPrice[Value] then
                    [Value = null, Error = "UnitPriceVND phải là số nguyên VND."]
                else
                    [Value = Int64.From(ParsedPrice[Value]), Error = null],

    RegionRaw = Record.FieldOrDefault(row, "RegionCode", null),
    RegionTextTry = try Text.Upper(Text.Trim(Text.From(RegionRaw))),
    RegionResult =
        if RegionTextTry[HasError] then
            [Value = null, Error = "RegionCode không chuyển được thành text."]
        else if RegionTextTry[Value] = null or RegionTextTry[Value] = "" then
            [Value = null, Error = "RegionCode bị thiếu."]
        else if not List.Contains(validRegions, RegionTextTry[Value]) then
            [Value = RegionTextTry[Value], Error = "RegionCode không có trong danh mục."]
        else
            [Value = RegionTextTry[Value], Error = null],

    Errors = List.RemoveNulls({
        OrderIDResult[Error],
        DateResult[Error],
        QuantityResult[Error],
        PriceResult[Error],
        RegionResult[Error]
    }),

    Result = [
        OrderID = OrderIDResult[Value],
        OrderDate = DateResult[Value],
        Quantity = QuantityResult[Value],
        UnitPriceVND = PriceResult[Value],
        RegionCode = RegionResult[Value],
        IsValid = List.IsEmpty(Errors),
        Errors = Errors
    ]
in
    Result
```

Hàm nhận một record `row` và list `validRegions`, rồi trả về một record kết quả. Mỗi trường được xử lý độc lập bằng `try`; vì vậy một dòng có ngày lỗi vẫn có thể được kiểm tra tiếp số lượng, giá và vùng. `Errors` gom các thông báo khác null thành list.

Lưu ý: hàm trên kiểm tra tính hợp lệ của từng dòng. Nó chưa kiểm tra trùng `OrderID` giữa nhiều dòng; tính duy nhất là quy tắc ở cấp bảng, cần một test riêng sau khi áp dụng hàm.

`Record.FieldOrDefault` trả về `null` nếu field không có trong record. Bảng mẫu ở phần 4 có đủ cột, còn BI-004 kiểm tra trường hợp field có nhưng giá trị null. Có thể kiểm tra field bị thiếu hoàn toàn bằng một record riêng:

```powerquery
let
    MissingDateResult = fxValidateOrder(
        [
            OrderID = "BI-006",
            Quantity = "1",
            UnitPriceVND = "100000",
            RegionCode = "BAC"
        ],
        {"BAC", "NAM", "TRUNG"}
    )
in
    MissingDateResult
```

Kết quả có `IsValid = false` và `Errors` chứa thông báo `OrderDate bị thiếu.`. Nếu nghiệp vụ cần phân biệt field không được gửi với field được gửi nhưng null, kiểm tra thêm `Record.HasFields` trước khi đọc giá trị.

## 7. Áp dụng hàm lên bảng mẫu và tạo bảng lỗi

Tạo query mới tên `Test_OrderValidation`:

```powerquery
let
    SampleRows = #table(
        type table [
            OrderID = nullable text,
            OrderDate = nullable text,
            Quantity = nullable text,
            UnitPriceVND = nullable text,
            RegionCode = nullable text
        ],
        {
            {"BI-001", "2026-11-01", "2", "150000", "BAC"},
            {"BI-002", "2026-11-02", "0", "700000", "NAM"},
            {"BI-003", "2026-11-31", "two", "-500", "UNK"},
            {"BI-004", null, "3", "250000", "TRUNG"},
            {"BI-005", "2026-11-05", "1", "0", "BAC"}
        }
    ),
    ValidRegions = {"BAC", "NAM", "TRUNG"},
    WithValidation = Table.AddColumn(
        SampleRows,
        "Validation",
        each fxValidateOrder(_, ValidRegions),
        type record
    ),
    Expanded = Table.ExpandRecordColumn(
        WithValidation,
        "Validation",
        {
            "OrderID",
            "OrderDate",
            "Quantity",
            "UnitPriceVND",
            "RegionCode",
            "IsValid",
            "Errors"
        },
        {
            "CleanOrderID",
            "CleanOrderDate",
            "CleanQuantity",
            "CleanUnitPriceVND",
            "CleanRegionCode",
            "IsValid",
            "Errors"
        }
    )
in
    Expanded
```

Query trên trả về bảng có dữ liệu gốc và các cột chuẩn hóa. Từ query này, tạo các query tham chiếu:

```powerquery
// Query ValidRows
let
    Source = Test_OrderValidation,
    Result = Table.SelectRows(Source, each [IsValid] = true)
in
    Result
```

```powerquery
// Query InvalidRows
let
    Source = Test_OrderValidation,
    Result = Table.SelectRows(Source, each [IsValid] = false)
in
    Result
```

```powerquery
// Query ErrorDetails
let
    Source = InvalidRows,
    KeepErrorFields = Table.SelectColumns(Source, {"OrderID", "Errors"}),
    OneErrorPerRow = Table.ExpandListColumn(KeepErrorFields, "Errors")
in
    OneErrorPerRow
```

`ValidRows` giữ các dòng đạt quy tắc; `InvalidRows` giữ toàn bộ dòng không đạt; `ErrorDetails` bung list lỗi để mỗi thông báo chiếm một dòng. Nhờ vậy, người xử lý có thể lọc theo mã đơn và nguyên nhân mà vẫn giữ dữ liệu gốc để đối chiếu.

### 7.1. Kết quả dự kiến

| OrderID | CleanOrderDate | CleanQuantity | CleanUnitPriceVND | CleanRegionCode | IsValid | Số lỗi |
| --- | --- | ---: | ---: | --- | --- | ---: |
| BI-001 | 2026-11-01 | 2 | 150.000 | BAC | true | 0 |
| BI-002 | 2026-11-02 | null | 700.000 | NAM | false | 1 |
| BI-003 | null | null | null | UNK | false | 4 |
| BI-004 | null | 3 | 250.000 | TRUNG | false | 1 |
| BI-005 | 2026-11-05 | 1 | 0 | BAC | true | 0 |

`ValidRows` có **2 dòng**; `InvalidRows` có **3 dòng**; `ErrorDetails` có **6 dòng thông báo lỗi**. Dữ liệu gốc vẫn được giữ để đối chiếu và sửa nguồn.

## 8. Viết test assertions: expected so với actual

Chỉ xem preview bằng mắt chưa đủ. Tạo query `ExpectedResults` độc lập:

```powerquery
let
    ExpectedResults = #table(
        type table [
            OrderID = text,
            ExpectedIsValid = logical,
            ExpectedErrorCount = Int64.Type
        ],
        {
            {"BI-001", true, 0},
            {"BI-002", false, 1},
            {"BI-003", false, 4},
            {"BI-004", false, 1},
            {"BI-005", true, 0}
        }
    )
in
    ExpectedResults
```

Tạo query `Test_OrderValidation_Assertions` để so sánh expected với actual:

```powerquery
let
    Actual = Test_OrderValidation,
    JoinedExpected = Table.NestedJoin(
        Actual,
        {"OrderID"},
        ExpectedResults,
        {"OrderID"},
        "Expected",
        JoinKind.LeftOuter
    ),
    WithExpected = Table.ExpandTableColumn(
        JoinedExpected,
        "Expected",
        {"ExpectedIsValid", "ExpectedErrorCount"},
        {"ExpectedIsValid", "ExpectedErrorCount"}
    ),
    WithActualErrorCount = Table.AddColumn(
        WithExpected,
        "ActualErrorCount",
        each List.Count([Errors]),
        Int64.Type
    ),
    WithTestPass = Table.AddColumn(
        WithActualErrorCount,
        "TestPass",
        each
            [IsValid] = [ExpectedIsValid]
            and [ActualErrorCount] = [ExpectedErrorCount],
        type logical
    )
in
    WithTestPass
```

Tạo query `FailedTests` tham chiếu `Test_OrderValidation_Assertions`:

```powerquery
let
    Source = Test_OrderValidation_Assertions,
    Result = Table.SelectRows(Source, each [TestPass] <> true)
in
    Result
```

**Điều kiện PASS:** cả năm dòng đều có `TestPass = true`; `FailedTests` phải có 0 dòng. Nếu một test thất bại, kiểm tra expected, dữ liệu đầu vào và thông báo lỗi trước khi thay đổi hàm.

### 8.1. Kiểm thử tổng hợp

Có thể tạo query `TestSummary` để kiểm tra các tổng số:

```powerquery
let
    TestTable = Test_OrderValidation_Assertions,
    Failed = Table.SelectRows(TestTable, each [TestPass] <> true),
    Valid = Table.SelectRows(TestTable, each [IsValid] = true),
    Invalid = Table.SelectRows(TestTable, each [IsValid] = false),
    Summary = #table(
        {"Metric", "Actual", "Expected", "Pass"},
        {
            {
                "Số dòng mẫu",
                Table.RowCount(TestTable),
                5,
                Table.RowCount(TestTable) = 5
            },
            {
                "Số dòng hợp lệ",
                Table.RowCount(Valid),
                2,
                Table.RowCount(Valid) = 2
            },
            {
                "Số dòng lỗi",
                Table.RowCount(Invalid),
                3,
                Table.RowCount(Invalid) = 3
            },
            {
                "Số test thất bại",
                Table.RowCount(Failed),
                0,
                Table.RowCount(Failed) = 0
            }
        }
    )
in
    Summary
```

Bảng summary cho thấy test tổng thể có đạt hay không. Trong dự án lớn, có thể đưa kết quả này vào trang kiểm soát chất lượng hoặc log refresh.

## 9. Bắt lỗi thực thi ngoài dự kiến

Hàm `fxValidateOrder` được thiết kế để trả lỗi nghiệp vụ trong field `Errors`, nhưng lỗi thực thi vẫn có thể xảy ra do thay đổi code, tham số sai kiểu hoặc lỗi bất ngờ. Dùng `try` bên ngoài để phân biệt hai trường hợp:

```powerquery
let
    UnexpectedProbe = try fxValidateOrder(
        "not-a-record",
        {"BAC", "NAM", "TRUNG"}
    ),
    ProbeResult = #table(
        {"HasRuntimeError", "Message"},
        {
            {
                UnexpectedProbe[HasError],
                if UnexpectedProbe[HasError]
                then UnexpectedProbe[Error][Message]
                else null
            }
        }
    )
in
    ProbeResult
```

Kết quả dự kiến `HasRuntimeError = true`, vì hàm yêu cầu tham số thứ nhất là record. Đây là lỗi thực thi/kiểu đầu vào, khác với BI-002 có `IsValid = false` nhưng hàm chạy bình thường và trả một thông báo lỗi nghiệp vụ.

Không nên bao toàn bộ hàm bằng `try ... otherwise null` rồi coi mọi lỗi là dữ liệu thiếu. Làm vậy sẽ che mất lỗi lập trình, lỗi nguồn và nguyên nhân cần xử lý.

## 10. Các lớp kiểm thử nên có

| Lớp kiểm thử | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Happy path | Đầu vào hợp lệ có cho kết quả đúng? | BI-001 |
| Boundary | Giá trị biên có được xử lý đúng? | Giá bằng 0; số lượng bằng 1 |
| Invalid format | Chuỗi sai định dạng có bị phát hiện? | Ngày `2026-11-31`, số lượng `two` |
| Missing/null | Trường thiếu hoặc null được xử lý thế nào? | BI-004 thiếu ngày |
| Domain/range | Giá trị có thuộc miền được phép? | Quantity bằng 0, giá âm, vùng UNK |
| Type | Đầu vào sai kiểu có tạo lỗi rõ? | Truyền text thay cho record |
| Regression | Sửa hàm có làm hỏng trường hợp đã đúng? | Chạy lại toàn bộ bảng test cũ |
| Table-level | Quy tắc giữa nhiều dòng có đúng? | Trùng OrderID, tổng dòng và tổng tiền |

Một hàm kiểm tra từng dòng không thay thế test ở cấp bảng. Ví dụ, hàm có thể xác nhận mọi `OrderID` đều là text không rỗng nhưng vẫn không phát hiện hai dòng trùng cùng mã. Tính duy nhất phải được kiểm tra bằng nhóm hoặc đếm ở cấp table.

### 10.1. Test trùng khóa ở cấp bảng

Tạo một bảng kiểm thử riêng có mã đơn bị lặp:

```powerquery
let
    DuplicateProbe = #table(
        type table [OrderID = text],
        {
            {"BI-001"},
            {"BI-001"},
            {"BI-002"}
        }
    ),
    CountsByOrder = Table.Group(
        DuplicateProbe,
        {"OrderID"},
        {{"RowCount", each Table.RowCount(_), Int64.Type}}
    ),
    DuplicateOrders = Table.SelectRows(
        CountsByOrder,
        each [RowCount] > 1
    )
in
    DuplicateOrders
```

Kết quả mong đợi là một dòng: `BI-001` có `RowCount = 2`. Nếu `DuplicateOrders` có dòng trong dữ liệu thật, cần xác minh quy tắc nghiệp vụ: cùng OrderID có thể là bản cập nhật phiên bản, hay là giao dịch trùng? Không tự xóa dòng trùng nếu chưa xác định khóa và quy tắc chọn bản ghi chuẩn.

## 11. Quy trình đưa hàm đã kiểm thử vào truy vấn thật

1. Viết quy tắc nghiệp vụ bằng câu rõ ràng, có ngưỡng và đơn vị.
2. Tạo hàm M độc lập, nhận input rõ và trả output có cấu trúc ổn định.
3. Tạo bảng test nhỏ chứa trường hợp hợp lệ, lỗi, thiếu và giá trị biên.
4. Viết expected result độc lập và assertions.
5. Chạy test; giữ bảng test thất bại và error details.
6. Sửa hàm, chạy lại toàn bộ regression tests.
7. Chỉ sau khi test PASS mới áp dụng lên nguồn dữ liệu thật.
8. Trong refresh thật, giữ query audit cho các dòng không đạt và theo dõi tỷ lệ lỗi.

Không đưa test data vào bảng fact chính thức. Trong Power BI, có thể để các query test và audit ở chế độ không load vào model nếu chỉ dùng để kiểm soát refresh; trong Excel, có thể để connection-only. Bảo đảm query sản xuất tham chiếu đúng hàm đã kiểm thử.

## 12. Bài thực hành: kiểm thử hàm chuẩn hóa giao dịch

**Tình huống:** nhóm BI chuẩn bị báo cáo doanh thu tháng 11/2026. Nguồn có các trường `OrderID`, `OrderDate`, `Quantity`, `UnitPriceVND` và `RegionCode`. Quy tắc là mã đơn không rỗng, ngày theo `yyyy-MM-dd`, số lượng nguyên lớn hơn 0, đơn giá nguyên VND không âm và vùng thuộc danh mục `BAC`, `NAM`, `TRUNG`.

Dùng bảng mẫu năm dòng ở phần 4 làm dữ liệu đầu vào. Người học cần:

1. Tạo hàm `fxValidateOrder` nhận record và danh sách vùng hợp lệ.
2. Trả về record có các giá trị chuẩn hóa, `IsValid` và list `Errors`.
3. Áp dụng hàm lên toàn bộ bảng mẫu.
4. Tách `ValidRows`, `InvalidRows` và `ErrorDetails`.
5. Viết bảng expected độc lập và assertions cho từng `OrderID`.
6. Tạo summary xác nhận số dòng, số hợp lệ, số lỗi và số test thất bại.
7. Bổ sung test cho `OrderID` rỗng, số lượng thập phân, giá không phải số và vùng viết thường.
8. Giải thích vì sao lỗi thực thi do truyền text thay cho record khác với lỗi nghiệp vụ của một dòng.

### 12.1. Phần tự đối chiếu

- Có **5 dòng** đầu vào; **BI-001 và BI-005 hợp lệ**.
- Có **3 dòng không hợp lệ**: BI-002, BI-003 và BI-004.
- Có **6 lỗi trường**: BI-002 có 1 lỗi; BI-003 có 4 lỗi; BI-004 có 1 lỗi.
- BI-005 được chấp nhận vì số lượng bằng 1 và đơn giá bằng 0 là các giá trị biên hợp lệ theo quy tắc đã nêu.
- `ValidRows` có 2 dòng; `InvalidRows` có 3 dòng; `ErrorDetails` có 6 dòng.
- Bảng expected có 5 test; nếu hàm đúng thì `FailedTests` có 0 dòng và mọi `TestPass` đều true.
- Truyền `"not-a-record"` vào tham số `row as record` tạo lỗi thực thi được bắt bởi `try`; lỗi này không nên bị nhập chung với list lỗi nghiệp vụ.

**Ghi nhớ:** Kiểm thử hàm M cần input nhỏ có chủ đích, expected độc lập, actual result và assertion rõ ràng. Dùng `try` để bắt lỗi thực thi, trả danh sách lỗi nghiệp vụ để audit, chạy regression tests sau mỗi lần sửa và kiểm tra cả cấp dòng lẫn cấp bảng. Chỉ đưa hàm vào luồng BI sau khi các test quan trọng đều PASS.
