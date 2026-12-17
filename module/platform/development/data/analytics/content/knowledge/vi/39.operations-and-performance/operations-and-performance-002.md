# Phân tích throughput, cycle time, lead time và thời gian chờ

Một nhóm vận hành ứng dụng kết nối khách thuê với chủ nhà đóng **4 yêu cầu hỗ trợ trong tuần thứ nhất** và **6 yêu cầu trong tuần thứ hai**. Throughput tăng 50% — vậy dịch vụ có nhanh hơn không?

Chưa chắc. Trong bộ dữ liệu minh họa của bài, **lead time trung bình của các yêu cầu được đóng tuần 1 là 28,75 giờ**, còn tuần 2 là **54,17 giờ**. Nhóm giải quyết nhiều việc hơn nhưng cũng hoàn tất các hồ sơ tồn đọng từ tuần trước; chỉ nhìn số đóng được sẽ bỏ qua trải nghiệm chờ đợi. Trên cả kỳ, 10 yêu cầu hoàn tất có **440 giờ lead time**, nhưng chỉ **34 giờ là thời gian thao tác thực**, còn **406 giờ là chờ trước hoặc giữa các lần thao tác**. Cuối kỳ còn 2 yêu cầu chưa hoàn tất, đã chờ **88 và 63 giờ**.

Bài **“Phân tích throughput, cycle time, lead time và thời gian chờ”** thuộc chương **Vận hành và hiệu suất**, module **DATA_ANALYTICS**. Ta sẽ chuyển các câu hỏi kinh doanh thành hợp đồng số liệu, đo bằng **Python/pandas**, đối soát tồn đầu–đến–hoàn tất–tồn cuối, tách thời gian làm việc với thời gian chờ, so sánh SLA, kiểm tra tồn chưa hoàn tất (*right-censoring*), phân tích nút thắt và đưa ra khuyến nghị có căn cứ.

> **Toàn bộ yêu cầu, user, thời điểm và lý do xử lý trong bài là dữ liệu tình huống giả định**, không phải sự cố thực của doanh nghiệp. Bộ dữ liệu có một lần bắt đầu và tối đa một lần tạm dừng/tiếp tục cho mỗi yêu cầu; hệ thống thật cần event history đầy đủ, có thể có nhiều lần bàn giao, hoàn tất lại và reopen. Các ô Python dành cho thực hành và STEP 6 kiểm thử chuyên môn; **lượt viết bài này không chạy Python/Gradle hoặc Content QA STEP 6**.

## 1. Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Định nghĩa **throughput theo số yêu cầu hoàn tất** trong một khoảng thời gian, không nhầm với incoming volume.
2. Phân biệt **arrival rate**, **completion throughput**, **WIP/backlog**, **flow efficiency** và **capacity**.
3. Tính **lead time** từ tạo yêu cầu đến hoàn tất, với điều kiện rõ về các lần mở lại.
4. Tính **cycle time** từ thời điểm thực sự bắt đầu xử lý đến hoàn tất; lưu ý nó **bao gồm thời gian chờ trong quá trình xử lý**.
5. Tách **queue time trước khi xử lý**, **internal waiting giữa các lần xử lý**, **active processing time**.
6. Kiểm tra bất biến **lead = prestart wait + cycle** và **cycle = processing + internal wait**.
7. Hiểu đơn vị thời gian: **giờ lịch (24/7)** khác **giờ làm việc**.
8. Báo **median, p90, mean** có bối cảnh; không chỉ nhìn trung bình.
9. Đánh giá **SLA completion ≤48 giờ** và phân biệt denominator của **completed-only** với toàn bộ cohort đã đủ trưởng thành.
10. Tính **WIP cuối kỳ**, **aging của yêu cầu còn mở** và trạng thái đang chờ.
11. Đối soát **opening WIP + arrivals − completions = closing WIP**.
12. Tính **time-weighted average WIP** đúng theo khoảng thời gian có yêu cầu mở.
13. Trình bày điều kiện của **Little's Law** và tránh suy diễn từ dữ liệu ngắn, không ổn định.
14. Phân biệt **cohort theo ngày tạo** với **throughput theo ngày hoàn tất**, tránh survivor/selection bias.
15. Kiểm tra **event retries, timestamp sai thứ tự, late-arriving resolutions, reopen và ownership transfers**.
16. Phân tích độ nhạy của việc giảm chờ; không coi scenario là kết quả causal đã đo.
17. Đề xuất **guardrails** khi tăng throughput: chất lượng xử lý, reopen, CSAT, backlog age, fairness giữa mức ưu tiên.
18. Viết báo cáo vận hành với chỉ số, số lượng quan sát, giả định, rủi ro và đề xuất kiểm chứng.

## 2. Hợp đồng metric: mỗi chỉ số có một “đồng hồ” riêng

### 2.1. Đơn vị và điểm bắt đầu–kết thúc

Trong ví dụ, một **case** là một yêu cầu hỗ trợ booking được tạo bởi khách hoặc chủ nhà, có mã `case_id` duy nhất. Mỗi case có tối đa năm mốc:

| Mốc | Ý nghĩa | Làm gì với nó? |
| --- | --- | --- |
| `created_at_utc` | Yêu cầu được hệ thống tiếp nhận | Bắt đầu **lead time**, tính arrivals |
| `started_at_utc` | Nhân viên thực sự bắt đầu xử lý | Bắt đầu **cycle time**, kết thúc prestart queue |
| `paused_at_utc` | Tạm dừng để chờ khách/chủ nhà/nội bộ | Bắt đầu khoảng **internal waiting** |
| `resumed_at_utc` | Quay lại tiếp tục xử lý | Kết thúc internal waiting |
| `resolved_at_utc` | Yêu cầu được giải quyết hợp lệ | Kết thúc lead/cycle time, tính throughput |

**Không dùng `assigned_at` làm `started_at` nếu giao việc chưa đồng nghĩa nhân viên đã làm.** Cũng không dùng thời điểm khách click “đã nhận” làm resolution nếu chính sách yêu cầu xác nhận kết quả hoặc không có reopen.

**Thời điểm chốt:** `AS_OF=2026-11-16 00:00:00 UTC`, **exclusive**. Tất cả event phân tích phải có effective time **trước** thời điểm này. Giai đoạn quan sát **14 ngày lịch**:

- **Tuần 1:** [02/11/2026 00:00, 09/11/2026 00:00).
- **Tuần 2:** [09/11/2026 00:00, 16/11/2026 00:00).

Trong bài không có WIP trước 02/11, mọi case được tạo trong hai tuần, **10 case resolved và 2 case vẫn mở** tại cutoff.

### 2.2. Throughput: một yêu cầu hoàn tất là một đơn vị

Với cửa sổ thời gian \([a,b)\):

\[
\boxed{
Throughput_{[a,b)}
=
\#\{i:a\le resolved\_at_i<b\}.
}
\]

**Đơn vị:** case hoàn tất/tuần hoặc case hoàn tất/ngày, không phải phút hay phần trăm. Nếu một case có nhiều event `resolved` do retry, **đếm duy nhất một completion nghiệp vụ** theo policy đã chốt.

**Arrival count** lại tính từ `created_at`; nó trả lời “bao nhiêu yêu cầu mới đến”, **không** phải throughput. Đội có thể hoàn tất 6 case trong tuần với chỉ 4 case mới đến, vì đã xử lý tồn từ tuần trước.

Nếu cần tốc độ:

\[
\boxed{
Rate_{week}
=\frac{\#resolved\ cases\ trong\ week}
{\#ngày\ trong\ week}.
}
\]

Ví dụ cả hai tuần đều có **7 ngày lịch**; tuần 1 đóng 4 case = **0,571 case/ngày lịch**, tuần 2 đóng 6 case = **0,857 case/ngày lịch**. Nếu dùng **5 ngày làm việc**, đó sẽ là **0,8** và **1,2 case/ngày làm việc**. **Không so các rate dùng mẫu số khác nhau**.

### 2.3. Lead time: thời gian khách thấy “đang chờ”

Đối với case đã resolved:

\[
\boxed{
LeadTime_i=resolved_i-created_i.
}
\]

Lead time có thể bao gồm nhiều đêm/ngày nghỉ, vì mặc định bài đo **elapsed calendar hours 24/7**. Để đo theo giờ phục vụ khách, một sản phẩm khác có thể dùng **business-hours lead time**, cần lịch làm việc, ngày nghỉ, timezone và giờ SLA cụ thể.

Ở thời điểm cutoff, **case chưa resolved không có lead time hoàn tất**. Khoảng \(\text{AS\_OF}-created_i\) của chúng là **open-case age** (thời gian đã trôi qua), không phải lead time hoàn thành.

### 2.4. Cycle time: từ lúc bắt tay xử lý tới lúc xong

\[
\boxed{
CycleTime_i=resolved_i-started_i.
}
\]

Trong contract này, **cycle time bao gồm thời gian tạm dừng bên trong quá trình thực hiện**. Nó **khác active handling/work time**.

Nếu một case được giao sáng thứ sáu, nhân viên thao tác 1 giờ rồi chờ chủ nhà đến thứ hai mới trả lời, cycle time có thể hơn 3 ngày, trong khi processing chỉ vài giờ.

### 2.5. Hai loại chờ và thời gian thao tác thực

Với case hoàn tất và đúng một khoảng pause/resume:

\[
\begin{aligned}
PrestartWait_i&=started_i-created_i,\\
InternalWait_i&=resumed_i-paused_i,\\
Processing_i&=(paused_i-started_i)
+(resolved_i-resumed_i).
\end{aligned}
\]

Suy ra:

\[
\boxed{
CycleTime_i=InternalWait_i+Processing_i.
}
\]

\[
\boxed{
LeadTime_i=PrestartWait_i+InternalWait_i+Processing_i.
}
\]

\[
\boxed{
TotalWaiting_i=PrestartWait_i+InternalWait_i
=LeadTime_i-Processing_i.
}
\]

**Đây là phân rã theo các trạng thái giả định, không phải luật bắt buộc cho mọi hệ thống.** Nếu có nhiều lần pause/resume hoặc nhiều người làm song song, cần event interval ledger; công sức nhân sự (*person-hours*) có thể khác thời gian lịch đã thao tác (*calendar processing hours*), do overlap.

### 2.6. Flow efficiency chỉ là một góc nhìn

\[
\boxed{
FlowEfficiency
=\frac{\sum ProcessingHours_i}
{\sum LeadHours_i}.
}
\]

Theo định nghĩa bài, phần còn lại là waiting share. Tuy nhiên **processing time không phải thời gian thật con người tập trung 100%** khi có context switching và làm việc đồng thời; dữ liệu time tracking có thể thiếu. Không dùng flow efficiency như mục tiêu duy nhất: một đội cố gắng giảm processing hours bằng cách đóng case sớm, đẩy việc cho khách hoặc giảm chất lượng có thể làm chỉ số đẹp mà trải nghiệm xấu.

## 3. Dữ liệu tình huống: 12 case qua hai tuần

### 3.1. Bộ sự kiện đầy đủ

Để dễ theo dõi, mọi giờ dưới đây là **UTC**, ngày trong **11/2026**. Với 10 case đã resolved, mỗi case có **hai đoạn thao tác** ngăn bởi một khoảng chờ nội bộ. C11 đang chờ sau đoạn xử lý thứ nhất; C12 chưa được bắt đầu.

| Case | Loại việc | Created | Started | Paused | Resumed | Resolved |
| --- | --- | --- | --- | --- | --- | --- |
| **C01** | Payment | 02/11 08:00 | 02/11 10:00 | 02/11 12:00 | 02/11 14:00 | 02/11 16:00 |
| **C02** | Host response | 02/11 09:00 | 03/11 09:00 | 03/11 11:00 | 03/11 13:00 | 03/11 15:00 |
| **C03** | Host response | 03/11 08:00 | 03/11 09:00 | 03/11 11:00 | 04/11 09:00 | 04/11 11:00 |
| **C04** | Host response | 04/11 10:00 | 05/11 10:00 | 05/11 12:00 | 06/11 10:00 | 06/11 12:00 |
| **C05** | Host response | 05/11 08:00 | 06/11 08:00 | 06/11 09:00 | 09/11 08:00 | 09/11 10:00 |
| **C06** | Payment | 06/11 10:00 | 09/11 10:00 | 09/11 12:00 | 10/11 08:00 | 10/11 10:00 |
| **C07** | Payment | 09/11 08:00 | 09/11 09:00 | 09/11 10:00 | 09/11 12:00 | 09/11 13:00 |
| **C08** | Identity | 10/11 08:00 | 10/11 10:00 | 10/11 11:00 | 11/11 10:00 | 11/11 11:00 |
| **C09** | Host response | 10/11 09:00 | 11/11 09:00 | 11/11 11:00 | 12/11 09:00 | 12/11 10:00 |
| **C10** | Identity | 11/11 08:00 | 11/11 10:00 | 11/11 12:00 | 13/11 08:00 | 13/11 10:00 |
| **C11** | Host response | 12/11 08:00 | 13/11 08:00 | 13/11 10:00 | — | **Chưa resolved** |
| **C12** | Host response | 13/11 09:00 | — | — | — | **Chưa resolved** |

**Lưu ý về ví dụ:** Không có ca làm việc trực tiếp ở cuối tuần, nhưng bài tính **elapsed calendar hours** nên khoảng đợi từ thứ sáu tới thứ hai vẫn được tính. C05 chờ **71 giờ** kể từ 06/11 09:00 tới 09/11 08:00. Khi áp dụng sản phẩm thật, cần tách **customer-facing elapsed time** với **working-hours SLA** nếu hợp đồng sử dụng lịch làm việc.

### 3.2. Ten completed-case durations

| Case | Prestart wait (h) | Internal wait (h) | Processing (h) | **Cycle (h)** | **Lead (h)** |
| --- | ---: | ---: | ---: | ---: | ---: |
| C01 | 2 | 2 | 4 | **6** | **8** |
| C02 | 24 | 2 | 4 | **6** | **30** |
| C03 | 1 | 22 | 4 | **26** | **27** |
| C04 | 24 | 22 | 4 | **26** | **50** |
| C05 | 24 | 71 | 3 | **74** | **98** |
| C06 | 72 | 20 | 4 | **24** | **96** |
| C07 | 1 | 2 | 2 | **4** | **5** |
| C08 | 2 | 23 | 2 | **25** | **27** |
| C09 | 24 | 22 | 3 | **25** | **49** |
| C10 | 2 | 44 | 4 | **48** | **50** |
| **Tổng** | **176** | **230** | **34** | **264** | **440** |
| **Trung bình / 10 case** | **17,6** | **23,0** | **3,4** | **26,4** | **44,0** |

Kiểm tra:

\[
\boxed{
176\ \text{prestart}
+230\ \text{internal waiting}
+34\ \text{processing}
=440\ \text{lead hours}.
}
\]

\[
\boxed{
230+34=264\ \text{cycle hours},
\qquad
176+264=440\ \text{lead hours}.
}
\]

Như vậy, trên **10 case đã đóng**:

- **Lead time trung bình = 44 giờ**.
- **Cycle time trung bình = 26,4 giờ**.
- **Processing time trung bình = 3,4 giờ**.
- **Total waiting = 406 giờ**, tức **40,6 giờ/case**.
- **Waiting share = 406/440 ≈92,27%** lead hours.
- **Flow efficiency theo định nghĩa này =34/440≈7,73%**.

**Không diễn giải 92,27% là “nhân viên không làm gì”**. Nó phản ánh khoảng thời gian case không được thao tác trong **event model**, có thể liên quan đến việc chờ chủ nhà/khách hàng cung cấp thông tin, lịch ca làm, ưu tiên, năng lực hệ thống hoặc log work chưa đầy đủ.

### 3.3. Một case cụ thể để tự kiểm tra

**C05**:

- Tạo **05/11 08:00**, bắt đầu **06/11 08:00** ⇒ **24 giờ** chờ ban đầu.
- Thao tác **06/11 08–09** ⇒ **1 giờ**.
- Chờ **06/11 09 → 09/11 08** ⇒ **71 giờ**.
- Thao tác **09/11 08–10** ⇒ **2 giờ**.
- Hoàn tất **09/11 10**.

\[
\boxed{
Lead_{C05}=24+1+71+2=98\text{ giờ}.
}
\]

\[
\boxed{
Cycle_{C05}=1+71+2=74\text{ giờ},
\quad
Processing_{C05}=3\text{ giờ}.
}
\]

C05 là ví dụ **việc xử lý thực ít nhưng thời gian chờ rất dài**. Giảm *processing time* từ 3h còn 2h không chắc cải thiện trải nghiệm nhiều bằng can thiệp đúng nguyên nhân 71h chờ.

## 4. Throughput, arrivals và WIP: các số không thay thế nhau

### 4.1. Bảng flow theo hai tuần

| Metric | Tuần 1 (02–08/11) | Tuần 2 (09–15/11) | Cả kỳ |
| --- | ---: | ---: | ---: |
| **Arrivals theo created-at** | **6** | **6** | **12** |
| **Completions theo resolved-at** | **4** | **6** | **10** |
| Opening WIP | 0 | 2 | 0 đầu kỳ |
| Closing WIP | **2** | **2** | **2 cuối kỳ** |
| Throughput / calendar day | **4/7≈0,571** | **6/7≈0,857** | **10/14≈0,714** |
| Throughput / working day (5 ngày/tuần) | **0,8** | **1,2** | **1,0** |

Trong tuần 1, hai case chưa xong là **C05/C06**. Sang tuần 2, chúng được resolved; hai case tồn cuối tuần 2 lại là **C11/C12**.

Công thức bảo toàn **số lượng case unique**:

\[
\boxed{
WIP_{end}=WIP_{begin}+Arrivals-Completions.
}
\]

Tuần 1:

\[
\boxed{
0+6-4=2.
}
\]

Tuần 2:

\[
\boxed{
2+6-6=2.
}
\]

Throughput tăng từ **4 lên 6** nhưng **WIP cuối tuần không giảm**: đội đóng thêm đúng bằng số yêu cầu mới. Chưa thể kết luận backlog được giải quyết bền vững.

### 4.2. Cohort được tạo và throughput theo ngày đóng khác nhau

Nếu phân tích cohort **6 case được tạo tuần 1**, ở cutoff:

- **C01–C04** hoàn tất trong chính tuần 1.
- **C05–C06** hoàn tất trong tuần 2.
- **6/6** đã xong tại 16/11.

Với **6 case tạo tuần 2**:

- **C07–C10** đã hoàn tất.
- **C11–C12** còn mở.
- **4/6** hoàn tất tại cutoff.

Nhưng **throughput tuần 2 =6** vì gồm 2 case của cohort tuần 1 và 4 case mới của tuần 2. **Không dùng 6 completions tuần 2 / 6 arrivals tuần 2 để gọi “conversion rate 100% của yêu cầu tuần 2”**: hai tập không trùng nhau.

### 4.3. Flow có bị ùn không?

Trong một hệ thống bền vững, nếu arrivals trung bình lâu dài **lớn hơn throughput/capacity** thì WIP thường tích lũy. Nhưng ở hai tuần dựng này:

- Arrivals đều **6/tuần**;
- Completions **4 rồi 6/tuần**;
- Closing WIP **2 rồi 2**.

Chỉ có **hai điểm quan sát**, không đủ xác nhận throughput thực sự đã đạt capacity ổn định. Tuần có ngày nghỉ, campaign peak, sự cố thanh toán hoặc ticket mix đổi đều có thể làm tăng lượng đến và độ khó.

## 5. Lead-time distribution, percentiles và SLA

### 5.1. Vì sao chỉ nhìn mean dễ đánh lừa?

Danh sách lead time đã resolved (giờ), sắp từ nhỏ đến lớn:

\[
\boxed{
5,\ 8,\ 27,\ 27,\ 30,\ 49,\ 50,\ 50,\ 96,\ 98.
}
\]

Từ đó:

- **Mean:** 440/10 = **44,0 giờ**.
- **Median:** (30+49)/2 = **39,5 giờ**.
- **P90:** dùng **linear interpolation** của pandas/NumPy với 10 quan sát, chỉ số \(0{,}9(10-1)=8{,}1\) ⇒ \(96+0{,}1(98-96)=\boxed{96{,}2\text{ giờ}}\).
- **Max:** **98 giờ**.

**Cỡ mẫu chỉ 10 case**, nên p90 bị chi phối mạnh bởi vài ca chậm. Đừng dùng một p90 từ 10 case để bảo đảm khách tương lai sẽ được giải quyết trước 96,2 giờ.

### 5.2. SLA 48 giờ: định nghĩa trước khi tính

Ví dụ SLA: **một case phải được resolved không quá 48 giờ lịch kể từ created-at**.

Ký hiệu:

\[
SLA_i=\mathbf{1}(LeadTime_i\le48h).
\]

Trong **10 case đã hoàn tất**, 5 case đạt (C01, C02, C03, C07, C08); 5 case quá 48 giờ (C04, C05, C06, C09, C10):

\[
\boxed{
CompletedOnlySLA=\frac{5}{10}=50\%.
}
\]

Nhưng còn **C11/C12 chưa resolved** tại cutoff. Nếu chỉ lấy case đã đóng, một backlog quá hạn có thể bị ẩn.

### 5.3. SLA trên cohort đã đủ tuổi để kết luận

Ở cutoff **16/11 00:00**, C11 đã mở **88 giờ** và C12 **63 giờ**. Cả hai **đã quá 48 giờ** mà chưa resolved, nên đều là **SLA breaches**, mặc dù chưa có lead time hoàn tất.

Mọi case trong 12 case đều đã đủ **48 giờ tuổi** để đánh giá SLA; số đạt vẫn là 5, denominator là 12:

\[
\boxed{
MaturedCohortSLA=\frac{5}{12}
\approx41{,}67\%.
}
\]

**Khác nhau giữa 50% và 41,67% là chính sách denominator**, không nhất thiết một phép tính sai. Nên luôn báo:

- 10 completed, 2 open;
- 5 completed within 48h;
- 7 breaches (5 late completed +2 open overdue);
- 48h elapsed-calendar SLA, snapshot 16/11 00:00 UTC.

Nếu một case vừa được tạo **10 giờ** trước cutoff, **chưa thể nói nó vi phạm 48h**, và cũng không nên tính nó thành SLA pass chỉ vì vẫn chưa xong. Tùy mục đích có thể dùng **matured cohorts, censored survival analysis** hoặc real-time “currently overdue” view.

### 5.4. Throughput cao hơn nhưng lead time cohort đóng xấu đi

| Theo tuần resolved | Tuần 1 | Tuần 2 |
| --- | ---: | ---: |
| Completed cases | **4** | **6** |
| Mean completed lead time | **28,75 giờ** | **54,17 giờ** |
| Completed cases ≤48h | **3** | **2** |
| Completed-only SLA rate | **75%** | **33,33%** |

Tuần 2 đóng **C05/C06** tồn từ trước, lead time **98h/96h**. Việc giải quyết backlog có thể làm **completed-only mean lead time tạm xấu hơn** khi các ca rất lâu cuối cùng được đóng. Không kết luận đội đã chậm hơn chỉ từ mean theo **resolution cohort**. Cần xem arrival cohort, mix, WIP ages và calendar/staffing.

## 6. WIP aging và time-weighted average WIP

### 6.1. Cuối kỳ còn bao nhiêu case mở?

Tại **16/11/2026 00:00 UTC**:

| Case còn mở | Trạng thái tại cutoff | Created | Age | Biết gì? |
| --- | --- | --- | ---: | --- |
| **C11** | **Đang chờ sau khi đã thao tác** | 12/11 08 | **88 giờ** | Chờ từ 13/11 10, hiện 62 giờ trong internal wait |
| **C12** | **Chưa bắt đầu xử lý** | 13/11 09 | **63 giờ** | Prestart queue age 63 giờ |
| **Tổng WIP** | **2** | | | Cả hai đã quá SLA 48h |

C11 đã đợi **24 giờ trước khi bắt đầu**, được xử lý **2 giờ** (13/11 08–10), rồi chờ **62 giờ** tới cutoff. Nhưng **lead time hoàn tất của C11 vẫn chưa biết**. C12 chưa bắt đầu, nên **không có cycle time hoàn tất**.

### 6.2. Đo backlog không chỉ bằng số case

Nếu hai nhóm đều có WIP=2 nhưng nhóm A tồn **1h và 2h**, nhóm B tồn **88h và 63h**, trải nghiệm khác rất xa. Vì thế dashboard nên có:

- WIP cuối ngày/tuần;
- p50/p90 **age của case đang mở** (gắn nhãn *age*, không phải resolved lead);
- số case **overdue** theo SLA;
- số đang chờ từng trạng thái (chưa bắt đầu, chờ chủ nhà, chờ khách, chờ nội bộ);
- thời gian chờ đến lần tiếp theo phải hành động (*next-action due*);
- cỡ mẫu để tránh p90 trên 2 case bị diễn giải như chỉ số chắc chắn.

### 6.3. Trung bình WIP theo thời gian

WIP là **stock**, nên WIP tại một thời điểm khác **throughput trong kỳ**. Muốn lấy WIP bình quân trong [02/11 00, 16/11 00), tính diện tích dưới đường WIP:

\[
\boxed{
AverageWIP
=
\frac{\int_a^b WIP(t)\,dt}{b-a}.
}
\]

Với mỗi case, cộng **thời gian tồn tại trong cửa sổ** từ created đến resolved, hoặc tới AS_OF nếu chưa resolved.

- 10 case resolved có tổng **440 giờ residence**.
- C11 open tại AS_OF có **88 giờ tuổi**.
- C12 open tại AS_OF có **63 giờ tuổi**.

\[
\boxed{
\text{Case-hours of WIP}
=440+88+63
=\boxed{591\text{ case-hours}}.
}
\]

Cửa sổ quan sát dài **14 ngày ×24 giờ =336 giờ**, nên:

\[
\boxed{
AverageWIP=\frac{591}{336}
\approx\boxed{1{,}759\text{ case}}.
}
\]

| Giai đoạn | Diện tích WIP (*case-hours*) | Giờ kỳ | Average WIP |
| --- | ---: | ---: | ---: |
| **Tuần 1** | **265** | 168 | **≈1,577** |
| **Tuần 2** | **326** | 168 | **≈1,940** |
| **Cả kỳ** | **591** | 336 | **≈1,759** |

**Average WIP gần 1,76** có thể xuất hiện dù closing WIP cả hai tuần đều bằng **2**. Đừng tính trung bình số dư ở hai cuối tuần \((2+2)/2=2\) rồi gọi là time-weighted WIP: cách đó bỏ qua cách WIP biến động trong ngày.

### 6.4. Điều kiện sử dụng Little's Law

Little's Law nêu quan hệ trong hệ thống phù hợp, ở **trạng thái ổn định, cùng boundary và trong dài hạn**:

\[
\boxed{
L=\lambda W,
}
\]

với \(L\) là average WIP, \(\lambda\) là throughput/arrival rate dài hạn trong hệ ổn định, \(W\) là average time-in-system phù hợp.

Ở **hai tuần transient này**:

- Throughput \(=10/14≈0,714\) case/ngày.
- Mean lead của **10 case hoàn tất** = \(44/24≈1,833\) ngày.
- Tích \(0,714×1,833≈1,310\) case.
- Time-weighted WIP quan sát = **1,759 case**.

\[
\boxed{
1{,}310\ne1{,}759.
}
\]

**Không phải Little's Law sai.** Các điều kiện và estimator bị lệch: cửa sổ ngắn bắt đầu WIP=0 và kết thúc WIP=2; mean lead tính **completed-only**, bỏ hai case đang bị censor; throughput chưa ổn định. Không được áp một phương trình steady-state vào hai tuần này để kết luận “hệ thống có lỗi”.

Trong hệ thống thật, phải xác định boundary, dùng đủ thời gian ổn định, cùng tập case, xử lý WIP đầu/cuối và censoring đúng, rồi mới dùng Little's Law để kiểm tra độ hợp lý hoặc lập kế hoạch capacity.

## 7. Business-hours, timezone và các đợt chờ cuối tuần

### 7.1. 48 giờ lịch khác 48 giờ làm việc

C05 chờ từ **thứ sáu 06/11 09:00** tới **thứ hai 09/11 08:00**, bằng **71 giờ lịch**. Nếu nhóm chỉ làm 08:00–17:00 thứ hai–thứ sáu, số **giờ làm việc nằm trong khoảng chờ** có thể rất ít, tùy lịch và ngày nghỉ.

Do đó:

- **Calendar lead time:** đo trải nghiệm thời gian thực của người dùng, gồm đêm/cuối tuần.
- **Business-hours lead time:** đo thời gian trong giờ hỗ trợ cam kết, theo lịch phục vụ.
- **Processing effort:** thời gian thao tác của nhân sự, có thể đo theo activity logs hoặc time tracking.
- **Queue age:** elapsed time từ lúc vào queue; có thể đo theo lịch hoặc giờ làm việc tùy SLA.

**Không so chỉ số 48h lịch của sản phẩm 24/7 với 48 giờ làm việc của đội 5 ngày/tuần** và gọi cùng “SLA48”. Cần ghi timezone, cutoff, holiday calendars, pause clocks và người sở hữu SLA.

### 7.2. Có nên tạm dừng đồng hồ SLA khi chờ khách?

Tùy hợp đồng. Nếu hợp đồng cho phép **pause SLA clock** khi chờ thông tin từ khách hàng, phải có:

- event chứng minh case đã thông báo yêu cầu thông tin;
- thời gian bắt đầu/kết thúc pause;
- loại pause nào được loại khỏi SLA;
- giới hạn và quyền kiểm tra;
- báo cáo **gross elapsed time** song song với **SLA-adjusted time**.

Nếu không, một đội có thể “cải thiện SLA” bằng cách chuyển trạng thái case sang *waiting_for_customer* sớm mà khách chưa được giải quyết. **Chỉ số vận hành phải đi kèm guardrail trải nghiệm**.

## 8. Phân tích chậm trễ: kết luận nào có cơ sở?

### 8.1. Phần lớn thời gian nằm ở chờ, nhưng chờ ở đâu?

Trên mười case hoàn tất:

| Thành phần | Tổng giờ | Tỷ trọng lead hours | Việc cần điều tra |
| --- | ---: | ---: | --- |
| **Prestart wait** | 176 | **40,00%** | Staffing, intake, triage, ưu tiên |
| **Internal wait** | 230 | **52,27%** | Handoff, chờ chủ nhà/khách, policy, dependency |
| **Processing** | 34 | **7,73%** | Công cụ, thao tác, automation, chất lượng |
| **Tổng** | **440** | **100%** | |

**Đây là số liệu mô tả, không cho phép kết luận nguyên nhân.** Ví dụ C05 đợi 71h có thể do lịch chủ nhà, khách phản hồi chậm hoặc hệ thống thông báo lỗi. Chỉ thấy “pause 71h” chưa biết cần thêm nhân viên hay sửa quy trình thông báo.

Khi phân tích thực, nối thêm:

- `pause_reason` và owner của dependency;
- `priority_at_created` để so mức khẩn cấp;
- thời điểm gửi/nhận tin, SLA host response;
- số lần reassign hoặc handoff;
- ngày nghỉ và thị trường/timezone;
- khả năng reopen, escalations và CSAT;
- sản phẩm/loại booking, độ khó/tính mùa vụ.

### 8.2. Đề xuất hành động theo điều kiện

- Nếu **prestart queue 176h** phản ánh nhiều case không được triage, thử **auto-routing/triage SLA** và lịch trực phù hợp.
- Nếu **internal wait 230h** do thiếu xác nhận chủ nhà, thử **cảnh báo nhắc đúng thời điểm**, tài liệu tự phục vụ hoặc cơ chế xác nhận thay thế.
- Nếu **processing 34h** mà lead 440h, ưu tiên rà bottleneck thay vì chỉ tăng tốc thao tác trên màn hình.
- Với **C11 (88h) và C12 (63h)** đang mở quá 48h, cần cơ chế cảnh báo *aging backlog*, phân biệt việc chưa được bắt đầu và việc đã bị chặn.

**Không tự động gọi “giảm 50% chờ sẽ tăng throughput 50%”**. Thời gian chờ có thể không chiếm năng lực xử lý chủ động, và thông lượng còn phụ thuộc arrivals, staffing, song song, chất lượng và lịch ưu tiên. Kịch bản chỉ chỉ ra nơi cần kiểm chứng.

## 9. Thực hành Python: từ event milestones tới flow metrics

Các ô dưới đây tự tạo dữ liệu, dùng **pandas, NumPy và matplotlib**. Chạy **theo thứ tự**. Mọi assertion là mục tiêu kiểm tra cho người học/STEP 6, không phải bằng chứng đã thực thi Python trong lượt viết Markdown này.

### Ô 1 — Chốt quan sát, timezone và SLA

~~~python
import numpy as np
import pandas as pd

OBS_START = pd.Timestamp("2026-11-02T00:00:00Z")
WEEK2_START = pd.Timestamp("2026-11-09T00:00:00Z")
AS_OF = pd.Timestamp("2026-11-16T00:00:00Z")
SLA_HOURS = 48.0
METRIC_VERSION = (
    "ops_case_throughput_lead_cycle_wait_elapsed_v1"
)

def utc(text_value):
    return pd.Timestamp(
        text_value + "Z"
    ) if text_value else pd.NaT

def hours_between(later, earlier):
    """Timestamp/timedelta Series -> elapsed hours."""
    return (
        (later - earlier).dt.total_seconds() / 3600
    )

assert (WEEK2_START - OBS_START) == (
    pd.Timedelta(days=7)
)
assert (AS_OF - WEEK2_START) == (
    pd.Timedelta(days=7)
)
assert (AS_OF - OBS_START) == (
    pd.Timedelta(hours=336)
)
assert AS_OF.tzinfo is not None

print("Metric:", METRIC_VERSION)
print("Observation:", OBS_START, AS_OF)
~~~

Dùng **UTC-aware timestamps**, khoảng ngày **[start,end)**. Với dữ liệu thực, nên ghi riêng **event_at** và **ingested_at**, vì event nhận muộn không có nghĩa khách bị xử lý muộn hơn.

### Ô 2 — Tạo 12 case với năm mốc trạng thái

~~~python
# id, issue_type, created, started, paused, resumed, resolved
specs = [
    ("C01", "payment",
     "2026-11-02 08:00", "2026-11-02 10:00",
     "2026-11-02 12:00", "2026-11-02 14:00",
     "2026-11-02 16:00"),
    ("C02", "host",
     "2026-11-02 09:00", "2026-11-03 09:00",
     "2026-11-03 11:00", "2026-11-03 13:00",
     "2026-11-03 15:00"),
    ("C03", "host",
     "2026-11-03 08:00", "2026-11-03 09:00",
     "2026-11-03 11:00", "2026-11-04 09:00",
     "2026-11-04 11:00"),
    ("C04", "host",
     "2026-11-04 10:00", "2026-11-05 10:00",
     "2026-11-05 12:00", "2026-11-06 10:00",
     "2026-11-06 12:00"),
    ("C05", "host",
     "2026-11-05 08:00", "2026-11-06 08:00",
     "2026-11-06 09:00", "2026-11-09 08:00",
     "2026-11-09 10:00"),
    ("C06", "payment",
     "2026-11-06 10:00", "2026-11-09 10:00",
     "2026-11-09 12:00", "2026-11-10 08:00",
     "2026-11-10 10:00"),
    ("C07", "payment",
     "2026-11-09 08:00", "2026-11-09 09:00",
     "2026-11-09 10:00", "2026-11-09 12:00",
     "2026-11-09 13:00"),
    ("C08", "identity",
     "2026-11-10 08:00", "2026-11-10 10:00",
     "2026-11-10 11:00", "2026-11-11 10:00",
     "2026-11-11 11:00"),
    ("C09", "host",
     "2026-11-10 09:00", "2026-11-11 09:00",
     "2026-11-11 11:00", "2026-11-12 09:00",
     "2026-11-12 10:00"),
    ("C10", "identity",
     "2026-11-11 08:00", "2026-11-11 10:00",
     "2026-11-11 12:00", "2026-11-13 08:00",
     "2026-11-13 10:00"),
    ("C11", "host",
     "2026-11-12 08:00", "2026-11-13 08:00",
     "2026-11-13 10:00", None, None),
    ("C12", "host",
     "2026-11-13 09:00", None, None, None, None),
]

cases = pd.DataFrame(
    specs,
    columns=[
        "case_id", "issue_type", "created_text",
        "started_text", "paused_text",
        "resumed_text", "resolved_text",
    ],
)
for source, destination in [
    ("created_text", "created_at_utc"),
    ("started_text", "started_at_utc"),
    ("paused_text", "paused_at_utc"),
    ("resumed_text", "resumed_at_utc"),
    ("resolved_text", "resolved_at_utc"),
]:
    cases[destination] = pd.to_datetime(
        cases[source], utc=True
    )

assert len(cases) == 12
assert cases["case_id"].is_unique
assert cases["created_at_utc"].notna().all()
assert cases["created_at_utc"].ge(OBS_START).all()
assert cases["created_at_utc"].lt(AS_OF).all()
assert cases["resolved_at_utc"].notna().sum() == 10

print(cases[[
    "case_id", "issue_type", "created_at_utc",
    "started_at_utc", "paused_at_utc",
    "resumed_at_utc", "resolved_at_utc",
]].to_string(index=False))
~~~

Dữ liệu dựng có **mỗi case một dòng lifecycle đã chuẩn hóa**. Production nên lưu **event log bất biến** và tạo state intervals bằng window functions, đặc biệt nếu có nhiều pause/resume, reopen hoặc xử lý song song.

### Ô 3 — Validate thứ tự các mốc thời gian

~~~python
assert cases["started_at_utc"].notna().sum() == 11
assert cases["paused_at_utc"].notna().sum() == 11
assert cases["resumed_at_utc"].notna().sum() == 10
assert cases["resolved_at_utc"].notna().sum() == 10

started = cases.loc[cases["started_at_utc"].notna()]
paused = cases.loc[cases["paused_at_utc"].notna()]
resumed = cases.loc[cases["resumed_at_utc"].notna()]
resolved = cases.loc[cases["resolved_at_utc"].notna()]

assert (
    started["started_at_utc"]
    >= started["created_at_utc"]
).all()
assert (
    paused["paused_at_utc"]
    >= paused["started_at_utc"]
).all()
assert (
    resumed["resumed_at_utc"]
    >= resumed["paused_at_utc"]
).all()
assert (
    resolved["resolved_at_utc"]
    >= resolved["resumed_at_utc"]
).all()
assert cases.loc[
    cases["case_id"].eq("C11"),
    "resumed_at_utc",
].isna().all()
assert cases.loc[
    cases["case_id"].eq("C12"),
    "started_at_utc",
].isna().all()

print({
    "started": len(started),
    "paused": len(paused),
    "resumed": len(resumed),
    "resolved": len(resolved),
})
~~~

**Không tự thay timestamp âm thành 0 để vượt QA**. Một chuỗi resolved trước started có thể do sai đồng hồ hoặc matching nhầm case, phải quarantine điều tra. C11/C12 thiếu mốc **hợp lệ vì đang mở**, không phải null bị ép sai.

### Ô 4 — Tính lead, cycle, processing và waiting cho 10 case hoàn tất

~~~python
completed = cases.loc[
    cases["resolved_at_utc"].notna()
].copy()

completed["lead_h"] = hours_between(
    completed["resolved_at_utc"],
    completed["created_at_utc"],
)
completed["cycle_h"] = hours_between(
    completed["resolved_at_utc"],
    completed["started_at_utc"],
)
completed["prestart_wait_h"] = hours_between(
    completed["started_at_utc"],
    completed["created_at_utc"],
)
completed["internal_wait_h"] = hours_between(
    completed["resumed_at_utc"],
    completed["paused_at_utc"],
)
completed["work_first_h"] = hours_between(
    completed["paused_at_utc"],
    completed["started_at_utc"],
)
completed["work_second_h"] = hours_between(
    completed["resolved_at_utc"],
    completed["resumed_at_utc"],
)
completed["processing_h"] = (
    completed["work_first_h"]
    + completed["work_second_h"]
)
completed["total_wait_h"] = (
    completed["prestart_wait_h"]
    + completed["internal_wait_h"]
)

expected_lead = [8, 30, 27, 50, 98, 96, 5, 27, 49, 50]
expected_cycle = [6, 6, 26, 26, 74, 24, 4, 25, 25, 48]

np.testing.assert_allclose(
    completed["lead_h"].to_numpy(), expected_lead
)
np.testing.assert_allclose(
    completed["cycle_h"].to_numpy(), expected_cycle
)
assert completed["case_id"].is_unique
assert len(completed) == 10
assert completed["lead_h"].gt(0).all()
assert completed["processing_h"].gt(0).all()

print(completed[[
    "case_id", "prestart_wait_h",
    "internal_wait_h", "processing_h",
    "cycle_h", "lead_h",
]].to_string(index=False))
~~~

Lead time tính **elapsed calendar hours**, không tự bỏ thứ bảy/chủ nhật; work-first/work-second trong demo là **các khoảng làm việc không chồng lấp**.

### Ô 5 — Đối soát ba thành phần và các tổng

~~~python
np.testing.assert_allclose(
    completed["lead_h"],
    completed["prestart_wait_h"] + completed["cycle_h"],
)
np.testing.assert_allclose(
    completed["cycle_h"],
    completed["processing_h"]
    + completed["internal_wait_h"],
)
np.testing.assert_allclose(
    completed["lead_h"],
    completed["total_wait_h"]
    + completed["processing_h"],
)

prestart_total = float(completed["prestart_wait_h"].sum())
internal_total = float(completed["internal_wait_h"].sum())
processing_total = float(completed["processing_h"].sum())
cycle_total = float(completed["cycle_h"].sum())
lead_total = float(completed["lead_h"].sum())
waiting_total = float(completed["total_wait_h"].sum())

assert prestart_total == 176
assert internal_total == 230
assert processing_total == 34
assert cycle_total == 264
assert lead_total == 440
assert waiting_total == 406
assert prestart_total + cycle_total == lead_total
assert internal_total + processing_total == cycle_total
assert np.isclose(processing_total / lead_total, 34 / 440)

print({
    "lead_total_h": lead_total,
    "cycle_total_h": cycle_total,
    "prestart_wait_total_h": prestart_total,
    "internal_wait_total_h": internal_total,
    "processing_total_h": processing_total,
    "waiting_total_h": waiting_total,
    "flow_efficiency": processing_total / lead_total,
})
~~~

**Bất biến per case quan trọng hơn chỉ tổng cuối**: nếu một case bị nhân đôi processing và một case khác mất work event, tổng có thể tình cờ đúng. Cần check dữ liệu gốc lẫn phép phân rã từng hàng.

### Ô 6 — Throughput và arrivals theo hai tuần calendar

~~~python
windows = [
    ("2026-W45", OBS_START, WEEK2_START),
    ("2026-W46", WEEK2_START, AS_OF),
]

weekly_rows = []
for week_label, period_start, period_end in windows:
    arrived_count = int((
        cases["created_at_utc"].ge(period_start)
        & cases["created_at_utc"].lt(period_end)
    ).sum())
    completed_count = int((
        cases["resolved_at_utc"].ge(period_start)
        & cases["resolved_at_utc"].lt(period_end)
    ).sum())

    opening_wip = int((
        cases["created_at_utc"].lt(period_start)
        & (
            cases["resolved_at_utc"].isna()
            | cases["resolved_at_utc"].ge(period_start)
        )
    ).sum())
    closing_wip = int((
        cases["created_at_utc"].lt(period_end)
        & (
            cases["resolved_at_utc"].isna()
            | cases["resolved_at_utc"].ge(period_end)
        )
    ).sum())

    weekly_rows.append({
        "week": week_label,
        "arrivals": arrived_count,
        "completions": completed_count,
        "opening_wip": opening_wip,
        "closing_wip": closing_wip,
        "throughput_per_calendar_day": completed_count / 7,
        "throughput_per_business_day": completed_count / 5,
    })

weekly = pd.DataFrame(weekly_rows).set_index("week")

assert weekly["arrivals"].tolist() == [6, 6]
assert weekly["completions"].tolist() == [4, 6]
assert weekly["opening_wip"].tolist() == [0, 2]
assert weekly["closing_wip"].tolist() == [2, 2]
assert (
    weekly["opening_wip"]
    + weekly["arrivals"]
    - weekly["completions"]
    == weekly["closing_wip"]
).all()

print(weekly.to_string())
~~~

**Tuần W45 và W46 chỉ là nhãn** của hai khoảng [Monday 00, Monday 00); không lấy nhãn ISO calendar làm phép tính thay cho filter event timestamp đã chốt.

### Ô 7 — Trung bình, median, p90 và SLA của completed-only

~~~python
lead_values = completed["lead_h"].to_numpy()
mean_lead = float(np.mean(lead_values))
median_lead = float(np.median(lead_values))
p90_lead = float(
    completed["lead_h"].quantile(
        0.90, interpolation="linear"
    )
)

completed["met_sla_48h"] = (
    completed["lead_h"].le(SLA_HOURS)
)
sla_completed_n = int(
    completed["met_sla_48h"].sum()
)
sla_completed_rate = (
    sla_completed_n / len(completed)
)

assert mean_lead == 44
assert median_lead == 39.5
assert np.isclose(p90_lead, 96.2)
assert completed["lead_h"].max() == 98
assert sla_completed_n == 5
assert sla_completed_rate == 0.5
assert completed.loc[
    completed["met_sla_48h"], "case_id"
].tolist() == ["C01", "C02", "C03", "C07", "C08"]

print({
    "mean_lead_h": mean_lead,
    "median_lead_h": median_lead,
    "p90_lead_h": p90_lead,
    "completed_only_sla_rate": sla_completed_rate,
})
~~~

P90 được định nghĩa theo **interpolation=linear**; một hệ BI khác có thể dùng **nearest-rank percentile** cho kết quả khác. Khi so báo cáo, cần chốt **percentile algorithm, time unit, nhóm đối tượng, loại outlier/reopens**.

### Ô 8 — Mean lead time và SLA theo tuần hoàn tất

~~~python
completed["resolution_week"] = np.where(
    completed["resolved_at_utc"].lt(WEEK2_START),
    "2026-W45", "2026-W46",
)

by_resolution_week = (
    completed.groupby("resolution_week")
    .agg(
        completions=("case_id", "nunique"),
        mean_lead_h=("lead_h", "mean"),
        median_lead_h=("lead_h", "median"),
        within_48h=("met_sla_48h", "sum"),
    )
    .reindex(["2026-W45", "2026-W46"])
)
by_resolution_week["sla_completed_only"] = (
    by_resolution_week["within_48h"]
    / by_resolution_week["completions"]
)

assert by_resolution_week["completions"].tolist() == [4, 6]
np.testing.assert_allclose(
    by_resolution_week["mean_lead_h"], [28.75, 325/6],
)
assert by_resolution_week["within_48h"].tolist() == [3, 2]
np.testing.assert_allclose(
    by_resolution_week["sla_completed_only"], [3/4, 2/6],
)

print(by_resolution_week.round(4).to_string())
~~~

**So tuần theo resolution date dễ chịu selection bias**: tuần 2 giải quyết hai case cũ C05/C06 gần 100h, làm completed-only lead time tăng. Phải đối chiếu case mix, cohorts tạo mới và open aging trước khi chấm điểm hiệu suất đội.
### Ô 9 — SLA trên cohort đã quá 48 giờ, kể cả case còn mở

~~~python
sla_population = cases.copy()
sla_population["age_at_cutoff_h"] = hours_between(
    pd.Series(AS_OF, index=sla_population.index),
    sla_population["created_at_utc"],
)
sla_population["resolved_lead_h"] = hours_between(
    sla_population["resolved_at_utc"],
    sla_population["created_at_utc"],
)

sla_population["matured_48h"] = (
    sla_population["age_at_cutoff_h"].ge(SLA_HOURS)
)
sla_population["resolved_within_48h"] = (
    sla_population["resolved_at_utc"].notna()
    & sla_population["resolved_lead_h"].le(SLA_HOURS)
)
sla_population["breached_as_of"] = (
    sla_population["matured_48h"]
    & ~sla_population["resolved_within_48h"]
)

matured = sla_population.loc[
    sla_population["matured_48h"]
].copy()
matured_sla_n = int(
    matured["resolved_within_48h"].sum()
)
matured_sla_rate = matured_sla_n / len(matured)

assert len(matured) == 12
assert matured_sla_n == 5
assert np.isclose(matured_sla_rate, 5 / 12)
assert int(
    matured["breached_as_of"].sum()
) == 7
assert int((
    matured["breached_as_of"]
    & matured["resolved_at_utc"].isna()
).sum()) == 2
assert matured.loc[
    matured["breached_as_of"], "case_id"
].tolist() == [
    "C04", "C05", "C06", "C09", "C10", "C11", "C12"
]

print({
    "completed_only_sla": sla_completed_rate,
    "matured_cohort_sla": matured_sla_rate,
    "matured_cases": len(matured),
    "breached_cases": int(
        matured["breached_as_of"].sum()
    ),
})
~~~

**Khác biệt 50% vs 41,67%** đến từ **hai case quá hạn còn mở**, không phải từ cách làm tròn. Với một case mới tạo 10 giờ trước cutoff, phải **đánh dấu chưa đủ 48h để kết luận**; không tự gọi nó đạt hay trượt SLA.

### Ô 10 — Open backlog, aging và trạng thái tạm dừng

~~~python
open_cases = cases.loc[
    cases["created_at_utc"].lt(AS_OF)
    & (
        cases["resolved_at_utc"].isna()
        | cases["resolved_at_utc"].ge(AS_OF)
    )
].copy()

open_cases["age_h"] = hours_between(
    pd.Series(AS_OF, index=open_cases.index),
    open_cases["created_at_utc"],
)
open_cases["state_asof"] = np.select(
    [
        open_cases["started_at_utc"].isna(),
        open_cases["paused_at_utc"].notna()
        & open_cases["resumed_at_utc"].isna(),
    ],
    ["not_started", "waiting_internal"],
    default="in_progress",
)
open_cases["overdue_48h"] = (
    open_cases["age_h"].gt(SLA_HOURS)
)

assert open_cases["case_id"].tolist() == [
    "C11", "C12"
]
assert open_cases["age_h"].tolist() == [88, 63]
assert open_cases["state_asof"].tolist() == [
    "waiting_internal", "not_started"
]
assert open_cases["overdue_48h"].all()

c11 = open_cases.set_index("case_id").loc["C11"]
c11_wait_so_far_h = (
    AS_OF - c11["paused_at_utc"]
).total_seconds() / 3600
assert c11_wait_so_far_h == 62

print(open_cases[[
    "case_id", "age_h",
    "state_asof", "overdue_48h",
]].to_string(index=False))
print("C11 internal waiting so far:", c11_wait_so_far_h)
~~~

**Age của case còn mở chưa phải lead time hoàn tất**. Để tính đúng p90 time-to-resolution khi có censoring, có thể xem kỹ thuật **survival analysis/Kaplan–Meier** với assumption independent censoring, đủ theo dõi và kiểm soát các competing states. Không trộn 88h/63h vào completed lead times như thể hai case đã được giải quyết.

### Ô 11 — Time-weighted WIP theo diện tích case-hours

~~~python
def wip_case_hours_in_window(
    case_frame, period_start, period_end
):
    total_case_hours = 0.0
    for row in case_frame.itertuples(index=False):
        resolved_end = (
            row.resolved_at_utc
            if pd.notna(row.resolved_at_utc)
            else period_end
        )
        # Cắt mỗi case interval vào [period_start, period_end).
        overlap_start = max(
            row.created_at_utc, period_start
        )
        overlap_end = min(resolved_end, period_end)
        if overlap_end > overlap_start:
            total_case_hours += (
                overlap_end - overlap_start
            ).total_seconds() / 3600
    return total_case_hours


wip_area_week1 = wip_case_hours_in_window(
    cases, OBS_START, WEEK2_START
)
wip_area_week2 = wip_case_hours_in_window(
    cases, WEEK2_START, AS_OF
)
wip_area_total = wip_case_hours_in_window(
    cases, OBS_START, AS_OF
)

hours_week = 7 * 24
hours_total = 14 * 24

avg_wip_week1 = wip_area_week1 / hours_week
avg_wip_week2 = wip_area_week2 / hours_week
avg_wip_total = wip_area_total / hours_total

assert wip_area_week1 == 265
assert wip_area_week2 == 326
assert wip_area_total == 591
assert wip_area_week1 + wip_area_week2 == (
    wip_area_total
)
assert np.isclose(avg_wip_week1, 265 / 168)
assert np.isclose(avg_wip_week2, 326 / 168)
assert np.isclose(avg_wip_total, 591 / 336)

print({
    "week1_case_hours": wip_area_week1,
    "week2_case_hours": wip_area_week2,
    "average_wip_week1": avg_wip_week1,
    "average_wip_week2": avg_wip_week2,
    "average_wip_all": avg_wip_total,
})
~~~

**Tổng 591 case-hours** gồm 440 giờ residence của 10 resolved + 88 giờ hiện đã trôi qua của C11 + 63 giờ của C12. Khi production có opening backlog từ trước window, vẫn phải **clip residence vào [start,end)**, không mặc định WIP đầu=0.

### Ô 12 — Little's Law: minh họa vì sao không áp máy móc

~~~python
throughput_rate_per_calendar_day = 10 / 14
mean_completed_lead_days = mean_lead / 24

little_rhs_naive = (
    throughput_rate_per_calendar_day
    * mean_completed_lead_days
)

assert np.isclose(
    throughput_rate_per_calendar_day,
    0.7142857142857143,
)
assert np.isclose(
    mean_completed_lead_days,
    44 / 24,
)
assert np.isclose(
    little_rhs_naive,
    (10 / 14) * (44 / 24),
)
assert np.isclose(
    little_rhs_naive, 1.3095238095238095
)
assert not np.isclose(
    little_rhs_naive, avg_wip_total
)

print({
    "naive_lambda_times_mean_completed_W":
        little_rhs_naive,
    "observed_time_weighted_WIP":
        avg_wip_total,
    "why_different": (
        "short transient window, ending WIP, "
        "completed-only lead-time selection"
    ),
})
~~~

**Không phải Little's Law bị bác bỏ**: cách tính dùng dữ liệu chưa stationarity và mean lead từ nhóm chỉ gồm case đã hoàn tất, trong khi WIP area chứa cả case còn mở. Muốn sử dụng Little's Law có cơ sở cần window đủ dài, boundary và đơn vị phù hợp, flow ổn định và xử lý trường hợp censoring/open WIP.

### Ô 13 — Phân nhóm issue type: chờ do loại việc nào?

~~~python
segment_report = (
    completed.groupby("issue_type")
    .agg(
        resolved_cases=("case_id", "nunique"),
        lead_hours=("lead_h", "sum"),
        mean_lead_h=("lead_h", "mean"),
        prestart_wait_h=("prestart_wait_h", "sum"),
        internal_wait_h=("internal_wait_h", "sum"),
        processing_h=("processing_h", "sum"),
    )
    .sort_index()
)

assert segment_report.index.tolist() == [
    "host", "identity", "payment"
]
assert segment_report["resolved_cases"].tolist() == [
    5, 2, 3
]
assert segment_report["lead_hours"].tolist() == [
    254, 77, 109
]
assert segment_report["processing_h"].tolist() == [
    18, 6, 10
]
assert segment_report[
    "internal_wait_h"
].tolist() == [139, 67, 24]
assert segment_report["prestart_wait_h"].tolist() == [
    97, 4, 75
]
assert np.isclose(
    segment_report.loc["host", "mean_lead_h"],
    50.8,
)
assert segment_report["lead_hours"].sum() == 440
assert segment_report["processing_h"].sum() == 34

print(segment_report.round(2).to_string())
~~~

Nhóm **host** có **139 giờ internal wait** trên 5 case resolved, nhưng **còn hai case host mở** (C11/C12) đang bị loại khỏi thống kê completed. So nhóm chỉ từ resolved có **selection bias**; để quyết định staffing hoặc thay đổi SLA cho host, cần xem cả censored/open backlog, độ khó, ownership và các nguyên nhân thực.

### Ô 14 — So arrival cohort với resolution cohort

~~~python
cases["arrival_week"] = np.where(
    cases["created_at_utc"].lt(WEEK2_START),
    "2026-W45", "2026-W46",
)
cases["completed_by_cutoff"] = (
    cases["resolved_at_utc"].notna()
    & cases["resolved_at_utc"].lt(AS_OF)
)

arrival_cohort = (
    cases.groupby("arrival_week")
    .agg(
        arrivals=("case_id", "nunique"),
        resolved_by_cutoff=("completed_by_cutoff", "sum"),
    )
    .reindex(["2026-W45", "2026-W46"])
)
arrival_cohort["open_by_cutoff"] = (
    arrival_cohort["arrivals"]
    - arrival_cohort["resolved_by_cutoff"]
)
arrival_cohort["completion_fraction_at_cutoff"] = (
    arrival_cohort["resolved_by_cutoff"]
    / arrival_cohort["arrivals"]
)

assert arrival_cohort["arrivals"].tolist() == [
    6, 6
]
assert arrival_cohort[
    "resolved_by_cutoff"
].tolist() == [6, 4]
assert arrival_cohort["open_by_cutoff"].tolist() == [
    0, 2
]
assert weekly["completions"].tolist() == [4, 6]
assert np.isclose(
    arrival_cohort.loc[
        "2026-W46",
        "completion_fraction_at_cutoff",
    ], 4 / 6,
)

print(arrival_cohort.to_string())
~~~

Cohort tạo tuần 1 có **14 ngày quan sát tối đa**, cohort tuần 2 chỉ khoảng **3–7 ngày tới cutoff** tùy created date; do đó so tỷ lệ **6/6 vs 4/6** không đủ chứng minh tuần 2 kém hơn. Cần horizon cố định như **đóng trong 7 ngày từ created**, chỉ so các cohort đủ maturity và dùng methods xử lý censoring khi hợp lý.

### Ô 15 — Kịch bản giảm 50% internal waiting, không coi là kết quả causal

~~~python
what_if = completed[[
    "case_id", "lead_h",
    "prestart_wait_h", "internal_wait_h",
    "processing_h",
]].copy()

# Scenario: vẫn cùng arrivals/processing, giảm 50% pause time.
# Chưa điều chỉnh capacity, thứ tự công việc, staffing.
what_if["scenario_internal_wait_h"] = (
    what_if["internal_wait_h"] * 0.5
)
what_if["scenario_lead_h"] = (
    what_if["prestart_wait_h"]
    + what_if["processing_h"]
    + what_if["scenario_internal_wait_h"]
)
what_if["saved_lead_h"] = (
    what_if["lead_h"] - what_if["scenario_lead_h"]
)

saved_total = float(
    what_if["saved_lead_h"].sum()
)
scenario_total_lead = float(
    what_if["scenario_lead_h"].sum()
)
scenario_mean_lead = (
    scenario_total_lead / len(what_if)
)

assert saved_total == 115
assert scenario_total_lead == 325
assert scenario_mean_lead == 32.5
assert mean_lead == 44.0
assert np.isclose(
    1 - scenario_mean_lead / mean_lead,
    115 / 440,
)
assert what_if["saved_lead_h"].ge(0).all()

print({
    "base_mean_lead_h": mean_lead,
    "scenario_mean_lead_h": scenario_mean_lead,
    "hours_saved": saved_total,
    "relative_decrease_if_assumptions_hold":
        1 - scenario_mean_lead / mean_lead,
})
~~~

Kịch bản giảm **230/2=115 giờ internal wait** ở 10 case, kéo mean lead **44→32,5 giờ** (giảm khoảng **26,14%**). **Đây không phải kết quả thử nghiệm, không đồng nghĩa throughput sẽ tăng 26,14%**; nhiều case chờ mà nhân viên có thể xử lý case khác. Nên kiểm chứng bằng pilot hoặc thí nghiệm hợp lý với cả metrics chất lượng.

### Ô 16 — Retry resolution event làm throughput phình thế nào?

~~~python
resolution_events = (
    completed[[
        "case_id", "resolved_at_utc"
    ]]
    .assign(
        logical_resolution_event_id=lambda df:
            "RES-" + df["case_id"]
    )
)
retry_C05 = resolution_events.loc[
    resolution_events["case_id"].eq("C05")
].copy()

raw_resolution_logs = pd.concat(
    [resolution_events, retry_C05],
    ignore_index=True,
)

canonical_resolutions = (
    raw_resolution_logs.sort_values(
        ["resolved_at_utc", "case_id"],
        kind="mergesort",
    )
    .drop_duplicates(
        "logical_resolution_event_id",
        keep="first",
    )
)

naive_week2_count = int((
    raw_resolution_logs["resolved_at_utc"].ge(WEEK2_START)
    & raw_resolution_logs["resolved_at_utc"].lt(AS_OF)
).sum())
canonical_week2_count = int((
    canonical_resolutions["resolved_at_utc"].ge(
        WEEK2_START
    )
    & canonical_resolutions["resolved_at_utc"].lt(
        AS_OF
    )
).sum())

assert len(resolution_events) == 10
assert len(raw_resolution_logs) == 11
assert len(canonical_resolutions) == 10
assert naive_week2_count == 7
assert canonical_week2_count == 6

print({
    "incorrect_week2_closures_with_retry":
        naive_week2_count,
    "correct_week2_unique_completions":
        canonical_week2_count,
})
~~~

Nếu thực tế case **reopened**, có thể có nhiều completion *episodes* hợp lệ, nên cần contract phân biệt **case resolved lần đầu**, **case finally resolved** và **resolution attempts**; không mặc định một case mãi mãi chỉ có một lần đóng. Ví dụ chỉ xử lý một retry của cùng logical resolution.

### Ô 17 — Late-arriving resolution: WIP snapshot bị sai vì thiếu event

~~~python
SNAPSHOT_NOV10 = pd.Timestamp(
    "2026-11-10T12:00:00Z"
)

def count_open_at(
    frame, snapshot_time
):
    return int((
        frame["created_at_utc"].lt(snapshot_time)
        & (
            frame["resolved_at_utc"].isna()
            | frame["resolved_at_utc"].ge(
                snapshot_time
            )
        )
    ).sum())

actual_wip_nov10 = count_open_at(
    cases, SNAPSHOT_NOV10
)

# Simulate C05 resolved Nov09 10:00
# but message not yet ingested at query time Nov10 12:00.
snapshot_with_late_event = cases.copy()
snapshot_with_late_event.loc[
    snapshot_with_late_event["case_id"].eq("C05"),
    "resolved_at_utc",
] = pd.NaT

reported_wip_if_missing_C05 = count_open_at(
    snapshot_with_late_event,
    SNAPSHOT_NOV10,
)

assert actual_wip_nov10 == 2  # C08, C09.
assert reported_wip_if_missing_C05 == 3
assert reported_wip_if_missing_C05 - actual_wip_nov10 == 1

print({
    "actual_wip_Nov10_12UTC": actual_wip_nov10,
    "incorrect_without_late_resolution":
        reported_wip_if_missing_C05,
})
~~~

Không dùng `received_at` thay `resolved_at` để gán completion vào tuần sai. Khi event đến muộn, hệ thống nên xác định **backfill window**, **data watermark**, audit lại WIP/throughput theo effective timestamp và thông báo restatement nếu dashboard đã khóa.

### Ô 18 — Trực quan flow và bàn giao metric có thể kiểm tra

~~~python
import matplotlib.pyplot as plt

ax = weekly[[
    "arrivals", "completions"
]].plot(
    kind="bar",
    figsize=(9, 4),
    rot=0,
)
ax.set(
    xlabel="Tuần UTC",
    ylabel="Số case",
    title="Arrivals và completions không phải cùng cohort",
)
ax.legend(["Arrivals", "Completed throughput"])
plt.tight_layout()
plt.show()

handoff = pd.DataFrame([{
    "metric_version": METRIC_VERSION,
    "scope_utc_start": str(OBS_START),
    "as_of_exclusive_utc": str(AS_OF),
    "week1_start_utc": str(OBS_START),
    "week2_start_utc": str(WEEK2_START),
    "sla_calendar_hours": SLA_HOURS,
    "n_arrived_cases": len(cases),
    "n_resolved_cases": len(completed),
    "n_open_cases": len(open_cases),
    "week1_arrivals": int(weekly.loc[
        "2026-W45", "arrivals"
    ]),
    "week2_arrivals": int(weekly.loc[
        "2026-W46", "arrivals"
    ]),
    "week1_completions": int(weekly.loc[
        "2026-W45", "completions"
    ]),
    "week2_completions": int(weekly.loc[
        "2026-W46", "completions"
    ]),
    "week1_closing_wip": int(weekly.loc[
        "2026-W45", "closing_wip"
    ]),
    "week2_closing_wip": int(weekly.loc[
        "2026-W46", "closing_wip"
    ]),
    "completed_lead_total_h": lead_total,
    "completed_cycle_total_h": cycle_total,
    "completed_processing_total_h": processing_total,
    "completed_prestart_wait_total_h": prestart_total,
    "completed_internal_wait_total_h": internal_total,
    "mean_completed_lead_h": mean_lead,
    "p90_completed_lead_h": p90_lead,
    "completed_only_sla_rate": sla_completed_rate,
    "matured_cohort_sla_rate": matured_sla_rate,
    "n_open_overdue": int(
        open_cases["overdue_48h"].sum()
    ),
    "time_weighted_avg_wip": avg_wip_total,
    "what_if_mean_lead_h": scenario_mean_lead,
    "scope_note": (
        "synthetic, elapsed UTC hours; no business-calendar "
        "adjustment, no reopen, completed-only durations censored"
    ),
}])

assert handoff.shape == (1, 28)
assert handoff.loc[0, "n_arrived_cases"] == 12
assert handoff.loc[0, "n_resolved_cases"] == 10
assert handoff.loc[0, "n_open_cases"] == 2
assert handoff.loc[0, "week1_completions"] == 4
assert handoff.loc[0, "week2_completions"] == 6
assert handoff.loc[0, "completed_lead_total_h"] == 440
assert handoff.loc[0, "completed_processing_total_h"] == 34
assert handoff.loc[0, "matured_cohort_sla_rate"] == 5 / 12
assert handoff.loc[0, "what_if_mean_lead_h"] == 32.5

print(handoff.round(4).to_string(index=False))
~~~

Bản bàn giao production phải bổ sung **event source system, status taxonomy, timestamps và timezone policy, business-hours calendar nếu có, pause clock rules, reopen/resolution policy, unique logical case ID, priority/channel/owner, data ingestion watermark, late-data restatement, cohort maturity, SLA owner, query/code version, downstream dashboard definition**.

## 10. Các rủi ro thống kê khi đánh giá hiệu suất

### 10.1. Chỉ xét case đã hoàn tất gây selection bias

Một nhóm có nhiều case mở rất lâu sẽ dễ có **mean lead time của các case đã đóng khá thấp** nếu họ ưu tiên xử lý các case ngắn. Khi các case cũ cuối cùng được giải quyết, mean completed lead time lại tăng.

Vì vậy nên xem song song:

- percentiles lead time của completed cases, kèm số case;
- WIP count và aging của **open cases**;
- completion rate trong horizon chuẩn theo **creation cohort đã đủ thời gian theo dõi**;
- SLA breach đã xác định cho open overdues;
- time-to-resolution survival curve có xử lý censoring nếu cỡ mẫu/horizon phù hợp;
- reopen rate, tỷ lệ giải quyết đúng, CSAT để chống “đóng sớm cho đẹp số”.

**Không thay lead của case chưa xong bằng tuổi hiện tại rồi tính mean chung** vì tuổi hiện tại chỉ là **lower bound** của lead cuối cùng.

### 10.2. Trộn easy cases và hard cases gây sai kết luận

Case payment có thể xử lý tự động, trong khi host confirmation cần người ngoài phản hồi. Nếu tuần 2 đóng nhiều case tồn đọng phức tạp hơn tuần 1, mean lead time theo tuần resolved tăng **không đồng nghĩa nhân viên làm chậm đi**.

Để so hiệu suất công bằng, cần biết:

- priority tại thời điểm tạo, severity và loại giao dịch;
- complexity/number of parties;
- channel và working-hour coverage;
- case reassignments, reopen;
- SLA có pause theo trách nhiệm khách/chủ nhà hay không;
- thay đổi instrumentation;
- cùng cửa sổ maturity và snapshot.

Có thể phân tầng và dùng mô hình hồi quy/survival phù hợp để điều chỉnh observed case mix, nhưng các kết luận **vẫn mang tính liên hệ** nếu không có causal design.

### 10.3. Một trung bình p90 ngắn hạn không bảo đảm dịch vụ tương lai

Mười case hoàn tất có p90=96,2h, nhưng **case mới, mùa vụ, staffing và sự cố hệ thống** có thể tạo phân phối khác. Nên hiển thị p50, p90, p95 khi đủ số lượng, number of resolved cases, open backlog tail và biến thiên tuần nhiều kỳ.

Khi p90 ở các nhóm rất ít case, báo **giá trị tuyệt đối và phân phối nhỏ** thay vì xếp hạng đội dựa trên percentile không ổn định.

### 10.4. Throughput tăng có thể đánh đổi chất lượng

Một cơ chế thưởng nhân viên theo số case “đóng” có thể dẫn tới:

- tách một yêu cầu thành nhiều case nhỏ;
- chuyển sang resolved dù chưa được khách xác nhận;
- đóng các case dễ trước và để case khó cũ dần;
- hạn chế escalations dù khách chưa được hỗ trợ đúng;
- tạo reopen/recontact nhiều hơn.

Bởi vậy throughput cần đi với **first-contact resolution, reopen rate, CSAT, repeat contacts, SLA tail và WIP aging**. Nếu có automation, đo tỷ lệ *truly solved*, không chỉ trạng thái `resolved` trong database.

## 11. Thiết kế phân tích vận hành thực tế

### 11.1. Thu thập đủ event history

| Bảng nguồn | Grain | Khóa | Ghi chú |
| --- | --- | --- | --- |
| `case_created` | Một sự kiện tạo case | `case_id` / unique event ID | Source-of-truth arrivals |
| `case_status_events` | Một transition của case | `event_id` | Nhận, bắt đầu, pause, resume, resolved, reopened |
| `assignment_events` | Một chuyển trách nhiệm | `assignment_event_id` | Không mặc định assigned=start |
| `work_intervals` | Một đoạn thao tác thực | `case_id, interval_id` | Có thể overlap nếu nhiều nhân viên |
| `dependency_waits` | Một đoạn chờ và reason | `case_id, wait_interval_id` | Cần taxonomy reason/owner |
| `customer_outcomes` | Kết quả/CSAT/reopen | `case_id` + event | Chất lượng và hậu quả |
| `staffing_calendar` | Team/shift/coverage | `team_id, shift_id` | Calendar hours vs staffed hours |
| `analytics_case_state` | Case × snapshot | `case_id, as_of` | WIP, age, effective status |
| `analytics_resolution_episode` | Case × resolution episode | `case_id, episode_id` | Thông lượng nếu reopen được phép |

Không lấy một case có 5 status events rồi **COUNT(*) =5 arrivals** hoặc **COUNT(resolved rows)=n case độc nhất** nếu event retry. Cần idempotent event IDs và logic lifecycle có version.

### 11.2. Quy tắc xử lý reopen

Có hai định nghĩa hợp lệ nhưng cho kết quả khác:

**First resolution:** từ created đến lần resolved đầu; case có thể reopen và tạo việc bổ sung sau. Dùng để đo thời gian phản hồi ban đầu nếu policy phù hợp, nhưng phải kèm reopen rate.

**Final resolution:** từ created đến lần resolved được chấp nhận cuối cùng và không reopen trong horizon đã chốt; có rủi ro **right-censor** nếu chưa theo dõi đủ thời gian để biết case có reopen.

Nếu đo **resolution episodes**, một case có thể đóng nhiều lần và throughput tăng; nhưng **case-level throughput** lại phải dedupe. Chốt business objective trước khi đếm.

### 11.3. Handoff, overlap và năng lực xử lý

Một case có thể được chuyển từ support sang trust & safety, tạm ngừng trong lúc chờ đối tác, hoặc hai người xử lý song song:

- **Elapsed time:** khoảng thời gian lịch.
- **Person-hours:** tổng thời gian lao động của từng người, có thể **lớn hơn elapsed processing** nếu cùng làm song song.
- **Queue time theo team:** có thể nhiều khoảng chờ tại các queue khác nhau.
- **End-to-end lead:** từ khách tạo tới khách được giải quyết hợp lệ, bao gồm chuyển team.

**Không cộng person-hours rồi thay cho cycle time**; hai đại lượng khác đơn vị/ý nghĩa. Nếu một case có hai người cùng xử lý một giờ, elapsed processing một giờ nhưng effort hai person-hours.

### 11.4. Capacity planning phải tránh lạm dụng định luật

Throughput thực phụ thuộc arrival variability, SLA, staffing, service-time distribution, priority scheduling, cross-team dependencies, batch processing, nghỉ/giờ trực và abandonment. Ví dụ **processing34h trên hai tuần** không có nghĩa cần đúng 34h nhân sự là mọi case sẽ xong trong 34h lịch; nhiều việc phụ thuộc chủ nhà phản hồi và lịch làm việc.

Với forecast, nên mô hình **arrival rates**, **service distributions**, **staff availability**, **priority classes**, **rework/reopen** rồi chạy **queueing/simulation** nếu có dữ liệu. Little's Law là kiểm tra cân bằng dài hạn, không tự dự đoán throughput khi tăng thêm nhân viên.

## 12. Cảnh báo về mục tiêu và chính sách SLA

### 12.1. SLA nào cần chủ doanh nghiệp đồng thuận?

| Quy tắc | Câu hỏi cần chốt |
| --- | --- |
| **SLA start** | Khi khách tạo case, khi bot phân loại xong, hay khi assigned? |
| **SLA end** | Resolved event, confirmed by customer, hay after no reopen window? |
| **Calendar** | 24/7 elapsed hay giờ hỗ trợ địa phương? |
| **Pause** | Chờ khách/đối tác có được dừng đồng hồ không? |
| **Priority** | Priority high có SLA khác normal? |
| **Multiple contacts** | Gộp nhiều tin nhắn thành một case hay tạo case mới? |
| **Reopen** | Mở lại có reset SLA hay giữ lead từ case đầu? |
| **Maturity** | Case chưa tới hạn được tính thế nào? |
| **Censoring** | Case open có đưa vào time-to-resolution model? |
| **Data delay** | Event đến muộn có restate số liệu? |

Một SLA48 **không đủ** nếu không biết đó là **48 giờ lịch** hay **48 giờ làm việc**, từ event nào đến event nào, và ai chịu trách nhiệm khi chờ thông tin ngoài đội.

### 12.2. Bảo vệ khách hàng trước KPI

Nếu chỉ thưởng “closed throughput”, đội có thể tối ưu số lượng nhưng bỏ qua độ khó, khiếu nại hoặc mức độ nghiêm trọng. Guardrails tối thiểu:

- tỷ lệ reopen/recontact trong 7 ngày;
- % backlog quá hạn SLA;
- CSAT/complaints theo phân khúc;
- quá hạn với case high priority;
- số case waiting for customer/host và quality of handoff;
- giải quyết đúng chính sách, không có mis-resolution;
- công bằng giữa account nhỏ và lớn.

Khi đề xuất automation rút ngắn wait, cần đo **incremental improvement in lead/SLA/quality** trên nhóm phù hợp, không chỉ chênh mean trước-sau bị ảnh hưởng bởi mùa vụ.

## 13. Những sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách làm đúng |
| --- | --- | --- |
| “Tuần 2 đóng 6 nên đội nhanh hơn tuần 1” | Throughput và lead time khác nhau | Xem lead distribution, mix và open backlog |
| “Throughput = 6 arrivals” | Arrivals theo created, completions theo resolved | Hai event riêng, đối soát WIP |
| “Cycle time = thời gian nhân viên thao tác” | Cycle gồm cả thời gian chờ sau start | Tách processing và internal wait |
| “Lead time chỉ là từ start đến resolved” | Bỏ prestart queue | Lead từ created |
| “Assigned-at = started-at” | Assigned không bảo đảm có thao tác | Start event có bằng chứng |
| “Bỏ cuối tuần khi báo lead SLA 48h lịch” | Thay calendar mà không đổi metric | Chốt 24/7 elapsed vs business-hours |
| “Case C11 age88h nên lead time88h” | Chưa resolved, duration còn bị censor | Dùng open age/lower bound |
| “SLA=50% vì chỉ xem 10 closed” | Bỏ 2 open overdue | Maturated cohort SLA 5/12 |
| “Case chưa đủ 48h là pass SLA” | Chưa có kết luận | Chờ maturity hoặc mô hình censoring |
| “Mean WIP = average hai cuối tuần” | Bỏ time spent in system trong tuần | Tích phân case-hours/period hours |
| “Little's Law phải cho 1,759 từ 10/14×44/24” | Transient, censored, mismatch scope | Kiểm tra điều kiện steady state |
| “p90 bằng 90% của mean” | Percentile khác trung bình | Quantile theo định nghĩa |
| “Cộng p90 từng ngày ra p90 tuần” | Percentiles không additive | Tính từ observations pooled phù hợp |
| “Mỗi case resolved retry là một completion mới” | Duplicate event | Dedupe resolution ID |
| “Không có resolved event ⇒ case chắc chắn open” | Có thể event đến muộn | Snapshot watermark/backfill |
| “Chỉ xem completed cases là đủ” | Survivor bias, bỏ tồn lâu | Open aging, matured SLA, survival |
| “Giảm thời gian thao tác sẽ giảm lead cùng tỷ lệ” | Chờ có thể chiếm phần lớn | Root cause theo state intervals |
| “Giảm 50% internal wait ⇒ tăng 50% throughput” | Wait chưa chắc tiêu tốn capacity | Scenario + pilot/causal test |
| “Case host lâu hơn ⇒ host team kém hơn” | Case mix, external dependency, censoring | So đúng nhóm/priority/horizon |
| “Nhân viên làm 34h nên team chỉ sử dụng 34h” | Effort logging thiếu, parallel work | Trình bày measured work-time coverage |
| “Reopen không làm đổi throughput” | Theo case vs resolution episode khác | Chốt policy và guardrail |
| “Đóng nhanh bằng bot là giải quyết đúng” | Status không đo chất lượng | CSAT, reopen, customer confirmation |

## 14. Bài tập tự thực hành

**Bài 1 — Định nghĩa.** Với `created_at`, `started_at`, `paused_at`, `resumed_at`, `resolved_at`, hãy viết công thức throughput, lead time, cycle time, processing time và hai loại waiting.

**Bài 2 — C05.** Từ các mốc của C05, tính queue trước start, thời gian thao tác, internal wait, cycle time và lead time. Vì sao C05 là ví dụ nút thắt chờ?

**Bài 3 — Tổng thời gian.** Trong 10 case completed, prestart=176h, internal waiting=230h, processing=34h. Tính cycle/lead totals, mean lead, mean cycle, total waiting và flow efficiency.

**Bài 4 — Throughput theo tuần.** Liệt kê case resolved trong hai tuần, tính throughput counts và rates theo 7 ngày lịch và 5 ngày làm việc.

**Bài 5 — Arrivals và WIP.** Có 6 arrivals mỗi tuần, 4/6 completions. Tính opening/closing WIP từng tuần và đối soát flow. Throughput tăng có nghĩa backlog giảm không?

**Bài 6 — Mean/median/p90.** Với lead hours sorted [5,8,27,27,30,49,50,50,96,98], tính mean, median, p90 theo interpolation=linear. Vì sao p90 10 case không nên dùng làm cam kết chắc chắn?

**Bài 7 — Completed-only SLA.** SLA48 giờ lịch. Các case nào đạt? Tính tỷ lệ chỉ tính completed, và tỷ lệ theo tuần resolved.

**Bài 8 — Open-case aging.** Tại 16/11 00 UTC, C11/C12 tuổi bao nhiêu? C11 đã đợi sau paused bao lâu? Chúng có được đưa vào mean completed lead không?

**Bài 9 — Matured cohort SLA.** Mọi case đã đủ 48h tuổi ở cutoff. Tính số đạt, số breach gồm open và SLA rate. Vì sao khác 5/10?

**Bài 10 — Time-weighted WIP.** Với completed case-hours=440, open C11=88, C12=63; tính case-hours total, average WIP hai tuần và giải thích khác closing WIP.

**Bài 11 — Little's Law.** Tính throughput/day, mean completed lead/day và tích của hai số; so với WIP average. Có phải Little's Law bị phủ định không?

**Bài 12 — Arrival vs completion cohort.** Có bao nhiêu case tạo tuần 1/tuần 2 đã resolved tại cutoff? Vì sao throughput tuần 2 là 6 nhưng chỉ bốn case tạo trong tuần 2 đã hoàn tất?

**Bài 13 — Phân khúc host.** Từ các case completed host (C02,C03,C04,C05,C09), tính tổng lead/mean và internal wait. Vì sao không nên kết luận “host team chậm” nếu chưa xem C11/C12?

**Bài 14 — Scenario giảm chờ.** Nếu mọi internal wait giảm đúng 50% nhưng prestart/processing không đổi, tính tổng lead mới, mean lead mới và tỷ lệ giảm. Có thể suy throughput tăng cùng tỷ lệ không?

**Bài 15 — Retry và late event.** Một retry C05 resolved làm week2 completion thành bao nhiêu nếu đếm raw? Nếu resolution C05 effective Nov09 10 đến warehouse trễ, WIP snapshot Nov10 12 có thể bị sai bao nhiêu?

**Bài 16 — Báo cáo vận hành.** Viết 7–9 câu cho stakeholder gồm arrivals/completions/WIP hai tuần, mean/median/p90 lead, total wait/processing, SLA completed vs matured, open overdues và đề xuất thử nghiệm thay đổi quy trình có guardrails.

### Đáp án tự đối chiếu

1. **Bài 1:** Throughput = count unique case resolved trong [a,b). Lead = resolved−created; cycle = resolved−started; prestart wait = started−created; internal wait = resumed−paused; processing = (paused−started)+(resolved−resumed). Lead = prestart+internal+processing; cycle=internal+processing. Các duration hoàn tất không tính cho open cases.
2. **Bài 2:** C05 prestart **24h**; thao tác **1+2=3h**; internal wait **71h**; cycle **74h**; lead **98h**. Chờ nội bộ chiếm phần lớn thời gian; phải điều tra pause reason trước khi can thiệp.
3. **Bài 3:** Total cycle \(230+34=\boxed{264h}\), lead \(176+264=\boxed{440h}\), total wait \(176+230=\boxed{406h}\). Mean lead **44h**, mean cycle **26,4h**, mean processing **3,4h**, flow efficiency \(34/440≈\boxed{7,73\%}\).
4. **Bài 4:** Tuần 1 C01–C04 **4 completions**; tuần 2 C05–C10 **6**. Per calendar day **4/7≈0,571** vs **6/7≈0,857**. Per business day (5 mỗi tuần) **0,8** vs **1,2**, với giả định lịch làm 5 ngày.
5. **Bài 5:** Tuần 1 \(0+6-4=\boxed{2}\) closing WIP. Tuần 2 \(2+6-6=\boxed{2}\). Throughput tăng 50% nhưng closing WIP **vẫn2**, chưa có bằng chứng backlog đã giảm.
6. **Bài 6:** Tổng lead **440h**, mean **44h**, median \((30+49)/2=\boxed{39,5h}\), p90 linear \(96+0,1(98-96)=\boxed{96,2h}\). Cỡ mẫu 10 quá nhỏ để hứa phân phối/quantile ổn định.
7. **Bài 7:** Đạt C01,C02,C03,C07,C08 ⇒ **5/10=50%** completed-only. Tuần 1 có **3/4=75%**; tuần 2 **2/6≈33,33%**. C05/C06 backlog làm mean và SLA nhóm vừa đóng tuần 2 xấu hơn.
8. **Bài 8:** C11 age **88h**, C12 age **63h**. C11 paused Nov13 10 tới Nov16 00 ⇒ **62h** đang chờ nội bộ. **Không** đưa age của open vào completed lead; chúng là durations bị right-censor.
9. **Bài 9:** Mọi 12 case đã qua 48h tuổi; **5 pass**, **7 breach** gồm 5 late resolved và C11/C12 open overdue. Matured cohort SLA \(5/12≈\boxed{41,67\%}\). Completed-only \(5/10=50\%\) loại hai open overdue khỏi mẫu.
10. **Bài 10:** Tổng residence \(440+88+63=\boxed{591\text{ case-hours}}\). Thời gian 14 ngày=336h nên average WIP \(591/336≈\boxed{1,759}\). Week1 **265/168≈1,577**, week2 **326/168≈1,940**. Closing WIP=2 ở cả hai mốc không mô tả toàn diện biến động thời gian.
11. **Bài 11:** λ=10/14≈**0,714 case/ngày**, mean completed lead =44/24≈**1,833 ngày**. Tích ≈**1,310 case**, khác WIP≈1,759. **Không**, vì window ngắn, flow transient, mean completed loại open censors và mẫu scope chưa đúng điều kiện steady-state.
12. **Bài 12:** Cohort created tuần 1 **6/6** đã resolved tại cutoff; cohort tuần 2 **4/6** resolved, **2 open**. Throughput tuần 2 có **C05/C06** tạo ở tuần 1 cộng C07–C10 tạo tuần 2; không được tính 6/6 là conversion của created-week2 cohort.
13. **Bài 13:** Host completed lead \(30+27+50+98+49=\boxed{254h}\), mean \(254/5=\boxed{50,8h}\). Internal wait host \(2+22+22+71+22=\boxed{139h}\). C11/C12 cũng là host nhưng chưa resolved, completed-only bị chọn lọc; còn phải xét external dependency, priority và case mix.
14. **Bài 14:** Saved internal wait \(230×50\%=\boxed{115h}\), lead total còn \(440-115=\boxed{325h}\), mean **32,5h** so với44h, giảm \(115/440≈\boxed{26,14\%}\). Throughput **không tự tăng** cùng tỷ lệ vì phụ thuộc staffing, arrival mix, song song, kiểm chứng scenario.
15. **Bài 15:** Retry C05 làm raw week2 completions thành **7**, canonical unique vẫn **6**. Thiếu late resolution C05 ở snapshot Nov10 12 làm reported WIP **3 thay vì2**, sai **+1 case**, dù effective resolved là Nov09 10.
16. **Bài 16:** Ví dụ: “Trong hai tuần giả định có **12 yêu cầu mới**, mỗi tuần 6; số hoàn tất tăng từ **4 lên6**, nhưng cuối mỗi tuần vẫn có **2 case tồn**. Lead time của 10 case đã hoàn tất trung bình **44 giờ**, median **39,5 giờ**, p90 **96,2 giờ**. Tổng 440 case-hours lead có **176 giờ chờ trước start** và **230 giờ chờ giữa các lần thao tác**, trong khi processing chỉ **34 giờ**. Completed-only SLA48h là **5/10=50%**, nhưng xét toàn bộ case đã đủ tuổi gồm C11/C12 quá hạn còn mở, SLA chỉ **5/12≈41,67%**. C11 đang mở 88 giờ, C12 63 giờ và đều cần cảnh báo. Việc tuần 2 đóng hai case rất cũ làm lead mean theo resolution week xấu lên, không tự có nghĩa nhân viên chậm hơn. Nên kiểm tra lý do chờ chủ nhà, định nghĩa SLA theo giờ lịch/giờ làm việc và thử pilot nhắc thông tin/tự động triage. Đo thêm reopen rate, CSAT, fairness theo priority và đủ thời gian quan sát trước khi kết luận cải tiến.”

## 15. Checklist áp dụng trong sản phẩm vận hành

### Metric contract và dữ liệu

- [ ] Có `case_id` logic và định nghĩa unique completion event.
- [ ] Throughput theo `resolved_at`, arrivals theo `created_at`.
- [ ] Lead = created→resolved, cycle = first actual work→resolved.
- [ ] Thời gian chờ trước start và giữa các đoạn work được xác định rõ.
- [ ] Có định nghĩa processing time khi nhiều người làm song song.
- [ ] Dữ liệu event theo UTC/địa phương nhất quán, có event time/ingestion time.
- [ ] Có trạng thái reopen, transfer, cancel/duplicate/spam case và chính sách count.
- [ ] Mọi status event có IDempotency/dedup key, timestamp và source owner.
- [ ] Có thông tin priority, issue type, dependency owner và pause reason.
- [ ] Không tự biến assigned_at thành started_at khi chưa có work event.
- [ ] Không dùng incomplete case age như resolved lead duration.

### Kiểm tra flow và SLA

- [ ] Mỗi tuần đối soát opening WIP + arrivals − completions = closing WIP.
- [ ] Dùng weekly ranges [start,end) và cùng lịch làm việc khi so throughput rate.
- [ ] Report cả **calendar-hours lead** và business-hours lead nếu SLA yêu cầu.
- [ ] Mean/median/p90 có thuật toán quantile và n quan sát.
- [ ] Báo completed-only SLA riêng với matured-cohort SLA.
- [ ] Open overdues được tính vào breach nếu đã quá hạn, không bị giấu.
- [ ] Case chưa đủ 48h không bị gán pass/breach tùy tiện.
- [ ] Chốt SLA clock pause policy và kiểm soát lạm dụng trạng thái waiting.
- [ ] WIP aging có biểu đồ độ tuổi và nguyên nhân chưa bắt đầu/chờ nội bộ.
- [ ] Time-weighted WIP đo bằng residence interval, không trung bình hai snapshot tùy ý.
- [ ] Little's Law chỉ dùng khi scope/stability/maturity phù hợp.
- [ ] Kiểm tra late resolutions và watermark, thông báo restatements.
- [ ] Không cộng percentiles hoặc mean từ các nhóm có trọng số khác nhau một cách máy móc.

### Phân tích và quyết định

- [ ] Báo n created, n resolved, n open, n overdue theo kỳ.
- [ ] Phân biệt creation cohort với resolution cohort.
- [ ] Xem open censoring trước khi so lead time giữa tuần/team.
- [ ] Phân tầng issue type, priority, customer segment và dependency.
- [ ] Kiểm tra total wait vs work để tìm bottleneck đúng tầng.
- [ ] Không suy “chờ nhiều ⇒ thiếu nhân viên” nếu chưa có pause reasons/capacity evidence.
- [ ] Scenario giảm wait không được báo thành causal improvement đã đo.
- [ ] Có guardrails reopen rate, CSAT, customer complaints và first-contact resolution.
- [ ] Có owner, source link, metric/code version, as-of snapshot, late-data policy.
- [ ] Có kế hoạch pilot/experiment đo tác động thực, không chỉ throughput.
- [ ] Nêu rõ dữ liệu bài là giả định; không suy kết luận chất lượng thật từ 12 case.

## Ghi nhớ

- **Throughput** đo **số case hoàn tất trong một cửa sổ theo resolved-at**, không phải số case tạo mới.
- **Lead time** là **created→resolved**; **cycle time** là **started→resolved**, **gồm thời gian chờ nội bộ**.
- **Processing time** là tổng các khoảng thao tác thực; **total waiting = prestart queue + internal waits**.
- **12 cases giả định**, 10 resolved và 2 open. Throughput hai tuần **4→6**, arrivals **6 mỗi tuần**, closing WIP **2 mỗi tuần**.
- Trong 10 case completed, **lead total440h**, **cycle264h**, **processing34h**, **waiting406h**; mean lead **44h**, median **39,5h**, p90 **96,2h**.
- **SLA48h** completed-only **5/10=50%**, nhưng matured cohort gồm 2 open overdue chỉ **5/12≈41,67%**.
- **Open C11/C12 đã chờ88h/63h** tại cutoff; age là censored lower bound chứ chưa phải completed lead.
- Time-weighted WIP \(591\text{ case-hours}/336\text{ hours}\approx1,759\), khác closing WIP=2.
- Little's Law **không dùng máy móc** với 14 ngày transient và mean lead chỉ trên completed: \(10/14×44/24≈1,310\ne1,759\).
- Giảm 50% internal wait cho 10 case giả định sẽ giảm mean lead **44→32,5h**, nhưng **chưa chứng minh throughput tăng** hay hiệu quả causal.
- Khi quyết định cải tiến, phải xem **đúng bottleneck, open age, issue mix, calendar/SLA policy, chất lượng giải quyết và data completeness**.

Tư duy **“chốt case grain và event boundaries → tách arrivals/throughput/WIP → kiểm tra milestone order và dedupe → tính lead/cycle/processing/waits → xem mean/median/p90 cùng sample size → đánh giá completed-only và matured SLA → phân tích aging của open case → tính time-weighted WIP đúng cách → kiểm tra điều kiện Little's Law → thử giải pháp với guardrails”** giúp người làm DATA_ANALYTICS phân tích throughput, cycle time, lead time và thời gian chờ một cách chính xác, có thể kiểm toán và hữu ích cho cải tiến vận hành.
