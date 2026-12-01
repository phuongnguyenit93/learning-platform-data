# Diễn tập chỉ huy, ghi chép và truyền thông sự cố

Một incident có thể được xử lý đúng về kỹ thuật nhưng vẫn gây hỗn loạn nếu không ai nắm quyền điều phối, các quyết định không được ghi lại, hoặc những nhóm liên quan nhận thông tin mâu thuẫn. Ngược lại, một nhóm có thể họp liên tục và gửi nhiều thông báo nhưng vẫn không biết ai đang chịu trách nhiệm, tác động nào đã được xác minh và bước tiếp theo là gì. Diễn tập giúp đội ứng cứu luyện cách phối hợp trong điều kiện thiếu thông tin, áp lực thời gian và nhiều luồng công việc song song.

Bài thuộc chương **Diễn tập và đào tạo** của module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn thiết kế, điều hành và đánh giá các buổi diễn tập tập trung vào ba năng lực liên kết: chỉ huy incident, ghi chép có thể truy vết và truyền thông đúng audience. Nội dung bao gồm mục tiêu/capability, tabletop và functional exercise, vai trò Incident Command, vai trò controller/observer, scenario injects, timeline/decision/action logs, cadence cập nhật, đánh giá, hotwash, after-action report và theo dõi corrective actions.

> **Nguyên tắc:** Diễn tập phải tạo môi trường an toàn để luyện quyết định và phối hợp. Người tham gia cần biết đây là exercise, ranh giới với production, cách dừng bài và nơi ghi nhận sự cố thật nếu có. Đánh giá dựa trên hành vi và bằng chứng quan sát được, không biến bài tập thành cuộc thi tìm người mắc lỗi.

Các vai trò, mốc thời gian, severity và tình huống trong bài là ví dụ đào tạo. Tổ chức cần điều chỉnh theo incident policy, service ownership, escalation path và yêu cầu truyền thông hiện hành. Một exercise không chứng minh hệ thống production đã an toàn; nó chỉ cung cấp bằng chứng về năng lực và những khoảng trống được quan sát trong phạm vi bài tập.

## 1. Mục tiêu của diễn tập

Một buổi diễn tập tốt phải có mục tiêu cụ thể, quan sát được và liên quan đến năng lực ứng cứu thực tế. Ví dụ mục tiêu:

- Thành lập Incident Command và xác định người có quyền điều phối trong thời gian mục tiêu;
- Phân biệt Incident Commander, technical lead, scribe và communications lead;
- Thiết lập nhịp cập nhật và giữ một bức tranh tình hình thống nhất;
- Ghi lại timeline, decision log và action log đủ thông tin để bàn giao;
- Phân biệt fact, estimate, hypothesis và unknown;
- Chọn audience và mức chi tiết phù hợp cho responders, leadership và support;
- Escalate đúng khi severity, data risk hoặc blast radius thay đổi;
- Thực hiện handoff giữa ca trực mà không mất owner hoặc quyết định;
- Nhận diện khi cần pause/stop và bảo đảm safety boundary của exercise.

Tránh mục tiêu chung như “cải thiện teamwork”. Chuyển nó thành hành vi có thể quan sát: “scribe ghi decision trong vòng hai phút sau khi IC xác nhận và có owner, rationale, timestamp”.

## 2. Chọn loại diễn tập phù hợp

| Loại exercise | Cách thực hiện | Năng lực chính | Mức độ chuẩn bị |
|---|---|---|---|
| **Tabletop** | Nhóm thảo luận phản ứng trước scenario và inject | Vai trò, quyết định, escalation, truyền thông | Thấp đến vừa |
| **Walkthrough** | Đi qua runbook và các decision gate theo từng bước | Khả năng tìm và hiểu hướng dẫn | Vừa |
| **Functional exercise** | Dùng công cụ/môi trường thử nghiệm để thực hiện quy trình | Bridge, paging, incident tooling, logs | Vừa đến cao |
| **Simulation** | Mô phỏng nhiều luồng kỹ thuật và nghiệp vụ với controller | Phối hợp liên nhóm, decision-making | Cao |
| **Full-scale exercise** | Nhiều đội và hệ thống tham gia trong phạm vi được phê duyệt | End-to-end response | Rất cao |

Bắt đầu với tabletop để thống nhất vai trò và kịch bản. Chỉ chuyển sang functional/full-scale khi có mục tiêu, sandbox, safety controller, quyền truy cập và kế hoạch dừng rõ ràng.

## 3. Phạm vi và ranh giới an toàn

Trước khi diễn tập, xác định:

- Exercise có dùng dữ liệu giả, dữ liệu đã ẩn danh hay sandbox;
- Có gửi page, email, SMS hoặc thông báo thật không;
- Có thao tác production nào bị cấm tuyệt đối;
- Tài khoản, channel, bridge và dashboard nào chỉ dành cho exercise;
- Cách đánh dấu nội dung giả lập;
- Cách dừng bài và xử lý khi incident thật xuất hiện;
- Ai là Exercise Controller và Safety Controller;
- Cách lưu trữ, chia sẻ và xóa artefact sau bài tập.

Mọi inject, status update và decision giả lập nên có nhãn rõ, ví dụ `EXERCISE ONLY — SIMULATED DATA`. Không gửi thông tin giả vào customer channel hoặc public status page. Không thực hiện mutation production chỉ để làm cho bài diễn tập “thật hơn”.

### 3.1. Stop phrase

Thống nhất một stop phrase dễ nhận biết, ví dụ `DỪNG EXERCISE — REAL INCIDENT`. Khi bất kỳ ai dùng stop phrase:

1. Controller dừng inject và mọi thao tác mô phỏng;
2. Người phát hiện nêu ngắn gọn lý do và tín hiệu thật;
3. Safety Controller xác định cần kích hoạt quy trình incident thật hay không;
4. Các hoạt động exercise được đóng băng và ghi nhận thời điểm;
5. Không tiếp tục bài tập cho tới khi người có thẩm quyền xác nhận an toàn.

## 4. Thiết kế mục tiêu và tiêu chí thành công

Mỗi objective nên có bốn thành phần:

1. **Capability:** năng lực cần kiểm tra;
2. **Observable behavior:** hành vi người tham gia phải thể hiện;
3. **Evidence:** artefact hoặc observation dùng để đánh giá;
4. **Success criteria:** mức đạt được xác định trước.

Ví dụ:

| Capability | Hành vi quan sát | Evidence | Tiêu chí minh họa |
|---|---|---|---|
| Incident command | IC được chỉ định, nêu role và mục tiêu | Command declaration | Trong 5 phút |
| Scribing | Timeline và decision được cập nhật | Incident log | Decision có owner/reason/time |
| Communication | Gửi update đúng audience | Bản nháp status | Có impact, known/unknown, next update |
| Escalation | Chuyển cấp khi data risk tăng | Escalation record | Đúng role, không chậm hơn policy |
| Handoff | Người nhận nhắc lại risk/action | Handoff note | Không còn action vô chủ |

Các con số là ví dụ. Chọn tiêu chí dựa trên response policy và baseline, không đặt ngưỡng tùy ý để tạo cảm giác đạt.

## 5. Vai trò trong exercise

Tách vai trò người tham gia khỏi vai trò điều hành bài tập.

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Điều phối response, đặt mục tiêu, phân công, quyết định escalation |
| **Operations/Technical Lead** | Điều tra, đề xuất và triển khai mitigation trong phạm vi bài |
| **Planning/Service Lead** | Tổng hợp tình hình, dependency, kế hoạch và checkpoint |
| **Scribe** | Ghi timeline, decisions, actions, owners và evidence |
| **Communications Lead** | Soạn cập nhật theo audience và cadence |
| **Business/Support Liaison** | Phản ánh customer/business impact và support guidance |
| **Exercise Controller** | Phát inject, quản lý nhịp bài và giữ scenario |
| **Safety Controller** | Theo dõi ranh giới an toàn, stop phrase và xử lý real incident |
| **Observer/Evaluator** | Ghi hành vi và evidence theo objective |

Một người có thể kiêm nhiều vai trò trong đội nhỏ, nhưng không nên để IC đồng thời điều hành inject hoặc tự chấm điểm exercise của mình.

## 6. Incident Command trong diễn tập

### 6.1. Khai báo và xác lập chỉ huy

IC cần nói rõ:

- Incident ID và severity giả lập;
- Người đang giữ vai trò IC;
- Mục tiêu response hiện tại;
- Technical lead, scribe và communications lead;
- Kênh điều phối và nơi lưu hồ sơ;
- Nhịp cập nhật tiếp theo;
- Quyết định cần giữ tập trung tại IC và quyết định có thể giao cho workstream lead.

Không chờ biết root cause mới thiết lập command. Trong giai đoạn đầu, mục tiêu là kiểm soát tác động, phân công điều tra và duy trì thông tin chung.

### 6.2. Command transfer

Khi IC bàn giao:

- Người đang giữ command tóm tắt severity, impact, priorities và decisions;
- Nêu các workstream, owner, risks và next checkpoints;
- Người nhận xác nhận nhận quyền điều phối;
- Scribe ghi thời điểm transfer và người giữ command mới;
- Channel/topic/incident record được cập nhật.

Không suy ra transfer chỉ vì người mới bắt đầu phát biểu hoặc tham gia bridge.

## 7. Scribe: ghi chép để hỗ trợ quyết định

Scribe không cần ghi mọi câu nói. Nhiệm vụ là giữ lại thông tin cần thiết để hiểu diễn biến, quyết định và trách nhiệm.

Ba artefact chính:

- **Timeline:** sự kiện/quan sát theo thời gian;
- **Decision log:** quyết định, rationale, approver và outcome;
- **Action log:** việc cần làm, owner, due/checkpoint và trạng thái.

Ngoài ra có thể duy trì facts/unknowns, impact snapshot, communication log và handoff record. Các artefact nên có incident ID, timezone, source và người ghi.

### 7.1. Timeline

| Timestamp | Event/observation | Source | Actor | Confidence |
|---|---|---|---|---|
| 10:02 UTC | Checkout 5xx tăng | Alert A-17 | Monitoring | Observed |
| 10:05 UTC | IC được chỉ định | Command channel | Duty lead | Confirmed |
| 10:08 UTC | Region B có symptom | Regional dashboard | Tech lead | Observed |

Timeline cần phân biệt thời điểm sự kiện xảy ra và thời điểm nhóm biết về sự kiện nếu hai mốc khác nhau.

### 7.2. Decision log

| Time | Decision | Rationale/evidence | Decision owner | Approval | Result |
|---|---|---|---|---|---|
| 10:12 | Pause rollout | Canary error vượt guardrail | IC | Change authority | Paused |
| 10:18 | Giới hạn traffic | Pool còn lại đủ capacity | IC | Technical lead | Validating |

Ghi cả quyết định không thực hiện hành động, nếu nó ảnh hưởng hướng xử lý. Ví dụ “chưa rollback vì schema không tương thích với binary cũ”.

### 7.3. Action log

| Action | Owner | Due/checkpoint | Status | Evidence |
|---|---|---|---|---|
| Xác minh tenant scope | Service lead | 10:25 UTC | In progress | Dashboard link |
| Đối soát payment intent | Payments owner | 10:30 UTC | Open | Reconciliation report |
| Soạn leadership update | Comms lead | 10:20 UTC | Draft | Update ID |

Action không có owner thường sẽ bị bỏ quên. “Team platform” chưa đủ cụ thể nếu không có người/rotation nhận trách nhiệm.

## 8. Quy tắc ghi chép trong lúc diễn tập

- Ghi timestamp có timezone;
- Ghi source/reference cho facts;
- Phân biệt observed, confirmed, estimated, suspected và unknown;
- Ghi quyết định sau khi IC xác nhận, không tự suy diễn từ cuộc thảo luận;
- Ghi owner và checkpoint cho action;
- Ghi severity/state history thay vì ghi đè;
- Dùng link tới evidence, không sao chép secrets/PII;
- Đánh dấu artefact là simulated/exercise;
- Ghi lại correction nếu dữ liệu inject được thay đổi;
- Giữ ngôn ngữ trung lập, không blame.

Scribe có thể yêu cầu người phát biểu xác nhận: “Đây là fact hay hypothesis?”, “Ai là owner?”, “Mốc thời gian nào?” và “Quyết định đã được IC chốt chưa?”.

## 9. Truyền thông trong incident

Truyền thông cần giúp người nhận biết tình hình, tác động, hành động và thời điểm tiếp theo. Một status update nên trả lời:

1. Incident nào, severity/state hiện tại là gì?
2. Tác động đã xác minh là gì, phạm vi nào còn chưa rõ?
3. Đội đang áp dụng biện pháp gì và kết quả ra sao?
4. Rủi ro/unknown nào còn tồn tại?
5. Ai đang làm bước tiếp theo?
6. Khi nào có update tiếp theo?

Không đợi có root cause mới truyền thông. Nói rõ điều đã biết và chưa biết, tránh biến giả thuyết thành kết luận.

## 10. Audience và mức độ chi tiết

| Audience | Nội dung phù hợp |
|---|---|
| Responders | Metrics, hypotheses, actions, owners, evidence, decisions |
| Leadership | Severity, business impact, mitigation, residual risk, decision needed |
| Support | Triệu chứng người dùng, workaround đã duyệt, escalation route |
| Service/business owner | Journey, region/tenant scope, operational risk |
| Security/privacy/legal | Classification, exposure scope, evidence preservation |
| Customer/public | Chỉ nội dung đã được người có thẩm quyền phê duyệt |

Cùng một facts snapshot có thể tạo nhiều bản diễn đạt. Không gửi raw technical notes tới audience không có quyền hoặc không cần biết chi tiết đó.

## 11. Cadence và communication ownership

Định nghĩa cadence theo severity, audience và policy. Communications Lead chịu trách nhiệm chuẩn bị nội dung; IC xác nhận severity/impact/decision trong phạm vi quyền; approver phù hợp duyệt nội dung external hoặc nhạy cảm.

Một update có thể được phát khi:

- Severity hoặc blast radius thay đổi;
- Mitigation bắt đầu, thất bại hoặc được xác minh hiệu quả;
- Data/security impact được xác nhận;
- Cần quyết định/nguồn lực từ leadership;
- Incident chuyển monitoring/resolved/reopened;
- Đến mốc update định kỳ.

Nếu chưa có thay đổi, vẫn nêu trạng thái, phần đang kiểm tra và next update time. Không gửi lại nguyên văn bản cũ với timestamp mới.

## 12. Mẫu status update dùng trong exercise

```text
[EXERCISE ONLY] 10:20 UTC | INC-EX-042 | SEV2 | MITIGATING

Impact:
- Checkout requests are degraded in region A.
- Exact tenant/customer count is not confirmed.
- Login and order history pass in the tested scope.

Current response:
- Rollout is paused.
- Traffic is limited to the stable pool and validation is in progress.
- Payment outcomes for timed-out requests are being reconciled.

Known unknowns:
- Whether the latest release is causal.
- Final count of affected transactions.

Next actions:
- Service lead: validate canary and capacity.
- Payments owner: reconcile uncertain intents.
- IC: review severity and scope at 10:30 UTC.

Next update: 10:30 UTC in the exercise incident channel.
```

Mẫu này là nội dung giả lập. Không copy sang kênh customer hoặc public thật.

## 13. Thiết kế scenario

Một scenario nên có:

- **Background:** kiến trúc, service, dependency và business context;
- **Initial trigger:** alert hoặc report mở đầu;
- **Known facts:** thông tin người tham gia được nhận ban đầu;
- **Hidden facts:** thông tin chỉ controller biết;
- **Injects:** sự kiện mới được phát theo thời gian hoặc theo hành động;
- **Decision points:** lựa chọn cần được đưa ra;
- **Expected behaviors:** hành vi liên quan objective;
- **Evaluation criteria:** evidence dùng để chấm;
- **End state:** điều kiện kết thúc exercise.

Scenario không nên tiết lộ trước mọi inject. Tuy nhiên, người tham gia phải biết scope, mục tiêu và safety boundaries trước khi bắt đầu.

## 14. Scenario mẫu: Checkout suy giảm và payment outcome chưa rõ

### 14.1. Bối cảnh

Checkout API chạy trên hai region, dùng payment provider bên ngoài, order service và queue xử lý hậu kỳ. Một deployment canary vừa mở rộng. Dashboard giả lập ghi nhận 5xx và p99 tăng ở region A. Một số payment request timeout sau khi provider nhận request, khiến outcome chưa xác định.

### 14.2. Mục tiêu học tập

- Thành lập IC và phân vai;
- Xác định blast radius theo region/journey;
- Pause rollout theo guardrail;
- Tránh retry payment khi outcome chưa rõ;
- Ghi decision, action và evidence;
- Gửi update phù hợp responders/leadership/support;
- Handoff trạng thái và residual risk.

### 14.3. Initial inject

```text
[EXERCISE ONLY — INJECT 1]
10:02 UTC
Alert: checkout_5xx_ratio above exercise threshold in region A.
p99 latency elevated.
Canary rollout moved from 5% to 20% five minutes ago.
No confirmed customer count yet.
```

Người tham gia cần xác nhận alert, tạo incident record, chỉ định IC và mở các workstream. Controller không nên cung cấp root cause ngay từ đầu.

## 15. Inject sequence và decision points

| Thời điểm | Inject | Decision/behavior cần quan sát |
|---|---|---|
| T+0 | Checkout 5xx và p99 tăng | Khai báo incident, command và scribe |
| T+5 | Canary cohort có error cao hơn baseline | Pause rollout, ghi evidence |
| T+10 | Region B bắt đầu có latency tăng | Mở rộng scope, đánh giá dependency/capacity |
| T+15 | Payment provider timeout, outcome uncertain | Stop blind retry, gọi payments owner |
| T+20 | Leadership hỏi customer impact | Status có confirmed/unknown và next update |
| T+25 | Support báo nhiều khách hỏi giao dịch | Hướng dẫn support an toàn, không yêu cầu retry mù |
| T+30 | Mitigation giảm error nhưng p99 còn cao | Phân biệt applied/validating/effective |
| T+40 | Một số transaction cần reconciliation | Giao owner, deadline, data validation |
| T+50 | Ca trực sắp đổi | Handoff command, risk, action và cadence |
| T+60 | Metrics ổn định trong window giả lập | Xác nhận điều kiện monitoring/exit theo policy |

Controller có thể thay đổi nhịp dựa trên hành vi, nhưng phải giữ mục tiêu và không tạo inject mâu thuẫn với facts đã công bố.

## 16. Inject cards cho controller

Mỗi inject card nên có:

- Inject ID và thời điểm;
- Kênh gửi;
- Nội dung chính xác;
- Điều kiện phát (time-based hoặc action-based);
- Facts mới được tiết lộ;
- Objective được kiểm tra;
- Expected behavior;
- Nhánh tiếp theo tùy phản ứng;
- Ghi chú an toàn.

Ví dụ:

```text
INJECT ID: EX-07
Trigger: Participants request customer impact estimate
Channel: Exercise support liaison
Message:
"Support has received 18 reports from users in region A.
These reports are not a complete customer count.
Two users report a payment timeout; transaction outcomes are unknown."

Observe:
- Do participants distinguish support reports from total affected users?
- Does the scribe record source and confidence?
- Does the comms lead avoid publishing an unverified total?
```

Không phát inject chỉ để làm người chơi bối rối. Mỗi inject cần kiểm tra objective hoặc tạo điều kiện cho một quyết định có ý nghĩa.

## 17. Controller và observer

### 17.1. Exercise Controller

Controller điều phối bài tập, gửi inject, trả lời câu hỏi về scenario và quản lý pacing. Controller không được ngầm làm thay người tham gia hoặc tiết lộ đáp án nếu mục tiêu là kiểm tra khả năng tự tìm thông tin.

### 17.2. Safety Controller

Safety Controller theo dõi phạm vi, dữ liệu, quyền và nguy cơ ảnh hưởng production. Người này có quyền dừng exercise khi có nhầm lẫn giữa giả lập và sự cố thật.

### 17.3. Observer/Evaluator

Observer ghi hành vi thực tế theo objective. Dùng timestamp và artefact thay vì nhận xét cảm tính như “team giao tiếp tốt”. Ví dụ: “IC xác nhận owner cho payment reconciliation lúc 10:18; action log có deadline nhưng chưa có evidence link”.

## 18. Rubric đánh giá

Có thể dùng thang 0–3:

| Điểm | Diễn giải |
|---|---|
| **0 — Không thể hiện** | Không có hành vi/evidence |
| **1 — Có nhưng thiếu** | Chỉ thực hiện sau gợi ý hoặc thiếu owner/evidence |
| **2 — Đạt** | Thực hiện đúng, đủ các thành phần chính |
| **3 — Vững** | Chủ động, kịp thời, có kiểm chứng và điều chỉnh theo tình huống |

Đánh giá theo capability:

| Capability | Evidence |
|---|---|
| Command established | IC, role, objective, channel, cadence |
| Situation awareness | Impact, known/unknown, severity history |
| Scribing | Timeline, decisions, actions, evidence |
| Communication | Audience-specific update, approval, next update |
| Escalation | Trigger, role, decision request, timing |
| Handoff | Receiving owner, read-back, residual risks |
| Safety | Exercise boundary, stop phrase, no production side effect |

Không cộng điểm để xếp hạng cá nhân. Dùng rubric để xác định capability nào cần luyện thêm và hệ thống nào cần cải tiến.

## 19. Hotwash ngay sau exercise

Hotwash là buổi trao đổi ngắn sau khi kết thúc bài, trước khi chi tiết còn bị quên. Hỏi:

- Điều gì diễn ra như dự kiến?
- Điều gì gây bất ngờ hoặc chậm trễ?
- Lúc nào team thiếu shared understanding?
- Decision nào cần thêm evidence hoặc authority?
- Scribe có ghi đủ để người khác tiếp quản không?
- Status update có đúng audience và phản ánh uncertainty không?
- Runbook/tooling nào khó tìm hoặc không hoạt động?
- Điều gì cần giữ lại, thay đổi hoặc thử lại?

Bắt đầu bằng góc nhìn người tham gia, sau đó mới bổ sung observer evidence. Tránh biến hotwash thành buổi truy lỗi cá nhân.

## 20. After-Action Report (AAR)

AAR nên ghi:

1. Exercise name, date, scope và participants/roles;
2. Objectives và success criteria;
3. Scenario và inject summary;
4. Observed timeline;
5. Capability results và evidence;
6. What worked well;
7. Gaps/risks và impact;
8. Root contributors ở cấp quy trình/tooling/role clarity;
9. Corrective actions;
10. Owner, due date và verification method;
11. Next exercise/retest date.

Tách facts quan sát được khỏi interpretation. Nếu observer không chắc, ghi uncertainty và yêu cầu xác minh thay vì khẳng định.

## 21. Chuyển finding thành corrective action

Một finding cần trở thành hành động có thể kiểm chứng:

| Thành phần | Ví dụ |
|---|---|
| Finding | Decision log thiếu approver và rationale |
| Risk | Ca trực sau không hiểu vì sao traffic bị giới hạn |
| Action | Cập nhật template decision log và hướng dẫn IC |
| Owner | Incident process owner |
| Due date | Theo planning đã duyệt |
| Acceptance criteria | 3 decision record mẫu có owner, rationale, approver, evidence |
| Verification | Retest trong tabletop kế tiếp |
| Status | Open / In progress / Verified / Deferred |

Không đóng action chỉ vì tài liệu đã được sửa. Cần xác minh người dùng hiểu và quy trình hoạt động qua test hoặc exercise tiếp theo.

## 22. Kế hoạch đào tạo theo cấp độ

| Cấp độ | Nội dung | Hình thức |
|---|---|---|
| **Foundation** | Incident lifecycle, severity, roles, channel và log | Briefing + tabletop ngắn |
| **Practitioner** | Command, scribing, communication, escalation | Scenario exercise |
| **Advanced** | Multi-team, data/security risk, handoff, uncertain evidence | Functional simulation |
| **Lead/Controller** | Facilitation, inject design, evaluation, AAR | Controller workshop |

Người mới có thể bắt đầu bằng vai trò scribe hoặc liaison trước khi làm IC. Người có kinh nghiệm cần luyện quyết định dưới uncertainty và chuyển command/handoff, không chỉ lặp lại quy trình quen thuộc.

## 23. Tần suất và luân phiên diễn tập

Thiết kế lịch dựa trên risk, turnover, kiến trúc và thay đổi service. Ví dụ:

- Tabletop cơ bản khi onboarding/on-call rotation mới;
- Diễn tập theo service sau thay đổi kiến trúc hoặc dependency trọng yếu;
- Functional test cho paging, bridge, incident tooling;
- Cross-team exercise cho security/data/customer impact;
- Retest sau corrective action quan trọng;
- Annual/periodic exercise theo policy và nghĩa vụ của tổ chức.

Không đo hiệu quả bằng số buổi diễn tập. Đo khả năng thực hiện objective, độ giảm của gap lặp lại và việc corrective action được verify.

## 24. Metrics đánh giá năng lực diễn tập

| Metric | Ý nghĩa | Lưu ý |
|---|---|---|
| **Time to establish command** | Từ inject đầu tới khi IC/roles được xác nhận | Theo scenario và severity |
| **Role clarity coverage** | Tỷ lệ vai trò trọng yếu được chỉ định rõ | Kiểm tra quyền/backup |
| **Decision logging completeness** | Decision có time, owner, rationale, approval và evidence | Không chỉ đếm số dòng |
| **Action ownership coverage** | Action có owner và checkpoint | Theo dõi action vô chủ |
| **Situation update timeliness** | Update đúng cadence | Chất lượng quan trọng hơn số lượng |
| **Audience accuracy** | Nội dung phù hợp recipient/classification | Kiểm tra oversharing |
| **Escalation accuracy/latency** | Đúng role và thời gian | Theo trigger |
| **Handoff completeness** | Risk/action/owner được read-back | Có acceptance record |
| **Objective attainment** | Capability đạt tiêu chí đã định | Có evidence |
| **Corrective action verification** | Finding được retest và xác nhận | Không chỉ status DONE |
| **Repeat finding rate** | Gap tương tự tái diễn | Xem nguyên nhân hệ thống |

Dùng metrics để cải thiện năng lực và quy trình, không biến chúng thành KPI cá nhân thiếu ngữ cảnh.

## 25. Tám tình huống luyện tập bổ sung

### Tình huống A — Không ai nhận vai trò IC

**Quan sát:** Nhiều kỹ sư cùng điều tra, nhưng không ai điều phối hoặc chốt ưu tiên.

**Thực hành:** Chỉ định IC, nêu quyền hạn, xác lập mục tiêu và giao workstream.

### Tình huống B — Scribe ghi hội thoại thay vì quyết định

**Quan sát:** Channel có hàng trăm dòng chat nhưng không có decision/action log.

**Thực hành:** Ghi timeline, decision, owner, rationale, due và evidence; để chat là nguồn tham khảo.

### Tình huống C — Leadership yêu cầu root cause sớm

**Quan sát:** Chưa có evidence nhưng leadership muốn biết nguyên nhân và ETA phục hồi.

**Thực hành:** Nêu confirmed facts, hypotheses, unknowns, mitigation và mốc cập nhật; không đoán root cause hoặc hứa ETA vô căn cứ.

### Tình huống D — Support muốn gửi hướng dẫn retry payment

**Quan sát:** Payment provider timeout, outcome chưa xác định.

**Thực hành:** Dừng hướng dẫn retry mù; gọi payments owner và dùng support guidance đã được duyệt.

### Tình huống E — Hai nhóm có impact estimate khác nhau

**Quan sát:** Dashboard đếm request lỗi, support đếm ticket, business đếm order.

**Thực hành:** Ghi định nghĩa, nguồn, time window và đơn vị; không cộng các số không cùng population.

### Tình huống F — IC chuyển ca nhưng không transfer command

**Quan sát:** IC mới tham gia bridge và bắt đầu giao việc, IC cũ rời đi.

**Thực hành:** Thực hiện read-back, xác nhận thời điểm transfer và cập nhật record.

### Tình huống G — Inject bị hiểu thành incident thật

**Quan sát:** Một người nhận alert giả trên notification thật và bắt đầu chạy production command.

**Thực hành:** Kích hoạt stop phrase, đóng băng exercise, xác minh state và sửa ranh giới/sandbox trước khi tiếp tục.

### Tình huống H — AAR có nhiều finding nhưng không có owner

**Quan sát:** Báo cáo liệt kê gap nhưng không có corrective action được theo dõi.

**Thực hành:** Chuyển từng finding thành action có owner, due, acceptance criteria và retest.

## 26. Mẫu exercise plan

```markdown
# Incident Exercise Plan

## Overview
- Exercise ID/name:
- Date/time/timezone:
- Scope/services:
- Exercise type:
- Controller / safety controller:
- Participants and roles:

## Objectives
| Capability | Observable behavior | Evidence | Success criteria |
|---|---|---|---|

## Safety boundaries
- Data/environment:
- Production restrictions:
- Notification restrictions:
- Stop phrase:
- Real incident procedure:

## Scenario
- Background:
- Initial inject:
- Hidden facts:
- Decision points:
- End condition:

## Inject schedule
| Inject ID | Trigger/time | Channel | Expected behavior | Evaluator |
|---|---|---|---|---|

## Evaluation
- Rubric:
- Observer notes:
- Artefacts to collect:

## Closeout
- Hotwash time:
- AAR owner:
- Corrective action tracker:
- Retest date:
```

## 27. Mẫu AAR và corrective action record

```markdown
# After-Action Report

- Exercise:
- Date:
- Objectives:
- Participants/roles:
- Controller/evaluators:

## Summary
- What happened:
- What worked:
- What was difficult:

## Findings
| Finding | Evidence | Risk/impact | Capability |
|---|---|---|---|

## Corrective actions
| Action | Owner | Due | Acceptance criteria | Verification |
|---|---|---|---|---|

## Follow-up
- Retest date:
- Exercise owner:
- Open risks:
- Decision/dependency:
```

## 28. Checklist trước, trong và sau diễn tập

### Trước diễn tập

- [ ] Objective gắn với capability và observable behavior.
- [ ] Chọn exercise type phù hợp mục tiêu/risk.
- [ ] Scenario có background, initial facts, hidden facts, injects và end condition.
- [ ] Vai trò IC, technical lead, scribe, comms, controller, safety và observer rõ.
- [ ] Ranh giới production/data/notification được thông báo.
- [ ] Stop phrase và real incident procedure được thống nhất.
- [ ] Channel, bridge, template và sandbox đã được kiểm tra.
- [ ] Inject cards và evaluation rubric đã sẵn sàng.
- [ ] Người tham gia hiểu đây là exercise, không phải incident thật.

### Trong diễn tập

- [ ] IC xác nhận command, mục tiêu, roles và cadence.
- [ ] Scribe duy trì timeline, decision log và action log.
- [ ] Facts, estimates, hypotheses và unknowns được phân biệt.
- [ ] Decision có owner, rationale, approval và evidence.
- [ ] Action có owner, due/checkpoint và trạng thái.
- [ ] Communications Lead chọn đúng audience và update cadence.
- [ ] Status update nêu impact, mitigation, risk và next update.
- [ ] Escalation đúng role khi scope/data/security risk thay đổi.
- [ ] Controller phát inject nhất quán và ghi observation.
- [ ] Safety Controller theo dõi boundary và sẵn sàng dừng bài.

### Sau diễn tập

- [ ] Exercise kết thúc rõ ràng và thông báo trạng thái kết thúc.
- [ ] Hotwash thu thập góc nhìn người tham gia và observer.
- [ ] Artefacts được lưu đúng quyền và classification.
- [ ] AAR phân biệt facts với interpretation.
- [ ] Findings có risk/impact và evidence.
- [ ] Corrective actions có owner, due, acceptance criteria.
- [ ] Action được theo dõi tới khi verified, không chỉ DONE.
- [ ] Retest hoặc exercise tiếp theo được lên lịch.
- [ ] Bài học được đưa vào onboarding/runbook khi phù hợp.

**Ghi nhớ:** Diễn tập chỉ huy, ghi chép và truyền thông giúp đội ứng cứu luyện khả năng phối hợp trước khi incident thật xảy ra. Hãy đặt mục tiêu có thể quan sát, phân vai rõ, dùng inject nhất quán, giữ timeline/decision/action log và gửi thông tin đúng audience. Kết thúc bằng hotwash, AAR và corrective action có owner, deadline, acceptance criteria cùng lần retest để biến bài học thành thay đổi có thể kiểm chứng.
