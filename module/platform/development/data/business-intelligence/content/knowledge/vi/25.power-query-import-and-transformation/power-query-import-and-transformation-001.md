# Chọn Power Query trong Excel hoặc Power BI theo nơi sử dụng kết quả

## 1. Bắt đầu từ nơi sử dụng kết quả

Khi tạo một quy trình Power Query, câu hỏi đầu tiên nên là: **ai sẽ sử dụng kết quả, họ sử dụng ở đâu và cần làm gì với dữ liệu sau khi biến đổi?** Cùng một nguồn bán hàng có thể được làm sạch để tạo PivotTable trong một workbook Excel, hoặc được nạp vào mô hình dữ liệu dùng chung cho nhiều báo cáo Power BI. Nơi tiêu thụ kết quả quyết định cách nạp dữ liệu, mô hình, bảo mật, làm mới và phân phối.

**Power Query có mặt trong cả Excel và Power BI**, dùng các bước biến đổi và ngôn ngữ M để kết nối, làm sạch, định hình và kết hợp dữ liệu. Tuy nhiên, ứng dụng chủ quản phía sau query khác nhau:

- Trong **Excel**, kết quả thường phục vụ workbook: bảng trên worksheet, công thức, PivotTable, biểu đồ hoặc Data Model/Power Pivot.
- Trong **Power BI**, kết quả thường được nạp vào semantic model để tạo quan hệ, measure, báo cáo tương tác và chia sẻ qua Power BI Service.

Vì vậy, không có lựa chọn đúng cho mọi trường hợp. Excel thường phù hợp khi kết quả cần nằm trong workbook do một cá nhân hoặc nhóm nhỏ quản lý. Power BI thường phù hợp khi kết quả cần trở thành mô hình và báo cáo dùng chung, có nhiều người xem, phân quyền theo vai trò và lịch làm mới được quản trị tập trung.

Không nên chọn chỉ theo số dòng. Một workbook có ít dòng nhưng cần phân quyền theo từng cửa hàng và được nhiều quản lý dùng hằng ngày vẫn có thể phù hợp với Power BI. Ngược lại, dữ liệu nhiều dòng nhưng chỉ cần một lần phân tích cục bộ, có thể lọc theo kỳ và xuất workbook, chưa chắc cần triển khai một báo cáo Power BI dùng chung.

Power Query **không tự quyết định định nghĩa KPI**. Dù chọn Excel hay Power BI, người thiết kế vẫn phải quy định giao dịch nào được tính, cách xử lý hủy/hoàn, đơn vị tiền, kỳ báo cáo, khóa tra cứu và cách ghi nhận dữ liệu thiếu. Một query chạy thành công vẫn có thể tạo báo cáo sai nếu quy tắc nghiệp vụ sai.

Bài thuộc chương **Nhập và biến đổi với Power Query** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật bằng Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Chọn Excel hoặc Power BI dựa trên nơi người dùng cần tiêu thụ kết quả.
2. Phân biệt Power Query Editor, worksheet, Excel Data Model, Power BI semantic model và báo cáo.
3. So sánh cách nạp dữ liệu, làm mới, chia sẻ, phân quyền và quản trị ở hai môi trường.
4. Nhận diện trường hợp nên dùng Excel, Power BI hoặc kết hợp cả hai.
5. Nhập dữ liệu từ workbook, CSV và thư mục chứa nhiều file.
6. Hiểu Query, Applied Steps, Preview và ngôn ngữ M ở mức cần thiết để kiểm tra quy trình.
7. Chọn kiểu dữ liệu và locale đúng; làm sạch lỗi mà không che mất ngoại lệ.
8. Phân biệt Append, Merge và Unpivot; kiểm tra khóa và tổng đối soát.
9. Thiết kế truy vấn có thể Refresh, truy vết được và có chủ sở hữu.

### 1.1. Ma trận quyết định nhanh

| Tiêu chí | Nghiêng về Excel | Nghiêng về Power BI |
|---|---|---|
| **Nơi sử dụng kết quả** | Workbook, công thức, PivotTable, biểu đồ Excel. | Dashboard và báo cáo tương tác dùng chung. |
| **Người dùng** | Một người hoặc nhóm nhỏ cùng làm trên workbook. | Nhiều phòng ban, cửa hàng hoặc cấp quản lý cùng xem. |
| **Mô hình dữ liệu** | Một vài bảng, phân tích gọn; có thể dùng Excel Data Model. | Nhiều fact/dimension, quan hệ và measure dùng lại trong semantic model. |
| **Bảo mật** | Quyền ở cấp file/thư mục và quyền chỉnh sửa workbook. | Có thể thiết kế Row-Level Security trong semantic model và quản trị quyền phân phối. |
| **Làm mới** | Người dùng Refresh trong workbook hoặc thiết lập refresh của connection khi phù hợp. | Refresh trong Desktop khi phát triển và cấu hình lịch refresh trên Service theo nguồn, gateway và quyền. |
| **Phân phối** | Gửi/chia sẻ file Excel, lưu ở nơi cộng tác được tổ chức hỗ trợ. | Publish report/app hoặc chia sẻ nội dung trong Power BI theo giấy phép và capacity của tổ chức. |
| **Tương tác** | Người dùng có thể sửa ô, lọc bảng, tạo PivotTable và công thức. | Người xem tương tác với visual, slicer, drill-through và bộ lọc đã thiết kế. |
| **Quản trị** | Chủ workbook quản lý query, công thức, phiên bản và quyền file. | Có thể quản trị workspace, semantic model, refresh, lineage và quyền truy cập tập trung. |
| **Đầu ra cần chỉnh sửa thủ công** | Excel thuận tiện khi người dùng phải thêm ghi chú, phân tích hoặc điều chỉnh trong workbook. | Power BI phù hợp khi số liệu cần được trình bày nhất quán; dữ liệu điều chỉnh thủ công cần quy trình nhập riêng. |

Ma trận này là hướng dẫn lựa chọn, không phải quy tắc cứng. Một nhóm có thể dùng Excel để đối soát chi tiết và Power BI để công bố KPI tổng hợp, miễn là nguồn chuẩn và quy tắc biến đổi được quản lý thống nhất.

### 1.2. Khi nào chọn Power Query trong Excel?

Excel thường là lựa chọn phù hợp khi:

- Kết quả cuối cùng phải là workbook để người nhận tiếp tục dùng công thức, PivotTable, biểu đồ hoặc ghi chú.
- Báo cáo phục vụ một chuyên viên hoặc nhóm nhỏ, phạm vi người xem và nhu cầu phân quyền đơn giản.
- Quy trình cập nhật do người dùng workbook chủ động thực hiện, không cần một dịch vụ báo cáo trung tâm.
- Người dùng cần làm việc linh hoạt với bảng chi tiết, thêm cột phân tích hoặc xuất file theo yêu cầu.
- Mô hình dữ liệu vừa phải và có thể quản lý trong workbook, có hoặc không có Excel Data Model.

**Excel Data Model là một lựa chọn trung gian quan trọng.** Nếu nhiều bảng cần quan hệ và measure, không nhất thiết phải đặt tất cả dữ liệu lên worksheet; có thể nạp vào Data Model và dùng PivotTable/Power Pivot nếu phiên bản Excel hỗ trợ. Tuy vậy, mô hình và quyền truy cập vẫn gắn với workbook và cách tổ chức chia sẻ file.

### 1.3. Khi nào chọn Power Query trong Power BI?

Power BI thường phù hợp khi:

- Kết quả là dashboard/báo cáo tương tác được nhiều người dùng theo vai trò.
- Nhiều báo cáo cần dùng chung một semantic model, định nghĩa measure và quan hệ.
- Cần quản trị refresh sau khi publish, theo dõi lỗi refresh và dùng gateway cho nguồn on-premises khi cần.
- Cần Row-Level Security hoặc mô hình quyền truy cập được quản lý trong Power BI.
- Báo cáo cần được phát hành trong workspace/app và có vòng đời phát triển, kiểm thử, công bố rõ ràng.

**Power Query chỉ chuẩn bị dữ liệu.** Quan hệ giữa bảng, measure DAX, phân quyền RLS và báo cáo được thiết kế ở lớp mô hình/báo cáo Power BI. Không coi một bước lọc trong Power Query là cơ chế bảo mật theo người xem.

### 1.4. Khi nào kết hợp Excel và Power BI?

Kết hợp hai môi trường khi người xem cần dashboard tổng quan nhưng đội vận hành vẫn cần workbook để kiểm tra chi tiết, nhập ghi chú hoặc đối soát. Ví dụ:

1. Dữ liệu được chuẩn hóa theo một hợp đồng nguồn và quy tắc nghiệp vụ đã duyệt.
2. Power BI semantic model là nơi công bố KPI dùng chung.
3. Excel được dùng cho phân tích ad-hoc hoặc đối soát chi tiết theo quyền truy cập.
4. Workbook không tự tạo một định nghĩa doanh thu khác với semantic model.

Nếu cả hai nơi đều chứa bản sao của cùng một chuỗi biến đổi, cần có chủ sở hữu và phiên bản quy tắc. Tránh sửa M ở workbook nhưng quên sửa query Power BI, khiến hai báo cáo cùng tên nhưng khác số.

### 1.5. Những khác biệt không nên suy đoán

- Cả hai dùng Power Query/M, nhưng connector, tính năng và hành vi có thể khác theo phiên bản Excel, nền tảng và Power BI Desktop/Service.
- Không phải mọi query M có thể sao chép nguyên xi giữa hai host mà không kiểm tra nguồn, credential, privacy level và các hàm/connector được hỗ trợ.
- Refresh trong Excel không tự tạo lịch refresh trung tâm cho mọi người nhận file.
- Publish Power BI không tự cấp quyền xem cho mọi người; phân phối phụ thuộc workspace, tenant, giấy phép hoặc capacity của tổ chức.
- Power Query không thay thế Data Model, DAX, RLS hoặc thiết kế báo cáo.

Trước khi chọn, kiểm tra **nơi chạy query**, **nơi lưu kết quả**, **ai có quyền xem**, **ai chịu trách nhiệm Refresh** và **người dùng cần làm gì với kết quả**.

## 2. Quy trình tổng thể: Connect → Transform → Load → Refresh

Power Query thường được hiểu qua bốn hoạt động:

| Hoạt động | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Connect** | Dữ liệu đến từ đâu và người dùng có quyền đọc không? | File CSV trong thư mục bán hàng. |
| **Transform** | Cần chuẩn hóa, lọc, kết hợp và tính toán gì? | Chuẩn mã sản phẩm, đổi kiểu ngày, loại dòng không hợp lệ. |
| **Load** | Kết quả được đưa tới đâu? | Worksheet, Data Model hoặc mô hình Power BI. |
| **Refresh** | Làm sao cập nhật lại khi nguồn thay đổi? | Đọc các file tháng mới và chạy lại Applied Steps. |

Một quy trình BI thường có dạng:

~~~mermaid
flowchart TD
    A["Nguồn: Excel, CSV, folder, database"] --> B["Power Query: Connect"]
    B --> C["Kiểm tra cấu trúc và kiểu dữ liệu"]
    C --> D["Transform: làm sạch và chuẩn hóa"]
    D --> E["Merge / Append / Group / Unpivot"]
    E --> F{"Kiểm tra chất lượng và đối soát"}
    F -- "Không đạt" --> G["Bảng ngoại lệ / sửa nguồn hoặc quy tắc"]
    G --> D
    F -- "Đạt" --> H["Load vào worksheet / Data Model"]
    H --> I["Báo cáo và dashboard"]
    I --> J["Refresh theo lịch và ghi nhận trạng thái"]
~~~

**Refresh thực hiện lại các bước truy vấn trên nguồn mà kết nối đang trỏ tới.** Nó không đảm bảo nguồn đã cập nhật đúng kỳ, file mới đã có mặt, quyền truy cập còn hợp lệ hoặc mọi lỗi dữ liệu đã được giải quyết. Các điều kiện đó cần được kiểm tra riêng.

## 3. Các thành phần trong Power Query Editor

Trong Excel desktop, có thể mở Power Query từ **Data → Get Data** hoặc **Data → Queries & Connections**; tên menu có thể khác theo phiên bản. Trong Power BI Desktop, chọn **Home → Transform data** để mở Power Query Editor.

Các thành phần chính:

| Thành phần | Vai trò |
|---|---|
| **Queries pane** | Danh sách truy vấn trong workbook/project. |
| **Data Preview** | Xem trước kết quả của bước đang chọn. |
| **Query Settings** | Tên truy vấn và Applied Steps. |
| **Applied Steps** | Chuỗi bước biến đổi đã áp dụng. |
| **Formula Bar** | Hiển thị biểu thức M của bước được chọn nếu bật. |
| **Advanced Editor** | Xem và sửa toàn bộ mã M của truy vấn. |
| **Column Quality / Distribution / Profile** | Công cụ xem tỷ lệ hợp lệ, lỗi, trống và phân bố giá trị khi được bật. |

### 3.1. Query là gì?

**Query** là một quy trình kết nối và biến đổi. Query không nhất thiết phải là một bản sao độc lập của nguồn. Nó mô tả cách Power Query lấy dữ liệu và tạo kết quả.

Ví dụ tên query có thể đặt:

- `stg_Sales_Raw`: dữ liệu bán hàng thô.
- `stg_Product_Raw`: danh mục sản phẩm thô.
- `dim_Product`: danh mục sản phẩm đã chuẩn hóa.
- `fact_Sales`: giao dịch bán hàng đã làm sạch.
- `audit_Sales_Exceptions`: các dòng không đủ điều kiện hoặc cần xem xét.

Tiền tố chỉ là quy ước đặt tên, không phải yêu cầu kỹ thuật. Điều quan trọng là người khác đọc tên có thể hiểu vai trò của query.

### 3.2. Applied Steps là lịch sử biến đổi

Khi người dùng chọn **Use First Row as Headers**, Power Query thêm một bước. Khi đổi kiểu dữ liệu hoặc lọc dòng, thêm các bước tương ứng. Các bước được thực hiện theo thứ tự.

Ví dụ:

1. Source.
2. Navigation.
3. Promoted Headers.
4. Changed Type.
5. Trimmed Text.
6. Filtered Rows.
7. Added Custom.
8. Merged Queries.
9. Expanded Product.
10. Reordered Columns.

Nếu một bước bị xóa hoặc đổi tên, bước sau có thể lỗi nếu đang tham chiếu tên cột hoặc kết quả của bước đó. Khi chỉnh sửa query, kiểm tra các bước downstream trong Applied Steps.

### 3.3. Preview không phải toàn bộ dữ liệu

Data Preview giúp xem cấu trúc và một phần dữ liệu. Không kết luận rằng mọi dòng trong nguồn đều đã được kiểm tra chỉ từ vài dòng hiển thị. Với dữ liệu quan trọng, cần dùng:

- Column Quality/Distribution/Profile.
- Row counts trước và sau từng bước.
- Bộ kiểm tra khóa trùng và giá trị thiếu.
- Tổng kiểm soát theo kỳ/trạng thái.
- Bảng ngoại lệ được nạp riêng.

## 4. Nhập một file Excel

Giả sử có file `Sales_2026.xlsx` chứa bảng Excel tên `tblSales` và sheet `Targets`.

Trong Excel:

1. Mở workbook báo cáo.
2. Chọn **Data → Get Data → From File → From Excel Workbook**.
3. Chọn file nguồn.
4. Trong Navigator, xem danh sách sheet, table và named range.
5. Chọn **tblSales** nếu nguồn đã được định nghĩa thành Excel Table.
6. Chọn **Transform Data** để mở Power Query Editor và kiểm tra trước khi nạp.
7. Đổi tên query thành `stg_Sales_Raw`.
8. Kiểm tra header, số dòng, kiểu dữ liệu và các cột cần dùng.

### 4.1. Vì sao nên dùng Excel Table?

Nếu vùng dữ liệu nguồn được tạo thành Table (Ctrl+T):

- Table có tên và header rõ ràng.
- Khi thêm dòng bên dưới, Table thường mở rộng phạm vi dữ liệu.
- Query có thể tham chiếu Table theo tên thay vì một vùng ô cố định.
- Dễ quản lý cấu trúc hơn một vùng dữ liệu không có định danh.

Tuy vậy, nếu người gửi đổi tên cột hoặc xóa cột, query có thể lỗi. Excel Table không thay thế hợp đồng schema.

### 4.2. Chọn sheet hay table?

| Nguồn | Khi phù hợp |
|---|---|
| **Excel Table** | Dữ liệu có header ổn định, thêm dòng thường xuyên. |
| **Worksheet** | File cũ chưa tạo Table hoặc có bố cục cần xử lý trước. |
| **Named Range** | Một vùng đầu vào cố định có tên. |

Nếu worksheet có tiêu đề báo cáo, ghi chú, subtotal và nhiều bảng nằm chung, không nên nhập cả sheet rồi giả định mọi dòng đều là giao dịch. Hãy xác định vùng dữ liệu hoặc yêu cầu chủ nguồn cung cấp Table chuẩn.

## 5. Nhập file CSV và kiểm soát encoding, delimiter

CSV thường được dùng để trao đổi giữa POS, ERP và hệ thống bán hàng. Một CSV là văn bản phân tách trường bằng delimiter; không phải lúc nào cũng là dấu phẩy.

Trong Excel:

1. Chọn **Data → Get Data → From File → From Text/CSV**.
2. Chọn file CSV.
3. Xem **File Origin/Encoding** nếu giao diện cung cấp.
4. Kiểm tra delimiter: comma, semicolon, tab hoặc ký tự khác.
5. Xem preview có tách đúng cột không.
6. Chọn **Transform Data** để xác minh kiểu dữ liệu trước khi Load.

### 5.1. Những lỗi CSV thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tiếng Việt bị lỗi ký tự | Encoding không đúng, ví dụ UTF-8 bị đọc theo encoding khác. | Chọn đúng File Origin/encoding theo nguồn. |
| Toàn bộ dòng nằm trong một cột | Delimiter chưa đúng. | Xác định dấu phân cách thực tế và chọn lại. |
| Một trường bị tách thành nhiều cột | Dấu phân cách xuất hiện trong text nhưng quote không đúng hoặc parser không nhận đúng cấu hình. | Kiểm tra dấu ngoặc kép và quy tắc CSV của hệ thống xuất. |
| Số tiền thành text | Dấu thập phân/hàng nghìn hoặc locale không khớp. | Chuyển kiểu bằng Using Locale. |
| Mã SP-0007 thành số 7 | Cột mã bị nhận kiểu số. | Ép kiểu Text sớm và xác minh số 0 đầu còn nguyên trong nguồn. |
| Ngày tháng đảo tháng/ngày | Đọc theo locale sai. | Chọn Using Locale đúng với định dạng nguồn. |

### 5.2. Đừng xóa dấu phân cách bằng Replace All

Một giá trị tiền như `1.234,56` có thể là số một nghìn hai trăm ba mươi bốn phẩy năm mươi sáu theo locale này, nhưng có thể bị hiểu khác theo locale khác. Xác định **quy ước nguồn** trước khi đổi kiểu; không xóa dấu chấm/phẩy bằng thao tác thay thế toàn cột.

## 6. Nhập nhiều file từ một thư mục

Một quy trình BI thường nhận file theo ngày hoặc tháng:

~~~text
SalesFolder/
    Sales_2026_10.csv
    Sales_2026_11.csv
    Sales_2026_12.csv
~~~

Nếu các file có cùng cấu trúc, dùng **Data → Get Data → From File → From Folder**:

1. Chọn thư mục chứa file.
2. Power Query liệt kê file, tên, phần mở rộng và metadata.
3. Lọc chỉ các file cần thiết, ví dụ phần mở rộng `.csv` và tiền tố `Sales_`.
4. Chọn **Combine & Transform Data**.
5. Kiểm tra bước **Transform Sample File** và query mẫu được tạo.
6. Chuẩn hóa header, kiểu dữ liệu và quy tắc biến đổi trong query mẫu.
7. Xem kết quả tổng hợp có chứa tất cả file được chọn.
8. Kiểm tra tên file nguồn để truy vết dòng.

### 6.1. Điều kiện để Combine Files ổn định

Các file nên có:

- Cùng cấu trúc cột hoặc schema tương thích.
- Cùng quy ước delimiter và encoding.
- Cùng quy tắc header.
- Cùng đơn vị và định nghĩa trường.
- Cách biểu diễn null/blank nhất quán.

Nếu file tháng 10 có cột `MaSP`, tháng 11 đổi thành `ProductCode`, tháng 12 thêm dòng tiêu đề phụ, thao tác Combine có thể không tạo kết quả như mong muốn. Cần chuẩn hóa hợp đồng file trước hoặc viết logic xử lý biến thể rõ ràng.

### 6.2. Giữ thông tin nguồn

Nên giữ cột như `Source.Name` hoặc tạo cột `SourceFile` trước khi loại metadata. Cột này cho biết dòng giao dịch đến từ file nào.

Khi có một dòng sai kiểu dữ liệu, có thể xác định file và batch gây lỗi. Nếu xóa tên file quá sớm, việc điều tra ngoại lệ khó hơn.

### 6.3. File tạm và file không phải dữ liệu

Thư mục nguồn có thể có:

- File tạm do Excel tạo, ví dụ tên bắt đầu bằng `~$`.
- File backup.
- File PDF hoặc ảnh.
- File tháng cũ không còn trong phạm vi.
- File tổng hợp do người dùng tạo lại từ dữ liệu đã có.

Lọc danh sách file trước khi Combine. Nếu nạp cả file backup và file chính, doanh thu có thể bị nhân đôi dù mỗi file riêng đều hợp lệ.

## 7. Các thao tác làm sạch dữ liệu cơ bản

### 7.1. Promote Headers

Nếu dòng đầu của vùng nguồn chứa tên cột, chọn **Home/Transform → Use First Row as Headers**. Kiểm tra header có trùng hoặc rỗng không. Power Query có thể tự đổi tên cột trùng; hãy xác minh tên sau bước Promote Headers.

Không Promote Headers nếu dòng đầu là tiêu đề báo cáo hoặc dòng dữ liệu thật. Khi nguồn có vài dòng mô tả phía trên, hãy loại đúng số dòng trước rồi mới Promote.

### 7.2. Rename Columns

Đặt tên cột nhất quán, không nhập nhiều cách gọi cho cùng khái niệm:

| Nguồn | Tên chuẩn gợi ý |
|---|---|
| Mã SP, Product, ItemCode | ProductCode |
| Ngày bán, SaleDate, Date | OrderDate |
| SL, Qty, Quantity | Quantity |
| Thành tiền, Amount, NetValue | Chọn tên đúng định nghĩa, ví dụ LineAmount |

Không đổi tên cột chỉ vì tên đẹp hơn nếu các nguồn có ý nghĩa khác nhau. Ví dụ GrossSales, NetSales và CollectedAmount không nên cùng đổi thành Revenue khi định nghĩa khác nhau.

### 7.3. Trim và Clean cho text

Trong Power Query, chọn cột text rồi dùng **Transform → Format → Trim** để bỏ khoảng trắng đầu/cuối; **Clean** loại một số ký tự không in được.

Có thể dùng M:

~~~powerquery
Table.TransformColumns(
    PreviousStep,
    {
        {"ProductCode", each if _ = null then null else Text.Upper(Text.Trim(Text.Clean(_))), type text}
    }
)
~~~

Trim/Clean là các phép làm sạch hữu ích, nhưng không đảm bảo xử lý mọi ký tự Unicode ẩn như NBSP, narrow no-break space hoặc zero-width space. Nếu nguồn có các ký tự này, cần thay rõ bằng Text.Replace theo code point đã xác minh.

Ví dụ thay NBSP (U+00A0) bằng dấu cách:

~~~powerquery
Text.Replace([ProductCode], Character.FromNumber(160), " ")
~~~

Với mã định danh không được phép có khoảng trắng, có thể bỏ khoảng trắng theo hợp đồng sau khi đã xác nhận. Không dùng cùng quy tắc này cho tên người hoặc địa chỉ.

### 7.4. Replace Values không phải lúc nào cũng an toàn

Replace Values phù hợp khi thay một giá trị cụ thể đã hiểu rõ, chẳng hạn `Hủy` thành `CANCELLED`. Không thay toàn bộ text `N/A` thành 0 nếu `N/A` có thể có nghĩa không được cung cấp, không áp dụng hoặc lỗi nguồn.

Phân biệt:

- **0:** giá trị số bằng không đã được xác nhận.
- **null:** không có giá trị.
- **blank string:** chuỗi rỗng.
- **N/A:** trạng thái/nhãn nguồn cần quy định.
- **Error:** phép biến đổi hoặc chuyển kiểu thất bại.

## 8. Chọn kiểu dữ liệu và locale

Kiểu dữ liệu ảnh hưởng đến lọc, sắp xếp, nhóm, tính toán và mô hình dữ liệu. Đừng để Power Query tự suy đoán mà không kiểm tra.

| Trường | Kiểu thường dùng | Lưu ý |
|---|---|---|
| TransactionID | Text | Không tính toán như số; giữ số 0 đầu. |
| ProductCode | Text | Khóa định danh. |
| OrderDate | Date | Không giữ ngày dưới dạng chuỗi nếu cần nhóm theo kỳ. |
| Quantity | Whole Number | Xác minh số lượng có phần thập phân hay không. |
| UnitPrice | Fixed Decimal Number hoặc Decimal Number | Xác định độ chính xác tiền. |
| LineAmount | Fixed Decimal Number hoặc Decimal Number | Kiểm soát quy tắc làm tròn. |
| IsActive | True/False | Tránh nhiều biến thể text Yes/No nếu có thể. |
| Notes | Text | Giữ nguyên nội dung theo quy tắc. |

### 8.1. Using Locale

Khi chuỗi số hoặc ngày theo locale khác máy hiện tại:

1. Chọn cột.
2. Chọn **Data Type → Using Locale** hoặc **Change Type → Using Locale** tùy giao diện.
3. Chọn kiểu dữ liệu mong muốn.
4. Chọn locale khớp với định dạng nguồn.
5. Xác minh một số giá trị mẫu và tổng sau chuyển đổi.

Ví dụ:

- `1.234,56` có thể là số một nghìn hai trăm ba mươi bốn phẩy năm mươi sáu theo quy ước dùng dấu phẩy thập phân.
- `12/10/2026` có thể là ngày 12 tháng 10 hoặc ngày 10 tháng 12 tùy locale.

Không kết luận từ chuỗi nhìn thấy; xác nhận hợp đồng dữ liệu của hệ thống nguồn.

### 8.2. Chọn Fixed Decimal cho tiền

Với tiền tệ, cần xác định số chữ số thập phân và quy tắc làm tròn. **Fixed Decimal Number** trong Power Query/Power BI thường hữu ích cho các giá trị tiền cần độ chính xác cố định; Decimal Number là số dấu phẩy động. Chọn kiểu theo độ chính xác và khả năng của hệ thống downstream.

Không chỉ đổi định dạng hiển thị thành hai chữ số rồi cho rằng dữ liệu đã được làm tròn. Nếu nghiệp vụ yêu cầu làm tròn từng dòng hoặc sau khi cộng tổng, phải xác định rõ vị trí áp dụng quy tắc.

## 9. Lọc dòng và xử lý lỗi

### 9.1. Lọc dòng không hợp lệ

Ví dụ lọc bỏ dòng tiêu đề lặp trong file CSV:

- ProductCode bằng ProductCode là dấu hiệu có thể có header lặp.
- TransactionID trống có thể là dòng tổng hoặc dòng không hợp lệ.
- Ngày bán nằm ngoài phạm vi báo cáo có thể cần loại khỏi query chính.

Nhưng không xóa dòng chỉ vì thiếu một trường nếu dòng đó vẫn có giá trị kiểm toán. Có thể đưa dòng lỗi vào query ngoại lệ để chủ dữ liệu xử lý.

### 9.2. Remove Errors và Replace Errors

Power Query cho phép loại dòng có lỗi hoặc thay lỗi bằng giá trị khác. Hai hành động có ý nghĩa khác nhau:

- **Remove Errors:** loại dòng/cell lỗi khỏi kết quả theo phạm vi thao tác.
- **Replace Errors:** thay lỗi bằng một giá trị do người dùng chọn.

Không dùng Remove Errors như một cách “làm cho query chạy xanh” nếu dòng lỗi chứa doanh thu thật. Hãy xác định số dòng bị loại, tổng giá trị bị ảnh hưởng và chủ thể xử lý.

### 9.3. Tạo query ngoại lệ

Có thể tạo query tham chiếu từ query nguồn, sau đó lọc những dòng có lỗi, khóa thiếu hoặc không ánh xạ. Load query ngoại lệ ra worksheet riêng để:

- Xem file nguồn.
- Xem mã gốc và mã chuẩn.
- Xem lý do lỗi.
- Xem số tiền liên quan.
- Gán người xử lý và trạng thái.

Một query sạch để phân tích nên đi cùng một **đường xử lý ngoại lệ**; không biến việc loại dòng thành mất dấu dữ liệu.

## 10. Tách, gộp và thêm cột

### 10.1. Split Column

Dùng Split Column khi một cột chứa nhiều thành phần có cấu trúc rõ:

- `HN|SP-0001` → StoreCode, ProductCode.
- `2026-10` → Year, Month nếu cần.
- Họ tên hoặc địa chỉ chỉ tách khi có quy tắc đáng tin.

Chọn delimiter và kiểm tra các dòng có delimiter trong nội dung. Nếu dữ liệu có thể chứa dấu phân cách, cần quy tắc quote hoặc phương pháp parse đúng.

### 10.2. Merge Columns

Dùng Merge Columns khi cần tạo nhãn hoặc khóa ghép theo hợp đồng:

- StoreCode + MonthKey có thể tạo khóa kỳ/cửa hàng.
- Ghép họ tên để hiển thị không nên biến thành khóa chính nếu tên không duy nhất.

Nếu ghép hai trường để tạo khóa, thêm dấu phân cách không thể nhập nhằng hoặc dùng cấu trúc khóa nhiều cột trong phép Merge. Ví dụ ghép AB + 12 và A + B12 mà không có delimiter có thể cho cùng chuỗi AB12.

### 10.3. Add Custom Column

Ví dụ tính giá trị dòng:

~~~powerquery
[Quantity] * [UnitPrice]
~~~

Đặt tên LineAmount, kiểu tiền phù hợp. Trước khi tạo, xác minh Quantity và UnitPrice là số, null và lỗi đã có quy tắc.

Không tính LineAmount nếu nguồn đã có trường này mà chưa xác định nó là gross, net, có thuế hay sau chiết khấu. So sánh hai phép tính để phát hiện sai lệch thay vì âm thầm chọn một.

## 11. Append Queries và Merge Queries khác nhau thế nào?

Đây là hai thao tác quan trọng nhưng giải quyết hai bài toán khác nhau.

| Thao tác | Ý nghĩa | Ví dụ |
|---|---|---|
| **Append Queries** | Xếp các bảng cùng cấu trúc theo chiều dọc, thêm dòng. | Ghép giao dịch tháng 10, 11 và 12. |
| **Merge Queries** | Kết hợp bảng theo khóa, thêm thuộc tính từ bảng khác. | Nối giao dịch với danh mục để lấy tên sản phẩm. |

### 11.1. Append: thêm dòng

Giả sử:

**Sales_Oct**

| MaGD | ProductCode | Amount |
|---|---|---:|
| T001 | SP-0001 | 300.000 |
| T002 | SP-0002 | 200.000 |

**Sales_Nov**

| MaGD | ProductCode | Amount |
|---|---|---:|
| T003 | SP-0001 | 450.000 |
| T004 | SP-0003 | 100.000 |

Append tạo bảng bốn dòng. Power Query ghép theo tên cột; cột chỉ có ở một bảng có thể tạo null ở bảng kia. Vì vậy phải chuẩn hóa tên và kiểu cột trước khi Append.

### 11.2. Merge: thêm thuộc tính theo khóa

Bảng giao dịch có ProductCode; bảng danh mục có ProductCode và ProductName. Dùng Merge:

1. Chọn query giao dịch.
2. Chọn **Home → Merge Queries**.
3. Chọn query danh mục.
4. Chọn cột khóa tương ứng ở cả hai bảng.
5. Chọn loại join phù hợp.
6. Kiểm tra số dòng sau Merge.
7. Expand cột bảng lồng để lấy ProductName.

**Left Outer** thường dùng khi muốn giữ tất cả giao dịch và lấy thuộc tính danh mục nếu có. Dòng không khớp sẽ có null ở phần danh mục. Không chọn Inner Join nếu chưa xác định rõ cách xử lý giao dịch chưa có danh mục, vì Inner Join có thể làm các dòng đó biến mất khỏi kết quả.

### 11.3. Các loại Join thường gặp

| Join | Giữ lại |
|---|---|
| Left Outer | Tất cả dòng bảng trái và dòng khớp ở bảng phải. |
| Right Outer | Tất cả dòng bảng phải và dòng khớp ở bảng trái. |
| Full Outer | Tất cả dòng của hai bảng, có hoặc không có khớp. |
| Inner | Chỉ dòng có khóa khớp ở cả hai bảng. |
| Left Anti | Dòng bảng trái không có khóa khớp bên phải. |
| Right Anti | Dòng bảng phải không có khóa khớp bên trái. |

Left Anti rất hữu ích để lập **danh sách mã giao dịch chưa có trong danh mục**. Full Outer hữu ích cho đối soát hai danh mục, nhưng cần xử lý khóa null và trùng.

### 11.4. Cardinality và nguy cơ nhân bản dòng

Giả sử một giao dịch có ProductCode SP-0001, nhưng bảng danh mục chứa hai dòng cùng mã. Khi Merge, một giao dịch có thể được nhân thành hai dòng. Tổng doanh thu sau Merge bị tăng gấp đôi.

Trước Merge, xác minh khóa ở bảng tra cứu là duy nhất theo grain mong muốn. Sau Merge, so sánh số dòng và tổng tiền trước/sau. **Merge không tự bảo đảm quan hệ một-một.**

## 12. Unpivot: chuyển dữ liệu ngang thành dữ liệu dọc

Một bảng mục tiêu thường được trình bày theo tháng thành nhiều cột:

| StoreCode | Oct_2026 | Nov_2026 | Dec_2026 |
|---|---:|---:|---:|
| HN | 2.200.000 | 2.400.000 | 2.500.000 |
| DN | 1.600.000 | 1.700.000 | 1.800.000 |

Bố cục này tiện cho người đọc nhưng khó mở rộng mô hình dữ liệu khi có thêm tháng. Dùng **Unpivot Columns** hoặc **Unpivot Other Columns** để chuyển thành:

| StoreCode | Attribute | Target |
|---|---|---:|
| HN | Oct_2026 | 2.200.000 |
| HN | Nov_2026 | 2.400.000 |
| HN | Dec_2026 | 2.500.000 |
| DN | Oct_2026 | 1.600.000 |
| DN | Nov_2026 | 1.700.000 |
| DN | Dec_2026 | 1.800.000 |

Sau đó tách Attribute thành Month/Year hoặc chuyển thành Date chuẩn. Bảng dọc giúp:

- Thêm kỳ mới mà không phải thêm một measure cho từng cột.
- Dùng cùng một cột Target cho nhiều tháng.
- Join với Date dimension theo ngày/kỳ.
- Phân tích theo cửa hàng, tháng và nhóm.

Không Unpivot các cột định danh như StoreCode hoặc Region. Chọn đúng cột cần giữ làm khóa và kiểm tra kết quả.

## 13. Ví dụ xuyên suốt: xây dựng fact Sales từ dữ liệu giao dịch

Dùng bộ dữ liệu giả định để minh họa các bước. Đơn vị tiền là **VND**; một dòng là một giao dịch bán hàng ở cấp dòng đơn. PAID được tính vào doanh thu vận hành trong ví dụ; CANCELLED không tính.

### 13.1. Nguồn SalesRaw

| MaGD | NgayBan | CuaHang | MaSP_Goc | SoLuong | DonGiaVND | TrangThai |
|---|---|---|---|---:|---:|---|
| T001 | 2026-10-01 | HN | ` sp-0001 ` | 2 | 150.000 | PAID |
| T002 | 2026-10-02 | HN | `sp-0002` | 1 | 200.000 | PAID |
| T003 | 2026-10-03 | DN | `SP - 0003` | 3 | 100.000 | PAID |
| T004 | 2026-10-03 | DN | SP-0009 | 1 | 90.000 | PAID |
| T005 | 2026-10-04 | HN | SP-0001 | 1 | 150.000 | CANCELLED |
| T006 | 2026-10-05 | DN | SP-0002 | 2 | 200.000 | PAID |

### 13.2. Danh mục Product

| ProductCode | ProductName | Category |
|---|---|---|
| SP-0001 | Laptop A | Máy tính |
| SP-0002 | Chuột B | Phụ kiện |
| SP-0003 | Bàn phím C | Phụ kiện |

Mã SP-0009 đúng mẫu nhưng chưa có trong danh mục. Đây là **ngoại lệ mapping**, không phải lý do xóa giao dịch khỏi dữ liệu nguồn.

### 13.3. Bước biến đổi đề xuất

1. Kết nối SalesRaw và Product.
2. Đặt ProductCode là Text; OrderDate là Date; Quantity là Whole Number; UnitPrice là Fixed Decimal/Decimal phù hợp.
3. Trim/Clean và chuẩn hóa ProductCode.
4. Chuẩn hóa Status thành giá trị kiểm soát như PAID/CANCELLED.
5. Kiểm tra MaGD trống hoặc trùng.
6. Tạo LineAmount = Quantity × UnitPrice.
7. Merge Sales với Product bằng ProductCode, chọn Left Outer.
8. Expand ProductName và Category.
9. Đưa dòng không khớp vào query ngoại lệ hoặc giữ cột mapping status.
10. Đối soát doanh thu PAID nguồn, đã ánh xạ và chưa ánh xạ.

### 13.4. M code minh họa cho bước làm sạch và tính dòng

Ví dụ sau giả định query trước đó đã có các cột tên như trong bảng nguồn và kiểu dữ liệu đã được xử lý phù hợp:

~~~powerquery
let
    Source = Excel.CurrentWorkbook(){[Name="tblSales"]}[Content],
    Typed = Table.TransformColumnTypes(
        Source,
        {
            {"MaGD", type text},
            {"NgayBan", type date},
            {"CuaHang", type text},
            {"MaSP_Goc", type text},
            {"SoLuong", Int64.Type},
            {"DonGiaVND", Currency.Type},
            {"TrangThai", type text}
        }
    ),
    CleanedCode = Table.TransformColumns(
        Typed,
        {
            {
                "MaSP_Goc",
                each if _ = null then null
                     else Text.Upper(Text.Remove(Text.Trim(_), {" "})),
                type text
            }
        }
    ),
    Renamed = Table.RenameColumns(
        CleanedCode,
        {{"MaSP_Goc", "ProductCode"}}
    ),
    AddedAmount = Table.AddColumn(
        Renamed,
        "LineAmount",
        each [SoLuong] * [DonGiaVND],
        Currency.Type
    )
in
    AddedAmount
~~~

Đây là M code minh họa cho nguồn Excel Table. Nếu nguồn là CSV hoặc Folder, bước Source khác. Đoạn Text.Remove ở ví dụ bỏ dấu cách ASCII theo hợp đồng mã; nếu dữ liệu có NBSP, narrow no-break hoặc zero-width, phải thay các ký tự đó có chủ đích trước khi kiểm tra. Không dùng công thức này làm sạch mọi loại văn bản.

### 13.5. Merge với Product và giữ dòng chưa khớp

Ví dụ query `SalesPrepared` đã có cột ProductCode và query `ProductPrepared` có ProductCode/ProductName/Category:

~~~powerquery
let
    Source = SalesPrepared,
    Merged = Table.NestedJoin(
        Source,
        {"ProductCode"},
        ProductPrepared,
        {"ProductCode"},
        "Product",
        JoinKind.LeftOuter
    ),
    Expanded = Table.ExpandTableColumn(
        Merged,
        "Product",
        {"ProductName", "Category"},
        {"ProductName", "Category"}
    ),
    AddedMappingStatus = Table.AddColumn(
        Expanded,
        "MappingStatus",
        each if [ProductName] = null
             then "UNMAPPED"
             else "MAPPED",
        type text
    )
in
    AddedMappingStatus
~~~

Để đoạn này cho kết quả đúng, `ProductPrepared[ProductCode]` phải duy nhất. Nếu không, Merge có thể nhân bản giao dịch. Nên tạo query kiểm tra duplicate riêng cho Product trước khi Merge.

## 14. Đối soát số liệu sau biến đổi

Tính giá trị dòng từ dữ liệu:

| MaGD | LineAmountVND | TrangThai | Mapping |
|---|---:|---|---|
| T001 | 300.000 | PAID | MAPPED |
| T002 | 200.000 | PAID | MAPPED |
| T003 | 300.000 | PAID | MAPPED |
| T004 | 90.000 | PAID | UNMAPPED |
| T005 | 150.000 | CANCELLED | MAPPED |
| T006 | 400.000 | PAID | MAPPED |

Kết quả chuẩn:

~~~text
PAID source = 300.000 + 200.000 + 300.000 + 90.000 + 400.000
            = 1.290.000 VND

PAID mapped = 300.000 + 200.000 + 300.000 + 400.000
            = 1.200.000 VND

PAID unmapped = 90.000 VND

Reconciliation:
1.200.000 + 90.000 = 1.290.000 VND

CANCELLED = 150.000 VND
All statuses = 1.290.000 + 150.000
             = 1.440.000 VND
~~~

Có thể tạo ba query hoặc ba measure kiểm soát:

- `Sales_PAID_Source`: doanh thu PAID trước Merge.
- `Sales_PAID_Mapped`: doanh thu PAID có MappingStatus = MAPPED.
- `Sales_PAID_Unmapped`: doanh thu PAID có MappingStatus = UNMAPPED.

Đối soát:

**Sales_PAID_Source = Sales_PAID_Mapped + Sales_PAID_Unmapped**

Nếu không bằng, kiểm tra dòng bị loại, trạng thái chưa chuẩn hóa, khóa null, duplicate sau Merge hoặc logic filter. Không chỉ nhìn tổng cuối cùng; phải biết số dòng và giá trị nào bị ảnh hưởng.

### 14.1. Kiểm tra số dòng trước và sau Merge

Trong ví dụ, nguồn có 6 dòng. Sau Left Outer Merge với danh mục Product duy nhất, kết quả vẫn phải có 6 dòng.

Nếu kết quả có 7 dòng, khả năng cao có ProductCode trùng trong danh mục hoặc cấu trúc join không đúng. Nếu kết quả chỉ có 5 dòng, có thể đã dùng Inner Join hoặc một bước lọc làm mất giao dịch. So sánh:

- Row count trước Merge.
- Row count sau Merge.
- Số khóa MAPPED/UNMAPPED.
- Tổng LineAmount của từng trạng thái.
- Danh sách transaction ID không còn xuất hiện.

## 15. Load To: nạp kết quả vào đâu?

Sau khi hoàn tất biến đổi, chọn **Close & Load** hoặc **Close & Load To...** trong Excel. Tùy loại query và phiên bản, có thể chọn:

| Đích | Khi dùng |
|---|---|
| **Table in worksheet** | Bảng kết quả cần xem hoặc dùng trong công thức Excel. |
| **Only Create Connection** | Query trung gian, không cần tạo bảng worksheet. |
| **Add this data to the Data Model** | Dùng dữ liệu trong mô hình dữ liệu, PivotTable hoặc Power Pivot. |

Trong Power BI Desktop, query được nạp vào mô hình dữ liệu của file PBIX khi bật Enable Load; có thể tắt load cho query staging chỉ dùng làm bước trung gian.

### 15.1. Staging và final query

Có thể tổ chức:

- `stg_Sales_Raw`: kết nối nguồn và chuẩn hóa tối thiểu.
- `stg_Product_Raw`: kết nối danh mục.
- `dim_Product`: danh mục đã kiểm tra khóa.
- `fact_Sales`: giao dịch đã biến đổi và Merge.
- `audit_Sales_Exceptions`: các dòng cần xử lý.

Staging query thường chỉ cần connection; query dùng phân tích mới được Load vào Data Model/worksheet. Điều này giảm bảng trùng và giúp mô hình dễ hiểu.

### 15.2. Không nạp cùng dữ liệu nhiều lần không cần thiết

Nếu cả query staging và query final đều Load thành bảng worksheet, workbook có thể chứa các bản dữ liệu lặp, tăng dung lượng và làm người dùng chọn nhầm nguồn. Chỉ Load những bảng có mục đích sử dụng rõ ràng.

### 15.3. Load trong Excel và Power BI tạo ra đầu ra khác nhau

| Nội dung | Excel | Power BI |
|---|---|---|
| **Đích chính** | Worksheet, connection hoặc Excel Data Model. | Semantic model của file Power BI khi bật Enable Load. |
| **Bảng trung gian** | Có thể để Only Create Connection để query khác tham chiếu. | Có thể tắt Enable Load cho staging query chỉ phục vụ query khác. |
| **Phân tích tiếp** | Công thức ô, Table, PivotTable, chart hoặc Power Pivot. | Quan hệ model, measure DAX, visual, filter và drill-through. |
| **Đơn vị phân phối** | Workbook chứa query và/hoặc kết quả. | Report/model được publish và chia sẻ qua Power BI Service theo quyền. |
| **Thay đổi thủ công** | Người dùng có thể thêm ghi chú/cột vào workbook; cần tránh ghi đè vùng query khi Refresh. | Người xem thường tương tác với report; chỉnh sửa dữ liệu nguồn cần một quy trình riêng. |

Trong Excel, chọn **Table in worksheet** khi người dùng cần xem và thao tác trực tiếp với bảng kết quả. Chọn **Only Create Connection** khi query là lớp trung gian. Chọn **Add this data to the Data Model** khi cần quan hệ và phân tích nhiều bảng bằng PivotTable/Power Pivot.

Trong Power BI Desktop, staging query thường tắt **Enable Load**; các bảng fact/dimension cần phân tích mới được nạp vào semantic model. Tắt load không có nghĩa query bị xóa: query vẫn có thể được dùng làm bước nguồn cho query khác. Kiểm tra dependency trước khi xóa hoặc đổi tên.

**Không chọn worksheet chỉ vì muốn nhìn thấy dữ liệu.** Nếu bảng rất lớn hoặc người dùng chủ yếu cần KPI, có thể nạp vào Data Model/semantic model thay vì tạo thêm một bảng worksheet nặng. Worksheet Excel có giới hạn số hàng trên mỗi sheet; mô hình dữ liệu có giới hạn riêng phụ thuộc bộ nhớ và môi trường.

### 15.4. Chọn theo việc người nhận cần làm

- Nếu người nhận cần lọc, sửa công thức, thêm cột phân tích và gửi lại workbook, ưu tiên Excel.
- Nếu người nhận cần xem cùng một định nghĩa KPI, lọc theo cửa hàng và tương tác với dashboard, ưu tiên Power BI.
- Nếu người nhận cần cả hai, xác định rõ bảng/semantic model nào là nguồn chuẩn; tránh để workbook và PBIX tự tính hai phiên bản chỉ số.
- Nếu cần xuất chi tiết từ Power BI để kiểm tra, xác định giới hạn export và quyền dữ liệu trước khi thiết kế quy trình.

## 16. Refresh và vận hành định kỳ

Trong Excel, dùng **Data → Refresh All** hoặc Refresh trên query/connection. Trong Power BI Desktop, dùng **Home → Refresh**. Khi publish lên Power BI Service, lịch Refresh và cổng kết nối (gateway) phụ thuộc loại nguồn và cấu hình workspace.

### 16.1. Ai chịu trách nhiệm Refresh?

| Môi trường | Nơi thực hiện | Người/vai trò thường chịu trách nhiệm |
|---|---|---|
| Excel workbook | Người dùng mở workbook và chọn Refresh/Refresh All; một số connection có tùy chọn refresh khi mở hoặc theo chu kỳ. | Chủ workbook hoặc nhóm vận hành báo cáo. |
| Power BI Desktop | Người phát triển chọn Refresh trong file PBIX để kiểm tra dữ liệu và mô hình cục bộ. | Người phát triển/BI analyst. |
| Power BI Service | Semantic model đã publish được cấu hình lịch refresh hoặc refresh theo cách được hỗ trợ. | Chủ sở hữu semantic model hoặc quản trị workspace. |

**Refresh trong Power BI Desktop không tự cấu hình lịch refresh trên Power BI Service.** Sau khi publish, phải kiểm tra credential, gateway nếu nguồn cần gateway, lịch refresh, lịch sử refresh và quyền của chủ sở hữu. Khả năng và tần suất refresh phụ thuộc connector, tenant, license/capacity và chính sách tổ chức.

### 16.2. So sánh vòng đời Refresh

| Bước | Excel | Power BI |
|---|---|---|
| Kiểm tra trước refresh | File/connection có tồn tại, người mở có quyền, query còn đúng schema. | Nguồn khả dụng, credential, gateway, privacy và cấu hình semantic model. |
| Chạy refresh | Refresh query/connection trong workbook. | Refresh trong Desktop khi phát triển; refresh model đã publish trên Service theo cấu hình. |
| Xác minh | Kiểm tra bảng đã nạp, PivotTable/Data Model, công thức phụ thuộc và tổng đối soát. | Kiểm tra refresh history, row count/control totals, measure và report sau refresh. |
| Phân phối | Lưu và chia sẻ đúng phiên bản workbook. | Publish/update report và đảm bảo người xem có quyền/licensing phù hợp. |

### 16.3. Refresh không thay thế kiểm soát chất lượng

Refresh thành công chỉ cho biết quy trình truy vấn đã chạy đến trạng thái hoàn tất theo host. Nó không tự chứng minh:

- Đủ file của tất cả cửa hàng hoặc đủ ngày trong kỳ.
- Không có file bị gửi lặp.
- Trạng thái PAID/CANCELLED/REFUNDED được diễn giải đúng.
- Khóa danh mục duy nhất và mọi giao dịch đã ánh xạ.
- Tổng nguồn khớp với tổng đã phân loại.
- Người xem nhận đúng phiên bản và đúng quyền.

Ở cả Excel và Power BI, hãy lưu **source cutoff, file count, row count, số lỗi, số mã chưa ánh xạ, tổng kiểm soát và thời điểm refresh**. Nếu có ngoại lệ trọng yếu, thể hiện trạng thái rõ thay vì chỉ dựa vào biểu tượng Refresh thành công.

Trước khi Refresh, cần kiểm tra:

- File nguồn có tồn tại và đã hoàn tất ghi.
- Đường dẫn/URL/connection string còn đúng.
- Người chạy có quyền đọc.
- Credential chưa hết hạn.
- Schema và tên cột không thay đổi ngoài hợp đồng.
- Kỳ dữ liệu và source cutoff đúng yêu cầu.
- File backup/tạm không bị Combine nhầm.
- Query không đọc lại output do chính nó tạo ra.

### 16.4. Refresh thành công không đồng nghĩa báo cáo đúng

Refresh có thể hoàn tất nhưng vẫn có:

- Thiếu file của một cửa hàng.
- Dữ liệu lặp do file được gửi hai lần.
- Kỳ mới nhưng mục tiêu vẫn là kỳ cũ.
- Trạng thái giao dịch mới chưa được map.
- Số tiền đọc sai locale.
- Một bước lọc đã loại giao dịch có giá trị.

Vì vậy, cần lưu trạng thái refresh cùng **row count, source cutoff, file count, tổng doanh thu và số ngoại lệ**.

### 16.5. Refresh-on-open và refresh định kỳ

Excel có thể cung cấp thiết lập Refresh data when opening the file hoặc Refresh every N minutes tùy loại connection. Chỉ bật khi hiểu tải nguồn, quyền, hiệu năng và tác động. Không đặt lịch quá dày nếu nguồn không cần cập nhật thường xuyên.

## 17. Parameters, đường dẫn và tính tái sử dụng

Thay vì viết cố định đường dẫn vào nhiều query, có thể dùng **Power Query Parameter** cho:

- Thư mục nguồn.
- Ngày bắt đầu/kết thúc.
- Môi trường test/production.
- Tên file hoặc schema.
- Ngưỡng kiểm tra.

Ví dụ một tham số `pFolderPath` chứa đường dẫn thư mục. Query Folder tham chiếu tham số này. Khi chuyển máy hoặc thư mục, người vận hành cập nhật tham số thay vì sửa nhiều bước.

### 17.1. Không dùng tham số để che thay đổi nguồn

Nếu nguồn chuyển từ CSV sang file có cột khác, đổi tham số đường dẫn không giải quyết schema mismatch. Cần kiểm tra cấu trúc và cập nhật quy trình biến đổi có phiên bản.

### 17.2. Relative path và môi trường

Đường dẫn cục bộ có thể khác giữa máy người tạo báo cáo và máy người Refresh. Với quy trình nhóm, nên dùng nguồn lưu trữ được tổ chức hỗ trợ và quyền truy cập rõ ràng. Power BI Service có thể cần gateway với nguồn on-premises; không giả định đường dẫn ổ đĩa của máy cá nhân luôn truy cập được từ Service.

## 18. Privacy Levels và bảo mật nguồn

Power Query có thể kết hợp dữ liệu từ nhiều nguồn. **Privacy Levels** giúp kiểm soát cách dữ liệu từ một nguồn được chia sẻ khi truy vấn kết hợp nguồn khác.

Các mức thường gặp trong giao diện:

- **Public:** dữ liệu có thể được chia sẻ theo phạm vi công khai.
- **Organizational:** dữ liệu nội bộ tổ chức.
- **Private:** dữ liệu nhạy cảm, hạn chế chia sẻ.

Chọn mức phù hợp chính sách dữ liệu và quyền của tổ chức. Không chọn Public cho file chứa giao dịch khách hàng chỉ để vượt qua lỗi Formula Firewall hoặc lỗi kết hợp nguồn. Cần xem xét credential, quyền file, gateway và chính sách bảo mật.

## 19. Query folding và hiệu năng

Với một số nguồn dữ liệu như SQL Server, Power Query có thể đẩy một phần phép biến đổi về hệ thống nguồn. Khả năng này gọi là **query folding**. Khi folding xảy ra, hệ thống nguồn có thể lọc/biến đổi dữ liệu trước khi trả về, giảm lượng dữ liệu tải về.

Các lưu ý:

- Query folding phụ thuộc connector và các bước biến đổi.
- Không phải mọi bước M đều fold được.
- Một bước tùy chỉnh hoặc hàm không được hỗ trợ có thể ngắt folding.
- Thứ tự bước có thể ảnh hưởng khả năng folding.
- Với CSV/Excel file, không có cơ sở dữ liệu nguồn để đẩy phép tính về như SQL.

Đối với nguồn lớn, nên lọc cột và dòng sớm khi điều đó không thay đổi logic, kiểm tra query folding indicator/view native query nếu connector hỗ trợ, và đo thời gian Refresh thực tế. Không hy sinh kiểm soát chất lượng chỉ để query chạy nhanh.

## 20. Thiết kế quy trình có thể kiểm toán

Một query dùng trong báo cáo quản trị cần lưu được:

| Kiểm soát | Câu hỏi |
|---|---|
| Source | Đọc file/bảng nào, ở đâu? |
| Source cutoff | Dữ liệu đến thời điểm nào? |
| Schema | Header và kiểu dữ liệu có đúng hợp đồng? |
| Row count | Bao nhiêu dòng vào, bao nhiêu dòng ra? |
| Key quality | Khóa trống/trùng/không có danh mục bao nhiêu? |
| Errors | Có bao nhiêu lỗi chuyển kiểu hoặc biến đổi? |
| Reconciliation | Tổng nguồn = mapped + unmapped + nhóm được định nghĩa? |
| Refresh | Lần cuối thành công lúc nào, theo credential nào? |
| Ownership | Ai sở hữu nguồn, query và ngoại lệ? |
| Version | Quy tắc M nào đang được dùng? |

Nên có query kiểm soát riêng thay vì chỉ kiểm tra bảng cuối. Với dữ liệu quan trọng, lưu log batch hoặc snapshot kiểm soát theo kỳ.

## 21. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Formula.Firewall hoặc lỗi privacy | Kết hợp nguồn có Privacy Levels/credential không tương thích. | Xem chính sách nguồn và cấu hình privacy phù hợp. |
| Column not found | Header đổi, Promote Headers sai hoặc nguồn thiếu cột. | Kiểm tra schema và bước Navigation/Promoted Headers. |
| DataFormat.Error | Không chuyển được kiểu ngày/số hoặc có text ngoài dự kiến. | Using Locale, kiểm tra lỗi và đưa ngoại lệ ra riêng. |
| File Combine lỗi | Một file có schema, encoding hoặc header khác. | Lọc file, kiểm tra sample file và chuẩn hóa nguồn. |
| Số dòng tăng sau Merge | Khóa bảng tra cứu bị trùng. | Kiểm tra uniqueness trước join, đối soát row count. |
| Số dòng giảm sau Merge | Dùng Inner Join hoặc lọc dòng không khớp. | Dùng Left Outer khi cần giữ fact, lập query anti join. |
| Doanh thu thấp hơn nguồn | Dòng bị loại, trạng thái chưa chuẩn hóa hoặc mã không ánh xạ. | Đối soát mapped + unmatched và xem exception query. |
| Ngày đảo tháng/ngày | Locale đọc sai. | Change Type Using Locale theo nguồn. |
| Mã mất số 0 đầu | Cột mã bị suy đoán kiểu số. | Đặt Text sớm, xác minh nguồn gốc. |
| Refresh yêu cầu đăng nhập | Credential hết hạn hoặc người dùng không có quyền. | Xác thực lại theo quy trình bảo mật. |
| Refresh không thấy file mới | Folder path/filter sai hoặc file chưa ghi xong. | Kiểm tra folder, filter và thời điểm tạo file. |
| Query quá chậm | Tải quá nhiều cột/dòng, không folding, bước nặng. | Lọc sớm, giảm cột, xem folding và đo lại. |
| Query báo thành công nhưng thiếu cửa hàng | Thiếu file nguồn không tạo lỗi query. | Kiểm tra danh sách cửa hàng/file kỳ vọng và file count. |
| Null bị đổi thành 0 | Replace Values không phân biệt thiếu và không phát sinh. | Giữ null/exception riêng và định nghĩa ZERO_CONFIRMED. |

## 22. Bài tập độc lập: nhập ba file cửa hàng và đối soát doanh thu

Một nhóm BI nhận ba file CSV từ cửa hàng HN và DN trong tháng 10/2026. Mỗi dòng là một giao dịch; đơn vị tiền là VND. PAID được tính vào doanh thu vận hành của bài; CANCELLED không tính.

### 22.1. Dữ liệu đầu vào

**Sales_HN.csv**

| MaGD | NgayBan | MaSP | SoLuong | DonGia | TrangThai |
|---|---|---|---:|---:|---|
| H001 | 2026-10-01 | SP-0001 | 2 | 150.000 | PAID |
| H002 | 2026-10-02 | sp-0002 | 1 | 200.000 | PAID |
| H003 | 2026-10-03 | SP-0001 | 1 | 150.000 | CANCELLED |

**Sales_DN_A.csv**

| MaGD | NgayBan | MaSP | SoLuong | DonGia | TrangThai |
|---|---|---|---:|---:|---|
| D001 | 2026-10-01 | SP-0003 | 3 | 100.000 | PAID |
| D002 | 2026-10-02 | SP-0009 | 1 | 90.000 | PAID |

**Sales_DN_B.csv**

| MaGD | NgayBan | MaSP | SoLuong | DonGia | TrangThai |
|---|---|---|---:|---:|---|
| D003 | 2026-10-04 | SP-0002 | 2 | 200.000 | PAID |
| D004 | 2026-10-05 | SP-0003 | 1 | 100.000 | PAID |

Danh mục Product:

| ProductCode | ProductName |
|---|---|
| SP-0001 | Laptop A |
| SP-0002 | Chuột B |
| SP-0003 | Bàn phím C |

### 22.2. Yêu cầu

1. Nêu quy trình nhập ba file từ một folder và Append thành một query.
2. Nêu những cột cần đặt kiểu dữ liệu và kiểu tương ứng.
3. Viết hoặc mô tả bước chuẩn hóa mã sản phẩm và trạng thái.
4. Giải thích vì sao dùng Left Outer Merge với danh mục Product.
5. Tính LineAmount từng dòng và xác định PAID mapped/unmapped.
6. Tính doanh thu PAID nguồn, mapped và unmapped.
7. Nếu DN_B được đặt trong folder nhưng file đó là bản sao của cùng dữ liệu đã nhập, dấu hiệu nào giúp phát hiện?
8. Nếu danh mục có hai dòng SP-0002, điều gì có thể xảy ra sau Merge?
9. Nêu ít nhất sáu kiểm soát trước khi Load và công bố.

### 22.3. Đáp án tự đối chiếu

**Câu 1.** Dùng From Folder, lọc chỉ ba file CSV được duyệt, bỏ file tạm/backup, Combine & Transform, giữ Source.Name, kiểm tra sample file và Append theo schema chung.

**Câu 2.**

- MaGD: Text.
- NgayBan: Date.
- MaSP: Text.
- SoLuong: Whole Number.
- DonGia: Fixed Decimal/Decimal theo quy tắc tiền.
- TrangThai: Text hoặc chuẩn hóa thành danh mục trạng thái.
- LineAmount: Fixed Decimal/Decimal.

**Câu 3.** Trim/Clean, xử lý khoảng trắng đặc biệt đã biết, UPPER mã theo hợp đồng, kiểm tra mẫu SP- cộng bốn chữ số. Chuẩn hóa status về PAID/CANCELLED; không tự coi trạng thái lạ là PAID.

**Câu 4.** Left Outer giữ toàn bộ giao dịch kể cả SP-0009 chưa có danh mục. Inner Join có thể làm dòng D002 biến mất, khiến doanh thu nguồn giảm mà không rõ nguyên nhân.

**Câu 5.**

| MaGD | LineAmountVND | Trạng thái | Mapping |
|---|---:|---|---|
| H001 | 300.000 | PAID | MAPPED |
| H002 | 200.000 | PAID | MAPPED |
| H003 | 150.000 | CANCELLED | MAPPED |
| D001 | 300.000 | PAID | MAPPED |
| D002 | 90.000 | PAID | UNMAPPED |
| D003 | 400.000 | PAID | MAPPED |
| D004 | 100.000 | PAID | MAPPED |

**Câu 6.**

~~~text
PAID source = 300.000 + 200.000 + 300.000 + 90.000 + 400.000 + 100.000
            = 1.390.000 VND

PAID mapped = 300.000 + 200.000 + 300.000 + 400.000 + 100.000
            = 1.300.000 VND

PAID unmapped = 90.000 VND

1.300.000 + 90.000 = 1.390.000 VND
CANCELLED = 150.000 VND
All statuses = 1.540.000 VND
~~~

**Câu 7.** Giữ Source.Name, MaGD và kiểm tra khóa giao dịch trùng. Nếu cùng MaGD và nội dung xuất hiện ở hai file, có thể là file gửi lại hoặc hai bản dữ liệu chồng lặp. Không tự xóa chỉ theo MaGD nếu ID không duy nhất toàn hệ thống; xác định khóa giao dịch thực và chính sách dedup.

**Câu 8.** Một dòng giao dịch SP-0002 có thể khớp hai dòng danh mục và bị nhân bản sau Merge. Doanh thu bị tăng. Phải kiểm tra danh mục duy nhất trước join và so sánh row count/tổng tiền sau join.

**Câu 9.** Tối thiểu: số file kỳ vọng; schema; row count trước/sau Append; khóa giao dịch trống/trùng; kiểu ngày/số; số mã không ánh xạ; duplicate danh mục; mapped + unmapped = source; status filter; source cutoff và refresh timestamp.

## 23. Case study: chọn Excel hay Power BI cho kết quả cuối

Một doanh nghiệp có 12 cửa hàng. Mỗi ngày, hệ thống POS xuất file giao dịch; danh mục sản phẩm được quản lý trong workbook riêng. Nhóm BI đang cân nhắc nơi đặt Power Query và cách phân phối kết quả.

### 23.1. Ba nhu cầu khác nhau

| Nhu cầu | Người dùng và đầu ra | Ràng buộc |
|---|---|---|
| **A. Báo cáo đối soát tháng** | Một analyst ghép file, kiểm tra mã chưa ánh xạ, tạo PivotTable và gửi workbook cho kế toán. | Người nhận cần xem dòng chi tiết, thêm ghi chú và tự lọc. |
| **B. Dashboard vận hành** | Quản lý 12 cửa hàng và ban điều hành xem KPI hằng ngày trên dashboard chung. | Mỗi quản lý chỉ được xem cửa hàng thuộc phạm vi; dữ liệu lấy từ POS và cơ sở dữ liệu nội bộ. |
| **C. Dashboard và hồ sơ kiểm tra** | Ban điều hành xem KPI trên Power BI; nhóm kiểm soát cần bảng chi tiết để điều tra ngoại lệ. | Số tổng hợp phải thống nhất; bảng chi tiết phải có quyền truy cập phù hợp. |

### 23.2. Câu hỏi cần trả lời trước khi chọn

1. Kết quả cuối là workbook để chỉnh sửa hay dashboard để xem?
2. Bao nhiêu người sử dụng và họ có cần quyền xem khác nhau không?
3. Có cần một semantic model dùng chung cho nhiều báo cáo không?
4. Ai sẽ Refresh và ai xử lý khi nguồn thay đổi schema hoặc credential hết hạn?
5. Dữ liệu có cần gateway, lịch refresh, audit trail hoặc quản trị workspace không?
6. Người dùng cần thêm ghi chú/chỉnh sửa dữ liệu ở đâu và ai phê duyệt thay đổi?

### 23.3. Đáp án và quyết định

- **Nhu cầu A: chọn Excel.** Đầu ra là workbook đối soát chi tiết, người dùng tiếp tục lọc, ghi chú và tạo PivotTable. Power Query nạp bảng sạch vào worksheet hoặc Data Model tùy khối lượng và cấu trúc.
- **Nhu cầu B: chọn Power BI.** Đầu ra là dashboard dùng chung, có nhiều người xem và phân quyền theo cửa hàng. Power Query chạy trong Power BI Desktop để chuẩn bị bảng; mô hình, measure và RLS được thiết kế trong semantic model; sau publish, cấu hình refresh trên Service và gateway nếu nguồn yêu cầu.
- **Nhu cầu C: kết hợp.** Power BI là nơi công bố KPI chuẩn; Excel là công cụ đối soát chi tiết. Xác định một nguồn chuẩn và cách xuất/đọc chi tiết được phê duyệt. Không để hai workbook và PBIX tự duy trì hai phiên bản quy tắc M mà không có quản lý thay đổi.

### 23.4. Điều gì khiến quyết định thay đổi?

Một quy trình ban đầu dùng Excel có thể chuyển sang Power BI khi số người xem tăng, cần phân quyền theo hàng, cần semantic model dùng chung hoặc cần lịch refresh sau publish. Một báo cáo Power BI có thể vẫn cần Excel cho phân tích ad-hoc và hồ sơ kiểm tra. **Sự thay đổi nằm ở nơi sử dụng kết quả và cách vận hành**, không chỉ ở số dòng dữ liệu.

## 24. Checklist chọn môi trường và vận hành Power Query

- [ ] Đã ghi nguồn, đường dẫn, quyền truy cập và kỳ dữ liệu.
- [ ] Có hợp đồng schema: tên cột, kiểu dữ liệu, đơn vị và ý nghĩa.
- [ ] Đã chọn đúng Table/Sheet/CSV delimiter và encoding.
- [ ] Với Folder, đã lọc file tạm, backup và file ngoài phạm vi.
- [ ] Đã giữ Source.Name/Batch để truy vết nguồn.
- [ ] Đã kiểm tra header, dòng tiêu đề lặp và schema thay đổi.
- [ ] Đã đặt kiểu dữ liệu có chủ đích, dùng locale đúng cho ngày và số.
- [ ] Mã định danh được giữ Text, không mất số 0 đầu.
- [ ] Đã xử lý khoảng trắng/ký tự ẩn theo hợp đồng, không xóa tùy tiện.
- [ ] Đã phân biệt null, blank, zero, N/A và Error.
- [ ] Dòng lỗi có query ngoại lệ hoặc log, không bị xóa âm thầm.
- [ ] Append chỉ ghép các bảng có schema tương thích.
- [ ] Merge dùng đúng khóa và đúng Join kind.
- [ ] Khóa ở bảng tra cứu đã kiểm tra uniqueness trước Merge.
- [ ] Row count và tổng tiền trước/sau Merge đã đối soát.
- [ ] Unpivot giữ đúng các cột định danh.
- [ ] Công thức M và Applied Steps có thể đọc, giải thích và duy trì.
- [ ] Staging query không Load thừa nếu chỉ dùng làm trung gian.
- [ ] Refresh dùng đúng credential, privacy level, gateway và source cutoff.
- [ ] Đã kiểm tra số file, số dòng, ngoại lệ và trạng thái Refresh.
- [ ] Query folding/hiệu năng đã được xem xét với nguồn lớn.
- [ ] Có log phiên bản quy tắc, người sở hữu và thời điểm cập nhật.
- [ ] Dashboard chỉ công bố khi mapped + unmapped và tổng nguồn đối soát được.
- [ ] Đã chọn Excel/Power BI theo nơi sử dụng kết quả, số người dùng và nhu cầu phân phối.
- [ ] Đã xác định worksheet, Excel Data Model hay Power BI semantic model là đích nạp.
- [ ] Đã phân biệt Power Query với mô hình dữ liệu, DAX, RLS và lớp báo cáo.
- [ ] Nếu dùng Power BI Service, đã kiểm tra quyền chia sẻ, license/capacity, credential và gateway.
- [ ] Nếu kết hợp Excel và Power BI, đã xác định nguồn chuẩn và chủ sở hữu quy tắc biến đổi để tránh hai phiên bản KPI.

## 25. Tài liệu tham khảo kỹ thuật

Giao diện và khả năng connector có thể khác giữa Excel, Power BI Desktop và Power BI Service. Đối chiếu tài liệu Microsoft hiện hành khi triển khai:

1. [What is Power Query?](https://learn.microsoft.com/power-query/power-query-what-is-power-query) — tổng quan về kết nối và biến đổi dữ liệu.
2. [Power Query documentation](https://learn.microsoft.com/power-query/) — hướng dẫn connector, Editor và các thao tác.
3. [Append queries](https://learn.microsoft.com/power-query/append-queries) — ghép bảng theo chiều dọc.
4. [Merge queries](https://learn.microsoft.com/power-query/merge-queries-overview) — kết hợp bảng theo khóa và loại join.
5. [Query folding basics](https://learn.microsoft.com/power-query/query-folding-basics) — khả năng đẩy bước biến đổi về nguồn.
6. [Data privacy firewall](https://learn.microsoft.com/power-query/data-privacy-firewall) — kiểm soát privacy khi kết hợp nguồn.

**Ghi nhớ:** Power Query giúp biến quy trình nhập và làm sạch dữ liệu thành các bước có thể lặp lại. Báo cáo BI chỉ đáng tin khi **nguồn đúng kỳ, schema được kiểm soát, kiểu dữ liệu chính xác, phép Append/Merge không làm mất hoặc nhân dòng, ngoại lệ được giữ lại và tổng sau biến đổi đối soát với nguồn**. Refresh là bước chạy lại quy trình; nó không thay thế trách nhiệm kiểm tra dữ liệu và định nghĩa chỉ số.
