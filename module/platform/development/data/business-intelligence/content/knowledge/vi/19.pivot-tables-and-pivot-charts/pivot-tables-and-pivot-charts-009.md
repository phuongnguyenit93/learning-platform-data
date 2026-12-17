# Cập nhật PivotTable sau khi thêm tháng mới và kiểm tra phạm vi nguồn

> **Chương:** PivotTable và PivotChart  
> **Phạm vi:** Business Intelligence (BI) phục vụ quyết định kinh doanh — chuẩn hóa chỉ số, lập bảng tính và báo cáo, kiểm tra số liệu, tổ chức làm mới báo cáo với Excel, Power BI, Tableau hoặc Looker.

Một PivotTable đang hiển thị tháng 01, 02 và 03 rất chính xác. Sang tháng 04, nhân viên chép thêm sáu giao dịch ở cuối sheet, bấm **Refresh**, nhưng PivotTable vẫn chỉ hiển thị đến tháng 03. Người dùng có thể kết luận sai rằng tháng 04 chưa phát sinh doanh thu. Trong thực tế, PivotTable có thể vẫn đang dùng vùng nguồn cũ `Data!$A$1:$F$11`, nên **Refresh chỉ đọc lại 10 dòng cũ** thay vì nhận thêm sáu dòng mới.

Lỗi cũng có thể tinh vi hơn: nguồn đã bao phủ tháng 04 nhưng bộ lọc vẫn chỉ chọn ba tháng cũ; cột tháng mới xuất hiện nhưng không có dữ liệu vì ngày tháng được nhập dưới dạng **text**; PivotChart chưa được cập nhật hoặc biểu đồ đã bị lọc riêng. Vì vậy, **cập nhật PivotTable không đồng nghĩa chỉ nhấn một nút Refresh**.

Quy trình đáng tin cậy là **xác nhận dữ liệu được nạp → kiểm tra phạm vi nguồn → làm mới Pivot → kiểm tra bộ lọc và nhóm tháng → đối soát số dòng, số đơn, số tiền → kiểm tra PivotChart → ghi lại mốc phát hành**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **bảng nguồn**, **vùng tham chiếu**, **Pivot cache**, **PivotTable** và **PivotChart**.
2. Kiểm tra PivotTable dùng **vùng ô cố định**, **Excel Table**, **Power Query** hay **Data Model**, từ đó chọn đúng cách cập nhật.
3. Bổ sung tháng mới mà không bỏ sót giao dịch, không đếm trùng và không ghi đè dữ liệu đã chốt.
4. Làm mới PivotTable, kiểm tra **tháng/cửa hàng mới**, các bộ lọc, slicer, timeline và nhóm năm–tháng.
5. Đối soát **Sum**, **Count**, số 0 hợp lệ, trạng thái đơn và tổng theo tháng/cửa hàng bằng đáp án độc lập.
6. Thiết kế kiểm thử nghiệm thu và quy trình làm mới lặp lại, phù hợp với báo cáo Excel và các hệ thống BI khác.

## 2. Hiểu đúng điều gì được cập nhật khi nhấn Refresh

Một PivotTable không phải bảng dữ liệu nguồn. Nó **tổng hợp** các trường lấy từ một nguồn và thường dùng **Pivot cache** lưu cấu trúc/giá trị đã được nạp để tổng hợp và lọc.

~~~text
File/CSV/DB/PQ hoặc các dòng giao dịch trên sheet
                      |
            Phạm vi nguồn thực tế
          (ví dụ A1:F11 hoặc tblOrders)
                      |
                Pivot cache
                      |
                  PivotTable
                 /          \
          Bảng số liệu     PivotChart
                 \          /
                 Bộ lọc / slicer / timeline
~~~

| Thành phần | Ví dụ | Điều gì phải đúng khi có tháng mới? |
|---|---|---|
| **Nguồn gốc** | Tệp xuất đơn hoặc bảng từ hệ thống bán hàng | Có đầy đủ giao dịch của kỳ mới, đúng snapshot/nguồn |
| **Phạm vi nguồn** | `Data!$A$1:$F$11` hoặc `tblOrders` | **Bao gồm** các dòng tháng mới và các cột cần thiết |
| **Pivot cache / dữ liệu nạp** | Tập dữ liệu Pivot dùng để tính | Đã được làm mới sau khi phạm vi/nguồn thay đổi |
| **PivotTable** | Tổng theo tháng, cửa hàng | Trường, tổng hợp, nhóm, lọc và tổng phù hợp |
| **PivotChart** | Biểu đồ cột theo tháng | Có tháng mới, nhãn và trục đúng, cùng bộ lọc với câu hỏi |
| **Bản phát hành** | Báo cáo tháng có snapshot và cutoff | Có thể tái lập số sau lần refresh |

**Refresh không phải phép màu:** nếu phạm vi nguồn vẫn thiếu hàng 12–17, PivotTable có thể làm mới thành công **một tập dữ liệu thiếu**. Nếu nguồn đã đầy đủ nhưng bộ lọc loại tháng mới, Pivot cũng có thể không hiển thị tháng 04. Đừng dùng thông báo “Refresh thành công” làm bằng chứng KPI chính xác.

### 2.1. Ba kiểu nguồn thường gặp

| Nguồn Pivot | Cách nhận dữ liệu mới | Điểm hay bị bỏ sót |
|---|---|---|
| **Vùng ô cố định** `Data!$A$1:$F$11` | Sửa **Change Data Source** để bao gồm dòng mới rồi Refresh | Pivot vẫn đọc phạm vi cũ dù sheet đã có tháng mới |
| **Excel Table** `tblOrders` | Thêm dòng **thực sự nằm trong Table** rồi Refresh Pivot | Dán dữ liệu dưới Table nhưng Table **không mở rộng** như mong đợi |
| **Power Query / kết nối / Data Model** | Làm mới truy vấn/kết nối, xác minh dữ liệu nạp rồi làm mới Pivot tương ứng | Chỉ Refresh Pivot mà chưa nạp dữ liệu mới hoặc làm mới sai thứ tự |

Tùy phiên bản Excel và cách lưu nguồn, một vài thao tác có thể tự mở rộng hoặc tự làm mới. **Không dựa vào giả định đó:** luôn kiểm tra **địa chỉ nguồn/tên Table**, số dòng, trạng thái refresh và kết quả đối soát.

## 3. Hợp đồng dữ liệu của bài toán mẫu

**Bộ dữ liệu giả lập**, độc lập với các bài thực hành khác. Một chuỗi bán hàng theo dõi **giá trị đơn đã hoàn tất theo tháng đặt hàng**, tại một snapshot thống nhất. Đây là **chỉ số vận hành**, không mặc định là doanh thu kế toán theo ngày ghi nhận.

Mỗi dòng trong sheet `Data` biểu diễn **một đơn hàng duy nhất** tại snapshot đó; `order_id` không được trùng. Dữ liệu có năm cột nhập và một cột tháng tính từ ngày đặt hàng:

| Cột | Tên trường | Kiểu và ý nghĩa |
|---|---|---|
| A | `order_id` | Mã đơn duy nhất, dạng text |
| B | `order_date_local` | Ngày đặt hàng, **ngày Excel thực** theo giờ Việt Nam |
| C | `store_id` | Mã cửa hàng |
| D | `status` | `COMPLETED`, `CANCELLED`, `PENDING` |
| E | `amount_vnd` | Giá trị đơn VND; số có thể bằng 0; ở đơn `PENDING` chỉ là giá trị tạm |
| F | `month_start` | Ngày đầu tháng suy ra từ cột B, lưu dưới dạng **date**, định dạng hiển thị `yyyy-mm` |

**Định nghĩa KPI của bài:**

\[
\text{Giá trị đơn hoàn tất của tháng}
=\sum_{\text{status=COMPLETED; month\_start=tháng}} \text{amount\_vnd}
\]

\[
\text{Số đơn hoàn tất của tháng}
=\text{COUNT(order\_id với status=COMPLETED trong tháng)}
\]

Chỉ cộng những đơn `COMPLETED`; đơn `PENDING` có giá trị tạm **không được tính**. Đơn `CANCELLED` cũng không được tính. Trong mẫu, mỗi `order_id` chỉ có một dòng; nếu nguồn thật chứa **nhiều sự kiện cho một đơn**, phải chuẩn hóa về hạt trước khi làm Pivot, không dùng Count thông thường trên bảng lịch sử thô.

**Mốc dữ liệu:** giả định có snapshot đã được duyệt tại **01/05/2026**, bao gồm toàn bộ các đơn mẫu tháng 01–04/2026. Tên và thời điểm snapshot thực tế cần được ghi lại trong báo cáo; ví dụ này không hàm ý dữ liệu vận hành hiện tại luôn đóng sổ vào ngày đó.

## 4. Bộ số trước khi thêm tháng 04

Ban đầu sheet `Data` có **10 dòng đơn**, từ dòng Excel 2 đến 11; hàng 1 là tiêu đề. Tập dữ liệu là tháng 01–03/2026:

| order_id | order_date_local | store_id | status | amount_vnd (VND) |
|---|---|---|---|---:|
| O-001 | 2026-01-05 | CH-A | COMPLETED | 300.000 |
| O-002 | 2026-01-14 | CH-B | COMPLETED | 200.000 |
| O-003 | 2026-01-23 | CH-A | CANCELLED | 0 |
| O-004 | 2026-01-28 | CH-C | COMPLETED | 100.000 |
| O-005 | 2026-02-03 | CH-A | COMPLETED | 250.000 |
| O-006 | 2026-02-12 | CH-B | COMPLETED | 150.000 |
| O-007 | 2026-02-19 | CH-C | PENDING | **90.000** |
| O-008 | 2026-03-06 | CH-A | COMPLETED | 400.000 |
| O-009 | 2026-03-15 | CH-B | CANCELLED | 0 |
| O-010 | 2026-03-22 | CH-C | COMPLETED | 350.000 |

Tạo cột F có tiêu đề `month_start`, nhập công thức tại ô F2 (nếu chưa chuyển thành Table):

~~~excel
=DATE(YEAR(B2),MONTH(B2),1)
~~~

Sao chép xuống F11 và định dạng cột F là `yyyy-mm`; **không** chuyển kết quả sang text chỉ để hiển thị tháng. Nếu đã dùng Excel Table, công thức ở cột tính toán:

~~~excel
=DATE(YEAR([@order_date_local]),MONTH([@order_date_local]),1)
~~~

Các dòng `O-001` tới `O-004` có `month_start` là ngày thật `01/01/2026`, hiển thị `2026-01`; tương tự tháng 02 và 03.

### 4.1. Đáp án trước cập nhật

| Tháng | Số đơn COMPLETED | Giá trị COMPLETED (VND) |
|---|---:|---:|
| 2026-01 | 3 | 600.000 |
| 2026-02 | 2 | 400.000 |
| 2026-03 | 2 | 750.000 |
| **Tổng trước cập nhật** | **7** | **1.750.000** |

Kiểm tra tháng 02: `250.000 + 150.000 = 400.000`. Giá trị tạm `90.000` của O-007 là `PENDING`, **không** thuộc KPI. Nếu Pivot thiếu bộ lọc `status=COMPLETED`, tổng tháng 02 có thể sai thành **490.000 VND**.

Trong workbook ban đầu, vùng có đủ **6 cột gồm F** sẽ là **`Data!$A$1:$F$11`**. Nếu chuyển đúng vùng thành Excel Table, hãy **đặt tên Table là `tblOrders`** trong Table Design (Excel có thể gán tên mặc định khác); hai dạng nguồn này có cách cập nhật khác nhau.

## 5. Dữ liệu tháng 04 được bổ sung

Tháng 04 có **6 dòng mới**, được thêm vào sau O-010. Một cửa hàng mới `CH-D` xuất hiện; một đơn `COMPLETED` có giá trị **0 VND**; một đơn `PENDING` có giá trị tạm cần loại khỏi KPI.

| order_id | order_date_local | store_id | status | amount_vnd (VND) |
|---|---|---|---|---:|
| O-011 | 2026-04-02 | CH-A | COMPLETED | 500.000 |
| O-012 | 2026-04-10 | CH-B | COMPLETED | 200.000 |
| O-013 | 2026-04-16 | CH-D | COMPLETED | 150.000 |
| O-014 | 2026-04-21 | CH-C | COMPLETED | **0** |
| O-015 | 2026-04-25 | CH-B | CANCELLED | 0 |
| O-016 | 2026-04-27 | CH-D | PENDING | **110.000** |

Với Excel Table/vùng liên tục, sáu dòng mới phải nằm ở **hàng 12–17**. Cột F tính `month_start = DATE(2026,4,1)` cho **từng dòng mới**, theo kiểu date.

### 5.1. Đáp án tháng mới

\[
\text{Giá trị tháng 04}
=500000+200000+150000+0
=\boxed{850000\ \text{VND}}
\]

\[
\text{Số đơn hoàn tất tháng 04}=4
\]

Vì vậy, tổng sau cập nhật phải là:

\[
1750000+850000=\boxed{2600000\ \text{VND}}
\]

\[
7+4=\boxed{11\ \text{đơn COMPLETED}}
\]

Về chất lượng nguồn: **16 dòng thô**, gồm **11 COMPLETED, 3 CANCELLED và 2 PENDING**. Tổng tiền **không lọc trạng thái** là `2.800.000 VND` do bao gồm hai khoản tạm `90.000 + 110.000`; con số đó **không được gắn nhãn giá trị đơn hoàn tất**.

**Hai bẫy có chủ đích:** O-014 là **một đơn hoàn tất trị giá 0** nên phải được đếm trong **Count**; O-016 là **một đơn chờ trị giá 110.000** nên không được cộng vào **Sum** hoặc Count của đơn hoàn tất.

## 6. Kiểm tra phạm vi nguồn trước khi bấm Refresh

### 6.1. Khi PivotTable dùng vùng ô cố định

Nếu trường nguồn hiện vẫn là:

~~~text
Data!$A$1:$F$11
~~~

nó chỉ bao gồm **10 dòng dữ liệu ban đầu**. Bấm Refresh vẫn không làm Excel tự ý coi các dòng `12:17` là nguồn.

Trong Excel, chọn một ô thuộc PivotTable, tìm nhóm lệnh liên quan **PivotTable Analyze/Options → Change Data Source** (tên thay đổi theo phiên bản và ngôn ngữ giao diện), xem phạm vi nguồn và sửa thành:

~~~text
Data!$A$1:$F$17
~~~

Sau đó **Refresh** PivotTable để nạp lại tập dữ liệu. Với nguồn nằm ở sheet khác hoặc workbook có nhiều Pivot, phải xác nhận bạn đang sửa **đúng PivotTable** và không phá cấu hình dùng chung.

**Không sửa nguồn thành `A:F` một cách tùy tiện**: cả cột gồm hơn một triệu hàng và những ô nhiễu có thể làm Pivot chậm hoặc gây lỗi kiểu dữ liệu. Nếu dữ liệu thường xuyên tăng, ưu tiên Excel Table có cấu trúc hoặc nguồn động được quản trị.

### 6.2. Khi PivotTable dùng Excel Table

Giả sử đã chuyển vùng ban đầu `Data!A1:F11` thành Table tên `tblOrders`. Sau khi bổ sung sáu dòng, hãy:

1. Xác nhận các ô mới thực sự **nằm trong phạm vi của `tblOrders`**. Có thể chọn một ô trong Table, mở **Table Design → Resize Table** để kiểm tra địa chỉ; giao diện có thể khác theo phiên bản.
2. Nếu Table vẫn chỉ đến hàng 11, mở rộng phạm vi để bao gồm **`Data!A1:F17`** hoặc thêm dữ liệu bằng đúng thao tác chèn dòng vào Table. Không chỉ dán nội dung vào phần đất trống phía dưới rồi mặc định nó đã thuộc Table.
3. Kiểm tra sáu dòng mới có **cột `month_start`** được tính, kiểu ngày, mã và trạng thái hợp lệ.
4. Xem lại **Change Data Source** của PivotTable: nguồn lý tưởng là **tên Table `tblOrders`**, không phải phạm vi cũ được ghi cố định khi Pivot được tạo.
5. Refresh, rồi đối soát tháng 04 và tổng.

**Phân biệt:** Excel Table giúp **phạm vi nguồn mở rộng có kiểm soát**; nó **không bảo đảm Pivot cache tự làm mới ngay**. Table mở rộng và Pivot refresh là **hai điều kiện riêng**.

### 6.3. Nếu nguồn đến từ Power Query hoặc Data Model

Nếu dữ liệu trong `tblOrders` được Power Query nạp từ tệp/DB:

- Bảo đảm truy vấn nguồn lấy được **tháng mới** và kết quả tải (*load destination*) đúng Table hoặc Data Model.
- Làm mới **kết nối/truy vấn** trước, kiểm tra số dòng và `month_start`, rồi làm mới PivotTable nếu cấu hình không tự đồng bộ.
- Nút **Refresh All** có thể hỗ trợ cả chuỗi, nhưng quá trình refresh nền, lỗi kết nối và phụ thuộc dữ liệu có thể khác nhau theo workbook. Chỉ coi hoàn tất khi **mọi nguồn liên quan đã thành công** và số liệu đạt đối soát.
- Nếu Pivot dựa trên **Data Model**, nguồn Pivot không hiện là một dải `A1:F17` để sửa trực tiếp; phải xác nhận bảng/quan hệ nạp vào model, bộ lọc và measure.

Không thay đổi kiến trúc nguồn chỉ để nhìn thấy một tháng mới. Chọn đúng lớp đang thiếu dữ liệu: **nguồn xuất → Table/query → cache/model → Pivot → biểu đồ**.

## 7. Tạo PivotTable mẫu và cấu hình đúng KPI

Để dựng bài tập trên `tblOrders`:

1. Chọn một ô trong `tblOrders` → **Insert → PivotTable**. Chọn nguồn là Table `tblOrders` và đặt Pivot trên sheet `PivotReport` riêng.
2. Đưa `month_start` vào **Rows**; định dạng tháng `yyyy-mm` hoặc `mmm yyyy` phù hợp. Nếu dùng `order_date_local` thay vì `month_start`, cần kiểm tra tính năng **Group → Months + Years** (mục 9).
3. Đưa `store_id` vào **Columns** để đối chiếu cửa hàng.
4. Đưa `amount_vnd` vào **Values**, chọn **Sum**, không để `Count` theo mặc định do cột tiền đang ở dạng text.
5. Đưa `status` vào **Filters** và chọn **chính xác `COMPLETED`**.
6. Bật **Grand Totals** cho hàng/cột theo mục đích. Định dạng tiền là **VND**; có thể hiển thị nghìn VND nếu tiêu đề ghi đơn vị và phép đổi rõ.
7. Sau khi thêm tháng 04, **Refresh** và kiểm tra hàng 2026-04 cũng như cột `CH-D`.

Nên tạo một PivotTable thứ hai hoặc thêm một measure `Count of order_id` trong **Values** để kiểm tra **số đơn hoàn tất**; không suy số đơn từ số ô có tiền khác 0.

**Lưu ý cho nhiều measure:** nếu dùng cùng lúc Sum và Count trong một Pivot, Excel có thể thêm trường `Values` vào Rows/Columns làm layout phức tạp. Cần ghi rõ measure nào là **tiền (VND)** và measure nào là **số lượng (đơn)**. Hai Pivot đơn giản thường dễ kiểm tra hơn trong bài thực hành.

### 7.1. Kết quả Pivot tiền sau khi cập nhật

Bảng minh họa dưới đây đã **quy đổi sang nghìn VND** để dễ đọc; ví dụ `300` nghĩa là **300.000 VND**. Nếu Pivot trong Excel đang tính trực tiếp `SUM(amount_vnd)`, giá trị lưu và tổng vẫn là **VND** (300.000, không phải 300); muốn trình bày nghìn VND phải dùng định dạng hiển thị có quy đổi hoặc số đo trình bày phù hợp và ghi rõ đơn vị, **không chia sửa dữ liệu nguồn tùy tiện**. Dấu “—” nghĩa là **không có dòng COMPLETED của tổ hợp tháng–cửa hàng**, khác với số **0** hợp lệ.

| Tháng | CH-A | CH-B | CH-C | CH-D | Tổng (nghìn VND) |
|---|---:|---:|---:|---:|---:|
| 2026-01 | 300 | 200 | 100 | — | **600** |
| 2026-02 | 250 | 150 | — | — | **400** |
| 2026-03 | 400 | — | 350 | — | **750** |
| **2026-04** | **500** | **200** | **0** | **150** | **850** |
| **Tổng** | **1.450** | **550** | **450** | **150** | **2.600** |

Trên PivotTable thực, tùy chọn **For empty cells show** có thể khiến ô không có bản ghi để trống hoặc hiện ký hiệu được cấu hình. Đừng tự coi blank là bằng 0 được xác minh: **CH-C tháng 04 có một đơn COMPLETED giá trị 0**, còn **CH-B tháng 03 không có đơn COMPLETED**. Hai tổ hợp có tổng tiền “thấp” nhưng bản chất khác nhau.

### 7.2. Kết quả Pivot đếm đơn

| Tháng | CH-A | CH-B | CH-C | CH-D | Tổng số đơn |
|---|---:|---:|---:|---:|---:|
| 2026-01 | 1 | 1 | 1 | — | **3** |
| 2026-02 | 1 | 1 | — | — | **2** |
| 2026-03 | 1 | — | 1 | — | **2** |
| **2026-04** | **1** | **1** | **1** | **1** | **4** |
| **Tổng** | **4** | **3** | **3** | **1** | **11** |

Để ra bảng này, đặt `order_id` trong **Values** và chọn **Count**, đồng thời giữ `status=COMPLETED`. Kết quả `CH-C, 2026-04 = 1` chứng minh bản ghi O-014 vẫn hiện diện dù tiền bằng 0.

**Count khác Distinct Count:** Count đếm dòng `order_id` không rỗng trong phạm vi hiện tại. Nếu lịch sử đơn có trùng, Count có thể bị thổi phồng; `Distinct Count` thường cần Data Model hoặc một cách xử lý tương đương. Nhưng ngay cả Distinct Count cũng **không tự sửa việc Sum bị đếm trùng**; phải xử lý hạt dữ liệu.

## 8. Thao tác Refresh chính xác và các tín hiệu phải kiểm tra

### 8.1. Refresh một PivotTable

Khi nguồn đã đầy đủ, chọn một ô trong Pivot → **PivotTable Analyze/Options → Refresh**, hoặc dùng lệnh **Refresh** từ menu ngữ cảnh. Excel đọc lại dữ liệu từ nguồn được cấu hình.

Kiểm tra ngay sau đó:

- **Hàng tháng 2026-04** có xuất hiện không?
- **Cửa hàng CH-D** mới có trong cột và nằm đúng phạm vi quyền không?
- **Tổng tháng 04 = 850.000 VND** và Count = 4 không?
- **Tổng toàn kỳ = 2.600.000 VND**, Count = 11 không?
- Bộ lọc `status` vẫn chỉ `COMPLETED` chứ không tự bị chọn `All`?
- Các ô có giá trị 0/blank có được trình bày theo đúng ý nghĩa không?

Không tự động coi hai lần nhấn Refresh là khắc phục vấn đề. Nếu tháng vẫn thiếu, cần xem **nguồn → bộ lọc → grouping → refresh status** theo thứ tự chẩn đoán.

### 8.2. Refresh All khác kiểm tra hoàn tất

Với workbook có nhiều Pivot và truy vấn:

1. Xác minh danh sách truy vấn/kết nối cần làm mới.
2. Chọn **Data → Refresh All** theo quy trình vận hành đã thống nhất.
3. Chờ **kết quả thành công thật sự** ở các nguồn liên quan; lưu ý tính năng background refresh có thể khiến quá trình còn chạy khi người dùng đã tiếp tục thao tác.
4. Kiểm tra dữ liệu nạp, số dòng, bảng nguồn/Table, từng Pivot quan trọng và PivotChart; không giả định các Pivot cùng cache hoặc cùng snapshot.
5. Nếu dùng nguồn kết hợp, xác nhận **kỳ và thời điểm** của từng nguồn tương thích trước khi đối chiếu.

Một màn hình “đã cập nhật” nhưng có một truy vấn thất bại có thể đang trộn dữ liệu **tháng mới của nguồn A** với **tháng cũ của nguồn B**. Cần nhãn trạng thái và chặn công bố số chính thức khi kiểm tra completeness không đạt.

## 9. Khi tháng mới vẫn chưa xuất hiện dù nguồn đã mở rộng

### 9.1. Bộ lọc tháng chưa bao gồm giá trị mới

Nếu người lập báo cáo trước đây **tích riêng** 2026-01, 2026-02 và 2026-03, sau Refresh mục 2026-04 có thể đã có trong nguồn/cache nhưng **chưa được chọn**.

Cách kiểm tra:

1. Mở filter của `month_start` hoặc trường tháng đang dùng.
2. Tìm `2026-04` trong danh sách item.
3. Xem điều kiện lựa chọn hiện hành, **slicer** và **timeline**; có thể chúng đang khóa tới tháng 03.
4. Chọn đúng phạm vi kỳ báo cáo, không tự chọn “All” nếu người dùng chỉ có quyền hoặc chỉ yêu cầu một kỳ cụ thể.
5. Đọc lại tổng; nếu sau mở filter mới đạt 2.600.000 VND, lỗi trước đó là **lọc**, không phải không có dữ liệu.

**Một cảnh báo:** trường tháng mới không hiện trong danh sách filter có thể do **Pivot chưa nhận nguồn** hoặc **giá trị ngày không hợp lệ**. Đừng ngay lập tức sửa filter mà bỏ kiểm tra kiểu ngày.

### 9.2. Slicer và timeline có thể giữ trạng thái cũ

Slicer/timeline không chỉ là trang trí. Nếu một slicer `store_id` được chọn chỉ CH-A, tổng sẽ là **1.450.000 VND** thay vì 2.600.000 VND. Nếu timeline khóa đến 31/03/2026, tháng 04 sẽ bị ẩn.

Nếu một slicer điều khiển nhiều Pivot, cần kiểm tra **Report Connections/PivotTable Connections** để biết nó đang ảnh hưởng tới Pivot nào. Không suy hai Pivot cùng bộ lọc chỉ vì đặt cạnh nhau.

### 9.3. Nhóm ngày theo tháng nhưng quên năm

Khi sử dụng `order_date_local` trực tiếp trong Rows, Excel có thể hỗ trợ nhóm ngày:

- **Months** để xem tháng.
- **Years + Months** để phân biệt cùng tên tháng của nhiều năm.

Nếu chỉ nhóm theo **Months** trên nguồn chứa cả 2025 và 2026, “Jan” có thể là tổng **tháng 01 của hai năm**, không phải Jan 2026. Đối với báo cáo phát hành, ưu tiên có trường `month_start` là **ngày đầu tháng thật**, dễ dùng làm khóa năm–tháng; không dùng chuỗi `"Jan"` làm khóa kỳ.

Nếu Group không hoạt động, kiểm tra cột ngày có **ô trống, lỗi hoặc chuỗi text**; không sửa bằng cách đổi format hiển thị khi giá trị bên trong không phải ngày. Việc dùng `TEXT(date,"yyyy-mm")` tạo **text** và có thể hỗ trợ nhãn, nhưng không tự thay thế một **dimension thời gian đúng kiểu date** cho sort, filtering hoặc timeline.

### 9.4. Tưởng giá trị cũ trên filter là dữ liệu hiện tại

Pivot cache có thể **giữ các item đã biến mất khỏi nguồn** trong dropdown lọc. Sự xuất hiện một tên tháng cũ **không chứng minh** tháng đó còn dòng dữ liệu. Tùy trường hợp, có thể kiểm tra tùy chọn **Number of items to retain per field** trong PivotTable Options → Data và làm mới để bỏ các item không còn dùng. Điều này **không phải giải pháp cho nguồn thiếu tháng mới**.

Chỉ số đúng là **số dòng và số tiền trong phạm vi dữ liệu**, không phải số nhãn hiện trong bộ lọc.

## 10. Đối soát Pivot bằng công thức không phụ thuộc bố cục Pivot

Với `tblOrders`, công thức kiểm tra từ nguồn ở các ô **ngoài Table** và ngoài vùng Pivot:

### 10.1. Đếm dòng thô và phân loại trạng thái

~~~excel
=ROWS(tblOrders[order_id])
~~~

Kết quả sau cập nhật: **16 dòng**. Trước cập nhật: **10 dòng**.

~~~excel
=COUNTIFS(tblOrders[status],"COMPLETED")
~~~

Kết quả **11 đơn**.

~~~excel
=COUNTIFS(tblOrders[status],"CANCELLED")
~~~

Kết quả **3 đơn**.

~~~excel
=COUNTIFS(tblOrders[status],"PENDING")
~~~

Kết quả **2 đơn**. Kiểm tra **11 + 3 + 2 = 16** để phát hiện trạng thái lạ hoặc dữ liệu bị thiếu/đếm trùng.

### 10.2. Kiểm tra tổng tiền và riêng tháng 04

~~~excel
=SUMIFS(tblOrders[amount_vnd],tblOrders[status],"COMPLETED")
~~~

Kết quả **2.600.000 VND**.

~~~excel
=SUMIFS(
    tblOrders[amount_vnd],
    tblOrders[status],"COMPLETED",
    tblOrders[month_start],DATE(2026,4,1)
)
~~~

Kết quả **850.000 VND**.

~~~excel
=COUNTIFS(
    tblOrders[status],"COMPLETED",
    tblOrders[month_start],DATE(2026,4,1)
)
~~~

Kết quả **4 đơn**. Nếu Pivot hiển thị 0 cho tháng 04 nhưng những công thức này đúng, hãy tìm vấn đề **Pivot source/filter/grouping/cache**. Nếu công thức từ Table cũng thiếu tháng 04, hãy tìm vấn đề **Table chưa mở rộng, ngày tháng sai hoặc dữ liệu chưa nạp**.

### 10.3. Kiểm thử đặc biệt: số 0 thật khác tổ hợp không có dòng

~~~excel
=SUMIFS(
    tblOrders[amount_vnd],
    tblOrders[status],"COMPLETED",
    tblOrders[store_id],"CH-C",
    tblOrders[month_start],DATE(2026,4,1)
)
~~~

Kết quả **0 VND**, nhưng công thức đếm:

~~~excel
=COUNTIFS(
    tblOrders[status],"COMPLETED",
    tblOrders[store_id],"CH-C",
    tblOrders[month_start],DATE(2026,4,1)
)
~~~

phải trả **1 đơn**. Đây là phép kiểm tra chống diễn giải “không có dòng” khi thực sự có **một đơn hợp lệ bằng 0**.

**Lưu ý:** `SUMIFS` của một tập hoàn toàn không có dòng khớp cũng trả số 0. Vì vậy **muốn phân biệt ZERO và NO_ROWS phải dùng thêm Count**, không chỉ dựa vào Sum.

### 10.4. Đối chiếu kết quả Pivot với công thức

Không lấy một ô như `PivotReport!F10` làm chuẩn kiểm thử lâu dài nếu layout Pivot có thể thêm tháng/cửa hàng; vị trí Grand Total có thể dịch. Có thể:

- Đọc **nhãn hàng/cột** khi nghiệm thu hoặc dùng `GETPIVOTDATA` để lấy đúng trường và item theo cấu trúc Pivot.
- Hoặc dùng **bảng kiểm tra độc lập bằng SUMIFS/COUNTIFS** từ Table nguồn, so với số Pivot hiển thị.
- Lưu kết quả theo **tháng, cửa hàng, bộ lọc, đơn vị và snapshot**; không chỉ so một Grand Total.

`GETPIVOTDATA` phụ thuộc tên trường, vị trí Pivot và cấu hình cụ thể; cần kiểm tra công thức sinh ra trên workbook thật, nhất là khi có thêm trường Values hoặc đổi nhãn.

## 11. PivotChart: kiểm tra cả biểu đồ sau khi có tháng mới

Một PivotChart được liên kết với PivotTable có thể thay đổi dữ liệu theo refresh và bộ lọc, nhưng **không có nghĩa mọi yếu tố hiển thị đều tự đúng**. Nếu mục tiêu là so sánh **tổng từng tháng**, nên tạo Pivot với Rows là tháng và Values là Sum, không đưa cửa hàng vào Columns; hoặc dùng biểu đồ cột chồng có các thành phần cửa hàng và kiểm tra **tổng chồng**. Biểu đồ cột nhóm theo cửa hàng thể hiện từng cửa hàng, không có một cột riêng bằng tổng tháng trừ khi được thiết kế như vậy.

### 11.1. Checklist cho biểu đồ tháng

1. Trục X hiển thị **2026-01, 2026-02, 2026-03, 2026-04** theo thứ tự thời gian; không sắp chữ `Apr, Feb, Jan, Mar`.
2. Trục Y là **giá trị đơn hoàn tất (VND)** hoặc đơn vị được công bố, không phải `Count of amount`.
3. Tháng 04 có số **850.000 VND**, không phải 960.000 VND (nếu vô tình cộng khoản PENDING 110.000).
4. Nếu biểu đồ cột thể hiện độ lớn tuyệt đối, nên giữ **mốc 0** và hiển thị đơn vị. Không cắt trục rồi làm tháng mới trông tăng nhiều lần.
5. Bộ lọc của chart phải nhất quán với PivotTable được dùng để kiểm tra; nếu chart dùng field buttons/slicer riêng, ghi rõ.
6. Kiểm tra **mã màu, legend, dòng tổng, các tháng không có dữ liệu và giá trị 0**.
7. Nếu đó là **biểu đồ thường (không phải PivotChart)** lấy từ một dải ô cố định, cần kiểm tra lại **chart source data range**; nó có thể vẫn chỉ đến tháng 03.

**Một phép diễn giải hợp lệ:** tháng 04 đạt 850.000 VND, tăng **100.000 VND** so tháng 03 là 750.000 VND:

\[
\frac{850000-750000}{750000}\times100\%
\approx \boxed{13,33\%}
\]

Đây là biến động giá trị **đơn COMPLETED theo tháng đặt hàng** trong dữ liệu mẫu. Không tự suy ra tỷ lệ chuyển đổi, số khách duy nhất hay lợi nhuận khi nguồn chưa có các trường tương ứng.

### 11.2. Ngăn “đúng bảng, sai biểu đồ”

Nếu PivotTable đã có tháng 04 nhưng PivotChart chưa có, hãy kiểm tra:

- Chart có thực sự liên kết **đúng PivotTable** vừa refresh không?
- Bộ lọc/chart field button có đang ẩn tháng 04 hoặc CH-D không?
- Trục ngày, nhóm năm–tháng và **Show items with no data** có làm biểu đồ khó đọc không?
- Nếu xuất PDF/ảnh, số và nhãn trong bản xuất có cùng thời điểm với số đã nghiệm thu trên Pivot?

Một bản xuất tĩnh không tự thay đổi theo nguồn. Phải **xuất lại sau khi hoàn tất refresh và nghiệm thu**.

## 12. Những lỗi thường gặp và cách phân loại

| Triệu chứng | Nguyên nhân có thể | Cách xác nhận | Cách sửa |
|---|---|---|---|
| Refresh xong vẫn không có 2026-04 | Source còn `A1:F11` | Change Data Source; số dòng đọc được | Mở rộng đến `A1:F17` hoặc dùng `tblOrders` |
| Excel Table có hàng mới nhưng Pivot cũ | Cache chưa refresh | So Table và Pivot; xem thời điểm refresh | Refresh Pivot sau khi kiểm tra Table |
| Dán dòng mới nhưng Table không tăng | Dán ngoài Table | Table Design → Resize Table; `ROWS(tblOrders[order_id])` | Mở rộng Table có kiểm soát |
| Tháng 04 có trong nguồn nhưng không thấy ở Pivot | Filter/slicer/timeline đang chọn tháng cũ | Mở filter và Report Connections | Cập nhật lọc đúng yêu cầu/đúng quyền |
| Pivot có tên tháng Apr nhưng tổng 0/blank | Date bị text, grouping sai, status bị lọc hoặc tháng không có dòng hợp lệ | Kiểm tra ngày thực, status và COUNTIFS | Sửa kiểu date, filter hoặc dữ liệu nguồn |
| Một tháng “Jan” gộp 2025 và 2026 | Chỉ Group Months, quên Years | Xem nhóm ngày trong Rows | Group Years + Months hoặc dùng `month_start` |
| Grand Total tăng bất thường | Quên status COMPLETED, đếm trùng đơn hoặc nhiều snapshot | So status counts, khóa, nguồn | Lọc trạng thái và chuẩn hóa grain |
| Sum thành Count khi thêm cột số | `amount_vnd` bị nhập dạng text | Value Field Settings, ISNUMBER, kiểu nguồn | Chuẩn hóa kiểu số, đặt Sum và refresh |
| Có các tháng cũ trong dropdown | Cache giữ old items | Đối chiếu dữ liệu thật với dropdown | Quản lý retained items nếu cần, không sửa sai nguồn |
| CH-D có trong Pivot nhưng không hiện trên biểu đồ | Chart filter, range hoặc legend không phù hợp | Kiểm tra chart source/field buttons | Sửa nguồn biểu đồ, bộ lọc, nhãn |
| Số Excel khác dashboard Power BI | Khác snapshot, KPI, timezone, status, scope | So hợp đồng KPI, cutoff, quyền | Đối soát cùng nguồn và định nghĩa |
| Refresh báo thành công nhưng PQ chưa tải xong | Trình tự làm mới/refresh nền | Kiểm tra query/load status và dữ liệu Table | Chạy đúng thứ tự và chặn phát hành khi nguồn chưa xong |

Đừng chữa sai phạm vi bằng cách **gõ trực tiếp số 850.000 vào PivotTable**. Pivot là đầu ra tổng hợp, không phải nơi sửa dữ liệu nguồn. Các chỉnh sửa kiểu đó có thể không được cho phép hoặc biến mất ở lần Refresh sau.

## 13. Quy trình làm mới hằng tháng có kiểm soát

Một SOP (quy trình chuẩn) có thể dùng như sau:

~~~text
BƯỚC 1. Nhận dữ liệu tháng mới và snapshot được duyệt
   |
   v
BƯỚC 2. Kiểm tra schema, ngày, tiền, trạng thái, khóa đơn duy nhất
   |
   v
BƯỚC 3. Nạp vào đúng Excel Table / truy vấn / Data Model
   |
   v
BƯỚC 4. Kiểm tra số dòng nguồn, tháng mới, store mới và miền nguồn
   |
   v
BƯỚC 5. Refresh nguồn liên quan rồi Refresh Pivot/cache
   |
   v
BƯỚC 6. Kiểm tra bộ lọc, slicer/timeline, năm-tháng, Sum và Count
   |
   v
BƯỚC 7. Đối soát từng tháng/cửa hàng và Grand Total với chuẩn độc lập
   |
   v
BƯỚC 8. Kiểm tra PivotChart, đơn vị, mốc và bản xuất
   |
   v
BƯỚC 9. Lưu bằng chứng, snapshot, phiên bản và phát hành
~~~

### 13.1. Điều kiện chặn phát hành

Nên coi các trường hợp sau là **BLOCKED** thay vì “chấp nhận với ghi chú” nếu báo cáo được dùng ra quyết định:

- Thiếu tháng hoặc cửa hàng dự kiến mà không có giải thích nghiệp vụ.
- Tổng số dòng/Table không khớp số đã duyệt, có `order_id` trùng hoặc status lạ chưa phân loại.
- Pivot dùng phạm vi nguồn cũ, query refresh lỗi, hoặc đang chứa hai snapshot bị cộng lặp.
- Tỷ lệ/tổng tiền không đối soát được với định nghĩa KPI được chứng nhận.
- Quyền dữ liệu bị áp bằng cách chỉ **ẩn Pivot item** thay vì kiểm soát ở nguồn/kết nối/tệp.
- Bản PDF/ảnh xuất trước lần refresh cuối nhưng được ghi nhãn là số đã chốt.

Khi thiếu nguồn, không thay số tháng mới bằng 0 cho đẹp; cần trạng thái **MISSING_DATA/NOT_REFRESHED** riêng. **0 hợp lệ** chỉ có nghĩa khi có dữ liệu và điều kiện xác nhận tương ứng.

### 13.2. Ghi log vận hành

Mỗi lần phát hành nên ghi ít nhất:

| Trường | Ví dụ minh họa |
|---|---|
| `report_period` | 2026-01 đến 2026-04 |
| `source_snapshot_id` | `SNAP-2026-05-01` (giả lập) |
| `source_kind` | Excel Table `tblOrders` |
| `source_range_at_release` | `Data!A1:F17` |
| `raw_row_count` | 16 |
| `completed_count` | 11 |
| `completed_value_vnd` | 2.600.000 |
| `new_month_value_vnd` | 850.000 |
| `pivot_refresh_status` | PASS sau kiểm tra |
| `chart_refresh_status` | PASS sau kiểm tra |
| `owner/approved_at` | Người duyệt và mốc thời gian thực tế |

Đây là các trường để **lưu bằng chứng**, không cần tạo thêm sheet hoặc tệp riêng trong phạm vi bài học này. Trên workbook thực, vị trí lưu log do quy trình của nhóm quyết định.

## 14. Liên hệ với báo cáo Power BI, Tableau và Looker

| Bối cảnh | Vấn đề tương tự “Pivot chưa có tháng mới” | Điểm cần kiểm tra |
|---|---|---|
| **Excel PivotTable** | Vùng cố định, Table chưa mở, cache cũ, filter tháng cũ | Source range/Table, Refresh, Rows/Columns/Values, slicer |
| **Power BI** | Dataflow/dataset/semantic model chưa refresh hoặc report filter đến tháng cũ | Lần refresh thành công, bảng fact/date dimension, quan hệ và filter context |
| **Tableau** | Extract chưa refresh hoặc filter tháng/cửa hàng giữ danh sách cũ | Data source/extract, refresh status, date fields và filters |
| **Looker** | Explore/nguồn/kho dữ liệu chưa có kỳ mới, cache hoặc bộ lọc cố định | Kỳ dữ liệu nguồn, định nghĩa measure, trường thời gian, filter và quyền |

**Điểm chung:** báo cáo không chỉ cần một lệnh làm mới mà phải chứng minh **dữ liệu mới đã vào mô hình**, **chỉ số được tổng hợp đúng** và **bộ lọc có nhận tháng mới**. Tên menu, cache và cơ chế lưu trữ khác nhau; không bê nguyên thao tác PivotTable sang các công cụ khác.

Với KPI so sánh đa công cụ, cần thống nhất **mức hạt**, `order_date_local` hay ngày ghi nhận tài chính, status tính, tiền tệ, xử lý hoàn tiền, snapshot và quyền. Nếu Excel nhóm theo **ngày đặt hàng** còn Power BI nhóm theo **ngày hoàn tất**, hai tổng theo tháng có thể khác nhau **dù cả hai hệ thống hoạt động đúng theo logic riêng**.

## 15. Tiêu chí chấp nhận có thể kiểm thử

Dùng bộ số mục 4–7 và một bản workbook thử, không phá dữ liệu chính thức.

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Trước khi thêm tháng 04, kiểm tra 10 dòng O-001–O-010 | Có đúng **10 dòng thô**, **7 COMPLETED**, tổng **1.750.000 VND** |
| **AC-02** | Bổ sung O-011–O-016 vào sheet nhưng Pivot vẫn trỏ `A1:F11` | Chẩn đoán **nguồn cố định cũ**, không tuyên bố tháng 04 không phát sinh |
| **AC-03** | Mở rộng vùng Pivot từ `A1:F11` đến `A1:F17` rồi Refresh | Pivot nhận **16 dòng thô** và có tháng **2026-04** |
| **AC-04** | Nếu nguồn là `tblOrders`, dán sáu dòng ngoài Table | Phát hiện Table chưa mở rộng qua `ROWS(tblOrders[order_id])`; sửa phạm vi trước Refresh |
| **AC-05** | Table đã tới `A1:F17` nhưng Pivot chưa Refresh | Phân biệt dữ liệu nguồn mới với cache cũ; sau Refresh kết quả đạt đáp án |
| **AC-06** | Kiểm tra phân loại status sau cập nhật | **11 COMPLETED, 3 CANCELLED, 2 PENDING**, tổng **16** |
| **AC-07** | Kiểm tra `SUMIFS` tháng 04 theo trạng thái COMPLETED | **850.000 VND**, **4 đơn**, không cộng `PENDING` O-016 **110.000** |
| **AC-08** | Đối soát tổng tháng 01–04 | Tiền **600.000 / 400.000 / 750.000 / 850.000**, tổng **2.600.000 VND** |
| **AC-09** | Đối soát tổng theo cửa hàng | CH-A **1.450.000**, CH-B **550.000**, CH-C **450.000**, CH-D **150.000 VND** |
| **AC-10** | Kiểm tra Count theo cửa hàng | CH-A **4**, CH-B **3**, CH-C **3**, CH-D **1**; toàn hệ thống **11 đơn** |
| **AC-11** | Xem CH-C tháng 04 có một đơn `COMPLETED` trị giá 0 | **Sum = 0 VND, Count = 1**; khác với tổ hợp không có đơn |
| **AC-12** | Đặt filter/timeline chỉ đến tháng 03 rồi Refresh | Nhận diện `2026-04` bị **ẩn bởi bộ lọc**; mở đúng kỳ và kiểm tra lại tổng |
| **AC-13** | Thêm dữ liệu cùng tháng 01 của năm khác trong bản thử | Không gộp hai năm thành một “Jan”; Group **Years + Months** hoặc dùng khóa tháng đầy đủ |
| **AC-14** | Đưa ngày tháng 04 dưới dạng text hoặc để trống `month_start` | Phát hiện lỗi kiểu/kỳ, không chấp nhận nhóm sai hoặc nhãn `(blank)` như một tháng hợp lệ |
| **AC-15** | Kiểm tra PivotChart sau khi refresh và xuất PDF | Có tháng 04, giá trị **850.000**, trục và đơn vị đúng, bản xuất khớp Pivot đã duyệt |
| **AC-16** | Giả lập query nguồn thất bại nhưng Pivot cũ vẫn mở được | Trạng thái **BLOCKED/NOT_REFRESHED**, không coi số cũ là kỳ mới |
| **AC-17** | Thêm hai dòng cùng `order_id` hoặc nạp hai snapshot trong bản thử | Phát hiện mất tính duy nhất, không công bố Count/Sum bị phóng đại |
| **AC-18** | Chạy lại cùng snapshot, Table, bộ lọc và cấu hình Pivot | Tái lập **16/11 dòng**, **2.600.000 VND**, tháng 04 **850.000 VND** và log nguồn |

Với mỗi AC, lưu **đầu vào, tên Pivot, Data Source, ảnh cấu hình bộ lọc, số dòng, tổng mong đợi, tổng thực tế, snapshot, trạng thái PASS/FAIL/BLOCKED và người kiểm tra**. AC-02, AC-04, AC-12, AC-16, AC-17 là các **ca kiểm thử phát hiện lỗi**: PASS nghĩa là báo cáo **nhận diện/chặn đúng vấn đề**, không phải chấp nhận số sai.

## 16. Bài tập độc lập: Pivot tháng 09 mới và chi nhánh mới

**Dữ liệu thực hành độc lập**, không cộng với O-001–O-016. Một nhóm vận hành có sheet `PracticeData` và muốn xem **giá trị đơn COMPLETED theo tháng đặt hàng**; `order_id` là duy nhất, tiền VND, các ô ngày là **date thật** và cùng một snapshot đã chốt.

Nguồn ban đầu có **6 dòng** tháng 07–08/2026:

| order_id | order_date_local | branch_id | status | amount_vnd (VND) |
|---|---|---|---|---:|
| P-01 | 2026-07-02 | BR-X | COMPLETED | 180.000 |
| P-02 | 2026-07-13 | BR-Y | COMPLETED | 120.000 |
| P-03 | 2026-07-28 | BR-X | PENDING | 40.000 |
| P-04 | 2026-08-03 | BR-X | COMPLETED | 200.000 |
| P-05 | 2026-08-09 | BR-Y | CANCELLED | 0 |
| P-06 | 2026-08-25 | BR-Y | COMPLETED | 150.000 |

Thêm tháng 09/2026:

| order_id | order_date_local | branch_id | status | amount_vnd (VND) |
|---|---|---|---|---:|
| P-07 | 2026-09-03 | BR-X | COMPLETED | 220.000 |
| P-08 | 2026-09-10 | **BR-Z** | COMPLETED | 80.000 |
| P-09 | 2026-09-19 | BR-Y | COMPLETED | **0** |
| P-10 | 2026-09-26 | BR-Z | PENDING | **50.000** |

Giả sử bảng nguồn có cột F `month_start` và Pivot ban đầu dùng `PracticeData!$A$1:$F$7`; sau đó người học có thể chuyển bảng thành Table `tblPracticeOrders`.

**Yêu cầu:**

1. Tính số dòng nguồn trước/sau cập nhật, số `COMPLETED`, `CANCELLED`, `PENDING` sau cập nhật.
2. Giải thích vì sao Pivot trỏ `$A$1:$F$7` không hiện tháng 09 dù bấm Refresh; viết đúng phạm vi mới nếu sáu cột nằm liên tục.
3. Viết công thức `month_start` trong Table để cập nhật đúng tháng mới.
4. Tính giá trị và Count `COMPLETED` cho từng tháng 07, 08, 09 và cho toàn kỳ.
5. Tính tổng theo BR-X, BR-Y, BR-Z; phân biệt **P-09 bằng 0 nhưng là đơn hoàn tất**, **P-10 PENDING có 50.000** nhưng chưa tính.
6. Viết công thức `SUMIFS` và `COUNTIFS` để xác nhận tháng 09, không phụ thuộc vị trí Pivot.
7. Giả lập slicer đang chọn chỉ BR-X và BR-Y; cho biết vì sao BR-Z có thể bị ẩn và phải kiểm tra mục nào.
8. Nêu hai AC quan trọng khi xuất PivotChart sang PDF sau khi dữ liệu tháng 09 được thêm.

### 16.1. Gợi ý tự đối chiếu

- Nguồn **trước**: 6 dòng; **sau**: 10 dòng; sau cập nhật có **7 COMPLETED, 1 CANCELLED, 2 PENDING**.
- Nguồn tĩnh trước: `PracticeData!$A$1:$F$7`; phải bao gồm **`PracticeData!$A$1:$F$11`** sau khi có P-07…P-10. Nếu dùng Table, phải xác nhận Table đã mở rộng rồi Refresh Pivot.
- `month_start` trong Table:

~~~excel
=DATE(YEAR([@order_date_local]),MONTH([@order_date_local]),1)
~~~

- **Tháng 07:** 180.000 + 120.000 = **300.000 VND**, **2 đơn**.
- **Tháng 08:** 200.000 + 150.000 = **350.000 VND**, **2 đơn**.
- **Tháng 09:** 220.000 + 80.000 + 0 = **300.000 VND**, **3 đơn**.
- **Tổng** = **950.000 VND**, **7 đơn**. Tổng tiền mọi trạng thái là **1.040.000 VND**, cao hơn **90.000** từ hai khoản PENDING `40.000 + 50.000`.
- **BR-X:** 180.000 + 200.000 + 220.000 = **600.000 VND**, 3 đơn. **BR-Y:** 120.000 + 150.000 + 0 = **270.000 VND**, 3 đơn. **BR-Z:** **80.000 VND**, 1 đơn.
- Hai công thức kiểm tra tháng 09:

~~~excel
=SUMIFS(tblPracticeOrders[amount_vnd],tblPracticeOrders[status],"COMPLETED",tblPracticeOrders[month_start],DATE(2026,9,1))
~~~

~~~excel
=COUNTIFS(tblPracticeOrders[status],"COMPLETED",tblPracticeOrders[month_start],DATE(2026,9,1))
~~~

Lần lượt trả **300.000** và **3**.
- Nếu slicer chỉ chọn BR-X/BR-Y, dữ liệu BR-Z vẫn có thể **đã nạp** nhưng bị ẩn. Kiểm tra slicer, Report Connections và danh sách giá trị mới; kiểm tra phạm vi quyền trước khi thay bộ lọc.
- Hai AC có thể là: **(a)** PivotChart có tháng 09 với **300.000 VND**, đúng thứ tự và cùng filter; **(b)** bản PDF xuất **sau refresh**, có kỳ, mốc dữ liệu, đơn vị và tổng **950.000 VND** khớp Pivot đã duyệt.

## 17. Checklist bàn giao PivotTable sau khi thêm tháng mới

- [ ] Đã xác nhận tháng mới **thực sự tồn tại trong nguồn gốc**, đúng snapshot và cutoff?
- [ ] Bảng nhập có **một dòng/đơn**, mã duy nhất, kiểu ngày, tiền và trạng thái đúng?
- [ ] Đã có `month_start` là **ngày đầu tháng thực**, không phải chuỗi tháng khó sắp xếp?
- [ ] Pivot dùng vùng cố định, Excel Table, Power Query hay Data Model? Đã xác định đúng lớp cần refresh?
- [ ] Nếu nguồn là range, đã kiểm tra **Change Data Source** có gồm dòng mới?
- [ ] Nếu nguồn là Table, đã xác nhận **dòng mới nằm trong Table** và cột tính toán được điền?
- [ ] Nếu qua Power Query, truy vấn đã thực sự nạp tháng mới, không lỗi hoặc còn chạy nền?
- [ ] Đã **Refresh Pivot** sau khi nguồn đúng và ghi trạng thái refresh?
- [ ] Field `status` còn lọc đúng `COMPLETED`, Value Field Settings là **Sum** cho tiền và **Count** cho đơn?
- [ ] Filter, slicer, timeline và Report Connections có bao gồm **kỳ/cửa hàng mới** theo đúng phạm vi quyền?
- [ ] Nếu nhóm theo ngày, đã kiểm tra **Years + Months** để không gộp cùng tên tháng giữa các năm?
- [ ] Đã phân biệt **không có dòng**, **số tiền 0 hợp lệ**, **thiếu dữ liệu** và **dữ liệu chờ**?
- [ ] Có phép đối soát độc lập bằng `ROWS`, `COUNTIFS`, `SUMIFS` và phép cộng tay?
- [ ] Tổng theo tháng bằng tổng theo cửa hàng và bằng Grand Total trên cùng snapshot?
- [ ] PivotChart có **tháng mới, nhãn, trục, đơn vị và filter** đúng, không dùng ảnh/PDF cũ?
- [ ] Đã chặn phát hành khi nguồn thiếu, khóa trùng, query lỗi hoặc số tổng không hòa giải?
- [ ] Đã lưu tên nguồn, phạm vi/phiên bản, tháng mới, số dòng, số KPI và bằng chứng nghiệm thu?

**Ghi nhớ:** **Thêm dòng mới, mở rộng nguồn và Refresh PivotTable là ba việc khác nhau.** Hãy kiểm tra **Data Source thực tế**, không chỉ nhìn hàng mới trên sheet; xác nhận **tháng và cửa hàng mới không bị bộ lọc ẩn**; đối soát **Sum, Count, trạng thái và số 0 hợp lệ** trước khi tin PivotChart hoặc phát hành báo cáo. Một PivotTable được cập nhật đúng không chỉ hiển thị tháng mới, mà còn chứng minh các con số phản ánh **đúng tập dữ liệu và đúng định nghĩa KPI**.
