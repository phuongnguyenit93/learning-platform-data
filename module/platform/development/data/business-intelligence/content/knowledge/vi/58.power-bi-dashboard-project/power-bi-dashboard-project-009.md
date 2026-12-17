# Kiểm tra tổng cộng, tháng không phát sinh và bộ lọc nhiều chi nhánh

Trong dự án dashboard Power BI, một báo cáo có thể hiển thị đúng từng biểu đồ nhưng vẫn sai ở tổng cộng, bỏ mất tháng không có giao dịch hoặc cộng nhầm dữ liệu khi người dùng chọn nhiều chi nhánh. Các lỗi này thường xuất hiện khi mô hình ngày không đầy đủ, quan hệ giữa bảng fact và dimension chưa đúng, measure xóa bộ lọc ngoài ý muốn hoặc visual chỉ hiển thị những tháng có bản ghi.

Bài học thuộc chương **Dự án dashboard Power BI** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là kiểm tra tổng cộng, tháng không phát sinh và bộ lọc nhiều chi nhánh. Bạn sẽ dùng một bộ dữ liệu bán hàng nhỏ để xây dựng mô hình ngày và chi nhánh, viết measure DAX, đối chiếu tổng theo tháng và chi nhánh, hiển thị tháng có giá trị 0, kiểm tra slicer nhiều lựa chọn và xác định nguyên nhân khi số liệu không khớp.

Sau bài học, bạn có thể:

- Xác nhận tổng doanh thu, tổng theo tháng và tổng theo chi nhánh khớp nhau.
- Phân biệt giá trị 0, BLANK và dữ liệu chưa được nạp đầy đủ.
- Tạo Date table liên tục để hiển thị tháng không có giao dịch.
- Cấu hình matrix/chart hiển thị đủ tháng và chi nhánh.
- Thiết lập slicer cho phép chọn một hoặc nhiều chi nhánh.
- Kiểm tra filter context, relationship và interaction giữa các visual.
- Phân biệt measure cộng được với distinct count, tỷ lệ và trung bình.
- Xây dựng test case và checklist nghiệm thu dashboard.

## 1. Mục tiêu kiểm tra trong dự án

Dashboard bán hàng cần trả lời ba câu hỏi:

1. Tổng doanh thu trên KPI card có bằng tổng các tháng và tổng các chi nhánh không?
2. Tháng không phát sinh giao dịch có được hiển thị rõ là 0 hay bị biến mất?
3. Khi chọn nhiều chi nhánh, KPI, biểu đồ tháng và bảng chi tiết có cùng phản ánh phạm vi đã chọn không?

Ba kiểm tra này liên quan đến nhau nhưng phát hiện các nhóm lỗi khác nhau:

| Nội dung | Lỗi thường gặp | Nguyên nhân cần kiểm tra |
|---|---|---|
| Tổng cộng | Tổng card khác tổng theo tháng/chi nhánh | Relationship, grain, filter context, duplicate rows |
| Tháng không phát sinh | Tháng 4 biến mất khỏi biểu đồ | Date table thiếu ngày/tháng, dùng ngày ở fact làm trục |
| Nhiều chi nhánh | Chọn North và East nhưng KPI chỉ hiện một vùng hoặc vẫn hiện toàn công ty | Slicer, interaction, relationship, measure xóa filter |

Không chỉ nhìn một visual. Hãy kiểm tra cùng một measure trên KPI card, matrix theo tháng, matrix theo chi nhánh và các lựa chọn slicer.

## 2. Bộ dữ liệu thực hành

Tình huống giả định: doanh nghiệp theo dõi doanh thu thuần của ba chi nhánh North, South và East trong bốn tháng đầu năm 2026. Tháng 4 không có đơn hàng. Một đơn bị hủy có giá trị 50 triệu VND và không được tính vào doanh thu đã xác nhận.

### 2.1. Bảng FactSales

Đơn vị NetSales là triệu VND.

| OrderID | OrderDate | Branch | Status | NetSales |
|---|---|---|---|---:|
| O-001 | 2026-01-05 | North | Posted | 100 |
| O-002 | 2026-01-12 | South | Posted | 80 |
| O-003 | 2026-02-03 | North | Posted | 120 |
| O-004 | 2026-02-18 | East | Posted | 60 |
| O-005 | 2026-03-07 | South | Posted | 90 |
| O-006 | 2026-03-21 | East | Posted | 70 |
| O-007 | 2026-02-25 | North | Cancelled | 50 |

### 2.2. Các dimension cần có

**DimDate** cần chứa liên tục tất cả ngày từ 01/01/2026 đến 30/04/2026, kể cả ngày không có giao dịch.

**DimBranch** cần có đủ ba chi nhánh:

| BranchKey | BranchName |
|---|---|
| 1 | North |
| 2 | South |
| 3 | East |

Trong dự án thật, nên lấy danh sách chi nhánh từ bảng master đã được quản trị. Không chỉ tạo dimension bằng cách lấy những giá trị đang xuất hiện trong FactSales, vì chi nhánh mới hoặc chi nhánh chưa phát sinh giao dịch có thể bị bỏ sót.

### 2.3. Kết quả đối chứng

Chỉ tính các đơn có Status = Posted.

| Tháng | North | South | East | Tổng |
|---|---:|---:|---:|---:|
| 2026-01 | 100 | 80 | 0 | 180 |
| 2026-02 | 120 | 0 | 60 | 180 |
| 2026-03 | 0 | 90 | 70 | 160 |
| 2026-04 | 0 | 0 | 0 | 0 |
| **Tổng** | **220** | **170** | **130** | **520** |

Các phép đối chiếu:

- Theo tháng: 180 + 180 + 160 + 0 = **520 triệu VND**.
- Theo chi nhánh: 220 + 170 + 130 = **520 triệu VND**.
- Theo tất cả giao dịch Posted: 100 + 80 + 120 + 60 + 90 + 70 = **520 triệu VND**.
- Đơn Cancelled O-007 có giá trị 50 triệu VND, bị loại khỏi doanh thu Posted.
- Số đơn Posted duy nhất là **6**.

Đây là bộ số chuẩn để kiểm tra các visual và slicer trong bài.

## 3. Xây dựng mô hình dữ liệu đúng

Mô hình nên dùng một bảng fact và các dimension dùng chung. Filter từ dimension truyền xuống fact theo quan hệ một-nhiều.

### 3.1. Sơ đồ quan hệ

```mermaid
flowchart TD
  D[DimDate] -->|1 to many| F[FactSales]
  B[DimBranch] -->|1 to many| F
  F --> M[Measures]
  M --> C[KPI Cards]
  M --> T[Monthly Matrix]
  M --> R[Branch Matrix]
```

Thiết lập trong Model view:

- DimDate[Date] là phía 1, FactSales[OrderDate] là phía *.
- Với dữ liệu mẫu, nối DimBranch[BranchName] ở phía 1 tới FactSales[Branch] ở phía *. Trong mô hình chuẩn hóa, có thể dùng BranchKey nhưng phải đưa khóa này vào cả hai bảng.
- Dùng hướng lọc đơn từ dimension sang fact trong trường hợp thông thường.
- Tránh quan hệ nhiều-nhiều hoặc lọc hai chiều nếu không có lý do mô hình rõ ràng.
- Kiểm tra khóa dimension là duy nhất và không có giá trị fact bị thiếu mapping.

Nếu FactSales đang lưu OrderDate ở kiểu Date/Time, tạo cột ngày không có phần giờ ở tầng Power Query/warehouse rồi nối với Date table. Quan hệ giữa Date và DateTime có thể không khớp như mong đợi nếu thời gian khác 00:00:00.

### 3.2. Tạo Date table liên tục

Có thể tạo Date table bằng DAX:

```dax
DimDate =
ADDCOLUMNS(
    CALENDAR(DATE(2026, 1, 1), DATE(2026, 4, 30)),
    "MonthStart", DATE(YEAR([Date]), MONTH([Date]), 1),
    "YearMonth", FORMAT([Date], "yyyy-MM"),
    "MonthLabel", FORMAT([Date], "MMM yyyy"),
    "MonthNumber", MONTH([Date]),
    "Year", YEAR([Date])
)
```

Sau khi tạo:

1. Đặt DimDate[Date] thành kiểu Date.
2. Đánh dấu bảng là Date table và chọn cột Date.
3. Sắp xếp MonthLabel theo MonthStart hoặc một khóa tháng tăng dần.
4. Tạo relationship tới FactSales[OrderDate].
5. Dùng trường tháng từ DimDate trên trục và slicer, không dùng FactSales[OrderDate] để thay thế dimension ngày.

Ví dụ trên giới hạn khoảng thời gian để khớp bộ dữ liệu. Trong dự án thực tế, ngày bắt đầu/kết thúc cần bao phủ đầy đủ kỳ báo cáo và có thể được tạo từ lịch nghiệp vụ hoặc tham số quản trị.

### 3.3. Vì sao không dùng tháng từ FactSales?

Nếu trục tháng lấy từ FactSales, Power BI chỉ có thể thấy các tháng xuất hiện trong fact. Tháng 4 không có dòng nào nên không có danh mục tháng để hiển thị.

Date table độc lập chứa tháng 4 dù FactSales không có giao dịch. Khi visual dùng tháng từ Date table và bật tùy chọn hiển thị danh mục không có dữ liệu, tháng 4 có thể xuất hiện với measure trả về 0.

## 4. Viết measure DAX cho doanh thu và số đơn

Measure phải thể hiện đúng định nghĩa nghiệp vụ và tôn trọng bộ lọc ngày/chi nhánh.

### 4.1. Doanh thu Posted

```dax
Total Posted Sales =
CALCULATE(
    SUM(FactSales[NetSales]),
    FactSales[Status] = "Posted"
)
```

Measure luôn loại đơn không ở trạng thái Posted. Bộ lọc từ DimDate và DimBranch vẫn được áp dụng thông qua relationship.

Nếu dashboard có slicer trạng thái và muốn measure chỉ tính các trạng thái giao với lựa chọn của người dùng, có thể dùng KEEPFILTERS:

```dax
Posted Sales Respecting Status Selection =
CALCULATE(
    SUM(FactSales[NetSales]),
    KEEPFILTERS(FactSales[Status] = "Posted")
)
```

Chọn một cách theo yêu cầu dashboard. Không đặt hai measure có tên gần giống nhau mà không mô tả rõ hành vi.

### 4.2. Số đơn Posted

```dax
Posted Orders =
CALCULATE(
    DISTINCTCOUNT(FactSales[OrderID]),
    FactSales[Status] = "Posted"
)
```

Dùng DISTINCTCOUNT khi một đơn có thể có nhiều dòng fact. Nếu bảng fact đã được xác nhận một dòng cho mỗi đơn, có thể dùng cách đếm phù hợp với grain; nhưng phải ghi rõ giả định.

### 4.3. Giá trị trung bình mỗi đơn

```dax
Average Order Value =
DIVIDE(
    [Total Posted Sales],
    [Posted Orders]
)
```

Khi không có đơn, DIVIDE trả BLANK theo mặc định. Đây có thể là cách biểu diễn hợp lý vì không có mẫu số để tính trung bình. Không tự động đổi mọi measure thành 0.

### 4.4. Measure hiển thị tháng không phát sinh

```dax
Posted Sales Display =
COALESCE([Total Posted Sales], 0)

Posted Orders Display =
COALESCE([Posted Orders], 0)
```

Hai measure này thay BLANK bằng 0 để trình bày trong visual. Chỉ dùng khi đã xác nhận kỳ dữ liệu được nạp đầy đủ và không có giao dịch thực sự. Nếu batch tháng 4 chưa nạp xong, hiển thị 0 sẽ gây hiểu nhầm rằng doanh nghiệp không có giao dịch.

## 5. Kiểm tra tổng cộng và tổng phụ

Tổng cộng trong Power BI không phải lúc nào cũng là phép cộng cơ học các ô đang nhìn thấy. Power BI thường tính lại measure trong filter context của dòng Total.

### 5.1. Kiểm tra tổng doanh thu

Với measure cộng được như Total Posted Sales, tổng theo tháng và tổng theo chi nhánh phải khớp với tổng card nếu tất cả visual dùng cùng phạm vi lọc.

Kết quả chuẩn:

| Visual | Kết quả |
|---|---:|
| KPI Card – Total Posted Sales | 520 |
| Matrix theo tháng | 180 + 180 + 160 + 0 = 520 |
| Matrix theo chi nhánh | 220 + 170 + 130 = 520 |

Nếu KPI card ra 570, kiểm tra measure có đang tính cả đơn Cancelled không. Nếu card ra 520 nhưng matrix theo chi nhánh chỉ có 390, kiểm tra chi nhánh East có bị loại bởi filter hoặc relationship không.

### 5.2. Measure kiểm tra tổng theo chi nhánh

Có thể tạo measure chẩn đoán:

```dax
Sales Sum Across Visible Branches =
SUMX(
    VALUES(DimBranch[BranchName]),
    [Total Posted Sales]
)

Branch Reconciliation Difference =
[Total Posted Sales] - [Sales Sum Across Visible Branches]
```

Với measure doanh thu cộng được và mô hình đúng, Branch Reconciliation Difference cần bằng 0 trong cùng filter context.

Tương tự, kiểm tra theo tháng:

```dax
Sales Sum Across Visible Months =
SUMX(
    VALUES(DimDate[YearMonth]),
    [Total Posted Sales]
)

Month Reconciliation Difference =
[Total Posted Sales] - [Sales Sum Across Visible Months]
```

Các measure chẩn đoán này hữu ích trong trang kiểm tra nội bộ. Không nhất thiết phải đưa chúng lên dashboard dành cho lãnh đạo.

### 5.3. Không cộng cơ học mọi loại KPI

Doanh thu là measure cộng được theo thời gian và chi nhánh nếu grain và định nghĩa nhất quán. Các KPI sau có cách tính tổng khác:

- **Distinct Orders:** tổng số đơn duy nhất ở toàn kỳ có thể khác tổng số đơn theo tháng nếu cùng một OrderID xuất hiện trong nhiều tháng.
- **Average Order Value:** phải tính lại bằng tổng doanh thu chia tổng đơn; không lấy trung bình cộng AOV từng tháng nếu quy mô tháng khác nhau.
- **Cancellation Rate:** phải tính tổng đơn hủy chia tổng đơn theo định nghĩa; không cộng tỷ lệ của từng chi nhánh.
- **Gross Margin %:** phải tính từ tổng lợi nhuận gộp chia tổng doanh thu, không cộng phần trăm.

Ví dụ hai chi nhánh có tỷ lệ hủy 10% và 20% không có nghĩa tỷ lệ toàn công ty là 30%. Tổng phải được tính lại từ tử số và mẫu số.

## 6. Hiển thị tháng không phát sinh giao dịch

Một tháng không có dòng fact có thể bị ẩn khỏi biểu đồ. Cần xử lý đồng thời Date table, trường dùng làm trục và measure.

### 6.1. Cấu hình Matrix

Tạo Matrix với:

- Rows: DimBranch[BranchName].
- Columns: DimDate[YearMonth] hoặc DimDate[MonthLabel].
- Values: Posted Sales Display.

Trong menu của trường tháng trên visual, bật **Show items with no data** nếu tùy chọn được cung cấp. Nếu muốn hiển thị cả chi nhánh không có giao dịch trong toàn kỳ, kiểm tra tương tự với trường Branch. Đảm bảo dimension có đầy đủ danh mục cần hiển thị.

Kết quả mong đợi:

| Chi nhánh | Jan 2026 | Feb 2026 | Mar 2026 | Apr 2026 | Tổng |
|---|---:|---:|---:|---:|---:|
| North | 100 | 120 | 0 | 0 | 220 |
| South | 80 | 0 | 90 | 0 | 170 |
| East | 0 | 60 | 70 | 0 | 130 |
| **Tổng** | **180** | **180** | **160** | **0** | **520** |

### 6.2. Cấu hình biểu đồ theo tháng

Với column chart:

1. Axis dùng DimDate[MonthLabel].
2. Values dùng Posted Sales Display.
3. Bật Show items with no data cho trường tháng nếu cần.
4. Sắp xếp theo MonthStart, không sắp xếp alphabet.
5. Kiểm tra trục tháng có hiển thị Jan, Feb, Mar, Apr liên tục.

Một số loại visual có cách xử lý danh mục rỗng khác nhau. Nếu chart không thể hiện số 0 rõ ràng, dùng Matrix hoặc table làm visual kiểm chứng.

### 6.3. Phân biệt 0 và BLANK

| Trạng thái | Ý nghĩa | Cách hiển thị |
|---|---|---|
| 0 | Kỳ đã hoàn tất nhưng không có giao dịch phù hợp. | Hiển thị 0. |
| BLANK | Không có kết quả trong filter context hoặc không đủ điều kiện tính. | Có thể để trống. |
| Chưa nạp | Dữ liệu chưa hoàn tất hoặc watermark chưa đạt. | Hiển thị trạng thái chờ/trễ, không coi là 0. |
| Không áp dụng | KPI không có ý nghĩa ở phạm vi đó. | Hiển thị N/A hoặc chú giải. |

Không dùng COALESCE để che lỗi nguồn hoặc biến dữ liệu chưa nạp thành số 0. Nếu dashboard phục vụ vận hành, nên có chỉ báo Data As Of hoặc trạng thái batch để người xem biết dữ liệu đã hoàn tất đến đâu.

## 7. Thiết lập và kiểm tra bộ lọc nhiều chi nhánh

Người dùng thường cần chọn một chi nhánh, nhiều chi nhánh hoặc toàn bộ. Slicer phải lọc nhất quán các visual liên quan.

### 7.1. Tạo Branch slicer

1. Thêm DimBranch[BranchName] vào slicer.
2. Tắt Single select để cho phép nhiều lựa chọn.
3. Cho phép Select all nếu phù hợp với số lượng chi nhánh.
4. Bật Search nếu danh sách dài.
5. Kiểm tra trạng thái mặc định khi mở report.
6. Dùng trường từ DimBranch, không dùng cột branch lặp ở FactSales nếu có dimension chuẩn.

### 7.2. Kết quả đối chứng khi chọn nhiều chi nhánh

| Lựa chọn slicer | North | South | East | Tổng mong đợi |
|---|---:|---:|---:|---:|
| North | 220 | – | – | 220 |
| South | – | 170 | – | 170 |
| East | – | – | 130 | 130 |
| North + East | 220 | – | 130 | **350** |
| South + East | – | 170 | 130 | **300** |
| North + South | 220 | 170 | – | **390** |
| All | 220 | 170 | 130 | **520** |

Khi chọn North + East, matrix theo tháng cần trả:

| Tháng | North | East | Tổng |
|---|---:|---:|---:|
| Jan | 100 | 0 | 100 |
| Feb | 120 | 60 | 180 |
| Mar | 0 | 70 | 70 |
| Apr | 0 | 0 | 0 |
| **Tổng** | **220** | **130** | **350** |

Nếu KPI card ra 350 nhưng matrix ra 520, có thể visual matrix không nhận interaction từ slicer hoặc measure đã xóa filter chi nhánh.

### 7.3. Kiểm tra Edit interactions

Trong Power BI Desktop:

1. Chọn slicer Branch.
2. Mở **Format > Edit interactions**.
3. Kiểm tra từng visual có biểu tượng Filter hay None.
4. Đặt Filter cho KPI card, matrix và chart cần chịu ảnh hưởng.
5. Chỉ chọn None khi có lý do nghiệp vụ rõ.
6. Thử chọn North rồi North + East để xác nhận từng visual thay đổi.

Slicer không tự động lọc một visual nếu interaction của visual đó đã bị tắt.

### 7.4. Không vô tình xóa filter trong DAX

Một measure như:

```dax
Sales All Branches =
CALCULATE(
    [Total Posted Sales],
    REMOVEFILTERS(DimBranch)
)
```

sẽ bỏ bộ lọc chi nhánh. Measure này phù hợp làm đường tham chiếu toàn công ty, nhưng không dùng làm KPI chính nếu người dùng kỳ vọng slicer Branch tác động tới KPI.

Khi cần tính tỷ trọng trong các chi nhánh đang được chọn, có thể dùng:

```dax
Share of Selected Branches =
DIVIDE(
    [Total Posted Sales],
    CALCULATE(
        [Total Posted Sales],
        ALLSELECTED(DimBranch)
    )
)
```

ALLSELECTED thường giữ lựa chọn ngoài visual như slicer và loại ngữ cảnh dòng chi nhánh hiện tại để tính tổng các chi nhánh đang chọn. Cần kiểm thử với slicer, filter pane và drill-down thực tế vì kết quả phụ thuộc filter context.

## 8. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Tổng card lớn hơn tổng kỳ vọng 50 | Đơn Cancelled đang được cộng. | Kiểm tra điều kiện Status trong measure. |
| Tổng theo tháng thiếu tháng 4 | Trục dùng tháng từ FactSales hoặc Date table không đủ tháng. | Dùng DimDate liên tục và Show items with no data. |
| Tháng 4 hiện BLANK thay vì 0 | Measure trả BLANK hoặc visual không hiển thị danh mục rỗng. | Dùng measure display có COALESCE và kiểm tra Date table. |
| Chọn North + East nhưng số không đổi | Slicer interaction bị tắt hoặc measure bỏ filter. | Edit interactions, kiểm tra REMOVEFILTERS/ALL. |
| Chọn một chi nhánh nhưng vẫn thấy toàn công ty | Relationship sai hoặc measure xóa filter. | Kiểm tra quan hệ DimBranch–FactSales và DAX. |
| Tổng matrix khác KPI card | Visual dùng measure/filter khác nhau hoặc có row bị loại. | Đặt cùng measure và cùng filter context để so sánh. |
| Tổng theo tháng đúng nhưng theo chi nhánh sai | Mapping chi nhánh thiếu/trùng hoặc relationship không đúng. | Kiểm tra branch key, unknown member và distinct values. |
| Tháng hiển thị sai thứ tự | Sort theo label dạng chữ. | Sort MonthLabel theo MonthStart/MonthNumber. |
| Grand total của tỷ lệ khác tổng các dòng | Measure tỷ lệ được tính lại tại total context. | Kiểm tra tử số/mẫu số; không cộng tỷ lệ. |
| Tháng hiện 0 trong khi nguồn chưa nạp | COALESCE che trạng thái thiếu dữ liệu. | Kiểm tra watermark và batch status. |

## 9. Bộ test nghiệm thu dashboard

Trước khi công bố, chạy một bộ test có kết quả mong đợi rõ ràng.

### 9.1. Test tổng cộng

| Test ID | Điều kiện | Kết quả mong đợi |
|---|---|---|
| T-01 | Không chọn chi nhánh, Jan–Apr | 520 |
| T-02 | Tổng theo tháng | 180, 180, 160, 0 |
| T-03 | Tổng theo chi nhánh | North 220, South 170, East 130 |
| T-04 | Đơn Cancelled | O-007 không được tính |
| T-05 | Posted Orders | 6 |

### 9.2. Test tháng không phát sinh

| Test ID | Điều kiện | Kết quả mong đợi |
|---|---|---|
| Z-01 | Tất cả chi nhánh, Apr 2026 | Hiển thị 0 |
| Z-02 | North, Mar 2026 | Hiển thị 0 |
| Z-03 | South, Feb 2026 | Hiển thị 0 |
| Z-04 | East, Jan 2026 | Hiển thị 0 |
| Z-05 | Nguồn chưa hoàn tất tháng | Không diễn giải BLANK thành 0; hiển thị trạng thái dữ liệu |

### 9.3. Test bộ lọc nhiều chi nhánh

| Test ID | Lựa chọn | Kết quả mong đợi |
|---|---|---:|
| F-01 | North | 220 |
| F-02 | South | 170 |
| F-03 | East | 130 |
| F-04 | North + East | 350 |
| F-05 | South + East | 300 |
| F-06 | North + South | 390 |
| F-07 | All | 520 |

Sau mỗi lựa chọn, kiểm tra KPI card, monthly chart và branch matrix. Các visual phải phản ánh cùng một lựa chọn, trừ khi đã có chủ đích tắt interaction.

## 10. Bài tập thực hành

Một dashboard Power BI dùng bộ dữ liệu ở mục 2. Người quản lý phát hiện:

- KPI card hiển thị 570 triệu VND.
- Biểu đồ tháng chỉ có Jan, Feb và Mar.
- Khi chọn North + East, card vẫn hiển thị 520.
- Matrix theo chi nhánh có East nhưng tổng phụ không khớp.

Tự giải trước khi xem đáp án:

1. Vì sao KPI card có thể ra 570 thay vì 520?
2. Cần làm gì để tháng 4 xuất hiện?
3. Những nguyên nhân nào khiến slicer North + East không lọc KPI card?
4. Các kiểm tra nào cần làm với relationship chi nhánh?
5. Nêu kết quả mong đợi khi chọn North + East theo từng tháng.
6. Vì sao không nên thay mọi BLANK bằng 0?
7. Measure nào phù hợp để kiểm tra chênh lệch tổng theo chi nhánh?
8. Vì sao Grand Total của Average Order Value không nên cộng các giá trị tháng?

### Đáp án tự đối chiếu

1. Card có thể đang cộng cả đơn Cancelled O-007 trị giá 50; thêm điều kiện Status = Posted để tổng còn 520.
2. Tạo Date table liên tục đến 30/04/2026, dùng trường tháng từ DimDate trên trục và bật Show items with no data. Dùng measure display COALESCE khi kỳ đã được xác nhận hoàn tất.
3. Interaction của slicer có thể là None; measure có thể dùng REMOVEFILTERS/ALL trên DimBranch; relationship có thể không truyền filter.
4. Kiểm tra khóa dimension duy nhất, branch key trong fact có mapping, quan hệ một-nhiều và hướng lọc từ dimension xuống fact.
5. Jan 100, Feb 180, Mar 70, Apr 0; tổng 350 triệu VND.
6. BLANK có thể biểu thị dữ liệu chưa nạp, không áp dụng hoặc không đủ điều kiện tính; đổi thành 0 có thể che lỗi vận hành.
7. Có thể dùng Branch Reconciliation Difference = Total Posted Sales trừ tổng SUMX(VALUES(DimBranch[BranchName]), [Total Posted Sales]); kỳ vọng bằng 0 với measure cộng được.
8. AOV là tỷ lệ giữa tổng doanh thu và tổng đơn; phải tính lại từ tổng tử số và mẫu số tại total context, không cộng trung bình các tháng.

## 11. Checklist trước khi công bố

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Dữ liệu** | Fact có grain rõ, khóa và trạng thái hợp lệ. |
| **Date table** | Bao phủ đủ ngày/tháng, không thiếu tháng không phát sinh. |
| **Branch dimension** | Có đầy đủ chi nhánh theo master, khóa duy nhất. |
| **Relationships** | Quan hệ một-nhiều, hướng lọc đúng, không có đường lọc mơ hồ. |
| **Measures** | Điều kiện Posted/Cancelled và định nghĩa KPI được mô tả rõ. |
| **Grand total** | Tổng card, tổng tháng và tổng chi nhánh khớp đối chứng. |
| **Zero months** | Tháng không phát sinh được hiển thị đúng là 0 khi dữ liệu đã hoàn tất. |
| **Blank handling** | Không biến trạng thái chưa nạp thành 0. |
| **Multi-select slicer** | Chọn một/nhiều chi nhánh và All cho kết quả đúng. |
| **Interactions** | Các visual cần thiết đều chịu filter từ slicer. |
| **DAX filter context** | Không có measure vô tình xóa filter chi nhánh/ngày. |
| **Non-additive metrics** | Distinct count, average và tỷ lệ được tính lại đúng tại total context. |
| **Sort order** | Tháng hiển thị theo thứ tự thời gian. |
| **Test evidence** | Lưu kết quả T-01 đến T-05, Z-01 đến Z-05 và F-01 đến F-07. |

**Ghi nhớ:** Muốn kiểm tra dashboard đáng tin cậy, hãy bắt đầu từ mô hình có Date và Branch dimension đầy đủ, sau đó dùng measure nhất quán trên mọi visual. Tổng doanh thu theo tháng và chi nhánh phải khớp; tháng không phát sinh chỉ hiển thị 0 khi nguồn đã hoàn tất; slicer nhiều chi nhánh phải truyền filter tới đúng các visual. Luôn kiểm tra filter context và phân biệt measure cộng được với distinct count, trung bình và tỷ lệ.
