# Dùng Left Anti để tìm mã chưa ánh xạ sau khi chuẩn hóa khóa

Trong **Business Intelligence (BI)**, dữ liệu giao dịch thường dùng mã khu vực, mã sản phẩm, mã khách hàng hoặc mã trung tâm chi phí để nối với bảng danh mục. Trên thực tế, cùng một mã có thể xuất hiện với chữ hoa/chữ thường khác nhau, khoảng trắng thừa, ký tự tab hoặc khoảng trắng không ngắt dòng (non-breaking space). Nếu nối trực tiếp hai bảng, những mã nhìn gần giống nhau có thể không khớp và làm mất tên mô tả hoặc phân loại trong báo cáo.

Power Query cung cấp phép nối **Left Anti** để tìm những dòng ở bảng bên trái không có khóa tương ứng trong bảng bên phải. Khi kết hợp với bước **chuẩn hóa khóa (key normalization)** trước khi nối, Left Anti trở thành cách kiểm tra chất lượng ánh xạ hữu ích: phát hiện mã giao dịch chưa có trong danh mục, tạo danh sách cần bổ sung và đo lường ảnh hưởng đến báo cáo.

Bài học thuộc chương **Power Query nâng cao** của module `BUSINESS_INTELLIGENCE`. Trọng tâm là tìm mã trung tâm chi phí chưa ánh xạ từ bảng giao dịch sang danh mục trung tâm chi phí.

Sau bài học, bạn có thể:

- Giải thích Left Anti và phân biệt nó với Left Outer, Inner và Right Anti.
- Chuẩn hóa khóa văn bản trước khi nối bằng cách xử lý khoảng trắng, ký tự điều khiển và chữ hoa/chữ thường.
- Phân biệt mã trống với mã có giá trị nhưng chưa có trong danh mục.
- Dùng `Table.NestedJoin` với `JoinKind.LeftAnti` để tạo danh sách giao dịch chưa ánh xạ.
- Tổng hợp danh sách mã chưa ánh xạ, số giao dịch và giá trị bị ảnh hưởng.
- Kiểm tra khóa trùng trong bảng danh mục và đối soát trước khi công bố báo cáo BI.

## 1. Left Anti là gì?

Giả sử có hai bảng:

- **Bảng trái (left table):** các giao dịch thực tế, mỗi dòng có mã trung tâm chi phí.
- **Bảng phải (right table):** danh mục trung tâm chi phí hợp lệ, mỗi mã có một tên và bộ phận tương ứng.

**Left Anti** trả về các dòng của bảng trái mà khóa nối **không tìm thấy** trong bảng phải. Nó trả lời câu hỏi: *Giao dịch nào đang dùng mã không có trong danh mục?*

Ví dụ:

| Mã trong giao dịch | Có trong danh mục? |
|---|---|
| CC-001 | Có |
| CC-002 | Có |
| CC-003 | Không |
| CC-999 | Không |

Kết quả Left Anti là các dòng có mã `CC-003` và `CC-999` (sau khi đã chuẩn hóa và loại riêng mã trống).

### 1.1. Phân biệt các kiểu nối thường dùng

| Kiểu nối | Kết quả chính | Câu hỏi nghiệp vụ |
|---|---|---|
| **Left Outer** | Tất cả dòng bảng trái, kèm dữ liệu khớp ở bảng phải nếu có. | Thêm tên trung tâm chi phí vào giao dịch. |
| **Inner** | Chỉ các dòng có khóa khớp ở cả hai bảng. | Lấy giao dịch đã ánh xạ thành công. |
| **Left Anti** | Chỉ các dòng bảng trái không có khóa khớp ở bảng phải. | Giao dịch nào chưa ánh xạ? |
| **Right Anti** | Chỉ các dòng bảng phải không có khóa khớp ở bảng trái. | Mã danh mục nào chưa từng được sử dụng? |

Hướng nối rất quan trọng. Nếu đặt danh mục ở bên trái và giao dịch ở bên phải rồi chọn Left Anti, bạn sẽ tìm mã danh mục chưa được sử dụng, không phải giao dịch chưa ánh xạ.

## 2. Tình huống thực hành: kiểm tra mã trung tâm chi phí

Toàn bộ mã, dữ liệu và số liệu dưới đây là **giả định để học**. Đơn vị số tiền là **triệu VND**.

Nhóm BI nhận bảng giao dịch `FactCosts` từ hệ thống kế toán. Danh mục `DimCostCenter` do bộ phận tài chính quản lý. Mục tiêu là xác định giao dịch dùng mã trung tâm chi phí chưa có trong danh mục.

### 2.1. Bảng giao dịch nguồn

| RecordID | CostCenterCode (nguồn) | Amount (triệu VND) |
|---|---|---:|
| TX-001 | `" cc-001 "` | 120 |
| TX-002 | `"CC-002"` | 180 |
| TX-003 | `"cc-003"` | 90 |
| TX-004 | `"CC-004 "` | 110 |
| TX-005 | *(null)* | 70 |
| TX-006 | `"CC-999"` | 40 |
| TX-007 | `"cc-003"` | 30 |

Lưu ý: giá trị của TX-004 có một **khoảng trắng không ngắt dòng (NBSP)** ở cuối mã. Ký tự này có thể khó nhận ra khi nhìn trên màn hình. TX-001 có khoảng trắng đầu/cuối và chữ thường; TX-003 và TX-007 dùng chữ thường.

### 2.2. Danh mục trung tâm chi phí

| CostCenterCode (danh mục) | CostCenterName | Department |
|---|---|---|
| CC-001 | Kinh doanh miền Bắc | Sales |
| CC-002 | Kinh doanh miền Nam | Sales |
| CC-004 | Marketing | Marketing |
| CC-005 | Vận hành | Operations |

Theo quy tắc nghiệp vụ:

- So khớp không phân biệt chữ hoa/chữ thường.
- Khoảng trắng ở đầu/cuối mã không có ý nghĩa.
- NBSP ở đầu/cuối được xem như khoảng trắng thông thường.
- Dấu gạch nối trong mã là một phần của mã và phải được giữ lại.
- Mã null hoặc chỉ có khoảng trắng được xem là **thiếu mã**, cần báo riêng.
- Mã có giá trị nhưng không có trong danh mục là **chưa ánh xạ**.

Sau chuẩn hóa, bảng giao dịch có:

| RecordID | Mã chuẩn hóa | Kết quả dự kiến |
|---|---|---|
| TX-001 | CC-001 | MATCH |
| TX-002 | CC-002 | MATCH |
| TX-003 | CC-003 | UNMAPPED |
| TX-004 | CC-004 | MATCH |
| TX-005 | *(null)* | MISSING_KEY |
| TX-006 | CC-999 | UNMAPPED |
| TX-007 | CC-003 | UNMAPPED |

Kết quả đối soát cần đạt:

- 7 giao dịch nguồn.
- 3 giao dịch chưa ánh xạ: TX-003, TX-006, TX-007.
- 2 mã chưa ánh xạ duy nhất: CC-003 và CC-999.
- 1 giao dịch thiếu mã: TX-005.
- 3 giao dịch khớp danh mục.
- Giá trị chưa ánh xạ: **160 triệu VND** (90 + 40 + 30).
- Giá trị thiếu mã: **70 triệu VND**.
- Tổng nguồn: **640 triệu VND**.

Không gộp TX-005 vào danh sách mã chưa ánh xạ: dòng này không có mã để tra cứu. Cần phân biệt thiếu khóa và khóa không tồn tại trong danh mục để giao đúng nhóm xử lý.

## 3. Chuẩn hóa khóa trước khi nối

Nếu nối trực tiếp `CostCenterCode` của hai bảng, một số mã có thể không khớp:

- `" cc-001 "` khác `"CC-001"` vì có khoảng trắng và khác kiểu chữ.
- `"cc-003"` khác `"CC-003"` nếu chưa chuẩn hóa chữ hoa/chữ thường.
- `"CC-004 "` có NBSP, không nhất thiết được xử lý giống dấu cách thông thường.

Hãy tạo một khóa chuẩn hóa giống nhau ở cả bảng giao dịch và danh mục. Với ví dụ này, quy tắc gồm:

1. Chuyển giá trị sang Text.
2. Thay NBSP bằng dấu cách thông thường.
3. Loại ký tự điều khiển bằng `Text.Clean`.
4. Cắt khoảng trắng ở đầu/cuối bằng `Text.Trim`.
5. Chuyển thành chữ hoa bằng `Text.Upper`.
6. Nếu kết quả null hoặc rỗng, trả về null.

Không tự ý xóa dấu gạch nối hoặc khoảng trắng ở giữa mã nếu quy tắc danh mục không nói rằng chúng không có ý nghĩa. Chuẩn hóa quá mức có thể làm hai mã khác nhau bị gộp thành một.

### 3.1. Hàm chuẩn hóa M

Tạo hàm trong Power Query bằng **New Source → Blank Query**, mở **Advanced Editor**, dán:

```powerquery
(value as any) as nullable text =>
let
    RawText =
        if value = null then
            null
        else
            Text.From(value, "en-US"),

    ReplaceNbsp =
        if RawText = null then
            null
        else
            Text.Replace(RawText, Character.FromNumber(160), " "),

    CleanText =
        if ReplaceNbsp = null then
            null
        else
            Text.Clean(ReplaceNbsp),

    TrimmedText =
        if CleanText = null then
            null
        else
            Text.Trim(CleanText),

    Normalized =
        if TrimmedText = null or TrimmedText = "" then
            null
        else
            Text.Upper(TrimmedText, "en-US")
in
    Normalized
```

Đặt tên query là `fnNormalizeKey`. Hàm trả về:

| Đầu vào | Kết quả |
|---|---|
| `" cc-001 "` | `CC-001` |
| `"cc-003"` | `CC-003` |
| `"CC-004 "` (có NBSP) | `CC-004` |
| null | null |
| `"   "` | null |
| `"cc- 01"` | `CC- 01` |

Ví dụ cuối vẫn giữ khoảng trắng bên trong mã. Nếu mã có quy tắc không cho phép khoảng trắng nội bộ, hãy tạo kiểm tra riêng hoặc sửa theo quy tắc được chủ sở hữu danh mục phê duyệt.

### 3.2. Lưu ý về mã dạng số

Mã định danh nên được nhập và lưu dưới dạng **Text** ngay từ nguồn. Nếu Excel hoặc hệ thống nguồn đã chuyển `0012` thành số `12`, việc chuyển về Text sau đó chỉ tạo chuỗi `"12"`; Power Query không thể tự biết mã ban đầu có bao nhiêu số 0 ở đầu.

Nếu mã có độ dài cố định, chỉ dùng `Text.PadStart` khi tài liệu dữ liệu xác nhận độ dài đó. Không tự thêm số 0 để làm hai khóa khớp một cách phỏng đoán.

## 4. Tạo khóa chuẩn hóa ở cả hai bảng

Giả sử hai nguồn đã được nạp thành Excel Table:

- `FactCosts`: bảng giao dịch.
- `DimCostCenter`: danh mục trung tâm chi phí.

Trong query giao dịch, thêm cột:

```powerquery
Table.AddColumn(
    Source,
    "CostCenterKey",
    each fnNormalizeKey([CostCenterCode]),
    type nullable text
)
```

Trong query danh mục, thêm cột cùng quy tắc:

```powerquery
Table.AddColumn(
    Source,
    "CostCenterKey",
    each fnNormalizeKey([CostCenterCode]),
    type nullable text
)
```

**Hai bên phải dùng cùng một hàm và cùng một quy tắc.** Nếu chỉ chuẩn hóa bảng giao dịch mà không chuẩn hóa danh mục, mã có thể vẫn không khớp.

Sau bước này, hãy kiểm tra một số cặp mã trước khi Merge. Không chỉ kiểm tra kết quả cuối cùng: cần xác nhận các giá trị chuẩn hóa đúng theo quy tắc nghiệp vụ và không làm mất ký tự có ý nghĩa.

## 5. Kiểm tra danh mục trước khi nối

Trước khi dùng danh mục để ánh xạ, kiểm tra `CostCenterKey` ở bảng phải:

- Không null hoặc rỗng.
- Mỗi mã chuẩn hóa chỉ xuất hiện một lần.
- Có tên trung tâm và bộ phận cần thiết.
- Không có hai mã gốc khác nhau bị chuẩn hóa thành cùng một khóa ngoài dự kiến.

Ví dụ, nếu danh mục chứa cả `"cc-001"` và `" CC-001 "`, sau chuẩn hóa cả hai trở thành `CC-001`. Đây là **khóa trùng sau chuẩn hóa** và cần được giải quyết ở danh mục. Nếu dimension có hai dòng cho cùng một khóa, việc Merge/Expand có thể nhân bản giao dịch trong phép nối Left Outer và làm tổng doanh số tăng sai.

### 5.1. M tìm khóa trùng sau chuẩn hóa

Từ query danh mục đã có `CostCenterKey`, dùng:

```powerquery
let
    Source = DimCostCenter_Normalized,
    ValidKeys =
        Table.SelectRows(
            Source,
            each [CostCenterKey] <> null
        ),
    KeyCounts =
        Table.Group(
            ValidKeys,
            {"CostCenterKey"},
            {{"KeyCount", each Table.RowCount(_), Int64.Type}}
        ),
    DuplicateKeys =
        Table.SelectRows(
            KeyCounts,
            each [KeyCount] > 1
        )
in
    DuplicateKeys
```

Nếu `DuplicateKeys` có dòng, hãy xác định bản ghi danh mục đúng, hợp nhất hoặc sửa dữ liệu nguồn rồi mới công bố kết quả ánh xạ. Không dùng `Table.Distinct` một cách mù quáng vì thao tác đó có thể giữ lại một dòng tùy thứ tự mà không giải quyết xung đột tên/bộ phận.

## 6. Dùng Left Anti trong giao diện Power Query

Khi hai query đã có `CostCenterKey`:

1. Mở query giao dịch đã chuẩn hóa.
2. Chọn **Home → Merge Queries → Merge Queries as New** để tạo query kết quả riêng, giữ nguyên query nguồn.
3. Trong hộp thoại Merge, chọn query giao dịch ở phía trên (bảng trái).
4. Chọn query danh mục trung tâm chi phí ở phía dưới (bảng phải).
5. Chọn cột `CostCenterKey` ở cả hai bảng; bảo đảm hai cột được chọn cùng thứ tự nếu nối nhiều khóa.
6. Trong **Join Kind**, chọn **Left Anti (rows only in first)**.
7. Nhấn **OK**.

Kết quả chỉ còn các giao dịch có khóa không tìm thấy trong danh mục. Đặt tên query là `Unmapped_CostCenters`.

**Đừng đảo vị trí hai bảng.** Giao dịch phải nằm ở bên trái vì câu hỏi là giao dịch nào không có trong danh mục. Nếu danh mục nằm bên trái, Left Anti trả về mã danh mục chưa được sử dụng trong giao dịch.

### 6.1. Mã M tương ứng

```powerquery
Table.NestedJoin(
    FactCosts_ValidKeys,
    {"CostCenterKey"},
    DimCostCenter_ValidKeys,
    {"CostCenterKey"},
    "DimMatch",
    JoinKind.LeftAnti
)
```

`Table.NestedJoin` nhận:

- Bảng trái: `FactCosts_ValidKeys`.
- Cột khóa bên trái: `CostCenterKey`.
- Bảng phải: `DimCostCenter_ValidKeys`.
- Cột khóa bên phải: `CostCenterKey`.
- Tên cột kết quả quan hệ lồng: `DimMatch`.
- Kiểu nối: `JoinKind.LeftAnti`.

Với Left Anti, kết quả là những dòng của bảng trái không tìm thấy khóa ở bảng phải. Bạn không cần Expand cột danh mục vì mục tiêu là giữ lại các dòng không có kết quả khớp.

## 7. Không gộp mã trống vào mã chưa ánh xạ

Một khóa null hoặc rỗng không cho biết người nhập đã chọn một mã sai; nó cho biết **không có mã để tra cứu**. Vì vậy, hãy tách hai nhóm trước khi Merge:

- `FactCosts_ValidKeys`: `CostCenterKey` khác null — dùng cho Left Anti.
- `FactCosts_MissingKeys`: `CostCenterKey` bằng null — báo thiếu mã riêng.

Ví dụ:

```powerquery
FactCosts_ValidKeys =
    Table.SelectRows(
        FactCosts_Normalized,
        each [CostCenterKey] <> null
    )
```

```powerquery
FactCosts_MissingKeys =
    Table.SelectRows(
        FactCosts_Normalized,
        each [CostCenterKey] = null
    )
```

Không dựa vào việc null có thể khớp hay không khớp với null trong một phép nối để quyết định phân loại. Tách null trước giúp kết quả rõ ràng, không phụ thuộc việc bảng danh mục có dòng mã trống hay không.

## 8. Query M hoàn chỉnh cho danh sách giao dịch chưa ánh xạ

Ví dụ dưới đây đọc hai Excel Table, chuẩn hóa mã ở cả hai phía, tách khóa thiếu và dùng Left Anti cho các khóa có giá trị.

```powerquery
let
    NormalizeKey = (value as any) as nullable text =>
        let
            RawText =
                if value = null then null
                else Text.From(value, "en-US"),
            ReplaceNbsp =
                if RawText = null then null
                else Text.Replace(RawText, Character.FromNumber(160), " "),
            CleanText =
                if ReplaceNbsp = null then null
                else Text.Clean(ReplaceNbsp),
            TrimmedText =
                if CleanText = null then null
                else Text.Trim(CleanText),
            Result =
                if TrimmedText = null or TrimmedText = "" then null
                else Text.Upper(TrimmedText, "en-US")
        in
            Result,

    FactSource =
        Excel.CurrentWorkbook(){[Name = "FactCosts"]}[Content],

    DimSource =
        Excel.CurrentWorkbook(){[Name = "DimCostCenter"]}[Content],

    FactTyped =
        Table.TransformColumnTypes(
            FactSource,
            {
                {"RecordID", type text},
                {"CostCenterCode", type text},
                {"Amount", type number}
            },
            "vi-VN"
        ),

    DimTyped =
        Table.TransformColumnTypes(
            DimSource,
            {
                {"CostCenterCode", type text},
                {"CostCenterName", type text},
                {"Department", type text}
            },
            "vi-VN"
        ),

    FactNormalized =
        Table.AddColumn(
            FactTyped,
            "CostCenterKey",
            each NormalizeKey([CostCenterCode]),
            type nullable text
        ),

    DimNormalized =
        Table.AddColumn(
            DimTyped,
            "CostCenterKey",
            each NormalizeKey([CostCenterCode]),
            type nullable text
        ),

    FactValidKeys =
        Table.SelectRows(
            FactNormalized,
            each [CostCenterKey] <> null
        ),

    FactMissingKeys =
        Table.SelectRows(
            FactNormalized,
            each [CostCenterKey] = null
        ),

    DimValidKeys =
        Table.SelectRows(
            DimNormalized,
            each [CostCenterKey] <> null
        ),

    Unmapped =
        Table.NestedJoin(
            FactValidKeys,
            {"CostCenterKey"},
            DimValidKeys,
            {"CostCenterKey"},
            "DimMatch",
            JoinKind.LeftAnti
        ),

    UnmappedWithStatus =
        Table.AddColumn(
            Unmapped,
            "MappingStatus",
            each "UNMAPPED",
            type text
        ),

    MissingWithStatus =
        Table.AddColumn(
            FactMissingKeys,
            "MappingStatus",
            each "MISSING_KEY",
            type text
        ),

    AuditRows =
        Table.Combine(
            {UnmappedWithStatus, MissingWithStatus}
        ),

    SelectedColumns =
        Table.SelectColumns(
            AuditRows,
            {
                "RecordID",
                "CostCenterCode",
                "CostCenterKey",
                "Amount",
                "MappingStatus"
            }
        )
in
    SelectedColumns
```

Đặt tên query là `Audit_CostCenter_Mapping`. Với dữ liệu ví dụ, query trả về bốn dòng:

| RecordID | CostCenterCode | CostCenterKey | Amount | MappingStatus |
|---|---|---|---:|---|
| TX-003 | cc-003 | CC-003 | 90 | UNMAPPED |
| TX-006 | CC-999 | CC-999 | 40 | UNMAPPED |
| TX-007 | cc-003 | CC-003 | 30 | UNMAPPED |
| TX-005 | null | null | 70 | MISSING_KEY |

Thứ tự dòng có thể khác theo nguồn và engine; hãy đối chiếu theo mã giao dịch, không dựa vào vị trí dòng.

## 9. Tạo danh sách mã chưa ánh xạ duy nhất

Bảng `Audit_CostCenter_Mapping` giữ từng giao dịch để có thể truy nguyên giá trị bị ảnh hưởng. Đội dữ liệu thường cần thêm một danh sách mã duy nhất để gửi cho chủ sở hữu danh mục.

Tạo query **Reference** từ `Audit_CostCenter_Mapping`, lọc `MappingStatus = "UNMAPPED"` rồi Group By:

```powerquery
let
    Source = Audit_CostCenter_Mapping,
    UnmappedOnly =
        Table.SelectRows(
            Source,
            each [MappingStatus] = "UNMAPPED"
        ),
    Summary =
        Table.Group(
            UnmappedOnly,
            {"CostCenterKey"},
            {
                {"RecordCount", each Table.RowCount(_), Int64.Type},
                {"TotalAmount", each List.Sum([Amount]), type number}
            }
        )
in
    Summary
```

Kết quả:

| CostCenterKey | RecordCount | TotalAmount (triệu VND) |
|---|---:|---:|
| CC-003 | 2 | **120** |
| CC-999 | 1 | **40** |

Đội tài chính có thể dùng danh sách này để xác nhận mã nào cần thêm, mã nào là lỗi nhập liệu hoặc mã đã ngừng hiệu lực. Không tự thêm tất cả mã lạ vào danh mục khi chưa được chủ sở hữu dữ liệu phê duyệt.

## 10. Đo lường tác động và đối soát

Kết quả Left Anti cần được đặt cạnh số liệu nguồn để biết mức độ ảnh hưởng:

| Nhóm | Số giao dịch | Giá trị (triệu VND) |
|---|---:|---:|
| Khớp danh mục | 3 | **410** |
| Chưa ánh xạ (mã có giá trị) | 3 | **160** |
| Thiếu mã (null/rỗng) | 1 | **70** |
| **Tổng nguồn** | **7** | **640** |

Kiểm tra:

- `3 + 3 + 1 = 7` giao dịch.
- `410 + 160 + 70 = 640` triệu VND.
- Số mã chưa ánh xạ duy nhất là 2, không phải 3 vì CC-003 xuất hiện hai lần.
- Số dòng thiếu mã là 1; không tính vào số mã chưa ánh xạ.

Có thể tạo thêm query `Mapped_Costs` bằng **Left Outer** hoặc **Inner** theo quy tắc cần dùng. Khi nạp vào fact hoặc báo cáo, phải quyết định rõ xử lý các dòng `UNMAPPED` và `MISSING_KEY`: giữ trong vùng kiểm soát, chặn công bố, hoặc ánh xạ vào một thành phần Unknown đã được phê duyệt. Không bỏ các dòng này khỏi báo cáo mà không ghi nhận số lượng và giá trị.

## 11. Left Anti khác Left Outer như thế nào trong quy trình ánh xạ?

Hai phép nối thường được dùng cùng nhau nhưng trả lời câu hỏi khác:

**Bước A — Left Anti để kiểm tra ngoại lệ**

`FactCosts_ValidKeys` Left Anti `DimCostCenter_ValidKeys` → các giao dịch chưa có mã danh mục.

**Bước B — Left Outer để bổ sung mô tả**

`FactCosts_ValidKeys` Left Outer `DimCostCenter_ValidKeys` → tất cả giao dịch, kèm bảng lồng từ danh mục nếu tìm thấy. Sau đó Expand `CostCenterName`, `Department`.

Thực hiện Left Anti trước giúp nhóm BI nhìn thấy ngoại lệ. Chỉ khi ngoại lệ được xử lý hoặc có quy tắc Unknown được phê duyệt, mới công bố bảng đã ánh xạ như dữ liệu chính thức.

Nếu dùng Left Outer và thay null ở cột tên bằng `"Unknown"` mà không giữ danh sách lỗi, báo cáo có thể trông đầy đủ nhưng không ai biết mã nào cần sửa. Hãy giữ cột `MappingStatus` hoặc query kiểm soát riêng.

## 12. Lỗi thường gặp khi chuẩn hóa và Merge

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Mã nhìn giống nhau nhưng vẫn Left Anti | Khoảng trắng, NBSP, tab, ký tự ẩn hoặc khác chữ hoa/thường. | Chuẩn hóa cả hai bên bằng cùng hàm; kiểm tra giá trị sau chuẩn hóa. |
| Mã có số 0 đầu không khớp | Mã bị nhập thành số trước khi vào Power Query. | Sửa kiểu dữ liệu tại nguồn; chỉ PadStart khi có quy tắc độ dài chính thức. |
| Left Anti trả cả dòng mã trống | Chưa tách null/rỗng trước khi nối. | Phân loại MISSING_KEY riêng trước Merge. |
| Giao dịch bị nhân bản sau Left Outer | Khóa ở danh mục không duy nhất. | Group By kiểm tra duplicate normalized keys trước khi Expand. |
| Hai mã khác nhau bị khớp nhầm | Quy tắc chuẩn hóa xóa dấu/ký tự có ý nghĩa. | Chỉ chuẩn hóa theo quy tắc nghiệp vụ; giữ dấu gạch nối nếu là thành phần khóa. |
| Left Anti không tìm được mã danh mục chưa dùng | Đặt danh mục ở bảng trái trong khi đang cần giao dịch chưa ánh xạ, hoặc ngược lại. | Xác định câu hỏi và hướng bảng trái/bảng phải trước khi Merge. |
| Số giao dịch Left Anti tăng đột ngột | Nguồn thay đổi, danh mục thiếu bản ghi hoặc chuẩn hóa thay đổi. | So sánh snapshot, số distinct keys, null và tổng giá trị qua các lần refresh. |
| Refresh chậm | Bảng lớn, bước biến đổi lặp hoặc nguồn không hỗ trợ query folding. | Chuẩn hóa sớm, giảm cột/dòng không cần thiết, kiểm tra folding và nguồn. |

## 13. Quy trình vận hành mã chưa ánh xạ

1. **Nhận nguồn:** ghi nhận nguồn giao dịch, nguồn danh mục, thời điểm trích xuất và chủ sở hữu.
2. **Định nghĩa khóa:** xác nhận kiểu dữ liệu, độ dài, chữ hoa/thường, khoảng trắng và ký tự có ý nghĩa.
3. **Chuẩn hóa hai phía:** dùng cùng hàm và lưu khóa gốc để truy nguyên.
4. **Kiểm tra danh mục:** phát hiện null và khóa trùng sau chuẩn hóa.
5. **Tách khóa thiếu:** đưa null/rỗng vào nhóm `MISSING_KEY`.
6. **Left Anti:** đặt giao dịch ở trái, danh mục ở phải để lấy `UNMAPPED`.
7. **Tổng hợp ngoại lệ:** tạo danh sách mã duy nhất, số dòng và tổng tiền ảnh hưởng.
8. **Xử lý:** chủ sở hữu danh mục xác nhận thêm/sửa mã hoặc nhóm nghiệp vụ sửa giao dịch.
9. **Refresh và đối soát:** xác nhận số giao dịch khớp tăng tương ứng, số ngoại lệ giảm và tổng nguồn không đổi ngoài thay đổi nghiệp vụ đã duyệt.
10. **Công bố:** chỉ đưa dữ liệu vào mô hình chính thức theo chính sách về mã Unknown và chất lượng dữ liệu.

Mỗi lần refresh nên lưu được thời điểm, số dòng nguồn, số dòng mapped/unmapped/missing và tổng tiền theo từng nhóm. Điều này giúp phát hiện tình trạng mã chưa ánh xạ tăng bất thường trước khi dashboard được gửi cho lãnh đạo.

## 14. Bài tập thực hành

Dùng đúng hai bảng ở mục 2. Đơn vị Amount là triệu VND. Quy tắc chuẩn hóa: thay NBSP bằng dấu cách, Clean, Trim, Upper; giữ nguyên dấu gạch nối và khoảng trắng bên trong. Mã null/rỗng được xếp riêng là `MISSING_KEY`.

Tự giải trước khi xem đáp án:

1. Viết hàm M `fnNormalizeKey` để chuẩn hóa chữ hoa/chữ thường, khoảng trắng đầu/cuối và NBSP.
2. Sau chuẩn hóa, TX-001, TX-003 và TX-004 có khóa nào?
3. Vì sao TX-005 không được đưa vào danh sách `UNMAPPED`?
4. Viết phép nối Left Anti với giao dịch ở bảng trái và danh mục ở bảng phải.
5. Liệt kê các RecordID chưa ánh xạ và các mã chưa ánh xạ duy nhất.
6. Tính số giao dịch và tổng Amount của nhóm UNMAPPED, MISSING_KEY và MATCH.
7. Nếu danh mục có hai dòng cùng `CostCenterKey = CC-001` sau chuẩn hóa, rủi ro gì phát sinh khi dùng Left Outer rồi Expand?
8. Nếu đảo thứ tự hai bảng trong Left Anti, câu hỏi nghiệp vụ được trả lời sẽ thay đổi thế nào?
9. Vì sao không nên xóa dấu gạch nối trong hàm chuẩn hóa nếu quy tắc mã chưa cho phép?
10. Nêu các chỉ số kiểm soát cần lưu sau mỗi lần refresh.

### Đáp án tự đối chiếu

1. Chuyển giá trị thành Text, thay `Character.FromNumber(160)` bằng dấu cách, dùng `Text.Clean`, `Text.Trim`, rồi `Text.Upper`; trả null nếu đầu vào null hoặc kết quả rỗng.
2. TX-001 → `CC-001`; TX-003 → `CC-003`; TX-004 → `CC-004`.
3. Vì TX-005 không có khóa để tra cứu; đây là `MISSING_KEY`, không phải một mã có giá trị nhưng không tồn tại trong danh mục.
4. `Table.NestedJoin(FactCosts_ValidKeys, {"CostCenterKey"}, DimCostCenter_ValidKeys, {"CostCenterKey"}, "DimMatch", JoinKind.LeftAnti)`.
5. Các giao dịch chưa ánh xạ: **TX-003, TX-006, TX-007**. Mã duy nhất: **CC-003, CC-999**.
6. UNMAPPED: **3 giao dịch, 160 triệu VND**. MISSING_KEY: **1 giao dịch, 70 triệu VND**. MATCH: **3 giao dịch, 410 triệu VND**.
7. Một giao dịch có thể khớp nhiều dòng danh mục và bị nhân bản khi Expand, làm tăng số dòng và tổng tiền. Phải xử lý khóa trùng ở dimension trước.
8. Danh mục ở trái và giao dịch ở phải sẽ trả về mã danh mục không xuất hiện trong giao dịch (mã chưa được sử dụng), thay vì giao dịch chưa ánh xạ.
9. Hai mã có dấu gạch nối và không có dấu gạch nối có thể là hai định danh khác nhau; xóa dấu có thể tạo khớp giả hoặc gộp nhầm.
10. Số dòng nguồn, mapped/unmapped/missing, số khóa chưa ánh xạ duy nhất, khóa trùng danh mục, tổng Amount từng nhóm, thời điểm refresh và chủ sở hữu xử lý.

## 15. Checklist trước khi công bố kết quả ánh xạ

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Khóa gốc** | Mã nguồn được giữ lại để truy nguyên; kiểu Text được xác lập càng sớm càng tốt. |
| **Quy tắc chuẩn hóa** | Hai phía dùng cùng hàm; chỉ bỏ ký tự đã được nghiệp vụ xác nhận không có ý nghĩa. |
| **NBSP/ký tự ẩn** | Đã kiểm tra khoảng trắng không ngắt dòng và ký tự điều khiển. |
| **Null/rỗng** | Được tách thành `MISSING_KEY`, không trộn vào `UNMAPPED`. |
| **Danh mục** | Khóa sau chuẩn hóa không null và duy nhất. |
| **Hướng nối** | Giao dịch ở trái, danh mục ở phải cho câu hỏi giao dịch chưa ánh xạ. |
| **Left Anti** | Chỉ trả về dòng trái không tìm thấy khóa tương ứng ở phải. |
| **Ngoại lệ** | Có chi tiết từng giao dịch và danh sách mã duy nhất. |
| **Đối soát** | 7 giao dịch; 3 MATCH, 3 UNMAPPED, 1 MISSING_KEY; tổng 640 triệu VND. |
| **Tác động** | 160 triệu VND chưa ánh xạ và 70 triệu VND thiếu mã được báo riêng. |
| **Xử lý** | Có chủ sở hữu danh mục và quy trình sửa/duyệt mã. |
| **Refresh** | Theo dõi số dòng, khóa và tổng qua từng lần cập nhật. |

**Ghi nhớ:** Left Anti tìm các dòng của **bảng trái** không có khóa khớp trong **bảng phải**. Hãy chuẩn hóa khóa ở cả hai phía bằng cùng quy tắc, tách mã null/rỗng thành nhóm thiếu khóa, kiểm tra khóa trùng trong danh mục và đối soát số giao dịch cùng giá trị bị ảnh hưởng. Danh sách `UNMAPPED` là tín hiệu để chủ sở hữu dữ liệu xử lý; không tự động thêm mọi mã lạ vào danh mục hoặc âm thầm loại chúng khỏi báo cáo BI.
