# Đánh giá hiện trạng quy trình, công cụ và năng lực đội ngũ

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Xác định phạm vi đánh giá năng lực quản lý sự cố theo service, business journey, team, region, dependency và mức criticality.
2. Xây dựng khung đánh giá bao phủ governance, detection, declaration, command, investigation, mitigation, recovery, communication, postmortem, prevention và learning.
3. Thu thập bằng chứng từ policy, runbook, incident records, metrics, alert history, interviews, task walkthroughs, tabletop và operational reviews.
4. Phân biệt tài liệu được công bố với cách quy trình thực sự được thực hiện trong ca trực.
5. Đánh giá observability, incident tooling, service catalog, dependency map, ChatOps, paging, status communication và audit trail.
6. Đánh giá năng lực theo vai trò như Incident Commander, Technical Lead, on-call engineer, Service Owner, Scribe, Communications Lead, Support và specialist.
7. Đánh giá on-call coverage, workload, backup, handoff, training và khả năng huy động nguồn lực.
8. Sử dụng maturity rubric để mô tả hiện trạng theo bằng chứng, tránh biến maturity score thành bảng xếp hạng hoặc đánh giá cá nhân.
9. Phát hiện khoảng trống về policy, ownership, process, tooling, data, competency, capacity và cross-team coordination.
10. Ưu tiên gap theo likelihood, impact, blast radius, detectability, recovery capability, service criticality và confidence.
11. Thiết lập baseline có metric definition, denominator, time window, segmentation và data-quality limitations.
12. Xác định target state phù hợp với risk appetite, business needs và khả năng đầu tư.
13. Chuyển kết quả đánh giá thành roadmap theo giai đoạn, có owner, sponsor, dependencies, milestone và acceptance criteria.
14. Thiết lập governance để theo dõi adoption, kiểm tra hiệu quả, cập nhật roadmap và quản lý residual risk.

Bài thuộc chương **Lộ trình áp dụng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục; đồng thời phát triển truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào **đánh giá hiện trạng quy trình, công cụ và năng lực đội ngũ** để tổ chức có cơ sở chọn thứ tự đầu tư và xây dựng lộ trình áp dụng phù hợp.

> **Nguyên tắc:** Đánh giá hiện trạng bằng evidence, trong bối cảnh service và rủi ro thực tế. Maturity score chỉ là cách tóm tắt một số quan sát; nó không thay thế phân tích rủi ro, không đo giá trị của từng cá nhân và không nên dùng để xếp hạng đội ngũ.

Các service, team, metric, maturity level, thời gian và ví dụ trong bài là **giả định phục vụ đào tạo**. Không xem chúng là policy, SLA, severity model hoặc target mặc định. Tổ chức cần áp dụng business context, service criticality, incident policy, security/privacy requirements và governance hiện hành.

---

## 1. Vì sao cần đánh giá hiện trạng trước khi xây dựng lộ trình?

Một chương trình incident management có thể có policy, dashboard và khóa đào tạo nhưng vẫn không vận hành hiệu quả khi incident thật xảy ra. Có thể:
- Người trực không biết ai có quyền declare hoặc nâng severity.
- Runbook có đủ bước nhưng link trong alert đã lỗi thời.
- Monitoring phát hiện component failure nhưng không nhận biết customer journey bị gián đoạn.
- Incident Commander chưa được thực hành điều phối nhiều team.
- Dependency owner không rõ hoặc không có backup.
- Recovery được tuyên bố khi một số tenant/region vẫn lỗi.
- Postmortem tạo action nhưng không có owner hoặc verification.
- On-call coverage không đủ trong giờ cao điểm hoặc ngày nghỉ.
- Tooling có nhiều hệ thống nhưng không có shared incident record.

Đánh giá hiện trạng giúp phân biệt khoảng cách giữa thiết kế trên giấy và khả năng thực hiện trong vận hành. Kết quả là một baseline để ưu tiên đầu tư, không phải một cuộc kiểm tra nhằm tìm người có lỗi.

### 1.1. Những câu hỏi đánh giá cần trả lời

- Tổ chức phát hiện service impact bằng cách nào?
- Ai có authority declare, classify và lead incident?
- Các team có cùng hiểu severity và escalation criteria?
- Có thể tìm service owner/dependency owner nhanh không?
- Runbook có đúng, dễ tìm, có stop condition và recovery verification?
- Tooling có hỗ trợ incident lifecycle end-to-end?
- Các team có thể phối hợp và truyền thông khi root cause chưa rõ?
- Recovery có được xác nhận theo user journey, data và customer scope?
- Postmortem có tạo ra cải tiến được verify?
- Đội ngũ có đủ kỹ năng, staffing và backup để duy trì response?
- Rủi ro nào cần containment hoặc remediation ngay?
- Những thay đổi nào tạo tác động lớn nhất với nguồn lực hiện có?

### 1.2. Đánh giá không phải là kiểm kê tài liệu

Có runbook không có nghĩa runbook dùng được. Có incident tool không có nghĩa timeline/ownership đầy đủ. Có khóa học không có nghĩa người học thực hiện được hành động. Phải quan sát workflow và kiểm tra bằng scenario.

### 1.3. Đánh giá theo risk và service context

Một service thanh toán, identity hoặc data platform có thể cần tiêu chí và mức assurance khác một service nội bộ ít critical. Không áp dụng cùng một checklist hoặc maturity target cho mọi service mà không xét business impact.

## 2. Xác định phạm vi và ranh giới đánh giá

Phạm vi quá rộng làm kết quả chung chung; phạm vi quá hẹp có thể bỏ sót dependency và coordination gaps.

### 2.1. Các chiều scope

- **Organization:** business unit, team, region, vendor/partner.
- **Service:** critical customer-facing services, shared platforms, internal systems.
- **Journey:** login, checkout, payment, order processing, data ingestion.
- **Lifecycle:** detect, declare, command, investigate, mitigate, recover, communicate, learn.
- **Environment:** production, staging, disaster recovery, multi-region.
- **Time:** business hours, after-hours, seasonal peaks.
- **Incident class:** availability, performance, data integrity, security/privacy, dependency, change-related.
- **Stakeholder:** engineering, operations, support, communications, leadership, customers.

### 2.2. Chọn service sample

Có thể chọn:
- Critical services có customer impact lớn.
- Shared dependencies có nhiều consumer.
- Services có recurrence hoặc major incidents gần đây.
- Services mới triển khai hoặc vừa thay đổi architecture.
- Services có on-call/ownership chưa rõ.
- Một vài service đại diện có maturity khác nhau.

Không chỉ chọn các team tự nguyện hoặc có tài liệu đẹp. Cần mẫu đủ đa dạng để nhìn thấy rủi ro hệ thống.

### 2.3. Đánh giá dependency xuyên ranh giới team

Một service có thể phụ thuộc identity, database, network, queue, certificate, cloud control plane hoặc vendor. Đánh giá phải bao gồm owner và escalation của các dependency quan trọng, không chỉ team trực tiếp sở hữu service.

### 2.4. Ghi rõ ngoài phạm vi

Ví dụ:
- Kiểm toán bảo mật chuyên sâu do Security thực hiện riêng.
- Disaster recovery certification có chương trình riêng.
- Vendor internal process không có quyền truy cập.
- HR performance evaluation không thuộc assessment này.

Ghi giới hạn để người đọc không hiểu kết quả là chứng nhận toàn diện.

## 3. Khung đánh giá end-to-end

Nên đánh giá toàn bộ lifecycle và các năng lực hỗ trợ.

| Domain | Câu hỏi trọng tâm | Bằng chứng tiêu biểu |
| --- | --- | --- |
| Governance & policy | Có authority, severity và escalation rõ? | Policy, RACI, approval records. |
| Service ownership | Biết ai sở hữu service/dependency? | Service catalog, on-call registry. |
| Detection & observability | Có phát hiện impact và scope? | SLI/SLO, alerts, synthetic, RUM. |
| Triage & declaration | Có correlate signals và declare đúng lúc? | Incident timelines, alert history. |
| Incident Command | Có role, bridge, cadence và decision log? | Incident records, exercise artifacts. |
| Investigation | Có evidence, hypotheses và parallel workstreams? | Technical notes, traces, change history. |
| Mitigation | Có guardrails, approval, stop/rollback? | Runbooks, change records. |
| Recovery | Có end-to-end verification và partial recovery? | Recovery evidence, customer signals. |
| Communication | Có SITREP và approved external updates? | Message history, templates. |
| Post-incident learning | Có blameless analysis và verified actions? | Postmortems, problem records. |
| Prevention | Có recurrence analysis và systemic remediation? | Trend reviews, action portfolio. |
| Tooling & automation | Tool có an toàn, tích hợp và audit được? | Integration design, access logs. |
| People & capacity | Có role competency, coverage và backup? | Training matrix, schedules, exercises. |
| Data & metrics | Metric có định nghĩa, denominator và quality? | Metric registry, dashboards. |

### 3.1. Đánh giá domain độc lập nhưng tìm dependency giữa domain

Ví dụ alert quality yếu có thể làm declaration trễ; service ownership yếu làm investigation chậm; recovery criteria yếu làm incident đóng sớm; postmortem action yếu khiến recurrence tăng. Không xem các domain như những silo tách rời.

### 3.2. Không ép mọi capability vào một score tổng

Có thể có policy tốt nhưng thiếu on-call coverage; hoặc kỹ sư rất giỏi nhưng thiếu quyền và tooling. Một điểm trung bình có thể che một gap critical. Báo cáo nên trình bày profile theo domain cùng các critical risks.

## 4. Lập kế hoạch thu thập evidence

Một assessment đáng tin cần nhiều nguồn evidence độc lập. Phỏng vấn đơn lẻ hoặc tự đánh giá không đủ.

### 4.1. Nguồn evidence

- Incident policy, severity matrix, escalation policy.
- Service catalog, ownership/dependency map.
- Runbooks, playbooks, checklists, communication templates.
- Incident records, timelines, decision logs, handoffs.
- Alert definitions, paging history, dashboards, SLI/SLO.
- Change/deployment records.
- Postmortems, problem records, remediation status.
- Training records, competency matrix, exercise results.
- On-call schedule, coverage, workload and escalation.
- Tool configuration, integration and audit logs.
- Support tickets/customer reports, status communication.
- Near misses, security/audit findings, vendor incidents.

### 4.2. Triangulation

So sánh ít nhất ba góc nhìn khi phù hợp:
1. Quy trình chính thức nói gì.
2. Người thực hiện mô tả điều họ làm.
3. Incident/exercise/tool records cho thấy điều gì xảy ra.

Nếu ba nguồn không khớp, đó là finding cần điều tra. Không mặc định tài liệu hoặc phỏng vấn là sự thật cuối cùng.

### 4.3. Evidence register

Ghi source, owner, thời gian, phạm vi, access classification và finding được hỗ trợ. Không sao chép raw secrets, personal data hoặc customer payload không cần thiết.

### 4.4. Chất lượng evidence

Phân biệt:
- Direct observation.
- System-generated record.
- Approved policy/document.
- Interview statement.
- Self-assessment.
- Inference.
- Unknown/unavailable.

Nêu confidence và giới hạn. Một mẫu nhỏ không đại diện cho toàn bộ tổ chức.

## 5. Phỏng vấn stakeholder và quan sát công việc

Phỏng vấn giúp hiểu bối cảnh và cách người vận hành đưa ra quyết định.

### 5.1. Nhóm cần tham vấn

- On-call engineers.
- Incident Commanders.
- Technical Leads.
- Service/Platform owners.
- Support/Customer Success.
- Communications/PR.
- Security/Privacy/Data.
- SRE/Observability.
- Change/release management.
- Leadership/sponsors.
- Vendor/partner liaison.

### 5.2. Câu hỏi cho on-call

- Bạn nhận biết alert nào cần response?
- Tìm runbook và owner ở đâu?
- Khi chưa biết service gây lỗi, bạn làm gì?
- Khi nào bạn declare hoặc escalate?
- Bạn có quyền thực hiện mitigation nào?
- Ai approve action có blast radius lớn?
- Điều gì khiến bạn phải dừng?
- Handoff cần thông tin gì?
- Có lần nào bạn không thể làm đúng quy trình vì tooling/access/capacity?

### 5.3. Câu hỏi cho Incident Commander

- Làm thế nào xác lập severity?
- Làm sao chỉ định role và backup?
- Situation picture được cập nhật ở đâu?
- Nhịp SITREP được quyết định thế nào?
- Quyết định được ghi và phê duyệt ra sao?
- Khi nào tách workstream hoặc nhiều incident?
- Recovery criteria do ai xác nhận?
- Khi nào chuyển IC và đóng incident?

### 5.4. Câu hỏi cho Service Owner

- Service criticality và dependency được cập nhật ở đâu?
- Có SLI/SLO theo customer journey?
- Có known failure modes và recovery procedure?
- Backup owner/on-call có sẵn?
- Action từ postmortem có được verify?
- Residual risk được ai chấp nhận?

### 5.5. Quan sát task walkthrough

Đề nghị người dùng role thực hiện:
- Tìm owner từ alert.
- Mở runbook.
- Tạo incident record.
- Declare và phân role.
- Tạo SITREP.
- Ghi decision.
- Thực hiện một recovery check trong sandbox.
- Handoff cho người khác.

Ghi thời gian, lỗi, câu hỏi và bước phụ thuộc vào trí nhớ. Không hướng dẫn trong lúc đo trừ khi safety yêu cầu; debrief sau đó.

### 5.6. Psychological safety

Nói rõ assessment nhằm cải thiện hệ thống. Không ghi phỏng vấn thành ranking cá nhân. Cho phép người tham gia nêu unknowns và vấn đề authority/tooling mà không bị quy kết.

## 6. Đánh giá governance, policy và decision rights

### 6.1. Incident policy

Kiểm tra policy có xác định:
- Incident definition và trigger.
- Severity criteria.
- Declaration/escalation authority.
- IC assignment và transfer.
- Roles/responsibilities.
- Communication requirements.
- Mitigation/approval boundary.
- Recovery/closure criteria.
- Postmortem requirements.
- Exception/break-glass.
- Review cadence và policy owner.

### 6.2. Authority matrix

Xác định ai có quyền:
- Declare incident.
- Nâng/hạ severity.
- Tạo bridge và page responders.
- Pause rollout.
- Rollback.
- Failover.
- Disable feature.
- Thay đổi access/routing.
- Publish external status.
- Accept residual risk.
- Close incident.

Quyền có thể khác theo environment, service, impact và time. Không chỉ dùng một RACI tổng quát nếu action cần authority cụ thể.

### 6.3. Escalation path

Kiểm tra primary/backup contact, after-hours coverage, vendor escalation và leadership escalation. Kiểm tra đường đi thực tế bằng test call hoặc exercise phù hợp, không chỉ xem contact list.

### 6.4. Policy consistency

So sánh policy với:
- Runbooks.
- ChatOps permissions.
- Incident tool states.
- Status page approval.
- On-call instructions.
- Change management.

Nếu policy yêu cầu approval nhưng bot cho phép chạy action mà không check, đó là control gap.

## 7. Đánh giá quy trình detection và observability

### 7.1. Coverage

Kiểm tra có signal cho:
- Availability.
- Latency.
- Error rate.
- Saturation.
- Queue age/backlog.
- Data correctness.
- Critical user journeys.
- Region/tenant/client.
- Dependency health.
- Security/privacy signals nếu liên quan.

### 7.2. Alert quality

Xem:
- Alert có actionable?
- Có owner?
- Có severity/priority mapping?
- Có dedup/suppression hợp lý?
- Có routing đúng?
- Có runbook link?
- Có false positive/false negative review?
- Có alert fatigue?
- Có missing signals?

### 7.3. Time to detect và blind spots

Đánh giá thời gian từ impact tới detection, nhưng ghi rõ impact start có thể ước tính. Tìm các incident được customer báo trước monitoring hoặc có segment bị aggregate che.

### 7.4. SLO và error budget

Kiểm tra SLI/SLO có gắn với customer journey và criticality không. Không giả định một service có uptime tốt nghĩa mọi chức năng đều khỏe. Xem SLO burn và business impact cùng context.

### 7.5. Service/dependency mapping

Đánh giá:
- Catalog có owner và tier?
- Dependency map có runtime evidence?
- Shared failure domains có được ghi?
- Critical dependencies có fallback?
- Contact và escalation cập nhật?
- Change mới có cập nhật map?

## 8. Đánh giá triage, declaration và severity

### 8.1. Triage

Kiểm tra cách người trực:
- Acknowledge.
- Validate signal.
- Deduplicate.
- Correlate alert.
- Xác định scope.
- Gắn service owner.
- Ghi known/unknown.
- Chuyển từ alert sang incident.

### 8.2. Declaration

Đánh giá có chờ root cause không, có declare theo impact/urgency không, có record first detection/impact/declaration riêng không.

### 8.3. Severity calibration

Lấy mẫu incident ở nhiều service/team. So sánh rationale với policy, customer impact, duration, data/security risk và blast radius. Xem lịch sử nâng/hạ severity và lý do.

### 8.4. Incident record quality

Kiểm tra:
- Service/owner.
- Impact scope.
- Timeline.
- Severity/rationale.
- Roles.
- Workstreams.
- Decisions/actions.
- Communication.
- Recovery evidence.
- Links to changes/dependencies.
- Postmortem/problem linkage.

### 8.5. Không phạt reporting

Incident count thấp hoặc severity thấp không tự chứng minh maturity cao. Xem detection coverage, near misses, customer reports và data completeness.

## 9. Đánh giá Incident Command và coordination

### 9.1. Role clarity

Kiểm tra có thể chỉ định:
- Incident Commander.
- Operations/Response Lead.
- Technical Lead.
- Scribe.
- Communications Lead.
- Liaison/Support.
- Security/Data specialist.

Xem role có backup và authority rõ không.

### 9.2. Situation management

- Có một incident record/source of truth?
- SITREP có cadence?
- Facts/hypotheses/unknowns được tách?
- Workstreams có owner và question?
- Decision log có rationale?
- Có handoff package?
- Có cơ chế chuyển IC?

### 9.3. Bridge discipline

Quan sát bridge:
- Ai điều phối?
- Ai phát lệnh?
- Updates có ngắn và có evidence?
- Technical deep dives có tách breakout?
- Stakeholder requests có owner?
- Có người ghi log?
- Có quá nhiều bridge/channel không?

### 9.4. Cross-team coordination

Kiểm tra dependency owners, partner/vendor, support, security và leadership có được huy động đúng lúc. Đánh giá khả năng xử lý nhiều incident liên quan nhưng không có cùng root cause.

## 10. Đánh giá investigation và technical response

### 10.1. Evidence-led investigation

Kiểm tra nhóm có:
- Timeline.
- Hypothesis board.
- Evidence/counter-evidence.
- Change/dependency context.
- Affected/unaffected comparison.
- Confidence labels.
- Test owner/timebox.
- Decision impact.

### 10.2. Causal reasoning

Xem có nhầm symptom với root cause không, có dừng ở “human error” không, có xem system conditions và control gaps không.

### 10.3. Workstream management

Đánh giá các team có điều tra song song có điều phối, tránh trùng việc và cập nhật findings đúng cadence không.

### 10.4. Change correlation

Kiểm tra deployment/config/vendor changes có được liên kết theo timeline nhưng không kết luận causation chỉ từ thời điểm.

### 10.5. Knowledge reuse

Kiểm tra known errors, problem records, runbooks và previous postmortems có tìm được trong lúc incident không.

## 11. Đánh giá mitigation, recovery và closure

### 11.1. Mitigation safety

- Preconditions rõ?
- Target/scope xác định?
- Authority/approval phù hợp?
- Blast radius giới hạn?
- Stop conditions?
- Rollback/fallback?
- Verification signals?
- Side effects được theo dõi?

### 11.2. Recovery verification

Đánh giá có kiểm tra:
- Critical journeys.
- Region/tenant/client scope.
- Error/latency/saturation.
- Queue/backlog.
- Data integrity/reconciliation.
- Security/privacy status.
- Support/customer signals.
- Stability window.
- Service owner confirmation.

### 11.3. Partial recovery

Có cách biểu diễn service/segment đã phục hồi và phần còn degraded không? Có tránh tuyên bố service restored quá sớm?

### 11.4. Closure

Phân biệt mitigation, recovery, resolved, closed và follow-up. Review reopen rate, closure evidence và incident có customer report sau khi đóng.

## 12. Đánh giá communication và stakeholder management

### 12.1. Internal communication

- SITREP có facts, impact, unknowns, action, owner và next update?
- Decision/authority rõ?
- Channel có audience phù hợp?
- Update cadence có thực hiện?
- Handoff giữ continuity?

### 12.2. External communication

- Ai có quyền publish?
- Có template/version?
- Có review/approval?
- Scope và wording đã được xác minh?
- Có next update time?
- Có correction/history?
- Support nhận cùng thông tin?

### 12.3. Communication under uncertainty

Đánh giá khả năng nói rõ “đang xác minh” mà vẫn cung cấp impact, workaround và next update. Không suy đoán root cause hoặc hứa recovery time thiếu căn cứ.

### 12.4. Accessibility và language

Kiểm tra nội dung có dễ hiểu, phù hợp audience, ngôn ngữ/region và kênh được sử dụng không. Không dùng technical detail nội bộ trong customer notice nếu không cần.

## 13. Đánh giá post-incident learning và prevention

### 13.1. Postmortem quality

- Timeline evidence.
- Impact scope.
- Trigger/mechanism/contributing factors.
- System conditions.
- What went well/what was difficult.
- Counterfactuals/uncertainty.
- Action owners.
- Acceptance criteria.
- Follow-up verification.

### 13.2. Problem management

Kiểm tra recurring incidents có được group theo failure mode/dependency/control gap không. Có systemic problem record và cross-team owner không?

### 13.3. Action quality

Phân biệt Proposed, Planned, Implemented và Verified. Xem action có map causal factor, owner, due date, test và outcome không.

### 13.4. Knowledge feedback

Postmortem có cập nhật:
- Runbook.
- Alert.
- Service map.
- Architecture standards.
- Training.
- Dependency inventory.
- Recovery checklist.
- Customer/support guidance.

### 13.5. Learning culture

Xem người tham gia có thể báo cáo near miss, challenge assumption và nêu process gap mà không bị đổ lỗi không.

## 14. Đánh giá tooling và integration

### 14.1. Incident management platform

Kiểm tra:
- Incident creation/state lifecycle.
- Severity/ownership.
- Timeline/decision/action log.
- Role assignment.
- Paging/acknowledgement.
- Related incident/problem linkage.
- SITREP/status updates.
- Audit/history.
- Search/reporting.
- Access control.

### 14.2. Observability stack

Kiểm tra metrics, logs, traces, synthetic, RUM, dashboards, alert routing, correlation và data retention. Xem người trực có quyền truy cập đúng trong incident không.

### 14.3. Communication tools

Kiểm tra chat/bridge/channel creation, guest access, recording policy, retention, message templates và integration với incident record.

### 14.4. ChatOps/webhooks/automation

Đánh giá:
- Authentication/signature.
- Authorization/least privilege.
- Idempotency/replay.
- Approval/guardrails.
- Secret lifecycle.
- Audit log.
- Failure handling.
- Manual fallback.

### 14.5. Tool fragmentation

Nếu timeline ở một hệ thống, actions ở hệ thống khác, communication ở chat và recovery ở dashboard, đánh giá khả năng correlation và source of truth. Không mặc định cần mua thêm tool; có thể cần tích hợp, workflow rõ hoặc ownership.

## 15. Đánh giá năng lực đội ngũ theo vai trò

### 15.1. Competency domains

- Incident lifecycle/policy.
- Severity and escalation.
- Command/role management.
- Situation awareness.
- Technical investigation.
- Safe mitigation.
- Recovery verification.
- Communication.
- Postmortem/problem analysis.
- Tooling/security.
- Handoff and collaboration.
- Exercise facilitation.

### 15.2. Role competency matrix

| Vai trò | Năng lực cốt lõi | Cách kiểm chứng |
| --- | --- | --- |
| Incident Commander | Declare, assign roles, priorities, decisions, SITREP, handoff | Tabletop/major incident simulation. |
| Technical Lead | Hypothesis, evidence, workstreams, mitigation trade-offs | Technical scenario. |
| On-call engineer | Triage, runbook, escalation, safe execution | Hands-on walkthrough. |
| Service Owner | Impact, dependency, authority, recovery and residual risk | Case review/decision exercise. |
| Scribe | Timeline, decisions, actions, timestamps | Artifact review during exercise. |
| Communications Lead | Audience, verified facts, update cadence, correction | Writing/role-play. |
| Support Lead | Customer guidance, escalation, feedback loop | Support scenario. |
| Security/Data specialist | Security/data impact and evidence handling | Scenario review. |

### 15.3. Competency levels

Có thể mô tả:
- Awareness: biết policy và nơi tìm tài liệu.
- Guided: thực hiện có hướng dẫn.
- Independent: thực hiện độc lập trong scope.
- Lead: điều phối/review người khác.
- Coach: huấn luyện và cải tiến.

Định nghĩa hành vi cụ thể cho từng level. Không dùng self-rating đơn lẻ làm bằng chứng năng lực.

### 15.4. Capacity và coverage

Đánh giá:
- Primary/backup on-call.
- After-hours coverage.
- Concurrent incident capacity.
- Staff rotation/fatigue.
- Escalation depth.
- Specialist availability.
- Training time.
- Handoff quality.
- Vendor/partner response commitments.

Năng lực không chỉ là kỹ năng; còn là thời gian, quyền, staffing và khả năng huy động.

## 16. Maturity rubric tham khảo

Rubric giúp mô tả mức độ chuẩn hóa và lặp lại của capability. Không phải chứng nhận, ranking hoặc target đồng nhất.

| Level | Mô tả | Dấu hiệu |
| --- | --- | --- |
| **1. Ad hoc** | Phụ thuộc cá nhân, phản ứng không nhất quán | Role/records/runbooks thiếu; học chủ yếu qua truyền miệng. |
| **2. Repeatable** | Có quy trình cơ bản cho một số service | Runbook/contacts tồn tại; áp dụng khác nhau giữa team. |
| **3. Defined** | Quy trình và ownership được chuẩn hóa | Policy, severity, role, communication và review rõ; có exercise. |
| **4. Measured** | Hiệu quả được đo bằng evidence | Metrics có definition; actions verified; trend review và audit. |
| **5. Adaptive** | Học tập và cải tiến liên tục | Feedback loop, resilience testing, systemic prevention và governance vận hành đều. |

### 16.1. Chấm theo domain, không chỉ một điểm

Một tổ chức có thể ở Level 4 về observability nhưng Level 1 về external communication. Báo cáo profile từng domain và critical gap.

### 16.2. Evidence threshold

Không nâng maturity chỉ vì tài liệu được publish. Cần evidence sử dụng:
- Task walkthrough.
- Incident sample.
- Exercise.
- Audit.
- Metric.
- User feedback.

### 16.3. Không dùng maturity score để phạt team

Maturity thấp có thể do service mới, shared platform constraints, staffing hoặc investment history. Dùng kết quả để phân bổ hỗ trợ và cải tiến.

### 16.4. Maturity không đồng nghĩa risk thấp

Một quy trình được chuẩn hóa có thể vẫn có single point of failure hoặc architecture risk. Risk assessment phải được thực hiện riêng.

## 17. Phương pháp assessment kết hợp

### 17.1. Document review

Đọc policy, runbook, templates, service catalog, training và postmortem. Kiểm tra version, owner, link và consistency.

### 17.2. Incident record sampling

Chọn mẫu theo:
- Severity.
- Service/region.
- Incident type.
- Duration.
- Reopened.
- Customer impact.
- Cross-team dependency.
- Recent and older period.

Không chỉ lấy incident thành công hoặc có tài liệu tốt.

### 17.3. Interviews

Phỏng vấn role khác nhau theo câu hỏi chuẩn, ghi evidence và unknowns. Tránh hỏi dẫn dắt hoặc quy kết.

### 17.4. Tabletop/walkthrough

Dùng scenario để kiểm tra:
- Declaration.
- Command roles.
- Hypothesis handling.
- Communication.
- Mitigation authority.
- Recovery.
- Handoff.

### 17.5. Tool configuration review

Kiểm tra permission, routing, integration, audit, retention và failure modes bằng read-only evidence phù hợp.

### 17.6. Data analysis

Phân tích incident trends, SLO, time metrics, recurrence, closure/reopen, alert noise và action verification. Kiểm tra definition/denominator trước khi so sánh.

### 17.7. Triangulation workshop

Đưa các findings khác nhau cùng một bàn, phân biệt confirmed, likely, disputed và unknown. Gán owner cho những điểm cần kiểm chứng tiếp.

## 18. Phân tích gap và root/systemic factors

### 18.1. Gap statement

Một finding cần:
- Current condition.
- Expected condition.
- Evidence.
- Scope.
- Risk/impact.
- Cause/hypothesis.
- Confidence.
- Owner.
- Recommended next step.

### 18.2. Phân loại nguyên nhân

- Policy/decision rights.
- Process/hand-off.
- Ownership.
- Tooling/integration.
- Observability/data.
- Competency/training.
- Capacity/staffing.
- Architecture/dependency.
- Governance/incentive.
- Documentation/knowledge.

### 18.3. Không dừng ở “cần đào tạo”

Nếu người trực không gọi đúng service owner, có thể service catalog không có owner. Nếu không thực hiện rollback, có thể authority hoặc rollback safety chưa rõ. Phải xác định điều kiện hệ thống trước khi đề xuất training.

### 18.4. Phân biệt issue riêng và systemic

Một incident record thiếu timeline có thể là lỗi riêng. Nhiều team thiếu timeline do incident tool không hỗ trợ có thể là systemic tooling gap. Group theo pattern và evidence.

## 19. Ưu tiên gap và xác định target state

### 19.1. Risk scoring dimensions

- Likelihood.
- Impact.
- Blast radius.
- Criticality.
- Detectability.
- Containment/recovery.
- Data/security consequence.
- Existing controls.
- Exposure.
- Confidence.
- Effort/dependency.

Dùng risk matrix của tổ chức. Nếu dùng score, công bố cách tính và không tạo độ chính xác giả.

### 19.2. Priority bands tham khảo

- Critical: cần containment/escalation ngay.
- High: remediation sớm với sponsor và milestone.
- Medium: đưa vào roadmap có owner.
- Low/Monitor: bổ sung evidence và review trigger.

### 19.3. Target state phải cụ thể

Ví dụ thay vì “incident management tốt hơn”:
- Critical services có owner/backup và dependency map được xác minh.
- Incident được declare theo impact policy.
- Major incident có IC và role coverage.
- Runbook critical có preconditions, stop/rollback và verification.
- Recovery được xác nhận theo critical journey.
- Postmortem actions có owner và verification.
- Exercise kiểm tra handoff và communication.

### 19.4. Tách minimum safe baseline khỏi advanced capability

Trước tiên bảo đảm:
- Authority/escalation.
- Contact/ownership.
- Incident record/command.
- Critical runbooks.
- Recovery verification.
- Communication.
- Postmortem/action ownership.

Sau đó mở rộng automation, predictive detection, chaos engineering và advanced analytics theo risk/ROI.

## 20. Xây dựng roadmap theo giai đoạn

Roadmap là danh mục thay đổi có thứ tự, không phải danh sách mong muốn. Mỗi initiative cần owner, sponsor, dependency, acceptance và measurement.

### 20.1. Giai đoạn 0: Contain critical gaps

Mục tiêu:
- Xử lý risk có thể gây major impact ngay.
- Làm rõ incident declaration và escalation.
- Xác định primary/backup owner cho critical service.
- Bảo đảm contact/bridge access.
- Xác minh runbook critical và recovery checks.
- Khắc phục quyền nguy hiểm hoặc thiếu approval.

Kết quả:
- Critical gap register.
- Temporary guardrails.
- Named owners.
- Risk acceptance/escalation.
- Immediate communication/training.

### 20.2. Giai đoạn 1: Establish baseline

Mục tiêu:
- Hoàn tất assessment theo domain.
- Chuẩn hóa service inventory và severity.
- Chọn metric definitions.
- Lấy incident sample và exercise baseline.
- Xác định competency gaps.
- Chọn service pilot.

Kết quả:
- Assessment report.
- Maturity profile.
- Evidence register.
- Baseline scorecard.
- Prioritized gap backlog.

### 20.3. Giai đoạn 2: Standardize core process

Mục tiêu:
- Chuẩn hóa policy, role, severity và lifecycle.
- Chuẩn hóa incident record, SITREP, decision log, handoff.
- Cập nhật critical runbooks.
- Thiết lập postmortem/problem workflow.
- Đào tạo IC/on-call/service owners theo role.
- Tổ chức tabletop cho pilot services.

Kết quả:
- Approved operating model.
- Versioned runbooks/templates.
- Role competency evidence.
- Exercise findings và remediation.

### 20.4. Giai đoạn 3: Integrate tools and expand adoption

Mục tiêu:
- Tích hợp alert/paging/incident records/chat/status.
- Cải thiện service/dependency mapping.
- Bổ sung journey-level observability.
- Thiết lập safe ChatOps/webhook controls.
- Mở rộng pilot theo criticality.
- Tạo dashboard/metric governance.

Kết quả:
- Integrated workflows.
- Access/audit controls.
- Adoption coverage.
- Alert quality improvements.
- Cross-team coordination.

### 20.5. Giai đoạn 4: Measure, exercise and optimize

Mục tiêu:
- Theo dõi verified recovery và customer outcomes.
- Phân tích recurrence/systemic patterns.
- Thực hiện game days và failover exercises.
- Review action effectiveness.
- Tối ưu on-call load và alert fatigue.
- Cập nhật target state theo risk.

Kết quả:
- Operational scorecard.
- Verified remediation portfolio.
- Exercise cadence.
- Updated roadmap.
- Residual risk review.

### 20.6. Không áp dụng lịch cố định cho mọi tổ chức

Các giai đoạn có thể chạy song song hoặc kéo dài khác nhau tùy size, risk, regulatory context, staffing và dependencies. Không xem “30/60/90 ngày” là SLA bắt buộc.

## 21. Lựa chọn pilot và mở rộng

### 21.1. Tiêu chí chọn pilot

- Service criticality đủ để tạo learning có giá trị.
- Owner và sponsor sẵn sàng.
- Có incident/exercise data.
- Có team cross-functional tham gia.
- Có thể đo baseline.
- Có môi trường an toàn để thực hành.
- Scope đủ nhỏ để hoàn tất một vòng feedback.

Không chỉ chọn service dễ nhất. Có thể chọn một critical service và một shared dependency để kiểm tra cross-team coordination.

### 21.2. Pilot charter

Nêu:
- Problem/risk.
- Scope/service.
- Target outcomes.
- Participants/roles.
- Timeline.
- Dependencies.
- Safety boundaries.
- Metrics/baseline.
- Acceptance criteria.
- Decision to scale.

### 21.3. Exit criteria

Pilot chỉ nên mở rộng khi:
- Core workflow được dùng trong exercise hoặc incident.
- Role/authority rõ.
- Runbook/task walkthrough đạt.
- Metrics có source/definition.
- Findings được gán owner.
- Critical issues được xử lý hoặc risk accepted.
- Lessons được đưa vào rollout package.

### 21.4. Scale theo pattern

Dùng service archetypes:
- Customer-facing stateless service.
- Stateful/data service.
- Shared platform/dependency.
- Vendor-managed service.
- Regional/multi-tenant service.

Mỗi archetype có common controls và service-specific details.

## 22. Governance và ownership cho roadmap

### 22.1. Vai trò

- Executive sponsor: ưu tiên, nguồn lực, risk decisions.
- Program/Adoption Owner: quản lý roadmap, dependencies và reporting.
- Incident Management Owner: policy và operating model.
- Service Owners: adoption tại service.
- Platform/Tool Owners: tooling/observability.
- Training/Learning Owner: competency/training.
- Security/Data/Privacy: control review.
- Metrics/Data Owner: baseline và scorecard.
- Independent verifier: kiểm tra acceptance theo risk.

### 22.2. RACI tham khảo

| Hoạt động | Sponsor | Adoption Owner | Incident Mgmt Owner | Service/Platform Owner | Training/Metrics | Verifier |
| --- | --- | --- | --- | --- | --- | --- |
| Approve scope/target | A | R | C | C | C | I |
| Conduct assessment | I | A/R | R | R | C | C |
| Prioritize gaps | A | R | R | C | C | C |
| Update policy/templates | I | C | A/R | C | C | C |
| Service adoption | I | C | C | A/R | C | C |
| Training/competency | I | C | C | C | A/R | C |
| Verify outcomes | I | C | C | C | C | A/R |
| Accept residual risk | A theo authority | R | C | C | C | I |

Mỗi quyết định cần một accountable owner theo authority thực tế. Bảng chỉ là ví dụ, không thay policy.

### 22.3. Cadence

- Weekly: critical/high actions và blockers.
- Monthly: adoption coverage, pilot outcome và dependencies.
- Quarterly: risk, maturity profile, budget và roadmap refresh.
- After major incident/exercise: targeted reassessment.
- On architecture/policy change: impact assessment.

Chọn cadence theo risk và tốc độ thay đổi.

## 23. Đo adoption và hiệu quả

### 23.1. Adoption metrics

- Critical services có owner/backup.
- Critical runbooks reviewed và walk-through tested.
- Major incidents có IC/role coverage.
- Incident records có timeline/impact/decision evidence.
- Postmortem actions có owner/acceptance.
- Role competency assessment coverage.
- Exercise findings được đóng/verify.
- Alert có owner và runbook link.

### 23.2. Outcome metrics

- Time to detect/declare/mitigate/verified recovery.
- Customer-impact minutes.
- Critical journey success.
- Recurrence theo failure family.
- Reopened rate.
- Data/security impact.
- Recovery verification quality.
- On-call alert load/fatigue.
- Action effectiveness.

### 23.3. Metric guardrails

- Không dùng incident count thấp làm thành công duy nhất.
- Không thưởng/phạt theo MTTR đơn lẻ.
- Không coi training attendance là competency.
- Không coi action Done là risk reduced.
- Không aggregate che customer segment.
- Nêu denominator, sample size, definition và missing data.

### 23.4. Leading và lagging indicators

Leading: owner coverage, runbook validation, alert coverage, exercise performance, action verification. Lagging: incident impact, recurrence, recovery duration, customer reports. Kết hợp hai nhóm để không chờ incident mới biết control yếu.

## 24. Quản lý dependencies, risks và change

### 24.1. Dependencies

Roadmap có thể phụ thuộc:
- Service catalog.
- Identity/access.
- Observability platform.
- Incident tool.
- Chat/paging integration.
- Security approval.
- Vendor contract.
- Staffing/rotation.
- Training environment.
- Data quality.

### 24.2. Risk register

Ghi:
- Risk.
- Affected scope.
- Likelihood/impact.
- Existing control.
- Mitigation.
- Owner.
- Due date.
- Residual risk.
- Escalation/acceptance authority.

### 24.3. Change impact

Mỗi thay đổi policy/tool/runbook cần xác định:
- Affected services/roles.
- Training/communication.
- Access/permissions.
- Integration compatibility.
- Rollback.
- Effective date.
- Verification.
- Superseded artifacts.

### 24.4. Avoid change overload

Không triển khai đồng thời nhiều thay đổi lớn lên on-call mà không có sequencing, training và support. Lập lịch theo release windows và capacity.

## 25. Mẫu assessment scorecard

```yaml
assessment:
  id: "IM-ASSESS-2026-01"
  scope:
    services:
      - "<critical-service>"
      - "<shared-platform>"
    regions:
      - "<region>"
    period: "<start/end>"
  methods:
    - document_review
    - incident_sampling
    - stakeholder_interviews
    - task_walkthrough
    - tabletop
    - metrics_review
  domains:
    governance:
      maturity: "LEVEL_2"
      confidence: "MEDIUM"
      evidence:
        - "<policy-reference>"
        - "<incident-sample>"
      gaps:
        - "<gap-id>"
    detection:
      maturity: "LEVEL_3"
      confidence: "HIGH"
      evidence:
        - "<dashboard-reference>"
        - "<alert-test>"
      gaps: []
    incident_command:
      maturity: "LEVEL_2"
      confidence: "MEDIUM"
      evidence:
        - "<exercise-reference>"
      gaps:
        - "<gap-id>"
    recovery:
      maturity: "LEVEL_1"
      confidence: "LOW"
      evidence:
        - "<record-sample>"
      gaps:
        - "<gap-id>"
  critical_risks:
    - id: "<risk-id>"
      description: "<risk>"
      owner: "<role>"
      containment: "<action>"
  limitations:
    - "<sample-size/data-gap>"
  assessor: "<role>"
  reviewed_at: "<timestamp>"
```

Maturity values là ví dụ. Ghi evidence và confidence; không tính điểm trung bình thay cho critical risk review.

## 26. Mẫu prioritized gap register

```yaml
gap:
  id: "GAP-IM-014"
  domain: "recovery"
  title: "Recovery is not consistently verified by customer journey"
  current_state: "Some records use component health as recovery evidence"
  expected_state: "Critical journeys and affected segments are verified"
  evidence:
    - "<incident-reference>"
    - "<tabletop-reference>"
  scope:
    services:
      - "<service>"
    roles:
      - "incident-commander"
      - "service-owner"
  risk:
    likelihood: "MEDIUM"
    impact: "HIGH"
    blast_radius: "MULTI_REGION"
    priority: "HIGH"
  intervention:
    type:
      - "runbook"
      - "observability"
      - "training"
    owner: "<service-owner>"
    sponsor: "<sponsor>"
    due_date: "<date>"
    acceptance_criteria:
      - "Recovery checklist approved"
      - "Synthetic coverage validated"
      - "Exercise demonstrates correct closure decision"
  verification:
    method: "walkthrough_and_tabletop"
    verifier: "<independent-role>"
    status: "PLANNED"
  residual_risk: "<description>"
```

## 27. Mẫu adoption roadmap

```yaml
roadmap:
  id: "IM-ADOPTION-2026"
  sponsor: "<executive-sponsor>"
  owner: "<adoption-owner>"
  target_state: "Consistent, evidence-led incident response for critical services"
  phases:
    - name: "Contain critical gaps"
      objective: "Remove immediate authority, ownership and recovery hazards"
      initiatives:
        - id: "INIT-01"
          action: "Confirm critical service owners and backup escalation"
          owner: "<service-management-owner>"
          due: "<date>"
          dependencies: []
          acceptance: "All in-scope critical services have verified primary and backup"
    - name: "Establish baseline"
      objective: "Assess process, tooling, competency and metrics"
      initiatives:
        - id: "INIT-02"
          action: "Complete evidence-based assessment and baseline scorecard"
          owner: "<assessment-owner>"
          due: "<date>"
          dependencies:
            - "INIT-01"
          acceptance: "Findings include evidence, confidence, scope and prioritized gaps"
    - name: "Standardize core process"
      objective: "Make command, communication and recovery repeatable"
      initiatives:
        - id: "INIT-03"
          action: "Approve incident operating model and role-based training"
          owner: "<incident-management-owner>"
          due: "<date>"
          dependencies:
            - "INIT-02"
          acceptance: "Pilot exercise meets defined role and recovery criteria"
    - name: "Integrate and expand"
      objective: "Extend controls and tooling across service archetypes"
      initiatives:
        - id: "INIT-04"
          action: "Integrate alert, incident, communication and audit workflows"
          owner: "<platform-owner>"
          due: "<date>"
          dependencies:
            - "INIT-03"
          acceptance: "End-to-end workflow tested with access and failure controls"
    - name: "Measure and optimize"
      objective: "Verify adoption and reduce systemic risk"
      initiatives:
        - id: "INIT-05"
          action: "Review outcomes, exercises and recurrence trends"
          owner: "<program-owner>"
          due: "<date>"
          dependencies:
            - "INIT-04"
          acceptance: "Outcome review approved and roadmap reprioritized"
  review_cadence: "<cadence>"
  residual_risks:
    - "<risk-reference>"
```

## 28. Tình huống xuyên suốt: tổ chức có công cụ nhưng response không nhất quán

Tình huống **mô phỏng**: Một tổ chức có paging, chat, dashboards và incident tool. Tuy nhiên, một số major incidents không có IC rõ, service owner lookup mất thời gian, SITREP thiếu scope, recovery dựa vào component health và postmortem actions thường quá hạn.

### 28.1. Thu thập evidence

- Review các incident ở nhiều severity/service.
- Walkthrough từ alert tới incident creation.
- Phỏng vấn on-call, IC, Support và Service Owners.
- Kiểm tra service catalog và dependency map.
- Tabletop alert storm và partial recovery.
- Audit action status/verification.
- Review alert routing and access.

### 28.2. Findings minh họa

| Domain | Finding | Confidence |
| --- | --- | --- |
| Ownership | Backup owner thiếu ở một số shared services | High |
| Command | IC assignment phụ thuộc người có mặt | Medium |
| Communication | SITREP template không yêu cầu unknowns/next update | High |
| Recovery | Một số record dùng component health làm bằng chứng | High |
| Learning | Action status Done không có verifier | Medium |
| Tooling | Service map không link từ incident record | High |

### 28.3. Roadmap lựa chọn

- Ngay: xác nhận primary/backup owner cho critical dependency; cập nhật contact.
- Tiếp theo: chuẩn hóa IC role/assignment và SITREP.
- Tiếp theo: sửa recovery criteria và link service map.
- Tiếp theo: cập nhật action workflow có verification.
- Sau pilot: mở rộng tabletop và metrics theo service archetype.

### 28.4. Kiểm tra kết quả

Chạy lại cùng scenario và so sánh:
- Time to identify owner.
- Role coverage.
- SITREP completeness.
- Hypothesis/evidence quality.
- Recovery verification.
- Action ownership.
- Participant feedback.

Không kết luận adoption thành công chỉ vì tool đã được cấu hình.

## 29. Tình huống đối trọng: maturity score cao nhưng critical risk còn tồn tại

Một team đạt Level 4 về process documentation và metrics. Tuy nhiên, shared identity dependency không có tested fallback và backup owner chưa xác định.

### 29.1. Vì sao score không đủ?

Maturity là mô tả capability theo domain. Nó không tự cân bằng một critical risk. Một điểm yếu có blast radius lớn cần được ưu tiên dù score trung bình cao.

### 29.2. Cách xử lý

- Tạo risk/gap riêng.
- Xác định dependency owner và sponsor.
- Kiểm tra fallback/failover safety.
- Xác lập temporary containment.
- Lập exercise và acceptance criteria.
- Ghi residual risk và authority chấp nhận.

## 30. Tình huống đối trọng: đội ngũ tự đánh giá cao hơn evidence

Self-assessment cho thấy mọi role đã sẵn sàng. Tabletop lại cho thấy người tham gia không biết ai approve rollback và không thể tìm runbook.

### 30.1. Xử lý chênh lệch

- Không bác bỏ người tham gia.
- Xem câu hỏi self-assessment có mơ hồ?
- Kiểm tra runbook link/access.
- Xác minh authority matrix.
- Thực hiện task walkthrough độc lập.
- Phân biệt knowledge với process/tool constraints.
- Cập nhật assessment confidence.

### 30.2. Bài học

Self-assessment hữu ích để tìm perception và confidence, nhưng cần được triangulate bằng behavior và records.

## 31. Những phản mẫu cần tránh

| Phản mẫu | Rủi ro | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ đọc policy | Bỏ qua cách vận hành thật | Kết hợp records, interviews và exercise. |
| Chỉ phỏng vấn lãnh đạo | Thiếu góc nhìn on-call/support | Lấy mẫu đa vai trò và ca trực. |
| Chỉ đánh giá một service | Bỏ shared dependency/systemic gaps | Chọn service archetypes và cross-team dependencies. |
| Một maturity score toàn tổ chức | Che critical domain weakness | Báo profile theo domain và risk. |
| Xếp hạng team | Giảm psychological safety | Dùng assessment để phân bổ hỗ trợ. |
| Chỉ kiểm tra attendance | Không biết năng lực thực tế | Scenario/behavior assessment. |
| Chỉ kiểm kê tool | Không kiểm tra workflow/access | Task walkthrough và failure test. |
| Mua tool trước khi rõ gap | Tăng fragmentation | Xác định process/data/ownership trước. |
| Đặt target chung cho mọi service | Không phù hợp criticality | Segment theo risk và service archetype. |
| Roadmap chỉ có dự án dài hạn | Critical hazard tiếp tục tồn tại | Có immediate containment phase. |
| Không có sponsor | Cross-team actions bị đình trệ | Gán accountable sponsor/owner. |
| Đóng initiative khi deploy | Chưa xác minh adoption/outcome | Acceptance, verifier và follow-up. |
| Dùng metric count đơn lẻ | Gaming/false conclusions | Balanced metrics và denominator. |
| Không ghi limitations | Báo cáo tạo certainty giả | Confidence, sample và unknowns. |
| Không cập nhật roadmap | Kế hoạch lỗi thời | Review theo incidents, exercises và change. |

## 32. Checklist assessment và roadmap

**Scope và evidence:**

- [ ] Scope theo service, journey, region, team và dependency.
- [ ] Criticality và risk context được ghi.
- [ ] Có evidence từ policy, records, tools, interviews và exercises.
- [ ] Sample incident đa dạng.
- [ ] Findings có confidence/limitations.
- [ ] Access/privacy được kiểm soát.

**Process và tooling:**

- [ ] Governance/authority/severity/escalation.
- [ ] Detection/observability/alert quality.
- [ ] Declaration/triage/command.
- [ ] Investigation/mitigation/recovery.
- [ ] Communication/handoff.
- [ ] Postmortem/problem/prevention.
- [ ] Incident tooling/integration/audit.
- [ ] Service catalog/dependency ownership.

**People và capacity:**

- [ ] Role competency matrix.
- [ ] Exercise/task walkthrough.
- [ ] On-call primary/backup.
- [ ] After-hours/specialist coverage.
- [ ] Workload/fatigue.
- [ ] Training and refresher needs.
- [ ] Authority/tool access.

**Roadmap:**

- [ ] Gaps được ưu tiên theo risk.
- [ ] Critical containment có owner.
- [ ] Target state đo được.
- [ ] Pilot có charter và exit criteria.
- [ ] Initiatives có sponsor/owner/dependencies.
- [ ] Acceptance criteria và verifier.
- [ ] Baseline/adoption/outcome metrics.
- [ ] Governance cadence và residual risk.
- [ ] Roadmap có trigger cập nhật.

## 33. Bài tập thực hành và gợi ý đáp án

### Bài tập A — Thiết kế scope assessment

Một tổ chức có 20 service, 3 shared platforms và nhiều team hỗ trợ. Chỉ có thời gian đánh giá một số service trong giai đoạn đầu.

**Yêu cầu:** Chọn mẫu và giải thích.

*Gợi ý đáp án:* Chọn theo criticality, shared dependency, incident history, architecture archetype và owner readiness. Có thể chọn một critical customer journey, một stateful/data service và một shared platform. Ghi phần ngoài scope và limitations.

### Bài tập B — Triangulate evidence

Policy nói mọi major incident có IC. Incident records cho thấy thiếu IC field; phỏng vấn nói team thường điều phối qua chat.

**Yêu cầu:** Viết finding và next evidence.

*Gợi ý đáp án:* Ghi policy expectation, record sample, interview evidence và unknowns. Quan sát tabletop/bridge workflow; kiểm tra incident tool field/role assignment. Không kết luận team không tuân thủ trước khi hiểu tooling/process.

### Bài tập C — Maturity profile

Detection đạt Level 4, command Level 2, recovery Level 1, postmortem Level 3.

**Yêu cầu:** Có nên báo cáo average Level 2.5 không?

*Gợi ý đáp án:* Có thể tính descriptive average nếu cần nhưng không dùng làm kết luận. Báo profile theo domain và ưu tiên recovery gap nếu critical risk cao.

### Bài tập D — Competency assessment

IC tự đánh giá Level 4 nhưng tabletop cho thấy role assignment và handoff chưa rõ.

**Yêu cầu:** Thiết kế đánh giá bổ sung.

*Gợi ý đáp án:* Scenario có role rotation, inject severity escalation và shift handoff. Observer checklist đo role, authority, decision log, incoming acknowledgement và situation summary.

### Bài tập E — Chọn giải pháp đúng

On-call không rollback vì không biết lệnh và cũng không có approval.

**Yêu cầu:** Chọn intervention.

*Gợi ý đáp án:* Phân biệt skill và authority. Cập nhật runbook/preconditions, làm rõ approval/backup, sandbox practice, guardrails và exercise. Không chỉ tổ chức khóa học.

### Bài tập F — Ưu tiên roadmap

Có ba gap: backup owner thiếu cho identity, dashboard chưa phân đoạn tenant, postmortem template thiếu trường “what went well”.

**Yêu cầu:** Xếp thứ tự.

*Gợi ý đáp án:* Đánh giá blast radius và service criticality; backup owner cho shared identity có thể cần xử lý ngay. Tenant observability có thể high nếu ảnh hưởng recovery/customer impact. Template improvement theo risk thấp hơn nếu không che gap quan trọng.

### Bài tập G — Định nghĩa exit criteria pilot

Một pilot đã cấu hình incident tool và hoàn thành training.

**Yêu cầu:** Nêu bằng chứng cần trước khi scale.

*Gợi ý đáp án:* End-to-end exercise, role/authority, runbook walkthrough, recovery verification, audit/access, metrics definition, findings/owners và acceptance. Tool deployment/attendance không đủ.

### Bài tập H — Diễn tập assessment workshop

Chia nhóm thành Sponsor, Assessment Lead, IC, On-call, Service Owner, Platform Owner, Support, Training Owner, Metrics Owner và Observer. Facilitator cung cấp:
1. Policy severity có nhưng team hiểu khác nhau.
2. Alert có nhiều duplicate.
3. Service catalog thiếu backup owner.
4. Incident records thiếu impact start.
5. Recovery được xác nhận bằng component dashboard.
6. Một team có MTTR thấp nhưng reopen cao.
7. Runbook link cũ.
8. ChatOps bot có quyền admin.
9. Tabletop không có Scribe.
10. Postmortem actions quá hạn.
11. On-call coverage yếu cuối tuần.
12. Maturity self-assessment cao hơn exercise result.

Nhóm phải tạo scope, evidence register, maturity profile, gap register, risk priorities, target state, pilot charter và staged roadmap.

**Tiêu chí đánh giá:** Scope có risk rationale; evidence được triangulate; maturity theo domain; critical risks không bị average che; interventions phù hợp gap; owner/sponsor rõ; acceptance/verification và roadmap dependencies thực tế.

### Bài tập I — Viết executive assessment summary

Từ kết quả Bài tập H, viết báo cáo ngắn gồm:
- Phạm vi và phương pháp.
- Ba strengths có evidence.
- Ba critical gaps.
- Risk/impact.
- Immediate containment.
- Roadmap priorities.
- Decisions cần sponsor.
- Limitations/unknowns.

*Gợi ý đáp án:* Tránh ranking team và maturity score tổng duy nhất. Nêu evidence, confidence, scope và action owner.

## 34. Câu hỏi ôn tập

1. Vì sao cần đánh giá hiện trạng trước khi xây roadmap?
2. Những chiều scope nào cần cân nhắc?
3. Vì sao cần đánh giá shared dependencies?
4. Khung assessment end-to-end gồm những domain nào?
5. Evidence triangulation là gì?
6. Vì sao policy và phỏng vấn chưa đủ?
7. Cách tổ chức task walkthrough an toàn?
8. Governance assessment cần kiểm tra decision rights nào?
9. Detection assessment xem xét alert quality và journey coverage ra sao?
10. Làm thế nào đánh giá declaration/severity consistency?
11. Incident Command assessment cần quan sát những gì?
12. Recovery assessment cần evidence nào?
13. Tooling review cần kiểm tra authentication, permission và audit ra sao?
14. Competency matrix khác attendance record thế nào?
15. Capacity/coverage ảnh hưởng incident response ra sao?
16. Maturity rubric có những giới hạn nào?
17. Vì sao không dùng maturity score để xếp hạng team?
18. Gap statement tốt cần các trường nào?
19. Làm sao phân biệt skill gap với authority/tooling gap?
20. Ưu tiên gap theo risk ra sao?
21. Target state cần đo được như thế nào?
22. Roadmap phases nên có những loại initiative nào?
23. Chọn pilot theo tiêu chí nào?
24. Adoption metrics khác outcome metrics thế nào?
25. Khi nào cần refresh assessment và roadmap?

**Kết quả mong đợi:** Người học có thể **đánh giá hiện trạng quy trình, công cụ và năng lực đội ngũ** bằng cách xác định scope theo risk, thu thập và triangulate evidence, đánh giá từng domain của incident lifecycle, kiểm tra competency/capacity và mô tả maturity theo bằng chứng. Kết quả được chuyển thành gap register, target state và roadmap theo giai đoạn có sponsor, owner, dependencies, acceptance criteria và outcome metrics. Tổ chức có thể bắt đầu từ critical controls, triển khai pilot, mở rộng theo service archetype và liên tục cập nhật dựa trên incident, exercise và operational evidence.
