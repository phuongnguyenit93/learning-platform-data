# Cập nhật tài liệu và kế hoạch đào tạo từ khoảng trống phát hiện

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Thu thập khoảng trống về kiến thức, kỹ năng, quy trình, quyền hạn, công cụ và tài liệu từ incident, postmortem, diễn tập, near miss, audit và số liệu vận hành.
2. Phân biệt triệu chứng, nguyên nhân hệ thống, thiếu hụt năng lực và thiếu hụt tài liệu để chọn biện pháp cải tiến phù hợp.
3. Ghi nhận một learning gap bằng mô tả có bằng chứng, phạm vi ảnh hưởng, rủi ro, audience và hành vi mong đợi.
4. Ưu tiên khoảng trống theo mức độ rủi ro, tần suất, blast radius, khả năng phát hiện, độ khó phục hồi và mức độ critical của service.
5. Xác định nhóm người học, vai trò, mức năng lực hiện tại và năng lực cần đạt thay vì gửi cùng một khóa học cho tất cả.
6. Chuyển gap thành learning objective có thể quan sát và đánh giá trong công việc hoặc diễn tập.
7. Cập nhật runbook, playbook, policy, checklist, decision aid, onboarding và tài liệu tham chiếu với owner, reviewer, version, ngày hiệu lực và lịch sử thay đổi.
8. Thiết kế kế hoạch đào tạo phù hợp với loại gap: hướng dẫn tại chỗ, tabletop, simulation, hands-on lab, coaching, shadowing, refresher hoặc assessment.
9. Xây dựng bài tập theo tình huống thực tế, có inject, role, success criteria, stop conditions và debrief.
10. Đánh giá năng lực bằng hành vi thực hiện được, chất lượng quyết định, thời gian phản ứng, tuân thủ guardrails và khả năng phối hợp.
11. Đo hiệu quả sau đào tạo qua adoption, exercise performance, operational outcomes và recurrence của failure mode.
12. Cập nhật tài liệu và đào tạo theo vòng phản hồi liên tục, không coi việc xuất bản tài liệu hoặc hoàn thành khóa học là bằng chứng gap đã được khép lại.
13. Quản lý tài liệu cũ, quyền truy cập, thông tin nhạy cảm và sự khác biệt giữa quy trình chính thức với ghi chú học tập.
14. Xây dựng action plan có owner, sponsor, due date, acceptance criteria, verifier và residual risk.

Bài thuộc chương **Diễn tập và đào tạo** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục; đồng thời phát triển truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào **cập nhật tài liệu và kế hoạch đào tạo từ khoảng trống phát hiện**, giúp chuyển lessons learned thành thay đổi có thể áp dụng và xác minh trong vận hành.

> **Nguyên tắc:** Một gap chỉ được xem là xử lý khi nguyên nhân đã được hiểu, biện pháp phù hợp đã triển khai và bằng chứng cho thấy hành vi hoặc khả năng vận hành được cải thiện. Thêm một trang tài liệu hoặc ghi nhận nhân viên đã tham gia khóa học không tự chứng minh hệ thống an toàn hơn.

Tên service, role, incident, metric, ngày tháng, ngưỡng và tình huống trong bài là **ví dụ giả định phục vụ đào tạo**. Không xem đây là policy, SLA, competency standard hoặc quy trình phê duyệt mặc định. Tổ chức cần áp dụng incident policy, document control, security/privacy requirements và learning governance hiện hành.

---

## 1. Vì sao cần chuyển khoảng trống thành tài liệu và đào tạo?

Incident, near miss và diễn tập thường cho thấy một khoảng cách giữa cách tổ chức nghĩ rằng quy trình hoạt động và cách nó thực sự vận hành. Khoảng cách có thể nằm ở:
- Runbook thiếu bước kiểm tra hoặc điều kiện dừng.
- Người trực không biết khi nào phải declare hoặc escalate.
- Incident Commander chưa quen phân công role và duy trì situation picture.
- Service owner chưa xác định recovery criteria.
- Support dùng guidance cũ sau khi mitigation thay đổi.
- Nhóm không biết cách xác minh transaction state.
- Bot/automation thiếu approval hoặc audit.
- Handoff giữa ca trực không giữ được decision context.
- Tài liệu đúng nhưng khó tìm trong lúc khẩn cấp.
- Quy trình yêu cầu quyền hoặc công cụ mà người thực hiện không có.

Nếu không chuyển các phát hiện này thành cải tiến cụ thể, cùng một gap có thể xuất hiện ở incident tiếp theo.

### 1.1. Learning loop trong incident management

Một vòng học tập hoàn chỉnh gồm:
1. Phát hiện gap.
2. Ghi bằng chứng và bối cảnh.
3. Phân loại loại gap.
4. Đánh giá rủi ro và phạm vi.
5. Xác định audience và năng lực cần đạt.
6. Chọn thay đổi tài liệu, quy trình, công cụ hoặc đào tạo.
7. Review, phê duyệt và phát hành.
8. Thực hành hoặc áp dụng.
9. Đánh giá bằng evidence.
10. Theo dõi recurrence và cập nhật tiếp.

### 1.2. Tài liệu và đào tạo không phải lúc nào cũng là giải pháp chính

Nếu nguyên nhân là thiếu capacity, architecture coupling, permission model hoặc dependency failure, yêu cầu nhân viên tham gia thêm khóa học sẽ không xử lý nguyên nhân. Có thể cần thay đổi thiết kế, tooling, ownership hoặc policy trước.

Câu hỏi đầu tiên không phải “Cần tổ chức khóa học nào?” mà là “Điều kiện nào khiến hành vi hoặc kết quả mong muốn chưa thể xảy ra?”

### 1.3. Học tập không đổ lỗi

Không biến postmortem thành danh sách người cần đào tạo lại. Nếu một người thao tác sai, hãy kiểm tra:
- Runbook có rõ và dễ tìm không?
- UI có cho phép thao tác nguy hiểm không?
- Quyền hạn có phù hợp không?
- Có cảnh báo và preview không?
- Workload và staffing có hợp lý không?
- Người đó có được hướng dẫn và thực hành trong bối cảnh tương tự không?
- Quyết định có hợp lý với thông tin có sẵn tại thời điểm đó không?

Đào tạo có thể là một phần của giải pháp, nhưng cần xử lý cả điều kiện hệ thống.

## 2. Nguồn phát hiện learning gap

Không chỉ dùng postmortem. Các gap quan trọng có thể xuất hiện ở nhiều nguồn.

### 2.1. Incident và postmortem

Tìm các dấu hiệu:
- Escalation trễ hoặc không rõ owner.
- Severity không nhất quán.
- Mitigation lặp lại nhưng không có outcome criteria.
- Recovery được tuyên bố trước khi xác minh.
- Communication thiếu scope hoặc next update.
- Decision log thiếu rationale.
- Handoff mất thông tin.
- Runbook không phản ánh trạng thái thực tế.
- Cùng một causal factor xuất hiện nhiều lần.

### 2.2. Diễn tập và simulation

Exercise có thể phát hiện:
- Người tham gia không biết role.
- Bridge không có scribe hoặc Comms Lead.
- Không xác định được incident commander.
- Các team dùng dashboard hoặc severity khác nhau.
- Nhóm không biết dừng một action nguy hiểm.
- Người phê duyệt không sẵn sàng.
- Runbook không thể dùng với quyền hiện có.
- Hướng dẫn có bước không còn đúng.

### 2.3. Near miss và weak signals

Ví dụ:
- Một alert bị bỏ qua vì noise.
- Certificate sắp hết hạn nhưng chưa có owner.
- Một người dùng quyền break-glass để hoàn tất thao tác.
- Queue gần vượt giới hạn trước khi có cảnh báo.
- Một workaround được áp dụng nhưng chưa có tài liệu.
- Handoff suýt bỏ sót transaction reconciliation.

Near miss không phải failure của người báo cáo. Đây là cơ hội nhận diện control yếu trước khi xảy ra customer impact.

### 2.4. Metrics và operational reviews

Xem xét:
- Time to detect/declare/acknowledge.
- Time to mitigate/verified recovery.
- Reopened rate.
- Recurrence theo failure family.
- Runbook usage và feedback.
- Action verification rate.
- Alert acknowledgement/actionability.
- Handoff quality.
- Exercise completion và performance.
- Support escalation themes.

Metric là tín hiệu để điều tra. Không suy ra năng lực cá nhân chỉ từ một con số.

### 2.5. Audit, security và compliance review

Có thể phát hiện:
- Approval không được ghi.
- Credential/permission quá rộng.
- Audit trail thiếu.
- Tài liệu chứa secret hoặc dữ liệu nhạy cảm.
- Runbook không có owner.
- Retention/access không đúng policy.
- Quy trình break-glass không được review.
- Recovery evidence không đủ.

### 2.6. Feedback từ người dùng tài liệu

Hỏi người trực:
- Có tìm được tài liệu trong vài phút không?
- Bước nào khó hiểu?
- Có điều kiện nào không được đề cập?
- Lệnh hoặc dashboard có còn đúng?
- Có bước nào đòi quyền mà người dùng không có?
- Tài liệu có chỉ ra cách dừng hoặc rollback?
- Có thể biết khi nào hoàn tất không?

Tài liệu cần được kiểm tra trong điều kiện sử dụng thực tế, không chỉ review trên giấy.

## 3. Phân loại gap trước khi chọn giải pháp

Phân loại giúp tránh dùng đào tạo để xử lý vấn đề kiến trúc hoặc dùng tài liệu để thay thế quyền hạn.

| Loại gap | Dấu hiệu | Biện pháp có thể phù hợp |
| --- | --- | --- |
| **Knowledge gap** | Người thực hiện chưa biết khái niệm, policy hoặc dependency | Learning module, reference guide, briefing. |
| **Skill gap** | Biết cần làm gì nhưng chưa thực hiện thành thạo | Hands-on lab, simulation, coaching. |
| **Procedure gap** | Quy trình thiếu bước, owner, trigger hoặc stop condition | Sửa runbook/playbook/policy. |
| **Documentation gap** | Thông tin sai, cũ, khó tìm hoặc thiếu context | Sửa tài liệu, navigation, search metadata. |
| **Tooling gap** | Công cụ không hỗ trợ hoặc khó thực hiện đúng | Automation, UI guardrail, observability, integration. |
| **Authority gap** | Không rõ ai có quyền quyết định/phê duyệt | Authority matrix, RACI, escalation policy. |
| **Capacity gap** | Thiếu người, resource hoặc thời gian để response | Staffing, capacity planning, on-call coverage. |
| **Architecture/control gap** | Thiết kế tạo failure mode hoặc không giới hạn impact | Engineering remediation, isolation, resilience. |
| **Coordination gap** | Handoff, comms hoặc dependency coordination yếu | Exercise liên team, communication protocol. |

### 3.1. Một gap có thể thuộc nhiều loại

Ví dụ nhóm không thực hiện failover:
- Knowledge gap: chưa biết failover criteria.
- Procedure gap: runbook thiếu preconditions.
- Authority gap: không rõ ai approve.
- Tooling gap: không có dashboard replica lag.
- Skill gap: chưa từng thực hành.

Không chọn một nhãn duy nhất nếu nhiều điều kiện cùng góp phần.

### 3.2. Phân biệt không biết với không thể làm

Nếu người trực biết cách xử lý nhưng không có quyền, công cụ hoặc thông tin, khóa học không giải quyết được. Ghi rõ constraint.

### 3.3. Kiểm tra hành vi mong đợi

Mô tả gap bằng hành vi quan sát được:
- “IC chưa gọi được role assignment và không có scribe trong 10 phút đầu.”
- “Support tiếp tục gửi workaround cũ sau khi strategy đã thay đổi.”
- “Service owner đóng incident khi synthetic test chưa pass.”
- “Operator không biết stop condition của traffic shift.”

Tránh mô tả mơ hồ như “thiếu awareness” hoặc “cần nâng cao nhận thức”.

## 4. Ghi nhận gap bằng evidence

Mỗi gap cần có record đủ để người khác hiểu và ưu tiên.

### 4.1. Trường thông tin

- Gap ID.
- Source: incident, exercise, audit, near miss, metric, feedback.
- Related incident/exercise IDs.
- Observed behavior or condition.
- Expected behavior/standard.
- Evidence/source references.
- Service, component, role và scope.
- Type(s) of gap.
- Customer/operational impact.
- Risk and recurrence.
- Confidence/unknowns.
- Immediate containment.
- Candidate remediation.
- Audience.
- Owner and due date.

### 4.2. Viết gap statement tốt

Ví dụ yếu: “Nhóm chưa hiểu incident management.”

Ví dụ tốt hơn: “Trong tabletop ngày 12/04, người điều phối không xác định được ai giữ role Incident Commander sau khi incident severity tăng. Hai nhóm cùng gửi chỉ thị mitigation và không có decision log trong 15 phút đầu. Runbook hiện tại không nêu điều kiện chuyển quyền hoặc cách ghi nhận handoff.”

Câu mô tả tốt nêu hành vi, bối cảnh và bằng chứng. Nó không kết luận rằng cá nhân thiếu năng lực nếu chưa đánh giá training, process và authority.

### 4.3. Phân biệt fact và interpretation

| Loại | Ví dụ |
| --- | --- |
| Fact | Không có decision log entry trong khoảng thời gian được kiểm tra. |
| Interpretation | Người điều phối có thể chưa hiểu vai trò scribe. |
| Hypothesis | Runbook và exercise chưa huấn luyện rõ cách chuyển quyền. |
| Unknown | Chưa xác định có một decision log ở hệ thống khác hay không. |

Giữ unknown cho tới khi có bằng chứng. Không biến nhận định ban đầu thành kết luận chính thức.

### 4.4. Bảo vệ thông tin

Không sao chép raw logs, customer data, token hoặc security-sensitive details vào learning record nếu không cần. Dùng evidence reference có access control và redaction theo policy.

## 5. Ưu tiên khoảng trống theo rủi ro

Không thể xử lý mọi gap cùng lúc. Ưu tiên dựa trên rủi ro mà gap tạo ra nếu không được xử lý.

### 5.1. Các chiều đánh giá

- Severity/impact tiềm tàng.
- Frequency/recurrence.
- Blast radius.
- Customer/business criticality.
- Data/security/compliance consequence.
- Detectability.
- Time to contain/recover.
- Existing controls.
- Number of services/roles exposed.
- Confidence in evidence.
- Time sensitivity.
- Remediation effort and side effects.

### 5.2. Ma trận ưu tiên tham khảo

| Priority | Tình huống | Hướng xử lý |
| --- | --- | --- |
| Critical | Gap có thể dẫn tới hành động phá hủy, mất dữ liệu, security impact hoặc response failure diện rộng | Containment/escalation ngay; owner và sponsor rõ; xử lý khẩn theo authority. |
| High | Gap lặp lại trong major incident hoặc ảnh hưởng critical service | Remediation có milestone, review thường xuyên, training/exercise có mục tiêu. |
| Medium | Gap tạo toil, delay hoặc inconsistency nhưng impact được giới hạn | Đưa vào improvement backlog và theo dõi adoption. |
| Low/Monitor | Gap chưa đủ evidence hoặc có control thay thế đang hoạt động | Thu thập thêm dữ liệu, đặt trigger review. |

Đây là hướng dẫn định tính, không phải severity policy hoặc SLA. Dùng risk framework của tổ chức.

### 5.3. Tách containment khỏi learning plan

Nếu runbook hiện tại có thể gây thao tác nguy hiểm, cần containment hoặc thông báo tạm thời ngay, không đợi khóa học được tổ chức. Sau đó mới hoàn thiện tài liệu và đào tạo.

### 5.4. Ưu tiên theo phạm vi áp dụng

Một gap nhỏ ở một service có thể có priority cao nếu cùng runbook hoặc platform được nhiều team sử dụng. Xem số người/service exposed và shared dependency.

### 5.5. Không chọn chỉ những gap dễ đóng

Gap về authority, architecture hoặc staffing có thể khó xử lý nhưng rủi ro lớn. Ghi rõ residual risk và escalate nếu không có nguồn lực.

## 6. Xác định audience và competency cần đạt

Kế hoạch đào tạo cần bắt đầu từ vai trò và hành vi, không phải danh sách tên khóa học.

### 6.1. Xác định audience

Có thể gồm:
- Incident Commander.
- Technical Lead.
- Service Owner.
- SRE/on-call engineer.
- Operations/Platform team.
- Security/Privacy/Data specialist.
- Communications Lead.
- Customer Support/Account Management.
- Partner/Vendor liaison.
- Scribe.
- Leadership/decision sponsor.
- New joiners và backup on-call.

Không phải ai cũng cần học toàn bộ quy trình. Chọn nội dung theo quyền, trách nhiệm và tình huống họ tham gia.

### 6.2. Competency matrix

| Vai trò | Năng lực cần thể hiện | Bằng chứng đánh giá |
| --- | --- | --- |
| Incident Commander | Declare/escalate, phân role, ưu tiên, decision cadence, situation update | Tabletop/major incident simulation. |
| Technical Lead | Xây hypothesis, so sánh mitigation, guardrails, xác minh recovery | Technical scenario/lab. |
| Service Owner | Impact scope, recovery criteria, change authority, residual risk | Case review và approval exercise. |
| On-call engineer | Đọc signal, dùng runbook, containment, handoff | Hands-on drill. |
| Comms Lead | Audience, verified facts, update cadence, correction | Writing simulation. |
| Support Lead | Customer guidance, macro version, escalation | Support role-play. |
| Scribe | Timeline, decision/action log, timestamps | Exercise artifact review. |
| Security/Data specialist | Security/data impact, evidence handling, approval | Scenario review. |

### 6.3. Mức năng lực

Có thể dùng các mức:
- Awareness: nhận biết và biết tìm tài liệu.
- Guided: thực hiện với hướng dẫn.
- Independent: tự thực hiện trong phạm vi role.
- Lead: điều phối hoặc review người khác.
- Coach/Reviewer: hướng dẫn, đánh giá và cải tiến.

Định nghĩa hành vi cho từng mức. Không chỉ dùng “Beginner/Advanced” mà không có tiêu chí.

### 6.4. Không giả định người tham gia có cùng nền tảng

New joiner cần orientation và supervised practice. Người trực lâu năm có thể cần scenario nâng cao, cross-team coordination hoặc refresh về quy trình vừa thay đổi. Leadership cần decision/approval exercise thay vì lab kỹ thuật.

## 7. Chuyển gap thành learning objectives

Learning objective cần mô tả người học sẽ làm được gì trong tình huống cụ thể.

### 7.1. Dùng động từ quan sát được

Ví dụ:
- Phân loại severity dựa trên impact evidence.
- Gọi đúng role và xác nhận owner.
- Tạo SITREP với facts, unknowns và next update.
- Chọn mitigation có guardrails.
- Dừng action khi stop condition xuất hiện.
- Xác minh recovery theo user journey.
- Viết decision log có rationale.
- Handoff incident với open risks và owner.

Tránh mục tiêu chỉ nói “hiểu”, “nắm vững”, “nâng cao nhận thức” nếu không có hành vi đo được.

### 7.2. Mẫu objective

“Trong tình huống [context], [audience] có thể [observable action] theo [policy/runbook] trong [condition/constraint], được đánh giá bằng [evidence/criteria].”

Ví dụ: “Khi một major incident tăng severity, Incident Commander có thể phân role, xác nhận decision authority và phát SITREP có impact, knowns, unknowns, owner và next update; facilitator đánh giá bằng checklist và incident timeline.”

### 7.3. Phân biệt objective với activity

- Objective: người học thực hiện được handoff đầy đủ.
- Activity: diễn tập handoff 10 phút.
- Assessment: người nhận tóm tắt được impact, decisions, open risks và next actions.

Tham gia activity không tự chứng minh objective đạt.

## 8. Chọn đúng biện pháp: tài liệu, đào tạo hay thay đổi hệ thống?

Dùng decision logic trước khi mở action.

### 8.1. Khi cần cập nhật tài liệu

- Quy trình đã đúng nhưng thiếu bước hoặc điều kiện.
- Nội dung cũ sau thay đổi architecture/tool.
- Không rõ owner, escalation hoặc approval.
- Thiếu example/template/checklist.
- Thông tin có nhưng khó tìm.
- Các team dùng nhiều phiên bản khác nhau.

### 8.2. Khi cần đào tạo

- Người thực hiện chưa biết policy/role.
- Kỹ năng cần thực hành và phản hồi.
- Quy trình phức tạp hoặc ít xảy ra.
- Người học cần phối hợp nhiều team.
- Một thay đổi cần chuyển giao cách sử dụng.
- Exercise cho thấy hành vi chưa ổn định.

### 8.3. Khi cần thay đổi tooling/process/architecture

- UI cho phép hành động nguy hiểm.
- Thiếu permission/approval enforcement.
- Không có telemetry để ra quyết định.
- Dependency/architecture tạo systemic failure.
- Không đủ staffing hoặc on-call coverage.
- Quy trình yêu cầu thao tác không thể thực hiện trong thời gian cần thiết.

### 8.4. Thường cần nhiều biện pháp cùng lúc

Ví dụ gap về failover:
- Sửa runbook với preconditions và stop criteria.
- Bổ sung dashboard replica lag.
- Làm rõ approval authority.
- Đào tạo service owner và IC.
- Tổ chức failover exercise trong môi trường phù hợp.
- Xác minh qua game day.

### 8.5. Không dùng đào tạo để bù cho quy trình bất khả thi

Nếu runbook đòi hỏi người trực kiểm tra 20 dashboard trong 2 phút, vấn đề có thể là thiết kế workflow/automation. Đào tạo thêm không làm quy trình khả thi hơn.

## 9. Quy trình cập nhật tài liệu

Tài liệu vận hành là một phần của control. Tài liệu sai hoặc khó tìm có thể làm response chậm hoặc nguy hiểm.

### 9.1. Xác định tài liệu bị ảnh hưởng

- Incident response policy.
- Severity matrix.
- Runbook/playbook.
- Escalation/contact list.
- Recovery checklist.
- Status page/communication templates.
- Decision log/SITREP templates.
- Service dependency map.
- Dashboard/alert catalog.
- Support macros/FAQ.
- Onboarding/training material.
- Automation/bot instructions.

### 9.2. Xác định source of truth

Mỗi nội dung cần biết:
- Tài liệu chính thức ở đâu?
- Ai sở hữu?
- Phiên bản nào có hiệu lực?
- Link nào được dùng từ alert/tool?
- Bản cũ có được lưu/archive?
- Có bản sao ở wiki/chat/ticket không?

Tránh có nhiều bản chính thức khác nhau.

### 9.3. Viết theo người dùng và tình huống

Runbook cần:
- Trigger/when to use.
- Preconditions.
- Required access/role.
- Inputs và expected outputs.
- Steps theo thứ tự.
- Verification.
- Stop conditions.
- Rollback/fallback.
- Escalation/contact.
- Known limitations.
- Owner/version/review date.

Trong incident, người dùng cần tìm được hành động tiếp theo nhanh. Đặt decision points và warning ở nơi có liên quan.

### 9.4. Viết rõ điều kiện dừng

Mọi thao tác có thể tạo tác động cần nêu:
- Khi nào không được tiếp tục.
- Metric/state nào cần quan sát.
- Ai có quyền dừng.
- Cách đưa về trạng thái an toàn.
- Khi nào escalate.

Không chỉ liệt kê lệnh mà bỏ qua preconditions và outcome.

### 9.5. Kiểm tra tài liệu bằng task walk-through

Nhờ một người có vai trò tương ứng nhưng không phải tác giả thực hiện một scenario chỉ dựa trên tài liệu. Quan sát:
- Họ có tìm đúng tài liệu không?
- Có hiểu preconditions?
- Có chọn đúng target?
- Có nhận ra stop condition?
- Có xác minh kết quả?
- Có cần hỏi tác giả điều không được ghi?

Nếu phải dựa vào trí nhớ của tác giả, tài liệu chưa đủ độc lập.

## 10. Document control: owner, review, version và deprecation

### 10.1. Metadata tối thiểu

- Document ID/title.
- Owner.
- Technical reviewer.
- Policy/security approver khi cần.
- Version.
- Status.
- Effective date.
- Last reviewed.
- Next review date.
- Related service/runbook.
- Change summary.
- Classification/access.
- Supersedes/superseded by.

### 10.2. Review theo trigger và cadence

Review khi:
- Incident/near miss cho thấy gap.
- Architecture hoặc dependency thay đổi.
- Tool/permission thay đổi.
- Policy hoặc regulation thay đổi.
- Exercise phát hiện bước sai.
- Owner thay đổi.
- Review date đến hạn.
- Customer/partner contract thay đổi.

Không chỉ review theo lịch nếu có change lớn giữa kỳ.

### 10.3. Approval theo risk

Một checklist nội bộ có thể cần review của service owner. Một emergency procedure, security control hoặc data recovery runbook có thể cần approval chuyên môn. Dùng approval matrix thực tế; không tự thêm approver không cần thiết.

### 10.4. Deprecate tài liệu cũ

- Đánh dấu superseded.
- Ghi tài liệu thay thế.
- Chuyển link từ alert/portal.
- Archive theo retention.
- Gỡ bản sao không còn hiệu lực theo policy.
- Thông báo audience.
- Cập nhật onboarding/search index.

Không xóa lịch sử nếu cần audit hoặc traceability.

### 10.5. Kiểm tra link và quyền truy cập

Một runbook chỉ hữu ích nếu người trực có thể mở trong incident. Kiểm tra:
- Link từ alert hoạt động.
- Permission cho on-call và backup.
- Không yêu cầu tài khoản cá nhân tác giả.
- Mobile/emergency access nếu phù hợp.
- Nội dung không lộ secrets.
- Link tới dashboard có đúng environment/scope.

## 11. Thiết kế kế hoạch đào tạo từ gap

Một training plan cần chỉ ra ai học gì, vì sao, bằng cách nào và làm sao biết họ đã đạt.

### 11.1. Thành phần kế hoạch

- Gap ID/source.
- Risk/priority.
- Audience/role.
- Current competency.
- Target competency.
- Learning objectives.
- Content/material.
- Learning method.
- Facilitator/coach.
- Prerequisites.
- Duration/cadence.
- Assessment.
- Completion evidence.
- Follow-up exercise.
- Owner/due date.
- Effectiveness metric.

### 11.2. Chọn phương pháp theo gap

| Gap | Phương pháp |
| --- | --- |
| Không biết policy/severity criteria | Briefing, microlearning, decision aid. |
| Không dùng được runbook | Guided walkthrough, hands-on lab. |
| Chưa quen IC role | Tabletop và role rotation. |
| Mitigation kỹ thuật phức tạp | Sandbox lab, simulation, game day có kiểm soát. |
| Communication không rõ | Writing exercise, role-play, message review. |
| Handoff yếu | Shift-handoff drill, checklist practice. |
| Rare/high-impact event | Scenario simulation, refresher, quick reference. |
| Tool/automation mới | Demo, guided practice, sandbox, competency check. |

### 11.3. Blended learning

Kết hợp:
- Pre-read ngắn.
- Briefing.
- Demonstration.
- Guided practice.
- Scenario exercise.
- Feedback/debrief.
- Job aid/runbook.
- Follow-up assessment.

Không dùng slide deck dài làm phương pháp duy nhất cho kỹ năng cần quyết định trong incident.

### 11.4. Just-in-time learning

Với nội dung ít dùng nhưng rủi ro cao, cung cấp:
- Checklist ngắn.
- Decision tree.
- Contact/authority card.
- Video/demo ngắn.
- Runbook có bước xác minh.
- Practice định kỳ.

Just-in-time aid bổ trợ năng lực, không thay thế đào tạo khi cần thực hành.

## 12. Lập competency matrix và learning path

### 12.1. Ví dụ learning path theo vai trò

| Audience | Foundation | Practice | Advanced/refresh |
| --- | --- | --- | --- |
| New on-call | Incident lifecycle, severity, escalation, runbook | Guided service drill | Periodic scenario refresh. |
| Experienced on-call | Service-specific failure modes, recovery | Hands-on mitigation drill | Cross-service dependency exercise. |
| Incident Commander | Command structure, SITREP, decision log | Tabletop with role rotation | Multi-team major incident simulation. |
| Technical Lead | Hypothesis, mitigation, guardrails | Technical scenario | Complex dependency/failover exercise. |
| Comms/Support | Verified facts, audience, guidance | Message and macro simulation | External communication scenario. |
| Service Owner | Impact, authority, recovery, residual risk | Decision/approval exercise | Risk and business continuity exercise. |
| Scribe | Timeline, decisions, actions | Live note-taking drill | Multi-stream incident record. |

### 12.2. Prerequisites

Ví dụ người học cần:
- Truy cập sandbox.
- Hiểu service architecture cơ bản.
- Được cấp role test.
- Đọc incident policy.
- Biết contact/escalation.
- Có facilitator và safety rules.

Không dùng production credential trong lab nếu không được phê duyệt.

### 12.3. Competency evidence

Có thể gồm:
- Exercise scorecard.
- Artifact review.
- Runbook walk-through.
- Decision log quality.
- Command/role execution.
- Practical demonstration.
- Supervisor observation.
- Follow-up performance.

Attendance chỉ là completion evidence, không phải competency evidence.

## 13. Thiết kế bài diễn tập gắn với gap

Exercise cần mô phỏng đúng hành vi cần cải thiện và có tiêu chí đánh giá.

### 13.1. Scenario design

Mỗi scenario nên có:
- Learning objective.
- Service/context.
- Initial state.
- Injects/timeline.
- Roles.
- Expected decisions.
- Constraints.
- Safety boundary.
- Stop conditions.
- Success criteria.
- Observer checklist.
- Debrief questions.

### 13.2. Inject theo thời gian

Ví dụ:
1. Alert phát hiện latency.
2. Customer reports mở rộng scope.
3. Severity cần nâng.
4. Technical Lead đề xuất mitigation.
5. Mitigation có tác dụng phụ.
6. Một approver chưa sẵn sàng.
7. Status page cần cập nhật.
8. Handoff diễn ra giữa ca.
9. Recovery signal không đồng nhất.
10. Người học cần xác định closure criteria.

Inject phải kiểm tra objective, không chỉ tạo kịch tính.

### 13.3. Safe exercise boundary

- Dùng environment/test data phù hợp.
- Thông báo participant/observer.
- Không gửi customer message thật nếu chưa được phê duyệt.
- Không kích hoạt production change.
- Có exercise controller và stop word.
- Có phương án dừng nếu hệ thống thật bị ảnh hưởng.
- Không dùng secret thật trong tài liệu bài tập.

### 13.4. Đánh giá theo hành vi

Ví dụ:
- IC gọi đúng role và xác nhận owner.
- Technical Lead nêu evidence và uncertainty.
- Action owner đọc lại target và preconditions.
- Approver độc lập với requester theo policy.
- Scribe ghi timestamp và rationale.
- Comms Lead chỉ dùng facts đã xác minh.
- Service Owner xác nhận recovery criteria.

Không chấm điểm theo tốc độ đơn lẻ nếu người học đã bỏ qua guardrails.

## 14. Facilitation và debrief không đổ lỗi

Diễn tập chỉ tạo learning nếu participant có thể nói về quyết định và khó khăn mà không sợ bị công kích.

### 14.1. Vai trò facilitator

- Nêu mục tiêu và safety boundary.
- Quản lý inject.
- Quan sát hành vi.
- Không dẫn dắt tới đáp án trong lúc đánh giá.
- Ghi evidence.
- Tách exercise controller khỏi participant nếu cần.
- Dừng khi có risk thật.
- Điều phối debrief.

### 14.2. Ground rules

- Exercise là cơ hội học tập.
- Không dùng lỗi trong mô phỏng để xếp hạng cá nhân.
- Người học có thể nói “không biết”.
- Đánh giá hệ thống và decision context.
- Ghi cả điều làm tốt.
- Không thay đổi production trong exercise.
- Feedback cụ thể, tôn trọng và gắn với objective.

### 14.3. Debrief questions

- Bạn nhận được thông tin gì?
- Bạn hiểu tình hình như thế nào?
- Điều gì giúp hoặc cản trở quyết định?
- Runbook có hỗ trợ không?
- Có bước nào không rõ owner/authority?
- Điều gì tạo thêm workload?
- Khi nào bạn nhận ra giả thuyết sai?
- Điều gì giúp lần sau thực hiện tốt hơn?
- Tài liệu hoặc tooling nào cần thay đổi?

### 14.4. Hot wash và formal debrief

Hot wash ghi nhận phản hồi ngay sau exercise. Formal debrief sau đó tổng hợp evidence, root/systemic factors, action owners và follow-up. Không để mọi nhận xét trong hot wash trở thành kết luận nếu chưa xác minh.

## 15. Đánh giá hiệu quả đào tạo

Đo lường cần vượt qua số người tham dự và số giờ học.

### 15.1. Các lớp đánh giá

| Lớp | Câu hỏi | Evidence |
| --- | --- | --- |
| Participation | Người học có tham gia? | Attendance/completion. |
| Knowledge | Họ có hiểu nội dung? | Quiz, scenario questions. |
| Skill | Họ có thực hiện được? | Hands-on assessment, simulation. |
| Behavior transfer | Họ có áp dụng trong công việc? | Observation, record review, runbook usage. |
| Operational outcome | Gap/risk có giảm? | Exercise trends, recurrence, detection/recovery outcomes. |

### 15.2. Không dùng quiz làm bằng chứng duy nhất

Quiz có thể kiểm tra kiến thức nhưng không chứng minh người học điều phối được major incident. Với kỹ năng thực hành, cần scenario hoặc demonstration.

### 15.3. Đặt baseline trước đào tạo

Ghi:
- Performance trước can thiệp.
- Exercise result.
- Tần suất gap.
- Service exposure.
- Metric definition.
- Sample size.
- Known limitations.

Không có baseline thì khó xác định cải tiến có liên quan đến training hay do traffic/service mix thay đổi.

### 15.4. Đánh giá transfer sau một khoảng thời gian

Sau training:
- Quan sát exercise tiếp theo.
- Review incident records.
- Kiểm tra runbook usage.
- Phỏng vấn on-call.
- Kiểm tra action adoption.
- So sánh với baseline và cohort phù hợp.

Khoảng thời gian tùy tần suất cơ hội áp dụng; không đợi một incident thật nếu có thể dùng simulation an toàn.

### 15.5. Đo hiệu quả, không chỉ completion

Metrics gợi ý:
- Competency pass rate theo objective.
- Time to find/use runbook.
- Role/authority accuracy.
- Decision log completeness.
- Recovery verification quality.
- Handoff completeness.
- Repeat gap rate.
- Action verification.
- Confidence/feedback của participant.
- Customer/operational outcome khi có đủ evidence.

Không thưởng/phạt theo score exercise đơn lẻ.

## 16. Cập nhật tài liệu và đào tạo cùng nhau

Tài liệu và năng lực phải đồng bộ. Nếu runbook thay đổi nhưng training không cập nhật, người học có thể tiếp tục dùng cách cũ.

### 16.1. Change impact assessment

Khi tài liệu thay đổi, xác định:
- Audience nào bị ảnh hưởng?
- Thay đổi có tác động tới decision/action không?
- Có cần briefing ngay?
- Có cần hands-on practice?
- Có cần đổi quiz/assessment?
- Có cần cập nhật alert link/bot?
- Có cần deprecate tài liệu cũ?
- Ai xác nhận adoption?

### 16.2. Phân loại mức thay đổi

- Editorial: sửa typo/format, thường không cần training.
- Clarification: làm rõ cách hiểu, có thể cần thông báo.
- Operational: thay đổi bước, owner hoặc decision point; cần briefing/practice.
- High-risk: thay đổi production action, approval, security hoặc recovery; cần review, targeted training và exercise trước khi có hiệu lực nếu khả thi.

### 16.3. Version alignment

Runbook, slide, video, quiz và exercise scenario cần trỏ tới version policy phù hợp. Ghi ngày hiệu lực và thông báo khi phiên bản cũ hết hiệu lực.

### 16.4. Change communication

Thông báo cần nêu:
- Điều gì thay đổi?
- Vì sao?
- Ai bị ảnh hưởng?
- Khi nào có hiệu lực?
- Người dùng phải làm gì?
- Tài liệu cũ xử lý thế nào?
- Cần training/assessment nào?
- Contact/owner để hỏi.

Không gửi thông báo chung mà không chỉ rõ hành động người nhận cần làm.

## 17. Lập kế hoạch và lịch đào tạo

### 17.1. Training plan theo priority

Một kế hoạch có thể gồm:
- Critical gaps: briefing/containment ngay, targeted exercise sớm.
- High gaps: cohort theo role, hands-on practice và assessment.
- Medium gaps: scheduled learning, refresh và documentation update.
- Low gaps: self-service material, knowledge base và review trigger.

### 17.2. Lịch và tần suất

Cân nhắc:
- On-call rotation.
- New joiner onboarding.
- Service release/architecture change.
- Policy update.
- Seasonal peak.
- Exercise cadence.
- Staff turnover.
- Long interval between rare incidents.

Training cho sự kiện hiếm/high-impact cần refresher và job aids vì kỹ năng dễ suy giảm nếu ít dùng.

### 17.3. Nguồn lực

Ghi:
- Facilitator.
- Service expert.
- Sandbox/environment.
- Participant time.
- Exercise controller.
- Observer.
- Access/permissions.
- Support/coverage backfill.
- Budget nếu có.

Không lên lịch training mà không có người thay ca trực hoặc thời gian thực hành phù hợp.

### 17.4. Không làm gián đoạn vận hành

Chia cohort, chọn thời điểm và giữ on-call coverage. Với nội dung critical, có thể dùng nhiều buổi ngắn, recording có kiểm soát và thực hành theo nhóm.

## 18. Theo dõi action và đóng learning gap

Mỗi gap cần một action record có thể kiểm tra.

### 18.1. Trường action

- Gap ID.
- Action ID.
- Action description.
- Type: document/process/tooling/training/architecture.
- Owner.
- Sponsor.
- Due date.
- Dependencies.
- Acceptance criteria.
- Verification method.
- Status.
- Evidence link.
- Residual risk.
- Review/reopen trigger.

### 18.2. Trạng thái action

- Proposed.
- Approved.
- Planned.
- In progress.
- Implemented.
- Verified.
- Deferred.
- Risk accepted.
- Cancelled.

Implemented không đồng nghĩa Verified. Training completed không đồng nghĩa competency demonstrated.

### 18.3. Acceptance criteria

Ví dụ gap: IC không xác nhận decision authority trong tabletop.

Action:
- Cập nhật incident command guide.
- Thêm authority card vào incident channel.
- Đào tạo IC cohort.
- Tổ chức role rotation exercise.

Acceptance:
- Người học xác định đúng decision owner trong scenario.
- Handoff có acknowledgement.
- Decision log ghi rõ authority.
- Service owner xác nhận tài liệu đúng.
- Exercise không lặp lại gap trong cohort được đánh giá.

### 18.4. Reopen trigger

Mở lại gap khi:
- Exercise mới lặp lại cùng behavior.
- Incident thật cho thấy tài liệu không dùng được.
- Policy/architecture thay đổi.
- Action không giảm recurrence.
- Owner/permission thay đổi.
- Evidence trước đó không còn phù hợp.

## 19. Mẫu learning gap register

```yaml
learning_gap:
  id: GAP-2026-018
  title: "Recovery is declared before end-to-end verification"
  source:
    type: "incident_postmortem"
    reference: "<incident-or-review-reference>"
    observed_at: "<timestamp>"
  scope:
    services:
      - "<service>"
    roles:
      - "incident-commander"
      - "service-owner"
  observed_condition:
    fact: "Incident was marked recovered before critical journey checks completed"
    expected: "Recovery criteria verified for the affected scope"
    unknowns:
      - "Whether an independent verification existed in another system"
  classification:
    - "procedure_gap"
    - "documentation_gap"
    - "skill_gap"
  risk:
    priority: "HIGH"
    rationale: "Premature recovery status may mislead customers and responders"
  interventions:
    - type: "document"
      action: "Update recovery checklist and state definitions"
      owner: "<service-owner>"
      due_date: "<date>"
      acceptance_criteria: "Checklist reviewed and linked from incident workflow"
    - type: "training"
      action: "Run recovery-verification scenario"
      audience:
        - "incident-commanders"
        - "service-owners"
      owner: "<training-owner>"
      due_date: "<date>"
      acceptance_criteria: "Participants verify all required scope and evidence"
  verification:
    method: "tabletop_and_record_review"
    verifier: "<independent-reviewer>"
    status: "PLANNED"
  residual_risk: "<description>"
```

Mẫu giả định. Không sao chép incident ID, role hoặc priority thành dữ liệu production.

## 20. Mẫu tài liệu change record

```yaml
document_change:
  document_id: "<document-id>"
  title: "<runbook-or-policy-title>"
  owner: "<owner-role>"
  current_version: "3.1"
  proposed_version: "3.2"
  trigger_gap_ids:
    - "GAP-2026-018"
  change_type: "OPERATIONAL"
  summary:
    - "Add explicit recovery verification criteria"
    - "Clarify partial recovery and reopen handling"
  affected_audiences:
    - "on-call"
    - "incident-commanders"
    - "service-owners"
  reviewers:
    - "<technical-reviewer>"
    - "<policy-owner>"
  approval:
    required: true
    approver: "<authorized-owner>"
  effective_date: "<date>"
  training_required:
    - "targeted briefing"
    - "recovery verification exercise"
  supersedes: "<old-version-reference>"
  verification:
    - "independent task walk-through"
    - "exercise scenario"
```

## 21. Mẫu training plan

```yaml
training_plan:
  plan_id: "<plan-id>"
  linked_gap_ids:
    - "<gap-id>"
  priority: "HIGH"
  audience:
    roles:
      - "incident-commander"
      - "service-owner"
    cohort: "<cohort>"
    prerequisites:
      - "incident policy briefing"
  competency:
    current_state: "<observed behavior>"
    target_state: "<observable behavior>"
    objectives:
      - "Confirm recovery criteria and evidence"
      - "Record scope, owner and unresolved workstreams"
  learning_design:
    methods:
      - "pre-read"
      - "facilitated tabletop"
      - "hands-on practice"
      - "debrief"
    duration: "<duration>"
    facilitator: "<role>"
    environment: "<approved-sandbox>"
  assessment:
    method: "scenario_observation"
    pass_criteria:
      - "All critical recovery checks are performed"
      - "Unknowns and partial recovery are stated accurately"
    evidence_location: "<controlled-reference>"
  follow_up:
    review_after: "<interval>"
    measures:
      - "exercise performance"
      - "record quality"
      - "repeat gap rate"
  owner: "<training-owner>"
  due_date: "<date>"
```

## 22. Tình huống xuyên suốt: recovery được tuyên bố quá sớm

Tình huống **mô phỏng**: Trong một major incident, gateway error giảm sau traffic shift. Incident record được chuyển Resolved. Sau đó Support tiếp tục nhận reports từ Mobile Checkout; transaction reconciliation vẫn còn mở và synthetic test theo client chưa hoàn tất.

### 22.1. Phát hiện gap

Evidence:
- Incident timeline cho thấy Resolved trước khi synthetic test hoàn tất.
- Status page ghi service restored.
- Support macro không phân biệt Web và Mobile.
- Runbook chỉ yêu cầu kiểm tra gateway health.
- Service owner chưa xác nhận data/reconciliation state.

### 22.2. Phân loại

- Procedure gap: recovery criteria không bao phủ toàn bộ user journey.
- Documentation gap: runbook thiếu partial recovery và verification.
- Skill gap: người điều phối không biết phải giữ Monitoring state.
- Coordination gap: Support chưa nhận delta guidance.
- Tooling gap: dashboard thiếu segment breakdown.

### 22.3. Remediation

1. Sửa recovery checklist.
2. Bổ sung trạng thái Partial recovery/Monitoring.
3. Thêm synthetic theo client/region.
4. Cập nhật Support macro.
5. Đào tạo IC và Service Owner.
6. Diễn tập recovery verification.
7. Audit một mẫu incident tiếp theo.

### 22.4. Xác minh

Không chỉ kiểm tra tài liệu đã publish. Người học phải:
- Xác định đúng scope.
- Kiểm tra critical journey.
- Nêu transaction unknown.
- Giữ trạng thái phù hợp.
- Đồng bộ Support/Comms.
- Ghi evidence và owner.

## 23. Tình huống đối trọng: người trực không biết failover nhưng thiếu authority

Một tabletop cho thấy on-call không thực hiện failover. Ban đầu gap được ghi là “thiếu kỹ năng”. Review sâu hơn cho thấy:
- Người trực biết các bước kỹ thuật.
- Runbook yêu cầu approval của service owner.
- Contact list không cập nhật.
- Service owner không có backup.
- Dashboard replica lag không truy cập được từ role on-call.

### 23.1. Chẩn đoán đúng

Đây là authority, documentation, access/tooling và coverage gap; đào tạo đơn thuần không giải quyết.

### 23.2. Biện pháp

- Cập nhật primary/backup approver.
- Làm rõ quyền emergency containment.
- Cấp dashboard read access phù hợp.
- Sửa runbook và escalation path.
- Diễn tập approval và failover trong môi trường an toàn.
- Review quyền định kỳ.

### 23.3. Bài học

Không gán lỗi kỹ năng trước khi kiểm tra điều kiện để người học thực hiện được hành động.

## 24. Tình huống đối trọng: runbook cũ và nhiều bản sao

Sau khi thay đổi queue platform, một team cập nhật wiki nhưng alert vẫn liên kết tới PDF cũ. On-call làm theo lệnh cũ và gây retry storm.

### 24.1. Gap

- Source of truth không rõ.
- Link trong alert không được cập nhật.
- Tài liệu cũ chưa deprecate.
- Change impact assessment thiếu audience.
- Không có task walk-through sau publish.

### 24.2. Biện pháp

- Chỉ định document owner.
- Chọn canonical runbook.
- Sửa link alert/portal.
- Đánh dấu bản cũ superseded.
- Cập nhật training/job aid.
- Thêm test link và runbook review vào change checklist.
- Diễn tập queue failure với version mới.

### 24.3. Xác minh

Người trực độc lập tìm tài liệu từ alert và thực hiện scenario trong sandbox. Không yêu cầu họ nhớ URL mới từ thông báo.

## 25. Tình huống đối trọng: đào tạo hoàn tất nhưng gap vẫn lặp lại

Một cohort đã tham gia khóa Incident Command và hoàn thành quiz. Trong exercise tiếp theo, IC vẫn không phân role và decision log thiếu owner.

### 25.1. Vì sao completion chưa đủ?

- Quiz đo kiến thức, không đo kỹ năng.
- Nội dung không có practice.
- Scenario khác bối cảnh thực.
- Người học chưa có cơ hội áp dụng.
- Authority/process vẫn chưa rõ.
- Assessment criteria không bao phủ behavior.

### 25.2. Điều chỉnh

- Dùng role-play và scenario có inject.
- Quan sát hành vi phân role/decision.
- Bổ sung authority card.
- Coaching theo nhóm.
- Tổ chức refresher ngắn.
- Review record thật sau một thời gian.
- Kiểm tra process/tooling song song.

### 25.3. Xác minh

Đánh giá lại qua exercise tương đương và incident record sau đó. Ghi sample size và giới hạn; không tuyên bố gap đã đóng chỉ vì điểm quiz cao.

## 26. Governance: duy trì vòng cập nhật

### 26.1. Các nhịp review

- Sau major incident: ghi gap và immediate actions.
- Sau tabletop/game day: debrief và update learning register.
- Hàng tháng/quý: review gap high-risk và overdue actions.
- Khi có architecture/tool/policy change: change impact assessment.
- Khi onboarding: kiểm tra learning path và access.
- Định kỳ: document owner review, link/access check và competency refresh.

Tần suất thực tế tùy risk và cadence vận hành.

### 26.2. Review board hoặc owner group

Có thể gồm:
- Incident Management owner.
- Service/SRE/Platform owner.
- Training/Learning owner.
- Security/Data/Privacy reviewer.
- Support/Comms representative.
- Risk/Compliance khi cần.
- Sponsor cho cross-team issue.

Mục tiêu là quyết định priority, ownership và nguồn lực, không tạo thêm cuộc họp không có quyền hành động.

### 26.3. Dashboard learning loop

Theo dõi:
- Open gaps theo priority.
- Gap age.
- Actions by type/status.
- Overdue actions.
- Documents overdue for review.
- Training coverage theo role.
- Competency assessment results.
- Repeat gap rate.
- Exercise findings.
- Verified effectiveness.
- Residual risk.

Không dùng dashboard này làm bảng xếp hạng cá nhân.

### 26.4. Đóng gap

Gap chỉ được đóng khi:
- Nguyên nhân/loại gap được hiểu đủ.
- Interventions được triển khai.
- Tài liệu có owner/version/approval.
- Audience được thông báo/đào tạo phù hợp.
- Competency hoặc control được xác minh.
- Evidence lưu lại.
- Residual risk được chấp nhận đúng authority.
- Có trigger reopen nếu điều kiện thay đổi.

## 27. Những phản mẫu cần tránh

| Phản mẫu | Rủi ro | Cách làm tốt hơn |
| --- | --- | --- |
| Mọi gap đều biến thành khóa học | Không xử lý process/tool/authority | Phân loại gap trước. |
| “Nhắc nhở mọi người cẩn thận” | Không có hành vi/acceptance rõ | Viết observable objective và control. |
| Đếm attendance là competency | Người học có thể chưa làm được | Practical assessment và behavior evidence. |
| Chỉ sửa wiki | Alert vẫn link bản cũ | Source of truth, link audit và deprecation. |
| Tài liệu không có owner | Nội dung lỗi thời | Named owner, reviewer và review date. |
| Runbook chỉ có command | Không có precondition/stop/verify | Viết trigger, scope, guardrails, rollback và outcome. |
| Không kiểm tra access | On-call không mở được tài liệu | Task walk-through bằng role thực tế. |
| Đào tạo thay cho authority | Người học biết nhưng không được phép làm | Sửa decision rights/escalation. |
| Diễn tập chỉ để trình diễn | Không tạo evidence | Objective, observer checklist và debrief. |
| Chấm điểm theo tốc độ đơn lẻ | Bỏ qua safety/quality | Đánh giá đúng hành vi và outcome. |
| Đóng gap khi publish | Chưa kiểm tra adoption | Verify qua exercise/operation. |
| Không cập nhật quiz sau policy change | Đánh giá theo nội dung cũ | Version alignment. |
| Không deprecate tài liệu cũ | Người trực dùng nhầm | Superseded notice và link migration. |
| Không ghi unknowns | Kết luận quá sớm | Evidence/uncertainty/owner rõ. |
| Giao action tập thể | Không ai accountable | Một owner, contributors và verifier. |

## 28. Checklist cập nhật tài liệu và kế hoạch đào tạo

**Phát hiện và phân tích:**

- [ ] Gap có source/evidence.
- [ ] Observed và expected behavior rõ.
- [ ] Fact/hypothesis/unknown được tách.
- [ ] Gap được phân loại đúng.
- [ ] Risk, scope và audience được xác định.
- [ ] Đã kiểm tra process/tooling/authority/architecture.

**Tài liệu:**

- [ ] Source of truth rõ.
- [ ] Owner/reviewer/approver rõ.
- [ ] Trigger, preconditions, steps, verification, stop/rollback có đủ.
- [ ] Version/effective date/review date có.
- [ ] Link và access được kiểm tra.
- [ ] Tài liệu cũ được deprecate.
- [ ] Security/privacy classification phù hợp.
- [ ] Task walk-through đã thực hiện.

**Đào tạo:**

- [ ] Audience và competency matrix.
- [ ] Learning objectives quan sát được.
- [ ] Phương pháp phù hợp loại gap.
- [ ] Prerequisites/access/environment sẵn sàng.
- [ ] Scenario/assessment có success criteria.
- [ ] Facilitator/observer/debrief được bố trí.
- [ ] Safety boundary rõ.
- [ ] Follow-up/refresh được lên lịch.

**Xác minh và governance:**

- [ ] Acceptance criteria có evidence.
- [ ] Implemented và Verified tách biệt.
- [ ] Adoption/behavior transfer được đánh giá.
- [ ] Repeat gap/operational outcome được theo dõi.
- [ ] Side effects và residual risk được ghi.
- [ ] Owner, due date, sponsor và verifier rõ.
- [ ] Reopen trigger được định nghĩa.
- [ ] Lessons được chia sẻ đúng audience.

## 29. Bài tập thực hành và gợi ý đáp án

### Bài tập A — Gap từ postmortem

Một incident cho thấy Support dùng workaround cũ sau khi mitigation thay đổi.

**Yêu cầu:** Viết gap statement, phân loại và đề xuất action.

*Gợi ý đáp án:* Ghi evidence về thời điểm strategy change, message version và macro cũ. Gap có thể là documentation, coordination và tooling. Cập nhật canonical message, macro version, notification/ACK workflow và training Support.

### Bài tập B — Không biết hay không thể làm?

On-call không thực hiện failover trong exercise.

**Yêu cầu:** Nêu ít nhất năm câu hỏi trước khi đề xuất đào tạo.

*Gợi ý đáp án:* Họ có biết criteria? Runbook có đúng? Có dashboard? Có quyền? Approver có sẵn? Backup path? Có preconditions? Đây là skill, authority, tooling hay procedure gap?

### Bài tập C — Learning objective

Một IC không ghi decision rationale trong incident.

**Yêu cầu:** Viết learning objective có thể đánh giá.

*Gợi ý đáp án:* Trong tabletop, IC ghi mỗi quyết định quan trọng với timestamp, situation/evidence, options, rationale, approver, owner và next review; observer chấm theo decision-log rubric.

### Bài tập D — Tài liệu cũ

Alert liên kết tới PDF runbook đã lỗi thời sau khi queue platform thay đổi.

**Yêu cầu:** Lập document change plan.

*Gợi ý đáp án:* Xác định source of truth, owner, version, sửa nội dung/link, deprecate PDF, cập nhật alert/portal, thông báo audience, task walk-through và queue exercise.

### Bài tập E — Đào tạo đã xong nhưng behavior không đổi

Nhân viên hoàn thành quiz nhưng vẫn không nhận diện stop condition.

**Yêu cầu:** Điều chỉnh assessment.

*Gợi ý đáp án:* Scenario có inject khiến guardrail bị chạm; yêu cầu participant dừng action, nêu evidence, báo IC và ghi decision. Quan sát hành vi thay vì chỉ hỏi định nghĩa.

### Bài tập F — Gap mang tính hệ thống

Nhiều service không có dashboard theo tenant; customer impact bị aggregate che.

**Yêu cầu:** Có nên tổ chức khóa học cho on-call không?

*Gợi ý đáp án:* Training có thể hướng dẫn phân đoạn bằng nguồn hiện có, nhưng remediation chính là observability/platform. Tạo systemic problem, owner, roadmap, temporary guidance và xác minh coverage.

### Bài tập G — Ưu tiên gap

Một gap authority có thể làm chậm failover critical; một gap formatting làm tài liệu khó đọc.

**Yêu cầu:** Xếp priority và giải thích.

*Gợi ý đáp án:* Authority gap có risk cao hơn và cần làm rõ decision rights/backup ngay. Formatting gap vẫn nên sửa nhưng không thay thế remediation critical.

### Bài tập H — Diễn tập end-to-end learning loop

Chia nhóm thành Incident Management Owner, Service Owner, IC, Technical Lead, Training Owner, Document Owner, Support/Comms, Security Reviewer, Facilitator và Scribe. Người hướng dẫn đưa các lượt:

1. Incident thật cho thấy recovery được declare quá sớm.
2. Postmortem đề xuất “đào tạo IC”.
3. Tabletop cho thấy runbook thiếu partial recovery.
4. Support vẫn dùng macro cũ.
5. Service owner không rõ ai có quyền approve.
6. Người trực không truy cập được dashboard.
7. Training quiz pass nhưng simulation fail.
8. Tài liệu mới được publish nhưng alert link cũ.
9. Một exercise phát hiện gap mới.
10. Action owner báo Done nhưng chưa có verification.
11. Sponsor chưa cấp nguồn lực cho platform fix.
12. Incident tiếp theo lặp lại cùng behavior.

Nhóm phải:
- Viết gap records có evidence.
- Phân loại nhiều loại gap.
- Ưu tiên theo risk.
- Xác định audience/competency.
- Viết learning objectives.
- Lập document change và training plan.
- Thiết kế assessment/exercise.
- Đặt acceptance criteria và verifier.
- Theo dõi adoption/operational outcome.
- Xử lý residual risk và reopen.

**Tiêu chí đánh giá:** Không quy mọi gap thành đào tạo; tài liệu có owner/version; objective quan sát được; assessment phù hợp; action có evidence/owner; gap chỉ đóng sau verification; process/tool/authority issues được xử lý đúng.

## 30. Câu hỏi ôn tập

1. Vì sao cần chuyển lessons learned thành tài liệu và đào tạo?
2. Những nguồn nào có thể phát hiện learning gap?
3. Knowledge gap khác skill, procedure, documentation, tooling và authority gap thế nào?
4. Làm sao viết gap statement dựa trên evidence?
5. Vì sao cần tách fact, interpretation, hypothesis và unknown?
6. Các yếu tố nào dùng để ưu tiên gap?
7. Làm sao xác định đúng audience?
8. Competency matrix cần mô tả những gì?
9. Learning objective tốt có đặc điểm nào?
10. Khi nào nên sửa tài liệu thay vì tổ chức khóa học?
11. Khi nào cần thay đổi tooling/architecture/authority?
12. Runbook tốt cần trigger, precondition, stop và verification ra sao?
13. Document control cần metadata nào?
14. Làm sao xử lý tài liệu cũ và nhiều bản sao?
15. Training plan cần những trường nào?
16. Tabletop khác hands-on lab và game day thế nào?
17. Làm sao bảo đảm exercise an toàn?
18. Debrief không đổ lỗi cần nguyên tắc nào?
19. Vì sao attendance/quiz không đủ chứng minh competency?
20. Làm sao đo behavior transfer và operational outcome?
21. Khi tài liệu thay đổi, training và alert link cần đồng bộ thế nào?
22. Implemented khác Verified ra sao?
23. Khi nào cần reopen một learning gap?
24. Làm sao đánh giá residual risk và xử lý action thiếu nguồn lực?
25. Một learning loop hoàn chỉnh cần bằng chứng nào để chứng minh gap đã được khép lại?

**Kết quả mong đợi:** Người học có thể **cập nhật tài liệu và kế hoạch đào tạo từ khoảng trống phát hiện** bằng cách thu thập evidence, phân loại đúng loại gap, ưu tiên theo risk, xác định audience và competency, rồi chọn thay đổi tài liệu, quy trình, công cụ hoặc đào tạo phù hợp. Mỗi can thiệp có owner, version, objective, acceptance criteria và verifier. Hiệu quả được xác minh qua hành vi trong diễn tập/công việc, chất lượng response và xu hướng recurrence; nhờ đó lessons từ incident trở thành năng lực vận hành được duy trì và cải thiện liên tục.
