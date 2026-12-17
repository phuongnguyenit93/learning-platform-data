# Đối chiếu bảng tổng hợp, biểu đồ và slicer khi lọc hoặc thêm dữ liệu

## 1. Vì sao bảng tổng hợp và biểu đồ có thể cho kết quả khác nhau?

Một quản lý mở dashboard Google Sheets, thấy PivotTable báo doanh thu đã thanh toán là **8.600.000 VND**, biểu đồ tháng hiển thị **7.000.000 VND ở tháng 6** và **1.600.000 VND ở tháng 7**. Người dùng chọn slicer **Bắc**, PivotTable đổi còn **4.100.000 VND**, nhưng một thẻ KPI dùng công thức `SUMIFS` vẫn giữ **8.600.000 VND**. Sau đó nhóm dữ liệu thêm một đơn mới, bảng nguồn tăng nhưng PivotTable và biểu đồ chưa xuất hiện đơn này.

Những khác biệt đó có thể đến từ **phạm vi lọc, nguồn dữ liệu, thời điểm cập nhật hoặc định nghĩa chỉ số**. Google Sheets có nhiều cơ chế cùng tồn tại:

- **Pivot table** tổng hợp dữ liệu theo hàng, cột, bộ lọc và phép tính.
- **Chart** trực quan hóa một vùng dữ liệu hoặc kết quả PivotTable.
- **Slicer** là bộ điều khiển lọc cho chart và PivotTable dùng cùng tập dữ liệu theo điều kiện hỗ trợ.
- **Công thức** như `SUMIFS`, `COUNTIFS` hoặc `QUERY` tính theo đối số riêng của chúng.

Điểm quan trọng cần nhớ: **slicer của Google Sheets không tự thay đổi kết quả của các công thức ô**. Vì vậy một công thức kiểm soát tổng toàn bộ nguồn có thể vẫn hiển thị 8.600.000 VND trong khi PivotTable đang lọc Bắc còn 4.100.000 VND. Đó có thể là hành vi đúng nếu thẻ KPI được thiết kế làm mốc đối soát toàn bộ; nhưng phải ghi rõ phạm vi của từng số.

Trong module **BUSINESS_INTELLIGENCE**, việc đối chiếu bảng tổng hợp, biểu đồ và slicer giúp người làm báo cáo giữ nhất quán giữa dữ liệu nguồn, chỉ số, cách lọc và nội dung người quản lý nhìn thấy. Sau bài học, bạn có thể:

1. Xây một nguồn dữ liệu có kiểu cột và grain rõ ràng trong Google Sheets.
2. Tạo bảng kiểm soát bằng công thức và PivotTable có thể đối soát độc lập.
3. Tạo chart và slicer, hiểu slicer tác động đến thành phần nào.
4. Kiểm tra kết quả khi chọn một/nhiều bộ lọc, đổi trạng thái và thêm dòng mới.
5. Phát hiện sai lệch do nguồn không mở rộng, Pivot chưa cập nhật, chart tham chiếu thiếu hàng hoặc KPI dùng phạm vi khác.

## 2. Hiểu đúng vai trò của từng thành phần

| Thành phần | Nó làm gì? | Cần kiểm soát |
|---|---|---|
| **Data sheet** | Lưu bảng giao dịch nguồn | Một dòng đúng grain, header duy nhất, kiểu dữ liệu nhất quán, không có subtotal chen trong vùng dữ liệu. |
| **Formula control** | Tính số chuẩn bằng tiêu chí được ghi rõ | Phạm vi công thức, tiêu chí trạng thái, ngày và vùng; không tự nhận trạng thái slicer. |
| **PivotTable** | Nhóm và tổng hợp theo chiều phân tích | Nguồn, hàng/cột, phép Sum/Count, filter, tổng phụ và Grand Total. |
| **Chart** | Hiển thị xu hướng hoặc so sánh | Vùng dữ liệu, nhãn trục, đơn vị, thứ tự kỳ, việc chart có theo PivotTable hay không. |
| **Slicer** | Lọc chart và PivotTable phù hợp cùng tập dữ liệu | Cột lọc, lựa chọn đang áp dụng, sheet chứa slicer và các thành phần nhận lọc. |
| **Control log** | Lưu trạng thái thử và kết quả kỳ vọng/thực tế | Thời điểm, người kiểm tra, bộ lọc, số liệu, snapshot nguồn và nguyên nhân chênh lệch. |

**Không đồng nhất “đang hiển thị” với “đã lọc”.** Một chart có thể lấy dữ liệu từ PivotTable đã lọc, một công thức có thể tính toàn bộ nguồn, và một bảng giao dịch có thể vẫn hiển thị tất cả các dòng. Người dùng cần nhìn thấy phạm vi của từng thành phần.

### 2.1. Slicer và công thức ô không dùng chung trạng thái

Trong Google Sheets, slicer áp dụng cho chart và PivotTable sử dụng cùng tập dữ liệu trong phạm vi hỗ trợ của Sheets. Slicer **không áp dụng cho công thức trong ô**, kể cả khi công thức tham chiếu cùng bảng nguồn. Vì vậy:

- PivotTable + chart có thể đổi khi chọn **BAC**.
- Công thức `=SUMIFS(Data!E2:E,Data!F2:F,"PAID")` vẫn tính tất cả vùng có trạng thái PAID.
- Một công thức có tiêu chí riêng như `SUMIFS(...,Data!C2:C,"BAC",...)` sẽ tính BAC do chính tiêu chí công thức, **không phải vì nó đọc được lựa chọn slicer**.

Nếu muốn một thẻ KPI thay đổi theo bộ lọc, cần thiết kế **bộ lọc bằng ô điều khiển và công thức có tham chiếu đến ô đó**, hoặc tạo thẻ từ PivotTable/nguồn dữ liệu được slicer tác động. Không nên giả định slicer sẽ tự ghi lựa chọn vào một ô.

## 3. Bộ dữ liệu thực hành: 12 đơn, ba trạng thái

Tạo một Google Sheets spreadsheet với sheet tên **Data**. Hàng 1 có các tiêu đề theo đúng thứ tự:

`OrderDate | OrderID | Region | Channel | RevenueVND | Status`

Nhập 12 dòng sau. Ngày phải là **Date thật của Google Sheets**, doanh thu là **Number**, mã đơn/vùng/kênh/trạng thái là **Text**. Đơn vị tiền là VND; mỗi dòng là **một đơn hàng duy nhất**, không có nhiều dòng sản phẩm cho cùng một OrderID. Múi giờ nghiệp vụ là **Asia/Ho_Chi_Minh**. Đây là dữ liệu giả định dùng trong bài học.

| OrderDate | OrderID | Region | Channel | RevenueVND | Status |
|---|---|---|---|---:|---|
| 2026-06-01 | O101 | BAC | WEB | 1.200.000 | PAID |
| 2026-06-01 | O102 | BAC | QUAY | 800.000 | PAID |
| 2026-06-02 | O103 | NAM | WEB | 1.000.000 | PAID |
| 2026-06-02 | O104 | NAM | QUAY | 600.000 | PAID |
| 2026-06-03 | O105 | BAC | WEB | 900.000 | PAID |
| 2026-06-03 | O106 | BAC | QUAY | 700.000 | PAID |
| 2026-06-04 | O107 | NAM | WEB | 1.400.000 | PAID |
| 2026-06-04 | O108 | NAM | QUAY | 400.000 | PAID |
| 2026-07-01 | O109 | BAC | WEB | 500.000 | PAID |
| 2026-07-02 | O110 | NAM | WEB | 1.100.000 | PAID |
| 2026-07-02 | O111 | BAC | QUAY | 300.000 | CANCELLED |
| 2026-07-03 | O112 | NAM | QUAY | 200.000 | PENDING |

Đặt tiêu đề tại **G1 = YearMonth**. Tại **G2** nhập công thức tạo nhãn tháng tự mở rộng:

~~~gs
=ARRAYFORMULA(IF(A2:A="","",TEXT(A2:A,"yyyy-mm")))
~~~

Kết quả cho 12 dòng hiện có gồm `2026-06` và `2026-07`. Đảm bảo cột G bên dưới G2 không có dữ liệu khác cản công thức mảng. Nếu thiết lập vùng của spreadsheet dùng dấu chấm phẩy làm dấu phân cách đối số, đổi dấu phân cách theo locale; không đổi dấu chấm trong chuỗi định dạng `yyyy-mm`.

Chọn dữ liệu A1:G13 → **Insert → Pivot table**. Sau khi tạo PivotTable, nên đặt bảng tổng hợp trên sheet **Dashboard** cùng nơi sẽ đặt slicer và chart để dễ kiểm soát tương tác.

### 3.1. Quy tắc nghiệp vụ và tổng chuẩn

Trong bài, chỉ **PAID** được tính vào doanh thu đã thanh toán. CANCELLED và PENDING vẫn được giữ trong nguồn để kiểm tra; không xóa dòng chỉ vì chúng không vào KPI.

| Phạm vi | Số đơn | Doanh thu (VND) |
|---|---:|---:|
| **PAID** | **10** | **8.600.000** |
| CANCELLED | 1 | 300.000 |
| PENDING | 1 | 200.000 |
| **Tất cả trạng thái** | **12** | **9.100.000** |

Doanh thu PAID theo vùng:

| Region | Số đơn PAID | Doanh thu PAID (VND) |
|---|---:|---:|
| BAC | 5 | **4.100.000** |
| NAM | 5 | **4.500.000** |
| **Tổng** | **10** | **8.600.000** |

Theo kênh:

| Channel | Số đơn PAID | Doanh thu PAID (VND) |
|---|---:|---:|
| WEB | 6 | **6.100.000** |
| QUAY | 4 | **2.500.000** |
| **Tổng** | **10** | **8.600.000** |

Theo tháng:

| YearMonth | Số đơn PAID | Doanh thu PAID (VND) |
|---|---:|---:|
| 2026-06 | 8 | **7.000.000** |
| 2026-07 | 2 | **1.600.000** |
| **Tổng** | **10** | **8.600.000** |

Các con số này là **mốc đối soát** cho PivotTable, chart và slicer. Tổng mọi trạng thái 9.100.000 VND không được nhầm với doanh thu đã thanh toán 8.600.000 VND.

## 4. Tạo bảng công thức kiểm soát độc lập

Trên sheet **Control**, tạo các ô và công thức sau. Các công thức dùng tham chiếu mở từ hàng 2 để nhận các dòng được thêm bên dưới. Nếu sheet có tên chứa dấu cách, đặt tên sheet trong dấu nháy đơn, ví dụ `'Raw Data'!E2:E`.

| Ô | Nhãn | Công thức | Kết quả nguồn ban đầu |
|---|---|---|---:|
| B2 | Số dòng có OrderID | `=COUNTA(Data!B2:B)` | **12** |
| B3 | Số đơn PAID | `=COUNTIF(Data!F2:F,"PAID")` | **10** |
| B4 | Tổng mọi trạng thái | `=SUM(Data!E2:E)` | **9.100.000** |
| B5 | Doanh thu PAID | `=SUMIFS(Data!E2:E,Data!F2:F,"PAID")` | **8.600.000** |
| B6 | Doanh thu CANCELLED | `=SUMIFS(Data!E2:E,Data!F2:F,"CANCELLED")` | **300.000** |
| B7 | Doanh thu PENDING | `=SUMIFS(Data!E2:E,Data!F2:F,"PENDING")` | **200.000** |

Kiểm tra **B5 + B6 + B7 = B4**. Nếu không khớp, hãy kiểm tra trạng thái trống/khác chính tả, doanh thu text, dòng bị bỏ ngoài phạm vi hoặc lỗi nguồn. Không chỉnh tay B4 để khớp B5.

### 4.1. Tổng theo vùng và kênh

Trên cùng sheet Control, có thể tạo các phép tính cố định theo từng tiêu chí:

~~~gs
=SUMIFS(Data!E2:E,Data!C2:C,"BAC",Data!F2:F,"PAID")
=SUMIFS(Data!E2:E,Data!C2:C,"NAM",Data!F2:F,"PAID")
=SUMIFS(Data!E2:E,Data!D2:D,"WEB",Data!F2:F,"PAID")
=SUMIFS(Data!E2:E,Data!D2:D,"QUAY",Data!F2:F,"PAID")
=SUMIFS(Data!E2:E,Data!C2:C,"BAC",Data!D2:D,"WEB",Data!F2:F,"PAID")
~~~

Kết quả lần lượt: **4.100.000; 4.500.000; 6.100.000; 2.500.000; 2.600.000 VND**. Đây là các phép tính độc lập trên nguồn, không đọc lựa chọn slicer. Dùng chúng để xác nhận một trạng thái lọc cụ thể.

### 4.2. Bảng kiểm soát không tự đổi theo slicer

Đặt công thức B5 ở Control cạnh PivotTable có slicer. Khi người dùng chọn BAC, PivotTable đổi còn **4.100.000**, còn B5 vẫn là **8.600.000**. Không cần sửa B5: nó đang đóng vai trò **tổng PAID toàn nguồn**. Hãy đặt nhãn rõ:

- **Doanh thu PAID toàn nguồn:** 8.600.000 VND.
- **Doanh thu theo bộ lọc đang chọn:** lấy từ PivotTable/chart được slicer tác động.

Nếu muốn một ô công thức cũng thay đổi theo vùng, tạo ô điều khiển độc lập, ví dụ **Control!E2 = BAC** hoặc `ALL`, rồi viết công thức `SUMIFS` có tiêu chí theo E2. Ô E2 là **bộ chọn công thức riêng**, không tự đồng bộ với slicer; người dùng phải biết hai điều khiển này tách biệt hoặc chỉ sử dụng một cách lọc thống nhất.

## 5. Tạo PivotTable theo vùng và kênh

Trên sheet **Dashboard**, chọn **Insert → Pivot table** và đặt nguồn là **Data!A1:G** (nếu giao diện không chấp nhận tham chiếu mở, chọn một vùng dự phòng đủ rộng rồi xác minh lại khi thêm dữ liệu). Cấu hình trong Pivot table editor:

| Khu vực editor | Trường | Thiết lập |
|---|---|---|
| **Rows** | Region | BAC, NAM |
| **Columns** | Channel | WEB, QUAY |
| **Values** | RevenueVND | **SUM** |
| **Filters** | Không bắt buộc | Để slicer Status điều khiển trạng thái; không cố định PAID nếu muốn thử CANCELLED/PENDING. |

Kết quả khi chưa lọc hoặc khi slicer Status chọn **PAID**:

| Region | WEB (VND) | QUAY (VND) | Tổng vùng (VND) |
|---|---:|---:|---:|
| BAC | **2.600.000** | **1.500.000** | **4.100.000** |
| NAM | **3.500.000** | **1.000.000** | **4.500.000** |
| **Tổng kênh** | **6.100.000** | **2.500.000** | **8.600.000** |

**Không lấy SUM trên một cột đã được tổng hợp hai lần.** PivotTable đã có subtotal và Grand Total; nếu sao chép toàn bộ kết quả Pivot rồi cộng cả hàng chi tiết lẫn hàng tổng, sẽ đếm trùng. Khi cần kiểm soát độc lập, dùng `SUMIFS` trên dữ liệu gốc.

### 5.1. PivotTable theo tháng

Tạo một PivotTable thứ hai từ **cùng nguồn Data!A1:G** trên sheet Dashboard:

- **Rows:** `YearMonth`.
- **Values:** `SUM of RevenueVND`.
- **Filter hoặc slicer:** Status.

Kết quả khi Status = PAID:

| YearMonth | Doanh thu PAID (VND) |
|---|---:|
| 2026-06 | **7.000.000** |
| 2026-07 | **1.600.000** |
| **Grand Total** | **8.600.000** |

Sắp xếp theo `YearMonth` tăng dần. Dùng nhãn có cả năm như `2026-06`; nếu chỉ dùng `June` hoặc `06`, dữ liệu nhiều năm có thể gộp tháng khác năm hoặc xếp theo chữ.

## 6. Tạo chart từ kết quả tổng hợp

Chart nên trả lời một câu hỏi cụ thể. Với bài này, tạo hai biểu đồ:

1. **Doanh thu theo tháng:** chọn PivotTable tháng → Insert → Chart; dùng cột hoặc đường, trục ngang `YearMonth`, chuỗi doanh thu VND.
2. **Doanh thu theo vùng và kênh:** chọn PivotTable ma trận → Insert → Chart; dùng biểu đồ cột nhóm để so WEB và QUAY giữa BAC và NAM.

| Thành phần | Cách thiết kế | Kiểm tra |
|---|---|---|
| Tiêu đề | “Doanh thu PAID theo tháng” hoặc “Doanh thu PAID theo vùng và kênh” | Nêu trạng thái được tính và chiều phân tích. |
| Trục ngang | YearMonth hoặc Region | Thứ tự thời gian tăng dần; tên vùng rõ ràng. |
| Trục dọc | Doanh thu, đơn vị VND hoặc triệu VND | Nhãn đơn vị phải khớp cách hiển thị. |
| Chuỗi | WEB/QUAY hoặc một chuỗi doanh thu | Màu có ý nghĩa và chú giải dễ hiểu. |
| Nguồn | Vùng PivotTable tương ứng | Kiểm tra chart lấy đúng bảng tổng hợp, không lấy bảng Control toàn nguồn ngoài ý muốn. |
| Cập nhật | PivotTable được cập nhật sau khi nguồn đổi | Xác minh cả số liệu lẫn vùng chart sau khi thêm dòng/kỳ mới. |

Một biểu đồ tháng có thể đúng 7.000.000 và 1.600.000, nhưng nếu chart title chỉ là “Doanh thu” trong khi PivotTable đang lọc PAID, người xem có thể tưởng nó gồm mọi trạng thái. Đặt tên phản ánh **định nghĩa và phạm vi**.

### 6.1. Tránh lệch giữa chart và PivotTable

- Nếu chart được tạo từ vùng PivotTable, xác nhận **data range** của chart bao phủ các dòng Pivot đang hiển thị.
- Nếu chart dùng bảng tổng hợp công thức riêng, ghi rõ nó có/không chịu slicer.
- Khi một tháng mới xuất hiện, kiểm tra chart có tự mở rộng vùng dữ liệu để chứa nhãn mới hay cần chỉnh data range.
- Không xóa hàng Grand Total khỏi PivotTable nếu chart đang dùng vùng chứa hàng đó mà không xác nhận cấu hình chart; tổng có thể bị vẽ thành một cột dữ liệu riêng.
- Với biểu đồ vùng × kênh, không dùng Grand Total làm một khu vực thứ ba; nó là tổng đối soát, không phải một nhóm địa lý.

## 7. Thêm slicer và cấu hình tương tác

Trên sheet **Dashboard**, dùng menu **Data → Add a slicer** (tên/vị trí menu có thể thay đổi theo giao diện). Với mỗi slicer, chọn vùng dữ liệu nguồn và cột muốn lọc:

| Slicer | Cột nguồn | Giá trị dùng để thử |
|---|---|---|
| **S1 — Status** | Status | PAID, CANCELLED, PENDING |
| **S2 — Region** | Region | BAC, NAM |
| **S3 — Channel** | Channel | WEB, QUAY |
| **S4 — YearMonth** | YearMonth | 2026-06, 2026-07 |

Đặt các slicer trên **cùng sheet Dashboard** với PivotTable và chart cần tương tác. Các PivotTable/chart muốn nhận cùng slicer cần sử dụng **cùng tập dữ liệu nguồn** theo cơ chế hỗ trợ của Sheets; tốt nhất tạo chúng từ cùng một vùng Data!A1:G và kiểm tra từng slicer thực tế. Nếu một PivotTable được tạo từ vùng nguồn khác, đừng giả định slicer sẽ điều khiển nó.

Đặt S1 Status ở **PAID** làm trạng thái ban đầu. Khi chọn Region = BAC, PivotTable vùng/kênh và PivotTable tháng cùng nguồn có thể lọc theo BAC nếu chúng nằm trong phạm vi tương tác của slicer. Chart dựa trên các PivotTable đó phản ánh kết quả mới.

### 7.1. Một slicer không phải là bộ lọc cho mọi thứ trên spreadsheet

Slicer không tự:

- Ghi lựa chọn vào một ô để công thức `SUMIFS` dùng lại.
- Thay đổi nội dung bảng công thức Control.
- Làm sạch dòng sai kiểu hoặc sửa mã vùng.
- Bảo đảm PivotTable khác sheet hoặc dùng tập dữ liệu khác sẽ nhận lọc.
- Bảo đảm người xem có quyền truy cập dữ liệu ở nguồn.

Nếu cần một dashboard mà mọi KPI, bảng, chart đều đồng bộ theo cùng lựa chọn, hãy thiết kế các thành phần dựa trên cùng một PivotTable/nguồn lọc hoặc dùng các ô điều khiển chung với công thức tiêu chí rõ ràng. **Không đặt một KPI công thức toàn nguồn cạnh một chart đã lọc mà không gắn nhãn phạm vi.**

## 8. Ma trận kết quả kỳ vọng khi dùng slicer

Chạy các trạng thái sau trên PivotTable doanh thu; mặc định slicer Status = PAID:

| Test | Status | Region | Channel | YearMonth | Doanh thu kỳ vọng |
|---|---|---|---|---|---:|
| **T01** | PAID | All | All | All | **8.600.000** |
| **T02** | PAID | BAC | All | All | **4.100.000** |
| **T03** | PAID | NAM | All | All | **4.500.000** |
| **T04** | PAID | All | WEB | All | **6.100.000** |
| **T05** | PAID | All | QUAY | All | **2.500.000** |
| **T06** | PAID | BAC | WEB | All | **2.600.000** |
| **T07** | PAID | BAC | QUAY | All | **1.500.000** |
| **T08** | PAID | All | All | 2026-06 | **7.000.000** |
| **T09** | PAID | All | All | 2026-07 | **1.600.000** |
| **T10** | CANCELLED | All | All | All | **300.000** |
| **T11** | PENDING | All | All | All | **200.000** |
| **T12** | All statuses | All | All | All | **9.100.000** |

Các bộ lọc kết hợp dùng phép giao. Ví dụ **BAC + WEB + PAID** chỉ gồm O101, O105, O109; doanh thu **1.200.000 + 900.000 + 500.000 = 2.600.000 VND**. Chọn **NAM + QUAY + PAID** chỉ gồm O104 và O108; doanh thu **1.000.000 VND**.

### 8.1. So PivotTable với công thức kiểm soát

Khi T06 đang được chọn:

- PivotTable đang lọc: **2.600.000 VND**.
- Control!B5 — doanh thu PAID toàn nguồn: **8.600.000 VND**.
- Control formula cho BAC + WEB + PAID: **2.600.000 VND**.

Hai kết quả 2.600.000 khớp xác nhận phạm vi; 8.600.000 là mốc tổng nguồn. Nếu người dùng nghĩ cả ba số đều phải bằng nhau, vấn đề là **nhãn và phạm vi**, không nhất thiết là công thức.

## 9. Tạo công thức đối chiếu theo lựa chọn riêng

Nếu nhóm muốn một bảng kiểm soát thay đổi theo ô lựa chọn, tạo các ô điều khiển trên sheet **Control**:

| Ô | Ý nghĩa | Giá trị ví dụ |
|---|---|---|
| H2 | Region criterion | BAC |
| H3 | Channel criterion | WEB |
| H4 | Status criterion | PAID |
| H5 | YearMonth criterion | ALL |

Tại H7, công thức sau tính doanh thu theo **các ô tiêu chí này**:

~~~gs
=IFNA(
  SUM(
    FILTER(
      Data!E2:E,
      Data!F2:F=$H$4,
      IF($H$2="ALL",Data!C2:C<>"",Data!C2:C=$H$2),
      IF($H$3="ALL",Data!D2:D<>"",Data!D2:D=$H$3),
      IF($H$5="ALL",Data!G2:G<>"",Data!G2:G=$H$5)
    )
  ),
  0
)
~~~

Với H2 = BAC, H3 = WEB, H4 = PAID, H5 = ALL, kết quả **2.600.000 VND**. Nếu chọn ALL cho cả vùng/kênh/tháng và PAID, kết quả **8.600.000 VND**. Hãy đặt Data Validation cho các ô tiêu chí để chỉ chọn giá trị hợp lệ.

**Công thức này không đọc trạng thái slicer.** Nếu slicer đang chọn NAM nhưng H2 vẫn BAC, PivotTable thể hiện NAM còn H7 vẫn tính BAC. Hai giao diện điều khiển có thể lệch nhau. Khi dùng cả hai, đặt tên rõ “Bộ lọc công thức” và “Slicer Pivot”, hoặc chỉ dùng một cơ chế cho người dùng cuối.

`FILTER` không có kết quả sẽ trả lỗi `#N/A`; `IFNA` ở đây chỉ chuyển tình huống không có dòng thành 0. Không bọc toàn bộ phép tính bằng `IFERROR(...,0)` để che lỗi tham chiếu hoặc lỗi kiểu dữ liệu khác.

## 10. Thêm dòng mới và xác minh nguồn Pivot có mở rộng

Giả sử ngày 04/07/2026 phát sinh đơn mới:

| OrderDate | OrderID | Region | Channel | RevenueVND | Status |
|---|---|---|---|---:|---|
| 2026-07-04 | O113 | BAC | QUAY | 200.000 | PAID |

Thêm dòng vào **cuối bảng Data**. Cột YearMonth có ARRAYFORMULA ở G2 sẽ tự tạo `2026-07` nếu không có ô cản trở. Công thức kiểm soát dùng phạm vi mở như `Data!E2:E` sẽ đưa dòng mới vào phép tính.

### 10.1. Số liệu sau khi thêm O113

| Phạm vi | Trước (VND) | Sau (VND) | Thay đổi |
|---|---:|---:|---:|
| PAID toàn nguồn | 8.600.000 | **8.800.000** | +200.000 |
| BAC + PAID | 4.100.000 | **4.300.000** | +200.000 |
| NAM + PAID | 4.500.000 | **4.500.000** | 0 |
| WEB + PAID | 6.100.000 | **6.100.000** | 0 |
| QUAY + PAID | 2.500.000 | **2.700.000** | +200.000 |
| BAC + WEB + PAID | 2.600.000 | **2.600.000** | 0 |
| 2026-07 + PAID | 1.600.000 | **1.800.000** | +200.000 |
| Tất cả trạng thái | 9.100.000 | **9.300.000** | +200.000 |

### 10.2. Quy trình kiểm tra Pivot và chart sau khi thêm

1. Xác nhận O113 có đủ sáu trường nguồn và `YearMonth` tự tạo đúng `2026-07`.
2. Kiểm tra vùng **Data range** trong Pivot table editor đã bao gồm hàng O113. Nếu nguồn Pivot đang là một phạm vi cố định dừng ở hàng 13, mở rộng nguồn để bao gồm hàng 14; hoặc từ đầu dùng vùng nguồn mở đủ rộng nếu giao diện chấp nhận.
3. Xác nhận PivotTable được tính lại; nếu cần, mở/đóng hoặc chỉnh nguồn để kích hoạt cập nhật, rồi kiểm tra Grand Total PAID **8.800.000 VND**.
4. Xác nhận PivotTable tháng 07/2026 là **1.800.000 VND**.
5. Xác nhận chart data range có chứa kết quả Pivot mới và biểu đồ tháng vẫn theo thứ tự thời gian.
6. Chọn slicer BAC + PAID; kết quả phải là **4.300.000 VND**. Chọn QUAY + PAID; kết quả phải là **2.700.000 VND**.
7. Đối chiếu lại Control formulas, trạng thái và số dòng; lưu snapshot mới và thời điểm kiểm tra.

**Không mặc định mọi PivotTable hay chart đều tự mở rộng trong mọi cách cấu hình.** Điều quyết định là nguồn của Pivot có bao gồm dòng mới hay không, và chart có tham chiếu vùng kết quả mới hay không. Kiểm tra Data range và Chart data range là bước bắt buộc sau khi thay đổi cấu trúc dữ liệu.

## 11. Phân biệt Filter, Slicer và Filter view

Google Sheets có nhiều cách lọc, nhưng không cùng mục đích:

| Cơ chế | Tác động | Dùng khi nào |
|---|---|---|
| **Slicer** | Lọc chart và PivotTable dùng cùng tập dữ liệu trong phạm vi hỗ trợ | Dashboard tương tác, cho người xem thay đổi góc nhìn. |
| **Create a filter** | Lọc hàng hiển thị trong vùng bảng | Người dùng thao tác trực tiếp trên bảng nguồn. |
| **Filter view** | Lưu một góc nhìn lọc riêng, hạn chế ảnh hưởng cách xem của người khác | Nhiều người cùng làm việc trên dữ liệu chi tiết. |
| **Filter trong Pivot editor** | Giới hạn tập bản ghi của một PivotTable | Bảng tổng hợp có điều kiện cố định/đã định nghĩa. |
| **Tiêu chí trong SUMIFS/FILTER** | Công thức tự lọc theo các tham số trong biểu thức | Bảng kiểm soát hoặc kết quả tính toán độc lập. |

Không dùng filter view để thay slicer trên dashboard nếu cần lọc đồng thời chart và PivotTable. Ngược lại, không kỳ vọng slicer sẽ ẩn các hàng trong sheet Data giống một bộ lọc bảng thông thường.

### 11.1. Slicer và quyền truy cập dữ liệu

Slicer chỉ điều khiển hiển thị/phạm vi phân tích. Nó **không phải cơ chế phân quyền**. Nếu người xem không được phép truy cập dữ liệu NAM, việc ẩn NAM bằng slicer không bảo vệ được dữ liệu trong sheet nguồn, công thức, bản sao hoặc vùng khác của spreadsheet. Hãy cấp quyền ở cấp file, sheet/range phù hợp và hệ thống nguồn; hạn chế chia sẻ dữ liệu chi tiết không cần thiết.

## 12. Chẩn đoán khi bảng, chart và slicer không khớp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| PivotTable BAC = 4,1 triệu nhưng KPI = 8,6 triệu | KPI công thức tính toàn nguồn, không chịu slicer | Kiểm tra nhãn phạm vi; tính công thức riêng BAC để đối soát. |
| Một Pivot đổi, Pivot khác không đổi | Khác tập dữ liệu nguồn, khác sheet hoặc khác cấu hình slicer | So sánh Data range, sheet chứa slicer và cột được chọn. |
| Chart không đổi dù Pivot đã đổi | Chart lấy vùng khác hoặc vùng dữ liệu chart không đúng | Kiểm tra Chart data range và nguồn Pivot. |
| Chart có thêm tháng nhưng thiếu cột tháng mới | Chart data range cố định, không bao phủ dòng Pivot mới | Mở Chart editor → Setup, cập nhật data range. |
| Pivot không thấy O113 | Data range vẫn dừng ở hàng cũ hoặc chưa cập nhật | Mở Pivot table editor, kiểm tra/đổi source range, xác minh lại Grand Total. |
| Tổng PAID cao hơn 8,6 triệu | Có CANCELLED/PENDING lọt vào, trạng thái gõ sai hoặc dòng trùng | Kiểm tra Status, OrderID, SUMIFS theo từng trạng thái. |
| Tổng Pivot bằng 9,1 triệu | Slicer Status đang ở All thay vì PAID | Kiểm tra lựa chọn slicer và tiêu đề KPI. |
| Một slicer không có giá trị mới | Nguồn slicer/Pivot chưa bao gồm hàng mới hoặc cột có giá trị trống | Kiểm tra Data range, cột Region/Channel/YearMonth và dữ liệu mới. |
| Formula control không đổi khi bấm slicer | Hành vi bình thường: slicer không điều khiển công thức ô | Dùng tiêu chí ô riêng hoặc dùng Pivot cho KPI cần tương tác. |
| Tháng bị xếp sai thứ tự | Nhãn tháng text không có năm hoặc chart sort alphabet | Dùng YearMonth `yyyy-mm` và sắp tăng dần. |
| Pivot có mục `(blank)` | Dòng mới thiếu Region/Channel/Status/YearMonth | Kiểm tra data validation và chất lượng nguồn. |
| Kết quả khác khi hai người mở | Dữ liệu thay đổi, quyền, vùng/locale, trạng thái filter hoặc refresh khác | Ghi as-of, trạng thái lọc, nguồn và bản kiểm tra. |

Thứ tự điều tra nên là: **cùng nguồn? → cùng phạm vi lọc? → cùng trạng thái? → Pivot đã bao gồm dòng mới? → chart tham chiếu đúng Pivot? → công thức có tự dùng tiêu chí riêng? → cùng snapshot và kiểu dữ liệu?**. Đừng sửa tay số trên chart hoặc KPI trước khi xác định chỗ lệch.

## 13. Quy trình nghiệm thu dashboard Google Sheets

Một dashboard nên có **mốc chuẩn toàn nguồn**, **trạng thái lọc hiện tại** và **thời điểm cập nhật**. Có thể tổ chức quy trình như sau:

~~~mermaid
flowchart TD
    A["Kiểm tra Data: schema, grain, trạng thái, dòng mới"] --> B["Tính Control totals bằng SUMIFS/COUNTIFS"]
    B --> C["Cập nhật PivotTable từ cùng source range"]
    C --> D["Kiểm tra Chart data range"]
    D --> E["Thử slicer theo ma trận trạng thái"]
    E --> F{"Pivot, chart và expected total khớp?"}
    F -->|Có| G["Lưu snapshot, as-of và bằng chứng"]
    F -->|Không| H["Phân loại sai lệch: filter/source/pivot/chart/formula"]
    H --> A
~~~

### Checklist trước khi phát hành

1. Header duy nhất, không có hàng subtotal trong nguồn, kiểu ngày/tiền/text đúng.
2. Một dòng đúng grain; khóa OrderID không trùng trong bài mẫu.
3. Tổng mọi trạng thái bằng **9.100.000 VND**; PAID **8.600.000**; CANCELLED **300.000**; PENDING **200.000**.
4. Pivot vùng/kênh khi PAID khớp BAC **4.100.000**, NAM **4.500.000**, WEB **6.100.000**, QUAY **2.500.000**.
5. Pivot tháng khi PAID khớp 06/2026 **7.000.000** và 07/2026 **1.600.000**.
6. Mỗi slicer lọc đúng các PivotTable/chart cần nhận; thành phần không nhận slicer được ghi nhãn phạm vi.
7. Control formula không bị hiểu nhầm là công thức phản ứng với slicer.
8. Sau khi thêm O113, Pivot nguồn và chart đã bao gồm hàng mới, Grand Total PAID **8.800.000 VND**.
9. Không có nhãn/chart nào gọi doanh thu PAID là tổng tất cả trạng thái.
10. Lưu ngày giờ kiểm tra, người xác nhận, lựa chọn slicer, Data range, Chart range và snapshot nguồn.

## 14. Bài tập thực hành

Dùng đúng **12 đơn** ở mục 3, không thêm O113 cho tới câu 8. Định nghĩa doanh thu quản trị là tổng `RevenueVND` của đơn **PAID**. Các dòng CANCELLED và PENDING vẫn có trong dữ liệu nguồn.

**Yêu cầu:**

1. Tính tổng doanh thu tất cả trạng thái, doanh thu PAID và số đơn PAID.
2. Tính doanh thu PAID theo BAC, NAM, WEB và QUAY; đối soát tổng vùng và tổng kênh.
3. Xác định doanh thu PAID tháng 06/2026 và 07/2026.
4. Nếu slicer Status = PAID và Region = BAC, PivotTable cần hiển thị bao nhiêu? Nếu thẻ KPI dùng `SUMIFS` toàn nguồn vẫn là 8.600.000 VND, đó có nhất thiết là lỗi không?
5. Khi chọn BAC + WEB + PAID, liệt kê OrderID và tính tổng doanh thu.
6. Vì sao `SUMIFS` trong Control không đổi theo slicer? Nêu cách thiết kế nếu cần một KPI công thức đổi theo lựa chọn.
7. Sau khi thêm O113 (04/07/2026, BAC, QUAY, 200.000 VND, PAID), dự đoán doanh thu PAID toàn nguồn, BAC, QUAY, tháng 07/2026 và tổng mọi trạng thái.
8. Nêu ít nhất bốn bước cần kiểm tra để xác nhận PivotTable và chart đã bao gồm O113.
9. Một PivotTable đổi theo slicer, PivotTable khác không đổi. Nêu những điểm cần so sánh.
10. Giải thích vì sao slicer không được dùng làm cơ chế bảo vệ dữ liệu vùng mà người xem không được phép truy cập.

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | Tất cả trạng thái **9.100.000 VND**; PAID **8.600.000 VND**, **10 đơn**. |
| 2 | BAC **4.100.000**, NAM **4.500.000**, WEB **6.100.000**, QUAY **2.500.000 VND**. Tổng vùng và tổng kênh đều **8.600.000 VND**. |
| 3 | 06/2026 **7.000.000 VND**, 07/2026 **1.600.000 VND**. |
| 4 | BAC + PAID = **4.100.000 VND**. KPI 8.600.000 là tổng PAID toàn nguồn, không nhất thiết sai nếu nhãn nói rõ phạm vi. |
| 5 | O101, O105, O109; tổng **2.600.000 VND**. |
| 6 | Slicer không truyền trạng thái chọn vào công thức ô. Dùng ô điều khiển riêng và tiêu chí trong `SUMIFS`/`FILTER`, hoặc đặt KPI dựa trên PivotTable chịu cùng slicer. Không giả định hai điều khiển đồng bộ. |
| 7 | PAID toàn nguồn **8.800.000**, BAC **4.300.000**, QUAY **2.700.000**, tháng 07/2026 **1.800.000**, tất cả trạng thái **9.300.000 VND**. |
| 8 | Kiểm tra dòng Data mới; YearMonth tự tạo; Pivot Data range bao gồm hàng mới; Pivot Grand Total PAID 8,8 triệu; Pivot tháng 7 là 1,8 triệu; chart data range bao gồm kết quả mới; thử lại slicer BAC/QUAY. |
| 9 | So sánh nguồn dữ liệu, sheet chứa slicer, cột slicer, phạm vi Data range, cách tạo Pivot và chart có lấy từ Pivot đó không. |
| 10 | Slicer chỉ lọc cách hiển thị; người xem vẫn có thể mở sheet nguồn, công thức, bản sao hoặc dữ liệu khác nếu được cấp quyền. Phân quyền phải đặt ở nguồn/file và chính sách chia sẻ. |

## 15. Ghi nhớ

Để bảng tổng hợp, chart và slicer trong Google Sheets thống nhất, hãy bắt đầu bằng **một nguồn dữ liệu có schema, grain và trạng thái rõ ràng**, tạo **công thức kiểm soát độc lập**, rồi dựng PivotTable và chart từ cùng tập dữ liệu. Slicer có thể điều khiển PivotTable và chart phù hợp, nhưng **không tự lọc công thức ô**; vì vậy cần ghi rõ KPI nào là tổng toàn nguồn và KPI nào là kết quả theo lựa chọn hiện tại. Khi thêm dữ liệu, kiểm tra vùng nguồn Pivot, kết quả Pivot và Chart data range, sau đó chạy lại ma trận lọc và đối soát tổng. Một dashboard đáng tin phải cho biết **đang lọc gì, đang tính những dòng nào, cập nhật tới đâu và vì sao các con số khớp nhau**.
