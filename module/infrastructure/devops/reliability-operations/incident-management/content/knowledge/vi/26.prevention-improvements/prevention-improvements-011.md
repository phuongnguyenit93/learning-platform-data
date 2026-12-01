# Tổng hợp sự cố lặp lại để xử lý vấn đề mang tính hệ thống

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Giải thích vì sao cần tổng hợp incident lặp lại ở cấp hệ thống thay vì chỉ đóng từng incident riêng lẻ.
2. Phân biệt incident lặp lại, incident tái mở, incident liên quan, cùng triệu chứng nhưng khác cơ chế và các lần phát sinh độc lập.
3. Chuẩn hóa dữ liệu incident để so sánh được giữa dịch vụ, team, region, customer journey và khoảng thời gian.
4. Xây dựng taxonomy và nhóm incident theo failure mode, causal factor, dependency, control gap, impact và điều kiện vận hành.
5. Dùng cả dữ liệu định lượng và định tính để phát hiện pattern; nhận biết giới hạn của số lượng incident thô, ticket count và dashboard aggregate.
6. Phân tích xu hướng theo exposure, traffic, customer base, release/change, service criticality và mức độ tác động.
7. Nhận diện systemic issue, common-cause failure, latent condition, recurring control gap và risk concentration.
8. Xác minh pattern bằng evidence, so sánh incident cùng loại và xem xét giả thuyết thay thế trước khi kết luận.
9. Ưu tiên vấn đề theo likelihood, impact, recurrence, blast radius, detectability, control strength và chi phí/rủi ro remediation.
10. Chuyển pattern thành portfolio cải tiến có owner, sponsor, dependency, due date, acceptance criteria và bằng chứng hiệu quả.
11. Quản lý remediation xuyên nhiều team/service, tránh duplicate actions, action đóng hình thức hoặc chuyển rủi ro sang nơi khác.
12. Theo dõi leading/lagging indicators để xác minh vấn đề mang tính hệ thống đã giảm, không chỉ đếm số action đã hoàn thành.
13. Tổ chức review định kỳ, chia sẻ lessons learned và cập nhật taxonomy, runbook, monitoring, architecture và training.
14. Viết kết luận không đổ lỗi, nêu rõ dữ liệu, uncertainty, phạm vi và quyết định ưu tiên.

Bài thuộc chương **Cải tiến phòng ngừa** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục; đồng thời phát triển truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào **tổng hợp sự cố lặp lại để xử lý vấn đề mang tính hệ thống**, chuyển từ học tập ở từng incident sang giảm rủi ro trên toàn bộ dịch vụ và tổ chức.

> **Nguyên tắc:** Sự cố lặp lại là tín hiệu cần điều tra, không phải bằng chứng tự động rằng mọi lần có cùng nguyên nhân. Hãy chuẩn hóa dữ liệu, phân nhóm theo cơ chế và điều kiện, kiểm chứng pattern, rồi đầu tư vào kiểm soát có thể giảm likelihood hoặc impact. Đừng tối ưu số incident bằng cách đổi cách ghi nhận hoặc chia nhỏ severity.

Incident ID, service, metric, mốc thời gian, số liệu và tình huống trong bài là **ví dụ giả định phục vụ đào tạo**. Không xem đây là ngưỡng vận hành, risk appetite hoặc policy mặc định. Tổ chức cần sử dụng taxonomy, retention, access control, severity model và governance thực tế của mình.

---

## 1. Vì sao cần tổng hợp sự cố lặp lại?

Mỗi incident có thể được xử lý thành công nhưng nguyên nhân hoặc điều kiện góp phần vẫn còn tồn tại. Nếu tổ chức chỉ tập trung khôi phục dịch vụ và đóng từng record, cùng một failure mode có thể tiếp tục xuất hiện ở nhiều service, region, tenant hoặc team.

Ví dụ:
- Nhiều service gặp timeout khi một dependency chậm.
- Các lần deploy khác nhau đều gây lỗi do rollout thiếu guardrail.
- Queue backlog xuất hiện ở nhiều hệ thống do retry và concurrency không được kiểm soát.
- Customer impact tăng vì alert không theo dõi user journey.
- Handoff giữa ca trực làm chậm escalation trong nhiều incident.
- Nhiều postmortem đề xuất “cải thiện monitoring” nhưng không có owner hoặc acceptance criteria.

Tổng hợp sự cố giúp phát hiện các mẫu chung, xác định nơi đầu tư cải tiến có tác động rộng và tránh xử lý từng triệu chứng riêng lẻ.

### 1.1. Từ incident riêng lẻ tới systemic pattern

Một incident riêng cho biết điều gì đã xảy ra trong một bối cảnh cụ thể. Nhiều incident được phân tích cùng nhau có thể cho thấy:
- Một control gap tồn tại trên nhiều service.
- Một dependency là điểm tập trung rủi ro.
- Một quy trình thay đổi thiếu bước xác minh.
- Một loại alert không phát hiện partial failure.
- Một nhóm dịch vụ có capacity model tương tự và cùng dễ quá tải.
- Một action từ postmortem cũ không được triển khai hoặc không hiệu quả.

Systemic pattern thường nằm ở thiết kế, tiêu chuẩn, tooling, dependency, ownership hoặc cách tổ chức vận hành.

### 1.2. Không phải incident nào lặp cũng có cùng nguyên nhân

Cùng một triệu chứng “HTTP 500 tăng” có thể do:
- Deployment regression.
- Dependency outage.
- Database saturation.
- Bad input hoặc data corruption.
- Certificate/config expiry.
- Capacity exhaustion.
- Security control hoặc rate limit.

Ngược lại, cùng một nguyên nhân hệ thống có thể tạo ra các triệu chứng khác nhau ở nhiều service. Vì vậy, không nhóm incident chỉ dựa vào title hoặc một metric.

### 1.3. Mục tiêu là giảm rủi ro, không làm đẹp thống kê

Không nên:
- Chia một incident thành nhiều record để làm giảm severity.
- Gộp nhiều incident khác cơ chế để tạo một pattern lớn.
- Tránh ghi incident vì đã có workaround.
- Đóng action item chỉ để cải thiện completion rate.
- Chỉ chọn vấn đề dễ sửa, bỏ qua rủi ro lớn.

Đo hiệu quả bằng mức giảm likelihood, impact, duration và exposure; đồng thời kiểm tra khả năng phát hiện, cô lập và phục hồi.

## 2. Phân biệt các loại sự kiện trước khi tổng hợp

Dữ liệu cần phân biệt các loại record để tránh đếm trùng hoặc suy ra recurrence sai.

| Loại | Ý nghĩa | Cách xử lý khi phân tích |
| --- | --- | --- |
| **New incident** | Một lần phát sinh mới có incident lifecycle riêng | Ghi nhận như một event độc lập. |
| **Recurring incident** | Incident mới có failure mode hoặc systemic factor tương tự incident trước | Liên kết với incident family/pattern sau khi kiểm chứng. |
| **Reopened incident** | Incident cũ được mở lại vì impact chưa kết thúc hoặc tái xuất hiện theo policy | Giữ liên kết lifecycle; không tự đếm thành incident mới. |
| **Related incident** | Có liên quan về dependency, change, customer hoặc timeline nhưng chưa chứng minh cùng cause | Liên kết để điều tra, không gộp kết luận. |
| **Duplicate record** | Nhiều record mô tả cùng một event do nhiều kênh báo | Deduplicate theo quy tắc, giữ source references. |
| **Near miss** | Failure/unsafe condition được phát hiện trước khi tạo impact đáng kể | Đưa vào risk learning nếu taxonomy cho phép. |
| **Service request/customer case** | Một ticket hoặc complaint chưa chắc là incident độc lập | Liên kết với incident hoặc phân loại riêng. |
| **Problem record** | Vấn đề nền cần điều tra và remediation xuyên nhiều incident | Dùng làm container cho systemic analysis/actions. |

### 2.1. Recurrence khác reopen

- Reopen: cùng incident chưa thực sự kết thúc hoặc cần tiếp tục theo policy.
- Recurrence: một event mới xảy ra sau incident trước.
- Related: có mối liên hệ cần kiểm tra nhưng chưa chứng minh cùng failure mode.

Phân biệt này ảnh hưởng tới MTTR, incident frequency, recurrence rate và ownership. Không đổi định nghĩa giữa các báo cáo.

### 2.2. Nhiều alert không nhất thiết là nhiều incident

Một outage có thể tạo hàng trăm alert, ticket và customer reports. Nếu mỗi alert được tính như một incident, số liệu sẽ phóng đại. Ngược lại, một incident kéo dài nhiều ngày không nên bị gộp thành một event duy nhất nếu policy xác định các failure mới độc lập.

### 2.3. Liên kết thay vì ép gộp

Có thể dùng:
- Parent/child incident.
- Related incident IDs.
- Problem record.
- Change/dependency reference.
- Failure mode tag.
- Causal factor tag.

Giữ nguyên record gốc và tạo liên kết để bảo toàn timeline, severity, customer scope và ownership.

## 3. Chuẩn hóa dữ liệu incident

Tổng hợp chỉ đáng tin khi record có các trường đủ nhất quán. Không cần mọi incident có mọi trường, nhưng phải biết dữ liệu nào thiếu và cách xử lý.

### 3.1. Bộ trường dữ liệu gợi ý

| Nhóm | Trường |
| --- | --- |
| Identity | Incident ID, parent/related IDs, record type, title. |
| Time | Start, detection, declaration, mitigation, recovery, resolution, timezone. |
| Scope | Service, component, region, tenant segment, user journey, dependency. |
| Severity | Severity at declaration, peak severity, changes and rationale. |
| Impact | Availability, latency, data, transaction, security, business/customer impact. |
| Detection | Alert/source, time to detect, monitoring coverage, customer report. |
| Response | IC, roles, mitigation, escalation, handoff, communication. |
| Cause | Trigger, mechanism, causal factors, control gaps, confidence, unknowns. |
| Change | Release, config, infrastructure, vendor/partner, maintenance references. |
| Recovery | Criteria, evidence, partial recovery, follow-up workstreams. |
| Learning | Lessons, action IDs, owners, due dates, verification state. |
| Classification | Taxonomy tags, recurrence family, data sensitivity, record quality. |

### 3.2. Chuẩn hóa tên và taxonomy

Ví dụ:
- Service name dùng canonical identifier.
- Region theo danh mục thống nhất.
- Component có owner.
- Severity dùng cùng policy/version.
- Failure mode chọn từ taxonomy có hướng dẫn.
- Causal factor tách khỏi symptom.
- Root cause confidence ghi riêng.
- Timestamp có timezone và semantics.

Không dựa vào free-text title để tự động kết luận recurrence nếu không có bước kiểm chứng.

### 3.3. Chuẩn hóa thời gian

Phân biệt:
- Event start time.
- First detected time.
- Incident declared time.
- Mitigation effective time.
- Recovery criteria reached.
- Resolved/closed time.

Nếu chỉ có khoảng thời gian ước tính, ghi range và source. Không tạo timestamp chính xác giả.

### 3.4. Ghi dữ liệu thiếu

Các trạng thái có thể gồm:
- Confirmed.
- Estimated.
- Unknown.
- Not collected.
- Not applicable.
- Restricted.

Không biến Unknown thành zero hoặc Not affected. Dữ liệu thiếu có thể là một systemic observability gap cần cải thiện.

## 4. Xây dựng taxonomy để nhóm incident

Taxonomy là bộ phân loại chung giúp so sánh record. Nó cần đủ ổn định để phân tích xu hướng nhưng đủ linh hoạt để phản ánh failure mode mới.

### 4.1. Phân loại theo symptom

Ví dụ:
- Timeout.
- Elevated error rate.
- Latency degradation.
- Queue backlog.
- Data inconsistency.
- Authentication failure.
- Capacity exhaustion.
- Deployment/configuration failure.

Symptom hữu ích cho detection/trend nhưng chưa đủ để suy ra nguyên nhân.

### 4.2. Phân loại theo failure mode/mechanism

Ví dụ:
- Connection pool exhaustion.
- Retry amplification.
- Cache stampede.
- Lock contention.
- Dependency saturation.
- Certificate/config expiry.
- Schema incompatibility.
- Replication lag.
- Partial network partition.
- Bad rollout/rollback.
- Queue poison message.
- Identity/session state mismatch.

Đây thường là lớp hữu ích để nhóm các incident có cơ chế tương tự.

### 4.3. Phân loại theo causal factor/control gap

Ví dụ:
- Missing capacity guardrail.
- Incomplete synthetic coverage.
- Alert threshold không gắn với user journey.
- Rollout không có canary/automatic stop.
- Runbook thiếu stop condition.
- Ownership/escalation không rõ.
- Retry budget không được kiểm soát.
- Data validation/reconciliation thiếu.
- Dependency risk không được theo dõi.

### 4.4. Phân loại theo điều kiện và impact

- Service criticality.
- Customer/tenant segment.
- Region.
- Business process.
- Data class.
- Duration.
- Blast radius.
- Recovery complexity.
- Security/privacy relevance.
- Time-of-day/traffic pattern nếu có ý nghĩa.

### 4.5. Dùng nhiều nhãn thay vì một nhãn duy nhất

Một incident có thể có:
- Symptom: timeout.
- Mechanism: connection pool exhaustion.
- Trigger: dependency latency.
- Contributing factor: retry amplification.
- Control gap: thiếu saturation alert.
- Impact: Checkout Mobile APAC.
- Recovery factor: traffic shift.

Nếu chỉ chọn một category, mất thông tin về quan hệ và cơ hội cải tiến.

### 4.6. Quản lý taxonomy

Mỗi tag cần:
- Tên và định nghĩa.
- Inclusion/exclusion criteria.
- Ví dụ.
- Owner.
- Version/effective date.
- Quy trình thêm/sửa/deprecate.
- Mapping cho tag cũ.

Không tạo quá nhiều tag gần nghĩa khiến người ghi chọn tùy ý. Không đổi nghĩa tag mà không cập nhật lịch sử hoặc mapping.

## 5. Xác định incident family và nhóm theo pattern

Incident family là tập các incident có một đặc điểm chung đủ ý nghĩa để phân tích cùng nhau. Có thể nhóm theo failure mode, dependency, control gap hoặc business journey.

### 5.1. Các chiều grouping

- Cùng failure mode/mechanism.
- Cùng dependency hoặc shared platform.
- Cùng change/release pattern.
- Cùng control gap.
- Cùng service/user journey.
- Cùng operational process.
- Cùng customer impact pattern.
- Cùng environmental condition.

### 5.2. Ví dụ grouping

| Incident | Symptom | Mechanism được xác minh | Systemic factor | Family |
| --- | --- | --- | --- | --- |
| INC-101 | Checkout timeout | Connection pool exhaustion | Retry budget thiếu guardrail | Retry/pool saturation |
| INC-118 | API latency | Connection pool exhaustion | Retry budget thiếu guardrail | Retry/pool saturation |
| INC-132 | Queue delay | Consumer concurrency làm DB saturation | Shared capacity guardrail thiếu | Shared dependency saturation |
| INC-141 | Checkout error | Certificate expired | Expiry ownership/alert gap | Certificate lifecycle |

INC-101 và INC-118 có thể cùng family. INC-132 có thể liên quan tới capacity nhưng cơ chế khác. Không gộp chỉ vì cùng “latency”.

### 5.3. Grouping là giả thuyết cần kiểm chứng

Khi đưa một incident vào family, ghi:
- Tiêu chí match.
- Evidence hỗ trợ.
- Điểm khác biệt.
- Confidence.
- Reviewer.
- Thời điểm phân loại.

Một incident có thể thuộc nhiều family nếu có nhiều causal factors, nhưng tránh đếm lặp khi tính frequency. Định nghĩa metric rõ: unique incidents, family memberships hay causal links.

### 5.4. Không để taxonomy thay thế điều tra

Tag “database” không chứng minh database là root cause. Tag “deployment” không chứng minh deployment gây lỗi. Grouping giúp tìm candidate patterns; investigation mới xác nhận quan hệ.

## 6. Phát hiện recurrence bằng dữ liệu định lượng

Dữ liệu định lượng giúp nhận ra tần suất, xu hướng, duration và mức impact. Nhưng số liệu cần denominator và context.

### 6.1. Các chỉ số cơ bản

- Number of incidents by family.
- Number of unique incidents per service.
- Recurrence count after remediation.
- Time between related incidents.
- Customer-impacting incident count.
- Duration and customer-impact minutes.
- Peak severity and severity distribution.
- Time to detect, mitigate and recover.
- Repeat failure rate by change/dependency.
- Action overdue/reopened rate.

### 6.2. Dùng denominator phù hợp

Số incident tăng có thể do:
- Traffic hoặc user base tăng.
- Telemetry/detection tốt hơn.
- Incident reporting discipline được cải thiện.
- Service portfolio mở rộng.
- Severity/definition thay đổi.
- Thực sự có failure rate tăng.

Nếu traffic tăng gấp đôi và incident count tăng 20%, exposure-adjusted rate có thể giảm. Nếu số tenant tăng, nên xem incident trên tenant-month hoặc customer exposure khi dữ liệu phù hợp.

### 6.3. Ví dụ tỷ lệ theo exposure

Giả sử:
- Quý trước: 8 incident trong 80 triệu request.
- Quý này: 10 incident trong 200 triệu request.

Số incident thô tăng từ 8 lên 10, nhưng số incident trên mỗi 10 triệu request giảm từ 1 xuống 0,5. Điều đó không tự chứng minh rủi ro giảm: severity, impact, customer distribution và detection coverage vẫn cần xem xét.

### 6.4. Phân tích time series

Theo dõi:
- Rolling window.
- Seasonal pattern.
- Change/release windows.
- Peak traffic periods.
- Dependency/vendor events.
- Before/after remediation.
- Service lifecycle changes.

Tránh so sánh hai khoảng thời gian có exposure hoặc taxonomy khác nhau mà không điều chỉnh.

### 6.5. Không cộng các số không tương đương

Không cộng:
- Alert count với incident count.
- Request failures với unique customers.
- Reopened incident với new incident nếu metric không định nghĩa.
- Customer tickets với affected tenants.
- Action items với verified risk reduction.

Mỗi chart phải ghi unit, scope, denominator, time window và definition.

## 7. Phát hiện pattern định tính

Không phải systemic issue nào cũng thể hiện qua tần suất cao. Một near miss nghiêm trọng hoặc một incident có blast radius rất lớn có thể cho thấy control gap cần xử lý ngay.

### 7.1. Nguồn định tính

- Postmortems.
- Decision logs.
- Support/customer themes.
- On-call feedback.
- Runbook gaps.
- Exercise/debrief findings.
- Change review.
- Vendor/partner reports.
- Security/privacy reviews.
- Audit findings.
- Near misses.

### 7.2. Tìm các chủ đề lặp lại

Ví dụ:
- “Không biết ai là owner” xuất hiện ở nhiều incident.
- “Không có dashboard theo tenant” lặp lại.
- “Rollback không an toàn vì schema đã migrate” lặp lại.
- “Không rõ transaction state” xuất hiện ở nhiều workflow.
- “Support nhận guidance muộn” lặp lại.
- “Alert không actionable” xuất hiện trong nhiều team.

Đây là tín hiệu để mở problem record hoặc systemic review.

### 7.3. Phân tích ngôn ngữ cần reviewer

Từ khóa trong postmortem có thể hỗ trợ tìm kiếm, nhưng ngữ cảnh quan trọng. Cụm “database timeout” có thể chỉ là symptom trong một report và causal mechanism trong report khác. Không tự động gắn root cause chỉ bằng text matching.

### 7.4. Near miss và weak signals

Near miss có thể báo hiệu control đang yếu dù chưa tạo incident. Thu thập:
- Guardrail gần chạm ngưỡng.
- Manual intervention tránh được impact.
- Failover không được thử.
- Alert bị bỏ qua do noise.
- Dependency gần hết capacity.
- Credential/certificate sắp hết hạn nhưng chưa có owner.

Tôn trọng reporting culture: không phạt người báo near miss; dùng thông tin để giảm risk.

## 8. Phân tích common-cause và systemic issue

Một systemic issue có thể tạo nhiều incident khác nhau hoặc làm một incident lan rộng hơn. Cần phân biệt common cause với sự trùng hợp.

### 8.1. Common-cause failure

Nhiều thành phần tưởng như độc lập cùng thất bại do phụ thuộc chung:
- Shared identity provider.
- Shared database cluster.
- Shared network/control plane.
- Common configuration library.
- Shared certificate authority.
- Common deployment pipeline.
- Shared observability platform.

Một redundancy design có thể không độc lập nếu các thành phần dự phòng dùng chung failure domain.

### 8.2. Systemic issue thường xuất hiện ở đâu?

- Architecture: shared dependency, coupling, single failure domain.
- Engineering standards: retry, timeout, circuit breaker, schema compatibility.
- Delivery: rollout, rollback, change validation.
- Operations: monitoring, alert routing, runbook, on-call coverage.
- Data: idempotency, reconciliation, backup/restore.
- Governance: ownership, risk acceptance, capacity planning.
- People/process: handoff, training, decision authority, workload.

### 8.3. Xác minh systemic hypothesis

1. Xác định incident family và common factor giả định.
2. Chọn incident đại diện và incident không match.
3. So sánh timeline, mechanism, config và evidence.
4. Xác định shared dependency/control.
5. Kiểm tra causal pathway.
6. Tìm evidence phản bác.
7. Xác định scope ảnh hưởng tiềm tàng ngoài incident đã xảy ra.
8. Ghi confidence và phạm vi cần điều tra tiếp.

### 8.4. Phân biệt common symptom với common cause

Nhiều service có latency tăng trong một đợt traffic spike không nhất thiết có cùng nguyên nhân. Có thể một dependency chung, nhưng cũng có thể mỗi service có bottleneck khác nhau. Cần evidence về dependency và mechanism.

### 8.5. Systemic issue có thể nằm ngoài team incident

Nếu nhiều team dùng chung deployment platform hoặc identity service, remediation cần owner cấp platform hoặc governance. Đừng giao mọi action cho team bị ảnh hưởng nếu họ không có quyền thay đổi control chung.

## 9. Tìm pattern trong thay đổi và dependency

Một số recurrence gắn với release, configuration, vendor hoặc shared dependency.

### 9.1. Change-related analysis

So sánh:
- Incident trước/sau release.
- Change failure rate theo loại thay đổi.
- Rollback frequency.
- Schema/config compatibility.
- Canary coverage.
- Change window và traffic profile.
- Approval/evidence/validation.

Temporal correlation là điểm bắt đầu, không phải bằng chứng nhân quả.

### 9.2. Dependency analysis

Ghi:
- Dependency/service owner.
- Consumer services.
- Criticality.
- Failure modes.
- Shared failure domains.
- Capacity limits.
- Vendor escalation.
- SLO/contract dependencies.
- Fallback behavior.
- Recovery/failback readiness.

Một dependency có thể tạo risk tập trung dù từng incident riêng lẻ có vẻ nhỏ.

### 9.3. Dependency graph

Sơ đồ giúp nhận biết node có nhiều consumer hoặc đường phụ thuộc chung. Nhưng graph cần owner và evidence về runtime dependency; không suy từ kiến trúc tài liệu đã cũ.

```mermaid
flowchart TD
    C1["Checkout"] --> D["Shared Identity / Token Service"]
    C2["Customer Portal"] --> D
    C3["Partner API"] --> D
    D --> K["Shared Key / Certificate Lifecycle"]
    D --> O["Shared Observability and Alerting"]
    K --> R["Expiry / Rotation Process"]
    O --> A["On-call Detection"]
```

Ví dụ này cho thấy một shared service và lifecycle process có thể ảnh hưởng nhiều consumer. Trong hệ thống thật cần xác minh dependency, ownership và failure domains.

## 10. Xác định recurrence có ý nghĩa

Một pattern có ý nghĩa khi có thể thay đổi quyết định hoặc đầu tư. Không phải mọi nhóm nhỏ đều cần một chương trình cải tiến lớn.

### 10.1. Các yếu tố đánh giá

- Frequency.
- Severity/impact.
- Duration.
- Blast radius.
- Customer/business criticality.
- Data/security consequences.
- Trend direction.
- Control effectiveness.
- Exposure/denominator.
- Remediation feasibility.
- Cost of recurrence.
- Confidence in common mechanism.

### 10.2. Tần suất thấp vẫn có thể là risk cao

Một incident hiếm nhưng gây mất dữ liệu hoặc ảnh hưởng toàn bộ authentication có thể ưu tiên cao hơn nhiều lỗi nhỏ lặp lại. Risk prioritization không chỉ là đếm số lần.

### 10.3. Tần suất cao nhưng impact nhỏ vẫn cần xem xét

Một lỗi nhỏ lặp lại có thể tạo:
- Tổng customer effort lớn.
- Support load cao.
- Alert fatigue.
- Manual toil.
- Rủi ro tăng khi traffic lớn.
- Mất niềm tin.

Tổng hợp theo customer-impact minutes, case volume, operational toil hoặc exposure phù hợp.

### 10.4. Không đặt ngưỡng chung cho mọi service

Service criticality, business context, regulatory exposure và risk appetite khác nhau. Dùng risk model của tổ chức, không áp dụng một số incident/tháng làm ngưỡng cứng cho mọi nhóm.

## 11. Ưu tiên systemic issues

Sau khi có candidate patterns, cần xếp thứ tự xử lý theo rủi ro và khả năng tác động.

### 11.1. Risk dimensions

- Likelihood/recurrence probability.
- Impact/severity.
- Exposure.
- Blast radius.
- Detectability.
- Containment/recovery capability.
- Data/security/compliance consequences.
- Common dependency concentration.
- Existing control strength.
- Remediation complexity and risk.

### 11.2. Ma trận ưu tiên tham khảo

| Priority | Tín hiệu | Hướng xử lý |
| --- | --- | --- |
| Critical | Có thể gây mất dữ liệu, security impact, outage diện rộng hoặc recurrence đang tăng nhanh | Escalate ngay, containment/risk reduction và sponsor rõ. |
| High | Nhiều incident cùng failure mode hoặc control gap ảnh hưởng critical service | Tạo systemic problem, owner liên team, milestone và review định kỳ. |
| Medium | Pattern lặp lại với impact giới hạn nhưng tạo toil/customer effort | Đưa vào improvement backlog có owner và target. |
| Low/Monitor | Pattern chưa đủ evidence hoặc impact thấp, control hiện tại vẫn hiệu quả | Thu thập dữ liệu, đặt trigger và review lại. |

Đây là hướng dẫn định tính. Dùng scoring model và escalation policy của tổ chức nếu có.

### 11.3. Tách risk priority khỏi action priority

Một vấn đề có risk cao nhưng giải pháp lớn cần nhiều tháng. Có thể cần:
- Immediate containment.
- Short-term guardrail.
- Long-term architecture change.
- Monitoring/validation.
- Explicit risk acceptance nếu chưa thể sửa.

Không để action phức tạp khiến tổ chức bỏ qua biện pháp giảm rủi ro ngắn hạn.

### 11.4. Đánh giá confidence

Một pattern có impact cao nhưng evidence yếu vẫn cần investigation nhanh. Đừng chờ confidence hoàn hảo nếu downside lớn; hãy ghi uncertainty và chọn hành động reversible/containment phù hợp.

## 12. Từ pattern tới problem record

Một systemic issue nên có một record làm điểm tập trung cho investigation, decisions và remediation xuyên nhiều incident.

### 12.1. Problem record cần gì?

- Problem ID/title.
- Related incident IDs.
- Observed pattern.
- Scope/service/dependency.
- Evidence và confidence.
- Risk statement.
- Causal hypotheses.
- Known controls/gaps.
- Immediate containment.
- Long-term remediation.
- Owner/sponsor.
- Dependencies.
- Due dates/milestones.
- Acceptance/verification criteria.
- Residual risk.
- Review cadence/status.

### 12.2. Ví dụ problem statement

“Trong sáu tháng gần đây, bốn service có incident timeout liên quan tới shared identity dependency. Hai incident làm gián đoạn login ở nhiều tenant. Evidence hiện tại cho thấy certificate rotation và alert ownership là các yếu tố cần điều tra; chưa đủ cơ sở kết luận cả bốn incident có cùng mechanism. Cần xác minh dependency lifecycle, rotation controls và consumer fallback.”

Câu này nêu pattern, impact và uncertainty, không giả định cùng một nguyên nhân.

### 12.3. Liên kết incident với problem

Mỗi incident giữ timeline và impact riêng. Problem record liên kết:
- Incident IDs.
- Common factors.
- Evidence references.
- Actions.
- Residual risks.
- Follow-up outcomes.

Khi có incident mới, đánh giá có thuộc problem family hay không và cập nhật record.

## 13. Thiết kế remediation portfolio

Một systemic issue thường cần nhiều action ở các lớp khác nhau. Không phải một ticket đơn lẻ.

### 13.1. Các lớp remediation

**Immediate containment**
- Giới hạn blast radius.
- Tạm dừng một behavior nguy hiểm.
- Thêm manual check/approval có thời hạn.
- Tăng monitoring hoặc on-call coverage.

**Short-term control**
- Alert/guardrail.
- Retry budget/rate limit.
- Safer rollout.
- Certificate/backup/expiry monitoring.
- Runbook/ownership.

**Long-term engineering**
- Decoupling.
- Bulkhead/isolation.
- Capacity architecture.
- Resilience/failover.
- Data consistency/idempotency.
- Dependency lifecycle automation.

**Organizational**
- Shared standards.
- Platform ownership.
- Review cadence.
- Training/exercises.
- Vendor/partner governance.

### 13.2. Mỗi action phải map tới causal factor

| Causal factor | Action | Expected risk reduction |
| --- | --- | --- |
| Retry amplification | Chuẩn hóa retry budget/backoff và test | Giảm load amplification. |
| Shared dependency single failure domain | Tăng isolation/fallback hoặc giảm coupling | Giảm blast radius. |
| Alert không theo user journey | Thêm synthetic/business-level signal | Giảm time to detect. |
| Rollback thiếu an toàn | Compatibility checks và rollback rehearsal | Giảm change-related recovery risk. |
| Certificate expiry ownership mơ hồ | Inventory, owner, expiry alert và rotation automation | Giảm outage do expiry. |
| Runbook thiếu stop conditions | Bổ sung triggers, owner, rollback và exercise | Giảm thời gian ra quyết định. |

### 13.3. Tránh remediation chỉ xử lý triệu chứng

Restart service có thể khôi phục tạm thời nhưng không xử lý pool exhaustion. Tăng timeout có thể giảm lỗi hiển thị nhưng kéo dài resource occupancy. Tăng capacity có thể che query inefficiency và tạo chi phí. Mỗi action cần nêu causal factor mà nó tác động.

### 13.4. Phân lớp theo thời gian

- 0–24 giờ hoặc theo mức khẩn: containment và stop risk.
- Ngắn hạn: guardrails, alert, runbook, configuration.
- Trung hạn: test, automation, capacity changes.
- Dài hạn: architecture, platform, governance.

Mốc thực tế phải dựa vào risk, authority và khả năng triển khai; không dùng thời gian minh họa làm SLA.

## 14. Quản lý ownership xuyên team

Systemic issue thường vượt ranh giới một team. Cần phân biệt người chịu trách nhiệm cuối với các team thực hiện từng action.

### 14.1. Vai trò

- **Problem Owner:** chịu trách nhiệm tiến độ và chất lượng xử lý problem.
- **Executive/Service Sponsor:** cấp authority, ưu tiên và nguồn lực.
- **Technical Owner:** thiết kế giải pháp và xác minh kỹ thuật.
- **Service Owners:** đánh giá impact trên từng service.
- **Platform/Dependency Owner:** xử lý control chung.
- **Risk/Security/Data Owner:** review risk chuyên môn.
- **Action Owner:** thực hiện một action cụ thể.
- **Verifier:** xác minh acceptance criteria độc lập khi cần.
- **Postmortem/Problem Review Board:** xem xét priority và residual risk.

### 14.2. RACI tham khảo

R = thực hiện; A = chịu trách nhiệm cuối; C = tham vấn; I = được thông báo.

| Hoạt động | Problem Owner | Service/Platform Owner | Risk/Security/Data | Sponsor | Action Owner | Verifier |
| --- | --- | --- | --- | --- | --- | --- |
| Xác nhận pattern | A/R | R | C | I | I | C |
| Đánh giá risk | R | C | A/C theo domain | I | I | C |
| Chọn strategy | R | R | C | A khi vượt authority | C | I |
| Thực hiện action | A | C | C | I | R | I |
| Verify action | C | C | C | I | I | A/R |
| Chấp nhận residual risk | R | C | C | A theo policy | I | I |
| Đóng problem | R | C | C | A theo governance | I | C |

Mỗi hoạt động thực tế cần một A rõ. RACI không thay authority matrix hoặc change policy.

### 14.3. Khi team không có quyền sửa systemic control

Escalate tới platform/service sponsor, architecture governance hoặc risk owner. Không giao action cho team consumer nếu họ không kiểm soát shared dependency.

### 14.4. Tránh action ownership tập thể

“Platform team” không đủ cụ thể nếu không có named owner/role, due date và acceptance criteria. Một action có thể có nhiều contributor nhưng cần một accountable owner.

## 15. Acceptance criteria và xác minh hiệu quả

Action “Done” chưa chứng minh recurrence risk đã giảm. Cần kiểm tra control thực sự hoạt động trong điều kiện liên quan.

### 15.1. Các trạng thái action

- Proposed.
- Approved.
- Planned.
- In progress.
- Implemented.
- Verified.
- Deferred.
- Risk accepted.
- Cancelled.

Không gộp Implemented và Verified.

### 15.2. Acceptance criteria tốt

Ví dụ action: “Thêm alert theo Checkout end-to-end success.”

Acceptance criteria:
- Signal bao phủ các client/region trong scope.
- Alert có owner và routing.
- Threshold/window được review theo SLO.
- Exercise xác nhận alert phát khi synthetic failure xảy ra.
- False positive/noise được đánh giá.
- Runbook liên kết và được kiểm tra.
- Service owner ký xác nhận.

### 15.3. Xác minh sau triển khai

Dùng:
- Test/chaos/game day có kiểm soát.
- Synthetic failure.
- Load/capacity test.
- Rollback rehearsal.
- Runbook exercise.
- Alert delivery test.
- Production metrics theo exposure.
- Review incident mới sau khi action được triển khai.

Không cố tình gây outage production chỉ để chứng minh action nếu có môi trường hoặc cách thử an toàn hơn.

### 15.4. Đánh giá hiệu quả theo thời gian

Một action có thể pass test ban đầu nhưng không giữ hiệu quả khi traffic, architecture hoặc dependency thay đổi. Đặt review date và trigger để kiểm tra lại.

## 16. Đo hiệu quả systemic improvement

Đừng chỉ báo cáo số action đóng. Cần theo dõi cả risk outcome.

### 16.1. Leading indicators

- Coverage của synthetic/critical journey.
- Tỷ lệ service áp dụng retry budget.
- Tỷ lệ dependency có owner và expiry inventory.
- Tỷ lệ critical runbook có stop/rollback criteria.
- Alert routing/ACK success.
- Canary/rollback rehearsal coverage.
- Capacity headroom và dependency mapping.
- Action verification coverage.

### 16.2. Lagging indicators

- Recurrence rate theo failure family.
- Customer-impacting incident frequency.
- Duration/impact minutes.
- Severity distribution.
- Repeat incidents sau remediation.
- Time to detect/mitigate/recover.
- Data reconciliation/duplicate rate.
- Support case volume do cùng failure mode.

### 16.3. Đo theo exposure

Khi có thể, tính:
- Incidents per million requests.
- Incidents per tenant-month.
- Customer-impact minutes per active customer.
- Change-related incidents per deployment.
- Failure rate per dependency call.
- Recurrence per service operating month.

Nêu rõ denominator, cohort, time window và missing data. Không so sánh metric có definition khác nhau.

### 16.4. Kiểm tra side effects

Remediation có thể:
- Tăng latency.
- Tăng cost.
- Giảm feature availability.
- Tạo alert noise.
- Chuyển tải sang dependency khác.
- Tạo manual toil.
- Làm một nhóm customer bị thiệt hơn.

Đo cả risk reduction và unintended consequences.

## 17. Tránh kết luận sai từ dữ liệu recurrence

### 17.1. Reporting bias

Một team ghi incident đầy đủ hơn có thể có số incident cao hơn. Điều này không có nghĩa service kém tin cậy hơn.

### 17.2. Detection bias

Sau khi thêm monitoring, incident count có thể tăng vì phát hiện được nhiều event nhỏ trước đây không được ghi nhận.

### 17.3. Severity drift

Severity definition hoặc cách áp dụng thay đổi làm trend không so sánh trực tiếp được. Ghi version của policy và chuẩn hóa khi phân tích lịch sử.

### 17.4. Survivorship bias

Chỉ phân tích incident đã tạo ticket có thể bỏ qua near misses hoặc failure được workaround trước khi escalate. Thu thập thêm weak signals nếu muốn hiểu risk.

### 17.5. Small sample size

Hai incident giống nhau chưa đủ để kết luận một pattern phổ biến. Tuy nhiên, nếu impact tiềm tàng rất lớn, vẫn có thể cần action phòng ngừa. Ghi confidence và rationale.

### 17.6. Correlation vs causation

Nhiều incident xảy ra sau một loại release không chứng minh release là nguyên nhân. Kiểm tra change diff, mechanism, comparison group và alternative explanations.

### 17.7. Simpson's paradox và aggregate masking

Tỷ lệ tổng thể có thể cải thiện trong khi một segment quan trọng xấu đi do mix traffic thay đổi. Phân tích theo service, region, tenant tier và workload khi có ý nghĩa.

## 18. Review cadence và governance

Systemic improvement cần một nhịp review ổn định để pattern không biến mất sau khi incident nóng kết thúc.

### 18.1. Các loại review

- **Per-incident review:** sau mỗi major incident, cập nhật tags/factors/actions.
- **Periodic trend review:** xem recurrence theo family/service/dependency.
- **Problem review:** theo dõi systemic problem và remediation portfolio.
- **Risk review:** xem residual risk, overdue actions và accepted risk.
- **Exercise/debrief review:** thêm near misses và control performance.
- **Leadership review:** quyết định nguồn lực và cross-team priority.

### 18.2. Agenda review gợi ý

1. Incident/near-miss mới.
2. Family có recurrence tăng.
3. Exposure-adjusted trend.
4. Common dependencies/control gaps.
5. High-risk systemic problems.
6. Actions overdue hoặc chưa verified.
7. Residual risk/exception.
8. Side effects của remediation.
9. Decisions cần sponsor.
10. Lessons cần cập nhật runbook/training.

### 18.3. Khi nào cần mở systemic problem?

- Nhiều incident cùng causal factor.
- Một incident có blast radius hoặc risk rất lớn.
- Một control gap tồn tại trên nhiều service.
- Một dependency tạo common-cause risk.
- Một action từ incident cũ không hiệu quả.
- Near miss cho thấy barrier có thể thất bại.
- Một vấn đề lặp lại dù đã có workaround.

Không cần chờ một con số incident cố định nếu risk cao.

### 18.4. Khi nào có thể đóng problem?

- Root/systemic factors đã được xử lý trong scope.
- Actions đạt acceptance criteria và được verify.
- Metrics/monitoring có thể phát hiện recurrence.
- Residual risk được chấp nhận đúng authority.
- Service owners nhận handoff và runbook đã cập nhật.
- Có kế hoạch theo dõi sau đóng.
- Không còn action critical thiếu owner.

Đóng problem không có nghĩa risk bằng zero. Ghi residual risk và trigger reopen.

## 19. Cập nhật knowledge, runbook và tiêu chuẩn dùng chung

Một pattern chỉ thực sự được xử lý khi lessons đi vào cách tổ chức thiết kế và vận hành.

### 19.1. Các tài sản cần xem xét

- Runbook và playbook.
- Service standards.
- Architecture reference.
- Alert catalog.
- SLO/SLI definitions.
- Retry/timeout/circuit-breaker standards.
- Capacity model.
- Change/rollback procedure.
- Dependency inventory.
- Certificate/secret lifecycle.
- Data recovery/reconciliation.
- Training và incident exercises.

### 19.2. Tránh tài liệu hóa mà không kiểm chứng

Sau khi cập nhật runbook:
- Có owner.
- Có version/effective date.
- Có reviewer.
- Có exercise hoặc tabletop.
- Người trực có quyền truy cập.
- Link trong alert/on-call tool hoạt động.
- Nội dung có stop/rollback/escalation criteria.

### 19.3. Chia sẻ lessons across teams

Dùng pattern review hoặc engineering forum để chia sẻ:
- Failure mode.
- Điều kiện góp phần.
- Evidence.
- Control gap.
- Remediation.
- Các service có exposure tương tự.
- Cách áp dụng và giới hạn.

Không chia sẻ customer-confidential hoặc security-sensitive details vượt quyền.

## 20. Mẫu systemic problem register

```yaml
problem_id: PRB-2026-014
title: "Retry amplification and shared connection pool saturation"
state: IN_PROGRESS
priority: HIGH
scope:
  services:
    - checkout
    - customer-api
  dependencies:
    - shared-identity
  regions:
    - APAC
related_incidents:
  - INC-101
  - INC-118
  - INC-146
observed_pattern:
  symptom: "Elevated timeout and latency"
  mechanism: "Connection pool saturation"
  contributing_factors:
    - "Retry amplification"
    - "Limited shared pool headroom"
  control_gaps:
    - "No consistent retry budget"
    - "Incomplete journey-level alert coverage"
confidence: "SUPPORTED_WITH_OPEN_QUESTIONS"
risk:
  customer_impact: "Critical user journeys may degrade together"
  residual_risk: "Some consumers have not completed adoption"
owners:
  problem_owner: "<named-role>"
  sponsor: "<service-sponsor>"
  technical_owner: "<platform-owner>"
actions:
  - id: ACT-01
    action: "Define shared retry budget standard"
    owner: "<platform-owner>"
    due_date: "<date>"
    acceptance_criteria: "Standard adopted and tested by in-scope services"
    state: PLANNED
  - id: ACT-02
    action: "Add pool saturation and journey alerts"
    owner: "<observability-owner>"
    due_date: "<date>"
    acceptance_criteria: "Exercise confirms actionable alert delivery"
    state: IN_PROGRESS
review:
  next_review_at: "<date>"
  residual_risk_owner: "<risk-owner>"
```

Mẫu giả định để học. Không dùng incident ID, owner, priority hoặc state mẫu làm dữ liệu thực.

## 21. Mẫu recurrence analysis worksheet

```yaml
recurrence_review:
  review_id: "<review-id>"
  period: "<start/end>"
  taxonomy_version: "<version>"
  denominator: "<requests/tenant-month/deployments>"
  incident_family:
    id: "<family-id>"
    definition: "<inclusion/exclusion criteria>"
    incidents:
      - id: "<incident-id>"
        type: "NEW"
        service: "<service>"
        symptom: "<symptom>"
        mechanism: "<verified-or-unknown>"
        causal_factors:
          - "<factor>"
        impact: "<scope and magnitude>"
        confidence: "MEDIUM"
  pattern_assessment:
    recurrence_count: 0
    exposure_adjusted_rate: "NOT_CALCULATED"
    trend: "UNKNOWN"
    common_cause_hypothesis: "<hypothesis>"
    evidence:
      - "<source-reference>"
    counter_evidence:
      - "<source-reference>"
    limitations:
      - "<missing-data or bias>"
  decision:
    priority: "REVIEW_REQUIRED"
    next_action: "<investigation or remediation>"
    owner: "<role>"
    next_review: "<date>"
```

Worksheet phải giữ definition và denominator. Không điền zero khi chưa tính hoặc thiếu dữ liệu.

## 22. Tình huống xuyên suốt: timeout lặp lại trên nhiều service

Tình huống **mô phỏng**: Trong một quý, Checkout, Customer API và Partner API đều có incident timeout. Một số incident có shared identity dependency chậm; một số khác do query riêng của từng service. Các report ban đầu đều gắn tag “database/latency”.

### 22.1. Chuẩn hóa và grouping

Sau khi review:
- INC-101: Checkout timeout do shared identity connection pool.
- INC-118: Customer API timeout cùng dependency/failure mode.
- INC-127: Partner API timeout do query lock riêng.
- INC-146: Checkout timeout sau retry amplification.

INC-101, INC-118 và có thể INC-146 thuộc một family sau khi xác minh. INC-127 không được gộp chỉ vì cùng symptom.

### 22.2. Systemic hypothesis

“Shared identity dependency có thể là điểm tập trung risk cho một số critical journeys; retry behavior và alert coverage làm tăng impact.”

Evidence cần:
- Runtime dependency traces.
- Connection pool telemetry.
- Retry metrics.
- Service/tenant scope.
- Incident timelines.
- Comparison với consumer không bị ảnh hưởng.

### 22.3. Portfolio cải tiến

- Retry budget/standard chung.
- Pool saturation guardrail.
- End-to-end alert theo consumer journey.
- Dependency inventory và owner.
- Capacity/failover exercise.
- Runbook cho partial dependency failure.
- Adoption tracking theo service.

### 22.4. Kiểm tra hiệu quả

Theo dõi recurrence rate theo exposure, journey success, dependency saturation, time to detect và action adoption. Không chỉ báo cáo số action đã đóng.

## 23. Tình huống đối trọng: số incident tăng sau khi monitoring tốt hơn

Một team triển khai synthetic tests và alert mới. Incident record tăng gấp đôi trong tháng tiếp theo, nhưng nhiều record là partial failure trước đây không được phát hiện.

### 23.1. Phân tích đúng

- Tách newly detected events khỏi newly introduced failures.
- So sánh detection coverage trước/sau.
- Xem customer impact và severity.
- Kiểm tra event deduplication.
- Tính rate theo exposure.
- Xem incident family và false positives.

### 23.2. Kết luận

Incident count tăng có thể phản ánh visibility tốt hơn. Không kết luận reliability giảm chỉ từ count. Đồng thời, không tự kết luận reliability đã cải thiện: cần xem actual customer impact, failure rate và control effectiveness.

## 24. Tình huống đối trọng: một incident hiếm nhưng systemic risk rất cao

Một lần certificate expiry làm gián đoạn authentication trên nhiều service. Đây là lần đầu ghi nhận incident, nhưng inventory cho thấy nhiều certificate khác có lifecycle/ownership tương tự.

### 24.1. Vì sao cần xử lý systemic issue ngay?

- Shared lifecycle process.
- Nhiều certificate có cùng blind spot.
- Failure có thể tái diễn ở nhiều thời điểm.
- Authentication là critical dependency.
- Impact tiềm tàng rộng hơn incident đã xảy ra.

### 24.2. Hành động

- Inventory certificate/owner/expiry.
- Kiểm tra rotation automation.
- Alert theo expiry và renewal status.
- Test renewal/rollback.
- Xác định exception và residual risk.
- Review toàn bộ service phụ thuộc.
- Đưa vào problem register và governance review.

Không cần đợi nhiều incident lặp lại mới xử lý một control gap có blast radius lớn.

## 25. Tình huống đối trọng: remediation hoàn tất nhưng recurrence vẫn xảy ra

Một action “tăng database capacity” đã được đánh dấu Done. Hai tháng sau incident tương tự xuất hiện.

### 25.1. Các khả năng

- Action chỉ xử lý symptom.
- Workload tăng vượt capacity mới.
- Bottleneck thực nằm ở lock/query/retry.
- Chỉ một service áp dụng action.
- Acceptance criteria không kiểm tra failure mode.
- Monitoring không xác nhận hiệu quả.
- Incident mới có mechanism khác nhưng cùng symptom.

### 25.2. Cách xử lý

1. Liên kết incident mới với problem/action cũ.
2. Xác minh action đã triển khai và scope adoption.
3. Kiểm tra mechanism có giống nhau không.
4. Review acceptance criteria và verification evidence.
5. Đánh giá side effects và exposure.
6. Reopen problem hoặc tạo problem mới theo policy.
7. Cập nhật owner/sponsor và strategy.
8. Ghi bài học về chất lượng remediation.

Không đổ lỗi cho action owner nếu hệ thống review/acceptance đã không kiểm tra đúng outcome.

## 26. Những phản mẫu thường gặp

| Phản mẫu | Rủi ro | Cách làm tốt hơn |
| --- | --- | --- |
| Nhóm theo title/symptom duy nhất | Gộp các cause khác nhau | Dùng mechanism, causal factors và evidence. |
| Đếm alert thành incident | Phóng đại recurrence | Deduplicate và giữ source links. |
| Gộp reopen với recurrence | Sai MTTR/frequency | Phân biệt lifecycle và event mới. |
| Dùng incident count không denominator | Bỏ qua exposure/detection change | Rate theo request, tenant, deployment hoặc exposure. |
| Xem tag là root cause | Nhãn phân loại bị coi như kết luận | Xác minh mechanism và causal link. |
| Chỉ xem incident lớn | Bỏ weak signals/near misses | Thu thập near miss và control warnings. |
| Chỉ ưu tiên incident nhiều lần | Bỏ qua low-frequency/high-impact risk | Risk-based prioritization. |
| Action “cải thiện monitoring” chung chung | Không thể nghiệm thu | Nêu signal, owner, routing, test và criteria. |
| Đóng action khi code merge | Chưa xác minh control | Tách Implemented và Verified. |
| Giao systemic issue cho team consumer | Team không có quyền sửa dependency | Owner/sponsor ở cấp platform. |
| Chỉ sửa một service | Shared risk vẫn còn ở service khác | Adoption tracking theo toàn bộ scope. |
| Không đo side effects | Risk chuyển sang component khác | Đo end-to-end và dependency impact. |
| Tạo quá nhiều taxonomy tags | Phân loại không nhất quán | Taxonomy có owner/version/criteria. |
| Ép mọi incident vào một family | Mất khác biệt quan trọng | Cho phép related/uncertain classification. |
| Đổ lỗi cho team có nhiều incident | Làm giảm reporting culture | Điều chỉnh theo exposure, criticality và detection. |

## 27. Checklist tổng hợp sự cố lặp lại

**Dữ liệu đầu vào:**

- [ ] Incident record có ID, scope, timestamps và severity.
- [ ] Reopened, duplicate, related và new incident được phân biệt.
- [ ] Taxonomy có definition/version.
- [ ] Fact/hypothesis/unknown được tách.
- [ ] Data gaps và sensitivity được ghi.

**Grouping và analysis:**

- [ ] Grouping dựa trên mechanism/failure mode hoặc systemic factor.
- [ ] Symptom không bị coi là root cause.
- [ ] Có evidence hỗ trợ và phản bác.
- [ ] Dependency/shared failure domain được kiểm tra.
- [ ] Near misses và qualitative themes được xem xét.
- [ ] Trend có denominator và time window.
- [ ] Reporting/detection/severity drift được xem xét.
- [ ] Risk và confidence được nêu riêng.

**Prioritization và remediation:**

- [ ] Problem record có owner/sponsor.
- [ ] Priority dựa trên likelihood/impact/exposure/blast radius.
- [ ] Có immediate containment và long-term actions nếu cần.
- [ ] Mỗi action map tới causal factor/control gap.
- [ ] Owner, due date, dependency và acceptance criteria rõ.
- [ ] Implemented và Verified được phân biệt.
- [ ] Residual risk có authority chấp nhận.

**Governance và verification:**

- [ ] Review cadence được thiết lập.
- [ ] Metrics leading/lagging được theo dõi.
- [ ] Denominator/definition nhất quán.
- [ ] Side effects được kiểm tra.
- [ ] Runbook/standards/training được cập nhật.
- [ ] Adoption được xác minh trên toàn scope.
- [ ] Incident mới có trigger reopen/review.
- [ ] Lessons được chia sẻ đúng audience.

## 28. Bài tập thực hành và gợi ý đáp án

### Bài tập A — Phân biệt recurrence và reopen

Một incident được đánh dấu Resolved. Sau 20 phút, cùng impact xuất hiện lại do mitigation không ổn định. Một tuần sau, một deployment mới gây cùng failure mode.

**Yêu cầu:** Phân loại hai lần phát sinh.

*Gợi ý đáp án:* Lần đầu có thể là reopen/continuation theo policy vì cùng incident window và mitigation chưa ổn định; lần sau là incident mới có liên quan/recurrence nếu lifecycle độc lập. Ghi rõ policy và liên kết records.

### Bài tập B — Grouping theo mechanism

Năm incident có symptom latency. Hai incident do connection pool exhaustion, một do DNS, một do query lock và một chưa rõ.

**Yêu cầu:** Tạo family.

*Gợi ý đáp án:* Nhóm hai incident connection pool; DNS và query lock thành family riêng nếu có evidence; incident unknown giữ provisional/uncategorized và investigation owner. Không gộp cả năm.

### Bài tập C — Denominator

Incident count tăng từ 6 lên 9, nhưng traffic tăng gấp đôi và monitoring coverage tăng.

**Yêu cầu:** Nêu dữ liệu cần trước khi kết luận reliability giảm.

*Gợi ý đáp án:* Request/tenant exposure, incident definition, detection coverage, severity/impact, unique event count, time window và family distribution. Tính rate phù hợp, so sánh segment và customer impact.

### Bài tập D — Common-cause hypothesis

Checkout và Customer API cùng timeout khi identity dependency chậm.

**Yêu cầu:** Liệt kê evidence để xác minh shared cause.

*Gợi ý đáp án:* Runtime traces, dependency metrics, connection pool, timeline, consumer configuration, comparison với unaffected services, retry behavior và change records. Không chỉ dựa vào cùng thời điểm.

### Bài tập E — Near miss

Certificate sắp hết hạn được phát hiện trong manual review; chưa có outage. Nhiều certificate khác không có owner rõ.

**Yêu cầu:** Có nên tạo systemic problem không?

*Gợi ý đáp án:* Có thể, vì common lifecycle control gap và blast radius tiềm tàng. Inventory, owner, expiry monitoring, rotation automation, test và residual risk review.

### Bài tập F — Action không hiệu quả

Một action tăng capacity đã Verified, nhưng recurrence vẫn xảy ra do retry amplification.

**Yêu cầu:** Xử lý problem record.

*Gợi ý đáp án:* Giữ action capacity trong history; xác minh mechanism mới/cùng mechanism; thêm retry control action; review risk/portfolio và acceptance criteria; không xóa action cũ hoặc quy lỗi cá nhân.

### Bài tập G — Prioritization

Pattern A có 10 incident nhỏ/tháng; Pattern B có một incident có khả năng gây data corruption trên shared service.

**Yêu cầu:** So sánh priority.

*Gợi ý đáp án:* Không ưu tiên chỉ theo count. Pattern B có thể critical/high do impact, blast radius và data risk; Pattern A vẫn cần xử lý theo cumulative toil/customer effort. Dùng risk model và authority.

### Bài tập H — Systemic remediation portfolio

Một retry/pool saturation family xuất hiện ở ba service.

**Yêu cầu:** Tạo tối thiểu bốn actions thuộc các lớp khác nhau.

*Gợi ý đáp án:* Shared retry standard; pool saturation alert; load/chaos exercise; runbook stop condition; platform owner/sponsor; adoption tracking theo service. Mỗi action có owner, due date, acceptance criteria và verifier.

### Bài tập I — Diễn tập recurrence review

Chia nhóm thành Problem Owner, SRE, Service Owners, Platform/Dependency Owner, Support, Data/Security Reviewer, Sponsor và Scribe. Người hướng dẫn cung cấp:

1. Ba incident Checkout timeout với severity khác nhau.
2. Hai incident Customer API timeout cùng thời điểm.
3. Một record là duplicate alert.
4. Một incident cũ được reopen.
5. Monitoring mới làm số incident tăng.
6. Một near miss certificate expiry.
7. Postmortem gắn tag “database” nhưng evidence chỉ ra retry amplification.
8. Action tăng capacity đã Done nhưng recurrence vẫn xảy ra.
9. Một shared dependency chưa có owner.
10. Một incident low-frequency có data integrity risk cao.
11. Hai service dùng taxonomy version khác nhau.
12. Sponsor yêu cầu ưu tiên remediation trong quý.

Nhóm phải:
- Chuẩn hóa record và phân biệt event types.
- Xây taxonomy/grouping.
- Tính trend với denominator.
- Xác minh common-cause hypotheses.
- Xếp priority theo risk.
- Tạo problem record và remediation portfolio.
- Gán ownership/sponsor và acceptance criteria.
- Chọn leading/lagging indicators.
- Thiết lập review cadence và reopen triggers.

**Tiêu chí đánh giá:** Không gộp theo symptom; không đếm trùng; trend có denominator; systemic hypothesis có evidence; risk priority hợp lý; action có owner/criteria; effectiveness được verify; residual risk minh bạch.

## 29. Câu hỏi ôn tập

1. Vì sao cần tổng hợp incident thay vì chỉ xử lý từng record?
2. Recurring incident khác reopened incident và related incident thế nào?
3. Vì sao alert count không đồng nghĩa incident count?
4. Những trường nào cần chuẩn hóa để so sánh incident?
5. Symptom, mechanism, trigger, contributing factor và control gap khác nhau thế nào?
6. Vì sao taxonomy cần definition, owner và version?
7. Làm thế nào nhóm incident theo failure mode mà không gộp sai?
8. Incident family khác problem record thế nào?
9. Vì sao cần denominator khi phân tích recurrence?
10. Detection/reporting bias có thể làm incident trend sai ra sao?
11. Near miss đóng góp gì cho systemic analysis?
12. Common-cause failure là gì?
13. Làm thế nào kiểm tra shared dependency risk?
14. Vì sao incident ít nhưng impact lớn vẫn có thể ưu tiên cao?
15. Risk priority khác action priority thế nào?
16. Một problem record cần những trường nào?
17. Remediation portfolio gồm những lớp hành động nào?
18. Làm sao tránh action “cải thiện monitoring” quá chung?
19. Implemented khác Verified thế nào?
20. Leading indicators và lagging indicators khác nhau ra sao?
21. Làm thế nào phát hiện remediation có side effects?
22. Review cadence cần những loại review nào?
23. Khi nào nên mở hoặc đóng systemic problem?
24. Postmortem không đổ lỗi cần tránh các hành vi nào khi tổng hợp recurrence?
25. Làm sao chứng minh systemic risk đã giảm thay vì chỉ đếm action đã đóng?

**Kết quả mong đợi:** Người học có thể **tổng hợp sự cố lặp lại để xử lý vấn đề mang tính hệ thống** bằng cách chuẩn hóa record, phân biệt recurrence/reopen/related events, nhóm theo failure mode và causal factors, phân tích trend có denominator, xác minh common-cause hypotheses và ưu tiên theo risk. Các pattern được chuyển thành problem record và remediation portfolio có owner, sponsor, acceptance criteria, verification và residual-risk governance. Tổ chức theo dõi cả leading/lagging indicators, cập nhật runbook/standards và xác minh risk reduction trên toàn bộ service scope, thay vì chỉ đóng từng incident riêng lẻ.
