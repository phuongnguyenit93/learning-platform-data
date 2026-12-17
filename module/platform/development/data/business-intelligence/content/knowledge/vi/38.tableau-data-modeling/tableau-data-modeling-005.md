# Dùng Union để nối dữ liệu cùng cấu trúc từ nhiều tệp

Trong **Business Intelligence (BI)**, dữ liệu bán hàng thường được xuất thành nhiều tệp theo tháng, quý, chi nhánh hoặc hệ thống. Mỗi tệp có thể chứa cùng loại thông tin và cùng cấu trúc cột. Khi cần xem toàn bộ dữ liệu trong một biểu đồ theo thời gian, nhóm BI phải kết hợp các dòng từ những tệp đó thành một tập dữ liệu chung.

Trong Tableau, **Union** nối các bảng theo chiều dọc: các dòng của bảng này được thêm vào bên dưới các dòng của bảng kia. Union phù hợp khi những bảng/tệp có cùng ý nghĩa cột, chẳng hạn ba tệp doanh số tháng 01, 02 và 03 có chung các trường **OrderID**, **OrderDate**, **Region**, **Product**, **Quantity** và **UnitPrice**.

Bài học thuộc chương **Tableau và mô hình dữ liệu** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là dùng Union để nối dữ liệu cùng cấu trúc từ nhiều tệp, theo cách thủ công hoặc bằng wildcard union, sau đó kiểm tra dữ liệu nguồn và tổng hợp sau khi nối.

Sau bài học, bạn có thể:

- Phân biệt Union với Join và Relationship trong mô hình dữ liệu Tableau.
- Tạo Union thủ công từ nhiều bảng/tệp có cùng cấu trúc.
- Dùng wildcard union để tự động nhận các tệp khớp mẫu tên.
- Hiểu cách Tableau ghép cột theo tên trường và xử lý cột không đồng nhất.
- Dùng trường **Table Name** để truy nguyên dòng dữ liệu về tệp nguồn.
- Kiểm tra số dòng, số đơn duy nhất, tổng số lượng và doanh thu sau Union.
- Phát hiện tệp bị bỏ sót, tệp bị nạp trùng và thay đổi cấu trúc nguồn.

## 1. Union là gì?

**Union** là thao tác nối nhiều bảng có cấu trúc tương thích bằng cách thêm các dòng của bảng này vào bảng khác. Các cột tương ứng được đặt trong cùng một trường của kết quả.

Ví dụ, tệp tháng 01 có hai dòng và tệp tháng 02 có hai dòng:

**Orders_2026-01.csv**

| OrderID | Region | NetSales |
|---|---|---:|
| ORD-101 | North | 200 |
| ORD-102 | South | 50 |

**Orders_2026-02.csv**

| OrderID | Region | NetSales |
|---|---|---:|
| ORD-103 | North | 100 |
| ORD-104 | South | 500 |

Union tạo một bảng bốn dòng:

| OrderID | Region | NetSales |
|---|---|---:|
| ORD-101 | North | 200 |
| ORD-102 | South | 50 |
| ORD-103 | North | 100 |
| ORD-104 | South | 500 |

Union giữ các dòng từ cả hai nguồn. Nó không ghép thông tin hai bảng vào cùng một dòng và cũng không tự loại bản ghi trùng.

### 1.1. Union khác Join như thế nào?

| Thao tác | Cách kết hợp | Ví dụ phù hợp |
|---|---|---|
| **Union** | Thêm dòng theo chiều dọc; các trường tương ứng nằm trong cùng cột. | Nối doanh số tháng 01, 02 và 03 có cùng cấu trúc. |
| **Join** | Ghép cột theo khóa giữa hai bảng, tạo kết quả rộng hơn. | Ghép giao dịch với bảng tra cứu có khóa sản phẩm. |
| **Relationship** | Khai báo quan hệ logic giữa các bảng; Tableau xử lý bảng ở mức truy vấn theo trường được dùng trong phân tích. | Kết nối bảng giao dịch với dimension sản phẩm hoặc ngày. |

Ví dụ, nếu có ba tệp doanh số cùng cấu trúc thì dùng Union. Nếu có một bảng doanh số và một bảng danh mục sản phẩm chứa ProductKey, ProductName, Category, bạn thường dùng Relationship hoặc Join theo ProductKey, không Union hai bảng khác vai trò.

### 1.2. Union nằm ở đâu trong mô hình dữ liệu Tableau?

Tableau có hai lớp trong Data Model:

- **Logical layer:** nơi tạo các logical table và Relationship giữa chúng.
- **Physical layer:** nơi xác định cách các bảng vật lý được kết hợp bằng Join hoặc Union bên trong một logical table.

Để tạo Union thủ công, thường mở logical table bằng cách nhấp đúp vào nó trên Data Source canvas, sau đó tạo Union trong physical layer. Relationship giữa các logical table là một cơ chế khác và không thay thế Union.

## 2. Tình huống thực hành: nối ba tệp doanh số theo tháng

Toàn bộ tên tệp, dữ liệu và số liệu dưới đây là **giả định để học**. Đơn vị UnitPrice và doanh thu là **triệu VND**.

Nhóm BI nhận ba tệp CSV. Mỗi tệp chứa các đơn hàng phát sinh trong một tháng và có cùng cấu trúc:

| Cột | Ý nghĩa | Kiểu dữ liệu mong đợi |
|---|---|---|
| OrderID | Mã đơn hàng | String |
| OrderDate | Ngày đặt hàng | Date |
| Region | Khu vực bán hàng | String |
| Product | Tên sản phẩm | String |
| Quantity | Số lượng | Number (whole) |
| UnitPrice | Đơn giá | Number (decimal) |

### 2.1. Tệp tháng 01

Tên tệp: **Orders_2026-01.csv**

```csv
OrderID,OrderDate,Region,Product,Quantity,UnitPrice
ORD-101,2026-01-05,North,Chair,2,100
ORD-102,2026-01-10,South,Lamp,1,50
```

### 2.2. Tệp tháng 02

Tên tệp: **Orders_2026-02.csv**

```csv
OrderID,OrderDate,Region,Product,Quantity,UnitPrice
ORD-103,2026-02-03,North,Chair,1,100
ORD-104,2026-02-17,South,Table,2,250
```

### 2.3. Tệp tháng 03

Tên tệp: **Orders_2026-03.csv**

```csv
OrderID,OrderDate,Region,Product,Quantity,UnitPrice
ORD-105,2026-03-04,North,Lamp,3,50
ORD-106,2026-03-18,South,Chair,1,100
```

Ba tệp cần được đặt trong cùng thư mục, ví dụ:

```text
C:\BI\MonthlyOrders\
    Orders_2026-01.csv
    Orders_2026-02.csv
    Orders_2026-03.csv
```

Tên cột và kiểu dữ liệu nên thống nhất trước khi Union. Dữ liệu mẫu dùng dấu phẩy làm delimiter, ngày theo định dạng ISO yyyy-MM-dd, số thập phân dùng dấu chấm.

### 2.4. Kết quả mong đợi sau Union

Sau khi nối ba tệp, bảng kết quả có **6 dòng**:

| OrderID | OrderDate | Region | Product | Quantity | UnitPrice |
|---|---|---|---|---:|---:|
| ORD-101 | 2026-01-05 | North | Chair | 2 | 100 |
| ORD-102 | 2026-01-10 | South | Lamp | 1 | 50 |
| ORD-103 | 2026-02-03 | North | Chair | 1 | 100 |
| ORD-104 | 2026-02-17 | South | Table | 2 | 250 |
| ORD-105 | 2026-03-04 | North | Lamp | 3 | 50 |
| ORD-106 | 2026-03-18 | South | Chair | 1 | 100 |

Doanh thu mỗi dòng được tính bằng Quantity × UnitPrice:

| OrderID | Doanh thu (triệu VND) |
|---|---:|
| ORD-101 | 200 |
| ORD-102 | 50 |
| ORD-103 | 100 |
| ORD-104 | 500 |
| ORD-105 | 150 |
| ORD-106 | 100 |
| **Tổng** | **1.100** |

Các số kiểm soát:

- Số dòng: **6**.
- Số đơn duy nhất: **6**.
- Tổng Quantity: **10**.
- Tổng doanh thu: **1.100 triệu VND**.
- Tháng 01: **250 triệu VND**.
- Tháng 02: **600 triệu VND**.
- Tháng 03: **250 triệu VND**.
- North: **450 triệu VND**; South: **650 triệu VND**.

Những số liệu này là baseline để xác nhận Union đã lấy đủ ba tệp và không làm mất hoặc nhân đôi dòng.

## 3. Tạo kết nối đến tệp đầu tiên

Trong Tableau Desktop:

1. Mở **Connect → To a File → Text File**.
2. Chọn **Orders_2026-01.csv**.
3. Tableau mở trang **Data Source** và hiển thị phần xem trước dữ liệu.
4. Kiểm tra header, delimiter, kiểu dữ liệu và số dòng.
5. Đổi tên Data Source hoặc logical table thành **Monthly Orders** nếu cần.

Với CSV, Tableau thường tự nhận delimiter và tên trường từ hàng đầu tiên. Tuy nhiên, hãy kiểm tra preview thay vì mặc định rằng mọi tệp đều được đọc đúng.

Nếu ngày đang được nhận là String, đổi kiểu trường OrderDate sang Date. Nếu Quantity hoặc UnitPrice bị nhận là String, kiểm tra định dạng số và locale trước khi chuyển kiểu.

## 4. Tạo Union thủ công

Union thủ công phù hợp khi số lượng tệp ít, tên tệp không theo một mẫu ổn định hoặc bạn muốn kiểm soát chính xác từng bảng được thêm vào.

Thao tác có thể khác đôi chút theo phiên bản Tableau và connector, nhưng quy trình chính như sau:

1. Trên trang **Data Source**, nhấp đúp logical table đang có để mở physical layer.
2. Trong danh sách bảng/tệp ở bên trái, tìm **Orders_2026-02.csv**.
3. Kéo bảng thứ hai xuống dưới bảng đầu tiên trên canvas.
4. Khi vùng thả hiển thị mục tiêu **Union**, thả bảng.
5. Thêm **Orders_2026-03.csv** vào Union vừa tạo bằng cách kéo tiếp vào vùng Union hoặc mở hộp thoại Union để thêm bảng.
6. Xem preview và xác nhận cả ba tệp đã xuất hiện trong kết quả.

Trong một số phiên bản, bạn có thể mở menu của bảng trên canvas và chọn **Union → New Union**, rồi thêm các bảng cần nối trong hộp thoại.

Sau khi tạo, Tableau thể hiện Union như một bảng vật lý duy nhất trong logical table. Các dòng từ ba tệp được đặt nối tiếp nhau.

### 4.1. Kiểm tra danh sách bảng trong Union

Trước khi rời Data Source page:

- Xác nhận có đúng ba bảng/tệp nguồn.
- Xác nhận mỗi tệp có hai dòng.
- Xác nhận tổng preview có sáu dòng.
- Kiểm tra tên trường và kiểu dữ liệu sau Union.
- Kiểm tra trường **Table Name** nếu Tableau tạo trường này để nhận diện nguồn của từng dòng.

Không chỉ nhìn vào tổng sáu dòng. Nếu một tệp bị bỏ sót nhưng một tệp khác vô tình có dòng trùng, tổng số dòng có thể vẫn không giúp phát hiện đầy đủ vấn đề. Hãy kiểm tra cả nguồn và khóa đơn hàng.

## 5. Tạo Wildcard Union cho các tệp theo mẫu tên

Khi mỗi tháng có một tệp mới và tên tệp tuân theo quy tắc ổn định, **Wildcard Union** giúp giảm thao tác thêm tệp thủ công. Thay vì chỉ định từng tệp, bạn định nghĩa mẫu tên để Tableau tìm các bảng/tệp phù hợp trong phạm vi nguồn được hỗ trợ.

Với ví dụ, quy tắc tên là:

- Orders_2026-01.csv
- Orders_2026-02.csv
- Orders_2026-03.csv

Mẫu wildcard:

**Orders_2026-*.csv**

Các bước tổng quát:

1. Kết nối tới một tệp trong thư mục nguồn.
2. Mở physical layer của logical table trên Data Source page.
3. Chọn **New Union** hoặc lệnh tạo Union từ menu bảng.
4. Trong hộp thoại Union, chọn chế độ **Wildcard (automatic)** nếu connector hỗ trợ.
5. Nhập mẫu tìm kiếm **Orders_2026-*.csv**.
6. Chọn phạm vi thư mục phù hợp; chỉ bật tìm trong thư mục con nếu cấu trúc lưu trữ yêu cầu.
7. Xác nhận và xem các tệp được Tableau đưa vào Union.

Tên lệnh và phạm vi hỗ trợ wildcard có thể khác theo phiên bản Tableau và loại kết nối. Nếu connector không hỗ trợ wildcard union, dùng Union thủ công hoặc chuẩn bị dữ liệu bằng Tableau Prep/nguồn dữ liệu trung gian.

### 5.1. Wildcard Union tự động nhận tệp mới như thế nào?

Giả sử tháng 04 có tệp **Orders_2026-04.csv** được đặt trong thư mục và có cùng cấu trúc. Khi refresh nguồn, tệp này có thể được đưa vào Union tự động nếu:

- Tên tệp khớp mẫu wildcard.
- Tệp nằm trong phạm vi thư mục được tìm kiếm.
- Loại tệp và connector được hỗ trợ.
- Tệp có cấu trúc đọc được.

Wildcard union chỉ giải quyết việc tìm và nối các tệp khớp mẫu. Nó không xác nhận tháng đó đáng lẽ phải có tệp, không kiểm tra số dòng kỳ vọng và không đối soát tổng doanh thu với hệ thống nguồn. Những kiểm tra đó cần được thiết kế riêng trong quy trình dữ liệu.

### 5.2. Tránh bắt nhầm tệp

Nếu thư mục có:

```text
Orders_2026-01.csv
Orders_2026-02.csv
Orders_2026-03.csv
Orders_2026-03_backup.csv
Orders_2026-04_test.csv
```

Mẫu quá rộng có thể đưa cả tệp backup hoặc test vào Union. Hãy đặt quy ước tên file rõ ràng, lưu backup ở thư mục khác và kiểm tra danh sách tệp thực tế được khớp. Chỉ bật tìm trong thư mục con khi các thư mục con không chứa bản lưu hoặc bản thử nghiệm.

## 6. Tableau ghép cột trong Union như thế nào?

Tableau ghép các trường trong Union chủ yếu theo **tên cột**, không dựa vào vị trí cột trong tệp.

Ví dụ, hai tệp có cùng các cột OrderID, OrderDate, Quantity nhưng thứ tự khác nhau vẫn có thể được ghép đúng theo tên trường. Ngược lại, nếu một tệp dùng Order Date còn tệp khác dùng OrderDate, Tableau có thể xem chúng là hai trường riêng.

### 6.1. Cột chỉ xuất hiện trong một số tệp

Giả sử tệp tháng 01 có thêm cột SalesChannel, còn tháng 02 và 03 không có. Sau Union:

- Trường SalesChannel vẫn xuất hiện trong kết quả.
- Các dòng từ tệp có trường này có giá trị.
- Các dòng từ tệp không có trường này nhận Null.

Không được hiểu Null ở đây là kênh bán hàng bằng 0; đó là thông tin không có trong cấu trúc hoặc dữ liệu của tệp nguồn.

### 6.2. Tên trường khác nhau

Ví dụ:

| Tệp tháng 01 | Tệp tháng 02 |
|---|---|
| OrderDate | Order Date |
| UnitPrice | Price |

Tableau có thể tạo các trường riêng, mỗi trường chỉ có dữ liệu ở một phần dòng. Khi tạo báo cáo, người dùng có thể vô tình dùng một trường và bỏ qua dữ liệu của tệp còn lại.

Cách xử lý tốt:

- Chuẩn hóa header ở hệ thống xuất để tất cả tệp dùng cùng tên.
- Nếu không thể sửa nguồn, chuẩn hóa từng tệp trước Union bằng Tableau Prep hoặc quy trình ETL.
- Kiểm tra preview sau Union để xác nhận một trường logic không bị tách thành nhiều cột.

Đổi tên một trường sau khi Union không tự động hợp nhất hai cột nguồn khác tên thành một trường đã được gộp giá trị. Cần xử lý sự khác nhau trước hoặc trong bước chuẩn bị dữ liệu.

### 6.3. Kiểu dữ liệu không nhất quán

Một tệp có thể lưu UnitPrice là số, tệp khác lưu thành text vì chứa ký hiệu tiền hoặc dấu phân cách khác. Khi Union:

- Kiểm tra kiểu dữ liệu mà Tableau suy luận.
- Xem các giá trị Null hoặc không hợp lệ trong preview.
- Chuẩn hóa định dạng số và ngày ở nguồn hoặc bước chuẩn bị.
- Tránh trộn ngày dạng yyyy-MM-dd với chuỗi ngày theo locale khác mà không kiểm tra.

Không nên chấp nhận một cột số trở thành String chỉ để Union chạy được. Các phép tính tổng hợp sau đó có thể không hoạt động như mong đợi.

## 7. Dùng Table Name để truy nguyên tệp nguồn

Tableau thường cung cấp trường metadata **Table Name** cho Union để xác định bảng hoặc tệp đã tạo ra dòng dữ liệu. Với union từ tệp, trường này có thể chứa tên tệp nguồn hoặc thông tin bảng theo connector.

Hãy kiểm tra giá trị thực tế của trường trong Data Source preview hoặc worksheet trước khi dùng nó trong báo cáo. Tên hiển thị cụ thể có thể thay đổi theo loại kết nối.

Có thể dùng Table Name để:

- Đếm số dòng đến từ từng tệp.
- Xác nhận mỗi tháng có tệp nguồn.
- Điều tra một dòng bất thường thuộc tệp nào.
- Tạo bảng kiểm soát số dòng theo tệp.

Ví dụ, tạo worksheet kiểm tra:

- Kéo Table Name vào Rows.
- Kéo Number of Records vào Text hoặc Columns.
- Kiểm tra mỗi tệp có hai dòng trong dữ liệu mẫu.

Nếu trường Table Name không xuất hiện hoặc không chứa tên tệp như mong đợi, kiểm tra connector và cách Tableau biểu diễn metadata. Trong quy trình sản xuất, có thể giữ một cột SourceFile từ bước ETL để truy nguyên rõ ràng và ổn định hơn.

## 8. Tạo trường doanh thu và kiểm tra sau Union

Sau khi Union thành công, tạo calculated field trong Tableau.

Trong Tableau, chọn **Analysis → Create Calculated Field**, đặt tên Revenue, nhập biểu thức:

```tableau
[Quantity] * [UnitPrice]
```

Sau đó tạo các worksheet kiểm tra.

### 8.1. Kiểm tra số dòng và số đơn

Tạo các chỉ số:

```tableau
COUNT([OrderID])
COUNTD([OrderID])
SUM([Quantity])
```

Trong ví dụ, kiểm tra:

- Tổng số bản ghi: **6**.
- COUNTD(OrderID): **6** đơn hàng duy nhất.
- Tổng Quantity: **10**.

Không nhầm số dòng với số đơn. Trong ví dụ mỗi đơn có một dòng, nên hai số cùng bằng sáu; trong dữ liệu thực, một đơn có thể có nhiều dòng sản phẩm nên chúng có thể khác nhau.

### 8.2. Kiểm tra doanh thu theo tháng

Tạo worksheet:

1. Kéo OrderDate vào Columns và chọn Month (continuous hoặc discrete theo cách trình bày).
2. Kéo SUM(Revenue) vào Rows.
3. Kiểm tra từng tháng.

Kết quả:

| Tháng | Số dòng | Revenue (triệu VND) |
|---|---:|---:|
| 2026-01 | 2 | 250 |
| 2026-02 | 2 | 600 |
| 2026-03 | 2 | 250 |
| **Tổng** | **6** | **1.100** |

### 8.3. Kiểm tra doanh thu theo khu vực

Tạo worksheet khác:

- Region vào Rows.
- SUM(Revenue) vào Columns hoặc Text.

Kết quả:

| Region | Revenue (triệu VND) |
|---|---:|
| North | 450 |
| South | 650 |
| **Tổng** | **1.100** |

### 8.4. Kiểm tra theo tệp nguồn

Nếu Table Name hiển thị tên tệp, tạo bảng:

| Tệp | Số dòng kỳ vọng | Revenue kỳ vọng |
|---|---:|---:|
| Orders_2026-01.csv | 2 | 250 |
| Orders_2026-02.csv | 2 | 600 |
| Orders_2026-03.csv | 2 | 250 |

So sánh từng tệp với kết quả worksheet. Điều này giúp phát hiện trường hợp một tệp không được đưa vào Union hoặc bị đưa vào hai lần.

## 9. Union không tự loại dòng trùng

Union thêm tất cả các dòng của các bảng nguồn vào kết quả. Nếu cùng một giao dịch xuất hiện trong hai tệp, cả hai dòng vẫn có thể xuất hiện sau Union.

Ví dụ, nếu ORD-104 xuất hiện trong cả tệp tháng 02 và tệp Orders_2026-02-revised.csv, tổng doanh thu có thể bị cộng hai lần nếu cả hai tệp cùng nằm trong phạm vi Union.

Không nên xóa trùng chỉ dựa vào việc các dòng giống hệt nhau nếu chưa biết quy tắc nghiệp vụ. Trước tiên xác định khóa giao dịch:

- Nếu OrderID duy nhất cho toàn bộ đơn, có thể dùng nó để kiểm tra số đơn trùng.
- Nếu một đơn có nhiều dòng sản phẩm, dùng LineID hoặc khóa ghép như OrderID + ProductKey + LineNumber.
- Nếu nguồn gửi nhiều phiên bản của cùng tệp, xác định phiên bản được duyệt và loại bản cũ theo quy tắc rõ ràng.

Có thể tạo worksheet kiểm tra:

- Kéo OrderID vào Rows.
- Kéo COUNT(OrderID) vào Text.
- Lọc các giá trị lớn hơn 1 để điều tra.

Nếu một đơn có nhiều dòng sản phẩm hợp lệ, COUNT(OrderID) > 1 không tự động có nghĩa là lỗi trùng. Hãy kiểm tra theo khóa đúng với hạt dữ liệu.

## 10. Những lỗi thường gặp khi Union

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Một tháng không có trong biểu đồ | Tệp tháng đó chưa được thêm hoặc không khớp wildcard. | Kiểm tra danh sách Union, tên file và phạm vi thư mục. |
| Doanh thu thấp hơn dự kiến | Thiếu tệp, thiếu dòng hoặc trường số bị đọc thành Null/String. | Kiểm tra Table Name, số dòng, kiểu dữ liệu và tổng từng tệp. |
| Doanh thu cao bất thường | Tệp trùng, bản backup/test bị bắt vào wildcard hoặc giao dịch xuất hiện ở nhiều file. | Thu hẹp mẫu, tách thư mục backup, kiểm tra khóa và phiên bản tệp. |
| Có hai trường ngày | Header không thống nhất, ví dụ OrderDate và Order Date. | Chuẩn hóa tên cột trước Union. |
| Một phần dòng có Null ở cột quan trọng | Một số tệp thiếu cột hoặc header khác tên. | Kiểm tra schema từng tệp, chuẩn hóa ở nguồn/ETL. |
| Ngày bị nhận là String | Định dạng ngày hoặc locale khác nhau. | Chuẩn hóa định dạng và đổi data type sang Date. |
| Số tiền không cộng được | Cột số bị nhận là String hoặc chứa ký hiệu tiền. | Làm sạch ký tự và chuyển sang Number trước phân tích. |
| Refresh không nhận tệp mới | Tệp không khớp mẫu, nằm ngoài phạm vi hoặc connector không hỗ trợ. | Kiểm tra wildcard, thư mục và khả năng của connector. |
| Không truy nguyên được nguồn | Không kiểm tra Table Name hoặc metadata không đủ rõ. | Giữ cột SourceFile từ bước ETL và kiểm tra metadata của Union. |

## 11. Quy trình vận hành Union theo tháng

Để duy trì một nguồn dữ liệu ổn định:

1. **Quy định cấu trúc:** thống nhất header, kiểu dữ liệu, delimiter, encoding và đơn vị.
2. **Quy định tên tệp:** dùng mẫu dễ nhận biết, ví dụ Orders_YYYY-MM.csv.
3. **Tách thư mục:** lưu tệp chính thức, backup và test ở các vị trí khác nhau.
4. **Tạo Union:** chọn Union thủ công cho danh sách nhỏ, ổn định; dùng wildcard khi tên tệp và phạm vi thư mục được kiểm soát.
5. **Kiểm tra schema:** xác nhận các trường quan trọng có tên và kiểu dữ liệu thống nhất.
6. **Kiểm tra nguồn:** dùng Table Name hoặc SourceFile để xác nhận từng tệp đã được nạp.
7. **Đối soát:** so sánh số dòng, số khóa, tổng Quantity và Revenue với số kiểm soát theo tháng.
8. **Refresh:** chỉ làm mới dashboard sau khi các kiểm tra đạt yêu cầu.
9. **Lưu dấu vết:** ghi nhận thời điểm refresh, danh sách tệp, số dòng và người xác nhận.

Wildcard Union giúp nhận tệp mới theo mẫu tên, nhưng không thay thế kiểm soát kỳ. Nếu tháng 04 đáng lẽ phải có tệp nhưng tệp chưa được gửi, một Union tự động có thể chỉ trả về các tháng 01–03 mà không báo lỗi. Cần có lịch kỳ dự kiến hoặc bảng kiểm soát file độc lập để phát hiện thiếu tháng.

## 12. Bài tập thực hành

Dùng ba tệp Orders_2026-01.csv, Orders_2026-02.csv và Orders_2026-03.csv ở mục 2. Đơn vị tiền là triệu VND. Tạo một Union thủ công hoặc wildcard union trong Tableau.

Tự thực hiện trước khi xem đáp án:

1. Tạo kết nối tới tệp tháng 01 và tạo Union với tháng 02, tháng 03.
2. Tạo một wildcard union với mẫu Orders_2026-*.csv nếu connector hỗ trợ.
3. Xác nhận Union chứa đủ ba tệp và sáu dòng.
4. Tạo calculated field Revenue = [Quantity] * [UnitPrice].
5. Tính tổng Revenue và tổng Quantity.
6. Tính Revenue theo tháng và theo khu vực.
7. Dùng Table Name để kiểm tra số dòng đến từ từng tệp nếu trường này có sẵn.
8. Giải thích vì sao hai trường OrderDate và Order Date có thể tạo ra hai cột riêng sau Union.
9. Nếu cùng một đơn hàng xuất hiện trong hai tệp, Union xử lý thế nào?
10. Nêu cách phát hiện tệp tháng bị thiếu dù wildcard union vẫn refresh thành công.

### Đáp án tự đối chiếu

1. Mở physical layer, tạo Union và thêm ba bảng/tệp có cùng cấu trúc.
2. Dùng wildcard Orders_2026-*.csv; kiểm tra connector và phạm vi thư mục trước khi dựa vào kết quả.
3. Kết quả có **6 dòng**, ba tệp nguồn, mỗi tệp hai dòng.
4. Revenue = [Quantity] * [UnitPrice].
5. Tổng Revenue = **1.100 triệu VND**; tổng Quantity = **10**.
6. Tháng 01 = **250**, tháng 02 = **600**, tháng 03 = **250** triệu VND; North = **450**, South = **650** triệu VND.
7. Bảng theo Table Name cần có hai dòng từ mỗi tệp; nếu không, điều tra file inventory và Union.
8. Tableau ghép cột theo tên trường; hai header khác nhau có thể được xem là hai trường, khiến mỗi trường chỉ có dữ liệu từ một phần nguồn.
9. Cả hai dòng vẫn được thêm vào kết quả; Union không tự loại bản ghi trùng. Cần kiểm tra theo khóa và quy tắc phiên bản nguồn.
10. So sánh file inventory với lịch kỳ dự kiến hoặc bảng kiểm soát độc lập; không suy ra tính đầy đủ chỉ từ việc wildcard union refresh thành công.

## 13. Checklist trước khi công bố dữ liệu Union

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Mục đích** | Các bảng/tệp có cùng ý nghĩa và cần nối theo chiều dọc. |
| **Nguồn** | Đúng thư mục, đúng kết nối và đúng danh sách tệp được phép. |
| **Schema** | Header và kiểu dữ liệu nhất quán cho các trường quan trọng. |
| **Union** | Đã xác nhận đúng bảng/tệp tham gia; không bỏ sót kỳ. |
| **Wildcard** | Mẫu tên đủ chặt; không bắt nhầm backup hoặc test. |
| **Metadata** | Kiểm tra Table Name hoặc giữ SourceFile để truy nguyên. |
| **Số dòng** | Tổng dòng sau Union khớp số kiểm soát từng tệp. |
| **Khóa** | Kiểm tra trùng theo khóa đúng với hạt dữ liệu. |
| **Số liệu** | Revenue, Quantity và tổng theo tháng/khu vực khớp nguồn kiểm soát. |
| **Refresh** | Có lịch kỳ dự kiến và xác nhận tệp mới đã được nhận. |
| **Bàn giao** | Có quy ước tên file, thư mục, người sở hữu và thời điểm refresh. |

**Ghi nhớ:** Union nối các dòng từ nhiều bảng cùng cấu trúc theo chiều dọc; Join ghép cột theo khóa, còn Relationship kết nối các logical table trong mô hình Tableau. Hãy chuẩn hóa tên và kiểu dữ liệu trước khi Union, chọn thủ công hoặc wildcard theo quy ước tệp, dùng metadata nguồn để truy nguyên và đối soát số dòng cùng doanh thu sau khi nối. Union không tự loại dòng trùng và một lần refresh thành công không chứng minh rằng mọi tháng cần có đã được cung cấp.
