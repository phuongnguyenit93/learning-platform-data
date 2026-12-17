# Phân tích năng suất, tỷ lệ lỗi và chất lượng đầu ra

## Mục tiêu học tập

Trong chương **Vận hành và hiệu suất** của module **DATA_ANALYTICS**, một báo cáo vận hành thường xuất hiện ba nhận định rất khác nhau:

- “Đội B xử lý **nhiều đơn vị mỗi giờ công** hơn đội A.”
- “Đội B có **tỷ lệ lỗi kiểm tra lần đầu thấp hơn**.”
- “Hai đội bàn giao **cùng số sản phẩm cuối cùng được chấp nhận**.”

Cả ba có thể đúng, nhưng chưa đủ để khẳng định đội nào thực sự vận hành tốt hơn. **Năng suất** phụ thuộc đơn vị đầu ra và loại giờ công; **tỷ lệ lỗi** phụ thuộc điểm đo và mẫu số; **chất lượng đầu ra** cần xét sản phẩm được chấp nhận, xử lý lại, hạn bàn giao và hậu quả sau khi chuyển cho khách hàng. So sánh đội xử lý chủ yếu việc phức tạp với đội xử lý chủ yếu việc đơn giản còn có thể tạo **đảo chiều thứ hạng khi gộp dữ liệu**.

Bài học trả lời:

> **Làm sao chọn đúng đơn vị đo để đánh giá năng suất, tỷ lệ lỗi và chất lượng đầu ra, tách được ảnh hưởng của cơ cấu công việc và đưa ra quyết định cải tiến có căn cứ?**

Hoàn thành bài này, bạn có thể:

1. Viết **metric contract** cho đơn vị công việc, thời điểm vào–ra, lần kiểm tra đầu, xử lý lại, chấp nhận cuối, giờ công và đúng hạn.
2. Phân biệt **throughput**, **productivity**, **cycle time**, **lead time**, **capacity**, **utilization** và **backlog**.
3. Tính **defective-unit rate, first-pass yield (FPY), rework recovery, final acceptance yield**, tỷ lệ đúng hạn và **good units/person-hour** mà không đếm lại cùng một sản phẩm.
4. Phân biệt **số đơn vị bị lỗi** với **số lỗi được phát hiện** và **số cơ hội gây lỗi**.
5. Tái tạo một ví dụ giả lập **1.000 đơn vị công việc, 300 person-hours, 80 đơn vị có lỗi lần đầu, 70 phục hồi sau xử lý lại, 990 được chấp nhận cuối**.
6. Phát hiện **Simpson's paradox**: đội A tốt hơn về lỗi trong từng nhóm độ phức tạp nhưng trông tệ hơn khi xem tỷ lệ gộp.
7. Chuẩn hóa so sánh theo **cùng cơ cấu công việc**, phân rã chênh lệch thành **within-class** và **work-mix effects**.
8. Nhận biết vì sao chuẩn hóa năng suất theo loại việc cần dựa trên **person-hours per unit**, không bình quân tùy tiện các tỷ lệ units/hour.
9. Phân tích **SLA, chất lượng đúng hạn, hàng chờ, lỗi lọt qua kiểm tra, chi phí xử lý lại** và các KPI bảo vệ.
10. Thực hành **Python/pandas, PostgreSQL SQL và base R** với kiểm tra số học, rồi giải 24 bài tập có đáp án.

> **Toàn bộ dữ liệu, đội vận hành, đơn vị công việc và chi phí trong bài đều giả lập.** Không đại diện cho nhân sự, hiệu suất hoặc chất lượng thực tế của Rental App. Chênh lệch quan sát giữa đội không tự chứng minh rằng cách làm của đội đó **gây** ra kết quả tốt hơn.

## 1. Phải xác định đối tượng đang được xử lý

### 1.1. Từ “công việc” đến một đơn vị có khóa duy nhất

Một hệ thống cho thuê có thể cần xử lý:

- Yêu cầu kiểm tra thông tin thuê.
- Booking cần xác minh điều kiện.
- Hồ sơ đối soát thanh toán.
- Phiếu xử lý sự cố.
- Ca kiểm tra chất lượng dữ liệu nhập.
- Hợp đồng cần duyệt điều khoản.

Trong bài, một **work unit** là **một hồ sơ yêu cầu xử lý duy nhất**, có `work_unit_id` và một phiên bản nghiệp vụ đã được xác định. Dù bị phát hiện lỗi, quay lại xử lý, rồi kiểm tra lại, nó vẫn là **một đơn vị đầu ra gốc**.

**Không** gọi mỗi lần chỉnh sửa hay một event chuyển trạng thái là một đơn vị mới. Nếu hệ thống lưu `attempt_id` riêng cho mỗi lần thao tác, một `work_unit_id` có thể liên kết với nhiều attempts.

### 1.2. Grain của báo cáo và grain của sự kiện

| Bảng | Grain | Thí dụ | Dùng cho |
| --- | --- | --- | --- |
| Work units | Một `work_unit_id` | Loại việc, giờ nhận, deadline, team được giao | Mẫu số eligible |
| Attempts | Một `attempt_id` của một work unit | First pass, rework attempt | Effort/rework history |
| Defect observations | Một `defect_id`/lần kiểm | Mã lỗi, severity, detector | Phân tích lỗi theo loại |
| Quality decisions | Một `qa_decision_id` | Fail first check, pass final, reject | Chất lượng theo gate |
| Labor ledger | Một entry nhân sự × khoảng giờ × task | Person-hours, activity | Cost/effort |
| SLA | Một deadline/gate theo work unit | Due time, first handoff time | Tỷ lệ đúng hạn |

Nếu join **work units → attempts → defects → labor rows** rồi `COUNT(*)` và `SUM(hours)`, một work unit có thể bị nhân nhiều lần. Các KPI phải tổng hợp ở **grain đúng** trước khi nối.

### 1.3. Cùng một work unit nhưng nhiều điểm đo chất lượng

Một hồ sơ có thể:

1. Hoàn tất thao tác ban đầu.
2. Bị QA lần đầu phát hiện thiếu tài liệu.
3. Được gửi trả để bổ sung.
4. Qua QA lần hai.
5. Được bàn giao cho khách.
6. Phát sinh khiếu nại về một sai sót khác sau đó.

**First-pass defect**, **rework**, **final acceptance** và **escaped/customer-reported defect** là những sự kiện khác nhau. Không được dùng duy nhất trạng thái cuối “Accepted” để khẳng định công đoạn ban đầu không có lỗi.

## 2. Metric contract: tính ai, lúc nào và với mẫu số nào?

### 2.1. Cửa sổ, population và snapshot

Bộ dữ liệu giả lập có:

- **Hai đội:** A và B.
- **Hai ngày của batch ban đầu:** **03/11/2026** (D1) và **04/11/2026** (D2), theo UTC.
- **Hai mức phức tạp được phân loại trước xử lý:** `Simple` và `Complex`.
- **Cohort:** mọi work unit **lần đầu được bàn giao sang QA** trong hai ngày trên, tổng **1.000 unique work units**.
- **QA/rework outcome cutoff:** **06/11/2026 23:59 UTC**. Giả định toàn bộ QA và một lần rework đã hoàn tất, tất cả 1.000 work units có final disposition.
- **Labor hours:** direct person-hours **quy thuộc cả vòng xử lý của những work units thuộc cohort đến cutoff**, gồm xử lý đầu, rework và công việc QA được quy chiếu theo unit trong mô phỏng. Đây không phải “đồng hồ chạy của hai ngày” hay tổng paid shift hours không phân bổ.
- **Đúng hạn:** được kiểm tra **lần bàn giao sang QA đầu tiên** có trước hoặc đúng deadline đã định cho work unit hay không. KPI này khác “final accepted by deadline”.
- **SLA deadline:** được xác định trước xử lý, không gia hạn sau khi nhận lỗi để cải thiện rate.
- **Chất lượng:** QA kiểm tra **100% work units** ở first gate trong ví dụ, một đơn vị lỗi có **một primary defect flag**; mọi đơn vị lỗi được xử lý lại đúng một lần và sau đó chấp nhận hoặc từ chối.

**Mọi con số ở mục 3–13 dùng một cohort này.** Các tình huống về WIP, audit sample và A/B thử nghiệm được ghi rõ là **ví dụ độc lập** hoặc đo luồng khác, không cộng vào 1.000 work units.

### 2.2. Khóa các khái niệm ngay từ đầu

Với một nhóm \(g\) (ví dụ team×complexity):

- \(N_g\): số unique units có first handoff sang QA.
- \(D_g\): số unique units **fail ở first QA**, dù có bao nhiêu defect labels.
- \(R_g\): số trong \(D_g\) **được sửa và accepted sau rework**.
- \(U_g=D_g-R_g\): số first-pass failed units **không được chấp nhận cuối**.
- \(G^{first}_g=N_g-D_g\): số passed first QA.
- \(G^{final}_g=N_g-D_g+R_g=N_g-U_g\): số final accepted.
- \(H_g\): person-hours đúng cùng cohort/cost scope, **đã bao gồm rework**.
- \(T_g\): số units first handed off by deadline, bất kể QA pass/fail.

Giả định của bộ số: first QA **fail hoặc pass** là mutually exclusive; không có trạng thái pending tại snapshot; tất cả 80 failed units đều được rework đúng một lần; không có lỗi phát hiện mới sau final acceptance trong cửa sổ ví dụ.

Các bất biến:

\[
\boxed{0\le R_g\le D_g\le N_g,\quad0\le T_g\le N_g.}
\]

\[
\boxed{G_g^{first}+D_g=N_g,\qquad G_g^{final}+U_g=N_g.}
\]

### 2.3. Metric “năng suất” và metric “chất lượng” dùng mẫu số khác

| Metric | Công thức | Mẫu số | Đơn vị |
| --- | --- | --- | --- |
| Gross throughput per labor hour | \(N/H\) | Person-hours của cohort | Unit/person-hour |
| First-pass good productivity | \((N-D)/H\) | Person-hours | First-pass good unit/person-hour |
| Final good productivity | \((N-D+R)/H\) | Person-hours | Accepted unit/person-hour |
| First-pass defective-unit rate | \(D/N\) | Units first QA | % units |
| First-pass yield (FPY) | \((N-D)/N\) | Units first QA | % units |
| Rework recovery | \(R/D\) | Failed units đã được đưa đi rework | % failed units recovered |
| Final acceptance yield | \((N-D+R)/N\) | Original units | % original units accepted |
| Reject rate after one rework | \(U/N\) | Original units | % original units rejected |
| On-time first handoff rate | \(T/N\) | Units có SLA due | % units on time |
| Labor cost per accepted unit | \((H\times labor\_rate)/G^{final}\) | Final accepted units | VND/accepted unit |

**Mẫu số của rework recovery** chỉ là các units fail (80), không phải 1.000. Nếu \(D=0\), recovery rate **không xác định**, không phải 0% hay 100% trừ khi doanh nghiệp có convention đặc biệt được ghi rõ.

### 2.4. Vì sao không gọi mọi “error rate” là cùng thứ?

Một work unit có thể chứa **hai lỗi**, ví dụ sai ngày và thiếu mã.

- **Defective-unit rate:** số unit có ≥1 defect / số unit được kiểm.
- **Defects per unit (DPU):** số defect observations / số unit được kiểm.
- **Defects per opportunity (DPO):** số defects / tổng **opportunities to defect** đã định.
- **Defects per million opportunities (DPMO):** DPO×1.000.000.

Nếu 100 units có 8 defective units, trong đó 3 units có hai lỗi và 5 units có một lỗi, thì:

\[
DefectiveRate=8/100=8\%,
\]

\[
DPU=(3\times2+5)/100=11/100=0{,}11.
\]

**Không** dùng 11/100=11% rồi gọi là “11% work units lỗi”: 11 là **số defect observations**, không phải defective work units. DPMO còn cần định nghĩa số opportunities/unit hợp lệ; không tự đặt bằng 1 cho mọi tình huống.

## 3. Bộ dữ liệu giả lập 8 batch theo đội × ngày × độ phức tạp

Mỗi dòng là một **nhóm work units riêng**, không trùng nhau. `H` là **direct person-hours đã quy thuộc toàn bộ vòng xử lý tới cutoff**; `D` là số failed first QA, `R` là số đã được phục hồi sau một lần rework; `T` là số first handoff đúng deadline.

| Team | Ngày batch | Complexity | Units \(N\) | First-pass failed \(D\) | Recovered \(R\) | On-time first handoff \(T\) | Direct hours \(H\) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| **A** | D1 | Simple | **70** | **3** | **3** | **65** | **14** |
| **A** | D2 | Simple | **80** | **3** | **3** | **74** | **16** |
| **A** | D1 | Complex | **170** | **17** | **15** | **145** | **68** |
| **A** | D2 | Complex | **180** | **18** | **15** | **151** | **72** |
| **B** | D1 | Simple | **170** | **10** | **9** | **161** | **34** |
| **B** | D2 | Simple | **180** | **11** | **10** | **168** | **36** |
| **B** | D1 | Complex | **70** | **8** | **7** | **58** | **28** |
| **B** | D2 | Complex | **80** | **10** | **8** | **67** | **32** |
| **Tổng** | 2 ngày | 2 nhóm | **1.000** | **80** | **70** | **889** | **300** |

Đối soát từng team:

- **A:** \(N=500,\ D=41,\ R=36,\ U=5,\ T=435,\ H=170\).
- **B:** \(N=500,\ D=39,\ R=34,\ U=5,\ T=454,\ H=130\).
- **Toàn bộ:** \(N=1.000,\ D=80,\ R=70,\ U=10,\ T=889,\ H=300\).

### 3.1. Hai cấp tổng hợp kiểm chứng

| Team × Complexity | \(N\) | \(D\) | \(R\) | \(U\) | \(T\) | \(H\) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A × Simple | **150** | **6** | **6** | **0** | **139** | **30** |
| A × Complex | **350** | **35** | **30** | **5** | **296** | **140** |
| B × Simple | **350** | **21** | **19** | **2** | **329** | **70** |
| B × Complex | **150** | **18** | **15** | **3** | **125** | **60** |

Từ bảng này, mọi tỷ lệ và đồ thị bên dưới đều có thể tính tay. **Không có dữ liệu time-to-complete cho từng unit trong bảng**; vì vậy không thể suy mean cycle time hoặc phần trăm backlog từng ngày chỉ từ tám dòng. Năng suất theo person-hours không tự là elapsed calendar throughput/lead time.

### 3.2. Độ phức tạp phải được phân loại trước khi xử lý

`Simple`/`Complex` trong mô phỏng được xác định **trước work** dựa trên các tiêu chí đã công bố: loại hồ sơ, điều khoản, mức kiểm tra, tình trạng xác minh ban đầu. Không được gọi một unit là “Complex” **vì đã bị lỗi hoặc xử lý quá lâu**; làm thế sẽ dùng outcome để chia nhóm và dẫn tới so sánh vòng tròn.

Đội A xử lý 350/500=**70% Complex**, đội B chỉ 150/500=**30% Complex**. Đây là chênh lệch **work mix** lớn, tạo rủi ro so sánh năng suất và chất lượng trên tổng gộp.

## 4. Đo tỷ lệ lỗi, FPY và chất lượng sau rework

### 4.1. First-pass defective rate

\[
\boxed{
DefectRate=\frac{D}{N}.
}
\]

Đội A:

\[
DefectRate_A=\frac{41}{500}=\boxed{8{,}2\%}.
\]

Đội B:

\[
DefectRate_B=\frac{39}{500}=\boxed{7{,}8\%}.
\]

Toàn bộ:

\[
DefectRate=\frac{80}{1000}=\boxed{8\%}.
\]

Nếu chỉ nhìn tổng, B **có tỷ lệ lỗi first QA thấp hơn 0,4 điểm phần trăm**. Nhưng ở mục 6 ta sẽ thấy A có tỷ lệ lỗi thấp hơn **trong từng complexity class**. Chưa thể kết luận B có thao tác đúng hơn A nếu chưa chuẩn hóa mix.

### 4.2. First-pass yield

\[
\boxed{FPY=\frac{N-D}{N}=1-DefectRate.}
\]

- A: \(459/500=\boxed{91{,}8\%}\).
- B: \(461/500=\boxed{92{,}2\%}\).
- Tổng: \(920/1000=\boxed{92\%}\).

**FPY khác final quality**: FPY đo việc công việc **qua kiểm tra đầu mà không cần rework**, không phải chỉ số của thành phẩm đã được sửa xong.

### 4.3. Rework recovery và final yield

Trong ví dụ, **80/80 failed units có một rework attempt**:

\[
ReworkRecovery=\frac{70}{80}=\boxed{87{,}5\%}.
\]

- A: \(36/41\approx\boxed{87{,}80\%}\).
- B: \(34/39\approx\boxed{87{,}18\%}\).

Số accepted cuối:

\[
G^{final}=N-D+R=1000-80+70=\boxed{990}.
\]

\[
FinalAcceptanceYield=\frac{990}{1000}
=\boxed{99\%}.
\]

- A: \(459+36=\boxed{495}\) accepted/500 = **99%**.
- B: \(461+34=\boxed{495}\) accepted/500 = **99%**.
- 10 units không qua QA cuối **bị reject sau một rework**, không còn pending trong bộ dữ liệu.

**Một sản phẩm được sửa thành công chỉ được đếm một lần trong accepted final**, không phải một unit mới. Vì vậy **990**, không phải \(1000+70=1070\), là số accepted cuối hợp lệ.

### 4.4. Final yield cao không có nghĩa quá trình ban đầu tốt

Ở cùng final yield 99%, quy trình có thể:

- Chất lượng first pass cao, ít rework, ít tiêu hao effort.
- Chất lượng first pass thấp, rất nhiều rework để cứu hàng, tiêu hao thời gian, tạo rủi ro trễ deadline.
- QA bị nới chuẩn, khiến defect lọt sang khách.

**Báo FPY và rework recovery song song với final accepted**. Một đội không nên được thưởng chỉ vì tỷ lệ final accepted cao nếu đạt được bằng thao tác sửa đi sửa lại hoặc giảm mức kiểm tra.

### 4.5. Lỗi nghiêm trọng và lỗi nhẹ cần thêm severity

Trong production, `D=80` không phản ánh severity. Một lỗi pháp lý, bảo mật hoặc thanh toán nghiêm trọng có thể quan trọng hơn nhiều lỗi hình thức. Có thể xây quality score:

\[
WeightedDefectBurden=\sum_d weight(severity_d),
\]

nhưng weights phải được **phê duyệt trước**, dễ giải thích, kiểm tra risk của lỗi hiếm và có thể tách **critical defects** thành guardrail riêng. Không dùng một điểm trung bình để che một sự cố critical.

## 5. Năng suất: số đơn vị gốc trên person-hours cùng phạm vi

### 5.1. Gross productivity per attributed direct person-hour

\[
\boxed{P^{gross}=\frac{N}{H}.}
\]

- A: \(500/170\approx\boxed{2{,}94}\) units/person-hour.
- B: \(500/130\approx\boxed{3{,}85}\) units/person-hour.
- Tổng: \(1000/300=\boxed{3{,}33}\) units/person-hour.

Nghĩa thực tế: B tiêu tốn **130 person-hours** để xử lý 500 unique units, A **170** cho cùng 500, trong cohort giả lập. Tuy nhiên A nhận **nhiều việc Complex hơn**, nên không được diễn giải sự khác biệt là năng lực nhân viên B cao hơn nếu chưa xét work mix.

### 5.2. First-pass good productivity

\[
P^{FP}=\frac{N-D}{H}.
\]

- A: \(459/170=\boxed{2{,}70}\) first-pass good units/person-hour.
- B: \(461/130\approx\boxed{3{,}55}\).
- Tổng: \(920/300\approx\boxed{3{,}07}\).

### 5.3. Final good productivity

\[
\boxed{P^{good}=\frac{N-D+R}{H}.}
\]

- A: \(495/170\approx\boxed{2{,}91}\) accepted units/person-hour.
- B: \(495/130\approx\boxed{3{,}81}\).
- Tổng: \(990/300=\boxed{3{,}30}\).

Mặc dù cả hai accepted **495 units**, B có higher accepted throughput/person-hour trong **mix quan sát**. Vì \(H\) đã bao gồm rework effort, đây là năng suất của vòng xử lý đến cuối, không chỉ throughput ban đầu.

### 5.4. Đừng đếm rework attempts như unique output

Tổng số **first attempts** là 1.000. Mỗi failed unit có một rework attempt → 80 rework attempts. Tổng thao tác kiểm/điều chỉnh theo logic này có thể là 1.080 attempts, nhưng **1.080 không phải 1.080 work units duy nhất**.

Nếu KPI throughput đổi từ `COUNT(DISTINCT work_unit_id)` sang `COUNT(attempt_id)`, đội xử lý lỗi nhiều có thể trông **năng suất cao hơn** vì tạo nhiều attempts. Attempts hữu ích để đo effort/rework load, nhưng không là mẫu số output cuối.

### 5.5. Person-hours không phải clock hours

Ba người làm 4 giờ mỗi người = **12 person-hours**, không phải 4 person-hours. Năng suất từ `accepted/H` là “per person-hour”, không phải “per wall-clock hour” của dây chuyền, và cũng không phải “per FTE” nếu chưa chuẩn hóa kỳ làm việc.

Nên phân biệt:

- **Paid hours:** giờ được trả lương, có nghỉ, training, meeting.
- **Scheduled hours:** giờ ca được lên kế hoạch.
- **Available hours:** giờ có thể thực hiện công việc sau nghỉ/không sẵn sàng.
- **Direct attributed hours:** giờ thực tế được quy về các work units, có thể gồm rework.
- **Elapsed time:** thời gian từ nhận việc đến hoàn tất, có queue/wait.

Mỗi mẫu số trả lời một câu hỏi. Dùng direct hours cho unit productivity, nhưng khi so **capacity/utilization**, cần nguồn available/scheduled giờ đáng tin và phân loại non-productive time.

## 6. Simpson's paradox: đội A tốt hơn trong từng loại việc nhưng trông tệ hơn khi gộp

Từ bảng 4 ô team×complexity:

| Complexity | A defective rate | B defective rate | Chênh A−B |
| --- | ---: | ---: | ---: |
| **Simple** | \(6/150=\) **4%** | \(21/350=\) **6%** | **−2 pp** |
| **Complex** | \(35/350=\) **10%** | \(18/150=\) **12%** | **−2 pp** |
| **Tổng quan sát** | \(41/500=\) **8,2%** | \(39/500=\) **7,8%** | **+0,4 pp** |

Trong **cả hai loại công việc**, A có defective rate thấp hơn B **2 điểm phần trăm** (tốt hơn). Nhưng tỷ lệ gộp của A **cao hơn B 0,4 pp** (trông tệ hơn).

Nguyên nhân là:

- A có **70% Complex**, nhóm khó có tỷ lệ lỗi nền cao.
- B chỉ có **30% Complex**, tập trung vào Simple.

Đây là **Simpson's paradox** về cơ cấu công việc. Không phải phép đếm sai: \(41/500\) và \(39/500\) đều đúng về mặt số học, nhưng so sánh **không cùng mix**.

### 6.1. Không bình quân hai tỷ lệ theo nhóm một cách tùy tiện

A observed:

\[
0{,}30(4\%)+0{,}70(10\%)
=1{,}2\%+7\%=\boxed{8{,}2\%}.
\]

B observed:

\[
0{,}70(6\%)+0{,}30(12\%)
=4{,}2\%+3{,}6\%=\boxed{7{,}8\%}.
\]

Tính \((4\%+10\%)/2=7\%\) rồi bảo “A observed defect rate 7%” là **sai**, vì observed A không có tỷ trọng 50/50. Con số 7% chỉ có nghĩa nếu nói rõ đây là **standardized rate under a 50/50 target mix**.

### 6.2. Chuẩn hóa về cùng cơ cấu Simple/Complex 50/50

Giả sử doanh nghiệp muốn so hai đội trên **cùng target mix**: 50% Simple, 50% Complex.

\[
q_{Simple}=q_{Complex}=0{,}5.
\]

\[
\boxed{
D_A^{std}
=0{,}5(4\%)+0{,}5(10\%)
=7\%.
}
\]

\[
\boxed{
D_B^{std}
=0{,}5(6\%)+0{,}5(12\%)
=9\%.
}
\]

Trên cùng composition, A **có observed within-class defective rates thấp hơn**, tạo ra standardized defective rate thấp hơn B **2 pp**.

**Không được gọi 7% là số lỗi thực sự của 500 units A.** Số lỗi thực A vẫn **41/500=8,2%**. Standardized là **chỉ số giả định nếu rates trong từng class áp dụng cho target mix**, chưa chứng minh A có thể xử lý cùng loại hồ sơ ở quy mô khác mà giữ nguyên lỗi.

### 6.3. Nếu chọn target 30% Simple, 70% Complex?

\[
D_A^{std}=0{,}3(4\%)+0{,}7(10\%)=\boxed{8{,}2\%},
\]

\[
D_B^{std}=0{,}3(6\%)+0{,}7(12\%)=\boxed{10{,}2\%}.
\]

Chênh vẫn **−2 pp**, vì A thấp hơn B **đúng 2 pp trong cả hai class**. Đây là tính chất riêng của bảng số này, không phải định lý về mọi phân tích vận hành.

### 6.4. Vì sao work mix không chỉ là “nhiễu” cần xóa?

Nếu đội A được giao việc phức tạp **do kỹ năng cao hơn**, mix khác nhau còn phản ánh **chính sách phân bổ năng lực có chủ đích**. Dashboard quản lý nên báo song song:

- **Observed defect rate** để biết chất lượng thực tế trong workload nhận.
- **Class-specific defect rate** để thấy chênh trong công việc tương tự.
- **Standardized defect rate** để đo trong cùng target mix.
- **Volume, labor, SLA và outcomes** để đánh giá mục tiêu vận hành tổng thể.

Không dùng standardized 7% để xóa thành quả đáp ứng công việc Complex hoặc che backlog của đội A.

## 7. Phân rã chính xác chênh tỷ lệ lỗi: within-class và work-mix

Ký hiệu:

- \(w_{A,s}\): tỷ trọng units thuộc class \(s\) ở A.
- \(w_{B,s}\): tỷ trọng tương ứng ở B.
- \(r_{A,s},r_{B,s}\): defective rates trong class.

Tỷ lệ gộp:

\[
R_A=\sum_s w_{A,s}r_{A,s},
\qquad R_B=\sum_s w_{B,s}r_{B,s}.
\]

Một phân rã **đối xứng** (đẳng thức số học) là:

\[
\boxed{
R_A-R_B=
\underbrace{\sum_s
\frac{w_{A,s}+w_{B,s}}2
(r_{A,s}-r_{B,s})}_{\text{Within-class component}}
+
\underbrace{\sum_s
(w_{A,s}-w_{B,s})
\frac{r_{A,s}+r_{B,s}}2}_{\text{Work-mix component}}.
}
\]

Đây là một cách **phân rã Kitagawa**; không tự chứng minh chênh trong class là tác động nhân quả của đội.

### 7.1. Tính từng phần

Trọng số:

\[
w_A=(0{,}30,\ 0{,}70),\qquad
w_B=(0{,}70,\ 0{,}30).
\]

Trọng số giữa hai đội:

\[
\bar w=(0{,}50,\ 0{,}50).
\]

Chênh rate trong mỗi class:

\[
r_A-r_B=(-0{,}02,\ -0{,}02).
\]

Within-class:

\[
0{,}5(-0{,}02)+0{,}5(-0{,}02)
=\boxed{-0{,}02=-2\text{ pp}}.
\]

Rate trung bình giữa A/B:

\[
\bar r_{Simple}=(0{,}04+0{,}06)/2=0{,}05,
\]

\[
\bar r_{Complex}=(0{,}10+0{,}12)/2=0{,}11.
\]

Work-mix:

\[
(0{,}30-0{,}70)\times0{,}05
+(0{,}70-0{,}30)\times0{,}11
\]

\[
=-0{,}020+0{,}044
=\boxed{+0{,}024=+2{,}4\text{ pp}}.
\]

Đối soát:

\[
\boxed{
R_A-R_B=-2+2{,}4=+0{,}4\text{ pp}.
}
\]

| Thành phần chênh A−B | Điểm phần trăm |
| --- | ---: |
| Within-class | **−2,0 pp** |
| Work-mix | **+2,4 pp** |
| **Observed aggregate** | **+0,4 pp** |

**Cách đọc đúng:** tỷ lệ lỗi quan sát trong từng loại việc của A thấp hơn 2 pp, nhưng cơ cấu nhận nhiều việc Complex tạo đóng góp **+2,4 pp** vào chênh tổng. Cả hai cấu phần là **mô tả định lượng** của bảng quan sát.

### 7.2. Điều kiện để chuẩn hóa có ý nghĩa

- `Simple`/`Complex` được định nghĩa **trước xử lý**, không phụ thuộc outcome.
- Cả hai đội đều có đủ dữ liệu trong từng class (**common support**).
- Tiêu chuẩn QA/defect và thời điểm kiểm tra giống nhau.
- Độ khó **trong** class tương đối tương đồng; “Complex” có thể còn khác nhau về nguyên nhân, khách hàng, ưu tiên.
- Có đủ số unit/class, không dùng một nhóm chỉ vài unit làm chuẩn cho hàng nghìn công việc.
- Target mix thể hiện mục tiêu đánh giá, không được chọn sau khi nhìn kết quả chỉ để đảo rank.

Ngay cả sau chuẩn hóa, team assignment có thể không ngẫu nhiên: đội A được giao ca khó, khách khó, nhân sự giàu kinh nghiệm hoặc case priority khác. **Chênh adjusted không tự bằng causal team effect.**

## 8. Năng suất khi có work mix: đơn vị/hour không chuẩn hóa như defective rate

### 8.1. So trong cùng complexity class

Từ giờ công:

| Complexity | A units | A hours | A units/hour | B units | B hours | B units/hour |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Simple** | 150 | 30 | **5,00** | 350 | 70 | **5,00** |
| **Complex** | 350 | 140 | **2,50** | 150 | 60 | **2,50** |
| **Observed total** | 500 | 170 | **2,94** | 500 | 130 | **3,85** |

Hai đội có **gross unit productivity bằng nhau trong từng class**. Chênh 2,94 so với 3,85 trong tổng **hoàn toàn có thể xuất hiện do mix**, với dữ liệu giả lập.

### 8.2. Vì sao không lấy trung bình số học (5+2,5)/2?

Khi đặt **target 50% units Simple, 50% Complex**, 500 units giả định gồm:

- 250 Simple, cần \(250/5=\) **50 person-hours**.
- 250 Complex, cần \(250/2{,}5=\) **100 person-hours**.

Tổng:

\[
H^{std}=50+100=\boxed{150\text{ person-hours}}.
\]

Gross productivity:

\[
\boxed{
P^{std}=
\frac{500}{150}
=\frac1{0{,}5(1/5)+0{,}5(1/2{,}5)}
=\frac1{0{,}3}
\approx3{,}33\text{ units/person-hour}.
}
\]

**Không** báo \((5+2{,}5)/2=3{,}75\) là năng suất với target 50/50 **theo đơn vị công việc**. 3,75 là trung bình số học của class-specific **rates**, còn mẫu số kỳ vọng cần tính qua **person-hours/unit** (trung bình có trọng số của effort per unit, rồi nghịch đảo). Đây là khác biệt giữa **rate per exposure** và **rate per labor time**.

### 8.3. Cách viết tổng quát

Nếu class \(s\) có:

\[
p_s=\frac{units_s}{personHours_s}
\quad\text{và target unit share }q_s,
\]

thì:

\[
\boxed{
P^{std}(q)=
\frac1{\sum_s q_s/p_s}.
}
\]

Cần \(p_s>0\) cho những class có target \(q_s>0\). Nếu muốn target bằng **labor-hour shares**, công thức và câu hỏi lại khác; không tráo target unit shares với labor-hour shares.

### 8.4. So sánh có điều kiện

Trong mô phỏng, tại mix 50/50 cả A lẫn B cần **150 giờ cho 500 units**, nên gross productivity chuẩn hóa **đều 3,33**. Đây là kết quả **trên các class rates quan sát**, không đảm bảo năng suất khi tái phân phối việc thật. Learning curves, scheduling, overtime, routing và capacity constraints có thể làm class rates thay đổi.

## 9. SLA đúng hạn và chất lượng: hai trục, không phải một

### 9.1. On-time first handoff

Theo metric contract, \(T\) đếm work units **bàn giao lần đầu trước hoặc đúng deadline**, không xét QA pass:

\[
\boxed{SLA^{first}=\frac{T}{N}.}
\]

- A: \(435/500=\boxed{87\%}\).
- B: \(454/500=\boxed{90{,}8\%}\).
- Tổng: \(889/1000=\boxed{88{,}9\%}\).

Giả sử ngưỡng SLA minh họa **90%**, B vượt, A dưới ngưỡng và tổng dưới. **Ngưỡng 90% chỉ để luyện diễn giải**, không phải SLA thực của một sản phẩm.

### 9.2. On-time theo class

| Team × Complexity | On-time | Units | First-handoff SLA |
| --- | ---: | ---: | ---: |
| A × Simple | 139 | 150 | **92,67%** |
| A × Complex | 296 | 350 | **84,57%** |
| B × Simple | 329 | 350 | **94,00%** |
| B × Complex | 125 | 150 | **83,33%** |

A tốt hơn B về SLA trong Complex, B tốt hơn A trong Simple. Observed overall B cao hơn vì mix và within-class differences.

**First-handoff SLA không phải quality-adjusted SLA**. Một unit có thể nộp đúng hạn nhưng bị QA fail và chỉ được sửa sau deadline.

### 9.3. Không suy ra “accepted AND on-time” chỉ từ hai tổng biên

Bộ số có:

- \(N=1000\) units.
- \(T=889\) first handoff on-time.
- \(G^{final}=990\) final accepted.

Nhưng **không có bảng giao nhau giữa outcome final và flag first on-time**. Do đó số units vừa first on-time vừa final accepted \(I\) chỉ bị chặn bởi:

\[
\boxed{
\max(0,T+G^{final}-N)\le I\le\min(T,G^{final}).
}
\]

Thay số:

\[
\boxed{879\le I\le889.}
\]

**Không được tự báo \(I=889\)** chỉ vì 990/1000 accepted; có thể một phần 10 rejected là first on-time. Và ngay cả \(I\) cũng **không đồng nghĩa final accepted by deadline**; cần **timestamp final_acceptance_at**, không chỉ first handoff flag.

**Khi cần “good and on time”, phải nối đúng hai cờ ở grain `work_unit_id` với deadline áp dụng**, không nhân giả định độc lập \(88{,}9\%\times99\%\) rồi gọi số thực.

### 9.4. Quality escape và chất lượng cảm nhận của khách

QA nội bộ có thể không phát hiện tất cả sai sót. Hậu quả sau bàn giao có thể gồm:

- Khiếu nại khách vì thông tin sai.
- Yêu cầu hoàn tác, refund hoặc vi phạm hợp đồng.
- Tái mở hồ sơ do lỗi nghiệp vụ.
- Lỗi dữ liệu làm downstream pipeline thất bại.

Các chỉ số bổ sung:

\[
EscapedDefectRate=
\frac{\text{Accepted units bị xác nhận có lỗi sau bàn giao}}
{\text{Accepted units có đủ follow-up}}.
\]

Cần window rõ (ví dụ 30 ngày), định nghĩa complaint verified, dedup, khả năng phát hiện khác nhau giữa nhóm, và xử lý units chưa đủ maturity. **Bộ số chính không có dữ liệu escaped defects**, nên không được tự gán chỉ số đó bằng 0.

## 10. Công suất và hàng chờ: output nhanh không chắc hệ thống khỏe

### 10.1. Throughput, arrivals và backlog

Để đo backlog, phải có **sự kiện vào hàng chờ** và **ra hàng chờ**, không chỉ các units đã bàn giao sang QA. Với một hàng chờ đầu vào có population nhất quán:

\[
\boxed{
WIP_{end}=WIP_{start}+Arrivals-Departures.
}
\]

Một **tình huống luồng độc lập**, không thêm vào 1.000 work units của bảng cohort:

- WIP đầu: **60 hồ sơ**.
- Hồ sơ mới vào: **1.050**.
- Hồ sơ rời hàng chờ xử lý ban đầu: **1.000**.
- WIP cuối: \(60+1050-1000=\boxed{110}\).

WIP tăng **50 hồ sơ**, dù đội xử lý đã hoàn tất 1.000 first handoffs. Backlog tăng có thể tạo rủi ro lead time sau này. Không gọi WIP cuối 110 là cùng 10 final rejected; đây là **hai phạm vi công việc khác nhau** (initial queue vs QA disposition).

### 10.2. Little's law cần điều kiện

Trong trạng thái tương đối ổn định:

\[
\boxed{L\approx\lambda W},
\]

với \(L\) average WIP, \(\lambda\) long-run throughput rate và \(W\) average lead time **đúng cùng system boundary**.

Không suy \(W=110/1000\) ngày chỉ từ WIP cuối và số units completed trong hai ngày, vì:

- 110 là **endpoint snapshot**, không phải average WIP.
- 1000 là output **hai ngày**, không phải rate đơn vị/ngày nếu chưa quy đổi.
- Hệ thống đang tăng WIP, chưa chắc ổn định.
- Lead time gồm cả queue/wait, không có trong 8 dòng.
- QA/rework loop có thể là một hàng chờ khác.

### 10.3. Cycle time và lead time cần timestamps

Nên có:

- `arrived_at`: công việc vào hàng chờ.
- `started_at`: lần đầu được xử lý.
- `first_handoff_at`: bàn giao sang QA lần đầu.
- `rework_started_at`, `rework_finished_at`.
- `final_accepted_at` hoặc `rejected_at`.

Khi đó:

\[
LeadTime_i=finalDispositionAt_i-arrivedAt_i.
\]

\[
FirstPassProcessingTime_i=firstHandoffAt_i-startedAt_i.
\]

Cần định nghĩa cách xử lý các units còn open (right censoring), timezone, pause và business hours. **Không thể tính mean lead time từ person-hours tổng nếu không có event timestamps**.

## 11. Cost-to-serve và năng suất chất lượng điều chỉnh

Giả định **mức chi phí direct labor 0,2 triệu VND/person-hour** (200.000 VND/giờ công), tất cả giờ công trong bảng đã bao gồm rework/QA theo cùng cost scope. Không có chi phí cố định hay refund compensation trong bộ số.

### 11.1. Labor cost trên toàn cohort

\[
LaborCost=300\times0{,}2=\boxed{60\text{ triệu VND}}.
\]

Đội A:

\[
170\times0{,}2=\boxed{34\text{ triệu}}.
\]

Đội B:

\[
130\times0{,}2=\boxed{26\text{ triệu}}.
\]

### 11.2. Chi phí lao động trên accepted unit

\[
\boxed{
LaborCostPerFinalAccepted=\frac{LaborCost}{G^{final}}.
}
\]

- A: \(34/495\approx\boxed{0{,}06869\text{ triệu VND/unit}}\) ≈ **68.687 VND**.
- B: \(26/495\approx\boxed{0{,}05253\text{ triệu VND/unit}}\) ≈ **52.525 VND**.
- Tổng: \(60/990\approx\boxed{0{,}06061\text{ triệu VND/unit}}\) ≈ **60.606 VND**.

B có lower observed cost per accepted unit, **nhưng workload mix khác nhau**. Không dùng chênh này làm căn cứ trực tiếp giảm lương hay đánh giá cá nhân.

### 11.3. Không suy “chi phí rework” từ tổng labor hours

Bộ số có 300 person-hours **bao gồm rework** nhưng **không tách rework-specific hours**. Vì vậy không thể trả lời “chi phí riêng của 80 rework attempts là bao nhiêu?” từ bảng này.

Muốn tính:

\[
ReworkCost=\sum_{\text{rework activities}}
reworkPersonHours_i\times wageRate_i
+\text{other incremental costs}.
\]

Cần labor activity ledger hoặc activity-based costing đáng tin. **Không nhân số defect×chi phí giờ trung bình** khi chưa biết mỗi loại lỗi mất bao lâu và điều kiện phê duyệt.

### 11.4. Tính chi phí bình quân khác chi phí biên

Nếu thêm một Complex unit:

- Nó có thể tiêu hao khoảng 0,4 person-hours theo rates quan sát.
- Nhưng có thể tạo overtime, delay hoặc cần nhân sự chuyên biệt.
- Chi phí tăng thêm tùy capacity và scheduling.

\[
AverageAllocatedCost\neq MarginalCost
\]

và contribution/performance per unit không tự cho biết hiệu quả khi tái phân bổ toàn bộ workload.

## 12. Python: tái tạo tám batch và toàn bộ quality counters

Code Python dùng pandas/NumPy, **tự chứa**, không cần file ngoài. Nó chỉ đại diện **tám dòng tổng hợp team×day×class**; không giả tạo work-unit IDs để suy chất lượng giao nhau khi không có dữ liệu.

~~~python
import numpy as np
import pandas as pd

df = pd.DataFrame([
    # team, day, work_class, units, first_failed,
    # recovered, first_on_time, direct_person_hours
    ("A","2026-11-03","Simple", 70, 3, 3, 65,14.0),
    ("A","2026-11-04","Simple", 80, 3, 3, 74,16.0),
    ("A","2026-11-03","Complex",170,17,15,145,68.0),
    ("A","2026-11-04","Complex",180,18,15,151,72.0),
    ("B","2026-11-03","Simple",170,10, 9,161,34.0),
    ("B","2026-11-04","Simple",180,11,10,168,36.0),
    ("B","2026-11-03","Complex", 70, 8, 7, 58,28.0),
    ("B","2026-11-04","Complex", 80,10, 8, 67,32.0),
], columns=[
    "team","batch_day","work_class","units",
    "first_failed","recovered","first_on_time",
    "direct_person_hours"
])

assert len(df)==8
assert not df.duplicated([
    "team","batch_day","work_class"
]).any()

count_cols = [
    "units","first_failed","recovered","first_on_time"
]
for col in count_cols:
    assert (df[col]>=0).all()

assert (df["units"]>0).all()
assert (df["direct_person_hours"]>0).all()
assert (df["first_failed"]<=df["units"]).all()
assert (df["recovered"]<=df["first_failed"]).all()
assert (df["first_on_time"]<=df["units"]).all()

df["unresolved"] = df["first_failed"]-df["recovered"]
df["first_good"] = df["units"]-df["first_failed"]
df["final_accepted"] = (
    df["first_good"]+df["recovered"]
)

assert (df["final_accepted"]+df["unresolved"]==df["units"]).all()
assert (df["first_good"]+df["first_failed"]==df["units"]).all()

totals = df[[
    "units","first_failed","recovered","unresolved",
    "first_good","final_accepted","first_on_time",
    "direct_person_hours"
]].sum()

expected = {
    "units":1000,
    "first_failed":80,
    "recovered":70,
    "unresolved":10,
    "first_good":920,
    "final_accepted":990,
    "first_on_time":889,
    "direct_person_hours":300,
}
for col, v in expected.items():
    assert np.isclose(totals[col],v)

print(df.to_string(index=False))
print(totals)
~~~

### 12.1. Vì sao bảng tổng hợp không suy được mọi điều?

Từ `df` có thể tính FPY, productivity và SLA **biên**, nhưng không biết trong 889 on-time units có bao nhiêu thuộc 990 final accepted. Nếu một công cụ tự tính `accepted_and_on_time = 0.99×889`, đó là **giả định độc lập chưa được kiểm chứng**.

Muốn đo đúng, cần work-unit-level event ledger với cùng `work_unit_id`, `deadline_at` và `final_accepted_at`, rồi đếm điều kiện đồng thời.

### 12.2. Python: tổng team và class từ số đếm, không bình quân tỷ lệ dòng

~~~python
measures = [
    "units","first_failed","recovered","unresolved",
    "first_good","final_accepted","first_on_time",
    "direct_person_hours"
]

by_team = df.groupby("team")[measures].sum()
by_class = df.groupby(["team","work_class"])[measures].sum()

def add_metrics(frame):
    out = frame.copy()
    out["defect_rate"] = out["first_failed"]/out["units"]
    out["first_pass_yield"] = out["first_good"]/out["units"]
    out["final_yield"] = out["final_accepted"]/out["units"]
    out["first_sla_rate"] = out["first_on_time"]/out["units"]
    out["gross_productivity"] = (
        out["units"]/out["direct_person_hours"]
    )
    out["good_productivity"] = (
        out["final_accepted"]/out["direct_person_hours"]
    )
    out["rework_recovery"] = (
        out["recovered"]/out["first_failed"].replace(0,np.nan)
    )
    return out

by_team = add_metrics(by_team)
by_class = add_metrics(by_class)

assert by_team.loc["A","units"]==500
assert by_team.loc["B","units"]==500
assert by_team.loc["A","first_failed"]==41
assert by_team.loc["B","first_failed"]==39
assert by_team.loc["A","recovered"]==36
assert by_team.loc["B","recovered"]==34
assert by_team.loc["A","final_accepted"]==495
assert by_team.loc["B","final_accepted"]==495
assert np.isclose(by_team.loc["A","defect_rate"],0.082)
assert np.isclose(by_team.loc["B","defect_rate"],0.078)
assert np.isclose(by_team.loc["A","first_sla_rate"],0.87)
assert np.isclose(by_team.loc["B","first_sla_rate"],0.908)

print(by_team.round(5))
print(by_class.round(5))
~~~

### 12.3. Nguyên tắc aggregate metric

Nếu một batch D1 có 70 units và D2 có 80 units, tổng defective rate của hai batch là:

\[
\frac{D_1+D_2}{N_1+N_2}
\]

chứ không mặc định:

\[
\frac{D_1/N_1+D_2/N_2}{2}.
\]

Tương tự, nếu hai batch có **giờ công khác nhau**, gross productivity gộp bằng **total units / total person-hours**, không phải trung bình không trọng số của productivity theo batch.


## 13. Python: chuẩn hóa work mix và kiểm tra phân rã Simpson

### 13.1. Tính target 50% Simple/50% Complex

Từ tám dòng `df` trong mục 12, cần **cộng các số đếm trước** rồi mới tạo rate theo team×class.

~~~python
import numpy as np
import pandas as pd

classes = ["Simple","Complex"]
teams = ["A","B"]

unit_matrix = (
    df.groupby(["work_class","team"])["units"].sum()
    .unstack("team")
    .reindex(index=classes,columns=teams)
)
defect_matrix = (
    df.groupby(["work_class","team"])["first_failed"].sum()
    .unstack("team")
    .reindex(index=classes,columns=teams)
)
hour_matrix = (
    df.groupby(["work_class","team"])["direct_person_hours"].sum()
    .unstack("team")
    .reindex(index=classes,columns=teams)
)
final_matrix = (
    df.groupby(["work_class","team"])["final_accepted"].sum()
    .unstack("team")
    .reindex(index=classes,columns=teams)
)

assert not unit_matrix.isna().any().any()
assert (unit_matrix>0).all().all()

rates = defect_matrix/unit_matrix
work_share = unit_matrix.div(unit_matrix.sum(axis=0),axis=1)

q = pd.Series({"Simple":0.5,"Complex":0.5})

standardized_defect = rates.mul(q,axis=0).sum(axis=0)

assert np.allclose(rates["A"].to_numpy(),[0.04,0.10])
assert np.allclose(rates["B"].to_numpy(),[0.06,0.12])
assert np.allclose(work_share["A"].to_numpy(),[0.30,0.70])
assert np.allclose(work_share["B"].to_numpy(),[0.70,0.30])
assert np.isclose(standardized_defect["A"],0.07)
assert np.isclose(standardized_defect["B"],0.09)

print("Within-class defect rates:\n",rates)
print("Observed unit shares:\n",work_share)
print("Defect rates standardized to 50/50:\n",
      standardized_defect)
~~~

**Kết quả:** 7% cho A, 9% cho B ở target mix. Không thay 41/500 và 39/500 trên dashboard **observed defect rates** bằng hai tỷ lệ chuẩn hóa.

### 13.2. Phân rã Kitagawa đối xứng

~~~python
w_a = work_share["A"]
w_b = work_share["B"]
r_a = rates["A"]
r_b = rates["B"]

within_component = (
    ((w_a+w_b)/2)*(r_a-r_b)
).sum()

mix_component = (
    (w_a-w_b)*((r_a+r_b)/2)
).sum()

observed_gap = (
    by_team.loc["A","defect_rate"]
    - by_team.loc["B","defect_rate"]
)

assert np.isclose(within_component,-0.020)
assert np.isclose(mix_component,+0.024)
assert np.isclose(observed_gap,+0.004)
assert np.isclose(
    within_component+mix_component,
    observed_gap
)

print({
    "within_percentage_points":100*within_component,
    "mix_percentage_points":100*mix_component,
    "observed_gap_pp":100*observed_gap
})
~~~

Kết quả: **−2,0 pp** trong class; **+2,4 pp** do cơ cấu; **+0,4 pp** tổng quan sát. Đây là **giải thích đại số** của chênh tổng, không phải phân rã “lỗi do nhân viên” và “lỗi do cấp quản lý” theo nghĩa nhân quả.

### 13.3. Năng suất chuẩn hóa: chuyển sang hours/unit trước khi áp target shares

~~~python
hours_per_unit = hour_matrix/unit_matrix
class_productivity = unit_matrix/hour_matrix

assert np.allclose(
    class_productivity["A"].to_numpy(),[5.0,2.5]
)
assert np.allclose(
    class_productivity["B"].to_numpy(),[5.0,2.5]
)

# Target q is UNIT share, not labor-hour share.
std_hours_per_unit = hours_per_unit.mul(
    q,axis=0
).sum(axis=0)

std_gross_productivity = 1/std_hours_per_unit

target_units = 500.0
target_required_hours = target_units*std_hours_per_unit

assert np.allclose(
    std_hours_per_unit.to_numpy(),[0.3,0.3]
)
assert np.allclose(
    target_required_hours.to_numpy(),[150.,150.]
)
assert np.allclose(
    std_gross_productivity.to_numpy(),[500/150,500/150]
)

# Mean of class productivity rates is NOT the correct
# aggregate rate for a 50/50 mix BY UNITS.
wrong_arithmetic_average = class_productivity.mul(
    q,axis=0
).sum(axis=0)

assert np.allclose(
    wrong_arithmetic_average.to_numpy(),[3.75,3.75]
)
assert not np.isclose(
    wrong_arithmetic_average["A"],
    std_gross_productivity["A"]
)

print("Observed gross units/hour:",
      (by_team["units"]/by_team["direct_person_hours"]))
print("Standardized units/hour:",std_gross_productivity)
print("Incorrect arithmetic average:",wrong_arithmetic_average)
~~~

Ở **target 250 Simple + 250 Complex**, mỗi đội theo class-specific rates quan sát cần **150 person-hours** cho 500 units, tương ứng **3,333 units/person-hour**. Chênh gross productivity observed A=2,941 và B=3,846 không còn nếu chuẩn hóa mix trong trường hợp giả lập.

### 13.4. Standardized final accepted throughput là một câu hỏi phức tạp hơn

Muốn tính **accepted units/person-hour giả định trong cùng mix**, phải chuẩn hóa cả:

- Final acceptance rate trong từng class.
- Person-hours/unit trong từng class.

Với 500 target units:

\[
G^{std}_c
=500\sum_s q_s\frac{G^{final}_{cs}}{N_{cs}}.
\]

\[
P^{std,good}_c=
\frac{G^{std}_c}{
500\sum_s q_s H_{cs}/N_{cs}}.
\]

Đội A:

- Simple final acceptance **150/150=100%**.
- Complex final acceptance **345/350≈98,57%**.
- Accepted kỳ vọng ở target 250+250:

\[
250(1)+250(345/350)
=\boxed{496{,}43}.
\]

Đội B:

- Simple final acceptance **348/350≈99,43%**.
- Complex final acceptance **147/150=98%**.

\[
250(348/350)+250(147/150)
=\boxed{493{,}57}.
\]

Cả hai yêu cầu **150 person-hours giả định**:

\[
P_A^{std,good}=496{,}43/150\approx\boxed{3{,}31},
\]

\[
P_B^{std,good}=493{,}57/150\approx\boxed{3{,}29}.
\]

**Không được nói A thực sự đã accepted 496,43 units.** Đây là kỳ vọng mô phỏng dựa trên rates của class; số lẻ phản ánh expectation, không phải vật thể từng tồn tại. Chênh rất nhỏ, có bất định đáng kể và không chứng minh nguyên nhân.

~~~python
final_yield_by_class = final_matrix/unit_matrix

std_final_yield = final_yield_by_class.mul(
    q,axis=0
).sum(axis=0)

std_final_accepted_units = (
    target_units*std_final_yield
)

std_good_productivity = (
    std_final_accepted_units/target_required_hours
)

assert np.isclose(
    std_final_accepted_units["A"],
    250+250*345/350
)
assert np.isclose(
    std_final_accepted_units["B"],
    250*348/350+250*147/150
)
assert np.isclose(
    std_good_productivity["A"],
    (250+250*345/350)/150
)
assert np.isclose(
    std_good_productivity["B"],
    (250*348/350+250*147/150)/150
)

print("Standardized expected accepted:",
      std_final_accepted_units)
print("Standardized accepted units/person-hour:",
      std_good_productivity)
~~~

**Điều kiện mang rates sang target:** cùng định nghĩa Simple/Complex, độ phức tạp trong class tương đương, đủ support và không thay đổi năng suất/quality khi lịch trực, queueing hay staffing được điều chỉnh. Nên coi đây là **scenario analysis**, không phải causal forecast.

## 14. Python: kiểm tra SLA, chi phí và giới hạn dữ liệu tổng hợp

### 14.1. Labor cost per final accepted unit

~~~python
hourly_labor_cost_m = 0.2   # million VND per person-hour

by_team["labor_cost_m"] = (
    by_team["direct_person_hours"]
    *hourly_labor_cost_m
)

by_team["cost_per_accepted_m"] = (
    by_team["labor_cost_m"]
    /by_team["final_accepted"]
)

assert np.isclose(by_team.loc["A","labor_cost_m"],34)
assert np.isclose(by_team.loc["B","labor_cost_m"],26)
assert np.isclose(
    by_team.loc["A","cost_per_accepted_m"],34/495
)
assert np.isclose(
    by_team.loc["B","cost_per_accepted_m"],26/495
)

overall_cost_m = df["direct_person_hours"].sum()*.2
overall_accepted = df["final_accepted"].sum()

assert np.isclose(overall_cost_m,60)
assert np.isclose(overall_accepted,990)
assert np.isclose(overall_cost_m/overall_accepted,60/990)

print(by_team[[
    "direct_person_hours","labor_cost_m",
    "final_accepted","cost_per_accepted_m"
]])
~~~

**Lưu ý unit:** `cost_per_accepted_m` là **triệu VND/accepted unit**. Nhân với **1.000.000** mới ra VND/unit, chứ không phải 1.000.

### 14.2. Ranh giới của số accepted AND first on-time

~~~python
n = int(totals["units"])
on_time = int(totals["first_on_time"])
accepted = int(totals["final_accepted"])

lower = max(0,on_time+accepted-n)
upper = min(on_time,accepted)

assert n==1000
assert on_time==889
assert accepted==990
assert lower==879
assert upper==889

print({
    "joint_first_on_time_and_final_accepted_lower":lower,
    "upper":upper,
})
~~~

**Không dùng ngưỡng này để ước lượng final-accepted-by-deadline:** một work unit first on-time có thể rework và được accepted sau deadline. Để đo `good_and_on_time_final`, cần `final_accepted_at` ở work-unit level.

### 14.3. Backlog trong ví dụ độc lập

~~~python
initial_queue_start = 60
initial_arrivals = 1050
first_handoff_departures = 1000

initial_queue_end = (
    initial_queue_start
    + initial_arrivals
    - first_handoff_departures
)

assert initial_queue_end==110

print("Initial queue WIP end:",initial_queue_end)
~~~

Bài toán WIP này là **minh họa độc lập**: không đồng nhất số 1.000 first handoffs trong công thức queueing với một mẫu cohort có đủ identity/arrival ledger chỉ vì trùng số. Với dữ liệu thật cần mapping chung `work_unit_id` và queue boundaries.

### 14.4. Tránh bịa biến phân loại khi bảng chỉ chứa tổng

Bảng 8 dòng không cung cấp:

- Thời gian xử lý từng hồ sơ.
- Số lần gửi lại trước khi accepted ngoài một rework giả định.
- Cờ cùng lúc first on-time & first pass good.
- Critical defect severity.
- Escaped defects sau bàn giao.
- Chi phí rework riêng.
- Độ trễ khách phản hồi.

Mọi SQL/Python tự tạo các trường trên **từ tỷ lệ trung bình** mà không công bố giả định là suy diễn không có căn cứ. Một thực hành tốt là **nêu khoảng xác định được**, nêu dữ liệu thiếu và lập data contract trước khi ra quyết định.

## 15. SQL PostgreSQL: aggregate tại đúng grain

### 15.1. Dữ liệu VALUES độc lập

Query sau chạy trên PostgreSQL mà không cần bảng thật, tổng hợp **8 batch rows** đúng như bài. Nó dùng số đếm gốc, không trung bình tỷ lệ theo dòng.

~~~sql
WITH rows(
    team,batch_day,work_class,
    units,first_failed,recovered,
    first_on_time,direct_person_hours
) AS (
    VALUES
      ('A',DATE '2026-11-03','Simple',
       70, 3, 3,65,14::numeric),
      ('A',DATE '2026-11-04','Simple',
       80, 3, 3,74,16::numeric),
      ('A',DATE '2026-11-03','Complex',
       170,17,15,145,68::numeric),
      ('A',DATE '2026-11-04','Complex',
       180,18,15,151,72::numeric),
      ('B',DATE '2026-11-03','Simple',
       170,10, 9,161,34::numeric),
      ('B',DATE '2026-11-04','Simple',
       180,11,10,168,36::numeric),
      ('B',DATE '2026-11-03','Complex',
        70, 8, 7, 58,28::numeric),
      ('B',DATE '2026-11-04','Complex',
        80,10, 8, 67,32::numeric)
),
by_team AS (
    SELECT
        team,
        SUM(units) AS n,
        SUM(first_failed) AS d,
        SUM(recovered) AS recovered,
        SUM(first_failed-recovered) AS rejected,
        SUM(units-first_failed+recovered) AS accepted,
        SUM(first_on_time) AS first_on_time,
        SUM(direct_person_hours) AS hours
    FROM rows
    GROUP BY team
)
SELECT
    team,n,d,recovered,rejected,accepted,
    first_on_time,hours,
    d::numeric/NULLIF(n,0) AS defective_rate,
    (n-d)::numeric/NULLIF(n,0) AS first_pass_yield,
    accepted::numeric/NULLIF(n,0) AS final_yield,
    first_on_time::numeric/NULLIF(n,0)
        AS first_handoff_sla,
    n::numeric/NULLIF(hours,0)
        AS gross_units_per_person_hour,
    accepted::numeric/NULLIF(hours,0)
        AS accepted_units_per_person_hour,
    (hours*0.2::numeric)/NULLIF(accepted,0)
        AS labor_cost_m_per_accepted_unit
FROM by_team
ORDER BY team;
~~~

Kỳ vọng:

| Team | Units | Defects | Recovered | Rejected | Accepted | Hours | Defect rate | FPY | Final yield | First SLA |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | **500** | **41** | **36** | **5** | **495** | **170** | **8,2%** | **91,8%** | **99%** | **87%** |
| B | **500** | **39** | **34** | **5** | **495** | **130** | **7,8%** | **92,2%** | **99%** | **90,8%** |

### 15.2. SQL chuẩn hóa defective rate và gross productivity

~~~sql
WITH rows(team,work_class,units,first_failed,hours) AS (
    VALUES
      ('A','Simple',150, 6, 30::numeric),
      ('A','Complex',350,35,140::numeric),
      ('B','Simple',350,21, 70::numeric),
      ('B','Complex',150,18, 60::numeric)
),
target(work_class,share) AS (
    VALUES
      ('Simple',0.5::numeric),
      ('Complex',0.5::numeric)
),
paired AS (
    SELECT
        r.team,r.work_class,t.share,
        r.units,r.first_failed,r.hours,
        r.first_failed::numeric/NULLIF(r.units,0)
            AS defect_rate,
        r.hours/NULLIF(r.units,0)
            AS hours_per_unit
    FROM rows AS r
    JOIN target AS t USING(work_class)
)
SELECT
    team,
    SUM(units) AS observed_units,
    SUM(first_failed)::numeric/SUM(units)
        AS observed_defect_rate,
    SUM(units)::numeric/SUM(hours)
        AS observed_units_per_person_hour,
    SUM(share*defect_rate)
        AS standardized_defect_rate,
    1/NULLIF(SUM(share*hours_per_unit),0)
        AS standardized_units_per_person_hour
FROM paired
GROUP BY team
ORDER BY team;
~~~

Kết quả: observed A defective **8,2%**, B **7,8%**; standardized 50/50 A **7%**, B **9%**. Observed gross units/hour A **2,941**, B **3,846**; standardized mỗi đội **3,333**. Chú ý công thức productivity chuẩn hóa là **nghịch đảo weighted hours per unit**, không phải trung bình 5 và 2,5.

### 15.3. SQL mô hình nguồn production (tên bảng giả định)

Giả sử các bảng **chỉ là ví dụ**:

- `ops.work_units(work_unit_id,team_id,batch_day,work_class_preassigned,first_handoff_at,sla_due_at,first_qa_failed,recovered_after_rework,final_status)`: **một row/work_unit**, flags cuối đã mature và được QA.
- `ops.labor_entries(labor_entry_id,work_unit_id,attributed_person_hours,activity_type)`: có thể **nhiều rows/work_unit**.

**Không join chi tiết labor trực tiếp rồi COUNT(*) làm số work units.** Trước hết gom labor về work-unit grain:

~~~sql
-- Schema minh họa; phải kiểm tra source/permissions.
WITH labor_by_unit AS (
    SELECT
        work_unit_id,
        SUM(attributed_person_hours)
            AS direct_person_hours,
        COUNT(*) AS labor_entries
    FROM ops.labor_entries
    GROUP BY work_unit_id
),
unit_fact AS (
    SELECT
        w.work_unit_id,
        w.team_id,
        w.batch_day,
        w.work_class_preassigned,
        w.first_qa_failed,
        w.recovered_after_rework,
        w.final_status,
        (
            w.first_handoff_at <= w.sla_due_at
        ) AS first_on_time,
        l.direct_person_hours
    FROM ops.work_units AS w
    LEFT JOIN labor_by_unit AS l
      ON l.work_unit_id=w.work_unit_id
    WHERE w.batch_day IN (
        DATE '2026-11-03',DATE '2026-11-04'
    )
),
qa AS (
    SELECT
        *,
        CASE
            WHEN direct_person_hours IS NULL THEN 1 ELSE 0
        END AS missing_labor,
        CASE
            WHEN first_qa_failed IS NULL
              OR recovered_after_rework IS NULL
              OR final_status IS NULL
              OR first_on_time IS NULL
            THEN 1 ELSE 0
        END AS missing_quality
    FROM unit_fact
)
SELECT
    team_id,work_class_preassigned,
    COUNT(*) AS work_units,
    SUM(missing_labor) AS units_missing_labor,
    SUM(missing_quality) AS units_missing_quality,
    COUNT(*) FILTER (
        WHERE first_qa_failed IS TRUE
    ) AS first_failed,
    COUNT(*) FILTER (
        WHERE recovered_after_rework IS TRUE
    ) AS recovered,
    COUNT(*) FILTER (
        WHERE final_status='accepted'
    ) AS final_accepted,
    COUNT(*) FILTER (
        WHERE first_on_time IS TRUE
    ) AS first_handoff_on_time,
    SUM(direct_person_hours) AS known_direct_person_hours
FROM qa
GROUP BY team_id,work_class_preassigned
ORDER BY team_id,work_class_preassigned;
~~~

**Quan trọng:** query này **chỉ xuất số liệu thô và QA missingness**. Không tính tỷ lệ hoặc năng suất khi `units_missing_labor>0` hoặc `units_missing_quality>0` mà chưa giải quyết thiếu. `SUM(hours)` mặc định bỏ qua NULL; nếu giả định NULL=0 sẽ **thổi năng suất** vì mẫu số giờ bị thiếu. Trong production, phải kiểm tra final statuses đối soát với first QA/rework, unit uniqueness, unexpected duplicates trong labor ledger và period maturity.

### 15.4. SQL đếm “quality AND SLA” ở đúng work-unit grain

Nếu có `final_accepted_at` đáng tin:

~~~sql
SELECT
    team_id,
    COUNT(*) AS units,
    COUNT(*) FILTER (
        WHERE final_status='accepted'
    ) AS final_accepted,
    COUNT(*) FILTER (
        WHERE final_status='accepted'
          AND final_accepted_at<=sla_due_at
    ) AS final_good_and_on_time,
    COUNT(*) FILTER (
        WHERE final_status='accepted'
          AND first_handoff_at<=sla_due_at
    ) AS final_good_with_first_on_time
FROM ops.work_units
WHERE batch_day IN (
    DATE '2026-11-03',
    DATE '2026-11-04'
)
GROUP BY team_id
ORDER BY team_id;
~~~

**Hai điều kiện là hai KPI khác nhau:** (1) accepted cuối trước deadline và (2) cuối cùng accepted nhưng first handoff trước deadline. Không gộp cả hai dưới tên “on-time quality” không có định nghĩa. Trước khi dùng query, xác minh `final_accepted_at` nullable đúng cho rejected units, `sla_due_at` không bị chỉnh sau kết quả, timezone và dữ liệu full-mature.

## 16. Base R: dựng data frame và tái tạo tỷ lệ

Phần này chỉ dùng **base R**, không cần file hoặc package ngoài. Kết quả có thể đối chiếu trực tiếp với Python.

### 16.1. Tạo dữ liệu tám batch

~~~r
d <- data.frame(
  team=c("A","A","A","A","B","B","B","B"),
  day=as.Date(c(
    "2026-11-03","2026-11-04",
    "2026-11-03","2026-11-04",
    "2026-11-03","2026-11-04",
    "2026-11-03","2026-11-04"
  )),
  work_class=c(
    "Simple","Simple","Complex","Complex",
    "Simple","Simple","Complex","Complex"
  ),
  units=c(70,80,170,180,170,180,70,80),
  first_failed=c(3,3,17,18,10,11,8,10),
  recovered=c(3,3,15,15,9,10,7,8),
  first_on_time=c(65,74,145,151,161,168,58,67),
  direct_person_hours=c(14,16,68,72,34,36,28,32),
  stringsAsFactors=FALSE
)

d$unresolved <- d$first_failed-d$recovered
d$first_good <- d$units-d$first_failed
d$final_accepted <- d$first_good+d$recovered

stopifnot(
  nrow(d)==8,
  sum(d$units)==1000,
  sum(d$first_failed)==80,
  sum(d$recovered)==70,
  sum(d$unresolved)==10,
  sum(d$final_accepted)==990,
  sum(d$first_on_time)==889,
  sum(d$direct_person_hours)==300,
  all(d$recovered<=d$first_failed),
  all(d$first_failed<=d$units)
)

print(d)
~~~

### 16.2. Tổng theo team và complexity

~~~r
metrics <- c(
  "units","first_failed","recovered",
  "unresolved","first_good","final_accepted",
  "first_on_time","direct_person_hours"
)

team <- aggregate(
  d[,metrics],
  by=list(team=d$team),
  FUN=sum
)

class <- aggregate(
  d[,metrics],
  by=list(team=d$team,work_class=d$work_class),
  FUN=sum
)

team <- team[order(team$team),]
class <- class[order(class$team,class$work_class),]

team$defect_rate <- team$first_failed/team$units
team$first_pass_yield <- team$first_good/team$units
team$final_yield <- team$final_accepted/team$units
team$gross_productivity <- (
  team$units/team$direct_person_hours
)
team$accepted_productivity <- (
  team$final_accepted/team$direct_person_hours
)
team$on_time_rate <- team$first_on_time/team$units

stopifnot(
  identical(as.integer(team$units),c(500L,500L)),
  identical(as.integer(team$first_failed),c(41L,39L)),
  identical(as.integer(team$recovered),c(36L,34L)),
  identical(as.integer(team$final_accepted),c(495L,495L)),
  isTRUE(all.equal(team$defect_rate,c(.082,.078))),
  isTRUE(all.equal(team$on_time_rate,c(.87,.908)))
)

print(team)
print(class)
~~~

### 16.3. Chuẩn hóa mix và phân rã chênh lệch

~~~r
classes <- c("Simple","Complex")

a <- class[class$team=="A",]
b <- class[class$team=="B",]

a <- a[match(classes,a$work_class),]
b <- b[match(classes,b$work_class),]

wa <- a$units/sum(a$units)
wb <- b$units/sum(b$units)
ra <- a$first_failed/a$units
rb <- b$first_failed/b$units

q <- c(.5,.5)

std_a <- sum(q*ra)
std_b <- sum(q*rb)

within_effect <- sum((wa+wb)/2*(ra-rb))
mix_effect <- sum((wa-wb)*(ra+rb)/2)
observed_diff <- (
  sum(a$first_failed)/sum(a$units)
  -sum(b$first_failed)/sum(b$units)
)

stopifnot(
  isTRUE(all.equal(wa,c(.3,.7))),
  isTRUE(all.equal(wb,c(.7,.3))),
  isTRUE(all.equal(std_a,.07)),
  isTRUE(all.equal(std_b,.09)),
  isTRUE(all.equal(within_effect,-.02)),
  isTRUE(all.equal(mix_effect,.024)),
  isTRUE(all.equal(observed_diff,.004)),
  isTRUE(all.equal(
    within_effect+mix_effect,observed_diff
  ))
)

cat("Standardized defect A/B:",std_a,std_b,"\n")
cat("Components A-B:",
    within_effect,mix_effect,observed_diff,"\n")
~~~

### 16.4. Chuẩn hóa productivity theo giờ/unit

~~~r
a_hours_per_unit <- (
  a$direct_person_hours/a$units
)
b_hours_per_unit <- (
  b$direct_person_hours/b$units
)

std_hours_per_unit_a <- sum(q*a_hours_per_unit)
std_hours_per_unit_b <- sum(q*b_hours_per_unit)

std_prod_a <- 1/std_hours_per_unit_a
std_prod_b <- 1/std_hours_per_unit_b

std_final_a <- 500*sum(q*a$final_accepted/a$units)
std_final_b <- 500*sum(q*b$final_accepted/b$units)

std_good_prod_a <- (
  std_final_a/(500*std_hours_per_unit_a)
)
std_good_prod_b <- (
  std_final_b/(500*std_hours_per_unit_b)
)

stopifnot(
  isTRUE(all.equal(std_hours_per_unit_a,.3)),
  isTRUE(all.equal(std_hours_per_unit_b,.3)),
  isTRUE(all.equal(std_prod_a,500/150)),
  isTRUE(all.equal(std_prod_b,500/150)),
  isTRUE(all.equal(std_final_a,250+250*345/350)),
  isTRUE(all.equal(
    std_final_b,250*348/350+250*147/150
  ))
)

cat("Standardized gross units/hour:",
    std_prod_a,std_prod_b,"\n")
cat("Standardized expected final accepted:",
    std_final_a,std_final_b,"\n")
cat("Standardized good units/hour:",
    std_good_prod_a,std_good_prod_b,"\n")
~~~

Cả Python và R phải trả: total **1000/80/70/10/990/300**, observed defect rates **A 8,2%/B 7,8%**, standardized 50/50 **A 7%/B 9%**, decomposition **−2/+2,4/+0,4 pp**, gross productivity standardized **3,333** cả hai. Không nên yêu cầu hai ngôn ngữ in số thập phân đúng cùng định dạng nhưng **định nghĩa và giá trị** phải khớp.

## 17. Chất lượng dữ liệu QA và thiên lệch khi chỉ kiểm mẫu

Bộ dữ liệu chính giả định QA **100%**. Nhưng quy trình vận hành thực có thể chỉ kiểm 10%, 20% hoặc kiểm nhiều hơn với những hồ sơ được xem là có rủi ro cao.

### 17.1. Vì sao 13/140 có thể đánh lừa?

**Tình huống độc lập**, không cộng vào 1.000 units của A/B:

- Tổng đơn vị Simple: **800**, lấy mẫu **80**, phát hiện **4 defective**.
- Tổng đơn vị Complex: **200**, lấy mẫu **60**, phát hiện **9 defective**.
- Mỗi mẫu được giả định là **simple random sample trong class**, khả năng detect không đổi.

Nếu gộp thô các mẫu:

\[
\frac{4+9}{80+60}
=\frac{13}{140}
\approx\boxed{9{,}29\%}.
\]

Nhưng Complex bị **lấy mẫu 30%** trong khi Simple chỉ **10%**. Để ước lượng defect rate cho population 800/200, chuẩn hóa theo tỷ trọng thật 80%/20%:

\[
\widehat p_{Simple}=4/80=5\%.
\]

\[
\widehat p_{Complex}=9/60=15\%.
\]

\[
\widehat p^{population}
=0{,}8(5\%)+0{,}2(15\%)
=\boxed{7\%}.
\]

**9,29% là defect rate trong mẫu audit**, **7% là ước lượng population rate theo giả định random sampling trong từng class**. Không lấy 13/140 làm overall population quality khi lấy mẫu có chủ đích nhiều ở Complex.

### 17.2. Khi nào weighting không sửa được bias?

Nếu QA chọn **các ca đáng nghi** trong cùng Simple/Complex, tỷ lệ lỗi trên mẫu vẫn có thể cao hơn population ngay cả sau khi tái cân theo class. Cần biết **inclusion probabilities** hoặc thiết kế kiểm định riêng.

Nếu QA bỏ qua tất cả hồ sơ ban đêm hoặc hồ sơ không có log, không thể tự giả định lỗi của họ bằng nhóm được kiểm. Phải báo **coverage**, xác minh tính ngẫu nhiên trong strata hoặc thiết kế mẫu bổ sung.

### 17.3. Detection quality cũng là chất lượng

Một đội QA có thể phát hiện ít lỗi không phải vì upstream làm tốt, mà vì:

- Rule kiểm tra không bao phủ lỗi quan trọng.
- Reviewer thiếu đào tạo.
- Reviewer bị áp lực năng suất.
- Đề bài thiếu “gold standard”.
- Lỗi phát hiện sau bàn giao chưa được nối.

Nên kiểm tra **inter-rater agreement**, **gold-standard recall/precision** khi có nhãn độc lập, audit blind, critical defect escapes và drift của rubric. Nếu khác đội QA hoặc policy, **D/N giữa các team không hoàn toàn so được**.

### 17.4. Ghi rõ uncertainty của audit

Nếu QA chỉ kiểm 80/800, ước lượng 5% có sai số mẫu; số lỗi thật trong 800 units **không biết chính xác**. Báo sample size, sampling frame, probability weights, standard errors và hạn chế, không làm tròn rate rồi áp cho từng cá nhân.

## 18. Độ bất định và kiểm soát quá trình: đừng đánh giá bằng chênh 0,4 pp đơn lẻ

### 18.1. Chênh tỷ lệ gộp và khoảng tin cậy minh họa

Quan sát:

\[
\hat p_A=41/500=0{,}082,\quad
\hat p_B=39/500=0{,}078.
\]

Chênh A−B:

\[
\hat\Delta=0{,}004=+0{,}4\text{ pp}.
\]

Nếu **giả định mô hình Bernoulli độc lập** cho từng work unit, SE dạng plug-in:

\[
SE_{\Delta}\approx
\sqrt{
\frac{0{,}082(0{,}918)}{500}
+\frac{0{,}078(0{,}922)}{500}
}
\approx\boxed{0{,}01716}.
\]

Wald 95% gần đúng:

\[
0{,}004\pm1{,}96(0{,}01716)
\approx\boxed{[-0{,}0296,\ 0{,}0376]}.
\]

Tức **−2,96 đến +3,76 điểm phần trăm**. Khoảng chứa 0. Trong mô hình độc lập đơn giản này, chênh gộp **không đủ bằng chứng** để khẳng định hai đội khác nhau.

**Nhưng dữ liệu thực có clustering theo batch, ca, nhân viên và loại hồ sơ**; phương sai đơn giản có thể đánh giá thấp độ bất định. Thêm nữa, team assignment không ngẫu nhiên. CI mô tả chênh quan sát, **không phải CI của tác động nhân quả**.

### 18.2. Khoảng minh họa cho chênh standardized 50/50

Với q=(0,5;0,5), giả định independent within-class Bernoulli và target weights cố định:

\[
Var(\hat p_c^{std})\approx
\sum_s q_s^2\frac{\hat p_{cs}(1-\hat p_{cs})}{n_{cs}}.
\]

Trong ví dụ:

\[
Var_A^{std}
=0{,}25\left(\frac{0{,}04(0{,}96)}{150}
+\frac{0{,}10(0{,}90)}{350}\right)
\approx\boxed{0{,}00012829}.
\]

\[
Var_B^{std}
=0{,}25\left(\frac{0{,}06(0{,}94)}{350}
+\frac{0{,}12(0{,}88)}{150}\right)
\approx\boxed{0{,}00021629}.
\]

\[
SE_{A-B}^{std}
\approx\sqrt{0{,}00012829+0{,}00021629}
\approx\boxed{0{,}01856}.
\]

Với chênh standardized \(0{,}07-0{,}09=-0{,}02\):

\[
CI_{95\%}\approx
-0{,}02\pm1{,}96(0{,}01856)
\approx\boxed{[-0{,}0564,\ +0{,}0164]}.
\]

Nó cũng **chứa 0**. Điểm ước lượng A tốt hơn sau mix adjustment, nhưng dữ liệu mô phỏng không đủ để kết luận A chắc chắn có chất lượng tốt hơn theo một chuẩn thống kê đã định.

### 18.3. Python: tính hai khoảng đơn giản

~~~python
import numpy as np

p_a = by_team.loc["A","defect_rate"]
p_b = by_team.loc["B","defect_rate"]

se_observed = np.sqrt(
    p_a*(1-p_a)/500 +
    p_b*(1-p_b)/500
)
delta_observed = p_a-p_b
ci_observed = (
    delta_observed-1.96*se_observed,
    delta_observed+1.96*se_observed
)

var_std_a = (
    (q**2)*rates["A"]*(1-rates["A"])
    / unit_matrix["A"]
).sum()
var_std_b = (
    (q**2)*rates["B"]*(1-rates["B"])
    / unit_matrix["B"]
).sum()

se_std = np.sqrt(var_std_a+var_std_b)
delta_std = (
    standardized_defect["A"]-standardized_defect["B"]
)
ci_std = (
    delta_std-1.96*se_std,
    delta_std+1.96*se_std
)

assert np.isclose(delta_observed,0.004)
assert np.isclose(delta_std,-0.02)
assert ci_observed[0]<0<ci_observed[1]
assert ci_std[0]<0<ci_std[1]

print("Observed gap CI:",ci_observed)
print("Standardized gap CI:",ci_std)
~~~

**Cảnh báo thực hành:** với rare defects, small cells và nhiều sự phụ thuộc, nên dùng Wilson/score intervals, cluster-aware/bootstrap methods hoặc mô hình phù hợp; không dùng công thức Wald ngây thơ cho mọi KPI.

### 18.4. Theo dõi theo thời gian và control charts

Nếu có nhiều ngày/tuần ổn định, defect proportion `p-chart` có thể dùng để phân biệt **common-cause** với tín hiệu bất thường. Với mẫu số ngày \(n_t\), dưới giả định Bernoulli tương đồng:

\[
\text{UCL}_t\approx
\bar p+3\sqrt{\frac{\bar p(1-\bar p)}{n_t}},
\]

\[
\text{LCL}_t\approx
\max\left(0,\bar p-3\sqrt{
\frac{\bar p(1-\bar p)}{n_t}}\right).
\]

Nhưng:

- **Chỉ hai ngày** của ví dụ là không đủ thiết lập baseline control chart đáng tin.
- **Work mix khác nhau** khiến p-chart gộp báo động giả.
- Defects có thể clustered theo nhân viên, batch hoặc hệ thống.
- Nếu QA policy đổi, baseline cũ không còn tương đồng.

Nên dùng control charts sau khi đã đủ dữ liệu theo thời gian, loại việc và quy tắc QA ổn định; cân nhắc **risk-adjusted control charts** khi mix biến động.

## 19. Phân tích nút thắt, chất lượng theo loại lỗi và năng lực vận hành

### 19.1. Đừng dừng ở team average

Một bản chẩn đoán hữu ích đi theo thứ tự:

1. **Volume và mix:** team nào nhận bao nhiêu Simple/Complex; phân bổ bởi lịch/khả năng hay ngẫu nhiên?
2. **First-pass quality:** defect counts và rates theo class, ca, loại lỗi.
3. **Rework:** recovery, số lần sửa, thời gian, rework effort/cost.
4. **Final disposition:** accepted/rejected, pending, severity và escaped incidents.
5. **SLA:** first handoff và final accepted by deadline, tránh trộn.
6. **Labor/capacity:** direct, available và scheduled hours.
7. **Queue:** arrivals, WIP, throughput, age và elapsed lead time.
8. **Outcome khách hàng:** complaints, refunds, trust/retention nếu liên quan.
9. **Khả năng cải tiến:** công đoạn, owner, chính sách và phạm vi can thiệp.
10. **Tính bất định:** sample size, dependencies, time trend và data completeness.

Nếu chỉ thấy A có observed gross productivity thấp hơn B, hành động có thể là **xem lại phân tuyến Complex**, tài liệu hướng dẫn, hệ thống trợ giúp hoặc nhu cầu chuyên gia, không phải mặc định “đội A làm việc chậm”.

### 19.2. Pareto of defect reasons

Trong production, có thể nhóm defect observations theo:

- Thiếu bằng chứng xác minh.
- Sai số tiền hoặc mã giao dịch.
- Thiếu trường bắt buộc.
- Sai mapping tài khoản/hợp đồng.
- Vi phạm thời hạn hoặc trình tự thao tác.
- Lỗi hệ thống tự động.

**Bộ số chính không có defect reasons.** Muốn vẽ Pareto, cần event log thật hoặc một tình huống giả lập mới được đánh dấu riêng. Không tự phân bổ 80 lỗi theo tỷ trọng phỏng đoán.

Một Pareto chart hữu ích khi reason codes **mutually exclusive ở mức primary reason** hoặc nếu nhiều reason/record, phải công bố mẫu số là **defect observations** chứ không phải **defective units**.

### 19.3. Rework giúp cứu quality nhưng có chi phí cơ hội

Trong bảng có **70 recovered after rework**, song không có số rework person-hours tách riêng. Nếu một sáng kiến tự động hóa làm first-pass defect giảm nhưng tổng throughput cũng giảm vì kiểm tra quá lâu, cần đo:

- Accepted units/person-hour.
- Defects critical và escaped.
- Rework person-hours.
- Final SLA.
- Customer impact.
- Chi phí hệ thống và training.

**Không tối ưu tỷ lệ defect đơn độc** nếu khiến tổng thời gian phục vụ, chậm hạn hoặc chi phí tăng vượt lợi ích.

### 19.4. Guardrail về an toàn và pháp lý

Một lỗi nhỏ về định dạng không tương đương một lỗi sai tài khoản người nhận tiền. Dù weighted average quality score tăng, một critical incident tăng có thể làm thử nghiệm **không đạt guardrail**. Các chỉ số trọng yếu cần xử lý như **hard constraints**, không được bù bằng nhiều đơn ít lỗi khác.

## 20. Từ quan sát đến thử nghiệm cải tiến vận hành

### 20.1. Vì sao không thể nói “đội A làm tốt hơn nên đổi toàn bộ công việc sang A”?

Trong mỗi class, defect rate A thấp hơn B, nhưng:

- Team assignment có thể do kỹ năng, lịch, độ ưu tiên và load.
- B xử lý Simple nhiều hơn, A xử lý Complex nhiều hơn.
- Case complexity nhãn chỉ là một yếu tố; trong Complex còn có nhiều mức khó.
- QA reviewers có thể khác nhau và áp chuẩn khác.
- Người làm và hệ thống có thể gặp learning effects/shift interference.
- Kết quả theo 2 batch days chưa phản ánh ổn định dài hạn.

Ngay cả sau standardization, chênh **−2 pp** không phải **causal effect** của việc chuyển hồ sơ từ B sang A.

### 20.2. Thiết kế cải tiến có đối chứng

Giả sử thử **checklist tự động** để giảm lỗi first pass:

1. Xác định treatment: checklist hiển thị trước first handoff.
2. Đơn vị phân bổ: work unit **nếu** người xử lý không học rồi áp dụng checklist cho mọi unit; nếu có spillover mạnh, dùng team/shift clusters, switchback hoặc rollout theo giai đoạn.
3. Chốt eligibility, complexity **pre-treatment**, QA rubric và follow-up đủ cho rework/final disposition.
4. Primary outcome: **first-pass defective rate** hoặc **quality-adjusted throughput**, chọn trước khi chạy.
5. Guardrails: accepted units/person-hour, final deadline compliance, critical defects, complaints và person-hours tăng thêm.
6. Randomization audit: balance complexity và risk; kiểm tra sample ratio mismatch nếu có random assignment.
7. Tính intention-to-treat trên **mọi work unit assigned**, không chỉ các unit thực sự dùng checklist hoặc accepted.
8. SE/CI theo **đơn vị randomization**; nếu random theo team cần cluster-aware inference.
9. Theo dõi nỗi lo **Goodhart/gaming**: checklist có thể làm reviewer nới chuẩn hoặc tạo thêm ghi chép giả.
10. Công bố tác động kinh doanh **kèm chi phí triển khai và rủi ro**.

### 20.3. Không điều kiện hóa vào post-treatment thành công

Nếu chỉ tính năng suất của **các units qua QA** sau khi áp checklist, mà checklist cũng làm thay đổi số units qua QA, bạn đã thay đổi population theo outcome.

Ví dụ hai arm có cùng 100 units eligible, treatment khiến ít units bị reject nhưng làm nhiều người phải rework hơn. Phân tích chỉ 90/95 accepted units sẽ không phản ánh đúng **intention-to-treat**. Cần giữ denominator **tất cả work units eligible được phân bổ**, theo dõi cả chất lượng và giờ công.

### 20.4. Cần đánh giá trade-off đa mục tiêu

Một cải tiến vận hành có thể:

- Giảm lỗi nhưng tăng lead time.
- Tăng throughput nhưng tăng lỗi bị khách phản ánh.
- Rút ngắn SLA nhưng kéo dài rework backlog.
- Giảm direct labor nhưng tăng software/outsourcing cost.
- Cải thiện first QA score nhưng làm QA bỏ sót critical defects.

Một khung tốt:

\[
\text{Decision utility}
=
\text{Incremental accepted value}
-
\text{Incremental processing/rework cost}
-
\text{Expected error losses},
\]

với **hard guardrails** cho an toàn/chất lượng. Những cost/outcomes này **chưa có đủ trong case 8 dòng**, nên chỉ là khung định nghĩa, không phải phép tính sẵn.

## 21. Dashboard vận hành: ba lớp và một bản ghi nhớ

### 21.1. Lớp khối lượng và nguồn lực

| KPI | A | B | Tổng |
| --- | ---: | ---: | ---: |
| Unique work units first handed off | **500** | **500** | **1.000** |
| Direct person-hours attributed | **170** | **130** | **300** |
| Gross units/person-hour | **2,94** | **3,85** | **3,33** |
| Complex work mix | **70%** | **30%** | **50%** |

### 21.2. Lớp chất lượng và kiểm tra lại

| KPI | A | B | Tổng |
| --- | ---: | ---: | ---: |
| First-pass defective units | **41** | **39** | **80** |
| Defective rate observed | **8,2%** | **7,8%** | **8,0%** |
| Defective rate standardized 50/50 | **7,0%** | **9,0%** | — |
| First-pass good units | **459** | **461** | **920** |
| Recovered after one rework | **36** | **34** | **70** |
| Final accepted units | **495** | **495** | **990** |
| Final acceptance rate | **99%** | **99%** | **99%** |
| Final accepted/person-hour | **2,91** | **3,81** | **3,30** |

### 21.3. Lớp SLA, rủi ro và giá trị

| KPI | A | B | Tổng |
| --- | ---: | ---: | ---: |
| First handoff on-time | **435** | **454** | **889** |
| First handoff on-time rate | **87,0%** | **90,8%** | **88,9%** |
| Rejected after one rework | **5** | **5** | **10** |
| Labor cost (triệu VND) | **34** | **26** | **60** |
| Labor cost per accepted unit | ≈**68.687 VND** | ≈**52.525 VND** | ≈**60.606 VND** |
| Final accepted by deadline | **Chưa đo** | **Chưa đo** | **Chưa đo** |
| Escaped defects/customer complaints | **Chưa đo** | **Chưa đo** | **Chưa đo** |

**Không điền 0 vào những dòng “Chưa đo”.** Không xác định không có nghĩa là không có lỗi.

### 21.4. Python: tách biểu đồ mix và defective rate

~~~python
import matplotlib.pyplot as plt
import numpy as np

# Chart 1: workload mix.
fig,ax=plt.subplots(figsize=(8,4.5))
mix = (
    unit_matrix.div(unit_matrix.sum(axis=0),axis=1)
    .T.loc[["A","B"],["Simple","Complex"]]
)
bottom = np.zeros(len(mix))

for work_class in ["Simple","Complex"]:
    values = mix[work_class].to_numpy()*100
    ax.bar(
        mix.index,values,bottom=bottom,label=work_class
    )
    bottom = bottom+values

ax.set_ylim(0,100)
ax.set(
    ylabel="Tỷ trọng unique units (%)",
    title="Work mix theo team — giả lập"
)
ax.legend()
fig.tight_layout()
plt.show()

# Chart 2: within-class defect rates.
fig,ax=plt.subplots(figsize=(8,4.5))
x=np.arange(len(classes))
width=.34

ax.bar(
    x-width/2,rates["A"].to_numpy()*100,
    width,label="A"
)
ax.bar(
    x+width/2,rates["B"].to_numpy()*100,
    width,label="B"
)

ax.set_xticks(x)
ax.set_xticklabels(classes)
ax.set(
    ylabel="First-pass defective units (%)",
    title="Defective rate trong cùng complexity class"
)
ax.legend()
fig.tight_layout()
plt.show()
~~~

Dùng **hai biểu đồ riêng** tránh việc một cột tổng gộp che logic Simpson. Nên gắn **n units và n failed** cho các rates, và bổ sung khoảng bất định khi dùng để ra quyết định.

### 21.5. Mẫu tóm tắt cho người quản lý

> “Trong hai batch days giả lập, mỗi đội xử lý 500 work units; A sử dụng 170 và B 130 person-hours quy thuộc toàn bộ vòng xử lý. Observed first-pass defective rate của A là 8,2% so với B 7,8%, nhưng A nhận 70% Complex còn B 30% Complex. Trong từng complexity class A có tỷ lệ lỗi thấp hơn B 2 pp, nên nếu dùng target mix 50/50, standardized rates là 7% và 9%. Kết quả phân rã chênh A−B là −2 pp trong class và +2,4 pp do mix, cộng +0,4 pp observed. Hai đội accepted 495 units mỗi đội sau rework và có first-handoff SLA 87% so với 90,8%, nhưng chưa có dữ liệu final accepted by deadline hay escaped defects. Khoảng bất định xấp xỉ cho chênh rates đều chứa 0; chỉ hai ngày và không random assignment nên chưa có kết luận causal. Trước khi chuyển workload, nên kiểm tra cách phân loại Complexity, QA rubric, rework effort và thử cải tiến có đối chứng cùng quality/capacity guardrails.”

## 22. Checklist QA và quy trình điều tra trước khi ra quyết định

| Kiểm tra | Sai nếu thiếu | Quy tắc |
| --- | --- | --- |
| **Unique work_unit_id** | Một unit có nhiều attempts thành nhiều outputs | Count distinct unit |
| **First QA outcome** | Đếm tất cả QA attempts làm defect inflated | Chốt first check/version |
| **Rework count** | Sửa nhiều lần bị xem như nhiều units | Rework episode grain riêng |
| **Final disposition** | Pending bị coi rejected hoặc accepted | Mature cutoff, status riêng |
| **Direct labor ledger** | Nhân hours khi join defects | Preaggregate hours per unit |
| **Clock vs person-hour** | Productivity không cùng mẫu số | Person-hours và utilization riêng |
| **Role/time allocation** | Team có giờ training bị coi kém | Cost scope, paid/available/direct |
| **Work complexity** | Nhãn hậu kết quả thành confounder | Pre-assigned complexity |
| **SLA deadline** | Deadline bị thay sau outcome | Frozen SLA version |
| **First vs final SLA** | On-time but defective bị gọi success | Distinct timestamps |
| **Escaped defects** | Không thấy complaint thành chất lượng 100% | Follow-up window/coverage |
| **Severity** | Lỗi critical bị che bởi nhiều lỗi nhỏ | Critical guardrails riêng |
| **QA sampling design** | Risk-weighted audits thành “population error” | Inclusion weights/strata |
| **Review policy differences** | Team bị đo bằng chuẩn khác | QA rubric/version |
| **Late event ingestion** | Snapshot quá khứ thay đổi | Event-time vs knowledge-time |
| **Status duplicates/retries** | Đếm work units và time sai | Dedup event ID, lineage |
| **Reopens/reversals** | Final outcome không terminal | Define lifecycle |
| **Average of ratios** | Không bằng ratio of totals | Sum counts/hours trước |
| **Missing labor hours** | Productivity tăng giả | Missingness check, block report |
| **Zero hours** | Vô hạn units/hour | Investigate denominator |
| **Zero defects** | Recovery chia cho 0 | NULL/NA, n report |
| **Change of work mix** | Simpson's paradox | Within-class & standardized |
| **Tiny cells** | Noise đảo ranking | n, CI, minimum reporting |
| **Selected completed units** | Survival/selection bias | Full eligible cohort |
| **Backlog boundary** | WIP và QA rejects bị cộng nhầm | System definition & flow ledger |
| **Daily time horizon** | Cohort 2 ngày bị so 1 tháng | Common period/maturity |
| **Customer/financial cost** | Good throughput không bằng profit | SLA/value/cost integration |
| **Team causal claim** | Assignment confounding | Design experiment/quasi-design |
| **Gaming metrics** | Đẩy việc, nới QA để đẹp số | Independent audit & guardrails |

### 22.1. Python assertions cuối

~~~python
assert len(df)==8
assert df[["team","batch_day","work_class"]].duplicated().sum()==0
assert df["units"].sum()==1000
assert df["first_failed"].sum()==80
assert df["recovered"].sum()==70
assert df["unresolved"].sum()==10
assert df["first_good"].sum()==920
assert df["final_accepted"].sum()==990
assert df["first_on_time"].sum()==889
assert np.isclose(df["direct_person_hours"].sum(),300)

assert (df["final_accepted"]+df["unresolved"]==df["units"]).all()
assert np.isclose(by_team.loc["A","defect_rate"],.082)
assert np.isclose(by_team.loc["B","defect_rate"],.078)
assert np.isclose(standardized_defect["A"],.07)
assert np.isclose(standardized_defect["B"],.09)

assert np.isclose(within_component,-.02)
assert np.isclose(mix_component,.024)
assert np.isclose(within_component+mix_component,.004)

assert np.isclose(
    std_gross_productivity["A"],
    std_gross_productivity["B"]
)
assert np.isclose(
    std_gross_productivity["A"],500/150
)

assert np.isclose(
    by_team["final_accepted"].sum(),
    990
)

print("OPERATIONS_QUALITY_READINESS=PASS")
~~~

Đây là **technical readback/consistency** của một case mô phỏng, chưa kiểm toán hay thử toàn bộ QA học thuật. Không chạy các script QA của bước tiếp theo khi chỉ được giao soạn một bài Markdown.

### 22.2. Quy trình 8 bước

1. **Chốt quyết định:** cải thiện accuracy, tăng capacity, đáp SLA hay tối ưu chi phí?
2. **Định nghĩa entity, population, cutoff:** unique unit, stage first/final và đủ follow-up.
3. **Khóa metric contract:** numerator/denominator, labor scope, SLA deadline và unit.
4. **Kiểm tra nguồn:** IDs, event timestamps, dedup, QA coverage, labor completeness.
5. **Đối soát:** \(N=firstGood+D\), \(G^{final}+U=N\), costs/hours đúng grain.
6. **Phân tích mix và uncertainty:** theo class, standardized, decomposition, đủ n.
7. **Kiểm tra trade-offs:** rework, final SLA, backlog, errors escaped, costs.
8. **Thử nghiệm/giám sát thay đổi:** chủ động guardrails, causal design và re-measure.

## 23. Bài tập thực hành

**Bài 1–18, 21–22, 24** sử dụng dữ liệu chính **8 batch rows, 1.000 work units**. **Bài 19–20** dùng các tình huống **độc lập** đã nêu; không cộng những số trong các bài đó vào dữ liệu A/B chính. **Bài 23** là bài thiết kế quyết định.

### Bài 1 — Grain dữ liệu

Một work unit bị fail first QA, rework một lần rồi được accepted. Nên đếm bao nhiêu unique units, bao nhiêu attempts xử lý, và bao nhiêu accepted output? Giải thích tại sao `COUNT(*)` sau join events có thể sai.

### Bài 2 — Đối soát total

Từ bảng 8 dòng, hãy tổng hợp \(N,D,R,U,T,H\) cho A, B và toàn bộ; xác minh \(N-D+R\) và \(N-U\) đều bằng final accepted.

### Bài 3 — Tỷ lệ lỗi gộp

Tính defective rate lần đầu của A, B và tổng. Nếu chỉ nhìn aggregate, ai thấp hơn và chênh bao nhiêu pp?

### Bài 4 — FPY và final yield

Tính FPY, rework recovery và final yield trên toàn bộ; vì sao final yield 99% không chứng minh first-pass process tốt?

### Bài 5 — Năng suất gross

Tính unique work units/person-hour của A, B và tổng. Vì sao không thể kết luận một đội “giỏi hơn” chỉ từ chỉ số gộp?

### Bài 6 — Good productivity

Tính first-pass good units/person-hour và final accepted units/person-hour theo A/B. Nêu điều kiện cần về cost scope của giờ công.

### Bài 7 — Work mix

Tính % Simple/Complex trong A và B. Tại sao mix khác làm tỷ lệ lỗi và productivity gộp không so sánh trực tiếp được?

### Bài 8 — Tỷ lệ lỗi trong từng class

Tính defective rates A/B riêng Simple/Complex và chênh A−B. Xác nhận có Simpson's paradox khi gộp.

### Bài 9 — Chuẩn hóa defective rate

Dùng target 50% Simple, 50% Complex cho cả A/B, tính standardized defect rates và chênh.

### Bài 10 — Phân rã Kitagawa

Tính within-class component, work-mix component và observed aggregate gap. Kiểm tra tổng đại số.

### Bài 11 — Standardized productivity

Trong target 500 units (250 Simple, 250 Complex), Simple đạt 5 units/h, Complex 2,5 units/h. Tính hours cần và gross productivity. Vì sao không lấy trung bình (5+2,5)/2?

### Bài 12 — Good productivity target 50/50

Dùng final acceptance A Simple 150/150, A Complex 345/350; B Simple 348/350, B Complex 147/150. Tính expected accepted units và accepted units/hour trong target 500 units mỗi đội.

### Bài 13 — SLA first handoff

Tính first on-time rate A, B và tổng. So với ngưỡng SLA giả định 90%; ai đạt?

### Bài 14 — Quality AND timeliness

Tổng 889 first on-time, 990 final accepted, 1.000 original. Tìm lower/upper bound của số vừa on-time first handoff vừa final accepted. Có suy được số final accepted by deadline không?

### Bài 15 — Rework và attempts

Có 80 failed units, mỗi unit rework một lần và 70 phục hồi. Số processing attempts nếu đếm first attempt + rework là bao nhiêu? Số final accepted là bao nhiêu? Hai số khác nhau vì sao?

### Bài 16 — Chi phí direct labor

Hourly labor 0,2 triệu VND/person-hour. Tính tổng labor cost, cost A/B và labor cost/accepted unit. Có suy cost rework riêng từ dữ liệu không?

### Bài 17 — Tại sao lead time chưa tính được?

Từ bảng 8 batch, có thể tính mean lead time từ lúc nhận đến final disposition không? Nêu ba timestamps cần và cách xử lý units chưa hoàn tất.

### Bài 18 — Python/SQL/R end-to-end

Chạy các ví dụ code. Đối soát các tổng, observed/standardized defective rates, decomposition, hours/unit và final accepted.

### Bài 19 — WIP (tình huống độc lập)

Một hàng chờ có WIP đầu 60, arrivals 1.050, departures 1.000. Tính WIP cuối. Có thể từ đó suy mean lead time bằng Little's law không?

### Bài 20 — Audit sample bias (tình huống độc lập)

Population 800 Simple/200 Complex, audit 80 Simple có 4 defective, 60 Complex có 9 defective. Tính raw audit rate và population-weighted rate với giả định random sampling trong class. Vì sao khác?

### Bài 21 — Độ bất định

Ước lượng SE và CI Wald 95% xấp xỉ cho chênh aggregate defect rate A−B = +0,4 pp theo Bernoulli độc lập. Khoảng có chứa 0 không? Nêu hai lý do CI có thể chưa đáng tin khi triển khai thật.

### Bài 22 — Thiếu dữ liệu

Nếu chỉ có `first_on_time` total và `final_accepted` total, một dashboard ghi “good and on time = 88,9%” có hợp lệ không? Cần thêm dữ liệu gì?

### Bài 23 — Thiết kế cải tiến có kiểm chứng

Một operations manager yêu cầu chuyển tất cả Complex units của B sang A vì A có lower within-class defect rate. Nêu ít nhất **sáu điều kiện** cần xác minh, bao gồm capacity, uncertainty, SLA, chất lượng downstream và thiết kế có đối chứng nếu muốn đo tác động.

### Bài 24 — Bản ghi nhớ lãnh đạo

Viết 7–9 câu trình bày throughput, FPY/final yield, Simpson's paradox, SLA, chi phí và giới hạn của số liệu. Kết bằng hướng điều tra hoặc thử nghiệm, không tuyên bố team nào “tốt hơn” theo nhân quả.

### Gợi ý tự đối chiếu

1. **Bài 1:** **1 unique work unit**, **2 processing attempts** (first+rework) và **1 final accepted output**. Join đơn vị với nhiều attempts/defect/labor rows có thể nhân counts/costs.
2. **Bài 2:** A \(N500,D41,R36,U5,T435,H170\), final accepted \(500−41+36=495\); B \(500,39,34,5,454,130\), final accepted 495; tổng \(1000,80,70,10,889,300\), accepted **990**.
3. **Bài 3:** A \(41/500=\mathbf{8,2\%}\), B \(39/500=\mathbf{7,8\%}\), tổng \(80/1000=\mathbf{8\%}\). B thấp hơn **0,4 pp** khi gộp.
4. **Bài 4:** FPY \(920/1000=\mathbf{92\%}\), rework recovery \(70/80=\mathbf{87,5\%}\), final yield \(990/1000=\mathbf{99\%}\); số accepted cuối đã được cứu bằng 70 reworks nên che workload và lỗi first pass.
5. **Bài 5:** Gross productivity A \(500/170≈\mathbf{2,94}\), B \(500/130≈\mathbf{3,85}\), tổng \(1000/300≈\mathbf{3,33}\) units/person-hour. A nhận **70% Complex**, B 30%.
6. **Bài 6:** FP-good productivity A \(459/170=\mathbf{2,70}\), B \(461/130≈\mathbf{3,55}\). Final good A \(495/170≈\mathbf{2,91}\), B \(495/130≈\mathbf{3,81}\); labor denominator phải cùng scope và bao gồm rework theo giả định.
7. **Bài 7:** A Simple/Complex **30%/70%**, B **70%/30%**. Việc Complex có defect rate cao hơn và throughput thấp hơn.
8. **Bài 8:** Simple A **6/150=4%**, B **21/350=6%**; Complex A **35/350=10%**, B **18/150=12%**. A thấp hơn **2 pp trong cả hai class**, nhưng observed tổng A8,2>B7,8.
9. **Bài 9:** Mix 50/50: A \(.5×4\%+.5×10\%=\mathbf{7\%}\), B \(.5×6\%+.5×12\%=\mathbf{9\%}\). Chênh A−B **−2 pp**.
10. **Bài 10:** Within-class **−2 pp**, mix **+2,4 pp**, tổng **+0,4 pp**, khớp \(8,2−7,8=+0,4\).
11. **Bài 11:** 250 Simple/5=**50 giờ**, 250 Complex/2,5=**100 giờ**, tổng **150 giờ**, productivity **500/150=3,333 units/person-hour**. 3,75 sai vì target weighted by units, cần average hours/unit rồi nghịch đảo.
12. **Bài 12:** Target A expected accepted \(250+250×345/350=\mathbf{496,43}\), B \(250×348/350+250×147/150=\mathbf{493,57}\). Hours mỗi bên 150; accepted units/h lần lượt **≈3,31** và **≈3,29**, chỉ là scenario expectation.
13. **Bài 13:** A \(435/500=\mathbf{87\%}\), B \(454/500=\mathbf{90,8\%}\), tổng \(889/1000=\mathbf{88,9\%}\). Với ngưỡng giả định 90%, **B đạt**, A/tổng dưới.
14. **Bài 14:** Giao nhau first on-time AND final accepted nằm trong **[879,889] units** từ Fréchet bounds. **Final accepted by deadline không suy ra** nếu thiếu thời điểm final accepted.
15. **Bài 15:** 1.000 first attempts+80 rework attempts=**1.080 attempts**; final accepted chỉ **990 original units**. Lần thao tác không phải unit mới.
16. **Bài 16:** Labor total \(300×.2=\mathbf{60}\) triệu; A **34** và B **26** triệu. Cost/final accepted A \(34/495≈\mathbf{68.687}\) VND, B \(26/495≈\mathbf{52.525}\) VND, tổng \(60/990≈\mathbf{60.606}\) VND. Không có rework-specific person-hours nên **không thể tính rework cost riêng**.
17. **Bài 17:** **Không**, bảng không có timestamp theo work unit. Cần `arrived_at`, `started_at`, `final_disposition_at` (và QA/rework times nếu phân tích chi tiết). Units chưa hoàn tất là right-censored/ongoing; không coi lead time bằng age hiện tại.
18. **Bài 18:** Total 1000/80/70/10/990/300; A/B observed defect8,2%/7,8%, standardized7%/9%, Kitagawa −2/+2,4/+0,4 pp; class productivity5/2,5 units/h mỗi team; gross standardized3,333.
19. **Bài 19:** WIP cuối \(60+1050−1000=\mathbf{110}\), tăng 50. Không suy lead time từ **WIP cuối** và departures một kỳ khi chưa có average WIP, rate/period và giả định ổn định.
20. **Bài 20:** Raw audit \(13/140≈\mathbf{9,29\%}\). Within Simple5%, Complex15%; population-weighted \(0,8×5\%+0,2×15\%=\mathbf{7\%}\). Complex bị oversampled, raw audit không đại diện population mix.
21. **Bài 21:** SE \(\sqrt{.082×.918/500+.078×.922/500}\approx\mathbf{0,01716}\); 95% CI cho A−B \(\mathbf{[-0,0296;0,0376]}\), chứa 0. Cluster theo batch/staff, selection work mix và detection/QA khác nhau khiến mô hình độc lập/causal interpretation không chắc.
22. **Bài 22:** **Không hợp lệ** nếu báo chính xác 88,9% good and on-time; chỉ biết giao nhau **879–889 units** và first on-time khác final-accepted-on-time. Cần work_unit_id, deadline, first_handoff_at, final_status, final_accepted_at, QA dates.
23. **Bài 23:** Kiểm tra complexity pre-treatment và within-class difficulty; cỡ mẫu/uncertainty; capacity/available hours A và overtime; SLA/rework/backlog khi chuyển; QA rubric và escaped defects; chi phí và customer impact; legal/critical guardrails; thử phân tuyến nhỏ có đối chứng hoặc cluster randomization/switchback nếu spillover; measure all assigned units ITT. Không chuyển toàn workload chỉ từ mô tả.
24. **Bài 24:** Mẫu: “Trong hai batch days giả lập, mỗi đội xử lý 500 work units nhưng A tiêu tốn 170 giờ công và B 130. Observed gross productivity A/B lần lượt là **2,94/3,85 units/person-hour**, song A nhận 70% Complex còn B 30%. First-pass defect rates gộp là **8,2%/7,8%**, nhưng trong cả Simple và Complex A thấp hơn B 2 pp. Với target 50/50, standardized defect rates là **7%/9%**, và chênh tổng A−B được phân rã thành −2 pp within-class +2,4 pp mix =+0,4 pp. Hai đội cùng accepted cuối 495 units, trong khi FPY chung chỉ 92% và 70 units phải phục hồi bằng rework. SLA first handoff của A là 87%, B là 90,8%, nhưng chưa đo final accepted by deadline hay escaped defects. Tổng direct labor cost giả định 60 triệu VND và accepted units 990, không thể suy chi phí rework riêng. Vì có chênh work mix, uncertainty và assignment không ngẫu nhiên, nên cần đối soát QA, timestamp, capacity và thử cải tiến có guardrails trước khi kết luận nhân quả.”

## 24. Kết luận

**Đánh giá năng suất, tỷ lệ lỗi và chất lượng đầu ra phải bắt đầu bằng grain công việc, mẫu số và điểm đo chất lượng.** Trong tình huống DATA_ANALYTICS giả lập, 1.000 unique work units cần 300 person-hours; 80 units fail first QA, 70 được cứu qua rework, 990 final accepted. FPY là **92%**, final acceptance yield **99%** và first handoff đúng hạn **88,9%** — ba câu hỏi khác nhau; chưa có dữ liệu về **final accepted by deadline** hoặc escaped defects nên không được tự coi các KPI này bằng kết quả đã biết.

Đội A có observed defective rate **8,2%** và B **7,8%**, nhưng A nhận **70% Complex** so với B **30%**. Trong từng class A thấp hơn 2 pp; chuẩn hóa target mix 50/50 cho ra A **7%**, B **9%**, với decomposition chênh tổng **−2 pp within-class +2,4 pp work-mix = +0,4 pp**. Chênh gross productivity A **2,94** so với B **3,85 units/person-hour** cũng được giải thích bởi mix trong dữ liệu, vì hai đội đều đạt **5 units/hour Simple** và **2,5 units/hour Complex**; standardized productivity mỗi đội đều **3,33 units/hour**.

Một quy trình phân tích tốt là **đọc số đếm gốc, đối soát first/final outcomes, tính productivity đúng person-hours, tách lỗi first QA khỏi chất lượng sau rework, xem mix và bất định, theo dõi SLA/backlog/khách hàng, rồi kiểm chứng thay đổi bằng thiết kế phù hợp**. Không đánh giá nhân viên hay điều chuyển toàn bộ công việc từ một bảng trung bình chưa kiểm soát độ phức tạp và tính đầy đủ dữ liệu. Đó là cách biến số vận hành thành **khuyến nghị kinh doanh có căn cứ**.
