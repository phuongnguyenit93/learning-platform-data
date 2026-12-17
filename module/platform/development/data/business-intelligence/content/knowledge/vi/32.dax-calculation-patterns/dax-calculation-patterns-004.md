# Đọc giá trị từ bảng liên quan bằng RELATED và kiểm tra khóa thiếu

> **Chương:** Mẫu tính DAX  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích cách `RELATED` lấy một giá trị từ bảng có quan hệ trong mô hình dữ liệu.
- Xác định điều kiện cần có về relationship, cardinality, khóa và row context.
- Viết calculated column sử dụng `RELATED` để bổ sung thuộc tính từ dimension vào fact.
- Dùng `RELATED` bên trong iterator như `SUMX` hoặc `FILTER` khi cần xử lý từng dòng.
- Phân biệt `RELATED` với `RELATEDTABLE` và `LOOKUPVALUE`.
- Nhận diện khóa ngoại bị null, khóa không tìm thấy dimension và khóa dimension bị trùng.
- Tạo cột trạng thái và measure đếm các dòng có khóa thiếu hoặc không khớp.
- Dùng `EXCEPT`, `VALUES` và Power Query Left Anti Join để lập danh sách khóa ngoại lệ.
- Đối soát số dòng và KPI trước/sau khi xử lý khóa thiếu.
- Thiết kế quy trình xử lý unknown member và kiểm thử trước khi phát hành báo cáo.

## 2. Bài toán: bổ sung thông tin sản phẩm vào dòng bán hàng

Một doanh nghiệp lưu giao dịch ở bảng FactSales và danh mục ở bảng DimProduct. FactSales chứa mã sản phẩm, số lượng và doanh thu; DimProduct chứa tên, nhóm và thuộc tính sản phẩm.

Người phân tích cần hiển thị tên sản phẩm và nhóm sản phẩm trên từng order line. Đồng thời, nhóm BI cần phát hiện các giao dịch có ProductKey bị trống hoặc không tồn tại trong DimProduct.

### 2.1. Bảng DimProduct

| ProductKey | ProductName | Category |
|---|---|---|
| P01 | Laptop | Computing |
| P02 | Mouse | Accessories |
| P03 | Monitor | Displays |

Mỗi ProductKey trong DimProduct phải xác định duy nhất một sản phẩm.

### 2.2. Bảng FactSales

| OrderLineID | ProductKey | Qty | Net_kVND |
|---|---|---:|---:|
| L001 | P01 | 2 | 2.000 |
| L002 | P02 | 3 | 150 |
| L003 | P99 | 1 | 500 |
| L004 | *(blank)* | 2 | 80 |
| L005 | P03 | 1 | 600 |

Trong ví dụ:

- P01, P02 và P03 có trong DimProduct.
- P99 có giá trị nhưng không có dòng tương ứng trong DimProduct.
- L004 không có ProductKey.
- Tổng nguồn gồm 5 order line và 3.330 nghìn VND.
- Ba dòng khớp dimension có tổng 2.750 nghìn VND.
- Một dòng có khóa không khớp (P99) có 500 nghìn VND.
- Một dòng có khóa nguồn bị trống có 80 nghìn VND.

Đây là hai loại ngoại lệ khác nhau. Không nên gộp chúng thành một nhãn “sản phẩm lỗi” nếu quy trình xử lý cần biết lỗi đến từ nguồn nào.

## 3. Relationship cần có trước khi dùng RELATED

`RELATED` không phải hàm dò tìm tùy ý trên một bảng bất kỳ. Hàm đi theo relationship đã được định nghĩa trong semantic model để lấy giá trị ở bảng liên quan.

### 3.1. Mô hình quan hệ

~~~mermaid
flowchart LR
    P["DimProduct<br/>Một dòng / ProductKey"] -->|"1 : *"| F["FactSales<br/>Một dòng / OrderLineID"]
    F --> R["RELATED(Product[ProductName])"]
    R --> O["ProductName trên từng dòng Sales"]
~~~

Relationship mong muốn:

`DimProduct[ProductKey] 1 → * FactSales[ProductKey]`

- DimProduct là phía one, có ProductKey duy nhất.
- FactSales là phía many, ProductKey có thể lặp vì một sản phẩm xuất hiện trong nhiều order line.
- Hai cột khóa cần có kiểu dữ liệu tương thích và cùng quy ước mã.
- Relationship phải tồn tại và có thể được `RELATED` sử dụng; mô hình minh họa dùng regular one-to-many relationship đang được bật.

### 3.2. Kiểm tra trước khi tạo relationship

| Kiểm tra | Điều kiện đạt |
|---|---|
| Khóa dimension | ProductKey duy nhất trong DimProduct |
| Kiểu dữ liệu | Hai ProductKey cùng kiểu, ví dụ Text |
| Chuẩn hóa | Không có khoảng trắng hoặc khác biệt mã ngoài quy ước |
| Null phía dimension | Không có ProductKey null |
| Cardinality | One-to-many từ DimProduct đến FactSales |
| Relationship | Đúng cột, đúng bảng và được bật |
| Grain | DimProduct một dòng mỗi sản phẩm; FactSales một dòng mỗi order line |

Nếu ProductKey bị trùng ở DimProduct, phía one không còn duy nhất và relationship có thể không tạo được hoặc phải dùng cấu trúc many-to-many. Không giải quyết bằng cách chọn tùy ý một dòng dimension; cần xác định vì sao danh mục có nhiều dòng cho cùng khóa và liệu đó là lịch sử thay đổi thuộc tính hay dữ liệu trùng.

### 3.3. Chiều lọc và RELATED

Relationship thường được thiết kế để dimension lọc fact theo chiều một chiều. `RELATED` sử dụng row context hiện tại ở bảng đang tính và relationship để lấy một giá trị từ phía liên quan.

Không cần bật cross-filter Both chỉ để làm cho `RELATED` hoạt động. Chiều lọc của relationship và khả năng truy cập dòng liên quan của `RELATED` là hai vấn đề khác nhau.

## 4. Cú pháp và cách đọc RELATED

Cú pháp:

~~~dax
RELATED ( <column> )
~~~

Đối số là một cột ở bảng liên quan. Ví dụ:

~~~dax
Product Name =
RELATED ( DimProduct[ProductName] )
~~~

Khi tạo calculated column trong FactSales:

- Dòng hiện tại thuộc FactSales.
- `RELATED` đọc FactSales[ProductKey] của dòng đó.
- Hàm đi theo relationship đến DimProduct.
- Hàm trả về DimProduct[ProductName] của sản phẩm khớp.

Có thể lấy một thuộc tính khác từ cùng dimension:

~~~dax
Product Category =
RELATED ( DimProduct[Category] )
~~~

Mỗi calculated column được lưu theo từng dòng sau khi model tính toán lại. Nếu chỉ cần dùng tên/nhóm sản phẩm để hiển thị trên visual, có thể đặt trực tiếp trường từ DimProduct vào visual nhờ relationship; không phải lúc nào cũng cần sao chép thuộc tính bằng calculated column.

### 4.1. RELATED cần row context

`RELATED` thường được dùng trong:

- Calculated column, nơi mỗi dòng tạo row context.
- Biểu thức iterator như `SUMX`, `FILTER` hoặc `ADDCOLUMNS`, nơi hàm tạo row context khi duyệt bảng.

Ví dụ calculated column:

~~~dax
Product Name =
RELATED ( DimProduct[ProductName] )
~~~

Ví dụ iterator:

~~~dax
Sales by Product Category =
SUMX (
    FactSales,
    FactSales[Qty] *
        RELATED ( DimProduct[Category Weight] )
)
~~~

Ví dụ thứ hai giả định DimProduct có cột số Category Weight và relationship phù hợp. `SUMX` duyệt từng dòng FactSales; trong row context của mỗi dòng, `RELATED` lấy Category Weight tương ứng rồi biểu thức được tính.

Không thể lấy một dòng FactSales cụ thể trong measure chỉ bằng cách viết `RELATED` mà không có row context. Nếu cần một thuộc tính duy nhất trong filter context của measure, cân nhắc `SELECTEDVALUE` trên dimension hoặc thiết kế measure phù hợp.

### 4.2. RELATED không phải phép tổng hợp

`RELATED` trả về một giá trị từ dòng liên quan phía one. Nó không cộng, đếm hay chọn ngẫu nhiên trong nhiều dòng.

Nếu cần tổng doanh thu, dùng measure:

~~~dax
Net Sales =
SUM ( FactSales[Net_kVND] )
~~~

Nếu cần tổng hợp doanh thu theo nhóm sản phẩm, dùng relationship và dimension trong visual hoặc dùng iterator/measure theo đúng mục tiêu. Không dùng `RELATED` để thay thế `SUM`, `MIN` hoặc `MAX`.

### 4.3. Kết quả khi không có dòng liên quan

Nếu khóa phía fact không tìm được dòng tương ứng trong dimension, `RELATED` thường trả BLANK cho thuộc tính được yêu cầu thông qua blank/unknown member của relationship. Kết quả BLANK không cho biết nguyên nhân là:

- FactSales[ProductKey] thực sự null.
- ProductKey có giá trị nhưng không có trong DimProduct.
- Dimension có dữ liệu thuộc tính bị null dù khóa có khớp.

Vì vậy, cần kiểm tra khóa và thuộc tính riêng. Không suy luận “ProductName blank” đồng nghĩa “ProductKey bị thiếu”.

## 5. Tạo calculated column bằng RELATED

Trong Power BI Desktop:

1. Mở Data view hoặc Model view.
2. Chọn bảng FactSales.
3. Chọn **New column**.
4. Nhập công thức DAX.
5. Xác nhận tên bảng và cột được IntelliSense gợi ý.
6. Kiểm tra một số OrderLineID có khóa khớp và khóa lỗi.
7. Đối chiếu kết quả với DimProduct.

Công thức:

~~~dax
Product Name =
RELATED ( DimProduct[ProductName] )
~~~

Kết quả mong đợi:

| OrderLineID | ProductKey | Product Name |
|---|---|---|
| L001 | P01 | Laptop |
| L002 | P02 | Mouse |
| L003 | P99 | BLANK |
| L004 | *(blank)* | BLANK |
| L005 | P03 | Monitor |

Calculated column thuận tiện khi thuộc tính tra cứu cần dùng nhiều lần trong model hoặc làm khóa/nhãn trong logic khác. Tuy nhiên, nó làm tăng dung lượng model và có thể tạo dữ liệu lặp trong fact. Nếu chỉ cần hiển thị thuộc tính, ưu tiên dùng trường dimension qua relationship.

### 5.1. Cột phân loại khóa

Để tách khóa trống khỏi khóa không khớp, tạo calculated column:

~~~dax
Product Key Status =
VAR FactProductKey = FactSales[ProductKey]
VAR RelatedProductKey =
    RELATED ( DimProduct[ProductKey] )
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( FactProductKey ), "Missing source key",
        ISBLANK ( RelatedProductKey ), "Unmatched dimension key",
        "Matched"
    )
~~~

Kết quả theo ví dụ:

| OrderLineID | ProductKey | Product Key Status |
|---|---|---|
| L001 | P01 | Matched |
| L002 | P02 | Matched |
| L003 | P99 | Unmatched dimension key |
| L004 | *(blank)* | Missing source key |
| L005 | P03 | Matched |

Công thức giả định DimProduct[ProductKey] là khóa dimension không null và duy nhất. Nếu dimension có một dòng khóa blank được tạo có chủ đích, cần quy định rõ dòng đó có phải unknown member được quản trị hay không.

## 6. Phân biệt RELATED, RELATEDTABLE và LOOKUPVALUE

Ba hàm này có liên quan đến việc lấy dữ liệu từ bảng khác nhưng có mục đích khác nhau.

| Hàm | Hướng/đầu ra | Khi dùng |
|---|---|---|
| `RELATED` | Lấy một giá trị scalar từ phía one sang dòng hiện tại ở phía many | Fact cần lấy thuộc tính dimension |
| `RELATEDTABLE` | Trả về bảng các dòng liên quan, thường từ phía one sang các dòng phía many | Dimension cần xem các giao dịch liên quan |
| `LOOKUPVALUE` | Tìm giá trị theo một hoặc nhiều cặp cột tìm kiếm, không bắt buộc phải dùng relationship | Tra cứu khi không có relationship phù hợp hoặc cần logic tra cứu cụ thể |

### 6.1. RELATEDTABLE

Trong calculated column của DimProduct, có thể đếm số order line liên quan:

~~~dax
Sales Line Count =
COUNTROWS (
    RELATEDTABLE ( FactSales )
)
~~~

Ở đây:

- Dòng hiện tại thuộc DimProduct.
- `RELATEDTABLE` trả bảng các dòng FactSales liên quan đến sản phẩm đó.
- `COUNTROWS` đếm số dòng trong bảng được trả về.

`RELATEDTABLE` trả về table expression, không phải một giá trị đơn. Cần đưa nó vào hàm nhận bảng như `COUNTROWS` hoặc `SUMX`.

### 6.2. LOOKUPVALUE

Ví dụ tra cứu tên sản phẩm theo ProductKey:

Tạo calculated column trong FactSales để ví dụ có row context cho `FactSales[ProductKey]`:

~~~dax
Product Name Lookup =
LOOKUPVALUE (
    DimProduct[ProductName],
    DimProduct[ProductKey],
    FactSales[ProductKey]
)
~~~

`LOOKUPVALUE` có thể dùng mà không cần relationship tương ứng, nhưng kết quả cần xác định duy nhất. Nếu các dòng khớp trả về nhiều giá trị khác nhau, hàm có thể báo lỗi; nếu tất cả kết quả giống nhau thì trả giá trị đó. Khi không tìm thấy kết quả, hàm trả BLANK hoặc alternate result nếu được cung cấp.

Nếu mô hình đã có relationship đúng từ fact đến dimension, `RELATED` thường dễ đọc và thể hiện rõ thiết kế mô hình hơn. Đừng dùng `LOOKUPVALUE` để che relationship sai, khóa trùng hoặc thiếu dimension.

### 6.3. Chọn hàm theo câu hỏi

- Đang ở dòng FactSales và cần ProductName: dùng `RELATED`.
- Đang ở dòng DimProduct và cần bảng giao dịch liên quan: dùng `RELATEDTABLE`.
- Cần tra cứu theo cặp điều kiện mà không có relationship thích hợp: cân nhắc `LOOKUPVALUE` sau khi xác minh tính duy nhất.
- Cần một giá trị dimension duy nhất theo filter context của measure: cân nhắc `SELECTEDVALUE`.


## 7. Phát hiện khóa dimension bị trùng

Trước khi tìm khóa thiếu ở fact, cần xác nhận phía one của relationship thật sự duy nhất. Nếu một ProductKey xuất hiện nhiều lần trong DimProduct, phép tra cứu không còn một dòng dimension rõ ràng.

### 7.1. Ví dụ kiểm tra bằng DAX

Có thể tạo calculated table để liệt kê khóa trùng:

~~~dax
Duplicate Product Keys =
FILTER (
    ADDCOLUMNS (
        FILTER (
            VALUES ( DimProduct[ProductKey] ),
            NOT ISBLANK ( DimProduct[ProductKey] )
        ),
        "RowsInDimension",
            CALCULATE ( COUNTROWS ( DimProduct ) )
    ),
    [RowsInDimension] > 1
)
~~~

Cách đọc:

1. `VALUES` lấy danh sách ProductKey khác nhau.
2. `FILTER` bỏ khóa blank khỏi danh sách kiểm tra.
3. `ADDCOLUMNS` tạo cột đếm số dòng dimension cho từng ProductKey.
4. `CALCULATE` chuyển row context của khóa hiện tại thành filter context để đếm đúng số dòng.
5. `FILTER` chỉ giữ khóa có số dòng lớn hơn một.

Nếu bảng kết quả có dòng, hãy điều tra dimension. Có thể dữ liệu bị nạp trùng, hoặc mô hình cần khóa thay thế/SCD Type 2 để phân biệt các phiên bản sản phẩm theo thời gian.

### 7.2. Kiểm tra bằng Power Query

Một cách khác là Group By:

1. Chọn DimProduct.
2. Giữ ProductKey.
3. Group By theo ProductKey.
4. Thêm phép đếm số dòng.
5. Lọc RowCount lớn hơn 1.
6. Đưa kết quả vào query ngoại lệ.

Không xóa duplicate bằng Remove Duplicates nếu chưa biết dòng nào là bản ghi chuẩn. Nếu DimProduct là dimension lịch sử, nhiều dòng cùng mã tự nhiên có thể hợp lệ khi có ProductVersionKey hoặc khoảng hiệu lực; relationship phải dùng khóa phù hợp với grain fact.

## 8. Tìm khóa fact không có trong dimension

Sau khi xác nhận dimension key duy nhất, kiểm tra ProductKey trong FactSales có tìm thấy ở DimProduct hay không.

### 8.1. Danh sách khóa không khớp bằng EXCEPT

Dùng DAX query để lấy danh sách ProductKey có trong fact nhưng không có trong dimension:

~~~dax
EVALUATE
EXCEPT (
    FILTER (
        VALUES ( FactSales[ProductKey] ),
        NOT ISBLANK ( FactSales[ProductKey] )
    ),
    FILTER (
        VALUES ( DimProduct[ProductKey] ),
        NOT ISBLANK ( DimProduct[ProductKey] )
    )
)
~~~

`EXCEPT` trả về những dòng có trong bảng thứ nhất nhưng không có trong bảng thứ hai. Trong ví dụ, kết quả là P99.

Lưu ý: đây là DAX query chạy trong DAX Query View hoặc công cụ truy vấn DAX; `EVALUATE` không phải cú pháp để khai báo measure. Nếu cần danh sách ngoại lệ được lưu trong model, có thể tạo calculated table với cùng biểu thức nhưng bỏ từ khóa EVALUATE.

### 8.2. Đếm khóa không khớp theo filter context

Measure dưới đây đếm số ProductKey khác nhau không tìm thấy trong dimension theo phạm vi filter hiện tại:

~~~dax
Unmatched Product Key Count =
VAR FactKeys =
    CALCULATETABLE (
        FILTER (
            VALUES ( FactSales[ProductKey] ),
            NOT ISBLANK ( FactSales[ProductKey] )
        ),
        REMOVEFILTERS ( DimProduct )
    )
VAR DimensionKeys =
    CALCULATETABLE (
        FILTER (
            VALUES ( DimProduct[ProductKey] ),
            NOT ISBLANK ( DimProduct[ProductKey] )
        ),
        REMOVEFILTERS ( DimProduct )
    )
RETURN
    COUNTROWS (
        EXCEPT ( FactKeys, DimensionKeys )
    )
~~~

Measure chủ động bỏ filter từ DimProduct khi lập hai danh sách khóa, để một slicer sản phẩm/category không che mất khóa orphan. Các filter khác như ngày, cửa hàng hoặc hệ thống nguồn vẫn được giữ. Nếu cần một chỉ số chịu cả filter DimProduct, hãy tạo measure riêng và mô tả rõ cách blank/unknown member được tính.

### 8.3. Đếm số dòng có ProductKey null

~~~dax
Sales Lines with Missing Product Key =
CALCULATE (
    COUNTROWS (
        FILTER (
            FactSales,
            ISBLANK ( FactSales[ProductKey] )
        )
    ),
    REMOVEFILTERS ( DimProduct )
)
~~~

Đây là số dòng fact không được nguồn cung cấp ProductKey. Nó khác với số khóa có giá trị nhưng không tồn tại trong dimension.

### 8.4. Đếm số dòng có ProductKey không khớp

~~~dax
Sales Lines with Unmatched Product =
CALCULATE (
    COUNTROWS (
        FILTER (
            FactSales,
            NOT ISBLANK ( FactSales[ProductKey] )
                && ISBLANK (
                    RELATED ( DimProduct[ProductKey] )
                )
        )
    ),
    REMOVEFILTERS ( DimProduct )
)
~~~

`FILTER` tạo row context khi duyệt FactSales, vì vậy `RELATED` có thể lấy ProductKey phía dimension của từng dòng. Measure giả định relationship regular đang hoạt động và DimProduct[ProductKey] không null.

### 8.5. Phân loại cả ba trạng thái

~~~dax
Sales Lines with Matched Product =
CALCULATE (
    COUNTROWS (
        FILTER (
            FactSales,
            NOT ISBLANK ( FactSales[ProductKey] )
                && NOT ISBLANK (
                    RELATED ( DimProduct[ProductKey] )
                )
        )
    ),
    REMOVEFILTERS ( DimProduct )
)
~~~

Với dữ liệu mẫu:

| Trạng thái | Số dòng | Net_kVND |
|---|---:|---:|
| Matched | 3 | 2.750 |
| Missing source key | 1 | 80 |
| Unmatched dimension key | 1 | 500 |
| **Tổng** | **5** | **3.330** |

Các measure đếm dòng có thể được đặt trên trang Data Quality. Chúng bỏ filter DimProduct để các dòng orphan không biến mất khi chọn một category, nhưng vẫn giữ filter từ các dimension khác như Date hoặc Store. Kiểm tra phạm vi này với thiết kế bảo mật/RLS của model trước khi dùng làm KPI chất lượng chính thức.

## 9. Tạo bảng ngoại lệ bằng RELATED

Có thể tạo calculated table để lưu các dòng fact cần điều tra:

~~~dax
Product Lookup Exceptions =
FILTER (
    ADDCOLUMNS (
        FactSales,
        "RelatedProductKey",
            RELATED ( DimProduct[ProductKey] ),
        "RelatedProductName",
            RELATED ( DimProduct[ProductName] ),
        "LookupStatus",
            VAR FactKey = FactSales[ProductKey]
            VAR RelatedKey =
                RELATED ( DimProduct[ProductKey] )
            RETURN
                SWITCH (
                    TRUE (),
                    ISBLANK ( FactKey ), "Missing source key",
                    ISBLANK ( RelatedKey ), "Unmatched dimension key",
                    "Matched"
                )
    ),
    [LookupStatus] <> "Matched"
)
~~~

Bảng này chứa các dòng có ProductKey trống hoặc không tìm thấy dimension. Có thể dùng để kiểm tra OrderLineID, SourceSystem, ngày giao dịch và giá trị doanh thu liên quan.

Calculated table được tính lại khi model refresh, không phải danh sách động theo slicer. Nếu cần theo dõi ngoại lệ ở cấp quy trình dữ liệu, nên tạo query audit trong Power Query hoặc bảng kiểm soát ở tầng ETL để giữ lịch sử giữa các lần refresh.

### 9.1. Đừng chỉ kiểm tra tên sản phẩm

Một cột ProductName trống có thể xuất phát từ nhiều nguyên nhân:

- ProductKey trong fact bị null.
- ProductKey có giá trị nhưng không tồn tại trong dimension.
- ProductKey khớp nhưng ProductName trong dimension bị null.
- Relationship sai cột hoặc không hoạt động.
- Mã ở hai phía khác kiểu dữ liệu hoặc chưa chuẩn hóa.

Hãy kiểm tra khóa trước, rồi kiểm tra thuộc tính. Nếu khóa đã khớp nhưng tên sản phẩm null, đó là lỗi chất lượng dimension chứ không phải orphan key.

## 10. Kiểm tra khóa thiếu bằng Power Query

DAX hữu ích để phân tích trong semantic model. Power Query phù hợp để phát hiện và cách ly lỗi ngay trong bước chuẩn bị dữ liệu.

### 10.1. Tạo danh sách khóa không khớp bằng Left Anti Join

~~~powerquery
let
    FactKeys = Table.Distinct(
        Table.SelectColumns(
            FactSales,
            {"ProductKey"}
        )
    ),

    DimensionKeys = Table.Distinct(
        Table.SelectColumns(
            DimProduct,
            {"ProductKey"}
        )
    ),

    NonBlankFactKeys = Table.SelectRows(
        FactKeys,
        each [ProductKey] <> null
    ),

    NonBlankDimensionKeys = Table.SelectRows(
        DimensionKeys,
        each [ProductKey] <> null
    ),

    UnmatchedKeys = Table.NestedJoin(
        NonBlankFactKeys,
        {"ProductKey"},
        NonBlankDimensionKeys,
        {"ProductKey"},
        "DimensionMatch",
        JoinKind.LeftAnti
    )
in
    UnmatchedKeys
~~~

`JoinKind.LeftAnti` giữ các khóa ở bảng thứ nhất không có dòng khớp ở bảng thứ hai. Kết quả của ví dụ là P99.

### 10.2. Tách riêng khóa null ở nguồn

~~~powerquery
let
    MissingSourceKeys = Table.SelectRows(
        FactSales,
        each [ProductKey] = null
    )
in
    MissingSourceKeys
~~~

Không loại dòng null khỏi bảng fact mà không lưu query ngoại lệ. Dòng vẫn có thể chứa doanh thu hợp lệ cần được đối soát.

### 10.3. Kiểm tra kiểu và chuẩn hóa khóa

Trước khi Merge hoặc tạo relationship:

- Đặt ProductKey ở cả hai bảng thành Text.
- Dùng Text.Trim để bỏ khoảng trắng đầu/cuối nếu quy ước mã cho phép.
- Kiểm tra ký tự điều khiển và ký tự không nhìn thấy.
- Giữ nguyên số 0 đầu và ký tự có ý nghĩa.
- Không tự chuyển chữ hoa/thường nếu hệ thống nguồn phân biệt mã.
- Không tự xóa dấu gạch ngang nếu chưa có mapping được duyệt.

Ví dụ làm sạch khoảng trắng:

~~~powerquery
CleanFactKey = Table.TransformColumns(
    FactSales,
    {
        {
            "ProductKey",
            each if _ = null then null else Text.Trim(Text.From(_)),
            type nullable text
        }
    }
)
~~~

Cần áp dụng quy tắc tương ứng cho DimProduct và kiểm tra xem việc chuẩn hóa có làm hai khóa khác nhau trở thành cùng một mã hay không.


## 11. Xử lý khóa thiếu và unknown member

Khi phát hiện ProductKey không khớp, nhóm BI cần thống nhất cách xử lý với chủ dữ liệu. Có hai mục tiêu cần giữ đồng thời:

- Báo cáo vẫn có thể tổng hợp doanh thu chưa phân loại theo một nhóm “Chưa xác định” nếu nghiệp vụ cho phép.
- Nhóm dữ liệu vẫn phải biết khóa gốc nào bị thiếu hoặc không tìm thấy để sửa nguồn/dimension.

### 11.1. Không thay khóa lỗi mà xóa dấu vết

Không nên ghi đè ProductKey P99 hoặc null bằng một mã chung rồi bỏ mất giá trị gốc. Nếu làm vậy, nhóm BI không còn biết mã nào đang chờ bổ sung.

Nên giữ các trường:

| Trường | Ý nghĩa |
|---|---|
| `ProductKeyRaw` | Khóa nguyên bản nhận từ nguồn |
| `ProductKeyResolved` | Khóa dùng để liên kết sau chuẩn hóa |
| `ProductKeyStatus` | Matched, Missing source key hoặc Unmatched dimension key |
| `SourceSystem` | Hệ thống gửi giao dịch |
| `SourceFile`/`LoadBatchID` | Nguồn hoặc đợt nạp để truy vết |

Ví dụ, cả P99 và null có thể được ánh xạ sang một surrogate key UNKNOWN để báo cáo, nhưng ProductKeyRaw và ProductKeyStatus vẫn phải giữ riêng.

### 11.2. Unknown member trong dimension

Nếu chủ nghiệp vụ chấp nhận nhóm giao dịch chưa xác định, có thể tạo một dòng dimension được quản trị:

| ProductKey | ProductName | Category |
|---|---|---|
| UNKNOWN | Chưa xác định | Unclassified |

Trong bước chuẩn hóa fact:

- ProductKey hợp lệ giữ nguyên.
- ProductKey null có thể ánh xạ ProductKeyResolved = UNKNOWN.
- ProductKey có giá trị nhưng chưa có trong dimension cũng có thể ánh xạ ProductKeyResolved = UNKNOWN theo chính sách.
- ProductKeyRaw và ProductKeyStatus vẫn được giữ để điều tra.

Không dùng chuỗi UNKNOWN nếu nó có thể trùng với mã sản phẩm thật. Có thể dùng surrogate key riêng như -1 nếu khóa là số và quy ước model cho phép. Dòng unknown phải có đúng một khóa duy nhất trong dimension.

### 11.3. Hiển thị nhãn dự phòng bằng COALESCE

Nếu chỉ cần nhãn để hiển thị, có thể dùng:

~~~dax
Product Name Display =
COALESCE (
    RELATED ( DimProduct[ProductName] ),
    "Unknown / unmapped"
)
~~~

Công thức này thay BLANK bằng một nhãn hiển thị. Nó không sửa relationship, không tạo dimension member và không xử lý khóa nguồn. Hãy giữ Product Key Status riêng để phân biệt nguyên nhân.

### 11.4. Chọn cách xử lý theo mục tiêu

| Tình huống | Cách xử lý |
|---|---|
| Báo cáo kiểm tra chất lượng | Giữ dòng lỗi trong query ngoại lệ, không xóa |
| Báo cáo quản trị vẫn cần tổng đủ doanh thu | Ánh xạ về unknown member theo chính sách, giữ khóa gốc |
| Sản phẩm mới chưa có trong dimension | Đưa vào hàng đợi cập nhật dimension hoặc quy trình late-arriving dimension |
| Mã sai do nguồn | Yêu cầu sửa nguồn hoặc mapping được phê duyệt |
| Dữ liệu lịch sử có nhiều phiên bản sản phẩm | Dùng khóa dimension phiên bản/SCD phù hợp với ngày hiệu lực |

Không loại dòng fact chỉ vì thiếu dimension nếu doanh thu là giao dịch hợp lệ. Nếu loại khỏi báo cáo, cần có quyết định nghiệp vụ, số tiền bị loại và trạng thái ngoại lệ được công khai.

## 12. Những giới hạn và lỗi thường gặp khi dùng RELATED

| Tình huống | Vì sao xảy ra | Cách xử lý |
|---|---|---|
| Không có relationship | `RELATED` không tự dò bảng theo tên khóa | Tạo relationship đúng hoặc dùng phương án tra cứu được thiết kế rõ |
| Đang ở measure mà không có row context | Không có dòng hiện tại để đi theo relationship | Dùng iterator, hoặc lấy scalar theo filter context bằng SELECTEDVALUE |
| Relationship sai chiều/grain | Không có một dòng dimension phù hợp | Xem lại phía one, phía many và khóa |
| Khóa dimension bị trùng | Không xác định được một dòng phía one | Làm sạch dimension hoặc dùng surrogate key/version key |
| Relationship many-to-many/limited | `RELATED` cần regular relationship phù hợp và không hỗ trợ tra cứu qua limited relationship | Thiết kế lại dimension/bridge hoặc xử lý khóa ở ETL |
| Khóa fact null | Không có giá trị để tìm | Phân loại Missing source key |
| Khóa fact có giá trị nhưng không khớp | Dimension chưa có khóa hoặc mã khác quy ước | Phân loại Unmatched dimension key |
| Thuộc tính dimension null | Khóa có thể vẫn khớp nhưng dữ liệu thuộc tính thiếu | Kiểm tra cột thuộc tính trong dimension |
| Đổi tên bảng/cột | Công thức còn tham chiếu tên cũ nếu dependency không được cập nhật | Dùng IntelliSense và kiểm tra dependent objects |

### 12.1. RELATED không phải hàm lọc theo slicer

`RELATED` lấy giá trị liên quan dựa trên dòng hiện tại và relationship. Hàm không dùng filter trên bảng liên quan để chọn một kết quả theo slicer; nó đi theo relationship từ row context hiện tại để lấy thuộc tính tương ứng. Vì vậy, `RELATED` không phải cách yêu cầu dimension chỉ trả về giá trị đang được slicer chọn.

Nếu cần hiển thị một lựa chọn duy nhất trong filter context, dùng `SELECTEDVALUE`:

~~~dax
Selected Product =
SELECTEDVALUE ( DimProduct[ProductName], "Multiple or none" )
~~~

Nếu cần measure tính doanh thu theo category đang chọn, hãy để relationship truyền filter từ DimProduct đến FactSales và dùng measure tổng doanh thu. Không dùng `RELATED` thay cho cơ chế filter context.

### 12.2. Không lạm dụng calculated column

Calculated column dùng `RELATED` có thể làm tăng dung lượng fact vì thuộc tính dimension bị lặp lại trên nhiều dòng. Trước khi tạo cột, tự hỏi:

- Có cần lưu thuộc tính trên từng dòng hay chỉ cần hiển thị dimension trong visual?
- Cột có cần dùng làm phân loại/logic khác không?
- Có thể dùng measure hoặc relationship trực tiếp không?
- Nếu dimension đổi thuộc tính, refresh có cập nhật calculated column đúng không?

Chỉ materialize thuộc tính khi có lý do mô hình hóa rõ ràng.

## 13. Bài tập thực hành độc lập

Một mô hình bán hàng có:

**DimProduct**

| ProductKey | ProductName | Category |
|---|---|---|
| P01 | Laptop | Computing |
| P02 | Mouse | Accessories |
| P03 | Monitor | Displays |

**FactSales**

| OrderLineID | ProductKey | Qty | Net_kVND |
|---|---|---:|---:|
| L001 | P01 | 2 | 2.000 |
| L002 | P02 | 3 | 150 |
| L003 | P99 | 1 | 500 |
| L004 | *(blank)* | 2 | 80 |
| L005 | P03 | 1 | 600 |

DimProduct có ProductKey duy nhất và relationship one-to-many đến FactSales. Yêu cầu của chủ báo cáo là vẫn giữ đủ doanh thu trong tổng nguồn, đồng thời tách riêng dòng thiếu khóa và dòng không tìm thấy sản phẩm.

### Yêu cầu

1. Viết calculated column lấy ProductName bằng `RELATED`.
2. Viết calculated column lấy Category bằng `RELATED`.
3. Tạo ProductKeyStatus với ba trạng thái Matched, Missing source key và Unmatched dimension key.
4. Viết measure đếm số dòng thiếu ProductKey.
5. Viết measure đếm số dòng có ProductKey nhưng không khớp dimension.
6. Viết DAX query dùng `EXCEPT` để liệt kê khóa không khớp.
7. Viết query Power Query dùng Left Anti Join để tìm khóa không khớp.
8. Viết công thức dùng `RELATEDTABLE` để đếm order line ở dimension.
9. Giải thích khi nào nên dùng `LOOKUPVALUE` thay vì `RELATED`.
10. Đề xuất cách đưa giao dịch về unknown member nhưng vẫn giữ ProductKeyRaw để truy vết.

### Gợi ý tự đối chiếu

- Có 5 order line.
- Ba dòng khớp dimension: P01, P02, P03; tổng Net = 2.750 nghìn VND.
- Một dòng có khóa không khớp: P99; tổng Net = 500 nghìn VND.
- Một dòng thiếu khóa nguồn: L004; tổng Net = 80 nghìn VND.
- Tổng nguồn = 3.330 nghìn VND.
- Danh sách khóa không khớp có một giá trị: P99.
- Nếu gộp hai loại ngoại lệ thành Unknown trong báo cáo, tổng Unknown = 580 nghìn VND, nhưng audit vẫn phải giữ hai trạng thái riêng.

## 14. Bộ kiểm thử nghiệm thu và checklist

### 14.1. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | DimProduct có ProductKey duy nhất | Relationship one-to-many hợp lệ |
| **AC-02** | ProductKey ở hai bảng khác kiểu | Phát hiện và chuẩn hóa kiểu trước khi tạo relationship |
| **AC-03** | Tạo calculated column RELATED ProductName | P01/P02/P03 trả đúng tên |
| **AC-04** | Tạo calculated column RELATED Category | Trả đúng nhóm sản phẩm |
| **AC-05** | FactSales có ProductKey P99 | Related ProductKey/Name là BLANK và status là Unmatched |
| **AC-06** | FactSales có ProductKey null | Status là Missing source key |
| **AC-07** | ProductKey khớp nhưng ProductName null | Phân loại lỗi thuộc tính dimension, không coi là orphan key |
| **AC-08** | DimProduct có ProductKey trùng | Duplicate key audit phát hiện |
| **AC-09** | Dùng RELATED trong calculated column | Công thức có row context và relationship hợp lệ |
| **AC-10** | Dùng RELATED trong SUMX | Tra cứu được cho từng dòng iterator |
| **AC-11** | Dùng RELATED trong measure không có iterator | Nhận diện thiếu row context |
| **AC-12** | Dùng RELATEDTABLE ở DimProduct | Trả bảng FactSales liên quan |
| **AC-13** | Dùng LOOKUPVALUE với khóa duy nhất | Trả đúng thuộc tính |
| **AC-14** | LOOKUPVALUE có nhiều kết quả khác nhau | Phát hiện ambiguity, không tự chọn dòng |
| **AC-15** | EXCEPT giữa FactKeys và DimensionKeys | Danh sách chỉ có P99 |
| **AC-16** | Power Query Left Anti Join | Trả khóa P99 |
| **AC-17** | Tách khóa null khỏi khóa orphan | Missing source key và Unmatched dimension key riêng biệt |
| **AC-18** | Chuẩn hóa khoảng trắng | Chỉ gộp khóa khi quy tắc nghiệp vụ cho phép |
| **AC-19** | Tổng doanh thu theo trạng thái khóa | Matched 2.750; missing 80; unmatched 500 |
| **AC-20** | Đối soát tổng nguồn | 3.330 nghìn VND |
| **AC-21** | Ánh xạ Unknown member | Tổng báo cáo vẫn giữ đủ 3.330 và audit giữ khóa gốc |
| **AC-22** | Dimension được cập nhật sản phẩm mới | Refresh cập nhật trạng thái khóa theo dữ liệu mới |
| **AC-23** | Relationship limited/many-to-many | Không dùng RELATED như thể có regular relationship |
| **AC-24** | Đổi tên ProductName hoặc ProductKey | Công thức phụ thuộc được kiểm tra và cập nhật |

Mỗi ca kiểm thử ghi model version, snapshot nguồn, filter context, kết quả kỳ vọng, kết quả thực tế và PASS/FAIL. Kiểm tra cả tổng toàn bộ lẫn từng trạng thái ngoại lệ để bảo đảm dòng lỗi không bị mất khỏi đối soát.

### 14.2. Checklist trước khi phát hành

| Hạng mục | Điều kiện đạt |
|---|---|
| **Relationship** | Đúng khóa, cardinality và regular relationship phù hợp |
| **Dimension key** | Duy nhất, không null ngoài chính sách |
| **Fact key** | Được phân loại matched, missing hoặc unmatched |
| **RELATED** | Dùng trong row context và đúng phía relationship |
| **Duplicate audit** | Khóa dimension trùng đã được điều tra |
| **Orphan audit** | Danh sách khóa không khớp có chủ sở hữu xử lý |
| **Unknown member** | Có quy tắc ánh xạ và giữ khóa nguồn |
| **Lineage** | Có OrderLineID, SourceSystem hoặc SourceFile để truy vết |
| **Reconciliation** | Số dòng và tổng Net không bị mất sau xử lý |
| **DAX** | Measure đếm ngoại lệ khớp query kiểm tra |
| **Refresh** | Dimension mới được cập nhật và tính toán lại |
| **Approval** | Chủ dữ liệu xác nhận cách xử lý khóa lỗi |

### 14.3. Ghi nhớ

`RELATED` lấy một giá trị từ bảng liên quan dựa trên row context và relationship đã được thiết lập. Cách dùng phổ biến là calculated column ở fact để lấy thuộc tính từ dimension phía one; hàm cũng có thể dùng trong iterator khi mỗi dòng được xác định. `RELATEDTABLE` trả bảng dòng liên quan theo hướng ngược lại; `LOOKUPVALUE` tìm theo cặp khóa nhưng cần kiểm soát tính duy nhất.

Khóa fact bị null và khóa có giá trị nhưng không tìm thấy dimension là hai lỗi khác nhau. Hãy kiểm tra khóa dimension bị trùng, lập danh sách orphan bằng `EXCEPT` hoặc Left Anti Join, đếm riêng từng loại dòng và đối soát KPI. Nếu nghiệp vụ cần unknown member, giữ khóa gốc và trạng thái lỗi để có thể truy vết.

**Chỉ coi phép tra cứu đạt khi relationship đúng, khóa dimension duy nhất, ngoại lệ được phân loại và tổng fact vẫn đối soát được.**

