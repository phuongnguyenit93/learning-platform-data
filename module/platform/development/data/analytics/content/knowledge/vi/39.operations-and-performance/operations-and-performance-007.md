# Phân tích nhu cầu, công suất và biến động theo thời gian

Một nhóm vận hành ghi nhận **2.140 yêu cầu dịch vụ trong 14 ngày**, còn công suất xử lý hiệu dụng của cả kỳ là **2.134 lượt**. Nếu chỉ so tổng, người quản lý có thể kết luận “gần đủ người, thiếu đúng 6 lượt”. Tuy nhiên, kết thúc kỳ vẫn có **123 yêu cầu tồn đọng**, dù đã có **117 lượt công suất hiệu dụng không sử dụng**. Công suất dư vào đầu tuần **không thể tự dịch chuyển tới ngày cao điểm**; yêu cầu đến thứ Sáu phải chờ khi năng lực ngày thứ Sáu đã kín. Nhìn tổng 14 ngày mà không nhìn trình tự thời gian có thể dẫn tới quyết định bổ sung nhân sự sai ngày, sai ca hoặc sai kỹ năng.

Trong chương **Vận hành và hiệu suất** của module **DATA_ANALYTICS**, bài này hướng dẫn biến câu hỏi kinh doanh “có đủ công suất để đáp ứng nhu cầu không?” thành một kế hoạch phân tích bằng dữ liệu: **định nghĩa nhu cầu → đo công suất danh nghĩa và hiệu dụng → xây chuỗi thời gian → mô phỏng hàng đợi và backlog → tách nhu cầu với throughput → phân tích ngày/tuần, đỉnh tải, xu hướng và dự báo → thử kịch bản phân ca → đánh giá chi phí, SLA, độ bất định và nguyên nhân → đề xuất thay đổi có căn cứ**. Python/pandas và SQL minh họa cách tái tạo và kiểm tra kết quả.

Bộ dữ liệu xuyên suốt là **14 ngày giả định từ thứ Hai 02/11 đến Chủ nhật 15/11/2026**, của một đội xử lý yêu cầu dịch vụ. Tổng **nhu cầu đến 2.140 việc**, công suất danh nghĩa **2.200**, công suất hiệu dụng **2.134**, đã xử lý **2.017**, còn **123 backlog** cuối kỳ. Mỗi yêu cầu trong fixture cần **đúng một lượt xử lý hoàn tất**, không có hủy/đổi ưu tiên/công việc đang xử lý dở và hàng đợi ban đầu bằng 0. **Dữ liệu hoàn toàn là tình huống học tập giả định**, không phải dữ liệu vận hành thực của một doanh nghiệp.

> **Phân biệt quan trọng:** *demand* là lượng công việc khách **muốn yêu cầu**; *arrival/observed demand* là yêu cầu hệ thống **đã ghi nhận**; *capacity* là khả năng xử lý; *throughput* là số việc **hoàn tất**; *backlog* là việc còn chờ. Một con số throughput thấp **không nhất thiết** là demand thấp; một mức utilization cao **không nhất thiết** có SLA tốt. Trong hệ thống thật, nhu cầu còn có thể bị **che khuất** khi khách thấy hết lịch rồi bỏ đi.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định đúng **đơn vị công việc**: request, case, job, ticket, appointment, order hay workload-hour.
2. Phân biệt **nhu cầu phát sinh**, số yêu cầu tiếp nhận, số việc hoàn thành, công suất và tồn đọng.
3. Lập hợp đồng dữ liệu về **múi giờ, lịch ca, ngày hoàn thành, cut-off, as-of và trạng thái**.
4. Tính **công suất danh nghĩa** từ staffing và năng suất chuẩn; điều chỉnh thành **công suất hiệu dụng** khi có downtime, vắng mặt, rework hoặc giới hạn kỹ năng.
5. Dùng công thức tồn đọng \(B_t=B_{t-1}+D_t-X_t-C_t\), phân biệt hoàn tất \(X_t\) và hủy hợp lệ \(C_t\).
6. Tái tạo bảng **14 ngày**, đối soát arrival, completed, idle capacity và backlog từng ngày.
7. Tính **utilization** bằng tổng completed chia tổng effective capacity, không chia bình quân % theo ngày không có trọng số.
8. Giải thích vì sao tổng demand gần bằng tổng capacity nhưng vẫn có backlog lớn.
9. Phân tích **đỉnh nhu cầu, day-of-week, chênh hai tuần, moving average và biến động** với mẫu số hợp lệ.
10. Phân biệt **backlog stock**, **throughput flow**, **completion ratio** và **SLA/lead time thực tế**.
11. Biết khi nào một proxy “xử lý trong ngày” từ mô hình FIFO là hợp lệ và khi nào cần **timestamp từng request**.
12. Lập dự báo demand theo thứ trong tuần, lập kịch bản thấp/cơ sở/cao mà không nhầm với khoảng tin cậy.
13. So sánh **tái phân ca** và **bổ sung công suất**, tính ảnh hưởng tới backlog cuối kỳ và công suất nhàn rỗi.
14. Phân tích **chi phí biên trên lượt xử lý tăng thêm**, nhưng không mặc định hoàn tất sớm đồng nghĩa doanh thu tăng thêm.
15. Nhận diện **censored demand, bottleneck, năng suất thay đổi, skill mix, quality guardrails và tương quan theo thời gian**.
16. Viết **pandas và PostgreSQL** tái tạo bài toán, kiểm tra ràng buộc số học và đề xuất quyết định vận hành có thể kiểm chứng.

## 2. Biến câu hỏi kinh doanh thành câu hỏi có thể đo

Câu hỏi rộng “đội vận hành có hoạt động tốt không?” thường dẫn tới nhiều KPI thiếu quan hệ. Nên tách rõ:

| Câu hỏi | Đo cái gì? | Quyết định có thể hỗ trợ |
| --- | --- | --- |
| **Bao nhiêu yêu cầu khách thực sự phát sinh?** | Arrival theo ngày, kênh, loại yêu cầu, các tín hiệu nhu cầu chưa ghi nhận. | Forecast demand và mở kênh tiếp nhận. |
| **Đội có thể hoàn thành bao nhiêu?** | Scheduled staff × năng suất × hệ số sẵn sàng, ràng buộc thiết bị/kỹ năng. | Phân ca, training, đầu tư công cụ. |
| **Đã hoàn thành bao nhiêu?** | Distinct completed jobs theo `completed_at`. | Thông lượng thực tế. |
| **Còn bao nhiêu chờ?** | Opening backlog + arrivals − completed − cancellations. | Tổ chức xử lý nợ công việc. |
| **Khách chờ bao lâu?** | Request timestamps, first-response, completed-at, SLA policy. | Ưu tiên chất lượng dịch vụ. |
| **Nhu cầu có tăng vào ngày/giờ nào?** | Time series đủ kỳ, weekday/holiday/peak quantiles. | Tăng năng lực đúng thời điểm. |
| **Thay đổi nào hiệu quả hơn?** | Đối chiếu kịch bản, chi phí, workload, SLA, outcome thực nghiệm. | Dịch ca hay thuê thêm người. |

Đối với module **DATA_ANALYTICS**, kết quả không dừng ở mô tả xu hướng. Bản phân tích có giá trị phải nói **định nghĩa, bằng chứng, giả định, rủi ro, phương án và điều kiện quyết định**. Không suy quan hệ nhân quả chỉ từ tương quan giữa số nhân sự và throughput.

## 3. Đơn vị đo: một request chưa chắc bằng một đơn vị công việc

Trong fixture, **mỗi request mất một đơn vị công suất**. Vì vậy 100 yêu cầu và 100 capacity slots có thể cân bằng nếu không có backlog.

Nhưng thực tế:

- Một ticket đơn giản mất **5 phút**, một ticket phức tạp mất **2 giờ**.
- Một yêu cầu cần **nhiều giai đoạn**: kiểm tra thông tin, kỹ thuật, nghiệm thu.
- Một đơn có **3 dòng dịch vụ** có thể cần ba lần xử lý khác nhau.
- Một request bị khách gửi trùng qua chat và email phải được **dedup**, không xem là hai nhu cầu thật.
- Một cuộc gọi không được trả lời có thể là demand nhưng **chưa có ticket**.

Khi độ phức tạp không đồng nhất, thay **job count** bằng **workload hours/points có căn cứ**. Ví dụ 10 yêu cầu × 30 phút = **5 workload-hours** khác hoàn toàn 10 yêu cầu × 3 giờ = **30 workload-hours**. Nên lưu cả **số yêu cầu** và **tổng công việc chuẩn hóa**, không mặc định một job bằng nhau khi mô hình được triển khai thật.

### 3.1. Chọn grain của bảng nguồn

| Bảng | Grain đúng | Vai trò |
| --- | --- | --- |
| `requests` | Một `request_id` chuẩn sau dedup | Nhu cầu ghi nhận, `created_at`, loại yêu cầu. |
| `request_status_events` | Nhiều event/request | Lịch sử chuyển trạng thái, hủy, reopen. |
| `completion_events` | Một **economic completion** được công nhận/`request_id` và version | Throughput, không đếm retry hai lần. |
| `staff_shifts` | Một nhân viên × ca × ngày | Staffing, giờ hữu ích, skill. |
| `capacity_calendar` | Một **resource pool** × time bucket | Công suất danh nghĩa, availability, nghỉ/downtime. |
| `daily_operations` | Một **ngày địa phương** × pool/scope đã khóa | Nhu cầu, effective capacity, complete, backlog. |

Không JOIN requests với mỗi status event rồi `COUNT(request_id)`; một request nhiều event sẽ bị nhân số. Tương tự, không JOIN staff shifts với jobs trước khi aggregate và dedup theo mỗi nguồn.

## 4. Ngữ cảnh, cửa sổ và các giả định của fixture

| Thuộc tính | Quy ước |
| --- | --- |
| **Kỳ quan sát** | 14 ngày lịch địa phương, từ **02/11/2026** đến hết **15/11/2026**. |
| **Địa phương và timezone** | `Asia/Ho_Chi_Minh` (UTC+07:00). |
| **Time buckets** | 00:00 tới 00:00 ngày tiếp theo, khoảng **nửa mở** `[start, end)`. |
| **Snapshot as-of** | Giả định dữ liệu đủ tại **20/11/2026 12:00 UTC+07:00**. |
| **Phạm vi** | Một resource pool có thể xử lý mọi job như nhau, không phân mức ưu tiên. |
| **Đơn vị** | `job`/`capacity slot`: một job cần một lượt xử lý hoàn tất. |
| **Thời điểm arrival** | Mô hình cho rằng mọi job đến **đầu ngày**; tính toán backlog cuối ngày theo lịch. |
| **Kỷ luật hàng đợi** | FIFO, ưu tiên backlog cũ trước việc mới; không có gián đoạn/partial completion. |
| **Opening backlog** | **0** ở sáng 02/11. |
| **Cancellations** | **0** trong 14 ngày; chỉ thêm vào công thức tổng quát, không trừ trong fixture. |
| **Nguồn capacity** | Số nhân viên/ca × chuẩn **10 job/nhân viên-ngày**, điều chỉnh availability. |
| **Availability** | **90% vào thứ Tư và thứ Bảy**, **100% các ngày còn lại**. |
| **Năng suất/công suất** | Được coi là capacity xác định cho mỗi ngày, không phụ thuộc backlog hay chất lượng. |
| **Mục tiêu vận hành** | Giảm tồn và chờ mà không tăng chi phí không cần thiết hoặc giảm chất lượng. |

Ngày trong tháng, timezone và trạng thái ở `as_of` **không phải chi tiết trang trí**: nếu request tạo 23:50 giờ Việt Nam nhưng hệ thống lưu UTC, phân nhóm bằng `DATE(created_at_utc)` có thể đưa yêu cầu sang sai ngày.

## 5. Công suất danh nghĩa và công suất hiệu dụng

Công suất danh nghĩa ngày \(t\):

\[
K_t^{\mathrm{nominal}}
=S_t\,p_t,
\]

trong đó \(S_t\) là số nhân viên-ca tương đương đủ kỹ năng và \(p_t\) là **năng suất chuẩn theo job/nhân viên-ca**.

Với tỷ lệ sẵn sàng \(a_t\in[0,1]\):

\[
\boxed{K_t^{\mathrm{effective}}=K_t^{\mathrm{nominal}}a_t.}
\]

Trong fixture, \(p_t=10\) job/nhân viên-ngày. Lịch một tuần lặp lại hai lần:

| Thứ | Nhân viên-ca | Nominal job slots | Availability | Effective job slots |
| --- | ---: | ---: | ---: | ---: |
| **Thứ Hai** | 15 | 150 | 100% | **150** |
| **Thứ Ba** | 15 | 150 | 100% | **150** |
| **Thứ Tư** | 15 | 150 | 90% | **135** |
| **Thứ Năm** | 15 | 150 | 100% | **150** |
| **Thứ Sáu** | 20 | 200 | 100% | **200** |
| **Thứ Bảy** | 18 | 180 | 90% | **162** |
| **Chủ nhật** | 12 | 120 | 100% | **120** |
| **Một tuần** | **110 nhân viên-ca** | **1.100** | — | **1.067** |

Tổn thất so công suất danh nghĩa mỗi tuần:

\[
1.100-1.067=\boxed{33\text{ slots}}.
\]

Hai tuần:

\[
K^{\mathrm{nominal}}=2.200,\quad
K^{\mathrm{effective}}=2.134,\quad
\mathrm{Unavailable}=66.
\]

**Availability khác utilization:** Thứ Tư còn 90% công suất do điều kiện hoạt động; khi cả 135 slots đều có việc và được sử dụng, **utilization trên effective capacity =100%**, không phải 90%.

### 5.1. Khi availability không tuyến tính

Sản xuất thực tế có thể gặp nghẽn máy, thiết bị, người chuyên môn hoặc phần mềm. Khi thiếu một tài nguyên bắt buộc, capacity là **min của các bottlenecks**, không phải luôn `staff ×10×availability`. Ví dụ năng lực nhân sự là 200 việc nhưng thiết bị chỉ xử lý 120 thì công suất khả thi tối đa chỉ **120**. Ở fixture, giả định các ràng buộc này đã được tóm tắt vào effective capacity.

## 6. Dữ liệu nhu cầu 14 ngày

Một tuần đầu từ **02–08/11**, tuần thứ hai **09–15/11/2026**:

| Thứ | Ngày tuần 1 | Nhu cầu tuần 1 | Ngày tuần 2 | Nhu cầu tuần 2 | Effective cap mỗi ngày tương ứng |
| --- | --- | ---: | --- | ---: | ---: |
| Hai | 02/11 | **100** | 09/11 | **110** | 150 |
| Ba | 03/11 | **120** | 10/11 | **130** | 150 |
| Tư | 04/11 | **140** | 11/11 | **160** | 135 |
| Năm | 05/11 | **180** | 12/11 | **200** | 150 |
| Sáu | 06/11 | **220** | 13/11 | **260** | 200 |
| Bảy | 07/11 | **160** | 14/11 | **175** | 162 |
| Chủ nhật | 08/11 | **90** | 15/11 | **95** | 120 |
| **Tổng** | | **1.010** | | **1.130** | **1.067/tuần** |

Tổng nhu cầu:

\[
\boxed{D=1.010+1.130=2.140\text{ jobs}}.
\]

**Tăng nhu cầu tuần 2 so tuần 1:**

\[
\frac{1.130-1.010}{1.010}
=\frac{120}{1.010}
\approx\boxed{11{,}88\%}.
\]

Đây là biến động **hai tuần cụ thể**, chưa đủ bằng chứng nói “tốc độ tăng trưởng 11,88% mỗi tuần trong tương lai”. Có thể có tác động lịch, mùa vụ, chương trình khuyến mại hoặc biến động ngẫu nhiên.

## 7. Phương trình hàng đợi/backlog

Đặt:

- \(D_t\): arrivals trong ngày t.
- \(B_{t-1}\): backlog cuối ngày trước, tức đầu ngày t.
- \(K_t\): effective capacity hôm nay.
- \(X_t\): số job thực **hoàn tất** hôm nay.
- \(C_t\): job **hủy hợp lệ** hoặc rút khỏi hàng đợi hôm nay, nếu có.
- \(B_t\): backlog cuối ngày.

Phương trình bảo toàn:

\[
\boxed{
B_t=B_{t-1}+D_t-X_t-C_t.
}
\]

Trong fixture \(C_t=0\) và hệ thống **work-conserving**: luôn làm đến khi hết việc hoặc hết slots:

\[
\boxed{
X_t=\min(B_{t-1}+D_t,\ K_t).
}
\]

Do vậy:

\[
\boxed{B_t=\max(0,B_{t-1}+D_t-K_t).}
\]

Số slots nhàn rỗi:

\[
\boxed{I_t=K_t-X_t\ge0.}
\]

Một ngày có arrival thấp không có nghĩa capacity rảnh: còn backlog từ hôm trước thì nhân viên vẫn có việc. Ngược lại, tổng capacity hai tuần gần đủ **không bảo đảm** hết backlog nếu nhiều capacity xuất hiện **trước thời điểm demand đến**.

### 7.1. Hủy khác hoàn tất

Trong production, nếu khách bỏ yêu cầu do chờ quá lâu, \(C_t>0\) có thể khiến backlog giảm dù **không có thêm khách được phục vụ**. Không gọi tất cả \(X_t+C_t\) là throughput thành công. Phải tách **completed**, **customer-canceled**, **invalid/duplicate closed** và **transferred**.

## 8. Bảng đầy đủ: nhu cầu, công suất, hoàn tất và backlog

Các số sau được tính tuần tự từ \(B_0=0\), **không tính backlog của mỗi tuần độc lập**.

| Ngày | Demand \(D_t\) | Effective cap \(K_t\) | Backlog đầu ngày | Completed \(X_t\) | Backlog cuối ngày | Idle slots |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **02/11 (Hai)** | 100 | 150 | 0 | **100** | **0** | 50 |
| **03/11 (Ba)** | 120 | 150 | 0 | **120** | **0** | 30 |
| **04/11 (Tư)** | 140 | 135 | 0 | **135** | **5** | 0 |
| **05/11 (Năm)** | 180 | 150 | 5 | **150** | **35** | 0 |
| **06/11 (Sáu)** | 220 | 200 | 35 | **200** | **55** | 0 |
| **07/11 (Bảy)** | 160 | 162 | 55 | **162** | **53** | 0 |
| **08/11 (CN)** | 90 | 120 | 53 | **120** | **23** | 0 |
| **09/11 (Hai)** | 110 | 150 | 23 | **133** | **0** | 17 |
| **10/11 (Ba)** | 130 | 150 | 0 | **130** | **0** | 20 |
| **11/11 (Tư)** | 160 | 135 | 0 | **135** | **25** | 0 |
| **12/11 (Năm)** | 200 | 150 | 25 | **150** | **75** | 0 |
| **13/11 (Sáu)** | 260 | 200 | 75 | **200** | **135** | 0 |
| **14/11 (Bảy)** | 175 | 162 | 135 | **162** | **148** | 0 |
| **15/11 (CN)** | 95 | 120 | 148 | **120** | **123** | 0 |
| **Tổng 14 ngày** | **2.140** | **2.134** | — | **2.017** | **123 cuối kỳ** | **117** |

**Lưu ý:** không cộng cột *backlog đầu/cuối ngày* như các flow. Backlog là **stock tại một thời điểm**. Các cột demand, capacity, completed, idle là **flow/khả năng của từng ngày**, có thể cộng qua ngày.

## 9. Đọc tuần 1: công suất thừa theo tổng nhưng vẫn tồn

Tuần 1 có:

\[
D_{\mathrm{W1}}=1.010,\qquad
K_{\mathrm{W1}}=1.067.
\]

Tưởng như **dư 57 slots**. Thực tế:

\[
X_{\mathrm{W1}}=987,\quad
I_{\mathrm{W1}}=80,\quad
B_{\mathrm{end,W1}}=23.
\]

Kiểm tra:

\[
1.010-987=\boxed{23\text{ việc tồn}}.
\]

\[
1.067-987=\boxed{80\text{ slots nhàn rỗi}}.
\]

**Vì sao tồn và nhàn rỗi cùng xảy ra?** Thứ Hai có 50 slots dư, thứ Ba có 30 slots dư, trong khi yêu cầu dồn từ thứ Tư đến thứ Bảy. Capacity ngày thứ Hai không được “để dành” như hàng tồn kho. Bài học không phải “cứ 1.067 capacity ≥1.010 demand thì backlog=0”, mà là **công suất phải xuất hiện đúng ngày và đúng kỹ năng**.

### 9.1. Ba ngày hình thành backlog

- **04/11:** có 140 mới, cap 135 ⇒ cuối ngày **5**.
- **05/11:** có 5 tồn +180 mới, cap 150 ⇒ cuối ngày **35**.
- **06/11:** có 35 tồn +220 mới, cap 200 ⇒ cuối ngày **55**.

Sang thứ Bảy, dù arrival chỉ 160 và cap 162, đội vẫn có 55 tồn cũ, nên cả 162 slots đều được dùng; tồn còn 53.

## 10. Đọc tuần 2: nhu cầu tăng nhưng capacity không đổi

Tuần 2 có:

\[
D_{\mathrm{W2}}=1.130,\qquad
K_{\mathrm{W2}}=1.067.
\]

Mở tuần 2 còn **23 việc** từ tuần 1. Trong tuần 2:

\[
X_{\mathrm{W2}}=1.030,\quad I_{\mathrm{W2}}=37.
\]

Đối soát:

\[
23+1.130-1.030=\boxed{123\text{ backlog cuối kỳ}}.
\]

Điểm cao nhất của nhu cầu là **260 việc vào thứ Sáu 13/11**; cao hơn cap ngày đó **60 slots**, ngay cả khi chưa tính 75 tồn đầu ngày. Cuối thứ Sáu backlog đã **135**; sang thứ Bảy 14/11 còn lên **148**, là **đỉnh backlog** trong 14 ngày, dù arrival thứ Bảy thấp hơn thứ Sáu.

### 10.1. Đỉnh nhu cầu khác đỉnh backlog

- **Peak demand:** thứ Sáu 13/11, **260 việc mới**.
- **Peak backlog:** thứ Bảy 14/11, **148 việc còn chờ**.
- **Ending backlog:** chủ nhật 15/11, **123**.

Nếu chỉ tăng năng lực vào **ngày có demand peak** mà không xét backlog đã tích lũy từ trước, có thể không đáp ứng được SLA của việc tới sớm hơn.

## 11. Đối soát toàn kỳ theo hai hướng độc lập

Theo phương trình hàng đợi với backlog ban đầu bằng 0, không có hủy:

\[
\boxed{
2.140-2.017=123\text{ backlog cuối}.
}
\]

Theo công suất:

\[
\boxed{
2.134-2.017=117\text{ slots nhàn rỗi}.
}
\]

Kết hợp cả hai:

\[
D-K=2.140-2.134=\boxed{6}.
\]

Nhưng:

\[
B_{\mathrm{end}}=D-X=(D-K)+(K-X)
=6+117=\boxed{123}.
\]

**Đây là minh họa trung tâm:** chênh tổng demand−capacity chỉ **6**, song backlog cuối **123** do đã có **117 slots không dùng được vào thời điểm khách cần**. Trên thực tế còn có rework, skill mismatch và capacity loss khiến khoảng cách lớn hơn.

## 12. Công suất sử dụng (*utilization*) phải dùng mẫu số đúng

Định nghĩa:

\[
\boxed{
\mathrm{Utilization}_{\mathrm{effective}}
=\frac{\sum_t X_t}{\sum_t K_t}.
}
\]

Từ fixture:

\[
\frac{2.017}{2.134}
\approx\boxed{94{,}52\%}.
\]

Nếu chia theo công suất **danh nghĩa**:

\[
\frac{2.017}{2.200}
\approx\boxed{91{,}68\%}.
\]

Đây là **hai tỷ lệ khác mẫu số**, không tự chọn cái nào đẹp hơn. Nên gọi rõ `utilization_effective` và `utilization_nominal`.

Theo tuần:

| Tuần | Completed | Effective cap | Utilization | Idle |
| --- | ---: | ---: | ---: | ---: |
| W1 | **987** | **1.067** | **92,50%** | **80** |
| W2 | **1.030** | **1.067** | **96,53%** | **37** |
| Tổng | **2.017** | **2.134** | **94,52%** | **117** |

**Không** lấy trung bình đơn giản utilization ngày nếu capacity từng ngày khác nhau. Tỷ lệ toàn kỳ đúng là **tổng completed/tổng capacity**; trung bình có trọng số theo capacity sẽ cho cùng kết quả.

### 12.1. Utilization cao có phải mục tiêu tối ưu?

Trong hệ thống có arrival ngẫu nhiên, khi utilization gần 100%, một cú tăng demand hoặc downtime nhỏ có thể gây queue tăng mạnh. Đội có 100% utilization trong nhiều ngày có thể có **SLA tệ và nhân viên quá tải**, không phải “hiệu suất lý tưởng”. Capacity buffer hợp lý tùy biến động nhu cầu, cam kết SLA, tác động của chờ đợi và khả năng co giãn công suất.

## 13. Throughput không phải demand, completed không phải on-time

Tỷ lệ số việc hoàn thành trong phạm vi kỳ quan sát:

\[
\mathrm{CompletedShareByEnd}
=\frac{2.017}{2.140}
\approx\boxed{94{,}25\%}.
\]

Đây là **phần trong 2.140 yêu cầu đã hoàn tất trước cuối ngày 15/11** theo fixture (không có backlog đầu kỳ và không hủy). **Không phải SLA hoàn tất đúng hạn**: một việc đến 04/11, hoàn thành 14/11 vẫn được tính trong 2.017.

Ngược lại, nếu lấy **2017 completed** làm demand, mô hình forecast sẽ học **mức năng lực bị giới hạn**, bỏ qua 123 việc chưa xử lý và các yêu cầu tiềm ẩn do khách bỏ cuộc.

### 13.1. Flow vs stock

- **Demand/arrivals**: flow mỗi ngày; cộng được qua kỳ.
- **Completions**: flow mỗi ngày; cộng được.
- **Capacity**: khả năng flow mỗi ngày; cộng được trong cùng resource/scope.
- **Backlog end**: stock một thời điểm; **không** cộng backlog 14 ngày để nói “đã tồn X việc”.
- **Backlog aging**: phân bố **tuổi chờ** của từng việc ở snapshot; không suy chắc từ tổng backlog.

## 14. Proxy hoàn tất trong ngày và giới hạn của nó

**Chỉ trong fixture**, giả định mọi arrival đến **đầu ngày**, FIFO xử lý **backlog cũ trước**, không hủy và một job dùng một slot. Khi đó số job **mới đến hôm nay được hoàn tất trước hết ngày**:

\[
\boxed{
S_t=\min\bigl(D_t,\max(0,K_t-B_{t-1})\bigr).
}
\]

Ví dụ:

- **05/11:** tồn đầu 5, cap 150 ⇒ phục vụ được **145 việc mới**, còn 35 việc mới tồn.
- **07/11:** tồn đầu 55, cap 162 ⇒ phục vụ được **107 việc mới** trong 160 arrivals.
- **15/11:** tồn đầu 148, cap 120 ⇒ **0 việc mới** được phục vụ trong ngày, dù đội xử lý 120 việc từ backlog.

Tính tất cả ngày:

\[
\sum_t S_t=\boxed{1.491\text{ việc mới được hoàn tất trong ngày}}.
\]

Tỷ lệ proxy:

\[
1.491/2.140\approx\boxed{69{,}67\%}.
\]

Đây là **kết quả mô hình theo giả định mạnh**, **không phải SLA quan sát** của khách: dữ liệu ngày không cho biết khách đến 08:00 hay 23:50, đội có ưu tiên, ca làm kéo dài bao lâu và ngưỡng SLA là mấy giờ. Muốn đo **P90/P95 lead time**, tỷ lệ hoàn tất trong 24 giờ hoặc first-response SLA, phải có **timestamp và chính sách đồng hồ SLA ở từng request**.

## 15. Biến động theo ngày trong tuần

Trung bình arrival của **hai lần xuất hiện mỗi thứ**:

| Thứ | Nhu cầu W1 | Nhu cầu W2 | Bình quân 2 tuần | Thay đổi W2−W1 |
| --- | ---: | ---: | ---: | ---: |
| Hai | 100 | 110 | **105** | +10 |
| Ba | 120 | 130 | **125** | +10 |
| Tư | 140 | 160 | **150** | +20 |
| Năm | 180 | 200 | **190** | +20 |
| Sáu | 220 | 260 | **240** | +40 |
| Bảy | 160 | 175 | **167,5** | +15 |
| Chủ nhật | 90 | 95 | **92,5** | +5 |

Hai ngày thứ Sáu có tổng demand **480/2.140 ≈22,43%** của toàn bộ 14 ngày. Công suất hiệu dụng của hai thứ Sáu là **400 slots**, còn backlog đầu thứ Sáu lần lượt là 35 và 75 việc. Đây là tín hiệu đáng xem xét **năng lực ngày thứ Năm–Bảy**, không phải bằng chứng về “mùa vụ thứ Sáu” từ chỉ **hai tuần**.

### 15.1. Phân biệt pattern và seasonality

Một mô hình thực sự có **weekly seasonality** cần nhiều chu kỳ, ngày lễ/chiến dịch/ngoại lệ và các phép đánh giá ngoài mẫu. Hai lần quan sát mỗi thứ chỉ đủ làm **minh họa pattern khả dĩ**, không đủ ước lượng chắc chắn một hiệu ứng mùa vụ có thể áp dụng lâu dài.

## 16. Đo độ phân tán thay vì chỉ nhìn trung bình

Tổng demand 2.140 trong 14 ngày:

\[
\bar D=2.140/14\approx\boxed{152{,}86\text{ jobs/ngày}}.
\]

**Đỉnh** là 260, cao hơn mean:

\[
260/152{,}86\approx\boxed{1{,}70\text{ lần}}.
\]

Độ lệch chuẩn **mẫu** của 14 giá trị demand:

\[
s_D\approx\boxed{50{,}56\text{ jobs/ngày}},
\]

hệ số biến thiên mẫu:

\[
\mathrm{CV}=s_D/\bar D\approx\boxed{33{,}08\%}.
\]

Những con số này **mô tả 14 ngày**; chúng **không đủ** để quy định nhu cầu tương lai tuân theo phân phối chuẩn hoặc để xác lập p95 capacity ổn định. Đối với forecast, cần kiểm tra outliers, weekends/holidays, thay đổi sản phẩm và cấu trúc thời gian.

### 16.1. Tránh dùng average để cấp lịch peak

Nếu bố trí đúng **153 slots/ngày** vì mean demand ≈153, tổng 14 ngày có thể gần đủ nhưng những ngày 220–260 arrivals vẫn có backlog. Phân ca nên dựa theo **profile theo thời điểm**, khả năng carry-over và SLA, không chỉ average.

## 17. Moving average, trend và ngày chốt

Các chỉ số thường dùng:

- **7-day trailing average:** trung bình demand 7 ngày kết thúc tại t; giúp làm mượt biến động ngày trong tuần nhưng có thể che peak.
- **Week-over-week same weekday:** so thứ Sáu tuần này với thứ Sáu tuần trước, tránh trộn ngày khác nhau.
- **Rolling peak / p90 / p95:** xem demand ở tail, nhưng percentile từ chỉ 14 ngày rất nhiễu và phụ thuộc phương pháp nội suy.
- **Change point:** kiểm tra liệu nhu cầu đổi mức sau khuyến mại, giá mới, giới hạn giờ mở cửa hay sự cố sản phẩm.
- **Backlog growth rate:** chênh tồn theo ngày, có thể tăng do demand tăng **hoặc** effective capacity giảm.

Trong fixture:

\[
\mathrm{W2/W1}=1.130/1.010-1\approx\boxed{11{,}88\%}.
\]

Riêng thứ Sáu:

\[
260/220-1\approx\boxed{18{,}18\%}.
\]

Không nói nhu cầu cả tháng chắc chắn tăng 11,88%/tuần hoặc tăng 18,18% mỗi thứ Sáu chỉ từ hai điểm. Hãy kiểm tra **nhiều tuần**, thời gian dịp lễ và chất lượng ghi nhận nhu cầu.

## 18. Nhu cầu bị che khuất bởi giới hạn công suất

Fixture giả định **mọi nhu cầu 2.140 đều được ghi thành request**, kể cả khi phải xếp hàng. Thực tế có thể:

- Lịch đặt chỗ hiển thị **“hết chỗ”**, khách thoát trước khi tạo request.
- Chat queue quá dài khiến khách bỏ cuộc.
- Website gặp lỗi trước bước submit, nên analytics chỉ thấy **successful requests**.
- Người dùng gửi lặp khi chưa có phản hồi, tạo duplicate arrivals.
- Kênh điện thoại không ghi miss calls, dẫn đến **under-count demand**.
- Đội đóng cửa sớm làm ít yêu cầu được tiếp nhận, hệ thống nhìn giống “nhu cầu giảm”.

Nên xây **demand funnel**:

~~~text
Khách có nhu cầu (latent demand, không quan sát hoàn toàn)
       │
       ├─ Tìm kiếm / mở trang / thử đặt / gọi điện
       │       ├─ Không có lịch / bỏ vì chờ lâu
       │       ├─ Lỗi sản phẩm / không gửi được
       │       └─ Gửi yêu cầu thành công
       │                  └─ Distinct accepted requests
       │                          ├─ Đã hoàn tất
       │                          ├─ Đang tồn
       │                          └─ Hủy / invalid / đổi kênh
       └─ Khách không phát tín hiệu trong hệ thống
~~~

**Cẩn thận:** tổng lượt search hoặc số cuộc gọi không trả lời không tự là số request thật, vì một khách có thể thử nhiều lần. Cần quy tắc identity/session, dedup và mô hình latent demand có giới hạn rõ. Phân tích chỉ từ **completed requests** thường bị **capacity-censoring bias**.

## 19. Nguồn bottleneck không chỉ là tổng số nhân viên

Trong vận hành nhiều bước, công suất phụ thuộc:

1. **Kỹ năng:** chỉ nhân viên chứng chỉ đặc biệt xử lý được nhóm yêu cầu khó.
2. **Thiết bị:** máy/xe/phòng xử lý hữu hạn, dù nhân viên rảnh.
3. **Địa lý:** công suất ở chi nhánh A không tự dùng cho nhu cầu chi nhánh B.
4. **Giờ làm việc:** có nhân sự ngày nhưng nhu cầu dồn buổi tối.
5. **Chất lượng:** chạy quá nhanh có thể tăng **rework** và làm năng lực thực giảm.
6. **Handoff:** quá nhiều bàn giao tạo wait time dù từng đội có utilization vừa phải.
7. **Ưu tiên:** SLA cao cho khách doanh nghiệp có thể làm queue nhóm khác tăng.
8. **Batching:** công việc có setup time, không thể chia arbitrarily thành slots.

Với nhiều loại việc, nên định nghĩa capacity theo **resource-skill-time slot** và cân bằng bằng workload hours, không tự lấy **capacity tổng** trừ demand tổng nếu các nguồn không thể thay thế nhau.

### 19.1. Ví dụ độc lập về skill mismatch

Ngày có 10 yêu cầu kỹ thuật chuyên sâu và 40 yêu cầu đơn giản. Có 50 slots tổng, nhưng chỉ **6 slots xử lý được việc chuyên sâu**. Tổng demand=50 và total capacity=50 nhưng vẫn **4 việc chuyên sâu chờ**, trong khi có thể còn slots năng lực khác không phù hợp. Ví dụ này **không** cộng vào fixture 14 ngày; nó cho thấy vì sao capacity phải gắn **kỹ năng**.

## 20. Kịch bản A: chuyển công suất thứ Ba sang thứ Sáu

Giả định có thể **chuyển hai nhân viên-ca** từ thứ Ba sang thứ Sáu **ở mỗi tuần** mà không đổi lương/giờ, kỹ năng hoặc productivity; mỗi ca tương đương **10 job slots**. Khi đó:

- Thứ Ba: effective capacity **150 →130** mỗi tuần.
- Thứ Sáu: effective capacity **200 →220** mỗi tuần.
- Các ngày khác không đổi.
- Tổng effective capacity toàn kỳ **vẫn 2.134**.
- Không thay nhu cầu, backlog ban đầu, quy tắc FIFO hay availability.

**Kết quả mô phỏng:**

| Chỉ số 14 ngày | Baseline | Chuyển 20 slots Ba→Sáu mỗi tuần | Chênh |
| --- | ---: | ---: | ---: |
| Effective capacity | **2.134** | **2.134** | **0** |
| Completed | **2.017** | **2.037** | **+20** |
| Idle slots | **117** | **97** | **−20** |
| Backlog cuối kỳ | **123** | **103** | **−20** |
| Peak backlog | **148** | **128** | **−20** |
| Utilization hiệu dụng | **94,52%** | **95,45%** | **+0,93 điểm %** |

**Vì sao cùng tổng capacity mà xử lý thêm 20?** Tuần 1, thứ Ba có nhiều slot dư và thứ Sáu tồn nhiều việc. Chuyển 20 slots từ trước đỉnh tới đỉnh làm bớt idle trong tuần 1, nên phần tồn kết thúc hai tuần thấp hơn 20. Trong mô hình, di chuyển capacity từ **ngày có ít nhu cầu** sang **ngày có hàng đợi** hiệu quả hơn tăng tổng công suất.

### 20.1. Bảng backlog sau điều chỉnh

| Ngày | Baseline backlog cuối ngày | Backlog sau chuyển ca |
| --- | ---: | ---: |
| 02/11 | 0 | 0 |
| 03/11 | 0 | 0 |
| 04/11 | 5 | 5 |
| 05/11 | 35 | 35 |
| 06/11 | **55** | **35** |
| 07/11 | 53 | 33 |
| 08/11 | **23** | **3** |
| 09/11 | 0 | 0 |
| 10/11 | 0 | 0 |
| 11/11 | 25 | 25 |
| 12/11 | 75 | 75 |
| 13/11 | **135** | **115** |
| 14/11 | **148** | **128** |
| 15/11 | **123** | **103** |

Đây là **counterfactual từ mô hình**, không phải kết quả đã quan sát của một can thiệp. Phải kiểm tra **lịch ca, thời gian di chuyển, làm thêm cuối tuần, hợp đồng lao động, năng suất trong ngày tải cao, an toàn và fairness** trước khi triển khai.

## 21. Kịch bản B: mua thêm 40 slots vào thứ Sáu tuần 2

Giả định thay vì chuyển ca, đội **bổ sung 4 nhân viên-ca** vào ngày **13/11** (mỗi ca 10 slots). Chỉ tăng effective cap ngày đó **200 →240**, các ngày khác không đổi.

| Chỉ số | Baseline | Thêm 40 slots ngày 13/11 | Chênh |
| --- | ---: | ---: | ---: |
| Effective capacity | **2.134** | **2.174** | **+40** |
| Completed | **2.017** | **2.057** | **+40** |
| Idle slots | **117** | **117** | **0** |
| Backlog cuối kỳ | **123** | **83** | **−40** |
| Peak backlog | **148** | **108** | **−40** |

Ngày 13/11 có arrival 260 và backlog đầu ngày 75. Tổng có **335 việc sẵn**, nên 40 slots tăng thêm được sử dụng hết. Việc backlog cuối giảm 40 là **đặc tính fixture**, không phải chắc chắn mọi ca tăng thêm ngoài thực tế sẽ đạt năng suất 100%.

### 21.1. So với chuyển ca

- **Chuyển ca** giữ tổng cap **2.134**, giảm backlog cuối **20**.
- **Thêm ca** tăng tổng cap **40**, giảm backlog cuối **40**.

Nếu chuyển ca khả thi không tăng chi phí và không gây hại cho ngày khác, **đáng thử** trước khi mua thêm năng lực. Nhưng nếu thứ Ba phải có tối thiểu 15 người theo an toàn/SLA hoặc thứ Sáu thiếu đúng kỹ năng, chuyển ca không khả thi. Không kết luận chỉ từ số học.

## 22. Bài toán chi phí: completed tăng chưa chắc doanh thu tăng

**Ví dụ chi phí giả định tách biệt:** nếu một nhân viên-ca bổ sung có chi phí biên **700.000 VND**, thêm bốn ca ngày 13/11 tốn:

\[
4\times700.000=\boxed{2.800.000\text{ VND}}.
\]

Với kịch bản B, số completed tăng trong kỳ là **40**:

\[
\mathrm{CostPerExtraCompletion}
=2.800.000/40
=\boxed{70.000\text{ VND/việc}}.
\]

**Không được tự nói “40 completed thêm × doanh thu/đơn = doanh thu tăng thêm”.** Có thể 40 việc đó chỉ được xử lý **sớm hơn** thay vì sang tuần sau, nên không làm tăng tổng số khách được phục vụ trong vòng đời. Giá trị kinh tế thật có thể là tránh hủy, tránh phạt SLA, giảm churn, tăng hài lòng hoặc tiết kiệm overtime; cần chứng cứ.

### 22.1. Ngưỡng đánh đổi kinh tế

Nếu — **chỉ nếu** — công ty có thể ước tính **giá trị biên kỳ vọng từ xử lý thêm một việc đúng hạn** là \(V\) đồng, độc lập với chi phí 700.000/ca đã tính, thì kịch bản bổ sung ca có:

\[
\mathrm{NetValue}\approx40V-2.800.000.
\]

Ngưỡng hòa vốn của mô hình đơn giản:

\[
V_{\min}=\boxed{70.000\text{ VND/việc tăng thêm}}.
\]

Đây là **ngưỡng theo giá trị dịch vụ tăng tốc**, không nhất thiết là doanh thu của đơn. Nếu công ty không có ước lượng đáng tin cho \(V\), báo cáo nên tập trung **SLA, backlog aging và chi phí** thay vì bịa ROI.

## 23. Dự báo tuần tới: giữ profile theo thứ trong tuần

Một baseline dự báo rất đơn giản: **tuần 3 giống đúng tuần 2** theo từng thứ:

\[
\widehat D_{\mathrm{W3}}=[110,130,160,200,260,175,95],
\]

tổng **1.130 job**. Nếu tuần 3 tiếp tục có **1.067 slots effective**, backlog mở tuần 3 là **123**, và dự báo theo FIFO không có idle slots, thì:

\[
\widehat B_{\mathrm{end,W3}}
=123+1.130-1.067
=\boxed{186}.
\]

Để hiểu độ nhạy, mô phỏng các mức demand **bằng 90%, 100% và 110% profile tuần 2**, giữ backlog đầu tuần 123:

| Kịch bản tuần 3 | Dự báo demand tổng | Effective cap | Backlog cuối tuần 3 theo mô hình |
| --- | ---: | ---: | ---: |
| **−10%** so W2 | **1.017** | 1.067 | **73** |
| **Giữ mức W2** | **1.130** | 1.067 | **186** |
| **+10%** so W2 | **1.243** | 1.067 | **299** |

Trong cả ba kịch bản đơn giản này, backlog đầu tuần 123 khiến đội luôn có việc, nên mọi slots của tuần 3 đều được sử dụng. **Các con số là forecast theo giả định**, không phải kết quả đã xảy ra. Khi nhân hệ số ±10% theo ngày, có thể tạo **số yêu cầu kỳ vọng thập phân**; lúc lập lịch ca thực tế cần chuyển về số nguyên theo một quy tắc công khai, rồi mô phỏng lại.

### 23.1. Dải kịch bản không tự là confidence interval

Nhân 0,9 và 1,1 là **stress test kinh doanh**, không có nghĩa “80% hoặc 95% khả năng demand nằm trong dải ấy”. Muốn có **prediction interval** hợp lệ, cần nhiều kỳ dữ liệu, mô hình sai số được kiểm tra và **backtesting theo thời gian**, không gán nhãn CI tùy ý.

## 24. Xây dự báo tốt hơn khi có lịch sử dài

Một lộ trình dự báo nhu cầu:

1. **Naive cùng thứ:** demand ngày thứ Hai tuần này bằng thứ Hai tuần trước. Dễ giải thích nhưng yếu khi có trend.
2. **Moving average theo weekday:** lấy vài tuần cùng thứ; giảm nhiễu nhưng phản ứng chậm khi nhu cầu đổi mức.
3. **Exponential smoothing/ETS:** mô hình level, trend, seasonality khi có đủ dữ liệu, kiểm tra số lượng chu kỳ.
4. **Regression/GLM count data:** tác động lịch, holiday, chiến dịch, giá, thời tiết (nếu liên quan), loại yêu cầu; chú ý leakage.
5. **Hierarchical forecast:** dự báo theo pool/skill/channel rồi hòa giải với tổng; không cộng hai lần job chuyển kênh.
6. **Quantile forecast:** dự báo p50/p90 của demand để cấp buffer theo SLA; có thể phù hợp hơn tối ưu chỉ mean.
7. **Scenario planning:** tăng/giảm demand, mất người, downtime, đợt cao điểm bất thường.

### 24.1. Backtesting theo thời gian

Không random-shuffle 14 ngày như mẫu độc lập: làm vậy trộn thông tin tương lai vào train. Dùng **rolling-origin validation**: ở ngày t chỉ dùng dữ liệu được biết **trước t**, dự báo horizon 1/7/14 ngày, sau đó đánh giá bằng **MAE, WAPE, bias** và lỗi theo ngày cao điểm.

Ví dụ:

\[
\mathrm{WAPE}
=\frac{\sum_t|D_t-\widehat D_t|}{\sum_t D_t},
\]

khi mẫu số tổng demand dương. **WAPE có thể che forecast tệ ở nhóm rất ít job hoặc dịch vụ quan trọng**, nên báo thêm lỗi/coverage theo segment và quantile.

## 25. Công suất cần dựa vào dự báo ở mức phù hợp SLA

Tổng predicted demand không đủ; đội cần quyết định **staffing theo ngày/ca/kỹ năng**. Một quy trình:

1. Dự báo arrival theo time bucket và skill.
2. Quy đổi arrivals thành **workload hours** theo phân phối service time.
3. Trừ khả năng sẵn sàng thực tế: nghỉ, training, downtime, nghỉ phép.
4. Mô phỏng hàng đợi với backlog đang có và kỷ luật ưu tiên.
5. Đánh giá tail SLA, backlog aging, overtime và customer cancellations.
6. Tối ưu ca, lịch nghỉ, reserve capacity và cross-training theo **chi phí + chất lượng**.
7. Test trên lịch sử ngoài mẫu và chạy thử an toàn trước khi áp rộng.

**Không** chỉ nhắm utilization 100%. Một chút buffer có thể rất có giá trị nếu lead time và chi phí mất khách tăng phi tuyến khi overload.

## 26. Little's Law và giới hạn với chuỗi ngắn chưa ổn định

Trong hàng đợi ổn định, nếu điều kiện áp dụng thỏa mãn, **Little's Law**:

\[
\boxed{L=\lambda W},
\]

với \(L\) là **số việc trung bình trong hệ thống**, \(\lambda\) là **throughput/arrival rate dài hạn ổn định**, \(W\) là **thời gian lưu trong hệ thống trung bình**. Định luật hữu ích khi đánh giá cân bằng demand và lead time, nhưng **không được áp mù quáng** cho hai tuần đang có backlog tăng và arrival thay đổi.

Tính \(48{,}36\) backlog cuối ngày bình quân chia mean arrival \(152{,}86\) rồi gọi đó là **“thời gian chờ thật 0,32 ngày”** là **không hợp lệ**: backlog cuối ngày không phải time-average \(L\), hệ thống không ổn định, không có timestamp trong ngày và còn chưa đo service time. Nếu muốn SLA và wait time, cần request-level timestamps hoặc mô phỏng chi tiết có kiểm định.

### 26.1. Một ví dụ độc lập hợp lý hơn

Giả sử một hệ thống **ổn định lâu dài** có trung bình **50 việc đang chờ và xử lý** tại mọi thời điểm, throughput trung bình **100 việc/ngày**, và điều kiện Little's Law hợp lệ:

\[
W=L/\lambda=50/100=\boxed{0{,}5\text{ ngày}}.
\]

Ví dụ này **không** đo waiting time của fixture 14 ngày; nó chỉ minh họa điều kiện dùng định luật.

## 27. Đo SLA bằng timestamp và aging của yêu cầu

Với request i, cần ít nhất:

| Trường | Ý nghĩa |
| --- | --- |
| `request_id` | Khóa duy nhất sau dedup. |
| `created_at` | Yêu cầu được chấp nhận lúc nào? |
| `first_response_at` | Lần phản hồi có ý nghĩa đầu tiên. |
| `started_at` | Bắt đầu xử lý; không tự bằng completion. |
| `completed_at` | Hoàn tất được chấp thuận lúc nào? |
| `canceled_at` | Khách rút/hủy; khác completed. |
| `paused_intervals` | Thời gian tạm dừng hợp lệ theo SLA, nếu có. |
| `priority`, `skill_group`, `account_tier` | Phân nhóm SLA và ràng buộc xử lý. |
| `deadline_at`, `sla_clock_policy` | Hạn thực hiện và cách tính giờ làm việc. |

Ví dụ quy tắc SLA:

\[
\mathrm{OnTimeRate}
=\frac{\#\{\text{completed jobs đúng hạn}\}}
{\#\{\text{eligible completed jobs trong cohort có maturity phù hợp}\}},
\]

nhưng mẫu số có thể cần gồm **các request quá hạn chưa hoàn thành**, tùy SLA cam kết. Nếu chỉ tính trên completed jobs, có nguy cơ **survivorship bias**: những việc chờ quá lâu chưa hoàn tất biến mất khỏi mẫu số, khiến on-time rate trông tốt giả.

### 27.1. Không suy P95 waiting time từ tổng backlog

Khi không biết job cũ nhất bao lâu, hai đội có cùng **123 backlog** nhưng một đội tồn toàn job mới 1 ngày, đội kia tồn nhiều job hơn 14 ngày. Rủi ro SLA và khách hàng khác nhau đáng kể. Dashboard cần **aging buckets** (0–1d, 2–3d, 4–7d, >7d) dựa trên timestamps, không suy từ backlog tổng.

## 28. Phân tách thời gian và nguyên nhân biến động

Một tuần demand tăng có thể vì:

- **Seasonality:** thứ, mùa, holiday, chốt tháng, chu kỳ trả lương.
- **Trend:** tăng quy mô người dùng/khách hàng.
- **Campaign/event:** khuyến mại, ra mắt tính năng, sự cố ảnh hưởng nhiều khách.
- **Policy change:** cách hệ thống tạo ticket tự động thay đổi.
- **Channel shift:** khách đổi từ phone sang app, tổng nhu cầu không đổi.
- **Data defect:** request event bị ghi trùng/mất, timezone đổi.
- **Capacity censoring:** hệ thống không cho đặt khi hết slot, arrival quan sát giảm.

Một decomposition có thể viết khái quát:

\[
D_t=\mathrm{Trend}_t+\mathrm{Seasonal}_t
+\mathrm{EventEffect}_t+\varepsilon_t,
\]

nhưng đây là **mô hình phân tích**, không mặc nhiên mọi thành phần tách được với chỉ 14 điểm. Cần kiểm tra tính ổn định cấu trúc, holiday, autocorrelation và dự báo ngoài mẫu.

### 28.1. Nguyên nhân tăng backlog có hai phía

Từ:

\[
\Delta B_t=D_t-X_t-C_t,
\]

backlog tăng có thể do **D tăng** hoặc **capacity/throughput giảm**, hoặc do chính sách không cho hủy, rework tăng. Vì vậy không gán tất cả backlog tăng cho “khách tăng” khi nguồn staffing/downtime có thể thay đổi cùng lúc.

## 29. Nhóm thời gian và phân khúc: tránh ngộ nhận Simpson

Một pool tổng có thể nhìn đủ capacity, trong khi **chi nhánh A** thiếu, **chi nhánh B** dư nhưng người không thể di chuyển. Nếu cộng hai nhóm rồi lấy utilization trung bình, người quản lý có thể thấy “rảnh”. Cần phân tích:

| Chiều | Định nghĩa nên khóa | Câu hỏi |
| --- | --- | --- |
| **Resource pool** | Pool có thể thay thế nhân sự thật | Capacity có di chuyển giữa pool được không? |
| **Skill class** | Loại việc yêu cầu chứng chỉ | Bottleneck ở kỹ năng nào? |
| **Location** | Theo nơi phục vụ, không theo IP của khách nếu không phù hợp | Có dịch năng lực liên chi nhánh không? |
| **Channel** | App, phone, email sau dedup cross-channel | Nhu cầu chuyển kênh hay tăng thật? |
| **Customer priority** | Theo SLA/contract hợp lệ | Backlog nhóm ưu tiên có bị hy sinh? |
| **Time bucket** | Giờ/ca/ngày/tuần | Đỉnh vào giờ nào? |
| **Workload complexity** | Ước tính thời gian/points trước xử lý | Job count có phản ánh công sức không? |

**Không** lấy trung bình đơn giản backlog của các pool rồi bảo rằng doanh nghiệp “chỉ có ít tồn” nếu một pool có 500 việc cấp bách còn pool khác không có.

## 30. Đánh giá việc chuyển ca bằng bằng chứng thực tế

Kịch bản A dịch 20 slots thứ Ba sang thứ Sáu chỉ là **mô phỏng tĩnh**. Để đánh giá có hiệu quả thật:

1. **Đối chiếu điều kiện khả thi:** nhân sự có thể đổi ca, skill/công cụ, luật/đãi ngộ, workload thứ Ba.
2. **Pilot** ở một pool/tuần có tính tương đương, lưu lịch planned và actual.
3. **Trước triển khai:** khóa KPI chính như backlog aged >2d, tỷ lệ quá SLA, throughput/available capacity, rework.
4. **Guardrail:** error rate, escalations, employee overtime, CSAT, burnout, backlog nhóm ưu tiên.
5. **So sánh với đối chứng:** nếu có thể randomize tuần/pool phù hợp; nếu không, thiết kế quasi-experiment và kiểm tra common trend/seasonality.
6. **Không so dữ liệu peak-only với week bình thường** rồi gán chênh lệch cho ca mới.
7. **Đo long-run:** chuyển capacity có thể xử lý nhanh backlog nhưng nhu cầu quay lại/quality thay đổi.
8. **Quyết định mở rộng:** chi phí, risk, staffing compliance và confidence interval tác động nếu có thiết kế suy luận.

**Ví dụ:** nếu sau đổi ca backlog thứ Sáu giảm 20 nhưng cùng tuần traffic giảm 30 do không có khuyến mại, không thể khẳng định chính việc đổi ca đã giảm backlog 20. Cần tách tác động nhu cầu và năng lực.

## 31. Python: dựng dữ liệu 14 ngày và kiểm tra capacity

Các khối Python bên dưới sử dụng **pandas và NumPy**, được thiết kế chạy **theo thứ tự trong một notebook**. Chúng tái tạo dữ liệu hoàn toàn giả định trong bộ nhớ. Theo quy trình biên soạn bài, **không chạy các snippet này ở bước viết**; khi áp dụng thực tế cần unit tests, timestamp checks và kiểm tra các nguồn độc lập.

~~~python
import numpy as np
import pandas as pd

dates = pd.date_range(
    "2026-11-02", periods=14, freq="D",
    tz="Asia/Ho_Chi_Minh",
)
demand = [
    100, 120, 140, 180, 220, 160, 90,
    110, 130, 160, 200, 260, 175, 95,
]
staff = [15, 15, 15, 15, 20, 18, 12] * 2
availability = [1.0, 1.0, 0.9, 1.0, 1.0, 0.9, 1.0] * 2

daily = pd.DataFrame({
    "day": dates,
    "week": [1] * 7 + [2] * 7,
    "demand_jobs": demand,
    "staff_shifts": staff,
    "availability": availability,
})
daily["nominal_capacity_jobs"] = daily["staff_shifts"] * 10
daily["effective_capacity_jobs"] = (
    daily["nominal_capacity_jobs"] * daily["availability"]
).round().astype("int64")

assert len(daily) == 14
assert daily["day"].is_unique
assert (daily["demand_jobs"] >= 0).all()
assert (daily["effective_capacity_jobs"] >= 0).all()
assert int(daily["demand_jobs"].sum()) == 2_140
assert int(daily["nominal_capacity_jobs"].sum()) == 2_200
assert int(daily["effective_capacity_jobs"].sum()) == 2_134
assert daily["effective_capacity_jobs"].tolist() == [
    150, 150, 135, 150, 200, 162, 120,
    150, 150, 135, 150, 200, 162, 120,
]
~~~

Ở đây `.round()` chỉ dùng vì các phép nhân dẫn tới **số nguyên chính xác** (150×0,9=135; 180×0,9=162). Production phải quy định làm tròn số nhân viên tương đương, fractional staff-hours và productivity/shift; không tự dùng rounding tùy ý khi công suất từng giờ có thể gây sai SLA.

## 32. Python: hàm mô phỏng backlog từng ngày

~~~python
def simulate_queue(arrivals, capacity, initial_backlog=0):
    """Mô hình FIFO theo ngày, không hủy, một job = một slot."""
    if len(arrivals) != len(capacity):
        raise ValueError("Arrivals/capacity phải cùng số ngày")
    if initial_backlog < 0:
        raise ValueError("Backlog đầu kỳ không âm")

    backlog = float(initial_backlog)
    rows = []
    for arrived, available_capacity in zip(arrivals, capacity):
        d = float(arrived)
        k = float(available_capacity)
        if not (np.isfinite(d) and np.isfinite(k)):
            raise ValueError("Giá trị phải hữu hạn")
        if d < 0 or k < 0:
            raise ValueError("D/capacity phải không âm")

        backlog_start = backlog
        available_work = backlog_start + d
        completed = min(available_work, k)
        backlog = available_work - completed
        idle = k - completed
        # Proxy chỉ hợp lệ khi FIFO + mọi arrival ở đầu ngày.
        same_day_new = min(d, max(0.0, k - backlog_start))
        rows.append({
            "backlog_start": backlog_start,
            "completed_jobs": completed,
            "backlog_end": backlog,
            "idle_slots": idle,
            "same_day_new_proxy": same_day_new,
        })
    return pd.DataFrame(rows)

sim = simulate_queue(
    daily["demand_jobs"].to_numpy(),
    daily["effective_capacity_jobs"].to_numpy(),
    initial_backlog=0,
)
result = pd.concat([daily.reset_index(drop=True), sim], axis=1)

assert np.allclose(
    result["backlog_start"] + result["demand_jobs"],
    result["completed_jobs"] + result["backlog_end"],
)
assert np.allclose(
    result["effective_capacity_jobs"],
    result["completed_jobs"] + result["idle_slots"],
)
assert (result["backlog_end"] >= 0).all()
assert (result["idle_slots"] >= 0).all()
~~~

Tổng throughput thực có thể nhỏ hơn công suất **không chỉ do thiếu demand** mà còn bởi downtime, routing, skill mismatch hoặc rework. Trong fixture, các yếu tố này **đã nằm trong effective capacity**; hàm queue chỉ bảo đảm sử dụng slots khi có việc.

## 33. Python: kiểm tra số gốc, tuần và proxy

~~~python
expected_end = [
    0, 0, 5, 35, 55, 53, 23,
    0, 0, 25, 75, 135, 148, 123,
]
assert result["backlog_end"].tolist() == expected_end
assert result["completed_jobs"].sum() == 2_017
assert result["idle_slots"].sum() == 117
assert result["backlog_end"].iloc[-1] == 123
assert result["backlog_end"].max() == 148
assert result["demand_jobs"].max() == 260
assert result["same_day_new_proxy"].sum() == 1_491

weekly = result.groupby("week", as_index=True).agg(
    demand=("demand_jobs", "sum"),
    capacity=("effective_capacity_jobs", "sum"),
    completed=("completed_jobs", "sum"),
    idle=("idle_slots", "sum"),
    end_backlog=("backlog_end", "last"),
)
weekly["utilization"] = weekly["completed"] / weekly["capacity"]

assert weekly.loc[1, "demand"] == 1_010
assert weekly.loc[2, "demand"] == 1_130
assert weekly["capacity"].tolist() == [1_067, 1_067]
assert weekly["completed"].tolist() == [987, 1_030]
assert weekly["idle"].tolist() == [80, 37]
assert weekly["end_backlog"].tolist() == [23, 123]

effective_utilization = (
    result["completed_jobs"].sum()
    / result["effective_capacity_jobs"].sum()
)
completion_share = (
    result["completed_jobs"].sum()
    / result["demand_jobs"].sum()
)
same_day_proxy = (
    result["same_day_new_proxy"].sum()
    / result["demand_jobs"].sum()
)
assert np.isclose(effective_utilization, 2_017 / 2_134)
assert np.isclose(completion_share, 2_017 / 2_140)
assert np.isclose(same_day_proxy, 1_491 / 2_140)
assert np.isclose(
    weekly.loc[2, "demand"] / weekly.loc[1, "demand"] - 1,
    120 / 1_010,
)
print(weekly)
~~~

**Kiểm tra quan trọng:** hãy xác minh `result["backlog_end"].iloc[6] == 23` và `result["backlog_start"].iloc[7] == 23` khi dùng hàng đợi liên tục. Không tái khởi tạo backlog=0 vào đầu tuần 2 rồi làm mất 23 việc chưa hoàn thành.

## 34. Python: thay ca và mua thêm capacity

~~~python
base_cap = daily["effective_capacity_jobs"].to_numpy().copy()
arrivals = daily["demand_jobs"].to_numpy()

def evaluate(capacity):
    s = simulate_queue(arrivals, capacity, initial_backlog=0)
    return {
        "capacity": float(np.sum(capacity)),
        "completed": float(s["completed_jobs"].sum()),
        "idle": float(s["idle_slots"].sum()),
        "end_backlog": float(s["backlog_end"].iloc[-1]),
        "peak_backlog": float(s["backlog_end"].max()),
        "same_day_proxy": float(s["same_day_new_proxy"].sum()),
        "utilization": (
            float(s["completed_jobs"].sum()) / float(np.sum(capacity))
        ),
    }

shifted_cap = base_cap.copy()
shifted_cap[[1, 8]] -= 20   # Thứ Ba của hai tuần: 150 -> 130
shifted_cap[[4, 11]] += 20  # Thứ Sáu hai tuần: 200 -> 220
assert (shifted_cap >= 0).all()
assert shifted_cap.sum() == base_cap.sum()

added_cap = base_cap.copy()
added_cap[11] += 40  # Chỉ thứ Sáu 13/11, không tuần 1

comparison = pd.DataFrame({
    "baseline": evaluate(base_cap),
    "shift_tue_to_fri": evaluate(shifted_cap),
    "add_40_fri_week_2": evaluate(added_cap),
}).T

assert comparison.loc["baseline", "completed"] == 2_017
assert comparison.loc["shift_tue_to_fri", "completed"] == 2_037
assert comparison.loc["shift_tue_to_fri", "idle"] == 97
assert comparison.loc["shift_tue_to_fri", "end_backlog"] == 103
assert comparison.loc["shift_tue_to_fri", "peak_backlog"] == 128
assert comparison.loc["add_40_fri_week_2", "capacity"] == 2_174
assert comparison.loc["add_40_fri_week_2", "completed"] == 2_057
assert comparison.loc["add_40_fri_week_2", "end_backlog"] == 83
assert comparison.loc["add_40_fri_week_2", "peak_backlog"] == 108
print(comparison.round(3))
~~~

**Đừng nói kịch bản shift có chi phí 0 nếu chuyển nhân viên-ca làm phát sinh overtime, di chuyển, thiếu người ở khung giờ khác hoặc vi phạm chính sách lao động.** Mô hình giữ nguyên tổng công suất, không đo rủi ro chất lượng và tính khả thi nhân sự.

## 35. Python: profile theo thứ và dự báo tuần 3

~~~python
# Chỉ là demo dự báo bằng profile tuần 2.
daily["weekday"] = daily["day"].dt.day_name()
weekday_profile = daily.groupby("weekday")["demand_jobs"].agg(
    ["count", "mean", "min", "max"]
)
assert int(daily["demand_jobs"].sum()) == 2_140
assert np.isclose(daily["demand_jobs"].mean(), 2_140 / 14)
assert np.isclose(daily["demand_jobs"].std(ddof=1), 50.562766999)
assert np.isclose(
    daily["demand_jobs"].std(ddof=1)
    / daily["demand_jobs"].mean(),
    0.330784457,
)
print(weekday_profile)

week_2_demand = daily.loc[
    daily["week"] == 2, "demand_jobs"
].to_numpy(dtype=float)
week_3_capacity = daily.loc[
    daily["week"] == 2, "effective_capacity_jobs"
].to_numpy(dtype=float)
assert week_2_demand.sum() == 1_130
assert week_3_capacity.sum() == 1_067

scenarios = []
for label, multiplier in [
    ("low_minus_10pct", 0.9),
    ("base_same_as_week_2", 1.0),
    ("high_plus_10pct", 1.1),
]:
    forecast_arrivals = week_2_demand * multiplier
    sim3 = simulate_queue(
        forecast_arrivals, week_3_capacity,
        initial_backlog=123,
    )
    scenarios.append({
        "scenario": label,
        "forecast_demand": forecast_arrivals.sum(),
        "forecast_completed": sim3["completed_jobs"].sum(),
        "forecast_idle": sim3["idle_slots"].sum(),
        "end_backlog": sim3["backlog_end"].iloc[-1],
    })

week_3 = pd.DataFrame(scenarios).set_index("scenario")
np.testing.assert_allclose(
    week_3["forecast_demand"].to_numpy(),
    [1_017, 1_130, 1_243],
)
np.testing.assert_allclose(
    week_3["end_backlog"].to_numpy(),
    [73, 186, 299],
)
assert (week_3["forecast_idle"] == 0).all()
print(week_3)
~~~

**Nhấn mạnh:** mô hình forecast sử dụng **expected fractional arrivals** khi nhân tỷ lệ ±10%. Đây là stress test, không phải kế hoạch điều phối từng job đã xảy ra. Cần chuyển về integer arrivals, năng lực theo ca và đánh giá chất lượng ngoài mẫu trước khi áp dụng thật.

## 36. SQL: tạo daily arrival từ event đã dedup

Ví dụ gần cú pháp **PostgreSQL**, với bảng `request_events` gồm `request_id`, `event_id`, `event_type`, `created_at_utc`, `posted_at`, `version_id`. Nhiều event cùng request có thể là retry, cần chọn **bản ghi chuẩn**. Demo dưới sử dụng một nguồn `requests_canonical` **đã có đúng một hàng trên `request_id`** sau dedup và phân giải identity; không làm `COUNT(*)` trên tất cả raw events.

~~~sql
-- PostgreSQL: daily observed arrivals theo ngày Việt Nam.
WITH eligible_requests AS (
    SELECT
        r.request_id,
        (r.created_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS local_day
    FROM requests_canonical r
    WHERE r.posted_at <
        TIMESTAMPTZ '2026-11-20 12:00:00+07'
      AND r.created_at_utc >=
        TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND r.created_at_utc <
        TIMESTAMPTZ '2026-11-16 00:00:00+07'
      AND r.quality_status = 'PASS'
      AND r.job_scope = 'fixture_service_pool'
)
SELECT
    local_day,
    COUNT(DISTINCT request_id) AS demand_jobs
FROM eligible_requests
GROUP BY local_day
ORDER BY local_day;
~~~

**Quan trọng:** `posted_at < as_of` chỉ cho biết bản ghi đã có mặt; phải kiểm tra **completeness** nguồn, watermark và late-arrival. `created_at_utc` giả định là **timestamp with time zone UTC thật**, không phải text UTC bị cài nhầm local time. Nếu request event được đánh dấu có hiệu lực sau khi ticket được submit, cần quyết định `created_at` ở bước nào là demand hợp lệ.

### 36.1. Tổng capacity theo cùng grain

Một bảng `daily_capacity_contract` nên có **một hàng/ngày/pool/skill**, chứa `staff_shift_equivalents`, `slots_per_shift` và `availability_factor` đã được phê duyệt. **Không** JOIN một ngày capacity vào hàng trăm raw requests rồi `SUM(capacity)` (sẽ nhân theo số request).

~~~sql
SELECT
    local_day,
    pool_id,
    SUM(staff_shift_equivalents * slots_per_shift)
        AS nominal_capacity_jobs,
    SUM(effective_slots_jobs)
        AS effective_capacity_jobs
FROM daily_capacity_contract
WHERE local_day >= DATE '2026-11-02'
  AND local_day < DATE '2026-11-16'
  AND approved_version = 'capacity_v1'
GROUP BY local_day, pool_id
ORDER BY local_day, pool_id;
~~~

Đây là **tổng theo resource components**; nếu cùng slot có hai nhân viên thay ca nhưng chỉ một người làm việc, source phải chuẩn hóa để không đếm capacity hai lần. Nếu pool/skill khác nhau không thể thay thế, **không cộng cơ học** để khẳng định phục vụ được tất cả demand.

## 37. SQL: tính backlog theo ngày bằng recursive CTE

Giả sử bảng `daily_ops_inputs` **đã QA và có đúng một hàng cho mỗi ngày thuộc scope**, với các cột `local_day`, `demand_jobs`, `effective_capacity_jobs`. Từ đó tính backlog tuần tự:

~~~sql
-- PostgreSQL: mô phỏng queue có B0=0, không hủy, work-conserving.
WITH RECURSIVE daily AS (
    SELECT
        local_day,
        demand_jobs::bigint AS demand_jobs,
        effective_capacity_jobs::bigint AS capacity_jobs
    FROM daily_ops_inputs
    WHERE local_day >= DATE '2026-11-02'
      AND local_day < DATE '2026-11-16'
),
numbered AS (
    SELECT
        ROW_NUMBER() OVER (ORDER BY local_day) AS rn,
        local_day, demand_jobs, capacity_jobs
    FROM daily
),
queue AS (
    SELECT
        rn, local_day, demand_jobs, capacity_jobs,
        0::bigint AS backlog_start,
        LEAST(demand_jobs, capacity_jobs) AS completed_jobs,
        GREATEST(0::bigint, demand_jobs - capacity_jobs)
            AS backlog_end
    FROM numbered
    WHERE rn = 1

    UNION ALL

    SELECT
        n.rn, n.local_day, n.demand_jobs, n.capacity_jobs,
        q.backlog_end AS backlog_start,
        LEAST(
            n.demand_jobs + q.backlog_end,
            n.capacity_jobs
        ) AS completed_jobs,
        GREATEST(
            0::bigint,
            n.demand_jobs + q.backlog_end - n.capacity_jobs
        ) AS backlog_end
    FROM numbered n
    JOIN queue q ON n.rn = q.rn + 1
)
SELECT
    local_day,
    demand_jobs,
    capacity_jobs,
    backlog_start,
    completed_jobs,
    backlog_end,
    capacity_jobs - completed_jobs AS idle_slots
FROM queue
ORDER BY local_day;
~~~

**Điều kiện SQL:** phải có **14 ngày liên tiếp**, không thiếu ngày có demand=0; `demand_jobs` và `capacity_jobs` là số nguyên không âm, có đúng một row/day, resource pool khớp. Nếu ngày thiếu bị bỏ hẳn, recursive CTE **vẫn chạy nhưng kết quả sai lịch**. Nên tạo `calendar` và assert mỗi ngày có dữ liệu/snapshot completeness, rồi mới chạy.

## 38. SQL: kiểm tra tồn và công suất từ bảng mô phỏng

Sau khi lưu kết quả queue đã kiểm chứng vào `daily_queue_result` một row/day/pool, có thể đối soát:

~~~sql
SELECT
    SUM(demand_jobs) AS demand_total,
    SUM(effective_capacity_jobs) AS capacity_total,
    SUM(completed_jobs) AS completed_total,
    SUM(idle_slots) AS idle_total,
    MAX(backlog_end) AS peak_backlog,
    (
      SELECT x.backlog_end
      FROM daily_queue_result x
      WHERE x.local_day = DATE '2026-11-15'
        AND x.pool_id = 'fixture_service_pool'
    ) AS ending_backlog,
    SUM(completed_jobs)::numeric
      / NULLIF(SUM(effective_capacity_jobs), 0) AS utilization
FROM daily_queue_result
WHERE local_day >= DATE '2026-11-02'
  AND local_day < DATE '2026-11-16'
  AND pool_id = 'fixture_service_pool';
~~~

**Không đánh giá dữ liệu là PASS chỉ vì tổng khớp**. Kiểm tra từng ngày:

\[
\boxed{
B_{\mathrm{start},t}+D_t-X_t-C_t=B_{\mathrm{end},t},
}
\]

\[
\boxed{K_t=X_t+I_t.}
\]

Nếu tổng `completed` ở source khác số mô phỏng \(\min(B+D,K)\), có thể source thực tế có **thời gian idle bắt buộc, thiếu kỹ năng, work-in-progress, hủy/rework hoặc lỗi tracking**. Không ép source completed bằng mô hình để báo cáo đẹp; dùng chênh này để điều tra.

## 39. Thiết kế dashboard cho quyết định phân ca

Một dashboard hữu ích có hai tầng:

| Nhóm | Chỉ số tối thiểu | Mục tiêu |
| --- | --- | --- |
| **Demand** | Arrivals, observed demand by channel/skill, latent-demand signals, forecast + error. | Biết nhu cầu thật và khả năng bị che khuất. |
| **Supply** | Scheduled shifts, nominal/effective cap, unavailability, constraint violations. | Biết có bao nhiêu năng lực thực. |
| **Flow** | Completed, valid cancellations, rework, transfers. | Phân biệt phục vụ thành công với đóng ticket. |
| **Stock** | Opening/ending backlog, peak backlog, aging buckets. | Biết tồn ở đâu và bao lâu. |
| **Quality** | SLA met, p50/p90/p95 lead time từ timestamps, CSAT, error rate. | Không tối ưu throughput làm hỏng trải nghiệm. |
| **Economics** | Staff cost, overtime, cost/extra completion, tránh phạt SLA. | So đổi ca với mua capacity. |
| **Trust** | Source completeness, dedup, UTC conversion, as-of, QA version. | Biết số liệu có đáng ra quyết định không. |

### 39.1. Trình bày ba biểu đồ cùng lúc

1. **Line chart** demand và effective capacity theo ngày để thấy peak/nhàn rỗi; cùng đơn vị jobs/day.
2. **Line chart backlog cuối ngày** để thấy tích lũy và hồi phục, không vẽ như flow.
3. **Heatmap ngày×giờ/skill** hoặc small multiples theo pool khi có dữ liệu đủ chi tiết.

Trên chart chú thích **lịch thay đổi staffing, ngày lễ, chiến dịch, outage và kỳ forecast**. Đừng đặt backlog stock và demand flow lên cùng một trục không giải thích như thể là một chỉ số.

## 40. Quy tắc cảnh báo và quality hold

Ví dụ ngưỡng giám sát **cần được doanh nghiệp phê duyệt**, không phải chuẩn cố định:

- Backlog cuối ngày tăng **3 ngày liên tiếp** ⇒ cảnh báo investigate.
- Utilization effective trên **95%** nhiều ngày ⇒ xem áp lực SLA, không tự gọi tốt/xấu.
- Forecast daily demand vượt p90 capacity có buffer ⇒ đề xuất hỗ trợ ca.
- Backlog aged >48 giờ vượt ngưỡng hợp đồng ⇒ escalation.
- Source request count giảm đột ngột nhưng page attempts/call attempts không giảm ⇒ kiểm tra **tracking/capacity censoring**.
- Effective capacity thấp hơn staffing plan >10% ⇒ điều tra availability và sự cố.
- Arrival/done/idle/backlog không cân ⇒ đánh dấu **`QUALITY_HOLD`**, không công bố KPI final.

### 40.1. Rủi ro khi đặt ngưỡng theo data lỗi

Nếu log request bị ghi trùng sau release, demand tăng 30% giả; threshold dùng trung bình lịch sử đã nhiễm lỗi sẽ báo sai. Nếu scheduled staffing đã gồm nghỉ phép nhưng availability lại trừ thêm nghỉ phép, effective capacity bị thấp giả. **Chất lượng dữ liệu là một phần của chất lượng quyết định.**

## 41. Những lỗi phân tích thường gặp

1. **Coi completed jobs là demand**, làm forecast nhu cầu thấp khi đang thiếu người.
2. **Lấy 2.140−2.134=6 làm backlog cuối**, quên 117 slots nhàn rỗi sai thời điểm.
3. **Cộng backlog mỗi ngày** như cộng số job mới, trùng stock qua nhiều ngày.
4. **Khởi tạo backlog=0 đầu mỗi tuần**, bỏ 23 việc tồn từ tuần 1.
5. **Tính utilization trên nominal capacity nhưng gắn nhãn effective**, hoặc ngược lại.
6. **Lấy trung bình utilization không trọng số**, dù capacity ngày 120–200 slots.
7. **Gọi 2.017/2.140=94,25% là SLA đúng hạn**, không dùng timestamps.
8. **Gọi mô hình FIFO same-day proxy 69,67% là SLA thực tế**, mặc dù arrival không phải cùng giờ.
9. **Coi thứ Sáu demand peak 260 đồng nghĩa backlog peak cùng ngày**, trong khi đỉnh backlog là thứ Bảy 148.
10. **Dùng mean153 để phân ca đều 153/ngày**, bỏ profile ngày có demand260.
11. **Dùng hai tuần để khẳng định seasonality lâu dài**, không backtest.
12. **Nhìn utilization 100% rồi cho rằng đội đang tối ưu**, bỏ waiting time và quality.
13. **Đếm canceled, invalid hoặc duplicate ticket như completed**, tạo throughput ảo.
14. **Không phân biệt staff shift với trained/available productive capacity**, ước lượng capacity cao giả.
15. **Bỏ skill/địa lý**, cộng năng lực không thay thế được nhau.
16. **JOIN nhiều status events với nhiều shift records**, nhân arrivals/completions/capacity.
17. **Dùng UTC date thô thay ngày địa phương**, làm sai weekday.
18. **COALESCE missing source day thành zero demand** mà không kiểm completeness.
19. **Lấy nhu cầu thấp sau khi đóng lịch** làm bằng chứng khách ít muốn đặt, bỏ censored demand.
20. **Không tách hiệu ứng ca mới với tuần demand biến động**, suy nhân quả từ before/after.
21. **Gọi chi phí thêm 2,8 triệu tạo doanh thu từ 40 jobs**, bỏ khả năng chỉ chuyển việc từ tuần sau sang tuần này.
22. **Tính ROI trên throughput nhưng bỏ lỗi/rework/CSAT**, tối ưu chất lượng sai.
23. **Áp Little's Law với hai tuần backlog đang tăng** để tuyên bố thời gian chờ thật.
24. **Dùng kịch bản ±10% như confidence interval**, không có phân phối sai số.
25. **Không ghi lại assumptions, as-of và owner**, khiến mô hình không tái lập hoặc kiểm toán được.

## 42. Bài tập vận dụng

**Bài 1–17** dùng đúng fixture **14 ngày 02–15/11/2026**, mở backlog 0, arrivals 2.140, effective capacity 2.134, nominal 2.200, completed 2.017, không hủy, FIFO và job đồng nhất. **Bài 18–20** là tình huống độc lập hoặc thiết kế, không cộng số mới vào bảng 14 ngày. Hãy ghi **đơn vị, time basis và assumptions** trong câu trả lời.

1. Phân biệt **demand, effective capacity, completed và backlog**. Chỉ số nào là stock, chỉ số nào là flow?
2. Nêu kỳ và timezone của fixture, số staff-shifts và capacity danh nghĩa/hiệu dụng một tuần.
3. Tính demand hai tuần và tốc độ tăng W2 so W1.
4. Tính tổng nominal capacity, effective capacity và số slots unavailable trong hai tuần.
5. Từ B0=0, tính backlog cuối **04/11, 05/11, 06/11** theo phương trình hàng đợi.
6. Tính backlog cuối tuần 1 và idle slots tuần 1, giải thích vì sao cả hai đều dương.
7. Dùng backlog 23 đầu tuần 2, arrivals 1.130, completed 1.030, tính backlog cuối kỳ.
8. Tính tổng completed, idle và backlog cuối bằng **hai phép đối soát độc lập**.
9. Tính utilization hiệu dụng, utilization danh nghĩa và completion share cuối kỳ, phân biệt ý nghĩa.
10. Nêu **ngày demand peak**, **ngày backlog peak** và **số backlog cuối kỳ**; vì sao không cùng ngày?
11. Tính mean daily demand và mức tăng cầu thứ Sáu tuần 2 so thứ Sáu tuần 1.
12. Theo mô hình all-arrivals-at-start/FIFO, tính số job **mới đến ngày 15/11** hoàn tất trong ngày. Vì sao không coi số này là SLA quan sát?
13. Trong phương án chuyển 20 slots từ thứ Ba sang thứ Sáu **mỗi tuần**, tổng effective capacity thay đổi thế nào? Completed và backlog cuối biến động bao nhiêu?
14. Trong phương án thêm 40 slots chỉ ngày 13/11, completed và backlog cuối mới là bao nhiêu?
15. Nếu 4 ca thêm vào thứ Sáu tốn 700.000 VND/ca, chi phí/extra completion là bao nhiêu? Khi nào số này **không** là ROI?
16. Dự báo tuần 3 demand bằng tuần 2 (1.130), capacity 1.067 và backlog mở tuần 3 là 123. Tính backlog cuối tuần 3 theo kịch bản work-conserving không idle.
17. Kịch bản tuần 3 demand giảm/tăng 10% quanh 1.130, capacity 1.067 và backlog đầu tuần 123. Tính demand tổng và backlog cuối cho ba kịch bản.
18. **Tình huống độc lập:** một pool có demand 50 jobs, total capacity 50, nhưng demand việc chuyên sâu 10 và chỉ có 6 specialized slots. Còn ít nhất bao nhiêu việc chuyên sâu phải chờ nếu không có workaround?
19. Nêu ít nhất **sáu phép kiểm tra QA** cho pipeline phân tích nhu cầu–capacity–backlog, gồm dedup, timezone, completeness, capacity grain, queue conservation và SLA timestamps.
20. Viết 5–7 câu cho quản lý: nêu demand, capacity, throughput, backlog, trend, một phương án phân ca, một guardrail và giới hạn của mô hình.

### Tự đối chiếu

1. **Demand** là yêu cầu mới, **capacity** là năng lực tối đa, **completed** là việc hoàn thành — các đại lượng flow có thể cộng theo ngày. **Backlog** là stock còn tồn tại tại snapshot, **không được cộng qua ngày**.
2. **02–15/11/2026**, ngày địa phương UTC+07. Mỗi tuần có **110 nhân viên-ca**, nominal **1.100 slots**, effective **1.067 slots** do availability 90% vào thứ Tư/Bảy.
3. W1 **1.010**, W2 **1.130**, tăng **120 jobs**, tỷ lệ \(120/1.010\approx\boxed{11,88\%}\).
4. Nominal **2.200**, effective **2.134**, unavailable \(2.200-2.134=\boxed{66\text{ slots}}\).
5. 04/11 \(0+140-135=\boxed{5}\); 05/11 \(5+180-150=\boxed{35}\); 06/11 \(35+220-200=\boxed{55}\).
6. W1 arrivals **1.010**, completed **987**, end backlog \(1.010-987=\boxed{23}\); capacity **1.067**, idle \(1.067-987=\boxed{80}\). Hai ngày đầu có capacity dư 50+30; sau đó arrival tăng nên backlog tích lũy.
7. \(23+1.130-1.030=\boxed{123\text{ jobs}}\).
8. Từ demand: \(2.140-2.017=\boxed{123\text{ backlog}}\). Từ capacity: \(2.134-2.017=\boxed{117\text{ idle}}\). Kết hợp: \(2.140-2.134+117=\boxed{123}\).
9. Effective utilization \(2.017/2.134\approx\boxed{94,52\%}\); nominal utilization \(2.017/2.200\approx\boxed{91,68\%}\). Completed share \(2.017/2.140\approx\boxed{94,25\%}\), **không phải SLA**.
10. Demand peak **13/11 (260 jobs)**; backlog peak **14/11 (148 jobs)**; backlog cuối **15/11 (123)**. Backlog tích lũy cả nhu cầu quá khứ và capacity, nên peak stock có thể muộn hơn peak flow.
11. Mean \(2.140/14\approx\boxed{152,86\text{ jobs/ngày}}\). Tăng thứ Sáu \(260/220-1\approx\boxed{18,18\%}\).
12. Ngày 15/11 tồn đầu **148**, capacity **120** nên hoàn tất mới trong ngày \(\min(95,\max(0,120-148))=\boxed{0}\). Không phải SLA thật vì aggregate ngày không có giờ arrival, ưu tiên hay SLA clock.
13. Total effective capacity **không đổi 2.134**. Completed **2.017→2.037 (+20)**; backlog cuối **123→103 (−20)**; idle **117→97 (−20)** trong mô phỏng.
14. Capacity **2.134→2.174**, completed **2.017→2.057 (+40)**, backlog cuối **123→83 (−40)**; peak backlog **148→108**.
15. Tổng cost \(4\times700.000=\boxed{2.800.000\text{ VND}}\). Cost/extra completion \(2.800.000/40=\boxed{70.000\text{ VND/việc}}\). Đây **không phải ROI** khi completed tăng chỉ do xử lý trước kỳ sau, không tạo thêm demand/doanh thu hay tránh mất giá trị được chứng minh.
16. \(123+1.130-1.067=\boxed{186\text{ backlog}}\), với giả định **không idle** ở tuần 3.
17. Demand thấp \(1.130(0,9)=\boxed{1.017}\), backlog \(123+1.017-1.067=\boxed{73}\). Cơ sở **1.130**, backlog **186**. Cao \(1.130(1,1)=\boxed{1.243}\), backlog **299**. Đây là **expected scenario totals**, không phải actual.
18. Ít nhất \(10-6=\boxed{4\text{ jobs chuyên sâu}}\) phải chờ nếu không có khả năng chuyển đổi capacity/skill. Slots dư ở nhóm đơn giản không tự giải được.
19. Ví dụ: **(a)** `request_id` unique sau dedup cross-channel; **(b)** chuẩn timezone local trước daily group; **(c)** completeness/watermark của requests và completions; **(d)** staff shifts/capacity unique đúng pool/day và không double count; **(e)** availability và skill đúng policy; **(f)** \(B_{\mathrm{start}}+D-X-C=B_{\mathrm{end}}\) từng ngày; **(g)** \(K=X+I\); **(h)** carry backlog qua tuần; **(i)** SLA từ timestamps có maturity; **(j)** version/as-of và source lineage; **(k)** đối soát canceled vs completed/rework; **(l)** kiểm tra missing demand do lịch đóng.
20. Ví dụ: “Trong hai tuần 02–15/11/2026, đội ghi nhận **2.140 yêu cầu** và có **2.134 slots hiệu dụng**, nhưng chỉ xử lý **2.017 việc**, kết thúc còn **123 backlog** và đã có **117 slots nhàn rỗi** do không khớp thời điểm. Nhu cầu tuần 2 là **1.130**, tăng **11,88%** so tuần 1 trong khi công suất không đổi **1.067 mỗi tuần**. Peak demand rơi vào thứ Sáu 13/11 (**260**), còn backlog peak là thứ Bảy 14/11 (**148**). Một mô phỏng chuyển 20 slots từ thứ Ba sang thứ Sáu mỗi tuần, giữ tổng capacity, đưa completed **2.017→2.037** và giảm ending backlog **123→103**. Tuy nhiên cần xác minh nhân sự/kỹ năng và đo **SLA, backlog aging, rework, overtime** trước khi triển khai. Đây chỉ là mô hình hai tuần giả định, chưa đủ để khẳng định mùa vụ hay tác động nhân quả; đề nghị pilot có đối chứng và nâng cấp forecast từ dữ liệu dài hơn.”

## Ghi nhớ

**Đừng so tổng demand với tổng capacity rồi kết luận đội vận hành đủ hay thiếu năng lực.** Hãy quan sát **khi nào và ở đâu** nhu cầu đến, **công suất hiệu dụng** sẵn vào thời điểm nào, và **backlog được chuyển tiếp** ra sao. Phương trình bảo toàn \(B_t=B_{t-1}+D_t-X_t-C_t\) nối arrivals, throughput, hủy hợp lệ và tồn; utilization là **completed/effective capacity**, không phải completed/demand. Trong fixture, **2.140 demand, 2.134 effective slots, 2.017 completed, 117 idle và 123 backlog cuối** hoàn toàn nhất quán; do dư capacity sớm, thiếu ở peak nên backlog lớn hơn chênh demand−capacity chỉ 6. Chuyển **20 slots thứ Ba→thứ Sáu mỗi tuần** giữ nguyên tổng capacity nhưng có thể giảm backlog cuối **123→103** trong mô hình; mua thêm **40 slots ngày peak** có thể đưa tồn xuống **83** với chi phí bổ sung. Khi ra quyết định thật, cần **dữ liệu arrival đã dedup, timestamp/SLA, capacity theo kỹ năng, lịch nghỉ, hiệu ứng censoring, forecast có backtest và kiểm tra chất lượng**, đồng thời phân biệt **kịch bản toán học** với **bằng chứng can thiệp gây ra cải thiện**.
