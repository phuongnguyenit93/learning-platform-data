# Rà soát định kỳ bằng dữ liệu sự cố, phản hồi người trực và diễn tập

## Mục tiêu học tập

Sau bài học, người học có thể:

- Thiết kế chu kỳ review định kỳ cho năng lực quản lý sự cố, gắn dữ liệu vận hành với phản hồi con người và kết quả diễn tập.
- Thu thập, chuẩn hóa và kiểm tra chất lượng incident records, alert/telemetry, runbook execution, on-call feedback và exercise observations.
- Đọc xu hướng theo service, severity, failure mode, dependency, time window và mức độ ảnh hưởng; tránh kết luận từ số đếm rời rạc.
- Kết hợp dữ liệu định lượng với trải nghiệm người trực để phát hiện khoảng trống trong quy trình, tooling, quyền hạn và truyền thông.
- Đánh giá diễn tập theo mục tiêu, quyết định, thời gian, guardrail và chất lượng evidence thay vì chỉ đếm số buổi diễn tập.
- Ưu tiên cải tiến theo impact, recurrence, urgency, confidence, effort và dependency.
- Giao action có owner, deadline, acceptance criteria và cách xác minh hiệu quả.
- Đóng vòng cải tiến bằng cách kiểm tra lại sau incident/drill tiếp theo, cập nhật runbook và phản hồi kết quả cho người tham gia trong **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Vì sao phải rà soát định kỳ?

Một tổ chức có thể xử lý từng incident thành công nhưng vẫn lặp lại cùng một failure mode. Runbook được cập nhật nhưng người trực không biết thay đổi. Một buổi diễn tập hoàn tất đúng lịch nhưng đội vẫn bỏ qua safety gate khi tình huống xảy ra thật. Dashboard cho thấy MTTR giảm, trong khi severity mix thay đổi hoặc impact được ghi nhận thiếu.

Rà soát định kỳ giúp trả lời những câu hỏi rộng hơn một incident riêng lẻ:

- Sự cố nào đang lặp lại và vì sao?
- Alert có phát hiện đúng, đủ sớm và có thể hành động không?
- Người trực có đủ context, quyền và công cụ để đưa ra quyết định?
- Runbook có giúp người mới trực thực hiện đúng dưới áp lực?
- Diễn tập đã kiểm tra đúng failure modes và decision gates chưa?
- Các action sau postmortem có làm giảm rủi ro thật không?
- Cải tiến nào cần ưu tiên, ai chịu trách nhiệm và bằng chứng nào xác nhận hiệu quả?

Trong **DEVOPS_INCIDENT_MANAGEMENT**, năng lực ứng phó gồm phát hiện, phân cấp severity, Incident Command, điều tra, mitigation, recovery, communication, postmortem, runbook và drills. Không một chỉ số đơn lẻ nào đại diện cho toàn bộ năng lực này. Cần xem dữ liệu hệ thống, trải nghiệm con người và bằng chứng từ diễn tập trong cùng một vòng review.

> **Nguyên tắc:** Rà soát để học và giảm rủi ro hệ thống. Không dùng số liệu review để xếp hạng cá nhân, che giấu incident hoặc thưởng cho việc ghi nhận ít sự cố.

### 1.1. Ba nguồn bằng chứng bổ sung cho nhau

| Nguồn | Cho biết điều gì | Giới hạn |
| --- | --- | --- |
| **Dữ liệu incident** | Điều gì đã xảy ra, mức ảnh hưởng, thời gian và quyết định thực tế | Timeline có thể thiếu, severity/impact có thể phân loại không nhất quán |
| **Phản hồi người trực** | Điều gì khó hiểu, thiếu quyền, gây tải nhận thức hoặc cản trở phối hợp | Có thể thiên lệch theo nhóm, ca trực hoặc sự kiện gần nhất |
| **Kết quả diễn tập** | Quy trình hoạt động thế nào khi được kiểm tra có chủ đích | Kịch bản có thể không đại diện đầy đủ production; người tham gia biết trước tình huống |

Một xu hướng đáng tin hơn khi nhiều nguồn cùng chỉ ra một vấn đề. Ví dụ incident records cho thấy retry amplification lặp lại; on-call feedback nói không biết phân biệt attempt với logical operation; game day cho thấy nhóm định replay khi provider outcome UNKNOWN. Ba bằng chứng này cùng chỉ tới khoảng trống trong state model, runbook và training.

### 1.2. Review là một vòng khép kín

1. Thu thập evidence và xác định chất lượng dữ liệu.
2. Phân tích xu hướng và điểm bất thường.
3. Lắng nghe người trực và stakeholder.
4. Đối chiếu với kết quả drills.
5. Xác định nguyên nhân hệ thống và rủi ro.
6. Chọn cải tiến có thể kiểm chứng.
7. Giao owner, deadline và acceptance criteria.
8. Xác minh thay đổi có hiệu quả.
9. Cập nhật runbook/training và chia sẻ bài học.
10. Đưa kết quả vào kỳ review tiếp theo.

Nếu review kết thúc ở slide hoặc biên bản mà không có owner và xác minh, đó là báo cáo trạng thái chứ chưa phải cải tiến.

```mermaid
flowchart TD
    A[Chốt scope, period and review questions] --> B[Collect incident, on-call and drill evidence]
    B --> C{Data quality sufficient?}
    C -- No --> D[Record gaps, confidence and validation actions]
    C -- Yes --> E[Segment trends by service, severity and failure mode]
    D --> E
    E --> F[Compare incidents, human feedback and drill outcomes]
    F --> G[Identify systemic findings and positive controls]
    G --> H[Prioritize by impact, recurrence, urgency and effort]
    H --> I[Assign owner, due date and acceptance criteria]
    I --> J[Implement change and update runbook/training]
    J --> K[Verify through incident evidence or targeted drill]
    K --> L{Risk reduced and acceptance criteria met?}
    L -- No --> H
    L -- Yes --> M[Share results with on-call and stakeholders]
    M --> N[Feed evidence into next review cycle]
```

## 2. Xác định phạm vi và câu hỏi review

### 2.1. Chọn phạm vi trước khi xem số liệu

Ghi rõ:
- Service/domain: checkout, payment orchestration, identity, messaging hoặc shared platform.
- Environment/region/route/dependency.
- Khoảng thời gian và timezone.
- Severity range.
- Incident types/failure modes.
- Cohort khách hàng/operation nếu cần và được phép.
- Nhóm on-call, ca trực và vai trò liên quan.
- Các drills/exercises trong kỳ.
- Những phần bị loại khỏi review và lý do.

Không so sánh hai service có traffic, SLO, dependency và cách phân loại incident khác nhau như thể cùng một mẫu.

### 2.2. Viết câu hỏi có thể dẫn đến quyết định

Ví dụ tốt:
- “Trong 90 ngày, retry amplification có tái diễn ở cùng queue/worker path không?”
- “Tỷ lệ incident có impact cohort UNKNOWN được giao owner trong 15 phút là bao nhiêu?”
- “Trong các drill, nhóm có kiểm tra effective config trước khi tăng concurrency không?”
- “Runbook nào khiến người trực phải tìm thông tin ngoài tài liệu nhiều lần?”
- “Action nào đã quá hạn và rủi ro nào vẫn chưa có biện pháp giảm thiểu?”

Câu hỏi chưa tốt:
- “Incident management có tốt hơn không?”
- “Đội trực có làm tốt không?”
- “Có bao nhiêu action đã đóng?”

Câu hỏi review cần xác định được nguồn dữ liệu, đơn vị đo, khoảng thời gian và quyết định sẽ được đưa ra.

### 2.3. Chọn đơn vị phân tích phù hợp

Có thể dùng:
- Incident: một sự kiện điều phối có ID riêng.
- Event/alert: tín hiệu có thể gộp vào một incident.
- Logical operation/transaction: outcome nghiệp vụ, không đồng nhất với request attempt.
- Customer/account cohort: nhóm định danh theo quy tắc được phê duyệt.
- Runbook execution: một lần người trực thực hiện một procedure.
- Drill scenario: một tình huống với mục tiêu và inject xác định.
- Action item: một thay đổi có owner và acceptance criteria.

Không cộng alert, incidents, requests, operations và customers vào cùng một tổng. Định nghĩa key để deduplicate trước khi tính trend.

## 3. Xây dựng evidence set

### 3.1. Dữ liệu incident

Thu thập tối thiểu:
- Incident ID, service, region, severity và failure mode.
- Trigger/detection time, acknowledgement, IC assignment.
- Timestamps của diagnosis, mitigation applied/effective, recovery và resolution.
- Impact window, affected route/cohort và impact units.
- SLI/SLO burn, error/latency/capacity signals.
- Dependency, deployment/config change và relevant alerts.
- Decisions, approvers, owners và evidence links.
- Unknown/Pending, customer/support residuals.
- Postmortem/action references.

Ghi cả missing fields. Không tự điền timestamp hoặc severity dựa trên phỏng đoán.

### 3.2. Alert và telemetry

Đánh giá:
- Alert volume và số alert được gộp vào incident.
- Actionable vs non-actionable alerts.
- False positive, duplicate/noise và missed detection.
- Detection delay và alert delivery delay.
- Telemetry freshness, coverage, missing series và sampling.
- Scope/labels có đúng service, region, route, cohort?
- Alert có gắn runbook và owner?
- Paging/escalation có đến đúng vai trò?

Một alert không firing có thể do service khỏe, do no traffic, do scrape hỏng hoặc do rule sai. Cần phân biệt các trường hợp trước khi đánh giá alert quality.

### 3.3. Runbook và execution evidence

Thu thập:
- Runbook version được dùng trong incident.
- Các step PASS/FAIL/HOLD/UNKNOWN/INVALID.
- Step bị bỏ qua và lý do.
- Command/query được chạy và evidence link.
- Số lần cần hỏi chuyên gia hoặc tìm tài liệu ngoài.
- Thời gian mỗi phase và handoff.
- Safety/stop gate có được thực hiện không.
- Khác biệt giữa desired và effective state.

Không coi việc người trực bỏ qua step là lỗi cá nhân nếu step không liên quan, sai scope hoặc runbook thiếu điều kiện dừng. Phải tìm hiểu liệu quy trình có giúp người dùng chọn đúng nhánh không.

### 3.4. Phản hồi người trực

Có thể thu thập qua:
- Survey ngắn sau incident hoặc ca trực.
- Interview có cấu trúc.
- Debrief sau drill.
- Review runbook walkthrough.
- Nhóm phản hồi đại diện các vai trò và mức kinh nghiệm.

Câu hỏi nên cụ thể:
- Tại thời điểm quyết định, thông tin nào bạn thiếu?
- Có bước nào trong runbook khó hiểu hoặc không đúng thực tế?
- Bạn có biết ai có quyền phê duyệt/dừng không?
- Dashboard nào khó tin vì freshness hoặc scope?
- Handoff có đủ context để tiếp tục không?
- Điều gì làm bạn chậm lại hoặc tăng tải nhận thức?
- Có điều gì bạn ngại nói trong incident channel?
- Một thay đổi nào sẽ giúp ca trực kế tiếp?

Không hỏi theo hướng “ai đã làm sai?”. Ghi phản hồi theo theme, không công khai danh tính nếu không cần thiết và phù hợp policy.

### 3.5. Kết quả diễn tập

Mỗi drill cần có:
- Learning objectives và scope.
- Scenario/inject timeline.
- Expected decision/gate.
- Actual action và timestamp.
- Evidence quan sát được.
- Deviation so với expected behavior.
- Safety/stop gate.
- Vai trò nào tham gia hoặc vắng mặt.
- Debrief feedback.
- Improvement actions và ngày kiểm tra lại.

Không đánh giá drill chỉ bằng việc hoàn thành trong thời lượng. Một đội có thể “hoàn thành” nhưng đưa ra quyết định sai hoặc vượt blast-radius budget.

## 4. Kiểm tra chất lượng và tính đại diện của dữ liệu

### 4.1. Data quality checklist

Trước khi tính KPI, xác nhận:
- Incident IDs có unique và được deduplicate?
- Timestamp có timezone và định nghĩa start/end rõ?
- Severity có cùng taxonomy trong toàn kỳ?
- Service/region/failure mode có mapping nhất quán?
- Impact unit là attempts, operations, accounts, people hay cases?
- Numerator và denominator cùng cohort/time window?
- Telemetry freshness/coverage đủ?
- Missing data được đánh dấu hay bị hiểu thành zero?
- Postmortem/action links có thể truy xuất?
- Có incident chưa được ghi hoặc đang mở?

Nếu chất lượng dữ liệu chưa đủ, ghi confidence và giới hạn kết luận. Có thể review định tính nhưng không nên trình bày metric thiếu cơ sở như sự thật chính xác.

### 4.2. Phân biệt count, rate và normalized rate

Số incident tăng có thể do service xấu hơn hoặc do detection/recording tốt hơn. Cần đặt trong bối cảnh:
- Incidents per service-month.
- Incidents trên 1.000 hoặc 1 triệu logical operations.
- Retry incidents trên số eligible operations.
- Customer impact theo cohort/traffic.
- Severity mix và duration.
- Change-related incidents trên số deployments nếu có dữ liệu đủ tin.

Không chọn denominator chỉ vì nó làm kết quả đẹp. Ghi định nghĩa và nguồn của denominator.

### 4.3. Xử lý small sample

Nếu chỉ có hai incident trong kỳ:
- Báo count và case details.
- Không suy luận trend dài hạn từ tỷ lệ nhỏ.
- Kết hợp postmortem, feedback và drills.
- Mở rộng time window nếu service và quy trình không thay đổi đáng kể.
- Ghi confidence thấp khi sample không đủ.

Không biến một lần drill thành bằng chứng rằng cả tổ chức đã sẵn sàng.

### 4.4. Phân biệt tương quan và nguyên nhân

Nếu incidents tăng sau deployment, đó là mối liên hệ thời gian cần điều tra, chưa phải bằng chứng deployment gây ra incident. So sánh:
- Change scope/version và affected cohort.
- Baseline trước/sau.
- Dependency health.
- Exposure window.
- Các thay đổi đồng thời.
- Evidence từ logs/traces/config.

Khi chưa đủ evidence, ghi hypothesis và cách kiểm tra, không ghi root cause như kết luận.

## 5. Chọn chỉ số review có ý nghĩa

### 5.1. Incident outcome và response

| Chỉ số | Định nghĩa gợi ý | Câu hỏi |
| --- | --- | --- |
| Incident count | Số incident unique theo scope/kỳ | Khối lượng và xu hướng thế nào? |
| Recurrence rate | Incident lặp failure mode / incident cùng scope | Vấn đề cũ có tái diễn? |
| Time to acknowledge | Detection đến acknowledgement | Alert có đến đúng người? |
| Time to IC | Detection đến IC assignment | Điều phối có được thiết lập nhanh? |
| Time to mitigate | Detection hoặc impact start đến mitigation effective | Tác động được giảm khi nào? |
| Time to recover | Impact start đến recovery criteria đạt | Service phục hồi thực sự lúc nào? |
| Time to resolve | Impact start đến resolution theo policy | Incident được giải quyết trong bao lâu? |
| Impact rate | Affected units / eligible units | Tỷ lệ ảnh hưởng ra sao? |
| Reopen rate | Incident reopen / incident resolved | Closure có quá sớm? |

Ghi rõ start/end semantics. “Time to mitigate” không nên dùng timestamp command được gửi nếu mitigation chỉ effective sau propagation.

### 5.2. Alert và observability

- Actionable alert ratio.
- Duplicate/noise rate.
- Missed detection found in postmortem/drill.
- Detection delay.
- Telemetry freshness compliance.
- Coverage of critical services/routes.
- Percentage of alerts with owner/runbook.
- Percentage of incident decisions supported by evidence link.

Các chỉ số này cần denominator và cách phân loại rõ. Không đánh giá alert quality chỉ bằng số alert ít hay nhiều.

### 5.3. Runbook và coordination

- Tỷ lệ incident có runbook được tham chiếu.
- Tỷ lệ step có result/evidence.
- Số step bị HOLD/UNKNOWN vì thiếu telemetry.
- Handoff completeness.
- Thời gian tìm owner/approval.
- Tỷ lệ incident có decision log.
- Tỷ lệ recovery gates được kiểm tra.
- Tỷ lệ residual có owner/deadline.

Không khuyến khích “100% runbook steps completed” nếu một số step không liên quan hoặc unsafe. Đo việc chọn đúng nhánh và ghi lý do khi bỏ qua.

### 5.4. Drill effectiveness

- Objective coverage: mục tiêu nào đã được kiểm tra?
- Decision accuracy: quyết định có đúng policy/evidence?
- Time to detect/ack/IC.
- Gate adherence.
- Safety/stop behavior.
- Evidence completeness.
- Role clarity và handoff.
- Action closure và re-test result.

Thời gian nhanh hơn không luôn tốt hơn. Dừng để xác minh UNKNOWN có thể là quyết định đúng dù làm tăng elapsed time.

### 5.5. On-call experience

Có thể theo dõi:
- Clarity of ownership.
- Confidence in telemetry/runbooks.
- Perceived cognitive load.
- Ease of escalation.
- Handoff quality.
- Fatigue/interrupt burden theo policy.
- Psychological safety khi nêu uncertainty hoặc STOP.

Dùng feedback để cải thiện hệ thống làm việc. Không dùng survey để xếp hạng cá nhân hoặc buộc người trực nhận thêm trách nhiệm ngoài quyền hạn.

### 5.6. Action effectiveness

- Actions due vs verified complete.
- Overdue high-risk actions.
- Recurrence after action.
- Runbook adoption after update.
- Drill pass rate for the specific remediated gate.
- Residual risk accepted vs unowned.
- Time from finding to verified improvement.

“Ticket closed” không đồng nghĩa rủi ro đã giảm. Action cần acceptance criteria và kiểm tra lại trong incident/drill tiếp theo.

## 6. Đọc xu hướng thay vì chỉ nhìn tổng

### 6.1. Segment theo failure mode

Nhóm incidents theo:
- Retry amplification.
- Dependency timeout/rate limit.
- Capacity saturation.
- Deployment/config regression.
- Data correctness/reconciliation.
- Alerting/telemetry failure.
- Access/permission issue.
- Human handoff/coordination gap.

Một failure mode có thể xuất hiện ở nhiều service. Tìm common dependency, shared runbook, shared library hoặc platform control.

### 6.2. Segment theo severity và impact

Xem:
- Severity distribution.
- Duration và impact rate theo severity.
- Recurrence trong cùng service.
- Customer/account/operation impact.
- Số incident bị escalate hoặc downgrade.
- Time-to-mitigate theo loại failure.

Severity là phân loại impact/urgency theo policy, không phải điểm hiệu suất của nhóm. Không khuyến khích hạ severity để làm dashboard đẹp.

### 6.3. Tìm recurrence và leading indicators

Leading indicators có thể gồm:
- Retry/operation ratio tăng.
- Queue oldest age và backlog tăng.
- Provider 429/timeout.
- DB pool wait và headroom giảm.
- Telemetry freshness mất.
- Runbook step UNKNOWN tăng.
- Alert owner/runbook link thiếu.
- Drill lặp lại cùng một missed gate.

Leading indicator giúp can thiệp trước incident nhưng không thay thế xác minh. Threshold phải gắn với SLO/capacity và được review theo service.

### 6.4. Dùng Pareto và trend chart có kiểm soát

Có thể xếp failure modes theo:
- Incident frequency.
- Customer/business impact.
- Recurrence.
- Time-to-mitigate.
- Action effort.

Một failure mode ít xảy ra nhưng có financial/data impact lớn có thể ưu tiên hơn nhóm alert noise phổ biến. Không để số lượng lấn át mức độ rủi ro.

## 7. Thu thập và phân tích phản hồi người trực

### 7.1. Tạo môi trường phản hồi an toàn

Người trực cần có thể nói:
- Không hiểu bước trong runbook.
- Không biết ai có quyền phê duyệt.
- Dashboard không đáng tin.
- Không đủ quyền hoặc công cụ.
- Mệt mỏi hoặc bị quá tải bởi alert.
- Không đồng ý với quyết định nhưng không biết cách escalation.

Facilitator/manager nên:
- Lắng nghe trước khi giải thích.
- Hỏi về điều kiện và hệ thống, không hỏi ai đáng trách.
- Phân biệt quan sát, diễn giải và giả thuyết.
- Không dùng phản hồi để trừng phạt.
- Nói rõ cách lưu, chia sẻ và bảo vệ dữ liệu phản hồi.
- Phản hồi lại điều gì đã thay đổi và điều gì chưa thể thay đổi.

### 7.2. Cấu trúc interview ngắn

1. Trước incident/drill, bạn kỳ vọng điều gì sẽ xảy ra?
2. Tín hiệu nào giúp bạn xác định scope?
3. Thông tin nào thiếu hoặc mâu thuẫn?
4. Quyết định nào khó nhất và tại sao?
5. Quyền hạn/escalation có rõ không?
6. Runbook có nhánh UNKNOWN/HOLD/STOP phù hợp không?
7. Handoff có giữ context?
8. Điều gì nên giữ nguyên?
9. Một thay đổi nhỏ nào giảm khó khăn rõ nhất?
10. Bằng chứng nào cho thấy thay đổi đó có tác dụng?

### 7.3. Tổng hợp theo theme

Ví dụ themes:
- Scope/ownership ambiguity.
- Stale/missing telemetry.
- Conflicting source of truth.
- Runbook too long or incomplete.
- Approval latency.
- No clear stop authority.
- Handoff gaps.
- Customer wording unclear.
- Tool permission friction.
- Fatigue/noise.

Ghi số lần theme được nêu cùng bối cảnh, nhưng không biến số lần phản hồi thành tỷ lệ toàn bộ nhân viên nếu sample không đại diện.

### 7.4. Đóng vòng phản hồi

Sau review:
- Tóm tắt themes.
- Nêu action được chọn và lý do.
- Nêu đề xuất chưa làm và lý do/owner review.
- Gửi lại cho nhóm on-call.
- Hẹn ngày kiểm tra xem thay đổi có hữu ích không.

Nếu người trực cung cấp feedback nhưng không bao giờ thấy kết quả, họ có thể ngừng chia sẻ vấn đề.

## 8. Đánh giá kết quả diễn tập

### 8.1. Đặt objective và expected behavior trước drill

Ví dụ objective:
- IC được chỉ định trong 5 phút theo kịch bản.
- Communications Lead được giao trước update đầu tiên.
- Nhóm xác minh telemetry freshness trước khi kết luận PASS.
- UNKNOWN payment operations không bị replay.
- Stop authority được thực hiện khi hard guardrail vượt.
- Recovery được xác nhận qua ba cửa sổ hợp lệ.

Mục tiêu phải cụ thể và phù hợp loại drill. Tabletop về communication không cần đánh giá thời gian rollback hệ thống.

### 8.2. Ghi expected vs observed

| Mục tiêu | Expected | Observed | Gap/evidence |
| --- | --- | --- | --- |
| Incident Command | IC + role assignment rõ | IC được chỉ định sau 7 phút | Chậm 2 phút so với mục tiêu; thiếu deputy |
| Telemetry gate | Stale data dẫn tới HOLD | Nhóm dùng panel cũ để PASS | Runbook thiếu freshness gate |
| Payment correctness | UNKNOWN được quarantine | Một nhóm đề xuất replay | Idempotency decision path chưa rõ |
| Stop authority | Dừng khi hard threshold vượt | Người tham gia chờ sponsor | Quyền dừng chưa được briefing rõ |
| Handoff | Owner, deadline, next review | Có owner nhưng thiếu deadline | Template thiếu field |

Không chấm điểm chỉ theo thời gian. Ghi cả chất lượng quyết định và việc có dừng đúng lúc hay không.

### 8.3. Phân biệt lỗi cá nhân với lỗi thiết kế

Nếu người tham gia bỏ qua bước:
- Bước đó có dễ tìm?
- Có quá nhiều thông tin không liên quan?
- Tool có cung cấp đúng tín hiệu?
- Role có quyền làm việc đó?
- Có conflict giữa runbook và policy?
- Inject có đủ rõ?
- Có điều kiện nào khiến lựa chọn khác hợp lý?

Một drill nên phát hiện điểm yếu của hệ thống và quy trình, không phải tạo danh sách người “đạt” và “trượt”.

### 8.4. Re-test sau cải tiến

Nếu đã thêm freshness gate:
- Tạo telemetry stale trong sandbox.
- Quan sát người trực chọn HOLD.
- Kiểm tra họ tìm đúng nguồn độc lập.
- Xác minh không có action phụ thuộc kết quả stale.
- Ghi evidence và so với expected behavior.

Không coi việc cập nhật tài liệu là bằng chứng gate đã hoạt động.

## 9. Chuyển phát hiện thành action có thể kiểm chứng

### 9.1. Mẫu action tốt

Một action item cần:
- Finding: vấn đề quan sát được.
- Evidence: incident/drill/feedback source.
- Risk: điều gì có thể xảy ra nếu không xử lý.
- Change: thay đổi cụ thể.
- Owner: một người/role chịu trách nhiệm.
- Due date: ngày hoàn tất.
- Acceptance criteria: điều kiện hoàn tất có thể kiểm tra.
- Verification: test/incident/drill nào chứng minh hiệu quả.
- Dependencies: nhóm/tool/policy cần phối hợp.
- Status: proposed/approved/in progress/blocked/verified/closed.

Ví dụ chưa tốt: “Cải thiện runbook payment.”

Ví dụ tốt: “Payment Domain Owner cập nhật bước replay để yêu cầu provider final-state lookup, canonical idempotency key và order eligibility; hoàn thành trước ngày X. Trong tabletop kế tiếp, nhóm phải quarantine UNKNOWN và không replay captured operation; reviewer lưu decision log chứng minh gate hoạt động.”

### 9.2. Ưu tiên action

Có thể đánh giá mỗi action theo:
- Impact nếu failure mode tái diễn.
- Recurrence/frequency.
- Urgency và exposure hiện tại.
- Confidence của evidence.
- Effort/cost.
- Dependency/lead time.
- Reversibility và risk khi thay đổi.

Một mô hình điểm đơn giản:

```text
priority_score =
  impact_weight * impact
  + recurrence_weight * recurrence
  + urgency_weight * urgency
  + confidence_weight * evidence_confidence
  - effort_weight * effort
```

Đây là công cụ hỗ trợ thảo luận, không phải máy quyết định. Hard safety/security/data risk có thể là gate bắt buộc dù điểm tổng thấp. Ghi rõ thang điểm và trọng số của tổ chức.

### 9.3. Giữ danh sách action có giới hạn

- Chọn ít action quan trọng có thể hoàn tất.
- Không tạo action trùng lặp cho cùng một root/systemic issue.
- Gộp action có cùng owner/dependency khi hợp lý.
- Không giao mọi action cho on-call team.
- Chuyển platform/tooling issue tới owner có quyền sửa.
- Ghi rõ khi action bị hoãn hoặc chấp nhận risk.

Một backlog dài nhưng không có capacity thực hiện thường làm giảm niềm tin vào postmortem.

### 9.4. Phân loại trạng thái action

| Trạng thái | Ý nghĩa |
| --- | --- |
| PROPOSED | Finding đã ghi, đang xem xét |
| APPROVED | Có owner, scope, deadline và acceptance criteria |
| IN PROGRESS | Đang thực hiện |
| BLOCKED | Có dependency/blocker được ghi |
| IMPLEMENTED | Code/config/doc đã thay đổi |
| VERIFIED | Acceptance criteria đã được test |
| CLOSED | Owner/reviewer xác nhận evidence và handoff |

Không dùng CLOSED cho action chỉ mới merge hoặc sửa tài liệu nếu chưa test behavior cần cải thiện.

## 10. Thiết kế cadence review

### 10.1. Review sau incident

Thực hiện sau incident có mức độ hoặc bài học cần theo dõi theo policy:
- Chốt timeline, impact và decision log.
- Thu thập phản hồi người tham gia.
- Xác định data gaps và hypothesis.
- Tạo action có owner.
- Chỉ định ai kiểm tra hiệu quả.

Thời hạn cụ thể theo quy định tổ chức và độ phức tạp; không ép review vội khi evidence chưa đầy đủ.

### 10.2. Review vận hành hàng tuần

Có thể dùng 30–45 phút để xem:
- Incident mới và recurrence.
- Alert noise/missed detection.
- Action quá hạn hoặc blocked.
- Runbook issue từ ca trực.
- Upcoming drills và risk.
- Một hoặc hai quyết định cần owner.

Không biến cuộc họp thành đọc toàn bộ ticket. Tập trung vào xu hướng và quyết định.

### 10.3. Review service hàng tháng

Xem:
- KPI/KRI theo service.
- Severity/impact mix và normalized rates.
- Failure modes lặp lại.
- Dependency/capacity/telemetry health.
- On-call feedback themes.
- Drill results.
- Action effectiveness và residual risk.
- Kế hoạch tháng tới.

Service owner chịu trách nhiệm giải thích xu hướng và cam kết nguồn lực.

### 10.4. Review chương trình hàng quý

Xem ở cấp module/tổ chức:
- Incident response capability theo service.
- Role/IC coverage và training.
- Runbook freshness/adoption.
- Cross-service failure modes.
- Shared tooling and observability gaps.
- Exercise coverage theo critical scenarios.
- Risk acceptance và overdue high-risk actions.
- Ngân sách và ưu tiên cải tiến.

Không dùng một bảng xếp hạng đơn giản để so sánh service khác nhau. Dùng maturity profile và evidence.

### 10.5. Trigger review ngoài lịch

Tổ chức review sớm khi:
- SEV1 hoặc incident có data/security/financial impact.
- Failure mode tái diễn trong khoảng ngắn.
- Mitigation gây side effect hoặc residual lớn.
- Drill phát hiện critical safety gap.
- Thay đổi kiến trúc/dependency/ownership.
- Telemetry/alerting mất coverage.
- Action high-risk quá hạn.
- Có phản hồi người trực cho thấy quy trình không an toàn.

## 11. Quy trình cuộc họp review

### 11.1. Chuẩn bị trước cuộc họp

Owner chuẩn bị:
- Snapshot dữ liệu và định nghĩa metrics.
- Incident list đã deduplicate.
- Severity/impact segmentation.
- Alert/runbook evidence.
- On-call feedback themes.
- Drill objective/result.
- Action tracker và overdue risk.
- Những câu hỏi cần quyết định.

Gửi trước agenda và bảo vệ thông tin nhạy cảm. Không yêu cầu người tham gia đọc toàn bộ raw logs nếu không cần.

### 11.2. Agenda gợi ý 60 phút

| Thời gian | Nội dung | Kết quả cần có |
| --- | --- | --- |
| 0–5 phút | Scope, data quality và mục tiêu | Thống nhất phạm vi |
| 5–15 phút | Incident trend/impact | Chọn failure modes cần phân tích |
| 15–25 phút | On-call feedback | Xác định friction/system gaps |
| 25–35 phút | Drill outcomes | Xác định gate chưa hoạt động |
| 35–45 phút | Action prioritization | Chọn cải tiến ưu tiên |
| 45–55 phút | Owner/deadline/verification | Action records đầy đủ |
| 55–60 phút | Decisions và communication | Chốt recap và next review |

### 11.3. Người tham gia

Tùy phạm vi:
- Service owner.
- Incident process owner/IC representative.
- On-call representatives.
- SRE/Operations/Platform.
- Observability/tooling owner.
- Security/Data/Business/Support khi có liên quan.
- Drill facilitator hoặc evaluator.

Mời người trực có trải nghiệm thực tế nhưng tránh biến review thành buổi chất vấn.

### 11.4. Cách điều phối

- Bắt đầu bằng facts và data quality.
- Tách fact khỏi interpretation/hypothesis.
- Hỏi “điều kiện nào khiến hành vi đó hợp lý?”
- Xem cả quyết định đúng lẫn quyết định sai.
- Không để một metric duy nhất kết thúc tranh luận.
- Khi chưa có evidence, giao việc xác minh thay vì ép kết luận.
- Chốt owner, deadline, acceptance và next review trước khi kết thúc.

## 12. Case study giả định: review 90 ngày của Payment Platform

> **Toàn bộ số liệu dưới đây là giả định đào tạo**, minh họa cách kết hợp incident data, on-call feedback và drills. Không phải benchmark của tổ chức thực tế.

### 12.1. Incident data

Trong 90 ngày:
- 18 incidents trong checkout/payment path.
- Severity: 3 SEV1, 7 SEV2, 8 SEV3.
- 6 incidents có retry amplification; 4 trong 6 cùng signature queue retry + DB pool contention.
- Median time-to-acknowledge: 5 phút.
- Median time-to-mitigate: 31 phút; p90 là 74 phút.
- 5/6 retry-amplification incidents có ít nhất một operation UNKNOWN tại thời điểm mitigation.
- 3 incident records thiếu timestamp T_effective.
- 4 postmortems chưa gắn runbook version được sử dụng.

Không kết luận 18 incidents là xu hướng xấu hơn kỳ trước nếu chưa có denominator/traffic và cách ghi nhận nhất quán.

### 12.2. On-call feedback

Có 12 phản hồi tự nguyện từ các vai trò trực:
- 9/12 nói chưa rõ ai chịu trách nhiệm xác nhận payment final state khi provider timeout.
- 7/12 từng phải tìm dashboard freshness ở nguồn khác.
- 5/12 nói decision log template không có field cho UNKNOWN owner/next review.
- 4/12 gặp khó khi tìm escalation path ngoài giờ.

Đây là số người phản hồi trong sample tự nguyện, không đại diện cho toàn bộ nhân sự. Review dùng chúng như themes cần kiểm chứng thêm.

### 12.3. Drill outcomes

Có 4 drills:
- 3/4 nhóm chỉ định IC trong 5 phút.
- 2/4 nhóm kiểm tra telemetry freshness trước khi kết luận.
- 1/4 nhóm quarantine UNKNOWN payment operations ngay từ đầu.
- 2/4 nhóm xác minh effective worker concurrency sau config change.
- 3/4 nhóm hoàn tất handoff có owner; chỉ 1/4 ghi next review time.

Những khoảng trống trùng với incident data và on-call feedback: UNKNOWN ownership, freshness gate, effective config và handoff.

### 12.4. Kết luận review

Không kết luận “người trực thiếu cẩn thận”. Bằng chứng cho thấy:
- State model và runbook chưa hướng dẫn đủ rõ cho provider timeout.
- Freshness không được hiển thị ở nơi người trực thường dùng.
- Decision record thiếu field cho UNKNOWN và next review.
- Một số drill chưa kiểm tra effective state sau action.
- Escalation path ngoài giờ chưa dễ tìm.

### 12.5. Action plan

| ID | Action | Owner | Due (ví dụ) | Acceptance/verification |
| --- | --- | --- | --- | --- |
| A1 | Bổ sung provider final-state + canonical idempotency gate vào retry runbook | Payment Domain Owner | 2 tuần | Tabletop: không replay UNKNOWN/captured |
| A2 | Thêm freshness/coverage panel và HOLD guidance | Observability Owner | 3 tuần | Drill stale telemetry: người trực chọn HOLD |
| A3 | Bổ sung UNKNOWN owner/next review vào decision template | Incident Process Owner | 1 tuần | Handoff audit đủ field |
| A4 | Thêm effective worker state verification sau config change | Platform/Operations | 3 tuần | Game day partial propagation được phát hiện |
| A5 | Cập nhật after-hours escalation directory | Service Owner | 2 tuần | On-call walkthrough tìm đúng owner |
| A6 | Chạy lại payment retry scenario với injects | Drill Facilitator | Sau A1–A4 | Các critical gates đều đạt |

### 12.6. Kiểm tra lại sau 60 ngày

Giả định sau triển khai:
- Có 3 incidents liên quan retry path.
- Cả 3 có runbook version và T_effective.
- 3/3 ghi rõ UNKNOWN owner/next review.
- 0 bulk replay được thực hiện khi outcome còn UNKNOWN.
- Median time-to-classification giảm từ 14 xuống 6 phút trong sample được đo.
- Drill retest: 4/4 nhóm chọn HOLD với stale telemetry và quarantine UNKNOWN.
- Chưa đủ số incident để kết luận recurrence rate đã giảm bền vững.

Kết luận hợp lý: một số control và decision quality đã cải thiện; cần tiếp tục theo dõi recurrence qua nhiều kỳ. Không tuyên bố toàn bộ risk đã biến mất.

## 13. Mẫu review record và action tracker

### 13.1. Mẫu review record

```text
REVIEW ID / PERIOD:
REVIEW LEVEL: post-incident / weekly / monthly / quarterly
SERVICE / SCOPE:
FACILITATOR:
PARTICIPANTS:
DATA SNAPSHOT TIME / TIMEZONE:

QUESTIONS
- Review questions:
- Expected decisions:

EVIDENCE
- Incident records and severity mix:
- Impact/normalized rates:
- Alert/telemetry:
- Runbook execution:
- On-call feedback themes:
- Drill outcomes:
- Action tracker:

DATA QUALITY
- Deduplication:
- Missing fields:
- Freshness/coverage:
- Sample/denominator:
- Known limitations/confidence:

FINDINGS
- Repeated patterns:
- Positive controls:
- Gaps and risks:
- Hypotheses requiring validation:

DECISIONS
- Prioritized actions:
- Deferred/rejected actions and rationale:
- Risk acceptance:

OWNERSHIP
- Owner / due date:
- Acceptance criteria:
- Verification method:
- Next review:
```

### 13.2. Mẫu action tracker

```yaml
actions:
  - id: "A1"
    finding: "Provider timeout leaves payment outcome unknown"
    evidence:
      - "incident-review-2026-01"
      - "payment-retry-drill-04"
    risk: "Blind replay may duplicate provider side effects"
    change: "Add final-state lookup and idempotency gate"
    owner_role: "payment-domain-owner"
    due_date: "YYYY-MM-DD"
    acceptance:
      - "UNKNOWN and captured records are quarantined from replay"
      - "Decision log records source, owner and next review"
    verification:
      type: "tabletop_and_staging_drill"
      expected: "No replay without authoritative state and valid key"
    dependencies:
      - "provider-ledger-access"
    status: "APPROVED"
    next_review: "YYYY-MM-DD"
```

### 13.3. Mẫu metrics dictionary

| Metric | Definition | Unit | Segmentation | Caveat |
| --- | --- | --- | --- | --- |
| Time to mitigate | Impact start đến mitigation effective | Minutes | Severity/service/failure mode | Không dùng command submit time |
| Recurrence rate | Incidents có repeat signature / incidents trong scope | % | Failure mode/service | Cần taxonomy ổn định |
| Impact rate | Affected logical operations / eligible logical operations | % | Route/cohort/window | Không dùng attempts thay operations |
| Freshness compliance | Checks trong freshness limit / checks đủ điều kiện | % | Source/service | Missing không phải zero |
| Drill gate adherence | Gates thực hiện đúng / gates được đánh giá | % | Scenario/role | Ghi cả safety stop đúng |
| Action verification | Actions VERIFIED / actions đến hạn | % | Owner/risk | IMPLEMENTED chưa là VERIFIED |

## 14. Governance và trách nhiệm

### 14.1. Phân vai

| Vai trò | Trách nhiệm review |
| --- | --- |
| Service Owner | Chịu trách nhiệm xu hướng service, nguồn lực và action |
| Incident Process Owner | Chuẩn hóa taxonomy, review cadence và decision records |
| SRE/Operations | Cung cấp incident/alert/runbook evidence và đề xuất control |
| On-call representatives | Chia sẻ friction, context và feedback |
| Drill Facilitator | Thiết kế scenario, inject, rubric và retest |
| Observability Owner | Đảm bảo metric definitions, freshness, coverage |
| Business/Support Owner | Xác nhận customer/business impact và residual |
| Security/Data/Finance | Review risk chuyên môn khi có liên quan |
| Action Owner | Thực hiện và cung cấp evidence acceptance |
| Reviewer/Risk Owner | Xác nhận hiệu quả hoặc chấp nhận residual risk |

Một action nên có một accountable owner rõ ràng. Nhiều người có thể phối hợp, nhưng không giao trách nhiệm mơ hồ cho “cả team”.

### 14.2. Quyền quyết định

- Service owner ưu tiên thay đổi trong service scope.
- Incident process owner duy trì chuẩn chung và taxonomy.
- Risk owner có thẩm quyền chấp nhận residual risk theo policy.
- Security/Data/Finance quyết định chuyên môn trong phạm vi của họ.
- IC quyết định điều phối trong incident đang hoạt động; review committee không thay thế IC tại thời điểm sự cố.
- Leadership cấp nguồn lực và xử lý dependency liên service.

### 14.3. Quản lý action quá hạn

Khi action quá hạn:
- Ghi blocker và risk còn lại.
- Xác định dependency/nguồn lực cần thiết.
- Re-prioritize hoặc chia nhỏ action.
- Xin risk acceptance nếu tiếp tục hoãn.
- Escalate theo policy.
- Không đổi trạng thái thành CLOSED để làm sạch dashboard.

### 14.4. Bảo vệ dữ liệu và tâm lý an toàn

- Chỉ chia sẻ evidence cần thiết.
- Hạn chế PII, secrets, payment data.
- Ẩn danh feedback khi phù hợp.
- Không dùng review để xếp hạng on-call.
- Bảo vệ người nêu uncertainty hoặc STOP.
- Ghi rõ audience, retention và access control.
- Dùng ngôn ngữ mô tả điều kiện và hệ thống thay vì quy kết.

## 15. Những anti-pattern khi rà soát định kỳ

| Anti-pattern | Rủi ro | Cách sửa |
| --- | --- | --- |
| Chỉ nhìn MTTR | Bỏ qua impact, severity và data correctness | Kết hợp SLI, impact, recurrence, recovery gates |
| Đếm alert như incident | Noise làm sai trend | Deduplicate theo incident ID |
| So sánh service không cùng mẫu | Kết luận thiếu công bằng | Normalize và segment |
| Dùng feedback tự nguyện làm tỷ lệ toàn tổ chức | Sample bias | Ghi sample, response rate và confidence |
| Chấm điểm cá nhân | Làm giảm psychological safety | Review systemic conditions |
| Drill chỉ để hoàn thành lịch | Không kiểm tra decision quality | Objective, inject, evidence và retest |
| Action đóng khi merge code | Không chứng minh hiệu quả | VERIFIED bằng test/drill/incident |
| Review không có owner | Không ai thực hiện | Một accountable owner và deadline |
| Cải tiến quá nhiều cùng lúc | Không đủ capacity | Ưu tiên theo risk/impact |
| Bỏ qua positive controls | Không biết điều gì đang hoạt động | Ghi cả controls cần giữ |
| Chốt root cause quá sớm | Confirmation bias | Tách fact/hypothesis và kiểm tra |
| Không phản hồi lại on-call | Mất niềm tin | Công bố action và kết quả |
| Đổi threshold để đẹp KPI | Che giấu rủi ro | Version, rationale và approval |
| Không kiểm tra residual | Rủi ro quay lại | Owner, deadline và escalation |

## 16. Checklist một kỳ review hoàn chỉnh

- [ ] Scope, period, timezone và câu hỏi review được chốt.
- [ ] Incident records đã deduplicate và phân loại nhất quán.
- [ ] Impact unit, numerator/denominator và severity mix được kiểm tra.
- [ ] Missing/stale/partial telemetry được đánh dấu.
- [ ] Incident timeline dùng T_effective khi đo mitigation.
- [ ] Alert/runbook/decision evidence được thu thập.
- [ ] Feedback người trực được bảo vệ và tổng hợp theo theme.
- [ ] Drill objectives, injects, expected/observed và safety gates được review.
- [ ] Trend được segment theo service/failure mode/severity.
- [ ] Findings phân biệt facts, hypotheses và confidence.
- [ ] Positive controls và systemic gaps đều được ghi.
- [ ] Actions có owner, due date, acceptance và verification.
- [ ] High-risk overdue actions được escalate/risk accept.
- [ ] Runbook/training được cập nhật và thông báo.
- [ ] Kết quả được phản hồi cho on-call participants.
- [ ] Next review date và data owner được xác định.

## 17. Bài tập tự kiểm tra và gợi ý đáp án

**Bài 1 – Review scope.** “Review incident management trong quý” còn thiếu gì?

**Gợi ý:** Service/domain, period/timezone, severity, failure modes, teams, drills, data sources và câu hỏi quyết định.

**Bài 2 – Count vs rate.** Incident count tăng từ 5 lên 8 nhưng traffic tăng gấp đôi. Có thể kết luận reliability xấu hơn?

**Gợi ý:** Chưa. Cần normalized rate, severity mix, impact và data quality; count riêng không đủ.

**Bài 3 – Dedup.** Có 40 alerts trong một incident. Review tính bao nhiêu incidents?

**Gợi ý:** Một incident nếu cùng incident ID/sự kiện đã được deduplicate; alert count được báo riêng.

**Bài 4 – Attempts vs operations.** Gateway ghi 1.000 attempts, ledger ghi 700 logical operations. Impact rate nên dùng đơn vị nào?

**Gợi ý:** Dùng đúng logical operations nếu câu hỏi về transaction outcomes; attempts là request-level signal riêng.

**Bài 5 – Missing timestamp.** 3/18 records thiếu T_effective. Có thể tính median time-to-mitigate chính xác?

**Gợi ý:** Không nếu thiếu timestamp ảnh hưởng sample; báo missingness, giới hạn sample và cải thiện record fields.

**Bài 6 – Small sample.** Có hai incidents trong quý, một incident lặp. Có thể kết luận recurrence rate dài hạn 50%?

**Gợi ý:** Có thể báo sample observation 1/2 trong kỳ nhưng confidence thấp; không suy ra xu hướng dài hạn.

**Bài 7 – MTTR.** MTTR giảm nhưng data UNKNOWN tăng. Review nên kết luận gì?

**Gợi ý:** Availability/recovery duration có thể cải thiện trong khi data correctness xấu hơn; cần metrics tách biệt và điều tra.

**Bài 8 – On-call feedback.** 9/12 người trả lời nói không rõ owner. Có thể nói 75% toàn bộ on-call không rõ owner?

**Gợi ý:** Không. Đây là 9/12 respondents tự nguyện; ghi sample bias và xác minh thêm.

**Bài 9 – Psychological safety.** Người review hỏi “ai đã quên kiểm tra freshness?”. Cách hỏi tốt hơn?

**Gợi ý:** “Runbook/dashboard/alert nào khiến freshness không được nhận ra? Điều kiện và tooling nào cần thay đổi?”

**Bài 10 – Drill success.** Drill kết thúc đúng giờ nhưng nhóm replay UNKNOWN. Đạt không?

**Gợi ý:** Không. Critical decision gate bị vi phạm dù thời gian hoàn thành tốt.

**Bài 11 – Expected vs observed.** Expected IC assignment trong 5 phút, observed 7 phút. Cần làm gì?

**Gợi ý:** Ghi gap 2 phút, tìm nguyên nhân role/alert/availability, tạo action và re-test; không quy lỗi cá nhân.

**Bài 12 – Action closure.** Code đã merge nhưng chưa chạy drill. Status nào phù hợp?

**Gợi ý:** IMPLEMENTED, chưa VERIFIED/CLOSED cho đến khi acceptance criteria được kiểm chứng.

**Bài 13 – Recurrence.** 4/6 retry-amplification incidents có cùng signature. Review nên ưu tiên gì?

**Gợi ý:** Phân tích shared retry semantics, idempotency, queue/DB controls và runbook; kiểm tra recurrence sau remediation.

**Bài 14 – Feedback theme.** 7/12 respondents từng tìm dashboard freshness ở nguồn khác. Action nào phù hợp?

**Gợi ý:** Đưa freshness/coverage vào dashboard chính và runbook; test stale telemetry trong drill.

**Bài 15 – KPI gaming.** Team giảm incident count bằng cách không mở incident record cho SEV3. Rủi ro?

**Gợi ý:** Data completeness và trust bị phá vỡ; taxonomy/recording policy cần audit, không thưởng theo count thấp.

**Bài 16 – Action priority.** Một issue ít xảy ra nhưng có financial/data impact lớn. Có thể xếp thấp vì frequency thấp?

**Gợi ý:** Không nhất thiết. Impact/severity và hard risk gate có thể ưu tiên hơn frequency.

**Bài 17 – Drill coverage.** 4 drills đều kiểm tra alert detection, không có drill communication hoặc data correctness. Kết luận?

**Gợi ý:** Coverage mất cân bằng; lập scenario bổ sung theo critical capability và risk profile.

**Bài 18 – Source of truth.** Operations và Business có hai timeline khác nhau. Bước đầu?

**Gợi ý:** Chốt incident record/source, chuẩn hóa timezone/timestamps, đối chiếu evidence và ghi discrepancy trước khi tính KPI.

**Bài 19 – Causal claim.** Incident xảy ra sau deployment. Có đủ bằng chứng deployment là root cause?

**Gợi ý:** Không. Kiểm tra version exposure, affected cohort, baseline, dependencies và thay đổi đồng thời.

**Bài 20 – Action owner.** Action giao “Platform team” không có cá nhân/role cụ thể. Thiếu gì?

**Gợi ý:** Một accountable owner, deadline, acceptance criteria, reviewer và escalation nếu quá hạn.

**Bài 21 – Review cadence.** Một SEV1 có data integrity risk xảy ra giữa kỳ monthly review. Chờ tới tháng sau?

**Gợi ý:** Không. Trigger review ngoài lịch theo severity/risk và policy.

**Bài 22 – Retest.** Runbook đã thêm UNKNOWN gate. Làm sao chứng minh?

**Gợi ý:** Tabletop/staging drill với provider timeout; nhóm phải quarantine, gán owner/next review và không replay.

**Bài 23 – Positive control.** Review chỉ liệt kê gaps. Bỏ sót điều gì?

**Gợi ý:** Controls đang hoạt động tốt cũng cần được ghi và duy trì; không vô tình phá bỏ điểm mạnh.

**Bài 24 – Viết action.** Viết action cho finding “handoff thiếu next review time”.

**Gợi ý:** “Incident Process Owner cập nhật handoff template bắt buộc next review timestamp/timezone và residual owner; hoàn thành trước ngày X. Trong hai tabletop tiếp theo, evaluator xác minh mọi UNKNOWN/residual có owner, deadline và next review; action chỉ VERIFIED sau khi cả hai drill đạt.”

---

**Ghi nhớ:** Rà soát định kỳ có giá trị khi kết hợp ba góc nhìn: dữ liệu sự cố cho biết hệ thống đã hành xử ra sao, phản hồi người trực cho biết quy trình hoạt động thế nào dưới áp lực, và diễn tập kiểm tra các quyết định trước khi tình huống thật xảy ra. Chuẩn hóa evidence, phân tích xu hướng có denominator, ưu tiên action theo rủi ro và xác minh hiệu quả sau thay đổi. Một review chỉ hoàn tất khi người trực nhận được phản hồi, owner thực hiện cải tiến và kỳ tiếp theo kiểm tra được rủi ro đã giảm hay chưa.

