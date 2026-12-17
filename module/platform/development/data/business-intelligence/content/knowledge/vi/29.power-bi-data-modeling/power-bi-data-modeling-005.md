# Kiểm tra khóa phía một và nhận diện bản ghi không khớp ở phía nhiều

## 1. Vì sao phải kiểm tra hai phía của quan hệ?

Trong mô hình dữ liệu Power BI, quan hệ **one-to-many (1:*)** thường nối bảng dimension ở phía **một** với bảng fact ở phía **nhiều**. Ví dụ, mỗi sản phẩm có một dòng trong DimProduct, trong khi sản phẩm đó có thể xuất hiện ở hàng nghìn dòng trong FactSales.

Để quan hệ 1:* hoạt động đúng, khóa ở phía một phải xác định duy nhất một dòng dimension. Đồng thời, khóa ngoại ở phía nhiều cần được kiểm tra để biết giao dịch nào không tìm thấy dimension tương ứng.

Hai kiểm tra này trả lời hai câu hỏi khác nhau:

- **Phía một:** Có khóa nào xuất hiện nhiều hơn một lần hoặc bị thiếu không? Nếu có, bảng đó chưa đáp ứng yêu cầu một dòng cho mỗi khóa.
- **Phía nhiều:** Có dòng fact nào mang khóa không tồn tại ở dimension không? Nếu có, dữ liệu có thể bị xếp vào thành viên (Blank) hoặc không được phân loại đúng.

Một mô hình có thể tải dữ liệu thành công và vẫn có vấn đề toàn vẹn tham chiếu. Visual vẫn hiển thị tổng doanh thu, nhưng một phần doanh thu có thể nằm trong nhóm (Blank), biến mất khi lọc dimension hoặc bị xử lý khác đi trong DirectQuery.

Bài này hướng dẫn xác định grain và cardinality, kiểm tra khóa duy nhất ở dimension, tìm khóa ngoại không khớp ở fact bằng Power Query và DAX, xử lý blank/unknown member, kiểm tra quan hệ trong Model view và đối soát số liệu trước khi công bố báo cáo.

Đây là bài thuộc chương **Mô hình dữ liệu Power BI** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Xác định grain của dimension và fact trước khi tạo relationship.
2. Phát hiện khóa trùng và khóa rỗng ở phía một.
3. Phát hiện khóa fact không có dimension tương ứng.
4. Phân biệt khóa lặp hợp lệ ở fact với khóa trùng sai ở dimension.
5. Tạo query kiểm tra bằng Table.Group, Table.NestedJoin và JoinKind.LeftAnti.
6. Dùng DAX để liệt kê khóa không khớp và đếm số dòng bị ảnh hưởng.
7. Hiểu thành viên blank do vi phạm referential integrity và phân biệt với khóa null thật.
8. Kiểm tra cardinality, hướng lọc, DirectQuery và các control totals trước khi publish.

## 2. Grain và vai trò của khóa trong mô hình

Trước khi tạo relationship, phải trả lời một câu hỏi: **một dòng trong mỗi bảng đại diện cho điều gì?**

| Bảng | Grain | Khóa điển hình |
|---|---|---|
| DimProduct | Một dòng cho mỗi sản phẩm hiện hành | ProductKey |
| FactSales | Một dòng cho mỗi dòng hàng trong giao dịch | SalesLineID; ProductKey là khóa ngoại |
| DimStore | Một dòng cho mỗi cửa hàng | StoreKey |
| FactInventorySnapshot | Một dòng cho mỗi sản phẩm, cửa hàng và ngày chụp tồn kho | Tổ hợp ProductKey, StoreKey, SnapshotDate |

Trong DimProduct, ProductKey phải duy nhất nếu bảng được đặt ở phía một. Trong FactSales, ProductKey được phép lặp vì nhiều dòng bán hàng có thể tham chiếu cùng sản phẩm.

Không nhầm khóa chính của fact với khóa ngoại nối dimension:

- SalesLineID nhận diện từng dòng bán hàng và thường phải duy nhất ở fact.
- ProductKey tham chiếu sản phẩm và thường lặp ở fact.
- DimProduct[ProductKey] nhận diện một sản phẩm và phải duy nhất ở dimension.

Một khóa chỉ có ý nghĩa khi gắn với grain. Nếu bảng dimension được thiết kế một dòng cho mỗi phiên bản sản phẩm, khóa cần là khóa phiên bản (surrogate key), không nhất thiết là mã sản phẩm tự nhiên.

## 3. Ví dụ: khóa trùng ở phía một và khóa không khớp ở phía nhiều

Giả sử có hai bảng:

**DimProduct**

| ProductKey | ProductName | Category |
|---:|---|---|
| 101 | Trà xanh | Đồ uống |
| 102 | Cà phê | Đồ uống |
| 103 | Cốc sứ | Phụ kiện |
| 103 | Cốc sứ 350 ml | Phụ kiện |
| 104 | Bình giữ nhiệt | Phụ kiện |

**FactSales**

| SalesLineID | ProductKey | NetAmountVnd |
|---|---:|---:|
| S-001 | 101 | 200.000 |
| S-002 | 102 | 150.000 |
| S-003 | 103 | 300.000 |
| S-004 | 105 | 90.000 |
| S-005 | 102 | 60.000 |
| S-006 | null | 40.000 |

Có ba vấn đề cần nhận diện:

1. DimProduct[ProductKey] = 103 xuất hiện hai lần. Đây là vi phạm tính duy nhất ở phía một.
2. FactSales[ProductKey] = 105 không có trong dimension. Đây là khóa ngoại không khớp.
3. FactSales[ProductKey] có một giá trị null. Đây là khóa bị thiếu, cần thống kê riêng.

Fact có sáu dòng, tổng tiền 840.000 VND. Các giá trị lặp 102 ở fact là hợp lệ vì hai dòng bán hàng có thể cùng bán cà phê.

| Kiểm tra | Kết quả mẫu |
|---|---|
| Số dòng DimProduct | 5 |
| Số ProductKey khác null trong DimProduct | 5 |
| Số ProductKey duy nhất trong DimProduct | 4 |
| Khóa trùng ở phía một | 103 |
| Số dòng FactSales | 6 |
| Số dòng Fact có ProductKey null | 1 |
| Khóa Fact không null không có trong DimProduct | 105 |
| Số dòng Fact mang khóa không khớp | 1 |

Khi xử lý, không được tự chọn một trong hai dòng 103 chỉ vì Power BI cần khóa duy nhất. Cần xác định vì sao dimension có hai dòng: nạp trùng, dữ liệu mâu thuẫn hay mô hình đang thiếu khóa phiên bản.

## 4. Kiểm tra khóa phía một trong Power Query

Power Query là nơi thuận tiện để kiểm tra dữ liệu trước khi nạp vào Data Model. Nên tạo query kiểm tra riêng để người vận hành xem lỗi, đồng thời làm cho query dimension công bố phụ thuộc vào kết quả xác thực.

### 4.1. Chuẩn hóa kiểu dữ liệu và giá trị khóa

Hai cột dùng relationship phải tương thích về kiểu dữ liệu. Nếu ProductKey là số nguyên ở một bảng và Text ở bảng kia, cần thống nhất kiểu trước khi nối.

Ví dụ:

```powerquery
DimProductTyped =
    Table.TransformColumnTypes(
        DimProductSource,
        {
            {"ProductKey", Int64.Type},
            {"ProductName", type text},
            {"Category", type text}
        }
    )
```

```powerquery
FactSalesTyped =
    Table.TransformColumnTypes(
        FactSalesSource,
        {
            {"SalesLineID", type text},
            {"ProductKey", Int64.Type},
            {"NetAmountVnd", Int64.Type}
        }
    )
```

Chỉ chuyển sang Number nếu khóa thực sự là số và không cần giữ số 0 đầu. Với mã định danh như 00105, hãy giữ Text từ nguồn; chuyển thành số sẽ làm mất thông tin định danh.

Nếu khóa Text có thể chứa khoảng trắng hoặc khác biệt hoa/thường, hãy thống nhất quy tắc chuẩn hóa ở cả hai bảng. Không tự xóa dấu gạch, dấu chấm hoặc tiền tố nếu đó là một phần của mã nghiệp vụ.

### 4.2. Tìm khóa null hoặc rỗng ở dimension

Nếu ProductKey là khóa phía một, null/rỗng phải được xử lý rõ ràng. Ví dụ:

```powerquery
DimProductMissingKeys =
    Table.SelectRows(
        DimProductTyped,
        each [ProductKey] = null
    )
```

Nếu khóa là Text, có thể cần kiểm tra thêm chuỗi rỗng và chuỗi chỉ gồm khoảng trắng:

```powerquery
DimProductMissingTextKeys =
    Table.SelectRows(
        DimProductTyped,
        each
            [ProductCode] = null
            or Text.Trim([ProductCode]) = ""
    )
```

Không để một chuỗi rỗng được coi là mã hợp lệ. Tuy nhiên, đừng áp dụng Text.Trim cho khóa số; chỉ dùng quy tắc phù hợp kiểu dữ liệu thực tế.

### 4.3. Group theo khóa và đếm số dòng

Table.Group giúp kiểm tra mỗi khóa có bao nhiêu dòng:

```powerquery
DimProductKeyCounts =
    Table.Group(
        DimProductTyped,
        {"ProductKey"},
        {
            {
                "KeyCount",
                each Table.RowCount(_),
                Int64.Type
            }
        }
    )
```

Lọc các khóa không null có số lần xuất hiện lớn hơn một:

```powerquery
DimProductDuplicateKeys =
    Table.SelectRows(
        DimProductKeyCounts,
        each
            [ProductKey] <> null
            and [KeyCount] > 1
    )
```

Với dữ liệu mẫu, kết quả:

| ProductKey | KeyCount |
|---:|---:|
| 103 | 2 |

Nếu cần kiểm tra cả khóa null, giữ chúng trong query riêng. Không gộp nhiều dòng null vào báo cáo duplicate key hợp lệ vì vấn đề của chúng là thiếu khóa.

### 4.4. Lấy chi tiết các dòng bị trùng

Danh sách khóa trùng cho biết mã nào có vấn đề. Để điều tra tên, nhóm hàng hoặc nguồn cập nhật, nối ngược danh sách này với dimension:

```powerquery
DimProductDuplicateRows =
    Table.NestedJoin(
        DimProductTyped,
        {"ProductKey"},
        DimProductDuplicateKeys,
        {"ProductKey"},
        "DuplicateInfo",
        JoinKind.Inner
    )
```

Sau đó có thể Expand DuplicateInfo[KeyCount] hoặc bỏ cột bảng lồng nếu chỉ cần các dòng gốc. Kết quả giúp xác định:

- Hai dòng có giống hệt nhau không?
- Tên hoặc nhóm sản phẩm có khác nhau không?
- Có trường SourceUpdated, IsCurrent hoặc ValidFrom/ValidTo không?
- Hai dòng có thuộc hai công ty/đơn vị khác nhau không?
- Khóa ghép có cần thêm CompanyKey hoặc SourceSystem không?

### 4.5. Chặn query dimension nếu khóa chưa duy nhất

Không nên để query chính âm thầm nạp dimension sai. Có thể tạo bước kiểm tra:

```powerquery
DimProductValidated =
    if Table.RowCount(DimProductMissingKeys) > 0 then
        error Error.Record(
            "MissingOneSideKey",
            "DimProduct[ProductKey] có khóa null.",
            [
                MissingKeyRows =
                    Table.RowCount(DimProductMissingKeys)
            ]
        )
    else if Table.RowCount(DimProductDuplicateKeys) > 0 then
        error Error.Record(
            "DuplicateOneSideKey",
            "DimProduct[ProductKey] không duy nhất.",
            [
                DuplicateKeyCount =
                    Table.RowCount(DimProductDuplicateKeys),
                Sample =
                    Table.FirstN(DimProductDuplicateKeys, 20)
            ]
        )
    else
        DimProductTyped
```

Query DimProductDuplicateKeys vẫn nên được giữ riêng để nhóm BI xem và xử lý lỗi. Query dimension được nạp vào model phải phụ thuộc vào DimProductValidated; nếu không, bước kiểm tra có thể không được thực thi khi refresh các query khác.

## 5. Tìm bản ghi không khớp ở phía nhiều bằng Power Query

Sau khi kiểm tra dimension, ta cần xác định dòng Fact có khóa không tìm thấy trong dimension.

### 5.1. Dùng Left Anti Join

JoinKind.LeftAnti trả các dòng bên trái không có dòng khớp ở bên phải. Đây là phép kiểm tra phù hợp để tìm fact orphan:

Ở bước điều tra này, có thể dùng DimProductTyped làm tập khóa kiểm tra sự tồn tại. Left Anti chỉ cần biết có ít nhất một khóa tương ứng; các dòng trùng ở dimension không làm nhân kết quả anti join. Query dimension nạp vào model vẫn phải qua DimProductValidated.

```powerquery
FactSalesUnmatchedProduct =
    Table.NestedJoin(
        FactSalesTyped,
        {"ProductKey"},
        DimProductTyped,
        {"ProductKey"},
        "ProductMatch",
        JoinKind.LeftAnti
    )
```

Vì null cần được phân loại riêng, nên tách các dòng có khóa trước khi chạy anti join. Tạo danh sách khóa tra cứu distinct trực tiếp từ dimension nguồn; danh sách này chỉ dùng để kiểm tra sự tồn tại, còn query dimension nạp vào model vẫn phải qua cổng DimProductValidated:

```powerquery
FactSalesWithKey =
    Table.SelectRows(
        FactSalesTyped,
        each [ProductKey] <> null
    ),

FactSalesMissingKey =
    Table.SelectRows(
        FactSalesTyped,
        each [ProductKey] = null
    ),

DimProductKeysForMatch =
    Table.Distinct(
        Table.SelectRows(
            DimProductTyped,
            each [ProductKey] <> null
        ),
        {"ProductKey"}
    ),

FactSalesUnmatchedProduct =
    Table.NestedJoin(
        FactSalesWithKey,
        {"ProductKey"},
        DimProductKeysForMatch,
        {"ProductKey"},
        "ProductMatch",
        JoinKind.LeftAnti
    )
```

Với dữ liệu mẫu, FactSalesUnmatchedProduct trả dòng S-004 có ProductKey = 105; FactSalesMissingKey trả dòng S-006.

### 5.2. Kiểm tra khóa không khớp theo danh sách distinct

Nếu chỉ cần danh sách mã ngoại lệ thay vì tất cả dòng Fact, có thể lấy distinct trước:

```powerquery
FactProductKeys =
    Table.Distinct(
        Table.SelectColumns(
            FactSalesWithKey,
            {"ProductKey"}
        )
    ),

DimProductKeys =
    Table.Distinct(
        Table.SelectColumns(
            DimProductKeysForMatch,
            {"ProductKey"}
        )
    ),

UnmatchedProductKeys =
    Table.NestedJoin(
        FactProductKeys,
        {"ProductKey"},
        DimProductKeys,
        {"ProductKey"},
        "DimMatch",
        JoinKind.LeftAnti
    )
```

Danh sách distinct hữu ích cho việc trao đổi với chủ danh mục. Tuy nhiên, nó không cho biết số dòng Fact bị ảnh hưởng. Muốn định lượng tác động, hãy dùng FactSalesUnmatchedProduct trên toàn bộ dòng fact hoặc nối danh sách key ngoại lệ ngược về fact.

### 5.3. Định lượng số dòng và giá trị bị ảnh hưởng

Có thể tạo các chỉ số kiểm tra trong Power Query:

```powerquery
UnmatchedRowCount =
    Table.RowCount(FactSalesUnmatchedProduct)
```

```powerquery
UnmatchedNetAmount =
    List.Sum(
        List.RemoveNulls(
            FactSalesUnmatchedProduct[NetAmountVnd]
        )
    )
```

Tách riêng số dòng thiếu khóa:

```powerquery
MissingKeyRowCount =
    Table.RowCount(FactSalesMissingKey)
```

Không cộng số dòng ProductKey = null vào số dòng có khóa không khớp. Hai nhóm có nguyên nhân và cách khắc phục khác nhau.

## 6. Kiểm tra khóa ghép khi một cột chưa đủ

Một số mã chỉ duy nhất trong phạm vi công ty hoặc hệ thống nguồn. Ví dụ ProductCode = 00105 có thể xuất hiện ở hai pháp nhân. Khi đó khóa relationship có thể cần tổ hợp CompanyKey + ProductCode.

### 6.1. Kiểm tra tính duy nhất theo tổ hợp

```powerquery
DimProductCompositeCounts =
    Table.Group(
        DimProductTyped,
        {"CompanyKey", "ProductCode"},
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
DimProductCompositeDuplicates =
    Table.SelectRows(
        DimProductCompositeCounts,
        each [KeyCount] > 1
    )
```

Phải kiểm tra từng thành phần khóa không null/rỗng theo hợp đồng dữ liệu. Một khóa ghép có thành phần null có thể tạo ra một tổ hợp không đủ nhận diện.

### 6.2. Power BI relationship chỉ dùng các cột khóa tương ứng

Trong giao diện relationship của Power BI, mỗi phía nối bằng một cột. Với khóa tự nhiên gồm nhiều thành phần, hãy tạo một cột khóa ghép hoặc surrogate key ở cả hai bảng bằng cùng quy tắc rồi nối hai cột đó.

Ví dụ:

```powerquery
ProductCompanyKey =
    if [CompanyKey] = null
        or [ProductCode] = null
        or Text.Trim([ProductCode]) = ""
    then
        null
    else
        Text.From([CompanyKey])
        & "|"
        & Text.Upper(Text.Trim([ProductCode]))
```

Chỉ dùng dấu phân cách nếu hợp đồng dữ liệu bảo đảm nó không gây va chạm. Tốt hơn là giữ các thành phần khóa gốc, kiểm tra từng thành phần và tạo surrogate key ở kho dữ liệu nếu mô hình có nhiều nguồn.

## 7. Dùng DAX để liệt kê khóa Fact không có Dimension

Sau khi dữ liệu đã nạp vào model, DAX có thể hỗ trợ kiểm tra và tạo bảng ngoại lệ. Trước tiên cần có relationship dự kiến giữa DimProduct[ProductKey] và FactSales[ProductKey], hoặc ít nhất hai cột có cùng kiểu dữ liệu để so sánh.

### 7.1. Tạo calculated table bằng EXCEPT

```dax
UnmatchedProductKeys =
VAR FactKeys =
    FILTER (
        DISTINCT ( FactSales[ProductKey] ),
        NOT ISBLANK ( FactSales[ProductKey] )
    )
VAR DimensionKeys =
    FILTER (
        DISTINCT ( DimProduct[ProductKey] ),
        NOT ISBLANK ( DimProduct[ProductKey] )
    )
RETURN
    EXCEPT ( FactKeys, DimensionKeys )
```

EXCEPT(A, B) trả các giá trị có trong A nhưng không có trong B. Ở đây:

- A là các ProductKey khác blank có trong Fact.
- B là các ProductKey khác blank có trong Dimension.
- Kết quả là các khóa fact chưa có dimension tương ứng.

Với ví dụ, bảng kết quả có 105.

DISTINCT được dùng để lấy các giá trị thật từ cột. Cần lọc blank riêng vì blank là lỗi chất lượng khác với khóa không khớp. Ngoài ra, VALUES có thể bao gồm một blank row đặc biệt do vi phạm relationship; khi lập phép kiểm soát khóa, hãy hiểu rõ sự khác nhau giữa giá trị blank thực và blank row do engine bổ sung.

Calculated table được cập nhật khi model refresh, không thay đổi theo slicer như measure. Đây là bảng kiểm tra chất lượng ở thời điểm refresh.

### 7.2. Đếm số khóa không khớp

```dax
Unmatched Product Key Count =
COUNTROWS ( UnmatchedProductKeys )
```

Chỉ số này đếm số **mã khác nhau** không có trong dimension, không phải số dòng fact bị ảnh hưởng.

### 7.3. Đếm số dòng Fact có khóa không khớp

Chỉ dùng measure có RELATED sau khi khóa trùng ở dimension đã được giải quyết và relationship DimProduct (1) → FactSales (*) đã được tạo hợp lệ. Khi relationship chưa thể tạo, dùng EXCEPT hoặc Power Query anti join để điều tra:

```dax
Unmatched Sales Rows =
COUNTROWS (
    FILTER (
        FactSales,
        NOT ISBLANK ( FactSales[ProductKey] )
            && ISBLANK (
                RELATED ( DimProduct[ProductKey] )
            )
    )
)
```

RELATED được gọi trong row context của FILTER. Khi không tìm thấy dimension tương ứng, biểu thức trả blank. Điều kiện đầu tiên loại dòng fact có khóa blank để không gộp chúng vào nhóm unmatched.

Đếm riêng dòng thiếu khóa:

```dax
Sales Rows Missing Product Key =
COUNTROWS (
    FILTER (
        FactSales,
        ISBLANK ( FactSales[ProductKey] )
    )
)
```

Tổng giá trị doanh thu ở dòng không khớp:

```dax
Unmatched Sales Net VND =
SUMX (
    FILTER (
        FactSales,
        NOT ISBLANK ( FactSales[ProductKey] )
            && ISBLANK (
                RELATED ( DimProduct[ProductKey] )
            )
    ),
    FactSales[NetAmountVnd]
)
```

Các measure chịu ảnh hưởng filter context của báo cáo. Nếu muốn một chỉ số kiểm soát toàn bộ fact bất kể slicer sản phẩm/ngày, cần thiết kế measure với REMOVEFILTERS hoặc ALL phù hợp và hiểu rõ filter context của các bảng liên quan. Không tự ý xóa mọi filter nếu mục đích là xem ngoại lệ theo kỳ hoặc đơn vị.

## 8. Kiểm tra khóa trùng ở phía một bằng DAX

Có thể tạo calculated table liệt kê các ProductKey xuất hiện nhiều lần:

```dax
DuplicateProductKeys =
VAR KeyCounts =
    ADDCOLUMNS (
        FILTER (
            DISTINCT ( DimProduct[ProductKey] ),
            NOT ISBLANK ( DimProduct[ProductKey] )
        ),
        "KeyCount",
            CALCULATE ( COUNTROWS ( DimProduct ) )
    )
RETURN
    FILTER ( KeyCounts, [KeyCount] > 1 )
```

Với ví dụ, kết quả có ProductKey = 103 và KeyCount = 2.

Nếu bảng dimension có một dòng blank thực, hãy tạo bảng kiểm tra blank riêng:

```dax
Product Dimension Blank Key Rows =
COUNTROWS (
    FILTER (
        DISTINCT ( DimProduct[ProductKey] ),
        ISBLANK ( DimProduct[ProductKey] )
    )
)
```

Không nhầm blank row đặc biệt mà Power BI thêm khi relationship có khóa ngoại không khớp với một dòng blank thực trong dữ liệu dimension. Khi kiểm tra dữ liệu gốc, dùng Power Query hoặc nguồn dữ liệu để phân biệt hai trường hợp.

Nếu Power BI không cho tạo relationship 1:* do duplicate ở phía dimension, đó là tín hiệu cần sửa dữ liệu hoặc grain. Đừng đổi cardinality sang many-to-many chỉ để vượt qua thông báo.

## 9. Thành viên (Blank) và referential integrity

Trong relationship 1:* có khóa ngoại ở phía nhiều không tìm thấy khóa phía một, Power BI có thể bổ sung một **blank row** ở phía one table để đại diện cho các dòng fact không khớp. Trong visual dùng trường dimension, doanh thu từ các dòng này có thể xuất hiện dưới nhãn (Blank).

Ví dụ:

| ProductName | Sales Net |
|---|---:|
| Trà xanh | 200.000 |
| Cà phê | 210.000 |
| Cốc sứ | 300.000 |
| (Blank) | 130.000 |

Trong ví dụ này, (Blank) minh họa cả dòng orphan 90.000 VND và dòng có khóa null 40.000 VND nếu cả hai vẫn chưa được ánh xạ. Hai nguyên nhân phải được tách riêng trong bảng kiểm soát dù có thể cùng xuất hiện dưới nhãn blank trong visual.

Dòng (Blank) có thể là dấu hiệu của:

- Fact mang khóa không tồn tại trong dimension.
- Fact có khóa null.
- Dimension có khóa blank.
- Một phép biến đổi kiểu dữ liệu hoặc chuẩn hóa khóa không nhất quán.

Không xóa (Blank) khỏi visual để che lỗi. Trước hết hãy đo số dòng và giá trị thuộc nhóm này, xác định nguyên nhân rồi sửa hoặc ánh xạ theo chính sách.

### 9.1. Phân biệt ba loại tình huống

| Tình huống | Ví dụ | Kiểm tra |
|---|---|---|
| Khóa ngoại không khớp | Fact có ProductKey 105, dimension không có 105 | Left Anti hoặc EXCEPT |
| Khóa ngoại bị thiếu | Fact có ProductKey null | Kiểm tra blank riêng |
| Dimension có khóa blank | Dimension có một dòng ProductKey null | Kiểm tra blank key ở phía một |

Một dòng dimension mang tên Unknown nhưng có khóa thay thế hợp lệ như -1 là một thiết kế khác. Nếu Fact được ánh xạ có chủ đích sang -1, quan hệ có thể khớp; tuy vậy cần giữ cột trạng thái hoặc nguồn gốc để biết đây là bản ghi chưa xác định, tránh coi nó là dữ liệu đầy đủ.

### 9.2. Thiết kế Unknown member có kiểm soát

Nếu quy trình nghiệp vụ cho phép giữ giao dịch chưa biết sản phẩm:

1. Tạo một dòng dimension riêng với khóa sentinel không trùng, ví dụ -1, tên Chưa xác định.
2. Trong pipeline, ánh xạ các Fact có khóa thiếu hoặc chưa tìm thấy sang -1 theo chính sách.
3. Giữ trường ProductKeyOriginal hoặc cờ ProductKeyStatus để truy vết nguyên nhân.
4. Báo cáo số dòng và doanh thu đã ánh xạ sang Unknown.
5. Theo dõi việc thay thế Unknown khi master data được bổ sung.

Không dùng -1 nếu khóa hiện tại có thể chứa giá trị đó hoặc hệ thống nguồn đã định nghĩa sentinel khác. Không thay thế khóa lỗi bằng Unknown nếu nghiệp vụ yêu cầu dừng refresh khi không tìm thấy dimension.

## 10. Tạo relationship đúng trong Model view

Sau khi dimension đạt tính duy nhất và các ngoại lệ fact đã được thống kê, mở **Model view** trong Power BI Desktop:

1. Xác nhận DimProduct[ProductKey] và FactSales[ProductKey] cùng kiểu dữ liệu.
2. Kéo DimProduct[ProductKey] sang FactSales[ProductKey], hoặc dùng Manage relationships → New.
3. Chọn cardinality **One to many (1:*)** với DimProduct ở phía một.
4. Đặt Cross-filter direction là **Single** trong mô hình star schema thông thường.
5. Đánh dấu relationship là Active nếu đây là đường lọc chính.
6. Kiểm tra đường nối và biểu tượng 1 / * trên Model view.
7. Tạo visual kiểm tra doanh thu theo DimProduct[ProductName] và xác minh nhóm (Blank).

### 10.1. Vì sao không chọn Many-to-many để tránh lỗi khóa?

Nếu Power BI báo phía dimension có khóa trùng, chọn Many-to-many có thể làm relationship được tạo nhưng không sửa được nguyên nhân dữ liệu:

- Dimension không còn đảm bảo một dòng cho mỗi sản phẩm.
- Bộ lọc có thể truyền qua nhiều đường và tạo kết quả khó giải thích.
- Một fact có thể ghép với nhiều dòng dimension.
- Tổng KPI có thể bị lặp hoặc phân bổ không rõ ràng.

Many-to-many chỉ phù hợp khi nghiệp vụ thật sự có quan hệ nhiều-nhiều, thường cần một bảng bridge và quy tắc phân bổ/đếm rõ ràng. Không dùng nó như cách bỏ qua kiểm tra khóa phía một.

### 10.2. Giữ hướng lọc đơn khi có thể

Trong star schema, dimension thường lọc fact theo hướng một chiều. Cross-filter Both có thể cần trong một số mô hình đặc biệt, nhưng cũng có thể tạo đường lọc mơ hồ hoặc làm thay đổi kết quả measure.

Trước khi đổi sang Both, xác định mục tiêu nghiệp vụ, kiểm tra các đường relationship đang có và thử bằng các trường hợp kiểm soát. Không dùng Both để làm cho một khóa không khớp biến mất.

## 11. Lưu ý riêng với DirectQuery và Assume Referential Integrity

Trong một số relationship giữa bảng DirectQuery, Power BI có tùy chọn **Assume referential integrity**. Khi được bật, engine có thể tạo truy vấn nguồn dùng inner join thay cho outer join trong một số tình huống, giúp nguồn xử lý hiệu quả hơn.

Tùy chọn này chỉ an toàn khi hệ thống nguồn thực sự bảo đảm mọi khóa ngoại ở bảng nhiều đều có khóa tương ứng ở bảng một. Nếu Fact còn khóa orphan, inner join có thể loại bỏ các dòng không khớp khỏi kết quả.

Trước khi bật:

- Kiểm tra khóa dimension là duy nhất.
- Kiểm tra khóa ngoại fact không null/không khớp theo quy tắc nguồn.
- Xác nhận ràng buộc khóa ngoại ở database hoặc quy trình ETL có hiệu lực thực tế.
- Đối chiếu số dòng và tổng tiền với truy vấn nguồn.
- Xem xét cách dữ liệu mới được nạp và thời điểm cập nhật hai bảng.

Không bật Assume Referential Integrity chỉ vì muốn DirectQuery nhanh hơn. Nếu không chứng minh được điều kiện toàn vẹn tham chiếu, giữ tùy chọn ở trạng thái không giả định.

## 12. Đối soát trước và sau khi tạo relationship

Với dữ liệu mẫu ở phần 3, có thể lập bảng kiểm soát:

| Chỉ tiêu | Kết quả |
|---|---:|
| Fact rows | 6 |
| Fact rows có ProductKey | 5 |
| Fact rows thiếu ProductKey | 1 |
| Fact rows có khóa không khớp | 1 |
| Distinct unmatched ProductKey | 1 |
| Unmatched ProductKey | 105 |
| Unmatched NetAmountVnd | 90.000 VND |
| Fact NetAmountVnd tổng | 840.000 VND |

Trong dimension:

| Chỉ tiêu | Kết quả |
|---|---:|
| Dimension rows | 5 |
| Blank ProductKey rows | 0 |
| Distinct nonblank ProductKey | 4 |
| Duplicate ProductKey count | 1 |
| Duplicate ProductKey | 103 |

Lưu ý Duplicate ProductKey count = 1 ở đây là số **mã** trùng, không phải số dòng dư. Mã 103 xuất hiện hai dòng nên có một dòng vượt quá nếu chỉ cần một dòng cho mỗi khóa. Trong báo cáo chất lượng nên ghi cả số khóa trùng và tổng số dòng thuộc nhóm trùng.

Sau khi dimension được sửa, nếu Fact orphan và blank được xử lý theo chính sách, các chỉ tiêu cần được kiểm lại:

- Số dòng Fact trước/sau refresh không thay đổi ngoài thay đổi nguồn đã giải thích.
- SalesLineID vẫn duy nhất theo grain.
- Tổng tiền trước/sau relationship không đổi.
- Số dòng và doanh thu thuộc Unknown/Blank đúng với số liệu ngoại lệ được chấp nhận.
- Không còn khóa trùng phía một.
- Số dòng Fact không khớp được đưa về 0 hoặc được ánh xạ Unknown theo quy tắc đã duyệt.

## 13. Mẫu bảng kiểm soát chất lượng cho mô hình

Một query hoặc bảng audit có thể ghi lại:

| Control | Giá trị | Mục tiêu |
|---|---:|---|
| DimProduct_RowCount |  | Theo dõi kích thước dimension |
| DimProduct_DistinctKeyCount |  | So với số dòng dimension hợp lệ |
| DimProduct_DuplicateKeyCount |  | Bằng 0 nếu yêu cầu khóa duy nhất |
| DimProduct_BlankKeyRows |  | Bằng 0 nếu khóa bắt buộc |
| FactSales_RowCount |  | Theo dõi số dòng fact |
| FactSales_DistinctSalesLineID |  | Bằng số dòng nếu grain là một dòng bán |
| FactSales_MissingProductKeyRows |  | Theo dõi khóa thiếu |
| FactSales_UnmatchedProductRows |  | Bằng 0 hoặc nằm trong ngưỡng đã duyệt |
| FactSales_UnmatchedNetAmount |  | Định lượng ảnh hưởng KPI |
| FactSales_TotalNetAmount |  | Đối soát tổng doanh thu |

Không nên chỉ đưa các con số này vào một dashboard chất lượng mà không có hành động vận hành. Mỗi control cần có:

- Chủ sở hữu dữ liệu chịu trách nhiệm.
- Ngưỡng chấp nhận.
- Hành động khi vượt ngưỡng.
- Thời điểm kiểm tra.
- Batch/refresh ID để truy vết.

## 14. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Đếm khóa lặp ở Fact rồi coi là lỗi | Báo động giả vì fact có nhiều giao dịch cùng dimension | Kiểm tra tính duy nhất ở phía một |
| Dùng Remove Duplicates ngay trên Dimension | Có thể bỏ bản ghi đúng hoặc che xung đột | Group, xem chi tiết và giải quyết theo nghiệp vụ |
| Chọn Many-to-many khi One-to-many lỗi | Che vấn đề khóa và làm filter khó kiểm soát | Sửa dimension hoặc thiết kế bridge đúng grain |
| Chỉ kiểm duplicate, không kiểm orphan | Fact không có dimension vẫn lọt vào model | Dùng Left Anti/EXCEPT |
| Gộp null và unmatched thành một nhóm | Không xác định được nguyên nhân | Báo cáo riêng missing key và unmatched key |
| Ẩn (Blank) trên visual | Che doanh thu chưa phân loại | Định lượng và xử lý ngoại lệ |
| Tự ánh xạ mọi khóa lỗi sang Unknown | Có thể che lỗi hệ thống nguồn | Dùng sentinel và trạng thái theo chính sách |
| Không kiểm tra kiểu dữ liệu hai phía | Relationship không tạo được hoặc không khớp | Chuẩn hóa kiểu và mã từ nguồn |
| Dùng mã tự nhiên làm khóa SCD2 | Một mã có nhiều phiên bản, relationship không duy nhất | Dùng surrogate key phiên bản |
| Bật Assume Referential Integrity khi chưa xác minh | DirectQuery có thể bỏ dòng orphan | Chỉ bật khi nguồn bảo đảm RI |
| Đổi Cross-filter Both để sửa kết quả | Tạo đường lọc mơ hồ | Thiết kế lại mô hình và measure |

## 15. Bài thực hành độc lập: kiểm tra dimension sản phẩm và fact bán hàng

**Tình huống giả định riêng:** nhóm BI chuẩn bị mô hình bán hàng cho tháng 12/2026. Mỗi dòng FactSales là một dòng hàng bán. SalesLineID là khóa duy nhất của fact. DimProduct được thiết kế một dòng cho mỗi sản phẩm hiện hành, dùng ProductKey kiểu số nguyên làm khóa phía một. Fact được phép có nhiều dòng cùng ProductKey. Khóa null trong Fact phải được thống kê riêng; khóa có giá trị nhưng không tồn tại trong Dimension phải được ghi thành ngoại lệ.

### 15.1. Dữ liệu Dimension

| ProductKey | ProductName | Category |
|---:|---|---|
| 201 | Bánh quy | Thực phẩm |
| 202 | Nước suối | Đồ uống |
| 203 | Hộp đựng | Gia dụng |
| 203 | Hộp đựng 1 lít | Gia dụng |
| 204 | Cà phê rang | Đồ uống |

### 15.2. Dữ liệu Fact

| SalesLineID | ProductKey | NetAmountVnd |
|---|---:|---:|
| D-001 | 201 | 120.000 |
| D-002 | 202 | 80.000 |
| D-003 | 201 | 60.000 |
| D-004 | 205 | 150.000 |
| D-005 | 204 | 90.000 |
| D-006 | null | 40.000 |
| D-007 | 202 | 110.000 |

### 15.3. Nhiệm vụ

1. Xác định grain và khóa phía một/phía nhiều của hai bảng.
2. Dùng Group By hoặc Table.Group tìm ProductKey trùng trong Dimension.
3. Tạo query kiểm tra dòng Dimension có khóa null.
4. Dùng Left Anti Join tìm các dòng Fact có ProductKey không tồn tại ở Dimension, đồng thời tách dòng Fact có ProductKey null.
5. Tính số khóa unmatched distinct, số dòng Fact unmatched và tổng NetAmountVnd bị ảnh hưởng.
6. Giải thích vì sao ProductKey 201 và 202 lặp ở Fact là hợp lệ.
7. Đề xuất cách xử lý hai dòng ProductKey 203 trước khi tạo relationship 1:*.
8. Viết DAX EXCEPT để liệt kê ProductKey trong Fact nhưng không có trong Dimension.
9. Nếu Fact được ánh xạ khóa 205 sang Unknown member -1, nêu các chỉ tiêu cần giữ để vẫn truy vết được bản ghi chưa phân loại.
10. Xác định các điều kiện cần xác minh trước khi bật Assume Referential Integrity trong DirectQuery.

### 15.4. Gợi ý tự đối chiếu

```text
Dimension:
Rows = 5
Distinct nonblank ProductKey = 4
Duplicate key = 203
Duplicate key count = 1
Duplicate rows for key 203 = 2

Fact:
Rows = 7
Distinct SalesLineID = 7
Missing ProductKey rows = 1
Unmatched ProductKey = 205
Unmatched Fact rows = 1
Unmatched NetAmountVnd = 150.000 VND
Missing-key NetAmountVnd = 40.000 VND

Fact total =
120.000 + 80.000 + 60.000 + 150.000
+ 90.000 + 40.000 + 110.000
= 650.000 VND
```

ProductKey 201 xuất hiện hai lần ở Fact và 202 cũng xuất hiện hai lần; đây là các khóa ngoại lặp hợp lệ. ProductKey 203 xuất hiện hai lần ở dimension nên cần chủ danh mục giải quyết. ProductKey 205 là khóa có giá trị nhưng chưa được ánh xạ; dòng có ProductKey null là trường hợp thiếu khóa riêng.

Nếu dùng Unknown member -1, hãy lưu ProductKey gốc hoặc trạng thái mapping để biết D-004 vốn mang mã 205 chưa có trong dimension. Dòng D-006 thiếu khóa cũng cần trạng thái riêng, không gộp hai nguyên nhân chỉ vì cùng được ánh xạ về Unknown.

## 16. Checklist trước khi công bố mô hình

- [ ] Grain của mỗi bảng đã được mô tả bằng một câu rõ ràng.
- [ ] Khóa phía một xác định duy nhất một dòng dimension.
- [ ] Khóa null/rỗng ở dimension được kiểm tra riêng.
- [ ] Các khóa trùng được liệt kê cùng toàn bộ dòng chi tiết liên quan.
- [ ] Đã phân biệt bản sao, xung đột thuộc tính, khóa ghép thiếu và lịch sử SCD2.
- [ ] Kiểu dữ liệu và quy tắc chuẩn hóa khóa thống nhất ở hai phía.
- [ ] Khóa lặp ở fact được chấp nhận khi đúng với grain.
- [ ] Dòng fact có khóa null được thống kê riêng.
- [ ] Dòng fact có khóa không tồn tại trong dimension được tìm bằng Left Anti hoặc EXCEPT.
- [ ] Số khóa unmatched và số dòng fact unmatched được phân biệt.
- [ ] Giá trị KPI của dòng ngoại lệ được định lượng.
- [ ] Relationship có cardinality đúng, hướng lọc có chủ đích và trạng thái Active phù hợp.
- [ ] Không dùng Many-to-many để né lỗi dimension không duy nhất.
- [ ] Nhóm (Blank) được kiểm tra và giải trình.
- [ ] Unknown member, nếu có, dùng sentinel được phê duyệt và giữ trạng thái truy vết.
- [ ] Assume Referential Integrity chỉ bật khi nguồn thực sự bảo đảm khóa ngoại.
- [ ] Row count, distinct fact key và tổng KPI khớp control độc lập.
- [ ] Có chủ sở hữu, ngưỡng và hành động cho từng kiểm soát chất lượng.

**Kết luận:** Quan hệ 1:* trong Power BI chỉ đáng tin cậy khi khóa ở phía một duy nhất và các khóa ngoại ở phía nhiều được kiểm tra. Hãy dùng Table.Group để phát hiện khóa trùng, Left Anti hoặc EXCEPT để tìm khóa fact không khớp, đồng thời tách blank khỏi orphan key. Sau đó xác minh cardinality, filter direction, blank member và tổng KPI. Các kiểm soát này giúp phát hiện lỗi toàn vẹn tham chiếu trước khi chúng làm sai phân loại và quyết định kinh doanh.
