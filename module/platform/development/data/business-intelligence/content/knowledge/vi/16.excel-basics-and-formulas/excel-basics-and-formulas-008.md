# Tính doanh thu và số đơn theo nhiều điều kiện với SUMIFS và COUNTIFS

## Mục tiêu bài học

Trong **Business Intelligence (BI)**, một báo cáo không chỉ cần biết tổng tiền hay tổng số đơn. Người quản lý thường hỏi: “Doanh thu của miền Bắc qua kênh WEB trong tháng 5 là bao nhiêu?”, “Có bao nhiêu đơn đã hoàn tất?” hoặc “Giá trị bình quân của những đơn đó là bao nhiêu?”. Những câu hỏi này cần **nhiều điều kiện được áp dụng đồng thời**, thay vì chỉ SUM hoặc COUNT toàn bộ dữ liệu.

**SUMIFS** và **COUNTIFS** là hai hàm Excel quan trọng để xây bảng tổng hợp báo cáo, đối soát KPI và tạo nguồn cho dashboard. Khi kết hợp với **Excel Table**, ô tham số và quy tắc ngày tháng rõ ràng, bạn có thể viết công thức dễ đọc, dễ bảo trì và ít sai hơn.

Sau bài học, bạn có thể:

- Phân biệt **SUMIFS** (cộng giá trị) và **COUNTIFS** (đếm dòng đáp ứng điều kiện).
- Tính tổng tiền và số đơn theo trạng thái, miền, kênh, khoảng ngày và ngưỡng giá trị.
- Hiểu logic **AND** mặc định, xử lý yêu cầu **OR** và tránh cộng trùng khi các tập chồng lấn.
- Viết điều kiện ngày theo khoảng nửa mở để không bỏ sót dữ liệu có giờ.
- Dùng Excel Table, tham chiếu có cấu trúc, tham chiếu tuyệt đối và ô tham số để thiết kế bảng báo cáo động.
- Phân biệt **số dòng** với **số đơn duy nhất** khi bảng chứa nhiều dòng mặt hàng trên một đơn.
- Kiểm tra kiểu dữ liệu, giá trị thiếu, trạng thái mới, công thức sai và đối soát số liệu đầu ra.

Bài học thuộc chương **Excel và công thức cơ bản** của module **BUSINESS_INTELLIGENCE**, hướng đến xây dựng báo cáo phục vụ quyết định kinh doanh bằng Excel và chuẩn bị nguồn số liệu đáng tin cho Power BI, Tableau hoặc Looker.

> **Quy ước nghiệp vụ:** Trong toàn bộ ví dụ giả định, **doanh thu báo cáo minh họa** được tính bằng tổng **amount_vnd** của đơn có **status = COMPLETED**. Các trạng thái khác bị loại. Đây chỉ là một chỉ số quản trị phục vụ học tập, **không tự động là doanh thu được ghi nhận theo kế toán**. Ở dự án thật, cách ghi nhận doanh thu, hoàn tiền, thuế và ngày nghiệp vụ phải được chủ sở hữu chỉ số phê duyệt.

## 1. Chuyển câu hỏi kinh doanh thành điều kiện dữ liệu

Xét yêu cầu:

**“Tính doanh thu và số đơn hoàn tất của miền Bắc, kênh WEB, tháng 05/2026.”**

Điều kiện cần áp:

~~~text
status = "COMPLETED"
region = "Bắc"
channel = "WEB"
order_date >= 01/05/2026
order_date < 01/06/2026
~~~

Phải phân biệt:

- **Đối tượng đang tính:** Một đơn hàng đã được làm sạch.
- **Measure:** Tổng amount_vnd hoặc số đơn.
- **Dimension dùng lọc:** Trạng thái, miền, kênh, ngày.
- **Đơn vị:** VND cho giá trị tiền, đơn cho phép đếm.
- **Mẫu số của AOV:** Chỉ những đơn được tính trong cùng phạm vi với tử số.

Với SUMIFS, các dòng đáp ứng **tất cả** điều kiện được cộng số tiền. Với COUNTIFS, các dòng ấy được đếm. **COUNTIFS chỉ tương đương số đơn khi một dòng nguồn thực sự đại diện cho một đơn duy nhất**.

Điều cần nhớ trước khi mở Excel là: **đúng công thức chưa chắc đúng KPI nếu định nghĩa và grain của dữ liệu sai**.

## 2. Bộ dữ liệu mẫu: 16 đơn hàng trong hai tháng

Giả sử hệ thống bán hàng có hai miền **Bắc/Nam**, ba kênh **WEB/STORE/MARKETPLACE**, bốn trạng thái **COMPLETED/CANCELLED/PENDING/RETURNED**.

Bảng nguồn gồm sáu cột:

| Cột | Tên trường | Kiểu đúng | Ý nghĩa |
|---|---|---|---|
| A | order_id | Text | Khóa đơn hàng |
| B | order_date | Excel Date | Ngày nghiệp vụ đã xác nhận |
| C | region | Text | Bắc hoặc Nam |
| D | channel | Text | WEB, STORE, MARKETPLACE |
| E | status | Text | Trạng thái của đơn |
| F | amount_vnd | Number | Giá trị đơn, đơn vị VND |

**Giả định kiểm soát:** Một dòng trên một order_id, không có khóa trùng; tất cả ngày lưu theo dd/MM/yyyy dưới dạng ngày Excel thật; tiền đã được chuẩn hóa về **VND** ở dạng số; dữ liệu hai tháng 04 và 05/2026 đã hoàn tất. Các dòng không đủ điều kiện vẫn có amount_vnd gốc nhưng **không được cộng vào doanh thu báo cáo**.

### 2.1. Dữ liệu nguồn

Nhập dòng tiêu đề ở **A1:F1** và dữ liệu ở **A2:F17**.

| order_id | order_date | region | channel | status | amount_vnd (VND) |
|---|---|---|---|---|---:|
| O001 | 03/04/2026 | Bắc | WEB | COMPLETED | 1.200.000 |
| O002 | 05/04/2026 | Bắc | STORE | COMPLETED | 800.000 |
| O003 | 08/04/2026 | Nam | WEB | COMPLETED | 1.500.000 |
| O004 | 10/04/2026 | Nam | MARKETPLACE | COMPLETED | 950.000 |
| O005 | 12/04/2026 | Bắc | WEB | CANCELLED | 600.000 |
| O006 | 15/04/2026 | Nam | STORE | COMPLETED | 1.100.000 |
| O007 | 17/04/2026 | Bắc | MARKETPLACE | PENDING | 720.000 |
| O008 | 28/04/2026 | Nam | WEB | RETURNED | 500.000 |
| O009 | 02/05/2026 | Bắc | WEB | COMPLETED | 1.400.000 |
| O010 | 04/05/2026 | Nam | MARKETPLACE | COMPLETED | 1.300.000 |
| O011 | 08/05/2026 | Bắc | STORE | COMPLETED | 900.000 |
| O012 | 10/05/2026 | Nam | WEB | COMPLETED | 2.000.000 |
| O013 | 12/05/2026 | Bắc | MARKETPLACE | COMPLETED | 700.000 |
| O014 | 15/05/2026 | Nam | STORE | CANCELLED | 400.000 |
| O015 | 23/05/2026 | Bắc | WEB | COMPLETED | 1.600.000 |
| O016 | 31/05/2026 | Nam | WEB | PENDING | 450.000 |

**Không tạo dòng “Tổng” bên trong bảng giao dịch.** Khi cần tổng, đặt ở bảng báo cáo riêng, tránh vừa cộng dòng chi tiết vừa cộng dòng tổng.

### 2.2. Số liệu kiểm tra gốc

| Trạng thái | Số đơn | Tổng giá trị gốc (VND) |
|---|---:|---:|
| COMPLETED | 11 | 13.450.000 |
| CANCELLED | 2 | 1.000.000 |
| PENDING | 2 | 1.170.000 |
| RETURNED | 1 | 500.000 |
| **Tổng** | **16** | **16.120.000** |

Kiểm tra:

~~~text
11 + 2 + 2 + 1 = 16 dòng đơn

13.450.000 + 1.000.000 + 1.170.000 + 500.000
= 16.120.000 VND

Giá trị các trạng thái bị loại = 2.670.000 VND
Doanh thu báo cáo minh họa = 13.450.000 VND
~~~

Những tổng này là **đáp án đối soát** để phát hiện công thức sai. Không gọi **16.120.000 VND** là doanh thu của bài vì nó bao gồm cả đơn bị hủy, đang chờ và đã trả.

## 3. Chuẩn bị dữ liệu bằng Excel Table

### 3.1. Tạo bảng Orders

1. Chọn toàn bộ **A1:F17**, gồm tiêu đề.
2. Dùng **Insert → Table** hoặc **Ctrl+T**.
3. Xác nhận bảng có header.
4. Đặt **Table Name = Orders**.
5. Kiểm tra **order_id** là Text, **order_date** là Date, **amount_vnd** là Number.
6. Kiểm tra các tên cột đúng với bảng đã nêu và không chứa khoảng trắng thừa.

**Lợi ích:** Khi thêm đơn đúng vào Excel Table, tham chiếu cột như **Orders[amount_vnd]** có thể tự mở rộng. Với vùng cố định như **F2:F17**, bạn phải cẩn trọng khi thêm dữ liệu sau hàng 17.

### 3.2. Tham chiếu Table và tham chiếu địa chỉ ô

Hai công thức sau tương đương trên bộ 16 dòng, nếu bảng có đúng cấu trúc:

~~~excel
=SUMIFS(Orders[amount_vnd];Orders[status];"COMPLETED")
~~~

~~~excel
=SUMIFS($F$2:$F$17;$E$2:$E$17;"COMPLETED")
~~~

Bài học ưu tiên cách thứ nhất. Không trộn những vùng tham chiếu **khác kích thước**, ví dụ **F2:F17** và **E2:E500**, trong cùng SUMIFS/COUNTIFS.

### 3.3. Dấu phân cách công thức theo máy

Các ví dụ dùng **dấu chấm phẩy** giữa các đối số, phù hợp với nhiều cấu hình Excel tại Việt Nam. Một số máy dùng **dấu phẩy** làm dấu phân cách đối số; khi đó hãy đổi đúng dấu phân cách theo cấu hình Excel.

Dấu phân cách đối số của công thức **khác** dấu thập phân hoặc dấu nhóm hàng nghìn của dữ liệu nguồn. Không tự xóa dấu chấm/phẩy trong số tiền để sửa một lỗi công thức.

## 4. SUMIFS: cộng doanh thu theo nhiều điều kiện

### 4.1. Cú pháp

~~~excel
=SUMIFS(sum_range;criteria_range1;criteria1;[criteria_range2;criteria2];...)
~~~

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| sum_range | Cột số cần cộng | Orders[amount_vnd] |
| criteria_range1 | Cột xét điều kiện thứ nhất | Orders[status] |
| criteria1 | Giá trị/điều kiện phải thỏa | "COMPLETED" |
| criteria_range2 | Cột xét điều kiện thứ hai | Orders[region] |
| criteria2 | Điều kiện thứ hai | "Bắc" |

**SUMIFS kết hợp các cặp điều kiện theo logic AND.** Một dòng chỉ được cộng khi đáp ứng **đồng thời tất cả** điều kiện.

### 4.2. Một điều kiện: chỉ đơn COMPLETED

~~~excel
=SUMIFS(Orders[amount_vnd];Orders[status];"COMPLETED")
~~~

Kết quả: **13.450.000 VND**.

Nếu thay bằng:

~~~excel
=SUM(Orders[amount_vnd])
~~~

kết quả là **16.120.000 VND**, cao hơn **2.670.000 VND** vì cộng cả các trạng thái bị loại.

**Đây là khác biệt về định nghĩa KPI**, không phải lỗi tính toán của SUM.

### 4.3. Hai điều kiện: COMPLETED tại miền Bắc

~~~excel
=SUMIFS(
    Orders[amount_vnd];
    Orders[status];"COMPLETED";
    Orders[region];"Bắc"
)
~~~

Kết quả: **6.600.000 VND** từ O001, O002, O009, O011, O013, O015.

### 4.4. Ba điều kiện: COMPLETED, Bắc, WEB

~~~excel
=SUMIFS(
    Orders[amount_vnd];
    Orders[status];"COMPLETED";
    Orders[region];"Bắc";
    Orders[channel];"WEB"
)
~~~

Kết quả:

~~~text
O001 1.200.000
O009 1.400.000
O015 1.600.000

Tổng = 4.200.000 VND
~~~

Điều kiện ở đây là **COMPLETED AND Bắc AND WEB**, không phải Bắc **hoặc** WEB.

## 5. COUNTIFS: đếm các dòng đáp ứng điều kiện

### 5.1. Cú pháp

~~~excel
=COUNTIFS(criteria_range1;criteria1;[criteria_range2;criteria2];...)
~~~

COUNTIFS **không có sum_range** vì nhiệm vụ của nó là **đếm dòng** thỏa điều kiện.

### 5.2. Một điều kiện

~~~excel
=COUNTIFS(Orders[status];"COMPLETED")
~~~

Kết quả **11**. Trong bộ dữ liệu này một dòng là một đơn, nên kết quả chính là **11 đơn COMPLETED**.

### 5.3. Ba điều kiện

~~~excel
=COUNTIFS(
    Orders[status];"COMPLETED";
    Orders[region];"Bắc";
    Orders[channel];"WEB"
)
~~~

Kết quả **3**, tương ứng O001, O009, O015.

### 5.4. Đối soát bằng cách đếm từng trạng thái

~~~excel
=COUNTIFS(Orders[status];"COMPLETED")
=COUNTIFS(Orders[status];"CANCELLED")
=COUNTIFS(Orders[status];"PENDING")
=COUNTIFS(Orders[status];"RETURNED")
~~~

Kết quả **11 + 2 + 2 + 1 = 16**.

Nếu xuất hiện trạng thái mới, ví dụ **PARTIALLY_REFUNDED**, tổng số dòng đã phân nhóm sẽ **không còn khớp** 16. Cần báo **chưa ánh xạ** và kiểm tra quy tắc, không tự đẩy trạng thái mới vào COMPLETED.

## 6. Lọc theo ngày: đầu kỳ bao gồm, đầu kỳ sau loại trừ

### 6.1. Vì sao cần hai tiêu chí thời gian?

Một ngày trong Excel thường được lưu như **số sê-ri**, không phải chuỗi có thể so khớp trực tiếp bằng **"05/2026"**. Ngoài ra, nguồn có thể chứa cả phần giờ của một ngày.

Đối với tháng **05/2026**, dùng khoảng:

~~~text
order_date >= DATE(2026;5;1)
order_date <  DATE(2026;6;1)
~~~

Điều kiện **nhỏ hơn ngày đầu tháng sau** sẽ bao gồm cả những thời điểm thuộc ngày cuối tháng, kể cả khi có giờ/phút/giây.

### 6.2. SUMIFS tính doanh thu tháng 5

~~~excel
=SUMIFS(
    Orders[amount_vnd];
    Orders[status];"COMPLETED";
    Orders[order_date];">="&DATE(2026;5;1);
    Orders[order_date];"<"&DATE(2026;6;1)
)
~~~

Kết quả **7.900.000 VND**.

### 6.3. COUNTIFS tính số đơn tháng 5

~~~excel
=COUNTIFS(
    Orders[status];"COMPLETED";
    Orders[order_date];">="&DATE(2026;5;1);
    Orders[order_date];"<"&DATE(2026;6;1)
)
~~~

Kết quả **6 đơn**.

Với tháng 4, dùng từ **01/04/2026** đến **trước 01/05/2026** để được **5.550.000 VND / 5 đơn**.

### 6.4. Toán tử so sánh phải nối với giá trị thực

Trong công thức:

~~~excel
">="&DATE(2026;5;1)
"<"&DATE(2026;6;1)
~~~

**Toán tử được viết trong dấu nháy kép**, sau đó nối với giá trị Date được tính từ hàm DATE bằng **&**.

Không nên viết:

~~~excel
">=DATE(2026;5;1)"
~~~

vì đó là **chuỗi nguyên văn**, không phải ngày được tính.

### 6.5. Ngày lưu dạng văn bản

Nếu B2 chứa chuỗi **"03/04/2026"** thay vì ngày Excel, một số phép lọc có thể cho sai hoặc bằng 0. Kiểm tra:

~~~excel
=ISNUMBER(B2)
~~~

Với ngày Excel được lưu đúng kiểu sê-ri, thường trả **TRUE**. Nếu FALSE, phải chuẩn hóa kiểu ngày theo **locale đã xác nhận** trước khi tổng hợp; đổi định dạng ô thành Date **không chắc đã chuyển chuỗi thành ngày thật**.

Chuỗi **05/06/2026** có thể là 5/6 hoặc 6/5 tùy quy ước nguồn. Không suy đoán theo thiết lập máy tính khi chưa biết hợp đồng dữ liệu.

### 6.6. Vai trò ngày khác nhau tạo KPI khác nhau

Một đơn có thể có ngày đặt, ngày thanh toán, ngày giao và ngày ghi nhận doanh thu. Bài này **cố định dùng order_date** trong bộ giả định.

Với doanh thu kế toán, ngày và điều kiện ghi nhận có thể khác. Excel không tự chọn đúng vai trò ngày; **người thiết kế phải định nghĩa trước**.

## 7. Kết hợp năm điều kiện trong một phép tính

Câu hỏi:

**“Tháng 05/2026, miền Bắc, kênh WEB: doanh thu và số đơn COMPLETED?”**

### 7.1. SUMIFS

~~~excel
=SUMIFS(
    Orders[amount_vnd];
    Orders[status];"COMPLETED";
    Orders[region];"Bắc";
    Orders[channel];"WEB";
    Orders[order_date];">="&DATE(2026;5;1);
    Orders[order_date];"<"&DATE(2026;6;1)
)
~~~

Chỉ có O009 và O015:

~~~text
1.400.000 + 1.600.000 = 3.000.000 VND
~~~

### 7.2. COUNTIFS

~~~excel
=COUNTIFS(
    Orders[status];"COMPLETED";
    Orders[region];"Bắc";
    Orders[channel];"WEB";
    Orders[order_date];">="&DATE(2026;5;1);
    Orders[order_date];"<"&DATE(2026;6;1)
)
~~~

Kết quả **2 đơn**.

### 7.3. Giá trị đơn bình quân cùng phạm vi

~~~text
AOV = Doanh thu báo cáo / Số đơn đủ điều kiện
    = 3.000.000 / 2
    = 1.500.000 VND/đơn
~~~

Không chia cho số đơn mọi trạng thái hoặc lấy trung bình cộng các giá trị bình quân của nhiều nhóm khác nhau nếu mẫu số không giống nhau.

## 8. Dùng ô tham số thay vì viết cứng điều kiện

Để một bảng báo cáo tự thay đổi khi chọn tháng, miền và kênh, có thể đặt vùng tham số trên sheet **Report_Controls**.

### 8.1. Bố trí tham số

| Ô | Tên | Giá trị ví dụ | Kiểu |
|---|---|---|---|
| K2 | Đầu tháng báo cáo | 01/05/2026 | Excel Date, ngày 1 |
| K3 | Miền | Bắc | Text |
| K4 | Kênh | WEB | Text |
| K5 | Ngưỡng tiền tối thiểu | 1.500.000 | Number |
| L2 | Doanh thu | Công thức | VND |
| L3 | Số đơn | Công thức | Đơn |
| L4 | AOV | Công thức | VND/đơn |

**K2 phải là ngày đầu tháng** nếu dùng EDATE(K2;1) làm mốc trên. Nếu K2 là 15/05, EDATE sẽ trả 15/06, tạo khoảng giữa hai tháng thay vì cả tháng 5.

### 8.2. Công thức động cho L2

~~~excel
=SUMIFS(
    Orders[amount_vnd];
    Orders[status];"COMPLETED";
    Orders[region];$K$3;
    Orders[channel];$K$4;
    Orders[order_date];">="&$K$2;
    Orders[order_date];"<"&EDATE($K$2;1)
)
~~~

### 8.3. Công thức động cho L3

~~~excel
=COUNTIFS(
    Orders[status];"COMPLETED";
    Orders[region];$K$3;
    Orders[channel];$K$4;
    Orders[order_date];">="&$K$2;
    Orders[order_date];"<"&EDATE($K$2;1)
)
~~~

Khi chọn tháng 5, Bắc, WEB:

- L2 = **3.000.000 VND**.
- L3 = **2 đơn**.

### 8.4. Công thức AOV an toàn cho L4

~~~excel
=IF(L3=0;"";L2/L3)
~~~

Trường hợp không có đơn được hiển thị trống theo quy tắc bài học, thay vì gán AOV = 0 khi mẫu số thực chất **không có**.

Có thể dùng IFERROR trong một số báo cáo, nhưng tránh dùng nó để **che mọi lỗi nguồn hoặc công thức**. Với KPI quan trọng, nên giám sát chất lượng dữ liệu riêng.

### 8.5. Tham chiếu tuyệt đối và tương đối

| Cách viết | Hành vi khi sao chép |
|---|---|
| K2 | Cột và dòng có thể đổi |
| $K$2 | Cố định cả cột và dòng |
| $K2 | Cố định cột, cho phép đổi dòng |
| K$2 | Cố định dòng, cho phép đổi cột |

Dùng **$K$2/$K$3/$K$4** để không đổi nhầm ô tham số khi sao chép công thức trong bảng dashboard.

### 8.6. Data Validation

Miền và kênh có thể được chọn từ **danh mục hợp lệ**, dùng Data Validation để hạn chế nhập sai “Bắc”, “Nam”, “WEB”, “STORE”, “MARKETPLACE”. Đây là hỗ trợ giao diện, **không thay thế việc chuẩn hóa mã trong dữ liệu nguồn**.

## 9. AND và OR: hai câu hỏi hoàn toàn khác nhau

### 9.1. SUMIFS/COUNTIFS mặc định kết hợp AND

~~~excel
=SUMIFS(
    Orders[amount_vnd];
    Orders[status];"COMPLETED";
    Orders[region];"Bắc";
    Orders[channel];"WEB"
)
~~~

Kết quả **4.200.000 VND**, từ ba đơn vừa thuộc Bắc vừa thuộc WEB và COMPLETED.

### 9.2. OR giữa hai giá trị của cùng một trường

Câu hỏi: “Doanh thu của kênh **WEB hoặc STORE** trong các đơn COMPLETED?”

Trong bộ mẫu, mỗi đơn có **đúng một channel**, nên hai nhóm này **không chồng nhau**. Có thể cộng:

~~~excel
=SUMIFS(Orders[amount_vnd];Orders[status];"COMPLETED";Orders[channel];"WEB")
+SUMIFS(Orders[amount_vnd];Orders[status];"COMPLETED";Orders[channel];"STORE")
~~~

Kết quả:

~~~text
WEB   = 7.700.000 VND, 5 đơn
STORE = 2.800.000 VND, 3 đơn

WEB OR STORE = 10.500.000 VND, 8 đơn
~~~

Tương ứng:

~~~excel
=COUNTIFS(Orders[status];"COMPLETED";Orders[channel];"WEB")
+COUNTIFS(Orders[status];"COMPLETED";Orders[channel];"STORE")
~~~

Kết quả **8 đơn**.

### 9.3. OR giữa hai trường có thể chồng lấn

Câu hỏi: “Đơn COMPLETED ở **miền Bắc hoặc kênh WEB**?”

Không thể cộng đơn giản tổng Bắc + tổng WEB, vì những đơn **vừa Bắc vừa WEB** sẽ bị tính hai lần.

Dùng nguyên lý:

~~~text
Tổng (A OR B) = Tổng A + Tổng B − Tổng (A AND B)

Bắc        = 6.600.000 VND, 6 đơn
WEB        = 7.700.000 VND, 5 đơn
Bắc và WEB = 4.200.000 VND, 3 đơn

Bắc OR WEB = 6.600.000 + 7.700.000 − 4.200.000
           = 10.100.000 VND

Số đơn = 6 + 5 − 3 = 8
~~~

Công thức minh họa:

~~~excel
=SUMIFS(Orders[amount_vnd];Orders[status];"COMPLETED";Orders[region];"Bắc")
+SUMIFS(Orders[amount_vnd];Orders[status];"COMPLETED";Orders[channel];"WEB")
-SUMIFS(Orders[amount_vnd];Orders[status];"COMPLETED";Orders[region];"Bắc";Orders[channel];"WEB")
~~~

Với COUNTIFS dùng cùng cấu trúc A + B − A AND B, kết quả **8 đơn**.

### 9.4. Cột phụ cho điều kiện OR phức tạp

Trong Excel Table có thể thêm cột **is_north_or_web**:

~~~excel
=OR([@region]="Bắc";[@channel]="WEB")
~~~

Sau đó:

~~~excel
=SUMIFS(
    Orders[amount_vnd];
    Orders[status];"COMPLETED";
    Orders[is_north_or_web];TRUE
)
~~~

Kết quả phải là **10.100.000 VND**. Một cột phụ đặt tên rõ giúp người khác kiểm thử **quy tắc theo từng dòng**, thay vì khó đọc hàng loạt phép cộng/trừ.

**Điều kiện để cộng hai SUMIFS mà không trừ giao:** Hai tập phải loại trừ nhau ở grain đang tính, hoặc cách tính đã chủ động tránh lặp. Nếu một đơn có nhiều kênh gán đồng thời, bạn phải xác định lại mô hình và quy tắc phân bổ.

## 10. Điều kiện số và ngưỡng giá trị

### 10.1. Lọc các đơn có giá trị từ 1.000.000 VND

Tính doanh thu các đơn COMPLETED trong tháng 5 có **amount_vnd >= 1.000.000**:

~~~excel
=SUMIFS(
    Orders[amount_vnd];
    Orders[status];"COMPLETED";
    Orders[order_date];">="&DATE(2026;5;1);
    Orders[order_date];"<"&DATE(2026;6;1);
    Orders[amount_vnd];">="&1000000
)
~~~

Kết quả **6.300.000 VND** từ O009, O010, O012, O015.

Đếm số đơn:

~~~excel
=COUNTIFS(
    Orders[status];"COMPLETED";
    Orders[order_date];">="&DATE(2026;5;1);
    Orders[order_date];"<"&DATE(2026;6;1);
    Orders[amount_vnd];">="&1000000
)
~~~

Kết quả **4 đơn**.

### 10.2. Lọc theo tham số ngưỡng K5

Giả sử **K2 = 01/05/2026**, **K5 = 1.500.000**. Công thức:

~~~excel
=COUNTIFS(
    Orders[status];"COMPLETED";
    Orders[order_date];">="&$K$2;
    Orders[order_date];"<"&EDATE($K$2;1);
    Orders[amount_vnd];">="&$K$5
)
~~~

Kết quả **2 đơn**, O012 và O015. Tổng giá trị tương ứng **3.600.000 VND**.

### 10.3. Khoảng số không chồng lấn

Ví dụ số đơn COMPLETED có tiền **từ 500.000 đến dưới 1.000.000 VND**:

~~~excel
=COUNTIFS(
    Orders[status];"COMPLETED";
    Orders[amount_vnd];">="&500000;
    Orders[amount_vnd];"<"&1000000
)
~~~

Kết quả **4 đơn**: O002, O004, O011, O013.

Dùng **>=** ở cận dưới và **<** ở cận trên để các nhóm ngưỡng liền kề không đếm trùng giá trị đúng ở ranh giới.

### 10.4. Phân biệt ngưỡng trên đơn với ngưỡng trên tổng nhóm

“Đơn có giá trị >= 1.000.000” là **lọc từng order_id**. “Cửa hàng đạt tổng doanh thu >= 3.000.000 trong tháng” là **tổng hợp theo cửa hàng trước rồi so ngưỡng**.

Không thay yêu cầu thứ hai bằng SUMIFS có điều kiện **Orders[amount_vnd] >= 3.000.000**: đó là câu hỏi khác và có thể cho kết quả bằng 0 dù tổng cửa hàng vượt ngưỡng.

## 11. Điều kiện phủ định, ô trống và ký tự đại diện

### 11.1. Không dùng “khác CANCELLED” thay “COMPLETED”

~~~excel
=SUMIFS(Orders[amount_vnd];Orders[status];"<>CANCELLED")
~~~

Điều kiện này cũng bao gồm **PENDING** và **RETURNED**. Kết quả không còn là KPI của bài.

Nếu định nghĩa chỉ bao gồm COMPLETED, hãy dùng điều kiện **dương**:

~~~excel
=SUMIFS(Orders[amount_vnd];Orders[status];"COMPLETED")
~~~

### 11.2. Ô trống khác mã UNKNOWN

~~~excel
=COUNTIFS(Orders[channel];"")
~~~

dùng để đếm những dòng mà Excel nhận diện có kênh trống. Còn:

~~~excel
=COUNTIFS(Orders[channel];"<>")
~~~

đếm dòng có giá trị không trống theo quy tắc của hàm.

**Blank**, chuỗi chứa khoảng trắng và nhãn **UNKNOWN** do hệ thống tạo ra không phải lúc nào cũng tương đương. Trước khi gộp chúng, cần quy định rõ cách chuẩn hóa.

### 11.3. Dấu sao và dấu hỏi là wildcard

Trong các tiêu chí văn bản:

- **Dấu sao (*)** khớp một chuỗi ký tự bất kỳ.
- **Dấu hỏi (?)** khớp một ký tự.
- **Dấu ngã trước sao hoặc hỏi (~* / ~?)** giúp tìm ký tự theo nghĩa đen.

Ví dụ:

~~~excel
=COUNTIFS(Orders[channel];"WEB*")
~~~

Với bảng mẫu, có **8 dòng channel WEB** tính **mọi trạng thái**: O001, O003, O005, O008, O009, O012, O015, O016. Vì vậy kết quả là **8**.

Nếu muốn chỉ đếm đơn COMPLETED kênh WEB:

~~~excel
=COUNTIFS(Orders[channel];"WEB";Orders[status];"COMPLETED")
~~~

Kết quả **5**.

**Cẩn trọng:** “WEB*” còn có thể khớp những mã mới như WEBSITE. Khi cột channel là mã danh mục, so khớp **chính xác** thường an toàn hơn dùng wildcard.

### 11.4. So khớp chữ hoa/thường

SUMIFS/COUNTIFS thường **không phân biệt chữ hoa/thường** trong điều kiện văn bản. Tuy vậy khoảng trắng thừa, ký tự Unicode vô hình hoặc các mã kênh khác nghĩa vẫn có thể gây sai lệch.

Để chuẩn hóa lâu dài, nên có **bảng mã** hoặc bước Power Query làm sạch được phê duyệt, thay vì dựa vào mọi biến thể chuỗi đều được Excel hiểu giống nhau.

## 12. Xây bảng báo cáo theo tháng, miền và kênh

### 12.1. Kết quả theo tháng × miền

| Tháng | Miền | Doanh thu COMPLETED (VND) | Số đơn COMPLETED |
|---|---|---:|---:|
| 04/2026 | Bắc | 2.000.000 | 2 |
| 04/2026 | Nam | 3.550.000 | 3 |
| 05/2026 | Bắc | 4.600.000 | 4 |
| 05/2026 | Nam | 3.300.000 | 2 |
| **Tổng** | | **13.450.000** | **11** |

Trên một sheet **Report_Summary** riêng (khác sheet chứa các ô tham số K2:K5), có thể đặt:

- Cột **H** là ngày đầu tháng thực (01/04/2026 hoặc 01/05/2026).
- Cột **I** là miền.
- Cột **J** là doanh thu.
- Cột **K** là số đơn.

Ở dòng 2:

~~~excel
=SUMIFS(
    Orders[amount_vnd];
    Orders[status];"COMPLETED";
    Orders[region];$I2;
    Orders[order_date];">="&$H2;
    Orders[order_date];"<"&EDATE($H2;1)
)
~~~

Số đơn cùng phạm vi:

~~~excel
=COUNTIFS(
    Orders[status];"COMPLETED";
    Orders[region];$I2;
    Orders[order_date];">="&$H2;
    Orders[order_date];"<"&EDATE($H2;1)
)
~~~

Sao chép xuống để có các tháng và miền khác. Lưu ý H2 phải là **đầu tháng**, không chỉ là ô text “04/2026”.

### 12.2. Bảng tháng × miền × kênh

Khi thêm điều kiện channel, ta có:

| Tháng | Miền | WEB (VND) | STORE (VND) | MARKETPLACE (VND) | Tổng |
|---|---|---:|---:|---:|---:|
| 04/2026 | Bắc | 1.200.000 | 800.000 | 0 | 2.000.000 |
| 04/2026 | Nam | 1.500.000 | 1.100.000 | 950.000 | 3.550.000 |
| 05/2026 | Bắc | 3.000.000 | 900.000 | 700.000 | 4.600.000 |
| 05/2026 | Nam | 2.000.000 | 0 | 1.300.000 | 3.300.000 |
| **Tổng** | | **7.700.000** | **2.800.000** | **2.950.000** | **13.450.000** |

Một nhóm có kết quả 0 từ SUMIFS có thể nghĩa là **không có dòng phù hợp**, nhưng trong dự án thật cũng cần phân biệt tình trạng **dữ liệu chưa cập nhật** hoặc thiếu quyền truy cập.

### 12.3. Không cộng các hàng tổng với chi tiết

Nếu báo cáo có cả dòng “Bắc tổng” và chi tiết Bắc–WEB/Bắc–STORE/Bắc–MARKETPLACE, **không SUM toàn bộ những dòng trình bày đó**. Chỉ tổng hợp trên fact theo đúng grain hoặc tính tổng từ các nhóm không chồng lấn.

## 13. COUNTIFS đếm dòng, không tự đếm order_id duy nhất

### 13.1. Bộ ví dụ: một dòng trên một đơn

Vì **16 order_id đều khác nhau**, COUNTIFS(COMPLETED) = **11 đơn** là đúng.

### 13.2. Nguồn dòng hàng: một đơn có nhiều dòng

Giả sử bảng **LineItems** có:

| order_id | item_code | status | line_amount_vnd |
|---|---|---|---:|
| A001 | SKU-A | COMPLETED | 200.000 |
| A001 | SKU-B | COMPLETED | 300.000 |
| A002 | SKU-C | COMPLETED | 400.000 |

Khi đó:

~~~excel
=COUNTIFS(LineItems[status];"COMPLETED")
~~~

trả **3 dòng mặt hàng**, không phải **2 đơn**.

Trong khi:

~~~excel
=SUMIFS(LineItems[line_amount_vnd];LineItems[status];"COMPLETED")
~~~

trả **900.000 VND** nếu các dòng hàng đã được xác nhận đúng giá trị và không trùng.

### 13.3. Cách tính số đơn duy nhất

Tùy phiên bản Excel và mô hình dữ liệu:

1. Dùng **Power Query** chuẩn hóa về một dòng/order_id rồi kiểm tra tính duy nhất.
2. Dùng **Data Model/PivotTable** với Distinct Count nếu có hỗ trợ.
3. Với Excel có **FILTER** và **UNIQUE**, lọc danh sách order_id rồi đếm số phần tử duy nhất.
4. Trong mô hình SQL/BI, dùng **COUNT DISTINCT order_id** theo đúng điều kiện KPI.

Ví dụ cho Excel có mảng động:

~~~excel
=IFERROR(
    ROWS(
        UNIQUE(
            FILTER(
                LineItems[order_id];
                (LineItems[status]="COMPLETED")*
                (LineItems[order_id]<>"")
            )
        )
    );
    0
)
~~~

Với bảng ba dòng trên, kết quả là **2**.

**Giới hạn:** FILTER/UNIQUE không có ở mọi phiên bản Excel cũ; IFERROR có thể che lỗi khác ngoài trường hợp không có dòng phù hợp. Trước khi dùng cho báo cáo chính thức, cần kiểm tra dữ liệu nguồn và cảnh báo lỗi riêng.

Nếu một order_id có **nhiều sự kiện trạng thái**, phải xác định bản ghi đại diện cho trạng thái hiện tại hoặc trạng thái tại mốc báo cáo. Đếm distinct order_id **không tự giải quyết** mâu thuẫn trạng thái.

## 14. Kiểm tra chất lượng dữ liệu trước khi chốt KPI

### 14.1. Kiểm tra order_id trùng

Với bảng cam kết một dòng/đơn:

~~~excel
=COUNTIF(Orders[order_id];[@order_id])
~~~

Kỳ vọng **1** cho mọi dòng. Có thể dùng cột cảnh báo:

~~~excel
=IF(COUNTIF(Orders[order_id];[@order_id])=1;"OK";"DUPLICATE")
~~~

Nếu trùng, không xóa một dòng tùy tiện: đó có thể là bản ghi lặp, lịch sử trạng thái hoặc điều chỉnh nghiệp vụ.

### 14.2. Kiểm tra amount_vnd và ngày có đúng kiểu

~~~excel
=ISNUMBER(F2)
=ISNUMBER(B2)
~~~

Trong tập nguồn chuẩn của bài, cả hai phải trả TRUE tại hàng dữ liệu mẫu. Một ngày Excel thường là giá trị số sê-ri. Một số tiền trông giống **1.200.000** nhưng là chuỗi có thể không được SUMIFS cộng đúng.

Khi nhập CSV từ nhiều locale, có thể cần **Power Query với tùy chọn đổi kiểu theo locale**, hoặc NUMBERVALUE khi nguồn số được xác định rõ dấu thập phân và phân nhóm. Không tự xóa toàn bộ dấu chấm/phẩy nếu chưa biết định dạng nguồn.

### 14.3. Cột trạng thái chưa ánh xạ

Có thể dùng:

~~~excel
=IF(
    OR(
        [@status]="COMPLETED";
        [@status]="CANCELLED";
        [@status]="PENDING";
        [@status]="RETURNED"
    );
    "OK";
    "UNMAPPED"
)
~~~

Nếu có trạng thái mới, yêu cầu nghiệp vụ xác nhận trước khi thay đổi công thức báo cáo.

### 14.4. Tiền bị thiếu trên đơn COMPLETED

Một dòng có status COMPLETED nhưng **amount_vnd trống hoặc không phải số** có thể khiến:

- COUNTIFS vẫn đếm một đơn.
- SUMIFS không cộng được tiền hợp lệ từ dòng đó.
- AOV bị tính trên tử số thiếu nhưng mẫu số vẫn đủ.

Không tự thay toàn bộ tiền thiếu thành 0. Hãy thống kê số dòng thiếu, giữ dữ liệu gốc và xử lý theo quy tắc chất lượng.

### 14.5. Dữ liệu còn ở dạng chuỗi không chuẩn

Mã như **"WEB"**, **" web "**, **"Website"** hoặc miền **"Bắc "** có thể gây phân nhóm khác nhau. Nếu nghiệp vụ xác định chúng tương đương, cần **ánh xạ nguồn sang mã chuẩn** và lưu quy tắc. Không chỉ dựa vào việc COUNTIFS không phân biệt hoa/thường để bỏ qua toàn bộ làm sạch dữ liệu.

### 14.6. Kiểm tra khi refresh

Sau cập nhật, hãy đối chiếu:

- Số dòng và số order_id duy nhất.
- Số dòng theo status.
- Tổng tiền nguồn theo từng loại tiền và trạng thái.
- Ngày min/max, số dòng sai ngày.
- Tỷ lệ thiếu amount_vnd hoặc region/channel.
- Tổng báo cáo theo tháng, miền, kênh.
- Thời điểm dữ liệu đã cập nhật và những kỳ đã chốt.

**Excel Table tự mở rộng vùng công thức khi có dòng mới trong Table**, nhưng không tự làm cho dữ liệu nguồn đã tải đầy đủ. Cần kiểm tra đường nạp/refresh.

## 15. Các lỗi công thức thường gặp

### 15.1. Đảo đối số của SUMIFS

SUMIFS bắt đầu bằng **sum_range**, sau đó mới là các cặp vùng–điều kiện. Không dùng nhầm cú pháp SUMIF một điều kiện.

### 15.2. Các vùng khác kích thước

Với vùng thường, **F2:F17** và **E2:E500** không có cùng chiều dài. Dùng cùng tập hàng hoặc cấu trúc Table Orders để giảm lỗi.

### 15.3. Quên trạng thái COMPLETED

Nếu chỉ lọc tháng và miền, kết quả có thể cộng cả CANCELLED/PENDING/RETURNED, gây tăng giả cho KPI doanh thu minh họa.

### 15.4. Viết điều kiện ngày thành chuỗi

Điều kiện **">=DATE(2026;5;1)"** không giống **">="&DATE(2026;5;1)**. Hãy kiểm tra toán tử, dấu nối & và kiểu của ngày trong nguồn.

### 15.5. Lọc ngày cuối với <=

Với timestamp có giờ, **"<="&DATE(2026;5;31)** không bao gồm phần lớn ngày 31/05. Dùng **"<"&DATE(2026;6;1)**.

### 15.6. Cộng OR mà không trừ giao

Bắc OR WEB không bằng 6.600.000 + 7.700.000; phải trừ 4.200.000 của nhóm giao để được **10.100.000**.

### 15.7. Nhầm COUNTIFS với distinct count

COUNTIFS đếm **số dòng**. Một đơn có nhiều dòng hàng hoặc sự kiện có thể được đếm nhiều lần.

### 15.8. AVG các trung bình nhóm

Không lấy trung bình các AOV tháng/cửa hàng để làm AOV toàn công ty nếu số đơn mỗi nhóm khác nhau. Dùng **tổng tiền / tổng số đơn**, cùng phạm vi.

### 15.9. Dùng số tiền dưới dạng chuỗi hiển thị

Nếu nối thêm chữ **" VND"** vào giá trị bằng công thức, có thể làm kết quả thành Text và gây lỗi khi tính tiếp. Giữ giá trị dạng Number, đặt **Number Format** hoặc nhãn đơn vị ở ô cạnh.

### 15.10. AutoFilter trong Table không tự giới hạn SUMIFS

Khi người dùng dùng menu lọc để ẩn vài dòng trên Table nguồn, SUMIFS/COUNTIFS vẫn thường tính trên **toàn vùng được tham chiếu** theo các tiêu chí trong công thức, không tự động chỉ tính các dòng còn nhìn thấy.

Nếu muốn chỉ tính các dòng **đang hiển thị**, cần thiết kế khác như PivotTable, SUBTOTAL/AGGREGATE phù hợp hoặc measure chịu đúng ngữ cảnh lọc. Không coi AutoFilter giao diện là một tiêu chí ngầm trong SUMIFS.

### 15.11. 0 không luôn có nghĩa doanh thu thật bằng 0

SUMIFS trả 0 khi không có dòng phù hợp, nhưng cũng có thể là nguồn chưa nạp hoặc lỗi kiểu dữ liệu. Báo cáo chính thức nên có **trạng thái dữ liệu**, phạm vi đã chốt và chỉ số chất lượng để phân biệt các trường hợp đó.

## 16. Chuẩn bị các ô KPI cho bảng điều khiển

Một workbook nhỏ có thể tách:

~~~text
Raw_Orders       Bản nguồn để truy vết
Clean_Orders     Excel Table Orders
Report_Controls  Tháng, miền, kênh, ngưỡng
Report_Summary   SUMIFS, COUNTIFS, AOV
Quality_Checks   Trùng mã, sai ngày, sai tiền, trạng thái lạ
Dashboard        Thẻ KPI, xu hướng, so sánh
~~~

Đây là kiến trúc tham khảo, không bắt buộc tạo đủ sheet trong bài thực hành. Điều quan trọng là **không sửa trực tiếp một bản nguồn duy nhất rồi mất khả năng đối soát**.

### 16.1. KPI mặc định cho tháng 5, Bắc, WEB

| Thành phần | Giá trị |
|---|---|
| Phạm vi | 05/2026, Bắc, WEB |
| Điều kiện trạng thái | COMPLETED |
| Doanh thu báo cáo | **3.000.000 VND** |
| Số đơn đủ điều kiện | **2** |
| Giá trị đơn bình quân | **1.500.000 VND/đơn** |

Nếu đổi miền thành Nam, giữ WEB/tháng 5:

~~~text
O012 = 2.000.000 VND
Số đơn = 1
AOV = 2.000.000 VND/đơn
~~~

Nếu đổi kênh thành MARKETPLACE, giữ Bắc/tháng 5:

~~~text
O013 = 700.000 VND
Số đơn = 1
~~~

Các ô KPI phải **thay đổi theo tham số**, không phải giá trị được nhập cứng để minh họa.

### 16.2. Giữ cùng ngữ nghĩa khi chuyển công cụ BI

Trong Power BI, Tableau hoặc Looker, tên hàm và cách tính có thể khác Excel, nhưng phải giữ:

- **Grain:** Một đơn hoặc distinct order_id theo đúng mô hình.
- **Điều kiện:** Chỉ COMPLETED theo ví dụ.
- **Vai trò ngày:** order_date đã quy định.
- **Tiền tệ:** VND, không cộng lẫn USD.
- **Tỷ lệ:** Tổng tiền chia tổng số đơn trong cùng bộ lọc.
- **Truy vết:** Có thể giải thích từng tổng và chênh lệch.

Đối soát ít nhất các trạng thái mặc định, tháng, miền, kênh, và tổ hợp nhiều điều kiện.

## 17. Bộ số chuẩn để nghiệm thu bài thực hành

### 17.1. Các trường hợp kiểm thử

| Phạm vi | Doanh thu COMPLETED (VND) | Số đơn COMPLETED |
|---|---:|---:|
| Toàn bộ 04–05/2026 | 13.450.000 | 11 |
| Chỉ tháng 04/2026 | 5.550.000 | 5 |
| Chỉ tháng 05/2026 | 7.900.000 | 6 |
| Bắc, toàn kỳ | 6.600.000 | 6 |
| Nam, toàn kỳ | 6.850.000 | 5 |
| WEB, toàn kỳ | 7.700.000 | 5 |
| STORE, toàn kỳ | 2.800.000 | 3 |
| MARKETPLACE, toàn kỳ | 2.950.000 | 3 |
| Bắc AND WEB, toàn kỳ | 4.200.000 | 3 |
| Bắc AND WEB, tháng 05 | 3.000.000 | 2 |
| Nam AND WEB, tháng 05 | 2.000.000 | 1 |
| Bắc AND MARKETPLACE, tháng 05 | 700.000 | 1 |
| Tháng 05, amount_vnd >= 1.000.000 | 6.300.000 | 4 |
| Tháng 05, amount_vnd >= 1.500.000 | 3.600.000 | 2 |
| Bắc OR WEB, toàn kỳ | 10.100.000 | 8 |

### 17.2. Đối soát theo ba chiều

~~~text
Theo tháng: 5.550.000 + 7.900.000 = 13.450.000
Theo miền:  6.600.000 + 6.850.000 = 13.450.000
Theo kênh: 7.700.000 + 2.800.000 + 2.950.000
         = 13.450.000

Số đơn theo tháng: 5 + 6 = 11
Số đơn theo miền: 6 + 5 = 11
Số đơn theo kênh: 5 + 3 + 3 = 11
~~~

### 17.3. Đối soát trạng thái và giá trị nguồn

~~~text
COMPLETED + CANCELLED + PENDING + RETURNED
= 11 + 2 + 2 + 1
= 16 đơn

Tiền COMPLETED + tiền trạng thái bị loại
= 13.450.000 + 2.670.000
= 16.120.000 VND
~~~

Nếu một tổng không khớp, **đừng sửa bằng cách cộng bù thủ công vào thẻ KPI**. Hãy quay lại điều kiện công thức, kiểu dữ liệu, dòng nguồn và định nghĩa nghiệp vụ.

## 18. Bài tập thực hành

Dùng đúng **bảng 16 đơn ở mục 2**, không tự thêm hoặc xóa đơn. Tách phần câu hỏi và phần gợi ý đáp án để tự kiểm tra.

### Bài 1 — Cộng và đếm một điều kiện

1. Viết SUMIFS tính tiền của toàn bộ đơn COMPLETED.
2. Viết COUNTIFS tính số đơn COMPLETED.
3. Viết hai công thức cho các đơn COMPLETED miền Nam.
4. Vì sao SUM mọi amount_vnd khác chỉ số doanh thu đủ điều kiện?

### Bài 2 — Lọc khoảng ngày

1. Tính doanh thu COMPLETED tháng 04/2026.
2. Tính số đơn COMPLETED tháng 05/2026.
3. Giải thích vì sao nên dùng dấu **<** với ngày đầu tháng sau.
4. Nếu ngày trong cột B là Text thay vì Excel Date, cần làm gì?

### Bài 3 — Nhiều điều kiện

1. Tính tiền và số đơn COMPLETED **Bắc AND WEB AND tháng 05**.
2. Tính AOV trong cùng phạm vi.
3. Giữ tháng 05 và WEB, đổi miền Bắc thành Nam: kết quả nào phải xuất hiện?
4. Viết công thức với K2/K3/K4 thay vì ghi cứng ngày/miền/kênh.

### Bài 4 — OR và chồng lấn

1. Tính doanh thu và số đơn COMPLETED thuộc **WEB hoặc STORE**.
2. Tính doanh thu và số đơn COMPLETED thuộc **Bắc hoặc WEB**.
3. Vì sao không được cộng thẳng tổng Bắc với tổng WEB?
4. Nêu một cách dùng cột phụ để biểu diễn điều kiện OR theo từng dòng.

### Bài 5 — Ngưỡng tiền

1. Trong tháng 05, tổng giá trị và số đơn COMPLETED có amount_vnd >= 1.000.000 là bao nhiêu?
2. Nếu ngưỡng thay thành 1.500.000 thì kết quả đổi thế nào?
3. Các đơn COMPLETED toàn kỳ từ 500.000 đến dưới 1.000.000 có bao nhiêu?
4. Vì sao “đơn đạt ngưỡng” khác “cửa hàng có tổng đạt ngưỡng”?

### Bài 6 — Sai grain

Một bảng có:

~~~text
A001, SKU-A, COMPLETED, 200.000
A001, SKU-B, COMPLETED, 300.000
A002, SKU-C, COMPLETED, 400.000
~~~

1. COUNTIFS theo status COMPLETED đếm bao nhiêu dòng?
2. Có bao nhiêu đơn duy nhất?
3. SUMIFS tiền dòng hàng bằng bao nhiêu?
4. Nêu hai cách tính số order_id duy nhất trong Excel/Power Query.

### Bài 7 — Tìm sai lệch đối soát

Một báo cáo ghi doanh thu COMPLETED theo kênh:

~~~text
WEB         7.700.000
STORE       2.800.000
MARKETPLACE 2.250.000
~~~

1. Tổng hiện tại là bao nhiêu?
2. Thiếu bao nhiêu so với tổng được duyệt?
3. Dòng nào của bộ mẫu cần được kiểm tra đầu tiên?
4. Có nên chỉnh trực tiếp thẻ KPI để số khớp không?

### Bài 8 — Thiết kế bảng báo cáo có tham số

Hãy dựng một khối có ô **tháng, miền, kênh, ngưỡng giá trị** và các kết quả **doanh thu, số đơn, AOV**:

1. Dùng Excel Table để tự mở rộng khi có đơn mới.
2. Dùng Data Validation hạn chế nhập mã miền/kênh sai.
3. Dùng ngày đầu tháng thực và EDATE để tạo khoảng lọc.
4. Kiểm tra số tiền có đúng kiểu Number.
5. Phân biệt AutoFilter trên bảng gốc với điều kiện SUMIFS/COUNTIFS.

### Gợi ý tự đối chiếu

**Bài 1:**

~~~excel
=SUMIFS(Orders[amount_vnd];Orders[status];"COMPLETED")
=COUNTIFS(Orders[status];"COMPLETED")
=SUMIFS(Orders[amount_vnd];Orders[status];"COMPLETED";Orders[region];"Nam")
=COUNTIFS(Orders[status];"COMPLETED";Orders[region];"Nam")
~~~

Kết quả tổng **13.450.000 VND / 11 đơn**, miền Nam **6.850.000 VND / 5 đơn**. SUM toàn cột = **16.120.000 VND** vì có các trạng thái không đủ điều kiện.

**Bài 2:** Tháng 04 **5.550.000 VND**, tháng 05 **6 đơn**. Công thức tháng 04:

~~~excel
=SUMIFS(
    Orders[amount_vnd];
    Orders[status];"COMPLETED";
    Orders[order_date];">="&DATE(2026;4;1);
    Orders[order_date];"<"&DATE(2026;5;1)
)
~~~

Ngày đầu tháng sau loại trừ mốc tháng 5 và bao gồm mọi thời điểm tháng 4. Ngày dạng Text cần được chuyển kiểu theo locale đúng trước khi lọc.

**Bài 3:** Bắc–WEB–tháng 05 có **3.000.000 VND / 2 đơn**, AOV **1.500.000 VND/đơn**. Nam–WEB–tháng 05 có **2.000.000 VND / 1 đơn**. Tham chiếu ô **$K$2, $K$3, $K$4** và EDATE giúp đổi tham số mà không sửa công thức.

**Bài 4:** WEB OR STORE **10.500.000 VND / 8 đơn**; Bắc OR WEB **10.100.000 VND / 8 đơn**. Phải trừ giao **Bắc AND WEB 4.200.000 VND / 3 đơn**. Cột phụ gợi ý **is_north_or_web = OR([@region]="Bắc";[@channel]="WEB")**.

**Bài 5:** Tháng 05 >= 1.000.000 có **6.300.000 VND / 4 đơn**; >= 1.500.000 có **3.600.000 VND / 2 đơn**. Khoảng [500.000; 1.000.000) có **4 đơn**. Ngưỡng ở grain đơn không thể thay thế kiểm tra tổng theo cửa hàng.

**Bài 6:** Có **3 dòng mặt hàng, 2 order_id duy nhất, 900.000 VND** tổng tiền. Có thể dùng Power Query nhóm theo đơn, Distinct Count trong Data Model hoặc FILTER/UNIQUE/ROWS trên Excel hỗ trợ mảng động.

**Bài 7:** Tổng báo cáo sai là **12.750.000 VND**, thiếu **700.000 VND**. Kiểm tra O013 **Bắc, MARKETPLACE, COMPLETED, 700.000 VND**; đúng kênh MARKETPLACE phải là **2.950.000 VND**. Không sửa bù tay KPI, cần sửa điều kiện hoặc nguồn.

**Bài 8:** Dùng Table Orders, ô K2 là ngày đầu tháng, K3/K4 là danh mục hợp lệ và K5 là Number. Kết quả SUMIFS/COUNTIFS dùng các tham số có tham chiếu phù hợp, AOV chia an toàn khi số đơn bằng 0. Kiểm tra kiểu và trùng khóa, đối soát số gốc, không nhầm AutoFilter chỉ ẩn hàng với SUMIFS tự giới hạn dữ liệu.

## Ghi nhớ để áp dụng

**SUMIFS** cộng tiền của các dòng thỏa **đồng thời tất cả điều kiện**; **COUNTIFS** đếm những dòng đó. Để chuyển hai hàm thành KPI BI đúng, phải xác định **grain, trạng thái hợp lệ, vai trò ngày, đơn vị tiền và phạm vi lọc** trước khi viết công thức.

Ưu tiên Excel Table, dùng khoảng ngày **đầu kỳ bao gồm – đầu kỳ sau loại trừ**, triển khai OR có kiểm soát, tính AOV từ **tổng tiền / tổng số đơn cùng phạm vi**, và luôn đối soát tổng theo tháng, miền, kênh và trạng thái. Một công thức không báo lỗi Excel vẫn có thể là một chỉ số kinh doanh sai nếu dữ liệu hoặc định nghĩa của nó không đúng.
