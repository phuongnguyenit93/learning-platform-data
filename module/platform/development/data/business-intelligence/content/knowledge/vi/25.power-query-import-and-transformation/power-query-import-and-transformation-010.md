# Phân biệt Append để thêm dòng với Merge để ghép thuộc tính theo khóa

Khi nhận báo cáo bán hàng từ nhiều tháng, nhóm BI thường cần gom các giao dịch vào một bảng duy nhất. Khi cần bổ sung tên sản phẩm, nhóm hàng hoặc phân khúc vào từng giao dịch, nhóm lại cần tra cứu theo mã sản phẩm. Hai thao tác này đều có trong Power Query nhưng giải quyết hai bài toán khác nhau: **Append thêm các dòng từ nhiều bảng có cấu trúc tương thích**, còn **Merge ghép các bảng dựa trên một hoặc nhiều khóa**.

Chọn nhầm thao tác có thể làm sai grain của dữ liệu. Nếu dùng Merge để gom hai tháng, dữ liệu có thể bị nhân bản do khóa không duy nhất. Nếu dùng Append để ghép tên sản phẩm, các thuộc tính không được tra cứu theo ProductID mà chỉ được xếp thành các dòng mới. Trong **BUSINESS_INTELLIGENCE**, cần phân biệt rõ hai thao tác để xây dựng bảng fact, dimension và báo cáo có thể đối soát.

Bài thuộc chương **Nhập và biến đổi với Power Query**. Ví dụ dùng hai bảng bán hàng tháng 11 và tháng 12, sau đó ghép bảng giao dịch với danh mục sản phẩm. Tất cả giao dịch, mã và số tiền dưới đây là dữ liệu **giả định để học tập**, đơn vị tiền là VND.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa Append và Merge theo grain và mục đích dữ liệu.
2. Chuẩn hóa kiểu dữ liệu và tên cột trước khi Append nhiều bảng.
3. Dùng Append Queries để thêm dòng từ hai hoặc nhiều nguồn.
4. Dùng Merge Queries để nối thuộc tính theo một hoặc nhiều khóa.
5. Chọn đúng loại Join: Left Outer, Right Outer, Full Outer, Inner, Left Anti và Right Anti.
6. Kiểm tra khóa duy nhất, bản ghi không khớp và nguy cơ nhân bản dòng khi Merge.
7. Viết và đọc các biểu thức M cơ bản với Table.Combine, Table.NestedJoin và Table.ExpandTableColumn.
8. Đối soát số dòng, số khóa, số lượng và tổng tiền trước/sau biến đổi.
9. Quyết định khi nào nên Merge trong Power Query và khi nào nên giữ quan hệ giữa fact và dimension trong mô hình dữ liệu.

## 1. Chọn thao tác theo câu hỏi dữ liệu

### 1.1. Append trả lời câu hỏi “thêm những dòng nào?”

Append xếp các dòng của nhiều bảng theo chiều dọc. Ví dụ:

- Bảng Sales_Nov chứa giao dịch tháng 11.
- Bảng Sales_Dec chứa giao dịch tháng 12.
- Append tạo bảng Sales_All có toàn bộ giao dịch của cả hai tháng.

Mỗi dòng vẫn đại diện cho **một giao dịch**. Nếu bảng tháng có cùng schema, kết quả là tập giao dịch hợp nhất theo chiều dọc.

### 1.2. Merge trả lời câu hỏi “bổ sung thuộc tính nào cho dòng này?”

Merge tìm các dòng có khóa khớp giữa hai bảng rồi ghép kết quả vào từng dòng của bảng chính. Ví dụ:

- Sales_All có ProductID.
- Products có ProductID, ProductName và Category.
- Merge theo ProductID để bổ sung ProductName và Category vào từng giao dịch.

Bảng giao dịch vẫn có grain một dòng cho một giao dịch nếu ProductID là khóa duy nhất ở bảng Products. Nếu Products có hai dòng cùng ProductID, một giao dịch có thể khớp hai dòng và bị nhân lên sau khi mở rộng kết quả.

### 1.3. Bảng so sánh

| Tiêu chí | Append | Merge |
|---|---|---|
| Mục đích | Thêm dòng từ các bảng | Ghép thuộc tính theo khóa |
| Hướng thao tác | Theo chiều dọc | Ghép ngang qua quan hệ khớp |
| Điều kiện chính | Các bảng có cấu trúc tương thích | Có một hoặc nhiều cột khóa tương ứng |
| Kết quả | Một bảng có nhiều dòng hơn | Bảng chính có thêm cột chứa kết quả ghép |
| Khóa duy nhất | Không bắt buộc để Append | Cần kiểm cardinality của khóa để tránh nhân bản |
| Ví dụ | Gộp doanh số nhiều tháng | Bổ sung tên sản phẩm vào giao dịch |
| Rủi ro thường gặp | Cột sai tên/kiểu, thiếu cột, nạp trùng batch | Khóa trùng, không khớp, sai kiểu hoặc ghép sai trường |

Có thể nhớ bằng hai hình dung:

- **Append:** đặt các bảng cùng loại nối tiếp nhau.
- **Merge:** tra một bảng khác để bổ sung thông tin cho từng dòng.

## 2. Bộ dữ liệu bán hàng thực hành

### 2.1. Bảng Sales_Nov

Tạo query hoặc bảng nguồn **Sales_Nov** với các cột:

| TxnID | OrderDate | ProductID | Quantity | NetAmountVND |
|---|---|---|---:|---:|
| **N001** | 02/11/2026 | P01 | 2 | **200.000** |
| **N002** | 03/11/2026 | P02 | 1 | **300.000** |
| **N003** | 05/11/2026 | P01 | 3 | **300.000** |
| **N004** | 07/11/2026 | P99 | 1 | **150.000** |

Bảng tháng 11 có **4 dòng**, **7 đơn vị sản phẩm** và tổng NetAmountVND **950.000 VND**.

### 2.2. Bảng Sales_Dec

Bảng **Sales_Dec** có cùng năm cột, cùng ý nghĩa:

| TxnID | OrderDate | ProductID | Quantity | NetAmountVND |
|---|---|---|---:|---:|
| **D001** | 01/12/2026 | P02 | 2 | **600.000** |
| **D002** | 03/12/2026 | P03 | 1 | **250.000** |
| **D003** | 05/12/2026 | P03 | 2 | **500.000** |

Bảng tháng 12 có **3 dòng**, **5 đơn vị sản phẩm** và tổng NetAmountVND **1.350.000 VND**.

### 2.3. Bảng Products

Tạo bảng danh mục **Products**:

| ProductID | ProductName | Category |
|---|---|---|
| **P01** | Chuột không dây | Accessories |
| **P02** | Màn hình 24 inch | Display |
| **P03** | Giá đỡ laptop | Accessories |
| **P04** | Bàn phím | Accessories |

Products có **4 dòng** và ProductID được kỳ vọng là duy nhất. Mã P04 hiện chưa xuất hiện trong giao dịch. Mã P99 xuất hiện trong giao dịch N004 nhưng chưa có trong danh mục sản phẩm. Hai tình huống này sẽ giúp kiểm thử các kiểu Join.

### 2.4. Kết quả chuẩn trước khi biến đổi

| Chỉ tiêu | Kết quả |
|---|---:|
| Dòng Sales_Nov | **4** |
| Dòng Sales_Dec | **3** |
| Dòng sau Append | **7** |
| TxnID duy nhất | **7** |
| Tổng Quantity | **12** |
| Tổng tháng 11 | **950.000 VND** |
| Tổng tháng 12 | **1.350.000 VND** |
| Tổng hai tháng | **2.300.000 VND** |

Bảng Products có 4 khóa duy nhất; giao dịch có 4 ProductID khác nhau: P01, P02, P03 và P99. Có **6 giao dịch khớp danh mục** và **1 giao dịch không tìm thấy ProductID**.

## 3. Chuẩn hóa trước khi Append

### 3.1. Kiểm tra schema của từng nguồn

Trước khi Append, xác nhận cả hai bảng có:

- Cùng tên cột: TxnID, OrderDate, ProductID, Quantity, NetAmountVND.
- Cùng ý nghĩa và grain: một dòng là một giao dịch.
- Cùng kiểu dữ liệu tương ứng.
- Cùng quy tắc đơn vị: NetAmountVND là VND.
- Cùng quy ước mã: ProductID và TxnID là văn bản.

Không dựa vào thứ tự cột để đoán ý nghĩa. Power Query Append ghép theo **tên cột**; nếu một nguồn gọi NetAmountVND, nguồn khác gọi Amount, kết quả có thể tạo hai cột riêng thay vì tự hiểu chúng là cùng một measure.

### 3.2. Kiểu dữ liệu đề xuất

| Cột | Kiểu Power Query | Lý do |
|---|---|---|
| TxnID | Text | Mã định danh, không dùng phép tính số |
| OrderDate | Date | Lọc và nhóm theo ngày/tháng |
| ProductID | Text | Giữ mã và số 0 đầu nếu có |
| Quantity | Whole Number | Số lượng đơn vị |
| NetAmountVND | Whole Number hoặc Decimal Number | Giá trị tiền VND theo độ chính xác nguồn |

Với mã như 00125, chuyển sang Number sẽ làm mất số 0 đầu. Với ngày, không để một bảng là Date còn bảng kia là Text. Với tiền, không gắn chuỗi “VND” vào giá trị số.

### 3.3. Chuẩn hóa tên cột

Nếu một nguồn có header AmountVND còn nguồn kia là NetAmountVND, xác định chúng có cùng định nghĩa không. Nếu cùng là tiền thuần sau chiết khấu, đổi tên một cột để thống nhất. Nếu một cột là tiền trước chiết khấu và cột kia là tiền sau chiết khấu, không gộp chúng vào một cột chỉ vì muốn Append chạy được.

Đổi tên cột chỉ hợp lệ khi **ngữ nghĩa và đơn vị** tương đương. Nếu định nghĩa khác nhau, cần giữ hai trường hoặc chuẩn hóa bằng quy tắc được chủ chỉ số phê duyệt.

### 3.4. Các kiểm tra trước khi nối

- Đếm dòng từng bảng.
- Kiểm TxnID rỗng và trùng trong mỗi bảng.
- Kiểm ngày hợp lệ.
- Kiểm Quantity và NetAmountVND là số.
- Kiểm danh mục ProductID và Status nếu có.
- Kiểm kỳ báo cáo của nguồn không bị chồng lấn ngoài dự kiến.

Nếu tháng 11 và tháng 12 có một giao dịch được xuất ở cả hai file, Append vẫn giữ cả hai dòng. Cần kiểm khóa sau Append và xác định quy tắc xử lý bản ghi trùng.

## 4. Thực hiện Append trong Power Query

### 4.1. Append Queries as New

Trong Power Query Editor của Excel hoặc Power BI Desktop:

1. Nạp Sales_Nov và Sales_Dec thành hai query riêng.
2. Mở **Home → Append Queries → Append Queries as New**.
3. Chọn **Two tables** nếu chỉ có hai nguồn.
4. Chọn Sales_Nov và Sales_Dec.
5. Xác nhận để tạo query mới.
6. Đổi tên query mới thành **Sales_All**.
7. Kiểm tra số dòng, header, kiểu dữ liệu và tổng tiền.

Dùng Append as New giúp giữ nguyên hai query nguồn và tạo query kết quả riêng. Khi đã có quy trình ổn định, có thể dùng Append Queries để nối vào query hiện tại; tuy nhiên cần hiểu query nào đang được thay đổi và các bước downstream phụ thuộc vào nó.

### 4.2. Append nhiều hơn hai bảng

Nếu có Sales_Jan, Sales_Feb, Sales_Mar và các bảng tháng khác, chọn **Three or more tables** rồi đưa các query cần nối vào danh sách.

Với dữ liệu được lưu thành nhiều file cùng cấu trúc trong một thư mục, có thể dùng **Get Data → From Folder → Combine & Transform**. Power Query tạo quy trình lấy và biến đổi file mẫu, sau đó áp dụng cho các file cùng cấu trúc.

Khi dùng Folder Combine, phải kiểm:

- File tạm, file archive hoặc file trùng có bị nạp vào không.
- File ẩn hoặc file không đúng định dạng có bị loại không.
- Tên sheet/table trong các file có thống nhất không.
- File mới có cùng header và kiểu dữ liệu không.
- Quy trình sample file có xử lý đúng cột phát sinh hay thiếu cột không.

### 4.3. Append ghép theo tên cột

Append không phải phép nối theo vị trí cột. Power Query dùng tên cột để căn chỉnh. Ví dụ:

- Sales_Nov: TxnID, OrderDate, ProductID, Quantity, NetAmountVND.
- Sales_Dec: ProductID, TxnID, OrderDate, NetAmountVND, Quantity.

Nếu tên cột đúng và ý nghĩa đúng, các giá trị vẫn được đưa vào đúng trường sau Append.

Nếu Sales_Dec thiếu cột Quantity, kết quả sẽ có cột Quantity và các dòng tháng 12 có giá trị null ở trường này. Nếu có cột Region chỉ ở Sales_Dec, bảng kết quả sẽ có thêm Region; các dòng Sales_Nov không có giá trị cho cột đó.

Điều này giúp xử lý schema khác nhau nhưng cũng có thể che giấu lỗi nguồn. Luôn kiểm danh sách cột và số null mới phát sinh sau Append.

### 4.4. M code minh họa cho Append

Khi hai query Sales_Nov và Sales_Dec đã tồn tại, biểu thức M có thể viết:

~~~powerquery
let
    November = Sales_Nov,
    December = Sales_Dec,
    Combined = Table.Combine({November, December}),
    Typed = Table.TransformColumnTypes(
        Combined,
        {
            {"TxnID", type text},
            {"OrderDate", type date},
            {"ProductID", type text},
            {"Quantity", Int64.Type},
            {"NetAmountVND", Int64.Type}
        },
        "vi-VN"
    )
in
    Typed
~~~

Giải thích:

- Table.Combine nhận danh sách bảng và xếp các dòng vào một bảng.
- Table.TransformColumnTypes chuẩn hóa kiểu sau khi kết hợp.
- Int64.Type phù hợp với số nguyên trong ví dụ; nếu nguồn có phần thập phân, chọn kiểu Decimal Number thích hợp.
- Tham số locale giúp Power Query diễn giải các giá trị văn bản cần chuyển đổi theo vùng đã chọn; tốt nhất vẫn nên nhập ngày và số đúng kiểu từ đầu.

Append không tự kiểm tra tính duy nhất của TxnID và không tự loại giao dịch trùng.

## 5. Kiểm tra kết quả Append

### 5.1. Đối chiếu số dòng

\[
Rows_{All}=Rows_{Nov}+Rows_{Dec}
\]

\[
7=4+3
\]

Trong Power Query, có thể dùng các chỉ tiêu:

~~~powerquery
Table.RowCount(Sales_Nov)
~~~

~~~powerquery
Table.RowCount(Sales_Dec)
~~~

~~~powerquery
Table.RowCount(Sales_All)
~~~

Kết quả phải lần lượt là **4**, **3** và **7**. Nếu kết quả không khớp, kiểm nguồn, filter, lỗi chuyển kiểu hoặc query đã bỏ dòng ở bước trước Append.

### 5.2. Kiểm khóa giao dịch

TxnID là khóa nghiệp vụ của bảng fact. Sau Append, kiểm:

- TxnID không rỗng.
- Số dòng bằng số TxnID duy nhất.
- Không có mã giao dịch xuất hiện ở cả hai file.
- Nếu trùng, xác định đó là giao dịch bị xuất lặp hay một trường hợp hợp lệ theo nghiệp vụ.

Có thể nhóm theo TxnID để tìm mã lặp:

~~~powerquery
let
    Grouped = Table.Group(
        Sales_All,
        {"TxnID"},
        {{"RowCount", each Table.RowCount(_), Int64.Type}}
    ),
    Duplicates = Table.SelectRows(Grouped, each [RowCount] > 1)
in
    Duplicates
~~~

Với bộ dữ liệu sạch, Duplicates phải rỗng. Không xóa trùng tự động nếu chưa có quy tắc chọn bản ghi giữ lại, ví dụ bản cập nhật mới nhất theo SourceUpdatedAt.

### 5.3. Đối chiếu tổng tiền và số lượng

| Kiểm tra | Kết quả mong đợi |
|---|---:|
| Sum Quantity tháng 11 | **7** |
| Sum Quantity tháng 12 | **5** |
| Sum Quantity sau Append | **12** |
| Sum NetAmountVND tháng 11 | **950.000 VND** |
| Sum NetAmountVND tháng 12 | **1.350.000 VND** |
| Sum NetAmountVND sau Append | **2.300.000 VND** |

Tổng sau Append phải bằng tổng hai nguồn ở cùng điều kiện. Nếu một nguồn có filter Status hoặc loại bỏ dòng trước khi Append, phép đối chiếu phải phản ánh đúng filter đó; không so tổng khác phạm vi rồi kết luận Append sai.

### 5.4. Tạo cột SourcePeriod nếu cần truy vết

Có thể thêm cột SourcePeriod vào từng query nguồn trước Append:

- Sales_Nov: SourcePeriod = 2026-11.
- Sales_Dec: SourcePeriod = 2026-12.

Sau đó Append giữ lại cột này để người kiểm tra biết mỗi dòng đến từ batch nào. Cột nguồn rất hữu ích khi cần truy ngược một giao dịch bị sai hoặc kiểm tra một file tháng cụ thể.

Không dùng tên file làm khóa giao dịch. SourcePeriod chỉ là thuộc tính nguồn; TxnID vẫn là khóa của từng giao dịch.

## 6. Hiểu Merge và các loại Join

### 6.1. Merge Queries

Trong Power Query Editor:

1. Chọn query chính **Sales_All**.
2. Chọn **Home → Merge Queries** hoặc **Merge Queries as New**.
3. Chọn bảng thứ hai là **Products**.
4. Chọn cột ProductID ở bảng Sales_All.
5. Chọn cột ProductID ở bảng Products.
6. Chọn loại Join phù hợp.
7. Xác nhận để tạo cột lồng chứa các dòng khớp.
8. Nhấn nút **Expand** ở tiêu đề cột lồng, chọn ProductName và Category.
9. Đổi tên cột nếu cần và kiểm số dòng sau khi Expand.

Merge as New tạo query kết quả riêng, giúp giữ query Sales_All và Products làm nguồn độc lập.

### 6.2. Các loại Join

Giả sử Sales_All là bảng bên trái, Products là bảng bên phải:

| Join | Giữ lại những gì? | Tác dụng trong ví dụ |
|---|---|---|
| **Left Outer** | Tất cả dòng bên trái và các dòng khớp bên phải | Giữ cả giao dịch P99, thuộc tính sản phẩm null |
| **Right Outer** | Tất cả dòng bên phải và các dòng khớp bên trái | Giữ cả sản phẩm P04 chưa có giao dịch |
| **Full Outer** | Tất cả dòng của cả hai bảng | Thấy cả P99 chưa có danh mục và P04 chưa bán |
| **Inner** | Chỉ các dòng có khóa khớp ở cả hai bảng | Loại giao dịch P99 và sản phẩm không bán |
| **Left Anti** | Dòng bên trái không có khóa khớp bên phải | Tìm giao dịch thiếu trong danh mục sản phẩm |
| **Right Anti** | Dòng bên phải không có khóa khớp bên trái | Tìm sản phẩm chưa xuất hiện trong giao dịch |

Left Outer thường phù hợp khi cần giữ đầy đủ giao dịch và chỉ bổ sung thuộc tính nếu tìm được. Inner có thể làm mất giao dịch không khớp, nên phải kiểm trước khi dùng cho báo cáo doanh thu.

### 6.3. Khóa ghép nhiều cột

Merge có thể dùng nhiều cột làm khóa, ví dụ:

- CountryCode + CustomerID.
- CompanyCode + AccountCode.
- StoreID + ProductID.
- OrderID + OrderLineNumber.

Khi dùng nhiều khóa, chọn các cột ở cùng thứ tự tương ứng trong hai bảng. Chỉ ghép bằng ProductID nếu mã sản phẩm có ý nghĩa duy nhất trên toàn hệ thống. Nếu mã chỉ duy nhất trong từng cửa hàng hoặc từng công ty, phải ghép thêm StoreID/CompanyCode.

Không dùng tên sản phẩm làm khóa chính nếu có ProductID ổn định. Tên có thể thay đổi, viết khác nhau hoặc trùng giữa nhiều sản phẩm.

## 7. Thực hiện Merge Sales_All với Products

### 7.1. Dùng Left Outer để giữ toàn bộ giao dịch

Chọn Sales_All làm bảng trái và Products làm bảng phải. Chọn ProductID ở cả hai bảng, rồi chọn **Left Outer (all from first, matching from second)**.

Power Query tạo một cột chứa bảng con, ví dụ ProductInfo. Mỗi dòng Sales_All giữ một kết quả lồng gồm các sản phẩm khớp.

Sau khi Expand ProductInfo, chọn:

- ProductName.
- Category.

Bảng kết quả mong đợi:

| TxnID | ProductID | Quantity | NetAmountVND | ProductName | Category |
|---|---|---:|---:|---|---|
| N001 | P01 | 2 | **200.000** | Chuột không dây | Accessories |
| N002 | P02 | 1 | **300.000** | Màn hình 24 inch | Display |
| N003 | P01 | 3 | **300.000** | Chuột không dây | Accessories |
| N004 | P99 | 1 | **150.000** | *(null)* | *(null)* |
| D001 | P02 | 2 | **600.000** | Màn hình 24 inch | Display |
| D002 | P03 | 1 | **250.000** | Giá đỡ laptop | Accessories |
| D003 | P03 | 2 | **500.000** | Giá đỡ laptop | Accessories |

Left Outer giữ **7 dòng** và tổng NetAmountVND vẫn là **2.300.000 VND**. Giao dịch N004 không bị mất; chỉ thiếu thuộc tính ProductName và Category.

### 7.2. M code minh họa cho Merge

Khi Sales_All và Products đã là các query:

~~~powerquery
let
    Merged = Table.NestedJoin(
        Sales_All,
        {"ProductID"},
        Products,
        {"ProductID"},
        "ProductInfo",
        JoinKind.LeftOuter
    ),
    Expanded = Table.ExpandTableColumn(
        Merged,
        "ProductInfo",
        {"ProductName", "Category"},
        {"ProductName", "Category"}
    )
in
    Expanded
~~~

Giải thích:

- Table.NestedJoin ghép theo ProductID.
- JoinKind.LeftOuter giữ tất cả dòng bên trái.
- Kết quả ban đầu là một cột chứa bảng lồng ProductInfo.
- Table.ExpandTableColumn lấy các trường cần dùng ra thành cột phẳng.

Không cần Expand tất cả cột của Products nếu báo cáo chỉ dùng ProductName và Category. Chọn trường tối thiểu giúp mô hình gọn và giảm nguy cơ trùng tên cột.

### 7.3. Dùng Inner khi chỉ cần giao dịch có danh mục hợp lệ

Nếu chọn Inner Join:

- N004 với P99 bị loại.
- Còn 6 giao dịch.
- Tổng NetAmountVND còn **2.150.000 VND**.

Chênh lệch **150.000 VND** là giao dịch P99 không tìm được trong Products. Nếu KPI doanh thu cần giữ toàn bộ giao dịch PAID, Inner có thể làm thiếu doanh thu. Chỉ dùng Inner khi yêu cầu nghiệp vụ thực sự chỉ xét giao dịch có ProductID hợp lệ và phần bị loại đã được báo cáo riêng.

M code cho Inner Join chỉ thay loại Join:

~~~powerquery
let
    Merged = Table.NestedJoin(
        Sales_All,
        {"ProductID"},
        Products,
        {"ProductID"},
        "ProductInfo",
        JoinKind.Inner
    ),
    Expanded = Table.ExpandTableColumn(
        Merged,
        "ProductInfo",
        {"ProductName", "Category"},
        {"ProductName", "Category"}
    )
in
    Expanded
~~~

### 7.4. M code tìm giao dịch không khớp

Dùng Left Anti để tạo query **UnmatchedSales**:

~~~powerquery
let
    Unmatched = Table.NestedJoin(
        Sales_All,
        {"ProductID"},
        Products,
        {"ProductID"},
        "ProductMatch",
        JoinKind.LeftAnti
    )
in
    Unmatched
~~~

Kết quả mong đợi là một dòng N004 với ProductID P99 và NetAmountVND **150.000 VND**.

Dùng Right Anti để tìm sản phẩm chưa bán:

~~~powerquery
let
    UnusedProducts = Table.NestedJoin(
        Sales_All,
        {"ProductID"},
        Products,
        {"ProductID"},
        "SalesMatch",
        JoinKind.RightAnti
    )
in
    UnusedProducts
~~~

Kết quả mong đợi là P04 — Bàn phím. Hai anti join giúp kiểm soát cả phía giao dịch và phía danh mục.

## 8. Kiểm tra cardinality trước và sau Merge

### 8.1. Khóa phía tra cứu phải duy nhất khi kỳ vọng một-một hoặc nhiều-một

Trong ví dụ, mỗi giao dịch có một ProductID; mỗi ProductID chỉ có một dòng trong Products. Quan hệ mong đợi là:

**Nhiều giao dịch → Một sản phẩm.**

Đây là quan hệ many-to-one từ Sales_All sang Products. Khi Expand, một giao dịch phải tạo đúng một dòng kết quả.

Nếu bảng Products có hai dòng P02, mỗi giao dịch P02 có thể khớp cả hai dòng. Khi Expand:

- N002 xuất hiện hai lần.
- D001 xuất hiện hai lần.
- Tổng số dòng tăng từ **7 lên 9**.
- Tổng tiền có thể tăng từ **2.300.000 lên 3.200.000 VND**.

Phần tăng thêm **900.000 VND** chính là hai giao dịch P02 bị nhân bản một lần nữa (300.000 + 600.000). Đây là lỗi cardinality, không phải lỗi phép cộng.

### 8.2. Tìm khóa trùng ở Products

Dùng Group By trên ProductID và đếm dòng:

~~~powerquery
let
    Grouped = Table.Group(
        Products,
        {"ProductID"},
        {{"RowCount", each Table.RowCount(_), Int64.Type}}
    ),
    Duplicates = Table.SelectRows(Grouped, each [RowCount] > 1)
in
    Duplicates
~~~

Với bộ danh mục sạch, kết quả phải rỗng.

Nếu có khóa trùng, xác định:

- Hai dòng có thực sự là hai phiên bản lịch sử hay không?
- Có cột EffectiveFrom/EffectiveTo để xác định phiên bản hiệu lực không?
- Có phải cần thêm khóa như CompanyCode hoặc StoreID không?
- Có thể chọn một dòng chuẩn theo quy tắc được chủ dữ liệu phê duyệt không?

Không dùng Remove Duplicates tùy tiện nếu các dòng trùng ProductID có thuộc tính khác nhau. Việc giữ dòng đầu tiên có thể làm mất thông tin hoặc gán sai danh mục.

### 8.3. Tìm giao dịch không có khóa tra cứu

Kiểm ProductID rỗng trước Merge. Mã rỗng không phải là một khóa hợp lệ để ghép thuộc tính. Có thể tạo query lỗi riêng để người sở hữu nguồn xử lý.

Trong ví dụ, P99 không rỗng nhưng không tồn tại trong Products. Đây là trường hợp **unmatched key** khác với **missing key**:

- Missing key: ProductID trống hoặc null.
- Unmatched key: ProductID có giá trị nhưng không tìm thấy ở bảng tra cứu.

Hai trường hợp cần mã lỗi và người xử lý khác nhau.

### 8.4. Chuẩn hóa khóa ở hai phía

Nếu một bên ProductID là số, bên kia là Text, hoặc có khoảng trắng đầu/cuối, khóa có thể không khớp dù nhìn bằng mắt giống nhau.

Trước Merge:

- Chuyển cả hai ProductID về Text.
- Dùng Trim để bỏ khoảng trắng đầu/cuối khi chính sách mã cho phép.
- Chuẩn hóa chữ hoa/thường nếu mã không phân biệt hoa thường.
- Giữ số 0 đầu của mã.
- Không xóa ký tự có ý nghĩa trong mã.

Không chuẩn hóa bằng cách loại mọi ký tự đặc biệt nếu những ký tự đó là một phần của mã sản phẩm hợp lệ.

## 9. So sánh kết quả các kiểu Join trên bộ mẫu

### 9.1. Bảng tổng hợp kết quả

| Join | Số dòng sau Expand | NetAmountVND có giao dịch | Dòng không có giao dịch/danh mục |
|---|---:|---:|---|
| Left Outer | **7** | **2.300.000** | P99 thiếu danh mục |
| Inner | **6** | **2.150.000** | P99 bị loại; P04 không xuất hiện |
| Left Anti | **1** | **150.000** | N004/P99 |
| Right Anti | **1** | Không có giao dịch | P04 chưa bán |
| Right Outer | **7** | **2.150.000** | P04 được giữ, P99 không được giữ |
| Full Outer | **8** | **2.150.000** trong các dòng có giao dịch | P99 thiếu danh mục và P04 chưa bán |

Với Right Outer và Full Outer, dòng sản phẩm P04 có các trường giao dịch null. Khi tính doanh thu, chỉ cộng NetAmountVND của các dòng giao dịch, không coi dòng danh mục không bán là giao dịch có số tiền 0 theo nghĩa nghiệp vụ.

### 9.2. Vì sao tổng Full Outer không bằng tổng Append?

Full Outer giữ các dòng của cả hai bảng. Nhưng Products là danh mục, không phải bảng giao dịch; P04 không có NetAmountVND. Tổng giao dịch được giữ vẫn là 2.300.000 VND nếu cộng tất cả giao dịch gồm N004. Tuy nhiên, bảng sau Merge có dòng P04 với trường tiền null và dòng N004 với thuộc tính sản phẩm null.

Nếu dùng Inner, N004 bị loại nên tổng giảm 150.000 VND. Nếu Products có khóa trùng, Left Outer cũng có thể làm tổng tăng. Vì vậy phải đối chiếu cả số dòng và tổng tiền, không chỉ nhìn loại Join.

### 9.3. Chọn Join theo câu hỏi nghiệp vụ

- Muốn giữ mọi giao dịch và biết sản phẩm nào thiếu danh mục: **Left Outer**.
- Muốn chỉ lấy giao dịch có ProductID hợp lệ để phân tích: **Inner**, kèm báo cáo ngoại lệ.
- Muốn tìm giao dịch thiếu mã sản phẩm trong danh mục: **Left Anti**.
- Muốn tìm sản phẩm chưa từng được bán: **Right Anti**.
- Muốn kiểm cả hai phía: **Full Outer**.

Không có một Join type đúng cho mọi báo cáo. Chọn theo mục tiêu và ghi rõ những dòng bị loại.

## 10. Append và Merge trong quy trình ETL

### 10.1. Luồng xử lý khuyến nghị

~~~mermaid
flowchart TD
    A["Sales_Nov và Sales_Dec"] --> B["Kiểm schema, kiểu, khóa"]
    B --> C["Append thành Sales_All"]
    C --> D["Kiểm số dòng, TxnID và tổng"]
    D --> E["Merge Products theo ProductID"]
    E --> F["Expand ProductName và Category"]
    F --> G["Left Anti: giao dịch thiếu danh mục"]
    F --> H["Kiểm số dòng, cardinality và tổng sau Merge"]
    G --> I["Xử lý ngoại lệ"]
    H --> J["Fact và báo cáo đã đối soát"]
~~~

### 10.2. Vì sao Append thường đi trước Merge?

Trong ví dụ, hai bảng tháng đều chứa giao dịch cùng cấu trúc. Ta Append trước để tạo một bảng fact chung, rồi Merge danh mục sản phẩm một lần cho toàn bộ giao dịch.

Cách này giúp:

- Tránh lặp cùng bước Merge cho từng file tháng.
- Dùng chung quy tắc chuẩn hóa và kiểm tra khóa.
- Có một bảng fact thống nhất cho mô hình dữ liệu.
- Đối soát toàn kỳ và từng tháng trên cùng logic.

Tuy nhiên, nếu các nguồn có schema khác nhau hoặc cần kiểm tra riêng trước khi hợp nhất, có thể chuẩn hóa và Merge ở từng nguồn trước khi Append. Thứ tự phải dựa trên thiết kế và định nghĩa grain, không phải một quy tắc cứng.

### 10.3. Tách fact và dimension khi xây dựng mô hình dữ liệu

Sau khi Append và Merge, có thể chọn:

- **FactSales:** TxnID, OrderDate, ProductID, Quantity, NetAmountVND.
- **DimProduct:** ProductID, ProductName, Category.

Nếu chỉ cần mô hình phân tích, có thể giữ hai bảng riêng và tạo relationship trong Data Model/Power BI thay vì vật lý hóa thuộc tính sản phẩm vào fact bằng Merge. Điều này giảm lặp dữ liệu và giúp dimension dùng chung cho nhiều fact.

Merge trong Power Query là bước biến đổi tạo ra cột ghép ở thời điểm refresh. Relationship trong Data Model là quan hệ logic giữa bảng, không tự sao chép ProductName vào mỗi dòng fact. Hai cách có mục đích khác nhau.

## 11. Khi nào nên dùng Merge, khi nào nên dùng Relationship?

### 11.1. Dùng Merge trong Power Query khi

- Cần bổ sung một vài thuộc tính vào bảng trước khi load.
- Cần kiểm soát unmatched rows trong cùng pipeline ETL.
- Nguồn không có mô hình quan hệ sẵn.
- Muốn chuẩn hóa mã hoặc loại bỏ các cột không cần trước khi đưa vào Data Model.
- Cần tạo một bảng phẳng cho công cụ tiêu thụ đơn giản.

### 11.2. Dùng Relationship trong Data Model khi

- Fact và dimension có grain riêng và cần duy trì riêng.
- Một dimension được dùng bởi nhiều bảng fact.
- Cần lọc, phân tích qua quan hệ trong mô hình.
- Muốn tránh lặp thuộc tính dimension trên hàng triệu dòng fact.
- Cần quản lý hướng lọc, cardinality và measures ở semantic model.

Không Merge mọi bảng chỉ để tạo một bảng phẳng lớn. Bảng phẳng có thể hữu ích cho báo cáo đơn giản, nhưng mô hình fact/dimension thường dễ bảo trì hơn khi có nhiều chỉ số và nhiều quy trình cập nhật.

## 12. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng Merge để gom các tháng | Cần khóa để ghép, có thể tạo nhiều dòng khớp không mong muốn | Dùng Append cho các bảng giao dịch cùng grain |
| Dùng Append để bổ sung ProductName | Sản phẩm trở thành dòng riêng, không gắn vào giao dịch | Merge theo ProductID |
| Header hai bảng khác nhau | Tạo cột riêng, nhiều null | Chuẩn hóa tên và ngữ nghĩa cột trước Append |
| Kiểu dữ liệu khác nhau | Lỗi chuyển kiểu hoặc khóa không khớp | Đặt kiểu dữ liệu rõ ràng ở từng nguồn |
| Append xong không kiểm TxnID | Giao dịch xuất lặp từ nhiều file | Group By TxnID và xử lý theo quy tắc |
| Dùng Inner Join khi cần giữ toàn bộ giao dịch | Dòng không khớp bị loại, doanh thu thiếu | Dùng Left Outer và báo cáo ngoại lệ |
| Products có ProductID trùng | Một giao dịch nhân thành nhiều dòng sau Expand | Kiểm khóa duy nhất phía tra cứu |
| Merge theo tên thay vì mã | Khớp sai hoặc bỏ sót do tên khác cách viết | Dùng khóa ổn định, chuẩn hóa mã |
| Khóa một bên Text, bên kia Number | Không tìm thấy bản ghi dù giá trị nhìn giống nhau | Chuẩn hóa kiểu ở hai phía |
| ProductID có khoảng trắng | Unmatched rows tăng | Trim theo quy tắc mã |
| Expand tất cả cột | Trùng tên, dư dữ liệu và mô hình phình to | Chỉ Expand trường cần dùng |
| Không kiểm sau Expand | Không nhận ra row count hoặc tổng bị nhân | So số dòng, số khóa và tổng trước/sau |
| Remove Duplicates tùy tiện | Mất bản ghi hợp lệ hoặc chọn sai phiên bản | Xác định grain và quy tắc giữ bản ghi |
| Chỉ kiểm Grand Total | Nhóm tháng/kênh có thể gán nhầm mà tổng vẫn đúng | Đối chiếu theo từng nhóm |
| Không giữ SourcePeriod | Khó truy nguồn giao dịch từ file nào | Thêm trường nguồn trước Append |
| Merge lịch sử sản phẩm mà không xét hiệu lực | Giao dịch cũ nhận tên/category hiện tại sai thời điểm | Dùng khóa phiên bản hoặc khoảng hiệu lực phù hợp |

## 13. Bài tập thực hành

Dùng ba bảng Sales_Nov, Sales_Dec và Products trong mục 2.

**Câu 1.** Giải thích vì sao gộp doanh số tháng 11 và tháng 12 cần Append, còn bổ sung ProductName vào từng giao dịch cần Merge.

**Câu 2.** Tính số dòng, số lượng và tổng tiền của Sales_Nov, Sales_Dec và Sales_All sau Append.

**Câu 3.** Nếu Sales_Dec đảo thứ tự các cột nhưng giữ nguyên header, Append có căn chỉnh theo vị trí hay tên cột? Cần kiểm gì sau thao tác?

**Câu 4.** Nếu Sales_Dec thiếu cột Quantity, kết quả Append có thể thể hiện thế nào? Vì sao phải kiểm null mới phát sinh?

**Câu 5.** Viết biểu thức M dùng Table.Combine để Append Sales_Nov và Sales_Dec, sau đó chuẩn hóa kiểu dữ liệu.

**Câu 6.** Merge Sales_All với Products theo ProductID bằng Left Outer. Có bao nhiêu dòng khớp, bao nhiêu dòng không khớp và tổng tiền sau Merge là bao nhiêu?

**Câu 7.** So sánh Left Outer với Inner trong ví dụ. Vì sao Inner làm tổng NetAmountVND giảm?

**Câu 8.** Dùng Left Anti để tìm giao dịch không có trong Products và Right Anti để tìm sản phẩm chưa có giao dịch. Kết quả là gì?

**Câu 9.** Nếu Products có hai dòng P02, điều gì xảy ra khi Expand sau Left Outer? Tính số dòng và tổng tiền sau khi nhân bản.

**Câu 10.** Nêu sự khác nhau giữa Missing ProductID và Unmatched ProductID. Cần theo dõi hai lỗi này như thế nào?

**Câu 11.** Khi có nhiều bảng fact cùng dùng Products, khi nào nên giữ DimProduct riêng và tạo relationship thay vì Merge thuộc tính vào từng fact?

**Câu 12.** Đề xuất checklist nghiệm thu một pipeline Append rồi Merge trước khi load vào mô hình BI.

### Gợi ý tự đối chiếu

1. Append xếp các dòng giao dịch cùng cấu trúc; Merge tra thuộc tính theo ProductID để ghép vào từng giao dịch.
2. Sales_Nov: 4 dòng, Quantity 7, Amount 950.000 VND. Sales_Dec: 3 dòng, Quantity 5, Amount 1.350.000 VND. Sales_All: 7 dòng, Quantity 12, Amount 2.300.000 VND.
3. Append căn theo tên cột, không theo vị trí. Kiểm header, kiểu dữ liệu, ý nghĩa cột và số null.
4. Cột Quantity vẫn có thể tồn tại trong kết quả do bảng kia có trường này; các dòng thiếu cột nhận null. Kiểm số null và quy tắc điền nếu có căn cứ.
5. Dùng Table.Combine({Sales_Nov, Sales_Dec}) rồi Table.TransformColumnTypes cho TxnID, OrderDate, ProductID, Quantity và NetAmountVND.
6. Left Outer giữ **7 dòng**, **6 dòng khớp**, **1 dòng không khớp** (N004/P99); tổng vẫn **2.300.000 VND**.
7. Inner chỉ giữ 6 giao dịch khớp, loại N004/P99 nên tổng còn **2.150.000 VND**, giảm **150.000 VND**.
8. Left Anti trả N004/P99 với 150.000 VND; Right Anti trả P04/Bàn phím chưa bán.
9. Hai giao dịch P02 bị nhân đôi: số dòng tăng **7 lên 9**, tổng tiền tăng **2.300.000 lên 3.200.000 VND**.
10. Missing là ProductID trống/null; Unmatched là mã có giá trị nhưng không tồn tại trong Products. Ghi nhận riêng, giao cho chủ dữ liệu xử lý.
11. Khi dimension được nhiều fact dùng chung, cần mô hình quan hệ và measures qua dimension; giữ grain riêng, tránh lặp thuộc tính.
12. Kiểm schema, kiểu, grain, số dòng, khóa trùng, tổng nguồn, join type, unmatched, cardinality, row count và tổng sau Expand.

### Checklist nghiệm thu Append và Merge

- [ ] Grain của từng bảng đã được mô tả rõ.
- [ ] Các nguồn Append có tên cột, ý nghĩa và kiểu dữ liệu tương thích.
- [ ] TxnID được giữ dạng Text, không rỗng và không trùng ngoài quy tắc cho phép.
- [ ] Ngày, số lượng và số tiền được chuẩn hóa kiểu dữ liệu.
- [ ] Append đúng nguồn và đúng kỳ; kiểm không nạp lặp file hoặc batch.
- [ ] Số dòng Sales_All bằng tổng số dòng các nguồn sau cùng filter.
- [ ] Tổng Quantity và NetAmountVND trước/sau Append khớp.
- [ ] Có SourcePeriod hoặc thông tin nguồn để truy vết khi cần.
- [ ] Merge dùng đúng ProductID hoặc khóa ghép đã được xác nhận.
- [ ] Kiểu dữ liệu khóa ở hai phía tương thích; mã có số 0 đầu được giữ dạng Text.
- [ ] Khóa phía Products duy nhất khi kỳ vọng quan hệ many-to-one.
- [ ] Missing key và unmatched key được kiểm riêng.
- [ ] Join type được chọn theo câu hỏi nghiệp vụ; mọi dòng bị loại được giải thích.
- [ ] Chỉ Expand các thuộc tính cần thiết.
- [ ] Số dòng và tổng tiền sau Expand được đối chiếu với trước Merge.
- [ ] Đã kiểm tình huống ProductID trùng để phát hiện nhân bản.
- [ ] Có quyết định rõ giữa Merge trong Power Query và relationship trong Data Model.
- [ ] Các ngoại lệ được ghi nhận, giao người xử lý và kiểm lại trước khi phát hành.

**Ghi nhớ:** **Append thêm dòng khi các bảng cùng loại; Merge ghép thuộc tính khi có khóa tương ứng.** Append cần kiểm schema và giao dịch trùng. Merge cần kiểm khóa, loại Join, số dòng không khớp và cardinality. Trước khi đưa dữ liệu vào mô hình BI, hãy đối chiếu số dòng, số khóa và tổng tiền ở từng bước để bảo đảm thao tác biến đổi không làm mất hoặc nhân bản giao dịch.
