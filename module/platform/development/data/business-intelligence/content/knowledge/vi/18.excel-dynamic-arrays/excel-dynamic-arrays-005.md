# Dùng SEQUENCE để tạo lịch báo cáo liên tục theo tháng

## Mục tiêu bài học

Báo cáo **Business Intelligence (BI)** thường cần một trục tháng liên tục để phân tích doanh thu, số đơn, tỷ lệ tăng trưởng hoặc mức hoàn thành kế hoạch. Nếu chỉ lấy danh sách tháng có giao dịch trong dữ liệu nguồn, những tháng không có đơn hàng có thể biến mất khỏi biểu đồ. Nếu nhập tháng thủ công, người tạo báo cáo dễ quên thêm kỳ mới hoặc mắc lỗi khi chuyển từ tháng 12 sang tháng 1 của năm sau.

Trong **Excel có hỗ trợ mảng động**, hàm **SEQUENCE** có thể sinh ra một dãy chỉ số liên tiếp. Kết hợp SEQUENCE với **DATE**, **YEAR**, **MONTH** và, khi cần, **EDATE/EOMONTH**, bạn có thể tạo một **lịch báo cáo theo tháng** từ một ngày bắt đầu và số kỳ mong muốn, không phải điền từng tháng bằng tay.

Sau bài học, bạn có thể:

- Viết và giải thích công thức **SEQUENCE(rows; [columns]; [start]; [step])**.
- Tạo chuỗi **ngày đầu tháng** bằng DATE và SEQUENCE, kể cả khi vượt qua ranh giới năm.
- Phân biệt **ngày Excel thật** với nhãn tháng dạng Text như “10/2025”.
- Tạo ngày đầu kỳ, ngày đầu kỳ tiếp theo, nhãn tháng và số thứ tự tháng từ cùng một mảng.
- Gắn lịch tháng vào **SUMIFS/COUNTIFS**, dùng **MAP/LAMBDA** khi phiên bản Excel hỗ trợ hoặc công thức sao chép khi không có.
- Phân biệt **tháng đã chốt không có đơn** với **tháng chưa quan sát đủ dữ liệu**.
- Nhận diện lỗi **#SPILL!**, kích thước mảng, kiểu dữ liệu, mốc ngày và công thức không tương thích.
- Dựng bảng nguồn đáng tin cậy cho biểu đồ tháng trong Excel hoặc để đối soát dashboard Power BI, Tableau, Looker.

Bài thuộc chương **Mảng động trong Excel** của module **BUSINESS_INTELLIGENCE**. Mục tiêu không chỉ là biết cú pháp hàm mà còn là thiết kế một trục thời gian có thể kiểm soát, cập nhật và đối soát.

> **Phạm vi minh họa:** Toàn bộ đơn hàng và số tiền dưới đây là dữ liệu giả định. Chỉ số “Giá trị đơn đủ điều kiện” được định nghĩa là tổng giá trị các đơn có trạng thái COMPLETED trong mô hình học tập; nó không tự mặc định là doanh thu được ghi nhận theo chuẩn kế toán.

## 1. Vì sao lịch tháng liên tục lại quan trọng?

Giả sử dữ liệu chỉ có đơn vào tháng 01, 03 và 04. Nếu tạo danh sách tháng từ cột ngày giao dịch bằng **UNIQUE**, bảng kết quả có thể là:

~~~text
01/2026
03/2026
04/2026
~~~

Tháng 02 biến mất. Người xem biểu đồ có thể tưởng đây là chuỗi ba kỳ liền nhau hoặc không nhận ra tháng 02 không có dữ liệu.

Một **lịch báo cáo đầy đủ** sẽ hiển thị:

~~~text
01/2026
02/2026
03/2026
04/2026
~~~

Nhưng tháng 02 cần được phân loại đúng:

- Nếu **dữ liệu tháng 02 đã được xác minh đầy đủ** và không có giao dịch hợp lệ, **0 đơn** có thể là kết quả đúng.
- Nếu **chưa nạp đủ dữ liệu tháng 02**, kết quả **0** có thể gây hiểu sai; nên hiển thị **Chưa đủ dữ liệu** hoặc để trống.
- Nếu tháng 02 không thuộc phạm vi phân tích, không được tự thêm như một kỳ có số thực tế.

**Lịch tháng giải quyết việc biểu diễn các kỳ liên tục; nó không tự kiểm chứng dữ liệu của từng kỳ.** Cần kết hợp lịch, điều kiện nghiệp vụ và trạng thái hoàn tất dữ liệu.

### 1.1. Trục tháng là chiều dữ liệu, không phải số tiền

Một hàng lịch tháng có thể dùng để:

- Làm khóa nhóm **năm–tháng**.
- Tạo nhãn biểu đồ.
- Xác định khoảng lọc giao dịch.
- Nối kế hoạch, thực tế và dự báo vào cùng kỳ.
- So sánh kỳ trước và cùng kỳ năm trước.
- Kiểm tra tháng thiếu hoặc tháng chưa chốt.

Không nên để một biểu đồ lấy trục x trực tiếp từ danh sách giao dịch rồi tự kết luận rằng các tháng xuất hiện là đầy đủ.

## 2. Hàm SEQUENCE tạo ra gì?

### 2.1. Cú pháp

~~~excel
=SEQUENCE(rows;[columns];[start];[step])
~~~

| Đối số | Ý nghĩa | Ví dụ |
|---|---|---|
| rows | Số hàng cần sinh | 12 |
| columns | Số cột cần sinh, mặc định 1 | 1 |
| start | Giá trị bắt đầu, mặc định 1 | 0 |
| step | Bước tăng, mặc định 1 | 1 |

Công thức:

~~~excel
=SEQUENCE(5)
~~~

trả về một mảng dọc gồm **1, 2, 3, 4, 5**.

Công thức:

~~~excel
=SEQUENCE(5;1;0;1)
~~~

trả về **0, 1, 2, 3, 4**. Đây là dãy **độ lệch tháng** rất tiện khi muốn kỳ đầu tiên chính là tháng bắt đầu.

Công thức:

~~~excel
=SEQUENCE(1;4;1;1)
~~~

tạo một mảng nằm ngang **1, 2, 3, 4**.

### 2.2. SEQUENCE tự nó chưa sinh “tháng”

SEQUENCE tạo **số**, không biết 1 nghĩa là tháng 1 hay là kỳ số 1.

**Sai về mặt ý nghĩa nghiệp vụ:** Coi các giá trị 1 đến 12 của SEQUENCE là 12 tháng báo cáo bất kể năm bắt đầu. Nếu bắt đầu từ 10/2025, một dãy tháng đơn thuần “10, 11, 12, 13...” không phải nhãn tháng hợp lệ.

Cần dùng **DATE** để chuyển độ lệch thành **ngày đầu mỗi tháng**, cho phép Excel tự xử lý việc tháng vượt qua 12.

### 2.3. Quy ước ký hiệu công thức

Các ví dụ trong bài dùng **dấu chấm phẩy** để phân tách đối số theo một số cấu hình Excel tiếng Việt. Nếu máy bạn dùng **dấu phẩy**, hãy thay dấu phân cách đối số theo cài đặt của Excel. Đừng nhầm việc đổi dấu phân cách công thức với việc chuyển kiểu văn bản/ngày/tiền trong nguồn.

Công thức mảng động cần môi trường Excel có hỗ trợ **SEQUENCE và spill** (ví dụ các phiên bản Microsoft 365 hoặc phiên bản Excel mới có tính năng phù hợp). **MAP/LAMBDA** còn yêu cầu khả năng mới hơn; bài có giải pháp không dùng MAP tại mục 9.

## 3. Nguyên tắc quan trọng: sinh ngày đầu tháng thật

Giả sử cần **12 tháng liên tục** từ tháng **10/2025**.

Thay vì ghép chuỗi “10/2025”, “11/2025”..., dùng:

~~~excel
=DATE(2025;10+SEQUENCE(12;1;0;1);1)
~~~

Trong môi trường mảng động tương thích, kết quả là **12 giá trị DATE**:

| Chỉ số 0-based | Ngày đầu tháng |
|---:|---|
| 0 | 01/10/2025 |
| 1 | 01/11/2025 |
| 2 | 01/12/2025 |
| 3 | 01/01/2026 |
| 4 | 01/02/2026 |
| 5 | 01/03/2026 |
| 6 | 01/04/2026 |
| 7 | 01/05/2026 |
| 8 | 01/06/2026 |
| 9 | 01/07/2026 |
| 10 | 01/08/2026 |
| 11 | 01/09/2026 |

**Vì sao chuyển năm được?** Hàm DATE chuẩn hóa đối số tháng vượt phạm vi 1–12. Ví dụ **DATE(2025;13;1)** tương ứng **01/01/2026**. Nhờ đó không cần viết IF riêng cho tháng 12.

Một biểu đồ theo tháng cần cột ngày này là **Date thật**; cột nhãn được định dạng riêng. Nếu ngày đầu tháng hiển thị thành số sê-ri như 45931, đó là vấn đề **định dạng ô**, không nhất thiết là lỗi công thức.

### 3.1. Vì sao nên dùng ngày đầu tháng?

- Mỗi kỳ có một khóa thời gian xác định và dễ sắp xếp.
- Có thể tính ngày đầu tháng kế tiếp để lọc theo **khoảng nửa mở**.
- Không phụ thuộc số ngày 28, 29, 30 hoặc 31 của từng tháng.
- Có thể so tháng trước, tháng sau và cùng kỳ năm trước bằng phép tính ngày.

Đừng đặt khóa tháng bằng **TEXT(date;"mm/yyyy")** rồi dùng chuỗi đó làm nền tảng cho mọi phép tính. Text thích hợp để **hiển thị**, còn Date thích hợp cho **sắp xếp, lọc và tính toán**.

### 3.2. Không sinh tháng bằng cộng 30 ngày

Ví dụ:

~~~excel
=DATE(2025;10;1)+30*SEQUENCE(12;1;0;1)
~~~

không tạo được lịch tháng đúng, vì độ dài tháng thay đổi. Kết quả có thể rơi vào cuối tháng hoặc nhảy lệch mốc, gây sai khi tổng hợp theo ngày.

Đúng hơn:

~~~excel
=DATE(2025;10+SEQUENCE(12;1;0;1);1)
~~~

Mỗi phần tử tương ứng **đầu một tháng lịch**, không phải mỗi 30 ngày.

## 4. Thiết kế bảng điều khiển đầu vào

Tại sheet **Calendar**, tạo hai ô tham số:

| Ô | Tên | Giá trị ví dụ | Yêu cầu |
|---|---|---|---|
| B2 | Tháng đầu của lịch | 01/10/2025 | Excel Date thật, ngày đầu tháng |
| B3 | Số tháng | 12 | Số nguyên dương |
| A6 | month_start | Tiêu đề cột kết quả | Không phải ô chứa công thức |
| B6 | next_month_start | Tiêu đề cột ranh giới | Không trùng vùng spill |
| C6 | month_label | Nhãn hiển thị | Không dùng làm khóa dữ liệu |
| D6 | value_vnd | Giá trị đơn hợp lệ | Tính từ giao dịch |
| E6 | completed_orders | Số đơn hợp lệ | Tính từ giao dịch |
| F6 | aov_vnd | Giá trị đơn bình quân | Số tiền / số đơn |

### 4.1. Chuẩn hóa tháng bắt đầu

Nếu người dùng chọn ngày **17/10/2025** ở B2 mà muốn lịch bắt đầu từ tháng 10, có thể chuẩn hóa về ngày đầu tháng trong công thức:

~~~excel
=DATE(YEAR($B$2);MONTH($B$2);1)
~~~

Tốt nhất là **quy định rõ B2 phải là ngày đầu tháng** và dùng Data Validation/kiểm tra để giảm nhập sai. Ở những công thức sau vẫn lấy YEAR và MONTH của B2, nên ngày 17 cũng cho tháng 10; nhưng tiêu đề tham số cần tránh khiến người dùng tưởng khoảng lọc bắt đầu từ ngày 17.

### 4.2. Ràng buộc số kỳ

SEQUENCE cần số hàng hợp lệ. Nếu B3 để trống, bằng 0, âm hoặc chứa ký tự không chuyển thành số, công thức có thể gây lỗi hoặc kết quả ngoài dự kiến.

Quy tắc tham số thực dụng:

- B3 là **số nguyên**.
- **1 ≤ B3 ≤ 120** trong ví dụ (giới hạn 120 tháng nhằm tránh tạo quá nhiều hàng ngoài nhu cầu).
- Có chú giải số kỳ đang được chọn.
- Khi tăng B3, vùng kết quả phía dưới phải còn trống để mảng được mở rộng.

Có thể dùng **Data Validation → Whole Number → between 1 and 120**. Đây là kiểm soát giao diện; dữ liệu nhập từ nguồn khác vẫn cần được xác minh khi triển khai thật.

## 5. Bộ dữ liệu ví dụ: giao dịch 10/2025–09/2026

Để kiểm tra lịch tháng, dùng một tập giao dịch nhỏ có **tháng giao năm**, **tháng không có giao dịch** và **trạng thái không đủ điều kiện**. Giả định bảng nguồn có **một dòng trên một order_id**, mỗi giao dịch có ngày đã được chuẩn hóa theo giờ Việt Nam và đơn vị tiền là **VND**.

Tạo sheet **Data**, nhập bảng dưới đây và chuyển thành **Excel Table** tên **Orders**.

| order_id | order_date | region | channel | status | amount_vnd |
|---|---|---|---|---|---:|
| O01 | 05/10/2025 | Bắc | WEB | COMPLETED | 1.000.000 |
| O02 | 19/10/2025 | Nam | STORE | COMPLETED | 600.000 |
| O03 | 03/11/2025 | Bắc | WEB | COMPLETED | 800.000 |
| O04 | 18/11/2025 | Nam | WEB | CANCELLED | 500.000 |
| O05 | 12/12/2025 | Nam | STORE | COMPLETED | 1.200.000 |
| O06 | 29/12/2025 | Bắc | STORE | COMPLETED | 700.000 |
| O07 | 07/01/2026 | Bắc | WEB | COMPLETED | 1.400.000 |
| O08 | 15/01/2026 | Nam | WEB | COMPLETED | 900.000 |
| O09 | 24/01/2026 | Bắc | STORE | PENDING | 450.000 |
| O10 | 09/03/2026 | Nam | MARKETPLACE | COMPLETED | 1.100.000 |
| O11 | 21/03/2026 | Bắc | WEB | COMPLETED | 500.000 |
| O12 | 11/04/2026 | Nam | STORE | COMPLETED | 1.700.000 |
| O13 | 26/04/2026 | Bắc | WEB | RETURNED | 350.000 |
| O14 | 05/06/2026 | Bắc | WEB | COMPLETED | 1.600.000 |
| O15 | 28/06/2026 | Nam | MARKETPLACE | COMPLETED | 600.000 |
| O16 | 04/07/2026 | Nam | WEB | COMPLETED | 1.300.000 |
| O17 | 17/08/2026 | Bắc | STORE | COMPLETED | 900.000 |
| O18 | 13/09/2026 | Nam | WEB | COMPLETED | 2.000.000 |

**Giới hạn học tập và quy ước:**

- **COMPLETED** được tính vào hai KPI: giá trị đơn đủ điều kiện và số đơn đủ điều kiện.
- **CANCELLED, PENDING, RETURNED** không được cộng vào hai KPI này.
- Tháng **02/2026 và 05/2026** không có bất kỳ dòng giao dịch nào, nhưng trong ví dụ nguồn được **xác minh đầy đủ** đến hết **30/09/2026**; đây là hai tháng có kết quả thực tế **0**.
- Mọi order_id duy nhất, tiền không trống, ngày là **Excel Date** thật, không phải Text.
- Có đủ dữ liệu lịch sử trong phạm vi 01/10/2025–30/09/2026 để tính KPI đang minh họa.
- Đây không phải dữ liệu tài chính/kế toán thật. Không tự suy rằng một đơn COMPLETED đã đáp ứng mọi điều kiện ghi nhận doanh thu theo chuẩn kế toán.

### 5.1. Tổng gốc để đối soát

~~~text
Số dòng giao dịch mọi trạng thái: 18
Số đơn COMPLETED: 15
Số đơn bị loại: 3 (CANCELLED 1, PENDING 1, RETURNED 1)

Tổng giá trị gốc mọi trạng thái: 17.600.000 VND
Giá trị ba đơn bị loại: 500.000 + 450.000 + 350.000
                       = 1.300.000 VND

Giá trị đơn COMPLETED: 17.600.000 - 1.300.000
                      = 16.300.000 VND
~~~

Các tổng trên được dùng để nghiệm thu các công thức lịch và các phép tính theo tháng.

## 6. Công thức chính: một ô tạo ra 12 tháng liên tục

Trở lại sheet **Calendar**:

- **B2** nhập giá trị Date **01/10/2025**.
- **B3** nhập **12**.
- Các ô **A7:A18** phải trống trước khi chạy.

Tại **A7**, nhập:

~~~excel
=DATE(YEAR($B$2);MONTH($B$2)+SEQUENCE($B$3;1;0;1);1)
~~~

Hãy nhấn Enter **một lần**, không sao chép công thức xuống 12 hàng. Với phiên bản Excel hỗ trợ mảng động, công thức tạo ra **12 ô kết quả** bắt đầu tại A7.

### 6.1. Giải thích từng lớp công thức

| Biểu thức | Kết quả với B2 = 01/10/2025, B3 = 12 |
|---|---|
| YEAR($B$2) | 2025 |
| MONTH($B$2) | 10 |
| SEQUENCE($B$3;1;0;1) | 0, 1, 2, ..., 11 |
| MONTH($B$2) + SEQUENCE(...) | 10, 11, 12, ..., 21 |
| DATE(2025;10+offset;1) | Ngày đầu tháng 10/2025 đến 09/2026 |

Đối số **1** cuối DATE là ngày đầu tháng. Không cần IF để xử lý tháng 13 hoặc 21 vì DATE tự chuẩn hóa.

### 6.2. Tham chiếu vùng spill bằng dấu #

**A7** là ô gốc chứa công thức. **A7#** là toàn bộ vùng kết quả **đang tràn ra** từ ô gốc, được Excel nhận biết khi mảng động hoạt động.

Ví dụ:

~~~excel
=ROWS(A7#)
~~~

Kết quả phải là **12**.

Nếu thay B3 từ 12 thành 6, **A7#** thu nhỏ thành 6 hàng; công thức tham chiếu tới **A7#** có thể tự thích ứng theo kích thước mới.

**Không nhập số liệu vào A8:A18:** đó là vùng do A7# kiểm soát. Không thể chỉnh riêng từng phần tử của một vùng spill; nếu muốn thay đổi quy tắc, hãy sửa công thức ở **A7** hoặc các tham số.

### 6.3. Định dạng là tháng, giá trị vẫn là ngày

Chọn vùng A7# và áp **Custom Number Format**:

~~~text
mm/yyyy
~~~

Khi đó ô hiển thị **10/2025, 11/2025, 12/2025, 01/2026...**, nhưng mỗi ô vẫn lưu **giá trị ngày đầu tháng**.

Muốn tạo một cột nhãn rõ ràng ở **C7**:

~~~excel
=TEXT(A7#;"mm/yyyy")
~~~

Công thức tạo một mảng Text hiển thị 12 nhãn.

**Khác biệt quan trọng:**

- **A7#**: Date, dùng cho phép tính và sắp xếp.
- **C7#**: Text, dùng hiển thị; không dùng thay Date làm điều kiện thời gian nếu tránh được.

Nếu có các năm khác nhau, không nên chỉ hiển thị **“Tháng 01”** vì sẽ trùng nhãn. Dùng **mm/yyyy** hoặc **yyyy-mm** để người xem phân biệt năm.

### 6.4. Ngày bắt đầu kỳ kế tiếp

Để lọc từng tháng, cần mốc cuối **loại trừ** là ngày đầu tháng sau.

Tại **B7**:

~~~excel
=DATE(YEAR(A7#);MONTH(A7#)+1;1)
~~~

B7# sẽ lần lượt trả ngày **01/11/2025, 01/12/2025, ..., 01/10/2026**.

Công thức dùng DATE chuẩn hóa năm–tháng, nên tháng 12/2025 có ngày kết thúc loại trừ là **01/01/2026**.

Một công thức khác trong Excel hỗ trợ phép tính mảng tương ứng là:

~~~excel
=EDATE(A7#;1)
~~~

Nếu môi trường bạn đang dùng có khác biệt hỗ trợ tính mảng ở các hàm ngày, hãy ưu tiên bản **DATE(YEAR(...);MONTH(...)+1;1)** và kiểm tra 12 kết quả thực tế. Không mặc định mọi phiên bản Excel hỗ trợ từng phép kết hợp mảng giống nhau.

### 6.5. Tại sao dùng khoảng [start, next_start)?

Mỗi tháng áp cùng một quy ước:

~~~text
10/2025: order_date >= 01/10/2025 và < 01/11/2025
11/2025: order_date >= 01/11/2025 và < 01/12/2025
12/2025: order_date >= 01/12/2025 và < 01/01/2026
01/2026: order_date >= 01/01/2026 và < 01/02/2026
...
09/2026: order_date >= 01/09/2026 và < 01/10/2026
~~~

Khoảng nửa mở **không chồng lấn** tại ranh giới, ngay cả khi nguồn có phần giờ/phút/giây. Không cần đoán tháng 2 có bao nhiêu ngày, vì mốc trên luôn là ngày đầu tháng tiếp theo.

### 6.6. Tháng rỗng vẫn xuất hiện

A7# được tạo từ **lịch và số kỳ**, hoàn toàn không phụ thuộc tháng nào có đơn trong Orders. Vì thế tháng 02 và tháng 05 vẫn có hàng trong Calendar, sẵn sàng nhận kết quả số tiền/số đơn bằng 0 khi dữ liệu đã được xác minh đầy đủ.

## 7. Kết nối lịch tháng với SUMIFS và COUNTIFS

Có hai phần tách biệt:

1. **Calendar** quyết định tháng nào cần xuất hiện.
2. **Orders** quyết định mỗi tháng có bao nhiêu giá trị đơn và bao nhiêu đơn đủ điều kiện.

Nhờ cách tách đó, biểu đồ không bị mất tháng chỉ vì bảng giao dịch thiếu dòng trong một kỳ.

### 7.1. Quy tắc KPI của bài

- **Giá trị đơn đủ điều kiện** = SUM(amount_vnd) của các dòng **status = COMPLETED** trong tháng.
- **Số đơn đủ điều kiện** = COUNT các dòng **status = COMPLETED** trong tháng; ở đây một dòng ứng với một order_id duy nhất.
- **AOV** = Giá trị đơn đủ điều kiện / Số đơn đủ điều kiện, chỉ khi mẫu số khác 0.
- Thời gian lấy từ **order_date** được chuẩn hóa; không dùng ngày nạp nguồn.

Trong dự án thật, nếu một đơn có nhiều dòng hàng hoặc trạng thái thay đổi nhiều lần, COUNTIFS trên fact chưa chuẩn hóa **không phải distinct order count**. Phải đưa về grain đơn hoặc đếm order_id duy nhất theo quy tắc trước.

### 7.2. Bản công thức đơn giản, tương thích rộng với Excel có SEQUENCE

Đặt **D7**:

~~~excel
=SUMIFS(
    Orders[amount_vnd];
    Orders[status];"COMPLETED";
    Orders[order_date];">="&A7;
    Orders[order_date];"<"&B7
)
~~~

Đặt **E7**:

~~~excel
=COUNTIFS(
    Orders[status];"COMPLETED";
    Orders[order_date];">="&A7;
    Orders[order_date];"<"&B7
)
~~~

Đặt **F7**:

~~~excel
=IF(E7=0;"";D7/E7)
~~~

Sau đó **sao chép D7:F7 xuống đến dòng 18** cho 12 tháng. Công thức ở D/E/F là phép tính trên **một tháng của từng hàng**; không tràn mảng vì đang dùng A7 và B7, chứ không phải A7# và B7#.

**Ưu điểm:** Dễ kiểm tra từng hàng; không phụ thuộc MAP/LAMBDA.

**Giới hạn:** Nếu thay số tháng B3 thành 18, A7# và B7# có thể tự mở rộng nhưng các công thức D7:F18 đã sao chép **chưa tự tạo thêm sáu dòng**. Phải mở rộng vùng công thức hoặc dùng bản MAP ở mục 9.

### 7.3. Vì sao điều kiện ngày dùng nối chuỗi?

Hai điều kiện:

~~~excel
Orders[order_date];">="&A7
Orders[order_date];"<"&B7
~~~

đặt dấu so sánh trong chuỗi rồi nối với **ngày Excel thật**. Nếu viết:

~~~excel
Orders[order_date];">=A7"
~~~

thì Excel đọc **chuỗi ký tự “>=A7”**, không phải lấy giá trị ô A7. Đây là lỗi cú pháp rất hay gặp trong SUMIFS/COUNTIFS.

### 7.4. Kết quả đầy đủ 12 tháng

Với B2 = **01/10/2025**, B3 = **12**, kết quả kỳ vọng là:

| Tháng | Mốc đầu kỳ | Mốc đầu kỳ kế tiếp | Giá trị đơn COMPLETED (VND) | Số đơn COMPLETED |
|---|---|---|---:|---:|
| 10/2025 | 01/10/2025 | 01/11/2025 | 1.600.000 | 2 |
| 11/2025 | 01/11/2025 | 01/12/2025 | 800.000 | 1 |
| 12/2025 | 01/12/2025 | 01/01/2026 | 1.900.000 | 2 |
| 01/2026 | 01/01/2026 | 01/02/2026 | 2.300.000 | 2 |
| 02/2026 | 01/02/2026 | 01/03/2026 | 0 | 0 |
| 03/2026 | 01/03/2026 | 01/04/2026 | 1.600.000 | 2 |
| 04/2026 | 01/04/2026 | 01/05/2026 | 1.700.000 | 1 |
| 05/2026 | 01/05/2026 | 01/06/2026 | 0 | 0 |
| 06/2026 | 01/06/2026 | 01/07/2026 | 2.200.000 | 2 |
| 07/2026 | 01/07/2026 | 01/08/2026 | 1.300.000 | 1 |
| 08/2026 | 01/08/2026 | 01/09/2026 | 900.000 | 1 |
| 09/2026 | 01/09/2026 | 01/10/2026 | 2.000.000 | 1 |
| **Tổng** | | | **16.300.000** | **15** |

**Lưu ý:** AOV của hai tháng có 0 đơn **không xác định**, nên F7:F18 hiển thị **trống**, chứ không phải 0 VND/đơn.

### 7.5. Kiểm tra tổng giá trị

~~~text
10–12/2025:
1.600.000 + 800.000 + 1.900.000 = 4.300.000 VND

01–03/2026:
2.300.000 + 0 + 1.600.000 = 3.900.000 VND

04–06/2026:
1.700.000 + 0 + 2.200.000 = 3.900.000 VND

07–09/2026:
1.300.000 + 900.000 + 2.000.000 = 4.200.000 VND

Tổng bốn nhóm ba tháng:
4.300.000 + 3.900.000 + 3.900.000 + 4.200.000
= 16.300.000 VND
~~~

Số đơn:

~~~text
2025: 2 + 1 + 2 = 5
2026: 2 + 0 + 2 + 1 + 0 + 2 + 1 + 1 + 1 = 10
Tổng: 15 đơn COMPLETED
~~~

### 7.6. Kiểm tra tổng trực tiếp trên nguồn

Để xác minh báo cáo 12 tháng:

~~~excel
=SUMIFS(
    Orders[amount_vnd];
    Orders[status];"COMPLETED";
    Orders[order_date];">="&DATE(2025;10;1);
    Orders[order_date];"<"&DATE(2026;10;1)
)
~~~

Phải bằng **16.300.000 VND**.

Đếm đơn:

~~~excel
=COUNTIFS(
    Orders[status];"COMPLETED";
    Orders[order_date];">="&DATE(2025;10;1);
    Orders[order_date];"<"&DATE(2026;10;1)
)
~~~

Phải bằng **15**.

Nếu SUM(D7:D18) khác tổng trực tiếp, cần kiểm tra tháng thiếu, sai tham chiếu tháng kế tiếp, ô không phải Date, dữ liệu đã bị lọc khác phạm vi hoặc công thức copy thiếu dòng.

## 8. Giá trị đơn bình quân và các measure không được cộng thẳng

Từ bộ 12 tháng:

~~~text
Giá trị đơn COMPLETED toàn kỳ = 16.300.000 VND
Số đơn COMPLETED toàn kỳ = 15

AOV toàn kỳ = 16.300.000 / 15
            ≈ 1.086.666,67 VND/đơn
~~~

Giá trị bình quân này **không** bằng trung bình cộng AOV của những tháng có dữ liệu. Lý do mỗi tháng có số đơn khác nhau:

- Tháng 10 có **2 đơn** nên AOV **800.000 VND/đơn**.
- Tháng 11 có **1 đơn** nên AOV **800.000 VND/đơn**.
- Tháng 12 có **2 đơn** nên AOV **950.000 VND/đơn**.
- Tháng 01 có **2 đơn** nên AOV **1.150.000 VND/đơn**.
- Tháng 02 không có đơn nên AOV **không xác định**.

**Khi tổng hợp KPI bình quân qua nhiều kỳ**, luôn lấy **tổng tử số / tổng mẫu số**, không dùng AVG các AOV tháng nếu muốn bình quân có trọng số theo đơn.

### 8.1. Giữ giá trị kiểu số, định dạng ở giao diện

D7:D18 chứa **VND dạng Number**, có thể áp định dạng hàng nghìn và nhãn **VND** trong tiêu đề. Không tạo chuỗi như “1,6 triệu” trong cột kết quả rồi dùng cột Text đó để SUM.

Nếu muốn hiển thị theo **triệu VND**, có thể có một cột thước đo riêng =D7/1000000, và đặt tiêu đề **“Giá trị đơn (triệu VND)”**. Đừng đổi đơn vị nhưng giữ nguyên số.

### 8.2. Đối soát theo chiều khác

Từ bộ dữ liệu mẫu, các đơn COMPLETED có:

| Phân nhóm | Giá trị (VND) | Số đơn |
|---|---:|---:|
| Miền Bắc | 6.900.000 | 7 |
| Miền Nam | 9.400.000 | 8 |
| **Tổng miền** | **16.300.000** | **15** |
| WEB | 9.500.000 | 8 |
| STORE | 5.100.000 | 5 |
| MARKETPLACE | 1.700.000 | 2 |
| **Tổng kênh** | **16.300.000** | **15** |

Nếu tổng theo tháng khớp nhưng tổng theo kênh không khớp, có thể có mã kênh thiếu/chưa ánh xạ, điều kiện kênh khác nhau hoặc dữ liệu JOIN nhân dòng. Lịch SEQUENCE không tự sửa các lỗi mô hình.

## 9. Tự động tính cả cột kết quả bằng MAP/LAMBDA

Ở cách mục 7, A7# và B7# tự thay kích thước nhưng các công thức SUMIFS/COUNTIFS phải được điền xuống thủ công. Với **Microsoft 365 có hỗ trợ MAP và LAMBDA**, bạn có thể xử lý **từng tháng trong mảng A7#**.

### 9.1. Tự tràn cột giá trị đơn tại D7

~~~excel
=MAP(
    A7#;
    LAMBDA(m;
        SUMIFS(
            Orders[amount_vnd];
            Orders[status];"COMPLETED";
            Orders[order_date];">="&m;
            Orders[order_date];"<"&EDATE(m;1)
        )
    )
)
~~~

Đây là phép **ánh xạ từng phần tử**:

- MAP lấy từng mốc tháng **m** trong A7#.
- LAMBDA(m; ...) tính tổng cho tháng đó.
- SUMIFS chỉ xét các đơn COMPLETED có order_date thuộc **[m; EDATE(m;1))**.
- D7# tràn ra cùng số hàng với A7#.

Ví dụ **m = 01/02/2026**, SUMIFS không tìm thấy đơn hợp lệ và trả **0**; **m = 01/06/2026** trả **2.200.000**.

### 9.2. Tự tràn cột số đơn tại E7

~~~excel
=MAP(
    A7#;
    LAMBDA(m;
        COUNTIFS(
            Orders[status];"COMPLETED";
            Orders[order_date];">="&m;
            Orders[order_date];"<"&EDATE(m;1)
        )
    )
)
~~~

Kết quả E7# gồm 12 số nguyên, tổng bằng **15**.

### 9.3. Tự tràn AOV tại F7

~~~excel
=IF(E7#=0;"";D7#/E7#)
~~~

F7# sẽ trả một giá trị AOV cho mỗi tháng có đơn, còn hai tháng **02 và 05** để trống. Việc chia **đúng hai mảng D7# và E7# có cùng kích thước** giúp đối soát dễ hơn.

**Quan trọng về triển khai:** Trước khi đặt MAP tại D7/E7, **xóa sạch các công thức đã sao chép trong vùng D7:F18 từ cách mục 7**, vì chúng sẽ chặn vùng kết quả tràn và gây **#SPILL!**. Hai cách triển khai là **hai lựa chọn thay thế**, không đặt chồng.

### 9.4. Vì sao không mặc định SUMIFS tự tràn theo mảng tháng?

Một công thức như:

~~~excel
=SUMIFS(
    Orders[amount_vnd];
    Orders[order_date];">="&A7#;
    Orders[order_date];"<"&B7#
)
~~~

có thể hoạt động khác nhau theo khả năng tính toán mảng và cách các hàm xử lý mảng tiêu chí trong từng phiên bản Excel. Với bài thực hành, cách **MAP/LAMBDA gọi SUMIFS từng tháng** làm rõ ý định và dễ kiểm thử.

Nếu Excel của bạn có SEQUENCE nhưng **không có MAP**, dùng cách **sao chép công thức theo từng hàng** ở mục 7 hoặc chuyển logic tổng hợp sang Power Query/PivotTable.

### 9.5. Không đặt vùng spill trong Excel Table

Vùng spill tạo bởi một công thức mảng động **không được hỗ trợ tràn trực tiếp trong phần thân của một Excel Table** theo cách thông thường. Do đó:

- Bảng nguồn **Orders** nên là Excel Table để tự mở rộng.
- Khu vực tính tháng **A7:F...** là **vùng ô thông thường bên ngoài Table**.
- Nếu bạn cần một bảng dữ liệu mô hình có quy mô ổn định và quản trị riêng, có thể nạp/tạo bảng calendar bằng Power Query hoặc nguồn dữ liệu bên ngoài theo yêu cầu dự án.

Cách này giúp giữ lợi ích của cả **Table nguồn** và **mảng động** mà không để chúng xung đột.

## 10. Tùy biến lịch: 6 tháng, 18 tháng, tháng gần nhất và lịch tài chính

Sức mạnh của SEQUENCE không nằm ở việc viết một bảng cố định 12 tháng. Nó cho phép thay đổi **ngày bắt đầu** và **số kỳ** mà không phải nhập lại từng dòng.

### 10.1. Đổi số kỳ bằng B3

Nếu B2 = 01/10/2025:

| B3 | Dãy tháng A7# | Kết quả trong dữ liệu mẫu |
|---:|---|---|
| 3 | 10/2025 đến 12/2025 | 4.300.000 VND / 5 đơn |
| 4 | 10/2025 đến 01/2026 | 6.600.000 VND / 7 đơn |
| 6 | 10/2025 đến 03/2026 | 8.200.000 VND / 9 đơn |
| 12 | 10/2025 đến 09/2026 | 16.300.000 VND / 15 đơn |

Các kết quả chỉ đúng khi D/E đã được tính đủ số kỳ tương ứng. Với cách **sao chép công thức** ở mục 7, phải đảm bảo D/E có công thức trong tất cả hàng của lịch. Với **MAP** ở mục 9, D7#/E7# tự thay đổi theo A7#.

### 10.2. Đổi tháng bắt đầu bằng B2

Giữ B3 = 3 nhưng đổi B2 sang **01/01/2026**:

~~~text
A7#:
01/01/2026
01/02/2026
01/03/2026

Tổng giá trị COMPLETED: 2.300.000 + 0 + 1.600.000
                       = 3.900.000 VND
Số đơn: 2 + 0 + 2 = 4
~~~

Kiểm tra xem các nhãn có giữ đúng **năm** và **thứ tự thời gian** sau khi đổi tham số.

### 10.3. Lịch 12 tháng đã kết thúc gần nhất

Một báo cáo vận hành có thể muốn tự lấy **12 tháng lịch đã kết thúc** tính đến ngày mở file. Có thể lấy ngày đầu tháng trước (tháng lịch đã kết thúc gần nhất) bằng:

~~~excel
=EOMONTH(TODAY();-2)+1
~~~

Ví dụ nếu ngày mở file là **15/12/2026**, kết quả là **01/11/2026**.

Ngày đầu của **12 tháng đã kết thúc** là:

~~~excel
=EDATE(EOMONTH(TODAY();-2)+1;-11)
~~~

Với ngày mở file 15/12/2026, lịch chạy từ **01/12/2025 đến 01/11/2026** (12 tháng, tháng cuối là **11/2026**).

Có thể dùng công thức đó làm giá trị B2 và B3 = 12. Tuy nhiên:

- **Tháng lịch kết thúc** không đồng nghĩa dữ liệu nguồn đã được **chốt đủ**.
- TODAY phụ thuộc **ngày mở/tính lại workbook**; kết quả có thể thay đổi khi gửi file cho người khác.
- Ví dụ giao dịch của bài chỉ được xác minh đến hết **09/2026**, nên nếu dùng tháng 10–11/2026 từ công thức động mà không có dữ liệu, **không được mặc định ghi 0 thật**.
- Với báo cáo đã phát hành theo kỳ, nên lưu **ngày chốt hoặc watermark** đã duyệt, thay vì dựa hoàn toàn vào TODAY.

### 10.4. Hiển thị năm tài chính nhưng vẫn tạo tháng theo lịch

Giả sử doanh nghiệp có **năm tài chính bắt đầu 01/04** và quy ước FY đặt tên theo **năm kết thúc**, thì:

~~~text
FY2026: 01/04/2025 đến hết 31/03/2026
FY2027: 01/04/2026 đến hết 31/03/2027
~~~

Có thể dùng ngày đầu năm tài chính làm B2 và B3 = 12; công thức SEQUENCE vẫn tạo **12 tháng lịch liên tục**. Nhãn FY hoặc kỳ tài chính cần thêm công thức/quy ước đã duyệt.

Ví dụ nếu B2 là ngày bất kỳ thuộc FY và muốn lấy **đầu năm tài chính tháng 4**, một công thức minh họa:

~~~excel
=DATE(YEAR(B2)-IF(MONTH(B2)<4;1;0);4;1)
~~~

Với B2 = 01/10/2025, kết quả là **01/04/2025**.

**Không tự lấy tháng 04 làm đầu năm tài chính cho mọi doanh nghiệp.** Tổ chức có thể bắt đầu ở tháng khác, dùng năm 4–4–5 tuần hoặc lịch tuần tùy biến. Với **4–4–5**, các kỳ không đơn thuần là tháng dương lịch và cần bảng lịch tài chính đã được thiết lập; SEQUENCE + DATE theo tháng không đủ để suy ranh giới 4–4–5.

### 10.5. Tháng và kỳ chỉ số khác nhau

Đừng trộn:

- **Ngày đầu tháng**: 01/03/2026.
- **Mã năm–tháng**: 202603, có thể là số khóa hoặc Text chuẩn.
- **Nhãn tháng**: “03/2026”.
- **Tháng tài chính**: P12 hoặc P01 tùy quy ước.
- **Tuổi cohort**: M0, M1, M2 tính theo điểm bắt đầu của cohort.

SEQUENCE tạo chuỗi có thứ tự. **Ý nghĩa nghiệp vụ của mỗi vị trí** phải được định nghĩa riêng.

## 11. Các cột lịch bổ trợ cho phân tích và biểu đồ

Từ A7# là ngày đầu tháng, có thể tạo các trường:

| Thông tin | Công thức minh họa tại một ô trống | Kết quả/ý nghĩa |
|---|---|---|
| Nhãn tháng | =TEXT(A7#;"mm/yyyy") | 10/2025, 11/2025... |
| Năm lịch | =YEAR(A7#) | 2025 rồi 2026 |
| Tháng trong năm | =MONTH(A7#) | 10, 11, 12, 1... |
| Ngày đầu tháng sau | =DATE(YEAR(A7#);MONTH(A7#)+1;1) | Mốc trên loại trừ |
| Ngày cuối tháng | =EOMONTH(A7#;0) | Ngày kết thúc theo lịch, chỉ để hiển thị |
| Số ngày trong tháng | =B7#-A7# | 31, 30, 31, 31, 28... |
| Thứ tự kỳ | =SEQUENCE($B$3;1;1;1) | 1 đến 12 |

Đặt mỗi công thức vào **cột hoặc vùng trống riêng** vì chúng đều có thể tràn. Nếu muốn tính một giá trị duy nhất thay vì mảng, dùng tham chiếu từng hàng (như A7).

### 11.1. Số ngày không giống ngày làm việc

Công thức **B7#-A7#** cho số **ngày lịch**. Để tính ngày làm việc, còn cần:

- Quy ước ngày cuối tuần.
- Danh sách nghỉ lễ.
- Lịch theo địa điểm/phòng ban nếu khác nhau.

Không đặt tên cột **“Số ngày làm việc”** cho phép trừ ngày đầu tháng vì nó chưa loại thứ Bảy/Chủ nhật hoặc ngày nghỉ.

### 11.2. Cộng dồn theo tháng

Một báo cáo có thể cần giá trị đơn **lũy kế** từ tháng đầu. Khi có Microsoft 365 hỗ trợ **SCAN và LAMBDA**, dùng tại một vùng trống:

~~~excel
=SCAN(0;D7#;LAMBDA(acc;x;acc+x))
~~~

Kết quả lũy kế đầu tiên **1.600.000**, tháng 11 **2.400.000**, tháng 12 **4.300.000**, và tháng 09/2026 **16.300.000 VND**.

Nếu không có SCAN, ở hàng đầu có thể viết:

~~~excel
=SUM($D$7:D7)
~~~

rồi sao chép xuống cho những hàng tháng đang hiển thị. Không để hai cách cùng spill chồng lên nhau.

### 11.3. Tăng trưởng tháng trước

Một công thức tăng trưởng phần trăm chỉ có ý nghĩa nếu tháng trước có mẫu số khác 0:

~~~text
MoM Growth = Giá trị tháng hiện tại / Giá trị tháng trước − 1
~~~

Ví dụ tháng 11 so với tháng 10:

~~~text
(800.000 / 1.600.000 − 1) × 100% = −50%
~~~

Nhưng tháng 03/2026 so với tháng 02/2026 có **mẫu số 0**, nên không ghi vô hạn hoặc một tỷ lệ phần trăm tưởng như có nghĩa. Có thể hiển thị **N/A** và bổ sung mức thay đổi tuyệt đối **+1.600.000 VND**.

Không tính **YoY** khi chỉ có những tháng hiện tại mà thiếu cùng kỳ năm trước trong nguồn. **Không tìm thấy dữ liệu lịch sử** không đồng nghĩa **doanh thu năm trước bằng 0**.

## 12. Biểu đồ tháng liên tục từ vùng mảng động

### 12.1. Dùng trục thời gian đúng kiểu

Để vẽ line chart theo tháng:

- Trục thời gian: **A7#** (ngày đầu tháng thật).
- Trục giá trị: **D7#** (VND).
- Nhãn hiển thị tháng: có thể dùng định dạng **mm/yyyy**.
- Chú giải: **Giá trị đơn COMPLETED (VND)**.
- Chỉ vẽ các tháng có trạng thái dữ liệu phù hợp với quy tắc báo cáo.

Nếu vẽ số đơn, dùng E7# thay D7#, và **đổi đơn vị** sang đơn. Không để tên trục tiền cho một measure đếm.

### 12.2. Khi biểu đồ không nhận trực tiếp vùng #

Khả năng dùng spill reference trực tiếp trong phần chọn dữ liệu biểu đồ có thể khác theo phiên bản Excel và chức năng biểu đồ. Một cách triển khai là tạo **Defined Name** tham chiếu tới vùng:

~~~text
ReportMonths = Calendar!$A$7#
ReportValue = Calendar!$D$7#
ReportOrders = Calendar!$E$7#
~~~

Sau đó gắn tên vùng vào nguồn dữ liệu của biểu đồ nếu phiên bản hỗ trợ. Kiểm thử bằng cách thay B3 từ 12 sang 6: số điểm trên biểu đồ phải cập nhật tương ứng.

Nếu tính năng biểu đồ không xử lý tên spill đúng cách, cân nhắc:

- Vùng báo cáo cố định đủ số tháng.
- PivotTable/PivotChart dựa trên mô hình lịch.
- Dữ liệu lịch và giao dịch qua Power Query, rồi tạo bảng tổng hợp rõ cấu trúc.

**Không khẳng định một biểu đồ tự động mở rộng chỉ vì công thức ô dùng SEQUENCE.** Đây là hành vi phải kiểm tra trên phiên bản Excel thực tế.

### 12.3. Đánh dấu tháng có số 0 và tháng chưa chốt

Với bộ ví dụ, tháng **02 và 05/2026** đã có dữ liệu hoàn tất nên giá trị 0 là hợp lệ. Nếu về sau người dùng đổi lịch sang tháng 10/2026 nhưng dữ liệu chỉ có tới tháng 09/2026, tháng 10 cần được đánh dấu **chưa đủ dữ liệu**, không vẽ 0 như một kết quả đã chốt.

Một thiết kế có thể có trường:

~~~text
month_status:
CLOSED_COMPLETE / OPEN_PARTIAL / NOT_LOADED / NOT_APPLICABLE
~~~

Chỉ khi **CLOSED_COMPLETE** và không có giao dịch hợp lệ mới xác nhận KPI = 0. Trạng thái này phải lấy từ **lịch vận hành/pipeline/watermark có thể kiểm tra**, không suy đoán chỉ từ sự tồn tại của SEQUENCE.

### 12.4. Đừng tạo biểu đồ từ danh sách tháng xuất hiện trong Orders

Nếu lấy danh sách ngày tháng từ giao dịch, biểu đồ sẽ chỉ gồm **10 tháng có giao dịch trong dữ liệu mẫu**. Tạo đủ lịch bằng SEQUENCE giúp biểu đồ thấy **12 tháng**, trong đó hai tháng 0 được hiển thị đúng nghĩa.

Như vậy, SEQUENCE đóng vai trò **khung thời gian** còn SUMIFS/COUNTIFS là **giá trị theo kỳ**, tương tự một dimension thời gian nối với fact trong mô hình BI.

## 13. Lỗi thường gặp khi dùng SEQUENCE và mảng động

### 13.1. #SPILL! do có ô chắn vùng kết quả

Nếu ô A8 hoặc A9 đã có giá trị, công thức tại A7 không thể tràn đủ. Các nguyên nhân phổ biến:

- Có dữ liệu/chuỗi trống do công thức trong vùng spill.
- Có ô **merged** chắn vùng.
- Vùng spill nằm trong phần thân Excel Table.
- Kết quả lớn hơn vùng trống còn lại.

**Khắc phục:** Kiểm tra đường viền vùng dự kiến, **xóa hoặc di chuyển nội dung cản trở** khi an toàn, bỏ hợp nhất ô nếu cần, và đặt công thức vào một khu vực tính toán riêng ngoài Table. Không xóa tùy tiện dữ liệu nghiệp vụ để lấy chỗ spill.

### 13.2. #NAME? do hàm không được hỗ trợ

Nếu Excel không nhận SEQUENCE, MAP, LAMBDA hoặc SCAN, nguyên nhân có thể là **phiên bản/khả năng tính năng**. Không mọi phiên bản có cùng bộ hàm; đặc biệt MAP và SCAN là các hàm mới hơn SEQUENCE.

Cách xử lý:

- Kiểm tra phiên bản đang dùng.
- Với **SEQUENCE không có**: dùng công thức DATE + EDATE sao chép theo hàng hoặc Power Query để tạo calendar.
- Với **SEQUENCE có nhưng MAP không có**: vẫn tạo A7# bằng SEQUENCE, nhưng tính D/E/F bằng SUMIFS/COUNTIFS **sao chép theo hàng**.
- Tránh gửi workbook có công thức chưa hỗ trợ rồi cho rằng người nhận sẽ luôn xem được kết quả đúng.

### 13.3. #VALUE! hoặc #NUM! khi tham số sai

B3 bằng Text, âm, 0 hoặc quá lớn so với vùng cho phép có thể tạo lỗi hoặc mảng không hợp lệ. Kiểm tra:

~~~excel
=ISNUMBER(B2)
=ISNUMBER(B3)
~~~

và quy tắc **B3 là số nguyên từ 1 đến 120**. Các phép kiểm tra cần trả kết quả hợp lệ trước khi tin rằng SEQUENCE tạo đúng số tháng.

### 13.4. Ngày bị nhận là Text

Nếu B2 chứa chuỗi “01/10/2025” nhưng Excel hiểu theo format khác, YEAR/MONTH có thể không chạy hoặc lấy sai ngày.

Nên nhập bằng **DATE(2025;10;1)** hoặc chuyển kiểu theo locale rõ ràng. **Chỉ đổi Number Format sang Date không biến một chuỗi nguồn thành Date thật.**

### 13.5. Quên ngày đầu tháng sau cho ranh giới trên

Nếu dùng điều kiện cuối tháng:

~~~excel
Orders[order_date];"<="&EOMONTH(A7;0)
~~~

và dữ liệu có giờ, những giao dịch ngày cuối sau 00:00 có thể bị loại. Dùng **"<"&B7**, với B7 là ngày đầu tháng sau, an toàn hơn.

### 13.6. Tháng 12 chuyển sang năm mới

Không được ghép chuỗi tháng bằng MONTH(A7)+1 rồi hiển thị thành “13/2025”. Dùng DATE chuẩn hóa tháng và luôn lưu **ngày có cả năm**, không chỉ số tháng.

### 13.7. Hai công thức tràn chồng nhau

Khi A7# tràn 12 hàng, B7# phải nằm ở cột khác. Nếu đặt một công thức mảng mới tại A10, nó nằm bên trong A7# và không thể sửa như ô độc lập.

Tương tự, đừng để công thức MAP tại D7 tràn lên những ô D8:D18 đã có các phép SUMIFS sao chép.

### 13.8. Cột nhãn Text sắp theo thứ tự chữ

Khi hiển thị “01/2026” dưới dạng Text, phép sắp xếp chữ có thể đặt các nhãn không đúng thứ tự thời gian nếu dữ liệu nhiều năm hoặc có format không nhất quán.

Giải pháp: **dùng A7# là khóa Date**, giữ thứ tự ngày, chỉ định dạng trục hoặc tạo cột nhãn riêng để hiển thị.

### 13.9. Hiểu nhầm ô 0 với tháng không có dữ liệu

SUMIFS trên tập rỗng trả 0, nhưng nguồn chưa nạp cũng có thể tạo 0 giả. Hãy có **thông tin completeness/watermark**, tránh suy từ việc bảng đang trống ra kết luận kinh doanh.

### 13.10. Vùng động quá lớn, tính lại chậm

Nếu B3 = 120 và D/E dùng MAP gọi SUMIFS nhiều lần trên hàng triệu đơn, Excel có thể phải quét tập nguồn nhiều lần, ảnh hưởng tốc độ.

Cân nhắc:

- Giới hạn số tháng thực sự cần.
- Chuẩn hóa dữ liệu và tạo bảng tổng hợp theo tháng bằng **Power Query/PivotTable**.
- Dùng mô hình dữ liệu hoặc kho BI với dimension thời gian khi quy mô lớn.
- Kiểm tra hiệu năng khi làm mới, không chỉ khi workbook có vài chục đơn minh họa.

## 14. Quy trình thực hành hoàn chỉnh từ workbook trống

Phần này gom các bước quan trọng thành một quy trình có thể lặp lại.

### Bước 1 — Nạp và kiểm tra nguồn

Trên sheet **Data**:

1. Nhập đủ 18 đơn tại mục 5.
2. Chọn vùng dữ liệu rồi tạo Excel Table tên **Orders**.
3. Kiểm tra **order_id** duy nhất và không trống.
4. Kiểm tra **order_date** là Date và **amount_vnd** là Number.
5. Kiểm tra trạng thái chỉ gồm các giá trị hợp lệ đã công bố.
6. Đối soát 18 dòng, 15 đơn COMPLETED, 16.300.000 VND giá trị đủ điều kiện và 17.600.000 VND giá trị nguồn mọi trạng thái.

Không tự xóa ba đơn không đủ điều kiện khỏi dữ liệu gốc nếu cần truy vết: chúng vẫn thuộc nguồn và chỉ bị loại bởi quy tắc KPI.

### Bước 2 — Tạo tham số lịch

Trên sheet **Calendar**:

~~~text
B2 = DATE(2025;10;1)
B3 = 12
~~~

Trong Excel, có thể nhập vào B2 bằng:

~~~excel
=DATE(2025;10;1)
~~~

Khi đó ô chứa một giá trị ngày thật, không phải chuỗi “01/10/2025” được nhập theo một locale không rõ.

### Bước 3 — Sinh tháng tự động

Tại **A7**:

~~~excel
=DATE(YEAR($B$2);MONTH($B$2)+SEQUENCE($B$3;1;0;1);1)
~~~

Áp định dạng **mm/yyyy** cho vùng tràn. Kiểm tra A7 là tháng 10/2025 và A18 là tháng 09/2026.

Tại **B7**:

~~~excel
=DATE(YEAR(A7#);MONTH(A7#)+1;1)
~~~

Kiểm tra B9 là **01/01/2026**, tương ứng tháng 12/2025 ở A9.

### Bước 4 — Tạo nhãn hiển thị, không sửa giá trị ngày

Tại **C7**:

~~~excel
=TEXT(A7#;"mm/yyyy")
~~~

Giữ A7# làm ngày gốc; C7# chỉ để hiển thị.

### Bước 5 — Tạo các measure

**Chọn một cách triển khai**:

- Cách dễ kiểm tra: D7/E7 dùng SUMIFS/COUNTIFS tham chiếu A7, B7 rồi **sao chép xuống**.
- Cách tự mở rộng hoàn chỉnh khi có MAP/LAMBDA: D7/E7 dùng **MAP(A7#;LAMBDA(...))**, F7 dùng **IF(E7#=0;"";D7#/E7#)**.

Trước khi đổi cách, **xóa các công thức cũ ở vùng kết quả** để không bị #SPILL!.

### Bước 6 — Kiểm tra số tháng có và không có giao dịch

Kỳ vọng:

- 12 hàng liên tục.
- Tháng 02/2026 và 05/2026 có **0 đơn COMPLETED**.
- Các tháng còn lại có số đơn như mục 7.
- Tổng cả 12 tháng **15 đơn**, **16.300.000 VND**.
- Các ô AOV của tháng không có đơn để trống theo quy ước bài.

### Bước 7 — Dựng biểu đồ và thử thay tham số

Tạo một biểu đồ đường:

- Trục thời gian từ A7# hoặc tên vùng động liên kết.
- Giá trị từ D7#.
- Đơn vị VND; định dạng tháng theo mm/yyyy.

Đổi B3 từ 12 sang 6. Kiểm tra cả **bảng và biểu đồ** chỉ còn 6 kỳ, nếu công cụ biểu đồ đã được cấu hình nhận nguồn động. Đổi lại 12 trước khi đối soát tổng chuẩn.

### Bước 8 — Kiểm thử trước khi phát hành

Hãy mô phỏng tình huống có người dùng đổi B2, đổi B3, chèn đơn mới vào Orders và mở file bằng một bản Excel khác. Kiểm tra ngày–tháng, trạng thái dữ liệu, giá trị KPI và phạm vi biểu đồ vẫn đúng.

## 15. Bộ checklist nghiệm thu bảng lịch tháng

### 15.1. Kiểm tra công thức và vùng spill

| Kiểm tra | Kết quả kỳ vọng |
|---|---|
| B2 là Date thật | ISNUMBER(B2) = TRUE |
| B3 là số nguyên hợp lệ | B3 = 12 trong bài mẫu |
| Số hàng A7# | ROWS(A7#) = 12 |
| Mốc đầu | A7 = 01/10/2025 |
| Mốc thứ tư | 01/01/2026 |
| Mốc cuối | 01/09/2026 |
| Mốc kết thúc loại trừ cuối cùng | B18 = 01/10/2026 |
| Không có khoảng tháng bị nhảy | Mỗi mốc B ở dòng trước bằng A dòng sau |
| D/E đầy đủ | Mỗi tháng có một phép tính cùng phạm vi |
| Không có #SPILL! | Không có vùng bị chặn |

Một công thức kiểm tra số hàng:

~~~excel
=ROWS(A7#)=$B$3
~~~

Kết quả **TRUE** khi mảng A7# có đúng số tháng được yêu cầu.

Có thể kiểm tra ngày ở phần tử thứ tư:

~~~excel
=INDEX(A7#;4)
~~~

Kỳ vọng **01/01/2026** (hiển thị theo định dạng ngày của ô).

### 15.2. Kiểm tra đối soát nghiệp vụ

| Kiểm tra | Kết quả |
|---|---:|
| Tổng dòng giao dịch | 18 |
| Đơn COMPLETED | 15 |
| Giá trị COMPLETED | 16.300.000 VND |
| Giá trị mọi trạng thái | 17.600.000 VND |
| Giá trị bị loại | 1.300.000 VND |
| Giá trị tháng 02/2026 | 0 VND |
| Giá trị tháng 05/2026 | 0 VND |
| Giá trị tháng 12/2025 | 1.900.000 VND |
| Giá trị tháng 01/2026 | 2.300.000 VND |
| Tổng 12 tháng | 16.300.000 VND |

### 15.3. Kiểm tra tính đầy đủ của kỳ

- [ ] Bộ lọc nguồn sử dụng đúng **vai trò ngày nghiệp vụ**.
- [ ] Có thông tin kỳ nào đã chốt và kỳ nào còn tạm tính.
- [ ] Tháng có 0 giao dịch đã được xác minh là dữ liệu **đầy đủ**.
- [ ] Lịch không kéo dài sang những tháng chưa có dữ liệu mà vẫn hiển thị số 0 như số thực tế.
- [ ] Có dấu thời điểm refresh hoặc watermark nếu là báo cáo vận hành.
- [ ] Đơn mới đến muộn hoặc trạng thái thay đổi có chính sách cập nhật kỳ cũ.

### 15.4. Kiểm tra khả năng tái sử dụng

- [ ] Dữ liệu nguồn nằm trong Excel Table **Orders**, không chèn dòng tổng vào fact.
- [ ] Vùng kết quả spill nằm ngoài phần thân Table.
- [ ] Người dùng biết ô nào được nhập tham số, ô nào do công thức sinh.
- [ ] Khi số tháng thay đổi, công thức và biểu đồ đi theo số kỳ đúng như thiết kế.
- [ ] Nhãn hiển thị không bị dùng làm khóa sắp xếp.
- [ ] Các hàm MAP/LAMBDA/SCAN được dùng chỉ ở phiên bản hỗ trợ.
- [ ] Có kiểm thử khi thay năm, qua tháng 12 và tháng 2 nhuận.
- [ ] Tổng theo tháng khớp tổng trực tiếp nguồn, đúng trạng thái và đơn vị.

## 16. Bài tập thực hành

Dùng dữ liệu **18 đơn** ở mục 5 và giả định nguồn đã hoàn tất đến hết **09/2026**. Không tự thêm giao dịch mới trừ khi bài nêu tình huống giả lập riêng. Khi thay B2/B3, không được thay đổi quy tắc status = COMPLETED.

### Bài 1 — Hiểu tham số SEQUENCE

1. Công thức SEQUENCE(5) trả gì?
2. Công thức SEQUENCE(5;1;0;1) khác thế nào?
3. Vì sao nên dùng offset bắt đầu bằng **0** để tạo tháng từ B2?
4. Nếu B3 = 1, dãy tháng cần có mấy hàng?

### Bài 2 — Tạo lịch đi qua năm

Với B2 = **01/10/2025** và B3 = **6**:

1. Viết công thức tại A7 để sinh các ngày đầu tháng.
2. Liệt kê đủ sáu tháng.
3. Tháng thứ tư là tháng nào?
4. Vì sao không nên dùng B2 + 30 × SEQUENCE để tạo lịch tháng?

### Bài 3 — Mốc tháng kế tiếp và định dạng

1. Viết công thức từ A7# tạo **ngày đầu tháng kế tiếp**.
2. Mốc trên loại trừ của tháng 12/2025 là ngày nào?
3. Tại sao TEXT(A7#;"mm/yyyy") không nên thay thế Date thật làm khóa lọc?
4. Nếu người học thấy số sê-ri thay vì tháng, cần sửa dữ liệu hay chỉ cần sửa định dạng trước?

### Bài 4 — Tổng hợp giá trị và số đơn

Với lịch 12 tháng:

1. Viết SUMIFS tại D7 tính giá trị đơn COMPLETED của tháng 10/2025 bằng A7/B7.
2. Viết COUNTIFS tương ứng tại E7.
3. Tổng giá trị và số đơn của tháng 10/2025, tháng 02/2026 và tháng 06/2026 là bao nhiêu?
4. Tổng cả 12 tháng phải khớp giá trị nào?
5. Vì sao tháng 02/2026 xuất hiện dù không có giao dịch?

### Bài 5 — MAP/LAMBDA và tự mở rộng

1. Viết MAP để tính SUMIFS cho từng tháng của A7#.
2. Khi đổi B3 từ 12 thành 4, MAP trả mấy hàng?
3. Nếu D8:D18 đang có công thức cũ, sẽ xảy ra lỗi gì khi nhập MAP tại D7?
4. Nếu Excel chỉ hỗ trợ SEQUENCE mà không hỗ trợ MAP, bạn làm thế nào?

### Bài 6 — Thay phạm vi và kiểm thử

1. Với B2 = 01/10/2025, B3 = 4, tổng tiền và số đơn là bao nhiêu?
2. Với B2 = 01/01/2026, B3 = 3, tổng tiền và số đơn là bao nhiêu?
3. Tính tổng theo bốn nhóm ba tháng liên tiếp từ 10/2025 tới 09/2026.
4. Khi B3 = 15, ba tháng cuối vượt 09/2026 nên hiển thị 0 thực tế hay thiếu dữ liệu?

### Bài 7 — Chất lượng dữ liệu và grain

Một bộ nguồn mới có hai dòng cho cùng order_id vì mỗi dòng là một mặt hàng.

1. Có thể dùng COUNTIFS đếm số dòng đó như số đơn không?
2. Nêu cách xác định số đơn duy nhất.
3. Nếu tháng 11/2025 có một đơn CANCELLED 500.000 VND và một đơn COMPLETED 800.000 VND, chỉ số giá trị đơn đủ điều kiện của tháng đó là bao nhiêu?
4. Nếu không có đơn tháng 02 nhưng pipeline bị lỗi chưa nạp dữ liệu, có được khẳng định tháng 02 bằng 0 không?

### Bài 8 — Thiết kế trục tháng cho dashboard

Một báo cáo dùng UNIQUE trên danh sách ngày giao dịch, rồi chỉ hiển thị tháng 10, 11, 12, 01, 03... và thiếu 02/2026.

1. Lỗi trực quan hóa ở đây là gì?
2. Công thức nào giúp sinh đầy đủ dãy tháng?
3. Nên lấy trục biểu đồ từ Date hay nhãn Text?
4. Khi lịch thay số kỳ, cần kiểm tra khả năng nào của biểu đồ?
5. Nếu một tháng chưa chốt, bạn đề xuất nhãn trạng thái nào?

## 17. Gợi ý tự đối chiếu bài tập

### Bài 1

- **SEQUENCE(5)** trả 1, 2, 3, 4, 5.
- **SEQUENCE(5;1;0;1)** trả 0, 1, 2, 3, 4.
- Offset **0** giúp phần tử đầu giữ nguyên tháng bắt đầu, không nhảy ngay sang tháng sau.
- B3 = 1 tạo **một hàng** nếu giá trị đầu vào hợp lệ.

### Bài 2

~~~excel
=DATE(YEAR($B$2);MONTH($B$2)+SEQUENCE($B$3;1;0;1);1)
~~~

Với B2 tháng 10/2025, B3 = 6: **10/2025, 11/2025, 12/2025, 01/2026, 02/2026, 03/2026**. Tháng thứ tư **01/2026**. Cộng 30 ngày không tương đương cộng một tháng lịch.

### Bài 3

~~~excel
=DATE(YEAR(A7#);MONTH(A7#)+1;1)
~~~

Mốc trên của 12/2025 là **01/01/2026**. TEXT tạo chuỗi để hiển thị, còn Date giữ ngữ nghĩa thời gian và sắp xếp đúng. Khi Date đang hợp lệ mà hiện sê-ri, **đổi Number Format**; nếu nguồn đang là Text thì phải chuyển kiểu đúng.

### Bài 4

~~~excel
=SUMIFS(
    Orders[amount_vnd];
    Orders[status];"COMPLETED";
    Orders[order_date];">="&A7;
    Orders[order_date];"<"&B7
)
~~~

~~~excel
=COUNTIFS(
    Orders[status];"COMPLETED";
    Orders[order_date];">="&A7;
    Orders[order_date];"<"&B7
)
~~~

- **10/2025:** 1.600.000 VND / 2 đơn.
- **02/2026:** 0 VND / 0 đơn, vì trong ví dụ dữ liệu kỳ này được xác minh đầy đủ.
- **06/2026:** 2.200.000 VND / 2 đơn.
- **Tổng 12 tháng:** 16.300.000 VND / 15 đơn.
- SEQUENCE tạo lịch **độc lập với sự có mặt của giao dịch**, nên tháng 02 không biến mất.

### Bài 5

~~~excel
=MAP(
    A7#;
    LAMBDA(m;
        SUMIFS(
            Orders[amount_vnd];
            Orders[status];"COMPLETED";
            Orders[order_date];">="&m;
            Orders[order_date];"<"&EDATE(m;1)
        )
    )
)
~~~

B3 = 4 thì MAP có **4 kết quả**. Các ô D8:D18 còn nội dung sẽ **chắn spill**, thường gây **#SPILL!**. Nếu không có MAP, dùng SUMIFS theo từng hàng và sao chép xuống, hoặc Power Query/PivotTable phù hợp.

### Bài 6

- **10/2025–01/2026:** 4.300.000 + 2.300.000 = **6.600.000 VND / 7 đơn**.
- **01/2026–03/2026:** 2.300.000 + 0 + 1.600.000 = **3.900.000 VND / 4 đơn**.
- Bốn nhóm ba tháng: **4.300.000; 3.900.000; 3.900.000; 4.200.000 VND**; cộng thành **16.300.000 VND**.
- Với B3 = 15, lịch kéo tới 12/2026 trong khi dữ liệu được xác minh mới đến 09/2026. Ba kỳ 10–12/2026 phải là **chưa đủ dữ liệu hoặc N/A**, không coi 0 từ SUMIFS là 0 thực tế đã xác nhận.

### Bài 7

- COUNTIFS đếm **dòng**, không phải distinct order_id. Một đơn nhiều mặt hàng có thể bị đếm nhiều lần.
- Có thể nhóm theo đơn bằng Power Query, dùng Distinct Count trong mô hình dữ liệu, hoặc UNIQUE/FILTER nếu phiên bản Excel hỗ trợ và đã xử lý trạng thái theo grain đúng.
- Tháng 11 chỉ lấy đơn COMPLETED, nên **800.000 VND**, không cộng 500.000 của đơn CANCELLED.
- Pipeline lỗi hoặc chưa đủ dữ liệu: **không ghi 0 đã chốt**, cần cảnh báo trạng thái dữ liệu.

### Bài 8

- UNIQUE trên dữ liệu giao dịch chỉ trả **tháng có giao dịch**; thiếu tháng 02 khiến trục thời gian không liên tục.
- Công thức DATE + SEQUENCE ở mục 6 sinh đầy đủ các kỳ.
- Dùng **A7# kiểu Date** làm trục, định dạng hiển thị **mm/yyyy**. Nếu cần C7# kiểu Text chỉ làm nhãn phụ.
- Phải kiểm tra biểu đồ có **tự thay số điểm** khi B3 thay đổi hay không; có thể cần Defined Names tham chiếu tới spill.
- Trạng thái gợi ý: **CLOSED_COMPLETE**, **OPEN_PARTIAL** hoặc **NOT_LOADED**, có giải thích bằng ngôn ngữ người dùng.

## 18. Ghi nhớ và khả năng mở rộng

SEQUENCE không phải hàm tổng hợp doanh thu. Nó giúp tạo **khung kỳ báo cáo liên tục**. Khi kết hợp:

~~~text
Ngày bắt đầu + Số tháng
          |
          v
       SEQUENCE
          |
          v
DATE → Ngày đầu từng tháng (khóa Date)
          |
          +--> DATE tháng sau → khoảng [start; next_start)
          |
          +--> SUMIFS/COUNTIFS trên Orders
          |
          +--> AOV và các thước đo theo tháng
          |
          +--> Biểu đồ liên tục và bảng đối soát
~~~

Bạn có thể phát triển từ ví dụ Excel nhỏ thành mô hình BI lớn hơn: calendar dimension do Power Query hoặc kho dữ liệu quản lý, chỉ số dùng chung qua semantic layer và dashboard có bộ lọc kỳ, cửa hàng, kênh. Khi chuyển công cụ, cần giữ **cùng định nghĩa KPI, vai trò ngày, grain, tiền tệ và trạng thái hoàn tất kỳ**.

Trước khi phát hành một báo cáo theo tháng, hãy tự hỏi: **“Dãy tháng có đủ và đúng thứ tự không? Ngày đầu tháng là Date thật hay chỉ là Text? Điều kiện lọc có bao gồm mọi thời điểm trong tháng? Tháng 0 đã được xác nhận đầy đủ dữ liệu chưa? Vùng spill và biểu đồ có thay đổi đúng khi đổi số kỳ không? Tổng các tháng có khớp nguồn theo cùng phạm vi không?”**. Trả lời được những câu hỏi này mới biến SEQUENCE từ một công thức tiện dụng thành nền tảng của lịch báo cáo BI đáng tin cậy.
