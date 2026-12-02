# Chuyển bài học thành công việc có chủ sở hữu và hạn hoàn thành

Một postmortem có thể phân tích rất tốt: timeline chính xác, failure mechanism rõ, tác động được lượng hóa và nhiều đề xuất cải tiến hợp lý. Nhưng vài tuần sau, các đề xuất vẫn nằm trong biên bản. Một ticket ghi “cải thiện retry”, không có owner cụ thể; ticket khác ghi “bổ sung monitoring”, chưa định nghĩa tín hiệu cần đo; việc tách queue phụ thuộc ba nhóm nhưng không có người điều phối. Đến kỳ review, mọi người đều nghĩ nhóm khác đang xử lý.

Đây là khoảng cách giữa **học được điều gì** và **thay đổi hệ thống thật sự**. Bài học chỉ tạo ra giá trị khi được chuyển thành công việc đủ rõ để thực hiện, có một người chịu trách nhiệm đầu-cuối, có hạn dựa trên nguồn lực và dependency thực tế, có tiêu chí nghiệm thu và có người xác nhận kết quả.

Bài học này tập trung vào cách vận hành vòng đời action item sau sự cố:

1. Chuyển finding và rủi ro thành thay đổi cụ thể.
2. Chia việc vừa đủ nhỏ để có thể giao và hoàn thành.
3. Chỉ định accountable owner, contributors, reviewer và approver.
4. Cam kết deadline dựa trên capacity, critical path và cost of delay.
5. Định nghĩa acceptance criteria, effectiveness evidence và cách rollback.
6. Theo dõi tiến độ, dependency, blocker, escalation và residual risk.
7. Chỉ đóng việc khi có bằng chứng thay đổi đã hoạt động đúng.

Chủ đề thuộc chương **Cải tiến phòng ngừa** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Sau bài học, bạn có thể:**

- Chuyển một finding thành action item có outcome, scope và bằng chứng.
- Phân biệt accountable owner với assignee, contributor, reviewer và risk approver.
- Chia action lớn thành milestones có giá trị độc lập.
- Đặt due date thực tế, có capacity, dependency và review point.
- Thiết kế workflow từ proposed đến verified/done, bao gồm blocked và accepted risk.
- Tổ chức review, escalation và handoff để action không bị mất chủ.

## 1. Từ bài học đến thay đổi có thể kiểm chứng

Postmortem tạo ra nhiều loại đầu ra khác nhau. Không phải dòng nào trong phần “lessons learned” cũng nên trở thành ticket ngay.

| Đầu ra | Ví dụ | Bước tiếp theo |
|---|---|---|
| **Observation** | Alert phát sau khi queue oldest age đã vượt deadline. | Kiểm tra evidence và tìm gap trong detection. |
| **Finding** | Dashboard chỉ có queue depth tổng, không phân đoạn theo tenant. | Xác nhận điều kiện này đã che khuất impact. |
| **Risk statement** | Một tenant burst có thể làm tenant khác starvation mà on-call không nhận biết kịp. | Đánh giá scope/residual risk và chọn control. |
| **Decision** | Thêm oldest-age signal theo tenant và paging cho critical queue. | Ghi owner, priority, deadline và approval. |
| **Action item** | Instrument queue age theo tenant; alert khi deadline budget bị vượt; test bằng workload burst. | Đưa vào workflow và giao người thực hiện. |
| **Evidence** | Dashboard, alert test, game day và review của service owner. | Verifier xác nhận acceptance. |

### 1.1. Không biến mọi observation thành ticket

Một observation có thể là thông tin bối cảnh, không phải một vấn đề cần sửa. Trước khi tạo action, hỏi:

1. Observation có bằng chứng hoặc nguồn rõ không?
2. Nó cho thấy failure mechanism, control gap hay impact chưa được quản lý?
3. Có risk owner nào chịu trách nhiệm về rủi ro này?
4. Có action cụ thể nào làm thay đổi xác suất, tác động, detection hoặc recovery?
5. Có thể kiểm chứng action bằng test, metric, exercise hoặc audit không?

Nếu chưa rõ, tạo **investigation/spike task** với câu hỏi và timebox cụ thể. Không giả vờ đã biết giải pháp.

### 1.2. Giữ liên kết nguồn gốc

Action item nên liên kết:

- Incident ID và postmortem.
- Finding ID hoặc evidence reference.
- Risk statement và failure mechanism.
- Decision record, nếu có quyết định trade-off.
- Parent initiative/epic và các action liên quan.

Khi một action được gộp với action từ postmortem khác, giữ tất cả source links. Nếu không, tổ chức sẽ mất khả năng biết **rủi ro nào đang được xử lý và những incident nào còn phụ thuộc vào công việc đó**.

## 2. Viết action item theo outcome, không theo khẩu hiệu

Một action item phải mô tả thay đổi có thể quan sát. Cấu trúc hữu ích:

> **Động từ + đối tượng + phạm vi + kết quả mong muốn + cách xác minh.**

Ví dụ:

| Câu chưa đủ rõ | Action item rõ hơn |
|---|---|
| Cải thiện retry. | Áp retry budget theo logical operation cho payment calls, tuân thủ deadline và idempotency; kiểm thử timeout/429 để attempts không vượt giới hạn. |
| Thêm monitoring. | Phát metric oldest pending age theo queue/priority và alert trước khi job vượt deadline; kiểm thử alert route trong game day. |
| Tăng resilience. | Cô lập payment worker pool khỏi recommendation workload bằng concurrency budget; inject provider latency và xác nhận checkout còn headroom. |
| Cải thiện runbook. | Bổ sung bước kiểm tra accepted/pending/unknown payment outcomes, owner reconciliation và điều kiện không yêu cầu user retry. |
| Đào tạo on-call. | Diễn tập tình huống dependency timeout và payment unknown; người trực phải xác định incident commander, giữ stable reference và thực hiện escalation theo rubric. |

### 2.1. Một action item, một outcome chính

Tránh ticket có nhiều mục tiêu không liên quan:

> “Tối ưu DB, thay broker, bổ sung dashboard, cập nhật runbook và đào tạo on-call.”

Chia thành actions riêng, nối bằng một parent risk/epic. Như vậy mỗi action có:

- Owner phù hợp chuyên môn.
- Estimate và deadline riêng.
- Acceptance criteria riêng.
- Dependency rõ ràng.
- Trạng thái và evidence độc lập.

### 2.2. Dùng động từ kiểm chứng được

Các động từ tốt gồm:

- **Instrument:** thêm metric/event/tracing có semantics cụ thể.
- **Enforce:** thực thi guard/config/policy.
- **Isolate:** giới hạn resource hoặc failure domain.
- **Validate:** kiểm tra contract/config/invariant.
- **Automate:** tự động hóa một bước có input/output rõ.
- **Reconcile:** đối soát hai nguồn dữ liệu xác định.
- **Exercise:** diễn tập một scenario và rubric.
- **Document:** ghi quyết định/runbook với owner, trigger và procedure.
- **Measure:** thiết lập baseline, target và nguồn dữ liệu.

“Improve”, “optimize”, “harden” chỉ nên dùng trong title cấp initiative khi phần mô tả đã nêu cụ thể outcome.

## 3. Cấu trúc đầy đủ của một action item

Một action record nên có đủ trường để người nhận hiểu việc, người quản lý theo dõi và verifier xác nhận.

| Trường | Nội dung cần ghi |
|---|---|
| **ID/title** | Định danh duy nhất và tiêu đề bằng động từ. |
| **Source** | Incident, finding, evidence và decision links. |
| **Problem/risk** | Điều kiện, failure mechanism, impact và residual risk. |
| **Objective** | Prevention, mitigation, detection, recovery hoặc operational readiness. |
| **Scope** | Service, region, tenant, route, data set, environment. |
| **Outcome** | Trạng thái hệ thống/người dùng cần đạt sau action. |
| **Owner** | Một accountable owner. |
| **Contributors** | Người/nhóm thực hiện các phần phụ thuộc. |
| **Reviewer/approver** | Người kiểm tra kỹ thuật hoặc duyệt tác động. |
| **Priority/due date** | Mức ưu tiên và mốc cam kết. |
| **Estimate/dependencies** | Effort, calendar time, blockers và predecessor. |
| **Acceptance criteria** | Điều kiện hoàn thành có thể kiểm thử. |
| **Effectiveness measure** | Cách xác nhận rủi ro đã giảm. |
| **Evidence** | PR, test, dashboard, game day, audit hoặc sign-off. |
| **Residual risk** | Phần chưa xử lý, owner chấp nhận và review date. |

### 3.1. Mô tả ngắn và mô tả chi tiết

**Title:** “Alert overdue payment outcomes theo provider và region”.

**Description:**

- Source: INC-PAY-184, FIND-07.
- Risk: payment đã accepted có thể pending quá deadline nhưng dashboard chỉ theo HTTP 5xx.
- Outcome: on-call nhìn thấy số lượng, tuổi và cohort của unknown outcomes trước khi support escalates.
- Scope: payment service, provider, region và logical operation.
- Acceptance: metric có denominator/semantics rõ; alert có owner/runbook; test tạo overdue operation phát đúng cảnh báo.
- Verifier: payment service owner + observability reviewer.

### 3.2. Không ghi dữ liệu nhạy cảm vào ticket

Evidence link phải dùng hệ thống có phân quyền. Không đưa raw payment token, password, secret, customer PII hoặc log chứa thông tin nhạy cảm vào description. Dùng incident ID, trace ID đã được phép chia sẻ, aggregate evidence và link an toàn.

## 4. Chia action lớn thành task và milestone

Một action quá lớn sẽ khó estimate, khó giao ownership và thường bị kéo dài. Chia nhỏ theo **outcome có thể kiểm chứng**, không chỉ theo số file hoặc số bước code.

### 4.1. Khi nào cần chia nhỏ?

- Effort vượt một iteration hoặc nhiều nhóm phải phối hợp.
- Có nhiều deliverables có thể release độc lập.
- Có thể giảm rủi ro theo từng giai đoạn.
- Một phần cần vendor/approval trong khi phần khác làm được ngay.
- Acceptance của từng phần khác nhau.
- Không thể xác định tiến độ thực nếu chỉ có một ticket “80% done”.

### 4.2. Ví dụ: cải thiện payment reconciliation

Parent initiative: **Đảm bảo giao dịch payment timeout được xác định trạng thái cuối**.

| Milestone | Outcome | Dependency | Verifier |
|---|---|---|---|
| M1 — Stable reference | Mỗi logical payment operation có reference ổn định qua retry. | API/data contract | Payment owner |
| M2 — Durable pending state | Timeout sau submit chuyển sang pending/unknown, không tự coi fail. | M1, schema review | Data owner |
| M3 — Reconciliation worker | Có thể query provider và cập nhật final state idempotently. | M1, M2, provider contract | Payment/data owner |
| M4 — Detection | Alert overdue unknown outcomes theo provider/region. | M2, M3 telemetry | Observability owner |
| M5 — Operational readiness | Runbook và game day cho timeout-after-capture. | M1–M4 | Reliability lead |

Mỗi milestone có thể có ticket, owner và due date riêng. Parent initiative có một accountable owner điều phối toàn bộ.

### 4.3. Chia theo vertical slice khi có thể

Một vertical slice hoàn thành một luồng end-to-end nhỏ, ví dụ một provider/region có stable reference, reconciliation và alert. Nó tạo bằng chứng sớm hơn việc hoàn tất toàn bộ schema, rồi toàn bộ worker, rồi toàn bộ dashboard mà chưa có flow hoạt động.

### 4.4. Milestone không phải cách che giấu action chưa hoàn tất

Nếu M1 hoàn thành nhưng M2–M5 chưa có, parent initiative vẫn đang mở. Báo cáo rõ phần risk nào đã giảm và phần nào còn lại. Không đánh dấu parent Done vì một milestone đầu tiên đã đạt.

## 5. Đặt ranh giới giữa task, milestone, epic và risk

| Loại | Dùng khi | Ví dụ |
|---|---|---|
| **Risk** | Mô tả điều có thể xảy ra và hậu quả. | Payment timeout có thể để giao dịch ở trạng thái unknown. |
| **Action/task** | Một thay đổi có owner và acceptance riêng. | Thêm stable operation reference vào payment request. |
| **Milestone** | Một outcome trung gian trong kế hoạch lớn. | Reconciliation worker xử lý provider timeout idempotently. |
| **Epic/initiative** | Gom nhiều actions có mục tiêu chung. | Payment outcome correctness. |
| **Program** | Điều phối nhiều initiatives/cross-service outcomes. | Reliability improvement cho transaction processing. |

Một task không nên đại diện cho toàn bộ risk nếu nó chỉ xử lý một phần. Dùng links/parent-child relations để giữ cấu trúc và tổng hợp tiến độ.

## 6. Chỉ định accountable owner

Mỗi action item cần **một người chịu trách nhiệm đầu-cuối**. Đây là người bảo đảm công việc có kế hoạch, được điều phối, cập nhật và đưa tới trạng thái nghiệm thu. Họ không nhất thiết tự thực hiện mọi thay đổi.

### 6.1. Owner chịu trách nhiệm điều gì?

- Hiểu risk/finding và outcome cần đạt.
- Xác nhận scope, estimate và dependencies.
- Chốt contributors/reviewer cần thiết.
- Đưa công việc vào capacity plan.
- Chủ động cập nhật tiến độ và blocker.
- Xin quyết định khi scope/priority/deadline thay đổi.
- Chuẩn bị evidence và mời verifier.
- Chuyển giao ownership nếu không còn phụ trách.

### 6.2. Chọn owner theo khả năng kiểm soát

Chọn người/role có:

- Quyền truy cập và khả năng điều phối hệ thống liên quan.
- Kiến thức đủ để hiểu outcome và rủi ro.
- Khả năng huy động contributors.
- Thời gian/capacity để theo dõi.
- Đường escalation tới decision maker.

Không mặc định người viết postmortem, Incident Commander hoặc người thực hiện mitigation phải sở hữu mọi action. Owner nên thuộc nhóm **có khả năng thay đổi control lâu dài**.

### 6.3. Một owner, nhiều contributors

Ví dụ action thay đổi retry contract có thể cần:

- Payment service owner: accountable owner.
- API gateway engineer: contributor.
- Mobile team: contributor cho client retry.
- SRE: reviewer về deadline/budget và observability.
- Data owner: approver nếu thay đổi transaction state.
- Reliability lead: verifier trong game day.

Ghi rõ tên/role và team theo hệ thống quản lý công việc. “Backend team” có thể là contributor group, nhưng cần một accountable owner cụ thể.

### 6.4. Owner không phải người chịu lỗi

Accountability ở đây là **trách nhiệm làm cho thay đổi được thực hiện và kiểm chứng**. Nó không phải hình thức quy lỗi cho người liên quan đến incident. Postmortem vẫn cần phân tích điều kiện hệ thống, công cụ, quy trình, workload và quyết định tại thời điểm đó.

## 7. Phân biệt owner, assignee, contributor, reviewer và approver

Các công cụ quản lý công việc có thể dùng tên trường khác nhau. Dù tên gọi khác, cần thống nhất vai trò.

| Vai trò | Trả lời câu hỏi | Trách nhiệm |
|---|---|---|
| **Accountable owner** | Ai bảo đảm action được hoàn tất? | Một người chịu trách nhiệm đầu-cuối. |
| **Assignee/implementer** | Ai đang thực hiện phần việc cụ thể? | Code/config/test/document. |
| **Contributor** | Ai cung cấp một phần hoặc dependency? | Hỗ trợ chuyên môn/triển khai. |
| **Reviewer** | Ai kiểm tra chất lượng và rủi ro kỹ thuật? | Review design, PR, tests, rollout. |
| **Approver** | Ai có quyền chấp thuận thay đổi/impact? | Business, data, security, change authority. |
| **Verifier** | Ai xác nhận acceptance/effectiveness? | Đối chiếu bằng chứng độc lập phù hợp. |
| **Risk owner** | Ai có thẩm quyền chấp nhận residual risk? | Chấp nhận, theo dõi và review risk. |

Một người có thể giữ nhiều vai trò ở action nhỏ, nhưng **accountable owner phải duy nhất**. Với thay đổi critical, nên tách implementer khỏi verifier để có kiểm tra độc lập.

## 8. RACI và quyền quyết định

RACI hữu ích khi action liên quan nhiều nhóm:

- **R — Responsible:** trực tiếp thực hiện.
- **A — Accountable:** chịu trách nhiệm cuối cùng; nên có một A cho mỗi deliverable.
- **C — Consulted:** được hỏi ý kiến trước quyết định.
- **I — Informed:** được thông báo tiến độ/kết quả.

### 8.1. Ví dụ RACI cho payment retry action

| Công việc | Payment owner | API platform | SRE | Data owner | Product |
|---|---|---|---|---|---|
| Chốt retry contract | A/R | R | C | C | I |
| Gateway propagation | A | R | C | I | I |
| Retry budget metric/alert | A | C | R | C | I |
| Unknown state/reconciliation | A | C | C | R | C |
| Game day | A | R | R | R | I |
| Chấp nhận residual business risk | C | I | C | C | A/R theo policy |

RACI phải phản ánh quyền quyết định thật của tổ chức. Không gán A cho nhóm không có quyền cấp capacity hoặc chấp nhận risk.

### 8.2. Decision rights cần rõ trước khi có blocker

Ghi trước:

- Ai được duyệt scope/technical design?
- Ai có quyền thay đổi deadline?
- Ai phân bổ capacity khi action cạnh tranh với feature work?
- Ai duyệt data/security/business impact?
- Ai chấp nhận residual risk?
- Khi các nhóm bất đồng, escalation tới ai và trong bao lâu?

Nếu thiếu decision owner, action có thể đứng dù implementer đã sẵn sàng.

## 9. Giao việc có sự xác nhận, không chỉ gán tên

Một ticket được assign không có nghĩa người nhận đã cam kết. Trước khi đưa vào committed work:

1. Owner hiểu risk, outcome và scope.
2. Owner xác nhận có quyền và khả năng điều phối.
3. Estimate/unknowns được trao đổi.
4. Contributors và reviewer được xác định.
5. Capacity và due date được thống nhất.
6. Acceptance criteria và verifier được đồng ý.
7. Blocker/decision path đã rõ.

Nếu người được gán không có capacity, phải thương lượng lại owner, priority hoặc deadline. **Không dùng assignment như một cách chuyển rủi ro quản lý sang cá nhân**.

## 10. Ước lượng effort và calendar time

Một action có thể chỉ cần ba ngày code nhưng mất bốn tuần để hoàn tất vì review, release window, vendor hoặc migration. Cần phân biệt:

- **Effort:** tổng thời gian làm việc thực tế của từng vai trò.
- **Elapsed/calendar time:** thời gian từ bắt đầu đến khi có thể nghiệm thu.
- **Wait time:** thời gian chờ approval, dependency, vendor hoặc release window.
- **Validation time:** thời gian cần để test, canary, game day và quan sát.
- **Ongoing effort:** công sức duy trì control sau khi hoàn thành.

### 10.1. Estimate theo work breakdown

Ví dụ action thêm alert overdue payment:

| Work package | Vai trò | Effort | Dependency |
|---|---|---:|---|
| Chốt metric semantics và deadline | Payment owner + product | 1 ngày | Business rule |
| Instrument event/counter | Payment engineer | 2 ngày | Metric contract |
| Dashboard/query | Observability engineer | 1 ngày | Metric available |
| Alert rule và routing | SRE | 1 ngày | Owner/on-call route |
| Integration test/game day | Payment + SRE | 1,5 ngày | Alert deployed |
| Review và rollout | Service owner | 0,5 ngày | Test pass |

Effort tổng là 7 ngày-person, nhưng nếu các phần chạy song song và metric contract được chốt sớm, calendar time có thể ngắn hơn 7 ngày. Nếu business rule cần một tuần để thống nhất, calendar time sẽ dài hơn.

### 10.2. Không cộng effort như thể mọi người làm nối tiếp

Nếu hai contributor làm song song, tổng effort không bằng elapsed time. Ngược lại, một người phụ trách nhiều action có thể tạo queue và làm calendar time tăng. Dùng work breakdown và dependency graph để xác định critical path.

### 10.3. Estimate range và confidence

Ghi:

- Best case: nếu dependency/assumption đúng.
- Most likely: theo hiểu biết hiện tại.
- Worst credible case: nếu có migration/compatibility issue.
- Confidence: high/medium/low và lý do.
- Spike: câu hỏi cần giải quyết trước khi estimate chắc hơn.

Ví dụ: 5–8 engineer-days, calendar 2–4 tuần, confidence trung bình vì chưa xác minh provider API hỗ trợ query theo idempotency reference.

## 11. Đặt due date có thể cam kết

Due date không nên được chọn bằng cách cộng một con số vào ngày postmortem. Cần xét:

1. Risk/priority và cost of delay.
2. Capacity thực tế của owner/contributors.
3. Estimate range và uncertainty.
4. Dependencies và critical path.
5. Change/release windows.
6. Test, validation và monitoring time.
7. Ngày business event hoặc deadline nghĩa vụ.
8. Các công việc khác đã cam kết.

### 11.1. Phân biệt target date, due date và review date

| Mốc | Ý nghĩa |
|---|---|
| **Target date** | Mục tiêu lập kế hoạch, có thể điều chỉnh khi estimate thay đổi. |
| **Committed due date** | Hạn mà owner/team đã xác nhận sau khi xem capacity/dependencies. |
| **Milestone date** | Mốc outcome trung gian có thể nghiệm thu. |
| **Review date** | Ngày xem lại residual risk/priority/accepted risk. |
| **Expiry date** | Hạn kết thúc của một temporary control hoặc risk acceptance. |

Không dùng review date thay cho due date. Một risk có thể cần review tuần tới nhưng systemic action hoàn thành sau một tháng.

### 11.2. Due date dựa trên rủi ro

Một action urgent có thể cần:

- Temporary mitigation trong vài ngày.
- Alert/visibility trong một tuần.
- Systemic fix trong một hoặc nhiều iterations.
- Game day trước khi gỡ temporary guard.

Ghi rõ từng mốc thay vì một due date dài khiến rủi ro không được giảm trong lúc chờ.

### 11.3. Không cam kết deadline giả

Nếu chưa biết vendor lead time hoặc migration risk:

- Giao spike có timebox.
- Đặt decision checkpoint.
- Ghi estimate range.
- Đặt interim guard.
- Chốt committed date sau khi dependency được xác nhận.

Một ngày “đẹp” nhưng không có capacity hoặc dependency plan không phải cam kết đáng tin.

## 12. Capacity planning và WIP limits

Action sau incident thường cạnh tranh với feature work, maintenance và operational support. Nếu mọi action đều được đánh dấu urgent, không action nào thực sự có ưu tiên.

### 12.1. Kiểm tra capacity của owner

Hãy tính đến:

- On-call/incident rotation.
- Operational support và planned maintenance.
- Leave/availability.
- Review load.
- Concurrent initiatives.
- Specialized skills chỉ có một vài người sở hữu.
- Thời gian dành cho testing/release.

Không lập kế hoạch 100% capacity cho delivery nếu nhóm còn phải trực vận hành. Dùng dữ liệu throughput thực tế và dành buffer phù hợp với biến động.

### 12.2. WIP limit

Giới hạn số action đang In Progress giúp giảm context switching và thời gian hoàn thành:

- Một owner không nên cùng lúc làm quá nhiều high-priority actions.
- Giữ queue riêng cho Proposed/Planned để chưa commit quá capacity.
- Đẩy việc gần hoàn tất qua verification trước khi mở thêm việc mới.
- Đưa blocker ra review thay vì để nhiều ticket “đang làm” nhưng không tiến triển.

WIP limit là công cụ quản lý flow, không phải lý do bỏ qua rủi ro bắt buộc.

### 12.3. Reserve capacity cho reliability

Tổ chức có thể dành capacity theo quý hoặc theo service risk profile. Việc phân bổ nên dựa trên:

- Residual risk và high-priority actions.
- Incident recurrence và blast-radius trends.
- Số action overdue/blocked.
- Platform/shared controls mở khóa nhiều service.
- Peak seasons hoặc release calendar.

Nếu action không có capacity, phải escalates trade-off hoặc ghi accepted risk theo policy; không để một ticket “Planned” vô thời hạn.

## 13. Dependency mapping và critical path

Một action có thể phụ thuộc:

- Quyết định business/data contract.
- API hoặc schema từ service khác.
- Platform capability.
- Vendor support hoặc quota.
- Security/privacy review.
- Change window.
- Telemetry pipeline.
- Test environment hoặc sandbox.

### 13.1. Dependency record

Mỗi dependency cần:

| Trường | Ví dụ |
|---|---|
| Dependency | Provider phải hỗ trợ status lookup bằng stable reference. |
| Owner | Vendor integration lead. |
| Needed by | 15/12. |
| Status | Requested / confirmed / blocked. |
| Impact if late | Reconciliation worker chưa thể hoàn tất. |
| Workaround | Quarantine unknown outcomes và manual reconciliation có kiểm soát. |
| Escalation | Vendor manager sau 3 ngày không phản hồi. |

### 13.2. Predecessor và successor

- **Predecessor:** việc phải hoàn tất trước.
- **Successor:** việc phụ thuộc vào outcome của action hiện tại.
- **Parallelizable work:** có thể làm đồng thời mà không tạo rework.
- **Critical path:** chuỗi quyết định ngày hoàn thành sớm nhất.

Không ghi một dependency chung chung “chờ platform”. Ghi deliverable cụ thể, owner, due date và điều kiện chấp nhận.

### 13.3. Tránh dependency cycle

Nếu A chờ B, B chờ C, C lại chờ A:

1. Xác định quyết định nào thực sự blocking.
2. Tạo minimal contract hoặc prototype.
3. Chỉ định decision owner.
4. Tách phần có thể triển khai độc lập.
5. Đặt checkpoint ngắn để phá vòng.

### 13.4. Interim control khi dependency trễ

Nếu giải pháp dài hạn phụ thuộc vendor hoặc migration:

- Xác định biện pháp tạm thời.
- Ghi owner vận hành biện pháp.
- Đặt expiry/review date.
- Định nghĩa trigger rollback/escalation.
- Đánh giá side effects và residual risk.

Interim control phải được theo dõi như một công việc thực sự, không phải một câu trong comment.

## 14. Acceptance criteria: định nghĩa hoàn thành trước khi bắt đầu

Action item cần nói rõ **điều gì phải đúng để được nghiệm thu**. Nếu chỉ định nghĩa khi gần xong, tiêu chí có thể bị điều chỉnh để ticket dễ đóng.

### 14.1. Mẫu acceptance

> Khi **[điều kiện/sự kiện]**, hệ thống phải **[hành vi]** trên **[scope]**, trong **[ngưỡng/time window]**, và không vi phạm **[guardrail]**. Bằng chứng là **[test/metric/exercise]**, được xác nhận bởi **[verifier]**.

Ví dụ:

> Khi provider trả 429 hoặc timeout, payment service không gửi quá retry budget đã duyệt cho mỗi logical operation; stable idempotency reference được giữ qua attempts; unknown outcome được ghi durable và reconciliation có thể xác định final state. Integration tests và game day phải chứng minh không tạo duplicate payment effect.

### 14.2. Các lớp acceptance

| Lớp | Câu hỏi | Evidence |
|---|---|---|
| **Functional** | Logic mới có đúng contract? | Unit/integration/contract tests. |
| **Data correctness** | Không mất/trùng/sai state? | Ledger reconciliation, invariants, audit. |
| **Performance/capacity** | Có giữ latency/headroom? | Load test, saturation metrics, benchmark. |
| **Security/privacy** | Quyền và dữ liệu được bảo vệ? | Security review, access test, audit. |
| **Operational** | On-call dùng được? | Runbook exercise, alert routing test. |
| **Rollout/recovery** | Có thể canary/rollback an toàn? | Deployment test, rollback drill. |
| **Effectiveness** | Rủi ro gốc có giảm? | Game day, production observation, trend. |

Không phải action nào cũng cần mọi lớp. Chọn các lớp phù hợp với risk statement và ghi rõ vì sao.

### 14.3. Acceptance criteria khác task checklist

Checklist mô tả các bước thực hiện; acceptance mô tả outcome cuối cùng. “Tạo dashboard”, “merge PR”, “viết runbook” là deliverables. Chúng chưa chứng minh dashboard đúng, code an toàn hoặc runbook có thể thực hiện.

### 14.4. Không dùng “không còn incident” làm acceptance duy nhất

Incident có thể hiếm. Acceptance nên kiểm chứng control trong test/game day và metric leading indicator. Recurrence trend là lagging evidence được theo dõi dài hạn.

## 15. Effectiveness evidence và verifier

Implementation complete không đồng nghĩa risk reduced. Cần người xác nhận evidence phù hợp.

### 15.1. Các dạng evidence

- Test output có scenario, expected/actual và environment.
- PR/config/deployment reference.
- Dashboard/metric trước và sau.
- Alert test và notification route.
- Game day report.
- Reconciliation/audit result.
- Runbook exercise và rubric.
- Business/security/data sign-off.
- Production observation trong time window đại diện.

### 15.2. Verifier cần độc lập phù hợp

Với action nhỏ, owner có thể tự xác nhận unit tests. Với thay đổi có data/security/financial impact, cần verifier/approver phù hợp và evidence độc lập hơn. Tránh để người thực hiện duy nhất quyết định mọi tiêu chí đã đạt.

### 15.3. Evidence phải trả lời câu hỏi nào?

1. Đã thay đổi gì?
2. Thay đổi áp dụng ở đâu và cho cohort nào?
3. Test trong điều kiện nào?
4. Kết quả kỳ vọng và thực tế?
5. Có side effects hoặc scope chưa cover?
6. Residual risk nào còn?
7. Ai đã xác nhận và ngày nào?

### 15.4. Khi evidence không đủ

Giữ state ở Verifying hoặc chuyển lại In Progress. Ghi phần chưa xác minh, owner và next review. Không đổi acceptance sau khi test fail chỉ để đóng action; nếu scope/approach thay đổi, tạo decision record và approval.

## 16. Workflow trạng thái action item

Một workflow rõ giúp phân biệt đề xuất, công việc đã cam kết, thay đổi đã triển khai và kết quả đã được xác minh.

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Triaged: Risk / scope reviewed
    Triaged --> Planned: Owner + due date + acceptance
    Planned --> InProgress: Capacity committed
    InProgress --> Blocked: Dependency / decision unavailable
    Blocked --> InProgress: Blocker resolved
    InProgress --> Implemented: Change deployed
    Implemented --> Verifying: Acceptance evidence collected
    Verifying --> Done: Verifier approves
    Verifying --> InProgress: Criteria not met
    Triaged --> AcceptedRisk: Authorized risk decision
    Planned --> AcceptedRisk: Authorized risk decision
    AcceptedRisk --> Triaged: Reassessment / risk changes
    Done --> [*]
~~~

### 16.1. Định nghĩa trạng thái

| Trạng thái | Ý nghĩa | Điều kiện vào |
|---|---|---|
| **Proposed** | Finding đã tạo đề xuất, chưa cam kết. | Có source/finding sơ bộ. |
| **Triaged** | Đã xác nhận risk, scope, objective và priority. | Có rationale và decision. |
| **Planned** | Có owner, due date, estimate, acceptance và dependencies. | Capacity/roadmap đã xem xét. |
| **In Progress** | Công việc đang được thực hiện. | Owner/contributors bắt đầu. |
| **Blocked** | Không thể tiến triển vì blocker cụ thể. | Có blocker, owner và next review. |
| **Implemented** | Thay đổi đã triển khai ở scope dự kiến. | Có implementation evidence. |
| **Verifying** | Đang kiểm tra acceptance/effectiveness. | Test/metric/game day đang chạy. |
| **Done** | Acceptance đạt và verifier xác nhận. | Evidence lưu, residual risk được ghi. |
| **Accepted Risk** | Có thẩm quyền quyết định chưa thực hiện action. | Có rationale, approver, expiry/review. |
| **Cancelled/Merged** | Action không còn riêng hoặc đã thay thế. | Có link và lý do. |

### 16.2. Không bỏ qua trạng thái

- Proposed không có nghĩa đã cam kết.
- Planned không có nghĩa đã bắt đầu.
- Implemented không có nghĩa effectiveness đã được xác minh.
- Blocked không có nghĩa được dừng theo dõi.
- Accepted Risk không có nghĩa risk đã biến mất.
- Done không có nghĩa mọi follow-up liên quan đã hoàn tất.

### 16.3. Trạng thái cần timestamp

Giữ các mốc:

- created_at / triaged_at / planned_at.
- started_at / blocked_at / unblocked_at.
- implemented_at / verifying_at / verified_at.
- due_at / completed_at / accepted_risk_until.

Timestamp cho phép phân tích lead time, cycle time, blocked time và aging. Dùng timezone thống nhất; lưu người thay đổi state và lý do.

## 17. Review cadence và cơ chế theo dõi

Action item cần được xem xét theo nhịp phù hợp mức rủi ro, không chỉ khi có postmortem tiếp theo.

| Nhịp | Nội dung review | Người tham gia thường gặp |
|---|---|---|
| **Mỗi ngày trong incident/critical follow-up** | Containment, action khẩn, owner, blocker, risk trong 24–72 giờ. | IC/service owner/SRE. |
| **Hàng tuần** | High-priority actions, due dates, blocked items, capacity và escalation. | Action owners/team leads. |
| **Hàng tháng** | Portfolio, overdue risk, dependency conflicts, evidence verification. | Reliability lead/engineering managers. |
| **Hàng quý** | Recurrence, control effectiveness, accepted risk, roadmap/capacity. | Service owners/leadership/risk owners. |
| **Sau major change/incident mới** | Reassess assumptions, scope, priorities và controls. | Owner + reviewer/approver liên quan. |

### 17.1. Agenda review hàng tuần

1. Actions P1/high đến hạn trước kỳ review tiếp theo.
2. Actions quá hạn hoặc sắp quá hạn.
3. Blockers và quyết định đang chờ.
4. Owner/contributor capacity và WIP.
5. Acceptance/evidence cần verifier.
6. Interim controls sắp hết hạn.
7. Risk mới hoặc incident recurrence.
8. Actions có thể gộp/đóng/đưa lại vào triage.

### 17.2. Review theo exception

Không cần đọc từng ticket trong cuộc họp. Dashboard/list view nên làm nổi bật:

- Priority high/critical.
- Due soon/overdue.
- Blocked quá thời gian quy định.
- Không có update gần đây.
- Owner chưa xác nhận.
- Implemented nhưng chưa verifying.
- Accepted risk sắp hết hạn.

Cuộc họp tập trung vào **quyết định, dependency và risk**, không đọc lại description.

### 17.3. Asynchronous update

Một cập nhật ngắn nên trả lời:

~~~text
Action:
Owner:
State:
Completed since last update:
Next deliverable:
Due date:
Blocker / decision needed:
Risk while waiting:
Evidence:
Next review:
~~~

Không dùng “80% complete” nếu không có milestone/evidence. Nói rõ deliverable đã hoàn thành và phần còn lại.

## 18. Quản lý blocker và escalation

Blocker là trạng thái cần quản lý, không phải lý do để action biến mất khỏi backlog.

### 18.1. Phân loại blocker

| Loại blocker | Ví dụ | Cách xử lý |
|---|---|---|
| **Technical unknown** | Chưa biết provider có hỗ trợ idempotency lookup. | Timebox spike/POC, gán người trả lời. |
| **Dependency** | Chờ schema/API từ nhóm khác. | Ghi deliverable, owner, needed-by date. |
| **Capacity** | Owner bị kéo vào incident khác. | Replan, đổi owner hoặc escalate priority trade-off. |
| **Approval** | Chờ security/business approval. | Xác định decision owner và deadline quyết định. |
| **Environment** | Không có sandbox/load-test environment. | Tạo phương án kiểm thử an toàn hoặc xin capacity. |
| **Vendor** | Chờ support/quota/contract. | Vendor owner, escalation path và interim control. |
| **Scope conflict** | Hai nhóm không thống nhất behavior. | Decision record và escalation tới service/product owner. |

### 18.2. Blocker record

Mỗi blocker ghi:

- Điều gì đang chặn?
- Từ khi nào?
- Ai có thể gỡ?
- Cần quyết định/deliverable nào?
- Hạn cần có câu trả lời?
- Hậu quả nếu chậm?
- Interim control nào đang hoạt động?
- Next escalation/review time?

### 18.3. Escalation theo thời gian và risk

Ví dụ policy:

- Blocker critical ảnh hưởng hard deadline: escalate ngay tới decision owner.
- High-risk action bị blocked qua một review cycle: escalate tới engineering/service lead.
- Dependency không phản hồi trong SLA nội bộ: chuyển tới manager/partner owner.
- Due date có nguy cơ trượt: báo trước khi trượt, kèm options và impact.

Thời gian cụ thể do tổ chức định nghĩa; không áp một SLA giống nhau cho mọi action.

### 18.4. Escalation không phải blame

Thông điệp escalation nên nêu:

1. Risk/action đang bị ảnh hưởng.
2. Blocker và evidence.
3. Thời gian tác động tới due date.
4. Options (re-scope, capacity, alternate design, interim guard).
5. Decision cần ai đưa ra và trước khi nào.

Không chỉ gửi “team X chậm”. Mục tiêu là gỡ rào cản và làm rõ trade-off.

## 19. Xử lý thay đổi scope, priority và deadline

Trong quá trình thực hiện, estimate có thể thay đổi. Cần cập nhật minh bạch thay vì giữ deadline cũ rồi để action quá hạn không có giải thích.

### 19.1. Khi scope tăng

- Tách phần bổ sung thành action mới hoặc milestone.
- Cập nhật risk/benefit và estimate.
- Xác định có làm thay đổi acceptance của action gốc không.
- Xin approval nếu thay đổi contract, data hoặc business outcome.
- Giữ liên kết parent risk/initiative.

### 19.2. Khi deadline cần thay đổi

Owner đề xuất trước due date nếu có thể, nêu:

- Lý do và evidence mới.
- Công việc đã hoàn thành.
- Effort/calendar time còn lại.
- Dependency/blocker.
- Risk trong thời gian gia hạn.
- Interim control.
- Ngày mới và approver.

Không sửa due date âm thầm. Lịch sử thay đổi là một phần audit trail.

### 19.3. Khi priority bị hạ

Phải ghi:

- Rủi ro nào đã giảm?
- Action khác đã thay thế control?
- Assumption nào thay đổi?
- Ai chấp nhận residual risk?
- Những công việc nào bị đẩy lên?

Priority thấp hơn không có nghĩa finding ban đầu sai; có thể risk context đã thay đổi.

### 19.4. Khi action không còn phù hợp

Có thể cancel/merge khi:

- Finding được chứng minh không đúng.
- Một action khác đã xử lý cùng risk.
- Thiết kế mới làm action không còn cần.
- Risk đã được chấp nhận có thẩm quyền.

Luôn ghi lý do và liên kết thay thế. Không xóa action để làm sạch dashboard.

## 20. Đóng action item có bằng chứng

Một action chỉ nên Done khi:

1. Thay đổi được triển khai đúng scope.
2. Acceptance criteria đã pass.
3. Verifier phù hợp đã xác nhận.
4. Evidence được lưu và có thể truy xuất.
5. Runbook/monitoring/ownership được cập nhật nếu cần.
6. Rollback hoặc fallback được kiểm tra khi phù hợp.
7. Residual risk và ongoing control owner được ghi.

### 20.1. Đóng action và đóng risk là hai việc khác nhau

Một action có thể hoàn tất nhưng residual risk vẫn tồn tại. Ví dụ alert overdue jobs đã triển khai; rủi ro queue backlog vẫn có thể xảy ra, nhưng đội phát hiện sớm hơn. Risk register cần phản ánh **risk đã giảm ở chiều detectability**, không ghi “risk resolved” nếu likelihood/impact chưa thay đổi.

### 20.2. Đóng parent initiative

Parent initiative chỉ Done khi:

- Tất cả milestones bắt buộc đạt.
- Các dependencies tích hợp.
- End-to-end acceptance đạt.
- Business/data/technical sign-offs cần thiết có đủ.
- Residual risk được ghi và chấp nhận đúng thẩm quyền.
- Ongoing ownership đã chuyển giao.

Nếu một milestone bị defer, parent vẫn mở hoặc được re-scope bằng decision record.

### 20.3. Handoff sau khi hoàn tất

Chuyển giao:

- Control owner và on-call owner.
- Runbook/dashboard/alert links.
- Maintenance/renewal/review cadence.
- Known limitations và residual risk.
- Rollback/disable procedure.
- Expiry của temporary controls.

Không để người implementer là người duy nhất biết cách vận hành control.

## 21. Accepted risk và temporary controls

Không phải action nào cũng có thể hoàn tất ngay. Khi tổ chức quyết định chấp nhận residual risk, cần có record chính thức.

### 21.1. Risk acceptance record

- Risk statement và scope.
- Existing controls và residual risk.
- Lý do chưa thực hiện action.
- Người có thẩm quyền chấp nhận.
- Người theo dõi risk.
- Expiry/review date.
- Trigger tái mở.
- Interim controls và owner.

### 21.2. Temporary control cần lifecycle

Ví dụ tắt batch trong peak:

- Ai được bật/tắt?
- Điều kiện nào cho phép gỡ?
- Khi nào phải review?
- Có side effect/backlog?
- Ai chịu trách nhiệm drain queue?
- Alert nào phát nếu control hết hạn?

Một temporary control không có expiry có thể trở thành operational debt.

### 21.3. Không biến blocked thành accepted risk

Blocked nghĩa là action đang bị cản và cần gỡ blocker. Accepted Risk là quyết định có thẩm quyền không thực hiện/hoãn action trong một khoảng thời gian. Hai trạng thái khác nhau và có governance khác nhau.

## 22. Đo lường chất lượng thực thi action items

Một chương trình action có thể có nhiều ticket nhưng ít thay đổi thực tế. Theo dõi **flow, ownership, aging, verification và risk outcome** để biết hệ thống thực thi có hiệu quả không.

| Metric | Câu hỏi | Cách diễn giải |
|---|---|---|
| **Owner coverage** | Bao nhiêu actions có accountable owner? | Tỷ lệ thấp cho thấy work chưa sẵn sàng. |
| **Acceptance coverage** | Bao nhiêu actions có acceptance criteria? | Không có tiêu chí thì khó nghiệm thu. |
| **Due-date coverage** | Bao nhiêu actions đã committed có due date? | Chỉ đo actions đã được triage/plan. |
| **Action aging** | Action tồn tại bao lâu trong từng state? | Tách proposed age khỏi committed work age. |
| **Cycle time** | Từ In Progress tới Done mất bao lâu? | Phân đoạn theo objective/priority/size. |
| **Blocked time** | Bao lâu action bị blocked? | Cho thấy dependency/decision bottlenecks. |
| **Overdue rate** | Bao nhiêu committed actions trễ hạn? | Xem theo risk weight và priority. |
| **Verification rate** | Bao nhiêu actions Done có evidence/verifier? | Không dùng trạng thái Done đơn thuần. |
| **Reopen rate** | Bao nhiêu actions bị mở lại vì acceptance fail? | Có thể phản ánh criteria/implementation chưa tốt. |
| **Time to first risk reduction** | Bao lâu tới guard đầu tiên hoạt động? | Hữu ích khi systemic fix dài. |
| **Residual risk trend** | Risk còn lại có giảm? | Cần liên kết action với risk register. |

### 22.1. Định nghĩa denominator rõ

Ví dụ owner coverage:

\[
\text{Owner coverage}=
\frac{\text{Committed actions có accountable owner}}
{\text{Tổng committed actions}}
\]

Không đưa mọi proposed idea chưa triage vào denominator nếu mục tiêu là đo chất lượng commitment. Có thể báo riêng proposed items chưa owner để theo dõi intake.

### 22.2. Cycle time và lead time

- **Lead time:** từ lúc finding/action được tạo tới khi Done.
- **Cycle time:** từ lúc bắt đầu thực hiện tới Done.
- **Blocked time:** tổng thời gian state Blocked.
- **Verification time:** từ Implemented tới Done.

Nếu lead time dài nhưng cycle time ngắn, vấn đề có thể nằm ở triage/capacity queue. Nếu verification time dài, acceptance/evidence hoặc test environment có thể là bottleneck.

### 22.3. Không dùng KPI để phạt owner

Action items có độ phức tạp và dependency khác nhau. Dùng metrics để tìm bottleneck hệ thống, không để xếp hạng cá nhân hoặc tạo động cơ:

- Hạ priority cho việc khó.
- Đặt due date phi thực tế.
- Chuyển state để che aging.
- Đóng ticket thiếu evidence.
- Tránh ghi finding để giữ KPI đẹp.

### 22.4. Đo theo risk-weighted backlog

Overdue count đơn thuần có thể làm một action nhỏ ngang với action xử lý data integrity. Báo cáo thêm:

- Số/score high-risk actions quá hạn.
- Thời gian exposure trong lúc chờ.
- Risk owner và interim control.
- Ngày escalation/review.
- Actions bị block bởi cùng dependency.

## 23. PromQL minh họa cho action workflow

Các metric sau là **tên giả định**. Cần export từ issue tracker/reporting pipeline và xác minh labels, update cadence, state semantics, denominator. Prometheus không tự hiểu ticket lifecycle.

### 23.1. Action counts theo state và priority

~~~promql
sum by (state, priority, objective) (
  action_items
)

sum by (owner_team, priority) (
  action_items_overdue
)

sum by (owner_team, blocker_type) (
  action_items{state="blocked"}
)
~~~

Nếu `action_items` là gauge count theo state, mỗi action chỉ được tính một lần ở đúng state. Không export cả state hiện tại và state lịch sử thành cùng series.

### 23.2. Owner/acceptance coverage

~~~promql
sum by (objective) (
  action_items{committed="true", accountable_owner="assigned"}
)
/
clamp_min(
  sum by (objective) (
    action_items{committed="true"}
  ),
  0.000001
)

sum by (objective) (
  action_items{acceptance="defined"}
)
/
clamp_min(
  sum by (objective) (
    action_items{state=~"planned|in_progress|blocked|implemented|verifying|done"}
  ),
  0.000001
)
~~~

Denominator phải dùng cùng scope và thời điểm snapshot. Khi mẫu số bằng 0, hiển thị no-data. Label dạng owner cá nhân có thể làm tăng cardinality; ưu tiên team/role.

### 23.3. Cycle time và blocked duration

~~~promql
histogram_quantile(
  0.50,
  sum by (le, priority, objective) (
    rate(action_cycle_time_seconds_bucket[30d])
  )
)

histogram_quantile(
  0.90,
  sum by (le, blocker_type) (
    rate(action_blocked_duration_seconds_bucket[30d])
  )
)
~~~

Histogram cần ghi event transition chính xác và mỗi action chỉ tạo một observation cho cycle hoàn tất. Nếu action được reopen, cần định nghĩa cycle mới hay giữ original lead time.

### 23.4. Verification backlog

~~~promql
sum by (objective, owner_team) (
  action_items{state="implemented"}
)

sum by (objective, owner_team) (
  action_items{state="verifying"}
)

sum by (objective) (
  action_items{state="done", verification="missing"}
)
~~~

Nếu Done nhưng verification missing, đó là data-quality/process exception cần review, không phải mặc định một metric bình thường.

## 24. SQL theo dõi owner, due date và state transitions

Các truy vấn dưới đây dùng **schema PostgreSQL giả định**:

- action_items: action_id, title, incident_id, objective, priority, state, accountable_owner, owner_team, created_at, planned_at, started_at, due_at, implemented_at, verified_at, completed_at, accepted_risk_until.
- action_state_events: action_id, from_state, to_state, changed_at, changed_by, reason, blocker_type.

### 24.1. Actions thiếu owner hoặc due date

~~~sql
SELECT
    action_id,
    title,
    objective,
    priority,
    state,
    accountable_owner,
    due_at
FROM action_items
WHERE state IN (
    'planned', 'in_progress', 'blocked',
    'implemented', 'verifying'
)
  AND (
      accountable_owner IS NULL
      OR due_at IS NULL
  )
ORDER BY priority, created_at;
~~~

Đây là exception report. Có thể có ngoại lệ được phê duyệt, nhưng cần ghi lý do và ngày xử lý; không âm thầm bỏ qua.

### 24.2. Actions quá hạn và số ngày trễ

~~~sql
SELECT
    action_id,
    title,
    priority,
    state,
    accountable_owner,
    due_at,
    CURRENT_DATE - due_at::date AS days_overdue
FROM action_items
WHERE state NOT IN ('done', 'cancelled', 'merged', 'accepted_risk')
  AND due_at < CURRENT_TIMESTAMP
ORDER BY
    CASE priority
      WHEN 'critical' THEN 1
      WHEN 'high' THEN 2
      WHEN 'medium' THEN 3
      ELSE 4
    END,
    days_overdue DESC;
~~~

Blocked actions vẫn xuất hiện trong report vì blocker không làm biến mất residual risk. Thêm blocker owner/review date trong báo cáo chi tiết.

### 24.3. Thời gian ở từng trạng thái

~~~sql
SELECT
    action_id,
    to_state,
    changed_at,
    LEAD(changed_at) OVER (
      PARTITION BY action_id
      ORDER BY changed_at
    ) AS next_transition_at,
    EXTRACT(
      EPOCH FROM (
        LEAD(changed_at) OVER (
          PARTITION BY action_id
          ORDER BY changed_at
        ) - changed_at
      )
    ) AS state_duration_seconds
FROM action_state_events
ORDER BY action_id, changed_at;
~~~

Transition cuối chưa có next_transition_at; có thể tính tới CURRENT_TIMESTAMP cho state hiện tại nhưng phải phân biệt observation đang mở. Nếu event bị ghi trùng/out-of-order, cần chuẩn hóa event log trước.

### 24.4. Cycle time và verification lag

~~~sql
SELECT
    action_id,
    priority,
    objective,
    EXTRACT(EPOCH FROM (completed_at - started_at)) / 86400.0
      AS cycle_days,
    EXTRACT(EPOCH FROM (verified_at - implemented_at)) / 86400.0
      AS verification_days,
    EXTRACT(EPOCH FROM (completed_at - created_at)) / 86400.0
      AS lead_days
FROM action_items
WHERE completed_at IS NOT NULL
  AND started_at IS NOT NULL
ORDER BY completed_at DESC;
~~~

Nếu verified_at null, verification_days phải là null/unknown, không được thay bằng 0. Cần thống nhất completed_at chỉ được ghi sau khi verifier chấp nhận.

### 24.5. Accepted risks sắp hết hạn

~~~sql
SELECT
    action_id,
    title,
    accountable_owner,
    accepted_risk_until
FROM action_items
WHERE state = 'accepted_risk'
  AND accepted_risk_until IS NOT NULL
  AND accepted_risk_until <= CURRENT_TIMESTAMP + INTERVAL '14 days'
ORDER BY accepted_risk_until;
~~~

Chu kỳ 14 ngày là ví dụ. Risk critical có thể cần review sớm hơn. Accepted risk thiếu expiry/review date cần được đưa vào exception report.

## 25. Mẫu action item hoàn chỉnh

~~~yaml
action_id: ACT-PAY-042
title: 'Quản lý payment timeout bằng stable reference và reconciliation'
source:
  incident_id: INC-PAY-184
  finding_id: FIND-07
  evidence:
    - '640 logical operations có unknown outcome trong incident'
    - 'Provider timeout có thể xảy ra sau khi capture'
risk:
  statement: >-
    Khi response payment timeout sau provider capture,
    service có thể không biết final outcome và người dùng có thể gửi lại,
    tạo duplicate side effect hoặc trạng thái đơn không nhất quán.
  scope:
    service: payment
    journeys:
      - checkout
      - order_confirmation
    providers:
      - provider-a
objective:
  primary: prevention
  secondary:
    - mitigation
    - detection
outcome:
  description: 'Mọi logical payment operation có reference bền vững và trạng thái cuối có thể đối soát.'
owner:
  accountable: 'Payment service owner'
  assignee: 'Payment backend engineer'
  contributors:
    - 'API gateway owner'
    - 'Data platform engineer'
  reviewer: 'Payment technical lead'
  verifier: 'Reliability lead'
approvers:
  business: 'Payment product owner'
  data: 'Payment data owner'
priority: high
planning:
  estimate:
    low_engineer_days: 8
    high_engineer_days: 14
  committed_due_at: '2026-12-18'
  next_review_at: '2026-12-08'
  dependencies:
    - 'Provider status lookup contract'
    - 'Stable logical operation ID'
acceptance:
  - 'Stable reference không đổi qua retries'
  - 'Timeout sau capture chuyển operation sang pending/unknown'
  - 'Reconciliation cập nhật final state idempotently'
  - 'Không tạo duplicate payment effect trong partial-failure tests'
effectiveness:
  - 'Game day timeout-after-capture xác định final state'
  - 'Không còn overdue unknown outcome trong test cohort'
  - 'Checkout journey không vượt SLO guard đã duyệt'
state: planned
evidence:
  implementation: ''
  tests: ''
  game_day: ''
  verifier_signoff: ''
residual_risk:
  description: 'Provider outage kéo dài vẫn có thể làm operation pending'
  owner: 'Payment risk owner'
  review_at: '2027-01-15'
~~~

Đây là ví dụ quản lý công việc, không phải schema runtime. Tên trường cần map theo issue tracker thực tế. Không ghi secret hoặc raw customer/payment data vào YAML/ticket.

## 26. Case study: từ postmortem tới action có owner và due date

### 26.1. Sự cố

Một payment provider tăng latency trong giờ cao điểm. Gateway và worker cùng retry; pool outbound bị bão hòa. Một số giao dịch đã được provider capture nhưng response timeout. On-call giảm concurrency và rollback client config. Tài nguyên ổn định nhưng 640 logical operations vẫn ở trạng thái unknown, chưa có owner reconciliation rõ.

Các số liệu giả định:

| Chỉ số | Baseline | Incident |
|---|---:|---:|
| Logical payment operations/s | 250 | 270 |
| Provider attempts/s | 260 | 1.080 |
| Checkout on-time success | 99,7% | 82% |
| Unknown outcomes | 3 | 640 |
| Outbound pool pending | 2 | 180 |
| MTTD | — | 6 phút |
| Time to diagnosis | — | 14 phút |

### 26.2. Findings và actions

| Finding | Action | Accountable owner | Due date minh họa |
|---|---|---|---|
| Retry policy nhiều tầng, không budget. | Chuẩn hóa retry budget theo logical operation. | Payment service owner | 12/12 |
| Timeout sau capture không xác định state. | Stable reference + reconciliation worker. | Payment data owner | 18/12 |
| Pool dùng chung dependency. | Payment bulkhead và concurrency cap. | Platform owner | 15/12 |
| Alert chỉ nhìn HTTP errors/CPU. | Alert attempts/op, unknown overdue và pool pending. | Observability owner | 08/12 |
| Runbook không hướng dẫn unknown payment. | Thêm triage/status inquiry/reconciliation procedure. | Incident program owner | 10/12 |
| Không test partial failure. | Game day timeout-after-capture/duplicate callback. | Reliability lead | 20/12 |

Ngày là ví dụ. Deadline thật phải được owner xác nhận theo capacity, vendor contract, release window và acceptance.

### 26.3. Chia parent initiative thành milestones

Parent: **Payment outcome correctness**.

| Milestone | Deliverable | Owner | Exit criteria |
|---|---|---|---|
| M1 | Stable logical operation reference | Payment owner | Same reference across attempts; contract test pass. |
| M2 | Durable pending/unknown state | Data owner | Timeout-after-capture giữ đúng state; audit trail đầy đủ. |
| M3 | Reconciliation worker | Payment data owner | Idempotent final-state update; retry-safe. |
| M4 | Detection/alert | Observability owner | Alert phát khi unknown vượt deadline, đúng route. |
| M5 | Runbook/game day | Reliability lead | Người trực xử lý scenario và xác nhận recovery. |

### 26.4. Cách review tuần đầu

**Ngày 1:** Payment owner xác nhận scope và stable reference contract; data owner kiểm tra provider lookup; SRE xác định metric cần instrument.

**Ngày 3:** Spike xác nhận provider API có thể truy vấn status; nếu không, escalation tới vendor owner và đề xuất alternate reconciliation path.

**Ngày 5:** Alert đầu tiên có thể được triển khai; verifier chạy test overdue unknown và xác nhận route.

**Ngày 7:** Review action nào đã có guard, action nào blocked; nếu provider dependency trễ, giữ quarantine/manual reconciliation có owner và review date.

Không báo “đã xử lý xong” vì alert đã phát. Parent initiative vẫn mở tới khi payment state/reconciliation và game day đạt criteria.

### 26.5. Khi due date trượt

Giả sử reconciliation worker trễ 1 tuần vì provider status lookup chưa có. Owner cần cập nhật:

- Phần đã hoàn thành: stable reference và durable pending state.
- Blocker: provider chưa xác nhận lookup contract.
- Risk trong lúc chờ: unknown operations có thể cần manual review.
- Interim control: reconciliation run theo batch có approval, audit và idempotency.
- Quyết định cần: vendor escalation hoặc alternate source of truth.
- Due date mới: sau khi dependency được xác nhận.
- Approver: payment risk owner/business owner theo policy.

Due date mới không xóa lịch sử trễ; nó ghi lại một quyết định replan dựa trên thông tin mới.

## 27. Mẫu cập nhật tiến độ và escalation

### 27.1. Cập nhật định kỳ

~~~text
Action ID:
Title:
Accountable owner:
State:
Committed due date:
Completed since last update:
Next deliverable:
Estimate remaining:
Dependency / blocker:
Risk while waiting:
Interim control:
Decision needed:
Evidence link:
Next review:
~~~

### 27.2. Mẫu escalation

~~~text
Subject: Decision needed — ACT-PAY-042 provider lookup dependency

Risk:
Payment operations có thể tiếp tục ở trạng thái unknown sau timeout.

Current status:
Stable reference và durable pending state đã hoàn tất.
Reconciliation worker đang blocked vì provider chưa xác nhận status lookup.

Impact on plan:
Committed due date có nguy cơ trễ 5 ngày.

Options:
1. Escalate vendor support để xác nhận contract.
2. Dùng alternate source of truth đã được Data owner duyệt.
3. Duy trì manual reconciliation có kiểm soát trong thời gian chờ.

Decision needed:
Chọn option và người phê duyệt trước [decision deadline].

Interim control:
Quarantine unknown outcomes; không hướng dẫn user retry khi chưa xác minh.

Owner:
Payment service owner
~~~

Thông điệp này nêu risk, evidence, options và quyết định cần có. Nó không biến blocker thành đánh giá cá nhân hoặc nhóm.

## 28. Runbook vận hành action item sau postmortem

~~~text
1. CAPTURE
   Link incident, finding, evidence, impact and timeline.

2. DEFINE RISK
   Write trigger, weakness, propagation and user/business outcome.

3. FORM ACTION
   One primary outcome, clear scope, measurable change.

4. SLICE
   Split large work into milestones with independent acceptance.

5. ASSIGN
   One accountable owner; name assignee, contributors, reviewer,
   approver, verifier and risk owner.

6. PLAN
   Estimate effort/calendar time, capacity, dependencies,
   critical path and committed due date.

7. ACCEPTANCE
   Define functional, data, performance, security and operational
   criteria relevant to the risk.

8. EXECUTE
   Track state, evidence, WIP, blockers and next deliverable.

9. ESCALATE
   Raise blocked decisions, capacity conflicts and deadline risk early.

10. VERIFY
    Test, game day or production evidence; reviewer signs off.

11. CLOSE / HANDOFF
    Record residual risk, control owner, runbook, review and expiry.

12. LEARN
    Reassess recurrence, action effectiveness and new findings.
~~~

### Checklist cho action owner

- [ ] Tôi hiểu incident/finding và risk statement gốc?
- [ ] Action có outcome chính và scope rõ?
- [ ] Việc đã được chia nhỏ đủ để estimate/verify?
- [ ] Tôi là accountable owner và có quyền điều phối?
- [ ] Assignee/contributors/reviewer/approver/verifier đã rõ?
- [ ] Capacity và due date đã được xác nhận?
- [ ] Dependencies có owner, needed-by date và workaround?
- [ ] Acceptance criteria có thể test?
- [ ] Evidence được lưu an toàn và có thể truy xuất?
- [ ] Blocker/priority/deadline changes có decision trail?
- [ ] Interim control có owner và expiry?
- [ ] Verifier đã xác nhận trước khi Done?
- [ ] Residual risk và ongoing control owner đã được handoff?

### Checklist cho người quản lý action portfolio

- [ ] Committed actions có owner và due date?
- [ ] High-risk overdue/blocked actions được review?
- [ ] Capacity/WIP có phù hợp throughput thực tế?
- [ ] Dependencies cross-team có decision owner?
- [ ] Actions lớn có milestones và interim controls?
- [ ] Implemented actions có verification backlog rõ?
- [ ] Accepted risks có approver/expiry?
- [ ] Reopened/cancelled/merged actions giữ source links?
- [ ] Metrics không tạo động cơ đóng ticket hình thức?
- [ ] Recurrence/new incidents làm priority được reassess?

## 29. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| **Giao việc cho cả team.** | Không ai chịu trách nhiệm đầu-cuối. | Một accountable owner, contributors rõ. |
| **Assign mà không có xác nhận.** | Người nhận không có capacity hoặc quyền. | Commitment handshake trước khi Planned. |
| **Action là khẩu hiệu.** | Không biết phải làm gì và khi nào Done. | Động từ + scope + outcome + evidence. |
| **Một ticket ôm nhiều mục tiêu.** | Khó estimate, owner và nghiệm thu. | Chia thành actions/milestones. |
| **Chỉ có assignee, không có risk owner.** | Không ai quyết định residual risk. | Tách implementer và risk acceptance authority. |
| **Due date đặt theo cảm tính.** | Trễ hạn hoặc tạo cam kết giả. | Estimate, capacity, dependency và validation. |
| **Không phân biệt effort/calendar time.** | Roadmap thiếu vendor/wait/release time. | Ghi cả effort, elapsed và wait time. |
| **Blocked không có owner.** | Ticket đứng yên không có escalation. | Blocker owner, decision deadline, interim control. |
| **Implemented được coi là Done.** | Chưa chứng minh control hoạt động. | Verifying state và verifier evidence. |
| **Acceptance viết sau khi làm.** | Tiêu chí bị nới để dễ đóng. | Chốt trước khi bắt đầu. |
| **Đóng parent khi milestone đầu xong.** | Risk tổng thể chưa được giải quyết. | Parent acceptance và residual risk. |
| **Đổi due date âm thầm.** | Mất audit trail và cost of delay. | Replan có rationale/approval. |
| **Accepted risk vô thời hạn.** | Rủi ro bị quên. | Expiry/review date và trigger tái mở. |
| **Không handoff control.** | Không ai bảo trì sau khi implementer rời nhóm. | Ongoing owner, runbook và review cadence. |
| **KPI số ticket đóng.** | Khuyến khích đóng hình thức. | Đo verified outcome và risk reduction. |

## 30. Bài tập tự kiểm tra và đáp án

### Bài 1 — Từ finding thành action

Finding: alert chỉ nhìn queue depth tổng nên không phát hiện tenant nhỏ bị starvation. Viết một action có thể nghiệm thu.

**Đáp án mẫu:** Instrument oldest pending age theo tenant và priority; alert khi deadline budget bị vượt; kiểm thử với workload một tenant burst và xác nhận tenant khác phát cảnh báo đúng owner.

### Bài 2 — Chọn owner

Một action thay đổi payment state machine liên quan payment backend, data platform và API gateway. Có nên giao owner chung cho ba team?

**Đáp án:** Không. Chọn một accountable owner có quyền điều phối, ví dụ payment service owner; các nhóm còn lại là contributors/assignees cho deliverables riêng.

### Bài 3 — Owner và implementer

Owner không trực tiếp viết code. Có hợp lệ không?

**Đáp án:** Có. Owner chịu trách nhiệm đầu-cuối về outcome, dependency, due date và verification; implementer thực hiện phần kỹ thuật.

### Bài 4 — RACI

Ai nên chịu trách nhiệm cuối cùng cho acceptance của một action? Có thể có ba A?

**Đáp án:** Mỗi deliverable nên có một accountable owner. Có thể có nhiều R/C/I; nhiều A làm mờ trách nhiệm. Business/data/security approvers vẫn có quyền duyệt riêng theo policy.

### Bài 5 — Chia milestone

Action “tái kiến trúc payment reconciliation” cần 3 tháng. Chia thế nào?

**Đáp án mẫu:** Stable reference; durable pending state; reconciliation worker; overdue detection; runbook/game day. Mỗi milestone có owner, due date và acceptance riêng; parent vẫn mở.

### Bài 6 — Effort vs calendar

Action cần 6 engineer-days nhưng chờ vendor 3 tuần. Ghi due date thế nào?

**Đáp án:** Ghi effort 6 engineer-days và calendar time gồm 3 tuần chờ vendor, cộng implementation/test/release. Ghi vendor owner, needed-by date và interim control.

### Bài 7 — Capacity

Owner đang on-call và có hai action high-priority khác. Có nên giao thêm action với deadline tuần sau?

**Đáp án:** Chỉ khi capacity/priority được điều chỉnh và owner xác nhận. Nếu không, reassign, replan hoặc escalate trade-off; không tạo deadline giả.

### Bài 8 — Acceptance

“Dashboard đã tạo” có phải acceptance criteria đủ?

**Đáp án:** Không. Cần xác định metric semantics, scope, sample/coverage, threshold, alert route và test phát cảnh báo.

### Bài 9 — Implemented vs Done

PR đã merge và deploy nhưng chưa game day. Action đang ở state nào?

**Đáp án:** Implemented hoặc Verifying, tùy workflow; chưa Done nếu game day là acceptance requirement.

### Bài 10 — Blocker

Action bị blocked vì provider chưa trả lời. Cần ghi gì?

**Đáp án:** Blocker cụ thể, vendor owner, thời điểm bắt đầu, needed-by date, escalation path, impact lên due date, interim control và next review.

### Bài 11 — Due date trượt

Action trễ 5 ngày do dependency. Có nên chỉ đổi due date trong ticket?

**Đáp án:** Không. Ghi phần đã làm, blocker/evidence, risk while waiting, interim control, options, due date mới và approver.

### Bài 12 — Accepted risk

Action không đủ capacity và được chuyển Blocked. Có thể coi đó là risk acceptance không?

**Đáp án:** Không. Blocked là trạng thái công việc; Accepted Risk cần quyết định có thẩm quyền, rationale, expiry/review date và risk owner.

### Bài 13 — Parent initiative

M1 stable reference đã Done, M2–M5 chưa xong. Parent initiative có Done không?

**Đáp án:** Không. Parent vẫn mở; báo cáo riêng risk đã giảm ở M1 và residual risk còn lại.

### Bài 14 — Verifier

Người implementer tự xác nhận mọi acceptance cho thay đổi data integrity có đủ không?

**Đáp án:** Nên có verifier/data owner phù hợp độc lập để kiểm tra correctness, audit và reconciliation.

### Bài 15 — RACI và risk approval

Incident Commander có thể tự chấp nhận residual risk dài hạn sau incident không?

**Đáp án:** Chỉ nếu policy ủy quyền rõ. Thông thường IC điều phối response; risk acceptance lâu dài thuộc người có thẩm quyền theo risk policy.

### Bài 16 — Metrics

Tỷ lệ Done tăng nhưng recurrence không giảm và nhiều action thiếu evidence. Kết luận?

**Đáp án:** Số ticket đóng không chứng minh hiệu quả. Cần kiểm tra acceptance, verification, risk mechanism và control effectiveness.

### Bài 17 — WIP

Một owner có 12 actions In Progress, không action nào có next deliverable rõ. Nên làm gì?

**Đáp án:** Review WIP/capacity, ưu tiên, đóng hoặc chia việc; mỗi action cần next deliverable, blocker và due date. Giảm context switching.

### Bài 18 — Handoff

Action alert hoàn tất nhưng người implementer chuyển nhóm. Cần bàn giao gì?

**Đáp án:** Alert owner/route, dashboard, runbook, threshold rationale, maintenance/review cadence, known limitations, escalation và người tiếp nhận xác nhận.

### Bài 19 — Evidence không đủ

Test pass trên một region nhưng action áp dụng multi-region. Có thể Done không?

**Đáp án:** Chưa nếu acceptance yêu cầu toàn scope. Cần kiểm tra regions/cohorts còn lại hoặc ghi rõ residual scope và quyết định re-scope có phê duyệt.

### Bài 20 — Escalation

Một dependency team không phản hồi, due date còn ba ngày và interim control sắp hết hạn. Thông tin escalation cần có?

**Đáp án:** Risk/action, dependency/deliverable, evidence và thời gian chờ, impact lên due date, interim-control expiry, options, decision needed, decision owner và deadline trả lời.

## 31. Kết luận

**Bài học sau sự cố chỉ trở thành cải tiến khi được chuyển thành công việc có outcome, một accountable owner, hạn thực tế và bằng chứng nghiệm thu.** Hãy giữ liên kết finding/risk với action; viết action bằng thay đổi quan sát được; chia công việc lớn thành milestones; phân biệt owner, implementer, contributor, reviewer, approver và verifier.

Due date cần dựa trên estimate, capacity, dependency, critical path, release/validation time và cost of delay. Theo dõi state, WIP, blocker và escalation theo nhịp rõ ràng. Khi scope hoặc deadline thay đổi, ghi rationale và decision trail. Khi công việc được triển khai, kiểm tra acceptance/effectiveness; chỉ Done sau khi verifier xác nhận evidence và control được handoff cho owner vận hành.

Một action register tốt không phải danh sách tên người và ngày tháng. Nó là **cơ chế bảo đảm tổ chức thực hiện lời hứa cải tiến**: ai làm, thay đổi điều gì, vì sao cần làm, khi nào phải có kết quả, điều gì có thể chặn và bằng chứng nào chứng minh rủi ro đã giảm. Khi cơ chế này hoạt động, postmortem không dừng ở hiểu biết; nó dẫn tới thay đổi bền vững trong cách dịch vụ được thiết kế, vận hành và phục hồi.

