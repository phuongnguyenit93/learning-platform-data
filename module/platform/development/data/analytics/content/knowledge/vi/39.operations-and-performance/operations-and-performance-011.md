# Đề xuất cải tiến quy trình cùng kế hoạch đo trước và sau

## Mục tiêu học tập

Trong chương **Vận hành và hiệu suất** thuộc module **DATA_ANALYTICS**, nhiệm vụ của người phân tích không chỉ là chỉ ra một bước vận hành có tỷ lệ lỗi cao. Giá trị thực tế đến từ việc **đề xuất một thay đổi đủ cụ thể để thực thi, xác định phép đo trước và sau, bảo vệ chất lượng đầu ra và biết giới hạn của kết luận**.

Một nhóm vận hành có thể thử dùng **checklist xác minh tự động trước khi bàn giao hồ sơ**. Sau triển khai, tỷ lệ hồ sơ bị QA trả về giảm. Liệu checklist đã làm giảm lỗi, hay vì nhóm xử lý nhiều hồ sơ dễ hơn, tiêu chuẩn QA thay đổi, lưu lượng giảm, nhân viên đã quen việc hơn, hoặc kết quả chưa kịp ghi nhận?

Câu hỏi xuyên suốt:

> **Làm thế nào chuyển một vấn đề vận hành thành đề xuất cải tiến có chủ sở hữu, kế hoạch đo trước–sau, nhóm so sánh, công thức hiệu quả, guardrails và quy tắc quyết định triển khai?**

Hoàn thành bài, người học có thể:

1. Vẽ **as-is/to-be workflow** và mô tả cơ chế thay đổi dự kiến.
2. Chốt **eligible population**, `work_unit_id`, **timestamp**, quality gates, labor scope và mốc quan sát đủ trưởng thành.
3. Tạo **baseline** không chỉ từ một tỷ lệ, mà từ công thức, mẫu số, cơ cấu công việc và độ bất định.
4. Viết **measurement plan** gồm primary metric, secondary metrics, guardrails, cost, owner, data lineage và acceptance/rollback criteria.
5. Phân biệt **so trước–sau trong Pilot** với **Difference-in-Differences (DiD)** có Control và điều kiện diễn giải nhân quả.
6. Phát hiện và chuẩn hóa **thay đổi work mix** Simple/Complex.
7. Đối soát ví dụ 800 work units: **Pilot lỗi 15%→9%; Control 13%→12%; DiD thô −5 điểm phần trăm; DiD chuẩn hóa 50/50 −4 điểm phần trăm**.
8. Đo cùng lúc **năng suất, giờ công, SLA, lỗi lần đầu, xử lý lại và tỷ lệ accepted cuối**, tránh tối ưu một KPI tạo tác dụng phụ.
9. Tách **chi phí vận hành thường xuyên**, **chi phí triển khai một lần**, cùng lợi ích tài chính chưa đo được.
10. Dùng **Python/pandas, PostgreSQL SQL, base R** để tính, kiểm tra và trình bày kết quả.
11. Thiết kế một **pilot có đối chứng**, biết khi nào cần randomization/cluster rollout, kiểm tra parallel trends, spillover, selection và uncertainty.
12. Viết **khuyến nghị go/iterate/rollback** có bằng chứng, rủi ro, điều kiện và chủ sở hữu thay vì tuyên bố cải tiến thành công từ tương quan.

> **Toàn bộ đội, quy trình và số liệu trong bài là tình huống giả lập phục vụ học tập**, không phải dữ liệu vận hành thực của Rental App. Việc phân tích mô tả và kết quả DiD số học không tự chứng minh quan hệ nhân quả nếu giả định nhận dạng chưa được kiểm tra.

## 1. Đề xuất cải tiến phải bắt đầu từ một vấn đề có thể quan sát

Một đề xuất như “cần cải tiến quy trình kiểm duyệt” quá rộng để triển khai hoặc đo hiệu quả. Cần biến thành câu có đối tượng, công đoạn, lỗi, giả thuyết và mục tiêu:

**Vấn đề giả lập:** Một số hồ sơ cho thuê được bàn giao sang QA nhưng thiếu thông tin quan trọng, làm tăng rework và có thể gây trễ cam kết với khách.

**Cơ chế đề xuất:** Trước lần bàn giao QA đầu, hiển thị checklist bắt buộc kiểm tra trường dữ liệu cốt lõi, có tự động xác minh tính nhất quán của mã/giá trị và hướng dẫn sửa ngay tại nguồn.

**Giả thuyết chính:** Checklist giúp giảm xác suất một **work unit** bị QA đánh fail ngay lần đầu, sau khi so cùng độ phức tạp công việc và kiểm soát xu hướng chung.

**Không mặc định:** Checklist chắc chắn giảm giờ công hoặc tăng lợi nhuận; nó có thể tăng thời gian thao tác, tạo false alarms, khiến nhân viên bỏ qua các ca phức tạp hoặc làm hồ sơ trễ hạn.

### 1.1. Phân biệt observation, diagnosis và intervention

| Loại phát biểu | Ví dụ | Cần gì để tin? |
| --- | --- | --- |
| Quan sát | 15% hồ sơ Pilot bị fail QA lần đầu | Defect definition, numerator, denominator, cutoff |
| Chẩn đoán giả thuyết | Nhiều hồ sơ fail do thiếu thông tin có thể kiểm tra từ trước | Phân tích reason codes, root-cause review, QA audit |
| Can thiệp | Checklist bắt kiểm trước first QA handoff | Spec thay đổi, owner, logging và rollout |
| Kỳ vọng có cơ chế | Checklist giảm lỗi thiếu trường | Hành vi người dùng, độ phủ quy tắc, compliance |
| Tác động được kiểm chứng | Tỷ lệ lỗi thấp hơn tình huống không triển khai | Randomization hoặc giả định quasi-experiment được biện minh |
| Quyết định | Mở rộng / chỉnh sửa / dừng | Primary outcome + guardrails + cost + uncertainty |

**Không lấy thứ tự “sau thấp hơn trước” để tự điền vào ô tác động được kiểm chứng**.

### 1.2. Nhìn hệ thống thay vì một bước

Một lỗi ở QA có thể đến từ:

- Input thiếu/không hợp lệ từ upstream.
- Quy định xác minh không rõ.
- Thiếu hệ thống kiểm tra trước chuyển bước.
- Nhân viên được giao quá nhiều ca.
- Khác biệt độ phức tạp hồ sơ.
- Thiết kế QA không ổn định.
- Lỗi đồng bộ giữa CRM, booking và thanh toán.
- Khách bổ sung thông tin muộn.

Checklist là **một giả thuyết can thiệp**, không phải lời giải mặc định. Cần chẩn đoán đủ để biết lỗi nào có thể phòng ngừa trước bàn giao.

## 2. As-is và to-be: xác định vị trí tác động

### 2.1. Quy trình hiện tại (as-is)

~~~mermaid
flowchart TD
    A["Nhận hồ sơ hợp lệ"] --> B["Giao đơn vị xử lý"]
    B --> C["Nhập và đối chiếu thông tin"]
    C --> D["Bàn giao QA lần đầu"]
    D --> E{"Qua QA?"}
    E -- "Có" --> F["Chấp nhận và chuyển bước"]
    E -- "Không" --> G["Trả hồ sơ bổ sung"]
    G --> H["Rework"]
    H --> I{"Kiểm lại"}
    I -- "Qua" --> F
    I -- "Không" --> J["Từ chối / xử lý ngoại lệ"]
~~~

### 2.2. Quy trình đề xuất (to-be)

~~~mermaid
flowchart TD
    A["Nhận hồ sơ hợp lệ"] --> B["Giao đơn vị xử lý"]
    B --> C["Nhập và đối chiếu thông tin"]
    C --> K["Checklist + kiểm tra nhất quán"]
    K --> L{"Đạt điều kiện chuyển QA?"}
    L -- "Chưa" --> M["Sửa lỗi tại nguồn / escalation"]
    M --> K
    L -- "Đạt" --> D["Bàn giao QA lần đầu"]
    D --> E{"Qua QA?"}
    E -- "Có" --> F["Chấp nhận và chuyển bước"]
    E -- "Không" --> G["Rework theo nguyên nhân"]
    G --> I{"Kiểm lại"}
    I -- "Qua" --> F
    I -- "Không" --> J["Từ chối / xử lý ngoại lệ"]
~~~

**Bước mới** nằm **trước QA đầu tiên**, nên primary KPI phải đo kết quả của first QA trên **mọi hồ sơ eligible đã được phân bổ**, không chỉ những hồ sơ nhân viên đã bấm checklist. Nếu công cụ chặn một hồ sơ không cho handoff, cần theo dõi backlog, blocked cases và thời gian chờ; nếu chỉ đếm hồ sơ đã handoff sẽ có nguy cơ **selection bias**.

### 2.3. Thay đổi phải có ranh giới rõ

Specification tối thiểu:

- **Trigger:** lúc chuẩn bị gửi hồ sơ tới first QA.
- **Inputs:** fields bắt buộc, loại hồ sơ, mức complex preassigned, contract/payment flags được phép dùng.
- **Checks:** tính đầy đủ, format và consistency theo business rules có version.
- **Outcome:** pass, fail với reason code, bypass có lý do, system error.
- **Owner:** operations lead sở hữu quy trình; engineering sở hữu ứng dụng; QA lead sở hữu rubric; analytics sở hữu metric & data QA.
- **Guardrails:** critical errors không được bỏ sót; không tăng backlog/SLA breach quá ngưỡng đã phê duyệt; không truy cập vượt quyền dữ liệu nhạy cảm.
- **Rollout:** thử giới hạn, quan sát, có kill switch và fallback manual.

## 3. Viết thỏa thuận đo (measurement contract) trước khi quan sát kết quả

### 3.1. Đơn vị đo: unique work unit

Mỗi **work unit** là một hồ sơ cho thuê có `work_unit_id` duy nhất. Nếu QA fail, được xử lý lại, rồi chấp nhận, vẫn chỉ là **một** hồ sơ gốc.

**Các thực thể có thể khác grain:**

| Nguồn | Grain | Ví dụ fields | Rủi ro |
| --- | --- | --- | --- |
| Eligible work fact | Một `work_unit_id` | team, complexity_at_assignment, received_at | Duplicate unit |
| First QA result | Một first QA outcome/work unit | first_failed, first_qa_at | Nhầm với QA nhiều lần |
| Rework events | Một rework attempt | rework_reason, duration | Đếm attempts như units |
| Final disposition | Một unit outcome đã mature | final_accepted, final_disposition_at | Pending bị coi reject |
| Labor ledger | Một activity entry × work unit | hours, work_type | Fan-out khi join events |
| SLA | Một deadline version/work unit | due_at, first_handoff_at | Deadline đổi sau kết quả |
| Checklist telemetry | Một action/event | shown, completed, bypass, error | Dùng “compliers only” làm population |

**Đo hiệu quả ở work-unit grain**, rồi tổng hợp theo team×period×complexity. Tránh lấy số lần QA/checklist là số unit.

### 3.2. Cohort và khung thời gian

Tình huống giả lập:

- **Pilot team:** sử dụng checklist sau giai đoạn triển khai.
- **Control team:** giữ quy trình cũ trong giai đoạn đo.
- **Trước (Pre):** từ **05/10/2026 00:00 UTC** đến trước **19/10/2026 00:00 UTC**, đủ 14 ngày.
- **Triển khai/wash-in:** **[19/10/2026, 02/11/2026)**; các work units giai đoạn này không thuộc hai cửa sổ đánh giá chính.
- **Sau (Post):** **[02/11/2026, 16/11/2026)**, cũng đủ 14 ngày.
- **Final QA maturity:** theo dõi tất cả units eligible trong vòng **14 ngày kể từ ngày vào cohort**, với cutoff sổ dữ liệu đến **30/11/2026 23:59 UTC**.
- **Data extraction:** **03/12/2026** sau thời gian ingest/đối soát, giả định không có thiếu kết quả trong mô phỏng.
- **Hai loại việc:** `Simple` và `Complex` được phân loại **trước khi nhận checklist và trước QA**.

Không cộng hồ sơ wash-in vào Post chỉ để làm tăng mẫu. Không dời cohort dates sau khi nhìn kết quả. Các mốc trên được chọn để **cả Pre và Post có same-length exposure**, đủ follow-up và cách đo giống nhau.

### 3.3. Treatment và assignment

Trong ví dụ, Pilot là **một nhóm được chọn** và Control là **một nhóm so sánh**, **không random assignment**. Hai đội có thể khác năng lực, loại khách và case priority. Do đó các phép tính dưới đây là **mô tả và ước lượng DiD có điều kiện**, **không phải causal proof**.

Trong bài toán thực, nên ưu tiên randomize team/shift/work-unit nếu khả thi và kiểm soát spillover. Nếu không random được, cần pre-trends, common support, các thay đổi đồng thời và sensitivity analysis.

### 3.4. Chốt đơn vị thời gian và giờ công

- `units`: số unique eligible work units **first received** trong cửa sổ.
- `first_failed`: số unique units bị đánh fail ở **lần QA đầu tiên**, được theo dõi đầy đủ.
- `recovered`: số failed units được accepted sau một lần rework; không cộng như units mới.
- `final_accepted`: số đạt final accepted trong follow-up.
- `on_time_first`: số first handoff trước/đúng deadline frozen của unit.
- `direct_person_hours`: giờ công trực tiếp được quy về work units đủ điều kiện, gồm first processing, rework và QA trực tiếp theo cùng cost scope, **không gồm training triển khai**.
- `training_hours`: giờ đào tạo riêng, chỉ cộng vào **one-off implementation costs**, không nhập lẫn với direct effort per work unit.
- Tất cả costs được báo bằng **triệu VND**, thời lượng bằng **person-hours**.

### 3.5. Không được dùng outcome để định nghĩa population

Không lọc “chỉ units đã pass checklist”, “chỉ units cuối cùng accepted” hay “chỉ unit không bị blocking” nếu checklist **có thể làm thay đổi xác suất thuộc những nhóm này**.

Primary population nên là **mọi work units eligible được phân bổ trước can thiệp**, tương ứng intention-to-treat trong thử nghiệm có randomization. Trong ví dụ 8 bảng gộp, giả định **mọi eligible unit đều được first handoff và có first QA outcome trước đủ cutoff**; nếu thực tế checklist giữ lại pending, cần thêm category Pending/Blocked và theo dõi họ thay vì loại khỏi mẫu.

## 4. Đặt giả thuyết, primary metric và guardrails

### 4.1. Primary KPI

Để đo chất lượng của first handoff:

\[
\boxed{
DefectiveUnitRate_{g}
=
\frac{\text{unique eligible units fail first QA trong }g}
{\text{unique eligible units trong }g}.
}
\]

Trong bộ dữ liệu giả lập, toàn bộ eligible units đều tới first QA nên mẫu số tương đương số first handoff. Nếu có pending do checklist, cần quy định **time-to-first-QA và pending**; không được coi pending là pass hay tự bỏ mẫu.

**Hướng cải thiện mong muốn:** tỷ lệ fail first QA giảm, nhưng không làm tăng critical errors lọt qua QA.

### 4.2. Secondary metrics

- First-pass yield: `(N-D)/N`.
- Rework recovery: `Recovered/FirstFailed` (chỉ khi có failed units).
- Final accepted yield: `(N-D+Recovered)/N` khi giả định mọi failed có một rework và đủ mature.
- Good throughput per person-hour: `FinalAccepted/DirectPersonHours`.
- Person-hours per original unit: `H/N`.
- First-handoff SLA: `OnTimeFirst/N`.
- Rework person-hours riêng nếu có activity-level data.
- Net contribution/cost-to-serve nếu có ledger đủ scope.
- Number blocked by checklist, false positives/override rate và training load.

### 4.3. Guardrails cần đo song song

| Guardrail | Định nghĩa | Vì sao cần |
| --- | --- | --- |
| Critical defect escape | Số lỗi critical xác nhận sau release / units đủ follow-up | Tránh giảm lỗi QA bằng cách nới chuẩn |
| Final accepted by deadline | Units final accepted trước deadline / eligible units | Checklist không được làm chậm final delivery |
| Backlog/pending | Count và age của units chưa ra quyết định | Tránh che lỗi bằng cách không bàn giao |
| End-to-end lead time | final_disposition_at−received_at | Tránh chuyển effort từ QA sang upstream không đo |
| Direct/total effort | H/N, training hours, software operations | Cân bằng chất lượng với chi phí |
| Customer-facing complaints | Verified complaints/units đủ follow-up | Chất lượng thực tế |
| Privacy/compliance | Access/bypass/anomaly incidents | Không đánh đổi an toàn lấy throughput |
| Staff workload | Overtime, queue imbalance, fatigue | Tránh cải thiện do đẩy gánh nặng sang đội khác |

**Các guardrails có missing data không được tự coi là PASS.** Với lỗi critical hoặc pháp lý, có thể cần quy tắc **stop ngay** thay vì đợi hết pilot; điều này phải xác định cùng owner trước thử nghiệm.

### 4.4. Tách quality gate khỏi acceptance criteria

“Giảm lỗi lần đầu” có thể đạt bằng cách chặn nhiều hồ sơ khỏi QA. Vì vậy cần ghép:

\[
\text{First QA defective rate}
\quad+\quad
\text{All eligible outcomes}
\quad+\quad
\text{Backlog/lead time}
\quad+\quad
\text{Downstream quality}.
\]

Kết luận chỉ từ primary khi guardrails chưa được đo là **chưa đủ** để rollout.

## 5. Bảng dữ liệu giả lập: 8 ô Pilot/Control × Pre/Post × Complexity

Mỗi dòng là một nhóm **unique eligible work units**, không trùng với dòng khác. Số liệu chỉ mô tả, không phải một thí nghiệm có randomization.

**Ký hiệu:** \(N\) là eligible units đã đủ first QA, \(D\) fail first QA, \(R\) recovered sau **một** rework, \(T\) first handoff đúng deadline, \(H\) direct person-hours đã gồm xử lý và rework đến final disposition.

| Đội | Kỳ | Complexity | \(N\) | \(D\) | \(R\) | \(T\) | \(H\) giờ |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Pilot | Pre | Simple | **100** | **10** | **8** | **91** | **20** |
| Pilot | Pre | Complex | **100** | **20** | **18** | **80** | **40** |
| Pilot | Post | Simple | **120** | **6** | **6** | **111** | **24** |
| Pilot | Post | Complex | **80** | **12** | **10** | **67** | **28** |
| Control | Pre | Simple | **100** | **8** | **7** | **92** | **20** |
| Control | Pre | Complex | **100** | **18** | **16** | **81** | **40** |
| Control | Post | Simple | **100** | **7** | **6** | **94** | **19** |
| Control | Post | Complex | **100** | **17** | **15** | **82** | **39** |
| **Tổng** | | | **800** | **98** | **86** | **698** | **230** |

### 5.1. Bảng tổng theo đội và kỳ

| Đội × kỳ | Eligible \(N\) | First failed \(D\) | Recovered \(R\) | Final rejected \(U=D-R\) | Final accepted \(G=N-D+R\) | On-time first \(T\) | Hours \(H\) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Pilot Pre** | **200** | **30** | **26** | **4** | **196** | **171** | **60** |
| **Pilot Post** | **200** | **18** | **16** | **2** | **198** | **178** | **52** |
| **Control Pre** | **200** | **26** | **23** | **3** | **197** | **173** | **60** |
| **Control Post** | **200** | **24** | **21** | **3** | **197** | **176** | **58** |
| **Tổng** | **800** | **98** | **86** | **12** | **788** | **698** | **230** |

### 5.2. Các bất biến cần khớp

Với mọi ô:

\[
0\le R\le D\le N,\qquad 0\le T\le N,\qquad H>0.
\]

\[
U=D-R,\qquad G=N-U=N-D+R.
\]

Đối soát tổng:

\[
800-98+86=\boxed{788\text{ final accepted}}.
\]

\[
800-98=\boxed{702\text{ first-pass good}}.
\]

\[
800-698=\boxed{102\text{ first handoffs late}}.
\]

**Chất lượng và giờ công có cùng cửa sổ cohort và follow-up**, nhưng **first handoff on-time** không đồng nghĩa **final accepted by deadline**.

### 5.3. Thay đổi cơ cấu công việc

Pilot:

- Pre: **100 Simple/200 = 50%**, **100 Complex/200 = 50%**.
- Post: **120 Simple/200 = 60%**, **80 Complex/200 = 40%**.

Control: **50% Simple/50% Complex ở cả hai kỳ**.

Như vậy Pilot được giao **ít việc phức tạp hơn** trong Post. Đây là lý do cần báo **raw pre/post** lẫn **standardized pre/post**. Không được nói “checklist đã giúp giảm 6 pp” mà bỏ qua thay đổi mix.

### 5.4. Ngày và đơn vị của bảng

- Pre gồm những work units được nhận lần đầu trong 14 ngày **05–18/10**, đo đến hoàn tất follow-up.
- Post gồm work units được nhận lần đầu trong 14 ngày **02–15/11**.
- Các hồ sơ wash-in không được cộng vào 800 units.
- \(H\) là person-hours **của toàn vòng xử lý** của cohorts, không phải tổng giờ mở máy tính trong 14 ngày.
- Mọi số đếm \(N,D,R,T\) là integer work-unit counts; không có per-unit timestamps trong bảng gộp nên **chưa thể tính lead-time distribution hay “accepted AND final on-time”**.

## 6. So sánh trước–sau thô: hữu ích để quan sát nhưng chưa đủ kết luận

### 6.1. Pilot Pre và Post

Primary defective rate:

\[
D^{Pilot}_{Pre}=30/200=\boxed{15\%}.
\]

\[
D^{Pilot}_{Post}=18/200=\boxed{9\%}.
\]

Chênh:

\[
\boxed{\Delta Pilot=9\%-15\%=-6\text{ pp}}.
\]

**Đây là giảm 6 điểm phần trăm, không phải giảm 6% tương đối.**

Mức giảm tương đối:

\[
\frac{9\%-15\%}{15\%}=-40\%.
\]

Nhưng không được kết luận “checklist làm giảm 40% số lỗi” chỉ từ pre/post: **mix thay đổi và yếu tố thời gian** cùng thay đổi.

### 6.2. Control Pre và Post

\[
D^{Control}_{Pre}=26/200=\boxed{13\%},
\]

\[
D^{Control}_{Post}=24/200=\boxed{12\%}.
\]

\[
\boxed{\Delta Control=12\%-13\%=-1\text{ pp}}.
\]

Dù Control không dùng checklist, tỷ lệ lỗi vẫn giảm **1 pp**. Có thể do đào tạo chung, môi trường, mức tải, rubric, random variation hoặc yếu tố mùa vụ. Control tạo góc nhìn về **biến động theo thời gian không nhất thiết do checklist**.

### 6.3. First-pass yield

FPY = \(1-D/N\).

| Đội | FPY Pre | FPY Post | Change |
| --- | ---: | ---: | ---: |
| Pilot | **85%** | **91%** | **+6 pp** |
| Control | **87%** | **88%** | **+1 pp** |

FPY là **complement** của defective rate khi mọi unit được QA một lần và không có missing. Nó **không phải outcome độc lập** để đếm như thêm một bằng chứng mới về cùng hiệu quả.

## 7. Difference-in-Differences (DiD) thô

### 7.1. Công thức

Với defect rate \(p_{g,t}\) của group \(g\in\{Pilot,Control\}\) ở kỳ \(t\in\{Pre,Post\}\):

\[
\boxed{
\widehat\delta_{DiD}
=
(p_{Pilot,Post}-p_{Pilot,Pre})
-
(p_{Control,Post}-p_{Control,Pre}).
}
\]

Thay số:

\[
\widehat\delta_{DiD}
=(0{,}09-0{,}15)-(0{,}12-0{,}13)
=-0{,}06-(-0{,}01)
=\boxed{-0{,}05=-5\text{ pp}}.
\]

### 7.2. Diễn giải đúng của −5 pp

Trong dữ liệu giả lập, **Pilot giảm defective rate thêm 5 pp so với thay đổi đồng thời của Control**, nếu xét tỷ lệ gộp.

Để gọi đó là **tác động của checklist**, cần giả định rằng trong **tình huống không triển khai**, Pilot sẽ có xu hướng thay đổi như Control, sau khi xét cấu trúc phù hợp. Đây là **parallel-trends assumption** (không thể kiểm chứng đầy đủ chỉ với một cửa sổ trước và một sau).

Còn có rủi ro:

- Pilot đổi cơ cấu Simple/Complex.
- Một đội áp dụng rubric QA khác.
- Người làm chuyển đội, học hỏi lan sang Control.
- Mùa vụ/khách hàng/loại hồ sơ khác ngoài hai class.
- Chính sách chuyển unit vào bảng khác.
- Lỗi chưa kịp được ghi sổ hoặc time-to-QA tăng làm giảm mẫu số thực đo.

**Kết quả DiD ở đây là phép tính mô tả dưới giả định, không phải causal conclusion đã xác nhận.**

### 7.3. Vì sao −5 pp vẫn chưa chuẩn hóa?

Pilot chuyển từ **50/50 sang 60/40** Simple/Complex. Simple có defect rate thấp hơn Complex, nên một phần cải thiện Pilot là do tiếp nhận **dễ hơn**.

Control không đổi mix nên phép DiD thô **không tự loại được shift mix riêng ở Pilot**. Cần tính mức thay đổi trong từng complexity class hoặc chuẩn hóa cùng target mix.

## 8. Chuẩn hóa tỷ lệ lỗi theo cùng work mix

### 8.1. Defective rates trong class

| Đội × kỳ | Simple | Complex | Observed overall |
| --- | ---: | ---: | ---: |
| **Pilot Pre** | \(10/100=\) **10%** | \(20/100=\) **20%** | **15%** |
| **Pilot Post** | \(6/120=\) **5%** | \(12/80=\) **15%** | **9%** |
| **Control Pre** | \(8/100=\) **8%** | \(18/100=\) **18%** | **13%** |
| **Control Post** | \(7/100=\) **7%** | \(17/100=\) **17%** | **12%** |

Pilot giảm **5 pp trong Simple** và **5 pp trong Complex**. Control giảm **1 pp trong từng class**.

### 8.2. Target 50/50 cố định trước khi đối chiếu

Chọn \(q_{Simple}=q_{Complex}=0{,}5\). Defect rate standardized:

\[
\boxed{p^{std}_{g,t}=\sum_{s\in\{S,C\}}q_s p_{g,t,s}.}
\]

Pilot Pre:

\[
p^{std}_{Pilot,Pre}=0{,}5(10\%)+0{,}5(20\%)
=\boxed{15\%}.
\]

Pilot Post:

\[
p^{std}_{Pilot,Post}=0{,}5(5\%)+0{,}5(15\%)
=\boxed{10\%}.
\]

Control Pre:

\[
p^{std}_{Control,Pre}=0{,}5(8\%)+0{,}5(18\%)
=\boxed{13\%}.
\]

Control Post:

\[
p^{std}_{Control,Post}=0{,}5(7\%)+0{,}5(17\%)
=\boxed{12\%}.
\]

### 8.3. DiD đã chuẩn hóa

\[
\boxed{
\widehat\delta^{std}_{DiD}
=
(10\%-15\%)-(12\%-13\%)
=-5\%-(-1\%)
=\boxed{-4\text{ pp}}.
}
\]

**Không ghi −4 pp như mức giảm thực tế trên 200 Post units.** Pilot Post có observed \(18/200=9\%\), standardized 50/50 là 10%. Chỉ số standardized trả lời câu hỏi: “Nếu cả hai kỳ và hai đội được so với **cùng cơ cấu 50/50**, chênh thay đổi của Pilot so với Control là bao nhiêu?”

### 8.4. Standardization chưa tự giải quyết mọi confounding

Việc biết Simple/Complex chưa bảo đảm so “cùng loại việc” hoàn toàn. Trong Complex có thể khác:

- Mức tiền/rủi ro.
- Số bước xác minh.
- Nguồn khách.
- Kinh nghiệm nhân sự.
- Những case ưu tiên cao.
- Mức hỗ trợ và chính sách QA.

Cần xác định complexity **trước intervention**, giữ common support trong cả 4 group×period và kiểm tra các biến nền khác. Ngay cả khi standardized, nếu team-specific shocks khác nhau, parallel trends không còn hợp lý.

## 9. Tách chênh Pilot Pre→Post thành within-class và work-mix

Một phân rã **đại số đối xứng**, không phải nhận dạng nhân quả:

\[
R_{Post}-R_{Pre}
=
\sum_s\frac{w_{Post,s}+w_{Pre,s}}2
(r_{Post,s}-r_{Pre,s})
+
\sum_s(w_{Post,s}-w_{Pre,s})
\frac{r_{Post,s}+r_{Pre,s}}2.
\]

Trong Pilot:

- Pre shares \(w_{Pre}=(0{,}5,0{,}5)\).
- Post shares \(w_{Post}=(0{,}6,0{,}4)\).
- Changes within classes \((-0{,}05,-0{,}05)\).
- Averages of rates \(\bar r_{Simple}=(0{,}10+0{,}05)/2=0{,}075\), \(\bar r_{Complex}=(0{,}20+0{,}15)/2=0{,}175\).

**Within-class:**

\[
0{,}55(-0{,}05)+0{,}45(-0{,}05)
=\boxed{-0{,}05=-5\text{ pp}}.
\]

**Mix:**

\[
(0{,}6-0{,}5)(0{,}075)
+(0{,}4-0{,}5)(0{,}175)
\]

\[
=0{,}0075-0{,}0175
=\boxed{-0{,}01=-1\text{ pp}}.
\]

Đối soát:

\[
\boxed{-5\text{ pp within}-1\text{ pp mix}=-6\text{ pp observed}.}
\]

Control không đổi mix, nên cả thay đổi **−1 pp** là within-class theo hai biến phân loại. Khi lấy chênh Pilot−Control:

\[
-6-(-1)=-5\text{ pp raw DiD},
\]

và phần so trong cùng 50/50 work mix:

\[
-5-(-1)=\boxed{-4\text{ pp standardized DiD}}.
\]

Không coi việc Pilot nhận nhiều Simple là “gian lận”; đó có thể là thay đổi phân tuyến hợp lý. Nhưng nếu mục tiêu là **đo riêng hiệu quả checklist trên chất lượng thao tác**, phải tách work-mix effect ra để khỏi gán nhầm.

## 10. Đo năng suất và giờ công: không bình quân units/hour một cách tùy tiện

### 10.1. Observed units/person-hour

\[
Productivity=\frac{EligibleUnits}{DirectPersonHours}.
\]

| Đội × kỳ | Units | Hours | Units/person-hour | Hours/unit |
| --- | ---: | ---: | ---: | ---: |
| Pilot Pre | 200 | 60 | **3,333** | **0,300** |
| Pilot Post | 200 | 52 | **3,846** | **0,260** |
| Control Pre | 200 | 60 | **3,333** | **0,300** |
| Control Post | 200 | 58 | **3,448** | **0,290** |

**Điều kiện quan trọng:** \(H\) đã bao gồm time processing, direct QA và rework gán được cho cohort; nếu Post bỏ ghi rework hours, năng suất có thể tăng **ảo**.

### 10.2. DiD trên hours/unit

Hours/unit là metric **nhỏ hơn tốt hơn**, với cùng effort scope:

\[
\Delta Pilot=0{,}260-0{,}300=\boxed{-0{,}040\text{ h/unit}}.
\]

\[
\Delta Control=0{,}290-0{,}300=\boxed{-0{,}010\text{ h/unit}}.
\]

\[
DiD_{raw}=-0{,}040-(-0{,}010)
=\boxed{-0{,}030\text{ h/unit}}.
\]

Đây là **−1,8 phút/unit** tương đối so Control về metric giờ công trên unit, chưa điều chỉnh work mix và chưa kiểm chứng DiD assumptions.

### 10.3. Class-specific hours/unit

| Đội × kỳ | Simple hours/unit | Complex hours/unit |
| --- | ---: | ---: |
| Pilot Pre | \(20/100=\) **0,20** | \(40/100=\) **0,40** |
| Pilot Post | \(24/120=\) **0,20** | \(28/80=\) **0,35** |
| Control Pre | \(20/100=\) **0,20** | \(40/100=\) **0,40** |
| Control Post | \(19/100=\) **0,19** | \(39/100=\) **0,39** |

Chuẩn hóa mục tiêu 50% units Simple, 50% Complex:

\[
h^{std}_{Pilot,Pre}=0{,}5(0{,}20)+0{,}5(0{,}40)
=\boxed{0{,}300\text{ h/unit}}.
\]

\[
h^{std}_{Pilot,Post}=0{,}5(0{,}20)+0{,}5(0{,}35)
=\boxed{0{,}275\text{ h/unit}}.
\]

\[
h^{std}_{Control,Pre}=0{,}300,\qquad
h^{std}_{Control,Post}=0{,}5(0{,}19+0{,}39)
=\boxed{0{,}290}.
\]

\[
\boxed{
DiD^{std}_{hours/unit}
=(0{,}275-0{,}300)
-(0{,}290-0{,}300)
=-0{,}015\text{ h/unit}.
}
\]

**−0,015h = −0,9 phút/unit** trong kịch bản mix chuẩn hóa. Khác −1,8 phút/unit từ observed vì Pilot nhận thêm Simple trong Post.

### 10.4. Vì sao standardized productivity không là mean of class rates?

Target 50/50 theo **số units** yêu cầu:

\[
P^{std}
=\frac1{\sum_s q_s h_s},
\]

với \(h_s=hours_s/units_s\).

Pilot Post:

\[
P^{std}
=\frac1{0{,}5(0{,}20)+0{,}5(0{,}35)}
=\frac1{0{,}275}
\approx\boxed{3{,}636\text{ units/hour}}.
\]

Nếu tính \(0{,}5(1/0{,}20)+0{,}5(1/0{,}35)\) ≈3,929, đó là trung bình các **class productivity rates**, không phải throughput dưới target **50/50 theo units**. Không đánh tráo mẫu số.

## 11. Chất lượng cuối cùng và SLA: kiểm soát tác dụng phụ

### 11.1. Final yield theo cohort

Với giả định trong bảng, mỗi failed unit được rework đúng một lần và sau đó accepted hoặc rejected:

\[
G=N-D+R.
\]

| Nhóm × kỳ | First-pass yield | Recovery trên failed | Final accepted yield |
| --- | ---: | ---: | ---: |
| Pilot Pre | **85%** | \(26/30≈\) **86,67%** | \(196/200=\) **98%** |
| Pilot Post | **91%** | \(16/18≈\) **88,89%** | \(198/200=\) **99%** |
| Control Pre | **87%** | \(23/26≈\) **88,46%** | \(197/200=\) **98,5%** |
| Control Post | **88%** | \(21/24=\) **87,5%** | \(197/200=\) **98,5%** |

Pilot cải thiện final yield **+1 pp**, Control không đổi. Nhưng số rejected rất nhỏ (**2–4 mỗi ô**), nên không kết luận chắc về khác biệt thực khi chưa xem uncertainty và chất lượng QA.

### 11.2. SLA bàn giao lần đầu

| Nhóm × kỳ | On-time first | Rate |
| --- | ---: | ---: |
| Pilot Pre | 171/200 | **85,5%** |
| Pilot Post | 178/200 | **89%** |
| Control Pre | 173/200 | **86,5%** |
| Control Post | 176/200 | **88%** |

Raw DiD của first-handoff SLA:

\[
(89-85{,}5)-(88-86{,}5)
=\boxed{+2\text{ pp}}.
\]

Pilot Post có target mix 60/40 và SLA Simple/Complex khác. Chuẩn hóa 50/50:

\[
SLA^{std}_{Pilot,Post}
=0{,}5(111/120)+0{,}5(67/80)
=\boxed{88{,}125\%}.
\]

Pilot Pre 85,5%, Control Pre 86,5%, Control Post 88%, vì vậy:

\[
DiD^{std}_{SLA}
=(88{,}125-85{,}5)-(88-86{,}5)
=\boxed{+1{,}125\text{ pp}}.
\]

Điều này chỉ phản ánh **first-handoff on-time**. Một hồ sơ có thể bàn giao đúng hạn nhưng bị QA trả về và final acceptance trễ. Cần thêm timestamp final.

### 11.3. Cần đo accepted-and-on-time cuối

Đừng tính `good_and_on_time` bằng cách nhân hai tỷ lệ marginal \(99\%\times89\%\), vì chưa có quan hệ giữa cờ accepted và on-time theo work unit.

Nếu muốn:

\[
FinalGoodOnTimeRate=
\frac{\#\{i: finalAccepted_i=1\land finalAcceptedAt_i\le dueAt_i\}}
{N_{eligible}}.
\]

Cần `final_accepted_at`, frozen `due_at` và status maturity. **Bộ số 8 dòng không đủ** để tính KPI này.

### 11.4. Backlog do checklist giữ lại

Giảm First QA defect rate không nhất thiết tốt nếu tool ngăn hồ sơ khó tới first QA. Trong dữ liệu mô phỏng mọi eligible unit đã qua first QA; một rollout thực cần báo:

- Số eligible.
- Số blocked chưa chuyển QA.
- Block duration và nguyên nhân.
- Tỷ lệ override/bypass.
- Pending age P50/P90 và share overdue.
- Số cuối cùng được final accepted theo deadline.

**Nếu một đơn vị chưa được QA do tool chặn, nó không thể bị đếm là “đã qua first QA thành công”.**

## 12. Chi phí triển khai và business case chưa thể kết luận

### 12.1. Giả định cost scope

Chỉ để thực hành:

- Labor direct rate: **0,2 triệu VND/person-hour** (200.000 VND/h).
- Thời gian đào tạo Pilot triển khai: **12 person-hours**, **chưa nằm trong direct H ở bảng**.
- Chi phí triển khai đào tạo: \(12\times0{,}2=\boxed{2{,}4\text{ triệu VND}}\).
- Chi phí công cụ/license cho kỳ đo Post: **1,0 triệu VND**.
- **One-off/period implementation package:** \(2{,}4+1{,}0=\boxed{3{,}4\text{ triệu VND}}\).

Đây là các khoản chi minh họa, không bao gồm engineering build, maintenance, customer impact, opportunity cost nếu ca đào tạo không phải giờ incremental và các fixed overhead.

### 12.2. Direct labor cost observed Pilot

Pilot Pre:

\[
60\times0{,}2=\boxed{12{,}0\text{ triệu VND}}.
\]

Pilot Post:

\[
52\times0{,}2=\boxed{10{,}4\text{ triệu VND}}.
\]

Observed saving ở 200 units:

\[
\boxed{12{,}0-10{,}4=1{,}6\text{ triệu VND}}.
\]

Nếu **bỏ qua** mọi đối chứng và giả định tiết kiệm giờ là tiền có thể tránh được, còn trừ training+license:

\[
1{,}6-3{,}4=\boxed{-1{,}8\text{ triệu VND}}.
\]

Đây **không phải ROI nhân quả**: work mix thay đổi, Control cũng cải thiện, fixed vs avoidable labor chưa xác minh, còn benefits từ fewer errors/quality chưa được định giá.

### 12.3. Một kịch bản đơn giản có điều chỉnh Control và work mix

Từ chuẩn hóa:

\[
DiD^{std}_{hours/unit}=-0{,}015.
\]

Với **200 target units mix 50/50**, tiết kiệm effort **tương đối so Control**:

\[
200\times0{,}015=\boxed{3\text{ person-hours}}.
\]

Nếu giả định 100% tiết kiệm giờ **có thể chuyển thành tiền tránh được** ở 0,2 triệu/giờ:

\[
3\times0{,}2=\boxed{0{,}6\text{ triệu VND}}.
\]

Trừ minh họa training+license 3,4 triệu:

\[
0{,}6-3{,}4=\boxed{-2{,}8\text{ triệu VND}}.
\]

**Đây là scenario có điều kiện, không phải lợi nhuận thật hoặc treatment ROI đã được xác nhận.** Nó chưa tính tăng final accepted, giảm lỗi critical, khách hàng và bất định; cũng chưa xác nhận giảm giờ công thực sự giảm cash cost.

### 12.4. Break-even nên dựa trên chi phí có thể tránh được

Nếu công cụ có license cố định, training một lần, còn labor staff vẫn được trả lương dù bớt thao tác, **cash saving trong ngắn hạn có thể bằng 0** nhưng capacity freed có thể tạo value nếu sử dụng để xử lý backlog. Quyết định đúng phụ thuộc:

- **Avoidable/marginal labor** chứ không chỉ allocated average.
- Number of eligible units trong chu kỳ triển khai.
- License/training amortization horizon và maintenance.
- Rework cost riêng nếu được đo.
- Value của critical-error prevention, deadline và customer outcomes.
- Rủi ro automation false positives và bypass.

Không dùng một tỷ lệ giảm defect để suy ngay net profit.


## 13. Bản kế hoạch đo trước–sau: một tài liệu có thể bàn giao

Trước khi xây dashboard hoặc tung checklist, cần có một **measurement plan** được operations, QA, product/engineering và analytics đồng ý. Một bản kế hoạch đủ dùng không phải danh sách KPI rời rạc; nó phải nêu rõ ai làm gì, giai đoạn nào, dữ liệu lấy ở đâu, khi nào được phép diễn giải và điều kiện nào phải dừng.

### 13.1. Mẫu measurement plan cho tình huống giả lập

| Trường | Quyết định đã khóa |
| --- | --- |
| **Problem statement** | Hồ sơ fail first QA làm tăng rework và có nguy cơ trễ SLA |
| **Intervention** | Checklist + validation trước first QA, có log pass/fail/bypass |
| **Primary population** | Tất cả `work_unit_id` eligible first received trong cửa sổ |
| **Unit of analysis** | Work unit; khi team-level assignment cần group/cluster-aware inference |
| **Group definition** | Pilot triển khai checklist; Control BAU; assignment không ngẫu nhiên trong ví dụ |
| **Pre period** | [05/10,19/10/2026) UTC |
| **Wash-in** | [19/10,02/11/2026) UTC; không dùng làm Post |
| **Post period** | [02/11,16/11/2026) UTC |
| **Maturity** | 14 ngày từ entry cho QA final/rework; freeze extraction 03/12 |
| **Primary metric** | First QA defective-unit rate trên eligible work units, standardized theo predeclared mix 50/50 |
| **Primary contrast** | \((PilotPost-PilotPre)-(ControlPost-ControlPre)\) trên standardized rates |
| **Secondary metrics** | FPY, final yield, H/N, final accepted/H, first SLA, rework recovery |
| **Hard guardrails** | Critical escapes, personal-data incidents, final SLA, blocked/pending, false positives |
| **Work-mix controls** | Complexity preassigned Simple/Complex + kiểm tra variation trong class |
| **Source owner** | Ops work units, QA outcomes, labor ledger, SLA deadlines, checklist events |
| **Statistical plan** | Count/denominator reconciliation; interval/cluster-aware analysis; parallel-trend diagnostics |
| **Cost plan** | Direct hours, training, license, maintenance, avoidable cost/quality value |
| **Decision** | Go / iterate / rollback khi dữ liệu đủ, có guardrail + cost review |
| **Data integrity** | One unit→one first QA; mature outcomes; frozen due dates; no missing cost |
| **Versioning** | Metric definition, checklist rules, QA rubric, rollout state, extraction timestamp |
| **Approvers** | Ops lead, QA lead, engineering owner, analyst, finance khi tính economics |

### 13.2. SMART objective không được viết như kết quả đã biết

Ví dụ **mục tiêu đề xuất trước pilot**, không phải kết quả chắc chắn:

> “Trong bốn tuần rollout thử nghiệm gồm hai tuần wash-in và hai tuần theo dõi, cố gắng giảm **ít nhất 3 pp** first QA defective-unit rate chuẩn hóa 50/50 so với thay đổi của Control, **không vi phạm** critical-error, blocked backlog và final-on-time SLA guardrails. Sau khi có đủ 14 ngày follow-up, đánh giá intervals và cost trước khi mở rộng.”

**Threshold 3 pp là ngưỡng giả định do business lựa chọn**, không tự xuất phát từ thống kê. Nếu không có cost/value hoặc prior data, phải ghi rõ ngưỡng cần duyệt với stakeholders. Một mục tiêu có vẻ đạt về điểm ước lượng (−4 pp) vẫn chưa đủ ra quyết định nếu uncertainty, identification và guardrails chưa đạt.

### 13.3. Phân chia trách nhiệm RACI ngắn

| Công việc | Responsible | Accountable | Consulted |
| --- | --- | --- | --- |
| Mô tả quy trình và nhu cầu | Ops process owner | Ops manager | QA, product |
| Quy tắc checklist, bypass, kill switch | Engineering/product | Product owner | Ops, security |
| QA rubric và audit độc lập | QA reviewers | QA lead | Analytics |
| Data contract & metric specification | Analytics | Analytics lead | Ops, finance |
| Group assignment & rollout | Ops/engineering | Program owner | Analytics |
| Kiểm tra causality & uncertainty | Analytics | Analytics lead | Statistician nếu có |
| Cost/benefit & capital/operating policy | Finance | Finance owner | Ops, analytics |
| Go/iterate/rollback | Program steering owner | Business owner | Các nhóm trên |

RACI mang tính **mô hình**, không phải sơ đồ nhân sự thực tế. Tên owner cụ thể phải có trước deployment, không ghi “team sẽ xử lý”.

## 14. Thiết kế đánh giá: chọn mức độ bằng chứng phù hợp

### 14.1. Bậc 1 — Pre/post một nhóm

Ước lượng:

\[
\hat\delta_{before-after}
=p_{Pilot,Post}-p_{Pilot,Pre}.
\]

Ví dụ \(-6\) pp, hoặc \(-5\) pp nếu standardized Pilot 50/50.

**Ưu điểm:** dễ triển khai, theo dõi change và QA. **Giới hạn:** time trend, seasonality, mix shifts và đồng thời thay đổi khác không thể tự loại.

Dùng để **monitor**, **nhìn signals**, không đủ để khẳng định tác động của checklist.

### 14.2. Bậc 2 — Control group và Difference-in-Differences

\[
\hat\delta_{DiD}
=(p_{P,Post}-p_{P,Pre})
-(p_{C,Post}-p_{C,Pre}).
\]

Control cho thông tin về diễn biến không có checklist. Để diễn giải causal, cần ít nhất:

- **Parallel trends (trong trường hợp không treatment)**: xu hướng outcome kỳ vọng của Pilot và Control sẽ song song sau khi điều kiện hóa hoặc chuẩn hóa đúng biến nền.
- **No differential concurrent shocks**: không có thay đổi QA, staffing, source, contract hoặc risk riêng Pilot trùng rollout, trừ khi đo/điều chỉnh được.
- **No spillovers/anticipation**: Control không áp dụng checklist qua người/tri thức chung, Pilot không đổi hành vi từ trước vì biết sắp rollout.
- **Stable eligible population/measurement**: cùng rule định nghĩa defect/QA và cách theo dõi mọi unit đủ điều kiện.
- **Common support**: các class/covariates cần so sánh tồn tại trong các nhóm và kỳ.
- **No selective post-treatment inclusion**: các units bị tool chặn không bị loại khỏi primary sample.

Dữ liệu 8 ô có **một window Pre** và **một window Post**, nên **không thể kiểm chứng parallel pretrends**. Cần thêm nhiều tuần trước intervention để vẽ xu hướng, kiểm tra level/shape và placebo dates; dù pretrends tương đồng cũng không chứng minh assumptions chắc chắn.

### 14.3. Bậc 3 — Randomized pilot

Nếu khả thi, **random assignment** thường đáng tin hơn đối với causal effect:

- Randomize **work unit** nếu checklist không tạo học hỏi chung và policy cho phép; cần quản lý unit identity và contamination.
- Randomize **team/shift clusters** nếu checklist thay đổi hành vi cả ca hoặc nhân viên.
- **Switchback** khi can thiệp có thể bật/tắt theo khối thời gian và carryover nhỏ; cần washout và điều chỉnh autocorrelation.
- **Staggered rollout** nếu bắt buộc triển khai từng đội, có thiết kế thời điểm rollout hợp lý và phân tích phù hợp, không dùng naive two-way fixed effects khi effects heterogenous theo cohort/time.

Dù random, phải đánh giá:

- Assignment integrity, balance, sample ratio mismatch nếu phân bổ theo xác suất cố định.
- Compliance và bypass logging; phân tích **intention-to-treat** làm chính.
- Outcomes gồm cả pending/blocked.
- Treatment unit/cluster correlation đúng trong inference.
- Guardrails safety, privacy và process quality không được đánh đổi.

### 14.4. Bậc 4 — Interrupted time series

Nếu toàn bộ đơn vị vận hành phải triển khai cùng lúc và không có Control, có thể thu thập nhiều điểm theo ngày/tuần trước và sau để dùng **interrupted time-series**:

\[
Y_t=\beta_0+\beta_1t+\beta_2Post_t
+\beta_3TimeAfter_t+\epsilon_t.
\]

Tuy nhiên cần:

- Nhiều mốc đủ ổn định, xử lý seasonality/autocorrelation.
- Cùng population và rubric theo thời gian.
- Không có chính sách đồng thời làm gián đoạn trend.
- Phân tích level vs slope change.
- Cẩn trọng với carryover, wash-in và outliers.

Không ước lượng mô hình đáng tin từ chỉ **hai điểm tổng Pre/Post**.

### 14.5. Phân tích nguyên nhân không giống đánh giá tác động

Root-cause review có thể phát hiện “lỗi thiếu trường” giảm. Điều này hỗ trợ **cơ chế hợp lý** của checklist, nhưng không chứng minh checklist gây giảm nếu:

- QA policy đã bớt coi lỗi này là fail.
- Hồ sơ thiếu trường bị chặn, chưa vào mẫu kiểm.
- Một hệ thống upstream khác đồng thời thêm validation.
- Nhân viên mới học quy định dù không dùng checklist.

Nên dùng **triangulation**: QA reason mix + data/telemetry + so sánh theo nhóm + audit độc lập + khi có thể randomized design.

## 15. Định lượng uncertainty và mục tiêu cỡ mẫu

### 15.1. Điểm ước lượng chưa phải kết luận thống kê

Ví dụ có mỗi ô team×period **200 units**, được phân tiếp Simple/Complex (n=80–120 ở vài ô). Một lỗi ít hơn trong nhóm n=80 có thể đổi rate **1,25 pp**.

Không công bố “giảm chính xác 4 pp” như một đại lượng biết chắc cho population. Đây là **point estimate** từ dữ liệu giả lập. Cần intervals, threshold có ý nghĩa kinh doanh và đánh giá assumptions.

### 15.2. Approximate SE cho hai tỷ lệ độc lập: chỉ để hiểu độ biến thiên

Giả sử (không chắc đúng trong production) mỗi unit là Bernoulli độc lập:

\[
SE(\hat p_1-\hat p_0)
\approx\sqrt{
\frac{\hat p_1(1-\hat p_1)}{n_1}
+\frac{\hat p_0(1-\hat p_0)}{n_0}
}.
\]

Với Pilot Pre 30/200 và Post 18/200:

\[
SE\approx
\sqrt{\frac{0{,}15(0{,}85)}{200}
+\frac{0{,}09(0{,}91)}{200}}
\approx\boxed{0{,}03236}.
\]

Khoảng Wald 95% thô cho Post−Pre:

\[
-0{,}06\pm1{,}96(0{,}03236)
\approx\boxed{[-0{,}1234,\ +0{,}0034]}.
\]

Khoảng **chứa 0**, ngay cả khi observed change là −6 pp. **Đây không phải interval causal**; còn chưa chỉnh work mix, clustering hoặc time dependence.

### 15.3. Ước lượng DiD đơn giản từ bốn cell rates

Nếu **giả định bốn groups Pre/Post độc lập theo unit, mỗi n=200**, một variance plug-in:

\[
Var(\hat\delta_{DiD})
\approx\sum_{g,t}\frac{\hat p_{g,t}(1-\hat p_{g,t})}{n_{g,t}}.
\]

Từ bốn tỷ lệ 0,15;0,09;0,13;0,12:

\[
SE_{DiD}\approx
\sqrt{
\frac{
0{,}15(0{,}85)+0{,}09(0{,}91)
+0{,}13(0{,}87)+0{,}12(0{,}88)
}{200}
}
\approx\boxed{0{,}0463}.
\]

Khoảng Wald 95% cho DiD thô −5 pp:

\[
-0{,}05\pm1{,}96(0{,}0463)
\approx\boxed{[-0{,}1407,\ +0{,}0407]}.
\]

**Chứa 0**. Và quan trọng hơn, nếu một Team duy nhất mỗi arm, variation giữa units **không** thay thế được variation giữa nhiều team clusters. Với một team mỗi arm, không thể dùng số units để suy cluster-level standard error đáng tin; design phải cải thiện trước khi cố kết luận nhân quả.

### 15.4. Cỡ mẫu kế hoạch: không dùng 200/unit/arm như bảo chứng power

Để hiểu quy mô, một ví dụ **randomized two-arm độc lập**, \(p_{control}=0{,}15\), \(p_{treatment}=0{,}10\), chênh tuyệt đối \(0{,}05\), alpha hai phía 5%, power mục tiêu 80%:

Công thức normal approximation thô:

\[
n_{\text{mỗi arm}}\approx
\frac{
2\bar p(1-\bar p)(z_{.975}+z_{.8})^2
}{
(p_{control}-p_{treatment})^2
},
\]

với \(\bar p=0{,}125\), \(z_{.975}\approx1{,}96\), \(z_{.8}\approx0{,}84\).

\[
n\approx
\frac{2(0{,}125)(0{,}875)(2{,}8)^2}{0{,}05^2}
=\boxed{686\text{ units/arm (xấp xỉ)}}.
\]

Đây là **minh họa sizing cho two-arm independent RCT**, không phải power calculation cho DiD/cluster pilot trong bài. Khi random theo team/shift cần design effect, intraclass correlation, số clusters, attrition/missing outcome và multiple guardrails; có thể cần nhiều hơn đáng kể.

### 15.5. Chọn ngưỡng dựa business value, không p-value

Một thay đổi giảm 4 pp tương ứng **8 first QA fails ít hơn trên 200 units ở cùng target mix** theo điểm ước lượng so Control:

\[
200\times0{,}04=\boxed{8\text{ defect cases}}.
\]

Nhưng:

- Không phải 8 defective units “được checklist cứu chắc chắn”.
- Không phải doanh thu/lợi nhuận 8 lần một con số cố định.
- Chưa biết chi phí rework và severity của 8 cases.
- Chưa có CI đủ chặt hoặc causal identification.
- Checklist có thể tăng false positives/blocked backlog.

Muốn business case, đo **marginal avoidable cost per prevented defect**, lost time, quality impact và phí triển khai, kèm uncertainty và target scale.

## 16. Data contract và kiểm soát chất lượng triển khai

### 16.1. Log tối thiểu theo work unit

| Trường | Mục đích | Ràng buộc |
| --- | --- | --- |
| `work_unit_id` | Khóa unique đơn vị | Không duplicate trong fact |
| `eligible_at` | Tham gia cohort | UTC, immutable business event |
| `assigned_team_id` | Pilot/Control | Snapshot tại assignment |
| `work_class_before` | Simple/Complex | Frozen trước checklist |
| `process_version` | Baseline/checklist/wash-in | Không trộn theo updated_at |
| `checklist_exposed_at` | Kiểm tra compliance | NULL hợp lệ trong Control/Pre |
| `checklist_result` | Pass, fail, bypass, error | Tách compliance khỏi outcome |
| `first_handoff_at` | KPI bàn giao đầu | Nullable khi blocked, không tự zero |
| `first_qa_at` | Thời điểm outcome đầu | Không thay bằng latest QA |
| `first_qa_failed` | Primary outcome | True/False/Unknown |
| `rework_attempt_id` | Lần xử lý lại | Có thể nhiều events/unit |
| `final_status` | Accepted/rejected/pending | Maturity-aware |
| `final_disposition_at` | Final SLA và lead time | Theo unit |
| `sla_due_at_frozen` | Deadline trước intervention | Không sửa ngược |
| `labor_activity_id` | Effort ledger | Một entry, phải dedup |
| `direct_person_hours` | Labor per entry | Nonnegative, cùng scope |
| `critical_escape_flag` | Quality guardrail | Có follow-up hợp lệ |
| `ingested_at` | Data freshness/late arrival | Bitemporal logging |
| `qa_rubric_version` | So sánh chất lượng | Không đổi âm thầm |

Không dùng `updated_at` trên work_unit để đo ngày quality outcome; một nhân viên có thể sửa mô tả sau khi hồ sơ đã được accepted.

### 16.2. Một work unit có thể có nhiều QA events

**Ví dụ độc lập:** unit W1 fail first QA, có hai rework attempts rồi accepted. Nếu:

~~~text
work_unit_id   qa_attempt   outcome
W1             1            failed
W1             2            failed
W1             3            accepted
~~~

thì:

- Eligible units = **1**.
- First QA failed units = **1**.
- Final accepted = **1**.
- QA attempts = **3**.
- Rework attempts có thể = **2** theo process definition.
- Chất lượng first-pass vẫn fail, không bị “sửa lại lịch sử” thành pass.

Không dùng `COUNT(*)` QA rows làm số work units hoặc denominator defect rate. Cần `ROW_NUMBER() OVER (PARTITION BY work_unit_id ORDER BY qa_at,event_seq)` để xác định first event đáng tin; nếu event duplicate/retry, dedup trước.

### 16.3. Join labor và QA phải preaggregate

Work unit W1 có 3 QA events, 4 labor entries. Nếu join hai bảng chi tiết bằng `work_unit_id`, kết quả có thể có **12 rows**. `SUM(labor_hours)` lúc đó bị nhân 3; `COUNT(first_failed)` cũng có thể bị nhân.

Cách đúng:

1. Dedup QA events; tạo **one row/work unit** với first/final states.
2. Dedup labor entries; group **one row/work unit** với total attributed hours.
3. Join với eligible work-unit dimension **one-to-one**.
4. Kiểm tra n unique IDs và totals không đổi ngoài dự kiến.

### 16.4. Freeze cohort, workload classification và process version

Một unit được nhận **trước rollout** nhưng hoàn tất QA **trong wash-in** không được tự đổi thành treated chỉ vì thời gian QA nằm sau rollout. Trong design thực cần:

- Assignment/version được xác định tại **eligible_at**.
- Những units thuộc Pre phải hoàn tất first QA theo **baseline protocol**, không được ngầm chuyển sang checklist giữa lifecycle.
- Nếu chuyển version bắt buộc, đánh dấu **crossover** và báo policy/exclusion sensitivity minh bạch; không bí mật xóa họ.
- Chi phí/QA outcomes của Pre vẫn có thể được quan sát sau khi wash-in bắt đầu, nhưng **treatment exposure phải nhất quán**.
- Period membership dựa **eligible_at**, không dựa thời gian accepted sau can thiệp.

Điều này tránh contamination do pre units còn đang được xử lý lúc checklist đi vào production.

### 16.5. Late data và snapshot version

Một QA fail có `qa_at=14/11` nhưng tới 18/11 mới ingested. Nếu chạy báo cáo ngày 16/11 rồi ngày 03/12, kết quả có thể khác. Cần:

- Define **event-time cutoff** và **extraction-time cutoff**.
- Watermarks cho QA và labor.
- Khi nào dùng corrected retrospective snapshot vs knowledge-as-of.
- Restatement policy khi phát hiện lỗi hậu kiểm.
- Metric version sau khi rubric được cập nhật.

Không ép số chưa nhận được bằng 0. **Missing outcome ≠ passed outcome**.

### 16.6. Data readiness gate trước phân tích

Trước khi tính DiD hoặc ra quyết định, xác nhận:

- Không duplicate eligible work units.
- Không thiếu first QA result cho eligible mature cohort trong data contract.
- Có đủ rework/final statuses hoặc pending được xử lý riêng.
- No negative labor hours không có adjustment rule.
- Direct labor có coverage tương đương Pre/Post và Pilot/Control.
- Không có units rơi khỏi sample do checklist blocked.
- On-time frozen deadline đầy đủ.
- Các class có đủ unit ở mọi group×period.
- Không đổi QA rubric/coding giữa periods hoặc thay đổi được theo version.
- Không có leak qua team assignment/telemetry.
- Cost data và status final đủ maturity.

**Nếu gate lỗi, kết quả báo Preliminary/Blocked, không “chạy tạm” rồi đánh dấu hoàn thành.**

## 17. Python/pandas: tạo dữ liệu và tính kết quả có thể tái lập

Các khối Python bên dưới **tự chứa**, chỉ cần pandas/NumPy; không cần file, không gọi hệ thống thật. Chạy theo thứ tự trong môi trường riêng. Để đúng việc đo pre/post, tránh sử dụng group mean của các tỷ lệ từng dòng trước khi cộng counts.

### 17.1. Tạo tám ô và kiểm tra bất biến

~~~python
import pandas as pd
import numpy as np

# All counts are at team × period × preassigned class grain.
# H includes processing, direct QA and rework attributed
# to eligible cohorts, but NOT 12h implementation training.
df = pd.DataFrame([
    ("Pilot",  "Pre", "Simple", 100,10, 8, 91,20.0),
    ("Pilot",  "Pre", "Complex",100,20,18, 80,40.0),
    ("Pilot",  "Post","Simple", 120, 6, 6,111,24.0),
    ("Pilot",  "Post","Complex", 80,12,10, 67,28.0),
    ("Control","Pre", "Simple", 100, 8, 7, 92,20.0),
    ("Control","Pre", "Complex",100,18,16, 81,40.0),
    ("Control","Post","Simple", 100, 7, 6, 94,19.0),
    ("Control","Post","Complex",100,17,15, 82,39.0),
],columns=[
    "team","period","work_class","units",
    "first_failed","recovered",
    "first_on_time","direct_person_hours"
])

assert len(df)==8
assert df[["team","period","work_class"]].duplicated().sum()==0
assert set(df["team"])=={"Pilot","Control"}
assert set(df["period"])=={"Pre","Post"}
assert set(df["work_class"])=={"Simple","Complex"}

for name in ["units","first_failed","recovered","first_on_time"]:
    assert (df[name]>=0).all()

assert (df["units"]>0).all()
assert (df["direct_person_hours"]>0).all()
assert (df["first_failed"]<=df["units"]).all()
assert (df["recovered"]<=df["first_failed"]).all()
assert (df["first_on_time"]<=df["units"]).all()

df["first_good"] = df["units"]-df["first_failed"]
df["rejected_after_rework"] = (
    df["first_failed"]-df["recovered"]
)
df["final_accepted"] = (
    df["first_good"]+df["recovered"]
)

assert (
    df["final_accepted"]+df["rejected_after_rework"]
    ==df["units"]
).all()

for name, expected in {
    "units":800,"first_failed":98,"recovered":86,
    "rejected_after_rework":12,"first_good":702,
    "final_accepted":788,"first_on_time":698,
    "direct_person_hours":230
}.items():
    assert np.isclose(df[name].sum(),expected)

print(df.to_string(index=False))
~~~

### 17.2. Tổng hợp team×period trước khi tính rates

~~~python
measures = [
    "units","first_failed","recovered",
    "rejected_after_rework","first_good",
    "final_accepted","first_on_time",
    "direct_person_hours"
]

summary = (
    df.groupby(["team","period"])[measures].sum()
    .sort_index()
)

summary["defect_rate"] = (
    summary["first_failed"]/summary["units"]
)
summary["fpy"] = (
    summary["first_good"]/summary["units"]
)
summary["final_yield"] = (
    summary["final_accepted"]/summary["units"]
)
summary["first_sla"] = (
    summary["first_on_time"]/summary["units"]
)
summary["hours_per_unit"] = (
    summary["direct_person_hours"]/summary["units"]
)
summary["gross_productivity"] = (
    summary["units"]/summary["direct_person_hours"]
)
summary["good_productivity"] = (
    summary["final_accepted"]/summary["direct_person_hours"]
)
summary["rework_recovery"] = (
    summary["recovered"]/
    summary["first_failed"].replace(0,np.nan)
)

assert np.isclose(summary.loc[("Pilot","Pre"),"defect_rate"],0.15)
assert np.isclose(summary.loc[("Pilot","Post"),"defect_rate"],0.09)
assert np.isclose(summary.loc[("Control","Pre"),"defect_rate"],0.13)
assert np.isclose(summary.loc[("Control","Post"),"defect_rate"],0.12)

assert np.isclose(summary.loc[("Pilot","Pre"),"final_yield"],.98)
assert np.isclose(summary.loc[("Pilot","Post"),"final_yield"],.99)
assert np.isclose(summary.loc[("Control","Pre"),"final_yield"],.985)
assert np.isclose(summary.loc[("Control","Post"),"final_yield"],.985)

print(summary.round(5))
~~~

### 17.3. Tính Difference-in-Differences thô

~~~python
p_pre = summary.loc[("Pilot","Pre"),"defect_rate"]
p_post = summary.loc[("Pilot","Post"),"defect_rate"]
c_pre = summary.loc[("Control","Pre"),"defect_rate"]
c_post = summary.loc[("Control","Post"),"defect_rate"]

pilot_change = p_post-p_pre
control_change = c_post-c_pre
raw_did = pilot_change-control_change

assert np.isclose(pilot_change,-.06)
assert np.isclose(control_change,-.01)
assert np.isclose(raw_did,-.05)

print("Pilot change:",pilot_change)
print("Control change:",control_change)
print("Raw DiD defect-rate difference:",raw_did)
~~~

### 17.4. Chuẩn hóa tỷ lệ theo target mix

~~~python
idx = pd.MultiIndex.from_product(
    [["Pilot","Control"],["Pre","Post"],["Simple","Complex"]],
    names=["team","period","work_class"]
)

class_fact = (
    df.set_index(["team","period","work_class"])
    .reindex(idx)
)
assert not class_fact["units"].isna().any()
assert (class_fact["units"]>0).all()

class_fact["defect_rate"] = (
    class_fact["first_failed"]/class_fact["units"]
)
class_fact["hours_per_unit"] = (
    class_fact["direct_person_hours"]/class_fact["units"]
)
class_fact["on_time_rate"] = (
    class_fact["first_on_time"]/class_fact["units"]
)
class_fact["unit_share"] = (
    class_fact["units"]/
    class_fact.groupby(level=["team","period"])["units"].transform("sum")
)

target_share = {"Simple":.5,"Complex":.5}
class_fact["target_share"] = (
    class_fact.index.get_level_values("work_class").map(
        target_share
    ).astype(float)
)

class_fact["std_defect_piece"] = (
    class_fact["target_share"]*class_fact["defect_rate"]
)
class_fact["std_effort_piece"] = (
    class_fact["target_share"]*class_fact["hours_per_unit"]
)
class_fact["std_sla_piece"] = (
    class_fact["target_share"]*class_fact["on_time_rate"]
)

std = class_fact.groupby(level=["team","period"]).agg(
    std_defect=("std_defect_piece","sum"),
    std_hours_per_unit=("std_effort_piece","sum"),
    std_first_sla=("std_sla_piece","sum")
)
std["std_gross_productivity"] = 1/std["std_hours_per_unit"]

def did(series):
    return (
        series.loc[("Pilot","Post")]
        -series.loc[("Pilot","Pre")]
        -series.loc[("Control","Post")]
        +series.loc[("Control","Pre")]
    )

assert np.isclose(std.loc[("Pilot","Pre"),"std_defect"],.15)
assert np.isclose(std.loc[("Pilot","Post"),"std_defect"],.10)
assert np.isclose(std.loc[("Control","Pre"),"std_defect"],.13)
assert np.isclose(std.loc[("Control","Post"),"std_defect"],.12)
assert np.isclose(did(std["std_defect"]),-.04)

assert np.isclose(std.loc[("Pilot","Pre"),"std_hours_per_unit"],.30)
assert np.isclose(std.loc[("Pilot","Post"),"std_hours_per_unit"],.275)
assert np.isclose(std.loc[("Control","Pre"),"std_hours_per_unit"],.30)
assert np.isclose(std.loc[("Control","Post"),"std_hours_per_unit"],.29)
assert np.isclose(did(std["std_hours_per_unit"]),-.015)

assert np.isclose(
    std.loc[("Pilot","Post"),"std_first_sla"],.88125
)
assert np.isclose(did(std["std_first_sla"]),.01125)

print(std.round(5))
print({
    "DiD_std_defect_pp":100*did(std["std_defect"]),
    "DiD_std_minutes_per_unit":
        60*did(std["std_hours_per_unit"]),
    "DiD_std_first_SLA_pp":100*did(std["std_first_sla"])
})
~~~

**Giải thích sự khác nhau:** total observed Pilot Post defect rate **9%**, standardized Pilot Post defect rate **10%**. Đây là hai số có câu hỏi khác nhau; không sửa dữ liệu 18 defective units thành 20 để “đúng 10%”. Standardization là phép ước lượng trên target mix.

### 17.5. Kiểm tra chênh work mix đúng bằng phân rã đại số

~~~python
pilot_pre = class_fact.loc[("Pilot","Pre")]
pilot_post = class_fact.loc[("Pilot","Post")]

w0 = pilot_pre["unit_share"]
w1 = pilot_post["unit_share"]
r0 = pilot_pre["defect_rate"]
r1 = pilot_post["defect_rate"]

within_component = (((w0+w1)/2)*(r1-r0)).sum()
mix_component = ((w1-w0)*((r0+r1)/2)).sum()

observed_pilot_change = (
    summary.loc[("Pilot","Post"),"defect_rate"]
    -summary.loc[("Pilot","Pre"),"defect_rate"]
)

assert np.isclose(within_component,-.05)
assert np.isclose(mix_component,-.01)
assert np.isclose(
    within_component+mix_component,
    observed_pilot_change
)

print({
    "within_class_component_pp":100*within_component,
    "work_mix_component_pp":100*mix_component,
    "total_observed_change_pp":100*observed_pilot_change
})
~~~

### 17.6. Chi phí triển khai là một bảng riêng

~~~python
labor_rate_m_per_hour = .2
training_hours = 12.0
license_m = 1.0

pilot_pre_hours = summary.loc[
    ("Pilot","Pre"),"direct_person_hours"
]
pilot_post_hours = summary.loc[
    ("Pilot","Post"),"direct_person_hours"
]

observed_pilot_labor_saving_m = (
    pilot_pre_hours-pilot_post_hours
)*labor_rate_m_per_hour

implementation_cost_m = (
    training_hours*labor_rate_m_per_hour+license_m
)

std_incremental_hours_saved_for_200 = (
    -did(std["std_hours_per_unit"])*200
)

std_incremental_saving_m = (
    std_incremental_hours_saved_for_200
    *labor_rate_m_per_hour
)

assert np.isclose(observed_pilot_labor_saving_m,1.6)
assert np.isclose(implementation_cost_m,3.4)
assert np.isclose(std_incremental_hours_saved_for_200,3.0)
assert np.isclose(std_incremental_saving_m,.6)
assert np.isclose(
    std_incremental_saving_m-implementation_cost_m,-2.8
)

print({
    "observed_Pilot_labor_saving_m":observed_pilot_labor_saving_m,
    "implementation_cost_m":implementation_cost_m,
    "scenario_std_incremental_saving_m":std_incremental_saving_m,
    "scenario_net_m_excluding_quality_value":
        std_incremental_saving_m-implementation_cost_m
})
~~~

**Không diễn giải `scenario_net_m` là treatment profit thực nghiệm.** Cần chi phí tránh được, final delivery outcomes, critical errors, long-run adoption và thiết kế causal có đủ bằng chứng.

### 17.7. So sánh tỷ lệ SLA và final quality phải giữ timing

~~~python
raw_sla_did = did(summary["first_sla"])
raw_final_yield_did = did(summary["final_yield"])

assert np.isclose(raw_sla_did,.02)
assert np.isclose(raw_final_yield_did,.01)

assert summary.loc[("Pilot","Post"),"final_accepted"]==198
assert summary.loc[("Control","Post"),"final_accepted"]==197

print("DiD raw first handoff SLA (pp):",100*raw_sla_did)
print("DiD raw final accepted yield (pp):",
      100*raw_final_yield_did)
~~~

Đây là tỷ lệ **first handoff on-time** và **final yield riêng**, không phải tỷ lệ **final accepted by deadline**; chưa có joint timestamp để tính một KPI kết hợp.

## 18. SQL PostgreSQL: tái tạo pre/post và DiD từ số đếm

SQL ở đây minh họa **PostgreSQL** với dữ liệu `VALUES` tự chứa, không truy cập cơ sở dữ liệu nội bộ. Để có mã đơn giản và tránh lỗi quan hệ nhiều-nhiều, dữ liệu đã ở đúng grain **team×period×class**.

### 18.1. SQL cho raw DiD và reconciliation

~~~sql
-- PostgreSQL: 8 rows at team × period × preassigned class.
WITH x(
    team,period,work_class,
    units,first_failed,recovered,first_on_time,
    direct_person_hours
) AS (
    VALUES
      ('Pilot',  'Pre', 'Simple', 100,10, 8, 91,20::numeric),
      ('Pilot',  'Pre', 'Complex',100,20,18, 80,40::numeric),
      ('Pilot',  'Post','Simple', 120, 6, 6,111,24::numeric),
      ('Pilot',  'Post','Complex', 80,12,10, 67,28::numeric),
      ('Control','Pre', 'Simple', 100, 8, 7, 92,20::numeric),
      ('Control','Pre', 'Complex',100,18,16, 81,40::numeric),
      ('Control','Post','Simple', 100, 7, 6, 94,19::numeric),
      ('Control','Post','Complex',100,17,15, 82,39::numeric)
),
by_group AS (
    SELECT
        team,period,
        SUM(units) AS n,
        SUM(first_failed) AS d,
        SUM(recovered) AS r,
        SUM(units-first_failed+recovered) AS accepted,
        SUM(first_on_time) AS on_time,
        SUM(direct_person_hours) AS hours
    FROM x
    GROUP BY team,period
),
rates AS (
    SELECT *,
        d::numeric/NULLIF(n,0) AS defect_rate,
        on_time::numeric/NULLIF(n,0) AS first_sla_rate,
        hours/NULLIF(n,0) AS hours_per_unit,
        accepted::numeric/NULLIF(n,0) AS final_yield
    FROM by_group
)
SELECT
    team,period,n,d,r,accepted,on_time,hours,
    defect_rate,first_sla_rate,
    hours_per_unit,final_yield
FROM rates
ORDER BY team,period;
~~~

Kỳ vọng: Control Pre **26/200=13%**, Control Post **24/200=12%**, Pilot Pre **30/200=15%**, Pilot Post **18/200=9%**. Nếu cần tính DiD ngay trong SQL, lấy pivot nhóm/kỳ hoặc conditional aggregation **trên rates đã tính**, tránh cộng các tỷ lệ khi chưa thống nhất denominator.

### 18.2. SQL tính standardized DiD qua target mix 50/50

~~~sql
WITH x(team,period,work_class,n,d,h,on_time) AS (
    VALUES
      ('Pilot','Pre', 'Simple',100,10,20::numeric, 91),
      ('Pilot','Pre', 'Complex',100,20,40::numeric, 80),
      ('Pilot','Post','Simple',120, 6,24::numeric,111),
      ('Pilot','Post','Complex', 80,12,28::numeric, 67),
      ('Control','Pre', 'Simple',100, 8,20::numeric, 92),
      ('Control','Pre', 'Complex',100,18,40::numeric, 81),
      ('Control','Post','Simple',100, 7,19::numeric, 94),
      ('Control','Post','Complex',100,17,39::numeric, 82)
),
target(work_class,unit_share) AS (
    VALUES ('Simple',0.5::numeric),('Complex',0.5::numeric)
),
metrics AS (
    SELECT
        x.team,x.period,x.work_class,t.unit_share,
        x.d::numeric/NULLIF(x.n,0) AS p_defect,
        x.h/NULLIF(x.n,0) AS hours_per_unit,
        x.on_time::numeric/NULLIF(x.n,0) AS first_sla
    FROM x
    JOIN target AS t USING(work_class)
),
std AS (
    SELECT
        team,period,
        SUM(unit_share*p_defect) AS std_defect,
        SUM(unit_share*hours_per_unit) AS std_hours_per_unit,
        SUM(unit_share*first_sla) AS std_first_sla
    FROM metrics
    GROUP BY team,period
),
wide AS (
    SELECT
        MAX(std_defect) FILTER (
            WHERE team='Pilot' AND period='Pre'
        ) AS pp_def,
        MAX(std_defect) FILTER (
            WHERE team='Pilot' AND period='Post'
        ) AS po_def,
        MAX(std_defect) FILTER (
            WHERE team='Control' AND period='Pre'
        ) AS cp_def,
        MAX(std_defect) FILTER (
            WHERE team='Control' AND period='Post'
        ) AS co_def,
        MAX(std_hours_per_unit) FILTER (
            WHERE team='Pilot' AND period='Pre'
        ) AS pp_h,
        MAX(std_hours_per_unit) FILTER (
            WHERE team='Pilot' AND period='Post'
        ) AS po_h,
        MAX(std_hours_per_unit) FILTER (
            WHERE team='Control' AND period='Pre'
        ) AS cp_h,
        MAX(std_hours_per_unit) FILTER (
            WHERE team='Control' AND period='Post'
        ) AS co_h
    FROM std
)
SELECT
    (po_def-pp_def)-(co_def-cp_def) AS did_std_defect,
    (po_h-pp_h)-(co_h-cp_h) AS did_std_hours_per_unit
FROM wide;
~~~

Kỳ vọng **−0,04** và **−0,015 giờ/unit**. Query tính quality/effort trên cùng target mix, nhưng **không tự kiểm chứng parallel trends** hoặc xóa confounding chưa quan sát.

### 18.3. SQL production giả định: tránh nhân work unit khi join log

Nếu có các bảng giả định:

- `ops.eligible_work_units(work_unit_id,eligible_at,team_id,work_class_pre,process_version,sla_due_at_frozen)`.
- `ops.qa_events(qa_event_id,work_unit_id,qa_at,attempt_seq,passed,status_version)`.
- `ops.labor_entries(labor_entry_id,work_unit_id,person_hours,activity_type)`.
- `ops.final_outcomes(work_unit_id,final_status,final_disposition_at)`.

Cần **chuẩn hóa mỗi bảng ở đúng grain** trước:

~~~sql
-- Schema names illustrative, not verified real tables.
WITH eligible AS (
    SELECT
        work_unit_id,
        eligible_at,
        team_id,
        work_class_pre,
        process_version,
        sla_due_at_frozen
    FROM ops.eligible_work_units
    WHERE (
        eligible_at >=
          TIMESTAMPTZ '2026-10-05 00:00:00+00'
        AND eligible_at <
          TIMESTAMPTZ '2026-10-19 00:00:00+00'
    ) OR (
        eligible_at >=
          TIMESTAMPTZ '2026-11-02 00:00:00+00'
        AND eligible_at <
          TIMESTAMPTZ '2026-11-16 00:00:00+00'
    )
),
qa_ordered AS (
    SELECT
        q.work_unit_id,
        q.qa_at,
        q.passed,
        ROW_NUMBER() OVER (
            PARTITION BY q.work_unit_id
            ORDER BY q.qa_at,q.attempt_seq,q.qa_event_id
        ) AS rn
    FROM ops.qa_events AS q
    JOIN eligible AS e USING(work_unit_id)
    -- Source must first dedup retries/corrections.
),
first_qa AS (
    SELECT work_unit_id,qa_at,passed,
           (passed IS FALSE) AS first_failed
    FROM qa_ordered
    WHERE rn=1
),
labor_by_unit AS (
    SELECT
        l.work_unit_id,
        SUM(l.person_hours) AS hours
    FROM ops.labor_entries AS l
    JOIN eligible AS e USING(work_unit_id)
    GROUP BY l.work_unit_id
),
unit_fact AS (
    SELECT
        e.work_unit_id,e.team_id,e.work_class_pre,
        CASE
            WHEN e.eligible_at <
              TIMESTAMPTZ '2026-10-19 00:00:00+00'
                THEN 'Pre'
            ELSE 'Post'
        END AS period,
        (q.first_failed IS TRUE) AS first_failed,
        q.work_unit_id IS NOT NULL AS has_first_qa,
        q.passed IS NOT NULL AS has_qa_decision,
        l.hours,
        f.final_status,
        f.final_disposition_at
    FROM eligible AS e
    LEFT JOIN first_qa AS q
      ON e.work_unit_id=q.work_unit_id
    LEFT JOIN labor_by_unit AS l
      ON e.work_unit_id=l.work_unit_id
    LEFT JOIN ops.final_outcomes AS f
      ON e.work_unit_id=f.work_unit_id
)
SELECT
    team_id,period,work_class_pre,
    COUNT(*) AS eligible_units,
    COUNT(*) FILTER (WHERE NOT has_first_qa)
      AS missing_first_qa,
    COUNT(*) FILTER (WHERE NOT has_qa_decision)
      AS missing_qa_decision,
    COUNT(*) FILTER (WHERE hours IS NULL)
      AS missing_labor,
    COUNT(*) FILTER (WHERE final_status IS NULL)
      AS missing_final,
    COUNT(*) FILTER (WHERE first_failed)
      AS first_failed_count,
    SUM(hours) AS known_direct_person_hours
FROM unit_fact
GROUP BY team_id,period,work_class_pre;
~~~

**Cần bổ sung kiểm tra trước khi sử dụng thật:** `ops.final_outcomes` phải unique `work_unit_id`, `ops.eligible_work_units` cũng unique, `qa_events`/`labor_entries` được dedup, `process_version` tuân thủ assignment, `qa.passed` NULL không tự coi pass, và mapping team Pilot/Control phải là **version tại assignment**. Query này chỉ làm **data readiness summary**, không thay kết quả chuẩn hóa/chỉ số khi missing outcome chưa được xử lý.

### 18.4. SQL QA ràng buộc khóa

~~~sql
SELECT work_unit_id,COUNT(*) AS n
FROM ops.eligible_work_units
GROUP BY work_unit_id
HAVING COUNT(*)>1;

SELECT qa_event_id,COUNT(*) AS n
FROM ops.qa_events
GROUP BY qa_event_id
HAVING COUNT(*)>1;

SELECT labor_entry_id,COUNT(*) AS n
FROM ops.labor_entries
GROUP BY labor_entry_id
HAVING COUNT(*)>1;

SELECT work_unit_id,COUNT(*) AS n
FROM ops.final_outcomes
GROUP BY work_unit_id
HAVING COUNT(*)>1;
~~~

Không dùng `DISTINCT(hours)` để “sửa” duplicated labor totals: hai activities hợp lệ có thể tốn đúng cùng số giờ. Cần identity entry và dedup business events thực sự.


## 19. Base R: tái tạo toàn bộ ví dụ và so kết quả Python/SQL

Các đoạn code sau dùng **base R**, không cần package hoặc file. Mọi số dùng đúng tám ô giả lập, không cộng dữ liệu các tình huống phụ. Chạy theo thứ tự.

### 19.1. Dựng bảng và kiểm tra total

~~~r
d <- data.frame(
  team=c(rep("Pilot",4),rep("Control",4)),
  period=rep(c("Pre","Pre","Post","Post"),2),
  work_class=rep(c("Simple","Complex","Simple","Complex"),2),
  units=c(100,100,120,80,100,100,100,100),
  first_failed=c(10,20,6,12,8,18,7,17),
  recovered=c(8,18,6,10,7,16,6,15),
  first_on_time=c(91,80,111,67,92,81,94,82),
  direct_person_hours=c(20,40,24,28,20,40,19,39),
  stringsAsFactors=FALSE
)

d$first_good <- d$units-d$first_failed
d$rejected <- d$first_failed-d$recovered
d$final_accepted <- d$first_good+d$recovered

stopifnot(
  nrow(d)==8,
  !anyDuplicated(d[,c("team","period","work_class")]),
  all(d$units>0),
  all(d$direct_person_hours>0),
  all(d$first_failed<=d$units),
  all(d$recovered<=d$first_failed),
  all(d$first_on_time<=d$units),
  all(d$final_accepted+d$rejected==d$units),
  sum(d$units)==800,
  sum(d$first_failed)==98,
  sum(d$recovered)==86,
  sum(d$rejected)==12,
  sum(d$final_accepted)==788,
  sum(d$first_on_time)==698,
  sum(d$direct_person_hours)==230
)

print(d)
~~~

### 19.2. Tổng theo đội × kỳ

~~~r
measures <- c(
  "units","first_failed","recovered",
  "first_good","rejected","final_accepted",
  "first_on_time","direct_person_hours"
)

by_team_period <- aggregate(
  d[,measures],
  by=list(team=d$team,period=d$period),
  FUN=sum
)

by_team_period <- by_team_period[
  order(by_team_period$team,by_team_period$period),
]

by_team_period$defect_rate <- (
  by_team_period$first_failed/by_team_period$units
)
by_team_period$hours_per_unit <- (
  by_team_period$direct_person_hours/by_team_period$units
)
by_team_period$first_sla <- (
  by_team_period$first_on_time/by_team_period$units
)
by_team_period$final_yield <- (
  by_team_period$final_accepted/by_team_period$units
)

get_cell <- function(team,period,column) {
  z <- by_team_period[
    by_team_period$team==team &
    by_team_period$period==period,
  ]
  stopifnot(nrow(z)==1)
  z[[column]][1]
}

calc_did <- function(column) {
  get_cell("Pilot","Post",column)
  -get_cell("Pilot","Pre",column)
  -get_cell("Control","Post",column)
  +get_cell("Control","Pre",column)
}

stopifnot(
  isTRUE(all.equal(
    get_cell("Pilot","Pre","defect_rate"),.15
  )),
  isTRUE(all.equal(
    get_cell("Pilot","Post","defect_rate"),.09
  )),
  isTRUE(all.equal(
    get_cell("Control","Pre","defect_rate"),.13
  )),
  isTRUE(all.equal(
    get_cell("Control","Post","defect_rate"),.12
  )),
  isTRUE(all.equal(calc_did("defect_rate"),-.05)),
  isTRUE(all.equal(calc_did("hours_per_unit"),-.03)),
  isTRUE(all.equal(calc_did("first_sla"),.02)),
  isTRUE(all.equal(calc_did("final_yield"),.01))
)

print(by_team_period)
cat("Raw DiD defective rate:",calc_did("defect_rate"),"\n")
~~~

### 19.3. Chuẩn hóa theo 50/50 mix và DiD

~~~r
target_classes <- c("Simple","Complex")
target_shares <- c(.5,.5)

std_one <- function(team,period,metric) {
  z <- d[d$team==team & d$period==period,]
  z <- z[match(target_classes,z$work_class),]

  stopifnot(
    nrow(z)==2,
    all(z$work_class==target_classes)
  )

  if (metric=="defect") {
    class_values <- z$first_failed/z$units
  } else if (metric=="hours") {
    class_values <- z$direct_person_hours/z$units
  } else if (metric=="sla") {
    class_values <- z$first_on_time/z$units
  } else {
    stop("Unsupported metric")
  }

  sum(target_shares*class_values)
}

std_did <- function(metric) {
  std_one("Pilot","Post",metric)
  -std_one("Pilot","Pre",metric)
  -std_one("Control","Post",metric)
  +std_one("Control","Pre",metric)
}

stopifnot(
  isTRUE(all.equal(std_one("Pilot","Pre","defect"),.15)),
  isTRUE(all.equal(std_one("Pilot","Post","defect"),.10)),
  isTRUE(all.equal(std_one("Control","Pre","defect"),.13)),
  isTRUE(all.equal(std_one("Control","Post","defect"),.12)),
  isTRUE(all.equal(std_did("defect"),-.04)),
  isTRUE(all.equal(std_one("Pilot","Post","hours"),.275)),
  isTRUE(all.equal(std_one("Control","Post","hours"),.29)),
  isTRUE(all.equal(std_did("hours"),-.015)),
  isTRUE(all.equal(std_one("Pilot","Post","sla"),.88125)),
  isTRUE(all.equal(std_did("sla"),.01125))
)

cat("Standardized DiD defect pp:",
    100*std_did("defect"),"\n")
cat("Standardized DiD minutes per unit:",
    60*std_did("hours"),"\n")
cat("Standardized DiD first SLA pp:",
    100*std_did("sla"),"\n")
~~~

### 19.4. R phân rã work mix của Pilot và tính scenario chi phí

~~~r
before <- d[d$team=="Pilot" & d$period=="Pre",]
after <- d[d$team=="Pilot" & d$period=="Post",]

before <- before[match(target_classes,before$work_class),]
after <- after[match(target_classes,after$work_class),]

w0 <- before$units/sum(before$units)
w1 <- after$units/sum(after$units)
r0 <- before$first_failed/before$units
r1 <- after$first_failed/after$units

within <- sum((w0+w1)/2*(r1-r0))
mix <- sum((w1-w0)*(r1+r0)/2)

stopifnot(
  isTRUE(all.equal(within,-.05)),
  isTRUE(all.equal(mix,-.01)),
  isTRUE(all.equal(within+mix,-.06))
)

labor_rate_m <- .2
training_hours <- 12
license_m <- 1

implementation_m <- training_hours*labor_rate_m+license_m
std_labor_saved_200_m <- (
  -std_did("hours")*200*labor_rate_m
)
scenario_net_m <- std_labor_saved_200_m-implementation_m

stopifnot(
  isTRUE(all.equal(implementation_m,3.4)),
  isTRUE(all.equal(std_labor_saved_200_m,.6)),
  isTRUE(all.equal(scenario_net_m,-2.8))
)

cat("Kitagawa Pilot within/mix:",within,mix,"\n")
cat("Illustrative net scenario (million VND):",
    scenario_net_m,"\n")
~~~

### 19.5. Những gì R, SQL và Python phải cho cùng kết quả

| Kiểm tra | Giá trị chuẩn |
| --- | ---: |
| Rows | **8** |
| Eligible units | **800** |
| First QA failed | **98** |
| Recovered after rework | **86** |
| Final rejected | **12** |
| Final accepted | **788** |
| Direct person-hours | **230** |
| On-time first handoffs | **698** |
| Pilot defect Pre→Post | **15%→9%** |
| Control defect Pre→Post | **13%→12%** |
| Raw DiD defects | **−5 pp** |
| Standardized 50/50 DiD defects | **−4 pp** |
| Pilot change within class | **−5 pp** |
| Pilot change from mix | **−1 pp** |
| Standardized DiD hours/unit | **−0,015** |
| Standardized DiD first-handoff SLA | **+1,125 pp** |
| Scenario cost after implementation, excluding unmeasured benefits | **−2,8 triệu VND** |

Những con số chỉ được dùng **đúng cost scope, thời điểm, nhóm so sánh và giả định đã khai báo**. Không lấy ví dụ chi phí có điều kiện làm quyết định thực nếu chưa xác minh labor avoidability.

## 20. Thiết kế dashboard: hiển thị kết quả không tạo ảo giác cải tiến

Một dashboard trước–sau nên có ít nhất **ba trang/lớp**: dữ liệu và phân bổ, kết quả chất lượng/hiệu suất, rồi bằng chứng đánh giá và điều kiện rollout.

### 20.1. Trang A — Population và baseline

| Trường nên có | Giá trị / cách hiển thị |
| --- | --- |
| Pre/Post periods | Hai cửa sổ 14 ngày, wash-in loại riêng |
| Maturity watermark | Date final QA follow-up và extraction |
| Eligible units | 200 ở mỗi team×period |
| Complexity mix | Pilot 50/50→60/40; Control 50/50→50/50 |
| QA coverage | 100% trong bộ số giả lập; thực tế báo % |
| Labor coverage | 100% trong bộ số giả lập; thực tế có thể thiếu |
| Treatment exposure | Baseline vs checklist, bypass/blocked rates |
| Rubric version | Cố định hoặc báo thay đổi |
| Source warnings | Missing, duplicates, late events, crossover |

**Hiển thị mix trước khi hiển thị ranking đội**. Nếu chỉ vẽ các thanh Pilot 15%→9% mà không vẽ work mix, dashboard dễ dẫn đến kết luận quá mức.

### 20.2. Trang B — Quality, throughput và guardrails

| KPI | Pilot Pre | Pilot Post | Control Pre | Control Post |
| --- | ---: | ---: | ---: | ---: |
| First QA fail rate observed | **15%** | **9%** | **13%** | **12%** |
| First QA fail rate std 50/50 | **15%** | **10%** | **13%** | **12%** |
| FPY observed | **85%** | **91%** | **87%** | **88%** |
| Final accepted yield | **98%** | **99%** | **98,5%** | **98,5%** |
| First-handoff SLA | **85,5%** | **89%** | **86,5%** | **88%** |
| Direct hours/unit | **0,300** | **0,260** | **0,300** | **0,290** |
| Gross units/hour | **3,333** | **3,846** | **3,333** | **3,448** |

**Không điền số** cho final-accepted-on-time, customer complaints, critical escaped defects hoặc actual implementation ROI khi dữ liệu chưa có. Hãy hiển thị **Chưa đo** cùng owner và kế hoạch bổ sung.

### 20.3. Trang C — Evidence, assumptions và decision

| Câu hỏi | Giá trị/điều kiện |
| --- | --- |
| Change Pilot raw | **−6 pp defect** |
| Change Control raw | **−1 pp defect** |
| Raw DiD | **−5 pp** |
| Standardized DiD 50/50 | **−4 pp** |
| Standardized hours/unit DiD | **−0,015 h/unit** |
| Standardized first SLA DiD | **+1,125 pp** |
| Parallel pretrend verified? | **Chưa thể — chỉ một baseline window** |
| Randomization? | **Không** |
| Sufficient clusters? | **Không — một team mỗi nhóm** |
| Hard guardrails measured? | **Chưa đủ** |
| One-off/period implementation | **3,4 triệu VND giả định** |
| Net incremental cash impact? | **Chưa xác minh** |
| Suggested decision | **Tiếp tục đo/điều chỉnh thiết kế, chưa rollout toàn hệ thống** |

### 20.4. Python: chart before/after có đường Control

~~~python
import matplotlib.pyplot as plt

fig,ax=plt.subplots(figsize=(8,4.5))

periods = ["Pre","Post"]

for team in ["Pilot","Control"]:
    raw_rates = [
        summary.loc[(team,period),"defect_rate"]*100
        for period in periods
    ]
    ax.plot(
        periods,raw_rates,marker="o",
        label=team+" (observed)"
    )

ax.set(
    title="First QA defective rate — observed, dữ liệu giả lập",
    xlabel="Measurement window",
    ylabel="Defective units / eligible units (%)"
)
ax.legend()
fig.tight_layout()
plt.show()
~~~

Đường nối giữa Pre/Post **không phải trend quan sát liên tục**, vì chỉ có hai điểm kỳ. Không dùng đồ thị hai điểm để giả vờ đã kiểm tra parallel pretrends.

### 20.5. Python: chart standardized với n và scope rõ

~~~python
import matplotlib.pyplot as plt

fig,ax=plt.subplots(figsize=(8,4.5))

for team in ["Pilot","Control"]:
    values = [
        std.loc[(team,period),"std_defect"]*100
        for period in periods
    ]
    ax.plot(
        periods,values,marker="s",
        label=team+" (std 50/50)"
    )

ax.set(
    title="First QA defect rate — target mix 50% Simple, 50% Complex",
    xlabel="Measurement window",
    ylabel="Standardized defective rate (%)"
)
ax.legend()
fig.tight_layout()
plt.show()
~~~

Không trộn hai đường observed và standardized mà không phân biệt line style/labels. Nếu muốn so dashboard, đặt hai chart cạnh nhau và giải thích target mix **được chốt trước**, không tìm target cho ra cải thiện lớn nhất.

### 20.6. Báo cáo uncertainty phải có nguồn đơn vị ngẫu nhiên

Nếu random theo **team/shift** mà chỉ có một Pilot và một Control team, **không được tính CI như có 800 treatment-independent work units**. Nên ghi “cluster inference chưa khả thi từ số team hiện có”, rồi đề xuất thêm đội/ca hoặc phương án rollout phù hợp. Đồ thị nhiều ngày cũng không giải quyết được hoàn toàn selection nếu hai đội có shocks riêng.

## 21. Runbook triển khai: quyết định trước khi, trong và sau pilot

### 21.1. Phase 0 — Discovery và baseline readiness

**Mục tiêu:** chắc chắn lỗi có ý nghĩa và có thể giảm bởi checklist.

Công việc:

- Audit một số failed QA events theo root-cause taxonomy.
- Chốt eligibility, QA gate, defect severity, SLA, timestamps.
- Kiểm tra nguồn First QA và labor logs đúng grain.
- Lấy ít nhất nhiều kỳ baseline để xem xu hướng theo team/class.
- Xác minh backlog, rework cost, customer escalations.
- Chọn ngưỡng business meaningful và hard guardrails.
- Ước lượng needed sample/cluster count trước khi quyết định thiết kế.

**Không bắt đầu rollout** nếu chưa biết một “failed QA” nghĩa gì hoặc không có cách đo units bị checklist giữ lại.

### 21.2. Phase 1 — Build/test checklist an toàn

- Version hóa rules.
- Test false positives/false negatives trên dữ liệu QA gold standard.
- Review permissions, audit logs và privacy.
- Thiết kế bypass/escalation với reason code.
- Xác định fallback nếu hệ thống không sẵn sàng.
- Ước lượng training/maintenance/incident response.
- Freeze policy trước measurement window.

### 21.3. Phase 2 — Wash-in và đối soát exposure

**Wash-in 19/10–01/11** của ví dụ nhằm:

- Đào tạo người dùng.
- Fix lỗi kỹ thuật, đồng bộ telemetry.
- Thấy baseline checklist compliance/bypass.
- Kiểm tra QA teams không đổi rubric.
- Bảo đảm **Pre cohort không bị treatment crossover**.
- Không cho wash-in cases vào Post evaluation chỉ vì kết quả tốt hơn.

Nếu trong wash-in checklist thay đổi nhiều version, phải khóa version dùng trong Post. Không gộp các versions rồi báo “một can thiệp nhất quán” khi bản chất đã đổi.

### 21.4. Phase 3 — Pilot Post và theo dõi guardrails

Theo dõi hàng ngày:

- Eligible counts theo team/class, blocked/pending.
- Checklist exposure, valid completion, bypass, system errors.
- First QA failure by reason và severity.
- Work mix, staffing, labor coverage, queue load.
- SLA, complaints, critical incidents.
- Source freshness và missing data.

Trong Post **02/11–15/11**, tránh sửa primary metric, deadline hoặc sampling policy giữa chừng. Nếu có safety issue phải sửa/halt, ghi **protocol deviation** và phân tích theo version/intent-to-treat khi phù hợp.

### 21.5. Phase 4 — Final follow-up, freeze và phân tích

- Theo dõi đến cutoff đủ maturity, ở ví dụ đến 30/11.
- Đối soát labor/QA events nhập chậm và duplicate.
- Freeze dữ liệu/metric version trước analysis.
- Công bố observed pre/post và class-specific.
- Chuẩn hóa target 50/50; so Control và DiD.
- Xác minh parallel trends qua nhiều pre-windows nếu có (ví dụ chỉ có một nên **chưa xác minh**).
- Ước lượng intervals đúng design và chi phí tránh được.
- Tách first-handoff SLA khỏi final-on-time và customer impact.

### 21.6. Phase 5 — Quyết định Go / Iterate / Rollback

**Một bảng tiêu chí minh họa**, cần được business owners phê duyệt **trước** khi quan sát outcome:

| Điều kiện | GO | ITERATE / EXTEND | ROLLBACK |
| --- | --- | --- | --- |
| Source QA/metric readiness | PASS | Thiếu nhưng không gây hại, sửa rồi đánh giá lại | Không truy vết được critical outputs hoặc source nghiêm trọng |
| Primary defect improvement | Có bằng chứng đủ mạnh & business meaningful | Điểm ước lượng tốt nhưng CI rộng/identification chưa rõ | Chất lượng giảm có ý nghĩa hoặc vượt ngưỡng hại |
| Critical/error/privacy guardrails | Không vi phạm | Chưa đủ follow-up thì chưa mở rộng | Critical incident/privacy breach theo stop rule |
| Blocked backlog/final SLA | Không xấu đi quá giới hạn | Có tín hiệu xấu nhưng điều chỉnh được | Vi phạm ngưỡng cứng đã duyệt |
| Cost/contribution | Có phương án economics khả thi | Cost chưa đo đủ hoặc cần tối ưu | Chi phí không chấp nhận được sau xác minh |
| Contamination/parallel trends | Đủ cơ sở phân tích | Cần nhiều clusters/pretrends hoặc randomization | Thiết kế mất giá trị và không thể khôi phục |
| Owner/rollout safety | Sẵn sàng vận hành & fallback | Thiếu tài liệu, training hoặc telemetry | Không thể tắt an toàn khi lỗi |

**Kết luận đối với case 8 ô:** đề xuất **ITERATE/EXTEND PILOT**, **chưa GO toàn hệ thống**. Dù standardized DiD defect là **−4 pp** và hours/unit cải thiện theo điểm ước lượng, ví dụ không random, chỉ một team mỗi group, chưa biết pretrend, chưa đo final-on-time/critical escape đầy đủ và kịch bản chi phí chưa đủ. Nếu đã xuất hiện critical incident, phải xử lý theo rollback ngay chứ không giữ rollout chỉ vì defect rate trung bình giảm.

### 21.7. Phương án cải thiện nghiên cứu tiếp theo

Để có bằng chứng tốt hơn:

- Nếu có nhiều teams/shifts: randomize deployment theo clusters hoặc stepped rollout có thiết kế hợp lệ.
- Nếu không: mở rộng baseline nhiều tuần, kiểm tra pretrends, matching theo risk trước rollout, đo concurrent shocks và sensitivity.
- Giữ work_class/covariates **pre-treatment**.
- Báo full eligible sample, không chỉ passers/compliers.
- Theo dõi first QA, final quality, rework hours, blocked aging, final SLA và customer incidents.
- Xem economics theo horizons khác nhau: one-off training vs recurring license, avoidable labor và avoided losses.

## 22. Danh sách kiểm tra chất lượng báo cáo và những lỗi thường gặp

| Sai sót | Vì sao nguy hiểm | Cách ngăn |
| --- | --- | --- |
| Chọn KPI sau khi thấy số đẹp | Chọn lọc kết quả | Preregister metric/threshold |
| Chỉ đo Pilot Post | Không biết baseline và trend | Pre + Control/thiết kế phù hợp |
| Chỉ so Pilot Pre/Post | Không tách time shocks | DiD hoặc randomized trial |
| Dùng raw −6 pp như causal | Work mix chuyển 50/50→60/40 | Class-specific/standardized |
| Gọi raw DiD −5 pp là causal chắc chắn | Parallel trends chưa xác minh | Multi-pretrend, checks/uncertainty |
| Chọn target mix theo kết quả | Metric gaming | Predeclare target/comparator |
| Complexity gán sau QA | Outcome leakage | Preassigned class |
| Một work unit nhiều QA events | Đếm lỗi và units sai | First event + final state |
| Join QA và labor raw | Nhân labor hours | Preaggregate mỗi source |
| Bỏ units bị tool chặn | Selection/post-treatment bias | Eligible denominator + pending |
| Xóa Pre units còn in-flight | Cohort bias | Stable assignment/version |
| Dùng latest deadline | SLA cải thiện ảo | Frozen due_at |
| Đổi QA rubric giữa windows | Không thể so quality | Rubric version/audit |
| Missing QA được coi pass | Defect rate thấp giả | Unknown + maturity gate |
| Missing labor được điền 0 | Productivity cao giả | Coverage check |
| Training hours cộng vào direct một kỳ nhưng không kỳ khác | Năng suất không cùng scope | Implementation cost pool riêng |
| Dùng rate of mean units/hour | Sai weighted denominator | Hours/unit → reciprocal |
| Bỏ Control khi Control cũng tốt lên | Attribution sai | Correct DiD |
| Một team mỗi arm dùng unit-level SE | Understates clustering risk | More clusters/design-aware inference |
| Không đo rework efforts | Không biết cost saving | Activity-level labor ledger |
| First handoff được gọi final SLA | Che rework delay | Final accepted_at vs due |
| Good outcome thiếu follow-up | Accepted rate tốt giả | Same horizon/data watermark |
| Chỉ nhìn percent, bỏ n | Nhóm nhỏ biến động lớn | n, CI và trend |
| Không ghi pilot compliance | Không biết treatment delivered | Exposure/bypass log |
| Fix nhiều thứ cùng lúc | Không biết cơ chế | Protocol/version |
| Chỉ nhìn lỗi nhẹ | Critical safety bị che | Hard guardrails |
| NRR/GMV/revenue gộp vào labor margin | Không cùng scope | Finance data contract |
| Dùng avoided allocated cost như cash saving | ROI phóng đại | Marginal/avoidable-cost model |
| Rollout chỉ vì p-value | Bỏ business meaning/guardrails | Decision matrix |
| Dừng pilot sau lần nhìn đẹp | Optional stopping | Stopping/analysis plan |
| Dữ liệu late-arriving không restate | Sai baseline/conclusion | Extraction version |
| Báo mọi tương quan là tác động | Overclaim | Assumptions, study limitations |

### 22.1. Assertions cuối của case giả lập

~~~python
assert len(df)==8
assert df["units"].sum()==800
assert df["first_failed"].sum()==98
assert df["recovered"].sum()==86
assert df["final_accepted"].sum()==788
assert df["first_on_time"].sum()==698
assert np.isclose(df["direct_person_hours"].sum(),230)

assert df[["team","period","work_class"]].duplicated().sum()==0
assert (df["first_failed"]<=df["units"]).all()
assert (df["recovered"]<=df["first_failed"]).all()
assert (df["final_accepted"]+df["rejected_after_rework"]==df["units"]).all()

assert np.isclose(pilot_change,-.06)
assert np.isclose(control_change,-.01)
assert np.isclose(raw_did,-.05)
assert np.isclose(did(std["std_defect"]),-.04)
assert np.isclose(within_component,-.05)
assert np.isclose(mix_component,-.01)
assert np.isclose(did(std["std_hours_per_unit"]),-.015)
assert np.isclose(did(std["std_first_sla"]),.01125)

assert np.isclose(implementation_cost_m,3.4)
assert np.isclose(std_incremental_saving_m,.6)

print("PRE_POST_PROCESS_IMPROVEMENT_READINESS=PASS")
~~~

Các assertions xác minh **số học và tính khép kín của mô phỏng**, không chứng minh chất lượng của source production, validity của assumptions hoặc causal impact.

### 22.2. Một bản tóm tắt tốt nên trả lời bảy câu

1. **Cải tiến gì, tại sao?** Chỉ rõ cơ chế và điểm tác động trong workflow.
2. **Đo trên ai, trong kỳ nào?** Grain và eligible cohort.
3. **So với cái gì?** Pre, Control, target mix, giả định.
4. **Điểm ước lượng là gì?** Raw, standardized, DiD và units.
5. **Có tác dụng phụ nào?** SLA, rework, critical errors, blocked backlog, costs.
6. **Độ tin cậy đến đâu?** Sample, clustering, pretrend, missingness, intervals.
7. **Quyết định tiếp theo là gì?** Go/iterate/rollback, owner, mốc đo và điều kiện tái đánh giá.

## 23. Bài tập thực hành

**Bài 1–17, 20–22 và 24** dùng dữ liệu **8 ô Pilot/Control × Pre/Post × Simple/Complex** của mục 5. **Bài 18** là ví dụ sizing độc lập mục 15; **Bài 19** là ví dụ một work unit có nhiều QA attempts của mục 16. **Bài 23** là yêu cầu lập đề xuất quyết định. Không cộng các ví dụ độc lập vào 800 units của case chính.

### Bài 1 — Viết problem statement

Hãy chuyển câu “QA đang chậm và lỗi nhiều” thành đề xuất cải tiến cụ thể, gồm vị trí can thiệp, giả thuyết, owner, primary KPI và hai guardrails.

### Bài 2 — Cohort và timestamps

Nêu các cửa sổ Pre, wash-in, Post và follow-up. Nếu unit vào Pre nhưng QA cuối xảy ra trong wash-in, có tự đổi unit thành Post không?

### Bài 3 — Grain và mẫu số

Giải thích vì sao lỗi first QA phải đếm `work_unit_id` thay vì QA attempt IDs. Nếu checklist khiến unit chưa được bàn giao QA, phải làm gì với unit đó?

### Bài 4 — Đối soát totals

Tính tổng \(N,D,R,U,G,T,H\) trên 8 rows và xác nhận số first-pass good units.

### Bài 5 — Raw Pilot before/after

Tính Pilot defective rate Pre/Post, chênh tuyệt đối pp và chênh tương đối %. Chúng có phải causal effect không?

### Bài 6 — Control time trend

Tính Control defective rates Pre/Post và change. Tại sao Control thay đổi dù không có checklist?

### Bài 7 — Raw Difference-in-Differences

Tính \((PilotPost-PilotPre)-(ControlPost-ControlPre)\) từ rates thô.

### Bài 8 — Work mix

Tính Simple/Complex shares Pilot Pre và Pilot Post; Control Pre và Post. Vì sao có thể phóng đại hiệu quả Pilot nếu bỏ qua mix?

### Bài 9 — Trong từng class

Tính Pilot Simple/Complex defective rate trước/sau; Control Simple/Complex trước/sau. Kết quả đổi như thế nào?

### Bài 10 — Chuẩn hóa 50/50

Tính standardized defect rates 4 ô team×period và standardized DiD. So với raw DiD.

### Bài 11 — Phân rã Kitagawa

Tính within-class và work-mix components cho Pilot Post−Pre. Đối soát tổng −6 pp.

### Bài 12 — Năng suất

Tính hours/unit và gross units/person-hour của Pilot và Control trước/sau. Vì sao không so units/hour nếu labor scope khác?

### Bài 13 — Standardized hours/unit DiD

Dùng target 50/50, tính hours/unit theo class của bốn team×period, standardized hours/unit và DiD. Đổi DiD sang phút/unit.

### Bài 14 — Quality sau rework

Tính final accepted/rejected counts và final yield của bốn team×period. Raw DiD final yield là bao nhiêu?

### Bài 15 — First-handoff SLA

Tính SLA on-time của bốn group×period, raw DiD và standardized DiD 50/50. Có đủ dữ liệu tính final accepted by deadline không?

### Bài 16 — Cost scenario

Với labor 0,2 triệu VND/hour, Pilot trước 60h, sau 52h; training12h, license1 triệu: tính observed saving, implementation cost và net unadjusted scenario. Thêm adjusted standard DiD saving trên 200 units.

### Bài 17 — CI và inference limitations

Tính approximate SE và Wald CI 95% cho Pilot raw Pre/Post defect rate change. Nêu lý do interval này chưa đủ kết luận tác động khi chỉ có một Pilot team.

### Bài 18 — Sample sizing (độc lập)

Muốn phát hiện drop 15%→10%, independent two-arm randomized trial, alpha 5% two-sided, power80%, dùng \(\bar p=0{,}125\) và \(z\) 1,96+0,84. Tính \(n\) xấp xỉ mỗi arm và nêu vì sao cluster trial cần nhiều hơn.

### Bài 19 — Fan-out (độc lập)

Một unit có 3 QA attempts và 4 labor entries. Khi join detail QA×labor theo unit ID, có thể xuất hiện bao nhiêu rows? Cách tổng hợp đúng?

### Bài 20 — SQL/Python/R end-to-end

Chạy ví dụ Python, PostgreSQL và R trên bộ 8 dòng. Liệt kê các kiểm tra phải khớp và phân biệt raw vs standardized.

### Bài 21 — Data contract và source QA

Nêu ít nhất sáu fields phải có để tính first QA defective rate, final SLA, labor costs và kiểm tra treatment compliance. Vì sao `updated_at` không phải là QA event-time?

### Bài 22 — Parallel trends và carryover

Tại sao một Pre window và một Post window không đủ đánh giá parallel trends? Nếu nhân viên Control học checklist từ Pilot thì vi phạm giả định nào?

### Bài 23 — Go/iterate/rollback

Một giám đốc xem standardized DiD defective rate −4 pp và yêu cầu rollout ngay cho toàn quốc. Hãy đưa ít nhất tám điều cần xác minh, gắn với cả guardrails, economics và thiết kế đánh giá.

### Bài 24 — Bản ghi nhớ lãnh đạo

Viết 8–10 câu giải thích đề xuất checklist, baseline và hậu kiểm, raw/standardized DiD, giờ công/SLA, bất định và hướng quyết định. Không được tuyên bố checklist đã chắc chắn gây giảm lỗi.

### Gợi ý tự đối chiếu

1. **Bài 1:** Ví dụ: “Tại bước trước first QA handoff, Pilot thử checklist kiểm tra tính đầy đủ/nhất quán. Ops owner triển khai cùng engineering; QA owner giữ rubric. Primary là first QA defective-unit rate trên **mọi eligible work units**; guardrails gồm final-accepted-by-deadline và critical escaped defects/blocked backlog. Chỉ mở rộng sau khi có dữ liệu đủ và so đối chứng.”
2. **Bài 2:** Pre **[05/10,19/10)**, wash-in **[19/10,02/11)**, Post **[02/11,16/11)** UTC; outcomes theo dõi tới maturity 14 ngày, cutoff đến **30/11**, extraction **03/12**. Pre units vẫn thuộc Pre và **baseline process version**, dù final QA ghi trong wash-in.
3. **Bài 3:** Mỗi unit có nhiều QA attempts; numerator = unique units fail **first check**, denominator full eligible units. Unit bị checklist blocked phải giữ trong eligible population và báo pending/blocked, không xóa để KPI đẹp.
4. **Bài 4:** \(N=\mathbf{800},D=\mathbf{98},R=\mathbf{86},U=\mathbf{12},G=\mathbf{788},T=\mathbf{698},H=\mathbf{230}\). First-pass good \(800-98=\mathbf{702}\).
5. **Bài 5:** Pilot Pre **30/200=15%**, Post **18/200=9%**, chênh **−6 pp**, tương đối \((9-15)/15=\mathbf{-40\%}\). Không phải causal effect do mix/time/shocks.
6. **Bài 6:** Control **26/200=13% →24/200=12%**, change **−1 pp**. Dù không checklist vẫn có learning, seasonality, staff/QA changes hoặc sample variation.
7. **Bài 7:** Raw DiD \((9-15)-(12-13)=\mathbf{-5\text{ pp}}\).
8. **Bài 8:** Pilot Pre **50/50** Simple/Complex, Post **60/40**; Control **50/50** cả hai. Complex defect rate nền cao, nên Pilot Post giảm proportion Complex làm observed rate giảm thêm ngoài within-class changes.
9. **Bài 9:** Pilot Simple **10%→5%** và Complex **20%→15%**, đều **−5 pp**. Control Simple **8%→7%**, Complex **18%→17%**, đều **−1 pp**.
10. **Bài 10:** Standardized Pilot Pre **15%**, Post **10%**; Control Pre **13%**, Post **12%**. DiD \((10-15)-(12-13)=\mathbf{-4\text{ pp}}\), nhỏ hơn raw −5 pp về độ lớn do work-mix.
11. **Bài 11:** Pilot within-class component **−5 pp**, work-mix **−1 pp**, tổng **−6 pp observed**.
12. **Bài 12:** Pilot Pre \(60/200=\mathbf{0,30h/unit}\), Post \(52/200=\mathbf{0,26}\); Control Pre \(\mathbf{0,30}\), Post \(\mathbf{0,29}\). Gross rates lần lượt **3,333;3,846;3,333;3,448 units/hour**. Khác nguồn person-hours sẽ làm rate không thể so.
13. **Bài 13:** Hours/unit Simple/Complex: Pilot Pre **.20/.40**, Pilot Post **.20/.35**, Control Pre **.20/.40**, Control Post **.19/.39**. Standardized 50/50: **.300/.275/.300/.290**; DiD \((.275-.300)-(.290-.300)=\mathbf{-.015h/unit=-.9 phút/unit}\).
14. **Bài 14:** Pilot Pre **196 accepted/4 rejected →98%**, Post **198/2 →99%**; Control Pre **197/3 →98,5%**, Post **197/3 →98,5%**. Raw DiD final yield **+1 pp**.
15. **Bài 15:** First SLA Pilot Pre \(171/200=\mathbf{85,5\%}\), Post \(178/200=\mathbf{89\%}\); Control Pre \(173/200=\mathbf{86,5\%}\), Post \(176/200=\mathbf{88\%}\). Raw DiD \(\mathbf{+2pp}\), standardized DiD \(\mathbf{+1,125pp}\); thiếu final_accepted_at và deadline joint nên **không tính final SLA**.
16. **Bài 16:** Observed Pilot direct labor saving \(8h×.2=\mathbf{1,6m}\); training cost \(12×.2=\mathbf{2,4m}\), license **1m**, total **3,4m**, naive net **−1,8m**. Standardized incremental effort saving relative Control \(.015×200=3h\) → **0,6m**, net scenario sau implementation **−2,8m** (loại unmeasured benefits; chưa causal/avoidable cost).
17. **Bài 17:** SE \(\sqrt{.15(.85)/200+.09(.91)/200}\approx\mathbf{0,03236}\), CI 95% cho Post−Pre **[−0,1234;+0,0034]**, chứa 0. Chưa xét clustering/time/rubric, không có counterfactual ngẫu nhiên.
18. **Bài 18:** \(n\approx2(.125)(.875)(2.8)^2/.05^2\approx\mathbf{686\text{ units mỗi arm}}\) cho giả định independent RCT; cluster design cần ICC, design effect, số team/shift và losses, không thể lấy 686 làm đủ cho DiD 1 team/arm.
19. **Bài 19:** Join chi tiết có thể tạo **3×4=12 rows** cho một unit; dedup QA event, xác định first QA và final, aggregate labor entries by unit trước khi join.
20. **Bài 20:** Python/SQL/R: 8 rows, total **800/98/86/12/788/698/230**, raw Pilot15→9, Control13→12, DiD−5 pp; standardized 15→10 và13→12, DiD−4 pp; hours DiD std−.015; SLA DiD std+.01125; cost assumptions3.4m/0.6m.
21. **Bài 21:** `work_unit_id`, `eligible_at`, `team_id`, `work_class_before`, `process_version`, `first_qa_at`/`first_qa_failed`, `sla_due_at_frozen`, `final_accepted_at`, `labor_entry_id`/`hours`, `checklist_exposed_at`/bypass, `qa_rubric_version`, `ingested_at`. `updated_at` có thể đổi vì sửa ghi chú hoặc cập nhật không liên quan QA.
22. **Bài 22:** Hai kỳ không cho biết Pilot và Control có xu hướng song song **trước rollout**; cần nhiều pre-windows và kiểm tra shock. Control học checklist là **spillover/contamination**, ảnh hưởng counterfactual của nhóm không treatment.
23. **Bài 23:** Chưa random/parallel trend; thiếu team clusters và uncertainty đúng unit; post work mix thay đổi; kiểm tra QA rubric/QA coverage; pending/blocked và final SLA; critical escaped defects/privacy; rework hours; license/training/avoidable cost; change management/fallback; check rollout timing/version; đủ follow-up; predeclare decision threshold và thiết kế pilot lớn hơn. Khuyến nghị **ITERATE/EXTEND**, không GO ngay; nếu guardrail critical hỏng thì stop/rollback.
24. **Bài 24:** Mẫu: “Nhóm Pilot thử checklist trước first QA, nhóm Control giữ quy trình cũ trong hai cửa sổ 14 ngày. Pilot có defective rate **15% trước** và **9% sau**, nhưng work mix chuyển từ 50% lên 60% Simple. Control giảm từ **13% xuống 12%** nên DiD thô là **−5 pp**. Khi chuẩn hóa cả bốn nhóm về cùng cơ cấu Simple/Complex 50/50, DiD là **−4 pp**. Pilot giảm giờ công gộp 60→52 trên 200 units, nhưng standardized hours/unit DiD chỉ **−0,015h/unit** so với Control. SLA first handoff tăng theo điểm ước lượng, nhưng final-accepted-on-time và critical escapes chưa được đo đầy đủ. Chi phí training+license minh họa **3,4 triệu**, còn kịch bản tiết kiệm trực tiếp theo DiD chuẩn hóa **0,6 triệu** trên 200 units, chưa gồm lợi ích chất lượng hay chi phí tránh được thực. Với một Pilot team và một Control team, dữ liệu chưa đủ chứng minh parallel trends hoặc tính tác động nhân quả. Nên kéo dài baseline/đối chứng, theo dõi guardrails và tính economics trước khi triển khai rộng.”

## 24. Kết luận

**Một đề xuất cải tiến quy trình tốt phải có hai sản phẩm: bản thiết kế thay đổi khả thi và bản kế hoạch đo có khả năng bác bỏ giả thuyết nếu dữ liệu không ủng hộ.** Trong tình huống DATA_ANALYTICS giả lập, checklist trước first QA của Pilot có vẻ đi kèm giảm tỷ lệ fail **15%→9%**. Tuy nhiên Control cũng giảm **13%→12%**, và Pilot chuyển từ **50% lên 60% Simple**, làm kết quả gộp trông tốt hơn. DiD thô là **−5 pp**, còn DiD theo cùng mix 50/50 là **−4 pp**. Cả hai là **điểm ước lượng phụ thuộc thiết kế**, không phải bằng chứng causal chắc chắn khi chỉ có một team mỗi nhóm và chưa xác minh pretrends.

Kế hoạch đo cần giữ **đơn vị work unit duy nhất, eligible population trước can thiệp, chất lượng first QA, rework, final outcomes, first/final SLA, person-hours cùng scope, dữ liệu checklist exposure, frozen deadlines và follow-up đủ trưởng thành**. Hiệu quả vận hành còn phải đối chiếu với **chi phí triển khai, khả năng tiết kiệm tiền thật, critical defects, backlog, phản hồi khách hàng và fairness của workload**. Không gộp attempt thành unit, không bỏ những hồ sơ bị tool chặn và không ghi cost/quality chưa đo thành zero.

Quyết định trong ví dụ là **chưa rollout toàn hệ thống chỉ từ một bảng trước–sau**: nên **ITERATE/EXTEND PILOT** với thêm baseline windows, nhiều clusters hoặc randomized assignment khi khả thi, kiểm tra chất lượng downstream, tính intervals đúng unit và đánh giá economics. Khi biến các yêu cầu đó thành **go/iterate/rollback criteria có owner, thời điểm và bằng chứng**, nhóm phân tích mới chuyển mô tả vận hành thành **khuyến nghị kinh doanh có căn cứ**.
