# Tránh dùng chỉ số để khuyến khích đóng sớm hoặc che giấu sự cố

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Giải thích vì sao chỉ số vận hành có thể tạo ra hành vi ngoài ý muốn khi được dùng làm mục tiêu thưởng/phạt hoặc so sánh đội nhóm.
2. Nhận biết các kiểu metric gaming trong incident management như đóng incident sớm, hạ severity, trì hoãn declaration, không ghi nhận near miss, chia/gộp record hoặc chọn denominator có lợi.
3. Phân biệt metric dùng để học và ra quyết định với target dùng để đánh giá hiệu suất; hiểu giới hạn khi biến một con số thành mục tiêu cứng.
4. Thiết kế định nghĩa metric rõ ràng gồm purpose, formula, unit, population, denominator, time window, event semantics, exclusions, owner và data source.
5. Dùng scorecard cân bằng giữa tốc độ, chất lượng phục hồi, customer impact, an toàn, độ tin cậy dữ liệu và năng lực học tập.
6. Thiết kế MTTA, time to declare, time to mitigate, time to recover, MTTR và recurrence metrics mà không khuyến khích trì hoãn hoặc đóng sớm.
7. Thiết lập closure criteria dựa trên recovery evidence, phân biệt Resolved, Monitoring, Mitigated, Reopened và Follow-up.
8. Theo dõi severity, incident declaration, near miss và customer impact để phát hiện hành vi under-reporting hoặc severity drift.
9. Dùng denominator và phân đoạn phù hợp để tránh so sánh sai giữa service, region, team, workload và customer cohorts.
10. Phát hiện Goodhart-style effects, survivorship bias, reporting bias, detection bias và Simpson's paradox trong dashboard.
11. Xây dựng governance, review và incentive design khuyến khích báo cáo trung thực, escalation sớm và postmortem không đổ lỗi.
12. Kiểm tra metric bằng audit mẫu, customer outcome, qualitative review và chỉ số cân bằng thay vì chỉ nhìn một KPI.
13. Chuyển metric thành quyết định cải tiến có owner, action, acceptance criteria và theo dõi side effects.
14. Truyền thông kết quả đo lường minh bạch, nêu giới hạn dữ liệu và tránh dùng thứ hạng đơn giản để quy kết cá nhân/nhóm.

Bài thuộc chương **Đo lường vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục; đồng thời phát triển truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào **tránh dùng chỉ số để khuyến khích đóng sớm hoặc che giấu sự cố**, nhằm bảo đảm số liệu hỗ trợ học tập, quyết định và giảm tác động thực tế.

> **Nguyên tắc:** Đo lường để hiểu và cải thiện hệ thống. Không thưởng cho việc làm đẹp dashboard, không phạt người báo cáo trung thực và không để một con số thay thế judgment. Tốc độ chỉ có ý nghĩa khi service được phục hồi an toàn và người dùng thực sự nhận được kết quả đúng.

Các metric, ngưỡng, service, severity, team, thời gian và ví dụ trong bài là **giả định phục vụ đào tạo**. Không xem chúng là SLA, policy, compensation rule hoặc performance target mặc định. Tổ chức cần định nghĩa metric theo incident policy, SLO, customer commitments, data governance và risk appetite của mình.

---

## 1. Vì sao metric có thể tạo ra hành vi ngoài ý muốn?

Chỉ số giúp biến hoạt động vận hành thành thông tin có thể quan sát. Nhưng khi một metric được gắn với thưởng, phạt, ranking hoặc áp lực báo cáo, con người có thể tối ưu con số thay vì kết quả mà metric đại diện.

Ví dụ:
- Đặt mục tiêu MTTR thấp có thể khiến incident được đánh dấu Resolved trước khi user journey ổn định.
- Đếm số incident theo severity có thể khiến team ngại declare incident hoặc hạ severity.
- Đo số postmortem hoàn tất có thể khuyến khích viết nhanh và đóng action hình thức.
- Đo số alert giảm có thể khuyến khích tắt alert thay vì giảm noise bằng cách cải thiện signal.
- Đo số incident giảm có thể làm người ta tránh ghi nhận near miss hoặc customer report.
- So sánh team bằng incident count có thể phạt team có monitoring tốt hơn và báo cáo trung thực hơn.

### 1.1. Goodhart-style effect

Khi một chỉ số trở thành mục tiêu cứng, nó có thể mất giá trị đại diện. Ví dụ, MTTR ban đầu giúp theo dõi thời gian phục hồi. Khi MTTR trở thành chỉ tiêu cá nhân với hậu quả thưởng/phạt, người thực hiện có thể thay đổi cách định nghĩa start/end, chuyển incident sang trạng thái khác hoặc đóng record trước khi recovery được xác nhận.

Metric vẫn có thể hữu ích, nhưng phải được dùng cùng context, guardrails và kiểm tra hành vi.

### 1.2. Metric không phải thực tại

MTTR không phải toàn bộ chất lượng response. Incident count không phải toàn bộ reliability. Alert count không phải toàn bộ detection quality. Số action đóng không phải mức giảm risk.

Mỗi metric là một phép đo có:
- Phạm vi.
- Định nghĩa.
- Nguồn dữ liệu.
- Giả định.
- Sai số.
- Blind spots.
- Hành vi mà nó có thể khuyến khích.

### 1.3. Đo hành vi hệ thống, không gán nhãn con người

Nếu một nhóm có MTTR cao, câu hỏi nên là:
- Incident của nhóm có severity/complexity khác không?
- Dependency có owner ngoài nhóm không?
- Recovery có yêu cầu reconciliation hoặc customer confirmation không?
- Alert có phát hiện đúng lúc?
- Có đủ quyền và nguồn lực?
- Cách tính MTTR có nhất quán?

Không kết luận rằng nhóm làm việc kém chỉ từ một metric tổng hợp.

## 2. Những hành vi metric gaming trong incident management

Metric gaming có thể xảy ra có chủ ý hoặc do người làm việc thích nghi với áp lực chỉ tiêu. Cần nhìn vào hệ thống khuyến khích và quy trình, không mặc định động cơ xấu.

### 2.1. Đóng incident sớm

- Chuyển sang Resolved khi chỉ mới giảm alert.
- Đóng record khi mitigation đã triển khai nhưng chưa kiểm tra end-to-end.
- Đóng khi một region khỏe nhưng segment khác còn lỗi.
- Dừng theo dõi transaction reconciliation.
- Chuyển phần việc còn lại sang ticket khác để dừng đồng hồ.

### 2.2. Hạ severity hoặc tránh declare

- Chọn severity thấp hơn để tránh escalation.
- Ghi là service request dù customer impact rộng.
- Chờ đủ dữ liệu mới declare dù policy yêu cầu declare sớm.
- Không liên kết các ticket/alerts cùng một incident.
- Chỉ ghi incident sau khi impact đã qua.

### 2.3. Che giấu hoặc giảm số incident

- Không ghi near miss.
- Gộp nhiều incident độc lập thành một record dài.
- Tách một incident thành nhiều record để phân tán ownership hoặc ngược lại.
- Gắn nhãn “expected behavior” cho failure lặp lại.
- Không đưa customer reports vào incident evidence.

### 2.4. Làm đẹp thời gian và kết quả

- Thay start time bằng lúc incident được declare thay vì lúc impact bắt đầu.
- Dùng thời điểm mitigation bắt đầu làm recovery time.
- Loại incident dài khỏi báo cáo mà không nêu lý do.
- Chỉ báo cáo mean, bỏ median/percentiles và outliers.
- Dùng một cohort có workload nhẹ để báo cáo hiệu quả.

### 2.5. Tối ưu chỉ số phụ thay vì outcome

- Tắt alert để giảm alert count.
- Tăng timeout để giảm số lỗi được ghi nhận nhưng kéo dài request và giữ tài nguyên.
- Rate limit customer để giảm error rate nội bộ.
- Chuyển traffic lỗi sang dependency khác mà không đo downstream impact.
- Tăng số task đóng nhưng không xác minh control.

### 2.6. Dấu hiệu cảnh báo

- Metric cải thiện đột ngột nhưng customer complaints không giảm.
- Severity distribution thay đổi bất thường.
- Incident count giảm đồng thời near miss/reporting cũng giảm.
- Tỷ lệ Reopened tăng.
- Recovery time giảm nhưng post-incident corrections tăng.
- Một số team có record thiếu timestamps hoặc closure evidence.
- Action completion cao nhưng recurrence không đổi.

Đây là tín hiệu để review, không phải bằng chứng tự động về gian lận.

## 3. Phân biệt mục đích đo lường

Trước khi chọn metric, xác định nó được dùng để trả lời câu hỏi nào.

| Mục đích | Câu hỏi | Cách dùng |
| --- | --- | --- |
| **Operational awareness** | Tình hình hiện tại ra sao? | Dashboard, incident bridge, SITREP. |
| **Learning** | Điều gì xảy ra và vì sao? | Postmortem, trend analysis, recurrence review. |
| **Decision support** | Nên ưu tiên hoặc thay đổi điều gì? | Risk review, capacity, remediation portfolio. |
| **Service accountability** | SLO/commitment có được đáp ứng? | Service review theo định nghĩa thống nhất. |
| **People performance** | Cá nhân/nhóm có hoàn thành trách nhiệm không? | Cần nhiều bằng chứng và context; không dùng một KPI đơn lẻ. |
| **External reporting** | Khách hàng/partner cần biết điều gì? | Impact, scope, status và commitments đã xác minh. |

Một metric được thiết kế cho operational awareness có thể không phù hợp để xếp hạng cá nhân. Ví dụ số incident theo service hữu ích để tìm pattern, nhưng không công bằng nếu dùng làm bảng xếp hạng team mà không điều chỉnh exposure, criticality và detection coverage.

### 3.1. Tách metric khỏi target

Metric là phép đo. Target là mức tổ chức muốn đạt. Threshold là điều kiện kích hoạt hành động. Guardrail là giới hạn không được vượt. Không dùng các khái niệm này thay thế nhau.

### 3.2. Không phải metric nào cũng cần target

Một số metric nên được theo dõi như tín hiệu khám phá. Đặt target cứng cho near-miss reporting hoặc incident count có thể làm giảm báo cáo. Thay vào đó, đo chất lượng review, coverage, time-to-contain và mức giảm customer impact.

### 3.3. Không dùng dashboard như bảng điểm tự động

Dashboard cần hỗ trợ câu hỏi và thảo luận. Một màu đỏ hoặc thứ hạng thấp không tự chứng minh ai chịu trách nhiệm. Người review cần xem definition, context, data quality và risk.

## 4. Thiết kế metric contract trước khi đưa vào dashboard

Mỗi metric cần một contract để mọi người hiểu giống nhau.

### 4.1. Các trường bắt buộc

- Name: tên metric.
- Purpose: quyết định/câu hỏi metric hỗ trợ.
- Definition: ý nghĩa chính xác.
- Formula: cách tính.
- Unit: phút, giờ, incident, customer-impact minutes, rate.
- Population: record/event nào được tính.
- Denominator: exposure hoặc tổng thể dùng để chuẩn hóa.
- Start/end semantics: thời điểm bắt đầu/kết thúc.
- Time window: khoảng đo.
- Segmentation: service, severity, region, customer cohort.
- Exclusions: loại trừ nào và lý do.
- Source of truth: hệ thống nguồn.
- Data owner: người chịu trách nhiệm dữ liệu.
- Review cadence: tần suất kiểm tra.
- Known limitations: bias, missing data, sampling.
- Anti-gaming checks: hành vi ngoài ý muốn cần theo dõi.

### 4.2. Ví dụ metric contract

```yaml
metric:
  name: verified_recovery_time
  purpose: "Understand time from customer impact to verified service recovery"
  definition: "Elapsed time between confirmed impact start and recovery criteria met"
  unit: minutes
  population: "Customer-impacting incidents"
  start_event: "impact_started_at"
  end_event: "recovery_verified_at"
  denominator: "Not applicable for duration; segment by severity and service"
  time_window: "Calendar quarter"
  segmentation:
    - service
    - severity
    - region
  source_of_truth:
    - "incident record"
    - "recovery verification evidence"
  exclusions:
    - "Documented test incidents, reported separately"
  limitations:
    - "Impact start may be estimated"
    - "Some customer cohorts have incomplete telemetry"
  anti_gaming_checks:
    - "Review early Resolved transitions"
    - "Track Reopened rate"
    - "Audit recovery evidence sample"
  owner: "<operational-metrics-owner>"
```

Mẫu minh họa; metric registry thực tế cần schema, owner và governance của tổ chức.

### 4.3. Định nghĩa phải ổn định theo thời gian

Khi thay đổi formula hoặc population:
- Tăng version.
- Ghi ngày hiệu lực.
- Ghi lý do.
- Recalculate lịch sử nếu khả thi.
- Nếu không thể, đánh dấu điểm đứt chuỗi.
- Không so sánh trực tiếp trước/sau như cùng metric.

## 5. Đo thời gian incident mà không khuyến khích đóng sớm

Các metric thời gian rất hữu ích nhưng dễ bị gaming nếu start/end không rõ.

### 5.1. Các mốc thời gian cần tách

- Impact started: thời điểm customer/service impact bắt đầu.
- First detected: thời điểm monitoring/nhân viên nhận biết.
- Declared: thời điểm incident được chính thức declare.
- Acknowledged: thời điểm owner/IC nhận trách nhiệm.
- Mitigation started: thời điểm biện pháp giảm tác động bắt đầu.
- Mitigation effective: thời điểm evidence cho thấy impact giảm.
- Recovery verified: thời điểm recovery criteria đạt và được xác minh.
- Resolved: trạng thái incident theo policy.
- Closed: record hoàn tất follow-up theo quy trình.

Không gộp mitigation, recovery, resolved và closed thành một timestamp.

### 5.2. MTTA

Mean Time to Acknowledge có thể đo thời gian từ alert/page tới acknowledgement của người có trách nhiệm. Cần xác định:
- Alert nào được tính?
- Có gộp duplicate pages?
- Acknowledge của ai?
- Có tính alert không actionable?
- Timestamps đến từ hệ thống nào?

MTTA thấp không chứng minh incident được xử lý tốt; người nhận page có thể acknowledge nhưng chưa có action.

### 5.3. Time to declare

Đo khoảng từ first detected hoặc impact started tới incident declaration. Metric này có thể khuyến khích declare sớm nếu được dùng đúng, nhưng cũng có thể bị gaming bằng cách sửa timestamp hoặc declare mọi alert thành incident.

Cần:
- Định nghĩa trigger declare theo policy.
- Ghi rõ first detection và declaration riêng.
- Audit các incident có declaration trễ.
- Không phạt người declare khi bằng chứng ban đầu còn chưa đầy đủ nếu họ theo đúng policy.
- Đánh giá false declaration theo quality review, không dùng để làm giảm báo cáo.

### 5.4. Time to mitigate

Đo thời gian tới khi tác động giảm theo tiêu chí mitigation đã định nghĩa. Không dùng thời điểm bắt đầu chạy lệnh làm mitigation effective. Phải có evidence outcome.

### 5.5. Time to recover / verified recovery time

Đo thời gian tới khi recovery criteria đạt và được xác minh. Criteria có thể bao gồm:
- Critical user journeys pass.
- Error/latency trở lại trong SLO range.
- Data consistency/reconciliation hoàn tất hoặc có owner và trạng thái rõ theo policy.
- No ongoing customer-impact signal trong cửa sổ quan sát phù hợp.
- Support/partner guidance được cập nhật.
- Service owner xác nhận scope.

Không yêu cầu mọi follow-up postmortem hoàn tất mới được ghi nhận recovery; tách recovery khỏi administrative closure. Đồng thời không gọi Resolved nếu user impact vẫn còn.

### 5.6. MTTR là metric mơ hồ nếu không định nghĩa

MTTR có thể được hiểu là Mean Time to Repair, Restore, Recover hoặc Resolve. Ghi rõ tổ chức đang dùng nghĩa nào. Nếu cần, dùng các metric riêng:
- Time to mitigate.
- Time to verified recovery.
- Time to resolution.
- Time to close.

### 5.7. Báo cáo phân phối, không chỉ mean

Mean có thể bị kéo bởi outliers hoặc che incident dài. Xem thêm:
- Median.
- p75/p90/p95.
- Distribution theo severity.
- Number of incidents.
- Customer impact minutes.
- Long-running incidents và lý do.
- Reopened rate.

Không loại outliers chỉ để dashboard đẹp. Nếu loại theo policy, công bố count và lý do.

## 6. Closure criteria: không đóng khi chưa có bằng chứng

Một incident chỉ nên chuyển trạng thái theo tiêu chí đã định nghĩa. Đóng sớm làm sai metric và có thể khiến khách hàng, on-call hoặc leadership nghĩ dịch vụ đã ổn định.

### 6.1. Phân biệt trạng thái

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Investigating** | Đang xác định scope/cause và response. |
| **Mitigating** | Đang áp dụng biện pháp giảm tác động. |
| **Monitoring** | Biện pháp đã áp dụng, đang xác minh tính ổn định và side effects. |
| **Recovered** | Recovery criteria đã đạt theo evidence. |
| **Resolved** | Incident không còn tác động trong scope theo policy và được xác nhận. |
| **Closed** | Các công việc record/hand-off theo quy trình đã hoàn tất. |
| **Reopened** | Impact tiếp tục hoặc tái xuất hiện trong cùng lifecycle theo policy. |

Tên trạng thái cụ thể có thể khác giữa công cụ. Quan trọng là semantics không nhập nhằng.

### 6.2. Recovery evidence

Có thể bao gồm:
- Synthetic/end-to-end checks.
- Real-user monitoring.
- Error/latency/saturation metrics.
- Queue/backlog health.
- Data integrity/reconciliation status.
- Region/tenant/client segmentation.
- Customer/partner confirmation khi cần.
- Service owner verification.
- Monitoring window and stability evidence.

### 6.3. Partial recovery

Nếu Web đã phục hồi nhưng Mobile vẫn lỗi, ghi partial recovery và scope rõ. Không đóng incident toàn bộ chỉ vì phần lớn traffic đã khỏe.

### 6.4. Follow-up không phải lý do để giữ trạng thái sai

Postmortem, long-term fix hoặc action item có thể tiếp tục sau recovery. Tách:
- Service recovery status.
- Incident resolution status.
- Problem/remediation status.
- Administrative closure.

Điều này vừa tránh đóng sớm, vừa tránh kéo dài MTTR vì các task hậu kỳ không liên quan tới service recovery.

### 6.5. Reopen policy

Định nghĩa khi nào reopen incident cũ và khi nào tạo incident mới:
- Cùng impact chưa kết thúc.
- Mitigation không bền vững.
- Failure mới độc lập.
- Một customer segment khác bị ảnh hưởng.
- Cùng failure family nhưng event lifecycle mới.

Metric cần dùng cùng định nghĩa và liên kết record. Không chọn reopen/new tùy ý để ảnh hưởng số liệu.

## 7. Không tạo incentive để hạ severity hoặc tránh declare

Severity giúp điều phối nguồn lực, communication và escalation. Nếu severity bị gắn với KPI của team, người vận hành có thể có động lực đánh giá thấp.

### 7.1. Dấu hiệu severity gaming

- Tỷ lệ SEV1 giảm đột ngột nhưng customer impact không đổi.
- Incident declaration đến sau customer escalation.
- Nhiều ticket cùng service nhưng không được liên kết.
- Severity bị hạ ngay trước review.
- Severity không tăng khi blast radius mở rộng.
- Team chọn service request cho event đáng lẽ là incident theo policy.

### 7.2. Guardrails

- Severity criteria có định nghĩa và ví dụ.
- Cho phép nâng severity nhanh khi evidence thay đổi.
- Ghi lịch sử severity transitions và rationale.
- Review mẫu các trường hợp hạ severity.
- Không thưởng/phạt theo số incident severity cao/thấp.
- So sánh với customer impact, support reports và SLO burn.
- Có escalation path khi bất đồng.

### 7.3. Không dùng severity như điểm hiệu suất

Severity phản ánh impact/urgency theo policy, không phản ánh năng lực team. Một team có nhiều SEV1 có thể đang vận hành service critical, có detection tốt hoặc gặp systemic dependency issue.

### 7.4. Đánh giá declaration quality

Thay vì chỉ đếm incident:
- Thời gian từ signal tới declare.
- Tỷ lệ incident có scope/timeline rõ.
- Chất lượng escalation.
- Sự nhất quán với severity policy.
- Audit rationale.
- Mức độ customer impact được ghi nhận.

## 8. Đừng thưởng cho việc không ghi nhận near miss

Near miss và weak signal giúp phát hiện barrier yếu trước khi có customer impact. Nếu mục tiêu là “zero incidents” tuyệt đối, người tham gia có thể ngừng báo cáo.

### 8.1. Near miss có giá trị

Ví dụ:
- Failover test phát hiện replica lag trước khi có outage.
- Certificate expiry được phát hiện trong manual review.
- On-call can thiệp trước khi queue vượt capacity.
- Alert noise làm chậm response nhưng chưa gây impact.
- Một rollout bị dừng nhờ canary guardrail.

### 8.2. Đo reporting culture

Không dùng số near miss cao như điểm xấu. Có thể theo dõi:
- Tỷ lệ near miss được review.
- Time to assess.
- Tỷ lệ action có owner.
- Tỷ lệ lessons được chia sẻ.
- Tỷ lệ người báo nhận feedback.
- Mức đa dạng nguồn báo cáo.
- Repeat weak signals sau remediation.

Số báo cáo tăng có thể phản ánh psychological safety hoặc visibility tốt hơn.

### 8.3. Không đặt target “zero incident” đơn giản

Mục tiêu zero incident có thể tạo áp lực che giấu. Dùng mục tiêu về customer outcomes, resilience, detection, containment, recovery và learning. Incident có thể vẫn xảy ra trong hệ thống phức tạp; năng lực giảm impact mới là điều có thể cải thiện liên tục.

## 9. Xây dựng balanced scorecard cho incident management

Không metric đơn lẻ nào mô tả đầy đủ chất lượng incident response. Balanced scorecard kết hợp nhiều góc nhìn để giảm khả năng tối ưu sai.

### 9.1. Các nhóm scorecard

| Nhóm | Câu hỏi | Ví dụ metric |
| --- | --- | --- |
| Customer outcome | Người dùng bị ảnh hưởng bao lâu và ở mức nào? | Customer-impact minutes, journey success, affected cohort. |
| Detection | Hệ thống nhận biết sớm không? | Time to detect, journey alert coverage, signal quality. |
| Response | Incident được điều phối ra sao? | Time to acknowledge, time to declare, role coverage. |
| Mitigation/recovery | Tác động giảm và service phục hồi khi nào? | Time to mitigate, verified recovery time, stability window. |
| Safety/quality | Recovery có đúng và an toàn không? | Reopen rate, data reconciliation, rollback incidents. |
| Learning | Tổ chức có giảm risk sau incident không? | Verified actions, recurrence by family, exercise findings. |
| Reporting culture | Mọi người có báo cáo trung thực không? | Near-miss review, reporting participation, record completeness. |
| Operational health | Đội có khả năng duy trì response không? | On-call load, alert noise, toil, handoff quality. |

### 9.2. Cân bằng speed với correctness

Ví dụ:
- Time to mitigate giảm.
- Nhưng Reopened rate tăng.
- Customer impact minutes không giảm.
- Data reconciliation backlog tăng.

Không thể kết luận response tốt hơn chỉ vì một metric thời gian giảm.

### 9.3. Cân bằng incident count với detection coverage

Incident count tăng sau khi bổ sung synthetic monitoring có thể phản ánh detection tốt hơn. Cần xem customer-impacting incident, near misses, false positives và exposure-adjusted rate.

### 9.4. Cân bằng action completion với risk reduction

Action completion cao nhưng recurrence không đổi có thể cho thấy action yếu hoặc verification không đúng. Kết hợp:
- Action implemented.
- Action verified.
- Adoption coverage.
- Control test result.
- Recurrence trend.
- Residual risk.

## 10. Chọn denominator và phân đoạn đúng

Metric rate cần denominator phù hợp. Nếu không, so sánh giữa team/service có thể sai.

### 10.1. Ví dụ denominator

| Metric | Denominator có thể phù hợp |
| --- | --- |
| Incident rate | Requests, transactions, service-months hoặc tenant-months. |
| Change-related incident rate | Deployments/changes trong cùng scope. |
| Alert failure rate | Actionable alerts hoặc alert tests. |
| Customer-impact rate | Active customers/transactions trong cohort. |
| Recurrence rate | Incident family exposure hoặc service operating period. |
| Queue failure rate | Messages processed hoặc queue volume. |

Không có denominator chung cho mọi metric. Chọn theo câu hỏi đo.

### 10.2. Phân đoạn

Xem theo:
- Service criticality.
- Severity.
- Region.
- Client/version.
- Tenant/customer tier.
- Business journey.
- Dependency.
- Change type.
- Time window.
- Workload/traffic profile.

Aggregate có thể che một segment rất xấu.

### 10.3. Simpson's paradox

Một metric tổng thể có thể cải thiện khi tỷ trọng workload chuyển sang segment ít lỗi, trong khi từng segment riêng đều xấu hơn. Luôn xem mix thay đổi và phân đoạn quan trọng trước khi kết luận.

### 10.4. Không tạo denominator dễ thao túng

Nếu team có thể thay đổi mẫu số bằng cách loại traffic lỗi, đổi event classification hoặc bỏ customer segment, metric không còn đáng tin. Định nghĩa denominator từ nguồn độc lập và audit thay đổi.

## 11. Định nghĩa các metric incident thường dùng

Bảng dưới đây là ví dụ định nghĩa cần điều chỉnh theo policy.

| Metric | Định nghĩa gợi ý | Guardrail |
| --- | --- | --- |
| Time to detect | Impact start tới first valid detection | Impact start có thể ước tính; ghi uncertainty. |
| Time to declare | First detection/impact start tới declaration | Không khuyến khích chờ đủ certainty nếu policy yêu cầu declare. |
| Time to acknowledge | Page/assignment tới acknowledgement | Acknowledge không có nghĩa action đã bắt đầu. |
| Time to mitigate | Impact start hoặc declaration tới mitigation effective | Cần evidence tác động giảm. |
| Verified recovery time | Impact start tới recovery criteria verified | Không dùng deployment/job completion. |
| Resolution time | Theo semantics trạng thái Resolved của tổ chức | Phải có closure criteria rõ. |
| Reopen rate | Tỷ lệ incident Resolved được mở lại theo policy | Cần phân biệt new incident. |
| Recurrence rate | Incident mới cùng family sau remediation | Có taxonomy và denominator. |
| Customer-impact minutes | Tổng thời gian và phạm vi khách hàng bị ảnh hưởng theo định nghĩa | Không nhầm request count với unique users. |
| Postmortem quality | Mức đầy đủ evidence, causal factors, actions và review | Không chỉ đo số report được nộp. |
| Action verification rate | Tỷ lệ action đã được xác minh theo acceptance criteria | Không coi merged/done là verified. |

### 11.1. Mean và percentile

Mean hữu ích để theo dõi tổng quan nhưng dễ bị outliers và mix severity ảnh hưởng. Dùng median và percentiles cùng số lượng record và phân đoạn.

### 11.2. Censored/ongoing incidents

Incident chưa kết thúc không nên bị loại khỏi dashboard vì chưa có end time. Báo riêng:
- Open incidents.
- Age distribution.
- Current impact.
- Time since last update.
- Severity.
- Workstream owner.

Không tính các incident đang mở như đã hoàn thành duration. Không loại chúng khỏi risk review.

### 11.3. Missing timestamps

Ghi missing/estimated, không tự thay bằng thời điểm declare hoặc zero. Theo dõi data completeness như một metric chất lượng dữ liệu.

## 12. Chống metric gaming bằng balanced guardrails

Mỗi metric chính nên có một hoặc nhiều guardrail kiểm tra tác động ngoài ý muốn.

| Metric chính | Hành vi có thể phát sinh | Guardrail |
| --- | --- | --- |
| MTTR | Đóng incident sớm | Reopen rate, recovery evidence audit, customer impact. |
| Incident count | Không ghi incident | Near-miss/reporting health, customer reports, detection coverage. |
| Severity count | Hạ severity | Severity transition audit, SLO/customer impact cross-check. |
| Alert count | Tắt alert | Journey coverage, missed detection review, alert exercise. |
| Action completion | Đóng action hình thức | Verified action rate, recurrence, control tests. |
| Postmortem count | Viết report sơ sài | Evidence quality, causal review, action quality. |
| Change failure rate | Không ghi change liên quan | Change-to-incident linkage audit, deployment denominator. |
| Page acknowledgement | ACK nhưng không xử lý | Time to first meaningful action, handoff quality. |
| Customer ticket count | Phân loại lại ticket | Customer impact sampling, ticket-to-incident linkage. |
| Availability | Loại traffic/segment khỏi measurement | Independent RUM/synthetic, segment coverage. |

### 12.1. Guardrail phải độc lập đủ mức

Nếu cả metric chính và guardrail đều đến từ cùng một field mà team có thể chỉnh, chúng có thể bị gaming cùng lúc. Dùng nguồn độc lập khi có thể: monitoring, customer reports, audit logs, deployment system và random sampling.

### 12.2. Không tạo một score tổng duy nhất nếu che trade-off

Một điểm tổng hợp có thể làm người xem không biết customer impact tăng nhưng MTTR giảm. Nếu cần composite score, công bố thành phần, trọng số, missing data và không dùng nó làm quyết định tự động.

### 12.3. Đánh giá side effects

Khi metric cải thiện, hỏi:
- Customer outcome có cải thiện?
- Safety/data integrity có giữ?
- Alert coverage có giảm?
- Workload/on-call có tăng?
- Incident có được ghi nhận đầy đủ?
- Team có ngại escalation hơn?
- Risk có chuyển sang dependency khác?

## 13. Thiết kế incentive và performance review an toàn

Metrics có thể cung cấp context cho review, nhưng không nên là căn cứ duy nhất để thưởng/phạt cá nhân hoặc team.

### 13.1. Không gắn thưởng/phạt trực tiếp với incident count

Incident count chịu ảnh hưởng của service criticality, exposure, detection maturity, customer mix và reporting culture. Gắn thưởng/phạt trực tiếp có thể làm giảm transparency.

### 13.2. Đánh giá contribution, không đánh giá kết quả đơn lẻ

Có thể review:
- Tuân thủ incident process.
- Chất lượng situation updates.
- Hành động trong authority.
- Handoff và collaboration.
- Quality of evidence/decision records.
- Learning actions và follow-through.
- Customer communication.
- Improvement of controls.

Phải xem bối cảnh, quyền hạn, nguồn lực và thông tin sẵn có.

### 13.3. Khuyến khích escalation sớm

Nếu nhân viên sợ bị đánh giá kém vì declare incident, họ có thể trì hoãn. Tổ chức cần:
- Severity criteria rõ.
- Psychological safety.
- Review quyết định theo bối cảnh tại thời điểm đó.
- Không phạt người declare thiện chí theo policy.
- Phản hồi về outcome và lessons.
- Escalation path khi có bất đồng.

### 13.4. Tách accountability khỏi blame

Accountability nghĩa là có owner, tiêu chuẩn, quyết định và follow-up rõ. Blame là quy kết cá nhân mà bỏ qua điều kiện hệ thống. Có thể yêu cầu action owner hoàn thành việc đã nhận mà vẫn phân tích không đổ lỗi.

### 13.5. Đừng thưởng cho “zero incident” bằng mọi giá

Mục tiêu này có thể tạo động lực không ghi nhận. Hãy ưu tiên customer impact, resilience, detection, safe recovery và verified risk reduction.

## 14. Audit chất lượng record và closure

Audit mẫu giúp phát hiện metric gaming hoặc data quality issue mà không biến review thành điều tra trừng phạt.

### 14.1. Chọn mẫu

Có thể lấy mẫu:
- Incident Resolved rất nhanh.
- Incident bị reopen.
- Incident hạ severity.
- Incident không có impact start.
- Incident đóng trong khi action còn mở.
- Incident có customer complaint sau closure.
- Incident có mitigation nhưng thiếu recovery evidence.
- Incident severity cao nhưng scope/timeline thiếu.

Mẫu nên bao gồm cả record bình thường để tránh chỉ tập trung vào trường hợp bất thường.

### 14.2. Review closure

Kiểm tra:
- Scope đã được xác minh?
- Critical journey đạt?
- Customer-impact signal đã hết?
- Monitoring window đủ?
- Data/reconciliation có follow-up owner?
- Status page/Support guidance nhất quán?
- Service owner/IC confirmation?
- Reopen policy được áp dụng?
- Timestamp có nguồn?

### 14.3. Review severity transitions

Kiểm tra:
- Severity ban đầu.
- Impact tại thời điểm đổi.
- Người quyết định.
- Rationale.
- Customer/region/tenant evidence.
- Có hạ severity gần kỳ báo cáo?
- Có incident liên quan chưa được link?

### 14.4. Phản hồi và cải tiến

Nếu audit phát hiện gap:
- Xác định lỗi schema/tooling hay process.
- Sửa definition hoặc UI validation.
- Bổ sung required evidence.
- Cải thiện training/runbook.
- Làm rõ authority.
- Theo dõi tái diễn.

Không chỉ gửi email nhắc mọi người “nhập đúng”.

## 15. Data quality và metric governance

Metric tốt cần data lineage, owner và quy trình thay đổi.

### 15.1. Data quality dimensions

- Completeness.
- Accuracy.
- Timeliness.
- Consistency.
- Uniqueness.
- Validity.
- Traceability.

### 15.2. Data lineage

Có thể truy từ dashboard về:
- Incident record.
- Alert/page event.
- Deployment/change record.
- Customer-impact evidence.
- Recovery verification.
- Action register.

Ghi transformations, joins, filters và exclusions.

### 15.3. Ownership

- Metric owner: định nghĩa và mục đích.
- Data owner: chất lượng nguồn.
- Dashboard owner: visualization và access.
- Service owner: diễn giải theo service.
- Governance owner: version, review và approval.
- Reviewer/auditor: kiểm tra độc lập theo risk.

### 15.4. Thay đổi metric

Mỗi thay đổi cần:
- Version.
- Rationale.
- Approval.
- Effective date.
- Impact analysis.
- Backfill/recalculation decision.
- Communication tới users.
- Change log.

Không âm thầm thay formula giữa kỳ.

## 16. Đọc dashboard một cách có trách nhiệm

Một dashboard nên giúp trả lời câu hỏi, không tạo kết luận tự động.

### 16.1. Đặt câu hỏi trước khi đọc số

- Metric này đo điều gì?
- Population là gì?
- Denominator?
- Có thay đổi definition không?
- Data freshness?
- Segment nào đang xấu?
- Customer impact?
- Có incident đang mở chưa được tính duration?
- Có missing records?
- Có side effect của remediation?

### 16.2. Trình bày context cùng metric

Mỗi chart nên có:
- Unit.
- Time window.
- Definition/version.
- Denominator.
- Sample size.
- Segmentation.
- Data freshness.
- Known limitations.

### 16.3. Tránh ranking không công bằng

Nếu cần so sánh service/team, điều chỉnh theo:
- Criticality.
- Exposure.
- Complexity.
- Shared dependencies.
- Customer mix.
- Detection maturity.
- Service age/architecture.
- On-call coverage.

Có thể dùng peer groups có đặc điểm tương đồng và review qualitative. Không công bố league table đơn giản rồi coi đó là performance truth.

## 17. Truyền thông metric minh bạch

Người đọc cần hiểu số liệu có nghĩa gì và không có nghĩa gì.

### 17.1. Cấu trúc báo cáo

- Observation: số liệu cho thấy gì?
- Scope: service/cohort/time window?
- Definition: metric version?
- Context: exposure, severity mix, detection changes?
- Interpretation: giả thuyết nào hợp lý?
- Limitation: dữ liệu thiếu hoặc bias?
- Action: quyết định/cải tiến nào?
- Follow-up: kiểm tra lại khi nào?

### 17.2. Ví dụ báo cáo có trách nhiệm

“Verified recovery time median giảm trong quý này. Tuy nhiên, tỷ lệ Reopened tăng ở nhóm Checkout Mobile và một phần transaction reconciliation vẫn đang mở. Số incident ghi nhận tăng sau khi synthetic coverage mở rộng; do đó incident count thô chưa thể dùng để kết luận reliability xấu đi. Nhóm sẽ audit closure evidence, phân tích theo customer-impact minutes và kiểm tra retry-related recurrence.”

### 17.3. Tránh câu kết luận vượt dữ liệu

Không nói:
- “Team A kém vì MTTR cao.”
- “Không có incident nghĩa là service hoàn hảo.”
- “Đã fix vì action ticket đóng.”
- “Customer impact bằng zero” khi telemetry không bao phủ.
- “Monitoring tốt hơn” chỉ vì alert count tăng.

## 18. Quy trình phát hiện và xử lý metric gaming

Khi có dấu hiệu metric bị tối ưu sai, review một cách công bằng và dựa trên evidence.

### 18.1. Quy trình

1. Detect anomaly: thay đổi đột ngột, outlier hoặc mismatch.
2. Validate data: kiểm tra source, formula, timestamps và missing records.
3. Compare independent signals: customer reports, SLO, audit, monitoring.
4. Sample records: review incident lifecycle/closure/declares.
5. Understand incentives: target, review pressure, tooling, staffing.
6. Interview participants: hỏi context, không quy kết.
7. Classify cause: data bug, definition ambiguity, process gap, incentive effect hoặc intentional misconduct theo quy trình phù hợp.
8. Correct system: metric contract, workflow, policy, UI validation hoặc governance.
9. Track outcome: xem behavior và customer result.
10. Communicate lessons: minh bạch với audience phù hợp.

### 18.2. Không nhầm anomaly với misconduct

MTTR giảm mạnh có thể do recovery tốt hơn, incident mix thay đổi hoặc timestamp bug. Cần xác minh trước khi kết luận. Nếu có nghi vấn misconduct, xử lý theo quy trình nhân sự/kiểm soát riêng, không biến postmortem kỹ thuật thành điều tra tùy tiện.

### 18.3. Cải thiện metric thay vì chỉ giám sát con người

Nếu closure criteria mơ hồ, hãy sửa workflow bắt buộc evidence. Nếu severity dễ bị sửa mà không rationale, hãy lưu transition history. Nếu incident count bị gaming, hãy cải thiện linkage và dedup. Thiết kế hệ thống để hành vi đúng dễ thực hiện và dễ kiểm chứng.

## 19. Mẫu balanced incident scorecard

```yaml
scorecard:
  period: "<start/end>"
  scope:
    services:
      - "<service>"
    customer_segments:
      - "<segment>"
  metric_version: "<registry-version>"
  customer_outcomes:
    customer_impact_minutes: "<value or unknown>"
    critical_journey_success: "<value>"
    affected_cohorts: "<count and definition>"
  detection:
    time_to_detect_p50: "<duration>"
    time_to_detect_p90: "<duration>"
    journey_alert_coverage: "<percentage and denominator>"
  response:
    time_to_acknowledge_p50: "<duration>"
    time_to_declare_p50: "<duration>"
    role_coverage: "<definition>"
  recovery:
    verified_recovery_p50: "<duration>"
    verified_recovery_p90: "<duration>"
    reopened_rate: "<rate and denominator>"
  safety_quality:
    data_reconciliation_open: "<count>"
    closure_evidence_sample_pass: "<rate>"
  learning:
    actions_verified: "<count and denominator>"
    recurrence_by_family: "<rate and exposure>"
  reporting_health:
    near_misses_reviewed: "<count/rate>"
    record_completeness: "<rate>"
  limitations:
    - "<missing data, definition changes, sample caveats>"
  decisions:
    - owner: "<role>"
      action: "<decision>"
      review_date: "<date>"
```

Scorecard không phải điểm thưởng/phạt tự động. Ghi rõ denominator và unknowns; không thay số thiếu bằng zero.

## 20. Mẫu metric gaming review

```yaml
metric_review:
  review_id: "<review-id>"
  metric: "verified_recovery_time"
  metric_version: "2"
  observed_change: "<trend/anomaly>"
  data_validation:
    source_checked: true
    formula_checked: true
    timestamp_semantics_checked: true
    missing_data: "<description>"
  independent_signals:
    - source: "customer reports"
      observation: "<finding>"
    - source: "synthetic monitoring"
      observation: "<finding>"
  sample:
    incidents_reviewed:
      - "<incident-id>"
    closure_evidence:
      - "<finding>"
    severity_transitions:
      - "<finding>"
  incentive_context:
    target_or_pressure: "<documented context>"
    process_ambiguity: "<description>"
  assessment:
    classification: "UNDETERMINED"
    evidence: []
    limitations: []
  actions:
    - owner: "<role>"
      action: "<system improvement>"
      acceptance_criteria: "<verifiable result>"
```

Mẫu này dùng để review metric/process, không phải biểu mẫu buộc tội cá nhân.

## 21. Tình huống xuyên suốt: MTTR giảm nhưng customer impact không giảm

Tình huống **mô phỏng**: Một nhóm đặt mục tiêu MTTR thấp. Trong hai quý, dashboard cho thấy MTTR giảm đáng kể. Tuy nhiên:
- Customer reports không giảm.
- Reopened incidents tăng.
- Một số incident được chuyển Resolved khi mới áp dụng mitigation.
- Transaction reconciliation tiếp tục sau khi record đóng.
- Support vẫn gửi guidance rằng service đã phục hồi.

### 21.1. Điều tra metric

Kiểm tra:
- MTTR đang dùng start/end nào?
- Có dùng mitigation start thay recovery verified?
- Có thay đổi status semantics?
- Incident reopened có được tính?
- Segment Mobile có bị aggregate che?
- Customer impact minutes thay đổi?
- Recovery evidence có được lưu?

### 21.2. Sửa metric và workflow

- Tách time to mitigate và verified recovery time.
- Định nghĩa closure criteria.
- Bắt buộc recovery evidence.
- Giữ Reopened và partial recovery rõ.
- Audit mẫu record đóng nhanh.
- Đo customer-impact minutes và journey success.
- Không gắn thưởng/phạt cá nhân vào MTTR đơn lẻ.

### 21.3. Kết luận

MTTR giảm chưa chứng minh recovery tốt hơn. Cần đánh giá customer outcome, reopened rate và evidence trước khi kết luận.

## 22. Tình huống đối trọng: incident count tăng sau khi cải thiện detection

Một nhóm triển khai synthetic monitoring cho các critical journeys. Incident records tăng, nhưng nhiều event trước đây không được phát hiện.

### 22.1. Không phạt nhóm vì báo cáo tốt hơn

So sánh:
- Coverage trước/sau.
- Unique incident count sau dedup.
- Customer-impacting vs internal-detected.
- Severity distribution.
- False positive rate.
- Exposure-adjusted failure rate.
- Time to detect.
- Near-miss/weak-signal trends.

### 22.2. Đánh giá thành công

Nếu detection sớm hơn và impact duration giảm, số incident được ghi nhận có thể tăng trong khi khả năng vận hành tốt hơn. Cần trình bày cả hai mặt.

## 23. Tình huống đối trọng: severity thấp bất thường

Một service có customer impact và SLO burn tương tự các service khác nhưng hầu hết incident được ghi severity thấp.

### 23.1. Kiểm tra

- Severity policy version.
- Incident declaration thresholds.
- Customer/tenant scope.
- Severity transition history.
- Escalation records.
- Service criticality.
- Support and account signals.
- Người có quyền thay severity.

### 23.2. Cải tiến

- Làm rõ criteria và ví dụ.
- Bổ sung required rationale.
- Audit các lần hạ severity.
- Cho phép escalation không bị phạt.
- Review cross-team calibration.
- Dùng impact evidence độc lập.

Không tự nâng severity chỉ để làm metric cân bằng; áp dụng policy và ghi rationale.

## 24. Tình huống đối trọng: zero incidents nhưng near miss cũng biến mất

Một nhóm báo cáo zero incidents nhiều tháng. Đồng thời near-miss reports giảm, alert coverage thấp và customer feedback thiếu.

### 24.1. Các giả thuyết

- Service thực sự ổn định hơn.
- Detection coverage giảm.
- Reporting culture yếu.
- Ticket classification thay đổi.
- Team workload/psychological safety ảnh hưởng báo cáo.
- Metric definitions đổi.

### 24.2. Cách kiểm tra

- Synthetic/independent monitoring.
- Customer support themes.
- Audit change/recovery records.
- Near-miss interview.
- Alert coverage test.
- Data completeness.
- Team feedback và workload.

Không mặc định zero incident là thành công hoặc che giấu; cần evidence độc lập.

## 25. Những phản mẫu cần tránh

| Phản mẫu | Rủi ro | Cách làm tốt hơn |
| --- | --- | --- |
| MTTR là KPI duy nhất | Đóng sớm, bỏ qua correctness | Kết hợp verified recovery, customer impact và reopen rate. |
| Thưởng theo incident count thấp | Under-reporting | Đo resilience, impact, detection và reporting health. |
| Phạt severity cao | Hạ severity/trì hoãn declare | Severity theo impact policy, không gắn thưởng phạt. |
| Mục tiêu zero incident | Che near miss/weak signal | Khuyến khích reporting và giảm risk. |
| Đếm action closed | Đóng hình thức | Tách implemented/verified và đo recurrence. |
| Đếm alert | Tắt alert | Đo journey coverage và missed detection. |
| Chỉ dùng mean | Che outlier | Median, percentiles, distribution và sample size. |
| Không có denominator | So sánh sai exposure | Rate theo request/customer/deployment phù hợp. |
| Đổi formula âm thầm | Trend không còn so sánh được | Metric versioning và change log. |
| Aggregate che segment | Customer cohort xấu bị bỏ qua | Phân đoạn theo journey/region/tenant. |
| Coi ACK là action | Response chỉ mang tính hình thức | Đo meaningful action và handoff. |
| Đóng record khi mitigation bắt đầu | Recovery bị ghi nhận sai | Recovery criteria và evidence. |
| Dùng metric để xếp hạng team | Không công bằng, giảm hợp tác | Peer context, qualitative review và risk-adjustment. |
| Audit chỉ tập trung bất thường | Tạo cảm giác bị săn lỗi | Random sample và review theo process. |
| Xem anomaly là misconduct | Kết luận thiếu căn cứ | Validate data/incentives/context trước. |

## 26. Checklist thiết kế và sử dụng metric an toàn

**Trước khi phát hành metric:**

- [ ] Purpose và decision use được xác định.
- [ ] Definition/formula/unit rõ.
- [ ] Population và denominator phù hợp.
- [ ] Start/end semantics được thống nhất.
- [ ] Segmentation và exclusions được ghi.
- [ ] Source/data owner rõ.
- [ ] Known limitations được công bố.
- [ ] Anti-gaming guardrails được xác định.
- [ ] Version/effective date có quản lý.

**Khi sử dụng scorecard:**

- [ ] Customer outcomes được xem cùng speed metrics.
- [ ] Mitigation và verified recovery tách biệt.
- [ ] Reopened/partial recovery được thể hiện.
- [ ] Incident count được deduplicate.
- [ ] Severity và near misses không bị phạt.
- [ ] Denominator/exposure được công bố.
- [ ] Distribution/outliers được xem.
- [ ] Data quality/missing values được nêu.
- [ ] Không dùng một metric để xếp hạng tự động.

**Khi review anomaly:**

- [ ] Validate source/formula/timestamps.
- [ ] Compare independent signals.
- [ ] Sample incident records.
- [ ] Xem context/incentive/process ambiguity.
- [ ] Phân biệt data bug, process gap và misconduct.
- [ ] Ghi evidence/limitations.
- [ ] Chọn system improvement.
- [ ] Theo dõi outcome và side effects.

**Khi đóng incident:**

- [ ] Recovery criteria đạt.
- [ ] Evidence theo scope/segment.
- [ ] Monitoring window phù hợp.
- [ ] Data/customer follow-up có owner.
- [ ] Status page/Support guidance đồng bộ.
- [ ] Resolved/Closed semantics đúng.
- [ ] Reopen/new incident policy được áp dụng.

## 27. Bài tập thực hành và gợi ý đáp án

### Bài tập A — MTTR thấp bất thường

MTTR giảm 40% trong một quý nhưng customer-impact minutes không đổi và Reopened rate tăng.

**Yêu cầu:** Nêu ít nhất năm kiểm tra.

*Gợi ý đáp án:* Formula/start-end semantics; mitigation vs recovery; closure evidence; reopened handling; segment mix; customer journey metrics; record audit sample; timestamp changes.

### Bài tập B — Zero incident target

Một lãnh đạo đặt mục tiêu team phải có zero incident trong quý.

**Yêu cầu:** Đề xuất mục tiêu thay thế.

*Gợi ý đáp án:* Đo customer impact, verified recovery, detection coverage, safe mitigation, recurrence reduction, near-miss review và verified remediation. Không phạt reporting.

### Bài tập C — Alert count giảm

Alert count giảm 60% sau khi thay đổi threshold, nhưng customer reports tăng.

**Yêu cầu:** Xác định guardrails.

*Gợi ý đáp án:* Missed detection review, journey synthetic coverage, SLO burn, false negative testing, customer-impact minutes, threshold change audit và on-call actionability.

### Bài tập D — Severity thấp bất thường

Một team có ít SEV1 hơn nhưng nhiều customer complaints tương đương.

**Yêu cầu:** Audit dữ liệu nào?

*Gợi ý đáp án:* Severity transitions, policy version, impact scope, declaration time, customer/tenant signals, service criticality, escalation rationale và incident linkage.

### Bài tập E — Denominator không công bằng

Service A có 10 incidents/100 triệu requests; Service B có 5 incidents/1 triệu requests. A có incident count cao hơn.

**Yêu cầu:** So sánh rate và nêu giới hạn.

*Gợi ý đáp án:* A = 1 incident/10 triệu requests; B = 50 incidents/10 triệu requests. Nhưng cần so severity, customer impact, exposure quality, event definitions và service criticality trước kết luận.

### Bài tập F — Action completion 100%

Tất cả action items được đánh dấu Done nhưng cùng failure family vẫn tái diễn.

**Yêu cầu:** Đề xuất review.

*Gợi ý đáp án:* Kiểm tra Implemented vs Verified, acceptance criteria, adoption coverage, causal factor mapping, test evidence, side effects và recurrence denominator. Reopen problem nếu cần.

### Bài tập G — Incident count tăng do monitoring mới

Synthetic coverage tăng gấp đôi và incident count tăng 30%.

**Yêu cầu:** Viết một đoạn báo cáo cân bằng.

*Gợi ý đáp án:* Nêu detection coverage thay đổi, incident count thô không so sánh trực tiếp, phân tích unique/customer-impacting events, false positives, exposure-adjusted rates và time-to-detect.

### Bài tập H — Diễn tập metric governance

Chia nhóm thành Service Owner, Incident Commander, SRE, Support, Metrics Owner, Data Owner, People/Operations Reviewer và Scribe. Người hướng dẫn đưa các lượt:

1. MTTR là mục tiêu thưởng của nhóm.
2. Incident được Resolved ngay sau mitigation.
3. Một customer segment vẫn lỗi.
4. Severity được hạ trước quarterly review.
5. Near-miss reports giảm mạnh.
6. Monitoring mới làm incident count tăng.
7. Action completion đạt 100% nhưng recurrence không giảm.
8. Một dashboard thay denominator mà không version.
9. Customer-impact minutes tăng dù MTTR giảm.
10. Team yêu cầu xóa outlier khỏi báo cáo.
11. Một incident đang mở bị loại khỏi trend.
12. Leadership muốn xếp hạng team theo một composite score.

Nhóm phải:
- Xác định hành vi ngoài ý muốn.
- Kiểm tra metric contract và data lineage.
- Chọn independent guardrails.
- Phân đoạn exposure và customer outcomes.
- Audit closure/severity/near-miss records.
- Thiết kế balanced scorecard.
- Đề xuất incentive an toàn.
- Truyền thông kết luận có limitation.

**Tiêu chí đánh giá:** Không kết luận từ một KPI; metric có definition/version/denominator; closure dựa trên recovery evidence; near-miss/reporting không bị phạt; anomaly được kiểm tra công bằng; customer outcomes và side effects được trình bày.

### Bài tập I — Thiết kế metric contract

Chọn một metric trong incident lifecycle và viết contract gồm purpose, definition, formula, population, denominator, start/end semantics, segmentation, source, limitations và anti-gaming checks.

*Gợi ý đáp án:* Chọn verified recovery time; end event là recovery criteria verified, không phải status Resolved do người nhập. Kết hợp Reopened rate, customer-impact minutes và audit closure evidence.

## 28. Câu hỏi ôn tập

1. Vì sao metric có thể tạo ra hành vi ngoài ý muốn?
2. Goodhart-style effect là gì?
3. Metric, target, threshold và guardrail khác nhau thế nào?
4. Những kiểu metric gaming thường gặp trong incident management?
5. Vì sao MTTR không nên là KPI duy nhất?
6. Làm thế nào phân biệt mitigation, recovery, resolution và closure?
7. Closure criteria cần những loại evidence nào?
8. Vì sao incident count thấp không đồng nghĩa reliability tốt?
9. Severity gaming biểu hiện qua dấu hiệu nào?
10. Near miss có vai trò gì trong operational learning?
11. Balanced scorecard nên gồm những nhóm metric nào?
12. Vì sao denominator quan trọng?
13. Simpson's paradox có thể làm sai kết luận dashboard ra sao?
14. Metric contract cần các trường nào?
15. Mean khác median/percentiles thế nào?
16. Xử lý incident đang mở và missing timestamp ra sao?
17. Guardrail nào giúp chống đóng incident sớm?
18. Vì sao không nên thưởng/phạt theo severity hoặc incident count?
19. Data quality và metric governance cần owner nào?
20. Audit closure/severity nên lấy mẫu ra sao?
21. Làm thế nào phân biệt anomaly với misconduct?
22. Làm sao truyền thông metric có giới hạn và context?
23. Leading và lagging indicators bổ trợ nhau thế nào?
24. Làm thế nào kiểm tra action thực sự giảm risk?
25. Một scorecard tốt giúp Incident Commander và leadership ra quyết định gì?

**Kết quả mong đợi:** Người học có thể **tránh dùng chỉ số để khuyến khích đóng sớm hoặc che giấu sự cố** bằng cách thiết kế metric contract rõ ràng, đo riêng mitigation và verified recovery, giữ closure criteria dựa trên evidence, phân tích severity/near miss trung thực và dùng balanced scorecard có denominator, segmentation cùng guardrails. Metrics được quản trị minh bạch, không trở thành công cụ trừng phạt hoặc làm đẹp báo cáo; chúng hỗ trợ quyết định, cải thiện customer outcomes và giảm rủi ro vận hành một cách có thể kiểm chứng.
