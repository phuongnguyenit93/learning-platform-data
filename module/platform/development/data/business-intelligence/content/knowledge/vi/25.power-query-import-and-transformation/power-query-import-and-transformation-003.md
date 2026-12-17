# Đọc các bước Applied Steps để tìm vị trí làm thay đổi số dòng

Một báo cáo bán hàng sau khi làm sạch bằng Power Query chỉ còn 9 dòng dữ liệu, trong khi nguồn ban đầu có 12 dòng dữ liệu. Người lập báo cáo biết kết quả cuối cùng ít hơn nguồn, nhưng chưa biết ba dòng dữ liệu đã bị loại ở bước nào: lọc đơn hủy, loại khóa trùng hay bỏ mã sản phẩm không ánh xạ? Nếu chỉ nhìn kết quả cuối, rất dễ xóa nhầm dữ liệu hợp lệ hoặc bỏ qua một phép nối làm nhân doanh thu.

**Applied Steps** trong Power Query ghi lại chuỗi biến đổi của một query. Đọc từng bước cùng với số dòng trước và sau giúp xác định chính xác nơi dữ liệu bị loại, được nhân lên hoặc được gom nhóm. Trong chương **Nhập và biến đổi với Power Query** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn kiểm tra theo cách có thể lặp lại, từ giao diện Power Query Editor đến M code và bảng đối soát số dòng.

> **Nguyên tắc:** Đừng chỉ hỏi “query còn bao nhiêu dòng?”. Hãy hỏi “bước nào làm số dòng thay đổi, vì điều kiện nào, và các dòng bị tác động có đúng theo quy tắc nghiệp vụ không?”. Số dòng giảm không tự động là lỗi; số dòng tăng cũng không tự động là đúng.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích mối quan hệ giữa **Applied Steps**, tên bước trong M và chuỗi biến đổi của query.
2. Đọc số dòng ở từng bước và xác định bước đầu tiên làm thay đổi số lượng bản ghi.
3. Phân biệt tác động của **Filter Rows, Remove Duplicates, Merge, Expand, Group By, Append và Unpivot**.
4. Tạo bảng kiểm đếm số dòng bằng hàm **Table.RowCount** trong Power Query M.
5. Truy ngược các dòng bị loại bằng khóa nghiệp vụ và kiểm tra điều kiện lọc, lỗi kiểu dữ liệu, khóa không khớp.
6. Nhận diện trường hợp Merge/Expand làm nhân dòng và gây tăng tổng tiền.
7. Phân biệt số dòng trong preview với số dòng được đánh giá trên toàn bộ nguồn.
8. Thiết lập kiểm soát để mỗi lần refresh đều có thể giải thích thay đổi số dòng.

## 2. Applied Steps là gì?

Khi nhập dữ liệu vào Power Query Editor, mỗi thao tác biến đổi thường tạo một **step**. Ví dụ:

| Tên bước trong Applied Steps | Thao tác thường tương ứng | M code thường gặp |
|---|---|---|
| **Source** | Kết nối nguồn dữ liệu. | Excel.CurrentWorkbook, Csv.Document, Sql.Database |
| **Promoted Headers** | Dùng hàng đầu làm tên cột. | Table.PromoteHeaders |
| **Changed Type** | Đổi kiểu dữ liệu. | Table.TransformColumnTypes |
| **Filtered Rows** | Lọc dòng theo điều kiện. | Table.SelectRows |
| **Removed Duplicates** | Loại dòng trùng theo cột được chọn. | Table.Distinct |
| **Removed Errors** | Loại dòng có lỗi ở cột được chọn. | Table.RemoveRowsWithErrors |
| **Merged Queries** | Nối với query/bảng khác. | Table.NestedJoin |
| **Expanded Product** | Mở rộng cột bảng lồng sau Merge. | Table.ExpandTableColumn |
| **Grouped Rows** | Gom nhóm và tổng hợp. | Table.Group |
| **Appended Query** | Ghép thêm các dòng từ bảng khác. | Table.Combine |

Applied Steps thường nằm trong **Query Settings** ở phía phải của Power Query Editor. Chọn một bước để xem kết quả của query tại thời điểm logic đó; chọn biểu tượng bánh răng nếu thao tác có thể chỉnh sửa qua hộp thoại; dùng Formula Bar hoặc **Advanced Editor** để đọc biểu thức M.

### 2.1. Mỗi bước tham chiếu kết quả của bước trước

M code thường có dạng:

~~~powerquery
let
    Source = ...,
    PromotedHeaders = ...,
    ChangedType = ...,
    FilteredRows = ...,
    RemovedDuplicates = ...
in
    RemovedDuplicates
~~~

Trong ví dụ:

- Source là bước đầu tiên lấy dữ liệu.
- PromotedHeaders dùng kết quả Source.
- ChangedType dùng kết quả PromotedHeaders.
- FilteredRows dùng kết quả ChangedType.
- RemovedDuplicates dùng kết quả FilteredRows.
- Phần sau từ khóa **in** xác định bước trả ra cuối cùng.

Nếu kết quả cuối thiếu dòng, hãy tìm **bước đầu tiên có số dòng khác bước ngay trước nó**. Sau đó kiểm tra biểu thức M và những dòng cụ thể bị tác động.

### 2.2. Applied Steps không phải nhật ký ảnh chụp vật lý

Power Query sử dụng mô hình đánh giá biểu thức; các bước M thường không được lưu thành các bảng trung gian độc lập. Engine có thể tối ưu hoặc **query folding** một số bước xuống hệ thống nguồn. Vì vậy:

- Danh sách bước thể hiện thứ tự biến đổi logic.
- Chọn một bước có thể khiến Power Query đánh giá lại chuỗi biểu thức cần thiết.
- Preview có thể được cache và có giới hạn số dòng.
- Một bước lọc hoặc nối có thể được thực thi ở nguồn nếu connector hỗ trợ folding.
- Số dòng preview không nhất thiết là số dòng toàn bộ dữ liệu.

Khi kiểm toán số lượng, phải xác định đang xem **preview**, **số dòng được đánh giá đầy đủ**, hay **số dòng nguồn theo snapshot**. Không suy luận rằng mỗi Applied Step đã được materialize thành một bảng lưu riêng.

## 3. Bộ dữ liệu mẫu để lần theo số dòng

Giả sử nguồn bán hàng có tên vùng Excel **rngOrderLines**, bao gồm **một hàng tiêu đề và 12 dòng dữ liệu** (13 hàng trong vùng trước khi Promote Headers). Mỗi dòng dữ liệu đại diện cho **một dòng hàng trong đơn**. Bộ dữ liệu cố ý chứa một đơn hủy, một LineID lặp và một ProductID không có trong danh mục.

| LineID | OrderID | ProductID | OrderDate | Quantity | NetSalesVND | Status |
|---|---|---|---|---:|---:|---|
| L001 | O101 | P01 | 01/11/2026 | 2 | 200.000 | COMPLETED |
| L002 | O101 | P02 | 01/11/2026 | 1 | 150.000 | COMPLETED |
| L003 | O102 | P03 | 02/11/2026 | 1 | 300.000 | COMPLETED |
| L004 | O103 | P01 | 03/11/2026 | 3 | 270.000 | COMPLETED |
| L005 | O104 | P02 | 04/11/2026 | 2 | 300.000 | COMPLETED |
| L006 | O105 | P03 | 05/11/2026 | 1 | 240.000 | COMPLETED |
| L007 | O106 | P01 | 06/11/2026 | 1 | 100.000 | COMPLETED |
| L008 | O106 | P03 | 06/11/2026 | 1 | 300.000 | COMPLETED |
| L009 | O107 | P04 | 07/11/2026 | 2 | 400.000 | COMPLETED |
| L010 | O108 | P02 | 08/11/2026 | 1 | 150.000 | CANCELLED |
| L011 | O109 | P99 | 09/11/2026 | 1 | 500.000 | COMPLETED |
| L008 | O106 | P03 | 06/11/2026 | 1 | 300.000 | COMPLETED |

**Dòng cuối là bản sao chính xác của L008**, cùng LineID và toàn bộ giá trị. P99 không có trong danh mục sản phẩm. Đây là dữ liệu giả định để thực hành, không phải giao dịch thực.

### 3.1. Danh mục sản phẩm

Tạo Excel Table có tên **tblProducts**:

| ProductID | ProductName | Category |
|---|---|---|
| P01 | Bình giữ nhiệt | Gia dụng |
| P02 | Tai nghe | Điện tử |
| P03 | Balo | Phụ kiện |
| P04 | Áo khoác | Thời trang |

ProductID trong bảng danh mục là khóa duy nhất. P99 không có bản ghi tương ứng.

### 3.2. Kết quả kỳ vọng trước khi biến đổi

- Nguồn có **12 dòng dữ liệu**.
- Lọc Status = COMPLETED còn **11 dòng**.
- Loại bản sao LineID chính xác còn **10 dòng**.
- Nối danh mục theo ProductID bằng Left Outer giữ **10 dòng** ở bước Merge và sau Expand nếu ProductID phía danh mục duy nhất.
- Lọc các dòng có sản phẩm được ánh xạ còn **9 dòng**.
- Group By theo Category còn **4 nhóm**.

Đây là số mốc để kiểm tra. Nếu kết quả thực tế khác, không chỉnh số bằng tay; hãy tìm bước tạo ra khác biệt.

## 4. Cách kiểm tra số dòng trực tiếp trong Power Query Editor

### 4.1. Mở đúng query và chọn từng bước

1. Mở workbook trong Excel và chọn **Data → Queries & Connections**.
2. Nhấp đúp query cần kiểm tra để mở Power Query Editor.
3. Trong **Query Settings → Applied Steps**, chọn **Source**.
4. Ghi lại số dòng đang hiển thị hoặc số dòng được báo ở preview.
5. Chọn bước kế tiếp như **Promoted Headers**, **Changed Type**, **Filtered Rows**.
6. Tiếp tục tới bước cuối, ghi số dòng ở từng bước.
7. Tìm điểm đầu tiên có số dòng thay đổi; xem lại điều kiện và các dòng bị tác động.

Nếu một thao tác không có số đếm rõ trong preview, có thể thêm bước đếm tạm hoặc dùng query chẩn đoán ở mục 7.

### 4.2. Bật Formula Bar và đọc M expression

Trong Power Query Editor, vào **View → Formula Bar** nếu thanh công thức chưa hiển thị. Khi chọn một Applied Step, Formula Bar cho biết biểu thức M tạo ra bước đó. Ví dụ:

~~~powerquery
= Table.SelectRows(
    ChangedType,
    each [Status] = "COMPLETED"
)
~~~

Biểu thức cho biết Filtered Rows chỉ giữ dòng có Status bằng COMPLETED. Nếu số dòng giảm, hãy kiểm tra giá trị Status thực tế có khoảng trắng, chữ thường/hoa hoặc trạng thái khác hay không.

### 4.3. Xem Advanced Editor

Chọn **Home → Advanced Editor** để đọc toàn bộ query. Đọc từ trên xuống:

- Tên bước ở bên trái dấu bằng.
- Biểu thức ở bên phải dấu bằng.
- Bước hiện hành tham chiếu tên bước trước.
- Phần **in** cho biết kết quả cuối.

Tên bước hiển thị trong Applied Steps có thể khác tên biến M nếu người dùng đã đổi tên; dùng chính xác tên biến trong công thức.

### 4.4. Ghi số dòng thành bảng kiểm

Không nên chỉ dựa vào trí nhớ. Tạo bảng:

| Thứ tự | Applied Step | Số dòng | Chênh lệch so bước trước | Giải thích |
|---:|---|---:|---:|---|
| 1 | Source | 13 | — | 12 dòng dữ liệu và một hàng tiêu đề. |
| 2 | Promoted Headers | 12 | -1 | Hàng tiêu đề được chuyển thành tên cột. |
| 3 | Changed Type | 12 | 0 | Đổi kiểu, chưa loại dòng. |
| 4 | Filtered Rows | 11 | -1 | Loại L010 CANCELLED. |
| 5 | Removed Duplicates | 10 | -1 | Loại bản sao L008. |
| 6 | Merged Queries (Left Outer) | 10 | 0 | Thêm bảng lồng, chưa mở rộng. |
| 7 | Expanded Product | 10 | 0 | Mỗi ProductID có tối đa một kết quả; P99 thành null. |
| 8 | Filtered Matched Product | 9 | -1 | Loại P99 không có danh mục. |
| 9 | Grouped Rows | 4 | -5 | Gom 9 dòng thành 4 Category. |

**Chênh lệch âm** là số dòng giảm; **chênh lệch dương** là số dòng tăng. Group By làm giảm số dòng vì kết quả là số nhóm, không phải vì mất giao dịch ngoài ý muốn.

## 5. Những bước thường làm số dòng giảm hoặc tăng

### 5.1. Filter Rows — lọc dòng

M code:

~~~powerquery
FilteredRows = Table.SelectRows(
    ChangedType,
    each [Status] = "COMPLETED"
)
~~~

Số dòng giảm bằng số dòng không thỏa điều kiện. Với dữ liệu mẫu, 12 → 11 vì L010 có Status = CANCELLED.

Kiểm tra:

- Có đang lọc đúng trạng thái theo định nghĩa KPI?
- Có giá trị thừa khoảng trắng như "COMPLETED "?
- Có trạng thái mới như RETURNED, REFUNDED, PENDING chưa được phân loại?
- Có lọc ngày theo múi giờ hoặc ngày nghiệp vụ sai?
- Có lọc NULL ngoài dự kiến?

Để điều tra, tạo query tham chiếu trước bước lọc và lọc điều kiện ngược lại, ví dụ Status khác COMPLETED. Đừng xóa các dòng đó khỏi nguồn; cần biết chính xác chúng bị loại vì lý do gì.

### 5.2. Remove Duplicates — loại dòng trùng

M code:

~~~powerquery
RemovedDuplicates = Table.Distinct(
    FilteredRows,
    {"LineID"}
)
~~~

Số dòng mẫu giảm 11 → 10 vì L008 xuất hiện hai lần. Nhưng phải xác nhận **LineID thực sự là khóa duy nhất** ở độ hạt một dòng hàng.

Không phải mọi dòng có cùng OrderID đều là trùng: một đơn hàng có thể chứa nhiều LineID hợp lệ. Nếu loại trùng theo OrderID, dữ liệu mẫu sẽ mất các mặt hàng hợp lệ trong O101 và O106.

Nếu hai dòng cùng LineID nhưng Quantity hoặc NetSalesVND khác nhau, không xóa tùy ý. Đó có thể là xung đột nguồn, cập nhật phiên bản hoặc khóa không được định nghĩa đúng. Hãy lập danh sách ngoại lệ và xác nhận quy tắc giữ phiên bản trước khi khử trùng. Với dữ liệu có query folding, không mặc định Table.Distinct sẽ giữ một bản ghi cụ thể nếu nhiều bản ghi cùng khóa nhưng payload khác nhau.

### 5.3. Remove Errors — loại dòng lỗi

M code:

~~~powerquery
RemovedErrors = Table.RemoveRowsWithErrors(
    ChangedType,
    {"Quantity", "NetSalesVND"}
)
~~~

Bước này loại những dòng có lỗi ở các cột được chỉ định. Cần phân biệt:

- **Error** do chuyển kiểu thất bại.
- **Null** là giá trị thiếu/không có.
- **0** là một giá trị số hợp lệ.
- Chuỗi rỗng là text rỗng, có thể khác null.

Remove Errors không tự sửa dữ liệu. Nếu một dòng bị loại, phải có bảng lỗi hoặc quy trình xử lý ngoại lệ để người sở hữu dữ liệu biết dòng nào cần sửa.

### 5.4. Merge — nối bảng

Merge có thể làm số dòng thay đổi tùy JoinKind và mức độ duy nhất của khóa:

| Loại Join | Tác động điển hình đến dòng phía trái |
|---|---|
| **Left Outer** | Giữ mọi dòng bên trái; bảng lồng chứa các kết quả khớp, có thể rỗng. |
| **Inner** | Chỉ giữ các dòng bên trái có ít nhất một kết quả khớp. |
| **Left Anti** | Giữ dòng bên trái không có kết quả khớp. |
| **Right Anti** | Giữ dòng phía phải không có kết quả khớp, theo cách chọn bảng trong thao tác Merge. |
| **Full Outer** | Giữ các dòng từ cả hai phía, gồm cả các dòng không khớp. |

Với mẫu, Left Outer Merge giữ 10 dòng ở bảng đơn hàng. P99 không có sản phẩm nên bảng lồng của dòng đó rỗng, nhưng dòng giao dịch vẫn còn.

### 5.5. Expand — mở rộng bảng lồng

Sau Merge, cột ProductLookup chứa các bảng con. Expand lấy ProductName và Category ra thành cột thường.

Nếu ProductID trong danh mục duy nhất, một dòng fact khớp tối đa một dòng dimension; Left Outer Expand giữ 10 dòng. Nếu P03 bị lặp hai lần trong danh mục, mỗi dòng fact P03 có thể được nhân thành hai dòng khi Expand.

Ví dụ có ba dòng fact P03:

- Danh mục chỉ có một P03: sau Expand vẫn có 3 dòng P03.
- Danh mục có hai P03: sau Expand có thể thành 6 dòng P03.

Tổng tiền P03 khi đó có thể bị nhân đôi. Đây là lý do phải kiểm tra khóa duy nhất ở phía danh mục **trước khi Expand**.

### 5.6. Group By — gom nhóm

M code:

~~~powerquery
GroupedRows = Table.Group(
    FilteredMatchedProduct,
    {"Category"},
    {
        {"LineCount", each Table.RowCount(_), Int64.Type},
        {"SalesTotalVND", each List.Sum([NetSalesVND]), Currency.Type}
    }
)
~~~

Group By biến nhiều dòng giao dịch thành một dòng cho mỗi Category. Với bốn nhóm Gia dụng, Điện tử, Phụ kiện, Thời trang, số dòng giảm 9 → 4 là kết quả dự kiến.

Không so số dòng sau Group By với số dòng fact như thể hai bảng có cùng độ hạt. Hãy so **tổng tiền và tổng số dòng được gom**:

| Category | LineCount | SalesTotalVND |
|---|---:|---:|
| Gia dụng | 3 | 570.000 |
| Điện tử | 2 | 450.000 |
| Phụ kiện | 3 | 840.000 |
| Thời trang | 1 | 400.000 |
| **Tổng** | **9** | **2.260.000** |

### 5.7. Append — ghép thêm bảng

Table.Combine hoặc thao tác Append thường làm số dòng tăng bằng tổng số dòng của các bảng được ghép, trước khi có bước lọc hoặc khử trùng tiếp theo.

Ví dụ ghép dữ liệu tháng 10 có 100 dòng với tháng 11 có 120 dòng: kết quả append thường có 220 dòng. Nếu một tháng bị nạp hai lần, số dòng có thể tăng nhưng không phản ánh giao dịch mới; cần kiểm tra khóa nguồn và phạm vi kỳ.

### 5.8. Unpivot và Split into Rows

Các thao tác chuyển cấu trúc cũng thay đổi số dòng:

- **Unpivot Columns** chuyển nhiều cột thuộc tính thành các dòng Attribute–Value; số dòng có thể tăng theo số cột được unpivot và số giá trị không null.
- **Split Column by Delimiter → Into Rows** tách một ô có nhiều mã thành nhiều dòng.
- **Expand List Column** tạo một dòng cho mỗi phần tử trong danh sách.
- **Expand Record/Table Column** có thể giữ nguyên hoặc nhân dòng tùy số bản ghi khớp.

Khi số dòng tăng, kiểm tra xem độ hạt mới là gì. Ví dụ, một dòng đơn hàng chứa ba mã khuyến mại sau khi Split into Rows có thể thành ba dòng; đó là thay đổi cấu trúc có chủ đích nếu mỗi dòng mới đại diện một mã khuyến mại.

## 6. Viết query M mẫu để theo dõi số dòng

Ví dụ dưới đây giả định:

- Excel có named range **rngOrderLines**, gồm một hàng tiêu đề và 12 dòng dữ liệu mẫu.
- Excel có Table **tblProducts**, gồm bốn sản phẩm.
- Cột OrderDate là ngày thực; Quantity là số nguyên; NetSalesVND là tiền.
- L008 xuất hiện hai lần giống hệt; L010 bị hủy; L011 có P99 chưa ánh xạ.

### 6.1. Query biến đổi chính

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="rngOrderLines"]}[Content],
    PromotedHeaders = Table.PromoteHeaders(
        Source,
        [PromoteAllScalars=true]
    ),
    ChangedType = Table.TransformColumnTypes(
        PromotedHeaders,
        {
            {"LineID", type text},
            {"OrderID", type text},
            {"ProductID", type text},
            {"OrderDate", type date},
            {"Quantity", Int64.Type},
            {"NetSalesVND", Currency.Type},
            {"Status", type text}
        }
    ),
    FilteredRows = Table.SelectRows(
        ChangedType,
        each [Status] = "COMPLETED"
    ),
    RemovedDuplicates = Table.Distinct(
        FilteredRows,
        {"LineID"}
    ),
    ProductSource = Excel.CurrentWorkbook(){
        [Name="tblProducts"]
    }[Content],
    ProductTyped = Table.TransformColumnTypes(
        ProductSource,
        {
            {"ProductID", type text},
            {"ProductName", type text},
            {"Category", type text}
        }
    ),
    MergedQueries = Table.NestedJoin(
        RemovedDuplicates,
        {"ProductID"},
        ProductTyped,
        {"ProductID"},
        "ProductLookup",
        JoinKind.LeftOuter
    ),
    ExpandedProduct = Table.ExpandTableColumn(
        MergedQueries,
        "ProductLookup",
        {"ProductName", "Category"},
        {"ProductName", "Category"}
    ),
    FilteredMatchedProduct = Table.SelectRows(
        ExpandedProduct,
        each [ProductName] <> null
    ),
    GroupedRows = Table.Group(
        FilteredMatchedProduct,
        {"Category"},
        {
            {"LineCount", each Table.RowCount(_), Int64.Type},
            {
                "SalesTotalVND",
                each List.Sum([NetSalesVND]),
                Currency.Type
            }
        }
    )
in
    GroupedRows
~~~

Đặt query tên **SalesByCategory**. Từng bước có thể xem trong Applied Steps. Nếu muốn tìm điểm thay đổi số dòng, cần đếm ở các bước từ Source đến GroupedRows.

### 6.2. Số dòng kỳ vọng theo từng bước

| Bước | Số dòng | Lý do |
|---|---:|---|
| Source | 13 | 12 dòng dữ liệu và một hàng tiêu đề. |
| PromotedHeaders | 12 | Hàng tiêu đề được chuyển thành tên cột; còn 12 dòng dữ liệu. |
| ChangedType | 12 | Đổi kiểu thành công, không xóa dòng. |
| FilteredRows | 11 | L010 CANCELLED bị loại. |
| RemovedDuplicates | 10 | Bản sao L008 bị loại theo LineID. |
| MergedQueries | 10 | Left Outer giữ các dòng bên trái. |
| ExpandedProduct | 10 | P01–P04 khớp một dòng; P99 nhận null. |
| FilteredMatchedProduct | 9 | P99 không có ProductName nên bị loại. |
| GroupedRows | 4 | Bốn Category. |

### 6.3. Kiểm tra tổng tiền cùng lúc với số dòng

Trước Group By, tổng tiền của 9 dòng đã ánh xạ:

~~~text
200.000 + 150.000 + 300.000
+ 270.000 + 300.000 + 240.000
+ 100.000 + 300.000 + 400.000
= 2.260.000 VND
~~~

Theo Category:

- Gia dụng: 200.000 + 270.000 + 100.000 = **570.000 VND**.
- Điện tử: 150.000 + 300.000 = **450.000 VND**.
- Phụ kiện: 300.000 + 240.000 + 300.000 = **840.000 VND**.
- Thời trang: **400.000 VND**.

Tổng nhóm = 570.000 + 450.000 + 840.000 + 400.000 = **2.260.000 VND**. Nếu tổng sau Group By khác, cần kiểm tra Join, Expand, kiểu tiền hoặc phép tổng hợp.

## 7. Tạo bảng chẩn đoán RowCount bằng Table.RowCount

Để không phải ghi thủ công từng số, tạo một query chẩn đoán tạm thời. Query này tái hiện các bước chính và trả về tên bước cùng số dòng.

### 7.1. Query chẩn đoán hoàn chỉnh

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="rngOrderLines"]}[Content],
    PromotedHeaders = Table.PromoteHeaders(
        Source,
        [PromoteAllScalars=true]
    ),
    ChangedType = Table.TransformColumnTypes(
        PromotedHeaders,
        {
            {"LineID", type text},
            {"OrderID", type text},
            {"ProductID", type text},
            {"OrderDate", type date},
            {"Quantity", Int64.Type},
            {"NetSalesVND", Currency.Type},
            {"Status", type text}
        }
    ),
    FilteredRows = Table.SelectRows(
        ChangedType,
        each [Status] = "COMPLETED"
    ),
    RemovedDuplicates = Table.Distinct(
        FilteredRows,
        {"LineID"}
    ),
    ProductSource = Excel.CurrentWorkbook(){
        [Name="tblProducts"]
    }[Content],
    ProductTyped = Table.TransformColumnTypes(
        ProductSource,
        {
            {"ProductID", type text},
            {"ProductName", type text},
            {"Category", type text}
        }
    ),
    MergedQueries = Table.NestedJoin(
        RemovedDuplicates,
        {"ProductID"},
        ProductTyped,
        {"ProductID"},
        "ProductLookup",
        JoinKind.LeftOuter
    ),
    ExpandedProduct = Table.ExpandTableColumn(
        MergedQueries,
        "ProductLookup",
        {"ProductName", "Category"},
        {"ProductName", "Category"}
    ),
    FilteredMatchedProduct = Table.SelectRows(
        ExpandedProduct,
        each [ProductName] <> null
    ),
    GroupedRows = Table.Group(
        FilteredMatchedProduct,
        {"Category"},
        {
            {"LineCount", each Table.RowCount(_), Int64.Type},
            {
                "SalesTotalVND",
                each List.Sum([NetSalesVND]),
                Currency.Type
            }
        }
    ),
    RowCounts = #table(
        type table [Step = text, RowCount = Int64.Type],
        {
            {"Source", Table.RowCount(Source)},
            {"PromotedHeaders", Table.RowCount(PromotedHeaders)},
            {"ChangedType", Table.RowCount(ChangedType)},
            {"FilteredRows", Table.RowCount(FilteredRows)},
            {"RemovedDuplicates", Table.RowCount(RemovedDuplicates)},
            {"MergedQueries", Table.RowCount(MergedQueries)},
            {"ExpandedProduct", Table.RowCount(ExpandedProduct)},
            {"FilteredMatchedProduct", Table.RowCount(FilteredMatchedProduct)},
            {"GroupedRows", Table.RowCount(GroupedRows)}
        }
    )
in
    RowCounts
~~~

Đặt tên query **SalesRowCountAudit** và tạm thời tắt **Enable Load** nếu không cần đưa bảng chẩn đoán ra worksheet hoặc Data Model. Kết quả mong đợi:

| Step | RowCount |
|---|---:|
| Source | 13 |
| PromotedHeaders | 12 |
| ChangedType | 12 |
| FilteredRows | 11 |
| RemovedDuplicates | 10 |
| MergedQueries | 10 |
| ExpandedProduct | 10 |
| FilteredMatchedProduct | 9 |
| GroupedRows | 4 |

### 7.2. Ý nghĩa của Table.RowCount

Table.RowCount nhận một table và trả số dòng của table đó:

~~~powerquery
Table.RowCount(FilteredRows)
~~~

Hàm này đếm số dòng của kết quả được đánh giá, không chỉ đếm số dòng đang nhìn thấy trên màn hình. Tuy nhiên, việc đánh giá một bước có thể cần đọc hoặc xử lý toàn bộ dữ liệu nguồn; với bảng lớn, truy vấn đếm có thể tốn thời gian hoặc chi phí.

### 7.3. Dùng query chẩn đoán có kiểm soát

Query RowCountAudit là một **công cụ điều tra**, không nhất thiết phải refresh cùng báo cáo chính ở mọi lần chạy. Tùy connector và query plan, việc gọi Table.RowCount ở nhiều bước có thể khiến engine đánh giá lại một phần hoặc nhiều phần của pipeline. Với nguồn BigQuery/SQL lớn, điều này có thể phát sinh thêm job hoặc bytes processed.

Thực hành:

- Dùng dữ liệu nhỏ hoặc bản sao query khi phát triển.
- Chỉ chạy kiểm đếm toàn bộ khi cần điều tra.
- Kiểm tra query folding và job history nếu nguồn có chi phí theo truy vấn.
- Không thêm bảng RowCountAudit vào báo cáo sản xuất chỉ để hiển thị một con số nếu không có nhu cầu vận hành.
- Xóa/tắt load query chẩn đoán theo quy trình quản lý workbook sau khi điều tra.

## 8. Truy ngược chính xác những dòng đã bị loại

Biết FilteredRows giảm 12 → 11 vẫn chưa đủ. Cần tìm dòng bị loại và xác nhận lý do.

### 8.1. Tạo nhánh điều tra từ bước trước filter

Nếu bước FilteredRows giữ Status = COMPLETED, tạo một query tham chiếu hoặc bước tạm từ ChangedType:

~~~powerquery
ExcludedByStatus = Table.SelectRows(
    ChangedType,
    each [Status] <> "COMPLETED"
)
~~~

Kết quả với dữ liệu mẫu:

| LineID | Status | Lý do |
|---|---|---|
| L010 | CANCELLED | Bị loại theo điều kiện trạng thái. |

Đối chiếu tổng số dòng trước và sau: 12 - 11 = **1 dòng**; bảng ngoại lệ có đúng 1 dòng. Nếu không bằng, điều kiện kiểm tra ngược có thể chưa bao phủ null hoặc các giá trị bất thường.

### 8.2. Kiểm tra null trong điều kiện lọc

Điều kiện:

~~~powerquery
each [Status] <> "COMPLETED"
~~~

có thể không bao gồm null theo cách người dùng mong đợi. Nếu cần phân loại tất cả dòng không phải COMPLETED, kể cả null, dùng điều kiện rõ:

~~~powerquery
each [Status] = null or [Status] <> "COMPLETED"
~~~

Trong dữ liệu thật, nên phân loại thành các nhóm **COMPLETED**, **CANCELLED**, **PENDING**, **UNKNOWN/NULL** thay vì gộp tất cả ngoại lệ thành một nhóm.

### 8.3. Truy ngược các bản ghi bị loại do Remove Duplicates

Để kiểm tra LineID lặp:

~~~powerquery
DuplicateGroups = Table.Group(
    FilteredRows,
    {"LineID"},
    {
        {"Rows", each Table.RowCount(_), Int64.Type},
        {"Details", each _, type table}
    }
),
OnlyDuplicates = Table.SelectRows(
    DuplicateGroups,
    each [Rows] > 1
)
~~~

OnlyDuplicates cho biết LineID nào có nhiều hơn một dòng. Mở rộng Details để so sánh OrderID, ProductID, Quantity và NetSalesVND. Nếu hai dòng giống hệt, có thể xác nhận một bản là bản sao. Nếu khác nhau, cần xử lý xung đột theo nguồn và thời điểm cập nhật.

### 8.4. Truy ngược mã sản phẩm không khớp

Sau Left Outer Merge và Expand, lọc:

~~~powerquery
UnmatchedProducts = Table.SelectRows(
    ExpandedProduct,
    each [ProductName] = null
)
~~~

Với mẫu, kết quả là L011, ProductID P99. Dòng này bị loại ở FilteredMatchedProduct, không phải ở bước Merge Left Outer. Có thể chọn:

- Giữ dòng với nhãn **Chưa ánh xạ** để bảo toàn doanh thu trong báo cáo tổng.
- Đưa vào bảng ngoại lệ và chờ data owner bổ sung P99.
- Chỉ loại khỏi báo cáo phân loại sản phẩm khi nghiệp vụ yêu cầu, đồng thời trình bày phần tiền chưa phân loại riêng.

Không âm thầm loại dòng P99 rồi công bố tổng như thể đã bao phủ toàn bộ doanh số.

## 9. Phân tích Merge và Expand để phát hiện nhân dòng

Merge/Expand là nơi rất dễ làm tăng số dòng và nhân tổng tiền.

### 9.1. Kiểm tra tính duy nhất phía bảng tra cứu

Trước khi Merge, kiểm tra ProductID có duy nhất trong tblProducts:

~~~powerquery
ProductKeyCounts = Table.Group(
    ProductTyped,
    {"ProductID"},
    {{"KeyCount", each Table.RowCount(_), Int64.Type}}
),
DuplicateProductKeys = Table.SelectRows(
    ProductKeyCounts,
    each [KeyCount] > 1
)
~~~

Kết quả mong đợi là **0 dòng**. Nếu có ProductID lặp, không nên Expand trước khi hiểu vì sao. Một mã có thể có nhiều bản ghi lịch sử, nhiều ngôn ngữ hoặc nhiều phiên bản hiệu lực; khi đó khóa nối cần bao gồm phiên bản hoặc ngày hiệu lực theo mô hình dữ liệu.

### 9.2. Ví dụ nhân dòng do ProductID lặp

Giả sử danh mục sai có hai dòng P03:

| ProductID | ProductName | Category |
|---|---|---|
| P03 | Balo | Phụ kiện |
| P03 | Balo phiên bản cũ | Phụ kiện |

Trong bảng fact sau khử trùng có ba dòng P03: L003, L006, L008. Left Outer Merge vẫn có 10 dòng vì kết quả được giữ trong cột bảng lồng. Khi Expand, mỗi dòng P03 có hai kết quả, nên tăng thêm 3 dòng:

~~~text
10 dòng trước Expand
+ 3 dòng nhân thêm từ ba khóa P03 khớp hai bản ghi
= 13 dòng sau Expand
~~~

Nếu cộng NetSalesVND sau Expand, tiền của P03 có thể bị tính hai lần. Đây là dấu hiệu điển hình của quan hệ **một-nhiều ngoài dự kiến** ở phía danh mục.

### 9.3. So sánh số dòng và tổng tiền trước/sau Expand

Theo mô hình sản phẩm có ProductID duy nhất:

| Điểm kiểm tra | Số dòng | NetSalesVND |
|---|---:|---:|
| RemovedDuplicates | 10 | 2.760.000 |
| ExpandedProduct (Left Outer, khóa duy nhất) | 10 | 2.760.000 |
| FilteredMatchedProduct | 9 | 2.260.000 |

Số tiền 2.760.000 trước khi loại P99 gồm cả 500.000 chưa ánh xạ. Sau khi loại P99, tổng còn 2.260.000. Nếu tổng tăng sau Expand trong khi số dòng fact không đổi và không có chủ đích tách dòng, hãy kiểm tra duplicate key ở dimension.

## 10. Vì sao Changed Type thường không làm giảm số dòng?

Table.TransformColumnTypes chuyển kiểu dữ liệu, ví dụ text thành date hoặc number. Bản thân bước này thường giữ số dòng, nhưng có thể tạo **Error** ở giá trị không chuyển đổi được.

Ví dụ:

~~~powerquery
ChangedType = Table.TransformColumnTypes(
    Source,
    {
        {"OrderDate", type date},
        {"Quantity", Int64.Type},
        {"NetSalesVND", Currency.Type}
    }
)
~~~

Nếu Quantity chứa chuỗi "ba", hoặc OrderDate có định dạng không nhận diện được, bước ChangedType có thể vẫn có cùng số dòng nhưng xuất hiện Error. Số dòng chỉ giảm khi có bước tiếp theo như **Remove Errors**, **Filter Rows** loại lỗi/null hoặc một thao tác khác làm mất dòng.

### 10.1. Kiểm tra lỗi ở từng cột

Có thể tạo nhánh kiểm tra:

~~~powerquery
QuantityErrors = Table.SelectRowsWithErrors(
    ChangedType,
    {"Quantity"}
)
~~~

~~~powerquery
DateErrors = Table.SelectRowsWithErrors(
    ChangedType,
    {"OrderDate"}
)
~~~

Các query này giúp xác định dòng nào có lỗi sau đổi kiểu. Khi đã xử lý, kiểm tra lại số dòng và số lỗi; không mặc định thay lỗi bằng 0.

### 10.2. Dùng Column Quality, Distribution và Profile

Trong Power Query Editor, tab **View** có các tùy chọn:

- **Column quality:** tỷ lệ Valid, Error và Empty.
- **Column distribution:** phân bố giá trị và số lượng distinct/unique.
- **Column profile:** thống kê chi tiết cho cột đang chọn.

Các biểu đồ profiling có thể mặc định dựa trên **top 1,000 rows** của preview. Nếu cần đánh giá toàn bộ tập dữ liệu, kiểm tra lựa chọn profiling ở trạng thái **entire data set** khi phiên bản hỗ trợ. Profiling là công cụ phát hiện vấn đề kiểu dữ liệu và giá trị, không thay thế phép đếm chính xác trên toàn bộ bảng.

## 11. Query folding và giới hạn của preview

### 11.1. Query folding là gì?

Với một số nguồn như SQL Server hoặc BigQuery, Power Query có thể chuyển các phép biến đổi được hỗ trợ thành truy vấn chạy tại nguồn. Ví dụ, một bước Filter Rows có thể được chuyển thành điều kiện WHERE trong SQL.

Lợi ích:

- Giảm dữ liệu truyền về máy.
- Tận dụng chỉ mục, partition hoặc năng lực xử lý của nguồn.
- Có thể tăng tốc refresh.

Nhưng điều đó cũng có nghĩa việc chọn một Applied Step hoặc chạy RowCountAudit có thể yêu cầu nguồn thực hiện truy vấn. Khi nguồn tính phí theo bytes processed hoặc query job, việc kiểm tra lặp cần được kiểm soát.

### 11.2. View Native Query

Một số connector cho phép nhấp phải Applied Step và chọn **View Native Query** để xem truy vấn được đẩy xuống nguồn. Nếu tùy chọn bị mờ, có thể bước hiện tại không hỗ trợ xem native query, folding đã bị ngắt hoặc connector không cung cấp chức năng này. Không nên kết luận chỉ từ trạng thái menu; cần xem query plan hoặc công cụ chẩn đoán phù hợp.

### 11.3. Preview có thể chỉ hiển thị một phần dữ liệu

Power Query Editor thường dùng preview và cache để giúp thao tác nhanh. Với nguồn lớn, preview có thể giới hạn số dòng được tải hoặc thống kê profiling dựa trên một mẫu. Vì vậy:

- Một dòng không xuất hiện trong preview chưa chứng minh dòng đó không có trong nguồn.
- Số dòng preview có thể khác số dòng toàn bộ query.
- RowCountAudit có thể đánh giá nhiều dữ liệu hơn preview và mất thời gian hơn.
- Nguồn thay đổi trong lúc kiểm tra có thể khiến các lần preview không cùng snapshot.

Khi đối soát chính thức, hãy chốt **thời điểm/snapshot nguồn**, dùng phép đếm đầy đủ phù hợp và lưu kết quả cùng phạm vi lọc.

### 11.4. Không thêm Table.Buffer chỉ để “làm cho số dòng đúng”

Table.Buffer có thể buộc dữ liệu được đọc vào bộ nhớ trong một số tình huống và ảnh hưởng query folding. Nó không sửa điều kiện lọc sai, khóa trùng hoặc quan hệ Merge không đúng. Chỉ dùng khi hiểu rõ tác động hiệu năng và ngữ nghĩa; không thêm tùy tiện vào mọi bước để chữa một con số bất thường.

## 12. Quy trình điều tra khi số dòng thay đổi ngoài dự kiến

Khi số dòng cuối khác kỳ vọng, làm theo trình tự:

1. **Chốt nguồn:** xác định file/table/query nguồn, thời điểm snapshot và số dòng nguồn.
2. **Đọc Applied Steps từ trên xuống:** ghi số dòng tại từng bước, tìm bước đầu tiên khác biệt.
3. **Đọc M expression:** xác định điều kiện lọc, khóa nối, cột được loại hoặc phép nhóm.
4. **Tách nhánh ngoại lệ:** truy ngược các dòng bị lọc, lỗi, duplicate hoặc không khớp.
5. **Kiểm tra khóa:** xác nhận khóa duy nhất ở đúng phía của Merge và đúng độ hạt.
6. **So sánh tổng tiền/số lượng:** số dòng thay đổi có làm mất hoặc nhân giá trị cộng được không?
7. **Kiểm tra query folding/preview:** xác định phép đếm có đầy đủ và có cùng snapshot không.
8. **Sửa nguyên nhân ở bước phù hợp:** không chỉnh tay số dòng hoặc tổng cuối.
9. **Refresh lại và đối soát:** kiểm tra lại toàn bộ mốc trước/sau và ghi kết quả.

### 12.1. Bảng điều tra mẫu

| Phát hiện | Bước đầu tiên | Câu hỏi tiếp theo |
|---|---|---|
| 12 → 11 | FilteredRows | Dòng nào bị lọc? Trạng thái có đúng không? |
| 11 → 10 | RemovedDuplicates | LineID có thực sự trùng? Payload có giống không? |
| 10 → 13 | ExpandedProduct (trong tình huống danh mục lỗi) | ProductID nào khớp nhiều dòng? |
| 10 → 9 | FilteredMatchedProduct | Có mã sản phẩm không ánh xạ? Giá trị bị loại có cần giữ trong tổng? |
| 9 → 4 | GroupedRows | Số nhóm có đúng theo dimension? Tổng tiền có bảo toàn? |

## 13. Bài thực hành có đáp án

Dùng bộ dữ liệu 12 dòng ở mục 3 và danh mục bốn sản phẩm. Các trường tiền dùng VND; độ hạt nguồn là **một dòng sản phẩm trong một đơn hàng**. Không cộng dồn các tình huống phụ vào bộ dữ liệu gốc.

### Yêu cầu

1. Dự đoán số dòng sau Source, PromotedHeaders, ChangedType, FilteredRows và RemovedDuplicates.
2. Giải thích tại sao lọc COMPLETED làm giảm một dòng, còn Remove Duplicates làm giảm thêm một dòng.
3. Nếu dùng Left Outer Merge với danh mục có P01–P04, số dòng trước và sau Expand là bao nhiêu? P99 được xử lý như thế nào?
4. Nếu đổi JoinKind thành Inner, số dòng tại bước Merge sẽ còn bao nhiêu?
5. Nếu danh mục có hai dòng P03, dự đoán số dòng sau Expand và giải thích nguy cơ đối với tổng tiền.
6. Tính tổng NetSalesVND sau khi loại CANCELLED, bản sao L008 và P99 không ánh xạ. Tính tổng theo bốn Category.
7. Sau ChangedType, số dòng vẫn là 12 nhưng Quantity có giá trị lỗi. Bước nào có thể làm số dòng giảm và cần kiểm tra điều gì?
8. Vì sao không thể dùng riêng số dòng trong preview hoặc Column Quality mặc định để chứng minh toàn bộ nguồn đã được kiểm tra?

### Đáp án tự đối chiếu

**1. Số dòng:**

| Bước | Số dòng |
|---|---:|
| Source | 13 (gồm một hàng tiêu đề) |
| PromotedHeaders | 12 |
| ChangedType | 12 |
| FilteredRows | 11 |
| RemovedDuplicates | 10 |

**2. Lý do:** L010 có Status = CANCELLED nên bị loại ở FilteredRows. Hai dòng L008 giống hệt nhau, cùng LineID, nên Remove Duplicates theo LineID loại một bản sao. Các dòng khác cùng OrderID vẫn có thể là các dòng hàng hợp lệ.

**3. Left Outer:** MergedQueries có **10 dòng**, ExpandedProduct có **10 dòng** khi ProductID phía danh mục duy nhất. P99 không khớp nên ProductName và Category là null; dòng giao dịch vẫn được giữ cho tới khi có bước lọc riêng.

**4. Inner Join:** P99 không có bản ghi tương ứng nên bị loại ngay tại Merge; kết quả còn **9 dòng**. Expand danh mục duy nhất vẫn giữ 9 dòng.

**5. Hai P03:** Có ba dòng fact P03. Khi Expand, mỗi dòng khớp hai bản ghi danh mục, nên tăng thêm ba dòng: **10 → 13**. Tiền của ba dòng P03 có thể bị lặp khi tổng hợp.

**6. Tổng tiền:** Sau lọc trạng thái, khử bản sao và loại P99 còn 9 dòng, tổng **2.260.000 VND**:

- Gia dụng: **570.000 VND**.
- Điện tử: **450.000 VND**.
- Phụ kiện: **840.000 VND**.
- Thời trang: **400.000 VND**.

Tổng bốn nhóm = **2.260.000 VND**.

**7. Lỗi kiểu:** ChangedType có thể vẫn giữ 12 dòng nhưng đánh dấu Error ở Quantity. Nếu có bước Remove Errors hoặc Filter Rows loại lỗi/null thì số dòng mới giảm. Cần truy ngược LineID, xác định dữ liệu nguồn và sửa kiểu/giá trị theo quy tắc, không thay lỗi bằng 0 tùy tiện.

**8. Preview và profiling:** Preview có thể chỉ lấy một phần dữ liệu; Column Quality có thể mặc định dựa trên top 1.000 rows. Muốn chứng minh toàn bộ dữ liệu, cần phép đếm/kiểm tra đầy đủ, cùng snapshot và ghi rõ phạm vi.

## 14. Checklist trước khi công bố query

- [ ] Đã xác nhận độ hạt và số dòng nguồn tại một thời điểm cụ thể.
- [ ] Đã đọc toàn bộ Applied Steps và ghi số dòng ở các mốc quan trọng.
- [ ] Đã xác định bước đầu tiên làm số dòng thay đổi ngoài dự kiến.
- [ ] Điều kiện Filter Rows phù hợp trạng thái và định nghĩa KPI.
- [ ] Khóa dùng trong Remove Duplicates là khóa đúng độ hạt.
- [ ] Duplicate có payload khác nhau được đưa vào xử lý ngoại lệ, không xóa tùy ý.
- [ ] Kiểu dữ liệu và Error/Null/0 được phân biệt rõ.
- [ ] Khóa phía bảng tra cứu được kiểm tra duy nhất trước Merge/Expand.
- [ ] Đã xác nhận JoinKind và tác động của unmatched rows.
- [ ] Số dòng sau Expand không bị nhân ngoài ý muốn.
- [ ] Group By có số nhóm đúng và bảo toàn tổng tiền/số lượng theo quy tắc.
- [ ] Các dòng bị loại được truy ngược bằng khóa và có lý do.
- [ ] Số dòng preview không bị dùng thay cho số dòng toàn bộ nguồn.
- [ ] RowCountAudit được chạy có kiểm soát, không tạo truy vấn tốn kém không cần thiết.
- [ ] Query folding và billing impact được cân nhắc với nguồn dữ liệu lớn.
- [ ] Sau refresh đã đối soát số dòng, tổng tiền và ngoại lệ với nguồn.

**Kết luận:** Applied Steps là điểm bắt đầu để tìm nơi số dòng thay đổi trong Power Query. Cách kiểm tra đáng tin cậy là **đếm theo từng bước, đọc biểu thức M, truy ngược các dòng bị tác động và đối soát cả số dòng lẫn tổng giá trị**. Đặc biệt, hãy kiểm tra kỹ Filter, Remove Duplicates, Merge và Expand: chúng có thể loại dòng hoặc nhân dòng theo những cách rất khác nhau. Khi hiểu đúng độ hạt, khóa và ngữ nghĩa từng phép biến đổi, người làm BI có thể giải thích mọi thay đổi dữ liệu sau refresh thay vì chỉ nhìn vào kết quả cuối.
