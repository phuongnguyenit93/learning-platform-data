# Kiểm tra chế độ tính toán và kết quả sau khi mở lại workbook

## 1. Vì sao workbook vừa mở vẫn có thể cho số liệu sai?

Một workbook Excel có thể chứa công thức đúng về cú pháp nhưng giá trị hiển thị **chưa được tính lại**. Người quản lý mở báo cáo, thấy doanh thu, tỷ lệ hoàn thành và biểu đồ đều hiện số bình thường rồi sử dụng chúng để quyết định. Vấn đề là những con số đó có thể là **kết quả được lưu từ lần tính trước**, không phản ánh dữ liệu hoặc tham số hiện tại.

Những tình huống điển hình:

- File được lưu khi chế độ tính toán là **Manual**. Đầu vào đã đổi nhưng công thức chưa được tính lại.
- Người dùng mở workbook khác trước đó làm **chế độ tính toán của phiên Excel desktop** chuyển sang Manual.
- Người dùng bấm **F9** thấy công thức thay đổi nhưng **PivotTable** vẫn sử dụng dữ liệu cache chưa Refresh.
- **Power Query** hoặc kết nối ngoài không truy cập được nguồn mới; công thức vẫn tính đúng trên dữ liệu cũ.
- Kết quả dùng `TODAY()`, `NOW()` hoặc `RAND()` thay đổi khi mở lại, dù giao dịch nguồn không đổi.
- Workbook được chỉnh bằng công cụ có thể ghi công thức nhưng **không thực thi bộ máy tính Excel**, dẫn đến giá trị lưu kèm công thức (*cached result*) không hợp lệ.
- Một liên kết ngoài sử dụng phiên bản dữ liệu khác hoặc không được quyền cập nhật.
- File có vòng tham chiếu, lỗi `#REF!`, `#NAME?`, `#VALUE!`, `#DIV/0!` hay lỗi phép tính khác.

**Mở được workbook không đồng nghĩa số đã chính xác, đầy đủ và mới nhất.** Kiểm toán cần xác minh cùng lúc **chế độ tính, việc tính lại, phiên bản dữ liệu, trạng thái Refresh, đối soát độc lập và kết quả sau Save–Close–Open**.

Bài thuộc chương **Kiểm toán bảng tính** của module **BUSINESS_INTELLIGENCE**, phục vụ việc chuẩn hóa chỉ số, kiểm tra số liệu, mô hình hóa và tổ chức cập nhật báo cáo bằng **Excel**, với cách tư duy có thể chuyển sang **Power BI, Tableau hoặc Looker**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **Automatic, Manual và Automatic Except for Data Tables** và nêu rủi ro của từng chế độ.
2. Kiểm tra chế độ tính khi **nhiều workbook cùng mở** trong phiên Excel desktop.
3. Phân biệt **Recalculate, Refresh Power Query, Refresh Data Model/PivotTable và Save**.
4. Sử dụng có mục đích các lệnh **F9, Shift+F9, Ctrl+Alt+F9, Ctrl+Alt+Shift+F9**.
5. Thiết lập bộ **control totals và KPI chuẩn độc lập** để nhận biết giá trị hiển thị cũ.
6. Kiểm tra, ghi bằng chứng và đối chiếu **trước sửa dữ liệu, sau tính lại, sau lưu và sau mở lại**.
7. Nhận diện external links, hàm volatile, vòng tham chiếu, cached results và lỗi công thức.
8. Viết kết luận kiểm toán **PASS/FAIL/BLOCKED**, bài tập có đáp án và tiêu chí công bố workbook.

## 2. Sáu hoạt động thường bị gọi chung là “cập nhật Excel”

| Thao tác | Điều gì xảy ra? | Điều gì KHÔNG được đảm bảo? |
|---|---|---|
| **Sửa dữ liệu ô** | Giá trị đầu vào thay đổi. | Tất cả ô công thức phụ thuộc đã được tính lại. |
| **Recalculate** | Excel tính lại các công thức theo phạm vi và chế độ. | Nguồn ngoài hoặc Pivot cache đã mới. |
| **Refresh Power Query/connection** | Truy vấn nguồn, biến đổi và nạp dữ liệu mới khi thành công. | Tất cả PivotTable và công thức downstream đã hoàn tất cùng phiên bản. |
| **Refresh PivotTable/Data Model** | Cập nhật dữ liệu dùng cho tổng hợp và measure. | Mọi kết nối nguồn đã được truy cập thành công hay kỳ đã chốt. |
| **Save** | Lưu dữ liệu, công thức, metadata và các kết quả đã tính/lưu kèm theo trạng thái. | Số đúng nghĩa nghiệp vụ, nguồn đầy đủ hoặc đã Refresh. |
| **Close–Open** | Nạp lại file; có thể kích hoạt tính/Refresh tùy cài đặt. | Mọi cached result cũ tự sửa đúng và tất cả nguồn được phép cập nhật. |

Một workbook có thể đồng thời ở trạng thái:

~~~text
Source cutoff:             Dữ liệu đến hết hôm qua
Power Query:               Chưa refresh
Excel formulas:            Đã tính lại trên bảng cũ
PivotTable cache:          Chưa refresh
Workbook:                  Đã lưu
Dashboard:                 Có số, nhưng không phải số chốt mới nhất
~~~

Bởi vậy, **công thức tính thành công** chỉ là một trong nhiều điều kiện để số liệu đủ tin cậy cho ra quyết định.

## 3. Ba chế độ tính toán của Excel

### 3.1. Automatic — tính toán tự động

Trong chế độ **Automatic**, Excel tự động tính lại những công thức phụ thuộc khi giá trị, công thức hay tên tham chiếu liên quan bị thay đổi. Excel dùng cơ chế **smart recalculation** để theo dõi chuỗi phụ thuộc và giảm tính toán không cần thiết.

Ví dụ:

~~~excel
A1: 100
A2: 200
A3: =SUM(A1:A2)
~~~

A3 ban đầu là **300**. Khi thay A1 thành **150**, A3 thông thường cập nhật thành **350**.

Automatic thích hợp cho phần lớn workbook BI mà người dùng cần xem kết quả khi đổi tham số. Tuy nhiên, **Automatic không tự chứng minh Power Query/PivotTable đã tải dữ liệu mới**.

### 3.2. Manual — tính lại theo lệnh hoặc sự kiện phù hợp

Ở chế độ **Manual**, ô đầu vào có thể đổi mà các công thức phụ thuộc chưa được tính lại:

~~~text
Trước thay đổi: A1=100, A2=200, A3=300.
Sau khi đổi A1=150, nếu chưa tính lại:
    A1=150, A2=200, A3 có thể vẫn hiện 300.
Sau F9 khi tính thành công:
    A3=350.
~~~

Manual có thể hữu ích trong workbook lớn, nhưng phải có **quy trình tính lại trước khi dùng số liệu chính thức**. Một số thao tác hoặc cài đặt lưu có thể làm Excel tính lại dù mode là Manual. Trong kiểm toán, **ghi kết quả thực sự quan sát được** thay vì khẳng định mọi workbook Manual luôn giữ số cũ cho đến F9.

### 3.3. Automatic Except for Data Tables

Ở chế độ **Automatic Except for Data Tables**, các công thức thông thường vẫn được tự tính lại, nhưng các **What-If Analysis Data Tables** không tự tính như ở Automatic đầy đủ; có thể cần F9 hoặc cơ chế tính thủ công tương đương.

**Điểm rất dễ nhầm:** *Data Table* trong tùy chọn này là tính năng **What-If Analysis → Data Table** (bảng phân tích một hoặc hai biến), **không phải Excel Table tạo bằng Ctrl+T**. Không chọn chế độ này vì muốn tắt công thức của một Table dữ liệu dạng hàng/cột.

### 3.4. Bảng so sánh

| Chế độ | Khi thay dữ liệu ảnh hưởng tới công thức | Phù hợp khi | Rủi ro |
|---|---|---|---|
| **Automatic** | Tự tính lại các công thức liên quan. | Báo cáo tương tác và workbook thông thường. | Có thể tính trên nguồn/cache cũ. |
| **Manual** | Công thức có thể chưa cập nhật cho đến khi được yêu cầu tính lại. | Workbook nặng, quy trình có kiểm soát. | Người dùng đọc/công bố giá trị stale. |
| **Automatic Except Data Tables** | Công thức thường tự tính; What-If Data Tables xử lý riêng. | Data Tables tính giả định tốn tài nguyên. | Kịch bản giả định không khớp kết quả công thức mới. |

Chế độ tính chỉ điều khiển **khi nào công thức được thực thi**. Nó không quyết định định nghĩa doanh thu, đơn vị, kỳ chốt và tính hợp lệ của nguồn.

## 4. Excel desktop: chế độ tính có thể ảnh hưởng nhiều workbook

Trong **Excel desktop**, tùy chọn tính toán có phạm vi **ứng dụng/phiên đang mở** và có thể ảnh hưởng tất cả workbook đang mở. Một workbook khác được mở trước có thể làm chế độ hiện tại không giống kỳ vọng.

### 4.1. Tình huống

1. Người dùng mở workbook `KeHoach_Nang.xlsx` ở chế độ Manual.
2. Sau đó mở `DoanhThu_Thang.xlsx` trong **cùng phiên Excel**.
3. Người dùng sửa số đầu vào nhưng ô KPI trong workbook doanh thu không đổi ngay.
4. Họ tưởng công thức SUMIFS sai, trong khi nguyên nhân đầu tiên cần kiểm tra là **Calculation Options**.

Quy trình điều tra phải ghi lại **trạng thái phiên gây lỗi** trước khi sửa. Nếu lập tức chuyển Automatic, bằng chứng ban đầu có thể bị mất.

### 4.2. Kiểm tra cô lập

1. Ghi chế độ và các workbook đang mở **trong phiên gặp lỗi**.
2. Sao lưu bản cần kiểm tra; xử lý việc lưu của các workbook khác đúng quy trình.
3. Đóng workbook không liên quan và mở **một phiên Excel desktop mới**.
4. Mở **file cần kiểm toán đầu tiên** trong phiên mới.
5. Quan sát chế độ tại **Formulas → Calculation Options**.
6. Ghi phiên bản Excel, hệ điều hành, thời điểm, tên file và các cảnh báo liên kết ngoài.
7. So sánh kết quả trước và sau tính lại có kiểm soát.

Không suy rằng **mỗi workbook mở song song có một chế độ tính hoàn toàn độc lập** trong Excel desktop.

### 4.3. Khác biệt Excel for the web

Trong **Excel for the web**, tùy chọn tính có thể ảnh hưởng **workbook hiện tại**, không phải toàn bộ workbook đang mở ở các tab web khác. Tên lệnh, cách xử lý tính lại và khả năng hỗ trợ có thể khác theo phiên bản. Ghi **nền tảng và phiên bản** khi so số giữa desktop, web và ứng dụng khác.

## 5. Kiểm tra Calculation Options và tính trước khi lưu

Trong Excel desktop Windows thông dụng:

1. Chọn tab **Formulas**.
2. Mở **Calculation Options**.
3. Ghi lựa chọn **Automatic / Automatic Except for Data Tables / Manual**.
4. Có thể kiểm tra thêm **File → Options → Formulas → Calculation options**.
5. Với Manual, ghi lựa chọn **Recalculate workbook before saving** nếu giao diện hỗ trợ.

Trong nhiều phiên bản, khi chọn Manual, Excel có thể tự chọn mục **Recalculate workbook before saving**. Điều này dẫn tới hai lưu ý:

- Không khẳng định chắc chắn “Save một file Manual không bao giờ tính lại”.
- Không coi Save là bảo đảm dữ liệu ngoài, Pivot cache hoặc định nghĩa KPI đã được kiểm tra.

**Thực hành kiểm toán:** ghi trạng thái trước khi đổi, không Save đè bản nguồn nếu chưa đánh giá ảnh hưởng. Việc đổi chế độ trong phiên Excel desktop có nhiều workbook có thể tác động các file khác.

## 6. Các lệnh tính lại: F9 và những tổ hợp cần phân biệt

| Lệnh trên Excel desktop | Ý nghĩa điển hình | Khi dùng |
|---|---|---|
| **F9** / **Calculate Now** | Tính những ô được đánh dấu cần tính trong các workbook đang mở. | Sau khi thay đầu vào ở Manual. |
| **Shift+F9** / **Calculate Sheet** | Tính các ô cần tính trong sheet đang hoạt động. | Khoanh vùng kiểm tra một worksheet. |
| **Ctrl+Alt+F9** | Ép tính **toàn bộ công thức** trong các workbook đang mở, kể cả ô chưa đánh dấu dirty. | Nghi ngờ kết quả/cached formula không được tính đầy đủ. |
| **Ctrl+Alt+Shift+F9** | Xây dựng lại **dependency tree/calculation chain** rồi ép tính toàn bộ. | Điều tra lỗi phụ thuộc hoặc sau thay cấu trúc phức tạp. |

Tổ hợp cuối cũng có thể được ghi **Ctrl+Shift+Alt+F9**. Trên một số laptop cần **Fn** để gửi phím F9; nếu không tiện dùng phím tắt, chọn nút tương ứng trên tab **Formulas**.

### 6.1. Smart recalculation khác full recalculation

Excel thường đánh dấu những ô bị ảnh hưởng (*dirty*) khi dữ liệu phụ thuộc đổi. Vì thế:

- **F9** thường tính các ô cần tính.
- **Ctrl+Alt+F9** ép tính mọi công thức.
- **Ctrl+Alt+Shift+F9** còn xây dựng lại cấu trúc phụ thuộc.

Không dùng lệnh nặng nhất mỗi khi sửa một giá trị nhỏ: workbook lớn, hàm volatile hoặc UDF có thể làm thao tác chậm và tạo tác dụng ngoài dự kiến. Trong điều tra lỗi khó tái hiện, full calculation là một **phép kiểm tra có kiểm soát**, không phải “nút sửa mọi lỗi”.

### 6.2. F9 không phải Refresh

Dù bấm F9 nhiều lần, nó **không bảo đảm**:

- Power Query đã lấy dữ liệu mới từ nguồn.
- PivotTable đã nạp dữ liệu mới vào cache.
- Kết nối ngoài được cấp quyền và Refresh thành công.
- Mục tiêu cùng phiên bản với doanh thu.
- Tháng/cửa hàng thiếu dữ liệu đã được xác minh là có doanh thu bằng 0.

## 7. Phép kiểm thử nhỏ: tự động và Manual

Trước khi đụng báo cáo quan trọng, tạo **sheet thử nghiệm trong bản sao**, không dùng số thật:

| Ô | Ban đầu | Sau khi sửa A1 |
|---|---:|---:|
| A1 | 100 | 150 |
| A2 | 200 | 200 |
| A3 = `SUM(A1:A2)` | **300** | **350 sau khi tính lại** |

Các bước:

1. Ghi Calculation Options.
2. Đặt thử Manual trong phiên kiểm soát.
3. Đổi A1 từ **100 → 150**.
4. Ghi A3 **trước F9**, không đoán trước giá trị.
5. Bấm F9 hoặc Calculate Now; A3 phải thành **350**.
6. Trả A1 về 100, tính lại; A3 phải thành **300**.
7. Không để chế độ và dữ liệu thử làm thay đổi file khác.

Nếu A3 vẫn không đúng sau F9, kiểm tra liệu A3 là công thức hay **chuỗi text**, dấu phân cách hàm, tham chiếu, vòng lặp hoặc lỗi ứng dụng.

**Giới hạn:** phép thử này chỉ xác minh một công thức đơn giản. Nó chưa kiểm tra dữ liệu ngoài, PivotTable, phiên bản mục tiêu và các hàm phức tạp.

## 8. Tình huống xuyên suốt: workbook doanh thu hai cửa hàng

Giả sử workbook `Audit_DoanhThu.xlsx` gồm bốn sheet:

- **Data:** đơn hàng.
- **Goals:** mục tiêu cửa hàng–tháng.
- **Calc:** công thức tính KPI.
- **Audit:** số chuẩn và nhật ký đối chiếu.

Dữ liệu **giả định**, các kỳ tháng 10–11/2026 đã được xác nhận hoàn chỉnh để phục vụ bài tập. Tiền là **VND**. Một dòng trong Data là **một đơn hiện hành**, `MaDon` duy nhất. Chỉ trạng thái `PAID` được tính vào doanh thu thuần vận hành của ví dụ.

### 8.1. Data tại A1:E9

| Hàng | A: MaDon | B: MaCH | C: Ky | D: GiaTriVND | E: TrangThai |
|---:|---|---|---|---:|---|
| 2 | O101 | HN | 2026-10 | 1.200.000 | PAID |
| 3 | O102 | HN | 2026-10 | 800.000 | PAID |
| 4 | O103 | DN | 2026-10 | 900.000 | PAID |
| 5 | O104 | DN | 2026-10 | 600.000 | PAID |
| 6 | O105 | HN | 2026-11 | 1.500.000 | PAID |
| 7 | O106 | DN | 2026-11 | 700.000 | PAID |
| 8 | O107 | HN | 2026-11 | 400.000 | PENDING |
| 9 | O108 | DN | 2026-11 | 1.000.000 | CANCELLED |

Trong Excel, các ô C2:C5 chứa **ngày đầu tháng kiểu Excel Date: 01/10/2026**; C6:C9 chứa **01/11/2026**. Chỉ **định dạng hiển thị** là `yyyy-mm`. Không trộn text `"2026-10"` với Date nếu công thức tra tháng so theo ngày.

### 8.2. Goals tại A1:C5

| Hàng | A: MaCH | B: Ky | C: MucTieuVND |
|---:|---|---|---:|
| 2 | HN | 2026-10 | 2.200.000 |
| 3 | DN | 2026-10 | 1.600.000 |
| 4 | HN | 2026-11 | 1.600.000 |
| 5 | DN | 2026-11 | 900.000 |

Quy ước: mỗi cửa hàng–tháng có **một mục tiêu** thuộc phiên bản kế hoạch đã duyệt. Goals!B2:B5 chứa **ngày đầu tháng Date**, tương thích với Data!C2:C9.

### 8.3. Baseline tính độc lập

| Kỳ | Doanh thu PAID | Mục tiêu | Gap actual − target | Mức đạt |
|---|---:|---:|---:|---:|
| **10/2026** | **3.500.000** | **3.800.000** | **−300.000** | **92,11%** |
| **11/2026** | **2.200.000** | **2.500.000** | **−300.000** | **88,00%** |
| **Tổng** | **5.700.000** | **6.300.000** | **−600.000** | **90,48%** |

~~~text
Tháng 10 PAID:
1.200.000 + 800.000 + 900.000 + 600.000 = 3.500.000 VND

Tháng 11 PAID:
1.500.000 + 700.000 = 2.200.000 VND

Tổng PAID = 3.500.000 + 2.200.000 = 5.700.000 VND
Tổng mọi trạng thái (KHÔNG phải doanh thu PAID):
5.700.000 + 400.000 + 1.000.000 = 7.100.000 VND

Mục tiêu tháng 10 = 2.200.000 + 1.600.000 = 3.800.000 VND
Mục tiêu tháng 11 = 1.600.000 + 900.000 = 2.500.000 VND
Tổng mục tiêu = 6.300.000 VND

Gap toàn kỳ = 5.700.000 - 6.300.000 = -600.000 VND
Mức đạt toàn kỳ = 5.700.000 / 6.300.000 = 90,47619...%
Số đơn PAID = 6
AOV toàn kỳ = 5.700.000 / 6 = 950.000 VND/đơn
~~~

**Đây là các số chuẩn được tính từ bảng dữ liệu độc lập**, không lấy từ Calc đang được kiểm tra. Số tiền là giá trị thuần vận hành theo định nghĩa bài, không tự mặc nhận là doanh thu kế toán.

## 9. Dựng Calc: công thức và ô cần kiểm tra

Các công thức dưới đây dùng dấu chấm phẩy **`;`** ngăn đối số. Nếu Excel của bạn dùng dấu phẩy **`,`** làm dấu phân cách, thay theo cấu hình Excel đang sử dụng. Tiền lưu dạng số, dấu chấm hàng nghìn chỉ là định dạng.

### 9.1. Ô chọn kỳ và doanh thu

Tại `Calc!B2`:

~~~excel
=DATE(2026;10;1)
~~~

Định dạng `yyyy-mm`, hiển thị **2026-10**.

Tại `Calc!B3`, doanh thu PAID cho kỳ chọn:

~~~excel
=SUMIFS(
    Data!$D$2:$D$9;
    Data!$E$2:$E$9;"PAID";
    Data!$C$2:$C$9;$B$2
)
~~~

Kết quả kỳ vọng **3.500.000 VND**.

Tại `Calc!B4`, mục tiêu cho kỳ chọn:

~~~excel
=SUMIFS(
    Goals!$C$2:$C$5;
    Goals!$B$2:$B$5;$B$2
)
~~~

Kết quả kỳ vọng **3.800.000 VND**.

Tại `Calc!B5`:

~~~excel
=B3-B4
~~~

Kết quả **−300.000 VND**.

Tại `Calc!B6`:

~~~excel
=IF(B4=0;NA();B3/B4)
~~~

Kết quả **92,11%** khi định dạng Percentage với hai chữ số. Trường hợp mục tiêu bằng 0 cần hiển thị **N/A** hoặc trạng thái nghiệp vụ phù hợp, không giả định 0/0 = 100%.

### 9.2. Số đơn và AOV kỳ chọn

Tại `Calc!B7`:

~~~excel
=COUNTIFS(
    Data!$E$2:$E$9;"PAID";
    Data!$C$2:$C$9;$B$2
)
~~~

Kỳ 10/2026 có **4 đơn PAID**, vì trong ví dụ **một dòng là một đơn, không có MaDon trùng**.

Tại `Calc!B8`:

~~~excel
=IF(B7=0;NA();B3/B7)
~~~

Kết quả **875.000 VND/đơn**.

Nếu bảng nguồn đổi sang cấp **dòng sản phẩm trong đơn**, COUNTIFS không còn là số đơn và phải dùng cách đếm **distinct OrderID** đúng grain.

### 9.3. Chỉ số toàn kỳ

| Ô | Công thức | Kết quả chuẩn |
|---|---|---:|
| `B9` | `=SUMIFS(Data!$D$2:$D$9;Data!$E$2:$E$9;"PAID")` | **5.700.000 VND** |
| `B10` | `=SUM(Goals!$C$2:$C$5)` | **6.300.000 VND** |
| `B11` | `=B9-B10` | **−600.000 VND** |
| `B12` | `=IF(B10=0;NA();B9/B10)` | **90,48%** |
| `B13` | `=COUNTIF(Data!$E$2:$E$9;"PAID")` | **6 đơn** |
| `B14` | `=IF(B13=0;NA();B9/B13)` | **950.000 VND/đơn** |

**Lưu ý phạm vi:** các công thức cố định đến dòng 9 và dòng 5 để bài tập kiểm tra được. Trong báo cáo vận hành, khi thêm đơn mới cần kiểm tra **Excel Table/source range** có mở rộng, tránh công thức vô tình bỏ sót dữ liệu.

## 10. Lập bảng Audit có nguồn chuẩn độc lập

Nếu `Audit!B2` và `Audit!C2` đều dùng `=Calc!B9`, rồi ô D2 kiểm tra chúng bằng nhau, đó là **kiểm tra giả**: hai ô có thể đồng thời hiển thị cùng một giá trị cũ.

Nguồn chuẩn cần được xác nhận **độc lập với kết quả Calc đang kiểm toán**: tính thủ công từ dữ liệu đầu vào, query nguồn riêng, báo cáo control hoặc dữ liệu đã được chủ nghiệp vụ phê duyệt.

### 10.1. Danh sách ô trọng yếu

| KPI | Baseline độc lập | Ô kiểm tra |
|---|---:|---|
| Doanh thu tháng 10 | 3.500.000 | Calc!B3 nếu B2=10/2026 |
| Mục tiêu tháng 10 | 3.800.000 | Calc!B4 |
| Gap tháng 10 | −300.000 | Calc!B5 |
| Đạt tháng 10 | 92,105263…% | Calc!B6 |
| Doanh thu toàn kỳ | 5.700.000 | Calc!B9 |
| Mục tiêu toàn kỳ | 6.300.000 | Calc!B10 |
| Gap toàn kỳ | −600.000 | Calc!B11 |
| Đạt toàn kỳ | 90,476190…% | Calc!B12 |
| Số đơn toàn kỳ | 6 | Calc!B13 |
| AOV toàn kỳ | 950.000 | Calc!B14 |

### 10.2. Công thức so baseline

Nếu `Audit!B2` là baseline tĩnh đã phê duyệt và `Audit!C2` là **giá trị được chép dưới dạng số từ lần quan sát**, công thức sai lệch:

~~~excel
=C2-B2
~~~

Với tiền VND nguyên, một ví dụ kiểm tra:

~~~excel
=IF(ABS(D2)<1;"PASS";"FAIL")
~~~

Với tỷ lệ dạng thập phân, dùng **ngưỡng sai số khác và có phê duyệt**, không lấy ngưỡng 1 cho tỷ lệ vì quá rộng. Ghi cả giá trị chưa làm tròn để tránh ảnh chụp 92,11% che chênh lệch nhỏ hơn một điểm phần trăm.

**Không dùng duy nhất kết quả PASS do công thức Audit tính trong chính workbook Manual.** Công thức kiểm soát đó cũng có thể bị stale. Trong kiểm toán quan trọng, ghi kết quả tại thời điểm quan sát và đối chiếu với hệ thống/tính toán độc lập.

## 11. Thử Manual bằng thay đổi có chủ đích

Chỉ làm trên **bản sao TEST_ONLY**, không sửa nguồn chốt chính thức. Bắt đầu từ workbook đã được tính đúng baseline.

### 11.1. Trạng thái ban đầu

~~~text
Data!D2  = 1.200.000
Calc!B2  = 2026-10
Calc!B3  = 3.500.000
Calc!B4  = 3.800.000
Calc!B5  =  -300.000
Calc!B6  = 92,11%
Calc!B9  = 5.700.000
Calc!B11 =  -600.000
Calc!B13 = 6
Calc!B14 = 950.000
~~~

### 11.2. Quy trình

1. Lưu một bản **TEST_ONLY** và ghi nguồn gốc/phiên bản.
2. Ghi chế độ tính đang có; kiểm tra **Calculate Before Save**.
3. Trong phiên kiểm soát, chuyển sang **Manual**.
4. Sửa `Data!D2` từ **1.200.000 → 1.300.000 VND**.
5. Trước khi bấm F9, ghi những gì thực sự thấy ở `Calc!B3`, `B5`, `B6`, `B9`, `B11`.
6. Bấm **F9** hoặc Calculate Now; đợi tính xong.
7. Ghi kết quả, so với phép tính độc lập mục 11.3.
8. Khôi phục `Data!D2=1.200.000`, tính lại và xác nhận trở về baseline.
9. Không dùng bản TEST_ONLY để phát hành số chính thức.

Trong Manual, các ô phụ thuộc **có thể** hiển thị giá trị cũ trước F9. Không khẳng định chắc chắn vì còn các sự kiện/tùy chọn tính khác. **Mục đích kiểm thử là xác minh đầu vào và kết quả sau lệnh tính nhất quán**.

### 11.3. Kết quả sau F9 khi D2 = 1.300.000

~~~text
Doanh thu tháng 10 mới:
1.300.000 + 800.000 + 900.000 + 600.000
= 3.600.000 VND

Mục tiêu tháng 10 vẫn 3.800.000
Gap tháng 10 = 3.600.000 − 3.800.000 = −200.000
Đạt tháng 10 = 3.600.000 / 3.800.000 ≈ 94,74%

Doanh thu toàn kỳ mới = 5.800.000
Mục tiêu toàn kỳ vẫn 6.300.000
Gap toàn kỳ = −500.000
Đạt toàn kỳ = 5.800.000 / 6.300.000 ≈ 92,06%

Số đơn PAID vẫn 6
AOV toàn kỳ = 5.800.000 / 6 ≈ 966.666,67 VND/đơn
~~~

Nếu mục tiêu tháng 10 tự đổi sau khi chỉ sửa **tiền của O101**, cần xem sai tham chiếu hoặc can thiệp nguồn. Doanh thu tháng 11 **không được thay đổi** vì không sửa dòng tháng 11.

### 11.4. Khôi phục rồi xác minh

Trả D2 về 1.200.000, bấm F9. Kết quả phải trở lại:

- B3 **3.500.000**, B5 **−300.000**, B6 **92,11%**.
- B9 **5.700.000**, B11 **−600.000**, B12 **90,48%**.
- B13 **6**, B14 **950.000**.

Khả năng quay về trạng thái ban đầu là một **bài kiểm thử phục hồi**, giúp bảo đảm thao tác kiểm toán không thay đổi tài liệu chốt.

## 12. Quy trình lưu, đóng và mở lại workbook để nghiệm thu

**Kiểm tra sau mở lại không phải phụ lục tùy chọn.** Workbook dùng để ra quyết định cần được kiểm tra ở chính trạng thái mà người dùng sẽ gặp khi nhận file.

### 12.1. Lần mở đầu tiên: giữ bằng chứng

1. **Bảo toàn bản gốc**, làm việc trên bản sao có tên rõ.
2. Ghi Excel version/build, hệ điều hành, thời điểm và timezone.
3. Ghi các workbook đang mở và chế độ tính trong phiên.
4. Ghi Calculate Before Save, các link ngoài, macro/add-in nếu liên quan.
5. Ghi trạng thái Power Query, Pivot cache và phiên bản dữ liệu nguồn.
6. Chụp/ghi các ô KPI **trước sửa cấu hình**.
7. Refresh/tính lại **chỉ khi được phép**, rồi so với baseline.
8. Lưu bản được kiểm chứng riêng, không ghi đè bằng chứng ban đầu.

### 12.2. Lần mở thứ hai: phiên mới có kiểm soát

1. Đóng workbook thử nghiệm sau khi lưu theo quy trình.
2. Đóng các workbook khác theo cách an toàn và mở **phiên Excel mới**.
3. Mở workbook vừa lưu **đầu tiên**, trước các file khác có thể ảnh hưởng mode.
4. Ghi Calculation Options **ngay sau khi mở**.
5. Xử lý thông báo Update Links/Enable Content theo **quy tắc bảo mật**, không tự bật nguồn không tin cậy.
6. Ghi giá trị **trước khi bấm F9 hoặc Refresh**.
7. Kiểm tra dữ liệu nguồn/as-of; Refresh có kiểm soát nếu tiêu chí công bố yêu cầu.
8. Thực hiện lệnh tính lại thích hợp, ghi giá trị và sai lệch với baseline.
9. Kiểm tra PivotTable/Data Model, lỗi công thức, trạng thái file và quyền.
10. Chỉ đánh dấu PASS nếu số và điều kiện công bố thỏa tất cả tiêu chí.

### 12.3. Hai ý nghĩa của kết quả “khớp”

- **Trước Save = sau Open:** chứng minh giá trị quan sát giống nhau, **chưa chứng minh đúng**. Một cached result sai có thể tồn tại qua nhiều lần mở.
- **Sau Open + Refresh/recalculate = baseline độc lập:** là bằng chứng mạnh hơn rằng workbook tái tạo được KPI từ nguồn và công thức ở cấu hình đã kiểm soát.

Không dùng việc số “không nhảy” sau mở lại làm kết luận duy nhất.

### 12.4. Những cột trạng thái nên có

| Mốc | Calculation mode | Source version | Query/Pivot status | Calc!B3 | Calc!B9 | Kết luận |
|---|---|---|---|---:|---:|---|
| Ban đầu | Ghi thực tế | v1 | Ghi thực tế | Ghi thực tế | Ghi thực tế | Chưa đánh giá |
| Sau tính lại | Ghi thực tế | v1 | Ghi thực tế | 3.500.000 | 5.700.000 | So baseline |
| Sau Save | Ghi thực tế | v1 | Ghi thực tế | Ghi thực tế | Ghi thực tế | Ghi nhận |
| Mở lại trước F9 | Ghi thực tế | v1 | Ghi thực tế | Ghi thực tế | Ghi thực tế | Quan sát |
| Sau Refresh/tính lại | Ghi thực tế | Phiên bản đã xác minh | Hoàn tất nếu hợp lệ | 3.500.000 | 5.700.000 | PASS nếu đủ điều kiện |

**Không điền trước “PASS” ở dòng mở lại.** Giá trị và trạng thái phải được quan sát từ file đã mở trong môi trường thực tế.

## 13. Recalculate khác Refresh Power Query/PivotTable

Giả sử Power Query nạp bảng `Orders`, công thức SUMIFS tính doanh thu từ Orders và PivotTable cũng dùng Orders làm nguồn.

Khi có đơn mới ở hệ thống ngoài:

1. **F9** tính lại SUMIFS trên **bảng đã nạp**, không bảo đảm kéo đơn mới từ hệ thống ngoài.
2. **Refresh Power Query** có thể cập nhật bảng nguồn nếu kết nối thành công.
3. PivotTable có thể cần **Refresh** để cập nhật nguồn/cached results. Một số phiên bản có **Auto Refresh** theo loại nguồn và thiết lập.
4. Nếu còn công thức downstream ở Manual, cần **recalculate** sau khi nguồn và Pivot/Data Model đã cập nhật.

| Dấu hiệu | Khả năng cần kiểm tra | Thao tác phù hợp |
|---|---|---|
| SUMIFS cũ khi Data!D2 đã đổi | Chế độ tính hoặc tham chiếu sai. | Kiểm tra mode, F9, Formula Bar và phạm vi SUMIFS. |
| SUMIFS đúng nhưng Pivot cũ | Pivot cache/nguồn Pivot chưa Refresh. | Kiểm tra Pivot Data Source, Refresh và bộ lọc. |
| Cả hai cũ trong khi hệ thống nguồn có số mới | Query/connection chưa lấy nguồn mới. | Kiểm tra Power Query, cutoff, lỗi quyền và số dòng nạp. |
| SUMIFS mới, mục tiêu vẫn cũ | Goals dùng phiên bản/kỳ khác. | Đối soát mục tiêu, phiên bản và phạm vi. |
| Sau Open số tự đổi | Volatile formulas, Refresh-on-open hoặc link ngoài. | Ghi mốc nguồn, dependency và các sự kiện mở file. |
| Một biểu đồ không đổi | Biểu đồ dùng nguồn khác, cache khác hoặc filter cũ. | Kiểm tra source, slicer và Pivot/Data Model. |

**Refresh All không phải lời bảo đảm rằng mọi query, PivotTable và công thức đã hoàn tất cùng một phiên bản.** Phải kiểm tra trạng thái kết nối, đợi tải xong, xác minh phiên bản và đối soát.

## 14. Cached formula values: nhìn thấy số không có nghĩa Excel vừa tính

Một file `.xlsx` có thể chứa **biểu thức công thức** và **giá trị kết quả được lưu kèm (cached result)**. Công cụ chỉ có khả năng ghi XLSX hoặc đọc cached results có thể không thực thi bộ máy tính Excel.

Ví dụ:

~~~text
Data!D2 được thay từ 1.200.000 thành 1.300.000.
Calc!B3 vẫn chứa công thức SUMIFS hợp lệ.
Kết quả lưu kèm có thể vẫn là 3.500.000.
Sau tính lại đúng, kết quả phải là 3.600.000.
~~~

Nếu phần mềm tạo file không tính công thức, cached result có thể cũ, không có hoặc khác với kết quả khi mở trong Excel desktop. Vì vậy cần phân biệt:

- **Công thức còn tồn tại?**
- **Đầu vào hiện tại là gì?**
- **Giá trị hiển thị có nguồn từ phép tính mới hay cache cũ?**
- **Đã thử tính lại bằng môi trường được tổ chức hỗ trợ chưa?**

Mở–lưu bằng Excel desktop, Excel for the web hoặc các phần mềm khác có thể khác về hỗ trợ hàm và cập nhật liên kết. Với file trao đổi liên hệ thống, kiểm thử **đúng phiên bản người nhận sử dụng**.

## 15. Hàm volatile và kỳ báo cáo thay đổi khi mở

Một số hàm có tính biến động hoặc phụ thuộc thời điểm:

| Hàm/tình huống | Ảnh hưởng | Kiểm soát |
|---|---|---|
| `TODAY()` | Kỳ được chọn có thể chuyển sang tháng mới khi tính lại. | Dùng tham số as-of được duyệt cho bản chốt. |
| `NOW()` | Timestamp thay đổi sau tính lại. | Không dùng NOW thay cho source_cutoff/published_at. |
| `RAND()`, `RANDBETWEEN()` | Kết quả mô phỏng có thể đổi mỗi lần tính. | Ghi seed/phương pháp/snapshot nếu có quyết định dựa vào kết quả. |
| `OFFSET()`, `INDIRECT()` | Có tính biến động và nhạy với cấu trúc tham chiếu. | Rà soát vùng nguồn, hiệu năng, các sheet/tên. |
| User-defined functions | Phụ thuộc add-in/macro và cơ chế tính. | Kiểm tra phiên bản, quyền chạy và đầu vào. |
| External workbook links | Phụ thuộc nguồn ngoài và giá trị lưu kèm. | Ghi nguồn, phiên bản, trạng thái link và quyền. |

Ví dụ nếu `Calc!B2` dùng:

~~~excel
=DATE(YEAR(TODAY());MONTH(TODAY());1)
~~~

thì khi sang tháng mới, B2 có thể đổi kỳ sau tính lại, kéo theo SUMIFS đổi số **đúng với kỳ mới nhưng sai với kỳ đang được người quản lý yêu cầu**.

Với báo cáo chốt tháng, kỳ và mốc dữ liệu phải được **lưu như tham số/metadata có kiểm soát**. Không dùng `NOW()` làm bằng chứng “nguồn đã cập nhật lúc ...” vì đó chỉ là thời điểm tính công thức.

## 16. External links, macros và quyền truy cập

Một workbook có thể lấy mục tiêu từ file khác:

~~~excel
='[MucTieu_2026.xlsx]Goals'!C2
~~~

Khi nguồn được di chuyển, đổi tên, sửa hoặc không thể truy cập, Excel có thể giữ số được lưu trước, báo lỗi hoặc đề nghị cập nhật link.

Quy trình:

1. Kiểm tra **Workbook Links/Queries & Connections** hoặc giao diện tương ứng.
2. Ghi rõ nguồn được phê duyệt, file/version/cutoff và phạm vi quyền.
3. Khi mở file, đọc thông báo **Update Links / Enable Content / Security Warning**.
4. Không tự bấm **Enable** để làm mất cảnh báo của file không tin cậy.
5. Khi được phép, Refresh có kiểm soát, kiểm tra nguồn đã sẵn sàng rồi đối soát.
6. Nếu không thể kiểm chứng nguồn, đánh dấu **STALE/BLOCKED**, không coi giá trị cũ là kết quả mới.

Workbook có VBA/macros hoặc add-in có thể chạy mã cập nhật công thức/dữ liệu khi mở. Chỉ thực thi **mã được tin cậy theo quy trình tổ chức**; ghi phiên bản add-in, sự kiện mở file và kết quả. **Calculation Options không thay thế chính sách bảo mật macros/external content.**

## 17. Vòng tham chiếu, tính lặp và độ chính xác

**Circular reference** là khi công thức phụ thuộc trở lại chính nó, ví dụ:

~~~excel
A1: =A1+1
~~~

Nếu bật **Iterative Calculation**, Excel có thể lặp tính đến khi đạt giới hạn **Maximum Iterations** hoặc **Maximum Change**. Kết quả có thể chịu ảnh hưởng từ cấu hình và điều kiện hội tụ.

Nếu mô hình cần tính lặp có chủ đích:

- Ghi rõ mục tiêu, lý do dùng vòng tham chiếu và kết quả mong đợi.
- Chốt giới hạn số lần lặp/độ thay đổi.
- Ghi trạng thái cài đặt trước và sau Save–Open.
- Kiểm thử trên bản sao, không tắt cảnh báo vòng tham chiếu tùy tiện.
- Nếu là vòng tham chiếu vô ý, sửa logic công thức thay vì bật tính lặp để che lỗi.

### 17.1. Precision as displayed không phải công cụ sửa sai số

Tùy chọn **Set precision as displayed** có thể làm thay đổi giá trị lưu dựa trên độ chính xác hiển thị, gây mất chữ số có ý nghĩa.

~~~text
Giá trị lưu ban đầu:     1,23456
Hiển thị hai số thập phân: 1,23
Giá trị được tính từ 1,23 khác tính từ 1,23456.
~~~

Không bật tùy chọn này để ép kết quả phù hợp con số được in. Nếu cần làm tròn, hãy định nghĩa **quy tắc làm tròn nghiệp vụ** rõ ràng, kiểm tra tổng trước/sau và giữ dữ liệu gốc.

## 18. Danh sách lỗi và cách điều tra sau mở lại

| Dấu hiệu | Khả năng | Cách kiểm tra |
|---|---|---|
| Đổi đầu vào nhưng KPI không đổi | Manual hoặc tham chiếu sai. | Calculation Options, F9, Formula Bar, Trace Precedents. |
| Ô hiện chuỗi `=SUM(...)` | Show Formulas, ô kiểu Text hoặc dấu nháy trước =. | Formulas → Show Formulas; Number Format và nội dung ô. |
| `#REF!` | Mất tham chiếu/sheet bị xóa. | Truy vùng công thức và lịch sử thay cấu trúc. |
| `#NAME?` | Tên/hàm không được nhận, add-in hoặc phiên bản thiếu. | Kiểm tra Excel version, Name Manager và add-in. |
| `#VALUE!` | Sai kiểu dữ liệu. | Kiểm tra text, number, date và các bước trung gian. |
| `#DIV/0!` | Mẫu số bằng 0. | Kiểm tra quy tắc KPI; trả N/A khi không áp dụng. |
| `#N/A` | Lookup không khớp hoặc đánh dấu chủ động không áp dụng. | Kiểm tra khóa và ngữ nghĩa lỗi. |
| `#SPILL!` | Vùng mảng động bị chặn/không hợp lệ. | Kiểm tra vùng spill và phiên bản. |
| `#CALC!` | Không tính được phép toán/mảng trong ngữ cảnh hiện tại. | Khoanh công thức và đầu vào. |
| Thanh trạng thái hiện **Calculate** | Có thể còn ô chưa tính hoặc cấu hình tính lặp. | Kiểm tra mode, vòng tham chiếu, phép tính mới. |
| PivotTable vẫn cũ | Cache/nguồn Pivot/Refresh. | Kiểm tra Pivot source, Refresh và filter. |
| Sau Open tự xuất hiện 0 | Cached result hoặc lỗi bị thay bằng 0. | Kiểm tra data_status, công thức và nguồn độc lập. |

Công cụ hỗ trợ thường có **Trace Precedents/Dependents**, **Evaluate Formula**, **Error Checking**, **Circular References**, **Name Manager**; một số phiên bản có **Inquire/Spreadsheet Compare**. Nếu thiếu tính năng, vẫn có thể kiểm toán qua công thức, vùng nguồn và bộ số chuẩn.

## 19. Nhật ký bằng chứng và quy tắc kết luận

Một hồ sơ kiểm toán nên cho phép người khác **tái hiện được kết quả**.

| Trường | Ví dụ ghi nhận |
|---|---|
| Report ID | SALES_MONTHLY_V1 |
| Workbook | Audit_DoanhThu_TEST_ONLY.xlsx |
| Workbook version | Phiên bản test; nguồn giả định 10–11/2026 |
| Excel version/platform | Phiên bản/build thật ở máy kiểm tra |
| Người và thời điểm | Người kiểm tra, ISO time với timezone |
| Calculation mode | Trước và sau thao tác |
| Calculate before saving | Enabled/Disabled/Not applicable |
| External links/query status | Nguồn, as-of, refresh run |
| Pivot/Data Model | Nguồn và thời điểm refresh |
| Ô kiểm tra | Calc!B3, B5, B6, B9, B11, B12, B14 |
| Giá trị quan sát | Trước F9, sau F9, sau Save, sau Open |
| Baseline độc lập | Số chuẩn, nguồn và phiên bản phê duyệt |
| Chênh lệch | Giá trị quan sát − giá trị chuẩn |
| Hành động | F9, Full Calc, Refresh, restore, sửa nguồn |
| Kết quả | PASS/FAIL/BLOCKED và nguyên nhân |

### 19.1. Mẫu bản ghi phép thử

~~~text
REPORT=SALES_MONTHLY_V1
FILE=Audit_DoanhThu_TEST_ONLY.xlsx
PERIOD=2026-10
BASELINE_ACTUAL=3500000
BASELINE_TARGET=3800000
MODE_BEFORE=ghi từ Excel
TEST_EDIT=Data!D2:1200000->1300000
BEFORE_F9=ghi số thực sự quan sát được
AFTER_F9_ACTUAL=3600000
AFTER_F9_GAP=-200000
AFTER_RESTORE_ACTUAL=3500000
REOPEN_MODE=ghi số thực sự quan sát được
REOPEN_ACTUAL=ghi số thực sự quan sát được
REFRESH_STATUS=ghi nguồn và thời điểm
RESULT=chỉ điền PASS sau khi đủ điều kiện
~~~

Dữ liệu khách hàng, đơn hàng và các file nguồn cần được **giới hạn theo quyền**. Không phát tán workbook đầy đủ chỉ để xin người khác xác nhận ảnh chụp KPI.

### 19.2. Ý nghĩa trạng thái

- **PASS:** số trọng yếu khớp baseline, nguồn và kỳ đúng, kết quả tái tạo sau Open.
- **CONDITIONAL:** có thể xem số tạm với giới hạn rõ, **không dùng cho chốt KPI**.
- **FAIL:** KPI sai, công thức lỗi, cache không đúng, nguồn thiếu hoặc không tái tạo được.
- **BLOCKED:** không đủ quyền, thiếu nguồn/phiên bản/baseline hay môi trường không tương thích để xác minh.

**Không đánh dấu PASS khi chỉ có ảnh chụp số đẹp hoặc thông báo “Excel mở file thành công”.**

## 20. Quy trình SOP: ghi nhận → tính/refresh → đối soát → mở lại

~~~mermaid
flowchart TD
    A["Nhận workbook và xác định kỳ/đơn vị"] --> B["Bảo toàn bản gốc, ghi môi trường"]
    B --> C{"Nguồn, quyền và baseline đủ?"}
    C -- "Không" --> D["BLOCKED: không công bố"]
    C -- "Có" --> E["Ghi calculation mode, links, snapshot KPI"]
    E --> F["Refresh nguồn đúng phiên bản nếu cần"]
    F --> G["Refresh Pivot/Data Model đúng đối tượng"]
    G --> H["Recalculate phù hợp"]
    H --> I{"Khớp baseline độc lập?"}
    I -- "Không" --> J["FAIL, truy công thức/nguồn"]
    I -- "Có" --> K["Save bản kiểm chứng"]
    K --> L["Close và mở đầu tiên trong phiên mới"]
    L --> M["Ghi mode, giá trị, nguồn, tính lại khi cần"]
    M --> N{"Tái lập và đủ điều kiện công bố?"}
    N -- "Không" --> J
    N -- "Có" --> O["PASS, hoàn tất hồ sơ"]
~~~

Các bước kiểm toán chính:

1. **Định nghĩa quyết định:** KPI nào, kỳ nào, nguồn nào, ngưỡng sai số nào?
2. **Bảo toàn và ghi nhận:** không đổi mode trước khi có bằng chứng.
3. **Xác minh nguồn:** số dòng, status, cutoff và quyền.
4. **Tính đúng lớp:** query → Pivot/Data Model → formula, theo kiến trúc workbook.
5. **Đối soát:** baseline độc lập, các ô cụ thể, tất cả kỳ liên quan.
6. **Save–Close–Open:** phiên kiểm thử mới, ghi số trước mọi thao tác thêm.
7. **Kết luận:** PASS/FAIL/BLOCKED, người sở hữu và biện pháp xử lý.

Trong workbook lớn, thứ tự Refresh/Calculate phải phản ánh **đường phụ thuộc thực tế**. Không giả định luôn có một lệnh Refresh All duy nhất bảo đảm hoàn tất mọi thành phần.

## 21. Các sai lầm cần tránh

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Thấy ô đúng rồi coi toàn file đúng. | Các KPI khác có thể stale/sai tham chiếu. | Danh mục KPI trọng yếu và baseline riêng. |
| Chuyển Automatic trước khi ghi tình trạng. | Mất bằng chứng mode gây lỗi. | Ghi mode/snapshot trước khi sửa. |
| Cho rằng Excel desktop có mode riêng từng workbook đang mở. | Workbook khác tác động kết quả. | Kiểm thử phiên cô lập và ghi các file đã mở. |
| Nhầm What-If Data Table với Table Ctrl+T. | Chọn chế độ không đúng mục đích. | Phân biệt hai tính năng. |
| Bấm F9 và tưởng Query/Pivot đã Refresh. | Số đúng trên nguồn cũ. | Kiểm tra lớp dữ liệu và cache riêng. |
| Dùng Refresh All nhưng không đợi hoàn tất. | Các nguồn cập nhật lệch phiên bản. | Ghi trạng thái thành công và đối soát. |
| Chỉ so trước/sau Open. | Có thể cùng giữ một kết quả sai. | So với baseline độc lập. |
| Dùng `IFERROR(...;0)` cho mọi lỗi. | Chưa nhận nguồn bị báo doanh thu 0. | Phân loại lỗi/NULL/ZERO_CONFIRMED. |
| Dùng `NOW()` làm nhãn “dữ liệu được cập nhật lúc”. | Nhầm thời gian tính với cutoff nguồn. | Dùng timestamp từ pipeline. |
| Enable macro/link không tin cậy. | Rủi ro bảo mật và kết quả ngoài kiểm soát. | Tuân thủ quy trình Trust Center/quyền. |
| Bật tính lặp/Precision as displayed để “khớp số”. | Thay logic hoặc độ chính xác nguồn. | Kiểm toán nguyên nhân và phê duyệt trước. |
| Lưu bản TEST_ONLY như báo cáo chính thức. | Dữ liệu giả định bị phát hành. | Tách môi trường, restore và kiểm tra version. |
| Chỉ nhìn số làm tròn trên màn hình. | Không phát hiện sai lệch nhỏ. | Đối chiếu underlying values và tolerance. |
| Không ghi Excel version/platform. | Khó giải thích khác biệt giữa các engine. | Lưu build, OS, locale, phiên bản add-in. |
| Chọn kỳ tự động theo TODAY không gắn nhãn. | Mở lại vào tháng mới thay đối tượng báo cáo. | Chốt report_period hoặc nêu chế độ động. |

## 22. Bài tập độc lập: kiểm toán hai cửa hàng qua hai tháng

**Bộ dữ liệu mới, không cộng với O101–O108.** Một nhóm BI có workbook theo dõi doanh thu PAID của hai cửa hàng **A, B** trong tháng **09 và 10/2026**; các kỳ đã được xác minh đủ dữ liệu cho bài tập. Tiền là **VND**, mỗi dòng là một đơn duy nhất.

### 22.1. Sheet Data tại A1:E8

| Hàng | A: MaDon | B: MaCH | C: Ky | D: GiaTriVND | E: TrangThai |
|---:|---|---|---|---:|---|
| 2 | X201 | A | 2026-09 | 600.000 | PAID |
| 3 | X202 | A | 2026-09 | 500.000 | PAID |
| 4 | X203 | B | 2026-09 | 700.000 | PAID |
| 5 | X204 | B | 2026-09 | 100.000 | CANCELLED |
| 6 | X205 | A | 2026-10 | 800.000 | PAID |
| 7 | X206 | B | 2026-10 | 400.000 | PAID |
| 8 | X207 | B | 2026-10 | 300.000 | PENDING |

Cột Ky lưu **ngày đầu tháng kiểu Date**, hiển thị yyyy-mm.

### 22.2. Sheet Goals tại A1:C5

| MaCH | Ky | MucTieuVND |
|---|---|---:|
| A | 2026-09 | 1.000.000 |
| B | 2026-09 | 900.000 |
| A | 2026-10 | 700.000 |
| B | 2026-10 | 600.000 |

### 22.3. Yêu cầu

1. Tính doanh thu PAID, target, gap và tỷ lệ đạt **theo tháng và toàn kỳ**.
2. Tính số đơn PAID và AOV; vì sao không cộng CANCELLED/PENDING?
3. Viết công thức SUMIFS cho doanh thu tháng 09; ô `Calc!B2` chứa ngày đầu tháng đã chọn.
4. Khi ở Manual, đổi `Data!D2` từ **600.000 → 650.000 VND**. Tính số đúng **sau F9**, và nêu ô nào có thể chưa cập nhật trước F9.
5. Khôi phục D2 và tính lại; cần kiểm tra gì để chứng minh trở về baseline?
6. PivotTable vẫn hiển thị số cũ sau F9, bạn điều tra ra sao?
7. Mở file trong Excel desktop thấy Manual dù trước đó tưởng Automatic: nêu tối thiểu ba bước tìm nguyên nhân.
8. Nếu `Calc!B2=DATE(YEAR(TODAY());MONTH(TODAY());1)`, điều gì có thể xảy ra khi mở lại vào tháng mới?
9. Nêu ít nhất **sáu trường hồ sơ bằng chứng** và **năm test case**.

### 22.4. Đáp án và hướng dẫn tự đối chiếu

**Câu 1.**

| Kỳ | Actual PAID | Target | Gap | Đạt |
|---|---:|---:|---:|---:|
| **09/2026** | **1.800.000** | **1.900.000** | **−100.000** | **94,74%** |
| **10/2026** | **1.200.000** | **1.300.000** | **−100.000** | **92,31%** |
| **Tổng** | **3.000.000** | **3.200.000** | **−200.000** | **93,75%** |

~~~text
Sep PAID = 600.000 + 500.000 + 700.000 = 1.800.000
Oct PAID = 800.000 + 400.000 = 1.200.000
All PAID = 3.000.000

Sep target = 1.000.000 + 900.000 = 1.900.000
Oct target = 700.000 + 600.000 = 1.300.000
All target = 3.200.000

All gap = -200.000
All attainment = 3.000.000 / 3.200.000 = 93,75%
~~~

**Câu 2.** Có **5 đơn PAID** (X201, X202, X203, X205, X206). AOV = **3.000.000 / 5 = 600.000 VND/đơn**. X204 CANCELLED và X207 PENDING không thuộc tập theo quy tắc bài.

**Câu 3.**

~~~excel
=SUMIFS(
    Data!$D$2:$D$8;
    Data!$E$2:$E$8;"PAID";
    Data!$C$2:$C$8;$B$2
)
~~~

Với B2=`DATE(2026;9;1)`, kết quả **1.800.000 VND**.

**Câu 4.** Trong bản TEST_ONLY, sau đổi X201 = **650.000** và tính lại:

~~~text
Tháng 09 actual mới = 650.000 + 500.000 + 700.000
                     = 1.850.000 VND
Target tháng 09 = 1.900.000
Gap tháng 09 = -50.000
Đạt tháng 09 ≈ 97,37%

Toàn kỳ actual = 3.050.000
Target = 3.200.000
Gap = -150.000
Đạt toàn kỳ ≈ 95,31%
AOV = 3.050.000 / 5 = 610.000 VND/đơn
~~~

Trước F9, SUMIFS và các KPI phụ thuộc **có thể** stale ở Manual. Ghi giá trị thực tế thay vì khẳng định chắc sự kiện nào kích hoạt tính.

**Câu 5.** Trả X201 về 600.000 rồi tính lại: actual tháng 09 **1.800.000**, gap **−100.000**, đạt **94,74%**; toàn kỳ actual **3.000.000**, gap **−200.000**, đạt **93,75%**, AOV **600.000**. So với baseline độc lập và xác nhận bản TEST_ONLY không thay dữ liệu chính thức.

**Câu 6.** F9 tính lại công thức, không bảo đảm Pivot cache đã cập nhật. Kiểm tra **Pivot Data Source, filter PAID, phạm vi bảng có chứa D2** và cài đặt Auto Refresh; thực hiện **PivotTable → Refresh** thích hợp rồi đối soát với bộ số tại trạng thái test hiện tại.

**Câu 7.** Ghi mode và số khi phát hiện; xem những workbook đã mở trước trong phiên; kiểm tra tùy chọn Calculate before saving; mở bản kiểm tra **đầu tiên trong phiên Excel mới**; ghi Excel build và trạng thái liên kết ngoài. Không Save đè bản gốc để thử.

**Câu 8.** `TODAY()` thay đổi khi sang ngày/tháng mới và công thức tính lại; `Calc!B2` có thể chọn tháng khác. Bản chốt cần **report_period/as-of** cố định hoặc ghi rõ báo cáo động.

**Câu 9.** Hồ sơ gồm **file/version, platform, time, mode, before-save option, report_period, source cutoff, refresh status, snapshot KPI, baseline, thao tác, người thực hiện, kết luận**. Test cases: lọc PAID, tổng tháng/target, Manual trước/sau F9, Restore, Refresh Pivot, Save–Open, link lỗi, phiên bản Excel và quyền dữ liệu.

## 23. Checklist phát hành workbook sau khi mở lại

- [ ] Đã giữ **bản gốc** và sử dụng bản thử nghiệm riêng.
- [ ] Đã ghi Excel version/platform, file, người kiểm tra, giờ và timezone.
- [ ] Đã ghi **Calculation Options** trước khi thay đổi.
- [ ] Đã kiểm tra tác động của **workbook khác trong phiên Excel desktop**.
- [ ] Phân biệt Automatic, Manual và Automatic Except for Data Tables.
- [ ] Hiểu F9, Shift+F9, Full Calculate và Rebuild Dependency.
- [ ] Đã ghi cài đặt **Recalculate workbook before saving** nếu liên quan.
- [ ] Đã đối soát KPI với **baseline độc lập**, không chỉ hai công thức trong cùng file.
- [ ] Nguồn đã đúng kỳ, đầy đủ và có mốc **source_cutoff/published_at**.
- [ ] Power Query/connection đã Refresh đúng nguồn hoặc ghi rõ chưa có quyền.
- [ ] PivotTable/Data Model đã cập nhật khi cần và số được kiểm chứng.
- [ ] Không nhầm ZERO_CONFIRMED với NULL, kỳ thiếu, lỗi công thức hoặc nguồn chưa gửi.
- [ ] Không dùng `IFERROR(...;0)` để che lỗi dữ liệu và tính toán.
- [ ] Đã kiểm tra external links/macros/add-ins theo chính sách tin cậy.
- [ ] Các hàm TODAY/NOW/RAND đã được rà soát và có quy tắc as-of.
- [ ] Đã rà soát circular references, iterative calculation và độ chính xác.
- [ ] Có snapshot **trước thay đổi, sau tính lại, sau Save và sau Open**.
- [ ] Đã mở lại trong **phiên Excel mới** và ghi kết quả trước/sau cập nhật.
- [ ] Các total, kỳ, đơn vị và filter đúng định nghĩa KPI.
- [ ] Không tác động vô tình đến workbook khác hoặc lưu bản TEST_ONLY thành báo cáo chốt.
- [ ] Ngoại lệ được ghi FAIL/BLOCKED/CONDITIONAL, không tự giả PASS.
- [ ] Có nhật ký bằng chứng, người chịu trách nhiệm và quyết định công bố.

## 24. Tham khảo tài liệu kỹ thuật

Các menu và hành vi có thể khác theo **phiên bản Excel** và nền tảng. Tài liệu chính thức Microsoft để đối chiếu khi triển khai:

1. [Change formula recalculation, iteration, or precision in Excel](https://support.microsoft.com/en-us/excel/change-formula-recalculation-iteration-or-precision-in-excel) — chế độ tính, tính trước khi lưu, khác biệt desktop/web.
2. [Excel Recalculation](https://learn.microsoft.com/en-us/office/client-developer/excel/excel-recalculation) — dependency calculation, F9, Shift+F9, Full Calculate, Rebuild.
3. [Refresh PivotTable data](https://support.microsoft.com/en-us/excel/refresh-pivottable-data) — Refresh và Auto Refresh PivotTable theo môi trường.
4. [Excel: Improving Calculation Performance](https://learn.microsoft.com/en-us/office/vba/excel/concepts/excel-performance/excel-improving-calculation-performance) — smart recalculation, hiệu năng và tính lặp.

**Ghi nhớ:** Một workbook BI chỉ đáng tin khi **nguồn dữ liệu đúng và đủ**, **công thức được tính bằng chế độ đã kiểm soát**, **Query/Pivot được Refresh đúng**, **KPI khớp số chuẩn độc lập** và **kết quả tái tạo được sau Save–Close–Open**. Automatic không thay thế kiểm toán; Manual không tự gây sai nếu có quy trình; và việc một ô đang hiển thị số không phải bằng chứng đủ để công bố báo cáo.
