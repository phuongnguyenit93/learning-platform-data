# Phân bổ trường vào hàng, cột, giá trị và bộ lọc theo câu hỏi

Một trưởng bộ phận kinh doanh hỏi: **“Trong tháng 11, vùng nào bán được nhiều nhất và đóng góp của kênh WEB so với POS là bao nhiêu?”**. Một nhân viên phân tích khác hỏi: **“Doanh số từng kênh thay đổi thế nào giữa tháng 10 và tháng 11?”**. Hai câu hỏi dùng cùng bảng giao dịch, cùng chỉ số tiền bán nhưng cần **hai cách bố trí PivotTable khác nhau**.

Trong chương **PivotTable và PivotChart** của mô-đun **Business Intelligence (BI)**, bài này hướng dẫn chuyển câu hỏi kinh doanh thành cách đặt trường ở bốn khu vực **Rows (Hàng), Columns (Cột), Values (Giá trị) và Filters (Bộ lọc)**. Mục tiêu không chỉ là tạo bảng xoay được, mà còn **tổng hợp đúng độ hạt, chọn phép tính chính xác, trình bày ngữ cảnh lọc rõ ràng và đối soát kết quả** để phục vụ báo cáo kinh doanh bằng Excel, Power BI, Tableau hoặc Looker.

> **Nguyên tắc:** Chọn **Values** theo *đại lượng cần đo*, chọn **Rows/Columns** theo *các chiều muốn so sánh*, và chọn **Filters** theo *phạm vi muốn giữ lại*. Cùng một trường có thể có vai trò trình bày khác nhau tùy câu hỏi; điều không được thay đổi tùy tiện là **định nghĩa chỉ số và phạm vi dữ liệu**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện trường **chiều (dimension)**, trường **đo lường (measure)** và **độ hạt (grain)** trong dữ liệu đầu vào.
2. Tạo PivotTable từ **Excel Table** và kéo trường đúng vào **Rows, Columns, Values, Filters**.
3. Tùy biến bố cục để trả lời các câu hỏi **theo vùng, theo kênh, theo tháng, theo sản phẩm**.
4. Chọn **Sum, Count, Average** và biết khi nào cần **Distinct Count** thay vì đếm dòng.
5. Dùng **Show Values As** để xem tỷ trọng, phân biệt tổng tiền và tỷ lệ phần trăm.
6. Hiểu mối quan hệ giữa PivotTable và **PivotChart**, bộ lọc báo cáo, Slicer và dữ liệu được làm mới.
7. Kiểm tra các số tổng bằng bảng nguồn và trình bày kết quả không gây hiểu nhầm.

## 2. Bắt đầu từ câu hỏi kinh doanh, không từ danh sách trường

Một PivotTable tốt là câu trả lời cho một câu hỏi cụ thể, không phải nơi thử kéo tất cả các cột vào mọi khu vực.

| Câu hỏi | Đại lượng cần đo | Chiều cần so sánh | Phạm vi cần giới hạn |
|---|---|---|---|
| Tháng 11, tiền bán của từng vùng theo kênh là bao nhiêu? | **Tổng TienBanVND** | Vung × Kenh | Thang = 2026-11 |
| Hai tháng gần đây, kênh WEB và POS tăng/giảm thế nào? | **Tổng TienBanVND** | Thang × Kenh | Mọi vùng |
| Trong tháng 11, nhóm sản phẩm nào có tiền bán cao nhất? | **Tổng TienBanVND** | MaSP | Thang = 2026-11 |
| Tháng 11 có bao nhiêu dòng bán và bao nhiêu đơn phân biệt? | **Số dòng**, **số đơn phân biệt** | Thang, có thể theo Kenh | Thang = 2026-11 |
| Vùng nào đóng góp tỷ trọng lớn nhất trong tổng tiền bán tháng 11? | **Tổng tiền** và **% của tổng** | Vung | Thang = 2026-11 |

Ba câu hỏi cần chốt trước khi mở Excel:

1. **Đối tượng một dòng nguồn là gì?** Một dòng đơn hàng, một đơn, một khách hay một lần thanh toán? Nếu nhầm độ hạt, Count và Average rất dễ sai.
2. **Giá trị nào được phép cộng?** Tiền cùng đồng tiền và cùng định nghĩa có thể cộng; tỷ lệ và giá bình quân cần tính lại từ tử số/mẫu số.
3. **Điều kiện nào xác định tập được tính?** Trạng thái hợp lệ, ngày nghiệp vụ, vùng, kênh, quyền xem và trạng thái dữ liệu đã chốt.

## 3. Bộ dữ liệu minh họa cho toàn bài

Giả sử một cửa hàng có bảng Excel tên **tblBanHang** với **15 dòng hàng bán hợp lệ**, ghi nhận ở tháng 10 và tháng 11/2026. Mỗi dòng thể hiện **một sản phẩm thuộc một đơn**; một mã đơn có thể xuất hiện trên nhiều dòng. Mọi giá trị tiền đều là **VND**, đã chuẩn hóa và được giả định là **tiền hàng sau giảm giá ở cấp dòng**, chưa bao gồm các điều chỉnh khác như hoàn tiền, thuế hay phí.

| MaDong | MaDon | NgayBan | Thang | Vung | Kenh | MaSP | SoLuong | TienBanVND |
|---|---|---|---|---|---|---|---:|---:|
| L01 | O101 | 03/10/2026 | 2026-10 | Bắc | WEB | P01 | 2 | 200.000 |
| L02 | O101 | 03/10/2026 | 2026-10 | Bắc | WEB | P02 | 1 | 150.000 |
| L03 | O102 | 05/10/2026 | 2026-10 | Bắc | POS | P03 | 1 | 300.000 |
| L04 | O103 | 06/10/2026 | 2026-10 | Trung | WEB | P01 | 1 | 120.000 |
| L05 | O104 | 08/10/2026 | 2026-10 | Nam | POS | P02 | 2 | 240.000 |
| L06 | O105 | 14/10/2026 | 2026-10 | Nam | WEB | P01 | 1 | 180.000 |
| L07 | O201 | 02/11/2026 | 2026-11 | Bắc | WEB | P02 | 1 | 220.000 |
| L08 | O201 | 02/11/2026 | 2026-11 | Bắc | WEB | P01 | 2 | 180.000 |
| L09 | O202 | 03/11/2026 | 2026-11 | Bắc | POS | P03 | 1 | 300.000 |
| L10 | O203 | 05/11/2026 | 2026-11 | Trung | WEB | P01 | 2 | 320.000 |
| L11 | O204 | 07/11/2026 | 2026-11 | Trung | POS | P02 | 1 | 250.000 |
| L12 | O205 | 08/11/2026 | 2026-11 | Nam | WEB | P03 | 1 | 400.000 |
| L13 | O206 | 10/11/2026 | 2026-11 | Nam | POS | P01 | 2 | 280.000 |
| L14 | O207 | 12/11/2026 | 2026-11 | Nam | WEB | P02 | 1 | 150.000 |
| L15 | O207 | 12/11/2026 | 2026-11 | Nam | WEB | P03 | 1 | 250.000 |

Các mã, ngày và giá trị là **dữ liệu giả định để học**, không phải giao dịch thực của doanh nghiệp. Để thao tác trong Excel:

- **NgayBan** là kiểu ngày thực sự, không phải chuỗi ngày chỉ được định dạng cho giống.
- **Thang** là mã văn bản thống nhất dạng **YYYY-MM**; có thể tạo bằng công thức Excel Table **=TEXT([@NgayBan],"yyyy-mm")** khi NgayBan có kiểu ngày hợp lệ.
- **Vung, Kenh, MaSP** là mã/nhãn phân nhóm đã chuẩn hóa.
- **SoLuong** là số chiếc; **TienBanVND** là số dạng numeric, không chứa chữ “VND” trong ô.
- **MaDong** không trùng; **MaDon** có thể lặp vì một đơn có nhiều dòng hàng.
- Giả định mọi dòng đã đáp ứng trạng thái bán đủ điều kiện; không cần lọc đơn hủy trong bộ ví dụ này.

### 3.1. Những tổng chuẩn để đối soát

| Phạm vi | Số dòng hàng | Số đơn phân biệt | Số chiếc | Tiền bán VND |
|---|---:|---:|---:|---:|
| **Tháng 10/2026** | **6** | **5** | **8** | **1.190.000** |
| **Tháng 11/2026** | **9** | **7** | **12** | **2.350.000** |
| **Cả hai tháng** | **15** | **12** | **20** | **3.540.000** |

**Đối chiếu:** tiền bán tháng 10 = 200.000 + 150.000 + 300.000 + 120.000 + 240.000 + 180.000 = **1.190.000 VND**; tháng 11 = **2.350.000 VND**; tổng = **3.540.000 VND**.

Tháng 10, **O101** xuất hiện hai dòng; tháng 11, **O201** và **O207** mỗi đơn có hai dòng. Vì vậy **đếm 15 dòng không phải là đếm 15 đơn**. Việc chọn phép tổng hợp trong Values phải phù hợp với độ hạt và câu hỏi.

## 4. Chuẩn bị Excel Table và tạo PivotTable

### 4.1. Chuẩn bị nguồn có cấu trúc

1. Đặt tên cột ở **một hàng tiêu đề duy nhất**, mỗi cột một thuộc tính, không gộp ô hoặc đặt dòng tổng xen giữa dữ liệu.
2. Kiểm tra các cột tiền/số lượng là kiểu số, ngày là kiểu Date, mã tháng thống nhất.
3. Chọn ô trong bảng nguồn và nhấn **Ctrl+T**, hoặc chọn **Insert → Table**; xác nhận bảng có tiêu đề.
4. Trong **Table Design**, đặt **Table Name = tblBanHang**.
5. Xác nhận Excel Table có đủ **15 dòng**, không bỏ sót những dòng ở cuối hoặc các dòng nằm ngoài Table.

Dùng Excel Table giúp vùng nguồn có tên và có thể mở rộng khi thêm dữ liệu đúng vào Table. Nhưng **PivotTable không tự động làm mới ngay mỗi khi nguồn thay đổi**; cần kiểm tra thao tác Refresh ở mục 13.

### 4.2. Tạo PivotTable đầu tiên

Trong Excel desktop với giao diện phổ biến:

1. Chọn một ô trong **tblBanHang**.
2. Vào **Insert → PivotTable**.
3. Kiểm tra **Table/Range** đang trỏ tới **tblBanHang**, không phải một vùng cố định bỏ sót dòng.
4. Chọn **New Worksheet** để đặt PivotTable vào một sheet riêng.
5. Xác nhận tạo PivotTable và mở vùng **PivotTable Fields / Field List**.

Tên thao tác và vị trí nút có thể khác một chút theo phiên bản Excel hoặc hệ điều hành; mục tiêu là tạo PivotTable từ **đúng nguồn**, không phải thao tác nhất thiết phải giống một ảnh màn hình cố định.

## 5. Bốn khu vực của PivotTable

Trong Field List, bạn sẽ thấy tên các trường nguồn và bốn vùng phân bổ chính.

| Khu vực | Ý nghĩa | Loại trường thường phù hợp | Ví dụ |
|---|---|---|---|
| **Rows / Hàng** | Tạo các **nhóm hiển thị theo chiều dọc**. | Vùng, kênh, tháng, sản phẩm, cấp nhóm. | **Vung** để mỗi vùng là một hàng. |
| **Columns / Cột** | Tạo các **nhóm hiển thị theo chiều ngang**. | Kênh, tháng, trạng thái với số nhóm vừa phải. | **Kenh** để WEB và POS là các cột. |
| **Values / Giá trị** | Tính **số liệu tổng hợp** trong mỗi giao điểm nhóm. | Tiền, số lượng, mã cần đếm, measure được định nghĩa. | **Sum of TienBanVND**. |
| **Filters / Bộ lọc báo cáo** | Giới hạn **tập dữ liệu** của toàn PivotTable theo giá trị được chọn. | Tháng, vùng, bộ phận, trạng thái, phạm vi phân tích. | **Thang = 2026-11**. |

### 5.1. Một ô PivotTable được tính như thế nào?

Nếu **Rows = Vung**, **Columns = Kenh**, **Values = Sum of TienBanVND** và **Filters = Thang: 2026-11**, giao điểm **Bắc × WEB** là tổng tiền của những dòng thỏa đồng thời:

- Thang = **2026-11**;
- Vung = **Bắc**;
- Kenh = **WEB**.

Trong dữ liệu mẫu, đó là **L07 = 220.000** và **L08 = 180.000**, nên ô kết quả = **400.000 VND**. PivotTable không tự biết tháng nào quan trọng hoặc thế nào là “doanh số”: các điều kiện và phép tính đến từ cách ta phân bổ trường.

### 5.2. Khi chuyển trường giữa các vùng, điều gì thay đổi?

Giả sử đang hiển thị số tiền theo vùng:

- Chuyển **Kenh** từ Columns sang Rows → các kênh trở thành nhóm hàng, có thể nằm bên dưới hoặc bên trên vùng theo thứ tự trường.
- Chuyển **Vung** từ Rows sang Filters → người xem chọn một vùng và phân tích các chiều còn lại.
- Đưa **Thang** vào Columns thay vì Filters → so sánh **nhiều tháng cạnh nhau**, không chỉ xem một tháng.
- Đưa **SoLuong** vào Values thay cho **TienBanVND** → câu hỏi đổi từ **tiền bán** sang **số chiếc**; phải chọn **Sum of SoLuong**.

**Đổi bố cục không làm thay đổi giá trị gốc của giao dịch.** Nó làm thay đổi cách phân nhóm hoặc phạm vi tổng hợp. Nếu số tổng bị thay đổi khi chỉ đổi hàng thành cột nhưng **phạm vi bộ lọc giữ nguyên**, cần kiểm tra thêm thiết lập lọc, tổng phụ, dữ liệu nguồn và phép tổng hợp.

### 5.3. Nên đưa trường nào vào hàng, trường nào vào cột?

Không có một quy tắc cố định cho mọi PivotTable. Hai gợi ý thực tế:

1. Đặt chiều có **nhiều nhóm** ở **Rows** để bảng kéo dài xuống; đặt chiều có **ít nhóm** ở **Columns** để tránh bảng quá rộng.
2. Đặt chiều muốn **đọc từ trên xuống để so sánh** ở Rows; chiều muốn **so sánh cạnh nhau** ở Columns.

Với 3 vùng và 2 kênh, **Rows = Vung, Columns = Kenh** thường dễ đọc. Nếu có 300 sản phẩm, không nên trải 300 cột sản phẩm theo chiều ngang; nên dùng **MaSP ở Rows**, rồi sắp xếp/lọc các sản phẩm cần quan tâm.

## 6. Ví dụ chính: tiền bán tháng 11 theo vùng và kênh

**Câu hỏi:** “Trong tháng 11/2026, vùng nào có tiền bán cao nhất và tiền bán được chia cho hai kênh ra sao?”

### 6.1. Phân bổ trường

| Khu vực | Trường đặt vào | Thiết lập |
|---|---|---|
| **Filters** | **Thang** | Chọn **2026-11**. |
| **Rows** | **Vung** | Các nhãn **Bắc, Trung, Nam**. |
| **Columns** | **Kenh** | **WEB, POS**. |
| **Values** | **TienBanVND** | **Sum**, định dạng số VND. |

Thao tác:

1. Kéo **Thang** vào Filters và chọn **2026-11**.
2. Kéo **Vung** vào Rows.
3. Kéo **Kenh** vào Columns.
4. Kéo **TienBanVND** vào Values. Nếu hiện **Count of TienBanVND**, đổi lại **Sum** trong Value Field Settings sau khi kiểm tra kiểu dữ liệu.
5. Đảm bảo PivotTable đang hiển thị **Grand Totals** cần thiết và đặt tiêu đề, đơn vị rõ ràng.

### 6.2. Bảng kết quả đúng

| Vùng | WEB (VND) | POS (VND) | Tổng vùng (VND) |
|---|---:|---:|---:|
| **Bắc** | **400.000** | **300.000** | **700.000** |
| **Trung** | **320.000** | **250.000** | **570.000** |
| **Nam** | **800.000** | **280.000** | **1.080.000** |
| **Grand Total** | **1.520.000** | **830.000** | **2.350.000** |

**Giải thích ba loại tổng:**

- **Ô giao điểm Bắc × WEB:** 220.000 + 180.000 = **400.000 VND**.
- **Tổng hàng Nam:** WEB 400.000 + 150.000 + 250.000 = **800.000**, cộng POS 280.000 → **1.080.000 VND**.
- **Tổng cột WEB:** Bắc 400.000 + Trung 320.000 + Nam 800.000 = **1.520.000 VND**.
- **Grand Total:** 1.520.000 + 830.000 = **2.350.000 VND**, phải khớp tổng tháng 11 tại mục 3.

**Kết luận đúng từ bảng:** Nam có **tổng tiền bán cao nhất trong tháng 11** với **1.080.000 VND**; xét mọi vùng, WEB đóng góp **1.520.000 VND** còn POS **830.000 VND**. Đây là kết luận mô tả trong dữ liệu giả định, chưa đủ để đánh giá lợi nhuận hoặc hiệu quả kênh vì chưa có chi phí, kế hoạch hay đơn hoàn.

### 6.3. Tại sao nhãn Grand Total không phải một giao dịch?

PivotTable tạo hàng/cột **Grand Total** từ các nhóm được phép tính trong phạm vi đang lọc; đó **không phải dòng bán hàng thật**. Nếu xuất kết quả để một hệ thống khác cộng tiếp, phải tránh **cộng cả các ô chi tiết lẫn Grand Total**, nếu không số tiền sẽ bị nhân lên.

Khi PivotTable có nhiều cấp vùng/kênh trong Rows, có thể xuất hiện **Subtotal** của từng nhóm. Hãy phân biệt **dòng chi tiết**, **Subtotal** và **Grand Total**, nhất là khi dùng Copy/Paste sang một báo cáo khác.

## 7. Đổi câu hỏi thì đổi cách phân bổ trường

### 7.1. So sánh tiền bán WEB/POS giữa hai tháng

**Câu hỏi:** “Tiền bán theo kênh thay đổi thế nào từ tháng 10 sang tháng 11, trên toàn doanh nghiệp?”

| Khu vực | Thiết lập |
|---|---|
| **Rows** | **Thang** |
| **Columns** | **Kenh** |
| **Values** | **Sum of TienBanVND** |
| **Filters** | **Vung = (All)** hoặc không thêm Vung |

Kết quả:

| Tháng | WEB (VND) | POS (VND) | Tổng (VND) |
|---|---:|---:|---:|
| **2026-10** | 650.000 | 540.000 | **1.190.000** |
| **2026-11** | 1.520.000 | 830.000 | **2.350.000** |
| **Grand Total** | **2.170.000** | **1.370.000** | **3.540.000** |

Trong tháng 11, WEB tăng từ 650.000 lên 1.520.000 VND, tức **tăng 870.000 VND** so với tháng 10. POS tăng từ 540.000 lên 830.000 VND, tức **tăng 290.000 VND**. Dữ liệu hai tháng được giả định có cùng định nghĩa, nhưng chưa tính mùa vụ và các yếu tố ảnh hưởng khác; đây là **so sánh**, không phải giải thích nguyên nhân.

Ở ví dụ này, muốn xem tháng trên **trục ngang** khi tạo PivotChart thì có thể đặt **Thang** ở Rows/Axis và **Kenh** ở Columns/Legend. Nếu muốn đổi trục nhìn, có thể đổi vị trí hai trường, nhưng câu hỏi vẫn phải rõ.

### 7.2. Tháng 11, sản phẩm nào có tiền bán cao nhất?

| Khu vực | Thiết lập |
|---|---|
| **Rows** | **MaSP** |
| **Columns** | Để trống |
| **Values** | **Sum of TienBanVND** |
| **Filters** | **Thang = 2026-11** |

Kết quả đúng khi sắp xếp **giảm dần theo Sum of TienBanVND**:

| MaSP | Tiền bán tháng 11 |
|---|---:|
| **P03** | **950.000 VND** |
| **P01** | **780.000 VND** |
| **P02** | **620.000 VND** |
| **Tổng** | **2.350.000 VND** |

Chọn **P03** vì có tổng tiền cao nhất trong kỳ, **không** vì mã xuất hiện nhiều dòng nhất hay đơn giá cao nhất. Sắp xếp nhãn sản phẩm theo chữ cái có thể hữu ích cho tra cứu, nhưng để tìm nhóm đóng góp lớn nhất thì nên sắp xếp theo **giá trị tổng hợp**.

### 7.3. Muốn xem hai cấp chi tiết trong Rows

**Câu hỏi:** “Ở từng vùng, kênh nào tạo ra tiền bán?”

Đặt **Vung** rồi **Kenh** vào Rows, Values là **Sum of TienBanVND**, Filters là **Thang = 2026-11**. PivotTable sẽ tạo cấu trúc phân cấp:

~~~text
Vung / Kenh                   TienBanVND
Bắc
    POS                         300.000
    WEB                         400.000
Trung
    POS                         250.000
    WEB                         320.000
Nam
    POS                         280.000
    WEB                         800.000
Grand Total                   2.350.000
~~~

Trong chế độ **Compact Form**, các cấp có thể cùng hiển thị trong một cột nhãn; chế độ **Tabular Form/Outline Form** có thể hiển thị bố cục dễ đọc hoặc xuất hơn. Thứ tự trường quyết định cấp ngoài/cấp trong: **Vung → Kenh** trả lời “mỗi vùng gồm kênh nào”, còn **Kenh → Vung** trả lời “mỗi kênh gồm vùng nào”.

Nếu cả Subtotals và Grand Totals được bật, hãy làm rõ cách các mức tổng đang hiện để không cộng chúng hai lần.

### 7.4. Một bảng không nhất thiết phải có đủ bốn khu vực

Nếu hỏi “Tổng tiền tháng 11?”, PivotTable có thể chỉ cần:

- **Values:** Sum of TienBanVND.
- **Filters:** Thang = 2026-11.
- **Rows, Columns:** để trống.

Kết quả là **2.350.000 VND**. Việc cố đưa thêm các chiều không liên quan có thể làm một câu hỏi đơn giản trở nên khó đọc.

## 8. Chọn đúng phép tổng hợp trong Values

Khi kéo một trường vào **Values**, Excel gợi ý một phép tổng hợp. Với trường số, thông thường là **Sum**; với trường văn bản, có thể là **Count**. Nhưng **gợi ý tự động không thay thế định nghĩa KPI**.

### 8.1. Sum, Count và Average

| Câu hỏi | Trường trong Values | Phép tổng hợp đúng | Kết quả tháng 11 |
|---|---|---|---:|
| Tổng tiền bán là bao nhiêu? | **TienBanVND** | **Sum** | **2.350.000 VND** |
| Bán bao nhiêu chiếc? | **SoLuong** | **Sum** | **12 chiếc** |
| Có bao nhiêu **dòng hàng** bán? | **MaDong** | **Count** (khi MaDong không trống và duy nhất) | **9 dòng** |
| Trung bình tiền bán **mỗi dòng hàng**? | **TienBanVND** | **Average** | **≈ 261.111,11 VND/dòng** |
| Có bao nhiêu **đơn phân biệt**? | **MaDon** | **Distinct Count** trong mô hình có hỗ trợ | **7 đơn** |

**Average of TienBanVND không phải giá trị trung bình một đơn (AOV)**. Tháng 11 có **9 dòng hàng nhưng 7 đơn**, nên:

- Trung bình trên **dòng** = 2.350.000 / 9 ≈ **261.111,11 VND/dòng**.
- Tiền bán bình quân trên **đơn** = 2.350.000 / 7 ≈ **335.714,29 VND/đơn**.
- Tiền bán bình quân trên **chiếc** = 2.350.000 / 12 ≈ **195.833,33 VND/chiếc**.

Ba tỷ số có **ba mẫu số và ý nghĩa khác nhau**. Nếu cần tính AOV một cách chuẩn, hãy xây chỉ số từ **tổng tiền / số đơn phân biệt** ở đúng phạm vi, không chọn Average trên cột tiền dòng.

### 8.2. Đổi Sum/Count bằng Value Field Settings

1. Chọn một ô trong vùng số của PivotTable, hoặc mở menu của trường trong **Values**.
2. Chọn **Value Field Settings / Summarize Values By**.
3. Chọn **Sum**, **Count**, **Average** hoặc chức năng được hỗ trợ.
4. Đặt **Custom Name** rõ nghĩa, ví dụ **Tien ban (VND)** hoặc **So dong hang**.
5. Chọn **Number Format** trong thiết lập giá trị để định dạng số/thập phân phù hợp.

Nếu một cột tiền lẽ ra là số mà PivotTable tự chọn **Count**, hãy kiểm tra cột nguồn có **text, ô nhập sai kiểu hoặc lỗi dữ liệu**. Đổi Count thành Sum không giải quyết được dữ liệu gốc bị lưu dưới dạng chuỗi “250.000 đ”.

### 8.3. Distinct Count không giống Count

Với bảng mẫu:

- **Count of MaDon** trong PivotTable thường đếm số **ô mã đơn không trống**: tháng 11 trả **9**, tức số **dòng hàng có mã đơn**.
- **Distinct Count of MaDon** tháng 11 trả **7**, vì **O201** và **O207** lặp qua hai dòng hàng.

Trong một số phiên bản Excel desktop, **Distinct Count** được cung cấp khi tạo PivotTable với tùy chọn **Add this data to the Data Model** (thêm dữ liệu vào Data Model), sau đó chọn **Distinct Count** trong Value Field Settings. Tính năng và giao diện phụ thuộc phiên bản/nền tảng; nếu không có, có thể chuẩn bị **bảng một dòng/đơn**, dùng Power Query hoặc Data Model phù hợp rồi đối soát.

**Không dùng Remove Duplicates trên các dòng bán** chỉ để Count của MaDon thành số đơn: làm vậy có thể xóa mất các mặt hàng hợp lệ và làm sai tiền bán.

### 8.4. Đếm đơn theo từng chiều có cộng được không?

Trong dữ liệu giả định, mỗi đơn thuộc một tháng, một vùng và một kênh duy nhất nên số đơn phân biệt theo các nhóm **cộng lại đúng bằng số đơn toàn tập**. Trong thực tế, nếu một đơn có hàng thuộc nhiều danh mục sản phẩm, **Distinct Count theo danh mục có thể cộng lớn hơn số đơn duy nhất toàn doanh nghiệp**. Tương tự khi một đơn thuộc nhiều nhánh tổ chức theo quy tắc phân bổ.

Do đó, **không cộng thủ công các số đơn phân biệt từ nhiều nhóm chồng lấn** để thay cho Distinct Count trên tập toàn bộ.

## 9. Hiển thị tỷ trọng bằng Show Values As

Chuyển một giá trị tổng từ dạng tiền sang phần trăm giúp trả lời câu hỏi **“nhóm này chiếm bao nhiêu trong tổng liên quan?”**. Nhưng phải nói rõ **mẫu số phần trăm**.

### 9.1. Tỷ trọng kênh trong mỗi vùng

Giữ bố cục tháng 11 ở mục 6: **Rows = Vung**, **Columns = Kenh**, **Values = Sum of TienBanVND**, **Filters = Thang: 2026-11**.

Đối với một bản của trường tiền trong Values, mở **Value Field Settings → Show Values As → % of Row Total**.

| Vùng | WEB / tổng vùng | POS / tổng vùng |
|---|---:|---:|
| Bắc | 400.000 / 700.000 = **57,14%** | **42,86%** |
| Trung | 320.000 / 570.000 ≈ **56,14%** | **43,86%** |
| Nam | 800.000 / 1.080.000 ≈ **74,07%** | **25,93%** |
| Tổng tháng 11 | 1.520.000 / 2.350.000 ≈ **64,68%** | **35,32%** |

Ở đây, tỷ lệ **74,07% của Nam** nghĩa là **kênh WEB tạo khoảng 74,07% tổng tiền bán của vùng Nam** trong tháng 11; không có nghĩa Nam tạo 74,07% tiền WEB của toàn công ty.

Nếu muốn biết **vùng Nam đóng góp bao nhiêu trong tổng WEB**, phải dùng **% of Column Total**: 800.000 / 1.520.000 ≈ **52,63%**.

Nếu muốn biết **ô Nam × WEB đóng góp bao nhiêu vào toàn tháng**, dùng **% of Grand Total**: 800.000 / 2.350.000 ≈ **34,04%**.

**Ba cách hiển thị là ba mẫu số khác nhau**. Không đổi tên tất cả thành “Tỷ trọng (%)” mà thiếu ngữ cảnh.

### 9.2. Giữ cả tiền và phần trăm

Để người đọc không mất thông tin về quy mô:

1. Kéo **TienBanVND vào Values hai lần**.
2. Ở bản thứ nhất, chọn **Sum** và hiển thị **VND**.
3. Ở bản thứ hai, vẫn lấy tổng tiền nhưng chọn **Show Values As → % of Row Total**, định dạng **Percentage**.
4. Đặt tên rõ, ví dụ **Tien ban (VND)** và **Ty trong kenh trong vung (%)**.

Excel có thể tạo một mục **Values** trong khu vực Rows hoặc Columns để bố trí các phép đo cạnh nhau; bạn có thể đổi vị trí mục này theo cách bảng dễ đọc hơn. Khi kéo thêm nhiều value fields, kiểm tra lại **Grand Total và thứ tự các cột**, tránh hiểu nhầm một số phần trăm là giá trị tiền.

### 9.3. Không lấy trung bình phần trăm nhóm

Không tính tỷ trọng WEB toàn tháng bằng trung bình **57,14%, 56,14%, 74,07%** vì doanh số từng vùng khác nhau. Tỷ trọng đúng phải dùng **1.520.000 / 2.350.000 ≈ 64,68%**. Quy tắc chung trong BI: **cộng tử số và mẫu số đúng tập trước, sau đó chia**.

## 10. Filters, Slicers và Timeline

### 10.1. Report Filters

Vùng **Filters** tạo điều kiện áp dụng cho **toàn bộ PivotTable**, ví dụ **Thang = 2026-11**. Bạn có thể đặt **Vung** ở Filters thay vì Rows khi người dùng muốn xem một vùng tại một thời điểm; khi đó bố cục còn lại có thể chỉ so **Kenh**.

**Tuy nhiên:** nếu muốn **so sánh các vùng cạnh nhau**, đặt Vung ở Rows hoặc Columns chứ không ẩn hết khác biệt trong một bộ lọc chỉ chọn một vùng.

### 10.2. Lọc ngay trên nhãn hàng và nhãn cột

Ngoài Report Filters, bạn có thể lọc qua **Row Labels/Column Labels**, chẳng hạn chỉ giữ **WEB**, ẩn **POS** khỏi bảng. Đây cũng thay đổi **tập nhóm hiển thị và kết quả tổng hiện hành** theo cách PivotTable tính. Khi chia sẻ báo cáo, cần ghi rõ nhóm nào đang bị ẩn vì người xem có thể nhầm tổng đang lọc thành tổng doanh nghiệp.

**Lọc bảng nguồn Excel Table bằng AutoFilter không nên được coi là cách điều khiển PivotTable đã tạo**: PivotTable dựa trên nguồn/cached data và các bộ lọc của chính nó. Hãy dùng Report Filters/Slicers của PivotTable và Refresh khi cần.

### 10.3. Slicer và Timeline

Slicer là điều khiển trực quan để chọn giá trị của một trường, ví dụ **Kenh** hoặc **Vung**. Với PivotTable đang chọn, trên các phiên bản hỗ trợ có thể vào **PivotTable Analyze → Insert Slicer**, rồi chọn trường.

**Timeline** hỗ trợ lọc các trường **ngày thực sự** trong những cấu hình PivotTable phù hợp. Nếu cột Thang chỉ là chuỗi **"2026-11"**, không thể giả định nó dùng được như một Date trong Timeline; nên dùng **NgayBan kiểu Date** hoặc thiết kế model thời gian phù hợp.

Những điều cần kiểm tra:

- Slicer đang kết nối **đúng PivotTable** nào? Nếu nhiều PivotTable dùng chung nguồn/cache phù hợp, có thể sử dụng **Report Connections** để đồng bộ theo thiết lập được hỗ trợ.
- Các bộ lọc **có thể được đặt lại** rõ ràng không?
- Người dùng có thấy **tất cả lựa chọn đang áp dụng**, kể cả khi Slicer nằm ngoài màn hình không?
- Người dùng có thể thao tác bằng phương thức phù hợp như bàn phím không?
- Phân quyền dữ liệu có được thực thi ở **nguồn hoặc model** không? **Slicer không phải cơ chế bảo mật**.

### 10.4. Bộ lọc không làm thay đổi ý nghĩa KPI

Tiền bán của **WEB, tháng 11** là **1.520.000 VND**. Tiền bán của **mọi kênh, tháng 11** là **2.350.000 VND**. Hai số khác nhau do **phạm vi lọc**, không có nghĩa công thức tổng tiền bị sai.

Dashboard dùng PivotTable nên hiển thị trạng thái như: **“Tháng: 11/2026 · Vùng: Tất cả · Kênh: WEB”**, thay vì chỉ đặt thẻ **“Doanh số: 1.520.000”** không cho biết đây không phải toàn doanh nghiệp.

## 11. Nhóm thời gian và nhiều cấp phân tích

### 11.1. Dùng cột tháng có sẵn

Với mã **Thang = YYYY-MM**, mỗi tháng là một nhãn dễ đọc, sắp xếp từ điển cũng theo thứ tự thời gian nếu mã được lưu thống nhất và có đủ năm-tháng. Đây là một lựa chọn đơn giản cho thực hành.

### 11.2. Group theo ngày thực

Nếu dùng trường **NgayBan** kiểu Date, một số phiên bản Excel cho phép **nhấp phải vào ngày trong PivotTable → Group**, rồi chọn **Months** cùng **Years**. Khi phân tích nhiều năm, **phải bao gồm Years hoặc trường năm tương đương**: chỉ Group theo Months có thể gộp **tháng 11/2025** và **tháng 11/2026** vào cùng nhóm “November”.

Nếu tùy chọn Group bị lỗi hoặc bị vô hiệu hóa, kiểm tra **ô ngày trống, ngày lưu dạng text, giá trị lỗi** và loại nguồn PivotTable (Data Model/OLAP có thể hoạt động khác). Không sửa nhãn tháng thủ công để làm bảng trông đúng.

### 11.3. Rows nhiều cấp

Ví dụ:

- **Rows:** Thang → Vung.
- **Columns:** Kenh.
- **Values:** Sum of TienBanVND.
- **Filters:** để trống.

Bố cục này giúp trả lời “mỗi tháng, từng vùng chia doanh số theo kênh thế nào?”, nhưng sẽ dài và có nhiều subtotal. Nếu câu hỏi chỉ cần hai tháng và hai kênh, bố cục **Thang × Kenh** ở mục 7.1 dễ sử dụng hơn.

**Nguyên tắc tiết kiệm:** số chiều trong PivotTable nên đủ để trả lời câu hỏi, không nên thêm trường chỉ vì nó có trong nguồn.

## 12. Từ PivotTable đến PivotChart

**PivotChart** trực quan hóa kết quả tổng hợp của PivotTable. Nó cũng chịu ảnh hưởng của **các trường, phép tính và bộ lọc được liên kết**; việc chọn biểu đồ không thay thế kiểm tra KPI.

### 12.1. Ví dụ: so sánh hai kênh qua các tháng

Từ PivotTable tháng × kênh ở mục 7.1:

1. Chọn một ô trong PivotTable.
2. Chọn **PivotTable Analyze → PivotChart** hoặc thao tác chèn PivotChart tương ứng.
3. Chọn **Clustered Column** nếu muốn đặt WEB và POS cạnh nhau theo từng tháng.
4. Đặt tiêu đề **“Tiền bán theo kênh – tháng 10 và 11/2026”**; trục giá trị ghi **VND**.
5. Kiểm tra các nhóm trên trục và các chuỗi trong chú giải đúng như bảng số.

Sơ đồ liên hệ trường:

| PivotTable | Vai trò tương đương trong PivotChart | Ví dụ |
|---|---|---|
| **Rows** | **Axis (Categories)**, tùy bố cục biểu đồ | **Thang** trên trục ngang. |
| **Columns** | **Legend (Series)**, tùy bố cục | **WEB, POS** là hai chuỗi. |
| **Values** | **Values** của biểu đồ | Tổng **TienBanVND**. |
| **Filters** | **Report Filters** hoặc các điều khiển lọc liên quan | Vung = tất cả. |

Ánh xạ Axis/Legend có thể được thay đổi tùy cách người dùng bố trí PivotChart và phiên bản Excel. Điều cần giữ là **nhãn tháng, các chuỗi kênh, phép cộng tiền và phạm vi** được hiển thị đúng.

### 12.2. Một biểu đồ không thay thế bảng số

Biểu đồ cột giúp người xem thấy WEB tháng 11 lớn hơn tháng 10, nhưng nếu cần kiểm toán các con số, nên giữ **PivotTable tương ứng hoặc bảng dữ liệu có thể truy xuất**. Cung cấp tên nhóm và đơn vị rõ, không chỉ phân biệt chuỗi bằng hai màu. Với biểu đồ cột dùng chiều dài, trục giá trị thường nên bắt đầu từ **0** để tránh khuếch đại khác biệt.

Nếu dùng Slicer hoặc thay bộ lọc ở PivotTable liên kết, **kiểm tra lại PivotChart**: tiêu đề, phạm vi lọc, chuỗi hiện ra và đơn vị cần phản ánh trạng thái mới. Không giữ nguyên tiêu đề “Tất cả kênh” khi đang chỉ xem WEB.

## 13. Kiểm tra dữ liệu và làm mới PivotTable

### 13.1. Đối soát tổng trước khi công bố

Trong cùng Excel Table, đặt các công thức kiểm tra **ngoài vùng PivotTable**:

~~~excel
=SUM(tblBanHang[TienBanVND])

=SUMIFS(
    tblBanHang[TienBanVND],
    tblBanHang[Thang],
    "2026-11"
)

=SUMIFS(
    tblBanHang[TienBanVND],
    tblBanHang[Thang],
    "2026-11",
    tblBanHang[Vung],
    "Nam",
    tblBanHang[Kenh],
    "WEB"
)
~~~

Kết quả tương ứng phải là **3.540.000**, **2.350.000**, và **800.000 VND**. Nếu PivotTable không khớp, lần lượt kiểm tra **nguồn, refresh, bộ lọc, phép Sum/Count, kiểu dữ liệu và trạng thái nhóm bị ẩn**.

Trong Excel, các dấu phân cách đối số hàm có thể là **dấu phẩy (,)** hoặc **dấu chấm phẩy (;)** tùy thiết lập vùng. Công thức minh họa dùng dấu phẩy. Trường tiền phải là số thực sự, không phải văn bản có hậu tố “VND”.

### 13.2. Vì sao PivotTable có thể chưa cập nhật?

Giả sử bảng nguồn được thêm dòng mới, nhưng PivotTable vẫn hiển thị tổng cũ. Có thể vì:

- Dòng mới nằm **ngoài tblBanHang**, nên không thuộc nguồn PivotTable.
- Table đã mở rộng nhưng PivotTable **chưa Refresh**.
- Dòng mới có mã tháng hoặc kênh không khớp quy tắc lọc hiện tại.
- Cột TienBanVND được nhập dạng **text** nên phép cộng không phản ánh đúng.
- Bộ lọc đã ẩn giá trị/kỳ mới, hoặc danh sách mục lọc vẫn dùng trạng thái cache cần kiểm tra sau refresh.

Thao tác thông dụng là **nhấp phải PivotTable → Refresh** hoặc **Data → Refresh All**, rồi kiểm tra lại nguồn, các kết quả tổng và PivotChart. Tự động refresh khi mở tệp hoặc theo lịch **phụ thuộc cấu hình**, không nên mặc định có sẵn.

### 13.3. Những kiểm tra dữ liệu nên chạy định kỳ

| Kiểm tra | Lý do | Cách xác minh |
|---|---|---|
| **MaDong duy nhất** | Dòng giao dịch bị nạp lặp có thể nhân tiền. | COUNTIF theo khóa dòng hoặc kiểm tra nguồn. |
| **MaDon và grain** | Count mã đơn trên bảng dòng hàng khác Distinct Count đơn. | So với số đơn đã khử trùng ở nguồn. |
| **TienBanVND là số** | Text có thể làm PivotTable mặc định Count hoặc mất tiền ở Sum. | Kiểm tra kiểu số, ô lỗi, tổng SUMIFS. |
| **Thang/NgayBan hợp lệ** | Có thể phân sai kỳ, gộp lẫn năm hoặc tạo nhóm (blank). | Kiểm tra trường ngày, mã YYYY-MM và timezone nguồn. |
| **Vung/Kenh chuẩn hóa** | “WEB”, “WEB ” hoặc mã trống tạo nhóm không mong muốn. | Duyệt giá trị phân biệt và ánh xạ mã chuẩn. |
| **Lần refresh** | PivotTable có thể dùng ảnh chụp dữ liệu cũ. | Ghi thời gian nguồn, Pivot refresh và bản báo cáo. |
| **Tổng sau nhóm/lọc** | Bộ lọc hoặc phép tổng sai có thể gây hiểu nhầm. | So tổng nhóm với bảng nguồn ở đúng cùng tập. |

**Đừng giải quyết chênh lệch bằng cách sửa thủ công số trong PivotTable.** Nên sửa nguồn, cách tính, mối quan hệ hoặc ngữ cảnh lọc rồi Refresh và đối soát lại.

## 14. Các sai lầm thường gặp khi phân bổ trường

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Kéo **TienBanVND** vào Rows thay vì Values | Mỗi số tiền có thể thành một nhãn nhóm, không tạo tổng doanh số mong muốn. | Đưa tiền vào **Values → Sum**. |
| Đưa **MaDon** vào Values và dùng Count rồi gọi là số đơn | Một đơn nhiều dòng bị đếm nhiều lần. | Dùng **Distinct Count** khi được hỗ trợ, hoặc bảng một dòng/đơn. |
| Đặt hàng trăm mã sản phẩm ở Columns | Bảng rất rộng, khó so sánh. | Đặt MaSP ở Rows, sắp xếp theo giá trị, chọn nhóm cần xem. |
| Dùng **Average of TienBanVND** làm AOV | Trung bình trên dòng hàng khác bình quân trên đơn. | Lấy tổng tiền chia số đơn phân biệt. |
| So tỷ trọng nhưng không xác định mẫu số | Nhầm % Row Total với % Column Total hoặc % Grand Total. | Ghi rõ “trong vùng”, “trong kênh” hay “trong toàn kỳ”. |
| Để Filters = WEB nhưng tiêu đề ghi mọi kênh | Người xem tưởng số một kênh là số toàn công ty. | Hiển thị điều kiện lọc hiện hành. |
| Chỉ Group theo Months, bỏ Years | Gộp tháng cùng tên của nhiều năm. | Nhóm Years + Months hoặc dùng YYYY-MM chuẩn. |
| Thêm dòng nguồn nhưng không Refresh | PivotTable/PivotChart còn số cũ. | Kiểm tra Table nguồn, Refresh rồi đối soát. |
| Copy cả Subtotal lẫn Grand Total sang công thức cộng | Tính lặp số đã tổng hợp. | Chọn đúng cấp tổng hợp và một nguồn số liệu duy nhất. |
| Đưa tiền nhiều loại hoặc trạng thái không tương thích vào cùng Sum | Tổng không có ý nghĩa kinh doanh. | Chuẩn hóa tiền tệ, trạng thái và kỳ trước khi tính. |
| Nhầm lọc Excel Table nguồn với lọc PivotTable | Hiểu sai phạm vi dữ liệu Pivot đang hiển thị. | Dùng bộ lọc của Pivot và kiểm tra tổng nguồn. |

## 15. Bài thực hành: thay đổi bố cục theo yêu cầu

Sử dụng **15 dòng và các giả định của tblBanHang ở mục 3**, chưa thêm dòng nào khác. Người học tạo các PivotTable trên sheet riêng, rồi tự đối chiếu với bảng đáp án bên dưới.

### Yêu cầu

1. **Yêu cầu A:** Tạo PivotTable trả lời “Tháng 11, từng vùng có bao nhiêu tiền bán theo WEB và POS?”. Ghi đúng **Rows, Columns, Values, Filters** và tính **Grand Total**.
2. **Yêu cầu B:** Đổi bố cục để so tiền bán của **WEB và POS giữa tháng 10 và tháng 11** trên mọi vùng. Tính tiền bán của từng kênh trong mỗi tháng và tổng hai tháng.
3. **Yêu cầu C:** Với tháng 11, tính **tỷ trọng WEB trong tổng tiền của vùng Nam**, **tỷ trọng Nam trong tổng WEB** và **tỷ trọng ô Nam × WEB trong toàn tháng**. Nêu các tùy chọn **Show Values As** cần dùng.
4. **Yêu cầu D:** Tính **số dòng hàng**, **số đơn phân biệt**, **số lượng chiếc** và **tiền bán bình quân/đơn** tháng 11. Vì sao Count of MaDon không đúng số đơn?
5. **Yêu cầu E:** Lập PivotTable theo **MaSP**, lọc tháng 11, sắp xếp tiền bán giảm dần và xác định sản phẩm có giá trị cao nhất.
6. **Yêu cầu F:** Trả lời “riêng vùng Bắc trong tháng 10, tiền bán WEB và POS là bao nhiêu?”. Đề xuất cách đặt trường hoặc bộ lọc để trả lời nhanh mà không làm thay đổi công thức KPI.
7. **Yêu cầu G – dữ liệu mới:** Thêm một dòng **L16 / O208 / 15/11/2026 / 2026-11 / Trung / WEB / P04 / SoLuong 1 / TienBanVND 100.000** vào **trong Table nguồn**, sau đó Refresh. Dự đoán **tiền bán tháng 11 toàn công ty**, **Trung × WEB**, **tổng Trung tháng 11**, **tổng WEB tháng 11**, **số dòng và số đơn phân biệt tháng 11**.

### Đáp án tự đối chiếu

**1. Yêu cầu A – bố cục:**

- **Rows:** Vung; **Columns:** Kenh; **Values:** Sum of TienBanVND; **Filters:** Thang = 2026-11.
- Bắc: WEB **400.000**, POS **300.000**, tổng **700.000**.
- Trung: WEB **320.000**, POS **250.000**, tổng **570.000**.
- Nam: WEB **800.000**, POS **280.000**, tổng **1.080.000**.
- **Grand Total tháng 11: 2.350.000 VND**.

**2. Yêu cầu B – bố cục:**

- **Rows:** Thang; **Columns:** Kenh; **Values:** Sum of TienBanVND; **Filters:** Vung = All/để trống.
- Tháng 10: WEB **650.000**, POS **540.000**, tổng **1.190.000**.
- Tháng 11: WEB **1.520.000**, POS **830.000**, tổng **2.350.000**.
- Hai tháng: WEB **2.170.000**, POS **1.370.000**, tổng **3.540.000 VND**.

**3. Yêu cầu C – các mẫu số:**

| Câu hỏi | Phép tính | Show Values As |
|---|---|---|
| WEB chiếm bao nhiêu **trong Nam**? | 800.000 / 1.080.000 ≈ **74,07%** | **% of Row Total** |
| Nam chiếm bao nhiêu **trong WEB**? | 800.000 / 1.520.000 ≈ **52,63%** | **% of Column Total** |
| Nam × WEB chiếm bao nhiêu **toàn tháng**? | 800.000 / 2.350.000 ≈ **34,04%** | **% of Grand Total** |

**4. Yêu cầu D – độ hạt:**

- **9 dòng** theo Count of MaDong.
- **7 đơn phân biệt** theo Distinct Count of MaDon hoặc bảng đơn đã khử trùng.
- **12 chiếc** theo Sum of SoLuong.
- Tiền bán bình quân trên đơn = **2.350.000 / 7 ≈ 335.714,29 VND/đơn**.
- Count of MaDon ra **9** vì O201/O207 mỗi mã xuất hiện trên **hai dòng sản phẩm**; Count không phải Distinct Count.

**5. Yêu cầu E:** Rows = MaSP; Values = Sum of TienBanVND; Filters = Thang: 2026-11. Sắp xếp giảm dần: **P03 950.000**, **P01 780.000**, **P02 620.000 VND**. **P03** đứng đầu.

**6. Yêu cầu F:** Có thể đặt **Rows = Kenh**, **Values = Sum of TienBanVND**, **Filters = Thang: 2026-10 và Vung: Bắc**, hoặc giữ Kenh ở Columns. Kết quả **WEB 350.000 VND** (L01+L02), **POS 300.000 VND** (L03), **tổng Bắc tháng 10 = 650.000 VND**.

**7. Yêu cầu G – sau khi thêm L16:**

| Chỉ số / ô kết quả | Trước thêm | Sau thêm và Refresh |
|---|---:|---:|
| Tháng 11, mọi vùng/kênh | 2.350.000 | **2.450.000 VND** |
| Trung × WEB tháng 11 | 320.000 | **420.000 VND** |
| Trung, mọi kênh tháng 11 | 570.000 | **670.000 VND** |
| WEB, mọi vùng tháng 11 | 1.520.000 | **1.620.000 VND** |
| Số dòng hàng tháng 11 | 9 | **10** |
| Số đơn phân biệt tháng 11 | 7 | **8** |
| Tổng cả hai tháng | 3.540.000 | **3.640.000 VND** |

Nếu sau khi nhập L16 mà PivotTable vẫn trả giá trị cũ, kiểm tra dòng **đã thuộc tblBanHang**, trường tiền là số, **Thang = 2026-11**, bộ lọc và thao tác **Refresh**. Không sửa trực tiếp Grand Total để ép khớp.

## 16. Checklist trước khi dùng PivotTable/PivotChart làm báo cáo BI

- [ ] Câu hỏi kinh doanh đã được viết thành **đại lượng, chiều so sánh và phạm vi lọc**.
- [ ] Dữ liệu nguồn có **độ hạt, khóa dòng, kiểu ngày/số và đơn vị đo** rõ ràng.
- [ ] PivotTable dùng **đúng Excel Table** và đủ các dòng thuộc phạm vi KPI.
- [ ] Trường **Rows/Columns** phản ánh chiều muốn so sánh, không tạo quá nhiều cột khó đọc.
- [ ] Trường **Values** dùng **Sum, Count, Distinct Count, Average** đúng định nghĩa.
- [ ] Không dùng Count of MaDon làm **số đơn phân biệt** trên bảng dòng hàng.
- [ ] Filters/Slicers/Timeline thể hiện **đúng tháng, vùng, kênh và trạng thái người dùng đang chọn**.
- [ ] Phần trăm dùng đúng **% Row Total / % Column Total / % Grand Total**, ghi rõ mẫu số.
- [ ] Tiền và số lượng được định dạng theo đơn vị; phần trăm không bị hiểu thành tiền.
- [ ] Các nhóm theo tháng không gộp dữ liệu của nhiều **năm** ngoài chủ đích.
- [ ] Phân biệt **chi tiết, Subtotal và Grand Total** khi đọc hoặc xuất dữ liệu.
- [ ] PivotChart có tiêu đề, tên chuỗi, nhãn trục, đơn vị và bảng số tương đương.
- [ ] Sau khi thêm/sửa dữ liệu, đã **Refresh** PivotTable/PivotChart và kiểm tra mốc cập nhật.
- [ ] Tổng sau lọc được **đối soát với SUM/SUMIFS hoặc nguồn chuẩn trên đúng cùng tập**.
- [ ] Khi có dữ liệu thiếu, lỗi nguồn hoặc hạn chế phân quyền, báo cáo hiển thị phạm vi và cảnh báo phù hợp thay vì ngầm coi là số 0.

**Kết luận:** Phân bổ trường vào **Rows, Columns, Values và Filters** là bước biến một bảng giao dịch thành những góc nhìn phục vụ quyết định. Khi xác định rõ câu hỏi, chọn đúng phép tổng hợp, hiểu tác động của các bộ lọc và giữ kết quả có thể đối soát, người làm BI có thể dùng cùng một nguồn để trả lời **ai bán nhiều nhất, kênh nào tăng, tỷ trọng nằm ở đâu và số đơn thực sự là bao nhiêu** mà không thay đổi tùy tiện ý nghĩa KPI.
