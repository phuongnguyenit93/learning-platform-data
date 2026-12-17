# Dùng IF và CASE để phân loại đơn hàng theo trạng thái

## Mục tiêu bài học

Trong Tableau, dữ liệu trạng thái đơn hàng thường đến từ nhiều hệ thống và có thể chứa nhiều cách viết khác nhau: New, NEW, new, Processing, In Transit, Delivered, Cancelled hoặc giá trị rỗng. Nếu mỗi worksheet tự xử lý trạng thái theo một cách, báo cáo có thể phân loại không nhất quán, khiến số đơn đang xử lý, đã giao hoặc đã hủy không khớp giữa các trang.

Calculated fields cho phép chuẩn hóa và phân loại dữ liệu ngay trong Tableau. Hai hàm thường dùng là IF và CASE. IF phù hợp với điều kiện logic, khoảng giá trị và nhiều nhánh có thứ tự. CASE phù hợp khi so khớp một biểu thức với danh sách giá trị rời rạc, chẳng hạn ánh xạ mã trạng thái sang nhóm nghiệp vụ.

Bài học này hướng dẫn **dùng IF và CASE để phân loại đơn hàng theo trạng thái**. Bạn sẽ xây dựng trường chuẩn hóa, phân nhóm trạng thái, tạo cờ kiểm tra và thứ tự sắp xếp, xử lý giá trị thiếu/không xác định, rồi kiểm tra kết quả ở cấp đơn hàng.

Sau bài học, bạn có thể:

- Giải thích calculated field và thời điểm Tableau đánh giá biểu thức.
- Viết cú pháp IF, ELSEIF, ELSE và CASE, WHEN, THEN, ELSE.
- Phân biệt điều kiện logic với phép so khớp giá trị rời rạc.
- Chuẩn hóa trạng thái có khoảng trắng, chữ hoa/thường và giá trị rỗng.
- Gom nhiều trạng thái nguồn vào nhóm nghiệp vụ.
- Xử lý trạng thái mới chưa có trong danh mục.
- Tạo cờ đơn hàng đang mở, đã hoàn tất hoặc cần kiểm tra.
- Tạo mã thứ tự để sắp xếp nhóm trạng thái theo quy trình.
- Tránh lỗi trộn kiểu dữ liệu, so sánh NULL và nhầm grain đơn hàng với dòng hàng.
- Kiểm tra số đơn bằng COUNTD và đối soát tổng theo nhóm.

Bài thuộc chương **Trường tính toán Tableau** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Dữ liệu minh họa:** Bảng Orders có một dòng cho mỗi đơn hàng. Order ID là mã đơn; Order Status là trạng thái từ hệ thống nguồn. Bộ trạng thái chuẩn gồm New, Pending, Processing, Shipped, In Transit, Delivered, Cancelled và Returned. Dữ liệu mẫu còn có một giá trị NULL, một chuỗi rỗng và một trạng thái On Hold chưa được thêm vào danh mục. Đây là dữ liệu minh họa để thực hành, không phải danh mục trạng thái bắt buộc cho mọi doanh nghiệp.

## 1. Calculated field trong Tableau

### 1.1. Calculated field là gì?

Calculated field là trường được tạo bằng biểu thức trong Tableau. Trường tính toán có thể dùng để:

- Chuẩn hóa văn bản.
- Phân loại trạng thái.
- Tính chỉ tiêu từ các trường khác.
- Tạo nhãn, nhóm hoặc cờ logic.
- Hỗ trợ filter, color, label, detail và sort trong worksheet.

Ví dụ, từ trường Order Status, ta có thể tạo Status Group với các nhóm Đang xử lý, Đang giao, Hoàn tất, Đã hủy và Chưa xác định.

### 1.2. Tạo calculated field

Trong Tableau Desktop:

1. Kết nối nguồn dữ liệu và mở worksheet.
2. Trong Data pane, mở menu hoặc nhấp chuột phải vào vùng trống.
3. Chọn Create Calculated Field.
4. Đặt tên trường.
5. Nhập biểu thức.
6. Kiểm tra thông báo lỗi và kiểu dữ liệu.
7. Chọn OK để lưu.

Tên menu có thể thay đổi nhẹ theo phiên bản Tableau. Calculated field xuất hiện trong Data pane và có thể được dùng trong worksheet.

### 1.3. Tableau đánh giá calculated field như thế nào?

Calculated field không nhất thiết tạo một cột vật lý mới trong database. Tùy connector, loại nguồn và biểu thức, Tableau có thể chuyển phép tính xuống nguồn (query pushdown) hoặc thực hiện trong Tableau.

Vì vậy:

- Một phép tính đơn giản có thể được thực thi trong SQL.
- Một số phép tính có thể được xử lý ở Tableau layer.
- Cùng một calculated field có thể được dùng trong nhiều worksheet.
- Hiệu năng phụ thuộc nguồn, connector, biểu thức và cách trường được dùng trong view.

Không giả định calculated field luôn được lưu sẵn trong nguồn. Nếu cần tối ưu, hãy kiểm tra truy vấn và hiệu năng thực tế.

### 1.4. Phân biệt row-level và aggregate calculation

Phân loại Order Status thường là phép tính ở cấp dòng dữ liệu:

- Mỗi dòng có một Order ID.
- Mỗi dòng có một Order Status.
- Calculated field trả về một nhóm trạng thái cho dòng đó.

Khi đưa trường phân loại vào view, Tableau tổng hợp các dòng theo nhóm. Nếu dữ liệu nguồn có nhiều dòng chi tiết cho một đơn hàng, cần xác định rõ trạng thái là thuộc đơn hàng hay dòng hàng. Không mặc định một đơn hàng chỉ có một dòng trong mọi hệ thống.

## 2. Bộ dữ liệu thực hành

Dùng bảng Orders sau:

| Order ID | Order Date | Order Status | Amount |
|---|---|---|---:|
| O1001 | 03/01/2026 | New | 1.200.000 |
| O1002 | 03/01/2026 | Processing | 850.000 |
| O1003 | 04/01/2026 | Shipped | 2.400.000 |
| O1004 | 04/01/2026 | Delivered | 1.500.000 |
| O1005 | 05/01/2026 | Cancelled | 650.000 |
| O1006 | 05/01/2026 | Returned | 900.000 |
| O1007 | 06/01/2026 | Pending | 750.000 |
| O1008 | 06/01/2026 | In Transit | 1.800.000 |
| O1009 | 07/01/2026 |  shipped  | 1.100.000 |
| O1010 | 07/01/2026 | On Hold | 500.000 |
| O1011 | 08/01/2026 |  | 400.000 |
| O1012 | 08/01/2026 | NULL | 300.000 |

Trong bảng, O1009 có khoảng trắng ở đầu và cuối trạng thái. O1011 có chuỗi rỗng; O1012 có giá trị NULL. On Hold là trạng thái chưa có trong danh mục chuẩn.

### 2.1. Mục tiêu phân loại

Dùng quy tắc minh họa:

| Trạng thái nguồn | Nhóm nghiệp vụ |
|---|---|
| New | Đang xử lý |
| Pending | Đang xử lý |
| Processing | Đang xử lý |
| Shipped | Đang giao |
| In Transit | Đang giao |
| Delivered | Hoàn tất |
| Cancelled | Đã hủy |
| Returned | Đã trả hàng |
| NULL hoặc chuỗi rỗng | Chưa xác định |
| Trạng thái khác | Khác / cần kiểm tra |

Quy tắc này gom trạng thái kỹ thuật thành nhóm dễ đọc trên dashboard. Doanh nghiệp cần xác nhận quy trình thực tế trước khi dùng các nhóm này cho KPI vận hành.

### 2.2. Kết quả mong đợi

| Nhóm nghiệp vụ | Số đơn |
|---|---:|
| Đang xử lý | 3 |
| Đang giao | 3 |
| Hoàn tất | 1 |
| Đã hủy | 1 |
| Đã trả hàng | 1 |
| Chưa xác định | 2 |
| Khác / cần kiểm tra | 1 |
| **Tổng** | **12** |

Đối chiếu nhóm Đang giao gồm O1003, O1008 và O1009. Tổng số đơn theo các nhóm là 3 + 3 + 1 + 1 + 1 + 2 + 1 = 12, khớp với 12 Order ID trong dữ liệu mẫu.

## 3. Chuẩn hóa trạng thái trước khi phân loại

### 3.1. Vì sao cần chuẩn hóa?

Các giá trị sau có thể cùng ý nghĩa:

- Shipped
- shipped
- SHIPPED
- có khoảng trắng ở đầu hoặc cuối như " shipped "

Nếu so khớp trực tiếp mà không chuẩn hóa, dữ liệu có thể bị tách thành nhiều nhóm ngoài ý muốn.

Chuẩn hóa trước khi phân loại giúp:

- Loại bỏ khoảng trắng thừa.
- Đồng nhất chữ hoa/thường.
- Xử lý NULL và chuỗi rỗng.
- Giữ trạng thái nguồn để kiểm tra khi cần.

### 3.2. Tạo trường Normalized Status

Tạo calculated field tên Normalized Status:

~~~tableau
IF ISNULL([Order Status])
    OR TRIM([Order Status]) = ""
THEN
    "UNKNOWN"
ELSE
    UPPER(TRIM([Order Status]))
END
~~~

Giải thích:

- ISNULL kiểm tra giá trị NULL.
- TRIM loại bỏ khoảng trắng ở đầu và cuối chuỗi.
- UPPER chuyển chữ thành chữ hoa.
- NULL và chuỗi rỗng được chuẩn hóa thành UNKNOWN.

Nếu nguồn có nhiều biến thể như "In transit", "IN_TRANSIT" hoặc mã nội bộ, cần bổ sung bước chuẩn hóa phù hợp. Không tự suy đoán các trạng thái khác nhau là tương đương nếu chủ sở hữu nghiệp vụ chưa xác nhận.

### 3.3. Kiểm tra kết quả chuẩn hóa

Tạo worksheet tạm:

- Đưa Order Status vào Rows.
- Đưa Normalized Status vào Rows hoặc Text.
- Đưa COUNTD(Order ID) vào Text.

Kiểm tra:

- " shipped " chuyển thành SHIPPED.
- "Shipped" chuyển thành SHIPPED.
- NULL chuyển thành UNKNOWN.
- Chuỗi rỗng chuyển thành UNKNOWN.
- On Hold chuyển thành ON HOLD.

Giữ trường nguồn để truy ngược các giá trị chưa được phân loại.

## 4. Dùng CASE để ánh xạ trạng thái rời rạc

### 4.1. Cú pháp CASE

CASE phù hợp khi một biểu thức được so khớp với các giá trị cụ thể.

~~~tableau
CASE [Normalized Status]
    WHEN "NEW" THEN "Đang xử lý"
    WHEN "PENDING" THEN "Đang xử lý"
    WHEN "PROCESSING" THEN "Đang xử lý"
    WHEN "SHIPPED" THEN "Đang giao"
    WHEN "IN TRANSIT" THEN "Đang giao"
    WHEN "DELIVERED" THEN "Hoàn tất"
    WHEN "CANCELLED" THEN "Đã hủy"
    WHEN "RETURNED" THEN "Đã trả hàng"
    WHEN "UNKNOWN" THEN "Chưa xác định"
    ELSE "Khác / cần kiểm tra"
END
~~~

Đặt tên calculated field là Order Status Group.

### 4.2. Cách CASE hoạt động

- Tableau đánh giá biểu thức sau CASE.
- So sánh với từng giá trị trong WHEN.
- Khi khớp, trả về kết quả sau THEN tương ứng.
- Nếu không khớp, trả về ELSE.
- Nếu không có ELSE và không có giá trị khớp, kết quả có thể là NULL.

Nên có ELSE để trạng thái mới từ nguồn không biến mất khỏi báo cáo. Trong ví dụ, On Hold không có trong danh sách WHEN nên đi vào "Khác / cần kiểm tra".

### 4.3. CASE không phải chuỗi điều kiện tùy ý

CASE phù hợp với so khớp giá trị rời rạc. Nó không phù hợp trực tiếp với điều kiện như:

- Amount lớn hơn 1.000.000.
- Ngày đơn hàng nằm trong 7 ngày gần nhất.
- Trạng thái là NULL hoặc chuỗi rỗng.
- Tỷ lệ đạt mục tiêu nằm trong một khoảng.

Với các điều kiện này, dùng IF hoặc chuẩn hóa thành một giá trị rồi CASE.

### 4.4. Khi nào một giá trị cần nhiều nhánh?

Nếu nhiều giá trị nguồn cùng thuộc một nhóm, có thể lặp nhiều WHEN cùng trả về một nhãn như ví dụ trên. Điều này rõ ràng và dễ đọc.

Nếu danh mục trạng thái có hàng chục hoặc hàng trăm giá trị, cân nhắc duy trì bảng mapping trong nguồn dữ liệu hoặc bảng dimension thay vì viết một calculated field CASE quá dài.

## 5. Dùng IF và ELSEIF để phân loại theo điều kiện

### 5.1. Cú pháp IF

~~~tableau
IF <điều kiện 1> THEN <kết quả 1>
ELSEIF <điều kiện 2> THEN <kết quả 2>
ELSE <kết quả mặc định>
END
~~~

IF đánh giá các điều kiện theo thứ tự từ trên xuống. Điều kiện đầu tiên đúng sẽ quyết định kết quả; các nhánh sau không được dùng cho dòng đó.

### 5.2. Phân loại trạng thái bằng IF

~~~tableau
IF [Normalized Status] = "UNKNOWN" THEN
    "Chưa xác định"
ELSEIF [Normalized Status] = "NEW"
    OR [Normalized Status] = "PENDING"
    OR [Normalized Status] = "PROCESSING" THEN
    "Đang xử lý"
ELSEIF [Normalized Status] = "SHIPPED"
    OR [Normalized Status] = "IN TRANSIT" THEN
    "Đang giao"
ELSEIF [Normalized Status] = "DELIVERED" THEN
    "Hoàn tất"
ELSEIF [Normalized Status] = "CANCELLED" THEN
    "Đã hủy"
ELSEIF [Normalized Status] = "RETURNED" THEN
    "Đã trả hàng"
ELSE
    "Khác / cần kiểm tra"
END
~~~

Với các trạng thái rời rạc, CASE thường ngắn gọn hơn. IF vẫn đúng và hữu ích khi cần thêm điều kiện khác nhau giữa các nhánh.

### 5.3. Ví dụ IF theo ngưỡng giá trị

Giả sử cần phân nhóm giá trị đơn hàng:

~~~tableau
IF [Amount] >= 2000000 THEN
    "Giá trị cao"
ELSEIF [Amount] >= 1000000 THEN
    "Giá trị trung bình"
ELSE
    "Giá trị thấp"
END
~~~

Điều kiện phải được xếp theo thứ tự từ ngưỡng cao xuống thấp. Nếu kiểm tra Amount >= 1000000 trước, đơn 2.400.000 sẽ khớp nhánh trung bình và không bao giờ tới nhánh giá trị cao.

### 5.4. Ví dụ IF kết hợp nhiều điều kiện

~~~tableau
IF [Normalized Status] = "CANCELLED"
    OR [Normalized Status] = "RETURNED" THEN
    "Đóng do hủy/trả"
ELSEIF [Normalized Status] = "DELIVERED" THEN
    "Đóng thành công"
ELSE
    "Chưa đóng"
END
~~~

Ví dụ này tạo một phân loại khác với Order Status Group. Hãy đặt tên riêng để người dùng không nhầm nhóm vận hành với trạng thái đóng/mở.

## 6. So sánh IF và CASE

| Tiêu chí | IF / ELSEIF | CASE |
|---|---|---|
| Điều kiện logic | Rất phù hợp | Hạn chế |
| So sánh ngưỡng | Phù hợp | Không phù hợp trực tiếp |
| So khớp mã/trạng thái rời rạc | Dùng được | Rất phù hợp |
| Nhiều điều kiện AND/OR | Phù hợp | Cần chuẩn hóa hoặc dùng IF |
| Thứ tự nhánh | Quan trọng | Giá trị khớp được ánh xạ |
| Đọc danh mục mã trạng thái | Có thể dài | Thường gọn hơn |
| Giá trị mặc định | ELSE | ELSE |

### 6.1. Quy tắc lựa chọn nhanh

Dùng CASE khi câu hỏi là:

“Giá trị này bằng mã nào trong danh sách?”

Dùng IF khi câu hỏi là:

“Dòng này có thỏa điều kiện nào, theo thứ tự ưu tiên nào?”

Ví dụ:

- Order Status = SHIPPED → dùng CASE.
- Amount >= Target → dùng IF.
- Order Date nằm trong một khoảng và Status chưa hoàn tất → dùng IF.
- Status NULL hoặc rỗng → dùng ISNULL và IF trước khi CASE.

### 6.2. Không chọn hàm chỉ theo độ dài công thức

Công thức ngắn hơn chưa chắc đúng nghiệp vụ hơn. Ưu tiên biểu thức mà người bảo trì có thể đọc, kiểm tra biên và mở rộng khi danh mục trạng thái thay đổi.

## 7. Xử lý NULL, chuỗi rỗng và trạng thái chưa biết

### 7.1. NULL không phải chuỗi rỗng

NULL nghĩa là không có giá trị. Chuỗi rỗng là một chuỗi có độ dài bằng 0. Khoảng trắng có thể tạo ra chuỗi không rỗng nhưng không có nội dung hữu ích.

Không kiểm tra NULL bằng phép so sánh bằng. Dùng ISNULL.

### 7.2. Phân biệt các trường hợp

| Dữ liệu nguồn | Sau TRIM | Sau chuẩn hóa |
|---|---|---|
| NULL | NULL | UNKNOWN |
| Chuỗi rỗng | Chuỗi rỗng | UNKNOWN |
| Ba dấu cách | Chuỗi rỗng | UNKNOWN |
| shipped | shipped | SHIPPED |
| " shipped " | shipped | SHIPPED |
| On Hold | On Hold | ON HOLD |

### 7.3. Vì sao cần ELSE?

Hệ thống nguồn có thể thêm trạng thái mới mà workbook chưa biết. Nếu không có ELSE, các giá trị mới có thể thành NULL và bị ẩn khỏi view hoặc khó phát hiện.

Dùng ELSE "Khác / cần kiểm tra" để giữ lại các giá trị chưa được phân loại. Sau đó tạo bảng kiểm tra các trạng thái khác để chủ sở hữu dữ liệu cập nhật mapping.

### 7.4. Không gộp trạng thái không rõ nghĩa

Ví dụ "On Hold" có thể là đơn đang tạm dừng, chờ thanh toán hoặc chờ kiểm tra gian lận. Không tự động gộp vào "Đang xử lý" nếu quy trình doanh nghiệp chưa xác định.

Giữ nhóm "Khác / cần kiểm tra" giúp nhìn thấy dữ liệu chưa được quản trị thay vì che giấu nó.

## 8. Tạo cờ đơn hàng bằng IF

Ngoài nhãn nhóm, có thể tạo các calculated field dạng Boolean để lọc hoặc tính KPI.

### 8.1. Cờ đơn hàng đang mở

~~~tableau
[Order Status Group] = "Đang xử lý"
OR [Order Status Group] = "Đang giao"
~~~

Đặt tên là Is Open Order. Kết quả TRUE/FALSE.

### 8.2. Cờ đơn hàng hoàn tất

~~~tableau
[Order Status Group] = "Hoàn tất"
~~~

Đặt tên Is Successfully Delivered.

### 8.3. Cờ cần kiểm tra dữ liệu

~~~tableau
[Order Status Group] = "Chưa xác định"
OR [Order Status Group] = "Khác / cần kiểm tra"
~~~

Đặt tên Is Status Exception.

### 8.4. Đếm số đơn phân biệt

Nếu nguồn có đúng một dòng cho mỗi đơn, COUNT(Order ID) có thể đếm số dòng. Nhưng nếu nguồn là order-line fact có nhiều dòng cho một đơn, cần dùng COUNTD(Order ID) để đếm đơn phân biệt.

Ví dụ tạo measure trong view:

~~~tableau
COUNTD([Order ID])
~~~

Không dùng COUNTD thay cho tổng dòng hàng nếu câu hỏi nghiệp vụ là số dòng chi tiết. Grain phải phù hợp với KPI.

## 9. Tạo thứ tự hiển thị bằng CASE

Tableau có thể sắp xếp nhãn theo alphabet, nhưng thứ tự đó thường không theo quy trình xử lý. Tạo calculated field Status Sort Order:

~~~tableau
CASE [Order Status Group]
    WHEN "Đang xử lý" THEN 1
    WHEN "Đang giao" THEN 2
    WHEN "Hoàn tất" THEN 3
    WHEN "Đã hủy" THEN 4
    WHEN "Đã trả hàng" THEN 5
    WHEN "Chưa xác định" THEN 6
    ELSE 7
END
~~~

Trong worksheet:

1. Nhấp phải vào Order Status Group trong Data pane.
2. Chọn Default Properties → Sort nếu giao diện hỗ trợ.
3. Chọn sort theo field Status Sort Order.
4. Chọn Aggregation phù hợp, thường là Minimum hoặc một cách tổng hợp xác định khi mỗi nhóm có một mã duy nhất.
5. Kiểm tra thứ tự trong Rows/Columns.

Có thể sắp xếp trực tiếp trong view bằng Sort dialog. Tên menu có thể khác theo phiên bản.

## 10. Kiểm tra phân loại trong worksheet

### 10.1. Tạo bảng kiểm tra

Kéo các trường vào một worksheet:

- Order ID vào Rows.
- Order Status vào Rows.
- Normalized Status vào Rows.
- Order Status Group vào Rows.
- COUNTD(Order ID) vào Text.

Kiểm tra từng dòng để chắc chắn trạng thái nguồn được chuẩn hóa và ánh xạ đúng.

### 10.2. Tạo biểu đồ số đơn theo nhóm

- Order Status Group vào Rows.
- COUNTD(Order ID) vào Columns hoặc Text.
- Sort theo Status Sort Order.
- Thêm Amount vào Tooltip nếu cần phân tích giá trị.

Kết quả mong đợi:

| Nhóm | Số đơn |
|---|---:|
| Đang xử lý | 3 |
| Đang giao | 3 |
| Hoàn tất | 1 |
| Đã hủy | 1 |
| Đã trả hàng | 1 |
| Chưa xác định | 2 |
| Khác / cần kiểm tra | 1 |
| **Tổng** | **12** |

### 10.3. Đối soát tổng

Tổng COUNTD(Order ID) trên toàn bộ dữ liệu phải là 12. Tổng các nhóm cũng phải là 12 nếu mỗi đơn được phân vào đúng một nhóm và nhóm không chồng lấn.

Nếu tổng nhóm nhỏ hơn tổng đơn:

- Có thể một trạng thái trả về NULL.
- Có thể filter đang ẩn nhóm.
- Có thể một số Order ID bị thiếu.
- Có thể logic ELSE chưa bao phủ.

Nếu tổng nhóm lớn hơn tổng đơn:

- Có thể một đơn có nhiều trạng thái do dữ liệu nhiều dòng.
- Có thể phép đếm đang dùng COUNT thay vì COUNTD.
- Có thể phân loại theo line-level rồi cộng đơn trùng giữa các nhóm.

## 11. Lưu ý về grain khi dữ liệu có nhiều dòng cho một đơn

### 11.1. Một đơn có nhiều order lines

Trong hệ thống bán hàng, một Order ID có thể xuất hiện ở nhiều dòng sản phẩm. Nếu Order Status là thuộc tính cấp đơn và lặp lại trên từng dòng, calculated field sẽ phân loại từng dòng, nhưng COUNTD(Order ID) vẫn đếm mỗi đơn một lần trong một nhóm nếu trạng thái nhất quán.

### 11.2. Một đơn có trạng thái khác nhau trên từng dòng

Nếu mỗi dòng hàng có trạng thái fulfillment riêng, một đơn có thể đồng thời có dòng đã giao và dòng đang xử lý. Khi đó không thể coi Order Status là một thuộc tính duy nhất của đơn hàng.

Cần xác định quy tắc tổng hợp cấp đơn, ví dụ:

- Chỉ coi đơn hoàn tất khi tất cả dòng đã giao.
- Coi đơn đang xử lý nếu còn ít nhất một dòng chưa hoàn tất.
- Tách trạng thái đơn hàng và trạng thái fulfillment line thành hai dimension/chỉ tiêu riêng.

Không tự chọn một quy tắc nếu nghiệp vụ chưa xác nhận.

### 11.3. Tránh đếm trùng khi cộng nhóm

COUNTD theo từng nhóm có thể không cộng thành COUNTD toàn bộ nếu cùng một Order ID xuất hiện ở nhiều nhóm. Điều này là đúng với dữ liệu có trạng thái khác nhau theo line.

Nếu báo cáo yêu cầu tổng số đơn theo trạng thái đơn hàng, phải tạo một bảng/logic ở grain một dòng mỗi đơn hoặc quy tắc xác định trạng thái đơn.

## 12. Mở rộng: phân loại trạng thái theo SLA bằng IF

Có thể kết hợp trạng thái với ngày đặt hàng để đánh dấu đơn đang xử lý quá lâu.

Ví dụ: đơn ở nhóm Đang xử lý hơn 2 ngày được gắn cờ quá hạn. Công thức minh họa:

~~~tableau
IF [Order Status Group] = "Đang xử lý"
    AND NOT ISNULL([Order Date])
    AND DATEDIFF('day', [Order Date], TODAY()) > 2
THEN
    "Quá hạn xử lý"
ELSEIF [Order Status Group] = "Đang xử lý" THEN
    "Trong hạn xử lý"
ELSE
    "Không áp dụng"
END
~~~

DATEDIFF tính khoảng cách theo đơn vị ngày trong ví dụ. Cần thống nhất SLA tính theo ngày lịch hay ngày làm việc, thời điểm bắt đầu, múi giờ và có loại trừ cuối tuần/ngày nghỉ hay không.

Nếu cần tính ngày làm việc, không thể chỉ dùng DATEDIFF('day') rồi gọi đó là số ngày làm việc; cần lịch làm việc hoặc calendar dimension phù hợp.

### 12.1. Kiểm tra thời điểm hiện tại

TODAY() phụ thuộc môi trường thực thi và ngày hiện tại của hệ thống. Khi kiểm thử SLA, ghi lại ngày chạy và đảm bảo Tableau Server/Cloud, nguồn và người dùng hiểu cùng quy tắc thời gian.

Nếu SLA phải dựa trên thời điểm snapshot hoặc ngày báo cáo cố định, dùng tham số hoặc trường As Of Date được quản trị thay cho TODAY().

## 13. Lỗi thường gặp và cách khắc phục

### 13.1. Dùng CASE cho điều kiện khoảng

CASE phù hợp so khớp giá trị cụ thể, không phù hợp trực tiếp với điều kiện lớn hơn/nhỏ hơn. Dùng IF cho ngưỡng và khoảng.

### 13.2. Quên chuẩn hóa khoảng trắng

"SHIPPED" và " shipped " có thể bị coi là các giá trị khác nhau trong logic mapping. Dùng TRIM trước khi phân loại.

### 13.3. So sánh NULL bằng dấu bằng

Dùng ISNULL để kiểm tra NULL. Không dùng [Order Status] = NULL.

### 13.4. Không có ELSE

Trạng thái mới sẽ trả NULL nếu không có nhánh khớp. Thêm ELSE để đưa dữ liệu chưa biết vào nhóm cần kiểm tra.

### 13.5. Các nhánh IF sai thứ tự

Với ngưỡng số, kiểm tra điều kiện hẹp hoặc ngưỡng cao trước điều kiện rộng. Nếu không, nhánh rộng có thể bắt mất các trường hợp đặc biệt.

### 13.6. Kết quả các nhánh không cùng kiểu dữ liệu

Một calculated field nên trả cùng kiểu dữ liệu ở tất cả nhánh. Không trả số ở nhánh này và chuỗi ở nhánh khác nếu không có chuyển đổi có chủ đích.

### 13.7. Đếm dòng thay vì đếm đơn

COUNT(Order ID) đếm số bản ghi, không nhất thiết là số đơn. Dùng COUNTD khi cần số đơn phân biệt.

### 13.8. Gộp trạng thái chưa rõ nghĩa

Không tự gộp On Hold hoặc trạng thái mới vào nhóm Đang xử lý nếu chưa có quy tắc nghiệp vụ. Giữ nhóm ngoại lệ để điều tra.

### 13.9. Dùng TODAY() mà không thống nhất SLA

TODAY() không thay thế lịch làm việc, múi giờ hoặc thời điểm snapshot. Xác định rõ quy tắc trước khi phân loại quá hạn.

## 14. Quy trình xây dựng và nghiệm thu calculated field

1. **Xác định grain:** mỗi dòng là đơn hàng hay dòng hàng.
2. **Kiểm kê trạng thái nguồn:** liệt kê các giá trị khác nhau, NULL và chuỗi rỗng.
3. **Chuẩn hóa:** trim khoảng trắng, thống nhất chữ hoa/thường và alias.
4. **Thống nhất mapping:** chủ sở hữu quy trình xác nhận trạng thái thuộc nhóm nào.
5. **Chọn hàm:** CASE cho mã rời rạc; IF cho điều kiện logic/ngưỡng.
6. **Xử lý ngoại lệ:** NULL, chuỗi rỗng và giá trị chưa biết.
7. **Tạo calculated field:** kiểm tra kiểu dữ liệu và lỗi cú pháp.
8. **Tạo thứ tự:** dùng sort order thay cho alphabet nếu quy trình cần.
9. **Kiểm tra worksheet:** xem từng trạng thái nguồn và nhóm đích.
10. **Đối soát số lượng:** COUNTD đơn hàng và tổng theo nhóm.
11. **Kiểm tra filter:** xác nhận tổng thay đổi đúng theo date, region và các filter khác.
12. **Tài liệu hóa:** lưu danh mục trạng thái, mapping, owner và ngày cập nhật.

## 15. Bài tập thực hành

Dùng dữ liệu Orders ở mục 2. Có 12 Order ID, trong đó O1009 có khoảng trắng trong trạng thái, O1010 có trạng thái On Hold, O1011 là chuỗi rỗng và O1012 là NULL.

### Bài 1 — Chuẩn hóa trạng thái

Viết calculated field Normalized Status để:

- Chuyển chuỗi về chữ hoa.
- Loại bỏ khoảng trắng đầu/cuối.
- Chuyển NULL và chuỗi rỗng thành UNKNOWN.

Nêu kết quả của O1009, O1011 và O1012.

### Bài 2 — Dùng CASE

Viết Order Status Group bằng CASE để gom:

- New, Pending, Processing → Đang xử lý.
- Shipped, In Transit → Đang giao.
- Delivered → Hoàn tất.
- Cancelled → Đã hủy.
- Returned → Đã trả hàng.
- UNKNOWN → Chưa xác định.
- Giá trị khác → Khác / cần kiểm tra.

### Bài 3 — Dùng IF

Viết cùng logic phân loại bằng IF/ELSEIF. Giải thích vì sao CASE ngắn gọn hơn khi chỉ so khớp các trạng thái rời rạc.

### Bài 4 — Phân loại theo Amount

Viết calculated field phân nhóm:

- Amount từ 2.000.000 trở lên: Giá trị cao.
- Từ 1.000.000 đến dưới 2.000.000: Giá trị trung bình.
- Dưới 1.000.000: Giá trị thấp.

Giải thích vì sao kiểm tra ngưỡng cao trước.

### Bài 5 — Tạo cờ

Viết Is Open Order và Is Status Exception. Xác định nhóm nào được coi là đang mở theo quy tắc ví dụ.

### Bài 6 — Tạo sort order

Viết Status Sort Order bằng CASE theo thứ tự quy trình. Giải thích cách dùng trường này để sắp xếp Order Status Group.

### Bài 7 — Đối soát grain

Nếu bảng nguồn có 20 dòng order line nhưng chỉ 12 Order ID phân biệt, vì sao COUNT(Order ID) và COUNTD(Order ID) khác nhau? Nếu một đơn có nhiều trạng thái line, cần quy tắc gì trước khi gọi đó là trạng thái đơn hàng?

### Bài 8 — Phân loại SLA

Viết IF để đánh dấu đơn đang xử lý quá 2 ngày. Nêu các giả định về ngày lịch, múi giờ và ngày nghỉ cần thống nhất.

## 16. Gợi ý tự đối chiếu

### Bài 1

~~~tableau
IF ISNULL([Order Status])
    OR TRIM([Order Status]) = ""
THEN
    "UNKNOWN"
ELSE
    UPPER(TRIM([Order Status]))
END
~~~

- O1009: SHIPPED.
- O1011: UNKNOWN.
- O1012: UNKNOWN.

### Bài 2

~~~tableau
CASE [Normalized Status]
    WHEN "NEW" THEN "Đang xử lý"
    WHEN "PENDING" THEN "Đang xử lý"
    WHEN "PROCESSING" THEN "Đang xử lý"
    WHEN "SHIPPED" THEN "Đang giao"
    WHEN "IN TRANSIT" THEN "Đang giao"
    WHEN "DELIVERED" THEN "Hoàn tất"
    WHEN "CANCELLED" THEN "Đã hủy"
    WHEN "RETURNED" THEN "Đã trả hàng"
    WHEN "UNKNOWN" THEN "Chưa xác định"
    ELSE "Khác / cần kiểm tra"
END
~~~

### Bài 3

~~~tableau
IF [Normalized Status] = "UNKNOWN" THEN
    "Chưa xác định"
ELSEIF [Normalized Status] = "NEW"
    OR [Normalized Status] = "PENDING"
    OR [Normalized Status] = "PROCESSING" THEN
    "Đang xử lý"
ELSEIF [Normalized Status] = "SHIPPED"
    OR [Normalized Status] = "IN TRANSIT" THEN
    "Đang giao"
ELSEIF [Normalized Status] = "DELIVERED" THEN
    "Hoàn tất"
ELSEIF [Normalized Status] = "CANCELLED" THEN
    "Đã hủy"
ELSEIF [Normalized Status] = "RETURNED" THEN
    "Đã trả hàng"
ELSE
    "Khác / cần kiểm tra"
END
~~~

CASE gọn hơn vì chỉ cần so khớp một trường với các mã rời rạc. IF linh hoạt hơn khi mỗi nhánh có điều kiện khác nhau.

### Bài 4

~~~tableau
IF [Amount] >= 2000000 THEN
    "Giá trị cao"
ELSEIF [Amount] >= 1000000 THEN
    "Giá trị trung bình"
ELSE
    "Giá trị thấp"
END
~~~

Ngưỡng cao được kiểm tra trước để đơn 2.400.000 không bị nhánh từ 1.000.000 bắt mất.

### Bài 5

~~~tableau
[Order Status Group] = "Đang xử lý"
OR [Order Status Group] = "Đang giao"
~~~

~~~tableau
[Order Status Group] = "Chưa xác định"
OR [Order Status Group] = "Khác / cần kiểm tra"
~~~

Theo quy tắc ví dụ, nhóm Đang xử lý và Đang giao được coi là đơn mở. Chủ sở hữu quy trình cần xác nhận nếu On Hold có được tính là đang mở hay không.

### Bài 6

~~~tableau
CASE [Order Status Group]
    WHEN "Đang xử lý" THEN 1
    WHEN "Đang giao" THEN 2
    WHEN "Hoàn tất" THEN 3
    WHEN "Đã hủy" THEN 4
    WHEN "Đã trả hàng" THEN 5
    WHEN "Chưa xác định" THEN 6
    ELSE 7
END
~~~

Dùng Status Sort Order trong Sort dialog của Order Status Group để sắp xếp tăng dần theo quy trình.

### Bài 7

COUNT đếm số dòng có giá trị Order ID. COUNTD đếm số mã đơn phân biệt. Với order-line fact, một đơn có thể xuất hiện nhiều dòng nên COUNT lớn hơn COUNTD. Nếu trạng thái khác nhau theo line, phải xác định quy tắc trạng thái cấp đơn hoặc tách chỉ tiêu trạng thái đơn và trạng thái fulfillment line.

### Bài 8

~~~tableau
IF [Order Status Group] = "Đang xử lý"
    AND NOT ISNULL([Order Date])
    AND DATEDIFF('day', [Order Date], TODAY()) > 2
THEN
    "Quá hạn xử lý"
ELSEIF [Order Status Group] = "Đang xử lý" THEN
    "Trong hạn xử lý"
ELSE
    "Không áp dụng"
END
~~~

Cần thống nhất ngày lịch hay ngày làm việc, múi giờ, thời điểm bắt đầu SLA, ngày nghỉ và thời điểm snapshot. Nếu cần ngày làm việc, dùng calendar có đánh dấu ngày làm việc thay vì chỉ DATEDIFF theo ngày lịch.

## Ghi nhớ để áp dụng

CASE phù hợp để ánh xạ một trường trạng thái hoặc mã phân loại sang nhóm nghiệp vụ. IF phù hợp với điều kiện logic, khoảng giá trị, ngày tháng và thứ tự ưu tiên. Trước khi dùng hai hàm, hãy chuẩn hóa dữ liệu bằng TRIM, UPPER và ISNULL; luôn có ELSE để phát hiện trạng thái chưa được quản trị.

Phân loại đúng còn phụ thuộc grain. Nếu dữ liệu có nhiều dòng cho một đơn, COUNTD(Order ID) mới phản ánh số đơn phân biệt; nếu trạng thái khác nhau theo từng dòng, cần quy tắc tổng hợp cấp đơn được nghiệp vụ xác nhận.

Trước khi phát hành, hãy kiểm tra: **mọi trạng thái nguồn đã được ánh xạ chưa? NULL và chuỗi rỗng có được xử lý riêng không? trạng thái mới có được giữ lại để kiểm tra không? thứ tự nhóm có đúng quy trình không? tổng số đơn theo nhóm có đối soát với COUNTD toàn bộ không?**
