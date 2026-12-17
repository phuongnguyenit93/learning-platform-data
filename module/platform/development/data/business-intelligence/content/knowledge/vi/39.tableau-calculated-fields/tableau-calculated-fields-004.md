# Xử lý giá trị null mà không làm sai số đối tượng đủ điều kiện

## 1. Vì sao NULL có thể làm sai số đối tượng?

Trong báo cáo kinh doanh, một chỉ số như “số khách hàng đủ điều kiện”, “số cửa hàng đang hoạt động” hoặc “số sản phẩm có doanh thu” thường được tính từ nhiều dòng dữ liệu. Một đối tượng có thể xuất hiện nhiều lần trong bảng giao dịch, có trường bị thiếu hoặc không có giao dịch nào trong kỳ.

Nếu thay mọi NULL bằng 0 hoặc một nhãn mặc định trước khi xác định điều kiện, kết quả đếm có thể sai.

Ví dụ:

- Một khách hàng có hai đơn PAID phải được tính là một khách hàng, không phải hai.
- Một giao dịch PAID có Customer ID bị thiếu không thể tự động gán cho một khách hàng cụ thể.
- Một giao dịch có Net Sales bằng 0 vẫn có thể là giao dịch hợp lệ.
- Một giao dịch có Net Sales là NULL có thể là dữ liệu chưa được ghi nhận, không đồng nghĩa doanh thu bằng 0.
- Một khách hàng không có dòng giao dịch trong kỳ vẫn có thể thuộc tập khách hàng đang hoạt động nếu tiêu chí đủ điều kiện dựa trên Customer master.

Trong Tableau, các hàm **ISNULL**, **IFNULL**, **ZN**, **COUNT** và **COUNTD** giúp xử lý những trường hợp này. Tuy nhiên, phải xác định đúng **đối tượng cần đếm**, **điều kiện đủ tư cách** và **grain của dữ liệu** trước khi viết calculated field.

Bài thuộc chương **Trường tính toán Tableau** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật với Excel, Power BI, Tableau hoặc Looker.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt NULL, 0, chuỗi rỗng và bản ghi không tồn tại.
2. Dùng ISNULL, IFNULL và ZN theo đúng ý nghĩa nghiệp vụ.
3. Phân biệt COUNT, COUNTD và số dòng giao dịch.
4. Đếm đối tượng duy nhất thỏa điều kiện bằng calculated field.
5. Xử lý Customer ID thiếu mà không tạo ra đối tượng giả.
6. Phân biệt khách hàng đủ điều kiện với khách hàng có giao dịch.
7. Dùng FIXED LOD khi điều kiện được xác định ở cấp đối tượng.
8. Hiểu tác động của filter và context filter lên FIXED LOD.
9. Kiểm tra ảnh hưởng của relationship, join và dữ liệu không khớp.
10. Đối soát số đối tượng đủ điều kiện trước khi công bố KPI.

## 2. Xác định đối tượng, điều kiện và grain trước khi đếm

Trước khi tạo phép đếm, hãy trả lời ba câu hỏi.

**Đối tượng là gì?**

- Khách hàng: Customer ID.
- Đơn hàng: Order ID.
- Cửa hàng: Store ID.
- Sản phẩm: Product ID.
- Nhân viên: Employee ID.

**Điều kiện đủ tư cách là gì?**

Ví dụ “khách hàng đủ điều kiện” có thể có nhiều định nghĩa:

- Khách hàng có trạng thái ACTIVE trong Customer master.
- Khách hàng có ít nhất một đơn PAID trong kỳ.
- Khách hàng có doanh thu thuần lớn hơn 0.
- Khách hàng có ít nhất hai đơn PAID.
- Khách hàng có tổng doanh thu PAID đạt ngưỡng đã quy định.

Các định nghĩa này tạo ra những con số khác nhau. Không dùng tên KPI chung như “Eligible Customers” nếu chưa có định nghĩa được nghiệp vụ phê duyệt.

**Grain của bảng là gì?**

Ví dụ:

- Customer master: một dòng cho mỗi khách hàng.
- Orders: một dòng cho mỗi đơn hàng.
- Order Lines: một dòng cho mỗi sản phẩm trong đơn.
- Payments: một dòng cho mỗi lần thanh toán.

Nếu một khách hàng có ba đơn, bảng Orders có ba dòng cho khách hàng đó. COUNT(Customer ID) đếm ba giá trị không NULL; COUNTD(Customer ID) đếm một khách hàng duy nhất.

### 2.1. Viết định nghĩa KPI trước khi viết công thức

Một định nghĩa tốt nên nêu:

| Thành phần | Ví dụ |
|---|---|
| Tên KPI | Khách hàng có đơn PAID |
| Đối tượng | Customer ID duy nhất |
| Điều kiện | Có ít nhất một Order Status = PAID |
| Phạm vi thời gian | Ngày đặt hàng thuộc kỳ đang chọn |
| Khóa thiếu | Không tính dòng thiếu Customer ID |
| Grain nguồn | Một dòng trên mỗi Order |
| Cách đếm | COUNTD trên Customer ID đủ điều kiện |

Khi định nghĩa này được thống nhất, calculated field sẽ dễ giải thích và kiểm thử hơn.

## 3. Phân biệt NULL, 0, chuỗi rỗng và bản ghi không tồn tại

Đây là bước quan trọng nhất trước khi xử lý dữ liệu.

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| NULL | Không có giá trị hợp lệ trong trường. | Net Sales chưa được ghi nhận. |
| 0 | Có giá trị số và giá trị đó bằng không. | Giao dịch hợp lệ được miễn phí. |
| Chuỗi rỗng | Trường text có giá trị rỗng. | Customer Code được gửi lên nhưng để trống. |
| Chuỗi "NULL" | Văn bản gồm các ký tự N-U-L-L. | Hệ thống nguồn ghi chuỗi "NULL" thay cho giá trị thiếu. |
| Chỉ có khoảng trắng | Trường text có dấu cách nhưng không có nội dung hữu ích. | Ba dấu cách. |
| Bản ghi không tồn tại | Không có dòng tương ứng trong bảng nguồn. | Khách hàng chưa phát sinh đơn hàng. |

NULL và 0 không có cùng ý nghĩa. Chuỗi "NULL" cũng không phải giá trị NULL của Tableau.

### 3.1. Ví dụ với doanh thu

Giả sử ba giao dịch có Net Sales:

| Order | Net Sales |
|---|---:|
| O001 | 100.000 |
| O002 | 0 |
| O003 | NULL |

- O001 có doanh thu được ghi nhận là 100.000.
- O002 có doanh thu được ghi nhận là 0.
- O003 chưa có giá trị doanh thu hợp lệ.

Nếu thay O003 bằng 0 mà không có quy tắc nghiệp vụ, báo cáo sẽ trình bày dữ liệu thiếu như một giao dịch không phát sinh doanh thu.

### 3.2. NULL khác với tháng hoặc đối tượng không có dòng dữ liệu

Giả sử bảng giao dịch có tháng 1, tháng 2 và tháng 5, nhưng không có dòng nào trong tháng 3 và tháng 4.

ZN([Net Sales]) có thể đổi một giá trị NULL trong dòng đang tồn tại thành 0. Hàm này không tự tạo ra dòng tháng 3 hoặc tháng 4 nếu các tháng đó hoàn toàn không có trong dữ liệu.

Muốn hiển thị kỳ không có dòng dữ liệu, cần có Date dimension, date scaffold hoặc cấu hình Show Missing Values phù hợp. Với đối tượng không có giao dịch, cần kiểm tra bảng dimension và cách mô hình dữ liệu tạo ra các thành viên không khớp.

## 4. Dùng ISNULL để kiểm tra dữ liệu thiếu

Cú pháp:

Khi tạo calculated field trong Tableau, nhập tên field ở ô tên riêng; phần code block bên dưới chỉ chứa biểu thức cần dán vào Calculation Editor.

~~~tableau
ISNULL(expression)
~~~

ISNULL trả về TRUE nếu biểu thức là NULL, FALSE nếu có giá trị.

Ví dụ:

~~~tableau
ISNULL([Net Sales VND])
~~~

Calculated field phân loại trạng thái doanh thu:

~~~tableau
IF ISNULL([Net Sales VND]) THEN
    "Thiếu dữ liệu"
ELSEIF [Net Sales VND] = 0 THEN
    "Bằng 0"
ELSE
    "Có giá trị"
END
~~~

Kết quả:

- NULL → Thiếu dữ liệu.
- 0 → Bằng 0.
- Số dương hoặc âm khác 0 → Có giá trị.

### 4.1. Dùng ISNULL để loại khóa không hợp lệ

Ví dụ chỉ nhận Customer ID có giá trị:

~~~tableau
IF NOT ISNULL([Customer ID]) THEN
    [Customer ID]
END
~~~

Nếu Customer ID là NULL, biểu thức trả về NULL. Khi đếm bằng COUNTD, giá trị này không được tính.

Tuy nhiên, ISNULL không phát hiện chuỗi rỗng hoặc chuỗi "NULL". Với khóa dạng text cần chuẩn hóa thêm.

## 5. Dùng IFNULL để thay thế NULL có chủ đích

Cú pháp:

~~~tableau
IFNULL(expression1, expression2)
~~~

Nếu expression1 không NULL, Tableau trả về expression1. Nếu expression1 là NULL, Tableau trả về expression2.

Ví dụ thay vùng kinh doanh chưa được phân loại bằng nhãn hiển thị:

~~~tableau
IFNULL([Region], "Chưa phân loại")
~~~

Cách này hữu ích khi muốn nhóm các dòng thiếu Region vào một nhóm hiển thị riêng.

### 5.1. Nhãn hiển thị không phải khóa định danh

Không nên thay Customer ID NULL bằng cùng một giá trị như "UNKNOWN" rồi dùng kết quả để đếm khách hàng.

Ví dụ:

~~~tableau
IFNULL([Customer ID], "UNKNOWN")
~~~

Nếu có 20 dòng thiếu Customer ID, tất cả đều được gán "UNKNOWN". COUNTD sẽ coi chúng là một giá trị duy nhất. Kết quả có thể tạo ra một khách hàng giả.

Có thể dùng nhãn "Chưa xác định" cho mục đích hiển thị, nhưng không coi nhãn đó là một Customer ID hợp lệ.

Nếu cần nhận diện từng dòng không có khóa, hãy dùng row key đáng tin cậy từ nguồn hoặc loại các dòng đó khỏi phép đếm đối tượng cho tới khi được xử lý.

### 5.2. Kiểu dữ liệu thay thế phải tương thích

Giá trị thay thế trong IFNULL cần cùng kiểu dữ liệu phù hợp với biểu thức.

Ví dụ IFNULL([Region], "Chưa phân loại") phù hợp vì cả hai kết quả là text. Không thay một trường số bằng chuỗi text rồi tiếp tục dùng trường đó trong phép tính số học.

## 6. Dùng ZN khi NULL thực sự có nghĩa là 0

Cú pháp:

~~~tableau
ZN(expression)
~~~

ZN trả về giá trị gốc nếu không NULL, nếu NULL thì trả về 0. Đây là trường hợp chuyên biệt của IFNULL cho giá trị thay thế bằng 0.

Ví dụ:

~~~tableau
ZN([Net Sales VND])
~~~

Chỉ dùng nếu quy tắc nghiệp vụ xác nhận NULL ở trường doanh thu có nghĩa là không phát sinh doanh thu.

### 6.1. ZN có thể làm thay đổi trung bình

Giả sử Discount có ba dòng:

| Dòng | Discount |
|---|---:|
| A | 10% |
| B | NULL |
| C | 20% |

Nếu tính trung bình trên các giá trị đã biết:

~~~tableau
AVG([Discount])
~~~

Kết quả là 15%, vì AVG bỏ qua NULL.

Nếu đổi NULL thành 0 trước khi tính:

~~~tableau
AVG(ZN([Discount]))
~~~

Kết quả là 10%, vì giá trị 0 được đưa vào mẫu số cùng hai giá trị còn lại.

Hai kết quả trả lời hai câu hỏi khác nhau:

- 15%: mức chiết khấu trung bình của những dòng có dữ liệu.
- 10%: mức chiết khấu trung bình nếu coi dòng thiếu là không được giảm giá.

Không chọn công thức chỉ vì kết quả trông hợp lý. Hãy xác nhận cách hiểu dữ liệu với owner của KPI.

## 7. Phân biệt COUNT, COUNTD và SUM

Ba phép tổng hợp thường dùng có ý nghĩa khác nhau.

| Hàm | Ý nghĩa | NULL |
|---|---|---|
| COUNT(expression) | Đếm số giá trị không NULL trong nhóm. | Không đếm NULL. |
| COUNTD(expression) | Đếm số giá trị phân biệt duy nhất trong nhóm. | Không đếm NULL. |
| SUM(expression) | Cộng các giá trị số. | Bỏ qua giá trị NULL. |

Ví dụ Customer ID có các giá trị:

C001, C001, C002, NULL, C003, C003

- COUNT([Customer ID]) = 5.
- COUNTD([Customer ID]) = 3.

COUNT không phải số khách hàng duy nhất. COUNTD cũng không tự xác định khách hàng có đủ điều kiện hay không; nó chỉ đếm các giá trị duy nhất không NULL trong biểu thức được truyền vào.

### 7.1. COUNTD không thay thế điều kiện nghiệp vụ

Công thức:

~~~tableau
COUNTD([Customer ID])
~~~

đếm tất cả Customer ID duy nhất trong filter context hiện tại, kể cả khách hàng chỉ có đơn CANCELLED hoặc RETURNED.

Nếu KPI chỉ đếm khách hàng có ít nhất một đơn PAID, cần đưa điều kiện PAID vào biểu thức trước khi đếm.

## 8. Bộ dữ liệu thực hành

Giả sử bảng Orders có grain một dòng cho mỗi đơn hàng trong kỳ báo cáo:

| Order ID | Customer ID | Order Status | Net Sales VND |
|---|---|---|---:|
| O001 | C001 | PAID | 1.200.000 |
| O002 | C001 | PAID | 300.000 |
| O003 | C002 | PAID | 0 |
| O004 | C003 | CANCELLED | 500.000 |
| O005 | C004 | PAID | NULL |
| O006 | NULL | PAID | 800.000 |
| O007 | C005 | CANCELLED | NULL |
| O008 | C006 | PAID | 1.100.000 |

Bảng Customer master có các khách hàng C001 đến C007. Trong ví dụ này, cả bảy khách hàng đều có Customer Status = ACTIVE; C007 chưa có đơn hàng trong kỳ.

### 8.1. Đối chiếu các cách đếm

Từ bảng Orders:

| Phép đếm | Kết quả | Giải thích |
|---|---:|---|
| COUNT(Order ID) | 8 | Có 8 Order ID không NULL. |
| COUNT(Customer ID) | 7 | Có 7 dòng có Customer ID. |
| COUNTD(Customer ID) | 6 | Có 6 Customer ID duy nhất. |
| COUNTD khách hàng có đơn PAID và ID hợp lệ | 4 | C001, C002, C004, C006. |
| COUNTD khách có đơn PAID, ID hợp lệ và Net Sales > 0 | 2 | C001 và C006. |

Từ Customer master:

- Số khách hàng ACTIVE = 7.
- Số khách hàng có ít nhất một đơn PAID trong kỳ = 4.
- Số khách hàng có đơn PAID với Net Sales dương = 2.

Không có một con số nào “đúng chung” cho mọi KPI. Con số đúng phụ thuộc định nghĩa đối tượng đủ điều kiện.

## 9. Đếm đối tượng duy nhất thỏa điều kiện

Một cách viết phổ biến là đưa điều kiện vào IF, trả về ID khi đạt điều kiện và để các dòng còn lại là NULL.

Tạo calculated field tên **Eligible Paid Customer ID** với công thức:

~~~tableau
IF [Order Status] = "PAID"
   AND NOT ISNULL([Customer ID])
THEN
    [Customer ID]
END
~~~

Tạo measure tên **Eligible Paid Customers**:

~~~tableau
COUNTD([Eligible Paid Customer ID])
~~~

Với dữ liệu mẫu, kết quả là 4:

- C001 có hai đơn PAID nhưng chỉ được đếm một lần.
- C002 có một đơn PAID, dù Net Sales bằng 0 vẫn đủ điều kiện theo định nghĩa này.
- C004 có một đơn PAID dù Net Sales là NULL; vẫn đủ điều kiện nếu KPI dựa trên trạng thái đơn.
- C006 có một đơn PAID.
- Dòng O006 không có Customer ID nên không thể gán cho một khách hàng xác định.
- C003 và C005 chỉ có đơn CANCELLED nên không đủ điều kiện.

### 9.1. Nếu điều kiện yêu cầu doanh thu dương

Nếu định nghĩa là khách hàng có ít nhất một đơn PAID với Net Sales lớn hơn 0 và có Customer ID hợp lệ:

Tạo calculated field tên **Eligible Positive Sales Customer ID**:

~~~tableau
IF [Order Status] = "PAID"
   AND NOT ISNULL([Customer ID])
   AND NOT ISNULL([Net Sales VND])
   AND [Net Sales VND] > 0
THEN
    [Customer ID]
END
~~~

Measure tên **Customers with Positive Paid Sales**:

~~~tableau
COUNTD([Eligible Positive Sales Customer ID])
~~~

Kết quả mẫu là 2: C001 và C006.

Dòng C002 có doanh thu bằng 0 nên không đạt điều kiện doanh thu dương. C004 có doanh thu NULL nên không được coi là doanh thu dương. Đây là khác biệt giữa “có đơn PAID” và “có doanh thu PAID dương”.

### 9.2. Đếm giao dịch đủ điều kiện thay vì khách hàng

Nếu câu hỏi là số đơn PAID có Order ID hợp lệ, hãy đếm Order ID:

Calculated field tên **Eligible Paid Order ID**:

~~~tableau
IF [Order Status] = "PAID"
   AND NOT ISNULL([Order ID])
THEN
    [Order ID]
END
~~~

Measure tên **Eligible Paid Orders**:

~~~tableau
COUNTD([Eligible Paid Order ID])
~~~

Với dữ liệu mẫu, kết quả là 6 đơn PAID.

Đừng dùng Customer ID để đếm đơn hàng hoặc dùng Order ID để đếm khách hàng. Khóa cần đếm phải tương ứng với đối tượng của KPI.

## 10. Phân biệt khách hàng đủ điều kiện với khách hàng có giao dịch

Một khách hàng có thể đủ điều kiện theo Customer master nhưng chưa phát sinh giao dịch.

Trong ví dụ, Customer master có C001 đến C007 và tất cả đều ACTIVE. C007 không có dòng nào trong Orders.

Nếu KPI là **số khách hàng đang hoạt động**, đếm từ Customer master:

Calculated field tên **Active Customer ID**:

~~~tableau
IF [Customer Status] = "ACTIVE" THEN
    [Customer ID]
END
~~~

Measure tên **Active Customers**:

~~~tableau
COUNTD([Active Customer ID])
~~~

Kết quả là 7.

Nếu KPI là **số khách hàng có đơn PAID**, đếm từ điều kiện trên Orders ở phần trước, kết quả là 4.

Hai KPI khác nhau:

- Active Customers: đối tượng đủ điều kiện theo trạng thái master.
- Customers with Paid Orders: đối tượng có ít nhất một giao dịch PAID.

Không suy ra khách hàng không có giao dịch là khách hàng không hoạt động nếu định nghĩa nghiệp vụ không nói như vậy.

## 11. Xử lý đối tượng không có dòng trong bảng giao dịch

Một phép đếm trên Orders không thể tự tìm thấy khách hàng hoàn toàn không có dòng trong bảng Orders.

Nếu muốn đếm khách hàng ACTIVE, hãy dùng Customer master làm bảng nền và thiết kế data model để giữ các khách hàng không có đơn.

Trong Tableau, cần xem xét:

- Dùng relationship giữa Customer và Orders theo Customer ID.
- Đặt dimension từ Customer master trong view khi cần hiển thị tập khách hàng đầy đủ.
- Kiểm tra cách truy vấn xử lý các khách hàng không khớp.
- Nếu dùng physical join, cân nhắc LEFT JOIN từ Customer sang Orders khi mục tiêu là giữ toàn bộ khách hàng.
- Dùng scaffold hoặc bảng dimension phù hợp nếu cần một tập đối tượng/kỳ đầy đủ.

Không giả định mọi relationship hoặc join đều tự hiển thị đối tượng không có giao dịch. Hãy tạo view kiểm tra Customer ID, Order ID và số dòng theo từng khách hàng.

### 11.1. Phân biệt NULL do không khớp và NULL trong nguồn

Một dòng NULL xuất hiện trong view có thể đến từ:

- Trường trong nguồn thực sự NULL.
- Một bảng không có bản ghi khớp khi kết hợp dữ liệu.
- Một dimension member không có fact tương ứng.
- Một phép tính trả về NULL.
- Một kỳ hoặc đối tượng hoàn toàn không có dòng dữ liệu.

Các trường hợp này cần cách xử lý khác nhau. Đừng dùng IFNULL trên mọi trường NULL trước khi xác định nguồn gốc.

## 12. Chuẩn hóa khóa text trước khi đếm

Với Customer ID dạng text, dữ liệu có thể chứa:

- NULL thực sự.
- Chuỗi rỗng.
- Khoảng trắng đầu/cuối.
- Chuỗi "NULL" hoặc "N/A" do hệ thống nguồn ghi thay giá trị thiếu.

Tạo calculated field tên **Customer ID Clean** để chuẩn hóa:

~~~tableau
IF NOT ISNULL([Customer ID])
   AND TRIM([Customer ID]) <> ""
   AND UPPER(TRIM([Customer ID])) <> "NULL"
THEN
    TRIM([Customer ID])
END
~~~

Calculated field trả NULL cho khóa thiếu hoặc placeholder "NULL"; các ID hợp lệ được bỏ khoảng trắng đầu/cuối.

Nếu hệ thống dùng thêm placeholder như "N/A", "UNKNOWN" hoặc "0", chỉ loại chúng khi data owner xác nhận chúng không phải khóa hợp lệ.

### 12.1. Dùng khóa chuẩn hóa trong phép đếm

Calculated field tên **Eligible Paid Customer ID Clean**:

~~~tableau
IF [Order Status] = "PAID"
   AND NOT ISNULL([Customer ID Clean])
THEN
    [Customer ID Clean]
END
~~~

Measure tên **Eligible Paid Customers Clean**:

~~~tableau
COUNTD([Eligible Paid Customer ID Clean])
~~~

Không chuẩn hóa ID bằng cách gán mọi giá trị thiếu thành cùng một chuỗi. Mục tiêu là giữ các khóa có thể nhận diện được và để giá trị không hợp lệ ở trạng thái không đủ điều kiện.

### 12.2. Khi ID chỉ duy nhất trong từng hệ thống

Nếu hai nguồn dữ liệu đều có Customer ID = C001 nhưng đó là hai khách hàng khác nhau, Customer ID đơn lẻ không phải khóa toàn cục.

Cần dùng khóa ghép hoặc surrogate key, ví dụ:

- Source System + Customer ID.
- Company Code + Customer ID.
- Tenant ID + Customer ID.

COUNTD trên khóa không duy nhất có thể gộp nhầm hai đối tượng thành một.

## 13. Điều kiện đủ tư cách ở cấp đối tượng: dùng FIXED LOD

Một số điều kiện không thể xác định chỉ từ một dòng giao dịch.

Ví dụ:

- Khách hàng có ít nhất hai đơn PAID trong kỳ.
- Khách hàng có tổng doanh thu PAID đạt ngưỡng.
- Cửa hàng có doanh thu trong ba tháng liên tiếp.
- Sản phẩm có ít nhất một đơn hoàn tất ở nhiều khu vực.

Khi điều kiện cần tổng hợp nhiều dòng của cùng một đối tượng, hãy tính ở đúng grain trước khi đếm.

Tạo calculated field tên **Paid Orders per Customer** để đếm số đơn PAID theo khách hàng bằng FIXED LOD:

~~~tableau
{ FIXED [Customer ID Clean] :
    COUNTD(
        IF [Order Status] = "PAID" THEN
            [Order ID]
        END
    )
}
~~~

Biểu thức tính số Order ID PAID duy nhất cho từng Customer ID Clean, không phụ thuộc việc Customer ID có được đặt trong view hay không.

Tạo calculated field tên **Customer ID with 2+ Paid Orders**:

~~~tableau
IF NOT ISNULL([Customer ID Clean])
   AND [Paid Orders per Customer] >= 2
THEN
    [Customer ID Clean]
END
~~~

Measure tên **Customers with 2+ Paid Orders**:

~~~tableau
COUNTD([Customer ID with 2+ Paid Orders])
~~~

Với dữ liệu mẫu, C001 có hai đơn PAID; các khách hàng C002, C004 và C006 chỉ có một đơn PAID. Kết quả là 1 khách hàng.

FIXED LOD có thể trả lại cùng giá trị cho nhiều dòng giao dịch của một khách hàng. Vì vậy, khi đếm khách hàng, vẫn cần COUNTD trên Customer ID, không COUNT các dòng có điều kiện.

### 13.1. Khi nào cần FIXED và khi nào không?

| Điều kiện | Cách tính thường phù hợp |
|---|---|
| Có ít nhất một dòng PAID | IF theo dòng + COUNTD ID. |
| Có ít nhất một dòng doanh thu dương | IF theo dòng + COUNTD ID. |
| Có ít nhất hai đơn PAID | FIXED theo Customer ID để đếm Order ID, rồi đếm khách hàng đạt điều kiện. |
| Tổng doanh thu PAID theo khách hàng đạt ngưỡng | FIXED theo Customer ID để tính SUM, rồi đếm ID đạt ngưỡng. |
| Khách hàng ACTIVE trong master | Đếm Customer ID từ Customer master. |

Không dùng FIXED chỉ để làm công thức trông nâng cao. Nếu điều kiện đã xác định ở cấp dòng và COUNTD có thể giải quyết, công thức đơn giản thường dễ kiểm thử hơn.

## 14. FIXED LOD và filter context

Một điểm quan trọng: FIXED LOD được tính trước dimension filters trong Tableau. Nó bỏ qua các filter của view, ngoại trừ extract filters, data source filters và context filters.

Giả sử Paid Orders per Customer được tính trên toàn bộ lịch sử. Người dùng đặt filter Order Date để chỉ xem quý 1.

Nếu filter ngày là dimension filter thông thường, FIXED có thể vẫn đếm đơn PAID ngoài quý 1. Điều này đúng nếu KPI là số đơn trong toàn bộ lịch sử, nhưng sai nếu KPI yêu cầu số đơn trong kỳ đang chọn.

### 14.1. Khi muốn FIXED chịu ảnh hưởng của bộ lọc ngày

Nếu nghiệp vụ yêu cầu điều kiện “ít nhất hai đơn PAID trong kỳ đang chọn”:

1. Đặt Order Date filter trên worksheet.
2. Chọn **Add to Context** cho filter ngày.
3. Xác minh filter xuất hiện trong context.
4. Kiểm tra lại FIXED LOD.
5. Đối chiếu kết quả với truy vấn dữ liệu theo đúng khoảng ngày.

Context filter được thực thi trước FIXED, nên FIXED sẽ tính trên tập dữ liệu đã giới hạn bởi context đó.

### 14.2. Khi muốn điều kiện theo toàn bộ lịch sử

Nếu định nghĩa là khách hàng có ít nhất hai đơn PAID trong toàn bộ lịch sử:

- Giữ date filter là dimension filter thông thường nếu muốn nó không thay đổi phép tính FIXED.
- Ghi rõ KPI là lifetime/overall.
- Không đặt filter ngày vào context nếu việc đó sẽ thay đổi định nghĩa.

Đây là lựa chọn nghiệp vụ, không phải mẹo kỹ thuật mặc định. Tên measure cần làm rõ phạm vi, ví dụ Customers with 2+ Lifetime Paid Orders hoặc Customers with 2+ Paid Orders in Selected Period.

## 15. Tránh sai số khi kết hợp nhiều bảng

Một khách hàng có nhiều đơn, một đơn có nhiều dòng sản phẩm và một đơn có thể có nhiều lần thanh toán. Khi join các bảng sai grain, số dòng có thể bị nhân lên.

Ví dụ:

- Orders: một dòng mỗi Order ID.
- Order Lines: nhiều dòng cho mỗi Order ID.
- Payments: nhiều dòng cho mỗi Order ID.

Nếu join Order Lines với Payments chỉ bằng Order ID, một đơn có 3 dòng hàng và 2 lần thanh toán có thể tạo 6 dòng kết quả.

COUNTD(Customer ID) có thể vẫn trả số khách hàng duy nhất đúng trong một số trường hợp, nhưng SUM(Net Sales) hoặc COUNT(Order ID) có thể bị nhân lên. COUNTD không sửa được mô hình dữ liệu sai.

Trước khi tính KPI, kiểm tra:

- Grain của từng bảng.
- Khóa chính và khóa ngoại.
- Cardinality và quan hệ.
- Có join fan-out hay không.
- Các measure đến từ bảng nào.
- Có dòng không khớp hoặc NULL do relationship không.

Với Tableau data model, relationship ở logical layer giúp giữ mức chi tiết của từng bảng và cho phép Tableau tạo truy vấn theo fields được dùng trong view. Tuy vậy, vẫn phải xác minh kết quả bằng view kiểm tra record count, distinct key và các giá trị không khớp.

## 16. Tỷ lệ và phép tính có NULL

Một tỷ lệ như tỷ lệ khách hàng đủ điều kiện cần có mẫu số rõ ràng.

\[
\text{Eligible Rate} =
\frac{\text{Eligible Customers}}{\text{Total Customers in Scope}}
\]

Nếu mẫu số là NULL hoặc bằng 0, không nên tự thay bằng 1 hoặc một giá trị tùy ý để tránh lỗi hiển thị.

Tạo calculated field tên **Eligible Rate**:

~~~tableau
IF NOT ISNULL([Total Customers in Scope])
   AND [Total Customers in Scope] <> 0
THEN
    [Eligible Customers] / [Total Customers in Scope]
END
~~~

Trong Tableau, có thể để nhánh ELSE không có giá trị để trả NULL. Nếu tổ chức muốn hiển thị 0% thay cho NULL, cần ghi rõ đó là quy tắc hiển thị và không nhầm với tỷ lệ đã được tính từ mẫu số hợp lệ.

### 16.1. Phân biệt không có đối tượng và tỷ lệ bằng 0%

- 0% có nghĩa mẫu số hợp lệ và không có đối tượng đạt điều kiện.
- NULL có thể có nghĩa không có mẫu số, chưa đủ dữ liệu hoặc không thể tính tỷ lệ.

Hai trạng thái này không nên tự động thay thế cho nhau.

## 17. Quy trình kiểm thử số đối tượng đủ điều kiện

Khi một KPI đếm khách hàng hoặc thực thể, hãy kiểm tra từ dữ liệu gốc tới visual.

### 17.1. Tạo các trường kiểm tra

Tạo các calculated field sau. Tên field lần lượt là **Order Rows**, **Known Customer Rows**, **Distinct Known Customers** và **Eligible Paid Customers**; các code block chỉ chứa biểu thức để dán vào Calculation Editor.

~~~tableau
COUNT([Order ID])
~~~

~~~tableau
COUNT([Customer ID Clean])
~~~

~~~tableau
COUNTD([Customer ID Clean])
~~~

~~~tableau
COUNTD(
    IF [Order Status] = "PAID"
       AND NOT ISNULL([Customer ID Clean])
    THEN [Customer ID Clean]
    END
)
~~~

Đặt các trường này vào một worksheet kiểm tra để quan sát cùng filter context.

### 17.2. Đối soát theo từng bước

1. Đếm tổng số dòng Orders.
2. Đếm Order ID không NULL và đối chiếu số đơn.
3. Đếm số dòng có Customer ID hợp lệ.
4. Đếm Customer ID duy nhất.
5. Áp dụng điều kiện PAID.
6. Đếm Customer ID duy nhất sau điều kiện.
7. Kiểm tra các dòng PAID có Customer ID NULL.
8. Kiểm tra các dòng có Net Sales NULL và bằng 0.
9. So sánh với kết quả truy vấn nguồn hoặc báo cáo kiểm soát.
10. Thử lại với các filter thời gian, khu vực và kênh.

### 17.3. Kiểm tra các trường hợp biên

Một bộ test tối thiểu nên có:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Một khách hàng có nhiều đơn PAID | Đếm một khách hàng. |
| Một khách hàng chỉ có đơn CANCELLED | Không đếm khách hàng PAID. |
| Đơn PAID có Customer ID NULL | Không gán cho một khách hàng giả. |
| Đơn PAID có Net Sales = 0 | Được đếm nếu tiêu chí chỉ dựa trên trạng thái PAID. |
| Đơn PAID có Net Sales NULL | Được hoặc không tùy định nghĩa; không tự hiểu NULL là 0. |
| Khách hàng ACTIVE không có đơn | Được tính trong Active Customers nếu nguồn là Customer master. |
| Customer ID trùng giữa hai hệ thống | Dùng khóa ghép hoặc surrogate key. |
| Filter ngày thay đổi | Xác minh FIXED LOD có chịu filter theo yêu cầu không. |

## 18. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Số khách hàng bằng số đơn | Dùng COUNT(Customer ID) thay cho COUNTD. | Đếm khóa khách hàng duy nhất. |
| Khách hàng không có đơn bị mất | View dựa trên fact Orders, không dùng Customer master làm nền. | Dùng dimension/relationship hoặc cấu trúc giữ đối tượng không có giao dịch. |
| Nhiều ID thiếu bị tính thành một khách hàng | IFNULL gán chung "UNKNOWN" rồi COUNTD. | Không dùng nhãn hiển thị làm khóa định danh. |
| Số khách hàng tăng sau khi dùng ZN | NULL được chuyển thành 0 và có thể thỏa điều kiện số. | Chỉ dùng ZN khi NULL thực sự tương đương 0. |
| Trung bình giảm bất thường | AVG(ZN(field)) đưa các giá trị thiếu vào mẫu số. | Xác định có nên loại NULL hay coi là 0. |
| COUNTD vẫn đếm khách CANCELLED | Không đưa điều kiện trạng thái vào biểu thức. | Dùng IF theo điều kiện trước COUNTD. |
| Khách hàng có nhiều dòng bị đếm nhiều lần | Dùng COUNT thay vì COUNTD. | Đếm theo khóa đối tượng duy nhất. |
| Khách hàng không có dòng giao dịch bị coi là không đủ điều kiện | KPI dùng nhầm bảng fact thay vì master. | Xác định lại population và bảng nền. |
| FIXED không đổi khi chọn ngày | Date filter là dimension filter thông thường. | Add to Context nếu kỳ chọn phải tác động FIXED. |
| FIXED trả số đơn cả đời thay vì trong kỳ | Phạm vi thời gian chưa được đưa vào context. | Xác định rõ lifetime hay selected period. |
| SUM doanh thu bị tăng sau join | Join fan-out do nhiều bảng có grain khác nhau. | Kiểm tra grain, relationship và khóa. |
| Chuỗi rỗng vẫn được đếm | ISNULL không phát hiện chuỗi rỗng hoặc khoảng trắng. | Chuẩn hóa text bằng TRIM và quy tắc placeholder. |
| Chuỗi "NULL" vẫn được đếm | Giá trị là text chứ không phải NULL thực. | Chuẩn hóa placeholder theo data contract. |
| Số khách hàng khác báo cáo nguồn | Khác filter context, kỳ, định nghĩa hoặc khóa. | Đối chiếu từng điều kiện và tập ID. |

## 19. Bài tập độc lập: đếm khách hàng đủ điều kiện

Một doanh nghiệp có bảng Orders trong kỳ báo cáo:

| Order ID | Customer ID | Order Status | Net Sales VND |
|---|---|---|---:|
| O001 | C001 | PAID | 1.200.000 |
| O002 | C001 | PAID | 300.000 |
| O003 | C002 | PAID | 0 |
| O004 | C003 | CANCELLED | 500.000 |
| O005 | C004 | PAID | NULL |
| O006 | NULL | PAID | 800.000 |
| O007 | C005 | CANCELLED | NULL |
| O008 | C006 | PAID | 1.100.000 |

Customer master có C001–C007 và tất cả đều ACTIVE. C007 không có đơn trong kỳ.

### 19.1. Yêu cầu

1. Tính COUNT(Order ID), COUNT(Customer ID) và COUNTD(Customer ID).
2. Tính số khách hàng có ít nhất một đơn PAID và Customer ID hợp lệ.
3. Tính số khách hàng có ít nhất một đơn PAID với Net Sales dương.
4. Tính số khách hàng ACTIVE từ Customer master.
5. Giải thích vì sao C002 được tính trong câu 2 nhưng không được tính trong câu 3.
6. Giải thích vì sao C004 được tính trong câu 2 dù Net Sales là NULL.
7. Giải thích vì sao O006 không thể tự gán cho một khách hàng.
8. Tạo calculated field chuẩn hóa Customer ID dạng text.
9. Nêu cách tính khách hàng có ít nhất hai đơn PAID.
10. Giải thích tác động của date filter lên FIXED LOD.

### 19.2. Đáp án tự đối chiếu

**Các phép đếm cơ bản:**

- COUNT(Order ID) = 8.
- COUNT(Customer ID) = 7.
- COUNTD(Customer ID) = 6.

**Khách hàng có đơn PAID và ID hợp lệ:**

~~~tableau
COUNTD(
    IF [Order Status] = "PAID"
       AND NOT ISNULL([Customer ID])
    THEN [Customer ID]
    END
)
~~~

Kết quả = 4: C001, C002, C004 và C006.

**Khách hàng có doanh thu PAID dương:**

~~~tableau
COUNTD(
    IF [Order Status] = "PAID"
       AND NOT ISNULL([Customer ID])
       AND NOT ISNULL([Net Sales VND])
       AND [Net Sales VND] > 0
    THEN [Customer ID]
    END
)
~~~

Kết quả = 2: C001 và C006.

**Khách hàng ACTIVE:**

Đếm Customer ID từ Customer master với điều kiện Customer Status = ACTIVE. Kết quả = 7, bao gồm C007 chưa có đơn trong kỳ.

C002 có đơn PAID với doanh thu bằng 0 nên đủ điều kiện ở câu 2, nhưng không đủ điều kiện doanh thu dương ở câu 3. C004 có đơn PAID và ID hợp lệ nên đạt câu 2; Net Sales NULL không chứng minh doanh thu bằng 0 hoặc lớn hơn 0. O006 thiếu Customer ID nên không thể xác định khách hàng.

**Khách hàng có ít nhất hai đơn PAID:**

Dùng FIXED LOD để đếm Order ID PAID theo Customer ID Clean, sau đó đếm distinct ID có kết quả từ 2 trở lên. Với dữ liệu mẫu, chỉ C001 thỏa điều kiện nên kết quả là 1.

Nếu yêu cầu tính trong kỳ đang chọn, đưa date filter vào context trước khi FIXED LOD được đánh giá. Nếu yêu cầu là lịch sử toàn thời gian, không đưa filter ngày vào context và ghi rõ định nghĩa lifetime.

## 20. Checklist trước khi công bố KPI đếm đối tượng

- [ ] Đã xác định đối tượng cần đếm và khóa định danh.
- [ ] Đã xác định grain của từng bảng nguồn.
- [ ] Đã định nghĩa điều kiện đủ tư cách bằng ngôn ngữ nghiệp vụ.
- [ ] Đã phân biệt NULL, 0, chuỗi rỗng và bản ghi không tồn tại.
- [ ] Đã kiểm tra khóa NULL, chuỗi rỗng, khoảng trắng và placeholder.
- [ ] Đã chuẩn hóa ID theo quy tắc được data owner phê duyệt.
- [ ] Không gán cùng một ID giả cho nhiều đối tượng không xác định.
- [ ] Đã chọn COUNT hoặc COUNTD theo đúng đối tượng.
- [ ] Đã đưa điều kiện nghiệp vụ vào calculated field trước khi đếm.
- [ ] Đã kiểm tra một đối tượng có nhiều dòng chỉ được đếm một lần.
- [ ] Đã xác định population từ Customer master hay bảng giao dịch.
- [ ] Đã kiểm tra các đối tượng không có dòng fact.
- [ ] Đã kiểm tra relationship, join và khả năng nhân bản dòng.
- [ ] Đã xác định điều kiện có cần tính ở cấp đối tượng bằng LOD không.
- [ ] Đã kiểm tra FIXED LOD với date filter và context filter.
- [ ] Đã kiểm tra mẫu số bằng 0 hoặc NULL cho các tỷ lệ.
- [ ] Đã đối soát danh sách ID đủ điều kiện với nguồn kiểm soát.
- [ ] Đã thử các trường hợp biên và filter quan trọng.
- [ ] Đã ghi rõ định nghĩa, phạm vi thời gian và owner của KPI.

## 21. Tài liệu tham khảo kỹ thuật

Đối chiếu tài liệu Tableau hiện hành khi xây dựng calculated field và kiểm tra dữ liệu:

1. [Logical Functions](https://help.tableau.com/current/pro/desktop/en-us/functions_functions_logical.htm) — ISNULL, IFNULL, IIF và các hàm logic.
2. [Number Functions](https://help.tableau.com/current/pro/desktop/en-us/functions_functions_number.htm) — ZN và cách thay NULL bằng 0.
3. [Aggregate Functions](https://help.tableau.com/current/pro/desktop/en-us/calculations_calculatedfields_aggregate_create.htm) — COUNT, COUNTD, SUM, AVG và phép tổng hợp.
4. [Show or Hide Missing Values or Empty Rows and Columns](https://help.tableau.com/current/pro/desktop/en-us/missing_values.htm) — phân biệt NULL với các kỳ hoặc hàng bị thiếu hoàn toàn.
5. [Create Level of Detail Expressions](https://help.tableau.com/current/pro/desktop/en-us/calculations_calculatedfields_lod.htm) — FIXED, INCLUDE và EXCLUDE LOD.
6. [Filters and Level of Detail Expressions](https://help.tableau.com/current/pro/desktop/en-us/calculations_calculatedfields_lod_filters.htm) — thứ tự filter và tác động tới FIXED LOD.
7. [Use Context Filters](https://help.tableau.com/current/pro/desktop/en-us/filtering_context.htm) — cách đưa filter vào context.
8. [What's Changed with Data Sources and Analysis](https://help.tableau.com/current/pro/desktop/en-us/datasource_datamodel_whatschanged.htm) — relationship, unmatched values và cách kiểm tra data model.

**Ghi nhớ:** Hãy xác định đối tượng và điều kiện đủ tư cách trước khi xử lý NULL. IFNULL và ZN thay đổi giá trị; COUNTD đếm khóa duy nhất không NULL; còn điều kiện nghiệp vụ quyết định ID nào được đưa vào phép đếm. Đặc biệt, một đối tượng không có dòng giao dịch không đồng nghĩa với một dòng có NULL. Chỉ khi grain, khóa, filter context và population đều đúng, số đối tượng đủ điều kiện mới có thể đối soát và giải thích được.
