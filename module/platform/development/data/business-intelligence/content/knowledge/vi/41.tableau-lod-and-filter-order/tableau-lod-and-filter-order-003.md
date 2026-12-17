# Tính doanh thu trung bình theo khách hàng bằng INCLUDE

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích vì sao trung bình doanh thu theo giao dịch khác trung bình doanh thu theo khách hàng.
2. Mô tả cách INCLUDE bổ sung dimension vào mức độ chi tiết của view.
3. Viết LOD expression dùng INCLUDE để tính tổng doanh thu của từng khách hàng trong phạm vi phân tích.
4. Dùng AVG bên ngoài INCLUDE để tính doanh thu trung bình trên mỗi khách hàng.
5. Giải thích kết quả thay đổi như thế nào khi thêm Region, Month hoặc dimension khác vào view.
6. Phân biệt INCLUDE với FIXED và EXCLUDE, đặc biệt khi có dimension filter.
7. Kiểm tra ảnh hưởng của filter order, khách hàng thiếu mã, dữ liệu trùng và Grand Total.
8. Đối soát chỉ số trước khi phát hành báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Câu hỏi kinh doanh: trung bình trên mỗi khách hàng là bao nhiêu?

Người quản lý muốn biết mỗi khách hàng tạo ra bao nhiêu doanh thu trung bình trong một khoảng thời gian. Đây là chỉ số khác với doanh thu trung bình trên mỗi giao dịch hoặc mỗi dòng hàng.

Ví dụ, một khách hàng có thể mua nhiều lần trong tháng. Nếu tính AVG trên cột Sales ở bảng giao dịch, khách mua nhiều lần sẽ đóng góp nhiều dòng vào phép tính. Kết quả đó trả lời câu hỏi “mỗi giao dịch trung bình bao nhiêu tiền?”, không phải “mỗi khách hàng trung bình tạo ra bao nhiêu doanh thu?”.

Để tính doanh thu trung bình theo khách hàng, cần:

1. Cộng doanh thu của tất cả giao dịch thuộc từng khách hàng trong phạm vi đang phân tích.
2. Lấy trung bình các tổng doanh thu theo khách hàng.

Tableau có thể thực hiện bước thứ nhất bằng LOD expression INCLUDE và bước thứ hai bằng AVG.

Module **BUSINESS_INTELLIGENCE** hướng tới: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Chỉ số trung bình theo khách hàng cần được định nghĩa rõ phạm vi, mức hạt và cách xử lý khách mua ở nhiều vùng để người quản lý so sánh đúng.

## 2. Dữ liệu mẫu và mức hạt

Giả sử nguồn dữ liệu có một dòng cho mỗi giao dịch bán hàng:

| Order ID | Region | Customer ID | Month | Sales |
|---|---|---|---|---:|
| O101 | North | C01 | Jan | 100 |
| O102 | North | C01 | Feb | 50 |
| O103 | North | C02 | Jan | 300 |
| O104 | North | C03 | Feb | 150 |
| O105 | South | C01 | Jan | 200 |
| O106 | South | C04 | Jan | 100 |
| O107 | South | C04 | Feb | 200 |
| O108 | South | C05 | Feb | 100 |
| **Tổng** | | | | **1.200** |

Đơn vị Sales là nghìn VND trong ví dụ này. Mỗi dòng là một giao dịch; một khách hàng có thể có nhiều giao dịch và có thể xuất hiện ở nhiều khu vực.

### 2.1. Tổng doanh thu theo khách hàng

Gộp các giao dịch theo Customer ID:

| Customer ID | Tổng doanh thu |
|---|---:|
| C01 | 350 |
| C02 | 300 |
| C03 | 150 |
| C04 | 300 |
| C05 | 100 |
| **Tổng** | **1.200** |

Có 5 khách hàng duy nhất. Doanh thu trung bình trên mỗi khách hàng trong toàn bộ phạm vi dữ liệu:

\[
\frac{1.200}{5}=240
\]

Kết quả là **240 nghìn VND/khách hàng**.

### 2.2. Doanh thu trung bình theo Region

North có ba khách hàng:

- C01: 100 + 50 = 150.
- C02: 300.
- C03: 150.

Doanh thu North = 600; số khách hàng trong North = 3; trung bình = **200**.

South cũng có ba khách hàng:

- C01: 200.
- C04: 100 + 200 = 300.
- C05: 100.

Doanh thu South = 600; số khách hàng trong South = 3; trung bình = **200**.

| Region | Doanh thu | Khách hàng trong vùng | Doanh thu TB/khách hàng |
|---|---:|---:|---:|
| North | 600 | 3 | 200 |
| South | 600 | 3 | 200 |
| **Toàn bộ** | **1.200** | **5 khách hàng duy nhất** | **240** |

Khách C01 xuất hiện ở cả North và South. Khi phân tích theo vùng, C01 được tính là một khách hàng trong mỗi vùng. Khi tính toàn công ty, C01 chỉ là một khách hàng duy nhất. Vì vậy không cộng số khách hàng của các vùng để ra số khách hàng toàn công ty, và cũng không lấy trung bình đơn giản hai mức trung bình theo vùng để thay cho mức trung bình toàn công ty.

## 3. Viết INCLUDE để tính tổng doanh thu ở cấp khách hàng

LOD (Level of Detail) expression cho phép chỉ định mức độ chi tiết mà Tableau cần tính, độc lập hoặc bổ sung so với mức độ chi tiết hiện tại của view.

Cú pháp INCLUDE:

~~~tableau
{ INCLUDE [Dimension] : AGG([Measure]) }
~~~

Trong đó:

- INCLUDE khai báo dimension bổ sung cần đưa vào mức độ chi tiết của phép tính.
- Dimension là trường dùng để chia dữ liệu nhỏ hơn mức hiện tại của view.
- AGG là phép tổng hợp như SUM, AVG, MIN hoặc MAX.
- Measure là chỉ số cần tổng hợp ở mức chi tiết bổ sung.

Với dữ liệu mẫu, tạo calculated field tên **Sales per Customer**:

~~~tableau
{ INCLUDE [Customer ID] : SUM([Sales]) }
~~~

Biểu thức này cộng Sales theo Customer ID, đồng thời giữ các dimension vốn có trong view. Nếu view có Region, mức tính của biểu thức là Region × Customer ID. Nếu view có Region và Month, mức tính là Region × Month × Customer ID.

Để tính doanh thu trung bình theo khách hàng, tạo calculated field thứ hai:

~~~tableau
AVG(
    { INCLUDE [Customer ID] : SUM([Sales]) }
)
~~~

Đặt tên field là **Average Sales per Customer**. INCLUDE tạo tổng doanh thu của từng khách hàng ở mức chi tiết hơn; AVG bên ngoài lấy trung bình các tổng đó tại mức độ chi tiết hiện tại của view.

## 4. Tạo worksheet trong Tableau

### 4.1. Kết nối và kiểm tra dữ liệu

1. Kết nối bảng giao dịch bán hàng.
2. Xác nhận mỗi dòng đại diện cho một giao dịch theo đúng dữ liệu nguồn.
3. Kiểm tra kiểu dữ liệu của Sales là Number.
4. Kiểm tra Customer ID và Region là dimension, không phải measure có thể cộng.
5. Kiểm tra các quan hệ/join không làm nhân bản giao dịch.
6. Đối soát tổng Sales trong Tableau với tổng từ nguồn: 1.200 nghìn VND.

Nếu join bảng Sales với bảng chi tiết khác làm một giao dịch xuất hiện nhiều lần, SUM(Sales) bên trong INCLUDE sẽ bị nhân lên. Cần sửa mô hình dữ liệu hoặc mức hạt trước khi tính KPI.

### 4.2. Tạo calculated field

1. Trong Data pane, nhấp phải và chọn Create Calculated Field.
2. Đặt tên Sales per Customer.
3. Nhập biểu thức:

~~~tableau
{ INCLUDE [Customer ID] : SUM([Sales]) }
~~~

4. Chọn OK và kiểm tra không có lỗi cú pháp.
5. Tạo calculated field Average Sales per Customer:

~~~tableau
AVG([Sales per Customer])
~~~

6. Định dạng số và đơn vị tiền phù hợp.

Có thể dùng trực tiếp biểu thức lồng AVG(INCLUDE...) trong một calculated field. Tách thành hai field giúp dễ kiểm tra giá trị theo từng khách hàng khi học và gỡ lỗi.

### 4.3. Tạo view theo Region

1. Kéo Region vào Rows.
2. Kéo Average Sales per Customer vào Text trên Marks card.
3. Xác nhận kết quả:

| Region | Average Sales per Customer |
|---|---:|
| North | 200 |
| South | 200 |

Đơn vị là nghìn VND/khách hàng. Có thể thêm SUM(Sales) vào một cột khác để đối chiếu tổng doanh thu.

### 4.4. Xem tổng doanh thu theo khách hàng

Tạo worksheet khác:

1. Kéo Customer ID vào Rows.
2. Kéo Average Sales per Customer vào Text. Trong view đã có Customer ID, mỗi mark đại diện cho một khách hàng nên giá trị hiển thị là tổng Sales của khách đó trong phạm vi dimension còn lại.
3. Đối chiếu với bảng tổng hợp ở phần dữ liệu mẫu.

Nếu cần xem khách hàng trong từng Region, đặt Region trước Customer ID trong Rows. Khi đó C01 có thể xuất hiện ở cả North và South với doanh thu tương ứng của từng vùng.

Không cộng SUM của một giá trị LOD cấp khách hàng qua các dòng giao dịch nếu giá trị đó được lặp lại trên nhiều dòng của cùng khách. Dùng phép tổng hợp phù hợp với mức của view, chẳng hạn AVG trong calculated field ở trên, rồi đối soát với tổng theo khách hàng độc lập.

## 5. INCLUDE thay đổi theo mức độ chi tiết của view

Đây là điểm cốt lõi: INCLUDE bổ sung dimension vào mức độ chi tiết của view, chứ không cố định phép tính ở một mức toàn cục bất kể view đang hiển thị gì.

### 5.1. Chỉ có Region trong view

View có Region. INCLUDE Customer ID bổ sung Customer ID:

\[
\text{LOD} = Region \times CustomerID
\]

Sau đó AVG lấy trung bình tổng doanh thu của các khách hàng trong mỗi vùng:

| Region | Các tổng theo khách hàng | AVG |
|---|---|---:|
| North | 150, 300, 150 | 200 |
| South | 200, 300, 100 | 200 |

### 5.2. Thêm Month vào view

Khi thêm Month vào Columns, INCLUDE vẫn bổ sung Customer ID. Mức chi tiết mới là Region × Month × Customer ID.

Kết quả:

| Region | Month | Các tổng theo khách hàng | AVG |
|---|---|---|---:|
| North | Jan | C01 = 100; C02 = 300 | 200 |
| North | Feb | C01 = 50; C03 = 150 | 100 |
| South | Jan | C01 = 200; C04 = 100 | 150 |
| South | Feb | C04 = 200; C05 = 100 | 150 |

Khi thêm Month, chỉ số trả lời câu hỏi “doanh thu trung bình trên mỗi khách hàng trong từng vùng và từng tháng”. Một khách hàng mua ở hai tháng sẽ xuất hiện trong hai nhóm tháng; không được hiểu đây là số khách hàng duy nhất trong cả giai đoạn.

### 5.3. Thêm Product Category hoặc Channel

Nếu thêm Category vào view, INCLUDE Customer ID tính tổng theo từng kết hợp dimension đang hiển thị và Customer ID. Khách hàng mua nhiều danh mục có thể được tính trong từng danh mục.

Điều này phù hợp với câu hỏi “doanh thu trung bình của khách trong từng danh mục”. Nó không nhất thiết bằng doanh thu trung bình trên mỗi khách hàng duy nhất của toàn doanh nghiệp.

Trước khi thêm dimension, hãy xác định chỉ số cần trả lời:

- Trung bình trên mỗi khách hàng trong toàn bộ kỳ?
- Trung bình trên mỗi khách hàng trong từng vùng?
- Trung bình trên mỗi khách hàng trong từng tháng?
- Trung bình trên mỗi khách hàng trong từng danh mục?

Mỗi câu hỏi có một phạm vi và một mức độ chi tiết khác nhau.

## 6. INCLUDE khác AVG(Sales) và SUM(Sales)/COUNTD(Customer ID)

### 6.1. AVG(Sales) tính trung bình theo dòng giao dịch

Trong dữ liệu mẫu:

- North có bốn giao dịch: 100, 50, 300, 150. AVG(Sales) = 150.
- South có bốn giao dịch: 200, 100, 200, 100. AVG(Sales) = 150.

Kết quả 150 là doanh thu trung bình mỗi giao dịch, không phải doanh thu trung bình mỗi khách hàng.

### 6.2. SUM(Sales) / COUNTD(Customer ID)

Trong view Region, công thức:

~~~tableau
SUM([Sales]) / COUNTD([Customer ID])
~~~

cho North = 600 / 3 = 200 và South = 600 / 3 = 200. Trong ví dụ đơn giản này, kết quả giống AVG của tổng doanh thu theo khách hàng.

Đây là phép đối chiếu hữu ích khi:

- Mỗi khách hàng được đếm đúng một lần trong phạm vi view.
- Sales có thể cộng được.
- Không có logic phân bổ đặc biệt hoặc trọng số khác.
- Tử số và mẫu số cùng chịu một phạm vi lọc.

INCLUDE hữu ích khi cần biểu diễn rõ bước tính ở mức khách hàng rồi mới tổng hợp kết quả theo view, hoặc khi logic tính toán chi tiết phức tạp hơn một tỷ số đơn giản.

### 6.3. Khi nào hai cách có thể khác nhau?

Kết quả có thể khác khi:

- Measure bên trong không phải một đại lượng cộng đơn giản.
- Dữ liệu có quan hệ/join gây nhân bản dòng.
- Có khách hàng thiếu mã hoặc mã không nhất quán.
- Phạm vi lọc áp dụng cho tử số và mẫu số không giống nhau.
- View có nhiều dimension làm thay đổi nhóm khách hàng được tính.
- Cần tính trung bình có trọng số hoặc chỉ tính khách hàng đủ điều kiện.

Không chọn công thức chỉ vì hai cách cho kết quả giống nhau trên một mẫu nhỏ. Hãy kiểm tra định nghĩa KPI và mức hạt thực tế.

## 7. INCLUDE khác FIXED và EXCLUDE

Ba loại LOD có mục đích khác nhau:

| Loại LOD | Ý nghĩa | Ví dụ |
|---|---|---|
| FIXED | Tính tại dimension được chỉ định, không tự thêm dimension của view | Tổng Sales cố định theo Customer ID |
| INCLUDE | Bổ sung dimension vào mức chi tiết của view | Tổng Sales theo view hiện tại cộng Customer ID |
| EXCLUDE | Loại dimension khỏi mức chi tiết của view | Tổng Sales theo Region nhưng bỏ Month đang hiển thị |

Ví dụ FIXED:

~~~tableau
{ FIXED [Customer ID] : SUM([Sales]) }
~~~

FIXED tính tổng Sales theo Customer ID, độc lập với các dimension bổ sung trong view. Với ví dụ có khách C01 ở cả North và South, FIXED Customer ID sẽ gộp doanh thu C01 ở hai vùng thành 350.

Ví dụ INCLUDE:

~~~tableau
{ INCLUDE [Customer ID] : SUM([Sales]) }
~~~

Khi view có Region, INCLUDE tính theo Region × Customer ID. C01 có 150 ở North và 200 ở South.

Ví dụ EXCLUDE:

~~~tableau
{ EXCLUDE [Month] : SUM([Sales]) }
~~~

Nếu view đang hiển thị Region và Month, EXCLUDE Month tính tổng theo Region, loại bỏ mức tháng khỏi phép tính.

Chọn INCLUDE khi muốn chỉ số chi tiết hơn view nhưng vẫn phản hồi với các dimension và filter của view theo đúng thứ tự xử lý của Tableau.

## 8. Filter order ảnh hưởng đến INCLUDE

LOD expression tương tác với thứ tự xử lý filter của Tableau. Với chủ đề này, cần nhớ:

- Extract filters và data source filters giới hạn dữ liệu trước khi view được tính.
- Context filters được áp dụng trước LOD expressions.
- FIXED được tính trước dimension filters thông thường.
- Dimension filters được áp dụng trước INCLUDE và EXCLUDE.
- Measure filters được áp dụng sau INCLUDE và EXCLUDE.
- Table calculations được xử lý sau các bước trên.

Vì vậy INCLUDE thường phản hồi với dimension filter thông thường. Đây là điểm khác quan trọng so với FIXED.

### 8.1. Ví dụ lọc Month = Jan

Nếu dùng Month làm dimension filter và chỉ chọn Jan:

- North: C01 = 100, C02 = 300; trung bình = 200.
- South: C01 = 200, C04 = 100; trung bình = 150.

INCLUDE chỉ tính trên dữ liệu còn lại sau dimension filter.

### 8.2. Ví dụ lọc Region

Nếu chọn Region = North, view chỉ còn dữ liệu North. INCLUDE Customer ID tính tổng của khách trong phạm vi North. Khách C01 chỉ có 150 trong vùng này, không lấy thêm 200 của South.

### 8.3. Context filter

Context filter được xử lý trước INCLUDE. Nếu đặt Year hoặc Region thành context, dữ liệu bị giới hạn trước khi INCLUDE tính tổng theo khách hàng. Dùng context filter khi cần tạo phạm vi dữ liệu nền cho các phép tính tiếp theo hoặc cải thiện hiệu năng trong một số tình huống; không thêm context filter nếu chưa có lý do nghiệp vụ hoặc hiệu năng rõ ràng.

### 8.4. Measure filter

Measure filter được xử lý sau INCLUDE. Ví dụ lọc chỉ hiển thị các vùng có Average Sales per Customer lớn hơn 180 không có nghĩa INCLUDE tính lại doanh thu khách hàng từ một tập giao dịch mới; measure filter lọc kết quả tổng hợp sau đó.

Khi một bộ lọc làm thay đổi kết quả bất ngờ, xác định loại filter và vị trí của nó trong order of operations trước khi thay đổi LOD expression.

## 9. Xử lý khách hàng thiếu mã và khách không phát sinh giao dịch

### 9.1. Customer ID bị null

Nếu Customer ID bị null, Tableau có thể gom các dòng thiếu mã vào nhóm null trong phép tính. Khi đó doanh thu của những giao dịch không xác định khách hàng có thể được tính như một nhóm khách hàng thiếu mã.

Doanh nghiệp cần quyết định:

- Loại các giao dịch không có Customer ID khỏi chỉ số khách hàng.
- Gán mã khách vãng lai/khách chưa định danh riêng.
- Hoặc hiển thị một nhóm “Unknown customer” để người dùng nhận biết.

Không âm thầm coi tất cả dòng thiếu mã là một khách hàng thật nếu điều đó làm sai KPI.

### 9.2. Khách hàng không phát sinh giao dịch

INCLUDE dựa trên các dòng dữ liệu có mặt trong phạm vi view. Nếu một khách hàng có trong bảng Customer nhưng không có giao dịch trong kỳ, khách đó có thể không xuất hiện trong phép tính doanh thu dựa trên bảng Sales.

Vì vậy chỉ số này thường là **doanh thu trung bình trên mỗi khách hàng có phát sinh giao dịch trong phạm vi lọc**.

Nếu định nghĩa nghiệp vụ cần tính cả khách hàng không mua (doanh thu bằng 0), cần xây dựng phạm vi khách hàng từ dimension Customer và xử lý các giá trị không có giao dịch thành 0 theo mô hình dữ liệu phù hợp. Không suy ra số khách không mua chỉ từ bảng fact giao dịch.

## 10. Grand Total và cách diễn giải

Grand Total của doanh thu trung bình theo khách hàng cần được đọc theo phạm vi khách hàng tại mức tổng.

Trong ví dụ:

- North average = 200.
- South average = 200.
- Trung bình đơn giản của hai vùng = 200.
- Toàn công ty có 5 khách hàng duy nhất với tổng doanh thu 1.200, nên average toàn công ty = 240.

Sự khác biệt xuất hiện vì C01 có giao dịch ở cả hai vùng. Khi tính ở cấp công ty, C01 là một khách hàng; khi tính riêng từng vùng, C01 là một khách hàng trong mỗi vùng.

Không lấy trung bình các số trung bình theo vùng nếu mục tiêu là doanh thu trung bình của từng khách hàng duy nhất trên toàn công ty. Hãy tính lại ở phạm vi tổng hoặc tạo một chỉ số tổng riêng có định nghĩa rõ ràng.

Khi phát hành:

- Đặt tên rõ “TB doanh thu/khách trong vùng” và “TB doanh thu/khách toàn công ty”.
- Kiểm tra Grand Total trong Tableau với phép tính độc lập.
- Nếu cần trung bình không trọng số giữa các vùng, tạo một chỉ số riêng và gọi đúng tên.
- Nếu cần trung bình có trọng số theo số khách, dùng tổng doanh thu chia tổng khách hàng duy nhất ở đúng phạm vi.

## 11. Quy trình kiểm tra INCLUDE

1. Xác định câu hỏi kinh doanh và định nghĩa khách hàng được tính.
2. Ghi mức hạt của bảng nguồn: giao dịch, dòng hàng hay đơn hàng.
3. Kiểm tra Customer ID có duy nhất/ổn định và có null không.
4. Xác nhận tổng Sales không bị nhân bản bởi join hoặc relationship.
5. Tạo LOD expression INCLUDE Customer ID.
6. Bao ngoài bằng AVG để lấy trung bình các tổng theo khách hàng.
7. Đặt Region hoặc dimension cần phân tích vào view.
8. Thêm Month/Category nếu cần và xác nhận chỉ số chuyển sang phạm vi mới.
9. Kiểm tra dimension filters, context filters và measure filters.
10. Đối chiếu với SUM(Sales)/COUNTD(Customer ID) trong trường hợp phép chia đơn giản hợp lệ.
11. Kiểm tra khách thiếu mã, khách không hoạt động và Grand Total.
12. Ghi định nghĩa, phạm vi, đơn vị và giả định vào từ điển KPI.

## 12. Bài thực hành: doanh thu trung bình theo khách hàng và khu vực

Một nguồn Sales có mức hạt một dòng cho mỗi giao dịch:

| Order ID | Region | Customer ID | Month | Sales (nghìn VND) |
|---|---|---|---|---:|
| O101 | North | C01 | Jan | 100 |
| O102 | North | C01 | Feb | 50 |
| O103 | North | C02 | Jan | 300 |
| O104 | North | C03 | Feb | 150 |
| O105 | South | C01 | Jan | 200 |
| O106 | South | C04 | Jan | 100 |
| O107 | South | C04 | Feb | 200 |
| O108 | South | C05 | Feb | 100 |

Người quản lý cần xem doanh thu trung bình trên mỗi khách hàng theo Region, sau đó xem chi tiết theo Month. Một khách hàng có thể giao dịch ở nhiều Region.

**Yêu cầu:**

1. Tạo field Sales per Customer bằng INCLUDE Customer ID và SUM Sales.
2. Tạo field Average Sales per Customer bằng AVG của field trên.
3. Tạo worksheet theo Region và xác định kết quả North, South.
4. Thêm Month vào view và giải thích vì sao kết quả thay đổi.
5. So sánh với AVG(Sales) và SUM(Sales)/COUNTD(Customer ID).
6. Tính trung bình toàn công ty theo khách hàng duy nhất.
7. Lọc Month = Jan và xác định filter order tác động tới INCLUDE thế nào.
8. Giải thích cách xử lý Customer ID null và khách không phát sinh giao dịch.
9. Kiểm tra Grand Total và ghi rõ ý nghĩa của con số.

### Gợi ý tự đối chiếu

- Tổng Sales = **1.200 nghìn VND**.
- North: tổng 600, ba khách hàng, trung bình **200 nghìn VND/khách**.
- South: tổng 600, ba khách hàng, trung bình **200 nghìn VND/khách**.
- Toàn công ty: 5 khách hàng duy nhất, trung bình **240 nghìn VND/khách**.
- AVG(Sales) theo giao dịch là **150 nghìn VND/giao dịch** ở mỗi vùng, không phải average per customer.
- SUM(Sales)/COUNTD(Customer ID) cho kết quả 200 ở mỗi vùng trong ví dụ này.
- Theo Month: North Jan = 200; North Feb = 100; South Jan = 150; South Feb = 150.
- Lọc Month = Jan: INCLUDE chỉ dùng các dòng Jan vì dimension filter được áp dụng trước INCLUDE.
- Khách thiếu Customer ID cần được xử lý theo định nghĩa nghiệp vụ; khách không phát sinh giao dịch không tự xuất hiện trong fact Sales.

## 13. Checklist trước khi phát hành

### Định nghĩa và dữ liệu

- [ ] Đã định nghĩa rõ doanh thu trung bình trên mỗi khách hàng.
- [ ] Đã phân biệt average per customer với average per transaction.
- [ ] Mức hạt của bảng nguồn được ghi nhận.
- [ ] Customer ID ổn định, không bị null hoặc trùng sai quy tắc.
- [ ] Join/relationship không nhân bản Sales.
- [ ] Khách không phát sinh giao dịch được xử lý theo đúng định nghĩa.

### LOD và filter

- [ ] INCLUDE bổ sung đúng Customer ID vào view LOD.
- [ ] AVG được dùng ở lớp ngoài để tính trung bình tổng doanh thu theo khách.
- [ ] Đã kiểm tra kết quả khi thêm Region, Month, Category hoặc Channel.
- [ ] Đã phân biệt INCLUDE với FIXED và EXCLUDE.
- [ ] Đã kiểm tra dimension filter, context filter và measure filter.
- [ ] Đã đối chiếu với phép tính độc lập khi phù hợp.

### Tổng và nghiệm thu

- [ ] Grand Total được kiểm tra ở đúng phạm vi khách hàng.
- [ ] Không lấy trung bình đơn giản các vùng thay cho average toàn công ty nếu định nghĩa không cho phép.
- [ ] Đơn vị và phạm vi thời gian hiển thị rõ.
- [ ] Tên KPI diễn đạt đúng phạm vi: theo vùng, tháng hay toàn công ty.
- [ ] Định nghĩa và giả định được ghi vào từ điển chỉ số.

## Ghi nhớ

**INCLUDE thêm dimension vào mức độ chi tiết của view; AVG bên ngoài lấy trung bình các tổng đã tính ở mức chi tiết đó.** Với doanh thu trung bình theo khách hàng, dùng { INCLUDE Customer ID : SUM(Sales) } rồi tính AVG. Khi thêm Region, Month hoặc Category, phạm vi khách hàng được tính thay đổi theo view. Hãy xác định mức hạt, filter order, khách thiếu mã và cách hiểu Grand Total trước khi dùng chỉ số này trong báo cáo BUSINESS_INTELLIGENCE.

## Tài liệu tham khảo

- [Tableau Help — Level of Detail Expressions](https://help.tableau.com/current/pro/desktop/en-us/calculations_calculatedfields_lod.htm)
- [Tableau Help — Order of Operations](https://help.tableau.com/current/pro/desktop/en-us/order_of_operations.htm)
- [Tableau Help — FIXED, INCLUDE, and EXCLUDE Expressions](https://help.tableau.com/current/pro/desktop/en-us/calculations_calculatedfields_lod_overview.htm)
