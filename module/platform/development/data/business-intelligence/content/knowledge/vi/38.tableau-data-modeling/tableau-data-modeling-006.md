# Phân biệt dimension, measure và cách tổng hợp mặc định

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt dimension và measure trong Tableau theo vai trò phân tích.
2. Giải thích vì sao một cột dạng số như mã sản phẩm hoặc mã bưu chính vẫn có thể là dimension.
3. Phân biệt dimension/measure với discrete/continuous và nhận biết pill màu xanh dương, xanh lá.
4. Giải thích cách Tableau tổng hợp measure theo mức độ chi tiết của view.
5. Đọc và thay đổi phép tổng hợp như SUM, AVG, MIN, MAX, COUNT và COUNTD.
6. Thiết lập Default Properties → Aggregation và hiểu phạm vi áp dụng của thiết lập.
7. Phát hiện lỗi do cộng số đếm, cộng tỷ lệ, hoặc dùng SUM cho chỉ số không có tính cộng.
8. Kiểm tra kết quả theo mức hạt dữ liệu trước khi phát hành báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Dimension và measure trả lời hai câu hỏi khác nhau

Trong Tableau, trường dữ liệu được tổ chức thành hai vai trò chính:

- **Dimension (chiều phân tích):** dùng để phân nhóm, phân loại, chia lát cắt hoặc xác định mức độ chi tiết của dữ liệu trong view. Ví dụ: ngày, khu vực, khách hàng, danh mục và sản phẩm.
- **Measure (chỉ số đo lường):** chứa giá trị định lượng có thể tính toán hoặc tổng hợp. Ví dụ: doanh thu, số lượng, chi phí, lợi nhuận và thời gian xử lý.

Khi đặt dimension vào Rows hoặc Columns, Tableau thường tạo các nhóm/nhãn để phân chia dữ liệu. Khi đặt measure vào view, Tableau áp dụng một phép tổng hợp để tính giá trị tại mỗi nhóm.

Ví dụ câu hỏi “Doanh thu theo khu vực”:

- `Region` là dimension: xác định các nhóm North, Central, South.
- `Sales` là measure: giá trị được tổng hợp trong từng khu vực.
- `SUM(Sales)` là phép tổng hợp mặc định thường gặp: cộng doanh thu của các dòng thuộc từng khu vực.

Dimension trả lời **“chia số liệu theo đối tượng nào?”**; measure trả lời **“đối tượng đó có giá trị bao nhiêu?”**. Một view hữu ích thường kết hợp cả hai.

Module **BUSINESS_INTELLIGENCE** hướng tới: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Hiểu đúng dimension, measure và aggregation giúp bảo đảm mỗi KPI được tính ở đúng mức dữ liệu và có thể giải thích khi thay đổi góc nhìn phân tích.

## 2. Ví dụ dữ liệu bán hàng và mức hạt

Giả sử nguồn dữ liệu có cấu trúc mỗi dòng là một dòng hàng trong đơn bán:

| SalesLineID | OrderID | OrderDate | Region | ProductID | CustomerID | Quantity | NetSales |
|---|---|---|---|---|---|---:|---:|
| L01 | O100 | 01/06/2026 | North | P01 | C01 | 2 | 200.000 |
| L02 | O100 | 01/06/2026 | North | P02 | C01 | 1 | 80.000 |
| L03 | O101 | 02/06/2026 | South | P01 | C02 | 1 | 100.000 |
| L04 | O102 | 03/06/2026 | South | P03 | C03 | 2 | 300.000 |
| L05 | O103 | 04/06/2026 | North | P02 | C02 | 2 | 160.000 |
| **Tổng** | | | | | | **8** | **840.000** |

Quy ước của ví dụ:

- Một dòng là một dòng hàng (`SalesLineID`), không phải một đơn hàng.
- Một đơn có thể có nhiều dòng hàng. O100 xuất hiện hai lần.
- `NetSales` là doanh thu thuần của dòng hàng, đơn vị VND.
- Không có hoàn tiền, hủy đơn hoặc dòng trùng trong dữ liệu mẫu.

Mức hạt (granularity) của bảng là **một dòng hàng bán**. Đây là điều phải xác định trước khi chọn phép tổng hợp. Nếu tưởng mỗi dòng là một đơn hàng, người phân tích có thể đếm số đơn sai hoặc tính giá trị đơn trung bình sai.

### 2.1. Phân loại trường trong ví dụ

| Trường | Vai trò thường phù hợp | Lý do |
|---|---|---|
| SalesLineID | Dimension | Mã nhận diện dòng, không có ý nghĩa cộng/trung bình |
| OrderID | Dimension | Mã đơn hàng; thường dùng để nhóm hoặc đếm distinct |
| OrderDate | Dimension | Dùng để chia theo ngày, tháng, quý, năm |
| Region | Dimension | Phân nhóm theo khu vực |
| ProductID | Dimension | Mã định danh sản phẩm |
| CustomerID | Dimension | Mã định danh khách hàng |
| Quantity | Measure | Số lượng có thể cộng theo dòng hàng |
| NetSales | Measure | Giá trị doanh thu có thể cộng theo dòng hàng |

`OrderID`, `ProductID` và `CustomerID` đều có thể chứa chữ số, nhưng chúng là mã định danh. Không nên cộng `OrderID` hoặc tính trung bình `CustomerID` chỉ vì trường có kiểu dữ liệu số.

## 3. Tableau tự phân loại field như thế nào?

Khi kết nối nguồn dữ liệu, Tableau đọc kiểu dữ liệu và gán vai trò ban đầu cho từng field. Các giá trị dạng số có thể được đưa vào Measures; các tên, ngày và trường phân loại thường được đưa vào Dimensions. Việc phân loại tự động là điểm bắt đầu, không phải quy tắc nghiệp vụ bất biến.

Trong Data pane, Tableau chia field thành hai vùng:

- **Dimensions:** trường phân loại hoặc mô tả.
- **Measures:** trường định lượng thường được tổng hợp.

Người dùng có thể chuyển một field từ Measure sang Dimension hoặc ngược lại khi Tableau phân loại chưa phù hợp.

### 3.1. Không phải mọi trường dạng số đều là measure

Ví dụ các trường có kiểu số nhưng thường phải là dimension:

- Mã nhân viên `EmployeeID`.
- Mã sản phẩm `ProductID`.
- Mã bưu chính `PostalCode`.
- Mã chi nhánh `BranchCode`.
- Số thứ tự hóa đơn `InvoiceNumber`.

Hãy tự hỏi: **cộng hoặc lấy trung bình các giá trị này có tạo ra một chỉ số có ý nghĩa không?** Nếu câu trả lời là không, trường thường nên được dùng như dimension.

Ví dụ `AVG(PostalCode)` không có ý nghĩa kinh doanh; mã bưu chính là nhãn địa lý. Ngược lại, `Quantity` có thể cộng để tính tổng số lượng bán.

### 3.2. Chuyển đổi vai trò Dimension/Measure

Nếu Tableau phân loại sai:

1. Trong Data pane, tìm field cần thay đổi.
2. Nhấp phải field.
3. Chọn **Convert to Dimension** hoặc **Convert to Measure**.
4. Kiểm tra field đã chuyển sang vùng tương ứng.
5. Mở worksheet và xác nhận cách Tableau tạo view có phù hợp với mục đích phân tích không.

Việc chuyển vai trò không thay đổi dữ liệu gốc. Nó thay đổi cách Tableau sử dụng field trong phân tích.

## 4. Dimension/Measure khác với Discrete/Continuous

Đây là hai cặp khái niệm độc lập, thường bị nhầm lẫn:

- Dimension hay Measure mô tả **vai trò phân tích** của field.
- Discrete hay Continuous mô tả **cách giá trị được biểu diễn trong view**.

| Cặp khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Dimension / Measure | Dùng để phân nhóm hay đo lường? | Region là dimension; Sales là measure |
| Discrete / Continuous | Tạo header riêng biệt hay trục liên tục? | Month rời rạc tạo header; Sales liên tục tạo axis |

### 4.1. Màu xanh dương: Discrete

Field discrete có các giá trị tách biệt. Trong view, pill thường có màu xanh dương và tạo header hoặc nhóm riêng.

Ví dụ:

- `Region` trên Columns tạo các header North, Central, South.
- `Category` trên Rows tạo từng hàng theo danh mục.
- `MONTH(OrderDate)` dạng discrete tạo các nhãn tháng riêng.

### 4.2. Màu xanh lá: Continuous

Field continuous biểu diễn một dải giá trị liên tục. Trong view, pill thường có màu xanh lá và tạo axis.

Ví dụ:

- `SUM(NetSales)` trên Rows tạo trục giá trị doanh thu.
- `OrderDate` dạng continuous tạo trục thời gian liên tục.
- Một measure số được chuyển sang Continuous sẽ hiển thị theo trục thay vì các header riêng.

### 4.3. Bốn tổ hợp có thể có

| Vai trò | Kiểu hiển thị | Ví dụ |
|---|---|---|
| Discrete Dimension | Xanh dương | Region, Category |
| Continuous Dimension | Xanh lá | Ngày liên tục, một số trường số dùng làm chiều liên tục |
| Discrete Measure | Xanh dương | SUM(Sales) được hiển thị thành các nhóm giá trị rời rạc |
| Continuous Measure | Xanh lá | SUM(Sales) trên trục số |

Date dimension thường có thể chuyển giữa discrete và continuous. Một measure vẫn là measure và vẫn được tổng hợp theo mặc định ngay cả khi pill của nó chuyển sang discrete. Đổi màu pill không tự động chuyển Measure thành Dimension.

## 5. Mức độ chi tiết của view và vai trò của dimension

Tableau tổng hợp measure theo mức độ chi tiết (level of detail) mà các dimension trong view xác định.

Với dữ liệu mẫu, nếu chỉ đưa `SUM(NetSales)` vào Text, Tableau hiển thị một tổng:

~~~text
SUM(NetSales) = 840.000 VND
~~~

Nếu thêm `Region` vào Rows, view được chia thành các nhóm:

| Region | SUM(NetSales) |
|---|---:|
| North | 440.000 |
| South | 400.000 |
| **Tổng** | **840.000** |

Nếu thêm `ProductID` vào Rows cùng Region, mức độ chi tiết thay đổi thành Region × ProductID:

| Region | ProductID | SUM(NetSales) |
|---|---|---:|
| North | P01 | 200.000 |
| North | P02 | 240.000 |
| South | P01 | 100.000 |
| South | P03 | 300.000 |
| **Tổng** | | **840.000** |

Thêm dimension thường làm số nhóm/marks tăng và mỗi measure được tính ở mức chi tiết mới. Đây là lý do phải hiểu mức hạt của dữ liệu và ý nghĩa mỗi dimension trước khi thêm nhiều field vào Rows, Columns hoặc Marks card.

### 5.1. Dimension có thể làm thay đổi số lượng mark

Một view có `SUM(NetSales)` có thể chỉ có một mark. Thêm Region tạo hai mark; thêm ProductID có thể tạo bốn mark trong ví dụ. Với dữ liệu thực tế, thêm CustomerID hoặc TransactionID có thể tạo hàng nghìn hoặc hàng triệu mark.

Nếu một biểu đồ trở nên khó đọc hoặc chậm sau khi thêm dimension, kiểm tra xem dimension đó có thực sự cần cho câu hỏi kinh doanh hay không.

## 6. Aggregation mặc định của measure

Khi thêm measure vào view, Tableau áp dụng phép tổng hợp. Trên pill, phép tổng hợp được thể hiện trước tên field, ví dụ:

- `SUM(NetSales)` — tổng doanh thu.
- `AVG(DiscountRate)` — tỷ lệ chiết khấu trung bình.
- `MIN(OrderDate)` — ngày sớm nhất.
- `MAX(OrderDate)` — ngày muộn nhất.

Với nguồn dữ liệu quan hệ, Tableau thường đặt **SUM** làm aggregation mặc định cho measure số. Tuy nhiên, mỗi measure có thể có Default Aggregation riêng được thiết lập trong Data pane. Luôn đọc tên phép tổng hợp trên pill và kiểm tra ý nghĩa nghiệp vụ; không giả định mọi measure đều phải dùng SUM.

### 6.1. Các phép tổng hợp thường dùng

| Phép tổng hợp | Ý nghĩa | Ví dụ phù hợp |
|---|---|---|
| **SUM** | Cộng các giá trị | Doanh thu, số lượng, chi phí theo dòng |
| **AVG** | Tính trung bình cộng | Nhiệt độ trung bình, thời gian xử lý trung bình ở cùng mức quan sát |
| **MIN** | Giá trị nhỏ nhất | Ngày đầu tiên, giá thấp nhất |
| **MAX** | Giá trị lớn nhất | Ngày gần nhất, giá cao nhất |
| **COUNT** | Đếm số giá trị không null | Số dòng có OrderID |
| **COUNTD** | Đếm số giá trị phân biệt | Số đơn hàng duy nhất, số khách hàng duy nhất |
| **MEDIAN** | Trung vị | Thời gian giao hàng khi dữ liệu lệch mạnh |
| **ATTR** | Trả giá trị nếu nhóm chỉ có một giá trị nhất quán; nếu không, hiển thị `*` | Hiển thị thuộc tính dimension trong một view đã tổng hợp |

Các phép tổng hợp khả dụng có thể khác theo loại nguồn dữ liệu, kiểu field và ngữ cảnh. Một số nguồn multidimensional đã tổng hợp dữ liệu ở nguồn; Tableau không xử lý aggregation giống nguồn relational.

### 6.2. Đọc phép tổng hợp ngay trên pill

Nếu pill hiển thị `SUM(NetSales)`, Tableau đang cộng NetSales trong từng nhóm của view. Nếu hiển thị `AVG(NetSales)`, Tableau đang lấy trung bình các giá trị dòng thuộc nhóm đó.

Để đổi aggregation trong một view:

1. Nhấp mũi tên trên pill measure.
2. Chọn **Measure**.
3. Chọn phép tổng hợp mong muốn như Sum, Average, Minimum, Maximum, Count hoặc Count (Distinct), tùy field và nguồn.
4. Quan sát nhãn trên pill thay đổi.
5. Đối chiếu số liệu với phép tính độc lập.

Đổi aggregation trên pill thay đổi cách field được dùng trong view đó. Nó không nhất thiết thay đổi Default Aggregation của field trong Data pane.

## 7. Đặt Default Aggregation cho measure

Default Aggregation là phép tổng hợp ưu tiên Tableau tự áp dụng khi measure được đưa vào view.

### 7.1. Thay đổi Default Aggregation

Trong Tableau Desktop với nguồn dữ liệu relational:

1. Tìm measure trong Data pane.
2. Nhấp phải measure.
3. Chọn **Default Properties → Aggregation**.
4. Chọn phép tổng hợp, ví dụ Average thay cho Sum.
5. Kéo measure vào worksheet mới và kiểm tra pill có dùng phép tổng hợp vừa đặt không.

Ví dụ, với `DiscountRate`, nếu định nghĩa nghiệp vụ là tỷ lệ chiết khấu trung bình theo các dòng hàng, có thể đặt Default Aggregation = Average. Nhưng nếu tỷ lệ chiết khấu là tỷ lệ có trọng số theo doanh thu, AVG đơn giản có thể sai; khi đó cần tạo calculated field đúng công thức nghiệp vụ.

### 7.2. Giới hạn cần biết

- Có thể đặt Default Aggregation cho measure phù hợp trong nguồn relational.
- Không thể đặt Default Aggregation theo cách này cho một calculated field mà bản thân công thức đã chứa aggregation, ví dụ `AVG([Discount])`.
- Với published data source, không thể thay đổi default aggregation trực tiếp trong workbook như nguồn local; cần tạo Local Copy nếu có quyền và thật sự cần tùy chỉnh.
- Thay đổi Default Aggregation không sửa dữ liệu nguồn và không thay đổi ý nghĩa nghiệp vụ của chỉ số.

Với một chỉ số quan trọng, nên tạo calculated field hoặc measure có tên diễn đạt rõ định nghĩa, thay vì chỉ dựa vào default property có thể bị thay đổi trong workbook khác.

## 8. COUNT và COUNTD: đếm dòng không giống đếm đối tượng

Trong dữ liệu mẫu có năm dòng hàng nhưng chỉ có bốn đơn hàng:

- O100 xuất hiện ở L01 và L02.
- O101, O102 và O103 mỗi đơn có một dòng.

Vì vậy:

| Phép tính | Kết quả | Ý nghĩa |
|---|---:|---|
| COUNT(SalesLineID) | 5 | Đếm số dòng có SalesLineID |
| COUNT(OrderID) | 5 | Đếm số giá trị OrderID không null, gồm đơn lặp |
| COUNTD(OrderID) | 4 | Đếm số OrderID phân biệt |
| COUNTD(CustomerID) | 3 | Đếm số khách hàng duy nhất |

Nếu KPI là “Số đơn hàng”, dùng COUNTD(OrderID), không dùng COUNT(OrderID) khi một đơn có nhiều dòng.

### 8.1. Số đơn theo Region

Trong dữ liệu mẫu:

| Region | COUNTD(OrderID) |
|---|---:|
| North | 2 |
| South | 2 |
| **Toàn bộ** | **4** |

Trong ví dụ này, mỗi đơn chỉ thuộc một khu vực nên tổng theo vùng bằng tổng đơn duy nhất. Nhưng nếu cùng một đơn có dòng hàng thuộc nhiều Region, tổng COUNTD theo vùng có thể lớn hơn số đơn duy nhất toàn bộ vì một đơn xuất hiện ở nhiều nhóm.

Tương tự, khách hàng C02 xuất hiện ở cả North và South. COUNTD(CustomerID) theo từng vùng là 2 và 2, nhưng tổng khách hàng duy nhất toàn bộ chỉ là 3. Không cộng các distinct count của từng nhóm để tạo tổng toàn cục.

## 9. Những chỉ số không nên SUM một cách máy móc

Không phải measure nào cũng có tính cộng. Chọn aggregation dựa trên định nghĩa chỉ số và mức hạt dữ liệu.

### 9.1. Tỷ lệ và phần trăm

Giả sử mỗi dòng hàng có DiscountRate. Cộng các tỷ lệ chiết khấu thường không có ý nghĩa. AVG cũng chỉ đúng nếu nghiệp vụ định nghĩa mỗi dòng có trọng số ngang nhau.

Nếu tỷ lệ cần có trọng số theo doanh thu, tính:

~~~text
Weighted Discount Rate
= Tổng tiền chiết khấu / Tổng doanh thu trước chiết khấu
~~~

Không cộng phần trăm theo sản phẩm hoặc khu vực rồi dùng làm tỷ lệ toàn công ty.

### 9.2. Giá trị trung bình

Trung bình của các nhóm không nhất thiết bằng trung bình của toàn bộ dòng. Ví dụ:

- Nhóm A: 1 giao dịch, giá trị 100.
- Nhóm B: 9 giao dịch, giá trị trung bình 200.

Trung bình hai nhóm (100 + 200) / 2 = 150, nhưng trung bình toàn bộ 10 giao dịch là (100 + 9 × 200) / 10 = 190.

Nếu cần trung bình toàn cục, tính lại từ tổng tử số và mẫu số; không lấy trung bình đơn giản của các giá trị trung bình nhóm.

### 9.3. Tồn kho và số dư tại một thời điểm

Tồn kho cuối ngày hoặc số dư tài khoản là snapshot tại thời điểm. Cộng số dư của nhiều ngày sẽ tạo con số vô nghĩa nếu không có quy tắc nghiệp vụ riêng.

Thường cần lấy giá trị tại ngày cuối kỳ, ví dụ MAX(Date) rồi đọc snapshot tương ứng, thay vì SUM toàn bộ các ngày.

### 9.4. Distinct count

Số khách hàng duy nhất, số đơn duy nhất và số sản phẩm duy nhất là các chỉ số không cộng được qua mọi chiều. Một khách hàng có thể xuất hiện ở nhiều vùng, một đơn có thể chứa nhiều sản phẩm. Tính lại COUNTD ở phạm vi tổng.

## 10. Aggregate Measures và Disaggregate Data

Trong Tableau, tùy chọn **Analysis → Aggregate Measures** điều khiển việc measure được tổng hợp hay hiển thị ở mức từng dòng.

### 10.1. Aggregate Measures bật

Đây là trạng thái thường dùng. Tableau tổng hợp measure theo level of detail của view. Ví dụ:

- Rows: Region.
- Text: SUM(NetSales).

Kết quả có một mark cho mỗi Region.

### 10.2. Disaggregate Measures

Khi bỏ chọn **Analysis → Aggregate Measures**, Tableau hiển thị dữ liệu ở mức chi tiết nhất có trong nguồn: mỗi dòng dữ liệu có thể tạo một mark riêng. Với ví dụ có năm dòng hàng, view có thể hiển thị năm mark thay vì hai mark theo Region.

Disaggregate hữu ích khi cần:

- Kiểm tra từng bản ghi.
- Tìm điểm dữ liệu ngoại lệ.
- Xem phân bố của từng dòng giao dịch.
- Xác minh dữ liệu có bị gộp ngoài ý muốn không.

Tuy nhiên, disaggregate có thể tạo rất nhiều mark, làm view khó đọc và tăng tải. Nó không thay thế cho việc xác định đúng dimension, measure và aggregation.

## 11. Dimension cũng có thể được tổng hợp

Dimension thường dùng để nhóm và không được cộng. Tuy nhiên, Tableau cho phép một số phép tổng hợp trên dimension trong view, như MIN, MAX, COUNT, COUNTD hoặc ATTR. Khi được tổng hợp, dimension có thể hoạt động như một measure tạm thời.

### 11.1. ATTR (Attribute)

ATTR kiểm tra một dimension trong từng nhóm của view:

- Nếu nhóm chỉ có một giá trị không null nhất quán, ATTR trả về giá trị đó.
- Nếu nhóm có nhiều giá trị khác nhau, ATTR hiển thị `*`.

Về mặt khái niệm, Tableau tính tương tự:

~~~text
IF MIN([Dimension]) = MAX([Dimension])
THEN MIN([Dimension])
ELSE "*"
END
~~~

Ví dụ, khi một dòng tổng hợp theo Region chỉ liên quan tới một Country, ATTR(Country) có thể hiển thị tên quốc gia. Nếu nhóm chứa nhiều Country, kết quả là `*`.

### 11.2. Khi nào dùng COUNTD trên dimension?

Nếu cần biết mỗi Region có bao nhiêu khách hàng, có thể dùng COUNTD(CustomerID). Khi đó CustomerID vẫn là dimension về mặt vai trò dữ liệu, nhưng trong phép tính cụ thể nó được tổng hợp thành số lượng khách duy nhất.

Đừng nhầm điều này với việc đổi mọi dimension thành measure trong Data pane. Vai trò field và phép tổng hợp đang dùng trong view là hai việc liên quan nhưng không đồng nhất.

## 12. Quy trình chọn Dimension, Measure và Aggregation

Trước khi xây dựng một worksheet:

1. **Xác định mức hạt:** một dòng nguồn đại diện cho đơn hàng, dòng hàng, khách hàng, ngày hay snapshot?
2. **Phân loại dimension:** trường nào dùng để nhận diện, nhóm hoặc phân đoạn dữ liệu?
3. **Phân loại measure:** trường nào biểu diễn lượng có thể đo lường?
4. **Kiểm tra kiểu dữ liệu:** mã số có thực sự là số để tính toán hay chỉ là nhãn?
5. **Chọn aggregation:** SUM, AVG, COUNT, COUNTD, MIN, MAX hoặc phép tính tùy chỉnh.
6. **Đọc pill:** xác nhận Tableau đang áp dụng phép tổng hợp nào.
7. **Kiểm tra level of detail:** thêm/bớt dimension có làm thay đổi nhóm và số mark như dự kiến không?
8. **Đối soát:** so sánh tổng, số đếm và tỷ lệ với phép tính độc lập.
9. **Kiểm tra total:** bảo đảm Grand Total được tính theo định nghĩa KPI, đặc biệt với AVG và COUNTD.
10. **Ghi định nghĩa:** mô tả tử số, mẫu số, mức hạt và quy tắc tổng hợp trong từ điển chỉ số.

## 13. Bài thực hành: phân loại field và kiểm tra aggregation

Một bảng Sales có mức hạt một dòng hàng:

| SalesLineID | OrderID | Region | ProductID | CustomerID | Quantity | NetSales |
|---|---|---|---|---|---:|---:|
| L01 | O100 | North | P01 | C01 | 2 | 200.000 |
| L02 | O100 | North | P02 | C01 | 1 | 80.000 |
| L03 | O101 | South | P01 | C02 | 1 | 100.000 |
| L04 | O102 | South | P03 | C03 | 2 | 300.000 |
| L05 | O103 | North | P02 | C02 | 2 | 160.000 |

Nhóm BI cần xây dựng worksheet doanh thu theo vùng và kiểm tra số đơn, khách hàng, giá trị đơn trung bình.

**Yêu cầu:**

1. Phân loại SalesLineID, OrderID, Region, ProductID, CustomerID, Quantity và NetSales thành dimension hoặc measure.
2. Đưa Region vào Rows và SUM(NetSales) vào Text.
3. Đổi SUM(NetSales) thành AVG(NetSales), so sánh kết quả và giải thích sự khác biệt.
4. Tính COUNT(OrderID) và COUNTD(OrderID), giải thích vì sao kết quả khác nhau.
5. Tính COUNTD(CustomerID) theo Region và toàn bộ dữ liệu; giải thích vì sao không cộng distinct count theo vùng.
6. Tính Average Order Value bằng tổng NetSales chia số OrderID duy nhất.
7. Chuyển OrderDate giữa discrete và continuous, mô tả khác biệt giữa header và axis.
8. Thử tắt Analysis → Aggregate Measures và quan sát số mark.
9. Nêu phép tổng hợp phù hợp cho tỷ lệ chiết khấu và tồn kho cuối kỳ.

### Gợi ý tự đối chiếu

- Dimension: SalesLineID, OrderID, Region, ProductID, CustomerID.
- Measure: Quantity, NetSales.
- Tổng Quantity = **8**; SUM(NetSales) = **840.000 VND**.
- Theo Region: North = **440.000 VND**; South = **400.000 VND**.
- COUNT(OrderID) = **5**; COUNTD(OrderID) = **4**.
- COUNTD(CustomerID) toàn bộ = **3**. Theo vùng: North = 2, South = 2; không cộng thành 4 vì C02 có mặt ở cả hai vùng.
- Average Order Value = 840.000 / 4 = **210.000 VND/đơn**.
- AVG(NetSales) theo dòng hàng = 840.000 / 5 = **168.000 VND/dòng hàng**, khác AOV vì một đơn có thể có nhiều dòng.
- Discrete Date tạo header theo date part; Continuous Date tạo trục thời gian.
- Disaggregate hiển thị từng dòng dữ liệu thay vì tổng hợp theo Region.
- Tỷ lệ chiết khấu cần công thức theo định nghĩa nghiệp vụ; tồn kho cuối kỳ cần giá trị snapshot tại ngày cuối kỳ, không SUM qua các ngày.

## 14. Checklist trước khi phát hành

### Mô hình và mức hạt

- [ ] Đã ghi rõ một dòng dữ liệu đại diện cho điều gì.
- [ ] Field dạng số nhưng là mã định danh đã được chuyển thành dimension.
- [ ] Dimension và measure phản ánh đúng mục đích phân tích.
- [ ] Quan hệ và nguồn dữ liệu không tạo nhân bản dòng ngoài dự kiến.

### Aggregation

- [ ] Pill hiển thị đúng SUM/AVG/COUNT/COUNTD/MIN/MAX.
- [ ] Default Aggregation phù hợp với định nghĩa chỉ số.
- [ ] COUNT và COUNTD được phân biệt rõ.
- [ ] Tỷ lệ, trung bình, tồn kho và distinct count không bị cộng máy móc.
- [ ] Grand Total được kiểm tra bằng phép tính độc lập.

### View và trải nghiệm

- [ ] Discrete/Continuous được chọn theo cách đọc mong muốn.
- [ ] Số mark và level of detail hợp lý.
- [ ] Disaggregate chỉ được bật khi cần kiểm tra mức dòng.
- [ ] Màu pill và nhãn aggregation đã được kiểm tra.
- [ ] Đã đối soát số liệu theo các dimension chính.

## Ghi nhớ

**Dimension chia dữ liệu thành nhóm; measure cung cấp giá trị được tổng hợp trong từng nhóm.** Tableau thường tự tổng hợp measure, thường là SUM cho measure số, nhưng phép tổng hợp mặc định có thể được thiết lập riêng cho từng field. Dimension/Measure khác với Discrete/Continuous; mã số có thể là dimension, và các chỉ số như tỷ lệ, distinct count hoặc tồn kho không được cộng một cách máy móc. Luôn xác định mức hạt, đọc phép tổng hợp trên pill và đối soát Grand Total trước khi phát hành báo cáo BUSINESS_INTELLIGENCE.

## Tài liệu tham khảo

- [Tableau Help — Dimensions and Measures, Blue and Green](https://help.tableau.com/current/pro/desktop/en-us/datafields_typesandroles.htm)
- [Tableau Help — Data Aggregation in Tableau](https://help.tableau.com/current/pro/desktop/en-us/calculations_aggregation.htm)
- [Tableau Help — Edit Default Settings for Fields](https://help.tableau.com/current/pro/desktop/en-us/datafields_fieldproperties.htm)
- [Tableau Help — Find Good Data Sets](https://help.tableau.com/current/pro/desktop/en-us/find_good_datasets.htm)
- [Tableau Help — Convert Fields Between Discrete and Continuous](https://help.tableau.com/current/pro/desktop/en-us/datafields_typesandroles_convertdisctocont.htm)
