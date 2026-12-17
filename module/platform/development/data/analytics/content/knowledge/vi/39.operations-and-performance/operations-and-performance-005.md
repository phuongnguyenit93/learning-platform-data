# Tính tỷ lệ đạt SLA theo giờ làm việc, trạng thái tạm dừng và trường hợp loại trừ

> **Ý chính:** “Đóng ticket trong vòng 8 giờ” có thể là **8 giờ liên tục** hoặc **8 giờ làm việc đủ điều kiện**, sau khi trừ những khoảng dừng hợp lệ. Tỷ lệ đạt SLA còn phụ thuộc **ticket nào được phép đưa vào mẫu số**, **ticket chưa đóng được xử lý thế nào**, **kỳ quan sát** và **mốc snapshot**. Chỉ cần một trong các quy tắc này thay đổi, cùng tập ticket có thể cho ra tỷ lệ khác nhau đáng kể.

Bài thuộc chương **Vận hành và hiệu suất** của module **DATA_ANALYTICS**. Theo phạm vi module, chúng ta chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Trọng tâm của bài là **định nghĩa, tính toán, đối soát và diễn giải một SLA vận hành** có thể tái hiện bằng dữ liệu.

**Mục tiêu học tập**

1. Phân biệt thời lượng **wall-clock**, **business-clock**, thời gian tạm dừng được phê duyệt và **thời lượng SLA thực tính**.
2. Xây lịch làm việc có **khung giờ từng ngày, nghỉ trưa, cuối tuần, ngày đóng cửa**, timezone và version; tính các khoảng **[start,end)**.
3. Xác định đúng **điểm bắt đầu, sự kiện hoàn tất, ngưỡng SLA, lý do pause và quy tắc loại trừ**, không tự đổi trạng thái nghiệp vụ thành miễn SLA.
4. Tính bằng tay bộ **14 support tickets giả định**, gồm **12 hợp lệ**, **11 đã giải quyết**, **1 còn mở quá hạn** và **2 bị loại theo quy tắc công bố trước**.
5. Đối chiếu **SLA theo ticket đã giải quyết: 9/11 ≈ 81,82%** với **SLA theo cohort đã tới hạn: 9/12 = 75%**, cùng ảnh hưởng khi quên tạm dừng.
6. Tái tạo bằng **Python**, **R** và **SQL**, kiểm soát overlapping pauses, dữ liệu đến muộn, reopened tickets và denominators.
7. Thiết kế checklist, báo cáo quản trị và bài tập có đáp án mà không tạo động lực “làm đẹp” SLA bằng cách đóng/mở/loại ticket.

**Mọi lịch vận hành, ngày nghỉ nội bộ, ticket, thời gian và số liệu trong bài là ví dụ tổng hợp giả định**, không mô tả SLA hoặc quy trình thực tế của một doanh nghiệp. Chữ “SLA” ở đây chỉ **cam kết đo lường** theo quy tắc giả định đã viết ra, không tự là một cam kết pháp lý.

## 1. Từ câu hỏi kinh doanh đến SLA có thể đo được

Ví dụ đội hỗ trợ đối tác của một ứng dụng cho thuê muốn biết:

> “Trong kỳ nhận yêu cầu, bao nhiêu phần trăm ticket thuộc phạm vi hỗ trợ được **giải quyết trong tối đa 8 giờ làm việc**, sau khi trừ thời gian **chờ khách hàng** hợp lệ?”

Để có một KPI dùng được, cần trả lời:

| Thành phần | Định nghĩa trong bài | Rủi ro nếu không xác định |
|---|---|---|
| **Đơn vị** | Một ticket canonical `ticket_id` | Nhiều webhook/log làm nhân số lượng |
| **Cohort** | Ticket được tạo trong 09–13/11/2026 | Trộn ngày tạo và ngày đóng |
| **Bắt đầu** | `created_at` được backend ghi nhận | Dùng ngày assignee nhận khiến chậm được che |
| **Kết thúc** | `resolved_at` cuối cùng theo policy | Lấy trạng thái tạm “resolved” rồi bị reopen |
| **Lịch** | Thứ Hai–Sáu; 09:00–12:00, 13:00–18:00 | Đếm nghỉ trưa, cuối tuần là thời gian SLA |
| **Ngày đóng cửa** | Thứ Tư 11/11/2026, **nghỉ nội bộ giả định** | Đếm thêm 8 giờ dù không có ca trực |
| **Pause hợp lệ** | Có transition `waiting_customer` được log, chấp nhận theo policy | Loại tùy ý thời gian xử lý nội bộ |
| **Threshold** | `8 giờ làm việc = 480 phút`, **đạt nếu ≤ 480** | Không nhất quán tại đúng ngưỡng |
| **Loại trừ** | Duplicate đã link về ticket gốc; request ngoài phạm vi | Mẫu số bị thao túng |
| **Snapshot** | Thứ Ba 17/11/2026 **15:00 +07** | Dùng thông tin tương lai hoặc kết quả chưa chín |
| **Timezone** | `Asia/Ho_Chi_Minh` | Trượt ngày, ca trực, holiday |
| **Metric** | Hai phiên bản rõ: *closed-case* và *due-cohort* | Ticket mở quá hạn có thể biến mất khỏi báo cáo |

**Đây là SLA giải quyết (resolution SLA)**. SLA **phản hồi đầu tiên (first-response SLA)** có mốc dừng là `first_meaningful_response_at`, có thể có threshold và pause rule khác. Không gộp hai chỉ số mà không đặt tên cụ thể.

### 1.1. Tách SLA, SLO, KPI và công suất vận hành

- **SLA**: cam kết dịch vụ về thời gian/chất lượng áp cho nhóm yêu cầu theo quy tắc xác định.
- **SLO**: mục tiêu mức độ dịch vụ, ví dụ “ít nhất **90%** ticket eligible đạt SLA 8 giờ” — con số 90% là **mục tiêu giả định của bài**, không phải quy định chung.
- **KPI đạt SLA**: tỷ lệ quan sát theo phương pháp đo, có mẫu số và kỳ báo cáo.
- **Thời gian xử lý (handle time)**: thời gian nhân viên thực sự làm việc; **khác** thời gian SLA có thể tính cả thời gian xếp hàng. Pause hợp lệ có thể ngừng SLA clock nhưng không tự làm biến mất effort nhân viên.
- **Operational health**: nên đọc SLA cùng backlog, tuổi ticket mở, reopen, CSAT, volume, staff capacity và số excluded/paused.

## 2. Lịch làm việc: “8 giờ” không phải 8 giờ trên đồng hồ

Trong bài sử dụng lịch **mỗi ngày Thứ Hai–Thứ Sáu**:

\[
\mathcal H(d)=
[09{:}00,12{:}00)\ \cup\ [13{:}00,18{:}00).
\]

Mỗi ngày làm việc đầy đủ có:

\[
3\ \text{giờ sáng}+5\ \text{giờ chiều}
=\boxed{8\ \text{giờ}=480\ \text{phút}}.
\]

**Thứ Bảy/Chủ Nhật**: không có giờ hỗ trợ theo SLA. **Thứ Tư 11/11/2026**: **nghỉ nội bộ theo giả định bài học**, không phải tuyên bố đây là ngày nghỉ lễ chính thức. Lịch này chỉ áp dụng cho nhóm ticket thuộc phạm vi ví dụ.

Các ngày then chốt:

| Ngày tháng 11/2026 | Thứ | Có ca SLA? | Tổng phút làm việc |
|---|---|---|---:|
| **09/11** | Hai | 09–12 và 13–18 | **480** |
| **10/11** | Ba | 09–12 và 13–18 | **480** |
| **11/11** | Tư | **Đóng cửa nội bộ giả định** | **0** |
| **12/11** | Năm | 09–12 và 13–18 | **480** |
| **13/11** | Sáu | 09–12 và 13–18 | **480** |
| **14–15/11** | Bảy–Chủ nhật | Không có ca | **0** |
| **16/11** | Hai | 09–12 và 13–18 | **480** |
| **17/11** | Ba | 09–12 và 13–18 | **480** nếu đủ ngày; cutoff **15:00** |

### 2.1. Các khoảng thời gian đều là nửa mở

Đặt `[a,b)` nghĩa là **tính từ thời điểm a, không tính thời điểm b**. Nhờ vậy:

- `[09{:}00,12{:}00)` và `[13{:}00,18{:}00)` không chồng nhau;
- hai sự kiện chạm ranh giới không bị tính gấp đôi;
- ticket đóng đúng 12:00 chỉ tính phần đã chạy tới mốc 12:00;
- ngày tạo ngoài giờ được bắt đầu đếm ở **ca làm việc gần nhất trong tương lai**, không phạt thời gian ngoài ca.

Với sự kiện vào **Thứ Hai 17:00** và giải quyết **Thứ Ba 10:00**, đồng hồ thực trôi **17 giờ**, nhưng đồng hồ SLA chỉ tính **1 giờ thứ Hai + 1 giờ thứ Ba = 2 giờ làm việc**.

### 2.2. Đừng dùng một calendar chung cho mọi dịch vụ

Tùy nhóm hỗ trợ có thể có ca **24/7**, ca cuối tuần, ca ưu tiên VIP, hỗ trợ theo vùng địa lý hoặc lịch làm việc thay đổi. Cần bảng `calendar_id + timezone + validity_interval + work_shifts + holidays`; khi tính lịch sử nên chọn **đúng lịch có hiệu lực lúc ticket phát sinh**. Không lấy “lịch hiện tại” để tính lại SLA của tháng trước.

## 3. Công thức đồng hồ SLA đủ điều kiện

Với ticket `i`:

- `c_i`: lúc tạo;
- `r_i`: lúc resolved, nếu chưa resolved thì xét tới cutoff `t_{\mathrm{asof}}`;
- `e_i=\min(r_i,t_{\mathrm{asof}})` khi có resolved trước cutoff, ngược lại dùng cutoff;
- `W`: tập tất cả khoảng giờ làm việc của lịch áp dụng;
- `P_i`: **hợp nhất (union)** tất cả khoảng pause hợp lệ của ticket, giới hạn trong `[c_i,e_i)`;
- `T_i=480` phút (threshold trong ví dụ).

**Business time tổng**:

\[
B_i=\mu\big([c_i,e_i)\cap W\big),
\]

**Business time được dừng SLA**:

\[
Q_i=\mu\big([c_i,e_i)\cap W\cap P_i\big),
\]

**Elapsed SLA được tính**:

\[
\boxed{E_i=B_i-Q_i\quad\text{(phút làm việc)}}.
\]

`\mu` là độ dài khoảng thời gian; hai phép lấy giao và phép union đảm bảo **không tính pause ngoài giờ**, **không trừ vượt thời gian thực** và **không trừ trùng khi pause overlap**.

**Đạt SLA cho ticket đã resolved đúng policy**:

\[
\mathrm{met}_i=
\mathbf 1(E_i\le480).
\]

Nếu `E_i=480` thì **đạt**, còn `E_i=481` thì **trượt** theo quy tắc minh họa.

### 3.1. Đếm theo phút hay giây?

Trong bài, thời điểm đều tròn phút nên `B_i`, `Q_i` là số nguyên phút. Dữ liệu production có timestamp giây/mili-giây, nên quyết định **so sánh trên thời lượng thực bằng giây** hay **làm tròn phút**; không dùng `floor` sai lệch để biến 480 phút 50 giây thành 480 phút đạt SLA. Nên dùng milliseconds/seconds đủ độ chính xác khi so threshold.

## 4. Pause phải có nguồn sự kiện, lý do và thời gian hiệu lực

Ví dụ policy chỉ cho phép **`waiting_customer`** dừng SLA clock sau khi nhân viên có yêu cầu bổ sung thông tin rõ ràng và hệ thống ghi nhận chuyển trạng thái. Các trạng thái:

| Trạng thái / lý do | Được dừng SLA? | Lý do |
|---|---|---|
| **working** | **Không** | Đang xử lý, clock tiếp tục |
| **queued / assigned** | **Không** | Chờ nguồn lực nội bộ vẫn là trách nhiệm nhóm |
| **waiting_customer** có log và policy hợp lệ | **Có** | Chờ thông tin cần thiết ngoài quyền kiểm soát nhóm |
| **waiting_internal_approval** | **Không** trong ví dụ | Quy trình nội bộ không tự miễn cam kết |
| **waiting_vendor** | **Không** trong ví dụ | Cần rule riêng nếu SLA cho phép external dependency |
| **resolved** | Dừng tại event kết thúc | Không phải pause; là kết thúc một vòng xử lý |
| **excluded** | Không tham gia metric theo policy | Phải có lý do/phê duyệt, không phải một pause |

**Không cho phép chuyển ticket sang `waiting_customer` hồi tố sau khi ticket đã trượt SLA để “xóa” giờ chờ**. Pause event phải có `reason_code`, `effective_from`, `effective_to`, nguồn log, actor, phiên bản rule và audit trail.

### 4.1. Xử lý pause ngoài ca

Nếu ticket pause **11:30–12:30**, trong đó **12:00–12:30** nằm trong giờ nghỉ trưa, thì:

\[
Q=\underbrace{30\ \text{phút}}_{11{:}30\to12{:}00}
+\underbrace{0}_{12{:}00\to12{:}30}
=\boxed{30\ \text{phút SLA}}.
\]

Không được trừ đủ **60 phút** khỏi business clock, vì nửa sau vốn đã không tính vào `B`.

### 4.2. Nếu có nhiều pause overlap

**Ví dụ độc lập:** cùng ticket có hai đoạn chờ khách hàng `[13{:}00,17{:}00)` và `[16{:}00,18{:}00)` trong cùng ngày làm việc. Union là `[13{:}00,18{:}00)`, tương đương **5 giờ**, **không phải 4+2=6 giờ**. Cần hợp nhất các khoảng trước khi trừ. Đây là ví dụ riêng, không thêm vào dữ liệu 14 tickets ở mục 5.

## 5. Bộ dữ liệu giả định: 14 ticket records

**Cohort:** tất cả ticket tạo từ `[09/11/2026\ 00{:}00,14/11/2026\ 00{:}00)` tại giờ Việt Nam. **Cutoff:** **17/11/2026 15:00 +07**. Tất cả timestamps ở bảng là giờ địa phương; chữ **—** ở resolved có nghĩa **vẫn mở tới cutoff**.

| Ticket | Tạo lúc | Resolved lúc | Pause có hiệu lực (`waiting_customer`) | Nhóm dữ liệu |
|---|---|---|---|---|
| **T01** | **09/11 09:00** | **09/11 10:30** | — | Hợp lệ |
| **T02** | **09/11 11:30** | **09/11 14:30** | — | Hợp lệ |
| **T03** | **09/11 17:00** | **10/11 10:00** | — | Hợp lệ |
| **T04** | **09/11 10:00** | **10/11 11:00** | — | Hợp lệ |
| **T05** | **10/11 16:00** | **12/11 10:00** | — | Hợp lệ; **11/11 nghỉ nội bộ** |
| **T06** | **12/11 09:00** | **12/11 18:00** | — | Hợp lệ, đúng ngưỡng |
| **T07** | **12/11 09:00** | **13/11 11:00** | **12/11 13:00 → 13/11 10:00** | Hợp lệ; pause xuyên ngày |
| **T08** | **13/11 16:00** | **16/11 10:00** | — | Hợp lệ; qua cuối tuần |
| **T09** | **10/11 11:00** | **12/11 11:00** | **10/11 11:30 → 10/11 12:30** | Hợp lệ; pause xuyên giờ nghỉ |
| **T10** | **09/11 15:00** | **10/11 14:00** | **09/11 16:00 → 09/11 17:00** | Hợp lệ; pause trong ca |
| **T11** | **13/11 09:00** | **16/11 18:00** | — | Hợp lệ; giải quyết trễ |
| **T12** | **10/11 09:00** | **— (đang mở)** | — | Hợp lệ; **đã quá hạn tới cutoff** |
| **T13** | **09/11 09:05** | **09/11 12:00** | — | **Loại: duplicate có link tới T01** |
| **T14** | **10/11 10:00** | **10/11 14:00** | — | **Loại: request ngoài phạm vi hỗ trợ** |

**Dòng T13/T14 là bản ghi canonical của hệ thống**, nhưng **không eligible** cho metric này theo rule công bố trước. Không xóa khỏi nguồn dữ liệu thô: giữ `exclusion_reason` và `excluded_at` để kiểm toán. T13 phải được link tới T01 để tránh mất một yêu cầu thực; T14 cần taxonomy ngoài phạm vi được chốt trước.

### 5.1. Phân tầng 14 ticket theo eligibility và lifecycle

| Nhóm | Ticket IDs | Số lượng |
|---|---|---:|
| **Tổng raw canonical tickets** | T01–T14 | **14** |
| **Excluded theo rule** | T13, T14 | **2** |
| **Eligible** | T01–T12 | **12** |
| **Eligible đã resolved trước cutoff** | T01–T11 | **11** |
| **Eligible vẫn mở tại cutoff** | T12 | **1** |
| **Eligible resolved đạt SLA** | T01,T02,T03,T05,T06,T07,T08,T09,T10 | **9** |
| **Eligible resolved trượt SLA** | T04,T11 | **2** |
| **Eligible open quá hạn** | T12 | **1** |

Không được báo “14 ticket đóng, đạt 9” hoặc “mở quá hạn thì tự loại vĩnh viễn”. Cần chọn đúng phiên bản KPI và giữ **excluded/open** riêng trong báo cáo.

## 6. Tính tay từng ticket theo business clock và pause

Với mỗi ticket:

\[
E_i=\mathrm{BusinessMinutes}(created_i,end_i)
-\mathrm{BusinessMinutes}(\text{union paused intervals}\cap[created_i,end_i)).
\]

Bảng chi tiết (đơn vị **phút giờ làm việc**):

| Ticket | Business gross `B` | Pause `Q` | SLA tính `E=B-Q` | Phân loại |
|---|---:|---:|---:|---|
| **T01** | **90** | **0** | **90** | **Đạt** |
| **T02** | **120** | **0** | **120** | **Đạt** |
| **T03** | **120** | **0** | **120** | **Đạt** |
| **T04** | **540** | **0** | **540** | **Trượt** |
| **T05** | **180** | **0** | **180** | **Đạt** |
| **T06** | **480** | **0** | **480** | **Đạt (đúng ngưỡng)** |
| **T07** | **600** | **360** | **240** | **Đạt (có pause)** |
| **T08** | **180** | **0** | **180** | **Đạt** |
| **T09** | **480** | **30** | **450** | **Đạt (pause chỉ 30 phút trong ca)** |
| **T10** | **420** | **60** | **360** | **Đạt** |
| **T11** | **960** | **0** | **960** | **Trượt** |
| **T12** | **2.100** tới cutoff | **0** | **2.100** | **Open quá hạn**, không có resolved `E` |
| **T13** | — | — | — | **Excluded duplicate** |
| **T14** | — | — | — | **Excluded out-of-scope** |

**Lưu ý riêng T12:** `2.100` là **elapsed SLA tới cutoff**, không phải thời gian giải quyết vì chưa có `resolved_at`. Để tính “resolved-on-time” không thể gán ticket này là đạt. Trong metric **due-cohort** (mục 9), T12 là **không đạt** vì deadline đã qua. Trong metric **closed-case** (mục 8), T12 chưa ở denominator, nhưng bắt buộc báo backlog quá hạn bên cạnh.

### 6.1. T01: trong một ca

T01 `09/11\ 09{:}00\to10{:}30`, trọn trong giờ làm việc:

\[
B=90,\quad Q=0,\quad E=90\le480
\Rightarrow\boxed{\text{Đạt}}.
\]

### 6.2. T02: đi qua giờ nghỉ trưa

T02 `09/11\ 11{:}30\to14{:}30`:

\[
B=(12{:}00-11{:}30)+(14{:}30-13{:}00)
=30+90=\boxed{120}.
\]

Wall-clock là **180 phút**, nhưng giờ nghỉ trưa **12:00–13:00** không được tính.

### 6.3. T03: đi qua đêm

T03 `09/11\ 17{:}00\to10/11\ 10{:}00`:

\[
B=60\text{ (Thứ Hai)}+60\text{ (Thứ Ba)}
=\boxed{120}.
\]

Wall-clock là **17 giờ**; nếu dùng `resolved-created` theo đồng hồ liên tục sẽ đánh dấu trượt **sai**.

### 6.4. T04: giải quyết muộn hơn 8 giờ làm việc

T04 `09/11\ 10{:}00\to10/11\ 11{:}00`:

\[
\begin{aligned}
B&=120\ (10{:}00\to12{:}00)\\
 &\quad +300\ (13{:}00\to18{:}00\ \text{Thứ Hai})\\
 &\quad +120\ (09{:}00\to11{:}00\ \text{Thứ Ba})\\
 &=\boxed{540}>480.
\end{aligned}
\]

T04 trượt **60 phút SLA**. Deadline theo business-clock là **Thứ Ba 10/11 lúc 10:00**, không phải **Thứ Hai 18:00**.

### 6.5. T05: qua ngày đóng cửa nội bộ giả định

T05 `10/11\ 16{:}00\to12/11\ 10{:}00`:

\[
B=120\text{ (Thứ Ba)}+
0\text{ (Thứ Tư 11/11)}+
60\text{ (Thứ Năm)}=\boxed{180}.
\]

Không trừ ngày 11/11 như pause riêng vì **lịch làm việc đã loại toàn bộ ngày đó**. Nếu vừa bỏ ngày này khỏi lịch, vừa trừ thêm 480 phút pause, sẽ tạo double subtraction.

### 6.6. T06: đúng ranh giới 8 giờ

T06 `12/11\ 09{:}00\to18{:}00`:

\[
B=3\times60+5\times60=\boxed{480}.
\]

Vì policy là `E\le480`, T06 **đạt**. Nếu thay `<=` bằng `<` sẽ sai một ticket và làm giảm SLA rate.

### 6.7. T07: pause chờ khách hàng kéo dài qua ngày

T07 `12/11\ 09{:}00\to13/11\ 11{:}00`:

\[
B=480\text{ (Thứ Năm)}+
120\text{ (Thứ Sáu 09–11)}
=\boxed{600}.
\]

Pause `12/11\ 13{:}00\to13/11\ 10{:}00`:
- **Thứ Năm 13–18**: 300 phút có ca và đang pause.
- **Thứ Năm 18–Thứ Sáu 09**: 0 phút SLA, dù trạng thái pause kéo dài.
- **Thứ Sáu 09–10**: 60 phút có ca và đang pause.

\[
Q=\boxed{300+60=360},\qquad
E=600-360=\boxed{240}\le480.
\]

Nếu **quên pause hợp lệ**, T07 sẽ bị gán `600>480` và trượt. Nếu trừ **21 giờ wall-clock pause** (1.260 phút) khỏi 600, kết quả âm — sai về mặt định nghĩa.

### 6.8. T08: đi qua cuối tuần

T08 `13/11\ 16{:}00\to16/11\ 10{:}00`:

\[
B=120\text{ (Thứ Sáu 16–18)}
+0\text{ (Thứ Bảy/Chủ Nhật)}
+60\text{ (Thứ Hai 09–10)}
=\boxed{180}.
\]

### 6.9. T09: pause chỉ giao 30 phút với ca

T09 `10/11\ 11{:}00\to12/11\ 11{:}00`:
- Thứ Ba: 11–12 **60** + 13–18 **300**.
- Thứ Tư 11/11: **0** (đóng cửa).
- Thứ Năm: 09–11 **120**.

\[
B=60+300+120=\boxed{480}.
\]

Pause 11:30–12:30 giao ca được **11:30–12:00 = 30 phút**:

\[
Q=\boxed{30},\quad E=480-30=\boxed{450}.
\]

### 6.10. T10: pause giữa ca thường

T10 `09/11\ 15{:}00\to10/11\ 14{:}00`:

\[
B=180\text{ (Mon 15–18)}+
180\text{ (Tue 09–12)}+
60\text{ (Tue 13–14)}
=\boxed{420}.
\]

Pause Mon16–17 là **60 phút làm việc**, nên `E=420-60=\boxed{360}`.

### 6.11. T11: weekend không giúp vượt ngưỡng 8 giờ

T11 `13/11\ 09{:}00\to16/11\ 18{:}00`:

\[
B=480\text{ (Fri)}+480\text{ (Mon)}
=\boxed{960}>480.
\]

Dù cuối tuần không đếm SLA, hai ngày làm việc trọn vẹn vẫn là **16 giờ**, nên T11 **trượt**.

### 6.12. T12: ticket còn mở quá hạn tại cutoff

T12 tạo `10/11\ 09{:}00`, chưa resolved khi chốt `17/11\ 15{:}00`:

\[
\begin{aligned}
B_{\mathrm{asof}}&=480\text{ (10/11)}+0\text{ (11/11)}\\
&\quad+480\text{ (12/11)}+480\text{ (13/11)}\\
&\quad+0\text{ (14–15/11)}+480\text{ (16/11)}\\
&\quad+300\text{ (17/11 09–12,13–15)}\\
&=\boxed{2.100\ \text{phút}}.
\end{aligned}
\]

Deadline 8 giờ SLA đã hết **10/11 lúc 18:00**. Đây là ticket **open overdue**; không nên ẩn nó khỏi dashboard chỉ vì chưa có `resolved_at`.

## 7. Tập eligible không phải tập “những ticket nhìn thuận mắt”

**Hai trường hợp bị loại trong ví dụ:**

1. **T13 duplicate**: ticket T13 có bằng chứng liên kết `canonical_ticket_id=T01`, không đại diện một yêu cầu độc lập. Giữ một ticket gốc T01 trong mẫu và lưu link/actor/timestamp của quyết định dedup.
2. **T14 out-of-scope**: request thực sự ngoài phạm vi cam kết của nhóm. Cần taxonomy sản phẩm/công việc được định nghĩa trước, không quyết định hồi tố sau khi thấy thời lượng giải quyết.

**Không tự loại**:
- ticket đang mở lâu;
- ticket bị khách phàn nàn;
- ticket trượt SLA;
- ticket cần escalation hoặc bị chuyển nhóm nội bộ;
- ticket bị pause bởi trạng thái không đủ điều kiện;
- ticket thiếu `resolved_at` mà chưa điều tra nguồn log.

### 7.1. Vì sao exclusion rate phải báo cùng SLA?

\[
\mathrm{ExclusionRate}=\frac{2}{14}
=\boxed{14{,}29\%}.
\]

Một đội báo SLA “đạt 95%” nhưng tỷ lệ excluded đột ngột tăng 30% có thể đang thay đổi phạm vi hoặc chất lượng routing; không nên kết luận năng lực vận hành tốt hơn nếu thiếu kiểm tra exclusion reasons. Trong bộ ví dụ, **2/14 chỉ là tỷ lệ loại giả định**, không phải một ngưỡng cảnh báo được khuyến nghị chung.

### 7.2. Quy tắc exclusion phải ổn định theo thời gian

Exclusion policy cần `policy_version`, `effective_from`, `reason_code` và QA. Nếu định nghĩa “ngoài phạm vi” thay đổi từ tuần này sang tuần khác, tỷ lệ SLA hai kỳ **không cùng mẫu số** và phải restate hoặc báo tách giai đoạn chính sách.

## 8. Tỷ lệ đạt SLA của ticket **đã resolved**

Trong 14 ticket:
- **2** bị loại T13 và T14 → **12 eligible**.
- **1** eligible còn mở T12.
- **11** eligible đã resolved trước cutoff, trong đó **9 đạt** và **2 trượt** (T04,T11).

\[
\boxed{\mathrm{SLA}_{\mathrm{resolved\ cases}}
=\frac{9}{11}\approx81{,}82\%.}
\]

Đây là tỷ lệ **trong các ticket tạo tuần 09–13/11 và đã resolved tính tới snapshot 17/11 15:00**. Một dashboard cần nhãn như `resolution_sla_resolved_created_cohort_pct`, không chỉ viết “SLA = 81,82%”.

**Hạn chế:** Chỉ những ca giải quyết xong mới vào mẫu số; ticket khó chưa giải quyết có thể **biến mất khỏi metric**. T12 vẫn open đã dùng 2.100 phút SLA, nhưng không tính vào `9/11`. Vì vậy luôn đặt cạnh **open count**, **open overdue count**, **oldest overdue SLA age** và **exclusion count**.

Nếu dùng cohort **được resolved trong tuần** thay vì **được tạo trong tuần**, có thể bao gồm ticket tạo kỳ trước và bỏ ticket mới chưa resolved. Hai cách là hai câu hỏi khác nhau.

## 9. Tỷ lệ đạt SLA của ticket **đã tới deadline**

Câu hỏi phục vụ cam kết: “Trong số ticket eligible có **deadline SLA đã tới tại cutoff**, có bao nhiêu ticket được giải quyết đúng hạn?”

Gọi `d_i` là thời điểm **business clock sau pause** tích lũy đủ **480 phút**. Nếu `d_i\le t_{\mathrm{asof}}`, ticket đạt khi có `resolved_at_i\le d_i`. Ticket open mà deadline đã qua là **không đạt**. Ticket open **chưa đến deadline** phải để ở nhóm pending/not-yet-due, không coi là trượt.

### 9.1. Deadline tính theo giờ làm việc của từng ticket

| Ticket | Deadline 8 giờ SLA (ngày 2026) | Kết quả tính tới 17/11 15:00 |
|---|---|---|
| **T01** | **09/11 18:00** | Đạt |
| **T02** | **10/11 11:30** | Đạt |
| **T03** | **10/11 17:00** | Đạt |
| **T04** | **10/11 10:00** | **Trượt** (resolved 11:00) |
| **T05** | **12/11 16:00** | Đạt |
| **T06** | **12/11 18:00** | **Đạt đúng ngưỡng** |
| **T07** | **13/11 16:00** sau pause | Đạt |
| **T08** | **16/11 16:00** | Đạt |
| **T09** | **12/11 11:30** sau pause | Đạt |
| **T10** | **10/11 16:00** sau pause | Đạt |
| **T11** | **13/11 18:00** | **Trượt** |
| **T12** | **10/11 18:00** | **Trượt do vẫn open** |

Tất cả **12 deadline** đều xảy ra trước cutoff. Do đó:

\[
\boxed{\mathrm{SLA}_{\mathrm{due\ cohort}}
=\frac{9\text{ resolved đúng hạn}}
{12\text{ eligible đã tới hạn}}
=\frac{9}{12}=75\%.}
\]

| Tình trạng tại cutoff | Ticket count |
|---|---:|
| Resolved on-time | **9** |
| Resolved late | **2** (T04,T11) |
| Open late | **1** (T12) |
| Not-yet-due | **0** |
| Tổng eligible đã tới hạn | **12** |

**Lưu ý kiểm duyệt:** Nếu một ticket mới tạo **17:50** và snapshot là **18:00 cùng ngày**, nó mới chạy 10 phút business clock. Khi threshold là 8 giờ, chưa biết nó sẽ được xử lý đúng hạn hay không; **không** đưa nó vào denominator đã tới hạn. Đây là **ví dụ độc lập**, không thêm ticket này vào bộ 14 ticket.

### 9.2. Hai mẫu số có mục đích khác nhau

- **9/11 ≈ 81,82%**: trong các eligible **đã resolved**, tỷ lệ resolved kịp.
- **9/12 = 75%**: trong các eligible **đã tới hạn**, tỷ lệ hoàn tất kịp, bao gồm open breach.

**Không so 81,82% và 75% rồi kết luận hiệu suất “giảm 6,82 điểm”**: đó là khác biệt **định nghĩa mẫu số**, không phải thay đổi năng suất của đội.

## 10. Kiểm tra độ nhạy theo quy tắc đồng hồ

Giữ nguyên **11 resolved eligible tickets**, chỉ đổi cách tính thời lượng:

| Cách đo | Ticket đạt | Tỷ lệ |
|---|---:|---:|
| **Wall-clock liên tục ≤ 8 giờ** | **2** (T01,T02) | **18,18%** |
| **Business-clock nhưng không trừ pause** | **8** | **72,73%** |
| **Business-clock trừ đúng pause hợp lệ** | **9** | **81,82%** |

T03, T05 và T08 là ví dụ dễ sai nếu lấy chênh hai timestamp theo **wall-clock**; riêng T06 có wall-clock 9 giờ nhưng SLA business chính xác **8 giờ** vì nghỉ trưa.

**Khi quên pause**, T07 có `B=600>480` và bị gán trượt thay vì đạt; T09 có `B=480` và T10 có `B=420` vẫn đạt. Vì vậy số đúng giảm từ **9/11** xuống **8/11** nếu quên pause. Trong **due-cohort** với cùng 12 ticket, bỏ pause sẽ thành **8/12=66,67%**, không phải 9/12.

Không gọi sự thay đổi tỷ lệ do thay công thức là “tác động nhân quả” của việc cho phép pause. Để đánh giá chính sách pause có làm khách hàng hài lòng hơn hay không cần outcome chất lượng và thiết kế nhận diện khác.

## 11. Cohort theo created date, due date và resolved date

| Phạm vi cohort | Khóa ngày | Ưu điểm | Điểm cần cảnh báo |
|---|---|---|---|
| **Created cohort** | `created_at` | Theo trải nghiệm của ticket được mở trong kỳ | Ticket gần cuối kỳ có thể chưa đủ thời gian tới hạn |
| **Due-date cohort** | `sla_due_at` đã tính với pause | Trả lời số cam kết tới hạn kỳ này được đáp ứng | Cần full backlog/history từ trước kỳ |
| **Resolved cohort** | `resolved_at` | Đánh giá công việc đã giải quyết kỳ này | Dễ bỏ sót open overdue, selection bias |

Nếu báo tuần theo created cohort nhưng tuần sau theo resolved cohort, xu hướng **không so sánh được**. Với dữ liệu bị kiểm duyệt (ticket chưa tới hạn hoặc chưa resolved), phải tách trạng thái **matured/unmatured**, hoặc áp dụng mô hình survival có mô tả risk set phù hợp. Không ép các ticket open chưa tới hạn thành đạt hay vi phạm chỉ để có đủ denominator.

### 11.1. Không dùng trạng thái tương lai tại snapshot cũ

Nếu T12 được resolved ngày **18/11**, bản số liệu **as-known 17/11 15:00** vẫn phải ghi T12 **open overdue**. Nếu cần phát hành bản **restated** sau khi data backfill, công bố `snapshot_version` và `recalculation_time`, không âm thầm thay lịch sử.

## 12. Pause, resume, resolved và reopened: state machine

```mermaid
flowchart TD
    A["Created: bắt đầu clock theo ca"] --> B["Queued/working: clock chạy trong giờ làm việc"]
    B --> C{"Waiting customer hợp lệ?"}
    C -->|Có log reason, timestamp| D["Paused theo policy: clock dừng trong ca"]
    D -->|Customer response / resume| B
    C -->|Không| E{"Resolved?"}
    E -->|Không| B
    E -->|Có| F["Resolved event: dừng vòng SLA"]
    F --> G{"Reopened?"}
    G -->|Có, trong reopen window| H["Áp quy tắc first/final resolution"]
    H --> B
    G -->|Không| I["Final closure"]
```

**Reopened ticket** có thể làm metric bị đẹp giả nếu đội hỗ trợ đóng sớm để đạt deadline rồi reopen. Cần lựa chọn:
- **First-resolution SLA**: lần đầu resolved, nhưng báo riêng **reopen rate/CSAT**.
- **Final-resolution SLA**: resolved cuối cùng sau kỳ reopen, với quy tắc clock trong khoảng reopen được chốt **trước**.

Bộ dữ liệu chính **không có reopen**. Không tự tạo ticket mới mỗi khi reopen nếu business contract xem đó là cùng một yêu cầu.

**Multiple SLA clocks:** Một ticket có thể có SLA phản hồi đầu tiên 2 business hours và SLA giải quyết 8 business hours. Start/end/pause/event “meaningful first response” và calendar có thể khác; không dùng elapsed resolution làm SLA response.

## 13. Các lỗi mô hình hóa thường gặp

| Sai sót | Hệ quả | Cách phòng ngừa |
|---|---|---|
| **UTC timestamp được hiểu trực tiếp như local clock** | Sai ca/ngày, gần midnight dễ phân sai | Offset-aware timestamp; chuyển sang business timezone |
| **Lịch mới áp vào ticket lịch sử** | SLA quá khứ đổi dù công việc không đổi | `calendar_version` và effective interval |
| **Ca qua nửa đêm hoặc DST địa phương khác** | Tính âm/thiếu giờ | Shift intervals thực, timezone IANA và UTC instants |
| **Ngày nghỉ được trừ vừa trong calendar vừa như pause** | Trừ hai lần | Base clock trước, chỉ trừ pause ∩ base |
| **Pause overlap** | Trừ giờ chờ hai lần | Union các interval hợp lệ trước khi trừ |
| **Pause 12:00–13:00** | Trừ giờ vốn ngoài ca | Business intersection |
| **Chờ approval nội bộ được pause như chờ khách** | SLA ảo tốt lên | Reason whitelist và audit |
| **Pause ghi hồi tố sau breach** | Lịch sử bị thao túng | Effective event log, approval và policy |
| **Exclusion do bị trượt** | Mẫu số sai | Reason code trước kết quả, QA định kỳ |
| **Ticket open overdue bị bỏ khỏi mọi báo cáo** | Giấu backlog khó | Due-cohort + overdue count |
| **Ticket open chưa đến hạn bị đánh trượt** | SLA thấp giả | Not-yet-due status riêng |
| **Resolved đầu rồi reopened** | Closed-case đạt giả | Reopen policy và guardrails |
| **Thiếu/đúp transition log** | Negative SLA, sai pause | Stable event IDs, state reconciliation |
| **Kết quả đúng 480 dùng điều kiện `<`** | T06 bị đánh trượt | Dùng ngưỡng `<=` theo policy |
| **Severity/priority khác threshold** | Đánh giá sai các phân khúc | SLA target theo ticket type + priority |
| **Ngày 11/11 được coi là ngày nghỉ chính thức** | Calendar giả định bị diễn giải sai | Rõ **nghỉ nội bộ giả định**, dùng lịch được phê duyệt ngoài bài |

**Tóm lại:** Lịch làm việc và exclusion rules là một phần **định nghĩa metric**, không phải biến phụ để chỉnh sau khi xem kết quả. Giữ `calendar_id`, `calendar_version`, `policy_version`, `snapshot_as_of` và source logs để tái lập.

## 14. Python: tạo bảng tickets và pause intervals

Dùng **Python 3, pandas** và `datetime/zoneinfo` trong thư viện chuẩn. Dữ liệu được dựng từ đúng bộ 14 tickets giả định; **mã chưa được thực thi trong bước biên soạn**, các `assert` dành cho người học tự chạy để kiểm tra.

```python
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
import pandas as pd

TZ = ZoneInfo("Asia/Ho_Chi_Minh")
CUTOFF = datetime(2026, 11, 17, 15, 0, tzinfo=TZ)
LIMIT_MIN = 480
CLOSED_DAYS = {date(2026, 11, 11)}  # ngày đóng cửa nội bộ GIẢ ĐỊNH
SHIFTS = [(time(9), time(12)), (time(13), time(18))]

def parse_at(s):
    if s is None:
        return None
    return datetime.strptime(
        s, "%Y-%m-%d %H:%M"
    ).replace(tzinfo=TZ)

ticket_rows = [
    # id, created, resolved, exclusion
    ("T01","2026-11-09 09:00","2026-11-09 10:30",None),
    ("T02","2026-11-09 11:30","2026-11-09 14:30",None),
    ("T03","2026-11-09 17:00","2026-11-10 10:00",None),
    ("T04","2026-11-09 10:00","2026-11-10 11:00",None),
    ("T05","2026-11-10 16:00","2026-11-12 10:00",None),
    ("T06","2026-11-12 09:00","2026-11-12 18:00",None),
    ("T07","2026-11-12 09:00","2026-11-13 11:00",None),
    ("T08","2026-11-13 16:00","2026-11-16 10:00",None),
    ("T09","2026-11-10 11:00","2026-11-12 11:00",None),
    ("T10","2026-11-09 15:00","2026-11-10 14:00",None),
    ("T11","2026-11-13 09:00","2026-11-16 18:00",None),
    ("T12","2026-11-10 09:00",None,None),
    ("T13","2026-11-09 09:05","2026-11-09 12:00",
     "duplicate_linked_to_T01"),
    ("T14","2026-11-10 10:00","2026-11-10 14:00",
     "out_of_scope"),
]
tickets = pd.DataFrame(
    ticket_rows,
    columns=["ticket_id","created","resolved","exclude"]
)
tickets["created_at"] = tickets["created"].map(parse_at)
tickets["resolved_at"] = tickets["resolved"].map(parse_at)

# Chỉ các khoảng waiting_customer đã hợp lệ theo policy.
pause_rows = [
    ("T07","2026-11-12 13:00","2026-11-13 10:00"),
    ("T09","2026-11-10 11:30","2026-11-10 12:30"),
    ("T10","2026-11-09 16:00","2026-11-09 17:00")
]
pauses = {t:[] for t in tickets["ticket_id"]}
for tid, a, b in pause_rows:
    pauses[tid].append((parse_at(a), parse_at(b)))

assert tickets["ticket_id"].is_unique
assert len(tickets) == 14
assert tickets["exclude"].notna().sum() == 2
assert tickets["resolved_at"].isna().sum() == 1
assert len(pauses["T07"]) == len(pauses["T09"]) == 1
```

**Caveat:** `exclude` phải đến từ **exclusion policy và audit log** chứ không gán dựa trên kết quả SLA. Mỗi pause trong hệ thống thật cần `event_id`, `reason_code`, `actor`, `effective_from/to`, `policy_version` và bằng chứng hợp lệ.

## 15. Python: giao ca làm việc và hợp nhất interval pause

Mỗi khoảng được xem là **nửa mở [start,end)**. Ta tính giao với hai ca trong mỗi ngày làm việc, sau đó trừ **union** các pause đã cắt theo thời gian sống của ticket.

```python
def business_minutes(start, end):
    if end < start:
        raise ValueError("end before start")
    seconds = 0.0
    day = start.date()
    while day <= end.date():
        if day.weekday() < 5 and day not in CLOSED_DAYS:
            for a_time, b_time in SHIFTS:
                a = datetime.combine(day, a_time, tzinfo=TZ)
                b = datetime.combine(day, b_time, tzinfo=TZ)
                lo, hi = max(start, a), min(end, b)
                if hi > lo:
                    seconds += (hi - lo).total_seconds()
        day += timedelta(days=1)
    # Timestamps học tập tròn phút. Production nên giữ seconds.
    return int(seconds / 60)

def union_pauses(spans, start, end):
    clipped = sorted(
        (max(a, start), min(b, end))
        for a, b in spans
        if b > a and a < end and b > start
    )
    merged = []
    for a, b in clipped:
        if a >= b:
            continue
        if merged and a <= merged[-1][1]:
            prev_a, prev_b = merged[-1]
            merged[-1] = (prev_a, max(prev_b, b))
        else:
            merged.append((a, b))
    return merged

def elapsed_sla(tid, created, resolved=None):
    stop = CUTOFF if resolved is None else min(CUTOFF, resolved)
    gross = business_minutes(created, stop)
    valid_pause = union_pauses(pauses[tid], created, stop)
    stopped = sum(business_minutes(a, b) for a, b in valid_pause)
    assert 0 <= stopped <= gross
    return gross, stopped, gross - stopped

assert business_minutes(
    parse_at("2026-11-09 11:30"),
    parse_at("2026-11-09 14:30")
) == 120
assert business_minutes(
    parse_at("2026-11-10 16:00"),
    parse_at("2026-11-12 10:00")
) == 180
assert business_minutes(
    parse_at("2026-11-13 16:00"),
    parse_at("2026-11-16 10:00")
) == 180
assert business_minutes(
    parse_at("2026-11-10 11:30"),
    parse_at("2026-11-10 12:30")
) == 30
# Hai pause overlapping là ví dụ RIÊNG:
d = date(2026, 11, 12)
def at(hour):
    return datetime.combine(d, time(hour), tzinfo=TZ)
overlap = union_pauses(
    [(at(13),at(17)),(at(16),at(18))], at(9), at(18)
)
assert sum(business_minutes(a,b) for a,b in overlap) == 300
```

**Không trừ pause wall-clock:** Trong T07, pause kéo dài từ trưa thứ Năm tới sáng thứ Sáu, nhưng chỉ **360 phút trùng ca làm việc**; không trừ tổng số phút thật của toàn khoảng chờ. Trong T09, pause 11:30–12:30 chỉ trừ **30 phút**.

**Không dùng hàm này nguyên xi cho ca qua nửa đêm, đa timezone hoặc lịch đổi version.** Hệ thống production cần mở rộng generator ca và calendar snapshot theo policy.

## 16. Python: đối soát từng ticket và tỷ lệ

```python
results = []
for row in tickets.itertuples(index=False):
    eligible = pd.isna(row.exclude)
    # Pandas có thể biểu diễn missing datetime thành NaT.
    solved = pd.notna(row.resolved_at) and row.resolved_at <= CUTOFF
    if not eligible:
        results.append({
            "ticket_id":row.ticket_id, "eligible":False,
            "resolved":solved, "gross":None, "paused":None,
            "elapsed":None, "met":None
        })
        continue
    end_dt = row.resolved_at if solved else None
    gross, paused, effective = elapsed_sla(
        row.ticket_id, row.created_at, end_dt
    )
    results.append({
        "ticket_id":row.ticket_id, "eligible":True,
        "resolved":solved, "gross":gross, "paused":paused,
        "elapsed":effective, "met":(
            bool(effective <= LIMIT_MIN) if solved else None
        )
    })

report = pd.DataFrame(results).set_index("ticket_id")
expected_gross = [
    90,120,120,540,180,480,600,180,480,420,960,2100
]
expected_paused = [
    0,0,0,0,0,0,360,0,30,60,0,0
]
assert report.loc[
    [f"T{k:02d}" for k in range(1,13)], "gross"
].tolist() == expected_gross
assert report.loc[
    [f"T{k:02d}" for k in range(1,13)], "paused"
].tolist() == expected_paused
assert report.loc["T07","elapsed"] == 240
assert report.loc["T09","elapsed"] == 450
assert report.loc["T10","elapsed"] == 360
assert report.loc["T12","elapsed"] == 2100

eligible = report.loc[report["eligible"]]
closed = eligible.loc[eligible["resolved"]]
still_open = eligible.loc[~eligible["resolved"]]
on_time = int(closed["met"].fillna(False).astype(int).sum())

assert len(eligible) == 12
assert len(closed) == 11
assert len(still_open) == 1
assert on_time == 9
assert round(100*on_time/len(closed),2) == 81.82
assert (still_open["elapsed"] > LIMIT_MIN).sum() == 1

# Mục 9 đã kiểm chứng mọi SLA deadline của 12 ticket
# đều trước cutoff. Với dataset khác phải tính due_at.
due_count = 12
assert 100 * on_time / due_count == 75.0

print(report)
print("Resolved-case %:", 100*on_time/len(closed))
print("Due-cohort %:", 100*on_time/due_count)
print("Excluded:", (~report["eligible"]).sum())
print("Open overdue:", (still_open["elapsed"] > LIMIT_MIN).sum())
```

**Chú ý cách xử lý pending:** Trong ví dụ, `due_count=12` đã được chứng minh từ bảng deadline ở mục 9. Với dữ liệu khác, **không** lấy tất cả eligible làm denominator khi ticket chưa tới deadline; cần trường `sla_due_at` thực sự được tính bằng lịch và khoảng pause. T12 có `elapsed=2100` là **elapsed đến cutoff**, không phải thời gian giải quyết đã hoàn tất.

## 17. R: tính giờ làm việc từ những khoảng ca riêng

Đây là một triển khai **base R** độc lập với Python, không cần package ngoài. Với lịch này có hai ca 09–12 và 13–18, đóng cửa Thứ Tư 11/11, không làm việc cuối tuần. `POSIXct` phải được tạo với timezone của lịch vận hành.

```r
tz <- "Asia/Ho_Chi_Minh"
parse_time <- function(x) {
  as.POSIXct(x, format="%Y-%m-%d %H:%M", tz=tz)
}
cutoff <- parse_time("2026-11-17 15:00")
closed_day <- as.Date("2026-11-11")

tickets <- data.frame(
  id = sprintf("T%02d", 1:14),
  created = parse_time(c(
    "2026-11-09 09:00","2026-11-09 11:30",
    "2026-11-09 17:00","2026-11-09 10:00",
    "2026-11-10 16:00","2026-11-12 09:00",
    "2026-11-12 09:00","2026-11-13 16:00",
    "2026-11-10 11:00","2026-11-09 15:00",
    "2026-11-13 09:00","2026-11-10 09:00",
    "2026-11-09 09:05","2026-11-10 10:00"
  )),
  resolved = parse_time(c(
    "2026-11-09 10:30","2026-11-09 14:30",
    "2026-11-10 10:00","2026-11-10 11:00",
    "2026-11-12 10:00","2026-11-12 18:00",
    "2026-11-13 11:00","2026-11-16 10:00",
    "2026-11-12 11:00","2026-11-10 14:00",
    "2026-11-16 18:00",NA_character_,
    "2026-11-09 12:00","2026-11-10 14:00"
  )),
  exclusion = c(
    rep(NA_character_, 12),
    "duplicate_linked_to_T01","out_of_scope"
  ),
  stringsAsFactors = FALSE
)

pause_intervals <- data.frame(
  id = c("T07","T09","T10"),
  start = parse_time(c(
    "2026-11-12 13:00",
    "2026-11-10 11:30",
    "2026-11-09 16:00"
  )),
  end = parse_time(c(
    "2026-11-13 10:00",
    "2026-11-10 12:30",
    "2026-11-09 17:00"
  )),
  stringsAsFactors = FALSE
)
stopifnot(
  nrow(tickets) == 14L, !anyDuplicated(tickets$id),
  sum(!is.na(tickets$exclusion)) == 2L,
  sum(is.na(tickets$resolved)) == 1L
)

# Một hàm overlap dùng thời lượng bằng phút, không làm tròn trước.
minutes_overlap <- function(a, b, c, d) {
  left <- max(a, c)
  right <- min(b, d)
  if (right <= left) return(0)
  as.numeric(difftime(right, left, units="mins"))
}

business_minutes <- function(a, b) {
  stopifnot(b >= a)
  days <- seq(as.Date(a, tz=tz), as.Date(b, tz=tz), by="day")
  total <- 0
  for (j in seq_along(days)) {
    day <- days[j]  # giữ class Date trong R for-loop
    midday <- as.POSIXct(paste(day, "12:00:00"), tz=tz)
    weekday <- as.POSIXlt(midday, tz=tz)$wday  # Sun=0, Sat=6
    if (weekday %in% c(0,6) || day == closed_day) next

    shifts <- list(c("09:00:00","12:00:00"),
                   c("13:00:00","18:00:00"))
    for (s in shifts) {
      shift_start <- as.POSIXct(paste(day, s[1]), tz=tz)
      shift_end <- as.POSIXct(paste(day, s[2]), tz=tz)
      total <- total + minutes_overlap(
        a, b, shift_start, shift_end
      )
    }
  }
  total
}

stopifnot(
  business_minutes(
    parse_time("2026-11-09 11:30"),
    parse_time("2026-11-09 14:30")
  ) == 120,
  business_minutes(
    parse_time("2026-11-10 16:00"),
    parse_time("2026-11-12 10:00")
  ) == 180
)
```

### 17.1. R: hợp nhất pause có giao nhau

**Quy tắc:** Trước khi trừ giờ dừng, phải cắt theo vòng đời ticket rồi hợp nhất các interval overlap. Đoạn sau trả về tổng business pause minutes trên những đoạn đã hợp nhất.

```r
paused_business_minutes <- function(ticket_id, ticket_start, ticket_end) {
  x <- pause_intervals[pause_intervals$id == ticket_id, ,
                       drop=FALSE]
  if (nrow(x) == 0L) return(0)

  fragments <- list()
  for (i in seq_len(nrow(x))) {
    a <- max(x$start[i], ticket_start)
    b <- min(x$end[i], ticket_end)
    if (b > a) {
      fragments[[length(fragments) + 1L]] <- list(a=a,b=b)
    }
  }
  if (length(fragments) == 0L) return(0)

  ord <- order(vapply(fragments, function(z) as.numeric(z$a), 0))
  fragments <- fragments[ord]
  merged <- list()
  for (segment in fragments) {
    k <- length(merged)
    if (k > 0L && segment$a <= merged[[k]]$b) {
      merged[[k]]$b <- max(merged[[k]]$b, segment$b)
    } else {
      merged[[k + 1L]] <- segment
    }
  }
  sum(vapply(
    merged,
    function(z) business_minutes(z$a, z$b),
    numeric(1)
  ))
}

results <- lapply(seq_len(nrow(tickets)), function(i) {
  ticket <- tickets[i, ]
  eligible <- is.na(ticket$exclusion)
  resolved <- !is.na(ticket$resolved) &&
    ticket$resolved <= cutoff
  if (!eligible) {
    return(data.frame(
      id=ticket$id, eligible=FALSE, resolved=resolved,
      gross=NA_real_, paused=NA_real_, elapsed=NA_real_,
      met=NA
    ))
  }
  stop <- if (resolved) ticket$resolved else cutoff
  gross <- business_minutes(ticket$created, stop)
  pause <- paused_business_minutes(ticket$id, ticket$created, stop)
  elapsed <- gross - pause
  stopifnot(elapsed >= 0)
  data.frame(
    id=ticket$id, eligible=TRUE, resolved=resolved,
    gross=gross, paused=pause, elapsed=elapsed,
    met=if (resolved) elapsed <= 480 else NA
  )
})
report <- do.call(rbind, results)

expected_gross <- c(
  90,120,120,540,180,480,600,180,480,420,960,2100
)
expected_pause <- c(
  0,0,0,0,0,0,360,0,30,60,0,0
)
stopifnot(
  identical(as.numeric(report$gross[1:12]), as.numeric(expected_gross)),
  identical(as.numeric(report$paused[1:12]), as.numeric(expected_pause))
)

eligible <- report[report$eligible, ]
closed <- eligible[eligible$resolved, ]
open <- eligible[!eligible$resolved, ]

met_count <- sum(closed$met)
stopifnot(
  nrow(eligible) == 12L,
  nrow(closed) == 11L,
  nrow(open) == 1L,
  met_count == 9L,
  isTRUE(all.equal(met_count / nrow(closed), 9/11)),
  open$elapsed[1] == 2100
)
cat("Resolved-case SLA:", 100*met_count / nrow(closed), "%\n")
cat("Due-cohort SLA (all 12 due):", 100*met_count/12, "%\n")
print(report)
```

**Trong dữ liệu thật**, không được đặt denominator due-cohort = 12 cố định; phải tính deadline theo lịch và pause, kiểm tra `due_at≤snapshot` rồi mới cộng. R code tập trung kiểm tra **đồng hồ SLA** của 14 ticket đã có bảng deadline thủ công; không mô phỏng mọi chính sách reopen/24×7.

## 18. SQL: quy trình hai tầng để không nhân giờ khi join

Mô hình dữ liệu production được khuyến nghị:

- `tickets_asof(ticket_id,created_at,resolved_at,calendar_id,calendar_version,sla_policy_id,exclusion_reason)`: một ticket canonical tại snapshot.
- `calendar_shift_intervals(calendar_id,shift_id,shift_start,shift_end,version)`: các khoảng thời gian **có ca thực**, đã loại weekends/holidays và không chồng nhau.
- `approved_pause_union(ticket_id,pause_interval_id,pause_start,pause_end,reason_code)`: **đã hợp nhất** các pause overlap và chỉ có reason hợp lệ theo policy; khoảng pause không chồng nhau trên cùng ticket.
- `sla_deadline_asof(ticket_id,due_at,policy_version,calculation_version)`: thời điểm đồng hồ tích lũy 480 phút **sau pause**, được máy tính deadline chuẩn tạo ra độc lập và lưu audit.

**Lý do tách bảng:** Nếu join thẳng raw ticket events × mỗi ca làm việc × pause rows, cùng một phút có thể bị lặp nhiều lần. Cần tổng hợp **gross business time** và **paused business time** riêng, sau đó mới join ở **grain một ticket**.

### 18.1. SQL tính gross business minutes và paused business minutes

```sql
-- PostgreSQL-style minh họa; các bảng trên là logical views.
WITH eligible AS (
    SELECT
        t.ticket_id, t.created_at,
        t.resolved_at, t.calendar_id, t.calendar_version,
        LEAST(
            COALESCE(t.resolved_at,
                TIMESTAMPTZ '2026-11-17 15:00:00+07'),
            TIMESTAMPTZ '2026-11-17 15:00:00+07'
        ) AS measure_end
    FROM tickets_asof AS t
    WHERE t.exclusion_reason IS NULL
      AND t.created_at >= TIMESTAMPTZ '2026-11-09 00:00:00+07'
      AND t.created_at < TIMESTAMPTZ '2026-11-14 00:00:00+07'
),
shift_overlaps AS (
    SELECT
        e.ticket_id,
        EXTRACT(EPOCH FROM (
            LEAST(e.measure_end, s.shift_end)
            - GREATEST(e.created_at, s.shift_start)
        )) / 60.0 AS active_minutes
    FROM eligible AS e
    JOIN calendar_shift_intervals AS s
      ON s.calendar_id = e.calendar_id
     AND s.version = e.calendar_version
     AND s.shift_start < e.measure_end
     AND s.shift_end > e.created_at
),
gross_by_ticket AS (
    SELECT ticket_id, SUM(active_minutes) AS gross_minutes
    FROM shift_overlaps
    GROUP BY ticket_id
),
pause_shift_overlaps AS (
    SELECT
        e.ticket_id,
        EXTRACT(EPOCH FROM (
            LEAST(e.measure_end, p.pause_end, s.shift_end)
            - GREATEST(e.created_at, p.pause_start, s.shift_start)
        )) / 60.0 AS paused_minutes
    FROM eligible AS e
    JOIN approved_pause_union AS p
      ON p.ticket_id = e.ticket_id
     AND p.reason_code = 'waiting_customer'
     AND p.pause_start < e.measure_end
     AND p.pause_end > e.created_at
    JOIN calendar_shift_intervals AS s
      ON s.calendar_id = e.calendar_id
     AND s.version = e.calendar_version
     AND s.shift_start < p.pause_end
     AND s.shift_end > p.pause_start
     AND s.shift_start < e.measure_end
     AND s.shift_end > e.created_at
     -- Đảm bảo triple-intersection thực sự có thời lượng dương:
     AND LEAST(e.measure_end, p.pause_end, s.shift_end)
       > GREATEST(e.created_at, p.pause_start, s.shift_start)
),
paused_by_ticket AS (
    SELECT ticket_id, SUM(paused_minutes) AS paused_minutes
    FROM pause_shift_overlaps
    GROUP BY ticket_id
)
SELECT
    e.ticket_id,
    e.resolved_at,
    COALESCE(g.gross_minutes, 0) AS gross_business_minutes,
    COALESCE(p.paused_minutes, 0) AS paused_business_minutes,
    COALESCE(g.gross_minutes, 0)
      - COALESCE(p.paused_minutes, 0) AS elapsed_sla_minutes
FROM eligible AS e
LEFT JOIN gross_by_ticket AS g ON g.ticket_id = e.ticket_id
LEFT JOIN paused_by_ticket AS p ON p.ticket_id = e.ticket_id
ORDER BY e.ticket_id;
```

**Ràng buộc quan trọng:** Kết quả đúng khi `calendar_shift_intervals` **không chồng nhau**, `approved_pause_union` đã **union** theo ticket và calendar/policy được lấy **đúng version as-of**. Nếu không, aggregate vẫn có thể double-count. `COALESCE(...,0)` chỉ hợp lệ sau kiểm tra **calendar đầy đủ**; thiếu shift vì ETL lỗi không phải 0 giờ làm việc.

### 18.2. SQL tính hai denominator: resolved và đã tới hạn

Giả sử từ bước trên đã tạo view `sla_evaluated_asof`: **một dòng trên mỗi eligible ticket**, có `created_at,resolved_at,elapsed_sla_minutes` và `sla_due_at` từ deadline engine **tính theo ca/pause có version**. Sử dụng snapshot `17/11/2026 15:00+07`.

```sql
-- PostgreSQL-style; due_at đã được tính theo business clock/pause.
WITH cohort AS (
    SELECT
        ticket_id, resolved_at, elapsed_sla_minutes, sla_due_at
    FROM sla_evaluated_asof
    WHERE created_at >= TIMESTAMPTZ '2026-11-09 00:00:00+07'
      AND created_at < TIMESTAMPTZ '2026-11-14 00:00:00+07'
      AND eligible = TRUE
),
stats AS (
    SELECT
        COUNT(*) AS eligible_count,
        COUNT(*) FILTER (
            WHERE resolved_at IS NOT NULL
              AND resolved_at <= TIMESTAMPTZ '2026-11-17 15:00:00+07'
        ) AS resolved_count,
        COUNT(*) FILTER (
            WHERE resolved_at IS NOT NULL
              AND resolved_at <= TIMESTAMPTZ '2026-11-17 15:00:00+07'
              AND elapsed_sla_minutes <= 480
        ) AS resolved_met_count,
        COUNT(*) FILTER (
            WHERE sla_due_at <= TIMESTAMPTZ '2026-11-17 15:00:00+07'
        ) AS due_count,
        COUNT(*) FILTER (
            WHERE sla_due_at <= TIMESTAMPTZ '2026-11-17 15:00:00+07'
              AND resolved_at IS NOT NULL
              AND resolved_at <= sla_due_at
        ) AS due_met_count,
        COUNT(*) FILTER (
            WHERE (resolved_at IS NULL OR
              resolved_at > TIMESTAMPTZ '2026-11-17 15:00:00+07')
              AND sla_due_at <= TIMESTAMPTZ '2026-11-17 15:00:00+07'
        ) AS open_overdue_count
    FROM cohort
)
SELECT
    eligible_count, resolved_count, resolved_met_count,
    due_count, due_met_count, open_overdue_count,
    100.0 * resolved_met_count / NULLIF(resolved_count, 0)
      AS resolved_case_sla_pct,
    100.0 * due_met_count / NULLIF(due_count, 0)
      AS due_cohort_sla_pct
FROM stats;
```

**Kỳ vọng:** `eligible_count=12`, `resolved_count=11`, `resolved_met_count=9`, `due_count=12`, `due_met_count=9`, `open_overdue_count=1`; kết quả `81,82%` và `75%`.

**Không dùng timestamp hiện tại làm cutoff của snapshot cũ**. View `sla_evaluated_asof` phải gắn đúng version và dữ liệu sự kiện **đã biết tới cutoff**, nếu không hậu kỳ có thể làm open ticket T12 bị đổi trạng thái mà không có nhãn restatement.

## 19. SQL QA: uniqueness, interval, pause và quyền loại trừ

```sql
-- Bản ghi canonical phải duy nhất theo ticket ID.
SELECT ticket_id, COUNT(*) AS n
FROM tickets_asof
GROUP BY ticket_id
HAVING COUNT(*) > 1;

-- Shift ID phải duy nhất trong một phiên bản lịch.
SELECT calendar_id, version, shift_id, COUNT(*) AS n
FROM calendar_shift_intervals
GROUP BY calendar_id, version, shift_id
HAVING COUNT(*) > 1;

-- Shift interval bị đảo ngược hoặc rỗng.
SELECT calendar_id, version, shift_id
FROM calendar_shift_intervals
WHERE shift_end <= shift_start;

-- Pause canonical bị đảo ngược hoặc thiếu reason.
SELECT ticket_id, pause_interval_id, reason_code
FROM approved_pause_union
WHERE pause_end <= pause_start
   OR reason_code IS NULL;

-- Pause intervals còn overlap trong một ticket?
SELECT a.ticket_id, a.pause_interval_id, b.pause_interval_id
FROM approved_pause_union AS a
JOIN approved_pause_union AS b
  ON a.ticket_id = b.ticket_id
 AND a.pause_interval_id < b.pause_interval_id
 AND a.pause_start < b.pause_end
 AND b.pause_start < a.pause_end;

-- Ticket đã resolved trước khi được tạo (bất thường).
SELECT ticket_id, created_at, resolved_at
FROM tickets_asof
WHERE resolved_at < created_at;
```

Cần kiểm tra thêm:
- **Shift overlaps** trong cùng `calendar_id/version`, kể cả ca giao nhau tại boundary.
- Pause có `approved` và `reason_code` nằm trong whitelist; `effective_at` có trước deadline khi policy yêu cầu?
- Exclusions có `reason` hợp lệ, link canonical cho duplicate, actor và audit?
- Events tới muộn, provider time drift, reordered status transitions, closed/reopened logs?
- **Một ticket một calendar_id và SLA policy version** tại thời điểm đúng; nếu escalation đổi calendar, phải định nghĩa cách chia clock.
- Bảo đảm elapsed = gross−paused **không âm**, pause ≤ gross, due_at nhất quán với threshold.
- Khi mẫu số là 0, tỷ lệ trả **N/A**, không tự gán đạt 0% hoặc 100%.

## 20. Cách đọc KPI để cải thiện vận hành mà không “game” chỉ số

Trong ví dụ, đội có thể đặt mục tiêu giả định **ít nhất 90%** ticket thuộc phạm vi đạt SLA. Kết quả đo là **75% due-cohort** (9/12). Đây chỉ là một **bộ giả lập nhỏ**, không đủ suy ra xu hướng dài hạn hay nguyên nhân quy trình. Tuy nhiên, các ticket cần xem xét là:

- **T04**: trượt **60 phút làm việc** và không có pause. Cần kiểm tra routing, triage, nhân sự, độ phức tạp sự cố.
- **T11**: sử dụng **960 phút = 16 giờ làm việc**, gấp đôi threshold; cần xem mức ưu tiên, escalation và backlog.
- **T12**: vẫn mở và đã dùng **2.100 phút SLA**; cần cơ chế cảnh báo **overdue ticket** và review nguồn lực.
- **T07**: đạt do **360 phút waiting_customer hợp lệ**. Cần kiểm tra lý do pause có thật, không yêu cầu “bớt pause cho đẹp”.
- **T13/T14**: giữ bằng chứng duplicate/out-of-scope, theo dõi tỷ lệ excluded **2/14**.

### 20.1. Phân nhóm KPI có thể tạo insight, nhưng đừng trung bình tỷ lệ tùy tiện

**Ví dụ độc lập**, không cộng vào bộ 14 tickets: Đội A giải quyết đúng SLA **8/10 = 80%**, đội B đúng **1/1 = 100%**.

- **Micro/weighted pooled rate:** `(8+1)/(10+1)=9/11≈81,82\%`.
- **Macro mean of two team rates:** `(80\%+100\%)/2=90\%`.

Hai phép tính trả lời **hai câu hỏi khác nhau**. Nếu đánh giá tỷ lệ trên **mỗi ticket**, dùng pooled numerator/denominator, không dùng trung bình không trọng số của team rates, đặc biệt khi sample sizes khác nhau.

Nếu chia theo **severity, loại ticket, kênh, assignee hoặc giờ tạo**, kiểm tra target và calendar phù hợp, cùng mốc snapshot. Chênh lệch SLA theo phân khúc có thể do **case mix/capacity** chứ không chắc do người xử lý.

### 20.2. Cảnh báo dựa trên aging, không đợi cuối tuần

Một dashboard hành động có thể hiển thị:
- `elapsed_sla_minutes` đến hiện tại;
- `remaining_sla_minutes = max(0,480-elapsed)`;
- `is_paused_now` và lý do;
- `due_at` đã tính bằng lịch và pause;
- `ticket_open_overdue`;
- `ticket_age_business_minutes`;
- reopen rate, exclusion share, ticket arrival volume, backlog.

Để **cảnh báo gần hạn**, cần kiểm tra clock khi pause/resume và calendar updates; không dùng `due_at` cũ nếu trạng thái chờ khách đổi hợp lệ.

### 20.3. Không tự suy ra nguyên nhân nhân quả từ KPI

Khi SLA rate cải thiện, có thể do tăng nhân sự, giảm lượng ticket, đổi priority mix, tăng exclusions, đổi calendar, nâng chất lượng quy trình hoặc thay pause rule. Phân tích khám phá cần nhìn **volume, denominator, lag, holidays, pause mix và backlog**; muốn kết luận can thiệp tạo hiệu quả phải có thiết kế đánh giá phù hợp.

## 21. Chính sách dữ liệu đến muộn và version metric

Giả sử transition `waiting_customer` có `effective_at=12/11\ 13{:}00` nhưng chỉ `ingested_at=18/11`, sau snapshot của bài. Hai hình thức báo cáo:

1. **As-known-at-cutoff**: chỉ dùng events đã được xác nhận/ingest trước `17/11\ 15{:}00`. Khi đó nếu pause chưa có, T07 có thể bị báo trượt trong bản phát hành ban đầu; cần ghi **data completeness**.
2. **Restated-by-event-time**: sau khi ingest và kiểm chứng pause, tái tính về đúng hiệu lực nghiệp vụ 12/11, phát hành **bản restated** với version và lý do thay đổi, không giả đó là điều dashboard đã biết ngày 17/11.

Trong **bộ 14 ticket chính**, mọi pause đã được giả định **có trong log và được phê duyệt trước cutoff**, nên bảng chính đúng ngay tại snapshot.

Cần lưu `snapshot_as_of`, `source_ingested_watermark`, `calendar_version`, `sla_policy_version`, `event_reconciliation_version`. Nếu thiếu trạng thái resolved hoặc pause vì ETL lỗi, không tự kết luận “không resolved” hoặc “không có pause”: kiểm tra completeness trước.

## 22. Mẫu kết quả báo cáo cho người ra quyết định

Một mẫu báo cáo đọc được độc lập:

> “Với các ticket tạo **09–13/11/2026** và dữ liệu chốt **17/11/2026 15:00 +07**, lịch hỗ trợ giả định là **thứ Hai–Sáu 09:00–12:00, 13:00–18:00**, đóng cửa nội bộ ngày 11/11. Trong **14 tickets**, có **2 loại trừ hợp lệ** (một duplicate, một ngoài phạm vi), để lại **12 eligible**. Có **11 ticket đã giải quyết**, trong đó **9 đạt ngưỡng 480 phút business time sau khi trừ waiting_customer**, tương ứng **81,82% closed-case SLA**. Tất cả **12 ticket đã tới deadline**, nhưng **T12 vẫn mở quá hạn**, nên **due-cohort SLA là 9/12 = 75%**, cùng 2 resolved late. Việc không trừ pause làm closed-case rate giảm còn **8/11 = 72,73%**. Cần kiểm tra T04, T11, T12 và theo dõi backlog, pause/exclusion audit; không so trực tiếp hai SLA rates khác denominator hoặc coi một tuần giả định là bằng chứng dài hạn.”

### 22.1. Bảng scorecard đề xuất

| KPI và định nghĩa | Giá trị ví dụ |
|---|---:|
| Tickets tạo trong cohort | **14** |
| Excluded | **2** |
| Eligible | **12** |
| Eligible resolved | **11** |
| Eligible resolved on-time | **9** |
| Eligible resolved late | **2** |
| Eligible open overdue | **1** |
| Resolved-case SLA | **9/11 = 81,82%** |
| Due-cohort SLA | **9/12 = 75%** |
| Exclusion share | **2/14 = 14,29%** |
| Longest open overdue (elapsed tới cutoff) | **2.100 business minutes** |

Scorecard phải ghi **cohort, rule, snapshot, timezone, calendar version**, không chỉ ghi một phần trăm.

## 23. Checklist nghiệm thu SLA trước khi báo cáo

### 23.1. Tính đúng đồng hồ

1. **Đúng calendar:** lịch Mon–Fri, 09–12/13–18, nghỉ 11/11 giả định, timezone và policy version?
2. **Ranh giới:** Các khoảng `[start,end)`; nghỉ trưa, weekend, holidays không tính?
3. **Start:** `created_at` canonical không phải ngày assign/first staff view?
4. **End:** `resolved_at` được chọn theo first/final-resolution policy?
5. **Open:** `resolved_at` null thì chỉ đo age tới cutoff, không gọi resolution duration?
6. **Precision:** Với timestamps có giây, so chính xác với 480 phút, không floor/round làm sai?
7. **Pause eligibility:** Chỉ `waiting_customer` hợp lệ và có log/approval?
8. **Pause overlap:** Hợp nhất những đoạn dừng trùng trước khi trừ?
9. **Pause intersection:** Chỉ trừ phần pause nằm trong giờ làm việc và vòng đời ticket?
10. **Calendar coverage:** Lịch được xác nhận đầy đủ, không coi missing shift data là 0 giờ?

### 23.2. Tính đúng tập ticket

11. **Grain:** một `ticket_id` canonical; duplicate link T13→T01 giữ nguyên ticket gốc?
12. **Exclusion:** T13 duplicate và T14 out-of-scope được ghi lý do/trạng thái/hồ sơ audit?
13. **Reopen:** Có policy xử lý reopen, loop và giải quyết cuối cùng?
14. **Eligible count:** 14 raw −2 excluded =12 eligible?
15. **Resolved count:** 11, trong đó 9 đạt và 2 trượt?
16. **Open overdue:** T12 vẫn open, `elapsed=2100`, đã tới deadline?
17. **Maturity:** Có ticket chưa đến hạn nào cần tách not-yet-due không?
18. **Metric name:** KPI đóng ca `9/11` khác due-cohort `9/12`?
19. **Period:** Cohort theo `created_at`, `due_at` hay `resolved_at`?
20. **Due time:** `sla_due_at` theo clock có pause, không dùng `created_at+8\ hours wall-clock`?

### 23.3. Giới hạn diễn giải và vận hành

21. **Version:** Lịch, SLA policy, exclusion taxonomy và status events có thay đổi giữa hai kỳ?
22. **As-of:** Dữ liệu late-arriving và restatement được gắn phiên bản?
23. **Guardrails:** Open backlog, reopen rate, CSAT, case mix, volume và exclusion share được xem cùng SLA?
24. **Small sample:** Chỉ 12 eligible trong ví dụ, không đủ để suy xu hướng dài hạn?
25. **Actionability:** Có phân tích root cause T04,T11,T12 trước khi đề xuất thay người, nâng ưu tiên hay tăng ca không?

**Một KPI tốt** không chỉ “đạt bao nhiêu phần trăm” mà còn trả lời **đã đo trên ai, trong lịch nào, theo trạng thái nào, chốt vào ngày nào, loại ra ai và vì sao**.

## 24. Bài tập thực hành

Các câu 1–20 và 23–24 dùng **chính bộ 14 ticket ở mục 5**, lịch SLA giả định 09–12/13–18 thứ Hai–Sáu, 11/11 đóng cửa, threshold **480 phút business**, cutoff **17/11 15:00 +07**. Nếu nói **“ví dụ độc lập”** thì không cộng vào 14 ticket.

**Bài 1 — Business hours.** Tổng giờ làm việc trong ngày bình thường là bao nhiêu? Giờ nghỉ trưa có tính không?

**Bài 2 — Vì sao không lấy wall-clock?** T03 đi từ 09/11 17:00 tới 10/11 10:00. Wall-clock và business-clock là bao nhiêu?

**Bài 3 — Nửa mở.** Vì sao dùng `[09{:}00,12{:}00)` và `[13{:}00,18{:}00)` thay vì cộng tất cả thời điểm biên hai lần?

**Bài 4 — T02.** Tính thời gian SLA từ 09/11 11:30 tới 14:30 và so với wall-clock.

**Bài 5 — T04.** Tính gross business minutes và cho biết T04 trượt bao nhiêu phút; deadline là lúc nào?

**Bài 6 — Ngày đóng cửa.** T05 từ 10/11 16:00 tới 12/11 10:00 dùng bao nhiêu phút? Vì sao không trừ ngày 11/11 thêm một lần như pause?

**Bài 7 — Ranh giới.** T06 dùng đúng bao nhiêu phút? Vì sao đạt?

**Bài 8 — T07: tạm dừng xuyên ngày.** Tính `B,Q,E` của T07. Nếu quên pause thì phân loại thay đổi thế nào?

**Bài 9 — T09: pause xuyên nghỉ trưa.** Trong pause 11:30–12:30, bao nhiêu phút được trừ SLA? T09 còn bao nhiêu phút SLA?

**Bài 10 — T10.** Tính tổng business minutes trước pause, phần pause và thời gian thực tính.

**Bài 11 — T08.** Ticket từ Thứ Sáu 16:00 tới Thứ Hai 10:00 có bao nhiêu phút SLA, vì sao không đếm cuối tuần?

**Bài 12 — T11.** Tính elapsed SLA của T11 và xác định deadline đầu tiên sau khi tích lũy 480 phút.

**Bài 13 — T12.** Tính business minutes từ 10/11 09:00 tới cutoff 17/11 15:00; ticket này có phải resolved late không?

**Bài 14 — Exclusion.** Vì sao T13/T14 bị loại mà T04, T11, T12 không thể bị loại chỉ vì khó xử lý?

**Bài 15 — Closed-case rate.** Tính số eligible resolved, số đạt, số trượt và resolved-case SLA.

**Bài 16 — Due-cohort rate.** Vì sao denominator là 12? Tính due-cohort SLA, số resolved late và open overdue.

**Bài 17 — Không trừ pause.** Closed-case rate là bao nhiêu nếu vẫn tính business clock nhưng quên hết pause hợp lệ?

**Bài 18 — Wall-clock.** Nếu sai quy tắc bằng cách dùng 8 giờ liên tục, trong 11 ticket resolved có bao nhiêu đạt?

**Bài 19 — Deadline với pause.** Deadline SLA của T07 và T09 là lúc nào? Chúng khác deadline khi không pause ra sao?

**Bài 20 — Chuẩn hóa cohort.** Nêu khác biệt giữa created-date cohort, resolved-date cohort và due-date cohort; khi nào không nên so các tỷ lệ trực tiếp?

**Bài 21 — Union pause (ví dụ độc lập).** Cùng ticket pause 13:00–17:00 và 16:00–18:00 trong một ngày có ca 13–18. Trừ mấy giờ? Tại sao không trừ 6 giờ?

**Bài 22 — Chưa tới hạn (ví dụ độc lập).** Ticket mở 17:50, cutoff 18:00 cùng ngày, threshold 8 giờ business. Có được coi open breach ngay không? Nêu nhóm báo cáo.

**Bài 23 — Data QA.** Nêu ít nhất sáu kiểm tra với event IDs, timezone, calendar version, pause overlap, exclusions, open tickets và reopened tickets trước khi báo cáo.

**Bài 24 — Báo cáo cho quản lý.** Viết 5–7 câu trình bày cohort, lịch, kết quả closed-case và due-cohort, excluded, open overdue và một kế hoạch kiểm tra vận hành, không tuyên bố nguyên nhân nhân quả.

## 25. Đáp án và tự đối chiếu

1. Mỗi ngày có **3 giờ sáng + 5 giờ chiều = 8 giờ = 480 phút**. Nghỉ trưa 12–13 **không tính**.
2. T03 có **17 giờ wall-clock**, nhưng chỉ **60 phút Mon17–18 +60 phút Tue09–10 =120 phút business**.
3. Khoảng nửa mở xác định duy nhất phần thời gian thuộc ca, không đếm chạm ranh giới hai lần; độ dài của một điểm thời gian riêng lẻ là 0.
4. T02 `B=30+90=\boxed{120}` phút, trong khi wall-clock 11:30→14:30 là **180 phút**.
5. T04 `B=120+300+120=\boxed{540}`; vượt threshold **60 phút**. Deadline **10/11 10:00**, resolved 11:00.
6. T05 `120+0+60=\boxed{180}` phút. Ngày 11/11 đã **không nằm trong lịch làm việc**, nên trừ tiếp 480 pause là double subtraction.
7. T06 `B=\boxed{480}` phút, **đạt** vì policy `E\le480`; không dùng `<480`.
8. T07 `B=600,Q=360,E=240`; **đạt**. Quên pause → `E=600`, bị ghi trượt sai.
9. Pause 11:30–12:30 chỉ giao ca **11:30–12:00 =30 phút**. T09 `B=480,E=450` phút.
10. T10 `B=420`, pause Mon16–17 `Q=60`, elapsed `E=\boxed{360}` phút.
11. T08 `120` phút Fri16–18 + `60` phút Mon09–10 = **180 phút**; cuối tuần không có ca.
12. T11 Fri một ngày **480** + Mon một ngày **480** = **960 phút**, trượt; deadline **13/11 18:00**.
13. T12 đã dùng **2.100 phút SLA tới cutoff**, **chưa resolved**; đúng nhãn là **open overdue**, không phải “resolved late”.
14. T13 duplicate có link về T01; T14 ngoài phạm vi theo taxonomy **chốt trước**. T04/T11/T12 là eligible và vi phạm/đang mở, không được loại hồi tố để nâng phần trăm.
15. Eligible **12**, resolved **11**, đạt **9**, trượt **2**; `9/11\approx\boxed{81{,}82\%}`.
16. Cả 12 deadline đều đã qua trước cutoff; **9 resolved on time, 2 resolved late, 1 open overdue**. `9/12=\boxed{75\%}`.
17. T07 đổi từ đạt sang trượt khi quên pause; closed-case còn `8/11\approx\boxed{72{,}73\%}`.
18. Chỉ T01 và T02 có elapsed wall-clock ≤ 8 giờ; `2/11\approx\boxed{18{,}18\%}`. Đây không phải metric contract của ví dụ.
19. T07 deadline có pause **13/11 16:00**, còn nếu không pause là **12/11 18:00**. T09 deadline có pause **12/11 11:30**, không pause **12/11 11:00**. Cần cộng đúng thời gian pause **trong ca**, không cộng toàn bộ wall-clock pause.
20. Created cohort theo `created_at`, resolved cohort theo `resolved_at`, due cohort theo `sla_due_at`. Chúng có thể bao gồm các ticket khác nhau và trạng thái maturity khác, không được so như cùng denominator.
21. Union của `[13{:}00,17{:}00)` và `[16{:}00,18{:}00)` là `[13{:}00,18{:}00)` dài **5 giờ = 300 phút**, không phải 6 giờ.
22. Chỉ có **10 phút business elapsed**, chưa tới deadline **480 phút**, nên **not-yet-due/open pending**, không phải breach.
23. Ví dụ: unique ticket IDs; raw event IDs idempotent; offset-aware timestamps; đủ shift/holiday calendar đúng version; pause reason whitelist; pause intervals union; exclusion reasons có link/audit; no negative elapsed; state as-of; reopen policy; due_at QA; late ingestion, missing log và denominator maturity.
24. Bản đạt nêu ticket tạo **09–13/11**, cutoff **17/11 15:00+07**, giờ Mon–Fri 09–12/13–18 và đóng cửa nội bộ 11/11; **14 raw, 2 excluded, 12 eligible**, **11 resolved, 9 đạt**, closed-case **81,82%**, due-cohort **75%** vì **T12 open overdue**. Khuyến nghị kiểm tra T04,T11,T12, theo dõi backlog/exclusion/pause và không coi thay đổi mẫu số là tác động nhân quả.

## 26. Ghi nhớ

- **SLA theo giờ làm việc** là độ dài giao giữa vòng đời ticket với **lịch làm việc có hiệu lực**, không phải phép trừ trực tiếp `resolved_at-created_at`.
- Với pause hợp lệ, `ElapsedSLA=BusinessMinutes(ticket)-BusinessMinutes(union(eligible pauses)\cap ticket)`. Chỉ trừ **phần pause trong ca**, tránh double-count khi pause overlap, weekend/holiday hoặc giờ nghỉ trưa.
- Ngưỡng ví dụ **8 giờ =480 phút** được **đạt khi `E\le480`**, nên T06 đúng ranh giới vẫn đạt. Đừng thay ngưỡng, calendar, exclusion policy sau khi đã nhìn kết quả.
- Bộ giả định gồm **14 tickets**, 2 excluded, **12 eligible**, **11 resolved**, **9 đạt**, **2 resolved late**, **1 open overdue**. T12 có **2.100 phút business đến cutoff**, không phải duration của ticket đã giải quyết.
- **Closed-case SLA =9/11≈81,82%**, trong khi **due-cohort SLA =9/12=75%** vì tính open overdue. Cả hai hợp lệ cho câu hỏi riêng, **không được đổi denominator mà giữ nguyên tên metric**.
- T07 có **600 phút business gross, 360 phút pause hợp lệ, 240 phút SLA thực tính**. Quên pause khiến closed-case rate giảm sai xuống **8/11≈72,73%**.
- Thực hành với **ticket canonical, lịch versioned, trạng thái/pauses có audit, đúng timezone, snapshot as-of và data completeness**; không lấy exclusion để che ticket trượt.
- Một KPI vận hành chỉ hỗ trợ quyết định khi được đọc cùng **backlog, open overdue, case mix, reopen, chất lượng trải nghiệm, exclusions và độ bất định** — không chỉ một tỷ lệ phần trăm.






