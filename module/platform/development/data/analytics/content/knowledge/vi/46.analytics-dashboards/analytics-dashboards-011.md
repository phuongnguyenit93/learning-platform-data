# Quản lý thay đổi chỉ số và trách nhiệm bảo trì

Một nhóm sản phẩm mở dashboard vào sáng thứ Tư và thấy tỷ lệ xác nhận đơn “tăng từ 69,5% lên 81,6%”. Con số có vẻ rất tốt. Nhưng khi kiểm phần định nghĩa, analyst phát hiện tuần trước dashboard tính **xác nhận trong 24 giờ**, còn tuần này hệ thống đã chuyển sang **xác nhận trong 48 giờ**. Không có bằng chứng nào cho thấy quá trình kinh doanh đột nhiên cải thiện 12,1 điểm phần trăm; thay vào đó, nhóm đã nối **hai chỉ số khác nghĩa** như một chuỗi liên tục.

Ai đã đề xuất đổi công thức? Ai duyệt định nghĩa mới? Ai kiểm tác động lên cảnh báo, báo cáo, tài liệu, mục tiêu? Ai chịu trách nhiệm nếu công cụ dừng cập nhật hoặc một dashboard cũ vẫn hiển thị định nghĩa sai? Đây không chỉ là câu hỏi kỹ thuật. Một dashboard chỉ đáng tin khi mọi thay đổi có **chủ sở hữu, đánh giá tác động, kế hoạch triển khai, khả năng kiểm lại và trách nhiệm bảo trì sau khi công bố**.

Bài **“Quản lý thay đổi chỉ số và trách nhiệm bảo trì”** thuộc chương **Dashboard phân tích** của học phần **DATA_ANALYTICS**. Trong học phần, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Bài này tập trung vào **quản trị vòng đời metric và dashboard**: từ lần đề nghị thay đổi, đánh giá dữ liệu, migration, truyền thông, giám sát đến việc ngừng sử dụng một báo cáo lỗi thời.

**Tất cả KPI, số booking, thời gian, mốc ngưỡng, tên vai trò, mã dashboard và quy trình trong bài là ví dụ hư cấu để học tập, không phải dữ liệu thật, quy định phê duyệt hay chính sách nội bộ của Rental App.** Case chính dùng hai cohort tuần bắt đầu **02/11/2026** và **09/11/2026**, đơn vị là **booking starts duy nhất**, cùng hai cửa sổ xác nhận **24 giờ/48 giờ**. Một tình huống sửa lỗi trùng dữ liệu được tách riêng; không cộng chồng lỗi giả định vào các bảng chuẩn.

Thông điệp then chốt: **số liệu thay đổi** không đồng nghĩa **hiện tượng kinh doanh thay đổi**. Mỗi sự khác biệt trên dashboard có thể đến từ hành vi thực, định nghĩa chỉ số, thuật toán tính, dữ liệu nguồn, filter, timezone, refresh, quyền truy cập hoặc lỗi hiển thị. Muốn hành động đúng, phải biết sự thay đổi nằm ở lớp nào và ai chịu trách nhiệm xác minh.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt thay đổi **giá trị metric**, **định nghĩa metric**, **dữ liệu lịch sử**, **thiết kế dashboard**, **quy tắc cảnh báo** và **quyền truy cập**.
2. Giải thích tại sao một metric phải có **business owner**, **data steward**, **technical owner** và **downstream consumers**.
3. Viết **metric contract** gồm numerator, denominator, grain, thời gian, điều kiện hợp lệ, version và điều kiện hoàn thiện dữ liệu.
4. Phân loại **breaking semantic change**, **nonbreaking presentation change**, **data correction/backfill** và **operational incident**.
5. Lập kế hoạch phiên bản khi đổi từ xác nhận trong 24 giờ sang 48 giờ.
6. Tính tỷ lệ theo từng phiên bản và chứng minh việc nối hai phiên bản gây **comparison bias**.
7. Đối soát **sum numerator/sum denominator** thay vì lấy trung bình tỷ lệ nhóm.
8. Phân biệt tăng trưởng thực với bước nhảy nhân tạo do đổi định nghĩa.
9. Chẩn đoán ảnh hưởng của lỗi duplicate ingestion và tại sao phải restate lịch sử.
10. Tạo **impact map** từ source → transform → semantic metric → dashboard/alert/report/export.
11. Phân biệt **trách nhiệm ra quyết định**, **trách nhiệm thực thi**, **tham vấn** và **nhận thông tin** qua RACI.
12. Xác định một người **Accountable** cho từng quyết định phê duyệt.
13. Tổ chức **change request**, preflight, UAT, dual-run, canary release và rollback.
14. Định nghĩa các **quality gates** để một chỉ số mới được công bố.
15. Xử lý historical comparisons bằng backfill/recompute, parallel series hoặc đánh dấu structural break.
16. Quản lý cảnh báo khi metric mới thay đổi thang đo, base rate hoặc threshold.
17. Xây dựng **data freshness SLO**, source watermark và chế độ degraded khi nguồn không cập nhật.
18. Đo error budget và biết khi nào cần ưu tiên khắc phục thay vì thêm tính năng.
19. Phân biệt incident xử lý tức thời với problem management và thay đổi có kế hoạch.
20. Thực hiện **post-release monitoring** theo trách nhiệm, có criteria rollback và communication.
21. Quản trị dashboard inventory, review chu kỳ, nhận diện owner mất liên hệ, dashboard không còn giá trị.
22. Ngừng sử dụng/deprecate dashboard an toàn mà không làm hỏng quy trình dựa vào export hoặc API.
23. Giữ lineage, audit trail, data privacy và least-privilege access sau mọi migration.
24. Dùng SQL/pandas/NumPy làm ví dụ tái lập phép tính metric version, drift, data correction và kiểm dữ liệu.
25. Viết một **change record** tách quyết định, chứng cứ, giới hạn, người duyệt, điều kiện rollback và thông báo.
26. Hoàn thành bài tập, lời giải riêng và checklist bàn giao công tác bảo trì.

## 2. Vòng đời dashboard là một sản phẩm, không phải một file

Một dashboard điển hình có vòng đời:

~~~mermaid
flowchart TD
    A["Đề xuất câu hỏi kinh doanh"] --> B["Metric contract & ownership"]
    B --> C["Kiểm dữ liệu và thiết kế"]
    C --> D["Phát hành có kiểm soát"]
    D --> E["Vận hành / giám sát"]
    E --> F{"Có thay đổi?"}
    F -->|"Có"| G["Impact assessment & change request"]
    G --> B
    F -->|"Không"| H{"Còn giá trị và owner?"}
    H -->|"Có"| E
    H -->|"Không"| I["Deprecation / archive"]
~~~

Nếu một dashboard được phát hành rồi **không có owner và không có lịch review**, nó vẫn có thể hiển thị những con số đẹp ngay cả khi định nghĩa KPI đã lỗi thời, upstream schema đổi hoặc nguồn ngừng cập nhật.

Quản lý vòng đời gồm ít nhất bốn đối tượng **khác nhau nhưng phụ thuộc**:

| Đối tượng | Ví dụ | Ai cần quản trị |
|---|---|---|
| **Business metric** | Confirmation-within-24h rate | Business KPI owner, data steward |
| **Data asset/model** | Canonical booking starts, transformation | Data engineering, analytics engineering |
| **Dashboard artifact** | Executive KPI scorecard | Dashboard owner và người sử dụng chính |
| **Operational rule** | Cảnh báo rate dưới target | Rule owner, on-call, approver |

Nếu metric đã được sửa nhưng quy tắc alert vẫn đọc tên cũ, thay đổi **chưa hoàn tất**. Nếu dashboard được nghỉ hưu nhưng một báo cáo tự động tiếp tục trích xuất từ API cũ, hệ thống vẫn có **downstream dependency**.

## 3. Phân biệt sáu loại thay đổi

### 3.1. Thay đổi giá trị nhưng không thay định nghĩa

Ví dụ confirmation rate của cùng metric v1 đi từ 69,5% lên 71% theo hai cohort. Đây có thể là **biến động quan sát** do hành vi, mix, thời gian hoặc ngẫu nhiên. Không tự là thay đổi phần mềm.

### 3.2. Thay đổi định nghĩa metric

Ví dụ từ “confirmed trong 24 giờ” thành “confirmed trong 48 giờ”. Cửa sổ đo khác ⇒ numerator khác, dù cùng booking population và dữ liệu nguồn. Đây là **semantic change** cần version mới và hướng dẫn so sánh.

### 3.3. Sửa lỗi dữ liệu nhưng giữ định nghĩa

Ví dụ ingestion nhân bản 20 booking starts trong một kỳ. Sau dedup, cùng KPI v1 được **tính lại đúng**. Đây là **data correction/restatement**, không phải tạo một chỉ số kinh doanh mới. Phải lưu correction event và giải thích khác biệt trước/sau sửa.

### 3.4. Thay đổi giao diện

Ví dụ đổi vị trí chart, thêm nhãn timezone, làm rõ tooltip nhưng công thức/tập dữ liệu không đổi. Có thể là **presentation change**; cần QA khả năng đọc, quyền truy cập và ảnh hưởng interaction, nhưng không nhất thiết đổi metric semantic version.

### 3.5. Thay đổi quy tắc vận hành

Ví dụ alert rule chuyển từ “khi rate dưới 70%” sang “khi rate dưới 80%”. Đây là **threshold/policy change** và cần owner phê duyệt, đặc biệt nếu thay đổi số cảnh báo và người trực. Không thể coi là chỉnh màu.

### 3.6. Thay đổi quyền hoặc nguồn

Ví dụ một trường chứa dữ liệu nhạy cảm được bỏ khỏi drill-down; hoặc hệ thống đổi canonical event source. Ngay cả khi KPI hiển thị không đổi, phải đánh giá **RLS, privacy, data quality, schema/lineage, export và backfill**.

| Loại thay đổi | Ví dụ | Hành động governance chính |
|---|---|---|
| Giá trị mới cùng định nghĩa | v1 tuần2 khác tuần1 | Giải thích và theo dõi |
| Semantic break | 24h → 48h | Version, dual-run, backfill/structural break |
| Data correction | Bỏ duplicates | Audit, restatement, downstream refresh |
| Presentation | Thêm nhãn và accessibility | UI regression, communication khi cần |
| Threshold | Alert 70% → 80% | Rule approval, noise/capacity test |
| Source/access | Schema, RLS, source migration | Dependency/security/data QA |

**Sai lầm:** dùng một field `updated_at` để che mọi loại thay đổi. Người dùng cần biết **thay cái gì, vì sao, tác động đến số nào và cần hành động gì**.

## 4. Hợp đồng chỉ số là thứ phải được bảo trì trước tiên

Trong case hư cấu, hai hợp đồng khác nhau:

| Thuộc tính | **v1 — 24 giờ** | **v2 — 48 giờ** |
|---|---|---|
| Tên kỹ thuật | `booking_confirmation_24h_rate_v1` | `booking_confirmation_48h_rate_v2` |
| Câu hỏi | Tỷ lệ starts confirmed trong 24h? | Tỷ lệ starts confirmed trong 48h? |
| Denominator | Unique eligible booking starts theo cohort week | **Cùng denominator** |
| Numerator | Starts có first valid confirm ≤24h | Starts có first valid confirm ≤48h |
| Time origin | Booking started at | **Cùng time origin** |
| Cohort timezone | Asia/Ho_Chi_Minh | Asia/Ho_Chi_Minh |
| Eligibility | Hợp lệ tại thời điểm start | Không đổi trong case |
| Maturity | Start đủ 24h + watermark | Start đủ 48h + watermark |
| Aggregation | SUM(confirmed24h)/SUM(starts) | SUM(confirmed48h)/SUM(starts) |
| Owner | Business+Data | Business+Data |
| So sánh trực tiếp với v1? | Theo cùng v1 qua tuần | **Không** — khác cửa sổ |
| Mốc áp dụng UI | Khi chưa migration | Sau phê duyệt/migration |

Với timestamp có timezone, quy ước biên trong bài là **confirmed từ thời điểm start đến và bao gồm đúng 24h/48h**. Nếu một sản phẩm dùng `<` thay vì `<=`, phải ghi và kiểm dữ liệu ở ranh giới. Nếu event “confirmed” về muộn, thời điểm được dùng là **business event time có provenance**, không tự dùng processing time.

### 4.1. Tại sao cần grain?

Một booking có thể tạo nhiều event “started” do retry, nhiều trạng thái confirmed hoặc nhiều lần cập nhật. Nếu đếm event rows thay vì unique booking starts, metric sẽ sai ngay cả khi công thức rate đúng. Contract phải chỉ rõ **một `booking_id` hợp lệ trong cohort** được đếm một lần.

Trong dữ liệu thật, quan hệ booking/user/session có thể là một–nhiều. Vì vậy **“rate trên booking starts” không phải “tỷ lệ khách hàng được xác nhận”**. Hai phiên bản trong bài chỉ cùng denominator để minh họa tác động riêng của cửa sổ thời gian.

### 4.2. NULL/zero/canceled/reopened

Contract cần quy định:

- Denominator=0 ⇒ rate không xác định, hiển thị **N/A**, không phải 0%.
- Booking bị hủy trước confirmation có được tính denominator hay không?
- Confirmation sau cancellation có hợp lệ không?
- Booking được tạo lại với ID mới có đếm hai starts?
- Có loại test/bot/internal accounts không?
- First valid confirmation event có cần dedup?
- Lùi/hủy confirmation sau đó có tác động retroactive?
- Dữ liệu nguồn chưa về ⇒ missing, không được biến thành numerator0.
- Booking đang trong cửa sổ 48h ⇒ chưa mature, không so với 24h đã chốt.

**Một semantic change không chỉ là đổi số 24 thành 48 trong SQL**; nó có thể thay đổi maturity, alert logic, target, report history và đánh giá business outcome.

## 5. Case gốc: hai tuần đã đủ maturity, hai vùng

Tất cả số dưới đây **tự dựng để tính tay**. Nguồn giả định đã dedup và đáp ứng lineage; grain **một hàng tổng hợp trên mỗi (cohort week, region)**. Đây không phải truy xuất từ cơ sở dữ liệu thật.

- **W1:** tuần **02–08/11/2026**.
- **W2:** tuần **09–15/11/2026**.
- Timezone: **Asia/Ho_Chi_Minh**.
- Snapshot đánh giá: **18/11/2026 09:00 +07**.
- Định nghĩa numerator: booking starts được confirmed trong **≤24h** hoặc **≤48h** kể từ start.
- Cả hai cohort được giả định **đủ 48h và watermark đã qua**, không có backfill còn chờ ở base case.
- Vùng **Bắc/Nam** chỉ là nhãn mô phỏng, không là phân vùng nội bộ được xác nhận.

| Cohort week | Vùng | Unique starts | Confirmed ≤24h | Confirmed ≤48h |
|---|---|---:|---:|---:|
| **02/11** | Bắc | **240** | **174** | **192** |
| **02/11** | Nam | **160** | **104** | **120** |
| **09/11** | Bắc | **300** | **225** | **252** |
| **09/11** | Nam | **200** | **130** | **156** |

Vì cùng cohort và first confirmation hợp lệ:

\[
0\le \mathrm{confirmed}_{24h}
\le \mathrm{confirmed}_{48h}
\le \mathrm{starts}.
\]

**Bất biến này chỉ đúng khi hai cửa sổ dùng cùng population/event semantics và confirmation trong 24h cũng được nhận là confirmation trong 48h.** Nếu rule eligibility/status khác nhau thì phải xây hợp đồng và tests khác; không ép bất biến sai lên dữ liệu thật.

### 5.1. Tỷ lệ được tính theo đúng denominator

\[
Rate_v(w)=
\frac{\sum_{r}\mathrm{confirmed}_{v}(w,r)}
{\sum_{r}\mathrm{starts}(w,r)}.
\]

**Không lấy trung bình không trọng số giữa hai vùng** nếu số booking starts khác nhau. Trọng số vùng phải là số booking starts của chính kỳ và population đang báo.

### 5.2. Mẫu số gốc và source lineage

Trong thực tế, bảng aggregate này chỉ đủ để đối soát **số tổng**. Nó không cho phép:

- Kiểm duplicate booking ID ở cấp raw event.
- Điều tra first confirmation event thứ mấy là hợp lệ.
- Kiểm late arrivals và timestamps ở ranh giới 24h/48h.
- Phát hiện nguồn bỏ sót vùng/kênh.
- Đánh giá causal effect của thay đổi chính sách.
- Suy tỷ lệ users hay sessions nếu nhiều starts/user.
- Khẳng định mọi cohort còn đủ ngày khi chưa kiểm source watermark.

Khi muốn deploy, cần nối với **canonical event data và data quality tests**, không chỉ chép bốn dòng aggregate vào BI.

## 6. Tính cả hai phiên bản trên cùng cohort

### 6.1. W1 — tuần 02/11

\[
Starts_{W1}=240+160=\boxed{400}.
\]

\[
Confirmed24_{W1}=174+104=\boxed{278},
\quad Rate_{v1,W1}=\frac{278}{400}=\boxed{69,5\%}.
\]

\[
Confirmed48_{W1}=192+120=\boxed{312},
\quad Rate_{v2,W1}=\frac{312}{400}=\boxed{78,0\%}.
\]

Với cùng 400 starts, cửa sổ rộng hơn làm thêm **34 confirmations** được tính, tương đương **+8,5 điểm phần trăm về định nghĩa** trong cùng cohort.

### 6.2. W2 — tuần 09/11

\[
Starts_{W2}=300+200=\boxed{500}.
\]

\[
Confirmed24_{W2}=225+130=\boxed{355},
\quad Rate_{v1,W2}=\frac{355}{500}=\boxed{71,0\%}.
\]

\[
Confirmed48_{W2}=252+156=\boxed{408},
\quad Rate_{v2,W2}=\frac{408}{500}=\boxed{81,6\%}.
\]

Với cùng 500 starts, cửa sổ 48h đưa vào thêm **53 confirmations**, tương đương **+10,6 điểm phần trăm** so với cửa sổ 24h trong W2.

### 6.3. So sánh hợp lệ theo cùng phiên bản

| Cách đo | W1 | W2 | Δ W2−W1 |
|---|---:|---:|---:|
| **v1: 24h** | **278/400 =69,5%** | **355/500 =71,0%** | **+1,5 pp** |
| **v2: 48h** | **312/400 =78,0%** | **408/500 =81,6%** | **+3,6 pp** |

Cả hai chuỗi **đều có biến động theo tuần**, nhưng trả lời **hai câu hỏi khác nhau**. Không gọi +1,5pp hay +3,6pp là **tác động nhân quả của một chiến dịch**; chúng chỉ là thay đổi mô tả trên dữ liệu mô phỏng.

### 6.4. “Tăng trưởng” giả khi trộn v1 và v2

Nếu dashboard đưa W1 v1=69,5% và W2 v2=81,6% trên một line chart không ghi version:

\[
81,6\%-69,5\%=\boxed{+12,1\text{ pp}}.
\]

Nhưng so đúng:

\[
\Delta_{v1}=71,0\%-69,5\%=\boxed{+1,5\text{ pp}},
\]

\[
\Delta_{v2}=81,6\%-78,0\%=\boxed{+3,6\text{ pp}}.
\]

Phần chênh giữa **+12,1pp báo sai** và **+1,5pp theo v1**:

\[
12,1-1,5=\boxed{10,6\text{ pp}},
\]

chính là **khoảng cách định nghĩa v2−v1 ở W2**, không phải tăng trưởng kinh doanh đột biến.

Một cách tách khác:

\[
12,1=8,5+3,6,
\]

vì +8,5pp là khoảng cách định nghĩa v2−v1 tại W1 và +3,6pp là biến động theo v2. Hai phân rã đều là **đẳng thức số học**, không phải phân rã nhân quả. **Không thể chọn bất kỳ giá trị nào trong đó để tuyên bố tác động của việc mở rộng cửa sổ đo.**

## 7. Theo vùng: sự khác biệt định nghĩa không đồng nhất

| Vùng | W1 v1 | W1 v2 | W2 v1 | W2 v2 |
|---|---:|---:|---:|---:|
| **Bắc** | 174/240 =**72,5%** | 192/240 =**80,0%** | 225/300 =**75,0%** | 252/300 =**84,0%** |
| **Nam** | 104/160 =**65,0%** | 120/160 =**75,0%** | 130/200 =**65,0%** | 156/200 =**78,0%** |
| **Tổng (đúng trọng số)** | **69,5%** | **78,0%** | **71,0%** | **81,6%** |

Điểm cần lưu ý:

- V1 vùng Bắc W1→W2 **+2,5pp**; vùng Nam **0pp**.
- V2 vùng Bắc W1→W2 **+4,0pp**; vùng Nam **+3,0pp**.
- Khoảng cách **v2−v1 ở W1**: Bắc **7,5pp**, Nam **10pp**.
- Khoảng cách **v2−v1 ở W2**: Bắc **9pp**, Nam **13pp**.
- Sự chênh cửa sổ có thể khác theo khu vực; do đó **không thể dùng một offset +10pp cố định cho mọi vùng/kỳ** khi migrate.
- Việc gap 48h−24h lớn hơn ở Nam là **quan sát từ số giả định**, không chứng minh hoạt động đối tác chậm hơn khi chưa có các yếu tố giải thích.

### 7.1. Bẫy trung bình tỷ lệ

Ở W2, v1 Bắc 75%, Nam 65%. Nếu lấy AVG hai tỷ lệ được **70%**, nhưng pooled đúng:

\[
\frac{225+130}{300+200}=\boxed{71\%}.
\]

V2 W2: AVG(84%,78%)=**81%**, pooled đúng **81,6%**. Khác nhau vì số starts Bắc 300, Nam 200. Đây là **lỗi trung bình không trọng số**, không tự là Simpson's paradox đảo chiều.

### 7.2. “Cùng denominator” chỉ đúng trong case

Nếu v2 đồng thời thay eligibility (ví dụ loại một loại booking bị hủy), muốn so chênh 48h−24h phải giữ một **mẫu đối sánh chung** hoặc phân rã effect của hai thay đổi. Trong case này **chỉ đổi time window**, nên mọi chênh trong cùng tuần là chênh **định nghĩa trên cùng population**.

## 8. Structural break và cách vẽ biểu đồ an toàn

Một dashboard executive không nên nối hai phiên bản thành một nét liền không chú thích.

~~~text
KHÔNG NÊN:
W1 69,5% (v1) --------> W2 81,6% (v2)
             "tăng 12,1 pp"  X  (không cùng định nghĩa)

NÊN: DUAL RUN / SONG SONG
               W1         W2         Delta cùng phiên bản
v1 / 24h       69,5%      71,0%      +1,5 pp
v2 / 48h       78,0%      81,6%      +3,6 pp

Nếu không thể backfill v2:
v1 ----| THAY ĐỊNH NGHĨA |---- v2
Không tính WoW trực tiếp qua vạch đứt.
~~~

### 8.1. Ba lựa chọn với lịch sử

1. **Recompute historical v2:** nếu raw events và 48h outcome lịch sử còn đủ/được phép, tạo chuỗi mới thống nhất từ các kỳ trước. Giữ lịch sử v1 phục vụ audit.
2. **Dual run:** cùng một cohort được tính cả v1/v2 trong một giai đoạn, cho người xem thấy khoảng cách và kiểm downstream consumers.
3. **Structural break annotation:** nếu không đủ lịch sử, đánh dấu ngày chuyển version, ẩn/khóa phép tính growth qua ranh giới không đồng nhất và giải thích giới hạn.

**Không chọn cách thứ tư là tự trừ một hằng số “bù trừ”** khi gap thay đổi theo vùng/kỳ. Nếu cần bridge series, phải là phương pháp được kiểm chứng với confidence/assumptions và owner phê duyệt.

### 8.2. Version của chỉ số khác version của dashboard

- **Metric semantic version** xác định business meaning và công thức.
- **Data pipeline revision** xác định implementation và correction.
- **Dashboard release version** xác định layout, filter, permissions, metric bindings.
- **Alert rule version** xác định threshold, aggregation window, severity/escalation.
- **Data snapshot ID/as-of** xác định lần tính dữ liệu được công bố.

Một dashboard release `2.3.0` có thể vẫn sử dụng metric v1, hoặc một thay đổi metric v2 có thể đòi nhiều dashboard releases. Không gộp tất cả vào một biến `version` duy nhất.

## 9. Chỉnh lỗi dữ liệu không phải semantic change

**Mini-case riêng**, không thay bảng chuẩn ở mục 5–7: pipeline W2 ở vùng Nam vô tình **nhân bản 20 booking starts**, trong đó **10 đã confirmed trong 24h**. Lỗi khiến bảng nguyên liệu W2 có:

- Bắc không lỗi: **300 starts, 225 confirmed24h**.
- Nam bị lỗi: **220 raw rows, 140 confirmed24h raw rows** thay vì canonical **200 starts, 130 confirmed24h**.
- Tổng W2 raw: **520 starts, 365 confirmed24h**.

Nếu tính trực tiếp trên raw rows:

\[
r_{\mathrm{raw}}=\frac{365}{520}
\approx\boxed{70,1923\%}.
\]

Sau khi dedup đúng một booking start:

\[
r_{\mathrm{corrected}}=\frac{355}{500}
=\boxed{71,0\%}.
\]

Chênh do sửa lỗi:

\[
71,0\%-70,1923\%
\approx\boxed{+0,8077\text{ pp}}.
\]

**Đây không phải cải thiện kinh doanh**. Cả trước và sau đều định tính **v1: confirmed within24h / starts**, nhưng dữ liệu trước sai vì duplicate ingestion.

### 9.1. Cách quản trị correction

1. Log incident: nguồn, thời điểm, bản ghi ảnh hưởng, phát hiện và root cause.
2. Tạm gắn trạng thái **data quality degraded/under investigation** cho W2 nếu cần.
3. Tái xử lý từ canonical booking IDs, xác minh duplicate patterns.
4. Chạy tests unique grain, nonnegative, numerator≤denominator, volume anomaly.
5. Tạo **restatement record**: trước 365/520, sau 355/500, delta≈0,8077pp.
6. Recompute bảng downstream/dashboard/export/alert histories trong phạm vi ảnh hưởng.
7. Nêu **lý do** chỉnh hồi tố và timestamp hiệu lực.
8. Giữ khả năng audit bản báo cáo trước, không bí mật thay lịch sử rồi xóa dấu vết.
9. Giao owner xác nhận đã thông báo cho decision consumers.
10. Thiết kế data quality control ngăn lặp lỗi.

Có thể tăng **implementation/data revision** để chỉ ra bản đã sửa, nhưng **không bắt buộc gọi business metric v2** vì công thức v1 không đổi.

## 10. Phân tầng version và tên chỉ số

Gợi ý hợp đồng version, không phải quy tắc semver bắt buộc:

| Đối tượng | Thay đổi | Kết quả nên quản lý |
|---|---|---|
| Metric semantics | 24h → 48h | **Metric v2** (breaking change) |
| Data patch | Loại duplicates, giữ cửa sổ 24h | Data revision/restatement, giữ v1 semantics |
| UI label | Đổi “xác nhận” thành “confirmed ≤24h” đúng nghĩa | Dashboard patch/UI QA |
| SQL optimization | Kết quả và contract không đổi | Implementation version và parity test |
| New filter | Thêm filter channel có quyền | Dashboard feature + filter defaults QA |
| RLS policy | Thay quyền drill | Security review + release |
| Alert threshold | 70% → 80% | Alert rule version, owner phê duyệt |

### 10.1. Không đổi nghĩa một metric ID âm thầm

Nếu hai dashboard cùng gọi `booking_confirmation_rate` nhưng một báo 24h, một báo 48h, các consumer sẽ hiểu sai. Khi đổi nghĩa:

- Tạo ID mới rõ semantics, hoặc semantic version được enforce.
- Không để alias trỏ sang phiên bản mới khi consumer chưa migrate.
- Khai báo deprecation thời điểm có kiểm tra dependencies.
- Chạy parity/diff report và communicate cutover.
- Ngăn dashboard cũ im lặng đọc v2 trong khi tooltip nói24h.

### 10.2. Stable contract có lợi cho phân tích sâu

Nếu một experiment phân tích confirmed24h nhưng dashboard sau release đổi sang confirmed48h, analyst không thể diễn giải kết quả cũ như đang đo cùng outcome. Metric version phải đi kèm **analysis artifact, cohort, query, model, forecast, report và decision log**. Nếu outcome definition đổi, cần điều chỉnh thiết kế đo lường hoặc re-analysis khi hợp lệ.

## 11. Cơ chế đề nghị thay đổi — Change Request (CR)

Một change request chất lượng nên có:

| Field | Nội dung cần cung cấp |
|---|---|
| **CR ID** | Định danh duy nhất (ví dụ giả định `CR-2026-0118`) |
| Requester/owner | Ai đề xuất, ai phải quyết định |
| Current metric | Code/version và contract v1 |
| Proposed metric | Code/version và contract v2 |
| Business reason | Vì sao 48h phù hợp hơn 24h, quyết định nào cần |
| Classification | Breaking semantic change / data fix / UI |
| Impacted assets | Dashboard, alert, exports, reports, notebook, API |
| Historical treatment | Backfill v2, dual-run, break marker |
| Acceptance criteria | Tests, reconciliations, target/threshold review |
| Quality/privacy review | Access, maturity, retention, PII |
| Implementation | Datasets, code/model, release sequence |
| Rollback | Điều kiện, hành động, khả năng khôi phục v1 |
| Communication | Người nhận, ngôn ngữ, ngày hiệu lực |
| Approvals | Business owner, data steward, technical/security khi cần |
| Post-release | DRI, monitoring, review date, closeout evidence |

**Không nên chỉ nhận yêu cầu “đổi 24 thành 48” qua tin nhắn** rồi trực tiếp sửa metric production. Người yêu cầu có thể đúng về mục đích, nhưng trách nhiệm analyst là làm rõ **đổi business meaning và tất cả phụ thuộc**.

## 12. Cây quyết định phân loại change

~~~mermaid
flowchart TD
    A["Có đề nghị chỉnh KPI/dashboard"] --> B{"Ý nghĩa kinh doanh đổi?"}
    B -->|"Có"| S["Semantic change: contract/version"]
    B -->|"Không"| C{"Giá trị lịch sử sai?"}
    C -->|"Có"| R["Data correction: audit/restatement"]
    C -->|"Không"| D{"Dữ liệu hiện tại stale/nguồn lỗi?"}
    D -->|"Có"| I["Data incident: triage/restore"]
    D -->|"Không"| E{"Chỉ UI, filter hoặc access?"}
    E -->|"Có"| U["UI/access release: regression/security"]
    E -->|"Không"| F["Điều tra, hỏi lại scope"]
    S --> V["Impact review, UAT, cutover, communication"]
    R --> V
    I --> V
    U --> V
~~~

Cây này để **sàng lọc đầu tiên**, không loại trừ một CR có **nhiều loại thay đổi đồng thời**. Ví dụ đổi cửa sổ 24→48 cũng có thể cần backfill và sửa alert rule. Nên tách **mỗi phần thay đổi và owner** để kiểm đầy đủ, chứ không nhất thiết ép toàn bộ vào một nhãn duy nhất.

### 12.1. Thứ tự ưu tiên khi vừa có lỗi vừa có yêu cầu đổi metric

Nếu v1 đang có duplicate bug, nên:

1. **Khắc phục và kiểm tính đúng** v1 hoặc xác định ảnh hưởng một cách minh bạch.
2. Cố định **baseline canonical snapshot**.
3. Chạy so v1/v2 trên cùng nguồn đã QA.
4. Chỉ sau đó mới diễn giải gap do định nghĩa.
5. Lập lịch release semantic v2 theo governance.

Không dùng **v2 che lỗi v1**, vì như vậy làm mất khả năng tách nguyên nhân và audit.

## 13. Dependency graph và blast radius

Một metric hiếm khi chỉ dùng trong một card.

~~~mermaid
flowchart TD
    S["Source booking events"] --> C["Canonical starts / confirmations"]
    C --> M1["Metric 24h v1"]
    C --> M2["Metric 48h v2"]
    M1 --> E["Executive dashboard"]
    M1 --> X["Analyst exploration"]
    M1 --> A["Threshold alert"]
    M1 --> R["Scheduled PDF report / export"]
    M1 --> F["Experiment / forecast output"]
    M2 --> P["Parallel validation dashboard"]
    P --> G["Approval & migration"]
    G --> E
    G --> X
    G --> A
    G --> R
~~~

Sơ đồ là một **dependency map minh họa**, không phải cấu trúc hệ thống của một doanh nghiệp thật.

### 13.1. Impact register có thể kiểm toán

| Tài sản giả định | Đang dùng | Nguy cơ khi chuyển v2 | Chủ sở hữu hành động |
|---|---|---|---|
| D-EXEC | KPI v1, target70% | Trend và KPI status đổi nghĩa | Dashboard owner + business owner |
| D-EXP | v1 với region filters | Người phân tích so subgroup sai | Analyst/data steward |
| D-EXPORT | Báo cáo tuần tự động | Người nhận file ngoài dashboard nhầm version | Reporting owner |
| A-RATE | Rule v1 <70% | Threshold chưa phù hợp thang v2 | Alert/on-call owner |
| EXP-COHORT | Outcome confirmed24h | Kết quả experiment lịch sử không còn cùng outcome | Experiment owner |
| FORECAST-C | Dự báo rate v1 | Training label không còn cùng ngữ nghĩa | Model owner |
| D-OPS-TICKET | Ticket backlog, không dùng rate booking | **Không ảnh hưởng trực tiếp** | Xác nhận không có dependency |

Quan trọng không kém việc tìm impacted assets là **ghi những tài sản không ảnh hưởng** bằng bằng chứng rõ, tránh mở rộng migration không cần thiết.

### 13.2. Đừng chỉ tìm chỗ có tên metric trong SQL

Một dashboard có thể:

- Copy metric thành một measure cục bộ khác tên.
- Dùng CSV export đã được xuất theo lịch.
- Lấy số qua API hoặc BI extract không khai báo lineage.
- Chèn screenshot vào bản thuyết trình.
- Dùng metric trong threshold, bonus/OKR hoặc feature flags.
- Dùng metric làm outcome của A/B test hoặc target của mô hình dự báo.
- Có filters mặc định khác nhau theo quyền truy cập.

**Impact assessment cần cả dependency graph kỹ thuật và kiểm tra người dùng quyết định**, không chỉ tìm kiếm chuỗi SQL.

## 14. RACI: ai chịu trách nhiệm về quyết định thay đổi?

RACI được định nghĩa như sau:

- **R — Responsible:** người thực hiện công việc.
- **A — Accountable:** một vai trò chịu trách nhiệm cuối cùng về quyết định/kết quả và phê duyệt theo thẩm quyền.
- **C — Consulted:** bên được tham vấn trước quyết định.
- **I — Informed:** bên được thông báo sau hoặc trong quá trình phù hợp.

**Mỗi dòng quyết định nên có đúng một A rõ ràng** trong mô hình quản trị. Một người có thể vừa R vừa A ở tổ chức nhỏ, nhưng không để một công việc mơ hồ “ai cũng A”.

### 14.1. Một ma trận RACI hư cấu cho migration

| Hoạt động/quyết định | Business owner | Data steward/analyst | Data engineer | Dashboard owner | Security | On-call |
|---|---|---|---|---|---|---|
| **Phê duyệt ý nghĩa v2** | **A** | **R** | C | C | C nếu cần | I |
| **Chuẩn hóa nguồn và QA pipeline** | C | C | **A/R** | I | C | I |
| **Chốt kế hoạch UAT / metric parity** | C | **A/R** | R | C | I | I |
| **Phát hành dashboard release** | C | C | R | **A** | C | I |
| **Duyệt quy tắc alert mới** | C | C | R | I | C | **A** |
| **Xử lý incident nguồn dữ liệu** | I | C | **A** | C | I | **R** |
| **Quyết định deprecate dashboard** | **A** | R | C | R | C | I |

Đây chỉ là **ví dụ phân công vai trò**, không phải sơ đồ tổ chức hay chính sách thật. Ở hàng UAT có cả data engineer và steward là R, nhưng **A chỉ là steward**. Trong thực tế cần check authority của owner với từng loại thay đổi và tách approval security/compliance bắt buộc thành các gates riêng khi phù hợp.

### 14.2. Không chỉ giao việc cho “team Data”

Một ticket “Data sẽ fix” không đủ. Cần:

- Một người cụ thể nhận trách nhiệm điều phối (DRI).
- Hạng mục giao có ngày dự kiến và tiêu chí hoàn thành.
- Bên duyệt business semantics.
- Bên kiểm QA và metric consistency.
- Bên sửa downstream/dashboard/alerts.
- Bên xác nhận thông báo tới người xem.
- Người xử lý nếu release hỏng ngoài giờ.
- Người định kỳ review xem dashboard còn dùng không.

Nếu owner nghỉ việc hoặc chuyển bộ phận, quyền sở hữu phải được **bàn giao**, không chờ tới lúc dashboard sai mới tìm người.

## 15. Thiết kế review và phê duyệt theo mức rủi ro

Không phải đổi chữ tooltip cũng cần một hội đồng lớn, nhưng không phải mọi change đều được đi thẳng production.

| Mức thay đổi | Ví dụ | Gate cơ bản |
|---|---|---|
| **Thấp — trình bày** | Chỉnh nhãn, tương phản, layout không đổi semantics | UI QA, review bởi dashboard owner |
| **Trung bình — logic mới nhưng không breaking** | Thêm breakdown có kiểm quyền, không đổi KPI gốc | Data QA, RLS, regression, owner review |
| **Cao — semantic break** | 24h → 48h, đổi denominator | Business+Data approval, backfill/dual-run, downstream UAT |
| **Cao — vận hành/an toàn** | Alert escalation rule, dữ liệu nhạy cảm | Rule owner, risk/security gates, rollback |
| **Khẩn — incident** | Pipeline thiếu dữ liệu hoặc số sai | Incident response ưu tiên phục hồi, postmortem, sau đó change review |

### 15.1. Phân biệt change review và incident triage

Một incident có thể cần tạm **ẩn KPI sai**, rollback phiên bản hoặc thông báo degraded ngay để ngăn quyết định sai. Không nên chờ toàn bộ vòng phê duyệt business semantics để cảnh báo nguồn lỗi. Nhưng sau emergency fix vẫn phải có **audit trail, QA, review và liên lạc**.

### 15.2. Approval không thay testing

Một người duyệt mục tiêu 48h không chứng minh SQL đã tính đúng. Các quyết định business semantics và correctness của implementation là hai bằng chứng riêng:

- “Được quyền đổi metric?” → business owner.
- “Định nghĩa ghi rõ và đầy đủ?” → data steward.
- “Pipeline tính đúng và đủ dữ liệu?” → engineering + QA.
- “Dashboard/exports/alerts vẫn đúng?” → downstream owners.
- “Người dùng được thông báo và có tài liệu?” → dashboard/report owner.

## 16. Change control tối thiểu từ yêu cầu đến phát hành

Một trình tự có thể tái dùng:

1. **Intake:** ghi CR, mục tiêu quyết định và người đề xuất.
2. **Classify:** semantic/data correction/UI/alert/security.
3. **Inventory:** metric IDs, dashboards, exports, APIs, experiments, forecasts.
4. **Assign:** DRI, A/R/C/I và bên phê duyệt.
5. **Contract draft:** numerator/denominator/grain/time/maturity/version.
6. **Impact analysis:** số liệu, history, targets, SLA, owners, quyền.
7. **Quality plan:** unit tests, sampled raw records, reconciliation.
8. **Migration plan:** dual-run, backfill or structural break, alias policy.
9. **UAT:** analyst và business users đọc cùng scenarios/golden results.
10. **Approval:** chốt business semantics, security/risk nếu có.
11. **Canary/shadow release:** nhóm giới hạn, theo dõi difference.
12. **Cutover:** chuyển dashboard/alert/report cùng change log.
13. **Observe:** freshness, quality, thresholds, user confusion.
14. **Rollback/roll-forward:** theo tiêu chí đã thống nhất, không chờ tranh cãi khi sự cố rõ.
15. **Closeout:** confirm downstream consumers, update catalog, decision log và ngày review.
16. **Maintenance:** dashboard owner tiếp tục đo chất lượng, sửa bug/loại bỏ asset không còn tác dụng.

Một thay đổi chỉ hoàn thành khi **người dùng quyết định không còn đọc sai hoặc dựa vào một metric đã bị bỏ** — không phải khi merge code.

## 17. Golden dataset, reconciliation và quality gates

**Golden dataset** là một tập tình huống đã được thống nhất đầu ra kỳ vọng, dùng để kiểm regression. Với case này, bốn dòng cohort là dữ liệu minh họa để:

- Kiểm `starts` không âm và lớn hơn hoặc bằng số confirmations.
- Kiểm `confirmed24h <= confirmed48h <= starts`.
- Kiểm unique key `(cohort_week, region)` ở bảng aggregate.
- Kiểm denominator W1=400, W2=500.
- Kiểm v1 W1=278/400=69,5%; W2=355/500=71%.
- Kiểm v2 W1=312/400=78%; W2=408/500=81,6%.
- Kiểm không nối trực tiếp W1v1 với W2v2 làm một growth rate.
- Kiểm totals = sum subgroup numerators/denominators, không AVG rate.
- Kiểm low-volume subgroup và denominator=0 được hiển thị N/A đúng.
- Kiểm maturity của cohort khi đổi 24h sang 48h.
- Kiểm dashboard title, legend, tooltip và export ghi version.
- Kiểm drill-down có quyền và filter defaults không thay population.

### 17.1. Tầng kiểm khác nhau

| Tầng | Ví dụ kiểm | Vì sao cần |
|---|---|---|
| **Schema** | Tên, kiểu, NULL, dấu thời gian | Phát hiện upstream breaking change |
| **Row/grain** | Unique booking_id, unique week-region | Phát hiện duplicates/join explosion |
| **Business invariant** | 24h≤48h≤starts | Phát hiện logic sai |
| **Reconciliation** | Week/region sums khớp raw canonical | Phát hiện thiếu nhóm |
| **Semantic contract** | Cửa sổ/eligibility/version chính xác | Không nhầm KPI |
| **Presentation** | Chart/title/tooltip/units/targets | Người dùng hiểu đúng |
| **Downstream** | Alert, export, forecast, experiment | Không bỏ consumer |
| **Security** | RLS, small cells, export permissions | Không mở quyền ngoài dự kiến |
| **Operational** | Lag, failure modes, rollback | Bảo trì sau release |

Một `assert` kiểu dữ liệu đúng không chứng minh **cửa sổ 48h có phù hợp câu hỏi kinh doanh**. Ngược lại, owner đồng ý 48h không chứng minh pipeline xử lý timezones và duplicates đúng.

### 17.2. Acceptance criteria định lượng và định tính

Ví dụ hợp đồng nghiệm thu hư cấu:

1. Hai tuần đều cho đúng golden numerator/denominator theo từng version.
2. Không còn duplicates trong canonical booking starts.
3. Chênh giữa metric model và bảng golden bằng 0 trong phạm vi ví dụ.
4. Các period chưa đủ 48h bị gắn `partial/immature`, không xuất hiện như complete KPI.
5. Dashboard hiển thị tên version, window, as-of, owner và numerator/denominator.
6. Không có line “growth” đi qua ranh giới v1/v2 không đồng nhất.
7. Tất cả impacted alerts được kiểm lại threshold và người nhận.
8. Người dùng thử UAT hiểu được vì sao W2 v2=81,6% trong khi W2 v1=71%.
9. Phân quyền và exports không mở dữ liệu ngoài dự kiến.
10. Có tài liệu rollback, bằng chứng đã thử dry-run và owner xác nhận.

**Không dùng “dự báo phải giống 100% số thực”** làm acceptance criteria cho một mô hình dự báo. Với forecast/uncertainty, cần calibration, backtest và scoring rule; golden fixture chỉ kiểm correctness của code, không kiểm sự thật của prediction.

## 18. Dual-run: kiểm cùng kỳ trước khi chuyển giao

Một cách an toàn để migrate là **chạy v1 và v2 song song** trên cùng cohort đủ maturity.

| Hạng mục | Bắt buộc trong dual-run |
|---|---|
| Source | Cùng canonical booking starts/first valid confirmation |
| Population | Cùng eligibility, exclusions, region mapping trong case |
| Snapshot | Cùng as-of và watermark |
| Output | Numerator/denominator riêng cho 24h và 48h |
| Diagnostics | Cửa sổ thêm được những confirmations nào |
| Variation | Gap theo vùng/tuần/channel đủ n |
| Reference | Golden manual calculations và sampled raw record checks |
| Version labels | Hiển thị cả v1/v2, không alias mơ hồ |
| Consumers | Executive, exploration, alert, export, experiments |
| Sign-off | Business meaning và technical correctness riêng |

### 18.1. Gap cần giải thích, không tự ép về 0

Dual-run không phải mục tiêu làm **v1=v2**. Trong bảng, v2 cao hơn v1 theo định nghĩa vì 48h chứa 24h. Điều cần kiểm là:

\[
\mathrm{confirmed48h}-\mathrm{confirmed24h}
=\mathrm{confirmed\ in\ }(24h,48h].
\]

Trong W1 số thêm =**312−278=34**. Trong W2 thêm =**408−355=53**. Nếu v2 thấp hơn v1 cho cùng population đã mature, có thể là logic/lineage bug. Nếu gap bằng0 thì có thể đúng nếu không có confirmations 24–48h, nhưng phải kiểm mẫu.

### 18.2. Parity và difference testing là hai bài kiểm khác nhau

- **Parity:** một version được tính bởi hai implementation khác nhau nhưng **cùng contract**; kỳ vọng kết quả khớp, trừ tolerance/rounding đã nêu.
- **Difference:** v1 và v2 có business meaning khác nhau; kỳ vọng có **gap có thể giải thích**, không ép bằng nhau.

Lấy `abs(v2-v1) < 0.01` làm điều kiện migration sẽ **chặn nhầm** việc đổi 24→48. Thay bằng việc kiểm **nested window** và sample-level timestamps.

## 19. Backfill và restatement: chọn phạm vi lịch sử

### 19.1. Backfill v2 khi có đủ dữ liệu

Nếu giữ được event time và 48h outcomes ở lịch sử, tính lại v2 cho nhiều cohort cũ để tạo trend nhất quán. Cần:

- Xác định oldest reliable data và coverage.
- Kiểm event schema từng giai đoạn, timezone chuyển đổi.
- Xử lý historical eligibility, cancellation và booking ID.
- Kiểm late arrivals và backfill watermark.
- Ghi snapshot/release version, code hash nếu hệ thống hỗ trợ.
- So golden fixtures, audit mẫu và tổng theo vùng.
- Xác nhận các **trạng thái bị thiếu** không bị tự điền zero.
- Kiểm chi phí compute và downstream load.
- Không thay lịch sử v1 mà không giữ audit.
- Communicate cách đọc lại các báo cáo từng xuất bản.

### 19.2. Restatement do lỗi khác backfill do semantic v2

| Tình huống | Mục tiêu | Ghi trên dashboard |
|---|---|---|
| **Data correction v1** | Làm v1 đúng theo definition đã có | “Historical v1 restated vì loại duplicate” |
| **Backfill v2** | Tính v2 cho kỳ trước theo business meaning mới | “Historical series recomputed under v2 definition” |
| **Không thể backfill** | Chấp nhận hai chuỗi đứt | “Definition changed; do not compare across boundary” |
| **Recalibration alert target** | Giữ hành động có nghĩa dưới v2 | “Rule v2 effective date + new threshold” |

Không dùng chữ “backfill” như lời giải thích duy nhất cho mọi thay đổi; người xem cần biết **vì sao các số lịch sử đổi**.

### 19.3. Phạm vi không thể recompute cần nói rõ

Nếu raw event lịch sử không còn vì retention policy, không được giả vờ đã biết v2 bằng cách nhân v1 với một hệ số. Có thể trình bày một **ước lượng bridge** nếu được thiết kế và phê duyệt, nhưng phải kèm assumptions, uncertainty và cảnh báo không tương đương đo trực tiếp. Mặc định an toàn là **structural break**.

## 20. Canary, shadow release, cutover và rollback

### 20.1. Shadow mode

Tính v2 song song nhưng **không dùng để điều khiển alert hoặc quyết định thưởng/phạt**. Analyst kiểm values, performance, maturity, gaps, người dùng thử hiểu đúng.

### 20.2. Canary

Cho một nhóm nhỏ **được chọn và thông báo** xem v2 có nhãn/version rõ, nhưng giữ v1 certified cho các consumer chưa migrate. Theo dõi:

- Người dùng có hiểu definition gap không?
- Metric cards và exports có cùng numerator/denominator?
- Threshold/alert có đang dùng đúng version?
- Dashboard load có chậm do tính 48h?
- RLS có hoạt động?
- Snapshot có mature?
- Kỳ nào cần structural break note?

**Không dùng rollout một phần để gây hai “sự thật” mà không phân biệt version.**

### 20.3. Cutover theo hợp đồng

Khi hoàn tất sign-off:

1. Snapshot phiên bản cũ, lưu decision log và số baseline.
2. Bật v2 metric ID, label và tooltip.
3. Migrate dashboard views/embedded charts đúng danh sách.
4. Switch alerts **chỉ khi đã duyệt rule v2**.
5. Cập nhật scheduled exports/recipients/report footnotes.
6. Cập nhật glossary, mục tiêu tương ứng, FAQ, training.
7. Ghi ngày hiệu lực và liên kết tới changelog.
8. Theo dõi data SLO/metric drift và phản hồi người dùng.
9. Chốt deprecation policy cho v1; không xóa v1 khi còn experiment/forecast cần.

### 20.4. Khi nào rollback?

Ví dụ **các điều kiện rollback giả định**:

- v2 sai count trên golden fixtures.
- Cohort chưa đủ 48h nhưng dashboard báo mature.
- Dữ liệu source bị lỗi hoặc vượt ngưỡng lag cho decision-critical reporting.
- Một alert mới tự động xử lý sai do threshold/version mismatch.
- RLS lộ dữ liệu không nên có.
- Người dùng quản trị đã đưa ra quyết định lớn dựa vào metric sai và cần khóa phân phối.
- Dashboard mới ngừng hoạt động và không có safe fallback.

Rollback không đơn giản là đổi nhãn về v1 trong khi SQL vẫn v2. Cần **revert metric binding, alert rule, dashboard release, target, exports và link**, hoặc tạm **ẩn KPI/degraded** nếu không bảo đảm dữ liệu v1 đúng.

### 20.5. Khi không thể rollback

Nếu dữ liệu đã được biến đổi không khôi phục, schema cũ đã bị xóa hoặc một export đã phát tán, cần kế hoạch **roll-forward/correction + communication**. Bởi vậy phải tính rollback feasibility **trước khi migration**, gồm backup/snapshot, dual-write nếu phù hợp và cách quản lý các bản xuất đã gửi.

## 21. Threshold và alert không được giữ nguyên một cách máy móc

Giả sử một cảnh báo giả định cho KPI 24h là:

\[
Alert_{v1}(w)=\mathbf1[Rate_{24h}(w)<70\%].
\]

- W1: **69,5%** ⇒ trigger.
- W2: **71,0%** ⇒ không trigger.

Nếu chuyển v2 nhưng giữ threshold70%, cả W1=78% và W2=81,6% đều **không trigger**. Điều này có thể làm mất khả năng phát hiện một mức kém tương đối dưới định nghĩa mới.

Giả sử **business owner duyệt** một ngưỡng minh họa v2 là **80%**:

\[
Alert_{v2}(w)=\mathbf1[Rate_{48h}(w)<80\%].
\]

- W1: **78,0%** ⇒ trigger.
- W2: **81,6%** ⇒ không trigger.

Hai ngưỡng 70/80 **được đặt cho mục đích dạy học**, không phải chuyển đổi chuẩn tắc hoặc mức tương đương thống kê. Không tự suy ra “target 48h=target24h+10pp” vì gap ở W1=8,5pp, W2=10,6pp và theo vùng cũng khác.

### 21.1. Quy trình duyệt alert threshold

1. Xác định business cost của true/false positives.
2. Kiểm phân phối historical v2 đã mature.
3. Đánh giá alert volume theo tuần/vùng và noise.
4. Xem canary/shadow alerts với người trực.
5. Kiểm ngưỡng theo **target được phê duyệt**, không chỉ data percentile.
6. Chốt severity, owner, escalation timeline và suppression rules.
7. Version rule và ngày hiệu lực, không ghi đè policy lịch sử.
8. Kiểm phần nào là **data-quality alert** và phần nào là **business performance alert**.

### 21.2. KPI mục tiêu khác ngưỡng dữ liệu khỏe

Tỷ lệ 81,6% đạt mục tiêu giả định80% **không có nghĩa pipeline đáng tin** nếu source watermark trễ. Hai trạng thái độc lập phải được hiển thị:

- **Business KPI status:** đạt/chưa đạt ngưỡng theo metric đúng version.
- **Data quality/freshness status:** valid/partial/stale/under investigation.

Tốt nhất đừng hiển thị một thẻ xanh duy nhất nếu data layer đang degraded.

## 22. Data freshness SLO: đo từ sự kiện, không chỉ refresh UI

Một dashboard có thể được refresh mỗi phút mà vẫn đọc dữ liệu cũ hơn nửa giờ.

### 22.1. Bốn mốc thường bị lẫn

| Trường | Ý nghĩa |
|---|---|
| `event_time` | Sự kiện booking/confirmation thực tế xảy ra |
| `ingested_at` | Hệ thống ghi nhận sự kiện |
| `source_watermark` | Mốc event time dữ liệu nguồn đã bao phủ |
| `dashboard_last_refresh` | Lần dashboard tải data/tiles thành công |
| `snapshot_as_of` | Thời điểm logic được dùng để phân tích |
| `cohort_mature_at` | Mốc cohort đủ 24h/48h follow-up |

### 22.2. Mini-case freshness độc lập

Giả sử một pipeline có **SLO event lag ≤15 phút** tại thời điểm mở dashboard, chỉ là mốc hư cấu.

- Lúc **18/11/2026 09:00 +07**, source watermark **08:48** → lag **12 phút**, đạt giới hạn.
- Lúc **09:20**, nếu watermark **vẫn 08:48** → lag **32 phút**, **không đạt**.
- Nếu dashboard last refresh **09:19**, nó chỉ mới nạp lại UI, không làm watermark tự tăng. Metric vẫn **stale**.
- Với KPI tuần đã chốt, yêu cầu freshness có thể là ngày/giờ thay vì ≤15 phút; **chọn SLO theo nhu cầu ra quyết định**.

### 22.3. Một metric khi stale không phải bằng0

Nếu không thấy confirmations vì pipeline ngừng, không tự cho numerator0. Giao diện nên hiển thị:

> “Không xác định: dữ liệu nguồn chưa đạt kỳ vọng độ tươi. Mốc nguồn 08:48, as-of09:20, lag32 phút; đừng dùng thẻ này để quyết định.”

Thông báo nên có **owner dữ liệu, link incident status, lần chốt hợp lệ trước** (nếu được phép), không bịa ra dữ liệu hiện tại.

## 23. Error budget cho độ tin cậy dashboard

Ví dụ **SLO dữ liệu giả định**: **≥99,5%** số lần kiểm dự kiến trong một kỳ đạt quy tắc freshness/validity; các lần kiểm đủ điều kiện là denominator của SLI.

Mini-case độc lập:

- **200** lần kiểm có đủ dữ liệu quan sát.
- **197** lần đạt rule; **3** lần vi phạm.
- SLI đạt: \(197/200=\boxed{98,5\%}\), **dưới SLO99,5%**.
- Với SLO99,5% và 200 checks, ngân sách lỗi tối đa **1 lần** vì \(0,5\%\times200=1\).
- Thực tế **3 lỗi** ⇒ sử dụng **300% error budget**, vượt **2 lần lỗi** so với allowance.

Đây là đánh giá **availability/freshness của dữ liệu**, không là tỷ lệ confirmation booking. Nếu các lần kiểm có mức quan trọng khác nhau, một SLO theo tỷ lệ checks có thể không đủ; cần bổ sung impact severity và decision-critical weighting khi có cơ sở.

### 23.1. Hệ quả bảo trì khi vượt budget

Một chính sách hư cấu có thể:

1. Tạm hoãn nonessential feature rollout.
2. Ưu tiên sửa source pipeline và alert reliability.
3. Kiểm root cause, backfill affected snapshots.
4. Thông báo degraded data tới consumer theo mức ảnh hưởng.
5. Theo dõi thời điểm phục hồi, owner xác nhận.
6. Mở lại release chỉ sau QA và mức ổn định chấp nhận được.

Không dùng error budget như “được phép cố tình sai 1 lần” với các lĩnh vực an toàn/quy định. Những tình huống nghiêm trọng vẫn cần **immediate escalation** dù SLO aggregate chưa vi phạm.

## 24. Bảo trì định kỳ và xử lý incident khác nhau

| Chức năng | Khi nào | Đầu ra |
|---|---|---|
| **Daily/shift monitoring** | Metric/refresh quan trọng | Source health, lag, alert queue, triage |
| **Weekly quality review** | Theo chu kỳ dashboard | Drift, denominators, user issues, exceptions |
| **Monthly asset review** | Cùng owner sản phẩm | Performance, usage, stale views, cost |
| **Quarterly semantic review** | Business metric owners | KPI relevance, version, targets, definitions |
| **Incident response** | Source down, sai số nghiêm trọng | Triage, containment, restore, notify |
| **Problem management** | Lỗi lặp lại | Root cause, prevention, tests |
| **Planned change** | CR được phê duyệt | Release, UAT, rollback |
| **Deprecation** | Không còn mục đích/owner | Migration, archive, revoke access |

Tần suất trong bảng là **gợi ý**, không phải SLA tổ chức. Dashboard critical có thể cần kiểm liên tục; báo cáo hàng quý có thể không cần operational refresh giây/phút.

### 24.1. Mô hình ownership theo lớp

- **Metric business owner:** điều này đo gì, target, decision relevance, phê duyệt đổi nghĩa.
- **Data steward/analytics owner:** định nghĩa, QA kết quả, lineage, documentation.
- **Data engineering owner:** ingestion, canonical tables, transforms, freshness, restore.
- **Dashboard owner:** UX, filters, permissions, publish/version, adoption, training.
- **Alert/on-call owner:** thresholds, routing, escalation, acknowledge, incident response.
- **Security/privacy owner:** quyền, retention, export, data minimization.
- **Consumers:** phản hồi lỗi/đổi nhu cầu, quyết định dựa trên metric đúng phiên bản.

**Owner phải có cách liên hệ và người thay thế (backup) cho tài sản quan trọng**, không chỉ là một cột “Team Data”.

## 25. Dashboard inventory và chi phí bảo trì

Một dashboard inventory tối thiểu cần:

| Field | Mục đích |
|---|---|
| Asset ID / URL | Nhận diện duy nhất |
| Dashboard title/type | Điều hành, vận hành, khám phá |
| Business owner | Ai cần quyết định |
| Technical/data owner | Ai sửa khi nguồn hoặc tính toán lỗi |
| Certified metric dependencies | Ảnh hưởng khi metric version đổi |
| Source tables/models | Lineage |
| Refresh/SLO | Kỳ vọng freshness và độ tin cậy |
| Current health | Healthy, degraded, legacy, deprecated |
| Audience/permissions | Ai được xem và export |
| Last meaningful use | Người/automation phụ thuộc, không chỉ page view |
| Scheduled deliveries/API | Consumers không mở UI |
| Last reviewed | Khi nào owner xác nhận relevance |
| Change/release history | Các CR và migration |
| Retirement date | Khi nào sunset và migration path |

### 25.1. Case inventory hư cấu

| Asset | Vai trò | Phụ thuộc rate24h v1? | Trạng thái |
|---|---|---|---|
| **D-EXEC** | Executive overview | Có | Active, business owner có |
| **D-EXP** | Analyst drilldown | Có | Active, data steward có |
| **D-EXPORT** | Báo cáo tuần gửi định kỳ | Có | Active, cần kiểm recipients |
| **A-RATE** | Automated threshold alert | Có | Active, có on-call owner |
| **D-OPS-TICKET** | Ticket backlog | **Không** | Active, không migrate rate |
| **D-LEGACY** | KPI card cũ | Chưa xác nhận | Last UI view 120 ngày trước, owner trống |

**Không xóa D-LEGACY chỉ vì không có người xem giao diện trong 120 ngày.** Nó có thể chạy scheduled export, được embed trong wiki hoặc phục vụ một job tự động. Trước khi archive, xác minh dependencies và gửi thông báo.

### 25.2. Tổng chi phí sở hữu (TCO)

TCO của dashboard có thể gồm:

- Compute, storage và BI licensing.
- Refresh jobs, caching, data egress.
- On-call và chi phí xử lý data incidents.
- QA/regression khi nguồn hoặc semantics đổi.
- Access reviews, privacy/compliance.
- Documentation, đào tạo và hỗ trợ người dùng.
- Maintenance khi team/owner thay đổi.
- Chi phí sai quyết định do KPI lỗi thời.

Không có công thức ROI chung hoàn hảo cho mọi dashboard. Nhưng nếu asset không còn **quyết định lặp lại**, không còn người dùng hoặc duplicative, cần đánh giá **consolidation/deprecation** thay vì mặc định duy trì mãi.

## 26. Ngừng sử dụng dashboard: deprecation là một change có rủi ro

Dừng một dashboard đã cũ phải được quản trị giống việc đổi metric. Nếu xóa ngay một trang ít người xem, có thể phá scheduled exports, báo cáo kiểm toán hoặc hệ thống nhúng chưa được ghi trong log page views.

### 26.1. Quy trình deprecation an toàn

1. Đề xuất asset cần ngừng và lý do: trùng lặp, không đúng metric, cost, thiếu owner.
2. Tra ownership và downstream dependencies: embed, API, scheduled file, alert, notebooks.
3. Thông báo consumer về asset thay thế, cách đọc metric mới và ngày dự kiến.
4. Nếu owner trống, tìm người có thẩm quyền nhận quyết định hoặc giữ tạm trạng thái **unowned—needs review**, không tự xóa.
5. Gắn cờ deprecated trên UI và liên kết tới thay thế.
6. Cho thời gian chuyển đổi phù hợp với chu kỳ sử dụng.
7. Theo dõi usage/exports và user feedback trong giai đoạn grace.
8. Xác nhận không còn dependency trọng yếu hoặc đã có migration được kiểm.
9. Archive snapshot/metadata/logs theo retention và policy.
10. Thu hồi quyền, lịch refresh, jobs, credentials và alert rules không còn dùng.
11. Ghi retirement date, ticket CR, owner phê duyệt và chứng cứ.
12. Theo dõi sau sunset để phát hiện consumer bị sót và có fallback phù hợp.

### 26.2. Không đồng nhất “archive” và “delete raw data”

Có thể lưu **metric metadata, định nghĩa, ảnh chụp tổng hợp và decision log** cho audit trong khi tôn trọng retention của dữ liệu cá nhân. Không giữ raw PII vô thời hạn chỉ để có thể tái tạo một dashboard đã ngừng. Việc archive phải theo chính sách quyền riêng tư và pháp lý được áp dụng, không tự tạo ngoại lệ.

### 26.3. Kiểm chi phí tắt muộn

Một dashboard “zombie” có thể liên tục query bảng lớn, dùng BI license và tạo alerts vô ích. Ngược lại, dashboard hiếm khi mở nhưng đóng vai trò bằng chứng trong kỳ kiểm toán lại có giá trị. **Đánh giá giá trị theo quyết định, trách nhiệm và dependency**, không chỉ số lượt xem.

## 27. Truyền thông thay đổi: thông điệp phải giải quyết nhầm lẫn

Khi đổi v1→v2, không chỉ gửi “metric đã update”. Một thông điệp tối thiểu có:

- **Chỉ số nào đổi:** ID v1 và ID v2, tên business.
- **Thay đổi chính xác:** cửa sổ confirmed từ ≤24h thành ≤48h, denominator không đổi trong case.
- **Vì sao:** câu hỏi kinh doanh mong đánh giá việc xác nhận trong 48h.
- **Ngày hiệu lực và dữ liệu lịch sử:** v2 backfill tới đâu, dual-run kéo dài thế nào.
- **Điều không nên làm:** không so W1 v1=69,5 với W2 v2=81,6 rồi gọi +12,1pp là tăng trưởng thực.
- **Đối chiếu trên cùng cohort:** W1 v1=69,5/v2=78%; W2 v1=71/v2=81,6%.
- **Targets và alerts:** ngưỡng cũ không tự áp vào metric mới.
- **Affected assets:** dashboard, scheduled export, reports, experiments, forecasts.
- **Owner, FAQ, kênh báo lỗi và ngày review.**
- **Hành động người nhận:** cập nhật tài liệu/metric reference, kiểm report đang lưu.

### 27.1. Bản thông báo mẫu

> **Thay đổi định nghĩa KPI (ví dụ học tập):** Từ phiên bản đã được duyệt, chỉ số `booking_confirmation_48h_rate_v2` sẽ đo booking starts được xác nhận trong 48 giờ thay cho chỉ số `booking_confirmation_24h_rate_v1` đo 24 giờ. Mẫu số tiếp tục là unique eligible booking starts theo cohort. Hai phiên bản không được nối trực tiếp thành một chuỗi tăng trưởng. Với cohort minh họa W1/W2, v1 là **69,5%/71,0%** (+1,5pp), còn v2 là **78,0%/81,6%** (+3,6pp). Các báo cáo lịch sử cần ghi rõ phiên bản và snapshot. Alert thresholds phải được owner duyệt lại trước khi bật. Vui lòng kiểm scheduled reports, experiments và exports còn tham chiếu v1; liên hệ owner ghi trong change record nếu có sai khác.

Đây là **mẫu nội dung đào tạo**, không phải một thông báo gửi khách hàng hay nội bộ đang được thực hiện.

### 27.2. Giao tiếp khi incident khác thông báo release

Với dữ liệu sai, người dùng cần biết **tác động ra sao và dữ liệu nào không nên dùng** trước khi đọc postmortem dài. Một incident notice có thể theo dạng:

> “Số v1 của cohort W2 có thể bị đội lên do dữ liệu nhập trùng. Đang điều tra, tạm dừng dùng chart này để quyết định. Bản corrected và affected reports sẽ được đối soát và cập nhật; xem status/owner để biết khi nào có kết quả được xác nhận.”

**Không tuyên bố “đã phục hồi”** chỉ vì job đã chạy lại; cần kiểm dữ liệu, downstream và người nhận báo cáo.

## 28. Quy trình phản ứng khi một dashboard bất thường

Một sơ đồ vận hành:

~~~mermaid
flowchart TD
    X["Metric có anomaly hoặc người dùng báo sai"] --> H{"Source/metric có đạt quality gates?"}
    H -->|"Không"| I["Data incident: đánh dấu degraded, điều tra"]
    H -->|"Có"| V{"Metric definition/version đúng?"}
    V -->|"Không"| C["Semantic/change issue: đối soát contract"]
    V -->|"Có"| D{"Biến động có ý nghĩa theo business?"}
    D -->|"Chưa rõ"| Q["Exploratory QA, cohorts, sample sizes"]
    D -->|"Có bằng chứng"| B["Decision review với owner"]
    I --> R["Restore, restate, notify"]
    C --> R
    Q --> B
    B --> L["Decision log / monitor"]
~~~

### 28.1. Tách ba mức mức độ nghiêm trọng

- **Chỉ số có vẻ biến động:** dữ liệu khỏe, cần analyst điều tra.
- **Data incident:** dữ liệu nguồn, tính toán hoặc dashboard không đáng tin, có thể phải tạm ẩn/cảnh báo.
- **Operational/customer incident:** tác động thực tới khách hàng, thanh toán, an toàn hoặc chất lượng; cần on-call theo quy trình độc lập.

Một KPI chuyển từ đỏ sang xanh do đổi 24h→48h **không** tự cho phép đóng một incident kinh doanh. Ngược lại, một data incident **không có nghĩa** chắc chắn hoạt động kinh doanh đang xấu đi.

### 28.2. Incident review tối thiểu

Một postmortem không đổ lỗi cá nhân nên trả lời:

1. Người dùng nào đã bị ảnh hưởng và trong khoảng thời gian nào?
2. Có quyết định nào được đưa ra trên metric sai không?
3. Sai nằm ở source, transform, semantic contract, UI, permissions hay refresh?
4. Vì sao tests/monitoring không phát hiện sớm?
5. Phương án containment và phục hồi đã được kiểm thế nào?
6. Có cần restate lịch sử hoặc sửa reports đã gửi không?
7. Owner của hành động ngăn tái diễn và hạn hoàn thành?
8. Chúng ta cần update test cases, runbook, alerts, change approval ra sao?
9. Tài liệu nào đã được cập nhật để người dùng nhận biết đúng?
10. Những yếu tố chưa chắc hoặc còn phải xác minh là gì?

## 29. Data contract YAML mẫu nằm trong nội dung bài

Đoạn YAML dưới đây chỉ để **minh họa một định nghĩa metric**, không phải file cấu hình nội bộ được đọc/ghi hay policy đã được triển khai.

~~~yaml
metric_id: booking_confirmation_48h_rate_v2
business_name: "Booking confirmed within 48 hours"
grain: "unique eligible booking_id at start"
cohort:
  timestamp: booking_started_at
  timezone: Asia/Ho_Chi_Minh
  frequency: week
numerator:
  description: "unique starts with first valid confirmed_at <= start + 48h"
denominator:
  description: "unique eligible booking starts in cohort"
aggregation: "sum(numerator) / sum(denominator)"
zero_denominator: null
maturity:
  observation_window_hours: 48
  require_source_watermark: true
owner:
  business_role: product_metric_owner
  data_role: analytics_steward
lineage:
  canonical_source: "illustrative_booking_starts"
change:
  semantic_version: v2
  previous_metric: booking_confirmation_24h_rate_v1
  comparable_without_backfill: false
notes: "Synthetic educational contract, not production configuration"
~~~

### 29.1. Lưu ý về trường NULL trong YAML

`zero_denominator: null` là ý định **trả missing/unavailable rate**, không có nghĩa một hệ thống BI sẽ tự áp dụng đúng. Implementation phải phân biệt division-by-zero, chưa có dữ liệu và query thất bại. Có thể cần metadata `reason_code` như `NO_ELIGIBLE_STARTS`, `SOURCE_STALE`, `COHORT_IMMATURE`.

### 29.2. Contract phải có owner thực tế khi deploy

Những tên role trong ví dụ không tự tạo quyền phê duyệt. Trước khi dùng thật cần điền owner cụ thể/nhóm trực, kênh liên hệ, backup, thời điểm hiệu lực, RLS/retention và đầu ra QA. Khi thiếu A/DRI, không được coi change là fully approved.

## 30. SQL ví dụ: hai metric versions từ cùng nguồn canonical

Giả định một bảng `booking_start_canonical` với **một hàng duy nhất trên mỗi booking start hợp lệ**, cùng `booking_id`, `region_at_start`, `booking_started_at` và `first_valid_confirmed_at`. Đây là **SQL kiểu PostgreSQL minh họa**, không truy vấn dữ liệu doanh nghiệp.

~~~sql
-- Educational example: do not execute against production
-- without approved metric contract and permissions.
WITH base AS (
    SELECT
        booking_id,
        region_at_start AS region,
        booking_started_at,
        first_valid_confirmed_at,
        DATE_TRUNC(
            'week',
            booking_started_at
                AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )::date AS cohort_week
    FROM booking_start_canonical
    WHERE booking_started_at >=
          TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND booking_started_at <
          TIMESTAMPTZ '2026-11-16 00:00:00+07'
      -- Source watermark, valid ID, eligibility,
      -- 48h maturity are enforced upstream.
),
scored AS (
    SELECT
        cohort_week,
        region,
        booking_id,
        CASE
            WHEN first_valid_confirmed_at >=
                    booking_started_at
             AND first_valid_confirmed_at <=
                    booking_started_at + INTERVAL '24 hours'
            THEN 1 ELSE 0
        END AS has_confirmed_24h,
        CASE
            WHEN first_valid_confirmed_at >=
                    booking_started_at
             AND first_valid_confirmed_at <=
                    booking_started_at + INTERVAL '48 hours'
            THEN 1 ELSE 0
        END AS has_confirmed_48h
    FROM base
)
SELECT
    cohort_week,
    region,
    COUNT(*) AS unique_starts,
    SUM(has_confirmed_24h) AS confirmed_24h,
    SUM(has_confirmed_48h) AS confirmed_48h,
    SUM(has_confirmed_24h)::numeric
        / NULLIF(COUNT(*), 0) AS rate_v1_24h,
    SUM(has_confirmed_48h)::numeric
        / NULLIF(COUNT(*), 0) AS rate_v2_48h
FROM scored
GROUP BY cohort_week, region
ORDER BY cohort_week, region;
~~~

### 30.1. Giới hạn rất quan trọng của SQL mẫu

- `COUNT(*)` chỉ hợp lệ nếu bảng thực sự **một hàng trên mỗi booking start**; cần unique key test trước. Nếu không, dùng canonical model hợp lệ chứ không chữa bằng `COUNT(DISTINCT)` tùy tiện.
- `first_valid_confirmed_at` phải được xác định đúng rule với canceled/reopened bookings.
- SQL giả định timestamp with time zone; sử dụng `AT TIME ZONE` và boundary theo timezone đã thống nhất.
- Query không tự chứng minh completeness của confirmations tới 48h; cần source watermark.
- Chưa xử lý late-arriving changes có thể sửa lịch sử.
- Query chỉ tính cohort đã xác định; không có bằng chứng causal hoặc representativeness của mọi người dùng.
- Một thay đổi SQL tối ưu hóa phải giữ kết quả **parity** với contract cùng version.

### 30.2. Một query đối soát tổng tuần

~~~sql
-- weekly_24h_48h: illustrative certified aggregate table
SELECT
    cohort_week,
    SUM(unique_starts) AS denominator,
    SUM(confirmed_24h) AS numerator_v1,
    SUM(confirmed_48h) AS numerator_v2,
    SUM(confirmed_24h)::numeric
      / NULLIF(SUM(unique_starts), 0) AS rate_v1,
    SUM(confirmed_48h)::numeric
      / NULLIF(SUM(unique_starts), 0) AS rate_v2
FROM weekly_24h_48h
GROUP BY cohort_week
ORDER BY cohort_week;
~~~

Đây là công thức **weighted pooled rate**, tránh lấy `AVG(rate_v1)` qua các vùng với denominator khác nhau.

## 31. Notebook pandas: dựng dữ liệu case chính trong bộ nhớ

Các khối Python dưới đây là **mẫu để người học chạy theo thứ tự**, không cần API hoặc file ngoài. Chúng **không được thực thi trong quá trình soạn bài**; các `assert` là điểm đối soát của dữ liệu hư cấu, không phải một kiểm thử hệ thống công ty.

### 31.1. Tập hợp bốn hàng cohort đã chuẩn hóa

~~~python
import numpy as np
import pandas as pd

cohort_rows = [
    ("2026-11-02", "Bắc", 240, 174, 192),
    ("2026-11-02", "Nam", 160, 104, 120),
    ("2026-11-09", "Bắc", 300, 225, 252),
    ("2026-11-09", "Nam", 200, 130, 156),
]

cohorts = pd.DataFrame(
    cohort_rows,
    columns=[
        "cohort_week",
        "region",
        "unique_starts",
        "confirmed_24h",
        "confirmed_48h",
    ],
)

cohorts["cohort_week"] = pd.to_datetime(
    cohorts["cohort_week"]
)

assert cohorts.shape == (4, 5)
assert not cohorts.duplicated(
    ["cohort_week", "region"]
).any()

counts = cohorts[
    ["unique_starts", "confirmed_24h", "confirmed_48h"]
]

assert counts.notna().all().all()
assert counts.ge(0).all().all()
assert (
    cohorts["confirmed_24h"]
    <= cohorts["confirmed_48h"]
).all()
assert (
    cohorts["confirmed_48h"]
    <= cohorts["unique_starts"]
).all()

print(cohorts.to_string(index=False))
~~~

**Không dùng bảng bốn hàng để khẳng định đã dedup raw event logs.** Unique grain ở bảng tổng và unique booking ID ở bảng canonical là **hai checks khác nhau**; cần cả hai khi triển khai.

### 31.2. Kiểm maturity của cửa sổ 48 giờ

~~~python
SNAPSHOT_AS_OF = pd.Timestamp(
    "2026-11-18 09:00:00",
    tz="Asia/Ho_Chi_Minh",
)
LAST_POSSIBLE_START = pd.Timestamp(
    "2026-11-15 23:59:00",
    tz="Asia/Ho_Chi_Minh",
)

last_48h_completion = (
    LAST_POSSIBLE_START
    + pd.Timedelta(hours=48)
)

assert (
    last_48h_completion < SNAPSHOT_AS_OF
)
~~~

Đây mới là **calendar-time maturity**. Ngoài ra cần watermark nguồn và bảo đảm không có first confirmation events bị thiếu do late ingestion; snapshot trễ không chứng minh pipeline đã đầy đủ.

## 32. Notebook: tính hai phiên bản và chặn so sánh sai

### 32.1. Kết quả tuần

~~~python
weekly = (
    cohorts.groupby(
        "cohort_week", as_index=False
    )[
        [
            "unique_starts",
            "confirmed_24h",
            "confirmed_48h",
        ]
    ].sum()
)

weekly["rate_v1"] = (
    weekly["confirmed_24h"]
    / weekly["unique_starts"]
)
weekly["rate_v2"] = (
    weekly["confirmed_48h"]
    / weekly["unique_starts"]
)
weekly["gap_pp"] = (
    100*(weekly["rate_v2"]-weekly["rate_v1"])
)

assert weekly.shape == (2, 7)
assert weekly["unique_starts"].tolist() == [400, 500]
assert weekly["confirmed_24h"].tolist() == [278, 355]
assert weekly["confirmed_48h"].tolist() == [312, 408]
assert np.allclose(
    weekly["rate_v1"].to_numpy(),
    [0.695, 0.710],
)
assert np.allclose(
    weekly["rate_v2"].to_numpy(),
    [0.780, 0.816],
)
assert np.allclose(
    weekly["gap_pp"].to_numpy(),
    [8.5, 10.6],
)

print(weekly.round(5).to_string(index=False))
~~~

Các số `gap_pp` đo **sự chênh định nghĩa trong cùng cohort**. Không gọi đây là tác động của một thay đổi sản phẩm.

### 32.2. Sai lệch khi nối phiên bản

~~~python
w1_v1 = float(weekly["rate_v1"].iloc[0])
w2_v1 = float(weekly["rate_v1"].iloc[1])
w1_v2 = float(weekly["rate_v2"].iloc[0])
w2_v2 = float(weekly["rate_v2"].iloc[1])

delta_v1_pp = 100*(w2_v1-w1_v1)
delta_v2_pp = 100*(w2_v2-w1_v2)
mixed_delta_pp = 100*(w2_v2-w1_v1)

assert np.isclose(delta_v1_pp, 1.5)
assert np.isclose(delta_v2_pp, 3.6)
assert np.isclose(mixed_delta_pp, 12.1)
assert np.isclose(
    mixed_delta_pp-delta_v1_pp, 10.6
)
assert np.isclose(
    mixed_delta_pp-delta_v2_pp, 8.5
)

print({
    "valid_v1_delta_pp": delta_v1_pp,
    "valid_v2_delta_pp": delta_v2_pp,
    "invalid_mixed_delta_pp": mixed_delta_pp,
})
~~~

Không đưa `mixed_delta_pp` lên dashboard như growth. Giá trị được tính **chỉ để dạy phát hiện metric structural break**.

### 32.3. Kiểm tính tương thích bằng metadata

~~~python
metric_metadata = {
    "booking_confirmation_24h_rate_v1": {
        "window_hours": 24,
        "denominator": "unique_booking_starts",
        "cohort": "booking_start_week_VN",
    },
    "booking_confirmation_48h_rate_v2": {
        "window_hours": 48,
        "denominator": "unique_booking_starts",
        "cohort": "booking_start_week_VN",
    },
}

def comparable_metric_ids(left_id, right_id):
    left = metric_metadata[left_id]
    right = metric_metadata[right_id]

    return (
        left["window_hours"] == right["window_hours"]
        and left["denominator"] == right["denominator"]
        and left["cohort"] == right["cohort"]
    )

assert comparable_metric_ids(
    "booking_confirmation_24h_rate_v1",
    "booking_confirmation_24h_rate_v1",
)
assert not comparable_metric_ids(
    "booking_confirmation_24h_rate_v1",
    "booking_confirmation_48h_rate_v2",
)
~~~

Trong production phải kiểm thêm eligibility, event semantics, status mapping, timezone, data maturity, source version và historical treatment. Metadata trên chỉ là **guardrail tối thiểu**.

## 33. Notebook: phân rã theo vùng và đúng mẫu số

~~~python
cohorts["rate_v1"] = (
    cohorts["confirmed_24h"]
    / cohorts["unique_starts"]
)
cohorts["rate_v2"] = (
    cohorts["confirmed_48h"]
    / cohorts["unique_starts"]
)
cohorts["gap_pp"] = (
    100*(cohorts["rate_v2"]-cohorts["rate_v1"])
)

assert np.allclose(
    cohorts["rate_v1"].to_numpy(),
    [174/240, 104/160, 225/300, 130/200],
)
assert np.allclose(
    cohorts["rate_v2"].to_numpy(),
    [192/240, 120/160, 252/300, 156/200],
)
assert np.allclose(
    cohorts["gap_pp"].to_numpy(),
    [7.5, 10.0, 9.0, 13.0],
)

print(cohorts[[
    "cohort_week", "region",
    "rate_v1", "rate_v2", "gap_pp",
]].round(4).to_string(index=False))
~~~

### 33.1. Weighted rate thay vì AVG(region rates)

~~~python
w2_rows = cohorts.loc[
    cohorts["cohort_week"].eq(
        pd.Timestamp("2026-11-09")
    )
].copy()

wrong_v1 = float(w2_rows["rate_v1"].mean())
correct_v1 = float(
    w2_rows["confirmed_24h"].sum()
    / w2_rows["unique_starts"].sum()
)
wrong_v2 = float(w2_rows["rate_v2"].mean())
correct_v2 = float(
    w2_rows["confirmed_48h"].sum()
    / w2_rows["unique_starts"].sum()
)

assert np.isclose(wrong_v1, 0.70)
assert np.isclose(correct_v1, 0.71)
assert np.isclose(wrong_v2, 0.81)
assert np.isclose(correct_v2, 0.816)
~~~

`AVG(rate)` chỉ hợp lệ nếu câu hỏi thật sự là **trung bình các vùng trọng số ngang nhau**, không phải tỷ lệ trên booking starts tổng. Đặt tên hai metrics khác nhau nếu cả hai đều được dùng.

### 33.2. Tỷ lệ gộp cả hai tuần

~~~python
n_starts = int(cohorts["unique_starts"].sum())
n_confirmed24 = int(cohorts["confirmed_24h"].sum())
n_confirmed48 = int(cohorts["confirmed_48h"].sum())

assert n_starts == 900
assert n_confirmed24 == 633
assert n_confirmed48 == 720

assert np.isclose(n_confirmed24/n_starts, 633/900)
assert np.isclose(n_confirmed48/n_starts, 0.80)
~~~

Hai tuần gộp cho v1 khoảng **70,3333%**, v2 **80%** trên 900 starts. Đó không phải trung bình không trọng số của hai tỷ lệ tuần (400 và 500 có quy mô khác nhau), càng không phải tỷ lệ tất cả users.

## 34. Notebook: sửa duplicate nhưng giữ semantic contract v1

**Mini-case độc lập**: 20 bản sao starts ở W2 vùng Nam, trong đó 10 bản sao confirmed24h. Không sửa cohort chuẩn dùng để học v2.

~~~python
clean_w2_starts = int(
    weekly["unique_starts"].iloc[1]
)
clean_w2_confirmed24 = int(
    weekly["confirmed_24h"].iloc[1]
)

duplicate_rows = 20
duplicate_confirmed_rows = 10

raw_starts = clean_w2_starts + duplicate_rows
raw_confirmed = (
    clean_w2_confirmed24 + duplicate_confirmed_rows
)

raw_rate = raw_confirmed/raw_starts
corrected_rate = (
    clean_w2_confirmed24/clean_w2_starts
)
correction_delta_pp = (
    100*(corrected_rate-raw_rate)
)

assert raw_starts == 520
assert raw_confirmed == 365
assert np.isclose(raw_rate, 365/520)
assert np.isclose(corrected_rate, 355/500)
assert np.isclose(
    correction_delta_pp,
    0.8076923076923077,
)

restatement_record = {
    "incident_id": "SIM-INC-001",
    "metric_id": "booking_confirmation_24h_rate_v1",
    "change_type": "data_correction",
    "raw_numerator": 365,
    "raw_denominator": 520,
    "corrected_numerator": 355,
    "corrected_denominator": 500,
    "semantic_contract_changed": False,
}

assert (
    restatement_record["semantic_contract_changed"]
    is False
)
~~~

Đây là object **trong bộ nhớ**, không ghi file/incident thật. Trong công việc, record cần thêm owner, before/after snapshot, affected reports, approvals và trạng thái communication. Không ghi “conversion được cải thiện 0,8077pp”, vì đây là **restatement lỗi nhập liệu**.

## 35. Notebook: thử ranh giới 24 giờ và 48 giờ

Bộ **bốn booking mini-case dưới đây độc lập** với bảng aggregate 900 starts, được dựng riêng để test boundary handling, **không cộng** vào W1/W2.

| ID giả định | Start | First valid confirmation | Expected 24h | Expected 48h |
|---|---|---|---|---|
| B01 | 02/11 08:00 | **03/11 08:00 đúng 24h** | Có | Có |
| B02 | 02/11 08:00 | **04/11 08:00 đúng 48h** | Không | Có |
| B03 | 02/11 08:00 | 04/11 08:01 (**48h+1 phút**) | Không | Không |
| B04 | 02/11 08:00 | Chưa ghi nhận | Không | Không |

Các mốc thời gian đều theo **Asia/Ho_Chi_Minh**.

~~~python
boundary_rows = [
    (
        "B01",
        "2026-11-02T08:00:00+07:00",
        "2026-11-03T08:00:00+07:00",
    ),
    (
        "B02",
        "2026-11-02T08:00:00+07:00",
        "2026-11-04T08:00:00+07:00",
    ),
    (
        "B03",
        "2026-11-02T08:00:00+07:00",
        "2026-11-04T08:01:00+07:00",
    ),
    (
        "B04",
        "2026-11-02T08:00:00+07:00",
        None,
    ),
]

boundary = pd.DataFrame(
    boundary_rows,
    columns=[
        "booking_id",
        "booking_started_at",
        "first_confirmed_at",
    ],
)

for column in [
    "booking_started_at", "first_confirmed_at"
]:
    boundary[column] = (
        pd.to_datetime(
            boundary[column],
            utc=True,
        )
        .dt.tz_convert(
            "Asia/Ho_Chi_Minh"
        )
    )

hours_to_confirmation = (
    (
        boundary["first_confirmed_at"]
        - boundary["booking_started_at"]
    ).dt.total_seconds()/3600
)

valid_order = hours_to_confirmation.ge(0)

boundary["confirmed_24h"] = (
    valid_order
    & hours_to_confirmation.le(24)
)

boundary["confirmed_48h"] = (
    valid_order
    & hours_to_confirmation.le(48)
)

assert boundary["confirmed_24h"].tolist() == [
    True, False, False, False
]

assert boundary["confirmed_48h"].tolist() == [
    True, True, False, False
]

assert boundary["booking_id"].is_unique
~~~

Quy ước minh họa tính **đúng tại ngưỡng** là hợp lệ. Nếu tổ chức chọn khác, phải sửa contract và golden tests cùng lúc; không đổi mỗi toán tử trong SQL mà để tooltip cũ.

### 35.1. Các trường hợp biên khác cần có trong production test

- Confirmation timestamp **trước** start do clock skew hoặc lỗi ETL.
- Một booking có nhiều confirmed events, chỉ lấy **first valid**.
- Một booking bị reopened/canceled và policy có/không tính.
- Dữ liệu sau daylight-saving transitions ở vùng có đổi giờ; case Việt Nam không có DST.
- Event late arrival qua watermark, reprocessing và timezone conversions.
- Một user có nhiều booking IDs hoặc một booking ID bị tái sử dụng.
- Boundary window khi partial cohorts chưa đủ 48h.
- Confirmation event có processing time muộn nhưng event time trong 48h.

## 36. Notebook: kiểm dữ liệu trước khi publish

### 36.1. Hàm kiểm aggregate theo contract case

~~~python
def validate_cohort_aggregate(df):
    required = {
        "cohort_week", "region",
        "unique_starts",
        "confirmed_24h", "confirmed_48h",
    }

    if not required.issubset(df.columns):
        raise ValueError(
            "Missing required metric columns"
        )

    if df.duplicated([
        "cohort_week", "region"
    ]).any():
        raise ValueError(
            "Duplicate cohort-region grain"
        )

    nums = df[[
        "unique_starts",
        "confirmed_24h",
        "confirmed_48h",
    ]]

    if nums.isna().any().any():
        raise ValueError(
            "Missing counts"
        )

    if not np.isfinite(
        nums.to_numpy(dtype=float)
    ).all():
        raise ValueError(
            "Nonfinite counts"
        )

    if nums.lt(0).any().any():
        raise ValueError(
            "Negative counts"
        )

    if (
        df["confirmed_24h"]
        > df["confirmed_48h"]
    ).any():
        raise ValueError(
            "24h confirmations exceed 48h"
        )

    if (
        df["confirmed_48h"]
        > df["unique_starts"]
    ).any():
        raise ValueError(
            "48h confirmations exceed starts"
        )

    return True


assert validate_cohort_aggregate(cohorts)

invalid = cohorts.copy()

invalid.loc[
    0, "confirmed_48h"
] = 300

try:
    validate_cohort_aggregate(invalid)
except ValueError:
    invalid_rejected = True
else:
    invalid_rejected = False

assert invalid_rejected
~~~

Đây là kiểm **tính hợp lệ của bảng được dựng**, không xác nhận eligibility, event correctness, causal effect hoặc source completeness. Production còn cần data contract versions, event-ID uniqueness, reconciliation từ source và permission tests.

### 36.2. Safe denominator khi không có booking starts

~~~python
def safe_rate(
    numerator: pd.Series,
    denominator: pd.Series,
):
    return (
        numerator
        / denominator.replace(0, np.nan)
    )


test_num = pd.Series([0, 2])
test_den = pd.Series([0, 4])

result = safe_rate(test_num, test_den)

assert pd.isna(result.iloc[0])
assert np.isclose(
    result.iloc[1], 0.5
)
~~~

Một card “không có starts” nên hiển thị **N/A — no eligible bookings**. Nếu pipeline ngừng ingest, cần status **SOURCE_STALE**, không được lặng lẽ biến thành `0/0` rồi coi là bình thường.

### 36.3. RACI: một Accountable cho mỗi quyết định

~~~python
roles = [
    "business", "steward",
    "engineer", "dashboard", "oncall",
]

raci = pd.DataFrame(
    [
        ["Approve metric semantics", "A", "R", "C", "C", "I"],
        ["QA canonical pipeline", "C", "R", "A", "I", "I"],
        ["Release dashboard", "C", "R", "R", "A", "I"],
        ["Approve alert threshold", "C", "C", "R", "I", "A"],
    ],
    columns=["task"] + roles,
)

assert raci[roles].isin(
    ["R", "A", "C", "I"]
).all().all()

assert raci[roles].eq("A").sum(axis=1).eq(1).all()
assert raci[roles].eq("R").sum(axis=1).ge(1).all()

print(raci.to_string(index=False))
~~~

**Đúng một A không có nghĩa mọi hạng mục đều được trao cho người có thẩm quyền thật**; đó là điều kiện **rõ vai trò** của bảng mô phỏng, còn thẩm quyền phải xác minh với tổ chức.

## 37. Notebook: alert threshold migration và freshness

### 37.1. Kiểm alert rule theo metric version

~~~python
v1_threshold = 0.70
v2_threshold = 0.80

alert_v1 = (
    weekly["rate_v1"] < v1_threshold
)

alert_v2 = (
    weekly["rate_v2"] < v2_threshold
)

# Mục đích minh họa lỗi nếu giữ threshold cũ:
alert_v2_with_old_threshold = (
    weekly["rate_v2"] < v1_threshold
)

assert alert_v1.tolist() == [
    True, False
]

assert alert_v2.tolist() == [
    True, False
]

assert alert_v2_with_old_threshold.tolist() == [
    False, False
]
~~~

Ngưỡng 70% và 80% là **giả định riêng** cho bài. Chúng tình cờ phân loại W1/W2 giống nhau trong ví dụ, **không chứng minh hai policies tương đương**. Muốn đổi threshold cần owner xem histórico v2, base rates, risk, alert volume và false positives.

### 37.2. Watermark lag khác last refresh lag

~~~python
as_of_0900 = pd.Timestamp(
    "2026-11-18 09:00:00",
    tz="Asia/Ho_Chi_Minh",
)
source_watermark = pd.Timestamp(
    "2026-11-18 08:48:00",
    tz="Asia/Ho_Chi_Minh",
)

event_lag_0900_minutes = (
    as_of_0900-source_watermark
).total_seconds()/60

assert np.isclose(
    event_lag_0900_minutes, 12
)

as_of_0920 = (
    as_of_0900
    + pd.Timedelta(minutes=20)
)
ui_last_refresh = pd.Timestamp(
    "2026-11-18 09:19:00",
    tz="Asia/Ho_Chi_Minh",
)

event_lag_0920_minutes = (
    as_of_0920-source_watermark
).total_seconds()/60

ui_refresh_age_minutes = (
    as_of_0920-ui_last_refresh
).total_seconds()/60

assert np.isclose(
    event_lag_0920_minutes, 32
)

assert np.isclose(
    ui_refresh_age_minutes, 1
)

source_slo_minutes = 15

assert event_lag_0900_minutes <= source_slo_minutes
assert event_lag_0920_minutes > source_slo_minutes
~~~

Dù UI chỉ vừa refresh 1 phút trước, **source đã lag 32 phút**. Nếu dữ liệu đó dùng để vận hành tức thời, phải hiển thị stale/degraded. Với báo cáo tuần đã chốt, một SLO khác có thể thích hợp hơn; không áp 15 phút bắt buộc cho mọi KPI.

### 37.3. Tính SLI và error budget

~~~python
expected_checks = 200
healthy_checks = 197

slo_target = 0.995

actual_sli = healthy_checks/expected_checks

violating_checks = (
    expected_checks-healthy_checks
)

allowed_violations = round(
    (1-slo_target)*expected_checks
)

budget_consumed_pct = (
    100*violating_checks/allowed_violations
)

assert np.isclose(
    actual_sli, 0.985
)
assert violating_checks == 3
assert allowed_violations == 1
assert np.isclose(
    budget_consumed_pct, 300
)
assert actual_sli < slo_target
~~~

**98,5% actual SLI** thấp hơn **99,5% giả định SLO**; với 200 checks, chỉ có 1 bad check nằm trong allowance, còn 3 là vượt budget 2 checks. Các tỷ lệ này nói về **chất lượng cập nhật**, không về booking confirmation rate.

## 38. Notebook: trực quan hóa quá trình migration

### 38.1. Hai đường khác nghĩa, không nối thành một

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(9, 5))

weeks = weekly["cohort_week"]

ax.plot(
    weeks,
    100*weekly["rate_v1"],
    marker="o",
    label="v1: confirmed within 24h",
)

ax.plot(
    weeks,
    100*weekly["rate_v2"],
    marker="s",
    label="v2: confirmed within 48h",
)

ax.set_ylabel("Confirmed / unique starts (%)")
ax.set_xlabel("Cohort week")

ax.set_title(
    "Synthetic parallel metric versions"
)

ax.legend()
ax.grid(alpha=0.25)

plt.tight_layout()
plt.show()
~~~

Trình bày có hai line **không có nghĩa** hai versions là các treatment groups. Chúng đo **cùng cohort** bằng hai cửa sổ; v2 có numerator chứa v1 theo semantics.

### 38.2. Bảng reconciliation nên đi kèm chart

~~~python
parallel_table = weekly[
    [
        "cohort_week",
        "unique_starts",
        "confirmed_24h", "confirmed_48h",
        "rate_v1", "rate_v2", "gap_pp",
    ]
].copy()

parallel_table[
    "extra_confirmations_24_to_48h"
] = (
    parallel_table["confirmed_48h"]
    - parallel_table["confirmed_24h"]
)

assert parallel_table[
    "extra_confirmations_24_to_48h"
].tolist() == [34, 53]

print(
    parallel_table.round(4).to_string(index=False)
)
~~~

Đây là **đối soát thay đổi định nghĩa**, còn khi data correction, cần một bảng before/after cùng version. Tách hai kiểu diff giúp người xem biết mình đang đo **business meaning difference** hay **data repair difference**.

## 39. Kiểm tác động ngoài dashboard: experiment, forecast, quyết định

Một KPI có thể được dùng làm:

- **Primary outcome** của A/B test.
- **Guardrail** trong rollout sản phẩm.
- **Target** trong chiến lược quý.
- **Forecast label** trong mô hình dự báo.
- **Numerator** của một chỉ tiêu tài chính/hiệu quả khác.
- **Input** của quyết định nguồn lực.
- **Signal** kích hoạt rule/escalation.
- **Evidence** trong báo cáo đã xuất bản.

Nếu metric đổi 24h→48h, cần:

1. Xác định outcome mà **experiment đang diễn ra đã đăng ký**.
2. Không tự đổi primary outcome giữa thử nghiệm rồi tiếp tục giải thích p-value như thiết kế ban đầu.
3. Nếu muốn thêm 48h, xem như outcome bổ sung hoặc thay đổi được quản trị, có multiple testing và statistical plan.
4. Với forecast, label y đổi ⇒ xem lại training/test periods, model calibration và backtest.
5. Với target/bonus, thay thang đo ⇒ governance business, tránh tự công bố hoàn thành mục tiêu.
6. Với alert, đánh giá lại threshold và routing.
7. Với report lịch sử, ghi affected snapshots, migration strategy và người nhận.
8. Với decisions đã đưa ra, giữ decision log cùng metric version lúc quyết định.

### 39.1. Một dashboard không phải bằng chứng nhân quả

Tỷ lệ v2 cao hơn v1 trong cùng tuần vì **định nghĩa cửa sổ**, không phải vì sản phẩm cải thiện. Tỷ lệ v1 W2 cao hơn W1 1,5pp cũng chưa tự chứng minh hành động của nhóm nào gây thay đổi; cần thêm dữ liệu thiết kế kiểm soát hoặc quasi-experimental assumptions nếu câu hỏi yêu cầu nhân quả.

### 39.2. Vì sao nên viết caveat ngay trong giao diện?

Nếu “methodology changes” chỉ nằm trong một link tài liệu sâu, lãnh đạo có thể chụp screenshot sai và dùng trong quyết định. Có thể hiển thị:

> “Definition changed: confirmed ≤24h (v1) → confirmed ≤48h (v2). Historical comparisons only within the same version; backfill/review status available.”

Giao diện phải báo thay đổi **nơi người đọc có thể diễn giải metric**, không đợi họ mở phần chi tiết.

## 40. Quality-of-maintenance metrics và cải tiến liên tục

Để đánh giá trách nhiệm bảo trì, có thể theo dõi:

| Metric bảo trì | Ý nghĩa | Cảnh báo diễn giải |
|---|---|---|
| **Time to detect data incident** | Từ khi source lỗi đến khi phát hiện | Phụ thuộc cơ chế biết thời điểm bắt đầu |
| **Time to restore trustworthy metric** | Từ incident đến khi validated data lại usable | Job green ≠ metric đã đúng |
| **Stale dashboard ratio** | Tỷ lệ assets vượt freshness expectation | Phải xét từng dashboard type |
| **Unowned asset count** | Bao nhiêu tài sản không có owner | Có thể cần security/criticality review |
| **Metric definition drift** | Bao nhiêu báo cáo dùng copy/fork công thức | Chỉ tính khi đã inventory |
| **Unreviewed semantic changes** | Metric change không qua approval | Không xem mọi UI patch là semantic |
| **Backfill/reconciliation failures** | Số kỳ/counts không khớp | Cần phân loại incident severity |
| **Downstream consumer coverage** | Assets đã migrate / assets đủ điều kiện | 100% chỉ khi inventory đầy đủ |
| **Actionable alert fraction** | Alert cần xử lý sau adjudication | Không dùng để né incident hiếm quan trọng |
| **Dashboard task success** | Người dùng hoàn thành quyết định đúng | Không bằng số page views |
| **Accessibility success** | Task dùng keyboard/screen reader | Phụ thuộc mẫu người kiểm thử |
| **Retirement hygiene** | Assets cũ được tắt an toàn | Không xóa chỉ vì không có UI views |

Các con số về bảo trì cần định nghĩa unit, period, population và owner như KPI sản phẩm. Không thưởng việc **đóng nhiều incidents** mà bỏ qua chất lượng sửa gốc, hoặc giảm số alerts bằng cách tắt giám sát.

### 40.1. Ownership review có kết quả cụ thể

Một kỳ review tốt không kết thúc với “dashboard vẫn chạy”. Kết quả nên là một trong:

- **Keep as-is:** có người dùng, metric đúng, owner xác nhận.
- **Improve:** cần tăng quality, tốc độ, accessibility hoặc actionability.
- **Consolidate:** trùng nhiều assets/metric forks.
- **Migrate:** chuyển contract/version/source.
- **Deprecate:** không còn decision need hoặc source phù hợp.
- **Escalate:** không có owner, rủi ro compliance/security hoặc dữ liệu sai nghiêm trọng.

Ghi decision, owner, deadline và cách xác nhận hoàn tất.

## 41. Change record minh họa: một lần chuyển 24h sang 48h

Một decision/change memo cần **ghi rõ bối cảnh, lựa chọn, hệ quả**, không chỉ liệt kê tickets kỹ thuật.

### 41.1. Bản mô phỏng một change record

| Trường | Nội dung hư cấu |
|---|---|
| CR | **CR-2026-0118** (mã bài tập, không phải ticket thật) |
| Business question | Nên theo dõi starts được confirmed trong 48h thay vì 24h? |
| Reason | Owner muốn đánh giá một cửa sổ trải nghiệm rộng hơn |
| Current | `booking_confirmation_24h_rate_v1` |
| Proposed | `booking_confirmation_48h_rate_v2` |
| Scope | Same unique booking-start cohort/region; window đổi |
| Snapshot | **18/11/2026 09:00 +07** trong ví dụ |
| Golden v1 | W1 **278/400=69,5%**; W2 **355/500=71%** |
| Golden v2 | W1 **312/400=78%**; W2 **408/500=81,6%** |
| Impacted | Executive, exploration, exports, alert, experiment, forecast |
| Unaffected | Ticket backlog dashboard nếu không đọc rate booking |
| Historical policy | Giữ v1 cho audit, backfill v2 khi raw đủ hoặc break marker |
| Alert policy | Owner phải phê duyệt ngưỡng mới; không tự copy 70% |
| Risks | Maturity 48h, source lag, false improvement, data access |
| Technical acceptance | Parity/QA, nested windows, source reconciliation, no duplicates |
| User acceptance | Người xem diễn giải đúng v1/v2 và không báo +12,1pp |
| Approval | Business semantics; data QA; dashboard release; alert owner |
| Release strategy | Shadow → UAT → canary → cutover |
| Fallback | Khôi phục v1 validated hoặc ẩn KPI khi source degraded |
| Communication | Metric changelog, affected consumer list, FAQ/owner |
| Closure | Dual-run evidence, downstream confirmation, post-release review |

### 41.2. Memo ngắn cho người phê duyệt

> **Đề nghị:** chuyển KPI xác nhận booking từ within24h (v1) sang within48h (v2) vì mục tiêu đo trải nghiệm được đề xuất đã thay đổi. Trong tập booking hư cấu hai tuần, phiên bản v1 tăng từ **69,5% lên 71,0%** (+1,5 điểm phần trăm), còn v2 tăng từ **78,0% lên 81,6%** (+3,6 điểm). Nối W1 v1 với W2 v2 sẽ cho **+12,1 điểm**, một so sánh **không hợp lệ**. Hai phiên bản phải được chạy song song trên cùng nguồn đã chuẩn hóa; không xóa lịch sử v1 hoặc chuyển các alert/exports âm thầm. Đề nghị business owner phê duyệt định nghĩa mới và ngưỡng mục tiêu, data owner đối soát raw cohort/event timestamps, dashboard owner cập nhật labels/charts, on-call owner kiểm rule cảnh báo. Nếu thiếu 48h maturity, source watermark, quyền truy cập hoặc không đạt golden tests, **không phát hành v2 như certified KPI**. Nếu release lỗi, phải rollback đồng bộ bindings, alerts, exports hoặc gắn degraded khi không thể khôi phục v1 chính xác. Tình huống và số liệu hoàn toàn hư cấu; memo này chỉ minh họa phương pháp ra quyết định và trách nhiệm bảo trì.

### 41.3. Một quyết định đúng có thể là chưa migrate

Nếu doanh nghiệp vẫn cần **thời gian xác nhận trong 24h** vì trải nghiệm khách đòi phản hồi nhanh, không có lý do đổi KPI chính chỉ vì 48h cho tỷ lệ đẹp hơn. Có thể **giữ v1 là KPI nhanh, thêm v2 như metric bổ sung**, kèm tên rõ. Việc chọn metric phụ thuộc business decision và tác động tới khách, không phải số nào cao hơn.

### 41.4. Ai đóng CR?

Người triển khai code có thể hoàn tất nhiệm vụ kỹ thuật nhưng **closure** cần evidence:

- Semantic approval.
- Data tests và manual reconciliation.
- Dashboard UX/UAT sign-off.
- Alerts/exports migrated.
- Change notice đã tới đúng consumers.
- Không còn bản sao KPI cũ vô chủ trong critical flows.
- Lịch bảo trì và fallback tiếp tục có owner.

Không có bằng chứng thì nên giữ trạng thái **pending verification**, không tự báo completed.

## 42. Các sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Đổi 24h sang 48h nhưng giữ tên KPI | Hai phiên bản khác nghĩa bị nhầm | New semantic ID/version |
| Nối W1v1 với W2v2 | Báo tăng +12,1pp giả | Backfill/parallel series/break |
| Gọi gap v2−v1 là uplift sản phẩm | Kết luận nhân quả sai | Difference in measurement definition |
| Tính AVG region rates | Tỷ lệ pooled sai | SUM numerators / SUM denominators |
| Đổi cả denominator và window không ghi | Không tách nguyên nhân | Contract/controlled bridge analysis |
| Đổi chart label nhưng quên export | Người nhận vẫn đọc sai | Impact register + downstream UAT |
| Giữ threshold70 cho v2 mặc định | Alert volume thay vô ý | Recalibration và rule approval |
| Dùng cùng version cho metric và UI | Không audit được | Separate semantic, model, UI, alert versions |
| Gọi data correction là semantic v2 | Làm mất căn cứ so sánh | Restatement, keep semantic contract |
| Sửa dữ liệu lịch sử không thông báo | Báo cáo cũ/mới xung đột | Correction log và affected recipients |
| Tự `fillna(0)` khi pipeline stale | False zero | Missing/degraded state |
| Event timestamp thay ingestion timestamp | Gán cohort sai | Event-time contract và watermark |
| Đo 48h trên cohort chưa mature | Tỷ lệ thấp giả | Eligibility/maturity gate |
| Dùng screenshot làm bằng chứng duy nhất | Thiếu lineage/snapshot | Metric ID, data version, SQL/evidence |
| Chỉ test số tổng, bỏ subgroup | Lỗi vùng/kênh bị che | Drilldown reconciliation |
| Chỉ kiểm SQL, bỏ UI | Tooltip/version sai | User acceptance |
| Thêm target vào chart không có owner | Quy tắc thiếu thẩm quyền | Business KPI owner approval |
| Một CR không có người A | Mất trách nhiệm | Single accountable decision owner |
| “Data team sẽ sửa” | Không có DRI/bàn giao | Assign owner, backup, deadline |
| Người viết query tự duyệt mục tiêu | Xung đột role | Separate business meaning and technical QA |
| Canary không gắn version | Hai nhóm thấy hai số cùng tên | Explicit version and release scope |
| Rollback chỉ đảo nhãn | SQL/alerts vẫn sai | Atomic or coordinated rollback |
| Source lag32m nhưng UI refresh1m | Mức độ tươi giả | Show watermark and data SLO |
| SLO report chỉ nhìn business KPI | Không biết dữ liệu có khỏe | Separate data and business status |
| Đếm 197/200 đúng nhưng báo đạt99,5% | Sai error budget | Compute SLI98,5% |
| Xóa dashboard sau 120 ngày không có UI views | Gãy scheduled export/API | Inventory automation dependencies |
| Archive giữ mọi PII vô hạn | Rủi ro privacy | Retention and minimization policy |
| Đổi primary outcome giữa A/B test | P-value/estimand bị xáo | Experiment governance |
| Rerun forecast với label mới rồi so trực tiếp loss | Không cùng target | Retrain/backtest/version |
| Xử lý mọi anomaly như incident kinh doanh | Triaging sai | Check data health vs business event |
| Coi 4 aggregate rows đã chứng minh dedup | Tin tưởng quá mức | Raw canonical unique ID QA |
| Bỏ qua small-cell/RLS khi thêm drilldown | Rủi ro tái nhận diện | Permission and privacy review |
| Chỉ dùng page views để đánh giá dashboard | Không đo decision value | Task success/decision outcomes |
| Dùng dashboard hư cấu như KPI công ty | Sai provenance | Label synthetic and limitations |

### 42.1. Ba câu hỏi trước mọi nút “Publish”

1. **Có chắc business meaning này đã được chốt và người xem hiểu đúng?**
2. **Có chắc dữ liệu, lịch sử và tất cả consumer bị ảnh hưởng đã được kiểm?**
3. **Nếu dữ liệu sai ngay sau khi publish, ai dừng, ai thông báo và cách khôi phục thế nào?**

Nếu chưa trả lời được, **đừng xem changelog hoặc việc lưu SQL thành công là tiêu chí đủ để phát hành**.

## 43. Bài tập thực hành

### Đề bài

Dùng **bộ cohort hư cấu chính** W1 (**02–08/11/2026**) và W2 (**09–15/11/2026**) với bốn dòng Bắc/Nam, snapshot **18/11/2026 09:00 +07**, trừ câu ghi rõ **mini-case độc lập**. Các số booking là **unique booking starts**, confirmed24h/48h là xác nhận trong khoảng thời gian tương ứng. Mọi tỷ lệ phải ghi rõ **tử số, mẫu số, phiên bản và kỳ**. Các số trong bài **không là KPI thật**. Với câu hỏi về dữ liệu kỹ thuật/nhân quả không có đủ chứng cứ, hãy nêu **bằng chứng cần thêm** thay vì suy diễn.

1. Vì sao dashboard cần được quản trị như một sản phẩm có vòng đời, không chỉ là một file chart?
2. Phân biệt **biến động giá trị KPI** và **thay đổi định nghĩa KPI**.
3. Đổi cửa sổ xác nhận 24h thành 48h là loại change gì?
4. Sửa 20 dòng booking starts bị nhân bản nhưng giữ công thức 24h là loại change gì?
5. Thêm tooltip giải thích mẫu số nhưng không đổi metric có nhất thiết tạo semantic v2 không?
6. Phân biệt metric semantic version, data revision, dashboard release và alert rule version.
7. Giải thích vai trò của business metric owner.
8. Giải thích vai trò của data steward/analyst.
9. Giải thích vai trò của data engineering owner.
10. Giải thích vai trò của dashboard owner.
11. Giải thích vai trò alert/on-call owner và security/privacy owner.
12. Trong RACI, R, A, C, I nghĩa là gì?
13. Vì sao mỗi quyết định phê duyệt nên có đúng một Accountable?
14. Một change request tối thiểu nên ghi những trường nào?
15. Định nghĩa **grain** và **denominator** của hai metric versions trong case.
16. Viết numerator của v1 và v2, nêu chính xác điểm khác nhau.
17. Vì sao v2 cần ít nhất 48h maturity trước khi chốt cohort?
18. Đơn vị và thời gian của cohort chính là gì?
19. Nêu các giá trị starts/confirmed24h/confirmed48h của W1 vùng Bắc.
20. Nêu các giá trị tương ứng của W1 vùng Nam.
21. Nêu các giá trị tương ứng của W2 vùng Bắc.
22. Nêu các giá trị tương ứng của W2 vùng Nam.
23. Tính tổng starts và confirmed24h của W1.
24. Tính v1 confirmation rate W1.
25. Tính tổng confirmed48h và rate v2 W1.
26. Tính starts, confirmed24h và confirmed48h của W2.
27. Tính v1 confirmation rate W2.
28. Tính v2 confirmation rate W2.
29. Tính Δ theo tuần của v1 bằng **điểm phần trăm**.
30. Tính Δ theo tuần của v2 bằng **điểm phần trăm**.
31. Nếu nhầm W1 v1 với W2 v2, báo tăng bao nhiêu pp và vì sao không hợp lệ?
32. Chênh v2−v1 của W1 là bao nhiêu pp và bao nhiêu confirmations?
33. Chênh v2−v1 của W2 là bao nhiêu pp và bao nhiêu confirmations?
34. Phân rã +12,1pp sai thành +1,5pp biến động v1 và phần nào?
35. Phân rã +12,1pp sai theo v2: chênh định nghĩa W1 và biến động v2 bằng bao nhiêu?
36. Tính v1/v2 của vùng Bắc ở hai tuần.
37. Tính v1/v2 của vùng Nam ở hai tuần.
38. Tại W2, chênh v2−v1 của Bắc và Nam có bằng nhau không?
39. Tính trung bình **không trọng số** rates v1 của hai vùng ở W2.
40. Tính pooled v1 W2 đúng cách và giải thích khác trung bình không trọng số.
41. Tính trung bình không trọng số v2 W2 và pooled v2 W2.
42. Tính v1 trên cả hai tuần gộp từ tử/mẫu.
43. Tính v2 trên cả hai tuần gộp từ tử/mẫu.
44. Vì sao v2≥v1 trên cùng cohort là bất biến trong case, và khi nào có thể không áp dụng?
45. Một confirmation đúng **24h** từ start thuộc numerator của version nào?
46. Một confirmation đúng **48h** từ start thuộc numerator của version nào?
47. Một confirmation sau **48h+1 phút** có được tính vào v1/v2 không?
48. Vì sao không thể xác minh event duplicates thật từ bốn dòng aggregate?
49. **Mini-case duplicate:** tính raw starts/confirmed24h W2 khi cộng 20 copies, gồm 10 confirmed24h.
50. Tính rate sai trước dedup và rate đúng sau dedup trong mini-case.
51. Tính delta pp do restatement và vì sao không gọi là uplift kinh doanh.
52. Khi nào nên **backfill v2** cho lịch sử, khi nào chỉ nên đánh dấu structural break?
53. Phân biệt parity testing cùng contract với difference testing giữa v1/v2.
54. Một migration có 48h metric chưa đủ maturity nhưng card đã hiển thị xanh. Cần làm gì?
55. Target/alert v1 dưới70%: W1/W2 có trigger không?
56. Target/alert v2 dưới80%: W1/W2 có trigger không?
57. Nếu áp nguyên ngưỡng70% lên v2, W1/W2 có trigger không? Có nên tự giữ threshold?
58. Nêu ba phụ thuộc downstream dễ bị quên khi migrate metric ngoài dashboard chính.
59. Vì sao không đổi primary outcome của A/B test giữa thử nghiệm mà không qua review?
60. Phân biệt event time, ingestion time, source watermark và dashboard last refresh.
61. **Mini-case freshness:** tại 09:00, source watermark 08:48 thì lag bao nhiêu; với SLO≤15m có đạt không?
62. Đến 09:20 watermark vẫn08:48 nhưng UI refresh09:19, dữ liệu còn tươi không?
63. **Mini-case SLO:** trong 200 checks có197 healthy, target99,5%, actual SLI bằng bao nhiêu?
64. Tính số violations được phép và phần trăm error budget đã dùng ở mini-case trên.
65. Vì sao chỉ nhìn số lượt mở dashboard không đủ đánh giá giá trị bảo trì?
66. Một dashboard không có UI views 120 ngày nhưng có scheduled export. Có nên xóa ngay không, và phải kiểm gì?
67. Nêu ba tình huống cần rollback/ẩn KPI sau release.
68. Viết năm bước quan trọng khi xử lý data incident làm KPI lịch sử sai.
69. Viết những thông tin tối thiểu trong một thông báo chuyển KPI v1→v2 cho người ra quyết định.
70. Viết một **decision memo 8–12 câu** phân biệt semantic migration với duplicate restatement, sử dụng các số W1/W2, nêu trách nhiệm phê duyệt, ảnh hưởng downstream, quy tắc so sánh và kế hoạch bảo trì.

## 44. Gợi ý tự đối chiếu và đáp án

Tất cả đáp án chỉ áp dụng cho **case hư cấu đã khai báo**, không phải số liệu/alert/owner của công ty. Các **mini-case duplicates, timestamp boundaries và freshness/SLO** là bài toán riêng, không cộng chung với dữ liệu cohort chính.

1. Dashboard có nguồn, KPI contract, consumers, refresh, permission và alerts nên còn phát sinh **chi phí và rủi ro bảo trì sau phát hành**. Nếu không có owner, một chart vẫn có thể được đọc dù business definition đã sai.
2. **Value change:** cùng định nghĩa metric, dữ liệu/kỳ khác nên số khác. **Definition change:** numerator, denominator, window, population hoặc logic thay đổi; giá trị mới không tự so được với cũ.
3. Đó là **breaking semantic change**, vì cửa sổ outcome đổi 24→48h và numerator có thể tăng; tạo v2 và migration/communication.
4. Đó là **data correction/restatement** của metric v1, không đổi business meaning; cần audit và sửa/đối soát downstream.
5. **Không nhất thiết.** Chỉnh diễn đạt đúng nghĩa, không thay calculation có thể là dashboard presentation patch; kiểm UI/accessibility và version release phù hợp.
6. **Semantic version:** metric đo gì; **data revision:** implementation/correction; **dashboard release:** UI/filters/metric binding; **alert version:** threshold/routing/logic. Thêm snapshot/as-of để biết lần xuất số.
7. Business owner quyết **metric phản ánh mục tiêu nào**, target, chính sách và chấp thuận semantic change, chịu trách nhiệm về business meaning.
8. Data steward/analyst viết metric contract, kiểm numerators/denominators, lineage, coverage, comparability, thử nghiệm UAT và hướng dẫn diễn giải.
9. Data engineering owner đảm bảo nguồn, transforms, canonical grain, pipelines, freshness, data quality tests, restore/backfill và phát hiện lỗi.
10. Dashboard owner lo giao diện, permissions, version, defaults, tooltips, exports/links, feedback người dùng, adoption và retirement plan.
11. On-call/alert owner duyệt rule, escalation, monitoring và incident routing theo thẩm quyền. Security/privacy owner đánh giá least privilege, RLS, PII, retention/export.
12. **R:** Responsible thực hiện; **A:** Accountable chịu trách nhiệm cuối/phê duyệt; **C:** Consulted được hỏi; **I:** Informed được báo.
13. Tránh mơ hồ “ai cũng chịu trách nhiệm” hoặc không ai quyết định. Có thể nhiều R nhưng nên có **một A cho một quyết định** với đúng thẩm quyền.
14. CR cần ID, requester, business reason, metric cũ/mới và contract, loại change, owner/RACI, impacted assets, risk/quality/approvals, history, rollout/rollback, communication và review date.
15. Grain là **một eligible unique booking start theo cohort start week**; denominator mỗi kỳ là **số unique booking starts hợp lệ**, giống nhau ở v1/v2 của case.
16. V1 là số starts có first valid confirmation **≤24h** kể từ start; v2 số starts confirmed **≤48h**. Time origin/population không đổi; chỉ mở cửa sổ theo dõi.
17. Booking cuối tuần phải có đủ **48h kể từ start** và dữ liệu confirmation phải về đủ theo watermark; nếu không, numerator v2 bị thiếu có hệ thống.
18. Hai cohort **02–08/11 và 09–15/11/2026**, vùng Bắc/Nam; snapshot giả định **18/11/2026 09:00 +07**, timezone Asia/Ho_Chi_Minh.
19. W1 Bắc **240 starts**, **174 confirmed24h**, **192 confirmed48h**.
20. W1 Nam **160 starts**, **104 confirmed24h**, **120 confirmed48h**.
21. W2 Bắc **300 starts**, **225 confirmed24h**, **252 confirmed48h**.
22. W2 Nam **200 starts**, **130 confirmed24h**, **156 confirmed48h**.
23. W1 starts \(240+160=\boxed{400}\), confirmed24h \(174+104=\boxed{278}\).
24. V1 W1 \(278/400=\boxed{69,5\%}\).
25. W1 confirmed48h \(192+120=\boxed{312}\), v2 rate \(312/400=\boxed{78,0\%}\).
26. W2 starts \(300+200=\boxed{500}\), confirmed24h \(225+130=\boxed{355}\), confirmed48h \(252+156=\boxed{408}\).
27. V1 W2 \(355/500=\boxed{71,0\%}\).
28. V2 W2 \(408/500=\boxed{81,6\%}\).
29. V1 cùng định nghĩa: \(71,0-69,5=\boxed{+1,5\text{ pp}}\).
30. V2 cùng định nghĩa: \(81,6-78,0=\boxed{+3,6\text{ pp}}\).
31. Nối W1v1 với W2v2 là \(81,6-69,5=\boxed{+12,1\text{ pp}}\). Không hợp lệ vì thay cửa sổ outcome, không cùng metric.
32. W1 v2−v1 =\(78,0-69,5=\boxed{8,5\text{ pp}}\). Số confirmations thêm =\(312-278=\boxed{34}\).
33. W2 v2−v1 =\(81,6-71,0=\boxed{10,6\text{ pp}}\). Số confirmations thêm =\(408-355=\boxed{53}\).
34. \(+12,1\text{ pp}=+1,5\text{ pp}\) biến động W1→W2 theo v1 **+10,6pp gap definition tại W2**. Đây là đẳng thức số, không phải causal decomposition.
35. \(+12,1\text{ pp}=+8,5\text{ pp gap v2−v1 tại W1}+3,6\text{ pp biến động theo v2}\). Hai phần khác mục34 nhưng cùng tổng do điểm so khác.
36. **Bắc:** W1 v1 \(174/240=72,5\%\), v2 \(192/240=80\%\); W2 v1 \(225/300=75\%\), v2 \(252/300=84\%\).
37. **Nam:** W1 v1 \(104/160=65\%\), v2 \(120/160=75\%\); W2 v1 \(130/200=65\%\), v2 \(156/200=78\%\).
38. **Không bằng.** W2 Bắc \(84-75=\boxed{9\text{ pp}}\); Nam \(78-65=\boxed{13\text{ pp}}\). Không tự lấy một offset cố định để bridge.
39. AVG không trọng số v1 W2 \((75\%+65\%)/2=\boxed{70\%}\). Nó đang coi Bắc/Nam có trọng số bằng nhau dù starts300/200.
40. Pooled v1 W2 \((225+130)/(300+200)=355/500=\boxed{71\%}\). Trọng số Bắc300/500=60%, Nam200/500=40%, không phải 50/50.
41. AVG không trọng số v2 W2 \((84\%+78\%)/2=\boxed{81\%}\); pooled \(408/500=\boxed{81,6\%}\).
42. Tổng confirmed24h \(278+355=\boxed{633}\) trên \(400+500=\boxed{900}\), v1 pooled \(633/900\approx\boxed{70,3333\%}\).
43. Tổng confirmed48h \(312+408=\boxed{720}\) trên 900 starts, v2 pooled \(720/900=\boxed{80,0\%}\).
44. Nếu là **cùng first-valid-confirmation, cùng eligible starts và nested windows**, confirmed≤24h luôn thuộc confirmed≤48h, nên numerator24≤numerator48≤starts. Nếu đổi population/status logic hoặc dữ liệu không đủ, phải xét lại bất biến.
45. Confirmation đúng **24 giờ** được tính vào **cả v1 và v2** theo quy ước **≤** ở bài.
46. Confirmation đúng **48 giờ** được tính **chỉ v2**, không vào v1.
47. Confirmation **48h+1 phút** không tính vào v1 hoặc v2 của case.
48. Aggregate bốn dòng chỉ chứa counts, không có booking_id, event IDs, timestamps/version/retry. Cần canonical raw sources và lineage để xác minh duplicate thật.
49. **Mini-case riêng:** W2 raw starts \(500+20=\boxed{520}\), raw confirmed24h \(355+10=\boxed{365}\).
50. Raw rate sai \(365/520\approx\boxed{70,1923\%}\); sau dedup v1 đúng \(355/500=\boxed{71,0\%}\).
51. \(71,0-70,1923\approx\boxed{+0,8077\text{ pp}}\). Do loại 20 copies nhập sai, **không** do khách thay đổi hành vi; đây là restatement.
52. **Backfill v2** khi có raw timestamps/eligibility đủ tin cậy cho các kỳ lịch sử và quyền dùng dữ liệu. Nếu không đủ, **structural break**, không giả vờ có chuỗi so sánh liên tục.
53. **Parity:** hai implementations của **cùng contract** phải cho số khớp. **Difference:** v1 và v2 khác contract nên kỳ vọng gap 24–48h có thể giải thích, không ép bằng nhau.
54. Tạm ẩn/gắn **immature/degraded**, ngừng dùng để ra quyết định hoặc alert, kiểm source watermark/cửa sổ/ETL, phục hồi sau QA và báo owner.
55. V1 dưới70%: **W1 69,5% trigger**, W2 71% **không trigger**.
56. V2 dưới80%: **W1 78% trigger**, W2 81,6% **không trigger**.
57. V2 với threshold70%: **cả hai không trigger**. Không tự giữ ngưỡng: window khác làm base rate khác, cần review historical rates, alert noise và risk với owner.
58. Ví dụ **scheduled exports/PDF reports, alert thresholds, experiment outcomes, forecasting labels, embedded dashboards, API consumers, executive screenshots hoặc bonus/OKR**. Ít nhất ba mục cần được audit.
59. Vì primary outcome/estimand thay sau khi quan sát dữ liệu có thể đổi multiple testing, type-I error, design integrity và cách diễn giải effect. Cần protocol amendment/approval và phân tích riêng khi phù hợp.
60. **Event time:** khi sự kiện xảy ra; **ingestion:** khi hệ thống nhận; **watermark:** mốc event time nguồn đã bao phủ; **last refresh:** UI/query mới nạp. Last refresh mới không chứng minh event data tươi.
61. **09:00−08:48 =12 phút**, đạt SLO giả định **≤15 phút**.
62. **09:20−08:48=32 phút**, không đạt SLO15; UI mới refresh09:19 chỉ cho UI age1 phút, **không sửa data staleness**.
63. Actual SLI \(197/200=\boxed{98,5\%}\), **dưới target99,5%**. Đây là SLO dữ liệu giả định, không phải confirmation rate.
64. Allowance \((1-0,995)\times200=\boxed{1}\) lần vi phạm; observed3 ⇒ dùng \(3/1=\boxed{300\%}\) budget, vượt **2 bad checks**.
65. Page views không cho biết dashboard đã giúp người dùng **ra quyết định đúng, xử lý incident kịp, tránh false alarms** hay chưa. Dùng task completion, time-to-triage, decision quality, accessibility và source reliability.
66. **Không xóa ngay.** Kiểm scheduled exports/API/embedded views, critical consumers, owners/approvals, migration path, retention và archive; chỉ deprecate sau khi có bằng chứng an toàn.
67. Ví dụ: v2 sai golden counts; cohorts chưa mature nhưng báo đủ; source stale ảnh hưởng quyết định; alert rule sai; lộ dữ liệu do RLS; dashboard mới không usable. Rollback phải đồng bộ bindings/alerts/exports hoặc đánh dấu degraded.
68. Gợi ý: (1) phát hiện/đánh dấu degraded; (2) xác định phạm vi và owner; (3) khôi phục canonical source/dedup; (4) đối soát before/after, backfill; (5) thông báo affected consumers và bổ sung test/incident log. Không tuyên bố phục hồi chỉ vì job xanh.
69. Nêu metric ID v1/v2, **cửa sổ đổi 24→48h**, denominator, ngày hiệu lực, history/backfill, số đối chiếu cùng cohort, không so qua boundary, impacts targets/alerts/exports/experiments, owner, fallback và kênh báo lỗi.
70. Ví dụ memo: “Chúng tôi đề xuất xem xét **semantic migration** từ tỷ lệ booking starts confirmed trong24h (v1) sang within48h (v2), vì hai định nghĩa phục vụ hai câu hỏi khác nhau. Trong dữ liệu hư cấu, W1 v1 là **278/400=69,5%** và W2 v1 là **355/500=71,0%**, tức tăng **1,5 điểm phần trăm** theo cùng definition. Khi tính v2 trên đúng các cohort, W1 là **312/400=78,0%** và W2 **408/500=81,6%**, tức tăng **3,6 điểm** theo v2. Nối W1 v1 với W2 v2 sẽ báo **+12,1 điểm**, nhưng đó là so sánh **không hợp lệ** vì window khác. Trong một tình huống riêng, 20 booking rows bị nhập trùng làm W2 v1 raw thành **365/520≈70,1923%**; sửa về **355/500=71,0%** là **data restatement**, không phải semantic change hay tăng trưởng thật. Business owner cần phê duyệt ý nghĩa và target mới, data steward/engineering đối soát cohort/event timestamps và QA, dashboard owner kiểm UI/exports, on-call owner duyệt lại alert rule. Chúng tôi đề nghị dual-run, ghi version ở cả chart và báo cáo, backfill v2 khi đủ lịch sử hoặc đánh dấu structural break. Trước cutover cần kiểm maturity48h, watermark, RLS, phụ thuộc experiment/forecast và rollback. Sau release cần monitor data freshness, alert accuracy và phản hồi người xem, đồng thời duy trì owners/backup/asset inventory. Tất cả số liệu, vai trò và thresholds là **ví dụ hư cấu**, không chứng minh hành vi hoặc chính sách thực tế.”

## 45. Checklist trước, trong và sau thay đổi metric/dashboard

### 45.1. Business meaning và phạm vi

- [ ] Người ra quyết định và business problem được nêu rõ.
- [ ] Business owner biết **metric đo gì và để quyết định gì**.
- [ ] Có current và proposed numerator/denominator/grain cụ thể.
- [ ] Window, timezone, event-time semantics, maturity được ghi rõ.
- [ ] Có eligibility, exclusions, cancellation/reopen/retry rules.
- [ ] Denominator=0 có trạng thái N/A, không được chuyển thành0% tùy tiện.
- [ ] Có policy về events late arrival và historical restatements.
- [ ] Phân biệt semantic version với data correction/release UI.
- [ ] Không đổi definition chỉ vì KPI mới cho số cao hơn.
- [ ] Giả định, mô hình, phạm vi tổng quát hóa và causal limitations đã công khai.
- [ ] Mọi dữ liệu minh họa được đánh dấu **hư cấu**.

### 45.2. Ownership và approval

- [ ] Có DRI liên hệ được và backup cho asset quan trọng.
- [ ] Mỗi quyết định phê duyệt có **một A** trong RACI.
- [ ] Người Responsible có thời hạn, đầu ra và tiêu chí nghiệm thu.
- [ ] Người Consulted được lấy ý kiến trước khi commit change.
- [ ] Người Informed nhận changelog/FAQ đúng phiên bản.
- [ ] Business owner duyệt semantic meaning và target.
- [ ] Data steward duyệt contract, numerator/denominator và parity.
- [ ] Engineering owner nhận trách nhiệm source, dedup, backfill, freshness.
- [ ] Dashboard owner nhận trách nhiệm visual/filters/access.
- [ ] Alert owner duyệt thresholds, routing, silencing/escalation.
- [ ] Security/privacy gates được thực hiện nếu nguồn/quyền thay đổi.
- [ ] Không sử dụng “team Data” chung chung như owner duy nhất của mọi bước.
- [ ] Owner transition được ghi khi người phụ trách rời vai trò.

### 45.3. Impact assessment

- [ ] Đã thống kê dashboards, exports, PDFs, embed, APIs, notebooks và alerts.
- [ ] Đã kiểm experiment outcomes và dự báo/ML labels có phụ thuộc không.
- [ ] Các báo cáo hoặc mục tiêu đã phát hành được liệt kê.
- [ ] Có phân tích ảnh hưởng theo region/time/segment.
- [ ] Có ảnh hưởng tới time-to-maturity, lag và backfill.
- [ ] Có danh sách **unaffected assets** với lý do.
- [ ] Không chỉ tìm metric name trong SQL rồi coi inventory đầy đủ.
- [ ] Quyền truy cập, row-level security, small-cell suppression được kiểm.
- [ ] Không tạo tên KPI trùng cho hai định nghĩa khác nhau.
- [ ] Có quy định migration cho alias/compatibility.
- [ ] Có tài liệu cho việc đọc biểu đồ qua structural break.
- [ ] Không tự tạo offset cố định giữa v1/v2 nếu gap thay theo cohort.

### 45.4. Quality và testing

- [ ] Source canonical có unique booking IDs và đúng business eligibility.
- [ ] Bảng aggregate unique theo group/time keys.
- [ ] Có test `0 <= confirmed24h <= confirmed48h <= starts` trong phạm vi nested windows.
- [ ] Golden fixture bốn hàng cho đúng 278/400, 312/400, 355/500, 408/500.
- [ ] Đã đối soát subgroup sums và pooled weighted rates.
- [ ] Không dùng AVG rates để thay SUM(num)/SUM(denom).
- [ ] Có boundary tests tại đúng 24h, đúng48h và sau48h.
- [ ] Có sample kiểm first-valid-confirmation và canceled/reopened events.
- [ ] Có tests khi numerator/denominator missing hoặc denominator0.
- [ ] Có kiểm timezone, snapshot, event watermark, maturity.
- [ ] Có kiểm source duplicates, schema drift, nulls và outliers.
- [ ] Parity cùng contract và difference giữa contracts được tách.
- [ ] Không test v1=v2 khi window khác.
- [ ] Có UAT trên dashboard labels, tooltips, filters và time series.
- [ ] Có regression test trên exports, API consumers và alert rules.
- [ ] Có security/RLS/accessibility validation.
- [ ] Không tuyên bố source đúng chỉ vì các `assert` trên dữ liệu synthetic pass.

### 45.5. Release và change communication

- [ ] CR có ID, risk classification, scope, approvals và release strategy.
- [ ] Có shadow/dual-run và ngưỡng/tiêu chí hoàn thành đã xác định.
- [ ] Có quyết định backfill v2 hoặc structural break rõ.
- [ ] Có giữ snapshot lịch sử v1 cho audit nếu phù hợp.
- [ ] Canary có tên version, không làm người xem nghĩ hai giá trị cùng định nghĩa.
- [ ] Cutover phối hợp metric binding, UI, alert, target và export.
- [ ] Có ngày hiệu lực, release/version log và người nhận communication.
- [ ] Thông báo nói rõ **24h→48h**, không chỉ “dashboard updated”.
- [ ] Không cho tính WoW xuyên v1/v2 như rate cùng định nghĩa.
- [ ] Có rollback/roll-forward plan, quyền thực hiện và diễn tập.
- [ ] Có criteria để ẩn KPI khi source lỗi hoặc cohort chưa mature.
- [ ] Có kiểm không còn dashboard critical đọc alias cũ sai nghĩa.
- [ ] Đã confirm người nhận hiểu sự khác biệt giữa growth và definition gap.
- [ ] Post-release monitoring có owner và thời hạn.
- [ ] CR đóng bằng **evidence**, không chỉ bằng việc code đã merge.

### 45.6. Vận hành, SLO và incident response

- [ ] Data freshness SLO phù hợp decision window của từng dashboard.
- [ ] Có last successful refresh, event watermark và as-of.
- [ ] UI refresh mới không được coi là event data mới.
- [ ] Status degraded/stale/partial không bị thay thành số0.
- [ ] Quality metrics theo dõi source completeness, duplicates và missingness.
- [ ] Có error budget tính từ denominator checks đúng.
- [ ] Có owner cảnh báo, acknowledgement, escalation và fallback.
- [ ] Có phân biệt KPI deviation với data incident và customer incident.
- [ ] Có thông báo ảnh hưởng nếu nguồn sai dữ liệu lịch sử.
- [ ] Có audit before/after correction và restatement record.
- [ ] Có postmortem, root cause và nhiệm vụ chống lặp.
- [ ] Đã kiểm reports/exports gửi đi trước incident có cần đính chính.
- [ ] Không tuyên bố phục hồi trước khi đối soát số và downstream consumers.
- [ ] Monitoring rule có version/approval, không copy threshold cũ máy móc.

### 45.7. Bảo trì dài hạn và deprecation

- [ ] Có asset inventory gồm owner, source, metric IDs, versions, consumers.
- [ ] Có kỳ review về relevance, SLO, costs và use cases.
- [ ] Có phân biệt UI views với scheduled deliveries/API consumers.
- [ ] Có kế hoạch khi owner rời nhóm hoặc không có backup.
- [ ] Dashboard không dùng có quyết định Keep/Improve/Consolidate/Migrate/Deprecate.
- [ ] Có notification window và replacement route khi deprecate.
- [ ] Có kiểm embedded views, external reports và jobs trước khi sunset.
- [ ] Không xóa production artifact chỉ vì page views thấp.
- [ ] Có lưu audit metadata đúng thời gian và theo retention policy.
- [ ] Data minimization và quyền riêng tư được giữ cả khi archive.
- [ ] Có thu hồi unused credentials, schedules, permissions và alerts.
- [ ] Có xác nhận không còn dependency trọng yếu trước khi tắt.
- [ ] TCO được cân nhắc cùng giá trị ra quyết định và rủi ro.
- [ ] Quy trình không khuyến khích việc tắt alert chỉ để cải thiện chỉ tiêu noise.
- [ ] Người sử dụng biết kênh báo lỗi/đề xuất thay đổi sau khi bàn giao.

## 46. Tổng kết

**Quản lý thay đổi chỉ số và trách nhiệm bảo trì** là việc đảm bảo metric tiếp tục có **ý nghĩa ổn định, dữ liệu đúng, người chịu trách nhiệm và cách sử dụng an toàn** trong suốt vòng đời dashboard. Cần phân biệt biến động kinh doanh thực, semantic change, data correction, UI/access change, threshold change và nguồn dữ liệu lỗi. Mỗi loại đòi **cách kiểm, owner, phiên bản và truyền thông khác nhau**.

Trong case **hư cấu**, đổi cửa sổ confirmation từ **24h (v1)** sang **48h (v2)** khiến W1 v1 **278/400=69,5%**, v2 **312/400=78,0%**; W2 v1 **355/500=71,0%**, v2 **408/500=81,6%**. So đúng cùng version, v1 tăng **1,5pp**, v2 tăng **3,6pp**. Nối W1 v1 với W2 v2 tạo **+12,1pp giả so sánh**, không hợp lệ. Trong **mini-case sửa lỗi khác**, 20 raw copies làm rate W2 sai thành **365/520≈70,1923%**; chỉnh về **355/500=71,0%** là **restatement do dữ liệu**, không phải đổi business meaning hay hành vi khách.

Một hệ thống quản trị hiệu quả phải có **metric contract và semantic versions, dependency impact map, RACI với một Accountable cho mỗi phê duyệt, quality gates, dual-run, historical migration, alert rule review, source freshness SLO, rollback, change log, post-release monitoring và inventory/deprecation**. Backfill lịch sử khi có chứng cứ và quyền phù hợp; nếu không, đánh dấu structural break. Đừng gọi giao diện vừa refresh là dữ liệu tươi, hay lấy sự giảm số cảnh báo sau migration làm bằng chứng chất lượng kinh doanh tốt lên.

**Ghi nhớ cuối bài:** trước khi nhấn “Publish” hoặc sửa một số trên dashboard, hãy hỏi **“Chỉ số này đang đo điều gì, ai có quyền đổi nghĩa, ai xác nhận dữ liệu đúng, những ai đang phụ thuộc vào nó, người xem có được thông báo và ai bảo trì khi có sự cố?”**. Nếu chưa trả lời được, thay đổi kỹ thuật chưa phải một thay đổi quản trị hoàn chỉnh.






