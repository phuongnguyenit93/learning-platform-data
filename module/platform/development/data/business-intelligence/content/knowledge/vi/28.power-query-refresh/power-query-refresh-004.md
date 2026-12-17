# Đo tác động của lọc sớm và giảm số cột trước khi ghép bảng

Một truy vấn Power Query có thể đọc bảng giao dịch lớn, ghép với danh mục sản phẩm rồi mới lọc kỳ báo cáo và bỏ các cột không dùng. Cách làm này vẫn có thể cho ra kết quả đúng, nhưng tại thời điểm ghép, Power Query có thể phải xử lý nhiều dòng và nhiều trường hơn mức cần thiết. Khi lọc giao dịch theo kỳ và trạng thái, đồng thời chỉ giữ các cột phục vụ báo cáo trước khi Merge, lượng dữ liệu đi vào bước ghép có thể giảm đáng kể.

Tuy nhiên, viết bước lọc sớm hơn trong M chưa đủ để khẳng định refresh nhanh hơn. Với nguồn cơ sở dữ liệu quan hệ, Power Query có thể đẩy phép lọc và chọn cột xuống nguồn thông qua **query folding**. Với CSV, Excel hoặc một số connector không hỗ trợ folding, Power Query thường vẫn phải đọc dữ liệu từ tệp trước khi áp dụng các bước. Muốn đánh giá đúng, cần xem kế hoạch thực thi, đo thời gian refresh trong điều kiện tương đương và xác nhận kết quả nghiệp vụ không đổi.

Trong module **BUSINESS_INTELLIGENCE**, hiệu năng truy vấn phải đi cùng độ đúng của chỉ số, grain, khóa và khả năng truy vết. Bài thuộc chương **Làm mới truy vấn Power Query**, hướng dẫn đo tác động của lọc sớm và giảm số cột trước khi ghép bảng, phân biệt chi phí dữ liệu với thời gian thực thi, và xây dựng quy trình kiểm thử trước khi áp dụng vào báo cáo.

Bộ giao dịch và danh mục dưới đây là dữ liệu **giả định dành cho thực hành**, đơn vị tiền là VND.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao lọc dòng và chọn cột trước Merge có thể giảm dữ liệu trung gian.
2. Phân biệt thứ tự bước trong M với thứ tự thực thi thực tế khi query folding xảy ra.
3. Viết hai pipeline baseline và optimized có cùng kết quả nghiệp vụ.
4. Dùng Table.SelectRows và Table.SelectColumns trước Table.NestedJoin.
5. Kiểm tra query folding bằng các chỉ báo phù hợp với connector.
6. Đo thời gian và số lần đánh giá truy vấn bằng Query Diagnostics hoặc công cụ giám sát nguồn.
7. Tách biệt refresh preview, refresh toàn bộ query và thời gian nạp vào mô hình.
8. Kiểm tra cardinality của bảng tra cứu để tránh nhân bản dòng sau Merge.
9. Đối soát số dòng, khóa, tổng số lượng và tổng tiền trước/sau tối ưu.
10. Biết khi nào lọc sớm chỉ giảm chi phí xử lý phía Power Query và khi nào nó thực sự giảm dữ liệu truyền từ nguồn.

## 1. Vì sao cần lọc và giảm cột trước khi Merge?

### 1.1. Merge có thể xử lý nhiều dữ liệu hơn mức cần thiết

Giả sử bảng SalesRaw có giao dịch của nhiều tháng, nhiều trạng thái và nhiều trường nội bộ. Báo cáo chỉ cần doanh thu PAID trong tháng 11 và tháng 12, cùng tên sản phẩm và nhóm hàng.

Nếu Merge toàn bộ SalesRaw với Products trước, sau đó mới lọc kỳ và trạng thái, bước Merge có thể nhận:

- Các giao dịch ngoài kỳ báo cáo.
- Giao dịch CANCELLED hoặc RETURNED.
- Các trường không được dùng trong kết quả như CustomerID, InternalNote.
- Toàn bộ cột của bảng danh mục, dù báo cáo chỉ cần ProductName và Category.

Cách tối ưu thường là:

1. Lọc SalesRaw theo ngày và trạng thái cần phân tích.
2. Chỉ giữ TxnID, OrderDate, ProductID, Channel, Quantity và NetAmountVND.
3. Chỉ giữ ProductID, ProductName và Category trong bảng Products.
4. Merge hai bảng đã thu gọn.
5. Expand đúng hai thuộc tính sản phẩm cần dùng.

### 1.2. Minh họa luồng dữ liệu

~~~mermaid
flowchart TD
    A["SalesRaw: 10 dòng, 9 cột"] --> B["Lọc kỳ + Status = PAID"]
    B --> C["6 dòng"]
    C --> D["Giữ 6 cột cần dùng"]
    E["ProductsRaw: 4 dòng, 6 cột"] --> F["Giữ 3 cột cần dùng"]
    D --> G["Merge theo ProductID"]
    F --> G
    G --> H["Expand ProductName, Category"]
    H --> I["Kiểm số dòng, khóa và tổng"]
~~~

Đường xử lý trên mô tả logic mong muốn. Nếu nguồn hỗ trợ query folding, một phần hoặc toàn bộ lọc và chọn cột có thể được thực thi ngay tại nguồn thay vì truyền dữ liệu thừa về Power Query.

### 1.3. Tách ba loại lợi ích

| Loại lợi ích | Điều có thể giảm | Cách xác minh |
|---|---|---|
| **Giảm dữ liệu đầu vào Merge** | Số dòng và số cột của bảng fact/dimension đi vào Join | Đếm dòng, đếm cột ở bước ngay trước Merge |
| **Giảm dữ liệu truyền từ nguồn** | Số dòng/cột được nguồn trả về nếu folding được hỗ trợ | View Native Query, Query Plan, log hoặc công cụ giám sát nguồn |
| **Giảm thời gian refresh** | Thời gian đọc, biến đổi, ghép và nạp | Đo refresh toàn query nhiều lần trong điều kiện tương đương |

Ba lợi ích có liên quan nhưng không đồng nhất. Số ô trung gian giảm không bảo đảm thời gian refresh giảm theo cùng tỷ lệ; thời gian còn phụ thuộc connector, mạng, nguồn, cache, độ phức tạp phép Join và nơi nạp kết quả.

## 2. Bộ dữ liệu thực hành

### 2.1. Bảng SalesRaw

Bảng SalesRaw có 10 giao dịch và 9 cột:

| TxnID | OrderDate | ProductID | CustomerID | Channel | Status | Quantity | NetAmountVND | InternalNote |
|---|---|---|---|---|---|---:|---:|---|
| **S001** | 02/11/2026 | P01 | C01 | WEB | PAID | 2 | **200.000** | Ưu tiên |
| **S002** | 03/11/2026 | P02 | C02 | APP | PAID | 1 | **300.000** | Bình thường |
| **S003** | 05/11/2026 | P01 | C01 | WEB | PAID | 3 | **300.000** | Bình thường |
| **S004** | 07/11/2026 | P03 | C03 | APP | CANCELLED | 1 | **150.000** | Đã hủy |
| **S005** | 01/12/2026 | P02 | C04 | WEB | PAID | 2 | **600.000** | Bình thường |
| **S006** | 03/12/2026 | P03 | C02 | APP | PAID | 1 | **250.000** | Bình thường |
| **S007** | 05/12/2026 | P99 | C05 | WEB | PAID | 1 | **150.000** | Chờ bổ sung mã |
| **S008** | 02/01/2027 | P04 | C06 | APP | PAID | 1 | **500.000** | Kỳ sau |
| **S009** | 10/11/2026 | P04 | C07 | WEB | RETURNED | 1 | **500.000** | Đã trả |
| **S010** | 28/10/2026 | P01 | C08 | APP | PAID | 1 | **100.000** | Kỳ trước |

Grain của SalesRaw là **một dòng cho một TxnID**. TxnID phải không rỗng và duy nhất. NetAmountVND là doanh thu thuần VND đã được xác định ở nguồn; bài không tính lại chiết khấu.

### 2.2. Bảng ProductsRaw

Bảng ProductsRaw có 4 sản phẩm và 6 cột:

| ProductID | ProductName | Category | StandardCostVND | SupplierContact | InternalFlag |
|---|---|---|---:|---|---|
| **P01** | Chuột không dây | Accessories | 90.000 | vendor-a@example.com | A |
| **P02** | Màn hình 24 inch | Display | 210.000 | vendor-b@example.com | A |
| **P03** | Giá đỡ laptop | Accessories | 120.000 | vendor-c@example.com | B |
| **P04** | Bàn phím | Accessories | 160.000 | vendor-d@example.com | A |

ProductID là khóa duy nhất của ProductsRaw. Báo cáo chỉ cần ProductName và Category; StandardCostVND, SupplierContact và InternalFlag không cần đi vào kết quả.

### 2.3. Điều kiện lọc của báo cáo

Báo cáo cần:

- Từ ngày **01/11/2026**, bao gồm ngày này.
- Trước ngày **01/01/2027**, không bao gồm ngày này.
- Status = **PAID**.
- Giữ cả giao dịch có ProductID chưa có trong danh mục để không làm mất doanh thu.
- Chỉ cần TxnID, OrderDate, ProductID, Channel, Quantity, NetAmountVND, ProductName và Category.

Dùng khoảng ngày nửa mở [2026-11-01, 2027-01-01). Cách viết này tránh lỗi ranh giới khi cột ngày được mở rộng thành DateTime ở nguồn.

### 2.4. Kết quả chuẩn sau lọc

Các giao dịch được giữ lại là S001, S002, S003, S005, S006 và S007.

| TxnID | ProductID | Quantity | NetAmountVND |
|---|---|---:|---:|
| S001 | P01 | 2 | **200.000** |
| S002 | P02 | 1 | **300.000** |
| S003 | P01 | 3 | **300.000** |
| S005 | P02 | 2 | **600.000** |
| S006 | P03 | 1 | **250.000** |
| S007 | P99 | 1 | **150.000** |
| **Tổng** | | **10** | **1.800.000 VND** |

Theo tháng:

| Kỳ | Số dòng | Quantity | NetAmountVND |
|---|---:|---:|---:|
| **11/2026** | **3** | **6** | **800.000 VND** |
| **12/2026** | **3** | **4** | **1.000.000 VND** |
| **Tổng** | **6** | **10** | **1.800.000 VND** |

S007 có ProductID P99 chưa có trong ProductsRaw. Dùng Left Outer Join để giữ giao dịch này và thể hiện ProductName/Category là null.

## 3. Xác định đúng phép lọc và cột cần giữ

### 3.1. Lọc dòng theo điều kiện nghiệp vụ

Trong Power Query, dùng Table.SelectRows:

~~~powerquery
FilteredSales = Table.SelectRows(
    SalesTyped,
    each
        [OrderDate] >= #date(2026, 11, 1)
        and [OrderDate] < #date(2027, 1, 1)
        and [Status] = "PAID"
)
~~~

Ba điều kiện được áp dụng đồng thời:

- OrderDate từ ngày bắt đầu trở đi.
- OrderDate nhỏ hơn ngày kết thúc.
- Status đúng bằng PAID.

Không lọc bằng chuỗi ngày nếu cột đã là Date. Đảm bảo kiểu OrderDate được xác định đúng trước bước lọc.

### 3.2. Chọn cột cần thiết

Sau khi lọc, dùng Table.SelectColumns:

~~~powerquery
NarrowSales = Table.SelectColumns(
    FilteredSales,
    {
        "TxnID",
        "OrderDate",
        "ProductID",
        "Channel",
        "Quantity",
        "NetAmountVND"
    }
)
~~~

Các cột CustomerID, Status và InternalNote không cần cho kết quả đã định nghĩa. Status đã được dùng ở điều kiện lọc nên có thể bỏ sau khi lọc nếu downstream không cần kiểm toán trạng thái.

Nếu cần truy vết điều kiện lọc ở các bước sau, có thể giữ Status. Việc chọn cột phụ thuộc hợp đồng output, không phải mục tiêu giảm cột bằng mọi giá.

### 3.3. Thu gọn bảng Products

Chỉ giữ ProductID và hai thuộc tính cần bổ sung:

~~~powerquery
NarrowProducts = Table.SelectColumns(
    ProductsTyped,
    {
        "ProductID",
        "ProductName",
        "Category"
    }
)
~~~

Không đưa SupplierContact hoặc InternalFlag vào query nếu người dùng báo cáo không cần chúng. Việc loại trường không cần thiết cũng giảm khả năng đưa thông tin nội bộ vào mô hình hoặc file xuất.

### 3.4. Xác nhận grain trước Merge

Trước khi ghép:

- Sales: một dòng cho một TxnID.
- Products: một dòng cho một ProductID.
- Quan hệ kỳ vọng: nhiều giao dịch có thể thuộc một sản phẩm.
- ProductID phải duy nhất trong Products.

Nếu Products có ProductID trùng, một giao dịch có thể khớp nhiều dòng và bị nhân lên sau Expand. Lọc sớm không sửa được lỗi cardinality; phải kiểm khóa phía tra cứu riêng.

## 4. Pipeline baseline: Merge trước rồi mới lọc

### 4.1. Logic baseline

Để có đường cơ sở so sánh, tạo query xử lý theo thứ tự:

1. Đọc toàn bộ SalesRaw và ProductsRaw.
2. Chuẩn hóa kiểu dữ liệu.
3. Merge tất cả giao dịch với danh mục.
4. Expand các thuộc tính sản phẩm.
5. Lọc kỳ và Status.
6. Chọn các cột cuối cùng.

Đây là baseline minh họa cho tình huống ghép bảng trước khi giảm dữ liệu. Không phải cách tổ chức được khuyến nghị cho truy vấn có thể lọc sớm.

### 4.2. M code baseline

Giả định SalesRaw và ProductsRaw là hai query staging đã kết nối tới nguồn:

~~~powerquery
let
    SalesTyped = Table.TransformColumnTypes(
        SalesRaw,
        {
            {"TxnID", type text},
            {"OrderDate", type date},
            {"ProductID", type text},
            {"CustomerID", type text},
            {"Channel", type text},
            {"Status", type text},
            {"Quantity", Int64.Type},
            {"NetAmountVND", Int64.Type},
            {"InternalNote", type text}
        },
        "vi-VN"
    ),
    ProductsTyped = Table.TransformColumnTypes(
        ProductsRaw,
        {
            {"ProductID", type text},
            {"ProductName", type text},
            {"Category", type text},
            {"StandardCostVND", Int64.Type},
            {"SupplierContact", type text},
            {"InternalFlag", type text}
        },
        "vi-VN"
    ),
    MergedAll = Table.NestedJoin(
        SalesTyped,
        {"ProductID"},
        ProductsTyped,
        {"ProductID"},
        "Product",
        JoinKind.LeftOuter
    ),
    ExpandedAll = Table.ExpandTableColumn(
        MergedAll,
        "Product",
        {
            "ProductName",
            "Category",
            "StandardCostVND",
            "SupplierContact",
            "InternalFlag"
        },
        {
            "ProductName",
            "Category",
            "StandardCostVND",
            "SupplierContact",
            "InternalFlag"
        }
    ),
    FilteredLate = Table.SelectRows(
        ExpandedAll,
        each
            [OrderDate] >= #date(2026, 11, 1)
            and [OrderDate] < #date(2027, 1, 1)
            and [Status] = "PAID"
    ),
    SelectedLate = Table.SelectColumns(
        FilteredLate,
        {
            "TxnID",
            "OrderDate",
            "ProductID",
            "Channel",
            "Quantity",
            "NetAmountVND",
            "ProductName",
            "Category"
        }
    )
in
    SelectedLate
~~~

### 4.3. Điều baseline cho phép quan sát

Ở mức logic của M:

- Sales đi vào Merge có 10 dòng và 9 cột.
- Products đi vào Merge có 4 dòng và 6 cột.
- Merge xử lý toàn bộ 10 giao dịch trước khi bộ lọc được áp dụng ở các bước sau.
- Sau lọc, còn 6 giao dịch.
- Sau SelectColumns, kết quả còn 8 cột.

Nếu query folding hoạt động, Power Query có thể đẩy một số bước lọc hoặc chọn cột xuống nguồn và thực thi sớm hơn thứ tự biểu diễn trong M. Vì vậy baseline này là đường cơ sở logic; phải dùng diagnostics để biết kế hoạch thực thi thực tế.

## 5. Pipeline optimized: lọc và giảm cột trước Merge

### 5.1. Logic tối ưu

Thứ tự mới:

1. Đọc và chuẩn hóa SalesRaw.
2. Lọc ngày và trạng thái PAID.
3. Chọn sáu cột cần thiết.
4. Đọc và chuẩn hóa ProductsRaw.
5. Chọn ba cột cần thiết.
6. Merge hai bảng đã thu gọn.
7. Expand ProductName và Category.

Đầu vào Merge giờ chỉ còn sáu giao dịch và sáu cột phía Sales; phía Products chỉ còn bốn dòng và ba cột.

### 5.2. M code optimized

~~~powerquery
let
    SalesTyped = Table.TransformColumnTypes(
        SalesRaw,
        {
            {"TxnID", type text},
            {"OrderDate", type date},
            {"ProductID", type text},
            {"CustomerID", type text},
            {"Channel", type text},
            {"Status", type text},
            {"Quantity", Int64.Type},
            {"NetAmountVND", Int64.Type},
            {"InternalNote", type text}
        },
        "vi-VN"
    ),
    FilteredSales = Table.SelectRows(
        SalesTyped,
        each
            [OrderDate] >= #date(2026, 11, 1)
            and [OrderDate] < #date(2027, 1, 1)
            and [Status] = "PAID"
    ),
    NarrowSales = Table.SelectColumns(
        FilteredSales,
        {
            "TxnID",
            "OrderDate",
            "ProductID",
            "Channel",
            "Quantity",
            "NetAmountVND"
        }
    ),
    ProductsTyped = Table.TransformColumnTypes(
        ProductsRaw,
        {
            {"ProductID", type text},
            {"ProductName", type text},
            {"Category", type text},
            {"StandardCostVND", Int64.Type},
            {"SupplierContact", type text},
            {"InternalFlag", type text}
        },
        "vi-VN"
    ),
    NarrowProducts = Table.SelectColumns(
        ProductsTyped,
        {
            "ProductID",
            "ProductName",
            "Category"
        }
    ),
    Merged = Table.NestedJoin(
        NarrowSales,
        {"ProductID"},
        NarrowProducts,
        {"ProductID"},
        "Product",
        JoinKind.LeftOuter
    ),
    Expanded = Table.ExpandTableColumn(
        Merged,
        "Product",
        {"ProductName", "Category"},
        {"ProductName", "Category"}
    )
in
    Expanded
~~~

### 5.3. Kết quả nghiệp vụ phải giống baseline

Hai pipeline phải tạo cùng tập TxnID, cùng số dòng, cùng Quantity, cùng NetAmountVND và cùng ProductName/Category.

Kết quả sau Merge:

| TxnID | ProductID | ProductName | Category | Quantity | NetAmountVND |
|---|---|---|---|---:|---:|
| S001 | P01 | Chuột không dây | Accessories | 2 | **200.000** |
| S002 | P02 | Màn hình 24 inch | Display | 1 | **300.000** |
| S003 | P01 | Chuột không dây | Accessories | 3 | **300.000** |
| S005 | P02 | Màn hình 24 inch | Display | 2 | **600.000** |
| S006 | P03 | Giá đỡ laptop | Accessories | 1 | **250.000** |
| S007 | P99 | null | null | 1 | **150.000** |

Left Outer giữ giao dịch P99 chưa có trong danh mục. Không dùng Inner Join chỉ để giảm số dòng vì điều đó làm mất 150.000 VND doanh thu trong ví dụ.

## 6. Đo mức giảm dữ liệu trước khi ghép

### 6.1. So sánh số dòng và số cột

| Đầu vào Merge | Baseline | Optimized | Thay đổi |
|---|---:|---:|---:|
| Sales rows | **10** | **6** | Giảm 40% |
| Sales columns | **9** | **6** | Giảm 33,3% |
| Products rows | **4** | **4** | Không đổi |
| Products columns | **6** | **3** | Giảm 50% |

Số dòng Sales giảm từ 10 xuống 6 vì chỉ giữ PAID trong kỳ báo cáo. Số cột Sales giảm từ 9 xuống 6 vì ba cột không cần thiết được loại bỏ. Products giữ nguyên số dòng nhưng giảm một nửa số cột.

### 6.2. Ước lượng khối lượng ô đầu vào

Có thể dùng số ô dạng bảng làm **chỉ báo khối lượng đơn giản**, không phải số byte thực tế:

| Bảng | Baseline | Optimized |
|---|---:|---:|
| Sales | 10 × 9 = **90 ô** | 6 × 6 = **36 ô** |
| Products | 4 × 6 = **24 ô** | 4 × 3 = **12 ô** |
| **Tổng** | **114 ô** | **48 ô** |

Số ô đầu vào giảm:

\[
\frac{114-48}{114}\times100\% \approx 57,9\%
\]

Đây là tỷ lệ giảm số giá trị ở hai bảng đầu vào theo bộ dữ liệu mẫu. Nó không đồng nghĩa số byte truyền qua mạng hoặc thời gian refresh cũng giảm 57,9%.

### 6.3. Tại sao giảm cột cũng quan trọng?

Một cột không cần thiết vẫn chiếm chỗ trong các bước biến đổi, đặc biệt khi bảng có hàng triệu dòng hoặc chứa trường văn bản dài. Loại bỏ trường không dùng có thể giảm:

- Dữ liệu phải giữ trong bộ nhớ ở các bước phía sau.
- Chi phí tạo bản sao hoặc trung gian khi Merge.
- Kích thước bảng sau Expand.
- Khả năng vô tình đưa thông tin nội bộ vào model hoặc báo cáo.
- Công sức kiểm tra và bảo trì schema.

Mức lợi ích thực tế tùy kiểu dữ liệu. Một cột văn bản dài có thể tốn nhiều dung lượng hơn một cột số nguyên; đếm cột đơn thuần không phản ánh chính xác kích thước.

### 6.4. Không tối ưu bằng cách bỏ cột có ý nghĩa

Trước khi xóa một cột, kiểm tra nó có được dùng bởi:

- Bộ lọc.
- Khóa Merge.
- Cột tính toán.
- Group By hoặc Pivot.
- Relationship và measure downstream.
- Kiểm toán, lineage hoặc truy vết.

Trong ví dụ, Status cần cho điều kiện lọc nên chỉ bỏ sau khi lọc. ProductID cần cho Merge nên phải giữ đến sau khi ghép. TxnID cần để kiểm duy nhất và truy vết nên giữ trong kết quả.

## 7. Query folding quyết định lọc có được đẩy xuống nguồn hay không

### 7.1. Query folding là gì?

Query folding là cơ chế Power Query chuyển một phần các bước biến đổi thành truy vấn mà nguồn dữ liệu có thể thực thi. Với SQL Server, một bộ lọc và phép chọn cột có thể được chuyển thành SQL dạng:

~~~sql
SELECT
    TxnID,
    OrderDate,
    ProductID,
    Channel,
    Quantity,
    NetAmountVND
FROM dbo.Sales
WHERE OrderDate >= '2026-11-01'
  AND OrderDate < '2027-01-01'
  AND Status = 'PAID';
~~~

Khi nguồn thực thi WHERE và SELECT, Power Query có thể chỉ nhận các dòng và cột cần thiết thay vì tải toàn bộ bảng rồi lọc trong mashup engine.

### 7.2. Khi nào folding có thể xảy ra?

Khả năng folding phụ thuộc:

- Connector có hỗ trợ folding hay không.
- Phép biến đổi có thể dịch sang ngôn ngữ của nguồn hay không.
- Các query có cùng nguồn và cùng hệ thống hay không.
- Các bước trước đó có làm mất khả năng folding không.
- Chính sách privacy/firewall và cấu hình kết nối.
- Kiểu dữ liệu và biểu thức được dùng trong filter/join.

Các thao tác thường có khả năng fold với connector quan hệ phù hợp:

- Filter rows.
- Select columns.
- Rename columns.
- Một số phép biến đổi kiểu dữ liệu.
- Join giữa các bảng cùng nguồn nếu connector hỗ trợ.

Không có bảo đảm mọi phép biến đổi đều fold.

### 7.3. Nguồn file và nguồn cơ sở dữ liệu khác nhau

| Nguồn | Hành vi thường gặp |
|---|---|
| **SQL Server / nguồn quan hệ** | Filter và projection có thể fold về SQL |
| **CSV / Text** | Thường phải đọc và phân tích file trong Power Query; filter vẫn giảm dữ liệu ở các bước sau |
| **Excel Workbook** | Thường không có query folding như nguồn SQL |
| **Folder.Files** | Lọc metadata file có thể giảm số file được xử lý; lọc dòng trong file vẫn cần đọc file |
| **Web/API** | Phụ thuộc connector, API và tham số truy vấn được hỗ trợ |

Với CSV hoặc Excel, lọc sớm vẫn hữu ích vì giảm dữ liệu đưa vào Merge, Group By hoặc bước tính toán tiếp theo. Nhưng nó không nhất thiết giảm dung lượng file phải đọc từ đĩa.

### 7.4. Hai bảng cùng nguồn và khác nguồn

Nếu Sales và Products nằm trong cùng cơ sở dữ liệu SQL, Power Query có thể dịch cả phép lọc và Join thành SQL, tùy connector và biểu thức.

Nếu Sales nằm trong SQL Server còn Products nằm trong Excel, Power Query có thể phải lấy dữ liệu từ hai nguồn rồi ghép trong mashup engine. Khi đó, giảm cột ở cả hai phía vẫn giúp giảm dữ liệu trung gian, nhưng không thể mặc định Join đã được đẩy xuống SQL.

Kiểm privacy levels và Data Privacy Firewall khi ghép nhiều nguồn. Không hạ mức privacy chỉ để ép folding nếu chưa được tổ chức phê duyệt.

## 8. Kiểm tra query folding và kế hoạch thực thi

### 8.1. View Native Query

Với connector hỗ trợ, có thể nhấp phải vào bước trong Applied Steps và chọn **View Native Query**.

- Nếu khả dụng, xem truy vấn được gửi xuống nguồn.
- So sánh truy vấn ở bước sau filter/select với truy vấn trước đó.
- Kiểm tra WHERE có điều kiện ngày và Status.
- Kiểm tra SELECT chỉ lấy cột cần thiết.
- Nếu Join có fold, xem hai bảng được ghép ở phía nguồn hay không.

Nếu View Native Query bị vô hiệu hóa, điều đó không tự chứng minh toàn bộ query không fold. Một số connector hoặc bước có thể không cung cấp tính năng xem câu lệnh gốc.

### 8.2. Folding indicators

Một số phiên bản Power Query Editor hiển thị query folding indicators cho các bước. Dùng chỉ báo để nhận biết bước nào được fold, bước nào không được fold và bước nào không xác định được.

Tên, biểu tượng và khả năng hiển thị khác nhau giữa Excel, Power BI Desktop và phiên bản Power Query. Không so sánh màu hoặc trạng thái chỉ báo giữa các phiên bản mà chưa kiểm tra ý nghĩa.

### 8.3. Query Plan

Nếu phiên bản công cụ và connector hỗ trợ **View Query Plan**, xem các bước nguồn, phép biến đổi và nơi thực thi. Chú ý:

- Filter có nằm trong phần nguồn hay không.
- Projection có giảm trường trước Join không.
- Join được thực hiện ở nguồn hay trong engine.
- Có bước nào buộc dữ liệu materialize trước khi tiếp tục không.

Query Plan và View Native Query bổ sung cho nhau; không phải mọi connector đều hiển thị đầy đủ.

### 8.4. Query Diagnostics

Trong Power Query Editor, dùng **Tools → Start Diagnostics**, refresh query cần đo, rồi chọn **Stop Diagnostics**. Tên menu và cách hiển thị có thể khác theo phiên bản.

Diagnostics tạo các bảng thông tin về hoạt động đánh giá query, thời gian và các thao tác liên quan. Có thể dùng để so sánh:

- Thời gian thực thi các bước.
- Số lần đánh giá hoặc truy cập nguồn.
- Các truy vấn được gửi tới nguồn nếu connector cung cấp thông tin.
- Những bước tiêu tốn thời gian.
- Các lần đánh giá lặp lại do preview hoặc dependency.

Không lấy một dòng duration đơn lẻ làm toàn bộ thời gian refresh. Cần hiểu các trường inclusive/exclusive duration và phạm vi chẩn đoán trước khi cộng số liệu.

## 9. Thiết kế một phép đo công bằng

### 9.1. Tạo hai query độc lập

Tạo:

- **SalesJoin_Baseline:** Merge trước, lọc và chọn cột sau.
- **SalesJoin_Optimized:** lọc và chọn cột trước, sau đó Merge.

Hai query cần cùng:

- Nguồn dữ liệu và snapshot.
- Kiểu dữ liệu đầu vào.
- Điều kiện lọc.
- Join type và khóa Join.
- Danh sách cột output.
- Các bước downstream.
- Destination/load settings nếu đo full refresh.

Không để baseline đọc nguồn khác hoặc có thêm bước tính toán ngoài ý muốn.

### 9.2. Chạy nhiều lần

Một lần refresh có thể bị ảnh hưởng bởi cache, mạng, tải nguồn hoặc preview. Quy trình gợi ý:

1. Chạy thử một lần để xác nhận query không lỗi.
2. Chạy mỗi pipeline nhiều lần trong cùng điều kiện.
3. Ghi riêng lần chạy đầu và các lần chạy tiếp theo.
4. So sánh median hoặc trung vị thay vì chỉ chọn lần nhanh nhất.
5. Không chạy đồng thời hai pipeline nếu điều đó làm tải nguồn khác nhau.
6. Giữ cùng trạng thái cache nếu có thể; nếu không, ghi rõ cold/warm run.

Không xóa cache hoặc thay đổi cấu hình hệ thống giữa hai nhóm chạy mà không ghi nhận, vì điều đó làm phép so sánh mất công bằng.

### 9.3. Đo đúng phạm vi

Phân biệt:

- **Preview refresh:** chỉ tải preview và có thể giới hạn số dòng.
- **Query refresh:** thực thi query theo cấu hình hiện tại.
- **Model load:** nạp dữ liệu vào Data Model hoặc Power BI model.
- **Full dataset refresh:** làm mới toàn bộ các query và quan hệ phụ thuộc.
- **Service refresh:** refresh trên Power BI Service hoặc nền tảng triển khai, chịu ảnh hưởng gateway, capacity và lịch.

Nếu mục tiêu là đo tác động trước Merge, đo ít nhất thời gian query và hoạt động nguồn. Nếu mục tiêu là trải nghiệm người dùng, đo cả thời gian full refresh và load destination.

### 9.4. Bảng ghi kết quả benchmark

Không điền thời gian giả định. Ghi kết quả thực tế vào bảng:

| Lần chạy | Pipeline | Refresh (giây) | Rows vào Merge | Cột Sales | Cột Products | Output rows | Output amount |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | Baseline | Ghi thực tế | 10 | 9 | 6 | 6 | 1.800.000 |
| 1 | Optimized | Ghi thực tế | 6 | 6 | 3 | 6 | 1.800.000 |
| 2 | Baseline | Ghi thực tế | 10 | 9 | 6 | 6 | 1.800.000 |
| 2 | Optimized | Ghi thực tế | 6 | 6 | 3 | 6 | 1.800.000 |
| 3 | Baseline | Ghi thực tế | 10 | 9 | 6 | 6 | 1.800.000 |
| 3 | Optimized | Ghi thực tế | 6 | 6 | 3 | 6 | 1.800.000 |

Kết quả số dòng và tổng tiền là điều kiện đúng dữ liệu. Thời gian phải lấy từ phép đo thực tế trên môi trường cụ thể.

### 9.5. Tính tỷ lệ cải thiện thời gian

Khi đã có median refresh:

\[
Improvement(\%) =
\frac{Median_{baseline}-Median_{optimized}}
{Median_{baseline}}\times100\%
\]

Ví dụ minh họa cách tính: nếu median baseline là 50 giây và median optimized là 35 giây, mức giảm thời gian là 30%. Đây chỉ là ví dụ số học, không phải kết quả benchmark của bộ dữ liệu hoặc môi trường của người học.

Nếu optimized chậm hơn, kiểm folding, join plan, cache, nguồn và số lần đọc dữ liệu. Không kết luận lọc sớm luôn nhanh hơn trong mọi connector.

## 10. Kiểm tra tính đúng sau khi tối ưu

### 10.1. So sánh tập khóa

Hai pipeline phải có cùng tập TxnID. Kiểm:

- Số dòng.
- Số TxnID duy nhất.
- TxnID rỗng.
- Danh sách khóa chỉ xuất hiện ở baseline.
- Danh sách khóa chỉ xuất hiện ở optimized.

Có thể dùng anti join hai chiều trên TxnID để tìm khác biệt. Nếu chỉ so số dòng, hai tập có thể cùng số lượng nhưng chứa giao dịch khác nhau.

### 10.2. So sánh tổng và phân nhóm

Kết quả chuẩn:

| Chỉ tiêu | Baseline | Optimized |
|---|---:|---:|
| Rows | **6** | **6** |
| Unique TxnID | **6** | **6** |
| Quantity | **10** | **10** |
| NetAmountVND | **1.800.000** | **1.800.000** |
| P99 unmatched | **1** | **1** |

Theo tháng:

- 11/2026: 3 dòng, 6 units, 800.000 VND.
- 12/2026: 3 dòng, 4 units, 1.000.000 VND.

Theo Channel:

- WEB: S001, S003, S005, S007 = 4 dòng, 8 units, 1.250.000 VND.
- APP: S002, S006 = 2 dòng, 2 units, 550.000 VND.

Các tổng nhóm phải cộng lại đúng 6 dòng, 10 units và 1.800.000 VND.

### 10.3. Kiểm cardinality của Products

Trước Merge, kiểm ProductID trong ProductsRaw có duy nhất không. Có thể dùng Group By và lọc số dòng lớn hơn 1:

~~~powerquery
let
    Grouped = Table.Group(
        ProductsRaw,
        {"ProductID"},
        {{"KeyRows", each Table.RowCount(_), Int64.Type}}
    ),
    Duplicates = Table.SelectRows(
        Grouped,
        each [KeyRows] > 1
    )
in
    Duplicates
~~~

Với bộ mẫu, kết quả phải rỗng. Nếu ProductID trùng, Merge có thể nhân giao dịch khi Expand. Lọc sớm không sửa được lỗi khóa trùng.

### 10.4. Giữ unmatched rows

Dùng Left Outer Join để giữ S007 có ProductID P99. Kiểm số dòng không khớp:

~~~powerquery
UnmatchedSales = Table.NestedJoin(
    FilteredSales,
    {"ProductID"},
    ProductsRaw,
    {"ProductID"},
    "ProductMatch",
    JoinKind.LeftAnti
)
~~~

Kết quả mong đợi là một dòng S007 với 150.000 VND. Không chuyển sang Inner Join chỉ để giảm thời gian nếu yêu cầu báo cáo phải giữ toàn bộ giao dịch PAID.

### 10.5. Kiểm các trường sau Expand

Sau Expand, xác nhận:

- ProductName và Category đúng với ProductID.
- S007 có ProductName/Category null.
- Không xuất hiện nhiều dòng cho một TxnID.
- NetAmountVND không thay đổi do Join.
- Các cột bị loại ở bước projection không cần cho downstream.

## 11. Những yếu tố có thể làm phép đo sai lệch

### 11.1. Power Query có thể tối ưu lại các bước

M code là biểu diễn logic. Query optimizer có thể gộp, sắp xếp hoặc đẩy các bước xuống nguồn khi folding được hỗ trợ. Do đó, việc nhìn thấy Filtered ở trước Merge trong code không cho biết chắc chắn nó chạy ở đâu.

Ngược lại, đặt Filter sau Merge trong M cũng không luôn có nghĩa toàn bộ dữ liệu chắc chắn được ghép ở local engine; optimizer có thể đẩy một số phép biến đổi xuống nguồn. Hãy kiểm kế hoạch thực thi và đo thay vì suy luận chỉ từ vị trí dòng code.

### 11.2. Table.Buffer không phải nút tăng tốc mặc định

Table.Buffer có thể buộc Power Query đọc và lưu một bảng vào bộ nhớ tại thời điểm đó. Điều này có thể hữu ích khi một bảng nhỏ được dùng lại nhiều lần và việc đọc lại nguồn tốn kém.

Nhưng Buffer cũng có thể:

- Tăng sử dụng bộ nhớ.
- Buộc materialize toàn bộ bảng.
- Ngăn folding qua bước đó.
- Làm chậm refresh nếu bảng lớn hoặc chỉ dùng một lần.

Không thêm Table.Buffer chỉ vì Merge chậm. Đo trước, kiểm folding và chỉ dùng khi có bằng chứng nó cải thiện workload cụ thể.

### 11.3. Join với bảng nhỏ và bảng lớn

Nếu Products là dimension nhỏ, việc giữ ba cột cần thiết có thể giảm dữ liệu trung gian. Nếu dimension rất lớn, cần xem xét cách Join, nguồn dữ liệu, index phía database và cardinality.

Với SQL Server, index trên ProductID có thể hỗ trợ Join ở nguồn, nhưng cần DBA đánh giá theo workload và kế hoạch truy vấn. Không tự tạo index trên hệ thống production nếu chưa có quy trình thay đổi.

### 11.4. Nhiều nguồn và Privacy Firewall

Khi Sales và Products đến từ hai nguồn khác nhau, Power Query có thể thực thi một phần tại local engine hoặc tạo các truy vấn riêng. Privacy levels và Data Privacy Firewall có thể ảnh hưởng cách kết hợp.

Không thay đổi privacy level chỉ để tăng tốc. Tuân theo phân loại dữ liệu và chính sách tổ chức; nếu cần, tạo data mart hoặc view ở tầng dữ liệu được quản trị.

### 11.5. Cache và tải hệ thống

Refresh lần đầu có thể chậm hơn vì chưa có cache. Refresh sau có thể nhanh hơn do cache, connection pooling hoặc trạng thái hệ thống.

Để phép đo công bằng:

- Ghi nhận lần chạy đầu.
- So sánh các lần chạy warm với nhau.
- Ghi trạng thái cache nếu biết.
- Không chạy tải nền lớn chỉ với một pipeline.
- Ghi connector, máy, gateway và thời điểm đo.

## 12. Quy trình áp dụng tối ưu vào báo cáo

### 12.1. Trước khi sửa

1. Xác định query nào đang tốn thời gian.
2. Xác định bước Merge và số dòng/cột ở hai đầu vào.
3. Xác định các điều kiện lọc có thể áp dụng trước Merge.
4. Xác định cột nào thực sự cần cho Join và output.
5. Kiểm grain, khóa và Join type.
6. Lưu baseline và kết quả kiểm soát.

### 12.2. Khi sửa

1. Đưa filter có thể fold lên sớm sau bước nguồn và chuẩn hóa kiểu cần thiết.
2. Chọn cột cần thiết trước Merge.
3. Thu gọn dimension trước Merge.
4. Merge bằng khóa đã xác nhận.
5. Expand đúng trường.
6. Giữ metadata nguồn nếu cần truy vết.
7. Tránh thêm Buffer hoặc bước biến đổi không cần thiết.

### 12.3. Sau khi sửa

1. Kiểm query folding và Query Plan.
2. Refresh toàn bộ query trong phạm vi đo.
3. Ghi thời gian và diagnostics nhiều lần.
4. So tập TxnID, số dòng, số khóa và tổng tiền.
5. Kiểm unmatched và duplicate keys.
6. Kiểm query downstream, model relationships và measures.
7. Chỉ thay query đang phát hành sau khi kết quả được phê duyệt.

### 12.4. Mẫu nhật ký tối ưu

| Trường | Nội dung cần ghi |
|---|---|
| Query | Tên query baseline/optimized |
| Source | SQL, Excel, CSV, Folder hoặc API |
| Connector/version | Phiên bản connector và công cụ |
| Filter | Điều kiện ngày, trạng thái hoặc phân vùng |
| Projection | Danh sách cột giữ lại |
| Join | Khóa và Join type |
| Folding | Có/không/một phần/không xác định |
| Rows before Merge | Số dòng mỗi phía |
| Columns before Merge | Số cột mỗi phía |
| Refresh median | Trung vị từ các lần đo |
| Output checks | Rows, keys, Quantity, Amount |
| Exceptions | Unmatched, duplicate, lỗi nguồn |
| Reviewer | Người kiểm tra và thời điểm |

## 13. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Merge toàn bảng rồi mới lọc | Join nhận nhiều dòng ngoài phạm vi | Lọc fact trước Merge khi điều kiện cho phép |
| Giữ mọi cột nguồn | Bảng trung gian rộng và khó bảo trì | SelectColumns theo hợp đồng output |
| Chọn cột trước khi lọc nhưng bỏ Status | Không thể áp dụng điều kiện Status sau đó | Giữ trường lọc đến khi lọc xong |
| Bỏ ProductID trước Merge | Không còn khóa để ghép | Giữ khóa đến sau Expand |
| Dùng Inner Join để giảm dòng | Mất giao dịch không khớp và có thể mất doanh thu | Chọn Join theo nghiệp vụ, kiểm unmatched |
| Không kiểm ProductID duy nhất | Dòng bị nhân bản sau Expand | Group By kiểm khóa dimension |
| Nghĩ M step order luôn là physical execution order | Kết luận sai về hiệu năng | Kiểm folding và Query Diagnostics |
| Nghĩ View Native Query không khả dụng nghĩa là không fold | Bỏ qua folding một phần hoặc connector hạn chế | Dùng folding indicators, plan và diagnostics |
| Cho rằng CSV filter giảm bytes đọc file | Đánh giá quá cao lợi ích | Phân biệt file I/O với dữ liệu trung gian |
| Đo preview thay cho full refresh | Thời gian không đại diện tải thực | Đo đúng phạm vi cần tối ưu |
| Chỉ chạy benchmark một lần | Cache hoặc tải nguồn làm sai lệch | Chạy nhiều lần, dùng median |
| So hai query ở hai thời điểm hoặc môi trường khác nhau | So sánh không công bằng | Dùng cùng snapshot, máy, nguồn và cấu hình |
| Dùng Table.Buffer tùy tiện | Mất folding, tăng bộ nhớ | Chỉ Buffer sau khi đo và có lý do |
| Xóa cột trước khi dùng trong downstream | Query sau lỗi hoặc KPI thiếu | Lập dependency và hợp đồng output |
| Chỉ so tổng tiền toàn kỳ | Tập giao dịch có thể khác nhưng tổng tình cờ bằng nhau | So TxnID và tổng theo nhóm |
| Không ghi Source/lineage | Khó điều tra khác biệt refresh | Giữ SourceFile hoặc mã nguồn khi cần |

## 14. Bài tập thực hành

Dùng SalesRaw và ProductsRaw ở mục 2. Báo cáo lấy PAID từ 01/11/2026 đến trước 01/01/2027, dùng Left Outer Join và giữ cả giao dịch không có ProductID trong danh mục.

**Câu 1.** Giải thích vì sao lọc theo ngày và Status trước Merge có thể giảm dữ liệu trung gian. Có phải mọi connector đều giảm lượng dữ liệu đọc từ nguồn không?

**Câu 2.** Viết Table.SelectRows để giữ PAID trong khoảng ngày đã nêu, sau đó viết Table.SelectColumns giữ sáu cột cần thiết.

**Câu 3.** Viết Table.SelectColumns để chỉ giữ ProductID, ProductName và Category từ ProductsRaw.

**Câu 4.** Viết M code Merge hai bảng đã thu gọn bằng Left Outer và Expand ProductName/Category.

**Câu 5.** Tính số dòng Sales đi vào Merge ở baseline và optimized. Tính số cột ở mỗi bên.

**Câu 6.** Tính số ô đầu vào minh họa của baseline và optimized. Tỷ lệ giảm là bao nhiêu? Vì sao không được gọi đó là tỷ lệ giảm thời gian refresh?

**Câu 7.** Sau lọc, có những TxnID nào? Tổng Quantity và NetAmountVND là bao nhiêu?

**Câu 8.** Vì sao S007/P99 phải được giữ trong kết quả? Điều gì xảy ra nếu dùng Inner Join?

**Câu 9.** Nêu cách kiểm tra query folding và giải thích giới hạn của View Native Query.

**Câu 10.** Thiết kế benchmark ba lần chạy cho baseline và optimized. Nêu các biến phải giữ cố định và cách so sánh thời gian.

**Câu 11.** Nếu Sales là SQL Server nhưng Products là Excel, lọc và chọn cột trước Merge còn có lợi ích gì? Điều gì có thể không xảy ra ở nguồn SQL?

**Câu 12.** Giải thích vì sao Table.Buffer có thể làm query chậm hơn dù mục đích ban đầu là tăng tốc.

**Câu 13.** Lập checklist nghiệm thu tối ưu trước khi thay query đang dùng trong dashboard.

### Gợi ý tự đối chiếu

1. Filter giảm giao dịch đi vào Join; SelectColumns giảm độ rộng dữ liệu. SQL connector có thể fold filter/projection về nguồn; CSV/Excel thường phải đọc file trước, nhưng các bước sau vẫn xử lý ít dữ liệu hơn.
2. Table.SelectRows với OrderDate >= #date(2026,11,1), OrderDate < #date(2027,1,1), Status = "PAID"; sau đó SelectColumns gồm TxnID, OrderDate, ProductID, Channel, Quantity, NetAmountVND.
3. Table.SelectColumns(ProductsRaw, {"ProductID", "ProductName", "Category"}).
4. Table.NestedJoin(NarrowSales, {"ProductID"}, NarrowProducts, {"ProductID"}, "Product", JoinKind.LeftOuter), rồi Table.ExpandTableColumn cho ProductName và Category.
5. Sales baseline **10 dòng, 9 cột**; optimized **6 dòng, 6 cột**. Products baseline **4 dòng, 6 cột**; optimized **4 dòng, 3 cột**.
6. Baseline **114 ô**; optimized **48 ô**; giảm khoảng **57,9%**. Đây chỉ là proxy số trường dữ liệu, không đo byte, CPU hay thời gian.
7. S001, S002, S003, S005, S006, S007; **10 units**, **1.800.000 VND**.
8. P99 chưa có trong danh mục nhưng vẫn là giao dịch PAID. Left Outer giữ 6 dòng; Inner còn 5 dòng và tổng chỉ còn **1.650.000 VND**.
9. View Native Query, folding indicators, Query Plan và Query Diagnostics. View Native Query không khả dụng không tự chứng minh không fold; phụ thuộc connector và bước.
10. Dùng cùng snapshot, máy, connector, destination, privacy, điều kiện và Join; chạy mỗi pipeline ít nhất ba lần, ghi riêng lần đầu và warm runs, so median.
11. Filter/projection vẫn giảm dữ liệu đem vào mashup engine và độ rộng Join; do khác nguồn, Join có thể không fold thành một câu SQL duy nhất ở SQL Server.
12. Buffer materialize bảng, có thể tăng RAM và chặn folding; chỉ dùng nếu đo chứng minh lợi ích.
13. Kiểm folding, số dòng/cột trước Merge, cardinality, tập TxnID, unmatched, tổng tiền, diagnostics, refresh đầy đủ, downstream và phê duyệt.

### Checklist nghiệm thu lọc sớm và giảm cột

- [ ] Đã mô tả grain của Sales và Products.
- [ ] Điều kiện ngày dùng ranh giới bao gồm đầu kỳ và loại trừ đầu kỳ kế tiếp.
- [ ] Status được giữ đến khi hoàn tất filter.
- [ ] ProductID được giữ đến sau Merge/Expand.
- [ ] Các cột output và cột phục vụ downstream đã được xác định.
- [ ] Products chỉ giữ trường cần thiết và ProductID duy nhất.
- [ ] Join type giữ đúng các giao dịch theo yêu cầu nghiệp vụ.
- [ ] Baseline và optimized dùng cùng nguồn, filter, kiểu dữ liệu, join và output.
- [ ] Đã kiểm query folding bằng công cụ phù hợp với connector.
- [ ] Đã phân biệt dữ liệu được nguồn trả về với dữ liệu trung gian trong engine.
- [ ] Đã đo đúng phạm vi refresh và chạy nhiều lần trong điều kiện tương đương.
- [ ] Đã ghi median, số dòng/cột vào Merge và thông tin diagnostics.
- [ ] Hai pipeline có cùng tập TxnID, số dòng và tổng Quantity/NetAmountVND.
- [ ] Unmatched ProductID P99 được giữ và ghi nhận.
- [ ] Không có duplicate ProductID làm nhân bản giao dịch.
- [ ] Không dùng Table.Buffer hoặc thay privacy level nếu chưa có căn cứ và phê duyệt.
- [ ] Query downstream, model và dashboard đã được kiểm tra.
- [ ] Kết quả được người phụ trách xác nhận trước khi thay query production.

**Ghi nhớ:** Lọc sớm giảm số dòng đi vào Merge; giảm cột giảm độ rộng của dữ liệu trung gian. Query folding quyết định những bước nào có thể được thực thi tại nguồn. Hãy đo trên cùng dữ liệu và cùng điều kiện, kiểm tra cả thời gian refresh lẫn tính đúng của tập khóa, số dòng và tổng tiền. Tối ưu chỉ được chấp nhận khi kết quả nghiệp vụ vẫn tương đương và lợi ích được xác nhận bằng phép đo thực tế.
