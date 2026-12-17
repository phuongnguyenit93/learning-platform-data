# Lập bảng đối chứng theo tháng bằng Excel hoặc Google Sheets

## Mục tiêu học tập

Trong chương **Dự án tổng hợp Data Analyst** của module **DATA_ANALYTICS**, bảng đối chứng theo tháng giúp người phân tích so sánh kết quả thực tế với kế hoạch, mục tiêu hoặc kỳ tham chiếu. Bảng tốt phải cho người đọc biết chỉ số nào đạt mục tiêu, chênh lệch bao nhiêu, xu hướng thay đổi thế nào và dữ liệu có đủ tin cậy để ra quyết định hay chưa.

Bài này hướng dẫn xây một workbook bằng **Microsoft Excel hoặc Google Sheets**. Hai công cụ có giao diện khác nhau nhưng cùng cần một hợp đồng dữ liệu và một bộ quy tắc tính toán thống nhất.

Sau bài, người học có thể:

1. Làm rõ mục đích, người dùng và kỳ báo cáo của bảng đối chứng.
2. Xác định KPI, đơn vị, chiều tốt/xấu và nguồn dữ liệu.
3. Chuẩn hóa dữ liệu theo grain tháng × KPI.
4. Thiết kế workbook có input, định nghĩa KPI, bảng so sánh, dashboard và QA.
5. Tính variance tuyệt đối, variance tương đối và mức đạt mục tiêu.
6. Xử lý KPI có chiều tốt khác nhau, đặc biệt chỉ số tỷ lệ như cancellation.
7. So sánh month-over-month (MoM) và year-to-date (YTD).
8. Dùng SUMIFS, COUNTIFS, IF, IFERROR, EDATE và các công thức tương đương.
9. Tạo pivot table, biểu đồ và conditional formatting.
10. Kiểm tra missing, duplicate, sai đơn vị, dữ liệu chưa mature và thay đổi định nghĩa.
11. Đối soát số liệu với nguồn và quản lý phiên bản.
12. Hoàn thành **24 bài tập có đáp án** về lập bảng đối chứng và diễn giải kết quả.

> **Tình huống và số liệu trong bài hoàn toàn giả lập để học tập**, không phải dữ liệu hay kết quả kinh doanh thực tế của Rental App. SPECIAL_NOTE được truyền rỗng; bài không có ràng buộc bổ sung riêng.

## 1. Bảng đối chứng theo tháng dùng để làm gì?

Một bảng đối chứng tháng (monthly comparison / plan-vs-actual table) đặt kết quả thực tế cạnh kế hoạch hoặc mục tiêu đã được duyệt. Nó hỗ trợ:

- Theo dõi tiến độ KPI theo thời gian.
- Phát hiện tháng có chênh lệch bất thường.
- Xác định KPI cần điều tra hoặc hành động.
- So sánh kết quả giữa các bộ phận hoặc nhóm sản phẩm khi định nghĩa giống nhau.
- Tổng hợp kết quả lũy kế từ đầu năm (YTD).
- Chuẩn bị business review và quyết định điều chỉnh nguồn lực.

Bảng đối chứng là công cụ theo dõi và chẩn đoán. Một tháng thấp hơn kế hoạch chưa tự chứng minh nguyên nhân; cần phân tích driver, mix, chất lượng dữ liệu và bối cảnh vận hành.

### 1.1. Phân biệt các loại so sánh

| Loại so sánh | Cặp giá trị | Câu hỏi trả lời |
| --- | --- | --- |
| Plan vs Actual | Kế hoạch và thực tế cùng tháng | Đạt mục tiêu tháng không? |
| Actual vs Previous Month | Thực tế tháng này và tháng trước | Kết quả đang tăng hay giảm? |
| Actual vs Same Month Last Year | Thực tế cùng tháng năm trước | Có tính mùa vụ hoặc tăng trưởng theo năm không? |
| YTD Actual vs YTD Plan | Lũy kế từ đầu năm | Tiến độ lũy kế đang ở đâu? |
| Actual vs Forecast | Thực tế và dự báo mới nhất | Kết quả có lệch khỏi outlook không? |

Không gọi forecast là plan nếu forecast được cập nhật sau khi đã quan sát kết quả. Plan là baseline được duyệt; forecast là ước lượng hiện tại về kết quả tương lai.

### 1.2. Những câu hỏi phải chốt trước khi mở spreadsheet

- Ai là người đọc và ai có quyền quyết định?
- Bảng dùng để theo dõi, giải thích variance hay phê duyệt ngân sách?
- Kỳ báo cáo theo tháng dương lịch, fiscal month hay chu kỳ 4-4-5?
- Plan là bản nào, được duyệt vào thời điểm nào?
- Actual được chốt tại thời điểm nào (as-of)?
- KPI có đơn vị và chiều tốt/xấu gì?
- KPI rate được tính từ numerator/denominator nào?
- Tháng chưa đủ dữ liệu được đánh dấu provisional ra sao?
- Ai sở hữu nguồn, ai xác nhận metric và ai phê duyệt điều chỉnh?

Nếu chưa thống nhất các câu hỏi này, số liệu trên cùng một workbook vẫn có thể bị diễn giải khác nhau.

## 2. Worked project: đối chứng KPI hoạt động theo tháng

### 2.1. Bối cảnh giả lập

Một nhóm Data Analyst cần chuẩn bị bảng theo dõi bốn KPI trong bốn tháng đầu năm 2026:

- Số booking hoàn tất.
- Gross Booking Value (GMV), tính bằng triệu VND.
- Payment success rate.
- Cancellation rate.

Nhóm vận hành đã có kế hoạch tháng. Analyst nhận dữ liệu actual đã tổng hợp, chuẩn hóa metric và lập bảng đối chứng cho cuộc họp business review.

**Mục tiêu:** cho biết KPI nào đạt/chưa đạt kế hoạch, độ lệch bao nhiêu, xu hướng MoM ra sao và những mục nào cần kiểm tra thêm.

### 2.2. Fixture kế hoạch và thực tế

| Tháng | KPI | Plan | Actual | Đơn vị | Chiều tốt |
| --- | --- | ---: | ---: | --- | --- |
| 2026-01 | Bookings | 1.000 | 980 | booking | HIGHER |
| 2026-02 | Bookings | 1.050 | 1.080 | booking | HIGHER |
| 2026-03 | Bookings | 1.100 | 1.070 | booking | HIGHER |
| 2026-04 | Bookings | 1.150 | 1.195 | booking | HIGHER |
| 2026-01 | GMV | 1.500 | 1.470 | triệu VND | HIGHER |
| 2026-02 | GMV | 1.575 | 1.620 | triệu VND | HIGHER |
| 2026-03 | GMV | 1.650 | 1.605 | triệu VND | HIGHER |
| 2026-04 | GMV | 1.725 | 1.810 | triệu VND | HIGHER |
| 2026-01 | Payment success rate | 92,0% | 91,5% | % | HIGHER |
| 2026-02 | Payment success rate | 92,5% | 92,8% | % | HIGHER |
| 2026-03 | Payment success rate | 93,0% | 92,6% | % | HIGHER |
| 2026-04 | Payment success rate | 93,0% | 93,4% | % | HIGHER |
| 2026-01 | Cancellation rate | 5,0% | 5,4% | % | LOWER |
| 2026-02 | Cancellation rate | 5,0% | 4,9% | % | LOWER |
| 2026-03 | Cancellation rate | 4,8% | 5,1% | % | LOWER |
| 2026-04 | Cancellation rate | 4,8% | 4,5% | % | LOWER |

Giả định của fixture:

- Plan đã được phê duyệt trước kỳ báo cáo và không sửa lại theo actual.
- Actual là kết quả tháng đã đóng sổ, cùng timezone và phạm vi với plan.
- Bookings là số booking hoàn tất theo định nghĩa nghiệp vụ đã thống nhất.
- GMV là tổng giá trị booking theo currency VND đã chuẩn hóa; GMV không đồng nghĩa doanh thu ghi nhận, lợi nhuận hoặc tiền thực thu.
- Payment success rate = distinct checkout có ít nhất một payment capture thành công trong 24 giờ / distinct checkout có ít nhất một valid payment attempt trong 24 giờ.
- Cancellation rate = paid booking bị hủy trong 30 ngày / paid booking đã đủ 30 ngày theo dõi.
- Các tháng trong fixture đã đủ maturity tại snapshot **2026-06-30 23:59 UTC** và qua ingestion buffer.
- Trong mỗi tháng, payment success và cancellation rate được tính từ tổng numerator chia tổng denominator, không phải trung bình đơn giản của daily rates.
- Mỗi KPI/tháng có đúng một dòng tổng hợp trong input. Dữ liệu raw phải được tổng hợp và đối soát trước khi đưa vào bảng này.

### 2.3. Metric dictionary rút gọn

| KPI_ID | Định nghĩa | Đơn vị | Chiều tốt | Owner giả lập |
| --- | --- | --- | --- | --- |
| BOOKINGS | Booking hoàn tất trong tháng | booking | HIGHER | Operations |
| GMV_M | Tổng gross booking value | triệu VND | HIGHER | Commercial |
| PAYMENT_SUCCESS | Payment success rate 24h theo checkout | % | HIGHER | Payments |
| CANCELLATION | Cancellation rate 30d trên paid bookings mature | % | LOWER | Operations |

Chiều tốt là quy tắc đánh giá mục tiêu, không phải phép biến đổi số liệu. Với cancellation, actual thấp hơn plan là kết quả tốt; vì vậy không thể dùng chung điều kiện “Actual >= Plan” cho tất cả KPI.

## 3. Xác định grain, khóa và đơn vị

### 3.1. Grain của bảng input

Một dòng đại diện cho:

> **Một KPI trong một tháng, với một phiên bản plan và một snapshot actual đã xác định.**

Khóa nghiệp vụ của dòng:

`Month + KPI_ID + Plan_Version + Actual_As_Of`

Trong workbook đơn giản chỉ có một plan version và một snapshot, có thể kiểm tra tính duy nhất bằng `Month + KPI_ID`. Khi lưu nhiều phiên bản hoặc nhiều snapshot, cần đưa version/as-of vào khóa hoặc tách bảng lịch sử.

### 3.2. Vì sao cần grain rõ?

- Không được trộn một dòng daily với một dòng monthly trong cùng phép SUM.
- Không được nhập lại cùng một KPI/tháng hai lần vì file nguồn được gửi lại.
- Không được cộng các tỷ lệ như thể chúng là counts.
- Không được dùng booking count làm denominator của payment success nếu metric định nghĩa theo checkout.
- Không được dùng current cancellation status thay cho event history và maturity window.

### 3.3. Chuẩn hóa thời gian

Lưu `Month` dưới dạng ngày thật là ngày đầu tháng, ví dụ `2026-01-01`, định dạng hiển thị `yyyy-mm`. Không lưu tháng dưới dạng text tùy ý như `Jan-26`, `01/2026`, `Tháng 1`.

Nếu dùng fiscal calendar, tạo bảng calendar có `Fiscal_Month_ID`, `Fiscal_Year`, `Period_Start`, `Period_End`; không suy fiscal month từ `MONTH(date)`.


## 4. Thiết kế cấu trúc workbook

Một workbook dễ bảo trì nên tách dữ liệu đầu vào, định nghĩa KPI, kết quả tính toán, dashboard và kiểm tra chất lượng.

| Sheet | Vai trò | Ai được sửa? |
| --- | --- | --- |
| `README_Control` | Mục đích, kỳ báo cáo, as-of, plan version, owner, hướng dẫn | Analyst/owner |
| `KPI_Definitions` | Metric ID, định nghĩa, đơn vị, chiều tốt, owner, nguồn | Metric owner |
| `Monthly_Input` | Plan và actual đã tổng hợp theo tháng × KPI | Data owner/analyst theo quyền |
| `Monthly_Compare` | Variance, status, MoM, YTD; công thức | Analyst, hạn chế sửa trực tiếp |
| `Dashboard` | KPI cards, charts, filters và commentary | Analyst |
| `QA_Checks` | Duplicate, missing, range, reconciliation, freshness | Analyst/data owner |

### 4.1. Sheet README_Control

Ghi tối thiểu:

- Project/report name.
- Reporting period và calendar type.
- Plan version, approval date và approver.
- Actual as-of timestamp và timezone.
- Data refresh time và ingestion buffer.
- Metric dictionary version.
- Workbook owner và reviewer.
- Link tới nguồn dữ liệu đã được cấp quyền.
- Quy tắc provisional/final và lịch sử cập nhật.

### 4.2. Sheet KPI_Definitions

Tạo một dòng cho mỗi KPI:

| KPI_ID | KPI_Name | Unit | Direction | Numerator/definition | Owner |
| --- | --- | --- | --- | --- | --- |
| BOOKINGS | Completed bookings | booking | HIGHER | Count distinct completed booking_id | Operations |
| GMV_M | Gross booking value | triệu VND | HIGHER | Sum eligible booking value / 1.000.000 | Commercial |
| PAYMENT_SUCCESS | Payment success rate 24h | % | HIGHER | Paid checkouts / attempted checkouts | Payments |
| CANCELLATION | Cancellation rate 30d | % | LOWER | Cancelled mature paid bookings / mature paid bookings | Operations |

Nếu KPI có target band (ví dụ SLA phải nằm trong khoảng 95–99%) hoặc tối ưu gần một điểm giữa, bổ sung `MIN_TARGET` và `MAX_TARGET`. Không ép KPI loại này vào HIGHER/LOWER; status cần logic theo khoảng.

### 4.3. Sheet Monthly_Input

Một dòng cho mỗi tháng và KPI. Cấu trúc tối thiểu:

Trong Excel, chuyển vùng này thành Table và đặt tên `tblMonthly`; trong Google Sheets, giữ cùng thứ tự cột và dùng range formulas ở mục 7/23.

| Cột | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| A `Month` | Date đầu tháng | 2026-01-01 |
| B `KPI_ID` | Khóa metric | BOOKINGS |
| C `Plan` | Target đã duyệt | 1.000 |
| D `Actual` | Kết quả thực tế | 980 |
| E `Unit` | Đơn vị | booking |
| F `Direction` | HIGHER/LOWER | HIGHER |
| G `Source_Ref` | Bảng/file/source ID | monthly_ops_v1 |
| H `Actual_As_Of` | Snapshot time | 2026-02-03 08:00 UTC |
| I `Plan_Version` | Phiên bản kế hoạch | FY26_APPROVED |
| J `Note` | Ghi chú nguồn/điều chỉnh | Closed month |
| K `Plan_Numerator` | Numerator kế hoạch cho KPI rate | 920 |
| L `Plan_Denominator` | Denominator kế hoạch cho KPI rate | 1.000 |
| M `Actual_Numerator` | Numerator thực tế cho KPI rate | 915 |
| N `Actual_Denominator` | Denominator thực tế cho KPI rate | 1.000 |

Các cột numerator/denominator là bắt buộc với KPI rate nếu cần tái tạo rate hoặc tính YTD weighted rate; để trống với KPI additive. Số 920/1.000 và 915/1.000 ở trên chỉ minh họa cấu trúc, không phải dữ liệu bổ sung của fixture. Trong workbook cơ bản, mỗi cặp Month + KPI_ID chỉ có một plan version và một actual snapshot. Nếu cần lưu nhiều version hoặc snapshot, phải thêm version/as-of vào khóa và công thức lookup, hoặc tách bảng lịch sử. Không append nhiều snapshot vào bảng hiện tại rồi tiếp tục SUMIFS chỉ theo tháng và KPI.

### 4.4. Sheet Monthly_Compare

Có thể copy các trường đầu vào sang sheet này bằng công thức/Power Query, sau đó bổ sung:

| Cột | Tên | Ý nghĩa |
| --- | --- | --- |
| A | Month | Tháng |
| B | KPI_ID | Metric |
| C | Plan | Kế hoạch |
| D | Actual | Thực tế |
| E | Unit | Đơn vị KPI |
| F | Direction | HIGHER/LOWER |
| G | Variance | Actual − Plan |
| H | Variance_Relative | (Actual − Plan) / ABS(Plan) |
| I | Favorable_Variance | Chênh lệch đã xét chiều tốt/xấu |
| J | Status | Đạt / Chưa đạt / Thiếu dữ liệu |
| K | Prior_Actual | Actual tháng trước |
| L | MoM_Change | Actual tháng này − tháng trước |
| M | MoM_Relative | MoM_Change / ABS(Prior_Actual) |

`Variance` giữ đơn vị gốc. Với KPI rate, hiệu số giữa hai tỷ lệ được diễn giải là **percentage points (pp)**. `Variance_Relative` là mức thay đổi tương đối so với plan, không phải pp.

## 5. Chuẩn hóa dữ liệu trước khi tính

### 5.1. Kiểu dữ liệu và định dạng

- Month: date thật, không phải text.
- Plan/Actual: numeric; không nhập dấu phân cách hàng nghìn hoặc ký hiệu tiền vào chuỗi.
- Rate: lưu dưới dạng decimal, ví dụ 91,5% được lưu là `0,915` rồi định dạng Percentage.
- GMV: dùng cùng currency và scale; trong fixture là triệu VND.
- KPI_ID: mã ổn định, không thay bằng tên hiển thị có dấu hoặc viết tắt tùy ý.
- Direction: chỉ nhận HIGHER hoặc LOWER trong fixture này.
- Missing: để blank và đánh dấu trạng thái thiếu; không tự thay bằng 0.
- Zero: là giá trị số hợp lệ khi thực tế thực sự bằng 0.

### 5.2. Không nhầm blank với zero

Blank có nghĩa dữ liệu chưa có/chưa được xác nhận. Zero là một kết quả đã quan sát bằng 0.

Ví dụ:

- Actual bookings = 0: có thể là tháng không phát sinh booking.
- Actual bookings blank: file chưa được nạp hoặc chưa đóng kỳ.
- Payment success = 0%: có dữ liệu và không checkout nào thành công.
- Payment success blank: chưa có đủ dữ liệu để tính.

Nếu thay blank bằng zero, bảng có thể báo “chưa đạt” trong khi thực tế chưa có dữ liệu.

### 5.3. Dữ liệu rate phải được tổng hợp đúng cách

Payment success rate tháng = tổng paid checkouts trong tháng / tổng attempted checkouts trong tháng.

Không lấy trung bình đơn giản của 30 daily rates nếu mỗi ngày có denominator khác nhau. Ví dụ, ngày A có 9/10 = 90%, ngày B có 90/100 = 90%; trung bình hai tỷ lệ bằng 90%, nhưng nếu ngày A là 1/2 = 50% và ngày B là 90/100 = 90%, trung bình daily là 70%, còn ratio of sums là 91/102 = 89,22%. Hai phép tính trả lời câu hỏi khác nhau.

Tương tự, cancellation rate phải dùng tổng cancelled mature bookings / tổng paid mature bookings, không lấy trung bình các tỷ lệ theo ngày.

## 6. Tính variance và đánh giá KPI

### 6.1. Variance tuyệt đối

\[
\text{Variance} = \text{Actual} - \text{Plan}
\]

Ví dụ Bookings tháng 1:

- Plan = 1.000 booking.
- Actual = 980 booking.
- Variance = 980 − 1.000 = **−20 booking**.

Với GMV tháng 4:

- Plan = 1.725 triệu VND.
- Actual = 1.810 triệu VND.
- Variance = **+85 triệu VND**.

Với Payment success tháng 1:

- Plan = 92,0%.
- Actual = 91,5%.
- Variance = **−0,5 pp**.

Với Cancellation tháng 1:

- Plan = 5,0%.
- Actual = 5,4%.
- Variance = **+0,4 pp**. Đây là chênh lệch bất lợi vì KPI có chiều LOWER.

### 6.2. Variance tương đối

\[
\text{Variance relative}
=
\frac{\text{Actual} - \text{Plan}}{|\text{Plan}|}
\]

Ví dụ:

- Bookings tháng 1: \((980-1000)/1000=-2\%\).
- Payment success tháng 1: \((0,915-0,920)/0,920\approx-0,543\%\) tương đối; hiệu số gốc vẫn là −0,5 pp.
- Cancellation tháng 1: \((0,054-0,050)/0,050=+8\%\) tương đối; hiệu số gốc là +0,4 pp.

Nếu Plan = 0, variance tuyệt đối vẫn tính được nhưng variance tương đối không xác định. Trả blank/N.A. và nêu rõ, không chia cho 0.

### 6.3. Favorable variance và status

Để so sánh KPI có chiều tốt khác nhau, tạo một biến trung gian:

\[
\text{Favorable variance}
=
(\text{Actual}-\text{Plan})
\times
\begin{cases}
+1 & \text{Direction = HIGHER}\\
-1 & \text{Direction = LOWER}
\end{cases}
\]

- Favorable variance ≥ 0: đạt hoặc tốt hơn target.
- Favorable variance < 0: chưa đạt target.
- Thiếu Plan hoặc Actual: không phân loại đạt/chưa đạt.
- Direction không hợp lệ: báo cấu hình lỗi.

Ví dụ:

| KPI | Plan | Actual | Variance | Direction | Favorable variance | Status |
| --- | ---: | ---: | ---: | --- | ---: | --- |
| Bookings Jan | 1.000 | 980 | −20 | HIGHER | −20 | Chưa đạt |
| GMV Apr | 1.725 | 1.810 | +85 | HIGHER | +85 | Đạt |
| Payment success Jan | 92,0% | 91,5% | −0,5 pp | HIGHER | −0,5 pp | Chưa đạt |
| Cancellation Jan | 5,0% | 5,4% | +0,4 pp | LOWER | −0,4 pp | Chưa đạt |
| Cancellation Apr | 4,8% | 4,5% | −0,3 pp | LOWER | +0,3 pp | Đạt |

Không đảo dấu Actual để làm KPI LOWER trông như HIGHER trong báo cáo nguồn. Giữ số liệu gốc và tạo cột đánh giá riêng.
## 7. Công thức cho bảng đối chứng

Giả sử sheet `Monthly_Compare` có các cột A–M như bảng ở mục 4.4:

- A: Month
- B: KPI_ID
- C: Plan
- D: Actual
- E: Unit
- F: Direction
- G: Variance
- H: Variance_Relative
- I: Favorable_Variance
- J: Status
- K: Prior_Actual
- L: MoM_Change
- M: MoM_Relative

### 7.1. Công thức cơ bản trong Excel Table

Chuyển vùng dữ liệu thành Table bằng **Insert → Table**, đặt tên `tblCompare`. Nhập công thức vào dòng đầu tiên của mỗi calculated column; Excel Table sẽ tự điền xuống.

**Variance — G2**

~~~excel
=IF(OR([@Plan]="",[@Actual]=""),"",[@Actual]-[@Plan])
~~~

**Variance_Relative — H2**

~~~excel
=IF(OR([@Plan]="",[@Actual]="",[@Plan]=0),"",([@Actual]-[@Plan])/ABS([@Plan]))
~~~

**Favorable_Variance — I2**

~~~excel
=IF([@Variance]="","",IF([@Direction]="HIGHER",[@Variance],IF([@Direction]="LOWER",-[@Variance],"")))
~~~

**Status — J2**

~~~excel
=IF(OR([@Plan]="",[@Actual]=""),"THIẾU DỮ LIỆU",IF([@Direction]="HIGHER",IF([@Actual]>=[@Plan],"ĐẠT","CHƯA ĐẠT"),IF([@Direction]="LOWER",IF([@Actual]<=[@Plan],"ĐẠT","CHƯA ĐẠT"),"LỖI DIRECTION")))
~~~

**Prior_Actual — K2**

~~~excel
=IF(COUNTIFS(tblCompare[Month],EDATE([@Month],-1),tblCompare[KPI_ID],[@KPI_ID],tblCompare[Actual],"<>")=0,"",SUMIFS(tblCompare[Actual],tblCompare[Month],EDATE([@Month],-1),tblCompare[KPI_ID],[@KPI_ID]))
~~~

**MoM_Change — L2**

~~~excel
=IF(OR([@Actual]="",[@Prior_Actual]=""),"",[@Actual]-[@Prior_Actual])
~~~

**MoM_Relative — M2**

~~~excel
=IF(OR([@MoM_Change]="",[@Prior_Actual]="",[@Prior_Actual]=0),"",[@MoM_Change]/ABS([@Prior_Actual]))
~~~

Công thức Prior_Actual giả định chỉ có một dòng hợp lệ cho mỗi Month + KPI_ID trong cùng plan version và snapshot. QA phải chặn duplicate trước khi công bố.

### 7.2. Công thức tương đương trong Google Sheets

Giả sử dữ liệu nằm ở hàng 2 trở đi và cột A–M giống cấu trúc trên. Nhập công thức ở hàng 2 rồi fill xuống hoặc dùng ARRAYFORMULA nếu đã kiểm soát vùng dữ liệu.

**Variance — G2**

~~~excel
=IF(OR(C2="",D2=""),"",D2-C2)
~~~

**Variance_Relative — H2**

~~~excel
=IF(OR(C2="",D2="",C2=0),"",(D2-C2)/ABS(C2))
~~~

**Favorable_Variance — I2**

~~~excel
=IF(G2="","",IF(F2="HIGHER",G2,IF(F2="LOWER",-G2,"")))
~~~

**Status — J2**

~~~excel
=IF(OR(C2="",D2=""),"THIẾU DỮ LIỆU",IF(F2="HIGHER",IF(D2>=C2,"ĐẠT","CHƯA ĐẠT"),IF(F2="LOWER",IF(D2<=C2,"ĐẠT","CHƯA ĐẠT"),"LỖI DIRECTION")))
~~~

**Prior_Actual — K2**

~~~excel
=IF(COUNTIFS($A$2:$A,EDATE(A2,-1),$B$2:$B,B2,$D$2:$D,"<>")=0,"",SUMIFS($D$2:$D,$A$2:$A,EDATE(A2,-1),$B$2:$B,B2))
~~~

**MoM_Change — L2**

~~~excel
=IF(OR(D2="",K2=""),"",D2-K2)
~~~

**MoM_Relative — M2**

~~~excel
=IF(OR(L2="",K2="",K2=0),"",L2/ABS(K2))
~~~

Tùy locale của spreadsheet, dấu phân cách tham số có thể là dấu phẩy hoặc dấu chấm phẩy. Dùng đúng locale của file; không thay đổi dấu thập phân của dữ liệu để làm công thức chạy.

### 7.3. Cách kiểm tra công thức bằng một dòng mẫu

Bookings tháng 1:

- Plan = 1.000.
- Actual = 980.
- Variance = −20.
- Variance_Relative = −2%.
- Direction = HIGHER.
- Favorable_Variance = −20.
- Status = CHƯA ĐẠT.
- Prior_Actual, MoM_Change và MoM_Relative để trống vì chưa có tháng trước trong phạm vi.

Cancellation tháng 1:

- Plan = 5,0%.
- Actual = 5,4%.
- Variance = +0,4 pp.
- Variance_Relative = +8%.
- Direction = LOWER.
- Favorable_Variance = −0,4 pp.
- Status = CHƯA ĐẠT.

### 7.4. Khi nào công thức cần đổi?

- Nếu có nhiều plan versions, thêm điều kiện Plan_Version vào COUNTIFS/SUMIFS.
- Nếu có nhiều snapshots, chọn một Actual_As_Of rõ ràng hoặc thêm điều kiện as-of.
- Nếu tháng bị thiếu, không tự lấy tháng gần nhất có dữ liệu làm prior month; cần báo missing period.
- Nếu KPI có target band, status phải kiểm Actual nằm trong [MIN_TARGET, MAX_TARGET].
- Nếu plan bằng 0, relative variance là N/A; không chia cho 0.
- Nếu prior actual bằng 0, MoM relative là N/A; vẫn có thể hiển thị MoM absolute change.

## 8. Đọc bảng đối chứng và giải thích kết quả

### 8.1. Kết quả theo KPI trong bốn tháng

| KPI | Jan variance | Jan status | Feb variance | Feb status | Mar variance | Mar status | Apr variance | Apr status |
| --- | ---: | --- | ---: | --- | ---: | --- | ---: | --- |
| Bookings | −20 | Chưa đạt | +30 | Đạt | −30 | Chưa đạt | +45 | Đạt |
| GMV | −30 triệu | Chưa đạt | +45 triệu | Đạt | −45 triệu | Chưa đạt | +85 triệu | Đạt |
| Payment success | −0,5 pp | Chưa đạt | +0,3 pp | Đạt | −0,4 pp | Chưa đạt | +0,4 pp | Đạt |
| Cancellation | +0,4 pp | Chưa đạt | −0,1 pp | Đạt | +0,3 pp | Chưa đạt | −0,3 pp | Đạt |

Bảng cho thấy mỗi KPI đạt hai trong bốn tháng, nhưng không nên gộp thành một kết luận chung “business đạt 50%”. Các KPI có ý nghĩa, trọng số và tác động khác nhau. Nếu cần score tổng hợp, phải có phương pháp weighting được business owner duyệt trước.

### 8.2. Tách magnitude khỏi status

Status chỉ trả lời đạt hay chưa đạt. Magnitude trả lời chênh lệch lớn đến đâu.

Ví dụ:

- Bookings tháng 1 thiếu 20 booking, tương đương −2%.
- Payment success tháng 1 thiếu 0,5 pp, tương đương −0,543% so với plan.
- Cancellation tháng 1 cao hơn 0,4 pp, tương đương +8% so với plan.

Không xếp mức độ ưu tiên chỉ theo variance tương đối: một KPI có relative variance lớn nhưng quy mô nhỏ có thể ít ảnh hưởng hơn một KPI có absolute impact lớn. Kết hợp magnitude, business impact, uncertainty và khả năng hành động.

### 8.3. Không cộng các KPI khác đơn vị

Không cộng 20 booking, 30 triệu VND và 0,5 pp thành một tổng variance. Có thể chuẩn hóa hoặc quy đổi sang giá trị kinh tế nếu có mô hình và giả định được phê duyệt; nếu không, trình bày riêng.

## 9. Phân tích month-over-month (MoM)

MoM so sánh Actual tháng hiện tại với Actual tháng trước của **cùng KPI**.

\[
\text{MoM change}_t = \text{Actual}_t - \text{Actual}_{t-1}
\]

\[
\text{MoM relative}_t =
\frac{\text{Actual}_t-\text{Actual}_{t-1}}
{|\text{Actual}_{t-1}|}
\]

Ví dụ:

- Bookings: Jan 980 → Feb 1.080: tăng 100 booking, khoảng +10,20%.
- GMV: Jan 1.470 → Feb 1.620 triệu: tăng 150 triệu, khoảng +10,20%.
- Payment success: Jan 91,5% → Feb 92,8%: tăng 1,3 pp.
- Cancellation: Jan 5,4% → Feb 4,9%: giảm 0,5 pp, là chuyển biến tốt vì LOWER.

### 9.1. MoM không thay thế Plan vs Actual

Bookings có thể tăng MoM nhưng vẫn dưới plan. Ngược lại, KPI có thể giảm MoM nhưng vẫn cao hơn mục tiêu. Luôn hiển thị hai phép so sánh tách biệt.

### 9.2. Xử lý tháng đầu tiên và tháng bị thiếu

- Tháng đầu tiên trong phạm vi: MoM để trống/N.A.
- Tháng trước không có dòng hoặc actual chưa có: hiển thị MISSING, không lấy 0.
- Actual tháng trước bằng 0: MoM absolute vẫn tính; MoM relative là N/A.
- Nếu dùng fiscal calendar, lấy prior period từ calendar mapping, không luôn dùng EDATE.

## 10. Year-to-date (YTD) và lũy kế

Với KPI dạng additive như Bookings hoặc GMV:

\[
\text{YTD variance} = \sum \text{Actual}_{Jan:t} - \sum \text{Plan}_{Jan:t}
\]

\[
\text{YTD relative} =
\frac{\sum \text{Actual}_{Jan:t}-\sum \text{Plan}_{Jan:t}}
{|\sum \text{Plan}_{Jan:t}|}
\]

Ví dụ Bookings đến hết tháng 4:

- Plan YTD = 1.000 + 1.050 + 1.100 + 1.150 = 4.300.
- Actual YTD = 980 + 1.080 + 1.070 + 1.195 = 4.325.
- Variance YTD = +25 booking, tương đương khoảng +0,58%.

Với GMV:

- Plan YTD = 6.450 triệu VND.
- Actual YTD = 6.505 triệu VND.
- Variance YTD = +55 triệu VND, khoảng +0,85%.

### 10.1. Không cộng tỷ lệ để tính YTD

Payment success YTD phải tính:

\[
\frac{\text{Tổng paid checkouts YTD}}
{\text{Tổng attempted checkouts YTD}}
\]

Cancellation YTD phải tính:

\[
\frac{\text{Tổng cancelled paid bookings mature YTD}}
{\text{Tổng paid bookings mature YTD}}
\]

Nếu chỉ lưu monthly rate mà không lưu numerator và denominator, không thể tính chính xác YTD weighted rate. Hãy giữ underlying counts trong data model hoặc lấy lại từ source.

### 10.2. So sánh YTD cùng phạm vi

- Actual YTD và Plan YTD phải có cùng tháng bắt đầu/kết thúc.
- Không so 4 tháng actual với 12 tháng plan.
- Nếu tháng hiện tại chưa đóng, đánh dấu partial/provisional.
- Với KPI có maturity window, chỉ cộng cohort đủ follow-up theo quy tắc đã định.




## 11. Xây dashboard tháng

Dashboard trả lời nhanh ba câu hỏi: kết quả hiện tại thế nào, chỗ nào lệch kế hoạch và người xem cần chú ý điều gì.

### 11.1. Bố cục gợi ý

**Phần đầu — reporting context**

- Tháng được chọn.
- Actual as-of.
- Plan version.
- Trạng thái báo cáo: provisional/final.
- Link tới metric definitions và nguồn.

**Phần KPI cards**

- Số KPI đạt / tổng KPI.
- Bookings: Plan, Actual, Variance.
- GMV: Plan, Actual, Variance.
- Payment success: Plan, Actual, pp variance.
- Cancellation: Plan, Actual, pp variance.

**Phần xu hướng**

- Biểu đồ Plan vs Actual theo tháng cho từng KPI.
- MoM change.
- YTD Plan vs Actual với KPI additive.
- Rate trend và denominator/volume tương ứng.

**Phần hành động**

- KPI chưa đạt.
- Variance lớn hoặc vượt ngưỡng.
- Missing/provisional data.
- Owner, next action và due date.

### 11.2. Không vẽ KPI khác đơn vị trên cùng một trục

Bookings, GMV, payment success và cancellation có đơn vị, quy mô khác nhau. Dùng chart riêng theo KPI hoặc small multiples có scale được ghi rõ. Không dùng một trục chung khiến rate nhỏ nhìn như bằng 0, cũng không dùng secondary axis để che khác biệt.

### 11.3. Chart Plan vs Actual

- Bookings và GMV: clustered columns hoặc line chart theo tháng.
- Payment success và cancellation: line chart theo tháng, hiển thị %; nếu muốn nhấn variance, có thể thêm target line.
- Chỉ đưa tháng có actual vào line actual; không nối qua missing month như thể có quan sát.
- Hiển thị plan line/target rõ và ghi chú nếu target thay đổi giữa các tháng.
- Đặt đơn vị, kỳ và as-of trong title/subtitle.

### 11.4. Pivot table và slicers

Trong Excel:

1. Chọn vùng `Monthly_Compare` đã kiểm tra.
2. Insert → PivotTable.
3. Rows: Month.
4. Columns: KPI_ID hoặc dùng KPI_ID làm Filter.
5. Values: Sum of Plan, Sum of Actual đối với KPI additive.
6. Với rate, dùng underlying numerator và denominator để tính ratio; không dùng Sum of Rate.
7. Thêm Slicer cho KPI_ID, Direction, Owner hoặc Region nếu có dimension được duyệt.

Trong Google Sheets:

1. Chọn vùng dữ liệu đã kiểm tra.
2. Insert → Pivot table.
3. Rows: Month; Columns/Filter: KPI_ID.
4. Values: Plan và Actual đối với counts/amounts.
5. Rate: pivot numerator và denominator rồi tạo calculated ratio ở vùng riêng.
6. Dùng Data → Add a slicer nếu cấu trúc dữ liệu và quyền truy cập phù hợp.

Pivot giúp tổng hợp và khám phá. Nó không sửa được grain sai hoặc duplicate trong nguồn.

## 12. Conditional formatting và khả năng đọc

### 12.1. Quy tắc định dạng

- Status = ĐẠT: dùng màu trung tính tích cực.
- Status = CHƯA ĐẠT: dùng màu cảnh báo.
- Status = THIẾU DỮ LIỆU hoặc LỖI DIRECTION: dùng màu cảnh báo khác, không gộp với performance failure.
- Variance lớn hơn ngưỡng materiality: in đậm hoặc gắn icon.
- Provisional month: gắn nhãn, không chỉ dùng màu.
- Negative/positive variance cần theo Direction; dấu dương không luôn tốt.

### 12.2. Ví dụ công thức conditional formatting

Với Google Sheets, chọn vùng dòng dữ liệu và dùng Custom formula:

- Chưa đạt: `=$J2="CHƯA ĐẠT"`.
- Đạt: `=$J2="ĐẠT"`.
- Thiếu dữ liệu: `=$J2="THIẾU DỮ LIỆU"`.

Trong Excel, có thể tạo rule “Use a formula to determine which cells to format” với cùng logic, áp dụng cho vùng bảng. Nếu cột Status ở vị trí khác, cập nhật tham chiếu theo layout thực tế.

### 12.3. Không dùng màu làm định nghĩa

Mỗi màu phải đi cùng text status hoặc legend. Màu sắc có thể không phân biệt được với người dùng bị hạn chế thị giác hoặc khi in đen trắng. Không dùng màu đỏ/xanh làm thông tin duy nhất.

## 13. Data quality checks trong spreadsheet

Tạo sheet `QA_Checks` và đánh dấu PASS/FAIL trước khi refresh dashboard.

| Check | Cách kiểm tra | Pass condition |
| --- | --- | --- |
| Required fields | COUNTBLANK trên Month, KPI_ID, Plan, Actual, Direction | Không thiếu field bắt buộc; blank Actual được đánh dấu provisional |
| Unique key | COUNTIFS theo Month + KPI_ID | Mỗi key có đúng một dòng |
| Valid month | Month là date đầu tháng | Không có text hoặc ngày giữa tháng ngoài quy tắc |
| KPI mapping | KPI_ID tồn tại trong KPI_Definitions | Không có KPI_ID lạ |
| Direction | HIGHER hoặc LOWER | Không có giá trị sai chính tả |
| Numeric values | ISNUMBER cho Plan/Actual | Không có số lưu dưới dạng text |
| Rate range | Rate trong [0,1] nếu là tỷ lệ 0–100% | Không có rate âm hoặc lớn hơn 100% nếu metric không cho phép |
| Plan version | Một version được chọn | Không trộn approved plan với draft |
| Snapshot | Actual_As_Of xác định | Không trộn nhiều snapshots |
| Maturity | Outcome window đã đủ | Không gắn provisional thành final |
| Reconciliation | So với source-of-truth | Chênh lệch trong tolerance đã duyệt |
| Formula integrity | Calculated columns có công thức | Không có ô bị ghi đè bằng value |

### 13.1. Kiểm tra duplicate key

Nếu A là Month và B là KPI_ID, có thể thêm cột QA:

~~~excel
=COUNTIFS($A$2:$A,A2,$B$2:$B,B2)
~~~

Kết quả phải bằng 1 trong workbook một plan version/snapshot. Nếu lớn hơn 1, dừng tổng hợp và tìm nguyên nhân; không xóa duplicate tùy tiện khi chưa biết đó là bản ghi trùng hay hai version khác nhau.

### 13.2. Kiểm tra missing và kiểu dữ liệu

~~~excel
=IF(A2="","MISSING MONTH",IF(B2="","MISSING KPI",IF(NOT(ISNUMBER(C2)),"INVALID PLAN",IF(AND(D2<>"",NOT(ISNUMBER(D2))),"INVALID ACTUAL","CHECK"))))
~~~

Đây là rule minh họa cho dòng có Month, KPI_ID, Plan và Actual. Nếu Actual blank là tình trạng hợp lệ của tháng chưa đóng, gắn PROVISIONAL và loại khỏi final KPI summary cho đến khi owner xác nhận.

### 13.3. Kiểm tra range của rate

Nếu rate được lưu dạng decimal:

~~~excel
=IF(OR(C2<0,C2>1,D2<0,D2>1),"RATE OUT OF RANGE","OK")
~~~

Áp dụng rule cho đúng KPI rate; không áp dụng cho counts hoặc GMV.

### 13.4. Không tự động xóa dòng lỗi

- Duplicate: xác định nguyên nhân và source of truth.
- Missing actual: hỏi owner hoặc giữ trạng thái provisional.
- Invalid rate: kiểm scale (91,5 thay vì 0,915) và nguồn.
- Unknown KPI_ID: cập nhật dictionary sau phê duyệt.
- Formula overwritten: phục hồi công thức từ template/version đã review.

## 14. Đối soát và giải thích variance

### 14.1. Đối soát từ tổng đến chi tiết

Với Bookings:

1. So sánh tổng completed booking count với source-of-truth.
2. Kiểm trạng thái booking và timezone.
3. Loại test/internal nếu metric contract yêu cầu.
4. Kiểm duplicate booking_id và late status changes.
5. So sánh tổng theo ngày rồi cộng lên tháng.

Với GMV:

1. Xác nhận currency, scale và gross/net definition.
2. Đối soát booking value với ledger/financial source phù hợp.
3. Xử lý refund, cancellation, adjustment theo policy đã duyệt.
4. Không trộn gross booking value với recognized revenue.
5. Kiểm rounding và FX conversion nếu có nhiều currency.

Với payment success và cancellation:

1. Kiểm numerator/denominator.
2. Kiểm unique checkout_id/booking_id ở grain phù hợp.
3. Đối soát payment capture/cancellation events.
4. Kiểm retries, pending, late callbacks và maturity.
5. Recompute ratio of sums từ underlying counts.

### 14.2. Phân biệt variance thật với variance do định nghĩa

Variance có thể đến từ:

- Business performance thay đổi.
- Plan version hoặc scope thay đổi.
- Metric definition thay đổi.
- Source pipeline trễ hoặc backfill.
- Currency/scale/timezone khác nhau.
- Duplicate, missing hoặc late events.
- Cohort chưa đủ maturity.

Trước khi gửi kết luận, ghi rõ nguyên nhân nào đã loại trừ và nguyên nhân nào còn chưa biết.

### 14.3. Từ variance sang câu hỏi điều tra

| Quan sát | Câu hỏi tiếp theo |
| --- | --- |
| Bookings thấp hơn plan | Traffic, conversion, capacity, cancellation hay supply thay đổi? |
| GMV tăng nhưng bookings giảm | Average booking value/mix thay đổi hay có vấn đề scope? |
| Payment success thấp hơn plan | Provider, payment method, platform, retry, failure code hay tracking? |
| Cancellation cao hơn plan | Cohort, booking type, lead time, customer/host reason hay policy? |
| KPI đổi đột ngột đúng ngày refresh | Có schema, query, calendar hoặc source change không? |

Không kết luận nguyên nhân từ một bảng đối chứng. Bảng chỉ xác định vị trí và độ lớn của chênh lệch để mở investigation có mục tiêu.

## 15. Quy trình cập nhật workbook hàng tháng

1. Khóa plan version đã duyệt và lưu approval reference.
2. Chốt reporting calendar, as-of và timezone.
3. Refresh nguồn actual từ data source được phép.
4. Aggregate raw data về grain tháng × KPI.
5. Chạy QA: uniqueness, missingness, range, maturity và reconciliation.
6. Nạp Monthly_Input; không ghi đè lịch sử đã đóng nếu không có change approval.
7. Refresh Monthly_Compare formulas/pivots.
8. Kiểm dashboard, chart và status.
9. Ghi commentary cho variance material và owner/action.
10. Reviewer kiểm tra; lưu snapshot/report version và phát hành cho đúng audience.

### 15.1. Close checklist

- [ ] Plan version đúng và đã được phê duyệt.
- [ ] Actual as-of và timezone được ghi.
- [ ] Tất cả KPI dùng đúng definition/version.
- [ ] Không có duplicate Month + KPI_ID.
- [ ] Missing/provisional được đánh dấu.
- [ ] Rate được tính bằng ratio of sums.
- [ ] Direction HIGHER/LOWER đúng.
- [ ] MoM/YTD cùng phạm vi thời gian.
- [ ] Source reconciliation pass.
- [ ] Dashboard và commentary được reviewer duyệt.


## 16. Quản trị metric, plan version và lịch sử

Bảng đối chứng chỉ đáng tin nếu định nghĩa và baseline được quản lý.

### 16.1. Plan version

Một kế hoạch có thể được cập nhật trong năm. Cần phân biệt:

- **Approved plan:** baseline chính thức dùng để đánh giá.
- **Reforecast:** dự báo cập nhật sau khi có thông tin mới.
- **Scenario:** giả định “what-if”, không phải target đã duyệt.
- **Actual:** kết quả đã quan sát tại một snapshot/as-of.

Không thay approved plan bằng reforecast trong bảng lịch sử mà không lưu version. Nếu muốn so sánh với forecast, thêm cột/metric riêng và ghi rõ loại.

### 16.2. Metric version

Tạo version mới nếu thay đổi có thể làm thay ý nghĩa KPI:

- Booking definition hoặc trạng thái nào được tính.
- GMV gross/net, currency hoặc refund treatment.
- Payment success window, checkout eligibility hoặc retry logic.
- Cancellation window, cohort anchor hoặc maturity rule.
- Timezone hoặc fiscal calendar.

Nếu metric definition thay đổi giữa các tháng, không vẽ trend liền mạch như thể định nghĩa giống nhau. Ghi change marker, tính lại lịch sử nếu được phép, hoặc trình bày hai series riêng.

### 16.3. Actual snapshot và late-arriving data

Mỗi lần phát hành nên ghi:

- Actual_As_Of.
- Source refresh timestamp.
- Data pipeline version nếu có.
- Metric dictionary version.
- Workbook/report version.
- Người tạo và reviewer.
- Có backfill/restatement hay không.

Nếu actual tháng đã phát hành được cập nhật, lưu change log gồm giá trị cũ, giá trị mới, lý do, nguồn, approver và ngày hiệu lực. Không âm thầm ghi đè.

## 17. Bảo vệ workbook và chia sẻ

### 17.1. Phân quyền theo vai trò

- Người xem business review: chỉ xem dashboard và commentary.
- Analyst: cập nhật input, công thức, QA và dashboard theo quyền.
- Metric owner: xác nhận định nghĩa và target.
- Data owner: xác nhận nguồn và reconciliation.
- Workbook owner: quản lý version, sharing và release.

Không chia sẻ workbook chứa dữ liệu nhạy cảm rộng hơn audience cần thiết. Dùng dữ liệu tổng hợp; chỉ đưa dữ liệu cá nhân vào nếu có mục đích, quyền truy cập và cơ sở xử lý được phê duyệt.

### 17.2. Bảo vệ công thức

Trong Excel:

- Protect sheet hoặc lock calculated columns.
- Chỉ mở vùng input cần nhập.
- Đặt công thức ở table columns có kiểm soát.
- Lưu bản template đã review.

Trong Google Sheets:

- Protect ranges/sheets cho công thức và KPI definitions.
- Cấp Editor cho đúng người cần cập nhật.
- Dùng version history để xem thay đổi.
- Không coi protected range là thay thế cho quyền truy cập file.

### 17.3. Không dùng spreadsheet làm database vô hạn

Khi số dòng, số người chỉnh sửa hoặc tần suất cập nhật tăng, hãy chuyển transformation và source of truth về data warehouse/database. Excel/Sheets phù hợp cho tổng hợp, review, phân tích ad hoc và trình bày ở quy mô phù hợp; không nên là nơi duy nhất lưu lịch sử sự kiện hoặc quản lý dữ liệu lớn.

## 18. Viết commentary cho business review

Mỗi KPI material nên có một đoạn ngắn gồm:

1. Kết quả: Plan, Actual và Variance.
2. Xu hướng: MoM/YTD.
3. Tác động hoặc mức độ materiality.
4. Giải thích đã được kiểm chứng và giả thuyết còn mở.
5. Hành động, owner và deadline.

### 18.1. Ví dụ commentary từ fixture

**Bookings — tháng 4**

> Actual đạt 1.195 booking so với plan 1.150, vượt 45 booking (+3,91%). So với tháng 3, actual tăng 125 booking (+11,68%). Cần kiểm tra traffic, conversion và supply để xác định driver; chưa thể quy toàn bộ tăng trưởng cho một thay đổi cụ thể. Owner Operations cập nhật decomposition trước kỳ review tiếp theo.

**Payment success — tháng 3**

> Actual đạt 92,6% so với target 93,0%, thấp hơn 0,4 pp (−0,43% tương đối). So với tháng 2, rate giảm 0,2 pp. Trước khi kết luận provider performance, cần kiểm numerator/denominator, retries, provider mix, platform và callback completeness. Owner Payments xác nhận diagnostic breakdown.

**Cancellation — tháng 4**

> Actual là 4,5% so với target 4,8%, tốt hơn 0,3 pp. Đây là kết quả tích cực theo chiều LOWER. Chỉ so sánh với các cohort đã đủ 30 ngày follow-up; theo dõi refund và support contacts để tránh diễn giải một guardrail đơn lẻ.

### 18.2. Cách viết khi chưa biết nguyên nhân

Dùng các cụm từ:

- “Dữ liệu cho thấy…”
- “Chênh lệch tập trung ở…”
- “Giả thuyết cần kiểm tra là…”
- “Chưa đủ bằng chứng để kết luận…”
- “Bước xác minh tiếp theo là…”

Tránh các câu “do team X”, “do provider Y” hoặc “do release Z” nếu mới chỉ thấy trùng thời điểm.

## 19. Các lỗi thường gặp khi lập bảng đối chứng

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Plan bị sửa theo Actual | Mất baseline | Khóa approved plan version |
| Trộn actual snapshots | Một tháng có nhiều kết quả | Chốt as-of và lưu version |
| Rate lấy trung bình daily | Sai trọng số | Ratio of sums từ numerator/denominator |
| KPI LOWER đánh giá bằng Actual ≥ Plan | Đảo ngược kết luận | Dùng Direction-aware status |
| Blank thay bằng 0 | Báo sai performance | Tách missing khỏi zero |
| Dùng text month | Sort/join sai | Dùng date serial/calendar table |
| Duplicate Month + KPI | Double count | QA uniqueness trước khi tổng hợp |
| Cộng KPI khác đơn vị | Tổng vô nghĩa | Báo riêng hoặc có approved model |
| MoM thay cho Plan vs Actual | Bỏ sót target miss | Hiển thị cả hai |
| YTD rate cộng monthly rates | Sai denominator | Tính từ counts lũy kế |
| Chart trộn units | Gây hiểu nhầm | Một chart/scale cho mỗi KPI |
| Chỉ dùng màu | Khó tiếp cận | Có status text và legend |
| Sửa formula thủ công | Khó tái lập | Protect calculated columns và version template |
| Kết luận causal từ variance | Quy trách nhiệm sai | Điều tra driver và thiết kế causal evidence khi cần |

## 20. Template monthly close có thể tái sử dụng

### 20.1. Monthly input contract

~~~text
Reporting month:
KPI_ID:
KPI definition version:
Plan:
Plan version:
Plan approval date:
Actual:
Unit:
Direction:
Actual as-of:
Source reference:
Numerator (for rate):
Denominator (for rate):
Maturity / ingestion status:
Data owner:
Metric owner:
Analyst:
QA status:
Notes / restatement:
~~~

### 20.2. Monthly commentary template

~~~text
KPI:
Reporting month:
Plan:
Actual:
Absolute variance:
Relative variance:
Direction-aware status:
MoM change:
YTD position:
Data quality / maturity:
What changed:
Evidence checked:
Open hypotheses:
Business impact:
Next action:
Owner:
Due date:
Reviewer:
~~~

### 20.3. Decision log

~~~text
Decision ID:
Date:
Decision owner:
Metric / report version:
Evidence reviewed:
Options considered:
Decision:
Reason:
Assumptions / uncertainty:
Action owner:
Due date:
Follow-up result:
~~~


## 21. Bài tập thực hành

Các bài tập dùng fixture Plan/Actual bốn tháng tại mục 2. Khi câu hỏi cần dữ liệu numerator/denominator, nêu rõ dữ liệu đó chưa có trong bảng summary; không tự suy ra một số liệu chi tiết chưa được cung cấp.

### Bài 1 — Mục đích và decision

Viết mục đích của bảng đối chứng và nêu hai quyết định mà bảng có thể hỗ trợ.

### Bài 2 — Chọn loại so sánh

Phân biệt Plan vs Actual, MoM, YTD và Actual vs Forecast. Nêu một câu hỏi phù hợp cho mỗi loại.

### Bài 3 — Grain

Một dòng trong Monthly_Input đại diện cho điều gì? Khóa nghiệp vụ tối thiểu là gì trong workbook chỉ có một plan version và snapshot?

### Bài 4 — Variance Bookings

Tính variance tuyệt đối và tương đối của Bookings tháng 1.

### Bài 5 — Variance GMV

Tính variance tuyệt đối và tương đối của GMV tháng 4.

### Bài 6 — Percentage points

Payment success tháng 1 có Plan 92,0% và Actual 91,5%. Tính variance theo pp và relative variance.

### Bài 7 — Direction LOWER

Cancellation tháng 1 có Plan 5,0%, Actual 5,4%. Tính variance, favorable variance và status.

### Bài 8 — Cancellation tháng 4

Cancellation tháng 4 có Plan 4,8%, Actual 4,5%. KPI đạt hay chưa đạt? Giải thích.

### Bài 9 — Blank và zero

Giải thích sự khác nhau giữa Actual = 0 và Actual blank. Nêu một rủi ro khi thay blank bằng zero.

### Bài 10 — Plan bằng zero

Nếu Plan = 0 và Actual = 50, có thể tính variance tuyệt đối không? Có thể tính relative variance không?

### Bài 11 — MoM Bookings

Bookings Jan là 980, Feb là 1.080. Tính MoM absolute change và relative change.

### Bài 12 — MoM GMV

GMV Jan là 1.470 triệu VND, Feb là 1.620 triệu VND. Tính MoM change.

### Bài 13 — MoM Payment success

Payment success Jan là 91,5%, Feb là 92,8%. Tính MoM theo pp.

### Bài 14 — MoM Cancellation

Cancellation Jan là 5,4%, Feb là 4,9%. Diễn giải thay đổi theo chiều LOWER.

### Bài 15 — YTD Bookings

Tính Plan YTD, Actual YTD và variance YTD đến hết tháng 4.

### Bài 16 — YTD GMV

Tính Plan YTD, Actual YTD và variance YTD đến hết tháng 4.

### Bài 17 — YTD rate

Vì sao không thể cộng hoặc lấy trung bình đơn giản bốn monthly payment success rates để tính YTD? Cần dữ liệu nào?

### Bài 18 — Duplicate key

Với Month ở cột A và KPI_ID ở cột B, viết công thức đếm số dòng có cùng khóa và nêu pass condition.

### Bài 19 — Calendar

Vì sao Month nên là date thật thay vì text như “Jan-26”? Khi nào cần fiscal calendar mapping?

### Bài 20 — Dashboard

Đề xuất hai loại chart cho bốn KPI trong fixture. Vì sao không đặt cả bốn KPI trên một trục?

### Bài 21 — QA và reconciliation

Nêu ít nhất sáu kiểm tra trước khi phát hành bảng đối chứng. Chọn một check fail và mô tả hành động.

### Bài 22 — Plan và forecast

Giải thích vì sao không được ghi đè approved plan bằng forecast mới. Cần làm gì nếu stakeholder muốn xem cả hai?

### Bài 23 — Risk register

Nêu ba rủi ro có thể làm bảng đối chứng sai hoặc gây hiểu nhầm, cùng cách giảm thiểu.

### Bài 24 — Business commentary

Viết commentary ngắn cho Cancellation tháng 4: Plan 4,8%, Actual 4,5%; cần nêu kết quả, chiều tốt, maturity và bước theo dõi.

## 22. Gợi ý tự đối chiếu

1. **Bài 1:** Theo dõi KPI so với approved plan, phát hiện variance và hỗ trợ ưu tiên investigation/điều chỉnh hành động. Ví dụ quyết định: xem xét nguyên nhân bookings thấp; đánh giá payment/cancellation có cần escalation.
2. **Bài 2:** Plan vs Actual hỏi có đạt target tháng không; MoM hỏi thay đổi so với tháng trước; YTD hỏi tiến độ lũy kế; Actual vs Forecast hỏi kết quả hiện tại có khác outlook mới nhất không.
3. **Bài 3:** Một dòng là một KPI trong một tháng với một plan version và actual snapshot. Khóa tối thiểu Month + KPI_ID khi chỉ có một version/snapshot.
4. **Bài 4:** Variance = 980 − 1.000 = **−20 booking**; relative = −20/1.000 = **−2%**; HIGHER nên chưa đạt.
5. **Bài 5:** Variance = 1.810 − 1.725 = **+85 triệu VND**; relative = 85/1.725 ≈ **+4,93%**; HIGHER nên đạt.
6. **Bài 6:** Variance = 91,5% − 92,0% = **−0,5 pp**; relative = −0,005/0,92 ≈ **−0,543%**.
7. **Bài 7:** Variance = 5,4% − 5,0% = **+0,4 pp**; favorable variance = −0,4 pp vì LOWER; status **CHƯA ĐẠT**.
8. **Bài 8:** 4,5% thấp hơn 4,8%; LOWER nên **ĐẠT**, variance −0,3 pp và favorable variance +0,3 pp.
9. **Bài 9:** Zero là kết quả đo được bằng 0; blank là thiếu/chưa xác nhận. Thay blank bằng zero có thể tạo false miss, kéo sai trung bình hoặc dashboard.
10. **Bài 10:** Variance tuyệt đối = 50. Relative variance không xác định vì mẫu số Plan bằng 0; hiển thị N/A/blank và giải thích.
11. **Bài 11:** 1.080 − 980 = **+100 booking**; relative = 100/980 ≈ **+10,20%**.
12. **Bài 12:** 1.620 − 1.470 = **+150 triệu VND**; relative ≈ 150/1.470 = **+10,20%**.
13. **Bài 13:** 92,8% − 91,5% = **+1,3 pp**. Không diễn giải là tăng 1,3% tương đối.
14. **Bài 14:** 4,9% − 5,4% = **−0,5 pp**; cancellation giảm, tốt hơn theo chiều LOWER. Vẫn cần kiểm cohort maturity và các guardrails khác.
15. **Bài 15:** Plan = **4.300**; Actual = **4.325**; variance = **+25 booking**; relative = 25/4.300 ≈ **+0,58%**.
16. **Bài 16:** Plan = **6.450 triệu VND**; Actual = **6.505 triệu VND**; variance = **+55 triệu VND**; relative = 55/6.450 ≈ **+0,85%**.
17. **Bài 17:** Monthly rates có denominator khác nhau; cần tổng paid checkouts và tổng attempted checkouts trong YTD rồi tính ratio of sums. Cancellation cũng cần tổng cancelled mature bookings / tổng paid mature bookings.
18. **Bài 18:** Công thức: `=COUNTIFS($A$2:$A,A2,$B$2:$B,B2)`. Pass condition bằng 1 trong workbook một plan version/snapshot; lớn hơn 1 cần điều tra.
19. **Bài 19:** Date thật giúp sort, filter, EDATE/SUMIFS và join theo calendar nhất quán. Fiscal calendar cần mapping khi kỳ tài chính không trùng tháng dương lịch.
20. **Bài 20:** Bookings/GMV dùng column hoặc line chart; payment success/cancellation dùng line chart riêng có target line. Units và scales khác nhau nên không gộp chung trục.
21. **Bài 21:** Ví dụ: unique key, required fields, numeric types, rate range, valid KPI/direction, plan version, snapshot, maturity, source reconciliation, formula integrity. Nếu duplicate, dừng phát hành, xác định source/version; không tự xóa.
22. **Bài 22:** Approved plan là baseline lịch sử; forecast là outlook cập nhật. Giữ cả hai cột/series và ghi version/as-of của forecast.
23. **Bài 23:** Ví dụ: late-arriving events, plan version bị sửa, metric definition đổi, month lưu dạng text, rate scale sai, duplicate key. Giảm thiểu bằng snapshot, versioning, data validation, reconciliation và owner review.
24. **Bài 24:** “Cancellation tháng 4 đạt 4,5% so với target 4,8%, tốt hơn 0,3 pp theo chiều LOWER. Chỉ công bố kết quả final nếu paid bookings đã đủ 30 ngày follow-up tại as-of và source reconciliation đạt. Theo dõi refund/support contacts, ghi nhận cohort maturity và owner Operations tiếp tục kiểm tra reason mix.”


## 23. Kiểm tra công thức YTD cho KPI additive

Nếu cột A là Month, B là KPI_ID, C là Plan và D là Actual, có thể dùng SUMIFS để tính lũy kế từ đầu năm tới tháng đang xem.

**Excel Table — YTD Actual**

~~~excel
=SUMIFS(tblCompare[Actual],tblCompare[KPI_ID],[@KPI_ID],tblCompare[Month],">="&DATE(YEAR([@Month]),1,1),tblCompare[Month],"<="&[@Month])
~~~

**Google Sheets — YTD Actual**

~~~excel
=SUMIFS($D$2:$D,$B$2:$B,B2,$A$2:$A,">="&DATE(YEAR(A2),1,1),$A$2:$A,"<="&A2)
~~~

Chỉ dùng công thức này cho KPI additive như counts và amounts. Không dùng SUMIFS trực tiếp trên monthly rate để tính YTD. Nếu workbook có nhiều plan versions/snapshots, thêm điều kiện version/as-of hoặc lọc về đúng snapshot trước khi cộng.

### 23.1. YTD weighted rate từ numerator và denominator

Trong `Monthly_Input`, các cột K–N lưu Plan_Numerator, Plan_Denominator, Actual_Numerator và Actual_Denominator cho KPI rate. Ví dụ dưới đây tính YTD payment success hoặc cancellation theo ratio of sums; chọn đúng KPI_ID và chỉ cộng các cohort đã mature.

**Excel Table — YTD Actual rate**

~~~excel
=IF(SUMIFS(tblMonthly[Actual_Denominator],tblMonthly[KPI_ID],[@KPI_ID],tblMonthly[Month],">="&DATE(YEAR([@Month]),1,1),tblMonthly[Month],"<="&[@Month])=0,"",SUMIFS(tblMonthly[Actual_Numerator],tblMonthly[KPI_ID],[@KPI_ID],tblMonthly[Month],">="&DATE(YEAR([@Month]),1,1),tblMonthly[Month],"<="&[@Month])/SUMIFS(tblMonthly[Actual_Denominator],tblMonthly[KPI_ID],[@KPI_ID],tblMonthly[Month],">="&DATE(YEAR([@Month]),1,1),tblMonthly[Month],"<="&[@Month]))
~~~

**Google Sheets — YTD Actual rate**

~~~excel
=IF(SUMIFS($N$2:$N,$B$2:$B,B2,$A$2:$A,">="&DATE(YEAR(A2),1,1),$A$2:$A,"<="&A2)=0,"",SUMIFS($M$2:$M,$B$2:$B,B2,$A$2:$A,">="&DATE(YEAR(A2),1,1),$A$2:$A,"<="&A2)/SUMIFS($N$2:$N,$B$2:$B,B2,$A$2:$A,">="&DATE(YEAR(A2),1,1),$A$2:$A,"<="&A2))
~~~

Plan YTD rate dùng cùng cấu trúc nhưng thay Actual_Numerator/Actual_Denominator bằng Plan_Numerator/Plan_Denominator (cột K/L trong Monthly_Input). Nếu không có planned weights hoặc actual counts, hiển thị N/A; không suy ra weighted rate từ monthly percentages.

## 24. Kết luận

**Lập bảng đối chứng theo tháng bằng Excel hoặc Google Sheets** bắt đầu bằng việc thống nhất decision, reporting calendar, KPI definition, grain và approved plan version. Workbook nên tách input, KPI dictionary, comparison, dashboard và QA. Bảng so sánh cần giữ nguyên Plan/Actual, tính variance tuyệt đối và tương đối, đánh giá status theo Direction HIGHER/LOWER, đồng thời tách Plan vs Actual khỏi MoM và YTD.

Trong fixture giả lập, Bookings YTD vượt plan 25 booking và GMV YTD vượt plan 55 triệu VND. Payment success và cancellation cần được tính từ numerator/denominator, không cộng monthly rates. Cancellation có chiều LOWER nên mức actual thấp hơn target là kết quả tốt; tháng chưa đủ 30 ngày follow-up phải được đánh dấu provisional.

Một bảng đối chứng tốt không chỉ tô màu ô đạt/chưa đạt. Nó cho thấy nguồn, as-of, version, đơn vị, độ lớn variance, chất lượng dữ liệu, giả thuyết cần kiểm tra và người chịu trách nhiệm hành động. Khi được kiểm tra và quản trị đúng, Excel/Google Sheets trở thành công cụ review có thể tái lập và hỗ trợ **khuyến nghị có căn cứ cho quyết định kinh doanh**.


