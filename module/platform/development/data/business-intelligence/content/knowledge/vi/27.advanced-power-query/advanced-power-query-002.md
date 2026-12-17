# Chọn tệp mẫu và kiểm tra tác động của thay đổi trong truy vấn chuyển đổi mẫu

Khi Power Query kết hợp nhiều tệp từ một thư mục, nó cần một tệp đại diện để người thiết kế xác định cách đọc và biến đổi nội dung của từng tệp. Tệp này thường được gọi là **Sample File** hoặc tệp mẫu. Power Query dùng nó để tạo các bước trong **Transform Sample File**, rồi đóng gói các bước đó thành một hàm áp dụng cho từng tệp trong thư mục.

Vì vậy, thay đổi tệp mẫu có thể ảnh hưởng đến cách toàn bộ tệp được đọc: sheet hoặc table nào được chọn, hàng nào được dùng làm header, cột nào được giữ, kiểu dữ liệu nào được gán và cách các giá trị được chuyển đổi. Chọn nhầm mẫu có thể khiến một số tệp lỗi, thiếu cột hoặc bị bỏ sót dữ liệu mà người thiết kế không nhận ra ngay.

Trong module **BUSINESS_INTELLIGENCE**, quy trình nhập dữ liệu phải duy trì định nghĩa chỉ số, grain, khả năng truy vết và tính nhất quán giữa các kỳ. Bài thuộc chương **Power Query nâng cao** và hướng dẫn chọn tệp mẫu, hiểu các query trợ giúp do Combine Files tạo ra, đánh giá tác động của thay đổi schema và xây dựng bước chuẩn hóa có kiểm soát trước khi nạp dữ liệu.

Bộ tệp CSV dưới đây là dữ liệu **giả định để thực hành**, đơn vị tiền là VND.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của Sample File trong quy trình Combine Files từ Folder.
2. Phân biệt query nguồn thư mục, Parameter, Sample File, Transform Sample File và hàm Transform File.
3. Chọn tệp mẫu đại diện cho cấu trúc cần xử lý và kiểm tra các ngoại lệ trong thư mục.
4. Xác định những bước biến đổi phụ thuộc vào header, thứ tự cột, tên sheet/table, kiểu dữ liệu và vị trí dòng.
5. Đánh giá ảnh hưởng khi tệp mẫu hoặc các tệp nguồn thay đổi cấu trúc.
6. Chuẩn hóa các phiên bản schema khác nhau bằng M code, đồng thời báo lỗi khi thiếu trường bắt buộc.
7. Kiểm tra file ẩn, file tạm, file sai định dạng và file không thuộc phạm vi nhập.
8. Đối soát số tệp, số dòng, khóa giao dịch, tổng tiền và nguồn gốc sau Combine Files.
9. Quyết định khi nào nên thay Sample File, khi nào nên sửa hàm chuyển đổi hoặc tách luồng nhập theo phiên bản schema.

## 1. Sample File trong quy trình Combine Files

### 1.1. Vì sao Power Query cần một tệp mẫu?

Một thư mục có thể chứa hàng chục hoặc hàng trăm tệp báo cáo theo tháng. Các tệp thường có cấu trúc tương tự nhưng Power Query vẫn cần biết:

- Nội dung tệp cần đọc theo định dạng nào?
- Header nằm ở hàng nào?
- Sheet hoặc table nào cần lấy?
- Cột nào cần giữ?
- Kiểu dữ liệu nào cần gán?
- Những phép làm sạch nào phải áp dụng cho mỗi tệp?

Thay vì yêu cầu người dùng viết lại các bước cho từng tệp, Power Query cho phép tạo một bộ biến đổi từ một tệp đại diện. Sau đó, bộ biến đổi được gọi cho từng binary trong danh sách tệp của thư mục.

**Sample File là đầu vào mẫu để xây dựng và xem trước quy trình chuyển đổi.** Nó không có nghĩa là chỉ tệp mẫu được nhập vào kết quả cuối cùng. Tập tệp thực sự được kết hợp vẫn do query nguồn thư mục và các bộ lọc file quyết định.

### 1.2. Các thành phần Power Query thường tạo

Khi dùng **Get Data → From File → From Folder → Combine & Transform Data**, Power Query thường tạo một số query trợ giúp. Tên cụ thể có thể khác theo phiên bản Excel/Power BI và cách đặt tên query:

| Thành phần | Vai trò |
|---|---|
| **Folder Source query** | Liệt kê các tệp trong thư mục và lọc những tệp cần xử lý |
| **Parameter1 / Sample File parameter** | Giữ binary của tệp mẫu được chọn |
| **Sample File** | Query trả về nội dung binary của tệp mẫu |
| **Transform Sample File** | Chứa các bước biến đổi được xây dựng trên nội dung mẫu |
| **Transform File function** | Hàm áp dụng logic chuyển đổi cho binary của từng tệp |
| **Combined output query** | Gọi hàm cho từng file, mở rộng bảng con và tạo bảng kết quả |

Mỗi thành phần có nhiệm vụ riêng. Nếu chỉ sửa query kết quả mà không hiểu hàm trợ giúp, lần refresh tiếp theo có thể tái tạo lỗi từ bước chuyển đổi mẫu.

### 1.3. Luồng hoạt động

~~~mermaid
flowchart TD
    A["Folder Source"] --> B["Lọc file hợp lệ"]
    B --> C["Danh sách binary của từng file"]
    D["Sample File / Parameter"] --> E["Transform Sample File"]
    E --> F["Transform File function"]
    C --> G["Gọi Transform File cho từng binary"]
    F --> G
    G --> H["Expand các bảng con"]
    H --> I["Combined output"]
    I --> J["Kiểm schema, số dòng, khóa và tổng"]
~~~

### 1.4. Sample File ảnh hưởng đến đâu?

Sample File có thể ảnh hưởng trực tiếp đến:

- Cách chọn sheet hoặc table trong workbook.
- Bước bỏ dòng tiêu đề/phần mô tả phía trên header.
- Bước Promote Headers.
- Danh sách cột được giữ hoặc xóa.
- Bước đổi tên cột.
- Bước Changed Type.
- Các cột tùy chỉnh được tạo từ trường mẫu.
- Danh sách tên cột dùng khi Expand bảng con trong query kết quả.

Nếu các tệp trong thư mục không đồng nhất, những bước được tạo từ mẫu có thể không áp dụng được cho mọi tệp. Vì thế phải xem Sample File như một phần của **hợp đồng schema**, không phải lựa chọn ngẫu nhiên.

## 2. Bộ dữ liệu thư mục thực hành

### 2.1. Cấu trúc thư mục

Tạo thư mục giả định:

**C:/BI/SalesExports**

Trong thư mục có ba tệp:

| Tệp | Phiên bản | Cấu trúc |
|---|---|---|
| **Sales_2026-11.csv** | v1 | 5 cột chuẩn |
| **Sales_2026-12.csv** | v1 | 5 cột chuẩn |
| **Sales_2027-01.csv** | v2 | Thêm Channel, đổi tên NetAmountVND thành NetSalesVND, thứ tự cột khác |

Cả ba tệp đều là CSV UTF-8 và header nằm ở dòng đầu. Bài tập tập trung vào thay đổi tên/cột, không trộn thêm tình huống header bắt đầu ở dòng khác.

### 2.2. Hai tệp phiên bản v1

**Sales_2026-11.csv**

| TxnID | OrderDate | ProductID | Quantity | NetAmountVND |
|---|---|---|---:|---:|
| **N001** | 02/11/2026 | P01 | 2 | **200.000** |
| **N002** | 03/11/2026 | P02 | 1 | **300.000** |
| **N003** | 05/11/2026 | P01 | 3 | **300.000** |

**Sales_2026-12.csv**

| TxnID | OrderDate | ProductID | Quantity | NetAmountVND |
|---|---|---|---:|---:|
| **D001** | 01/12/2026 | P02 | 2 | **600.000** |
| **D002** | 03/12/2026 | P03 | 1 | **250.000** |

### 2.3. Tệp phiên bản v2

**Sales_2027-01.csv** có header khác:

| NetSalesVND | ProductID | Channel | TxnID | Quantity | OrderDate |
|---:|---|---|---|---:|---|
| **400.000** | P01 | WEB | J001 | 2 | 04/01/2027 |
| **500.000** | P04 | APP | J002 | 1 | 05/01/2027 |

Khác biệt so với v1:

- NetAmountVND được đổi thành NetSalesVND.
- Có thêm Channel.
- Thứ tự cột đã thay đổi.
- Các trường TxnID, OrderDate, ProductID và Quantity vẫn giữ cùng ý nghĩa.

Trong bài, **NetSalesVND và NetAmountVND được chủ dữ liệu xác nhận là cùng measure**, đều là doanh thu thuần VND. Nếu không có xác nhận ngữ nghĩa này, không được tự đổi tên để gộp.

### 2.4. Kết quả đối soát kỳ vọng

| Kỳ | Số dòng | Tổng Quantity | Tổng doanh thu |
|---|---:|---:|---:|
| **2026-11** | **3** | **6** | **800.000 VND** |
| **2026-12** | **2** | **3** | **850.000 VND** |
| **2027-01** | **2** | **3** | **900.000 VND** |
| **Tổng** | **7** | **12** | **2.550.000 VND** |

Tất cả TxnID trong bộ mẫu là duy nhất: N001, N002, N003, D001, D002, J001 và J002.

Sau chuẩn hóa, bảng kết quả có sáu cột chuẩn:

**TxnID, OrderDate, ProductID, Quantity, NetAmountVND, Channel.**

Hai tệp v1 không có Channel nên cột này nhận null. Tệp v2 có Channel và giữ WEB/APP.

## 3. Tạo kết nối From Folder và chọn tệp mẫu

### 3.1. Kết nối thư mục

Trong Excel hoặc Power BI Desktop:

1. Chọn **Data / Home → Get Data → From File → From Folder**.
2. Chọn **C:/BI/SalesExports**.
3. Xem danh sách tệp được tìm thấy.
4. Kiểm tên, phần mở rộng, ngày sửa đổi và thuộc tính file.
5. Chọn **Combine & Transform Data** để mở quy trình kết hợp.

Nếu chỉ muốn xem danh sách trước, chọn Transform Data. Có thể lọc tệp trước khi gọi hàm chuyển đổi.

### 3.2. Chọn Example File

Trong hộp thoại Combine Files, Power Query thường hiển thị vùng chọn **Example File** hoặc Sample File. Chọn tệp có cấu trúc đại diện cho phiên bản cần xử lý.

Với bộ mẫu này, có hai lựa chọn có ý nghĩa:

- Chọn Sales_2026-11.csv: mẫu v1, có NetAmountVND và chưa có Channel.
- Chọn Sales_2027-01.csv: mẫu v2, có NetSalesVND và Channel, thứ tự cột khác.

Không có lựa chọn nào tự động giải quyết mọi khác biệt. Nếu chọn v1, các bước sinh ra có thể tham chiếu NetAmountVND và không nhận Channel. Nếu chọn v2, bước sinh ra có thể tham chiếu NetSalesVND và thất bại với tệp v1 nếu không chuẩn hóa.

**Lựa chọn mẫu phải đi cùng thiết kế xử lý các phiên bản còn lại.** Với thư mục có nhiều schema, hãy chọn mẫu đại diện cho cấu trúc hiện tại, sau đó viết hàm chuyển đổi chuẩn hóa rõ ràng.

### 3.3. Sample File không phải bộ lọc danh sách file

Thay Sample File không đồng nghĩa thay tập tệp được nhập. Tập tệp cuối cùng phụ thuộc vào:

- Folder path.
- Bộ lọc Extension.
- Bộ lọc tên file hoặc kỳ.
- Bộ lọc Hidden.
- Các điều kiện lọc khác trong query nguồn.

Nếu muốn bỏ Sales_2026-11.csv khỏi báo cáo, hãy lọc file đó ở Folder Source. Đổi Example File sang Sales_2027-01.csv không tự loại hai tệp v1.

### 3.4. Kiểm lại lựa chọn sau khi Combine

Sau khi wizard tạo các query trợ giúp:

- Mở Sample File và xác nhận binary đúng tệp dự kiến.
- Mở Transform Sample File để xem các bước được tạo.
- Mở Transform File function để xem logic áp dụng cho binary.
- Mở query kết quả để kiểm file nào được giữ và file nào lỗi.
- Kiểm Applied Steps sau mỗi thay đổi Sample File.

Đừng chỉ nhìn preview ở Transform Sample File. Preview đó phản ánh một tệp mẫu; query kết quả mới cho biết các file còn lại có chạy được cùng logic hay không.

## 4. Hiểu các query trợ giúp do Combine Files tạo

### 4.1. Folder Source query

Query nguồn thư mục thường dùng Folder.Files để liệt kê file trong thư mục và thư mục con. Kết quả có các cột metadata như Name, Extension, Date modified, Folder Path, Attributes và Content.

Cột **Content** chứa binary của file. Đây là đầu vào được truyền cho hàm Transform File.

Ví dụ M đơn giản:

~~~powerquery
let
    Source = Folder.Files("C:/BI/SalesExports"),
    CsvOnly = Table.SelectRows(
        Source,
        each Text.Lower([Extension]) = ".csv"
    )
in
    CsvOnly
~~~

Folder.Files tìm cả các thư mục con. Nếu chỉ muốn đọc đúng thư mục hiện tại, không đi xuống thư mục con, cân nhắc Folder.Contents. Lựa chọn này ảnh hưởng trực tiếp số file được nạp.

### 4.2. Sample File và Parameter

Sample File thường lấy binary của một tệp được chọn từ danh sách file. Trong một số phiên bản, Power Query tạo Parameter1 với kiểu Binary và một query Sample File tham chiếu tham số đó.

Parameter giúp thay đổi binary mẫu mà không phải sửa từng bước trong Transform Sample File. Khi chọn một Example File khác trong giao diện, Power Query cập nhật tham chiếu mẫu theo cơ chế do phiên bản công cụ tạo ra.

Không nên xóa hoặc đổi tên các query trợ giúp khi chưa hiểu dependency. Query Transform File có thể tham chiếu Parameter1 hoặc Sample File; xóa một thành phần có thể làm các query phụ thuộc lỗi.

### 4.3. Transform Sample File

Đây là nơi người thiết kế xem nội dung mẫu và thực hiện các bước như:

- Đọc CSV hoặc workbook.
- Chọn sheet/table.
- Bỏ dòng mô tả.
- Promote Headers.
- Chọn và đổi tên cột.
- Thay giá trị.
- Đặt kiểu dữ liệu.
- Thêm cột tùy chỉnh.

Các bước này trở thành logic được dùng để tạo hàm biến đổi. Nếu sửa ở đây, cần kiểm tra tác động lên tất cả các file khác.

### 4.4. Transform File function

Power Query tạo một hàm nhận binary, ví dụ:

~~~powerquery
(Parameter1 as binary) as table =>
let
    Source = Csv.Document(
        Parameter1,
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    PromotedHeaders = Table.PromoteHeaders(
        Source,
        [PromoteAllScalars = true]
    )
in
    PromotedHeaders
~~~

Hàm này được gọi cho từng giá trị Content trong Folder Source. Tên tham số có thể là Parameter1, File hoặc tên khác.

Điểm quan trọng: **hàm nhận từng binary**, còn Transform Sample File là nơi xem và thiết kế các bước dựa trên binary mẫu.

### 4.5. Query kết quả và bước Expand

Query kết quả thường:

1. Lọc danh sách file.
2. Thêm cột gọi Transform File cho mỗi binary.
3. Giữ metadata cần truy vết như Name.
4. Expand các bảng con thành các cột phẳng.
5. Đặt kiểu dữ liệu hoặc thực hiện các bước sau.

Một mẫu biểu thức thường gặp:

~~~powerquery
Table.ExpandTableColumn(
    PreviousStep,
    "Transform File",
    Table.ColumnNames(#"Transform File"(#"Sample File"))
)
~~~

Danh sách cột được mở rộng có thể được lấy từ kết quả chuyển đổi Sample File. Vì thế nếu Sample File thay đổi schema, danh sách cột Expand có thể thay đổi theo. Đây là một lý do khiến thay đổi mẫu ảnh hưởng query kết quả dù Folder Source vẫn liệt kê đúng các tệp.

## 5. Các bước biến đổi phụ thuộc vào tệp mẫu

### 5.1. Chọn sheet hoặc table

Với Excel Workbook, bước điều hướng có thể chọn một sheet hoặc table theo tên:

~~~powerquery
Source = Excel.Workbook(Parameter1, null, true),
SelectedSheet = Source{[Item = "Sales", Kind = "Sheet"]}[Data]
~~~

Nếu một số workbook đổi tên sheet Sales thành SalesData, bước điều hướng cố định có thể lỗi. Chọn Sample File có sheet SalesData sẽ làm preview chạy, nhưng các workbook cũ không có sheet đó vẫn có thể lỗi khi hàm được áp dụng.

Cách xử lý:

- Chuẩn hóa tên sheet ở nguồn nếu có thể.
- Hoặc viết logic chọn sheet theo danh sách tên được chấp nhận.
- Kiểm số sheet phù hợp và báo lỗi nếu không tìm thấy hoặc có nhiều lựa chọn mơ hồ.
- Không chọn sheet đầu tiên một cách tùy tiện nếu workbook có nhiều sheet dữ liệu.

### 5.2. Bỏ dòng trước header

Nếu tệp mẫu có hai dòng tiêu đề mô tả, Power Query có thể tạo bước:

~~~powerquery
SkippedRows = Table.Skip(Source, 2)
~~~

Nếu tệp khác chỉ có một dòng mô tả, bước này sẽ bỏ luôn hàng header. Ngược lại, nếu mẫu không có dòng mô tả nhưng tệp khác có, Promote Headers sẽ lấy dòng tiêu đề mô tả làm tên cột.

Cần kiểm vị trí header trong từng phiên bản file. Nếu layout khác nhau, hãy chuẩn hóa riêng theo loại file trước khi dùng chung các bước phía sau.

### 5.3. Promote Headers

Bước:

~~~powerquery
PromotedHeaders = Table.PromoteHeaders(
    Source,
    [PromoteAllScalars = true]
)
~~~

dùng hàng đầu tiên hiện có làm tên cột. Nếu chọn sai hàng đầu, các tên cột có thể trở thành Column1, Column2 hoặc các giá trị dữ liệu.

Sau khi đổi số dòng bị bỏ, kiểm lại header thực tế và các bước tham chiếu cột ở phía sau.

### 5.4. Chọn và xóa cột

Nếu Transform Sample File có:

~~~powerquery
Selected = Table.SelectColumns(
    PromotedHeaders,
    {"TxnID", "OrderDate", "ProductID", "Quantity", "NetAmountVND"}
)
~~~

thì cột Channel mới có thể bị loại ngay cả khi file v2 có trường này. Nếu đổi sang chọn Channel nhưng file v1 không có cột đó, Table.SelectColumns mặc định có thể báo lỗi.

Có thể dùng MissingField.UseNull cho cột tùy chọn, nhưng phải kiểm tra các trường bắt buộc riêng. Không dùng MissingField.UseNull cho mọi trường bắt buộc rồi để dữ liệu thiếu đi vào báo cáo như thể hợp lệ.

### 5.5. Changed Type

Bước Changed Type có thể tham chiếu trực tiếp các cột theo tên:

~~~powerquery
Typed = Table.TransformColumnTypes(
    PromotedHeaders,
    {
        {"TxnID", type text},
        {"OrderDate", type date},
        {"ProductID", type text},
        {"Quantity", Int64.Type},
        {"NetAmountVND", Int64.Type}
    },
    "vi-VN"
)
~~~

Nếu một file đổi NetAmountVND thành NetSalesVND, bước trên sẽ không còn khớp. Nếu chọn mẫu v2, Changed Type có thể được tạo với NetSalesVND và các file v1 sẽ thiếu trường đó.

Kiểu dữ liệu cũng có thể thay đổi theo phiên bản: một file lưu ngày thật, file khác lưu chuỗi ngày; một file lưu số, file khác lưu chuỗi có dấu phân cách hàng nghìn. Cần chuẩn hóa trước khi dùng chung bước tính toán.

## 6. Thay đổi Sample File có thể làm thay đổi kết quả thế nào?

### 6.1. Đổi từ mẫu v1 sang mẫu v2

Giả sử ban đầu chọn Sales_2026-11.csv:

- Transform Sample File tham chiếu NetAmountVND.
- Channel không có trong schema mẫu.
- Query kết quả Expand năm cột nghiệp vụ.

Khi đổi Sample File sang Sales_2027-01.csv:

- Preview có NetSalesVND.
- Channel xuất hiện.
- Thứ tự cột khác.
- Các bước chọn cột và Changed Type có thể thay đổi theo mẫu.
- Danh sách cột Expand có thể gồm NetSalesVND và Channel.

Nếu không có lớp chuẩn hóa, hai file v1 có thể lỗi vì thiếu NetSalesVND; hoặc kết quả có hai cột doanh thu khác tên với dữ liệu rải ở các cột khác nhau.

### 6.2. Đổi thứ tự cột nhưng giữ header

Nếu CSV đổi thứ tự cột nhưng vẫn giữ đúng tên header, thao tác tham chiếu theo tên cột thường vẫn hoạt động. Power Query không nên được thiết kế dựa trên giả định vị trí cột cố định nếu nguồn có thể sắp xếp lại.

Tuy nhiên, các bước xử lý theo index, ví dụ lấy cột thứ 5 hoặc Promote Headers từ dòng không đúng, vẫn có thể bị ảnh hưởng. Kiểm lại toàn bộ bước điều hướng và chọn cột.

### 6.3. Thêm cột mới

Nếu file mới thêm Channel:

- Nếu hàm chuyển đổi chọn cột cố định không có Channel, trường mới bị bỏ.
- Nếu hàm Expand chỉ mở rộng các cột từ mẫu cũ, Channel có thể không xuất hiện ở output.
- Nếu Expand lấy danh sách cột từ mẫu mới nhưng file cũ không có Channel, một số bước có thể báo lỗi khi xử lý bảng con.

Cần quyết định Channel là trường tùy chọn hay bắt buộc. Trong ví dụ, Channel là tùy chọn: tệp v1 được gán null, tệp v2 giữ giá trị thực.

### 6.4. Đổi tên hoặc xóa cột

Đổi NetAmountVND thành NetSalesVND là thay đổi schema và có thể là thay đổi ngữ nghĩa. Nếu chủ dữ liệu xác nhận hai trường cùng measure, có thể chuẩn hóa về tên canonical NetAmountVND. Nếu không, phải giữ riêng hoặc yêu cầu làm rõ.

Xóa một cột bắt buộc như TxnID hoặc NetAmountVND phải làm query báo lỗi schema. Không nên tự tạo null cho cột khóa hoặc measure bắt buộc.

### 6.5. Thay đổi vị trí header hoặc định dạng file

Nếu một file mới có dòng tiêu đề báo cáo phía trên header, Promote Headers sẽ đọc sai dòng. Nếu file đổi từ CSV sang XLSX, hàm Csv.Document không thể đọc nó như CSV. Nếu một file có delimiter khác, các trường có thể bị gộp vào một cột.

Lọc file theo Extension và chuẩn hóa từng loại nguồn riêng. Không để một hàm chuyển đổi CSV cố đọc mọi định dạng chỉ vì chúng cùng nằm trong thư mục.

## 7. Chuẩn hóa hai phiên bản schema bằng hàm M

### 7.1. Quy tắc canonical schema

Đầu ra chuẩn của bài:

| Trường chuẩn | Bắt buộc? | Quy tắc |
|---|---|---|
| TxnID | Có | Text, không rỗng, duy nhất |
| OrderDate | Có | Date |
| ProductID | Có | Text |
| Quantity | Có | Whole Number |
| NetAmountVND | Có | Whole Number VND |
| Channel | Không | Text hoặc null |

Quy tắc chuyển đổi:

- Nếu có NetSalesVND nhưng không có NetAmountVND, đổi tên NetSalesVND thành NetAmountVND.
- Nếu đồng thời có cả hai cột doanh thu, báo lỗi mơ hồ để chủ dữ liệu xác nhận.
- Nếu không có cả hai cột doanh thu, báo lỗi thiếu trường bắt buộc.
- Nếu thiếu Channel, thêm Channel = null.
- Các trường bắt buộc khác thiếu thì báo lỗi, không tự điền null.
- Sau chuẩn hóa, chọn và sắp cột theo canonical schema.

### 7.2. Hàm TransformSalesFile

Tạo một query function tên **TransformSalesFile**:

~~~powerquery
(file as binary) as table =>
let
    Source = Csv.Document(
        file,
        [
            Delimiter = ",",
            Encoding = 65001,
            QuoteStyle = QuoteStyle.Csv
        ]
    ),
    PromotedHeaders = Table.PromoteHeaders(
        Source,
        [PromoteAllScalars = true]
    ),
    HasCanonicalAmount = Table.HasColumns(
        PromotedHeaders,
        "NetAmountVND"
    ),
    HasNewAmount = Table.HasColumns(
        PromotedHeaders,
        "NetSalesVND"
    ),
    AmountNormalized =
        if HasCanonicalAmount and HasNewAmount then
            error Error.Record(
                "AmbiguousSchema",
                "Both NetAmountVND and NetSalesVND exist.",
                Table.ColumnNames(PromotedHeaders)
            )
        else if HasNewAmount then
            Table.RenameColumns(
                PromotedHeaders,
                {{"NetSalesVND", "NetAmountVND"}}
            )
        else if HasCanonicalAmount then
            PromotedHeaders
        else
            error Error.Record(
                "MissingAmountColumn",
                "Neither NetAmountVND nor NetSalesVND exists.",
                Table.ColumnNames(PromotedHeaders)
            ),
    RequiredColumns = {
        "TxnID",
        "OrderDate",
        "ProductID",
        "Quantity",
        "NetAmountVND"
    },
    MissingRequired = List.Difference(
        RequiredColumns,
        Table.ColumnNames(AmountNormalized)
    ),
    ValidatedRequired =
        if List.IsEmpty(MissingRequired) then
            AmountNormalized
        else
            error Error.Record(
                "MissingRequiredColumns",
                "A required field is missing.",
                MissingRequired
            ),
    WithChannel =
        if Table.HasColumns(ValidatedRequired, "Channel") then
            ValidatedRequired
        else
            Table.AddColumn(
                ValidatedRequired,
                "Channel",
                each null,
                type nullable text
            ),
    SelectedColumns = Table.SelectColumns(
        WithChannel,
        {
            "TxnID",
            "OrderDate",
            "ProductID",
            "Quantity",
            "NetAmountVND",
            "Channel"
        },
        MissingField.UseNull
    ),
    Typed = Table.TransformColumnTypes(
        SelectedColumns,
        {
            {"TxnID", type text},
            {"OrderDate", type date},
            {"ProductID", type text},
            {"Quantity", Int64.Type},
            {"NetAmountVND", Int64.Type},
            {"Channel", type nullable text}
        },
        "vi-VN"
    )
in
    Typed
~~~

Hàm nhận binary, đọc CSV, Promote Headers, chuẩn hóa tên measure, kiểm trường bắt buộc, thêm Channel null nếu thiếu, chọn thứ tự cột chuẩn và gán kiểu dữ liệu.

### 7.3. Vì sao phải báo lỗi nếu thiếu trường bắt buộc?

Nếu thiếu TxnID, không thể đối soát giao dịch duy nhất. Nếu thiếu NetAmountVND, không thể tính doanh thu. Tạo cột null cho hai trường này có thể làm query tiếp tục nhưng kết quả không đáng tin.

Hàm trên phân biệt:

- **Trường tùy chọn:** Channel, có thể null.
- **Trường bắt buộc:** TxnID, OrderDate, ProductID, Quantity, NetAmountVND, phải có.

Nếu thiếu trường bắt buộc, query trả Error.Record với danh sách trường thiếu để người quản lý xác định file cần sửa.

### 7.4. Kết hợp các tệp sau chuẩn hóa

Sau khi tạo function, query thư mục có thể gọi hàm cho từng binary:

~~~powerquery
let
    Source = Folder.Files("C:/BI/SalesExports"),
    CsvFiles = Table.SelectRows(
        Source,
        each
            Text.Lower([Extension]) = ".csv"
            and [Attributes]?[Hidden]? <> true
    ),
    WithData = Table.AddColumn(
        CsvFiles,
        "Data",
        each TransformSalesFile([Content])
    ),
    KeepColumns = Table.SelectColumns(
        WithData,
        {"Name", "Folder Path", "Data"}
    ),
    Expanded = Table.ExpandTableColumn(
        KeepColumns,
        "Data",
        {
            "TxnID",
            "OrderDate",
            "ProductID",
            "Quantity",
            "NetAmountVND",
            "Channel"
        },
        {
            "TxnID",
            "OrderDate",
            "ProductID",
            "Quantity",
            "NetAmountVND",
            "Channel"
        }
    ),
    RenamedSource = Table.RenameColumns(
        Expanded,
        {{"Name", "SourceFile"}}
    )
in
    RenamedSource
~~~

Giữ SourceFile và Folder Path giúp truy ngược dòng dữ liệu về tệp nguồn. Nếu query cần tiếp tục nhóm theo tháng hoặc tạo dashboard, có thể tạo OrderMonth ở bước sau khi schema đã chuẩn.

Lưu ý: nếu một file không hợp lệ, hàm có thể trả lỗi cho lần gọi đó và ảnh hưởng refresh toàn query tùy cách xử lý. Với pipeline cần cách ly file lỗi, hãy tạo bước kiểm tra từng file và lưu riêng trạng thái thành công/thất bại thay vì bỏ qua lỗi không có log.

## 8. Chọn mẫu đại diện trong các tình huống khác nhau

### 8.1. Chọn mẫu theo phiên bản schema hiện hành

Nếu mọi file từ nay về sau đều theo v2, chọn một file v2 sạch và đại diện. Sau đó xác nhận các file lịch sử v1 được xử lý bằng logic tương thích hoặc đưa qua một nhánh chuyển đổi riêng.

Không chọn file mới nhất chỉ vì ngày sửa đổi mới nhất. File mới nhất có thể là file lỗi, file rỗng hoặc file có layout tạm thời.

### 8.2. Chọn mẫu có đủ trường tùy chọn

Nếu có trường chỉ xuất hiện ở một số file, Sample File chứa trường đó giúp người thiết kế thấy trường và xây dựng bước chuẩn hóa. Tuy nhiên, phải kiểm file cũ thiếu trường đó và gán null theo quy tắc nếu trường thực sự tùy chọn.

Nếu chọn mẫu không có trường tùy chọn, các bước được tạo có thể không bao giờ đưa trường mới vào kết quả. Đây là lý do cần biết trước canonical schema.

### 8.3. Chọn mẫu theo sheet/table ổn định

Với Excel Workbook, chọn workbook có đúng tên sheet/table được quy định. Nếu các file có nhiều sheet, không chọn file mà sheet đầu tiên chỉ là Cover hoặc Instructions.

Tốt hơn là nguồn xuất dữ liệu tạo một table có tên cố định như SalesData. Nếu phải hỗ trợ nhiều tên sheet, viết logic điều hướng theo danh sách tên được phê duyệt và báo lỗi nếu không tìm thấy.

### 8.4. Khi có nhiều phiên bản không tương thích

Nếu hai phiên bản khác nhau quá nhiều, ví dụ một phiên bản là CSV dạng phẳng và phiên bản khác là workbook nhiều sheet, không nên ép một Transform Sample File xử lý mọi loại.

Có thể:

- Lọc file theo Extension hoặc tên phiên bản.
- Tạo một function cho mỗi định dạng/schema.
- Chuẩn hóa từng nhánh về cùng canonical schema.
- Append các bảng đã chuẩn hóa.
- Đối soát tổng và số dòng theo từng nhánh.

Một hàm duy nhất không phải lúc nào cũng là thiết kế dễ bảo trì nhất.

## 9. Kiểm soát file nguồn trước khi gọi hàm

### 9.1. Loại file ẩn và file tạm

Folder.Files có thể liệt kê file ẩn, file tạm hoặc file không thuộc kỳ báo cáo. Cần lọc:

- Extension đúng.
- Hidden không phải true.
- Tên file thuộc quy ước được chấp nhận.
- Không phải file khóa Excel bắt đầu bằng ~$.
- Không phải file archive hoặc bản sao backup.
- Không nằm trong thư mục con không thuộc phạm vi.

Ví dụ lọc tên file và extension:

~~~powerquery
Table.SelectRows(
    Source,
    each
        Text.Lower([Extension]) = ".csv"
        and [Attributes]?[Hidden]? <> true
        and not Text.StartsWith([Name], "~$")
        and Text.StartsWith([Name], "Sales_")
)
~~~

### 9.2. Không bỏ qua file lỗi một cách im lặng

Nếu một file bị hỏng, thiếu cột hoặc sai encoding, nên có danh sách lỗi để người sở hữu nguồn sửa. Không dùng try TransformSalesFile([Content]) otherwise #table(...) mà không lưu lý do, vì lỗi có thể biến thành bảng rỗng và làm thiếu doanh thu.

Một thiết kế vận hành có thể tạo hai kết quả:

- **SuccessfulFiles:** file xử lý thành công và bảng dữ liệu đã chuẩn hóa.
- **RejectedFiles:** tên file, lỗi và thời điểm kiểm tra.

Nếu refresh cần dừng khi có file lỗi, giữ lỗi rõ ràng để người vận hành không phát hành báo cáo thiếu dữ liệu.

### 9.3. Kiểm tra file rỗng

File có header nhưng không có giao dịch có thể hợp lệ trong một kỳ không phát sinh. File hoàn toàn rỗng hoặc chỉ có dòng trắng cần được phân biệt.

Quy tắc có thể là:

- Header đầy đủ, 0 dòng giao dịch: chấp nhận nếu kỳ đó thực sự không có giao dịch.
- Không có header: reject.
- Thiếu trường bắt buộc: reject.
- Có dòng dữ liệu nhưng không có TxnID: đưa vào query ngoại lệ hoặc reject theo chính sách.

## 10. Kiểm tra tác động sau khi thay đổi Sample File

### 10.1. Checklist dependency

Sau khi chọn một Sample File khác hoặc sửa Transform Sample File, kiểm tra:

| Thành phần | Câu hỏi |
|---|---|
| Parameter/Sample File | Binary có trỏ đúng tệp mẫu mới không? |
| Transform Sample File | Header, sheet/table và các bước skip có đúng không? |
| Transform File function | Logic có áp dụng được cho từng phiên bản file không? |
| Folder Source | Tập file được lọc có đúng kỳ và định dạng không? |
| Expand step | Danh sách cột có bao gồm canonical schema không? |
| Changed Type | Có tham chiếu cột đã đổi tên hoặc bị thiếu không? |
| Custom Columns | Biểu thức có phụ thuộc trường mới/đã đổi không? |
| Query downstream | Merge, Group By, Pivot, measures có dùng tên cột cũ không? |
| Load destination | Schema output có đổi và ảnh hưởng mô hình/dashboards không? |

### 10.2. Đối chiếu danh sách cột

Sau Combine, kiểm tra:

- Có đủ sáu cột canonical.
- Không có cột doanh thu kép NetAmountVND và NetSalesVND.
- Không xuất hiện Column1, Column2 do Promote Headers sai.
- Channel có null ở file v1 và WEB/APP ở file v2.
- Kiểu dữ liệu đúng.
- Không có cột bị bỏ do danh sách Expand lấy từ mẫu cũ.

Nếu output schema thay đổi, kiểm tất cả query downstream trước khi refresh báo cáo chính thức.

### 10.3. Kiểm số tệp và số dòng

Bộ mẫu có ba tệp, tổng cộng bảy giao dịch:

- Sales_2026-11.csv: 3 dòng.
- Sales_2026-12.csv: 2 dòng.
- Sales_2027-01.csv: 2 dòng.
- Combined: 7 dòng.

Có thể giữ SourceFile để Group By và kiểm số dòng theo tệp. Số dòng tổng đúng chưa đủ nếu một tệp bị lặp và một tệp khác bị bỏ; kiểm theo từng tệp sẽ phát hiện rõ hơn.

### 10.4. Đối chiếu khóa và tổng

Sau chuẩn hóa:

- TxnID khác nhau: **7**.
- TxnID rỗng: **0**.
- Tổng Quantity: **12**.
- Tổng NetAmountVND: **2.550.000 VND**.
- Tổng tháng 11: **800.000 VND**.
- Tổng tháng 12: **850.000 VND**.
- Tổng tháng 1/2027: **900.000 VND**.

So sánh với báo cáo nguồn hoặc tổng kiểm soát được cung cấp bởi chủ dữ liệu. Không dùng kết quả của chính query làm nguồn duy nhất để xác nhận query đúng.

### 10.5. Kiểm thay đổi bằng bản sao thử nghiệm

Trước khi thay Sample File trong pipeline đang phát hành:

1. Tạo bản sao query hoặc file thử nghiệm.
2. Chuyển sang Sample File mới.
3. Kiểm các bước Transform Sample File.
4. Refresh toàn bộ thư mục.
5. Xem lỗi theo từng tệp.
6. So schema, số dòng, khóa và tổng.
7. Chạy kiểm tra downstream.
8. Chỉ thay query đang dùng sau khi kết quả được xác nhận.

Đừng sửa trực tiếp pipeline đang dùng cho báo cáo quan trọng rồi mới tìm cách khôi phục khi lỗi.

## 11. Khi nào cần tách query theo schema version?

### 11.1. Schema tương thích

Có thể dùng một function chuẩn hóa khi khác biệt nhỏ và có quy tắc rõ ràng:

- Thêm cột tùy chọn.
- Đổi tên một trường nhưng cùng ngữ nghĩa.
- Thứ tự cột thay đổi.
- Thiếu cột tùy chọn ở file cũ.

Trong ví dụ, cả v1 và v2 có thể chuẩn hóa về sáu trường canonical bằng một function.

### 11.2. Schema không tương thích

Nên tách nhánh khi:

- Một file là CSV, file khác là XLSX có nhiều sheet.
- Header ở vị trí khác nhau và không có quy tắc nhận diện ổn định.
- Một trường đổi định nghĩa nghiệp vụ.
- Grain thay đổi, ví dụ v1 một dòng là đơn hàng còn v2 một dòng là dòng sản phẩm.
- Đơn vị tiền thay đổi từ VND sang USD mà không có thông tin tỷ giá.
- Mã khóa thay đổi hoặc không còn khả năng ánh xạ.

Trong các trường hợp này, tạo function theo phiên bản, chuẩn hóa về mô hình đích sau khi xác nhận quy tắc. Không dùng đổi tên cột để che giấu sự thay đổi grain hoặc ý nghĩa.

### 11.3. Ghi schema version và nguồn gốc

Nên giữ các metadata:

- SourceFile.
- SourceFolder.
- SchemaVersion.
- ExtractedAt hoặc file modified time nếu phù hợp.
- LoadBatchID.
- RowNumberInFile nếu cần truy vết.

Không dùng file modified time như thời điểm giao dịch. Đó là thời điểm tệp được sửa, không phải OrderDate của giao dịch.

## 12. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chọn Sample File ngẫu nhiên | Transform Sample File không đại diện | Chọn tệp sạch, đại diện schema và kiểm file ngoại lệ |
| Nghĩ Sample File là file duy nhất được nhập | Hiểu sai tập dữ liệu cuối | Kiểm Folder Source và bộ lọc file |
| Đổi Sample File nhưng không kiểm function | Các file khác có thể lỗi | Refresh toàn bộ và xem lỗi theo file |
| Mẫu mới có tên cột khác | Hàm cũ tham chiếu tên cột không tồn tại | Chuẩn hóa về canonical schema |
| Chỉ mở rộng cột từ mẫu cũ | Trường mới bị bỏ | Cập nhật Expand list sau khi chuẩn hóa |
| Dùng MissingField.UseNull cho khóa bắt buộc | Dữ liệu thiếu vẫn đi vào output | Kiểm required columns và báo lỗi |
| Chọn sai sheet trong workbook | Lấy nhầm Cover/Instructions | Kiểm Item, Kind và logic điều hướng |
| Promote Headers sai hàng | Header thành Column1/Column2 hoặc lấy nhầm dữ liệu | Xác định số dòng skip theo từng layout |
| File v1 thiếu cột mới | Transform function lỗi | Thêm cột null nếu trường tùy chọn |
| Đổi tên measure mà không xác nhận nghĩa | Gộp hai chỉ số khác nhau | Xác nhận định nghĩa với chủ dữ liệu |
| Không lọc file ẩn hoặc ~$ | Nạp file tạm, file khóa | Lọc Hidden, Extension và tên file |
| File lỗi bị thay bằng bảng rỗng | Thiếu dữ liệu không được phát hiện | Ghi RejectedFiles và lỗi rõ ràng |
| Folder.Files quét cả thư mục con ngoài ý muốn | Nạp trùng hoặc sai kỳ | Kiểm Folder Path, dùng Folder.Contents nếu phù hợp |
| Chỉ kiểm tổng toàn kỳ | Một file bị bỏ và file khác lặp có thể bù trừ | Đối chiếu theo SourceFile và kỳ |
| Thay Sample File trong query production | Báo cáo hiện hành có thể lỗi | Thử trên bản sao và phê duyệt trước khi chuyển |
| Coi file modified time là ngày giao dịch | Gắn sai kỳ báo cáo | Dùng OrderDate cho phân tích thời gian |

## 13. Bài tập thực hành

Dùng ba file Sales_2026-11.csv, Sales_2026-12.csv và Sales_2027-01.csv trong mục 2. Giả định NetSalesVND và NetAmountVND là cùng measure Net Amount VND đã được chủ dữ liệu xác nhận.

**Câu 1.** Sample File có vai trò gì trong Combine Files? Vì sao thay Sample File không có nghĩa là chỉ nhập tệp đó?

**Câu 2.** Nêu vai trò của Folder Source, Parameter/Sample File, Transform Sample File, Transform File function và query kết quả.

**Câu 3.** Nếu chọn file v1 làm mẫu, các bước nào có thể bị ảnh hưởng khi gặp file v2? Nếu chọn file v2 làm mẫu, file v1 có thể gặp vấn đề gì?

**Câu 4.** Vì sao thứ tự cột thay đổi nhưng header giữ nguyên thường ít rủi ro hơn đổi tên NetAmountVND thành NetSalesVND?

**Câu 5.** Viết quy tắc chuẩn hóa: đổi NetSalesVND thành NetAmountVND khi chỉ có cột mới; thêm Channel = null nếu thiếu; báo lỗi nếu thiếu TxnID hoặc NetAmountVND.

**Câu 6.** Giải thích vì sao không nên dùng MissingField.UseNull cho mọi cột, kể cả khóa và measure bắt buộc.

**Câu 7.** Tính số dòng, tổng Quantity và tổng NetAmountVND của ba file sau chuẩn hóa. Đối chiếu theo từng kỳ.

**Câu 8.** Nếu Expand step lấy danh sách cột từ Sample File v1, Channel có thể bị ảnh hưởng thế nào khi tệp v2 có thêm trường này?

**Câu 9.** Nếu một workbook đổi tên sheet Sales thành SalesData, bước điều hướng cố định có thể lỗi ra sao? Đề xuất cách kiểm tra.

**Câu 10.** Nêu cách lọc file CSV ẩn, file khóa Excel và file không có tiền tố Sales_ trước khi gọi Transform File.

**Câu 11.** Khi nào nên tách hai hàm Transform File theo schema version thay vì cố dùng một hàm duy nhất?

**Câu 12.** Lập checklist kiểm thử trước khi thay Sample File trong pipeline báo cáo đang vận hành.

### Gợi ý tự đối chiếu

1. Sample File là binary mẫu để tạo và xem trước bước chuyển đổi. Folder Source quyết định danh sách file thực sự được xử lý.
2. Folder Source liệt kê file; Parameter/Sample File chọn binary mẫu; Transform Sample File chứa bước biến đổi; Transform File là hàm nhận binary; query kết quả gọi hàm và Expand.
3. Mẫu v1 tạo bước tham chiếu NetAmountVND, không có Channel; file v2 có NetSalesVND và Channel. Mẫu v2 có thể khiến file v1 lỗi nếu hàm tham chiếu NetSalesVND hoặc Channel mà không chuẩn hóa.
4. Tham chiếu theo tên cột vẫn tìm đúng trường khi thứ tự đổi; đổi tên khiến bước tham chiếu tên cũ không tìm thấy.
5. Dùng Table.HasColumns để kiểm hai tên measure; nếu chỉ có NetSalesVND thì Table.RenameColumns; nếu không có cả hai thì error Error.Record. Kiểm required fields bằng List.Difference; chỉ thêm Channel null khi thiếu.
6. Khóa và measure bắt buộc bị null có thể làm mất khả năng định danh hoặc tính KPI. Chỉ trường tùy chọn mới được phép bổ sung null theo hợp đồng.
7. Tháng 11: 3 dòng, Quantity 6, Amount **800.000 VND**. Tháng 12: 2 dòng, Quantity 3, Amount **850.000 VND**. Tháng 1/2027: 2 dòng, Quantity 3, Amount **900.000 VND**. Tổng: **7 dòng, Quantity 12, Amount 2.550.000 VND**.
8. Channel có thể không được Expand nếu danh sách cột được lấy từ mẫu v1. Cần cập nhật canonical schema và danh sách Expand sau chuẩn hóa.
9. Bước chọn Item = Sales, Kind = Sheet không tìm thấy Item Sales. Kiểm danh sách sheet, tên tab và quy tắc điều hướng có hỗ trợ tên mới hay không.
10. Lọc Extension = .csv, Attributes.Hidden khác true, Name không bắt đầu bằng ~$ và Name bắt đầu bằng Sales_.
11. Khi định dạng file, header, grain hoặc định nghĩa trường khác nhau đáng kể và không thể chuẩn hóa bằng một bộ quy tắc an toàn.
12. Kiểm danh sách file, Sample File binary, helper queries, header, sheet/table, schema, kiểu dữ liệu, Expand columns, lỗi từng file, row count, TxnID, totals, query downstream, refresh trên bản sao và phê duyệt.

### Checklist nghiệm thu thay đổi Sample File

- [ ] Sample File được chọn là tệp sạch và đại diện cho phiên bản schema mục tiêu.
- [ ] Đã xác định tập file thực sự được nhập bằng Folder Source và bộ lọc.
- [ ] Đã hiểu dependency giữa Parameter, Sample File, Transform Sample File và Transform File function.
- [ ] Sheet/table, vị trí header, bước Skip Rows và Promote Headers được kiểm.
- [ ] Danh sách cột canonical và ý nghĩa nghiệp vụ đã được xác nhận.
- [ ] Các cột đổi tên được chuẩn hóa chỉ khi cùng định nghĩa và đơn vị.
- [ ] Trường tùy chọn được bổ sung null có kiểm soát; trường bắt buộc thiếu phải báo lỗi.
- [ ] Expand step bao gồm đầy đủ cột canonical.
- [ ] Changed Type, Custom Columns và query downstream được kiểm tra lại.
- [ ] File ẩn, file tạm, file sai định dạng và file ngoài kỳ được lọc.
- [ ] File lỗi được ghi nhận, không âm thầm thay bằng bảng rỗng.
- [ ] Số dòng theo từng SourceFile và tổng toàn bộ được đối chiếu.
- [ ] TxnID không rỗng, không trùng; tổng Quantity và NetAmountVND khớp nguồn.
- [ ] Đã kiểm riêng từng kỳ: tháng 11, tháng 12 và tháng 1/2027.
- [ ] Đã thử refresh trên bản sao trước khi thay pipeline đang phát hành.
- [ ] Schema version, người sở hữu nguồn, người kiểm tra và thời điểm chuyển đổi được ghi nhận.

**Ghi nhớ:** Sample File định hình cách Power Query đọc và biến đổi từng binary trong quy trình Combine Files. Thay mẫu có thể làm đổi header, cột, kiểu dữ liệu, sheet/table và danh sách Expand. Hãy chọn mẫu có chủ đích, chuẩn hóa về canonical schema, phân biệt trường bắt buộc với trường tùy chọn và kiểm lại từng tệp bằng số dòng, khóa cùng tổng tiền trước khi phát hành báo cáo.
