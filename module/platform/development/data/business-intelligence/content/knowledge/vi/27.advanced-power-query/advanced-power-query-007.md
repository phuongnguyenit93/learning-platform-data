# Phát hiện khóa không duy nhất trước khi mở rộng kết quả Merge

## 1. Vì sao cần kiểm tra khóa trước khi Merge?

Trong công việc **Business Intelligence (BI)**, Power Query thường được dùng để kết hợp bảng giao dịch với danh mục sản phẩm, cửa hàng, khách hàng hoặc bảng mục tiêu. Một thao tác Merge có thể chạy thành công nhưng vẫn làm sai báo cáo nếu khóa ở bảng tra cứu không duy nhất.

Ví dụ, bảng bán hàng có một dòng cho sản phẩm `P-300`, giá trị thuần 150.000 VND. Bảng danh mục lại có hai dòng cùng mã `P-300`. Khi Merge theo mã sản phẩm rồi mở rộng các cột danh mục, dòng bán hàng đó có thể xuất hiện hai lần. Tổng tiền tăng thêm 150.000 VND dù không có giao dịch mới.

Lỗi này nguy hiểm vì bảng sau Merge vẫn có vẻ hợp lệ: tên sản phẩm, nhóm hàng và giá trị đều có dữ liệu; PivotTable vẫn tính được; biểu đồ vẫn vẽ. Sai lệch chỉ lộ ra khi đối chiếu tổng, số dòng hoặc một chiều phân tích khác.

Trong bài học này, ta sẽ xây dựng một quy trình kiểm soát trước và sau Merge:

1. Xác định grain và cardinality mong muốn giữa hai bảng.
2. Chuẩn hóa khóa theo quy tắc thống nhất, giữ mã định danh ở dạng Text.
3. Tách khóa rỗng và phát hiện khóa trùng bằng `Table.Group`.
4. Kiểm tra các bản ghi trùng có cùng thuộc tính hay xung đột thuộc tính.
5. Chỉ Merge khi khóa phía tra cứu đã đạt quy tắc duy nhất.
6. Đếm số dòng khớp trong bảng lồng trước khi Expand.
7. Kiểm tra số dòng, số khóa, bản ghi không khớp và tổng tiền sau Merge.
8. Xử lý đúng trường hợp khóa ghép và dimension có lịch sử hiệu lực.

Bài thuộc chương **Power Query nâng cao** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 2. Hiểu cardinality trước khi chọn kiểu Merge

Merge trong Power Query ghép hai bảng theo một hoặc nhiều cột khóa. Kết quả ban đầu thường chứa một cột dạng **Table** lồng ở mỗi dòng của bảng bên trái. Khi Expand cột đó, các dòng phù hợp từ bảng bên phải được mở rộng thành các dòng kết quả.

Vì vậy, cần xác định quan hệ mong muốn trước khi nhấn Expand:

| Cardinality | Ý nghĩa | Ví dụ | Điều cần kiểm soát |
|---|---|---|---|
| One-to-one (1:1) | Mỗi khóa có tối đa một dòng ở cả hai phía | Một mã nhân viên – một hồ sơ hiện hành | Khóa duy nhất ở cả hai bảng |
| Many-to-one (N:1) | Nhiều dòng bên trái cùng tham chiếu một dòng bên phải | Nhiều giao dịch – một sản phẩm | Khóa phía tra cứu phải duy nhất |
| One-to-many (1:N) | Một dòng bên trái khớp nhiều dòng bên phải | Một đơn hàng – nhiều dòng chi tiết | Chỉ dùng nếu mở rộng thành nhiều dòng là đúng grain |
| Many-to-many (N:N) | Cả hai phía đều có thể lặp khóa | Sản phẩm – chiến dịch qua bảng bridge | Phải định nghĩa cách phân bổ, tránh nhân KPI |

Trong mô hình BI phổ biến, bảng fact chứa nhiều giao dịch cùng mã sản phẩm, còn dimension sản phẩm có một dòng cho mỗi mã sản phẩm hiện hành. Đây là quan hệ **many-to-one từ Fact sang Dimension**. Khóa sản phẩm trong dimension phải duy nhất trong phạm vi hiệu lực mà báo cáo sử dụng.

### 2.1. Expand có thể nhân dòng như thế nào?

Giả sử mỗi dòng Fact có `m` dòng khớp trong bảng bên phải:

- Nếu `m = 0` và dùng Left Outer, dòng Fact vẫn được giữ lại; các cột mở rộng nhận giá trị null.
- Nếu `m = 1`, dòng Fact tạo ra một dòng kết quả.
- Nếu `m = 2`, dòng Fact tạo ra hai dòng kết quả sau Expand.
- Nếu `m = 3`, dòng Fact tạo ra ba dòng kết quả.

Với Left Outer Join, số dòng sau Expand về nguyên tắc là:

\[
\text{Rows}_{after} = \sum_{i=1}^{n}\max(1,m_i)
\]

Trong đó `n` là số dòng Fact và `m_i` là số dòng bên phải khớp với dòng Fact thứ `i`.

Nếu kỳ vọng quan hệ N:1, mỗi `m_i` chỉ được là 0 hoặc 1. Khi đó số dòng sau Expand phải bằng số dòng Fact trước Merge. Nếu có `m_i > 1`, khóa phía tra cứu đang mơ hồ hoặc quy tắc join chưa đầy đủ.

### 2.2. Khóa trùng ở Fact không giống khóa trùng ở Dimension

Fact có nhiều dòng cùng `ProductCode` là bình thường: một sản phẩm có thể được bán nhiều lần. Điều cần kiểm là `ProductCode` ở bảng Dimension có duy nhất hay không.

Không được kết luận một khóa là lỗi chỉ vì nó xuất hiện nhiều lần trong Fact. Hãy hỏi: **một dòng trong mỗi bảng đại diện cho điều gì, và bảng nào được kỳ vọng có một dòng cho mỗi khóa?**

## 3. Tình huống mẫu: danh mục sản phẩm có mã trùng

Giả sử nhóm BI nhận hai bảng:

**FactSales** — mỗi dòng là một dòng bán hàng đã ghi nhận:

| SalesLineID | ProductCode | Quantity | NetAmountVnd |
|---|---|---:|---:|
| F-001 | P-100 | 2 | 200.000 |
| F-002 | P-200 | 1 | 150.000 |
| F-003 | P-100 | 1 | 100.000 |
| F-004 | P-300 | 3 | 150.000 |

**DimProduct** — danh mục sản phẩm:

| ProductCode | ProductName | Category | SourceUpdated |
|---|---|---|---|
| P-100 | Trà xanh | Đồ uống | 28/11/2026 |
| P-200 | Cà phê | Đồ uống | 28/11/2026 |
| P-300 | Cốc sứ | Phụ kiện | 29/11/2026 |
| P-300 | Cốc 350 ml | Đồ dùng | 30/11/2026 |

Fact có bốn dòng và tổng tiền:

```text
200.000 + 150.000 + 100.000 + 150.000
= 600.000 VND
```

`P-100` xuất hiện hai lần trong Fact, nhưng chỉ có một dòng trong Dimension nên không gây nhân dòng. `P-300` xuất hiện một lần trong Fact nhưng có hai dòng trong Dimension. Nếu Merge theo `ProductCode` rồi Expand, dòng F-004 bị nhân thành hai dòng:

| SalesLineID | ProductCode | NetAmountVnd | ProductName |
|---|---|---:|---|
| F-001 | P-100 | 200.000 | Trà xanh |
| F-002 | P-200 | 150.000 | Cà phê |
| F-003 | P-100 | 100.000 | Trà xanh |
| F-004 | P-300 | 150.000 | Cốc sứ |
| F-004 | P-300 | 150.000 | Cốc 350 ml |

Kết quả có năm dòng và tổng thành 750.000 VND. Báo cáo bị tăng sai 150.000 VND.

Hai dòng `P-300` có thuộc tính khác nhau. Đây không chỉ là hai bản sao giống hệt nhau; đó là một xung đột danh mục cần chủ dữ liệu quyết định mã nào đúng, hay khóa cần thêm thuộc tính khác.

## 4. Kiểm tra khóa trùng ngay trong Power Query Editor

Trước khi viết M, có thể kiểm tra bằng giao diện:

1. Nạp bảng Dimension vào Power Query.
2. Chọn cột khóa `ProductCode`.
3. Dùng **Group By** ở chế độ Advanced.
4. Group theo `ProductCode`.
5. Tạo phép tổng hợp **Count Rows**.
6. Lọc `Count Rows` lớn hơn 1.
7. Giữ kết quả thành query riêng, ví dụ `DimProduct_DuplicateKeys`.

Một query khác có thể lọc khóa null/rỗng. Không gộp null vào một mã hợp lệ chỉ vì nhiều dòng cùng trống.

**Lưu ý:** Remove Duplicates trong giao diện không phải quy trình giải quyết xung đột. Nó có thể loại dòng mà không cho biết bản ghi nào được giữ, vì vậy chỉ dùng khi đã có quy tắc rõ về bản ghi trùng và đã xác nhận dữ liệu bị loại là bản sao có thể bỏ.

## 5. Chuẩn hóa khóa trước khi Group hoặc Merge

Khóa nhìn giống nhau chưa chắc bằng nhau. Một số nguyên nhân:

- Khoảng trắng đầu/cuối: `P-100` và ` P-100 `.
- Chữ hoa/chữ thường: `p-100` và `P-100`.
- Ký tự điều khiển hoặc khoảng trắng không ngắt dòng.
- Một bảng lưu mã là Text, bảng khác lưu là Number.
- Mã có số 0 đầu bị mất khi nhập thành Number.
- Hai hệ thống dùng mã giống nhau nhưng thuộc hai công ty hoặc quốc gia khác nhau.

Hãy chuẩn hóa theo một quy tắc đã được chủ dữ liệu chấp thuận và áp dụng **giống nhau ở cả hai phía**.

### 5.1. Hàm chuẩn hóa khóa Text

Ví dụ hàm M:

```powerquery
(value as any) as nullable text =>
let
    RawText =
        if value = null
        then null
        else Text.From(value, "en-US"),
    ReplaceNbsp =
        if RawText = null
        then null
        else Text.Replace(
            Text.Clean(RawText),
            Character.FromNumber(160),
            " "
        ),
    Cleaned =
        if ReplaceNbsp = null
        then null
        else Text.Upper(Text.Trim(ReplaceNbsp)),
    Result =
        if Cleaned = null or Cleaned = ""
        then null
        else Cleaned
in
    Result
```

Hàm này:

1. Giữ null là null.
2. Chuyển giá trị sang Text theo quy tắc chuyển đổi đã chọn.
3. Loại ký tự điều khiển bằng `Text.Clean`.
4. Thay NBSP (U+00A0) bằng khoảng trắng thường.
5. Trim khoảng trắng đầu/cuối.
6. Chuẩn hóa chữ hoa.
7. Trả null nếu kết quả rỗng.

Không tự động bỏ mọi dấu gạch, dấu chấm hoặc ký tự phân cách. `AB-01` và `AB01` chỉ được coi là cùng mã nếu hợp đồng dữ liệu nói rõ như vậy.

**Quan trọng về số 0 đầu:** nếu nguồn đã đọc mã `00123` thành số `123`, `Text.From(123)` chỉ trả `"123"`. Hàm chuẩn hóa không thể biết cần khôi phục bao nhiêu số 0. Hãy đặt kiểu Text ngay ở nguồn hoặc chỉ dùng `Text.PadStart` khi độ dài mã cố định đã được xác nhận.

### 5.2. Thêm cột khóa chuẩn hóa ở Fact và Dimension

Trong mỗi query, tạo cột mới:

```powerquery
FactWithKey =
    Table.AddColumn(
        FactTyped,
        "ProductCode_Key",
        each NormalizeKey([ProductCode]),
        type nullable text
    )
```

```powerquery
DimWithKey =
    Table.AddColumn(
        DimTyped,
        "ProductCode_Key",
        each NormalizeKey([ProductCode]),
        type nullable text
    )
```

Không ghi đè cột mã gốc. Giữ `ProductCode` để truy vết và dùng `ProductCode_Key` cho phép nối. Nếu chuẩn hóa làm hai mã khác nhau trở thành cùng một giá trị, hãy kiểm tra xung đột trước khi Merge.

## 6. Tách khóa thiếu khỏi tập khóa hợp lệ

Khóa null hoặc rỗng cần được báo cáo riêng. Nếu cả hai bảng có nhiều dòng null, không để chúng trở thành một nhóm khóa có vẻ hợp lệ.

```powerquery
DimValidKeys =
    Table.SelectRows(
        DimWithKey,
        each [ProductCode_Key] <> null
    )
```

```powerquery
DimMissingKeys =
    Table.SelectRows(
        DimWithKey,
        each [ProductCode_Key] = null
    )
```

Làm tương tự với Fact:

```powerquery
FactMissingKeys =
    Table.SelectRows(
        FactWithKey,
        each [ProductCode_Key] = null
    )
```

Các câu hỏi cần trả lời:

- Bao nhiêu dòng Dimension thiếu mã?
- Bao nhiêu dòng Fact không thể tra cứu vì mã thiếu?
- Các dòng thiếu mã có thuộc cùng batch hoặc nguồn không?
- Có được phép giữ dòng Fact thiếu mã với nhãn `MISSING_PRODUCT_KEY` không?
- Ai chịu trách nhiệm sửa dữ liệu nguồn?

Không tự gán một mã mặc định như `UNKNOWN` vào khóa nếu chưa có chính sách. Nếu cần nhóm “Không xác định” cho báo cáo, hãy tạo một dimension member riêng theo thiết kế mô hình, đồng thời giữ trạng thái ngoại lệ để biết bản ghi nào chưa ánh xạ.

## 7. Phát hiện khóa trùng bằng Table.Group

`Table.Group` gom các dòng theo khóa và cho phép tính số dòng trong mỗi nhóm:

```powerquery
DimKeyCounts =
    Table.Group(
        DimValidKeys,
        {"ProductCode_Key"},
        {
            {
                "KeyCount",
                each Table.RowCount(_),
                Int64.Type
            }
        }
    )
```

Lọc các khóa có hơn một dòng:

```powerquery
DimDuplicateKeys =
    Table.SelectRows(
        DimKeyCounts,
        each [KeyCount] > 1
    )
```

Với dữ liệu mẫu, kết quả:

| ProductCode_Key | KeyCount |
|---|---:|
| P-300 | 2 |

Nếu Dimension có 100.000 dòng nhưng `DimDuplicateKeys` có 12 khóa, điều đó có nghĩa 12 khóa có nhiều hơn một dòng. Không được kết luận chỉ có 12 dòng bị ảnh hưởng; một khóa có thể có 2, 3 hoặc nhiều dòng. Hãy tính tổng số dòng thuộc các nhóm trùng để đo quy mô xử lý.

### 7.1. Lấy chi tiết các dòng thuộc khóa trùng

Để xem các bản ghi cụ thể:

```powerquery
DimDuplicateRowsNested =
    Table.NestedJoin(
        DimValidKeys,
        {"ProductCode_Key"},
        DimDuplicateKeys,
        {"ProductCode_Key"},
        "DuplicateKey",
        JoinKind.Inner
    ),

DimDuplicateRows =
    Table.RemoveColumns(
        DimDuplicateRowsNested,
        {"DuplicateKey"}
    )
```

Query `DimDuplicateRows` giữ lại các cột gốc của những dòng có khóa trùng. Có thể đưa query này ra sheet kiểm tra hoặc lưu vào luồng Data Quality để chủ danh mục xử lý.

### 7.2. Phân biệt khóa trùng và bản ghi trùng hoàn toàn

Hai trường hợp khác nhau:

| Loại | Ví dụ | Ý nghĩa |
|---|---|---|
| Trùng khóa, thuộc tính giống nhau | P-300 xuất hiện hai lần, cùng tên và nhóm | Có thể là bản sao do nạp lại |
| Trùng khóa, thuộc tính khác nhau | P-300 có hai tên hoặc nhóm hàng khác nhau | Xung đột dữ liệu hoặc thiếu chiều khóa |

Không nên chỉ đếm số khóa trùng. Hãy so sánh các thuộc tính mô tả, nguồn cập nhật, trạng thái hiệu lực và thời điểm thay đổi để xác định nguyên nhân.

## 8. Chặn Merge khi Dimension chưa đạt tính duy nhất

Trong một query kiểm soát, có thể dừng bằng `Error.Record` nếu phát hiện khóa trùng:

```powerquery
DimChecked =
    if Table.RowCount(DimDuplicateKeys) > 0 then
        error Error.Record(
            "NonUniqueDimensionKey",
            "DimProduct có ProductCode_Key không duy nhất.",
            [
                DuplicateKeyCount =
                    Table.RowCount(DimDuplicateKeys),
                Sample =
                    Table.FirstN(DimDuplicateKeys, 20)
            ]
        )
    else
        DimValidKeys
```

`error` khiến query phụ thuộc không tiếp tục trả về một bảng đã được coi là hợp lệ. Đây là cách **fail closed**: có lỗi khóa thì không âm thầm công bố kết quả.

Trong môi trường vận hành, nên có hai query:

- `DimProduct_DuplicateKeys`: luôn trả danh sách lỗi để người dùng xem.
- `FactSales_Enriched`: chỉ trả kết quả nếu query kiểm tra khóa đạt.

Nếu chỉ tạo query lỗi rồi không có query báo cáo nào phụ thuộc vào nó, Power Query có thể không thực thi kiểm tra khi làm mới các query khác. Hãy thiết kế dependency để query công bố thực sự phụ thuộc vào bước xác thực.

## 9. Merge dưới dạng bảng lồng trước khi Expand

Sau khi Dimension đã được kiểm tra, thực hiện Left Outer Merge:

```powerquery
Merged =
    Table.NestedJoin(
        FactWithKey,
        {"ProductCode_Key"},
        DimChecked,
        {"ProductCode_Key"},
        "Product",
        JoinKind.LeftOuter
    )
```

`Table.NestedJoin` tạo cột `Product` có giá trị là một bảng lồng ở mỗi dòng Fact. **Chưa Expand ngay.** Trước tiên hãy đếm số dòng khớp:

```powerquery
WithMatchCount =
    Table.AddColumn(
        Merged,
        "ProductMatchCount",
        each Table.RowCount([Product]),
        Int64.Type
    )
```

Phân loại:

```powerquery
UnmatchedFacts =
    Table.SelectRows(
        WithMatchCount,
        each [ProductMatchCount] = 0
    )
```

```powerquery
AmbiguousFacts =
    Table.SelectRows(
        WithMatchCount,
        each [ProductMatchCount] > 1
    )
```

Kỳ vọng đối với quan hệ Fact many-to-one Dimension:

- `ProductMatchCount = 1`: khớp đúng một dòng.
- `ProductMatchCount = 0`: không tìm thấy Dimension; cần xử lý hoặc giữ trạng thái chưa ánh xạ.
- `ProductMatchCount > 1`: mơ hồ; không được Expand vào báo cáo KPI.

Nếu kiểm tra Dimension đã PASS thì trường hợp `>1` không nên xảy ra. Kiểm tra ở bảng lồng là lớp bảo vệ thứ hai, giúp phát hiện sai khóa, sai bước chuẩn hóa hoặc thay đổi nguồn ngoài dự kiến.

### 9.1. Chỉ Expand sau khi số dòng khớp đã được kiểm soát

```powerquery
Expanded =
    Table.ExpandTableColumn(
        WithMatchCount,
        "Product",
        {"ProductName", "Category"},
        {"ProductName", "Category"}
    )
```

Trước khi dùng `Expanded`, chặn trường hợp mơ hồ:

```powerquery
ExpandedChecked =
    if Table.RowCount(AmbiguousFacts) > 0 then
        error Error.Record(
            "AmbiguousMerge",
            "Có dòng Fact khớp nhiều hơn một dòng Dimension.",
            [
                AmbiguousFactCount =
                    Table.RowCount(AmbiguousFacts)
            ]
        )
    else
        Expanded
```

Nếu doanh nghiệp cho phép Fact không có Dimension, giữ các dòng không khớp và tạo trạng thái `UNMATCHED_PRODUCT`. Nếu Dimension là bắt buộc để tính KPI, hãy dừng công bố hoặc đưa dòng không khớp vào vùng ngoại lệ theo chính sách.

## 10. Kiểm tra số dòng trước và sau Expand

Với quan hệ many-to-one, số dòng Fact phải được bảo toàn:

```powerquery
FactRowCount = Table.RowCount(FactWithKey),
ExpandedRowCount = Table.RowCount(ExpandedChecked),

RowCountChecked =
    if ExpandedRowCount <> FactRowCount then
        error Error.Record(
            "RowCountChanged",
            "Số dòng sau Merge/Expand không khớp Fact.",
            [
                Before = FactRowCount,
                After = ExpandedRowCount
            ]
        )
    else
        ExpandedChecked
```

Nếu không muốn dừng chỉ vì Fact có khóa không khớp, kiểm tra `ProductMatchCount > 1` và số dòng riêng. Left Outer Join giữ dòng không khớp, do đó row count vẫn phải bằng Fact khi không có khóa nào khớp nhiều dòng.

### 10.1. Đối chiếu tổng tiền

Trước Merge:

```powerquery
FactNetTotal =
    List.Sum(
        List.RemoveNulls(FactWithKey[NetAmountVnd])
    )
```

Sau Expand:

```powerquery
ExpandedNetTotal =
    List.Sum(
        List.RemoveNulls(RowCountChecked[NetAmountVnd])
    )
```

So sánh:

```powerquery
TotalChecked =
    if ExpandedNetTotal <> FactNetTotal then
        error Error.Record(
            "NetAmountChanged",
            "Tổng tiền thay đổi sau Merge/Expand.",
            [
                Before = FactNetTotal,
                After = ExpandedNetTotal
            ]
        )
    else
        RowCountChecked
```

Kiểm tra tổng tiền là một kiểm soát bổ sung, không thay thế kiểm tra khóa. Hai lỗi bù trừ có thể khiến tổng vẫn khớp; kiểm tra số dòng, khóa và phân nhóm vẫn cần thiết.

## 11. Một query M hoàn chỉnh cho quan hệ Fact many-to-one Dimension

Ví dụ sau giả định hai Excel Table tên `FactSales` và `DimProduct` đã được nạp vào workbook. Bảng Fact có cột `SalesLineID`, `ProductCode`, `BusinessDate`, `NetAmountVnd`; bảng Dimension có `ProductCode`, `ProductName`, `Category`, `SourceUpdated`.

```powerquery
let
    NormalizeKey = (value as any) as nullable text =>
        let
            RawText =
                if value = null
                then null
                else Text.From(value, "en-US"),
            ReplaceNbsp =
                if RawText = null
                then null
                else Text.Replace(
                    Text.Clean(RawText),
                    Character.FromNumber(160),
                    " "
                ),
            Cleaned =
                if ReplaceNbsp = null
                then null
                else Text.Upper(Text.Trim(ReplaceNbsp)),
            Result =
                if Cleaned = null or Cleaned = ""
                then null
                else Cleaned
        in
            Result,

    FactSource =
        Excel.CurrentWorkbook(){[Name = "FactSales"]}[Content],
    DimSource =
        Excel.CurrentWorkbook(){[Name = "DimProduct"]}[Content],

    FactTyped =
        Table.TransformColumnTypes(
            FactSource,
            {
                {"SalesLineID", type text},
                {"ProductCode", type text},
                {"BusinessDate", type date},
                {"NetAmountVnd", Int64.Type}
            },
            "vi-VN"
        ),
    DimTyped =
        Table.TransformColumnTypes(
            DimSource,
            {
                {"ProductCode", type text},
                {"ProductName", type text},
                {"Category", type text},
                {"SourceUpdated", type date}
            },
            "vi-VN"
        ),

    FactWithKey =
        Table.AddColumn(
            FactTyped,
            "ProductCode_Key",
            each NormalizeKey([ProductCode]),
            type nullable text
        ),
    DimWithKey =
        Table.AddColumn(
            DimTyped,
            "ProductCode_Key",
            each NormalizeKey([ProductCode]),
            type nullable text
        ),

    DimValidKeys =
        Table.SelectRows(
            DimWithKey,
            each [ProductCode_Key] <> null
        ),
    DimMissingKeys =
        Table.SelectRows(
            DimWithKey,
            each [ProductCode_Key] = null
        ),

    DimKeyCounts =
        Table.Group(
            DimValidKeys,
            {"ProductCode_Key"},
            {
                {
                    "KeyCount",
                    each Table.RowCount(_),
                    Int64.Type
                }
            }
        ),
    DimDuplicateKeys =
        Table.SelectRows(
            DimKeyCounts,
            each [KeyCount] > 1
        ),
    DimChecked =
        if Table.RowCount(DimDuplicateKeys) > 0 then
            error Error.Record(
                "NonUniqueDimensionKey",
                "DimProduct có khóa sản phẩm không duy nhất.",
                [
                    DuplicateKeyCount =
                        Table.RowCount(DimDuplicateKeys),
                    Sample =
                        Table.FirstN(DimDuplicateKeys, 20)
                ]
            )
        else
            DimValidKeys,

    Merged =
        Table.NestedJoin(
            FactWithKey,
            {"ProductCode_Key"},
            DimChecked,
            {"ProductCode_Key"},
            "Product",
            JoinKind.LeftOuter
        ),
    WithMatchCount =
        Table.AddColumn(
            Merged,
            "ProductMatchCount",
            each Table.RowCount([Product]),
            Int64.Type
        ),
    UnmatchedFacts =
        Table.SelectRows(
            WithMatchCount,
            each [ProductMatchCount] = 0
        ),
    AmbiguousFacts =
        Table.SelectRows(
            WithMatchCount,
            each [ProductMatchCount] > 1
        ),
    Expanded =
        Table.ExpandTableColumn(
            WithMatchCount,
            "Product",
            {"ProductName", "Category"},
            {"ProductName", "Category"}
        ),
    ExpandedChecked =
        if Table.RowCount(AmbiguousFacts) > 0 then
            error Error.Record(
                "AmbiguousMerge",
                "Có Fact khớp nhiều dòng Dimension.",
                [
                    AmbiguousFactCount =
                        Table.RowCount(AmbiguousFacts)
                ]
            )
        else
            Expanded,

    FactRowCount = Table.RowCount(FactWithKey),
    ExpandedRowCount = Table.RowCount(ExpandedChecked),
    RowCountChecked =
        if ExpandedRowCount <> FactRowCount then
            error Error.Record(
                "RowCountChanged",
                "Số dòng sau Expand không khớp Fact.",
                [
                    Before = FactRowCount,
                    After = ExpandedRowCount
                ]
            )
        else
            ExpandedChecked,

    FactNetTotal =
        List.Sum(
            List.RemoveNulls(FactWithKey[NetAmountVnd])
        ),
    ExpandedNetTotal =
        List.Sum(
            List.RemoveNulls(RowCountChecked[NetAmountVnd])
        ),
    TotalChecked =
        if ExpandedNetTotal <> FactNetTotal then
            error Error.Record(
                "NetAmountChanged",
                "Tổng tiền thay đổi sau Merge/Expand.",
                [
                    Before = FactNetTotal,
                    After = ExpandedNetTotal
                ]
            )
        else
            RowCountChecked
in
    TotalChecked
```

### 11.1. Cách đọc kết quả của query

Với danh mục mẫu có hai dòng `P-300`, query sẽ dừng ở bước `DimChecked` và trả lỗi `NonUniqueDimensionKey`. Nó không tạo ra bảng đã nhân dòng để dashboard sử dụng.

Để xem lỗi chi tiết, tạo query riêng tham chiếu tới `DimWithKey`, `DimKeyCounts` và `DimDuplicateKeys`. Trong Power Query, mỗi query có thể được tạo bằng **Reference** để tái sử dụng bước chuẩn hóa; không cần sao chép lại toàn bộ logic.

Khi danh mục đã được sửa và mỗi mã hợp lệ chỉ còn một dòng, query tiếp tục Merge. `UnmatchedFacts` vẫn cho phép nhóm BI xem những mã Fact chưa có trong danh mục.

## 12. Đừng dùng Remove Duplicates để che xung đột

Một cách thường thấy:

```powerquery
DimOneRowPerProduct =
    Table.Distinct(
        DimWithKey,
        {"ProductCode_Key"}
    )
```

Cách này chỉ phù hợp khi tổ chức đã xác nhận các dòng trùng là bản sao có thể bỏ và không có khác biệt nghiệp vụ cần giữ. Với các dòng cùng khóa nhưng khác `ProductName`, `Category`, trạng thái hoặc ngày hiệu lực, `Table.Distinct` không giải quyết câu hỏi **dòng nào đúng**.

Ngoài ra, khi Power Query tối ưu hoặc query folding, không nên dựa vào `Table.Distinct` để bảo đảm một dòng cụ thể được giữ lại. Kết quả giữ lại không phải quy tắc chọn bản ghi có ý nghĩa nghiệp vụ.

### 12.1. Khi có quy tắc chọn bản ghi rõ ràng

Ví dụ, chủ danh mục xác nhận mỗi sản phẩm có nhiều bản cập nhật nhưng báo cáo cần bản ghi có `SourceUpdated` mới nhất. Cần có thêm khóa phụ `MasterRowID` để xử lý trường hợp hai bản ghi cùng ngày cập nhật:

```powerquery
Grouped =
    Table.Group(
        DimValidKeys,
        {"ProductCode_Key"},
        {
            {
                "Rows",
                each
                    Table.Sort(
                        _,
                        {
                            {"SourceUpdated", Order.Descending},
                            {"MasterRowID", Order.Ascending}
                        }
                    ),
                type table
            }
        }
    ),

ChosenRows =
    Table.AddColumn(
        Grouped,
        "Chosen",
        each Table.FirstN([Rows], 1),
        type table
    ),

DimResolved =
    Table.ExpandTableColumn(
        ChosenRows,
        "Chosen",
        {"ProductName", "Category", "SourceUpdated", "MasterRowID"},
        {"ProductName", "Category", "SourceUpdated", "MasterRowID"}
    )
```

Đây là một **quy tắc giải quyết có chủ đích**, không phải cách sửa mặc định. Chỉ dùng khi `SourceUpdated` thật sự biểu thị phiên bản cần dùng và `MasterRowID` tạo thứ tự ổn định. Nếu hai dòng cùng ngày nhưng có ý nghĩa khác nhau, cần đưa về chủ danh mục thay vì tự chọn theo thứ tự.

Không xóa query `DimDuplicateKeys` sau khi đã tạo `DimResolved`. Vẫn cần lưu số khóa trùng và số dòng được giải quyết để theo dõi chất lượng master.

## 13. Khóa ghép: có thể khóa đơn chưa đủ

Một mã sản phẩm có thể được tái sử dụng giữa nhiều công ty hoặc quốc gia. Khi đó khóa thật có thể là tổ hợp:

`CompanyCode + ProductCode`

Ví dụ:

| CompanyCode | ProductCode | ProductName |
|---|---|---|
| VN01 | 00125 | Nước khoáng |
| VN02 | 00125 | Phụ kiện |

Nếu chỉ Merge bằng `ProductCode`, dòng Fact của VN01 có thể khớp cả hai dòng. Đây không nhất thiết là dữ liệu trùng; khóa nối đang thiếu một thành phần.

### 13.1. Group theo nhiều cột

```powerquery
DimCompositeCounts =
    Table.Group(
        DimValidKeys,
        {"CompanyCode_Key", "ProductCode_Key"},
        {
            {
                "KeyCount",
                each Table.RowCount(_),
                Int64.Type
            }
        }
    )
```

```powerquery
DimCompositeDuplicates =
    Table.SelectRows(
        DimCompositeCounts,
        each [KeyCount] > 1
    )
```

### 13.2. Merge theo nhiều cột

```powerquery
MergedComposite =
    Table.NestedJoin(
        FactWithCompositeKey,
        {"CompanyCode_Key", "ProductCode_Key"},
        DimWithCompositeKey,
        {"CompanyCode_Key", "ProductCode_Key"},
        "Product",
        JoinKind.LeftOuter
    )
```

Thứ tự danh sách cột ở hai phía phải tương ứng. Trong giao diện Merge, chọn các cột ghép theo cùng thứ tự ở bảng trên và bảng dưới.

Ưu tiên Merge trên nhiều cột riêng biệt. Nếu tự nối chuỗi thành một khóa, cần quy định dấu phân cách, xử lý null, kiểu dữ liệu và trường hợp giá trị chứa chính dấu phân cách đó. Một chuỗi ghép đơn giản như `Company & "-" & Product` có thể tạo va chạm nếu dữ liệu không được chuẩn hóa.

## 14. Dimension có lịch sử hiệu lực (SCD Type 2)

Không phải mọi khóa lặp trong Dimension đều là lỗi. Với **Slowly Changing Dimension Type 2**, cùng một mã tự nhiên có thể có nhiều phiên bản theo thời gian:

| ProductCode | ProductName | ValidFrom | ValidTo |
|---|---|---|---|
| P-100 | Trà xanh | 01/01/2025 | 01/07/2026 |
| P-100 | Trà xanh cao cấp | 01/07/2026 | null |

Nếu báo cáo cần tên sản phẩm đúng tại ngày giao dịch, Merge chỉ theo `ProductCode` sẽ trả cả hai phiên bản. Khóa tự nhiên không duy nhất trên toàn lịch sử, nhưng có thể duy nhất tại một thời điểm.

Quy tắc đúng là:

1. Merge theo mã tự nhiên để lấy các phiên bản có cùng mã.
2. Lọc các phiên bản mà `ValidFrom <= BusinessDate`.
3. Đồng thời yêu cầu `ValidTo` là null hoặc `BusinessDate < ValidTo`.
4. Đếm số phiên bản còn hiệu lực.
5. Chỉ chấp nhận đúng một phiên bản cho mỗi sự kiện nếu mô hình yêu cầu ánh xạ duy nhất.

Ví dụ:

```powerquery
JoinedHistory =
    Table.NestedJoin(
        FactWithKey,
        {"ProductCode_Key"},
        DimHistoryWithKey,
        {"ProductCode_Key"},
        "ProductHistory",
        JoinKind.LeftOuter
    ),

WithValidVersions =
    Table.AddColumn(
        JoinedHistory,
        "ValidProductRows",
        each
            let
                FactDate = [BusinessDate],
                Candidates = [ProductHistory]
            in
                Table.SelectRows(
                    Candidates,
                    (d) =>
                        d[ValidFrom] <= FactDate
                        and (
                            d[ValidTo] = null
                            or FactDate < d[ValidTo]
                        )
                ),
        type table
    ),

WithEffectiveCount =
    Table.AddColumn(
        WithValidVersions,
        "EffectiveMatchCount",
        each Table.RowCount([ValidProductRows]),
        Int64.Type
    )
```

Diễn giải `EffectiveMatchCount`:

- `0`: không có phiên bản hiệu lực tại ngày giao dịch.
- `1`: tìm thấy đúng một phiên bản.
- `>1`: các khoảng hiệu lực bị chồng lấn hoặc quy tắc thời gian chưa đủ.

Nếu `ValidTo` được định nghĩa là ngày cuối **bao gồm**, điều kiện phải dùng `FactDate <= ValidTo`; nếu `ValidTo` là mốc kết thúc **không bao gồm**, dùng `< ValidTo`. Phải thống nhất quy ước biên ngày với chủ dữ liệu. Ví dụ trên dùng khoảng nửa mở `[ValidFrom, ValidTo)`.

### 14.1. Kiểm tra khoảng hiệu lực chồng lấn

Với một mã sản phẩm, hai khoảng `[01/01, 01/07)` và `[01/07, 01/10)` không chồng lấn. Hai khoảng `[01/01, 01/08)` và `[01/07, 01/10)` chồng lấn từ ngày 01/07 đến trước 01/08.

Không giải quyết SCD2 bằng cách lấy bản ghi `SourceUpdated` mới nhất cho mọi giao dịch. Làm vậy có thể gán tên hoặc nhóm hiện tại cho giao dịch lịch sử, khiến báo cáo quá khứ thay đổi sai.

## 15. Kiểm tra unmatched bằng Left Anti Join

Sau khi chuẩn hóa khóa, cần biết những dòng Fact không tìm được Dimension. Dùng `JoinKind.LeftAnti`:

```powerquery
UnmatchedFactRows =
    Table.NestedJoin(
        FactWithKey,
        {"ProductCode_Key"},
        DimChecked,
        {"ProductCode_Key"},
        "Product",
        JoinKind.LeftAnti
    )
```

Left Anti trả các dòng bên trái không có dòng phù hợp ở bên phải. Query này hữu ích để:

- Phát hiện mã mới chưa được thêm vào danh mục.
- Tìm mã sai chính tả hoặc sai kiểu dữ liệu.
- Phát hiện mã có số 0 đầu đã bị mất.
- Theo dõi dữ liệu đến trước master.
- Định lượng doanh thu hoặc số giao dịch chưa được phân loại.

Không bỏ qua unmatched chỉ vì số dòng ít. Một dòng không ánh xạ có thể mang giá trị lớn hoặc thuộc cửa hàng mới mở.

## 16. Đối soát kết quả với dữ liệu mẫu

Với FactSales ở phần 3, trước Merge có:

| Chỉ tiêu | Giá trị |
|---|---:|
| Số dòng Fact | 4 |
| Số SalesLineID duy nhất | 4 |
| Tổng NetAmountVnd | 600.000 VND |

Nếu Dimension đã được sửa để `P-300` chỉ có một dòng, sau Left Outer Merge và Expand:

| Chỉ tiêu | Kết quả mong đợi |
|---|---:|
| Số dòng sau Expand | 4 |
| Số SalesLineID duy nhất | 4 |
| Số dòng khớp Dimension | 4 |
| Số dòng unmatched | 0 |
| Số dòng khớp nhiều hơn một Dimension | 0 |
| Tổng NetAmountVnd | 600.000 VND |

Nếu Dimension chưa sửa và có hai dòng P-300:

| Chỉ tiêu | Kết quả |
|---|---:|
| Số dòng Fact | 4 |
| Số dòng sau Expand | 5 |
| Số SalesLineID duy nhất | 4 |
| Số dòng khớp nhiều Dimension | 1 |
| Tổng NetAmountVnd sau Expand | 750.000 VND |
| Sai lệch so với Fact | +150.000 VND |

**Số khóa duy nhất có thể vẫn là bốn**, dù số dòng tăng lên năm. Vì vậy cần kiểm cả số dòng và khóa theo đúng grain. Với bảng Fact một dòng mỗi `SalesLineID`, số `SalesLineID` distinct phải bằng số dòng trước và sau Merge.

## 17. Tối ưu hiệu năng và query folding

Phát hiện duplicate bằng `Table.Group` có thể tốn tài nguyên với bảng lớn. Hãy sắp xếp các bước để Power Query có thể đẩy thao tác về nguồn khi connector hỗ trợ query folding:

1. Chỉ chọn các cột cần thiết.
2. Lọc kỳ hoặc trạng thái trước khi Group nếu phạm vi nghiệp vụ cho phép.
3. Chuẩn hóa khóa theo quy tắc nhất quán.
4. Group theo khóa và đếm số dòng.
5. Lấy danh sách khóa trùng và chi tiết cần điều tra.
6. Chỉ Merge sau khi kiểm tra đạt.

### 17.1. Không dùng Table.Buffer như cách chữa duplicate

`Table.Buffer` có thể thay đổi hành vi đánh giá và ảnh hưởng query folding, nhưng **không làm khóa trùng trở thành duy nhất**. Nó cũng có thể tăng tiêu thụ bộ nhớ và làm chậm refresh nếu áp dụng không đúng chỗ.

Chỉ cân nhắc Buffer khi đã đo hiệu năng và hiểu tác động. Giải quyết cardinality bằng quy tắc dữ liệu, không bằng ép bảng vào bộ nhớ.

### 17.2. Tạo query kiểm tra riêng

Một cấu trúc query dễ vận hành:

| Query | Vai trò |
|---|---|
| `FactSales_Raw` | Đọc nguồn Fact |
| `DimProduct_Raw` | Đọc nguồn Dimension |
| `FactSales_Clean` | Đổi kiểu và chuẩn hóa khóa Fact |
| `DimProduct_Clean` | Đổi kiểu và chuẩn hóa khóa Dimension |
| `DimProduct_DuplicateKeys` | Danh sách khóa trùng |
| `DimProduct_MissingKeys` | Dòng Dimension thiếu khóa |
| `FactSales_UnmatchedProducts` | Dòng Fact không có Dimension |
| `FactSales_Enriched` | Kết quả Merge đã qua cổng kiểm tra |
| `Merge_Audit` | Số dòng, số khóa, match count và tổng trước/sau |

Có thể tắt **Enable load** cho query trung gian nếu không cần đưa chúng vào Data Model, nhưng vẫn giữ query kiểm tra để người vận hành truy cập khi có lỗi. Đảm bảo query công bố phụ thuộc vào bước kiểm tra, không chỉ tồn tại song song.

## 18. Các lỗi thường gặp khi Merge

| Triệu chứng | Nguyên nhân | Cách điều tra |
|---|---|---|
| Số dòng sau Expand tăng | Khóa bên phải có nhiều dòng khớp | Group và đếm khóa Dimension |
| Tổng doanh thu tăng | Fact bị nhân theo số match | So tổng trước/sau và MatchCount |
| Không tìm thấy mã nhìn có vẻ giống nhau | Khoảng trắng, hoa/thường, kiểu Text/Number | Chuẩn hóa hai phía, kiểm tra giá trị raw |
| Mã có số 0 đầu không khớp | Nguồn đã chuyển mã thành Number | Đọc lại từ nguồn dưới dạng Text; không đoán số 0 |
| Remove Duplicates cho kết quả không ổn định | Không có quy tắc chọn dòng rõ ràng | Group, sắp xếp theo trường nghiệp vụ và tie-breaker |
| SCD2 nhân giao dịch lịch sử | Merge chỉ theo mã tự nhiên | Lọc theo khoảng hiệu lực và ngày Fact |
| Một số dòng không có Category | Không tìm thấy Dimension hoặc khóa null | Left Anti, MissingKey và kiểm tra master |
| Query chậm sau khi thêm Group | Nguồn lớn, folding bị ngắt hoặc nhiều cột | Giới hạn cột, lọc ở nguồn, kiểm tra folding |
| Grand Total vẫn đúng nhưng dòng sai | Hai sai lệch bù trừ | So danh sách ID, row count và tổng theo nhóm |
| Khóa trùng do chuẩn hóa | Hai mã raw khác nhau trở thành cùng khóa | Kiểm tra bảng ánh xạ raw → normalized |

## 19. Bài thực hành độc lập: kiểm tra danh mục trước khi mở rộng Merge

**Tình huống giả định riêng:** nhóm BI nhận FactSales và DimProduct cho tháng 12/2026. Một dòng Fact là một dòng bán hàng. `SalesLineID` là khóa duy nhất của Fact. Dimension sản phẩm được kỳ vọng có một dòng cho mỗi `ProductCode` hiện hành. Mã sản phẩm là Text, phân biệt mã có số 0 đầu. Chỉ các dòng Fact có `ProductCode` hợp lệ được dùng để tra cứu; dòng không tìm thấy danh mục phải được ghi riêng để xử lý.

### 19.1. Bảng FactSales

| SalesLineID | ProductCode | Channel | NetAmountVnd |
|---|---|---|---:|
| L-001 | `A-010` | POS | 300.000 |
| L-002 | `B-020` | WEB | 250.000 |
| L-003 | `A-010` | WEB | 120.000 |
| L-004 | `C-030` | POS | 180.000 |
| L-005 | `D-040` | WEB | 90.000 |
| L-006 | `E-050` | POS | 60.000 |

### 19.2. Bảng DimProduct

| ProductCode | ProductName | Category | SourceUpdated |
|---|---|---|---|
| `A-010` | Nước ép cam | Đồ uống | 28/12/2026 |
| `B-020` | Bình giữ nhiệt | Phụ kiện | 28/12/2026 |
| `C-030` | Ly thủy tinh | Đồ dùng | 28/12/2026 |
| `C-030` | Ly thủy tinh 450 ml | Đồ dùng | 29/12/2026 |
| `D-040` | Sổ tay | Văn phòng phẩm | 28/12/2026 |
| ` E-050 ` | Túi vải | Phụ kiện | 28/12/2026 |

### 19.3. Yêu cầu

1. Chuẩn hóa `ProductCode` ở cả hai bảng bằng cùng một hàm; giải thích vì sao phải giữ cột raw.
2. Tạo `DimProduct_DuplicateKeys` bằng `Table.Group` và lọc `KeyCount > 1`.
3. Tạo `DimProduct_MissingKeys` để phát hiện mã null/rỗng.
4. Lấy chi tiết các dòng Dimension thuộc khóa trùng và xác định khóa cần chủ danh mục xử lý.
5. Merge Fact với Dimension bằng Left Outer nhưng chưa Expand; tạo `ProductMatchCount`.
6. Tạo danh sách `UnmatchedFacts` và `AmbiguousFacts`.
7. Tính số dòng và tổng tiền trước Merge; xác định kết quả kỳ vọng sau khi danh mục được sửa.
8. Giải thích vì sao không nên dùng `Table.Distinct` theo ProductCode để tự chọn một trong hai dòng `C-030`.
9. Đề xuất quy tắc xử lý nếu hai dòng `C-030` là hai phiên bản hợp lệ theo thời gian hiệu lực.

### 19.4. Gợi ý tự đối chiếu

Sau chuẩn hóa, `E-050` khớp với mã `E-050` dù dữ liệu Dimension có khoảng trắng đầu/cuối. `C-030` có hai dòng Dimension và là khóa không duy nhất.

```text
Fact row count = 6
Fact distinct SalesLineID = 6
Fact net total =
300.000 + 250.000 + 120.000 + 180.000 + 90.000 + 60.000
= 1.000.000 VND

Dim duplicate key = C-030
Dim duplicate row count for C-030 = 2

Before fixing Dimension:
L-004 matches 2 rows.
After Expand, row count = 7.
Net total after Expand = 1.180.000 VND.
```

Nếu chủ danh mục xác nhận chỉ một dòng `C-030` là hiện hành và sửa Dimension, kết quả sau Merge:

```text
Rows after Expand = 6
Distinct SalesLineID = 6
Unmatched Fact rows = 0
Ambiguous Fact rows = 0
Net total after Expand = 1.000.000 VND.
```

Nếu hai dòng `C-030` đại diện hai phiên bản lịch sử, không xóa tùy ý. Hãy dùng `ValidFrom`/`ValidTo` và ngày giao dịch để xác định phiên bản đúng; kiểm tra mỗi dòng Fact khớp đúng một khoảng hiệu lực.

## 20. Checklist trước khi Expand và công bố dữ liệu

- [ ] Đã xác định grain của Fact và Dimension.
- [ ] Đã xác định cardinality mong muốn: 1:1, N:1, 1:N hay N:N.
- [ ] Khóa nối được chuẩn hóa giống nhau ở hai phía và cột raw được giữ lại.
- [ ] Mã định danh được giữ kiểu Text, kể cả khi có số 0 đầu.
- [ ] Null/rỗng được tách riêng, không coi là khóa hợp lệ.
- [ ] Dimension đã được Group theo khóa và đếm số dòng.
- [ ] Có query riêng liệt kê khóa trùng và chi tiết các bản ghi liên quan.
- [ ] Đã phân biệt duplicate hoàn toàn với khóa trùng có thuộc tính xung đột.
- [ ] Không dùng Remove Duplicates hoặc Table.Distinct nếu chưa có quy tắc chọn dòng được duyệt.
- [ ] Nếu dùng khóa ghép, tất cả thành phần khóa và thứ tự Merge đã được xác nhận.
- [ ] Nếu Dimension có lịch sử, đã kiểm tra khoảng hiệu lực và quy tắc ngày biên.
- [ ] Sau NestedJoin, đã đếm số dòng khớp trong từng bảng lồng trước khi Expand.
- [ ] `MatchCount > 1` được chặn hoặc đưa vào quy trình xử lý đã phê duyệt.
- [ ] Unmatched được thống kê bằng Left Anti hoặc match count bằng 0.
- [ ] Số dòng sau Expand được so với số dòng Fact theo cardinality kỳ vọng.
- [ ] Tổng tiền và các control totals được đối chiếu trước/sau.
- [ ] Đã kiểm tra số khóa Fact duy nhất và các nhóm quan trọng.
- [ ] Query công bố phụ thuộc vào bước kiểm tra, không bỏ qua query lỗi.
- [ ] Hiệu năng và query folding được xem xét trên khối lượng dữ liệu thực tế.
- [ ] Các ngoại lệ còn tồn tại được ghi rõ số dòng, giá trị ảnh hưởng và người chịu trách nhiệm.

**Kết luận:** Merge chỉ an toàn khi cardinality được xác định trước và khóa phía tra cứu đáp ứng quy tắc tương ứng. Với quan hệ Fact many-to-one Dimension, hãy chuẩn hóa khóa, tách null, Group để tìm duplicate, kiểm số dòng khớp trong bảng lồng và chỉ Expand khi không có match mơ hồ. Kết hợp kiểm tra row count, khóa và tổng tiền giúp phát hiện lỗi nhân dòng trước khi nó đi vào PivotTable, Data Model hoặc dashboard.
