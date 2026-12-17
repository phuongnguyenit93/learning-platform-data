# Tạo PivotChart và trang tổng quan có định dạng điều kiện

Một bảng PivotTable cho biết doanh thu từng cửa hàng, nhưng khi quản lý cần **nhìn nhanh xu hướng, xác định đơn vị không đạt mục tiêu và quyết định nơi cần điều tra**, các con số nên được tổ chức thành **PivotChart và dashboard (trang tổng quan)**. Định dạng điều kiện (Conditional Formatting) giúp đánh dấu chênh lệch đáng chú ý; slicer và timeline giúp chọn phạm vi dữ liệu. Tuy nhiên một biểu đồ có màu đỏ/xanh hoặc một dashboard nhiều thẻ KPI **chưa đủ đáng tin** nếu tổng tiền sai, mẫu số không rõ hoặc bộ lọc chỉ tác động lên một phần trang.

Bài học thuộc chương **PivotTable và PivotChart** trong mô-đun **BUSINESS_INTELLIGENCE**. Mục tiêu là thực hành xây báo cáo hỗ trợ quyết định kinh doanh bằng **Excel**, dựa trên bảng giao dịch đã chuẩn hóa, có công thức/chỉ số, kiểm tra đối soát, điều khiển bộ lọc, biểu đồ và quy trình cập nhật. Cách tổ chức nguồn → tổng hợp → trình bày cũng có thể được áp dụng khi chuyển sang Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Chuẩn bị dữ liệu sạch, chọn đúng **grain**, đơn vị và điều kiện KPI trước khi tạo Pivot.
2. Tạo **PivotTable** rồi dựng **PivotChart** để so sánh doanh thu theo cửa hàng, nhóm hàng và tháng.
3. Thiết kế một dashboard gồm KPI, bảng chi tiết, biểu đồ, bộ lọc và metadata.
4. Áp dụng **thang màu, data bars và quy tắc công thức** có ý nghĩa nghiệp vụ, không chỉ tô màu theo cảm tính.
5. Kiểm tra **kết nối slicer, tình trạng refresh, kỳ báo cáo và phép đối soát** trước khi phát hành.

## 1. Hiểu vai trò của PivotTable, PivotChart và Conditional Formatting

| Thành phần | Làm gì? | Dùng khi nào? | Rủi ro cần kiểm tra |
|---|---|---|---|
| **Excel Table** | Lưu dữ liệu dòng có cấu trúc, tên cột và vùng mở rộng | Đầu vào giao dịch/danh mục đã chuẩn hóa | Sai kiểu ngày/tiền, dòng mới chưa vào bảng |
| **PivotTable** | Gom nhóm theo chiều phân tích, tính SUM/COUNT/AVG và phân cấp | Tổng doanh thu theo cửa hàng, tháng, nhóm sản phẩm | Nhầm Sum với Count, cùng chỉ số nhưng khác phạm vi |
| **PivotChart** | Trực quan hóa kết quả Pivot, thay đổi theo trường/bộ lọc Pivot | So sánh cửa hàng, xem biến động theo thời gian | Trục, series, tổng cộng, lọc ngầm gây hiểu nhầm |
| **Slicer/Timeline** | Bộ điều khiển lọc trực quan cho một hay nhiều Pivot tương thích | Chọn cửa hàng, nhóm, ngày | Hai visual không chung kết nối/filter context |
| **Conditional Formatting** | Thay cách hiển thị ô theo giá trị/quy tắc | Cảnh báo âm, chưa đạt mục tiêu, mức đóng góp | Màu mang nghĩa không rõ, áp dụng sai vùng sau refresh |
| **Dashboard** | Kết hợp chỉ số, biểu đồ, bảng, bộ lọc và thông tin dữ liệu | Trang điều hành để ra quyết định | Chỉ số lệch nhau do các bộ lọc/nguồn khác nhau |

**PivotChart không tự sửa KPI sai.** Nếu PivotTable SUM một cột tiền chứa cả đơn CANCELLED, biểu đồ cũng sẽ vẽ phần tiền không hợp lệ. **Conditional Formatting cũng không xác minh số đúng**; nó chỉ làm nổi bật kết quả của quy tắc đã đặt.

### 1.1. Ba câu hỏi trước khi vẽ

- **Muốn quyết định điều gì?** Ví dụ: tháng 11 cửa hàng nào chưa đạt kế hoạch?
- **Cần so sánh theo thước đo nào?** Doanh thu tuyệt đối, tăng trưởng MoM, chênh với kế hoạch hay tỷ lệ hoàn thành?
- **Đối tượng có thật sự so sánh được không?** Cùng kỳ, cùng trạng thái đơn, cùng tiền tệ và cùng phạm vi cửa hàng?

Nếu câu hỏi là **“cửa hàng nào thiếu bao nhiêu tiền so kế hoạch?”**, cột âm/dương của **Actual − Target** thường hữu ích hơn một biểu đồ nhiều cột chỉ có Actual. Nếu câu hỏi là **“tháng này cửa hàng nào tăng nhanh nhất?”**, phải tính **% thay đổi trên đúng doanh thu tháng trước**, không suy từ chiều cao cột.

## 2. Bộ dữ liệu bán lẻ dùng xuyên suốt

Dữ liệu sau là **tình huống giả định phục vụ học tập**, không phải số liệu doanh nghiệp thực. Một chuỗi có ba cửa hàng **CN01, CN02, CN03**; các giao dịch thuộc tháng 10 và 11/2026, tính theo ngày kinh doanh **Asia/Ho_Chi_Minh**. Giá trị **AmountVND** là **doanh thu bán sau chiết khấu, chưa trừ hoàn**, **không gồm thuế và phí giao hàng**. Trong tập mẫu, **mỗi dòng là một đơn bán** và **OrderID duy nhất**; dữ liệu thực có nhiều dòng trên một đơn cần xử lý grain khác.

**Quy tắc KPI:** chỉ tính **Status = PAID**. Dòng **CANCELLED** ở nguồn phải được giữ để đối chiếu nhưng **không được đưa vào doanh thu chính thức**. Hai tháng đã được giả định đầy đủ và đã qua kiểm tra chất lượng, trừ các tình huống bổ sung về refresh ở phần sau.

### 2.1. Bảng giao dịch tblSales

| OrderID | BusinessDate | StoreID | Category | AmountVND | Status |
|---|---|---|---|---:|---|
| O001 | 05/10/2026 | CN01 | Phụ kiện | 200.000 | PAID |
| O002 | 12/10/2026 | CN01 | Gia dụng | 300.000 | PAID |
| O003 | 18/10/2026 | CN02 | Phụ kiện | 150.000 | PAID |
| O004 | 28/10/2026 | CN02 | Gia dụng | 250.000 | PAID |
| O005 | 30/10/2026 | CN03 | Phụ kiện | 100.000 | PAID |
| O006 | 31/10/2026 | CN03 | Gia dụng | 200.000 | PAID |
| O007 | 05/11/2026 | CN01 | Phụ kiện | 260.000 | PAID |
| O008 | 09/11/2026 | CN01 | Gia dụng | 340.000 | PAID |
| O009 | 14/11/2026 | CN02 | Phụ kiện | 160.000 | PAID |
| O010 | 20/11/2026 | CN02 | Gia dụng | 320.000 | PAID |
| O011 | 26/11/2026 | CN03 | Phụ kiện | 90.000 | PAID |
| O012 | 30/11/2026 | CN03 | Gia dụng | 250.000 | PAID |
| O013 | 30/11/2026 | CN02 | Gia dụng | 180.000 | CANCELLED |

Đưa bảng vào Excel sheet **01_Raw_Sales**, chọn toàn bộ vùng dữ liệu → **Insert → Table**, xác nhận có tiêu đề rồi đặt tên Table là **tblSales**. Các mã là Text; **BusinessDate** là Date thật; **AmountVND** là Number kiểu VND. Không chèn dòng tổng vào trong Table và không đổi O013 thành 0 trên nguồn để “dễ vẽ”.

### 2.2. Bảng mục tiêu tháng 11

Mục tiêu được phê duyệt cho **tháng 11/2026** (không phải tháng 10):

| MonthKey | StoreID | TargetVND |
|---|---|---:|
| 2026-11 | CN01 | 580.000 |
| 2026-11 | CN02 | 500.000 |
| 2026-11 | CN03 | 400.000 |
| **Tổng** | | **1.480.000** |

Đặt ba dòng **không có hàng Tổng** vào Excel Table tên **tblTargets** trên sheet **02_Targets**. Trong đó **MonthKey** là Text theo chuẩn **yyyy-mm**, **StoreID** Text và **TargetVND** Number.

Bảng mục tiêu có grain **một cửa hàng trong một tháng**. Không ghép trực tiếp từng dòng mục tiêu vào nhiều dòng giao dịch rồi SUM TargetVND: mục tiêu sẽ bị **nhân theo số đơn hàng**. Bảng mục tiêu và bảng giao dịch phải được tổng hợp về **cùng grain cửa hàng–tháng** trước khi so sánh, hoặc kết hợp bằng mô hình dữ liệu có quan hệ/measure đúng.

### 2.3. Các số phải đối soát trước khi làm biểu đồ

| Chỉ tiêu | Tháng 10/2026 | Tháng 11/2026 |
|---|---:|---:|
| CN01 | **500.000** | **600.000** |
| CN02 | **400.000** | **480.000** |
| CN03 | **300.000** | **340.000** |
| **Tổng PAID (VND)** | **1.200.000** | **1.420.000** |

Từ dữ liệu:

- Tháng 10/2026: **1.200.000 VND**.
- Tháng 11/2026: **1.420.000 VND**.
- Doanh thu PAID cả hai tháng: **2.620.000 VND**.
- Doanh thu của **13 dòng nguồn bất kể trạng thái**: **2.800.000 VND**.
- Khoản của O013 CANCELLED: **180.000 VND**. Kiểm tra: 2.800.000 − 180.000 = **2.620.000 VND**.
- Số đơn PAID: **12**, CANCELLED: **1**, tổng dòng nguồn: **13**.
- Tăng trưởng doanh thu toàn chuỗi tháng 11 so tháng 10 = (1.420.000 − 1.200.000)/1.200.000 = **18,33%** khi làm tròn hai chữ số.

Bảng mục tiêu tháng 11 tổng **1.480.000 VND**; doanh thu thực tế tháng 11 thấp hơn mục tiêu **60.000 VND**, tỷ lệ hoàn thành = 1.420.000/1.480.000 ≈ **95,95%**.

Đây là **doanh thu bán sau chiết khấu, chưa trừ hoàn**; nếu báo cáo dùng định nghĩa “doanh thu thuần sau hoàn” khác, các bảng và biểu đồ phải tính lại theo KPI đó.

## 3. Thiết kế workbook trước khi đặt PivotChart

Có thể tổ chức các sheet như sau:

~~~text
BI_Store_Performance.xlsx
|
+-- 01_Raw_Sales          tblSales: 13 giao dịch nguồn
+-- 02_Targets             tblTargets: 3 mục tiêu tháng 11
+-- 03_Pivots              PivotTable/PivotChart nguồn, bảng kiểm tra
+-- 04_Dashboard           KPI, biểu đồ, bảng target, cảnh báo
+-- 05_Metadata            nguồn, định nghĩa KPI, ngày cập nhật, trạng thái
~~~

Các tên sheet chỉ là đề xuất; không yêu cầu tạo workbook trong bài học lý thuyết này. Điều cần giữ là **dữ liệu nguồn và bảng mục tiêu tách khỏi vùng Pivot và bố cục dành cho người xem**.

### 3.1. Tạo cột tháng ổn định

Trong **tblSales**, thêm cột **MonthKey** để gom nhóm rõ năm–tháng:

~~~excel
=TEXT([@BusinessDate],"yyyy-mm")
~~~

Theo tập mẫu, giá trị là **2026-10** hoặc **2026-11**. Đây là **văn bản** theo định dạng ISO có thể sắp thứ tự chữ đúng trong cùng cấu trúc, nhưng **không thay thế trường ngày gốc** khi cần Timeline hoặc các phép tính lịch.

Nếu cần tháng dưới dạng Date thật để làm time intelligence, thêm **MonthStart**:

~~~excel
=DATE(YEAR([@BusinessDate]),MONTH([@BusinessDate]),1)
~~~

Giữ **BusinessDate** để lọc ngày chính xác và MonthStart cho các thao tác tháng dựa trên ngày. Trên nguồn có UTC timestamp, phải chuyển về **ngày kinh doanh Asia/Ho_Chi_Minh** trước khi tạo hai cột này.

### 3.2. Kiểm tra Table trước khi dựng Pivot

- **OrderID** phải duy nhất trong bộ mẫu; nguồn dòng sản phẩm thực có thể có nhiều dòng cùng OrderID.
- Không có giá trị **AmountVND** bị Excel lưu thành Text; nếu Pivot đang hiển thị **Count of AmountVND** thay vì **Sum**, cần kiểm tra kiểu.
- **Status** được chuẩn hóa đúng giá trị **PAID/CANCELLED**; không lẫn "PAID " có khoảng trắng hoặc mã không xác định.
- **StoreID, Category** phải có danh mục và kiểu nhất quán; NULL được xử lý theo quy tắc chất lượng.
- Dữ liệu hai tháng được xác nhận đầy đủ; không tô màu một kỳ đang chạy như thể đã chốt.
- Bảng **tblTargets** có duy nhất một dòng cho mỗi **MonthKey + StoreID**, mục tiêu theo tiền và đơn vị thống nhất.

Có thể kiểm tra tổng PAID trực tiếp bằng công thức tham chiếu Table:

~~~excel
=SUMIFS(
  tblSales[AmountVND],
  tblSales[Status],"PAID"
)
~~~

Kết quả phải là **2.620.000 VND**. Nếu tổng nguồn và tổng Pivot không khớp, cần sửa logic dữ liệu/trường lọc trước, không sửa chiều cao biểu đồ để trông hợp lý.

## 4. Tạo PivotTable cơ sở để so hai tháng

### 4.1. Thao tác

1. Chọn một ô trong **tblSales**.
2. Chọn **Insert → PivotTable** (tên menu có thể khác nhẹ theo phiên bản Excel).
3. Đặt PivotTable trên sheet **03_Pivots**; giả sử ô đầu của vùng Pivot là **A3**.
4. Trong danh sách trường PivotTable, kéo các trường theo bố cục:

| Vùng Pivot | Trường | Thiết lập |
|---|---|---|
| **Rows** | StoreID | CN01, CN02, CN03 |
| **Columns** | MonthKey | 2026-10, 2026-11 |
| **Values** | AmountVND | **Sum**, định dạng số VND |
| **Filters** | Status | Chỉ **PAID** |

5. Chọn vùng giá trị → **Value Field Settings → Sum** nếu Excel mặc định Count.
6. Tại **Number Format**, chọn số có phân cách hàng nghìn và không có chữ số thập phân vì tiền trong tập mẫu là VND nguyên. Có thể đặt tên trường giá trị hiển thị là **DoanhThuVND**.
7. Bật **Grand Total** để đối soát, nhưng cân nhắc loại grand total khỏi biểu đồ nếu nó làm sai ý nghĩa so sánh.

**Kết quả mong đợi:**

| StoreID | 2026-10 | 2026-11 | Grand Total |
|---|---:|---:|---:|
| CN01 | 500.000 | 600.000 | 1.100.000 |
| CN02 | 400.000 | 480.000 | 880.000 |
| CN03 | 300.000 | 340.000 | 640.000 |
| **Grand Total** | **1.200.000** | **1.420.000** | **2.620.000** |

Nếu Pivot hiển thị **1.600.000 VND** cho tháng 11, rất có thể O013 CANCELLED đã bị cộng: 1.420.000 + 180.000 = 1.600.000. Đây là lỗi lọc KPI, không phải vấn đề định dạng biểu đồ.

### 4.2. Hiểu đúng tổng và cấp phân tích

**Grand Total** cộng các dòng PAID của cả tháng 10 và tháng 11. Nó **không phải doanh thu tháng 11** và không phải mục tiêu. Cần đặt nhãn rõ khi sao chép giá trị tổng sang dashboard.

Nếu danh sách Pivot có **(blank)** ở StoreID hoặc MonthKey, không nên chỉ ẩn (blank) rồi cho rằng dữ liệu đã sạch; phải kiểm tra bản ghi không có mã hoặc ngày để tránh âm thầm loại tiền.

### 4.3. Khi đổi cách tổng hợp sẽ đổi câu hỏi

| Phép tổng hợp | Với AmountVND | Ý nghĩa |
|---|---|---|
| **Sum** | Cộng tiền các giao dịch PAID | Doanh thu |
| **Count** | Đếm các giá trị AmountVND không trống | Số dòng tiền, không tự là số đơn |
| **Average** | Trung bình tiền mỗi dòng hợp lệ | Giá trị giao dịch trung bình theo grain |
| **Distinct Count** | Đếm khóa phân biệt, nếu Data Model/phiên bản hỗ trợ | Số đơn/khách duy nhất theo phạm vi khóa |

Không suy rằng **Sum of AmountVND** và **Count of OrderID** có cùng đơn vị hoặc có thể dùng chung trục. Nếu dữ liệu thật có nhiều dòng trên một OrderID, Count of OrderID không bằng số đơn.

## 5. Từ PivotTable sang PivotChart

### 5.1. Tạo biểu đồ so doanh thu tháng 10 và 11

1. Chọn một ô trong PivotTable vừa tạo.
2. Chọn **PivotTable Analyze → PivotChart** hoặc lệnh **Insert → PivotChart**, tùy phiên bản.
3. Chọn **Clustered Column (cột nhóm)** cho mục tiêu so doanh thu theo cửa hàng và tháng.
4. Xác minh các trường biểu đồ:

| Thành phần PivotChart | Trường | Phải hiểu như |
|---|---|---|
| Axis (Categories) | **StoreID** | Ba nhóm CN01, CN02, CN03 |
| Legend (Series) | **MonthKey** | Hai series 2026-10 và 2026-11 |
| Values | **Sum of AmountVND** | Doanh thu VND của dòng PAID |
| Filter | **Status = PAID** | Không gồm O013 |

5. Đặt tiêu đề **“Doanh thu bán sau chiết khấu theo cửa hàng (VND) · T10–T11/2026 · PAID”**.
6. Trục Y là **VND** và nên bắt đầu tại **0** khi so giá trị cột; không đặt trục bắt đầu ở 300.000 để phóng đại chênh lệch giữa hai tháng.
7. Chú thích rõ mỗi màu là **tháng nào**; dùng các màu ổn định giữa biểu đồ, nhất là khi nhiều trang dùng chung chuỗi kỳ.
8. Nếu nhãn giá trị làm biểu đồ chật, ưu tiên trục và tooltip rõ; có thể dùng định dạng **nghìn VND** nhưng phải chuyển thang hiển thị đúng và ghi đơn vị.

### 5.2. Những gì phải nhìn thấy

Với CN01, cột tháng 10 là **500.000**, tháng 11 **600.000 VND**. CN02: **400.000 → 480.000**. CN03: **300.000 → 340.000**. Các cột thể hiện doanh thu tăng tại cả ba cửa hàng, nhưng **không tự cho biết cửa hàng nào đạt mục tiêu**, vì mục tiêu nằm trong bảng riêng.

**Không đặt “Grand Total” làm một cửa hàng thứ tư**. Một cột tổng gồm cả CN01–CN03 trong cùng trục với các cửa hàng riêng sẽ có quy mô lớn hơn một cách hiển nhiên, dễ gây hiểu nhầm. Tùy cấu hình, PivotChart có thể không đưa Grand Total vào series; vẫn phải xem biểu đồ thực tế sau khi chọn trường và filter.

### 5.3. Chọn loại PivotChart theo câu hỏi

| Câu hỏi | Dạng biểu đồ hữu ích | Không nên làm |
|---|---|---|
| Cửa hàng nào bán nhiều hơn ở hai tháng? | **Clustered Column/Bar** | Trục cột bị cắt, màu tháng đảo liên tục |
| Doanh thu theo tháng có tăng qua nhiều kỳ? | **Line chart** với trục thời gian đúng | Nối kỳ thiếu như thể giá trị bằng 0 |
| Mỗi nhóm hàng đóng góp bao nhiêu? | **Stacked Column** theo giá trị tuyệt đối | Dùng tỷ lệ 100% stacked rồi kết luận tổng tiền tăng |
| Tỷ trọng danh mục thay đổi thế nào? | **100% Stacked Column** | Không hiển thị tổng thực tế khi tổng là câu hỏi quan trọng |
| Cửa hàng lệch mục tiêu bao nhiêu? | **Thanh chênh có dấu** hoặc bảng variance | Tô đỏ vì chỉ số tuyệt đối nhỏ, không xét mục tiêu riêng |
| Có giá trị bất thường qua nhiều nhóm? | Bảng Pivot tô **Color Scale** có chú giải | Để Grand Total tham gia thang màu cùng chi tiết |

PivotChart có một số loại biểu đồ/kiểu hiển thị không hỗ trợ như biểu đồ thường trong từng phiên bản Excel. Khi loại hình mong muốn không có ở PivotChart, có thể dùng **biểu đồ Excel thường từ bảng tổng hợp liên kết Pivot**; khi đó phải thiết kế rõ cách cập nhật phạm vi, filter và series.

### 5.4. Phân biệt tạo biểu đồ với tạo lập luận

Có thể kết luận từ PivotChart: **doanh thu tháng 11 tăng tại cả ba cửa hàng** trong bộ mẫu. Chưa thể kết luận **tại sao** doanh thu tăng, hoặc cửa hàng nào bán có lãi hơn, nếu không có dữ liệu chi phí, biên lợi nhuận và yếu tố vận hành.

Biểu đồ dùng cho quyết định nên đi kèm **số tiền, kỳ, nguồn và giới hạn diễn giải**, không chỉ màu đẹp.

## 6. Tạo PivotTable thứ hai theo nhóm hàng và tháng

Trên sheet **03_Pivots**, tạo PivotTable thứ hai từ **tblSales** (không sao chép tay tổng từ Pivot thứ nhất):

| Vùng Pivot | Trường |
|---|---|
| Rows | Category |
| Columns | MonthKey |
| Values | **Sum of AmountVND** |
| Filters | **Status = PAID** |

Kết quả:

| Category | 2026-10 | 2026-11 | Grand Total |
|---|---:|---:|---:|
| Phụ kiện | **450.000** | **510.000** | **960.000** |
| Gia dụng | **750.000** | **910.000** | **1.660.000** |
| **Grand Total** | **1.200.000** | **1.420.000** | **2.620.000** |

**Đối soát:** tổng Pivot theo Category phải bằng Pivot theo StoreID **2.620.000 VND** trong cùng phạm vi hai tháng và Status = PAID.

### 6.1. Chọn biểu đồ theo danh mục

Một **Clustered Column** theo hai nhóm hàng và hai tháng giúp so:

- Phụ kiện: **450.000 → 510.000 VND**, tăng **60.000 VND**.
- Gia dụng: **750.000 → 910.000 VND**, tăng **160.000 VND**.
- Tổng tăng: **220.000 VND** = 60.000 + 160.000.

Nếu vẽ một **100% stacked chart**, hai tháng đều có tổng chiều cao 100%, nên người xem khó nhận ra **tổng tiền tăng 220.000 VND**. Chỉ dùng 100% stacked khi câu hỏi chính là **cơ cấu tỷ trọng**; ghi tổng thực tế bên cạnh nếu cần.

### 6.2. PivotChart theo tháng khác cột mục tiêu

Biểu đồ này thể hiện **kết quả đã thanh toán**, không nên tự chèn mục tiêu cửa hàng vào như một series của các nhóm hàng: chúng khác **grain** và đối tượng. Nếu muốn so Actual và Target theo Category, phải có bảng mục tiêu phân bổ theo Category được phê duyệt; không tự chia mục tiêu chi nhánh theo tỷ trọng doanh thu để tạo ra “mục tiêu danh mục” mà không ghi đây là giả định.

## 7. Dùng Conditional Formatting trực tiếp trên PivotTable

**Định dạng điều kiện** giúp người xem nhận diện chênh lệch, nhưng phải lựa chọn **quy tắc phù hợp ý nghĩa nghiệp vụ**. Màu đậm trên doanh thu không có nghĩa cửa hàng đạt kế hoạch; doanh thu cao có thể đi kèm mục tiêu còn cao hơn.

### 7.1. Tạo Pivot ma trận cửa hàng × danh mục cho tháng 11

Tạo PivotTable mới trên **03_Pivots**:

| Vùng | Trường | Thiết lập |
|---|---|---|
| Rows | StoreID | Ba cửa hàng |
| Columns | Category | Phụ kiện, Gia dụng |
| Values | AmountVND | **Sum** |
| Filters | MonthKey | **2026-11** |
| Filters | Status | **PAID** |

Kết quả:

| StoreID | Phụ kiện (VND) | Gia dụng (VND) | Tổng |
|---|---:|---:|---:|
| CN01 | **260.000** | **340.000** | **600.000** |
| CN02 | **160.000** | **320.000** | **480.000** |
| CN03 | **90.000** | **250.000** | **340.000** |
| **Tổng** | **510.000** | **910.000** | **1.420.000** |

Ma trận gồm **sáu ô chi tiết**. Tổng dòng và tổng cột được giữ để đối soát, nhưng **không dùng chung thang màu với các ô chi tiết**: Grand Total tự nhiên lớn hơn và làm thang màu mất khả năng phân biệt các nhóm.

### 7.2. Áp dụng Color Scales

1. Chọn một ô giá trị chi tiết trong Pivot, không chọn cả tiêu đề hoặc Grand Total.
2. Chọn **Home → Conditional Formatting → Color Scales**.
3. Chọn thang hai hoặc ba màu phù hợp; sửa quy tắc trong **Manage Rules / Edit Rule** khi cần.
4. Nếu Excel hiển thị lựa chọn phạm vi áp dụng theo PivotTable, ưu tiên quy tắc dạng **“All cells showing [trường giá trị] values for [các trường hàng/cột]”** thay vì chỉ một vùng tọa độ cố định. Câu chữ và giao diện khác theo phiên bản.
5. Kiểm tra khi thêm cửa hàng/nhóm mới và sau khi refresh: quy tắc phải đi theo **ô dữ liệu chi tiết** mà không tự phủ lên Grand Total.

Trong ma trận này, **340.000 VND** là ô lớn nhất và **90.000 VND** là ô nhỏ nhất. Có thể dùng mốc cố định **0 và 350.000 VND** trong quy tắc nếu mục tiêu là giữ **thang so sánh nhất quán cho cùng báo cáo**. Nếu sau này giá trị vượt 350.000, cần xem lại thang chứ không âm thầm để mọi giá trị lớn bão hòa cùng màu.

**Lưu ý diễn giải:** màu chỉ biểu thị **quy mô doanh thu**, không biểu thị “tốt/xấu” hay “đạt/chưa đạt”. Trường hợp muốn đánh giá hiệu quả, nên tính chênh so mục tiêu và tô theo dấu hoặc ngưỡng nghiệp vụ.

### 7.3. Khi vùng Pivot thay đổi kích thước

Nếu một Pivot có thêm CN04 sau refresh, quy tắc Conditional Formatting chỉ áp dụng cho vùng kiểu **B5:C7** có thể bỏ qua CN04. Ngược lại, chọn toàn bộ vùng lớn có thể đưa cả **Grand Total** hoặc ô trống vào màu.

Hãy kiểm tra **Conditional Formatting → Manage Rules → Applies to** sau khi thêm cửa hàng, thay Rows/Columns, đổi bộ lọc, refresh và tạo thêm PivotTable. Nếu muốn định dạng bền vững, ưu tiên phạm vi theo **trường Pivot** khi Excel hỗ trợ, hoặc dùng một **bảng dashboard ổn định** lấy số từ nguồn tổng hợp.

### 7.4. Chọn Data Bars hay Icon Sets?

- **Data Bars:** giúp so quy mô tiền hoặc chênh lệch; cần kiểm tra trục 0 và âm/dương.
- **Icon Sets:** phù hợp trạng thái đạt mục tiêu nếu ngưỡng gắn với **tỷ lệ hoàn thành**, không phải xếp hạng tự động theo nhóm 33%.
- **Color Scales:** giúp tìm ô lớn/nhỏ trong ma trận, không tự cho biết đạt hay không đạt.

**Không dùng Icon Sets mặc định kiểu “top 33% / giữa 33% / dưới 33%” làm nhãn “đạt / chưa đạt”**: việc đạt mục tiêu phải dựa trên **ngưỡng nghiệp vụ đã duyệt**, không phải luôn có một phần ba cửa hàng xanh bất kể cả chuỗi đều dưới kế hoạch.

## 8. Bảng so thực tế với mục tiêu tháng 11

Mục tiêu cần được so với doanh thu **cùng kỳ, cùng cửa hàng và cùng đơn vị**. Trong ví dụ, đây là một khối **cố định cho tháng 11/2026 toàn bộ ba cửa hàng**, không tự thay đổi theo slicer của khu vực khám phá ở mục 10.

### 8.1. Bảng KPI từng cửa hàng

| StoreID | ActualVND | TargetVND | VarianceVND = Actual−Target | Achievement = Actual/Target | Trạng thái |
|---|---:|---:|---:|---:|---|
| CN01 | **600.000** | **580.000** | **+20.000** | **103,45%** | Đạt |
| CN02 | **480.000** | **500.000** | **−20.000** | **96,00%** | Theo dõi |
| CN03 | **340.000** | **400.000** | **−60.000** | **85,00%** | Cần xử lý |
| **Tổng** | **1.420.000** | **1.480.000** | **−60.000** | **95,95%** | Theo dõi |

Hai kiểm tra:

- **600.000 + 480.000 + 340.000 = 1.420.000 VND**.
- **(+20.000) + (−20.000) + (−60.000) = −60.000 VND** = 1.420.000 − 1.480.000.

**Tỷ lệ hoàn thành tổng không phải AVG các tỷ lệ của ba cửa hàng.** Cách đúng là **SUM Actual / SUM Target**; do các mục tiêu khác nhau, lấy trung bình đơn giản 103,45%, 96,00%, 85,00% sẽ cho một kết quả không phản ánh trọng số mục tiêu.

### 8.2. Tạo vùng bảng có cấu trúc rõ

Giả sử trên **04_Dashboard**:

- **A7:F7** là tiêu đề: StoreID, ActualVND, TargetVND, VarianceVND, Achievement, Status.
- **A8:A10** lần lượt là **CN01, CN02, CN03**.
- **A11** là **Tổng**.
- Khối này được gắn nhãn **“Kết quả so kế hoạch tháng 11/2026 · Toàn chuỗi (cố định)”**.

**Tại B8 — doanh thu PAID của tháng 11:**

~~~excel
=SUMIFS(
  tblSales[AmountVND],
  tblSales[StoreID],$A8,
  tblSales[Status],"PAID",
  tblSales[MonthKey],"2026-11"
)
~~~

Sao chép B8 đến B10. Không lấy tổng từ dòng nguồn chưa lọc, vì O013 CANCELLED ở CN02 sẽ làm doanh thu và tỷ lệ hoàn thành của CN02 bị thổi phồng.

**Tại C8 — mục tiêu đúng cửa hàng/tháng:**

~~~excel
=IF(
  COUNTIFS(
    tblTargets[MonthKey],"2026-11",
    tblTargets[StoreID],$A8
  )<>1,
  NA(),
  XLOOKUP(
    1,
    (tblTargets[MonthKey]="2026-11")*
    (tblTargets[StoreID]=$A8),
    tblTargets[TargetVND],
    NA(),
    0
  )
)
~~~

Công thức kiểm tra **đúng một bản mục tiêu**. Nếu thiếu hoặc bị lặp mục tiêu, trả **#N/A để điều tra**, không tự dùng SUMIFS cộng hai bản mục tiêu hay IFERROR(...,0) che lỗi. Nếu Excel không có XLOOKUP, có thể dùng INDEX/MATCH trên khóa ghép đã được kiểm tra hoặc nạp bảng mục tiêu bằng Power Query.

**Tại D8 — chênh lệch tuyệt đối:**

~~~excel
=B8-C8
~~~

**Tại E8 — tỷ lệ hoàn thành:**

~~~excel
=IF(
  ISNUMBER(C8),
  IF(C8>0,B8/C8,NA()),
  NA()
)
~~~

Nguyên tắc: mục tiêu phải là số hợp lệ và **lớn hơn 0** trong KPI tỷ lệ hoàn thành của ví dụ. Nếu doanh nghiệp có mục tiêu bằng 0 mang nghĩa đặc biệt, cần quy tắc riêng; không chia cho 0. Định dạng E8 thành **Percentage, hai chữ số thập phân**, không nhân 100 thêm một lần rồi lại định dạng %.

**Tại F8 — trạng thái đọc được bằng chữ:**

~~~excel
=IF(
  ISNUMBER(E8),
  IF(E8>=1,"Đạt",IF(E8>=0.9,"Theo dõi","Cần xử lý")),
  "Chưa xác minh"
)
~~~

Sao chép B8:F8 xuống các dòng 9–10.

**Tại dòng tổng (11):**

~~~excel
B11: =SUM(B8:B10)
C11: =SUM(C8:C10)
D11: =B11-C11
E11: =IF(C11>0,B11/C11,NA())
~~~

Đây là **ký hiệu hướng dẫn vị trí ô**, không phải một công thức Excel duy nhất có bốn dòng. Có thể tạo F11 theo cùng quy tắc trạng thái. Khi bảng mục tiêu có #N/A, cần chặn công bố hoặc xử lý theo quy trình; không để tổng có vẻ “đạt” vì chỉ cộng những chi nhánh có dữ liệu mục tiêu.

### 8.3. Ngưỡng đánh giá trong bài

Ngưỡng minh họa, **không phải quy tắc mặc định của mọi doanh nghiệp**:

| Achievement (giá trị số gốc) | Nhãn | Hàm ý vận hành |
|---|---|---|
| **>= 1,00** (từ 100%) | **Đạt** | Đạt hoặc vượt mục tiêu |
| **0,90 đến dưới 1,00** (90%–dưới 100%) | **Theo dõi** | Chưa đạt, nhưng gần ngưỡng theo dõi |
| **dưới 0,90** (dưới 90%) | **Cần xử lý** | Thấp hơn ngưỡng cảnh báo được chọn |
| **Không có mục tiêu hợp lệ** | **Chưa xác minh** | Không tô như một KPI đạt |

Phải công bố ngưỡng này ở chú giải. Có thể chọn các ngưỡng khác khi chủ nghiệp vụ phê duyệt; thay ngưỡng phải kiểm tra lại kết quả và phiên bản báo cáo.

## 9. Định dạng điều kiện có ý nghĩa nghiệp vụ

### 9.1. Tô tỷ lệ hoàn thành bằng quy tắc công thức

Chọn **E8:E10** trên 04_Dashboard. Vào **Home → Conditional Formatting → New Rule → Use a formula to determine which cells to format** rồi tạo ba quy tắc:

**Đạt mục tiêu:**

~~~excel
=IFERROR($E8>=1,FALSE)
~~~

**Theo dõi:**

~~~excel
=IFERROR(AND($E8>=0.9,$E8<1),FALSE)
~~~

**Cần xử lý:**

~~~excel
=IFERROR($E8<0.9,FALSE)
~~~

Trong Excel, **giá trị 100% lưu dưới dạng 1**, nên điều kiện >=1 mới biểu thị đạt 100%. Nếu dùng >=100 trên ô dạng tỷ lệ, gần như mọi cửa hàng đều không đạt điều kiện.

**Định dạng đề xuất:** dùng ba màu khác biệt có đủ tương phản và luôn giữ **nhãn chữ trong F8:F10**. Một người chỉ nhìn màu hoặc in bảng đen trắng vẫn phải biết cửa hàng đang ở trạng thái nào. Khi quy tắc chồng nhau, kiểm tra thứ tự và tùy chọn **Stop If True** nếu dùng; ở đây ba khoảng được thiết kế không chồng nhau.

**Quan trọng về tham chiếu:** chọn E8:E10, công thức tham chiếu **$E8** — giữ cột E nhưng để số hàng tăng tự động. Nếu viết **$E$8**, cả ba dòng có thể bị định dạng theo kết quả CN01.

### 9.2. Data Bars trên chênh lệch tiền

Chọn **D8:D10**, áp dụng **Data Bars** và vào Manage Rules kiểm tra:

- Có **trục 0** và hiển thị phần âm về một phía, dương về phía kia theo khả năng Excel.
- Giá trị **−60.000** có độ dài tuyệt đối lớn hơn **−20.000**, còn **+20.000** đi về phía dương.
- Nhãn **−60.000 VND** vẫn đọc được; không chỉ nhìn độ dài thanh.
- Sử dụng màu/cách trình bày khác nhau cho âm và dương nếu có, nhưng thêm dấu **+ / −** trong số để tránh phụ thuộc màu.

Không dùng độ dài thanh âm/dương để kết luận **tỷ lệ đạt mục tiêu**, vì quy mô mục tiêu từng cửa hàng khác nhau. Data Bar trong D đo **chênh VND**, còn quy tắc tại E đo **tỷ lệ hoàn thành**. Hai phép đo trả lời hai câu hỏi khác nhau.

### 9.3. Không dùng quy tắc “Top 10” để đánh dấu không đạt

Excel có **Top/Bottom Rules**, Data Bars, Color Scales và Icon Sets. Chúng hữu ích cho xếp hạng hoặc quan sát phân bố, nhưng quyết định “chưa đạt kế hoạch” **không phụ thuộc thứ hạng tương đối**. Nếu cả ba cửa hàng đều dưới 90%, quy tắc tô **top 10%** vẫn có thể cho một cửa hàng màu tốt dù nó chưa đạt.

**Điều kiện nghiệp vụ trước, hiệu ứng trực quan sau.** Hãy xuất phát từ công thức Actual/Target và ngưỡng được duyệt, rồi mới chọn màu và biểu tượng.

### 9.4. Tổng và giá trị trống

- **Không áp dụng màu trạng thái của cửa hàng lên dòng Tổng** nếu muốn dòng Tổng có một quy tắc riêng; E11 được tính lại bằng tổng thực tế/tổng mục tiêu, không AVG E8:E10.
- **Không biến ô mục tiêu lỗi thành 0** chỉ để tránh #N/A; hiển thị “Chưa xác minh” và xử lý.
- **Không coi ô trống trong Pivot là doanh thu 0 được xác nhận** nếu thực tế kỳ/nguồn chưa đủ dữ liệu.
- Nếu tăng số cửa hàng, phải **mở rộng vùng Applies to** hoặc sử dụng một Excel Table/vùng báo cáo có khả năng cập nhật quy tắc đúng cách.

## 10. Thiết kế dashboard một trang mà không làm lẫn phạm vi

Trong ví dụ, chia dashboard thành **khối tổng quan cố định** và **khối khám phá có bộ lọc**. Cách tách này tránh việc thẻ KPI lấy toàn chuỗi nhưng PivotChart đã bị slicer chỉ còn một cửa hàng mà không có chú thích.

~~~text
BÁO CÁO HIỆU QUẢ BÁN HÀNG · T10–T11/2026
Nguồn: POS · Status PAID · Ngày kinh doanh Asia/Ho_Chi_Minh
Tình trạng: Hai tháng đã chốt theo dữ liệu minh họa

[TỔNG QUAN CỐ ĐỊNH — TOÀN CHUỖI, THÁNG 11]
Doanh thu T11      Doanh thu T10      MoM         Kế hoạch T11     Hoàn thành
1.420.000 VND      1.200.000 VND      +18,33%     1.480.000 VND    95,95%

[BẢNG MỤC TIÊU T11 — KHÔNG CHỊU BỘ LỌC KHÁM PHÁ]
Cửa hàng | Actual | Target | Variance | Achievement | Trạng thái
CN01     | 600000 | 580000 | +20000   | 103,45%     | Đạt
CN02     | 480000 | 500000 | -20000   | 96,00%      | Theo dõi
CN03     | 340000 | 400000 | -60000   | 85,00%      | Cần xử lý

[KHÁM PHÁ — PIVOTCHART CHỊU SLICER/TIMELINE]
Slicer: StoreID / Category                  Kỳ đang lọc: ...
PivotChart 1: doanh thu theo cửa hàng và tháng
PivotChart 2: doanh thu theo nhóm hàng và tháng
Ghi chú: Các biểu đồ dưới đây theo phạm vi đang chọn

[THÔNG TIN DỮ LIỆU]
Nguồn / định nghĩa KPI / mốc bao phủ / refresh / phiên bản
~~~

Đây là **sơ đồ nội dung**, không phải một hình ảnh/dashboard đã được tạo. Trên Excel có thể dùng một sheet dashboard với bố cục đủ rõ, các PivotTable nguồn đặt ở sheet **03_Pivots**.

### 10.1. KPI trên đầu trang phải có nghĩa rõ

Với KPI cố định tháng 11:

- **Doanh thu:** 1.420.000 VND, chỉ tính PAID.
- **Tháng trước:** 1.200.000 VND, cùng phạm vi ba cửa hàng.
- **MoM:** (1.420.000/1.200.000) − 1 = **18,33%**.
- **Mục tiêu:** 1.480.000 VND, tổng mục tiêu ba cửa hàng tháng 11.
- **Tỷ lệ hoàn thành:** 1.420.000/1.480.000 = **95,95%**.

Nên dùng **định dạng số nhất quán**. Nếu chuyển các KPI sang **triệu VND**, hiển thị tương ứng **1,42 triệu VND** và **1,48 triệu VND**, không ghi “1,42 VND”. Các tỷ lệ % phải có mẫu số và kỳ đối chiếu rõ.

### 10.2. Bố trí dễ đọc

- Đặt **kỳ, đơn vị và trạng thái chốt** ngay dưới tiêu đề.
- Một biểu đồ nên trả lời **một câu hỏi**; không để quá nhiều loại số trên cùng trục.
- Dùng **cùng màu cho tháng 10** trên cả hai biểu đồ và một màu khác ổn định cho tháng 11.
- Tránh biểu đồ cột 3D, bóng đổ hoặc cắt trục khiến mức chênh nhỏ bị phóng đại.
- Giữ **nguồn và thời điểm cập nhật** nhìn thấy hoặc mở được dễ dàng, kể cả khi xuất PDF.
- Đừng dùng màu làm **tín hiệu duy nhất**: chữ trạng thái và dấu số vẫn cần rõ.

### 10.3. Hai chiến lược thiết kế filter

**Phương án A — Tổng quan cố định + vùng khám phá:** như sơ đồ trên. Bảng mục tiêu và KPI được tính từ tblSales/tblTargets cho toàn chuỗi tháng 11; slicer chỉ điều khiển **các PivotChart có nhãn “phạm vi đang chọn”**. Người dùng biết hai vùng trả lời hai câu hỏi khác nhau.

**Phương án B — Dashboard tương tác đồng bộ:** KPI, bảng đối chiếu mục tiêu và biểu đồ **cùng áp dụng một tập bộ lọc và cùng grain**, thường cần Data Model/measure hoặc một lớp tổng hợp chung có quy tắc rõ. Không được chỉ kết nối slicer vào biểu đồ rồi giữ KPI đứng yên dưới tiêu đề “KPI hiện tại”.

Bài thực hành trước tiên dùng **phương án A** vì dễ kiểm tra bằng Excel Table, SUMIFS và PivotTable. Khi triển khai quy mô lớn hơn, nên ưu tiên **phương án B** nếu người dùng kỳ vọng toàn trang thay đổi đồng thời.


## 11. Slicer và Timeline: điều khiển nhiều PivotChart nhất quán

### 11.1. Thêm slicer cho cửa hàng hoặc nhóm

1. Chọn một ô trong PivotTable cơ sở của khu vực khám phá.
2. Dùng lệnh **PivotTable Analyze → Insert Slicer**.
3. Chọn **StoreID** hoặc **Category**, sau đó đặt slicer tại vùng khám phá của dashboard.
4. Nhấn một cửa hàng và quan sát PivotChart có thay đổi đúng theo các dòng PAID trong phạm vi hay không.
5. Dùng nút xóa bộ lọc của slicer để trở về **toàn bộ cửa hàng**.
6. Nếu có nhiều slicer, kiểm tra trạng thái đồng thời và cách chọn nhiều mục ở phiên bản Excel đang dùng.

Ví dụ khi slicer chỉ chọn **CN01**, tổng doanh thu trên **PivotChart khám phá** của hai tháng là **1.100.000 VND**, gồm 500.000 tháng 10 và 600.000 tháng 11. Không được kết luận toàn chuỗi còn 1.100.000, vì đó là **tập đang lọc**.

Nếu dùng một slicer **Category = Phụ kiện**, hai tháng có tổng **960.000 VND**; khi cả CN01 và Phụ kiện được chọn, tổng là **200.000 + 260.000 = 460.000 VND**. Các con số này giúp kiểm tra rằng bộ lọc đã kết hợp đúng theo phép **AND**.

### 11.2. Kết nối slicer với nhiều PivotTable

Nếu hai PivotTable được xây từ **cùng nguồn/cache hoặc mô hình tương thích**, Excel cho phép kết nối một slicer với nhiều PivotTable bằng **Report Connections / PivotTable Connections** (tên tùy phiên bản).

Thao tác kiểm tra:

1. Chọn slicer và mở **Report Connections**.
2. Đánh dấu cả PivotTable doanh thu theo StoreID và PivotTable theo Category ở vùng khám phá, nếu chúng tương thích.
3. Chọn CN01. Tổng tương ứng trong từng Pivot phải là **1.100.000 VND** cho hai tháng, dù chúng phân nhóm theo chiều khác nhau.
4. Bỏ lọc. Cả hai Pivot phải trở lại **2.620.000 VND**.
5. Kiểm tra thêm lọc phối hợp CN01 + một Category; quan sát bảng và biểu đồ có cùng tập bản ghi.

**Không phải mọi PivotTable trong cùng workbook đều có thể dùng chung một slicer.** Pivot xây từ nguồn/cache khác hoặc Data Model khác có thể không xuất hiện trong Report Connections; phải xác nhận khả năng kết nối thay vì giả định. Nếu không thể đồng bộ, cần tạo lại theo kiến trúc chung hoặc trình bày rõ hai khối dùng bộ lọc riêng.

### 11.3. Timeline cần trường ngày thật

Nếu Excel phiên bản đang dùng hỗ trợ **Insert Timeline**, dùng trường **BusinessDate** hoặc trường Date thật phù hợp. **MonthKey = "2026-11"** chỉ là Text, không phải trường ngày để tự động dùng như timeline.

Timeline hữu ích để chọn ngày/tháng/quý/năm, nhưng phải:

- Có cùng **ngày nghiệp vụ** với KPI.
- Kiểm tra tháng đang chạy có được gắn nhãn sơ bộ hay không.
- Kết nối tới đúng PivotTable cần điều khiển.
- Không che việc báo cáo có mục tiêu chỉ cho **2026-11** trong khi timeline đang xem tháng 10.
- Khi dùng cùng slicer/timeline nhiều Pivot, xem lại từng kết nối sau khi sửa nguồn.

Trong bài, bảng mục tiêu tháng 11 và KPI cố định **không** được điều khiển bởi Timeline của vùng khám phá. Đây là lựa chọn chủ ý, phải được ghi rõ trên trang. Đối với dashboard tương tác hoàn toàn, cần thiết kế lại logic mục tiêu và tất cả KPI theo đúng kỳ người dùng chọn.

### 11.4. Ẩn field buttons không có nghĩa bộ lọc biến mất

Một số PivotChart cho phép ẩn các **field buttons** để trang gọn hơn. Nhưng điều đó không xóa bộ lọc đã áp dụng. Hãy để **slicer, tiêu đề phạm vi hoặc dòng thông báo “Đang lọc…”** hiển thị rõ; nếu chỉ ẩn nút mà không ghi nhãn phạm vi, người xem dễ nhầm dữ liệu đã lọc thành tổng toàn bộ.

## 12. Lấy kết quả Pivot lên KPI bằng GETPIVOTDATA

Trong một số dashboard, người xây báo cáo muốn lấy số trực tiếp từ PivotTable vào thẻ KPI. **GETPIVOTDATA** cho phép lấy số theo **tên trường và mục**, thường ổn định hơn tham chiếu tọa độ như D8, vốn có thể đổi khi Pivot mở rộng/thu gọn.

Giả sử PivotTable cơ sở ở **03_Pivots!A3**, trường giá trị đã đặt caption **DoanhThuVND**, có trường **StoreID** và **MonthKey**, Status đang lọc PAID. Một công thức minh họa:

~~~excel
=GETPIVOTDATA(
  "DoanhThuVND",
  '03_Pivots'!$A$3,
  "StoreID","CN01",
  "MonthKey","2026-11"
)
~~~

Kết quả kỳ vọng **600.000 VND** nếu Pivot đang chứa CN01 và tháng 11 trong phạm vi hiện tại. **Chú ý:** caption của trường Values phải khớp **tên thực tế trong Pivot**, có thể là “Sum of AmountVND” nếu chưa đổi; cách chắc chắn là bắt đầu nhập dấu **=**, nhấp vào ô giá trị Pivot cần lấy và xem Excel tạo GETPIVOTDATA theo cấu hình.

### 12.1. Bộ lọc có thể khiến GETPIVOTDATA trả #REF!

Nếu một slicer đang chọn chỉ CN02, việc yêu cầu **StoreID = CN01** có thể trả **#REF!** vì mục đó bị loại khỏi Pivot đang lọc. Đây không phải doanh thu CN01 đột nhiên bằng 0; nó có nghĩa **ô Pivot được yêu cầu không nằm trong kết quả hiện tại**.

Không dùng:

~~~excel
=IFERROR(GETPIVOTDATA(...),0)
~~~

cho mọi lỗi mà không phân biệt **bị bộ lọc loại**, **không có giao dịch thật**, **Pivot chưa refresh** hoặc **tên trường đổi**. Khi muốn bảng KPI đi theo bộ lọc, hãy đặt nhãn “**Trong phạm vi đang chọn**” và xử lý trường hợp không có kết quả theo quy tắc được duyệt.

### 12.2. SUMIFS và GETPIVOTDATA khác nhau ở phạm vi lọc

| Phương pháp | Tập dữ liệu được tính | Điểm cần chú ý |
|---|---|---|
| **SUMIFS(tblSales,...)** | Những dòng thỏa điều kiện được viết ngay trong công thức | Không tự nhận slicer của PivotChart |
| **GETPIVOTDATA** | Kết quả tổng hợp của PivotTable tại trạng thái đang được lọc | Có thể bị ảnh hưởng bởi slicer/timeline và cách đặt field |
| **Measure của Data Model** | Ngữ cảnh lọc được xác định bởi mô hình, quan hệ và slicer | Phải kiểm tra quan hệ Actual/Target và cấp tổng hợp |
| **Giá trị gõ tay** | Không tự đổi khi refresh | Không thích hợp làm KPI chính thức trừ bản snapshot được quản trị |

Trong dashboard của bài, **khối KPI cố định** dùng SUMIFS và mục tiêu chính thức, còn **PivotChart khám phá** dùng PivotTable kết nối slicer. Nếu chuyển sang thiết kế đồng bộ tất cả, phải định nghĩa KPI/Target và test các phép đối soát trong **cùng filter context**, không trộn hai cách âm thầm.

## 13. Cập nhật dữ liệu và kiểm tra sau refresh

### 13.1. Quy trình refresh có kiểm soát

1. **Nhận nguồn:** xác nhận nguồn POS đúng kỳ, bảng mục tiêu đã được phê duyệt và trạng thái kỳ đã chốt.
2. **Cập nhật tblSales:** nhập/refresh Table, kiểm tra cột, kiểu, số dòng, OrderID và trạng thái.
3. **Cập nhật tblTargets:** chỉ khi có phiên bản mục tiêu mới được duyệt; kiểm tra khóa MonthKey + StoreID.
4. **Tính lại cột dẫn xuất:** MonthKey/MonthStart và các cột số phải mở rộng đủ dòng.
5. **Refresh All:** chạy refresh PivotTable/PivotChart và kết nối liên quan, xác nhận hoàn tất (tùy phiên bản có refresh nền).
6. **Kiểm tra bộ lọc:** Pivot vẫn chỉ dùng Status = PAID, slicer/timeline ở phạm vi dự kiến, không bị lưu từ lần xem trước.
7. **Đối soát:** tiền nguồn, số đơn, tổng theo tháng/cửa hàng/nhóm, Actual/Target, ngưỡng định dạng.
8. **Kiểm tra giao diện:** chart đúng legend/trục, vùng định dạng điều kiện còn đúng, không có Grand Total bị tô như chi tiết.
9. **Ghi metadata:** ngày nguồn bao phủ, giờ refresh thành công, phiên bản, trạng thái chốt và người phụ trách.
10. **Phát hành:** chỉ khi các điều kiện chất lượng đạt hoặc nếu sơ bộ, cảnh báo được phê duyệt và hiển thị rõ.

**Không coi việc bấm Refresh All là đã refresh thành công.** Trong một số cấu hình, query chạy nền có thể chưa hoàn tất; Pivot có thể còn cache cũ. Cần kiểm tra lại các tổng và mốc từ log chạy thực tế.

### 13.2. Bài kiểm tra thêm một đơn mới

Giả sử sau lần phát hành bản mẫu, hệ thống nhận thêm một đơn hợp lệ **O014**, ngày **30/11/2026**, **CN03**, **Phụ kiện**, **80.000 VND**, Status = PAID. Không có thay đổi nào khác và đơn này thuộc kỳ đã được duyệt điều chỉnh.

Nếu nạp và refresh lại thành công:

| Chỉ số | Trước thêm O014 | Sau thêm O014 |
|---|---:|---:|
| Dòng nguồn | 13 | **14** |
| Đơn PAID | 12 | **13** |
| Doanh thu PAID hai tháng | 2.620.000 | **2.700.000 VND** |
| Doanh thu tháng 11 | 1.420.000 | **1.500.000 VND** |
| Doanh thu CN03 tháng 11 | 340.000 | **420.000 VND** |
| Phụ kiện tháng 11 | 510.000 | **590.000 VND** |
| Mục tiêu tháng 11 | 1.480.000 | **1.480.000 VND** |
| Chênh tổng tháng 11 với mục tiêu | −60.000 | **+20.000 VND** |
| Tỷ lệ hoàn thành tổng | 95,95% | **101,35%** |

Với CN03 sau cập nhật, tỷ lệ hoàn thành mới là **420.000/400.000 = 105,00%**, trạng thái chuyển từ **Cần xử lý** thành **Đạt** theo ngưỡng của ví dụ. Còn CN01 và CN02 không đổi.

Đây là bài kiểm tra **dòng mới, SUMIFS, Pivot, Color Scale, Data Bars và quy tắc màu**. Nếu bảng mục tiêu tháng 11 hoặc Status filter thay đổi trái phép, kết quả sẽ khác.

**Lưu ý phát hành:** dữ liệu ví dụ ban đầu được gọi đã chốt. Nếu O014 đến sau khi đã công bố, báo cáo cần **phiên bản điều chỉnh** và lý do tái phát hành theo quy trình nghiệp vụ, không chỉ âm thầm thay số trên dashboard đã gắn nhãn bản cũ.

### 13.3. Kiểm tra độ mới

Phân biệt:

| Mốc thời gian | Ý nghĩa |
|---|---|
| **BusinessDate** | Ngày nghiệp vụ để nhóm doanh thu |
| **source_covered_through** | Nguồn được xác nhận đầy đủ đến ngày/giờ nào |
| **pipeline_completed_at** | Lượt xử lý dữ liệu hoàn tất |
| **pivot_refreshed_at** | Pivot lấy dữ liệu mới thành công lúc nào |
| **report_published_at** | Bản báo cáo được công bố |
| **viewed_at** | Người xem mở file/lần cuối tương tác |

Một dashboard vừa mở lúc 09:00 **không** chứng minh POS đã bao phủ đến 09:00. Không dùng **=NOW()** để giả lập giờ cập nhật nguồn; dùng log/lượt xử lý đã hoàn tất và metadata đáng tin cậy.

### 13.4. Khi Pivot có nguồn mới nhưng chart không đổi

Các nguyên nhân thường gặp:

- Bảng dữ liệu **chưa mở rộng** để chứa dòng mới.
- PivotTable có **cache chưa refresh**.
- Slicer lọc mất cửa hàng/nhóm của dòng mới.
- Trường **Status** đang lọc không đúng.
- Cột MonthKey chưa được tính/refresh cho dòng mới.
- Biểu đồ có **phạm vi cố định** không liên kết Pivot thực sự, hoặc là biểu đồ thường từ một bảng sao chép cũ.
- Dòng mới nằm ngoài **kỳ đang chọn**; khi đó không đổi là kết quả đúng.

Cần đối soát theo thứ tự **Raw → Table → Pivot → PivotChart → Dashboard**, không sửa hình biểu đồ trước khi kiểm tra dữ liệu.

## 14. Kiểm tra số liệu, phạm vi và màu trước khi công bố

| Nhóm kiểm tra | Câu hỏi | Kết quả mong đợi với mẫu |
|---|---|---|
| Dữ liệu nguồn | Có đủ dòng, đúng kiểu và khóa? | 13 dòng, 12 PAID, 1 CANCELLED |
| Điều kiện KPI | Đã loại CANCELLED chưa? | O013 180.000 không được cộng |
| Tổng tháng | Pivot theo StoreID có đúng? | T10 **1.200.000**, T11 **1.420.000** |
| Tổng theo nhóm | Có cùng grand total? | **2.620.000 VND** cả hai tháng |
| Ma trận T11 | Hàng và cột cộng đúng? | **510.000 + 910.000 = 1.420.000** |
| Bảng mục tiêu | Có đúng 1 mục tiêu/cửa hàng-tháng? | 3 dòng, tổng **1.480.000** |
| Tổng variance | Có đối soát Actual − Target? | **−60.000 VND** |
| Achievement | Là tỷ lệ tổng, không AVG phần trăm? | **95,95%** |
| Quy tắc màu | Có xét 100%, 90% và mẫu số hợp lệ? | CN01 đạt, CN02 theo dõi, CN03 cần xử lý |
| Data Bars | Có hiển thị chênh âm/dương từ 0? | +20.000, −20.000, −60.000 |
| PivotChart | Trục/cột/legend và đơn vị đúng? | 3 StoreID, 2 MonthKey, VND |
| Slicer | Hai biểu đồ khám phá có cùng phạm vi? | CN01 → cả hai tổng **1.100.000** |
| Dashboard scope | KPI cố định không bị hiểu nhầm là KPI lọc? | Có nhãn rõ hai khối |
| Metadata | Có nguồn, kỳ, coverage, refresh và phiên bản? | Có, từ dữ liệu thực tế khi vận hành |
| Bản xuất | PDF/ảnh có còn đơn vị và chú thích? | Có, không mất bối cảnh |

### Kiểm thử với người xem

Đưa trang báo cáo cho một người không tham gia xây workbook và yêu cầu họ trả lời:

1. Doanh thu tháng 11 toàn chuỗi **là bao nhiêu, thuộc đơn vị nào**?
2. Cửa hàng nào **chưa đạt mục tiêu nhiều nhất về số tiền**, và chênh bao nhiêu?
3. Cửa hàng nào **đạt mục tiêu** dù tổng chuỗi chưa đạt?
4. Tăng trưởng tháng 11 so tháng 10 có bao gồm O013 CANCELLED không?
5. Nếu chọn CN01 ở slicer, **khối KPI toàn chuỗi cố định có đổi không**, và vì sao?
6. Dữ liệu đã được làm mới đến kỳ nào và báo cáo có phải bản đã chốt không?

Nếu người đọc hiểu sai ở các câu này, cần sửa nhãn, thứ tự biểu đồ, chú giải màu, phạm vi lọc hoặc metadata. **Không chỉ hỏi người dùng “biểu đồ đẹp không?”**; phải kiểm tra họ đưa ra kết luận có đúng dữ liệu.

## 15. Những lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Không chọn Sum of AmountVND | Pivot đếm dòng thay vì cộng tiền | Xác nhận kiểu Number và Value Field Settings |
| Quên Status = PAID | O013 CANCELLED làm T11 thành 1.600.000 | Đặt điều kiện KPI ở nguồn/Pivot và kiểm tra |
| Dùng Month = 11 mà bỏ Year | Dữ liệu các năm bị trộn | Dùng MonthKey yyyy-mm hoặc trường Date đúng |
| SUM TargetVND sau khi JOIN từng giao dịch | Mục tiêu bị nhân theo số đơn | Tổng hợp theo StoreID + MonthKey hoặc measure đúng |
| Lấy AVG ba tỷ lệ đạt mục tiêu | Sai tỷ lệ toàn chuỗi khi mục tiêu khác nhau | SUM Actual / SUM Target |
| Dùng trục cột không bắt đầu từ 0 | Phóng đại chênh doanh thu | Trục 0, nhãn giá trị đúng |
| Vẽ Grand Total cạnh ba cửa hàng | So đối tượng tổng và thành phần không cùng cấp | Grand Total để đối soát, không là danh mục cửa hàng |
| Tô Color Scale Grand Total cùng chi tiết | Màu của ô chi tiết bị ép sát nhau | Chỉ tô các ô cùng grain |
| Coi màu đậm là “đạt mục tiêu” | Doanh thu cao chưa chắc đạt target | Dùng Achievement và ngưỡng nghiệp vụ |
| Dùng Icon Set theo bách phân vị | Vẫn có nhóm xanh khi tất cả chưa đạt | Ngưỡng cố định được duyệt |
| Tham chiếu $E$8 trong quy tắc cả cột | Mọi dòng lấy trạng thái CN01 | Dùng $E8 khi áp E8:E10 |
| Slicer chỉ gắn một PivotChart | Các visual nói về hai phạm vi khác nhau | Xác nhận Report Connections hoặc ghi bộ lọc riêng |
| KPI SUMIFS cố định nhưng ghi “theo bộ lọc” | KPI không đổi dù biểu đồ thay | Tách nhãn khối cố định/khám phá hoặc dùng mô hình đồng bộ |
| Không refresh Pivot sau cập nhật Table | Chart hiển thị cache cũ | Refresh, xác nhận hoàn tất và đối soát |
| Dùng NOW() làm nguồn cập nhật | Mở file là thấy giờ mới dù POS cũ | Lấy mốc nguồn/refresh từ log đã xác nhận |
| Chỉ gửi ảnh/PDF bỏ phần metadata | Người nhận không biết kỳ, đơn vị, nguồn | Giữ chú thích và phiên bản trên bản xuất |

## 16. Quy trình xây dựng và bàn giao dashboard

Một quy trình có thể thực hiện lặp lại:

1. **Chốt câu hỏi:** muốn theo dõi tăng trưởng, so mục tiêu hay tìm ngoại lệ?
2. **Định nghĩa dữ liệu và KPI:** giao dịch PAID, ngày nghiệp vụ, đơn vị VND, grain OrderID, kỳ được chốt.
3. **Chuẩn bị nguồn:** Excel Table cho giao dịch và mục tiêu; kiểm tra khóa, ngày, tiền và phiên bản nguồn.
4. **Tạo PivotTable:** nhóm theo StoreID/MonthKey và Category; xác nhận Sum/Filter và Grand Total.
5. **Tạo PivotChart:** chọn loại và thang trục phù hợp; ghi tên, đơn vị và kỳ.
6. **Tạo bảng so mục tiêu:** liên kết theo StoreID + MonthKey, bảo đảm 1–1 ở grain mục tiêu, tính variance và achievement.
7. **Đặt định dạng điều kiện:** thang màu cho ma trận cùng grain; quy tắc cảnh báo theo tỷ lệ mục tiêu; dấu âm/dương có chú thích.
8. **Thêm slicer/timeline:** quyết định vùng nào chịu bộ lọc, kiểm tra kết nối và quyền diễn giải.
9. **Thiết kế dashboard:** KPI, biểu đồ, bảng chi tiết, nguồn, trạng thái và mốc refresh rõ ràng.
10. **Thử tình huống thay đổi:** thêm đơn, lọc một cửa hàng, đổi kỳ, thiếu mục tiêu, có CANCELLED; kiểm tra phép đối soát.
11. **Kiểm thử cách người xem hiểu:** yêu cầu giải thích số, kỳ, cảnh báo và phạm vi; sửa lỗi gây quyết định sai.
12. **Nghiệm thu và vận hành:** chủ KPI phê duyệt định nghĩa/ngưỡng, người phụ trách dữ liệu xác minh nguồn, đội BI kiểm tra refresh/biểu đồ và lưu phiên bản phát hành.

**Khi Excel không còn đáp ứng yêu cầu:** Nếu dữ liệu lớn, có nhiều nguồn theo các grain khác nhau, dữ liệu đến muộn cần replay, bảo mật theo từng người dùng hoặc cần KPI dùng chung nhiều dashboard, nên chuyển phần tích hợp và semantic KPI sang **Power Query/Data Model, warehouse hoặc data mart**, rồi dùng Excel/Power BI/Tableau/Looker làm lớp trình bày. Nguyên tắc kiểm tra **số đúng – lọc đúng – diễn giải đúng** vẫn giữ nguyên.


## 17. Bài tập thực hành

Các bài dưới đây dùng **13 dòng tblSales** và **ba dòng tblTargets** ở mục 2, trước khi thêm O014. Nếu chủ động dùng tình huống O014, ghi rõ đang làm với **phiên bản dữ liệu đã điều chỉnh**, không trộn hai bộ dữ kiện trong một phép đối soát.

### Bài 1 — Tạo PivotTable và nhận biết lỗi lọc

Hãy tạo PivotTable với **StoreID** ở Rows, **MonthKey** ở Columns, **AmountVND** ở Values và **Status = PAID**.

1. Viết doanh thu tháng 10 và tháng 11 của CN01, CN02, CN03.
2. Tính grand total của hai tháng và số đơn hợp lệ trong nguồn.
3. Nếu Pivot vô tình bao gồm CANCELLED, tháng 11 bị sai bao nhiêu VND và sẽ hiển thị giá trị nào?
4. Giải thích vì sao **Count of AmountVND** không thay cho **Sum of AmountVND**.
5. Nếu mã tháng chỉ là “10” và “11”, rủi ro nào xuất hiện khi thêm dữ liệu năm 2027?

### Bài 2 — Dựng PivotChart dễ diễn giải

Từ PivotTable của bài 1, tạo **Clustered Column**:

1. Xác định trường cho Axis, Legend, Values và Filter.
2. Ghi một tiêu đề có đủ kỳ, loại KPI và đơn vị.
3. Cho biết trục Y nên bắt đầu từ đâu khi so cột doanh thu tuyệt đối.
4. Viết hai kết luận đúng từ biểu đồ và một kết luận **chưa đủ bằng chứng**.
5. Giải thích vì sao không nên đặt **Grand Total** làm “cửa hàng thứ tư”.

### Bài 3 — Tạo heatmap theo cửa hàng và danh mục

Đối với tháng 11/2026:

1. Lập ma trận **CN01, CN02, CN03 × Phụ kiện, Gia dụng**, chỉ PAID.
2. Tính tổng theo mỗi hàng, mỗi cột và grand total.
3. Đề xuất phạm vi ô nào được dùng cho **Color Scale**; những ô nào phải loại khỏi thang màu?
4. Nếu mục tiêu là phát hiện cửa hàng **không đạt kế hoạch**, heatmap doanh thu tuyệt đối có đủ không? Cần chỉ số gì?
5. Sau refresh có thêm CN04, cần kiểm tra điều gì ở quy tắc Conditional Formatting?

### Bài 4 — Bảng mục tiêu và ba ngưỡng màu

Với mục tiêu CN01 **580.000**, CN02 **500.000**, CN03 **400.000 VND**:

1. Tính Actual, Variance và Achievement của từng cửa hàng trong tháng 11.
2. Tính các chỉ số tổng toàn chuỗi.
3. Dùng ngưỡng **>=100%: Đạt; 90%–dưới 100%: Theo dõi; dưới 90%: Cần xử lý** để xác định trạng thái.
4. Viết công thức định dạng điều kiện cho vùng **E8:E10** để đánh dấu **Achievement <90%**. Giải thích vì sao phải dùng **$E8**, không phải **$E$8**.
5. Vì sao không được dùng **AVERAGE(E8:E10)** thay cho **B11/C11**?

### Bài 5 — Thiết lập slicer và kiểm tra phạm vi

Giả sử PivotChart theo cửa hàng và PivotChart theo danh mục đều nằm trong khu vực **Khám phá**:

1. Tạo slicer StoreID và kết nối với cả hai PivotTable nếu chúng tương thích.
2. Chọn chỉ CN01; tổng hai tháng trong hai Pivot còn bao nhiêu?
3. Chọn CN01 + Phụ kiện; tổng hai tháng là bao nhiêu?
4. Trả lời thẻ KPI **“Doanh thu T11 toàn chuỗi (cố định)”** trên đầu trang có đổi không theo thiết kế phương án A.
5. Nêu cách tránh để người xem hiểu nhầm thẻ KPI cố định và biểu đồ đã lọc đang cùng phạm vi.

### Bài 6 — Lấy số Pivot bằng GETPIVOTDATA

Giả sử Pivot nguồn ở **03_Pivots!A3** và caption trường giá trị là **DoanhThuVND**:

1. Viết công thức lấy doanh thu **CN01 tháng 11/2026**.
2. Giá trị mong đợi là bao nhiêu?
3. Khi slicer chỉ chọn CN02, công thức yêu cầu CN01 có thể trả gì và vì sao?
4. Nêu khác biệt chính giữa GETPIVOTDATA và SUMIFS khi người xem đổi slicer.
5. Có nên biến mọi lỗi GETPIVOTDATA thành **0 VND** không?

### Bài 7 — Kiểm tra một bản dữ liệu điều chỉnh

Sau bản mẫu, nguồn được duyệt bổ sung **O014**: ngày 30/11/2026, CN03, Phụ kiện, AmountVND **80.000**, PAID.

1. Tính doanh thu PAID tháng 11, cả hai tháng và của CN03 trong tháng 11.
2. Tính doanh thu Phụ kiện tháng 11 và tổng Actual–Target tháng 11.
3. Tính Achievement toàn chuỗi và CN03, cho biết trạng thái màu có đổi không.
4. Liệt kê các bước phải kiểm tra khi PivotChart không hiện giao dịch mới.
5. Đề xuất metadata cần thay đổi trước khi công bố bản điều chỉnh.

### Bài 8 — Đánh giá chất lượng một dashboard

Một dashboard có các lỗi sau:

- PivotChart 1 lọc Status = PAID, PivotChart 2 để mọi trạng thái.
- Chỉ có slicer StoreID nối PivotChart 1.
- Trục Y của biểu đồ cột bắt đầu từ 450.000.
- Icon Set dùng ngưỡng tương đối top/bottom 33% để ghi “đạt”.
- Thẻ KPI toàn chuỗi lấy từ SUMIFS cố định nhưng nhãn là “theo bộ lọc”.
- Dòng “Cập nhật 09:00” lấy từ công thức NOW() khi người dùng mở file.

Hãy xác định **ít nhất sáu lỗi**, giải thích rủi ro ra quyết định và đề xuất cách sửa trước khi nghiệm thu.

### Gợi ý tự đối chiếu

- **Bài 1:** CN01 **500.000/600.000**, CN02 **400.000/480.000**, CN03 **300.000/340.000 VND** theo tháng 10/11. Grand Total **2.620.000**, gồm 12 đơn PAID trong bộ mẫu. Nếu bỏ filter, tháng 11 thành **1.600.000**, cao hơn đúng **180.000 VND**. Count đếm giá trị/dòng, không cộng tiền. Tháng không kèm năm khiến dữ liệu 2026 và 2027 bị gộp sai.
- **Bài 2:** Axis = StoreID, Legend = MonthKey, Values = Sum of AmountVND, Filter = Status PAID. Tiêu đề gợi ý: **“Doanh thu bán sau chiết khấu (VND) theo cửa hàng · T10–T11/2026 · PAID”**. Trục Y của cột nên bắt đầu **0**. Kết luận đúng: cả ba cửa hàng tăng doanh thu; CN01 tăng **100.000 VND** so tháng 10. Chưa thể kết luận doanh thu tăng do quảng cáo nếu không có bằng chứng bổ sung. Grand Total là tổng các cửa hàng, không cùng cấp so sánh.
- **Bài 3:** CN01 Phụ kiện/Gia dụng **260.000/340.000**; CN02 **160.000/320.000**; CN03 **90.000/250.000**. Tổng theo hàng **600.000, 480.000, 340.000**; theo cột **510.000, 910.000**, toàn bảng **1.420.000 VND**. Chỉ áp thang màu cho sáu ô chi tiết, không gồm tổng. Muốn kiểm tra đạt kế hoạch phải có **Actual/Target hoặc Variance**. Sau refresh phải xem **Applies to**, các cửa hàng mới và màu của grand total.
- **Bài 4:** CN01: Actual **600.000**, Target **580.000**, Variance **+20.000**, Achievement **103,45%**, Đạt. CN02: **480.000/500.000**, **−20.000**, **96,00%**, Theo dõi. CN03: **340.000/400.000**, **−60.000**, **85,00%**, Cần xử lý. Tổng: **1.420.000/1.480.000**, **−60.000**, **95,95%**. Quy tắc đỏ ví dụ: **=IFERROR($E8<0.9,FALSE)** áp E8:E10; dấu $ giữ cột E còn hàng thay. Không AVG tỷ lệ vì mục tiêu các chi nhánh khác nhau.
- **Bài 5:** Chọn CN01: tổng hai tháng **1.100.000 VND**. Chọn CN01 + Phụ kiện: **200.000 + 260.000 = 460.000 VND**. Theo phương án A, thẻ KPI cố định toàn chuỗi tháng 11 **vẫn 1.420.000 VND**; chỉ biểu đồ thuộc vùng khám phá bị lọc. Gắn nhãn **“Toàn chuỗi cố định”** và **“Phạm vi đang chọn”**, không giả định tất cả visual có cùng filter context.
- **Bài 6:** Công thức mẫu **=GETPIVOTDATA("DoanhThuVND",'03_Pivots'!$A$3,"StoreID","CN01","MonthKey","2026-11")**, kết quả **600.000 VND** khi Pivot có giá trị đó. Nếu slicer chỉ CN02, CN01 bị lọc khỏi Pivot nên có thể trả **#REF!**. GETPIVOTDATA lấy trạng thái Pivot hiện tại; SUMIFS theo điều kiện viết trong công thức và không tự nhận slicer. Không đổi lỗi thành 0 nếu chưa xác nhận dữ liệu 0 thật.
- **Bài 7:** Doanh thu T11 thành **1.500.000 VND**, cả hai tháng **2.700.000 VND**, CN03 T11 **420.000 VND**, Phụ kiện T11 **590.000 VND**. Tổng Actual − Target **+20.000 VND**; Achievement toàn chuỗi **101,35%**; CN03 **105,00%**, chuyển thành **Đạt**. Kiểm tra tblSales, cột MonthKey, Status, Pivot refresh, slicer, phạm vi biểu đồ và quy tắc Conditional Formatting. Phải có **phiên bản công bố mới, lý do, mốc nguồn bao phủ và thời gian refresh thực tế**.
- **Bài 8:** Hai chart khác điều kiện PAID nên không đối soát; slicer chỉ lọc một chart; trục cột bị cắt có thể phóng đại; Icon Set phân vị không đại diện mục tiêu; KPI tĩnh nhưng nhãn nói theo filter; NOW() chỉ là giờ tính lại, không phải mốc nguồn. Sửa KPI/filter cùng phạm vi, trục 0, dùng ngưỡng Actual/Target đã duyệt, làm rõ khối cố định/khám phá và lấy refresh từ log lần chạy thành công.

**Ghi nhớ:** Để một **PivotChart và dashboard có định dạng điều kiện** giúp ra quyết định đáng tin, hãy bắt đầu từ **Table nguồn đúng grain và KPI được duyệt**, sau đó tạo PivotTable có **SUM và bộ lọc đúng**, chọn biểu đồ trả lời câu hỏi, tô màu theo **ý nghĩa kinh doanh thay vì thứ hạng ngẫu nhiên**, và bảo đảm người dùng biết rõ **phạm vi slicer, kỳ và trạng thái dữ liệu**. Sau mỗi lần cập nhật, kiểm tra **nguồn → Pivot → PivotChart → bảng mục tiêu → dashboard**, đối soát grand total và thử cách người dùng đọc kết quả trước khi công bố.





