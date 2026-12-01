# Ưu tiên giảm sự cố lặp lại và cải thiện khả năng phục hồi

Một tổ chức có thể đóng nhiều incident nhưng vẫn gặp đi gặp lại cùng một kiểu gián đoạn. Một service cũng có thể không tránh được mọi lỗi, nhưng vẫn giảm đáng kể tác động nếu phát hiện sớm, cô lập đúng failure domain, giữ các hành trình quan trọng và phục hồi có kiểm soát. Vì vậy, lộ trình cải thiện cần giải quyết hai kết quả song song: giảm xác suất sự cố tái diễn và tăng khả năng chịu lỗi/phục hồi khi sự cố xảy ra.

Bài thuộc chương **Lộ trình áp dụng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn xây dựng roadmap có thứ tự ưu tiên để giảm incident lặp lại và cải thiện resilience. Người học sẽ lập baseline, phân loại recurrence, chấm điểm rủi ro, tìm nguyên nhân hệ thống, chọn control phù hợp, chia giai đoạn 30/60/90 ngày và theo quý, phân công ownership, đo hiệu quả và duy trì governance để cải tiến không dừng lại sau một chiến dịch.

> **Nguyên tắc:** Ưu tiên theo mức giảm rủi ro có thể chứng minh, không theo độ nổi bật của một incident hay số lượng action đã đóng. Mỗi initiative cần gắn với failure mode, owner, outcome, dependency, chi phí, mốc xác minh và chỉ số trước/sau. Đừng coi một postmortem đã viết, một ticket đã đóng hoặc một control đã triển khai là bằng chứng incident sẽ không tái diễn.

Các điểm số, thời hạn và ngưỡng trong bài là ví dụ đào tạo. Hãy điều chỉnh theo criticality, SLO, risk appetite, regulatory obligations, capacity và quy trình phê duyệt của tổ chức. Không dùng công thức minh họa để thay thế quyết định risk acceptance chính thức.

## 1. Kết quả mà roadmap cần tạo ra

Roadmap nên hướng tới bốn kết quả:

1. **Fewer repeat incidents:** giảm số incident lặp lại do cùng failure mode hoặc control gap;
2. **Lower impact:** giới hạn số người dùng, service, tenant, region và thời gian bị ảnh hưởng;
3. **Faster, safer recovery:** giảm thời gian phát hiện/mitigation/recovery mà vẫn giữ data integrity và security;
4. **Sustained learning:** biến findings thành thay đổi có owner, được triển khai, kiểm thử và đo lại.

Không tối ưu một chỉ số riêng lẻ. Ví dụ giảm MTTR bằng cách rollback nhanh nhưng làm tăng data loss hoặc tạo incident thứ hai không phải cải thiện resilience.

## 2. Phân biệt recurrence, repeat symptom và related incidents

Không phải hai incident có cùng tên alert đều có cùng nguyên nhân. Cần phân loại cẩn thận:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Repeat symptom** | Triệu chứng giống nhau nhưng nguyên nhân có thể khác | Checkout 5xx do DB pool ở lần này, payment provider ở lần khác |
| **Recurring failure mode** | Cùng cơ chế lỗi xuất hiện nhiều lần | Worker pool cạn do dependency timeout |
| **Related incidents** | Các incident có chung dependency, control gap hoặc change | Nhiều service bị ảnh hưởng bởi DNS provider |
| **Reopened incident** | Incident được mở lại vì điều kiện resolve chưa thực sự đạt | Error giảm tạm thời rồi tăng lại |
| **Repeat after mitigation** | Incident quay lại sau khi action trước được áp dụng | Queue backlog tái phát vì chỉ tăng worker, không sửa producer burst |

Gắn incident vào cùng nhóm chỉ khi có evidence về failure mode hoặc contributing conditions. Nếu chưa chắc, đánh dấu related/possible recurrence và giữ confidence level.

## 3. Xây dựng baseline trước khi chọn việc

Không thể ưu tiên tốt nếu không biết vấn đề nào phổ biến, gây thiệt hại lớn hoặc đang có xu hướng xấu.

Thu thập tối thiểu một khoảng thời gian đủ đại diện cho seasonality và thay đổi workload:

- Incident count theo service, severity, type và failure mode;
- Số incident lặp lại trong cửa sổ 30/90/180 ngày;
- User/customer impact, affected requests, tenant và region;
- Detection, acknowledge, mitigation, recovery và resolution duration;
- SLO/error budget burn và thời gian degraded;
- Data integrity/security impact;
- Reopen rate và mitigation failure rate;
- Postmortem findings, action backlog và overdue actions;
- Change/deployment correlation;
- Coverage của alert, runbook, rollback, isolation và recovery tests.

Kèm denominator phù hợp. Ví dụ incident trên 1 triệu request hữu ích hơn so sánh raw incident count giữa hai service có traffic khác nhau.

## 4. Chuẩn hóa taxonomy và dữ liệu incident

Một taxonomy có thể bao gồm:

- Failure domain: application, database, network, identity, provider, queue, region;
- Failure mode: saturation, timeout, capacity exhaustion, data inconsistency, bad config, deploy regression;
- Trigger: traffic spike, change, dependency outage, certificate expiry, human/system interaction;
- Impact: availability, latency, correctness, confidentiality, integrity;
- Detection: alert, customer report, support, synthetic, partner;
- Mitigation: rollback, isolation, failover, load shedding, read-only, manual workaround;
- Recovery: restore, reconciliation, replay, forward fix;
- Contributing conditions: missing guardrail, stale runbook, unclear ownership, insufficient capacity.

Giữ taxonomy đủ ổn định để so sánh theo thời gian nhưng cho phép ghi thêm detail. Không buộc mọi incident vào một category duy nhất nếu có nhiều failure domain.

### 4.1. Chất lượng dữ liệu

Trước khi tính recurrence, kiểm tra:

- Incident ID có duy nhất không;
- Duplicate tickets có được liên kết thay vì đếm hai lần;
- Severity và timestamps có cùng định nghĩa;
- Root cause có phân biệt confirmed với suspected;
- Impact có mẫu số và nguồn;
- Related incident links có rationale;
- Incident chưa xác định được cause có được giữ trong dataset.

Không loại incident chưa rõ root cause khỏi baseline; đánh dấu uncertainty để tránh làm số liệu trông tốt giả tạo.

## 5. Phân tích xu hướng và nhóm vấn đề lặp lại

Nhóm incident theo failure mode, service, dependency và contributing condition. Dùng cả số lượng và mức độ ảnh hưởng.

Các câu hỏi cần trả lời:

- Failure mode nào tái diễn nhiều nhất?
- Failure mode nào hiếm nhưng có impact lớn?
- Incident nào gây nhiều user-minutes degraded nhất?
- Có service/dependency nào tạo cascading failures?
- Có nhóm incident xảy ra sau cùng loại change?
- Mitigation nào chỉ làm symptom biến mất tạm thời?
- Finding nào xuất hiện lặp trong postmortem?
- Action nào quá hạn hoặc đóng nhưng không cải thiện metric?

Một Pareto chart có thể giúp nhận diện nhóm đóng góp nhiều incident hoặc impact nhất, nhưng không nên bỏ qua failure mode hiếm có hậu quả nghiêm trọng.

## 6. Định nghĩa risk score để hỗ trợ ưu tiên

Có thể dùng thang 1–5 cho năm chiều:

| Dimension | 1 — Thấp | 3 — Trung bình | 5 — Rất cao |
|---|---|---|---|
| **Impact** | Ảnh hưởng nhỏ, dễ workaround | Một journey/service bị suy giảm | Critical journey, data/security hoặc nhiều service bị ảnh hưởng |
| **Recurrence** | Hiếm, chưa lặp | Lặp vài lần trong kỳ đo | Lặp thường xuyên hoặc tái phát sau mitigation |
| **Exposure** | Scope hẹp, blast radius giới hạn | Nhiều cohort hoặc một region | Nhiều region/tenant hoặc dependency trọng yếu |
| **Detection gap** | Phát hiện sớm, scope rõ | Có độ trễ hoặc alert thiếu context | Phát hiện muộn, customer phát hiện trước, không có signal hữu ích |
| **Recovery gap** | Phục hồi nhanh, có tested path | Cần phối hợp hoặc workaround | Không có recovery path đã thử, vượt RTO/RPO hoặc risk kéo dài |

Công thức minh họa:

```text
Risk Priority Score =
  0.30 × Impact
+ 0.25 × Recurrence
+ 0.15 × Exposure
+ 0.15 × Detection Gap
+ 0.15 × Recovery Gap

Mỗi dimension có giá trị 1–5, do đó tổng điểm cũng nằm trong khoảng 1–5.
```

Công thức giúp so sánh có cấu trúc, không tạo ra độ chính xác khoa học giả. Lưu từng dimension và rationale, không chỉ lưu tổng điểm.

### 6.1. Hard gates vượt qua điểm số

Không để weighted score làm giảm ưu tiên của một số rủi ro. Đưa thẳng vào review ưu tiên cao khi có:

- Data loss/corruption hoặc integrity chưa được xác minh;
- Security/privacy exposure;
- Critical service không có recovery path;
- Regulatory/legal obligation hoặc deadline bắt buộc;
- Rủi ro vượt risk appetite đã phê duyệt;
- Incident có khả năng lan rộng hoặc gây safety impact.

Hard gate là lý do bắt buộc đánh giá; việc chấp nhận risk vẫn thuộc authority được chỉ định.

## 7. Thêm confidence và effort vào quyết định đầu tư

Risk score trả lời “rủi ro lớn đến đâu?”, không trả lời “giải pháp có chắc hiệu quả không?” hoặc “cần bao nhiêu công sức?”.

Với mỗi initiative, ghi thêm:

- **Evidence confidence:** high/medium/low;
- **Expected risk reduction:** mức giảm recurrence/impact dự kiến;
- **Effort:** engineering, operations, security, data và support capacity;
- **Time to benefit:** khi nào control tạo hiệu quả;
- **Dependencies:** platform, vendor, architecture, policy hoặc funding;
- **Reversibility:** khả năng rollback initiative;
- **Residual risk:** rủi ro còn lại sau khi hoàn tất.

Ưu tiên initiative có risk reduction cao, evidence đủ tốt và khả năng triển khai thực tế. Với initiative confidence thấp nhưng risk cao, có thể ưu tiên một discovery/spike ngắn để thu thập evidence trước khi đầu tư lớn.

## 8. Từ incident sang systemic cause

Postmortem cần tìm điều kiện hệ thống khiến incident có thể xảy ra và khó phát hiện/phục hồi. Tránh dừng ở mô tả “operator chạy sai lệnh” hoặc “developer quên kiểm tra”.

Các lớp nguyên nhân cần xem xét:

- Architecture: coupling, single point of failure, shared bottleneck;
- Capacity: headroom, quota, connection/worker limits;
- Change safety: canary, compatibility, rollback readiness;
- Observability: missing SLI, stale telemetry, poor correlation;
- Automation: retry storm, unsafe defaults, broad permissions;
- Process: unclear ownership, escalation, approval, handoff;
- Data: idempotency, reconciliation, backup/restore;
- People/coverage: training, fatigue, skill gaps, on-call design;
- External dependencies: provider limits, failover contract, escalation path.

Một incident có thể có nhiều contributing factors. Ghi cả detection gap và recovery gap, không chỉ trigger ban đầu.

## 9. Chọn loại control phù hợp với failure mode

Không phải mọi incident lặp lại đều cần thêm alert hoặc thêm người review.

| Loại control | Khi phù hợp | Ví dụ |
|---|---|---|
| **Prevention** | Có thể loại bỏ điều kiện gây lỗi | Schema compatibility, validation, capacity guardrail |
| **Early detection** | Lỗi khó ngăn hoàn toàn nhưng có signal sớm | SLI alert, synthetic journey, anomaly detection |
| **Containment** | Cần giới hạn blast radius | Bulkhead, tenant isolation, canary pause |
| **Safe degradation** | Giữ critical journey khi dependency lỗi | Read-only, feature fallback, load shedding |
| **Recovery** | Cần phục hồi có kiểm soát | Tested rollback, restore, reconciliation |
| **Coordination** | Lỗi xử lý chậm do role/process | IC coverage, handoff, escalation, runbook |
| **Learning** | Gap tái diễn vì không theo dõi action | Corrective action governance, game day |

Chọn control theo cơ chế và bằng chứng. Một alert mới không sửa được connection pool exhaustion; tăng pool limit không giải quyết được leak hoặc unbounded concurrency.

## 10. Viết initiative theo outcome, không theo activity

Một initiative cần mô tả thay đổi mong muốn trong hệ thống và bằng chứng nghiệm thu.

Ví dụ chưa đủ: “Cải thiện monitoring checkout”.

Ví dụ tốt hơn: “Phát hiện connection-pool saturation trước khi checkout 5xx vượt SLO, bằng metric pool acquisition wait theo version và alert có runbook; xác minh qua load test và game day”.

Mỗi initiative cần:

- Problem/failure mode;
- Baseline;
- Target outcome;
- Control/change;
- Owner và contributors;
- Effort/cost;
- Dependencies;
- Milestones;
- Acceptance criteria;
- Measurement window;
- Residual risk;
- Rollback/exit plan.

## 11. Xếp hạng portfolio

Sau risk score và hard gates, dùng các tiêu chí sau để chọn thứ tự:

1. Expected risk reduction;
2. Evidence confidence;
3. Time to benefit;
4. Effort/cost và available capacity;
5. Dependency/blocker;
6. Reuse across services;
7. Reversibility và operational burden;
8. Alignment với SLO/business/regulatory priority.

Không cộng một điểm “strategic” mơ hồ để hợp thức hóa initiative đã được ưa thích từ trước. Nếu ưu tiên thay đổi vì leadership commitment hoặc deadline, ghi rõ rationale.

### 11.1. Phân biệt quick win và foundational work

Quick win có thể giảm risk sớm nhưng không nên chiếm hết capacity. Foundational work như telemetry contract, service ownership, recovery automation và platform isolation có thể tốn lâu hơn nhưng giảm risk cho nhiều service.

Dành capacity cho cả immediate risk reduction và structural improvements. Tránh roadmap chỉ có các ticket nhỏ dễ đóng nhưng không thay đổi failure modes.

## 12. Ví dụ chấm điểm một failure mode

Giả sử checkout gặp recurring connection-pool exhaustion:

| Dimension | Score | Rationale |
|---|---:|---|
| Impact | 4 | Checkout critical journey bị suy giảm |
| Recurrence | 5 | Tái diễn ba lần trong 90 ngày |
| Exposure | 3 | Một region nhưng nhiều tenant |
| Detection gap | 4 | Pool wait chưa có alert hữu ích |
| Recovery gap | 3 | Có rollback nhưng config compatibility chưa test |

Tính điểm:

```text
0.30×4 + 0.25×5 + 0.15×3 + 0.15×4 + 0.15×3
= 1.20 + 1.25 + 0.45 + 0.60 + 0.45
= 3.95 / 5
```

Điểm 3,95 cho thấy cần ưu tiên review. Initiative có thể gồm pool saturation SLI, bounded concurrency, load test, config validation, canary guardrail và tested rollback. Cần xác minh liệu recurring symptom cùng một cause hay nhiều contributing factors trước khi chọn permanent fix.

## 13. Xây dựng backlog từ postmortem và operational signals

Nguồn initiative không chỉ là postmortem:

- Incident recurrence clusters;
- SLO/error budget burn;
- Alert noise và missed detection;
- Runbook gaps;
- Game-day findings;
- Change failure/rollback metrics;
- Capacity forecasts;
- Dependency/provider review;
- Security/data risk assessments;
- Customer/support feedback;
- Audit and compliance findings;
- Near misses và controlled failure tests.

Mỗi finding cần liên kết tới incident/evidence hoặc risk assessment. Gộp các action trùng lặp thành một initiative có outcome chung; giữ liên kết ngược để không mất traceability.

## 14. Thiết kế roadmap 30/60/90 ngày

### 0–30 ngày: ổn định và loại bỏ rủi ro cấp bách

Mục tiêu là hiểu baseline, đóng các gap nguy hiểm và giảm recurrence nhanh.

- Chuẩn hóa incident taxonomy và liên kết recurring failure modes;
- Xác nhận ownership/on-call/escalation cho critical services;
- Xử lý hard-gate risks: data/security/recovery gaps;
- Bổ sung missing alerts cho critical SLI và saturation;
- Sửa runbook lỗi thời hoặc thiếu stop conditions;
- Xác định temporary mitigations, owner và expiry;
- Chọn 3–5 initiative có risk reduction cao và dependency thấp;
- Thiết lập dashboard baseline và review cadence.

Deliverables: prioritized risk register, incident baseline, top recurring clusters, critical runbook fixes và roadmap đã được owner phê duyệt.

### 31–60 ngày: xử lý nguyên nhân hệ thống

Mục tiêu là chuyển từ workaround sang controls bền vững.

- Sửa architecture/capacity/config gây recurrence;
- Thêm canary/progressive rollout và compatibility checks;
- Tách failure domains bằng bulkhead/circuit breaker/quotas;
- Thiết kế graceful degradation cho critical journeys;
- Kiểm thử rollback/restore/reconciliation;
- Cải thiện structured logs, traces và SLI coverage;
- Đào tạo IC, scribe, service owner và operations;
- Chạy tabletop/game day cho failure modes ưu tiên.

Deliverables: permanent fixes, control tests, runbook/monitoring updates, evidence từ exercise và action tracking.

### 61–90 ngày: tự động hóa và xác minh resilience

Mục tiêu là giảm thao tác thủ công và chứng minh control hoạt động.

- Tự động hóa guardrails, safe rollback và bounded remediation;
- Áp dụng approval policy cho mutation automation;
- Kiểm tra failover, recovery và data reconciliation;
- Đo recurrence và user impact sau permanent fixes;
- Xác minh corrective actions bằng retest;
- Review residual risks và chấp nhận/giảm thiểu theo authority;
- Chuyển controls vào service ownership và release process.

Deliverables: verified resilience controls, automation audit, updated SLO/alert, residual risk decisions và next-quarter roadmap.

## 15. Roadmap theo quý: từ dự án sang năng lực vận hành

Sau 90 ngày, duy trì chu kỳ quý:

| Giai đoạn | Trọng tâm | Kết quả |
|---|---|---|
| Q1 | Baseline, taxonomy, hardening critical gaps | Biết risk và giảm exposure cấp bách |
| Q2 | Systemic fixes, dependency isolation, recovery tests | Giảm failure recurrence và blast radius |
| Q3 | Automation, resilience/game days, adoption | Control được kiểm chứng và dùng thường xuyên |
| Q4 | Optimize, retire temporary controls, refresh priorities | Giảm operational debt, roadmap mới theo risk |

Đây là khung tham khảo. Không ép tất cả service vào cùng một lịch nếu criticality, architecture hoặc regulatory deadlines khác nhau.

## 16. Chọn pilot service và mở rộng

Bắt đầu với một số service có đủ ownership, incident history và khả năng đo. Pilot nên đại diện cho failure modes quan trọng nhưng có môi trường đủ an toàn để thử.

Tiêu chí chọn pilot:

- User/business criticality;
- Recurring incident volume/impact;
- Data/security/recovery risk;
- Owner và team capacity;
- Telemetry quality;
- Dependency complexity;
- Khả năng test trong staging/sandbox;
- Reuse potential cho service khác.

Sau pilot, ghi rõ controls nào dùng chung được, controls nào phụ thuộc domain và chi phí vận hành phát sinh. Không nhân rộng một control chỉ vì nó thành công trong một architecture khác.

## 17. Ownership và governance

Một mô hình trách nhiệm tham khảo:

| Vai trò | Trách nhiệm |
|---|---|
| Executive sponsor | Bảo trợ mục tiêu, capacity và risk decisions vượt thẩm quyền |
| Reliability/Incident program owner | Quản lý portfolio, baseline, governance và reporting |
| Service owner | Chịu trách nhiệm reliability outcome của service |
| Technical lead | Thiết kế/triển khai controls và technical validation |
| Operations/on-call lead | Runbook, monitoring, coverage và operational adoption |
| Security/Data owner | Review controls liên quan security, privacy và data integrity |
| Product/Business owner | Xác định critical journeys và impact tolerance |
| Finance/Platform owner | Capacity, shared platform investment và cost |
| Risk authority | Chấp nhận residual risk theo policy |

Mỗi initiative có một accountable owner. Có thể có nhiều contributors nhưng không chia ownership đến mức không ai chịu trách nhiệm kết quả.

## 18. Capacity, dependencies và funding

Roadmap cần thể hiện capacity thực tế:

- Engineering/operations effort;
- On-call load và support capacity;
- Platform/vendor dependency;
- Maintenance window/change freeze;
- Data migration/recovery constraints;
- Security/privacy/legal review;
- Training và time dành cho exercise;
- License/infra cost;
- Opportunity cost và work phải hoãn.

Nếu initiative không có capacity hoặc dependency owner, đánh dấu blocked và nêu quyết định cần thiết. Không đưa tất cả vào “committed” chỉ để làm roadmap trông đầy đủ.

### 18.1. Reserve capacity cho incident learning

Dành một phần capacity có kế hoạch cho recurring-risk reduction và postmortem actions. Nếu toàn bộ capacity bị feature delivery chiếm, corrective actions sẽ tồn đọng và recurrence tiếp tục.

Tỷ lệ reserve nên do tổ chức quyết định dựa trên incident load, risk và team capacity; không áp một con số cố định cho mọi team.

## 19. Đo lường kết quả và tránh vanity metrics

Các metric nên gắn với outcome:

| Metric | Điều nó cho biết | Pitfall cần tránh |
|---|---|---|
| Repeat incident rate | Tỷ lệ incident thuộc failure mode đã gặp | Cần taxonomy và denominator nhất quán |
| Recurrence interval | Thời gian giữa các lần tái diễn | Cần nhóm đúng failure mode |
| Customer impact minutes | Thời gian × số người dùng bị ảnh hưởng | Cần định nghĩa impact/ước lượng |
| SLO burn | Mức tiêu thụ error budget | Không thay thế data/security impact |
| MTTD/MTTA/MTTM/MTTR | Thời gian các giai đoạn response | Định nghĩa start/end nhất quán |
| Mitigation effectiveness | Tỷ lệ mitigation thực sự giảm symptom | Tách applied khỏi effective |
| Reopen rate | Incident mở lại sau resolve | Xem điều kiện resolve |
| Corrective action verification | Action được retest và chứng minh | Không tính ticket closed đơn thuần |
| Resilience test coverage | Critical failure modes đã được thử | Đếm test pass không đủ nếu scope hẹp |
| Runbook freshness | Runbook được review/test còn hiệu lực | Review date không thay thế functional test |
| Residual risk age | Rủi ro tồn tại chưa xử lý bao lâu | Cần authority và expiry |
| Change failure rate | Thay đổi gây incident/rollback | Phân loại severity và exposure |

Luôn segment theo service, severity, failure mode và workload. Một service traffic tăng gấp đôi có thể có incident count tăng nhưng incident rate giảm; raw count không đủ.

## 20. Dùng SLO và error budget để điều chỉnh ưu tiên

SLO cho biết mức độ tin cậy cần đạt. Error budget burn có thể giúp xác định khi nào cần tạm giảm feature delivery để xử lý reliability risk.

Một quy trình tham khảo:

1. Review SLO và error budget theo critical journey;
2. Xác định service đang burn nhanh hoặc thường xuyên vi phạm;
3. Liên kết burn với failure modes và incidents;
4. Chọn initiative giảm risk tương ứng;
5. Định nghĩa guardrail khi budget thấp;
6. Theo dõi hiệu quả sau thay đổi;
7. Chỉ nới guardrail khi evidence và authority cho phép.

Không dùng SLO availability để bỏ qua data correctness, security hoặc privacy. Những dimension đó cần controls và risk indicators riêng.

## 21. Governance cadence

| Cadence | Cuộc họp/review | Đầu ra |
|---|---|---|
| Hàng tuần | Service reliability review | Top risks, incident trends, blocked actions |
| Hai tuần/lần | Initiative delivery review | Milestones, dependencies, scope changes |
| Hàng tháng | Reliability steering | Portfolio reprioritization, capacity/risk decisions |
| Hàng quý | Roadmap and resilience review | Outcome, residual risk, next-quarter priorities |
| Sau incident lớn | Postmortem/action review | Findings, owners, verified corrective actions |
| Sau game day | Exercise/AAR review | Capability gaps và retest plan |

Giữ meeting ngắn và dựa trên decision. Nếu không cần quyết định, dùng async report. Mỗi review cần record decision, owner và due/checkpoint.

## 22. Quản lý corrective action backlog

Một action backlog tốt phân biệt:

- Immediate containment;
- Permanent corrective action;
- Preventive control;
- Detection improvement;
- Recovery improvement;
- Documentation/training;
- Accepted residual risk.

Mỗi item cần severity/risk, source incident, owner, due date, dependencies, effort, acceptance criteria, verification evidence và status. Có thể dùng status: Proposed, Triaged, Approved, In Progress, Blocked, Implemented, Verified, Deferred hoặc Risk Accepted.

Không đóng item khi chỉ hoàn tất code/documentation. Chỉ chuyển Verified sau khi test/metric/exercise xác nhận outcome. Nếu deferred, ghi authority, rationale, expiry và review date.

## 23. Quản lý temporary mitigations và operational debt

Temporary mitigation thường giúp giảm impact ngay nhưng tạo chi phí và rủi ro mới:

- Feature flag bị tắt lâu;
- Traffic restriction làm giảm capacity;
- Retry limit tạm thời;
- Manual reconciliation;
- Extra alert/noisy dashboard;
- Access break-glass còn mở;
- Runbook workaround không được cập nhật.

Mỗi mitigation cần owner, scope, state, side effects, expiry/review, permanent fix và rollback/removal plan. Roadmap phải có initiative dọn temporary controls để không biến workaround thành kiến trúc vĩnh viễn.

## 24. Quản lý thay đổi và adoption

Resilience control chỉ có giá trị nếu được đưa vào workflow hàng ngày:

- Change template yêu cầu risk/rollback plan;
- Release pipeline có canary guardrails;
- Service catalog có owner/on-call/escalation;
- Runbook được liên kết từ alert;
- Postmortem tạo corrective action có tracking;
- Game-day findings được đưa vào roadmap;
- Deployment checklist kiểm tra SLI/telemetry;
- Automation dùng approval/least privilege;
- Onboarding dạy role, tools và handoff;
- Service review định kỳ xem recurrence và residual risk.

Adoption cần training, communication và feedback. Hỏi đội vận hành xem control có usable trong incident hay tạo thêm bước cản trở. Điều chỉnh dựa trên exercise và incident evidence.

## 25. Ví dụ roadmap cho recurring checkout connection-pool exhaustion

### 25.1. Problem statement

Trong 90 ngày, checkout có ba incident liên quan connection-pool exhaustion. Các lần xảy ra sau rollout hoặc traffic burst. Pool wait tăng trước khi 5xx tăng; alert hiện tại tập trung vào CPU và không cảnh báo pool acquisition wait.

### 25.2. Initiative portfolio

| Priority | Initiative | Outcome | Owner role | Horizon |
|---|---|---|---|---|
| P0 | Alert pool wait và saturation theo version | Phát hiện trước user-facing error | Observability owner | 0–30 ngày |
| P0 | Guardrail pause canary khi pool wait vượt threshold | Giảm blast radius | Release/platform owner | 0–30 ngày |
| P1 | Load test concurrency và connection budget | Xác định safe capacity | Service technical lead | 31–60 ngày |
| P1 | Bounded concurrency và bulkhead cho DB work | Tránh pool exhaustion lan rộng | Checkout owner | 31–60 ngày |
| P1 | Tested config rollback/compatibility | Phục hồi nhanh, an toàn | Service + DBA | 31–60 ngày |
| P2 | Automated remediation có approval/guardrails | Giảm thao tác thủ công | Platform automation owner | 61–90 ngày |
| P2 | Game day dependency timeout/pool exhaustion | Xác minh response/recovery | Incident program owner | 61–90 ngày |

### 25.3. Acceptance criteria

- Pool wait metric có histogram, labels và dashboard đúng;
- Alert có scope/version, runbook và owner;
- Canary pause được thử trong staging với threshold đã duyệt;
- Load test chứng minh concurrency limit dưới connection budget;
- Rollback config đã kiểm tra compatibility và validation;
- Game day xác nhận IC, scribe, escalation và mitigation;
- Repeat incident rate và customer impact được review sau 1–2 quý.

Không tuyên bố thành công chỉ vì số incident giảm trong một tháng có traffic thấp. So sánh cùng failure mode, exposure và workload; kiểm tra control có được kích hoạt đúng khi thử nghiệm hay không.

## 26. Mẫu risk and initiative register

```yaml
portfolio: incident-reliability-roadmap
review_period: quarterly

risk_items:
  - risk_id: RISK-CHK-001
    service: checkout-api
    failure_mode: database_connection_pool_exhaustion
    recurrence_window_days: 90
    incident_refs:
      - INC-EX-101
      - INC-EX-114
      - INC-EX-127
    scores:
      impact: 4
      recurrence: 5
      exposure: 3
      detection_gap: 4
      recovery_gap: 3
    weighted_score: 3.95
    confidence: high
    hard_gate: false
    accountable_owner: checkout-service-owner

initiatives:
  - initiative_id: INIT-OBS-001
    risk_ref: RISK-CHK-001
    outcome: detect_pool_saturation_before_checkout_errors
    owner_role: observability-owner
    priority: P0
    horizon: days_0_30
    status: proposed
    acceptance:
      - pool_wait_histogram_available
      - alert_has_runbook_and_owner
      - staging_trigger_test_passed
    measure:
      - time_to_detect
      - pool_wait_before_user_error
    dependencies:
      - metric_instrumentation
```

Đây là cấu trúc tham khảo. Dùng schema, status và naming convention được tổ chức phê duyệt; không đưa ID giả lập vào production record.

## 27. Mẫu one-page roadmap

```markdown
# Incident Reliability Adoption Roadmap

- Service/portfolio:
- Sponsor:
- Accountable owner:
- Baseline period:
- Last review:
- Next review:

## Outcomes
- Reduce repeat failure modes:
- Reduce user/customer impact:
- Improve safe recovery:
- Improve detection/coordination:

## Top risks
| Risk/failure mode | Score/hard gate | Evidence/confidence | Owner |
|---|---|---|---|

## Initiatives
| Priority | Initiative/outcome | Owner | Horizon | Effort | Dependency | Acceptance |
|---|---|---|---|---|---|---|

## Measures
- Baseline:
- Target:
- Measurement window:
- Segmentation:
- Data source:

## Decisions and residual risks
- Approved:
- Deferred:
- Risk accepted by:
- Expiry/review:
- Escalations:

## Governance
- Weekly review:
- Monthly steering:
- Quarterly replan:
```

## 28. Kiểm tra roadmap trước khi phê duyệt

- [ ] Baseline có period, denominator, severity và source rõ;
- [ ] Incident taxonomy phân biệt symptom với failure mode;
- [ ] Recurrence clusters có evidence và confidence;
- [ ] Hard-gate risks được đưa vào review;
- [ ] Risk score có rationale từng dimension;
- [ ] Effort, dependencies và time-to-benefit được ước lượng;
- [ ] Initiative mô tả outcome, không chỉ activity;
- [ ] Mỗi initiative có accountable owner;
- [ ] Acceptance criteria và verification method cụ thể;
- [ ] Roadmap cân bằng prevention, detection, containment và recovery;
- [ ] Có capacity cho corrective actions và resilience work;
- [ ] SLO/error budget được dùng cùng data/security risk;
- [ ] Temporary mitigations có expiry/removal plan;
- [ ] Governance cadence và decision authority rõ;
- [ ] Metrics có denominator, segmentation và review window;
- [ ] Pilot có thể đo và có điều kiện mở rộng;
- [ ] Deferred/accepted risks có authority, rationale và expiry;
- [ ] Kết quả được retest qua incident, test hoặc game day.

**Ghi nhớ:** Roadmap tốt bắt đầu từ incident evidence và risk có thể so sánh, sau đó chọn controls giải quyết đúng failure mode. Ưu tiên hard-gate risks, recurring high-impact failures và các gap làm detection/recovery chậm. Chia việc thành các giai đoạn có owner, dependency, acceptance criteria và measurement window; duy trì review để chứng minh recurrence và impact thực sự giảm, thay vì chỉ đếm số action đã đóng.
