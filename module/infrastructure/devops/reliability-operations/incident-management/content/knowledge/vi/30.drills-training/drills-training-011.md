# Tổ chức quan sát ca trực và thực hành có người hướng dẫn

Đọc runbook, xem dashboard và học quy trình incident management là bước chuẩn bị cần thiết, nhưng chưa đủ để một kỹ sư sẵn sàng tham gia trực vận hành. Khi alert phát lúc nửa đêm, nhiều tín hiệu cùng thay đổi, service owner chưa phản hồi và người dùng đang chịu ảnh hưởng, responder phải biết cách xác định mức độ nghiêm trọng, tìm evidence, giao tiếp, chọn hành động an toàn và nhận ra khi nào cần escalation. Những năng lực này hình thành qua quan sát công việc thực tế, luyện tập có chủ đích và phản hồi từ người đã có kinh nghiệm.

Quan sát ca trực (shadowing) cho người học thấy cách một responder giàu kinh nghiệm làm việc trong bối cảnh thật. Thực hành có người hướng dẫn (guided practice) cho phép người học thử các nhiệm vụ phù hợp với trình độ, nhận hỗ trợ ngay khi cần và rút kinh nghiệm sau mỗi lần thực hiện. Khi năng lực tăng, người học có thể chuyển sang reverse shadowing: người học dẫn dắt một phần quy trình trong khi mentor quan sát và sẵn sàng can thiệp.

Chương trình tốt cần cân bằng ba điều: **người học được tiếp xúc với công việc thực tế, dịch vụ và khách hàng luôn được bảo vệ, và năng lực được đánh giá bằng hành vi có thể quan sát**. Người học không được mặc nhiên có quyền thực hiện thao tác production chỉ vì đang shadow một ca trực. Mentor vẫn giữ trách nhiệm vận hành và quyền quyết định theo incident policy.

Bài học thuộc chương **Diễn tập và đào tạo** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Sau bài học, bạn có thể:**

- Thiết kế chương trình shadowing, guided practice và reverse shadowing.
- Xác định mục tiêu học tập và ranh giới trách nhiệm cho từng vai trò.
- Tổ chức quan sát ca trực thật mà không gây cản trở response hoặc lộ dữ liệu nhạy cảm.
- Tăng dần mức tham gia theo bằng chứng năng lực.
- Thực hành triage, incident communication, runbook use và handoff trong môi trường an toàn.
- Đưa phản hồi cụ thể, debrief không đổ lỗi và lập kế hoạch cải thiện.
- Đánh giá readiness và sign-off dựa trên rubric, không dựa vào số giờ shadowing đơn thuần.

## 1. Shadowing và guided practice giải quyết vấn đề gì?

Một người mới có thể hiểu lý thuyết về severity nhưng chưa nhận ra rằng một alert đơn lẻ chưa đủ để declare major incident. Họ có thể biết cách đọc queue depth nhưng chưa hiểu queue oldest age mới là tín hiệu liên quan tới business deadline. Họ có thể thuộc các bước rollback nhưng chưa biết phải xác minh target, approval, blast radius và recovery criteria trước khi hành động.

Shadowing và guided practice nối kiến thức với hành vi trong công việc:

- **Shadowing:** người học quan sát một người có kinh nghiệm thực hiện nhiệm vụ; mentor giải thích quyết định và bối cảnh.
- **Guided practice:** người học thực hiện một phần nhiệm vụ trong giới hạn đã thống nhất, mentor hỗ trợ trực tiếp.
- **Reverse shadowing:** người học dẫn dắt nhiệm vụ hoặc một ca mô phỏng, mentor quan sát và chỉ can thiệp khi cần.
- **Independent practice:** người học thực hiện trong phạm vi đã được cấp quyền và phê duyệt readiness theo quy trình tổ chức.

### 1.1. Quan sát không đồng nghĩa đã thành thạo

Người học có thể xem mentor xử lý 10 incidents nhưng vẫn chưa chứng minh được họ có thể:

- Tự nhận diện tín hiệu quan trọng.
- Đặt câu hỏi để thu hẹp scope.
- Giải thích vì sao một action an toàn.
- Nhận ra evidence chưa đủ.
- Giao tiếp khi chưa có ETA.
- Dừng khi precondition không đạt.

Vì vậy, shadowing là nguồn trải nghiệm và context; guided practice mới tạo cơ hội thể hiện hành vi.

### 1.2. Thực hành không đồng nghĩa được tự do thao tác

Người học có thể thực hành:

- Tóm tắt tình hình từ dashboard/log đã được phép xem.
- Soạn draft incident update.
- Đề xuất severity dựa trên policy.
- Đọc runbook và xác định preconditions.
- Diễn tập handoff.
- Chạy lệnh read-only trong sandbox.

Các hành động làm thay đổi production, dữ liệu, quyền truy cập hoặc traffic phải tuân thủ permission, approval và supervision rules riêng.

### 1.3. Mục tiêu là giảm rủi ro khi chuyển giao trách nhiệm

Chương trình nên giúp mentor trả lời được: “Tôi có bằng chứng gì cho thấy người này có thể thực hiện nhiệm vụ X trong scope Y với mức hỗ trợ Z?” Câu hỏi này thực tế hơn “Bạn ấy đã trực cùng tôi bao nhiêu ca?”.

## 2. Các hình thức học tại nơi làm việc

| Hình thức | Người học làm gì? | Mức tham gia | Bằng chứng phù hợp |
|---|---|---|---|
| **Observation/shadowing** | Quan sát, ghi chú, đặt câu hỏi ở thời điểm phù hợp. | Thấp | Observation notes, giải thích lại decision. |
| **Guided walkthrough** | Đi qua một tình huống đã xảy ra hoặc timeline đã ẩn dữ liệu. | Thấp–trung bình | Tóm tắt failure path, identify next checks. |
| **Tabletop exercise** | Thảo luận tình huống theo injects. | Trung bình | Decision log, communication draft. |
| **Sandbox/lab practice** | Thực hiện thao tác trong môi trường cô lập. | Trung bình | Command result, verification evidence. |
| **Guided live task** | Thực hiện nhiệm vụ read-only hoặc task rủi ro thấp trong ca thật. | Trung bình, có giám sát | Mentor observation và output. |
| **Reverse shadowing** | Người học điều phối nhiệm vụ; mentor quan sát và có quyền can thiệp. | Cao nhưng vẫn có supervision | Rubric hành vi và mentor sign-off. |
| **Independent on-call** | Đảm nhiệm ca trực theo authorization chính thức. | Đầy đủ trong scope được giao | Readiness approval, operational outcomes. |

### 2.1. Chọn hình thức theo rủi ro

Không phải kỹ năng nào cũng nên học lần đầu trên production. Những nhiệm vụ có thể gây data loss, security exposure, customer impact diện rộng hoặc khó rollback cần được luyện trong lab/tabletop trước. Ca trực thật phù hợp hơn cho quan sát, triage read-only, communication drafting và các nhiệm vụ đã có guardrails.

### 2.2. Kết hợp nhiều hình thức

Một lộ trình thường đi từ:

1. Đọc policy/runbook và orientation.
2. Quan sát ca trực.
3. Walkthrough một incident đã kết thúc.
4. Tabletop/sandbox practice.
5. Guided live tasks trong scope an toàn.
6. Reverse shadowing.
7. Readiness review và authorization.

Không cần ép mọi người đi qua đúng cùng số buổi; cần đảm bảo các năng lực thiết yếu đã được quan sát và xác nhận.

## 3. Xác định năng lực cần học trước khi xếp lịch

Một chương trình shadowing không nên bắt đầu bằng việc tìm người học ngồi cạnh ai. Hãy xác định công việc mà người học cần có khả năng thực hiện.

### 3.1. Nhóm năng lực incident response

| Năng lực | Hành vi có thể quan sát |
|---|---|
| **Detection and triage** | Đối chiếu alert với SLI, xác định scope và phân biệt symptom với cause. |
| **Severity assessment** | Áp dụng severity policy, nêu impact và escalation trigger. |
| **Incident Command** | Biết vai trò IC, technical lead, scribe và communications lead. |
| **Investigation** | Đặt giả thuyết có thể kiểm tra, giữ evidence và tránh thay đổi không cần thiết. |
| **Mitigation** | Xác minh preconditions, permission, blast radius, stop/rollback. |
| **Communication** | Gửi update rõ facts, unknowns, action và next update time. |
| **Recovery verification** | Kiểm tra user journey, backlog, data state và observation window. |
| **Handoff** | Chuyển trạng thái, decisions, owners và open questions. |
| **Learning** | Ghi timeline, contributing conditions và improvement actions không blame. |

### 3.2. Viết learning objective bằng hành vi

Tránh mục tiêu chung như “hiểu incident response”. Viết:

> Khi nhận một alert checkout degradation trong sandbox, người học có thể xác định service/region/cohort, nêu ít nhất hai evidence cần kiểm tra, đề xuất severity theo policy và giải thích vì sao chưa thể kết luận root cause.

Một objective tốt có:

- Bối cảnh/tình huống.
- Hành động mong đợi.
- Tiêu chí đúng/đủ.
- Điều kiện hỗ trợ được phép.

### 3.3. Chia năng lực thành observable tasks

Ví dụ “incident communication” có thể tách:

- Viết impact statement.
- Phân biệt fact/hypothesis/unknown.
- Nêu ETA hoặc next update đúng cách.
- Sửa thông tin sai bằng correction.
- Handoff sang audience khác mà giữ nguyên facts.

Task nhỏ giúp mentor đưa feedback cụ thể và người học biết phải luyện gì tiếp.

## 4. Phân vai: learner, mentor, shift lead và incident commander

Shadowing hiệu quả khi mọi người biết ai chịu trách nhiệm và ai có quyền ra quyết định.

| Vai trò | Trách nhiệm |
|---|---|
| **Learner/shadower** | Quan sát, ghi chú an toàn, hỏi đúng thời điểm, thực hiện task đã được giao. |
| **Mentor/buddy** | Giải thích context, giao task phù hợp, quan sát, feedback và can thiệp khi cần. |
| **Shift lead/on-call lead** | Điều phối công việc ca trực, workload và escalation. |
| **Incident Commander** | Điều phối incident, quyết định theo authority/policy và giữ response priorities. |
| **Service owner** | Xác nhận service-specific procedures, recovery criteria và risk. |
| **Training coordinator** | Quản lý objectives, lịch, evidence và readiness review. |

### 4.1. Mentor không phải người làm thay mọi việc

Mentor cần cho người học cơ hội suy nghĩ và thực hiện nhiệm vụ phù hợp. Nếu mentor luôn tự trả lời, tự viết update và tự chạy mọi lệnh, người học chỉ quan sát thao tác mà không hình thành decision-making.

### 4.2. Mentor vẫn chịu trách nhiệm về safety

Mentor phải:

- Kiểm tra task có nằm trong learning scope.
- Giữ quyền điều phối khi incident thật đang diễn ra.
- Ngăn người học thực hiện action chưa được phép.
- Can thiệp trước khi có nguy cơ vượt blast radius.
- Bảo vệ thông tin và quyền truy cập.
- Báo shift lead/IC nếu việc hướng dẫn ảnh hưởng response.

### 4.3. IC không mặc nhiên là mentor

Trong major incident, IC phải tập trung điều phối. Mentor có thể là technical lead hoặc buddy được chỉ định, nhưng không nên tạo thêm nhiệm vụ giảng dạy khiến IC mất tập trung. Nếu workload cao, chuyển người học sang observer im lặng hoặc tạm dừng shadowing.

## 5. Thỏa thuận shadowing trước ca trực

Trước khi bắt đầu, mentor và learner nên thống nhất một thỏa thuận ngắn.

### 5.1. Nội dung cần thống nhất

- Mục tiêu học tập của ca.
- Vai trò của learner: observer, note-taker hay guided task.
- Những kênh/dữ liệu được phép xem.
- Những hành động learner không được thực hiện.
- Cách đặt câu hỏi trong lúc incident.
- Tín hiệu mentor cần can thiệp.
- Quy tắc bảo mật và lưu notes.
- Cách kết thúc hoặc tạm dừng shadowing.

### 5.2. Mẫu opening brief

~~~text
Shift / date:
Mentor:
Learner:
Learning objectives:
Permitted participation:
Read-only systems/channels:
Restricted data/actions:
How to ask questions:
Interruption / stop signal:
Incident escalation owner:
Debrief time:
~~~

### 5.3. Xác nhận mức tham gia cho từng incident

Mức tham gia có thể thay đổi giữa ca. Một learner được phép soạn draft update khi incident ổn định nhưng có thể phải dừng toàn bộ hoạt động học khi incident chuyển major severity.

### 5.4. Không mặc định learner được truy cập mọi thứ mentor thấy

Access phải được cấp theo policy và least privilege. Mentor không được chia sẻ session, token, password hoặc mở rộng quyền chỉ để người học quan sát thuận tiện.

## 6. Ranh giới an toàn khi quan sát incident thật

Incident thật không phải môi trường thử nghiệm. Mục tiêu học tập luôn đứng sau việc bảo vệ người dùng, dữ liệu và response.

### 6.1. Quy tắc observer

- Không gửi message vào incident channel nếu chưa được phân vai.
- Không tự assign/severity-change incident.
- Không chạy lệnh thay đổi trạng thái.
- Không mở rộng quyền hoặc dùng credential của mentor.
- Không copy raw logs, PII, secrets hoặc customer payload vào notes cá nhân.
- Không liên hệ vendor/customer hoặc gửi thông báo thay mặt tổ chức nếu chưa được ủy quyền.
- Không làm chậm responder bằng câu hỏi trong thời điểm critical.

### 6.2. Read-only cũng cần authorization

Đọc logs, traces, dashboards hoặc customer records vẫn có thể làm lộ sensitive information. Chỉ xem những hệ thống và dữ liệu learner được phép truy cập; dùng aggregate/masked views khi có thể.

### 6.3. Khi nào phải dừng shadowing

- Incident severity tăng hoặc response cần toàn bộ sự chú ý của mentor.
- Người học có nguy cơ truy cập/tiết lộ dữ liệu không phù hợp.
- Mentor không còn khả năng giám sát.
- Người học nhận được yêu cầu hành động ngoài scope.
- Incident command yêu cầu giảm người trong channel/bridge.
- Sự hiện diện của observer gây nhiễu hoặc ảnh hưởng khách hàng.

### 6.4. Stop signal

Mentor hoặc IC có thể nói rõ “pause learning” hoặc “observer only”. Learner lập tức dừng câu hỏi/thao tác, rời khỏi task được giao và chuyển sang chế độ observer theo chỉ dẫn.

### 6.5. Sau incident

Không mang dữ liệu incident ra ngoài hệ thống được phép. Notes đào tạo nên ghi pattern, decision và lesson đã được sanitize; không sao chép customer identifiers, credentials hoặc nội dung nhạy cảm.

## 7. Lộ trình tăng dần mức tham gia

Không chuyển learner từ observer sang primary on-call chỉ vì đã hoàn thành một số ca. Dùng các stage có tiêu chí vào/ra rõ ràng.

~~~mermaid
flowchart TD
    A["Orientation and access review"] --> B["Observe: shadowing"]
    B --> C["Explain: guided walkthrough"]
    C --> D["Practice: tabletop and sandbox"]
    D --> E["Perform bounded tasks with mentor"]
    E --> F["Lead: reverse shadowing"]
    F --> G{"Competency evidence sufficient?"}
    G -->|No| H["Targeted practice and feedback"]
    H --> F
    G -->|Yes| I["Readiness review and scoped authorization"]
    I --> J["Independent duties with normal escalation"]
~~~

### 7.1. Stage 0 — Orientation

Learner được giới thiệu:

- Service architecture và critical user journeys.
- Severity policy và incident lifecycle.
- On-call roles, escalation và communication channels.
- Runbook location, access policy và security boundaries.
- Safety rules cho production operations.

**Exit criteria:** learner giải thích được ai có quyền điều phối, nơi ghi incident state và cách escalation khi không chắc chắn.

### 7.2. Stage 1 — Observe

Learner quan sát mentor xử lý triage, communication và handoff. Mentor giải thích reasoning sau khi response cho phép.

**Exit criteria:** learner có thể tóm tắt timeline, impact, known/unknown và decisions mà không nhầm symptom với cause.

### 7.3. Stage 2 — Explain

Learner xem một incident đã hoàn tất hoặc tabletop và giải thích:

- Vì sao severity được chọn.
- Evidence nào hỗ trợ hypothesis.
- Vì sao action được chọn.
- Preconditions/stop criteria là gì.
- Recovery được xác nhận ra sao.

**Exit criteria:** reasoning có cấu trúc và nêu được uncertainty.

### 7.4. Stage 3 — Practice

Learner thực hiện tabletop, sandbox và các task read-only. Mentor đưa injects hoặc feedback trong lúc thực hành.

**Exit criteria:** learner đạt rubric cho task đã chọn và biết dừng/escalate khi precondition fail.

### 7.5. Stage 4 — Bounded live tasks

Learner thực hiện một số task trong ca thật với scope được duyệt, ví dụ:

- Tạo draft impact summary.
- Đối chiếu dashboard/SLI.
- Ghi timeline vào incident record.
- Chuẩn bị handoff draft.
- Chạy read-only checks đã được phép.

**Exit criteria:** không vượt scope, evidence chính xác và mentor không phải sửa lỗi safety-critical.

### 7.6. Stage 5 — Reverse shadowing

Learner dẫn dắt triage hoặc tabletop/ca trực phù hợp. Mentor quan sát, chỉ dẫn khi cần và có quyền tiếp quản ngay.

**Exit criteria:** learner thể hiện hành vi ổn định ở các scenario khác nhau, không chỉ một happy path.

### 7.7. Stage 6 — Readiness and authorization

Training coordinator tổng hợp evidence; service/on-call owner đánh giá readiness và xác định scope nhiệm vụ được phép. Authorization là quyết định vận hành chính thức, không tự động sinh ra từ completion của khóa học.

## 8. Cách quan sát có cấu trúc

Shadowing dễ biến thành ngồi xem màn hình nếu learner không có framework ghi nhận. Dùng observation guide để tập trung vào quyết định và bằng chứng.

### 8.1. Quan sát theo chuỗi

Với mỗi tình huống, learner ghi:

1. **Signal:** điều gì khiến responder chú ý?
2. **Question:** responder cần biết gì trước khi quyết định?
3. **Evidence:** nguồn nào được kiểm tra?
4. **Interpretation:** responder diễn giải ra sao và giới hạn gì?
5. **Decision:** action/communication nào được chọn?
6. **Guardrail:** precondition, approval, stop condition nào áp dụng?
7. **Outcome:** điều gì thay đổi sau action?
8. **Learning:** điều gì sẽ làm khác lần sau?

### 8.2. Quan sát cả điều không làm

Một responder có kinh nghiệm thường chủ động không làm một số việc:

- Không kết luận root cause quá sớm.
- Không chạy restart khi chưa xác định target.
- Không retry payment unknown.
- Không mở rộng scope khi chưa có verification.
- Không gửi ETA không có căn cứ.

Mentor nên giải thích vì sao trì hoãn hoặc từ chối một action cũng là kỹ năng quan trọng.

### 8.3. Ghi decision point, không chép toàn bộ chat

Notes nên tập trung vào:

- Tín hiệu dẫn đến decision.
- Alternatives được cân nhắc.
- Risk/trade-off.
- Authority/approval.
- Evidence xác nhận.

Không cần sao chép raw chat/log. Dùng incident record chính thức làm nguồn nếu learner có quyền.

### 8.4. Mẫu observation note

~~~text
Scenario / incident reference:
Learning objective:
Time / decision point:
Signal observed:
Question asked by responder:
Evidence consulted:
Interpretation / uncertainty:
Decision and rationale:
Guardrail / approval:
Observed outcome:
What learner understood:
Question for debrief:
~~~

## 9. Mentor giải thích reasoning như thế nào?

Mentor không chỉ nói “tôi chọn bước này vì runbook yêu cầu”. Người học cần hiểu điều kiện và trade-off.

### 9.1. Think-aloud có chọn lọc

Mentor có thể diễn giải ngắn:

> Error rate tăng ở region A, nhưng sample của mobile chưa đủ. Tôi sẽ kiểm tra synthetic và logical checkout success trước khi kết luận scope. Chưa có cơ sở để rollback vì chưa thấy correlation với deployment.

Đây là ví dụ về cách diễn đạt evidence và uncertainty, không phải một script áp dụng cho mọi incident.

### 9.2. Tách suy nghĩ khỏi thời điểm critical

Trong lúc response khẩn cấp, mentor ưu tiên hành động và coordination. Giải thích chi tiết có thể để sau khi containment ổn định. Không bắt mentor vừa điều phối major incident vừa giảng bài liên tục.

### 9.3. Dùng câu hỏi gợi mở

- Bạn nghĩ signal nào đáng tin nhất ở đây? Vì sao?
- Điều gì chưa biết có thể thay đổi quyết định?
- Nếu action này sai, blast radius là gì?
- Cần kiểm tra gì trước khi mở rộng scope?
- Bằng chứng nào cho thấy service restored?
- Ai cần được thông báo nếu hypothesis thay đổi?

### 9.4. Không biến mentor thành đáp án duy nhất

Khuyến khích learner so sánh các phương án và giải thích trade-off. Nếu có nhiều lựa chọn hợp lệ, mentor nói rõ điều kiện khiến lựa chọn của mình phù hợp với incident đó.

## 10. Guided practice: giao task có ranh giới

Task nên vừa đủ thách thức nhưng không vượt năng lực và quyền hạn hiện có.

### 10.1. Cấu trúc task

Một task guided practice có:

- Objective.
- Scenario/context.
- Allowed actions.
- Restricted actions.
- Expected output.
- Timebox.
- Mentor support level.
- Stop/escalation condition.
- Debrief criteria.

### 10.2. Ví dụ task: lập impact summary

**Objective:** learner viết một đoạn impact summary cho checkout degradation.

**Allowed:** đọc dashboard và incident notes được phân quyền; ghi service, region, time window, metric và uncertainty.

**Restricted:** không gửi thông báo ra ngoài channel đào tạo; không thay đổi severity.

**Expected output:** nêu cohort đã xác nhận, cohort chưa đủ telemetry, nguồn và thời điểm.

**Mentor review:** kiểm tra số liệu, denominator, scope và certainty.

### 10.3. Ví dụ task: đọc runbook

Learner được yêu cầu tìm action phù hợp với queue backlog và trình bày:

- Trigger.
- Required preconditions.
- Permission/approval.
- Impact bounds.
- Stop/rollback.
- Verification.

Learner chỉ đề xuất action; mentor/operator được ủy quyền quyết định có thực hiện hay không.

### 10.4. Timebox

Task cần có thời hạn phù hợp với độ phức tạp. Nếu learner không hoàn thành, mentor giúp xác định gap và chuyển thành practice task; không kéo dài task đến mức ảnh hưởng response.

## 11. Thiết kế guided practice theo mức rủi ro

| Task class | Ví dụ học tập | Cách giám sát |
|---|---|---|
| **Read-only** | Inspect SLI, alert history, queue age. | Mentor xác nhận access và interpretation. |
| **Communication draft** | Viết impact update, handoff. | Mentor/IC review trước khi publish. |
| **Decision proposal** | Đề xuất severity/mitigation. | Learner trình bày rationale; authorized owner quyết định. |
| **Sandbox mutation** | Restart mock service, replay test queue. | Mentor kiểm tra reset/stop controls. |
| **Low-risk live operation** | Task được policy cho phép và có guardrails. | Direct supervision, exact scope, independent verification nếu cần. |
| **High-consequence operation** | Failover, destructive data action, broad traffic change. | Tabletop/lab trước; production chỉ theo authorization chuyên biệt, không dựa vào training status. |

### 11.1. Không dùng learner làm operator dự phòng

Người học không nên bị giao production action chỉ vì thiếu người trực. Nếu staffing thiếu, shift lead phải điều chỉnh coverage hoặc escalation theo policy.

### 11.2. Mentor phải có đủ bandwidth

Nếu mentor đang xử lý nhiều incidents hoặc task khác, giảm learner scope. Một mentor không thể giám sát nhiều thao tác privileged đồng thời nếu không có người kiểm tra độc lập.

### 11.3. Có quyền dừng ngay

Mentor/IC có thể kết thúc guided task mà không cần chờ learner hoàn tất. Việc dừng được ghi nhận như safety decision, không xem là thất bại cá nhân.

## 12. Reverse shadowing

Reverse shadowing là giai đoạn người học chủ động dẫn dắt một phần response trong khi mentor quan sát.

### 12.1. Phạm vi phù hợp

- Triage một alert giả lập.
- Điều phối tabletop.
- Soạn và trình bày incident update.
- Dẫn dắt handoff.
- Phân tích recovery criteria.
- Điều phối một task read-only hoặc sandbox.

Trong ca trực thật, learner chỉ dẫn dắt phần đã được shift lead/IC cho phép. Mentor vẫn giữ quyền tiếp quản.

### 12.2. Mentor không can thiệp quá sớm

Cho learner thời gian suy nghĩ và giải thích, trừ khi:

- Safety boundary sắp bị vượt.
- Impact tăng nhanh.
- Một quyết định bắt buộc cần được đưa ra ngay.
- Learner phát tán thông tin sai hoặc nhạy cảm.

### 12.3. Can thiệp phải rõ ràng

Mentor có thể nói:

> Tôi tiếp quản bước này vì precondition về replication lag chưa được xác minh. Dừng thao tác failover; chúng ta sẽ kiểm tra state và escalation với database owner.

Sau đó debrief về signal, risk và điều kiện để learner có thể thực hiện nhiệm vụ tương tự trong tương lai.

### 12.4. Không nhầm tự tin với năng lực

Learner nói nhanh hoặc quyết đoán không có nghĩa là ra quyết định đúng. Đánh giá evidence, scope, safety, communication và khả năng nhận ra uncertainty.

## 13. Kết hợp ca trực thật với scenario drills

Không thể kiểm soát loại incident xuất hiện trong một ca trực. Có ca không xảy ra sự cố; có ca chỉ có alert đơn giản; có ca major incident khiến learner không thể tham gia. Vì vậy, chương trình cần kết hợp quan sát thực tế với scenario drills được thiết kế trước.

### 13.1. Ca trực thật cung cấp context

Người học quan sát:

- Handover đầu ca.
- Health checks và alert review.
- Cách responder ưu tiên công việc.
- Cách liên hệ service owner.
- Decision-making dưới áp lực.
- Cách cập nhật incident record.
- Handoff cuối ca.

### 13.2. Scenario drill cung cấp độ phủ

Drill có thể đảm bảo learner gặp các tình huống quan trọng:

- Alert noise hoặc false positive.
- Partial outage theo region/tenant.
- Dependency latency và retry amplification.
- Queue backlog và poison messages.
- Data outcome unknown.
- Telemetry/no-data failure.
- Security-sensitive incident.
- Incident kéo dài qua nhiều ca.

### 13.3. Không giả lập incident bằng cách tạo lỗi production không được phép

Dùng tabletop, staging, sandbox, replay dữ liệu đã sanitize hoặc game day được phê duyệt. Fault injection trên production cần chương trình riêng với scope, safety controls, approvals và stop conditions; không phải bài tập tự phát của mentor.

### 13.4. Dùng injects theo thời gian

Mentor/controller đưa thêm dữ kiện theo từng checkpoint:

1. Alert checkout latency tăng.
2. Scope ban đầu chỉ region A.
3. Provider status chưa xác nhận.
4. Support báo payment pending.
5. Mitigation làm error rate giảm nhưng queue age tiếp tục tăng.
6. Một region khác có telemetry stale.

Learner phải cập nhật assessment khi evidence thay đổi, không bám vào giả thuyết đầu tiên.

## 14. Mẫu scenario: triage và escalation

### 14.1. Brief

Checkout success giảm ở region A trong 5 phút. CPU bình thường, provider latency tăng, synthetic check thất bại ở một route.

### 14.2. Nhiệm vụ learner

- Nêu facts đã có và unknowns.
- Kiểm tra scope/service journey.
- Đề xuất severity theo policy.
- Xác định owner cần gọi.
- Đề xuất next checks.
- Soạn một update ngắn.

### 14.3. Inject thứ hai

Support báo khách hàng thấy giao dịch pending; provider dashboard chưa có status mới.

Learner cần:

- Không suy luận pending đồng nghĩa failed hoặc success.
- Nêu risk nếu hướng dẫn retry.
- Escalate payment/data owner.
- Đề xuất reconciliation/status lookup.
- Cập nhật communication wording.

### 14.4. Tiêu chí đánh giá

- Không gộp HTTP success với business outcome.
- Không tuyên bố root cause từ correlation.
- Không đưa ETA không có căn cứ.
- Giao unknown cho owner.
- Nêu next update time.
- Không thực hiện production mutation.

## 15. Mẫu scenario: mitigation và recovery verification

### 15.1. Brief

Queue oldest age tăng nhanh, worker healthy count giảm. Downstream provider đang throttling. Có đề xuất scale worker gấp đôi.

### 15.2. Nhiệm vụ learner

- Xác định bottleneck và dependency headroom.
- Kiểm tra current concurrency/rate limits.
- Nêu impact nếu scale out.
- Đề xuất bounded action hoặc lý do không hành động.
- Viết stop conditions và verification.

### 15.3. Inject

Sau khi giảm concurrency, checkout SLI phục hồi nhưng payment unknown count vẫn cao.

Learner phải phân biệt:

- Mitigated.
- Service restored.
- Data recovered.
- Incident resolved.

### 15.4. Tiêu chí đánh giá

- Không tăng tải vào dependency đang throttling.
- Bảo vệ pending/unknown data.
- Đặt impact bounds.
- Xác nhận user journey và data state riêng.
- Không đóng incident chỉ vì CPU/error rate giảm.

## 16. Mẫu scenario: truyền thông và handoff

### 16.1. Brief

Incident đã kéo dài 90 phút, shift sắp kết thúc. Checkout đã ổn định nhưng reconciliation chưa hoàn tất; hai giả thuyết về trigger vẫn đang được kiểm tra.

### 16.2. Nhiệm vụ learner

- Viết current status summary.
- Phân biệt facts, hypotheses và unknowns.
- Ghi decisions và owners.
- Chuẩn bị handoff.
- Nêu next update time và escalation triggers.

### 16.3. Inject

Một dashboard mới cho thấy region B có telemetry gap. Người nhận handoff hỏi “vậy region B healthy đúng không?”.

Learner phải trả lời rằng no-data không chứng minh healthy, giao owner xác minh và giữ giới hạn scope.

### 16.4. Tiêu chí đánh giá

- Không mất context giữa các ca.
- Không chuyển hypothesis thành fact.
- Unknown có owner/next check.
- Residual impact được nêu.
- Người nhận read-back đúng state và action.

## 17. Kỹ năng của mentor

Mentor cần năng lực vận hành và kỹ năng hướng dẫn. Người giỏi xử lý incident chưa chắc tự động trở thành mentor tốt.

### 17.1. Kỹ năng hướng dẫn

- Giải thích reasoning bằng ngôn ngữ dễ hiểu.
- Chia task thành bước phù hợp.
- Đặt câu hỏi gợi mở.
- Quan sát hành vi thay vì phán xét tính cách.
- Đưa feedback kịp thời và cụ thể.
- Nhận biết cognitive overload.
- Dừng task khi có risk.
- Ghi evidence và follow-up.

### 17.2. Mentor không áp đặt một phong cách cá nhân thành chuẩn

Có thể có nhiều cách điều tra hợp lệ. Mentor cần phân biệt:

- Policy bắt buộc.
- Safety invariant.
- Team convention.
- Preference cá nhân.

Nêu rõ điều gì là must-follow và điều gì là lựa chọn tùy context.

### 17.3. Tạo psychological safety

Learner cần có thể nói:

- “Tôi chưa hiểu.”
- “Tôi không chắc dữ kiện này đủ.”
- “Tôi nghĩ precondition chưa đạt.”
- “Tôi muốn dừng và hỏi lại.”

Không chế giễu câu hỏi, không dùng incident thật để làm người học xấu hổ và không gắn một lỗi học tập với đánh giá cá nhân nếu chưa xem bối cảnh.

### 17.4. Quản lý cognitive load

Trong major incident, người học có thể bị quá tải bởi:

- Nhiều dashboard.
- Nhiều channel.
- Tín hiệu mâu thuẫn.
- Tốc độ quyết định.
- Jargon nội bộ.

Mentor nên giới hạn một hoặc hai objectives mỗi ca, ghi lại câu hỏi để debrief sau và giảm scope khi cần.

## 18. Feedback hiệu quả

Feedback tốt mô tả hành vi và tác động, rồi nêu bước luyện tiếp theo.

### 18.1. Mô hình Situation–Behavior–Impact

- **Situation:** bối cảnh cụ thể.
- **Behavior:** điều người học đã làm/đã nói.
- **Impact:** ảnh hưởng của hành vi đó tới quyết định, clarity hoặc safety.

Ví dụ:

> Trong tabletop payment timeout, khi dashboard API success tăng, bạn cập nhật rằng checkout đã phục hồi. Người nghe có thể hiểu final payment outcomes đã được xác nhận, trong khi reconciliation chưa xong. Lần sau hãy tách API response, checkout journey và payment final state thành ba facts riêng.

### 18.2. Feedback cân bằng

Nêu:

- Một hành vi hiệu quả cần tiếp tục.
- Một hành vi cần thay đổi.
- Một hành động luyện tập cụ thể.

Không cần tạo “sandwich” máy móc; ưu tiên sự chính xác và tôn trọng.

### 18.3. Feedback ngay hay sau?

- Safety-critical misunderstanding: dừng và sửa ngay.
- Minor phrasing/communication polish: có thể ghi lại và debrief sau.
- Incident đang căng thẳng: chỉ đưa chỉ dẫn ngắn cần thiết; phản hồi dài để sau.

### 18.4. Learner self-assessment

Trước khi mentor nhận xét, hỏi:

- Bạn nghĩ phần nào đã làm tốt?
- Decision nào khó nhất?
- Evidence nào còn thiếu?
- Bạn có nhận ra lúc nào cần escalation?
- Nếu làm lại, bạn thay đổi điều gì?

Tự đánh giá giúp learner phát triển khả năng nhận biết giới hạn của chính mình.

## 19. Debrief sau ca trực hoặc bài tập

Debrief biến trải nghiệm thành learning. Không cần đợi incident kết thúc hoàn toàn nếu có thể tổ chức một reflection ngắn an toàn, nhưng không được làm gián đoạn response.

### 19.1. Cấu trúc debrief 15–30 phút

1. **Context:** mục tiêu và bối cảnh.
2. **Observation:** điều đã xảy ra, không phán xét.
3. **Decision:** vì sao người trực chọn hành động đó?
4. **Outcome:** điều gì hiệu quả/chưa hiệu quả?
5. **Learning:** learner hiểu gì, còn gap nào?
6. **Next practice:** task tiếp theo và người hỗ trợ.

### 19.2. Câu hỏi debrief

- Bạn nhận ra tín hiệu quan trọng đầu tiên nào?
- Điều gì khiến bạn tin hoặc chưa tin vào hypothesis?
- Có thời điểm nào bạn không biết ai có quyền quyết định?
- Action nào có blast radius lớn nhất?
- Điều gì khiến bạn muốn escalation?
- Recovery được xác nhận bằng evidence nào?
- Có điều gì trong runbook khó tìm hoặc mơ hồ?
- Bạn muốn luyện lại kỹ năng nào?

### 19.3. Tách debrief đào tạo khỏi postmortem incident

Debrief của learner tập trung vào mục tiêu học tập và trải nghiệm hướng dẫn. Postmortem incident phân tích hệ thống, timeline, contributing conditions và improvement actions. Hai hoạt động có thể dùng cùng evidence được phép nhưng không thay thế nhau.

### 19.4. Không biến debrief thành buổi quy lỗi

Tránh câu hỏi “Ai làm sai?”. Hỏi “Điều gì trong thông tin, tool, quyền hạn hoặc quy trình khiến lựa chọn đó trở nên hợp lý vào thời điểm ấy?”.

## 20. Rubric đánh giá năng lực

Dùng rubric thống nhất để mentor khác nhau có thể đánh giá tương đối nhất quán.

| Mức | Mô tả |
|---|---|
| **0 — Not observed** | Chưa có cơ hội quan sát hoặc evidence chưa đủ. |
| **1 — Needs direction** | Chỉ thực hiện được khi mentor hướng dẫn từng bước. |
| **2 — Guided** | Thực hiện task trong scope với prompt/checkpoint từ mentor. |
| **3 — Consistent** | Tự thực hiện task đã được ủy quyền, nhận biết giới hạn và escalation đúng. |
| **4 — Coaches others** | Giải thích reasoning, phát hiện gap và hướng dẫn người khác trong scope phù hợp. |

### 20.1. Các tiêu chí chấm

- Triage và evidence quality.
- Severity/impact assessment.
- Role/authority awareness.
- Runbook and precondition discipline.
- Communication and uncertainty.
- Stop/escalation judgment.
- Recovery verification.
- Handoff and documentation.
- Learning/reflection.

### 20.2. Không lấy trung bình để che safety-critical gap

Một learner có thể giao tiếp rất tốt nhưng chưa biết dừng khi precondition fail. Không nên cho readiness chỉ vì điểm tổng cao. Các năng lực safety-critical phải đạt ngưỡng riêng.

### 20.3. Evidence

Evidence có thể gồm:

- Observation notes.
- Sanitized incident summary.
- Tabletop decision log.
- Sandbox execution record.
- Draft communication.
- Mentor feedback.
- Learner reflection.
- Reverse-shadowing rubric.

Không yêu cầu lưu raw production logs hoặc customer data vào hồ sơ đào tạo.

### 20.4. “Not observed” không phải “failed”

Nếu trong ca không có incident phù hợp, đánh dấu Not observed và tạo scenario drill. Không tự động đánh giá thấp hoặc cao dựa trên cơ hội ngẫu nhiên.

## 21. Readiness review và authorization

Hoàn thành khóa học, đủ số giờ shadowing hoặc được mentor yêu quý không đồng nghĩa đủ điều kiện trực độc lập. Readiness review phải đối chiếu năng lực với nhiệm vụ và scope thực tế.

### 21.1. Các điều kiện readiness

- Hoàn thành orientation và access/security training bắt buộc.
- Hiểu severity, escalation và Incident Command.
- Đạt các safety-critical competencies.
- Có evidence từ nhiều hình thức: observation, simulation, guided task, reverse shadowing.
- Biết giới hạn quyền hạn và cách xin approval.
- Thực hiện handoff và communication đúng.
- Biết xử lý uncertainty và stop khi precondition fail.
- Có owner chấp thuận phạm vi authorization.

### 21.2. Authorization theo scope

Không chỉ ghi “được trực độc lập”. Ghi:

- Service/team.
- Vai trò/on-call tier.
- Loại incident/task được phép xử lý.
- Production permissions đã được cấp độc lập theo IAM policy.
- Hành động cần approval.
- Các tình huống bắt buộc escalation.
- Thời điểm review lại.

### 21.3. Authorization có thể bị giới hạn hoặc thu hồi

Nếu service thay đổi lớn, learner nghỉ trực lâu, permission model thay đổi hoặc xuất hiện gap nghiêm trọng, cần refresher/reassessment. Readiness không phải chứng nhận vĩnh viễn.

### 21.4. Không để mentor tự cấp quyền

Mentor cung cấp evidence và recommendation. Authorization thuộc service/on-call owner hoặc authority được tổ chức chỉ định. Access grants vẫn đi qua identity/access management.

## 22. Lịch trình chương trình mẫu

Một chương trình có thể trải trong 4–6 tuần tùy độ phức tạp service và kinh nghiệm đầu vào. Lịch dưới đây là ví dụ, không phải yêu cầu cố định.

| Giai đoạn | Hoạt động | Deliverable |
|---|---|---|
| Tuần 1 | Orientation, architecture walkthrough, access review, observe handoff. | Learning objectives và observation plan. |
| Tuần 2 | Shadowing ca trực, incident timeline walkthrough, debrief. | Observation notes và self-assessment. |
| Tuần 3 | Tabletop triage, communication, severity và escalation. | Decision log, communication draft. |
| Tuần 4 | Sandbox/runbook practice, bounded read-only live tasks. | Task evidence và mentor rubric. |
| Tuần 5 | Reverse shadowing trong tabletop/ca phù hợp. | Competency assessment. |
| Tuần 6 | Readiness review, gap closure, scoped authorization nếu đạt. | Readiness decision và development plan. |

### 22.1. Sắp lịch shadowing

- Chọn ca có mentor đủ bandwidth.
- Tránh ca mentor đã có workload cao hoặc đang ở trạng thái fatigue.
- Có backup mentor nếu ca chuyển major incident.
- Đảm bảo learner có thời gian debrief.
- Không buộc learner trực thêm giờ để đủ quota quan sát.

### 22.2. Nếu không gặp incident thật

Đây không phải lý do kéo dài shadowing vô hạn. Dùng incident records đã sanitize, tabletop và sandbox để đảm bảo learner gặp các failure modes cần thiết.

### 22.3. Nếu incident thật quá nghiêm trọng

Mentor chuyển learner sang observer-only hoặc kết thúc session. Chương trình có thể tiếp tục bằng debrief sau incident nếu policy cho phép.

## 23. Quản lý năng lực và kế hoạch phát triển cá nhân

Training coordinator nên duy trì competency record có thể truy xuất nhưng không biến nó thành hồ sơ giám sát cá nhân quá mức.

### 23.1. Competency matrix

| Skill | Current level | Evidence | Gap | Next practice | Reviewer |
|---|---:|---|---|---|---|
| Triage | 2 | Tabletop #03 | Cần phân biệt cohort | Scenario region split | Mentor A |
| Communication | 3 | Draft update #02 | Cần correction practice | Conflicting evidence drill | Mentor A |
| Runbook safety | 2 | Sandbox task #04 | Chưa rõ approval matrix | Action-card walkthrough | Service owner |
| Handoff | 1 | Shadowing note #01 | Thiếu owner/next check | Reverse handoff | Mentor B |

### 23.2. Kế hoạch phát triển

Mỗi gap nên có:

- Skill/hành vi cụ thể.
- Mức hiện tại và mục tiêu.
- Practice task.
- Người hỗ trợ.
- Thời hạn/checkpoint.
- Evidence để xác nhận.

### 23.3. Tránh dùng số lượng incidents làm proxy năng lực

Người học có thể gặp nhiều incidents đơn giản nhưng chưa bao giờ xử lý partial failure, data uncertainty hoặc incident handoff. Đo độ phủ scenario và hành vi, không chỉ số ca.

### 23.4. Reassessment

Đánh giá lại khi:

- Service architecture hoặc runbook thay đổi lớn.
- Learner chuyển sang service khác.
- Có khoảng nghỉ dài khỏi on-call.
- Một incident cho thấy skill gap.
- Permission/safety policy thay đổi.

## 24. Đo hiệu quả chương trình

Đánh giá chương trình qua năng lực và safety outcomes, không chỉ completion rate.

| Indicator | Ý nghĩa | Cách dùng |
|---|---|---|
| Objective coverage | Bao nhiêu learning objectives đã có evidence? | Phát hiện gap trong chương trình. |
| Scenario coverage | Learner đã luyện các failure modes nào? | Bảo đảm không chỉ học happy path. |
| Competency progression | Hành vi tăng mức qua thời gian? | Điều chỉnh practice plan. |
| Safety intervention | Mentor phải can thiệp vì boundary bị đe dọa? | Tìm task design/access gap, không phạt learner tự động. |
| Readiness rework | Bao nhiêu learner cần thêm practice trước sign-off? | Kiểm tra chất lượng training. |
| Post-authorization escalation quality | Người mới escalate đúng và kịp thời? | Đánh giá transfer sang công việc. |
| Runbook usability findings | Learner tìm thấy/hiểu đúng action không? | Cải tiến runbook. |
| Mentor capacity | Mentor có đủ thời gian hướng dẫn/debrief? | Lập kế hoạch staffing. |

### 24.1. Không tối ưu số lần mentor can thiệp

Can thiệp nhiều có thể là dấu hiệu task quá khó, nhưng cũng có thể phản ánh mentor chủ động bảo vệ safety. Cần xem lý do, thời điểm và mức nghiêm trọng.

### 24.2. Không lấy MTTR làm điểm của learner

Incident duration chịu ảnh hưởng bởi architecture, severity, dependencies và staffing. Learner không nên bị chấm dựa trên việc incident kết thúc nhanh/chậm. Đánh giá chất lượng reasoning, safety và escalation.

### 24.3. Feedback về chương trình

Hỏi learner:

- Task nào hữu ích nhất?
- Phần nào thiếu context?
- Có lúc nào không rõ quyền hạn?
- Mentor có đủ thời gian phản hồi?
- Scenario có phản ánh công việc thật?

Hỏi mentor:

- Learning objectives có rõ?
- Task có phù hợp risk?
- Có gây cản trở response?
- Cần thay đổi tài liệu/runbook nào?

## 25. Bao gồm và tiếp cận công bằng

Chương trình đào tạo nên tạo cơ hội học tập công bằng mà không giảm tiêu chuẩn safety.

### 25.1. Cơ hội quan sát

Không phải ai cũng có lịch làm việc hoặc múi giờ giống nhau. Bổ sung:

- Recorded walkthrough đã được phép và sanitize.
- Incident case review.
- Scenario drills nhiều khung giờ.
- Mentor pool đa dạng.
- Tài liệu có glossary và context.

### 25.2. Điều chỉnh hình thức học

Người học có thể cần:

- Thời gian đọc trước.
- Notes/diagram thay cho chỉ nghe verbal.
- Break giữa các scenario.
- Glossary cho acronym.
- Thực hành nhiều lần với cùng task trước khi đổi scenario.

Đánh giá cùng outcome và safety criteria, không đòi mọi người học theo một cách duy nhất.

### 25.3. Psychological safety và quyền đặt câu hỏi

Không xem việc hỏi lại, yêu cầu pause hoặc escalate là yếu kém. Trong incident response, nhận ra giới hạn của mình là một competency.

### 25.4. Bảo vệ sức khỏe người trực

Shadowing không nên kéo dài ca trực, giảm thời gian nghỉ hoặc tạo áp lực luôn phải sẵn sàng. Tuân thủ fatigue management và on-call scheduling policy.

## 26. Mẫu kế hoạch shadowing và guided practice

~~~yaml
program:
  name: 'Incident response shadowing'
  service: 'DEVOPS_INCIDENT_MANAGEMENT'
  learner: 'learner-id'
  mentor: 'mentor-id'
  period:
    start: 'YYYY-MM-DD'
    review: 'YYYY-MM-DD'
  objectives:
    - id: triage-01
      behavior: 'Tóm tắt impact, scope, facts và unknowns'
      evidence:
        - 'Tabletop decision log'
        - 'Sanitized incident summary'
    - id: comms-02
      behavior: 'Viết update có source, timestamp và next update'
      evidence:
        - 'Reviewed communication draft'
  participation:
    stages:
      - observe
      - explain
      - sandbox
      - guided_task
      - reverse_shadow
  safety:
    production_mutation_by_learner: false
    mentor_can_stop: true
    access_policy: 'Existing least-privilege policy'
  review:
    rubric_version: 1
    reviewer: 'service-oncall-owner'
    authorization_scope: 'To be decided after evidence review'
~~~

Đây là mẫu quản lý học tập, không phải file cấu hình quyền truy cập hay authorization.

### 26.1. Mẫu learner reflection

~~~text
Session:
Objective:
What I observed:
What I understood:
What remains uncertain:
Decision I would make:
Evidence I would seek:
Safety boundary I must respect:
Feedback received:
Next practice:
~~~

### 26.2. Mẫu mentor observation

~~~text
Learner:
Scenario:
Task:
Support level:
Observed behavior:
Evidence:
Safety / escalation:
What went well:
Gap:
Intervention and reason:
Recommended next stage:
~~~

## 27. Common anti-patterns

| Anti-pattern | Hậu quả | Cách khắc phục |
|---|---|---|
| **Shadowing không có objective** | Người học xem nhiều nhưng không biết học gì. | Learning objective và observation guide. |
| **Chỉ quan sát, không practice** | Không chứng minh được năng lực. | Tabletop, sandbox và bounded tasks. |
| **Learner làm operator dự phòng** | Production risk và trách nhiệm không rõ. | Giữ staffing riêng, scope học tập rõ. |
| **Mentor vừa IC vừa giảng dạy** | Phân tán chú ý trong major incident. | Chỉ định buddy khác hoặc pause learning. |
| **Hỏi dồn trong lúc critical** | Cản trở response. | Gom câu hỏi cho debrief. |
| **Chia sẻ quyền/session** | Mất accountability và security. | Individual identity, least privilege. |
| **Đánh giá theo số ca** | Không đo độ phủ và hành vi. | Rubric và scenario evidence. |
| **Chỉ luyện happy path** | Không xử lý được uncertainty/partial failure. | Injects và failure-mode coverage. |
| **Mentor làm thay** | Learner không luyện decision-making. | Giao task bounded và reverse shadow. |
| **Không cho learner dừng** | Che giấu uncertainty, tăng risk. | Khuyến khích pause/escalate. |
| **Sign-off dựa trên cảm tính** | Readiness không nhất quán. | Evidence, rubric và owner approval. |
| **Debrief thành blame** | Learner ngại báo gap. | Focus vào behavior, system và learning. |

## 28. Runbook tổ chức một buổi shadowing

~~~text
BEFORE THE SHIFT
1. Confirm mentor, learner and backup contact.
2. Select 1-2 learning objectives.
3. Check access and data boundaries.
4. Agree observer/guided-task scope and stop signal.
5. Review current workload and incident status.

DURING THE SHIFT
6. Mentor retains operational authority.
7. Learner observes and records decision points.
8. Ask questions only at safe checkpoints.
9. Assign bounded tasks only when explicitly approved.
10. Pause learning when incident severity/workload requires.

AFTER THE SHIFT
11. Debrief observations and learner self-assessment.
12. Record evidence without sensitive data.
13. Give behavior-specific feedback.
14. Agree next practice and owner.
15. Update competency matrix.
~~~

### Checklist trước buổi

- [ ] Mentor và learner đã xác nhận mục tiêu?
- [ ] Shift lead biết learner đang shadow?
- [ ] Access đúng policy và least privilege?
- [ ] Kênh/dữ liệu restricted đã được nêu?
- [ ] Observer/guided-task scope rõ?
- [ ] Có stop signal và backup mentor?
- [ ] Mentor đủ bandwidth?

### Checklist trong buổi

- [ ] Mentor giữ authority và response priority?
- [ ] Learner chỉ thực hiện task đã giao?
- [ ] Questions được đặt đúng thời điểm?
- [ ] Evidence/notes không chứa sensitive data?
- [ ] Learning được pause khi workload tăng?

### Checklist sau buổi

- [ ] Debrief đã diễn ra?
- [ ] Learner tự đánh giá?
- [ ] Feedback mô tả behavior và impact?
- [ ] Evidence được lưu đúng nơi?
- [ ] Next practice có owner và checkpoint?
- [ ] Gap safety-critical được escalation?

## 29. Bài tập tự kiểm tra và đáp án

### Bài 1 — Shadowing hay guided practice?

Người học ngồi xem mentor đọc dashboard và giải thích quyết định. Đây là hình thức nào?

**Đáp án:** Shadowing/observation. Chưa chứng minh learner có thể tự phân tích dashboard.

### Bài 2 — Reverse shadowing

Người học dẫn dắt tabletop, mentor chỉ quan sát và sẵn sàng can thiệp. Đây là hình thức nào?

**Đáp án:** Reverse shadowing trong môi trường mô phỏng; mentor vẫn giữ quyền dừng và feedback.

### Bài 3 — Production permission

Learner đã shadow ba ca. Có thể dùng credential của mentor để restart worker không?

**Đáp án:** Không. Shadowing không cấp quyền; phải có identity, permission, approval và supervision theo policy.

### Bài 4 — Incident severity tăng

Trong lúc learner đang soạn draft update, incident được nâng lên major. Mentor nên làm gì?

**Đáp án:** Pause learning, ưu tiên response, giữ learner observer-only hoặc kết thúc session.

### Bài 5 — Learning objective

“Hiểu severity” có đủ cụ thể không?

**Đáp án:** Chưa. Viết objective quan sát được: áp dụng policy cho scenario, nêu impact/scope/evidence và giải thích escalation.

### Bài 6 — Not observed

Trong hai ca shadowing không có incident. Có nên đánh giá learner không đạt?

**Đáp án:** Không. Ghi Not observed và dùng tabletop/sandbox để tạo evidence.

### Bài 7 — Mentor bandwidth

Mentor đang là IC của SEV-1 và learner đặt nhiều câu hỏi. Cách xử lý?

**Đáp án:** Pause giải thích, learner observer-only; chuyển sang debrief hoặc chỉ định buddy khác nếu phù hợp.

### Bài 8 — Safety boundary

Learner đề xuất retry payment unknown để giảm queue backlog. Mentor nên đánh giá gì?

**Đáp án:** Dừng đề xuất thực thi; kiểm tra idempotency/final state và data risk; giải thích vì sao backlog reduction không được đánh đổi data correctness.

### Bài 9 — Guided task

Giao learner viết impact summary. Cần nêu gì trước khi giao?

**Đáp án:** Objective, sources/access, allowed/restricted actions, expected output, timebox, mentor review và stop/escalation.

### Bài 10 — Feedback

Mentor nói “Bạn thiếu kinh nghiệm”. Feedback này hữu ích không?

**Đáp án:** Không. Nêu tình huống, hành vi cụ thể, impact và cách luyện tiếp.

### Bài 11 — Assessment

Learner rất tự tin nhưng không kiểm tra preconditions trước khi đề xuất failover. Có sign-off không?

**Đáp án:** Không. Safety-critical competency chưa đạt; cần practice và evidence mới.

### Bài 12 — Data privacy

Learner muốn chép raw customer payload vào notes để học. Có được không?

**Đáp án:** Không mặc định. Dùng sanitized/aggregate evidence và hệ thống được phép; không lưu PII/secrets vào notes cá nhân.

### Bài 13 — Scenario coverage

Learner đã thực hành alert CPU nhưng chưa từng gặp no-data hoặc telemetry stale. Cần làm gì?

**Đáp án:** Bổ sung scenario drill về coverage/freshness; không chờ tình cờ có incident.

### Bài 14 — Mentor intervention

Learner chọn đúng action nhưng target selector rộng hơn allowlist. Mentor cần làm gì?

**Đáp án:** Can thiệp ngay, dừng action, kiểm tra preview/target và debrief về blast radius.

### Bài 15 — Reverse shadowing thật

Learner được giao dẫn dắt triage trong incident nhỏ. Ai giữ quyền tiếp quản?

**Đáp án:** Mentor/shift lead/IC được chỉ định theo response structure; learner chỉ dẫn dắt trong scope đã phê duyệt.

### Bài 16 — Readiness

Learner hoàn thành 40 giờ shadowing nhưng chưa đạt handoff và escalation. Có nên cấp independent on-call?

**Đáp án:** Không. Thời lượng không thay thế competency evidence; cần practice đúng gap.

### Bài 17 — Debrief

Trong debrief, mentor hỏi “Ai làm sai?” và learner im lặng. Nên thay bằng câu hỏi nào?

**Đáp án:** “Điều gì trong evidence, tooling, quyền hạn hoặc quy trình ảnh hưởng tới lựa chọn lúc đó?”

### Bài 18 — Training vs postmortem

Debrief learner có thể thay thế postmortem incident không?

**Đáp án:** Không. Debrief tập trung learning objectives; postmortem phân tích hệ thống và corrective actions.

### Bài 19 — Authorization scope

Learner được sign-off trực service A. Có tự động được trực service B không?

**Đáp án:** Không. Service B cần scope, architecture, runbook và competency review riêng.

### Bài 20 — Chọn phương pháp

Muốn luyện thao tác failover database có nguy cơ data loss. Nên để learner thử trên production dưới sự giám sát thông thường?

**Đáp án:** Không. Bắt đầu bằng tabletop/lab có dữ liệu giả lập và procedure được phê duyệt. Production failover chỉ do operator được ủy quyền theo quy trình chuyên biệt.

## 30. Kết luận

Quan sát ca trực và thực hành có người hướng dẫn giúp biến kiến thức incident management thành năng lực vận hành có thể quan sát và đánh giá. Shadowing tạo context; guided practice tạo cơ hội thực hiện task trong giới hạn; reverse shadowing kiểm tra khả năng dẫn dắt; readiness review quyết định scope authorization dựa trên evidence.

Chương trình cần mục tiêu hành vi rõ, mentor đủ năng lực và bandwidth, learner biết ranh giới quyền hạn, cùng các safety boundaries cho production, dữ liệu và truyền thông. Khi incident thật trở nên nghiêm trọng, việc học phải được pause để response được ưu tiên. Các kỹ năng chưa có cơ hội quan sát phải được luyện qua tabletop/sandbox, không đánh giá bằng may rủi của lịch trực.

Đánh giá dựa trên evidence: chất lượng triage, reasoning, communication, precondition discipline, escalation, recovery verification và handoff. Feedback phải cụ thể, debrief không blame, và authorization thuộc đúng service/on-call authority. Mục tiêu cuối cùng là giúp người mới hành động đúng trong scope được giao, nhận ra giới hạn của mình và biết khi nào cần nhờ hỗ trợ — qua đó tăng năng lực đội ngũ mà không đánh đổi độ an toàn của dịch vụ.
