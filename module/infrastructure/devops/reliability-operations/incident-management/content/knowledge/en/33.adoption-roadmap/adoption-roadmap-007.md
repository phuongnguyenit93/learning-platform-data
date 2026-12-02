# Kết hợp đánh giá mức sẵn sàng với nhịp thay đổi và mục tiêu tin cậy

Một tổ chức có thể muốn áp dụng Incident Management đồng loạt: chuẩn hóa severity, triển khai Incident Commander, cập nhật runbook, đặt SLO, yêu cầu postmortem và tổ chức Game Day trong cùng một quý. Nhưng các service không có cùng mức độ criticality, cùng năng lực on-call, cùng chất lượng telemetry hay cùng tốc độ thay đổi. Một service thanh toán có release mỗi ngày, nhiều dependency và yêu cầu integrity cao cần lộ trình khác với một service nội bộ ít thay đổi. Nếu áp dụng cùng một checklist và cùng một nhịp cho tất cả, nhóm chưa sẵn sàng có thể bị quá tải, còn service có rủi ro cao lại không được ưu tiên đúng mức.

Ngược lại, chỉ chờ đến khi mọi thứ “sẵn sàng hoàn hảo” mới bắt đầu cũng khiến tổ chức không tiến bộ. Readiness không phải trạng thái đạt một lần rồi giữ mãi; nó thay đổi theo kiến trúc, nhân sự, dependency, volume và nhịp release. Mục tiêu tin cậy cũng không thể tách khỏi quyết định thay đổi: khi service tiêu thụ error budget nhanh, tiếp tục tăng change volume mà không giảm risk có thể làm customer impact tăng thêm.

**Lộ trình áp dụng hiệu quả phải ghép ba tín hiệu: mức sẵn sàng vận hành, nhịp và rủi ro thay đổi, cùng mục tiêu tin cậy của service.** Từ đó tổ chức chọn phạm vi, thứ tự, tốc độ triển khai, readiness gates và mức hỗ trợ phù hợp; đo kết quả; rồi điều chỉnh khi evidence thay đổi.

Bài thuộc chương **Lộ trình áp dụng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; đồng thời rèn truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào **kết hợp đánh giá mức sẵn sàng với nhịp thay đổi và mục tiêu tin cậy** để triển khai năng lực incident management theo thứ tự phù hợp với rủi ro và khả năng hấp thụ thay đổi của từng service.

> **Nguyên tắc:** Không dùng một điểm readiness tổng hợp để che giấu một control critical đang thiếu. Tăng tốc khi evidence cho thấy đội có thể vận hành an toàn; giảm nhịp hoặc thêm guardrails khi change risk, incident load hoặc error-budget burn tăng. Mọi ngưỡng phải được định nghĩa theo service và policy, không lấy con số ví dụ làm chuẩn chung.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích mối quan hệ giữa readiness, change cadence/change risk và reliability objectives.
2. Đánh giá readiness ở cấp service, team và tổ chức bằng evidence.
3. Phân biệt capability gap, adoption gap và reliability risk.
4. Xác định SLI, SLO, error budget và customer impact phù hợp với service.
5. Đánh giá change volume, change complexity, blast radius và rollback readiness.
6. Chọn thứ tự áp dụng theo criticality, risk exposure và khả năng hấp thụ thay đổi.
7. Thiết kế readiness gates cho incident roles, alerting, runbooks, communication và recovery.
8. Dùng progressive adoption, pilot, canary và rollout waves để giảm rủi ro.
9. Điều chỉnh release/change cadence khi error budget burn hoặc incident load tăng.
10. Xây dựng roadmap 30/60/90 ngày và kế hoạch theo quý có owner.
11. Định nghĩa leading/lagging indicators để đo adoption và effectiveness.
12. Quản trị exception, risk acceptance, dependency và continuous improvement.
13. Facilitate review để quyết định accelerate, continue, hold hoặc rollback adoption.
14. Tạo một adoption plan có thể thực hiện, đo lường và điều chỉnh theo evidence.

## 1. Ba trục phải được xem cùng nhau

### Trục 1 — Operational readiness

Service và đội ngũ có khả năng phát hiện, điều phối, giảm thiểu và phục hồi incident hay không?

Ví dụ:
- ownership và on-call coverage;
- alert quality và telemetry coverage;
- severity/incident command process;
- runbook và access readiness;
- communication/escalation;
- technical và business recovery verification;
- postmortem và corrective-action governance;
- exercise/training.

### Trục 2 — Change cadence và change risk

Service thay đổi thường xuyên đến đâu, và mỗi thay đổi có thể tác động rộng tới mức nào?

Ví dụ:
- deployments/config/feature flags mỗi ngày hoặc mỗi tuần;
- schema/data migrations;
- infrastructure/platform upgrades;
- dependency/vendor changes;
- rollout strategy;
- change failure rate;
- rollback/forward-fix capability;
- blast radius và coupling.

### Trục 3 — Reliability objectives

Service cần đạt chất lượng và độ sẵn sàng nào để đáp ứng user/business?

Ví dụ:
- availability/latency/error SLO;
- data integrity và durability;
- recovery time/data loss objectives;
- critical journey completion;
- security/privacy obligations;
- customer/contractual commitments;
- error-budget policy.

### Vì sao cần ghép ba trục?

| Readiness | Change risk/cadence | Reliability state | Hướng triển khai |
| --- | --- | --- | --- |
| Thấp | Cao | Error budget burn cao | Ưu tiên guardrails, giảm exposure, tăng hỗ trợ; không rollout quy trình phức tạp cùng lúc. |
| Cao | Cao | SLO ổn định | Có thể pilot/rollout nhanh hơn với canary, observability và rollback rõ. |
| Thấp | Thấp | Impact thấp | Bắt đầu từ capability cơ bản, coaching và template đơn giản. |
| Cao | Thấp | SLO ổn định | Chuẩn hóa, tự động hóa và chia sẻ practices. |
| Trung bình | Cao | Error budget còn nhưng burn tăng | Tạm giữ wave mới, xử lý change risk và gaps đang lộ ra. |
| Trung bình | Trung bình | Reliability đạt mục tiêu | Rollout theo service tier, review định kỳ và tăng dần scope. |

Bảng là định hướng ra quyết định, không phải ma trận severity cố định. Service có security/data integrity risk cao vẫn cần controls mạnh ngay cả khi availability SLO đang tốt.

## 2. Đánh giá readiness ở cấp service

Readiness cần được đánh giá bằng khả năng thực hiện, không chỉ sự tồn tại của tài liệu.

### Các chiều đánh giá

| Dimension | Câu hỏi | Evidence |
| --- | --- | --- |
| Ownership | Có Service Owner, backup và dependency owner? | Service catalog, roster, escalation test. |
| Detection | Critical failure modes có signal và alert hữu ích? | SLI, alert test, coverage, freshness. |
| Incident command | Có severity, IC succession và role model? | Incident records, tabletop, command drill. |
| Response | Responder có runbook, access và authority? | Walkthrough, JIT/access drill, action audit. |
| Communication | Có channel, update cadence và stakeholder map? | Communications drill, update samples. |
| Recovery | Technical/business recovery có tiêu chí? | Restore, failover, reconciliation exercise. |
| Learning | Postmortem actions có owner và verification? | Action tracker, closure evidence. |
| Resilience | Fallback hoạt động khi monitoring/identity/channel mất? | Game Day, fallback test. |
| Change safety | Deployment/canary/rollback có guardrails? | Pipeline evidence, change records, rollback drill. |
| Measurement | SLI/SLO/error budget và impact metrics có owner? | Metric contract, dashboard, review record. |

### Thang readiness tham khảo

- **R0 — Unknown:** chưa có evidence đủ để đánh giá.
- **R1 — Ad hoc:** phụ thuộc cá nhân, thiếu quy trình ổn định.
- **R2 — Defined:** process và ownership được mô tả, nhưng test/coverage chưa đầy đủ.
- **R3 — Practiced:** workflow được dùng và diễn tập, có evidence.
- **R4 — Measured and improving:** control được đo hiệu quả, có feedback và cải tiến liên tục.

Không gán R4 chỉ vì có dashboard hoặc policy. Cần chứng minh control hoạt động và được cải thiện theo kết quả.

## 3. Đánh giá readiness ở cấp team và tổ chức

Service có thể có runbook tốt nhưng thiếu người trực hoặc không có authority ngoài giờ.

### Team readiness

- on-call roster primary/secondary;
- training và role familiarity;
- ability to hand off;
- workload và fatigue;
- access/approval coverage;
- incident command practice;
- postmortem facilitation;
- cross-team communication;
- business/domain support.

### Organizational readiness

- severity policy và escalation authority;
- executive/business decision path;
- security/privacy/legal engagement;
- central incident coordination;
- tooling/platform ownership;
- corrective-action funding;
- shared service/dependency ownership;
- vendor escalation;
- exercise calendar;
- learning and reporting culture.

### Tránh điểm trung bình gây hiểu nhầm

Một service có thể đạt:
- ownership R4;
- detection R3;
- access R1;
- recovery R0.

Không nên lấy trung bình thành R2 và gọi là “đã defined”. Access và recovery đang là gaps critical. Báo dimension-level profile và critical blockers riêng.

## 4. Change cadence không chỉ là số lần deploy

Hai service có cùng 20 deployments/tháng nhưng change risk khác nhau.

### Những yếu tố cần đo

- số changes/deployments;
- size/complexity của change;
- số component/service bị chạm;
- data/schema impact;
- dependency coupling;
- blast radius;
- rollout duration;
- canary/feature flag coverage;
- rollback/forward-fix complexity;
- approval/verification;
- change failure rate và recovery time;
- concurrent changes;
- change freeze/peak business periods.

### Change classes

| Class | Mô tả | Ví dụ |
| --- | --- | --- |
| **C0 — Routine/low risk** | Thay đổi nhỏ, có automation và rollback đã chứng minh. | Documentation, safe config trong giới hạn. |
| **C1 — Standard** | Change có test/approval/observability rõ. | Normal service deployment qua pipeline. |
| **C2 — Elevated** | Nhiều dependency, data/config impact hoặc rollback phức tạp. | Database migration, cross-service change. |
| **C3 — Critical/high blast radius** | Có thể gây outage lớn, data loss hoặc security impact. | Identity/network/core payment architecture change. |

Classification theo risk thực tế và policy. Một “routine deployment” có thể thành elevated nếu thay đổi default, blast radius hoặc recovery path.

## 5. Reliability objectives: SLI, SLO và error budget

### SLI

Service Level Indicator là phép đo chất lượng quan sát được từ góc nhìn user hoặc system contract, ví dụ:
- successful request ratio;
- latency percentile;
- checkout completion;
- queue delivery within time;
- data correctness;
- recovery success.

### SLO

Service Level Objective là mục tiêu cho SLI trong một time window. SLO phải gắn với journey, population, measurement window và exclusions.

### Error budget

Error budget là phần không đạt SLO mà service có thể tiêu thụ trong kỳ mục tiêu. Nó giúp cân bằng reliability work với change velocity.

Nếu SLO availability là 99,9% trong một cửa sổ nhất định, error budget biểu diễn mức downtime/error allowance tương ứng theo định nghĩa SLI. Cách tính phải theo contract thực tế; không trộn request-based SLO với time-based availability.

### Không chỉ đo availability

Một service trả HTTP 200 nhưng ghi sai transaction có thể đạt availability SLO mà vẫn gây business harm. Với payment, identity, data pipeline hoặc workflow critical, cần SLI về correctness, durability, timeliness hoặc business completion.

## 6. Error-budget policy và nhịp thay đổi

Error budget không phải công cụ trừng phạt team. Nó là tín hiệu để điều chỉnh risk-taking và ưu tiên reliability work.

### Các trạng thái tham khảo

- **Healthy budget:** burn trong phạm vi policy; change cadence có thể theo kế hoạch.
- **Elevated burn:** burn rate tăng; review changes gần đây, tăng canary/observation, giảm concurrent changes.
- **Budget exhausted:** áp dụng policy đã thống nhất, ưu tiên reliability remediation và hạn chế changes không thiết yếu.
- **Rapid burn / active incident:** response policy ưu tiên containment/recovery; dừng hoặc rollback change khi evidence/authority hỗ trợ.

### Cần định nghĩa trước

- burn-rate windows và alert thresholds;
- ai quyết định hold/freeze;
- change nào được exempt;
- emergency change path;
- tiêu chí resume;
- risk acceptance authority;
- cách xem xét customer/business commitments;
- cách xử lý SLO measurement gaps.

Không áp dụng “đóng băng mọi deployment” một cách máy móc. Có thể cần deploy fix để phục hồi reliability. Quyết định phải dựa trên change risk, expected risk reduction và policy.

## 7. Change risk và reliability risk có thể tương tác

Một change có thể:
- tăng failure likelihood;
- tăng blast radius;
- làm giảm khả năng phát hiện;
- làm rollback khó hơn;
- thay đổi dependency hoặc recovery semantics;
- cải thiện reliability bằng cách loại bỏ known failure mode.

Do đó, không phải mọi change đều làm giảm reliability. Một patch sửa lỗi critical có thể cần được triển khai nhanh nhưng phải có verification và rollback plan phù hợp.

### Risk assessment nhanh

| Câu hỏi | Tín hiệu risk |
| --- | --- |
| Change tác động bao nhiêu service/region/tenant? | Blast radius. |
| Có thay đổi schema/data semantics? | Recovery complexity. |
| Có canary/feature flag? | Exposure control. |
| Có rollback hoặc forward-fix đã test? | Reversibility. |
| Có telemetry để phát hiện regression? | Detection confidence. |
| Có dependency owner sẵn sàng? | Coordination risk. |
| Có đang gần error-budget exhaustion? | Reliability pressure. |
| Có đang trong peak/critical business window? | Impact sensitivity. |

## 8. Tạo readiness gates trước khi mở rộng adoption

Readiness gate là điều kiện cần trước khi chuyển sang một phạm vi triển khai rộng hơn.

### Gate 1 — Ownership and command

- Service Owner và backup rõ.
- On-call coverage được test.
- Severity và IC succession có.
- Decision authority được xác định.

### Gate 2 — Detection and measurement

- Critical journey có SLI/SLO hoặc impact signal phù hợp.
- Alert có owner, route và test.
- Data freshness/coverage được biết.
- Error-budget policy có owner.

### Gate 3 — Response and access

- Runbook cho failure modes critical.
- Responder có access phù hợp.
- JIT/break-glass và approval path đã test.
- Stop conditions và escalation rõ.

### Gate 4 — Recovery and communication

- Technical và business recovery criteria.
- Rollback/failover/restore có exercise phù hợp.
- Customer/business communications có owner.
- Fallback channels được kiểm tra.

### Gate 5 — Learning and improvement

- Postmortem trigger và owner.
- Action register có acceptance criteria.
- Review/verification cadence.
- Game Day hoặc tabletop theo criticality.

Không yêu cầu mọi service đạt cùng một maturity level trước khi làm bất kỳ việc gì. Nhưng không được mở rộng một capability rủi ro cao khi critical gate liên quan chưa đạt.

## 9. Readiness gate không phải checklist hình thức

Một gate cần có:
- control cần chứng minh;
- phạm vi service/environment;
- evidence được chấp nhận;
- người review/approver;
- pass/fail criteria;
- exception path;
- expiry/review date.

Ví dụ “có runbook” không đủ. Gate thực tế có thể là: “Responder không phải tác giả hoàn thành triage workflow trong sandbox; biết dừng khi transaction state unknown; link và access hoạt động; evidence được lưu.”

### Gate outcomes

- **Pass:** evidence đạt.
- **Conditional pass:** chỉ còn gap có compensating control và expiry.
- **Hold:** thiếu control critical hoặc evidence.
- **Waiver/risk accepted:** người có thẩm quyền chấp nhận residual risk trong thời hạn xác định.
- **Re-test required:** change hoặc failure khiến evidence cũ không còn phù hợp.

Waiver không biến một control chưa có thành control đã đạt.

## 10. Ghép readiness với change cadence

Readiness thấp không nhất thiết có nghĩa dừng mọi change. Nó có nghĩa chọn nhịp và loại change phù hợp với năng lực kiểm soát hiện có.

### Ví dụ

- Team chưa có rollback drill: bắt đầu bằng changes nhỏ, canary hẹp và owner trực tiếp.
- Alert coverage chưa đủ: không rollout rộng một change làm thay đổi critical path nếu chưa có compensating monitoring.
- Access approval chậm: sửa JIT/approval workflow trước khi tăng change complexity.
- Incident load cao: giảm concurrent changes, tăng observation window và ưu tiên remediation.
- Recovery đã được kiểm chứng: có thể tăng rollout waves theo evidence.

### Bảng quyết định

| Readiness | Change risk | Reliability state | Decision |
| --- | --- | --- | --- |
| R0–R1 | C2–C3 | Burn cao/unknown | Hold expansion; xử lý critical controls và tạo compensating controls. |
| R0–R1 | C0–C1 | Stable | Pilot nhỏ, có owner và support trực tiếp. |
| R2 | C1 | Stable | Controlled rollout, review sau từng wave. |
| R2–R3 | C2 | Stable | Canary, staged rollout, explicit rollback/verification. |
| R3–R4 | C2–C3 | Stable | Mở rộng có guardrails, independent review và monitoring. |
| Bất kỳ | Bất kỳ | Active incident/rapid burn | Theo incident/error-budget policy; hold risky changes, cho phép recovery fix có kiểm soát. |

Decision phải ghi rationale, owner, expiry và điều kiện đánh giá lại.

## 11. Progressive adoption: triển khai theo waves

Một roadmap tốt không bật tất cả capability cùng lúc.

### Wave 0 — Baseline

- chọn service pilot;
- xác định criticality và business journey;
- thu baseline incident/change/SLO metrics;
- đánh giá readiness dimensions;
- xác định owner và dependencies;
- chọn mục tiêu 30/60/90 ngày.

### Wave 1 — Minimum viable incident response

- severity và incident declaration;
- primary/secondary on-call;
- IC/interim IC;
- coordination channel;
- Scribe/manual timeline;
- basic impact update;
- escalation path.

### Wave 2 — Detection and recovery

- critical SLI/alert;
- runbook cho failure modes quan trọng;
- access readiness;
- mitigation/rollback verification;
- business recovery criteria;
- communication templates.

### Wave 3 — Learning and resilience

- blameless postmortem;
- action register;
- Game Day/tabletop;
- fallback communication/monitoring;
- dependency and ownership review.

### Wave 4 — Optimization and scale

- SLO/error-budget governance;
- automation;
- cross-service dependency drills;
- trend analysis;
- service-tier policy;
- scale practices sang wave tiếp theo.

Waves có thể chồng lấn. Không chờ hoàn tất mọi tài liệu trước khi thực hành incident command; cũng không mở rộng automation khi manual safety controls chưa được hiểu.

## 12. Chọn pilot service

Pilot nên tạo learning value nhưng không gây risk không cần thiết.

### Tiêu chí chọn

- service owner hợp tác và có capacity;
- business impact đủ đại diện;
- có on-call và technical evidence cơ bản;
- dependencies có thể xác định;
- change cadence vừa đủ để quan sát;
- có thể tạo sandbox/drill;
- không đang trong migration/incident lớn chưa ổn định;
- có leadership support và time allocation.

Có thể chọn một service critical để kiểm chứng high-risk controls và một service ít critical để thử quy trình adoption. Không chỉ chọn service dễ nhất vì sẽ không bộc lộ dependency phức tạp.

## 13. Segment services theo criticality và profile

Một roadmap toàn tổ chức nên phân nhóm service theo impact profile.

| Tier | Đặc điểm | Adoption emphasis |
| --- | --- | --- |
| **Tier 0 — Mission/business critical** | Data/security/financial/customer impact lớn, recovery requirements nghiêm. | Command, 24/7 coverage, recovery, access, exercises, audit. |
| **Tier 1 — High importance** | Customer-facing hoặc dependency quan trọng. | SLI/SLO, runbooks, on-call, postmortem, staged rollout. |
| **Tier 2 — Standard** | Impact giới hạn, có workaround. | Standard incident process, ownership, alert/runbook basics. |
| **Tier 3 — Internal/low criticality** | Phạm vi hẹp, business impact thấp. | Lightweight response, clear owner, escalation và learning. |

Tier là ví dụ; dùng service criticality model của tổ chức. Một service nội bộ có thể trở thành Tier 0 nếu nó là identity, DNS, deployment hoặc monitoring dependency của nhiều hệ thống.

## 14. Xác định reliability goals theo service

Reliability goals cần phản ánh user/business outcome và recovery expectations.

### Goal dimensions

- availability;
- latency;
- successful journey completion;
- correctness/data integrity;
- durability;
- queue/message timeliness;
- recovery time;
- recovery point/data loss;
- security/identity control;
- dependency availability.

### Mỗi goal cần

- SLI definition;
- SLO target/window;
- population/cohort;
- measurement source;
- exclusions;
- owner;
- alert/burn policy;
- review cadence;
- exception handling.

Không đặt SLO chỉ vì muốn có dashboard. Chọn SLI mà service team có thể giải thích và cải thiện.

## 15. Kết nối reliability goals với change policy

### Ví dụ policy logic

- Error budget healthy: change theo standard guardrails.
- Burn elevated: giảm concurrent changes, tăng canary coverage và review recent changes.
- Budget exhausted: ưu tiên reliability improvements theo policy; chỉ tiếp tục changes được exempt/approved.
- Active incident: IC/change authority phối hợp quyết định freeze, rollback hoặc recovery fix.
- Critical security/data risk: áp dụng security/data incident authority dù availability budget còn.

### Decision record

- SLO/burn state;
- change ID/type;
- expected reliability effect;
- blast radius;
- canary/rollback;
- incident load;
- decision owner/approver;
- hold/continue/accelerate rationale;
- review/expiry.

## 16. Change cadence có thể được điều chỉnh theo evidence

Cadence không chỉ là release mỗi thứ Ba hoặc mỗi tuần. Nó là tốc độ đưa changes vào production trong một profile risk cụ thể.

### Khi có thể tăng cadence

- automation và test đáng tin;
- canary phát hiện regression;
- blast radius được giới hạn;
- rollback/forward-fix được kiểm chứng;
- on-call có capacity;
- SLO/error budget ổn định;
- change failure rate và recovery time trong giới hạn;
- incident learning actions được đóng.

### Khi nên giảm hoặc tạm giữ cadence

- rapid error-budget burn;
- incident đang mở;
- change failure rate tăng;
- rollback chưa được test;
- nhiều concurrent changes gây khó xác định cause;
- staffing/on-call coverage suy giảm;
- telemetry stale/missing;
- recovery hoặc access gaps critical;
- change complexity vượt readiness.

Giảm cadence là một biện pháp quản lý exposure, không phải mục tiêu vĩnh viễn. Phải ghi rõ điều kiện resume.

## 17. Incident load và khả năng hấp thụ thay đổi

Một đội có thể có readiness tốt trên giấy nhưng đang quá tải bởi incident, support và project work.

### Tín hiệu capacity

- số incident active/concurrent;
- on-call pages per shift;
- after-hours load;
- toil và manual steps;
- postmortem/action backlog;
- staff rotation/absence;
- time available for drills;
- change concurrency;
- fatigue/hand-off quality.

### Adoption pacing

- giảm số capability mới được rollout cùng lúc;
- chia wave theo team;
- ưu tiên P0/P1 gaps;
- cung cấp coaching hoặc embedded support;
- giữ buffer cho incident response;
- không đặt deadline adoption cạnh peak business release nếu capacity không đủ.

Không dùng adoption target để tạo thêm toil khiến chính response readiness giảm.

## 18. Risk register cho roadmap

| Risk | Indicator | Mitigation | Owner |
| --- | --- | --- | --- |
| Readiness score che giấu critical gap | Dimension có R0/R1 nhưng average cao | Critical gate riêng, không chỉ average | Adoption Lead |
| Change volume quá cao | Concurrent change và change failure tăng | Staged rollout, limit concurrency | Service Owner |
| SLO không phản ánh business harm | Availability tốt nhưng transaction errors tăng | Bổ sung correctness/business SLI | Business/Data Owner |
| On-call quá tải | Page load, missed ack, fatigue | Capacity plan và escalation backup | Team Lead |
| Action backlog phình to | P1 overdue, no verification | Risk-based prioritization và funding | Engineering Lead |
| Fallback chưa test | Exercise fail hoặc roster stale | Independent drill và owner | Incident Response Owner |
| Adoption chỉ mang tính tài liệu | Runbook tồn tại nhưng drill fail | Practice-based gates | Service Owner |
| Waiver kéo dài | Exception hết hạn nhưng không review | Expiry, approver và escalation | Risk Owner |

## 19. Roadmap 30/60/90 ngày

### Ngày 0–30: Baseline và minimum viable controls

- chọn pilot service và owner;
- xác định business criticality/journeys;
- đánh giá readiness theo dimensions;
- xác định SLI/SLO hiện có và data gaps;
- phân tích change cadence/risk;
- xác nhận severity, IC succession và on-call;
- kiểm tra primary/secondary communication;
- tạo action backlog cho critical gaps.

**Exit criteria:** Có baseline, owner, risk register, critical gaps và pilot scope được phê duyệt.

### Ngày 31–60: Controlled practice

- triển khai alert/runbook/role improvements ưu tiên;
- thử incident command và communication drill;
- kiểm tra access/JIT/approval;
- kiểm chứng rollback/recovery;
- tạo postmortem/action workflow;
- liên kết change policy với error-budget state;
- đo adoption và response friction.

**Exit criteria:** Các critical workflows đã được thực hành; gaps còn lại có compensating control, owner và expiry.

### Ngày 61–90: Verify và mở rộng có điều kiện

- chạy integrated Game Day;
- kiểm tra technical/business recovery;
- review SLO/error-budget và change failure;
- nghiệm thu corrective actions;
- đánh giá readiness lại;
- quyết định service/wave tiếp theo;
- cập nhật roadmap và funding.

**Exit criteria:** Có evidence về operational capability, control effectiveness, residual risk và decision rõ cho wave kế tiếp.

90 ngày là ví dụ lập kế hoạch; thời gian thật phụ thuộc service criticality, team capacity, compliance và mức độ gap.

## 20. Decision matrix: accelerate, continue, hold hay rollback

| Decision | Khi nào | Hành động |
| --- | --- | --- |
| **Accelerate** | Readiness evidence tốt, SLO ổn định, change controls hiệu quả, capacity đủ. | Mở rộng wave hoặc tăng automation/change cadence trong guardrails. |
| **Continue** | Tiến triển đạt mục tiêu, residual gaps được kiểm soát. | Tiếp tục rollout hiện tại và review theo cadence. |
| **Hold** | Critical gate fail, evidence thiếu, burn tăng hoặc team quá tải. | Dừng mở rộng; xử lý gap/compensating control; đặt review date. |
| **Rollback adoption/change** | Capability rollout gây rủi ro mới hoặc change làm reliability suy giảm. | Quay lại trạng thái an toàn, giữ incident response và điều tra nguyên nhân. |

Rollback adoption có thể là tắt automation mới, quay lại workflow cũ đã kiểm chứng hoặc thu hẹp scope. Không rollback một control an toàn chỉ vì nó chưa quen; đánh giá risk và migration path.

## 21. Exception và risk acceptance

Một service có thể chưa đạt gate vì legacy constraint hoặc dependency bên ngoài. Exception cần có giới hạn.

### Exception record

- requirement/gate chưa đạt;
- service/scope;
- evidence và lý do;
- risk/impact;
- compensating controls;
- approver có authority;
- owner;
- expiry;
- review date;
- condition để đóng exception.

Không dùng “accepted risk” vô thời hạn. Nếu exception hết hạn, escalates và đánh giá lại. Với security, legal, data integrity hoặc customer commitments, chỉ đúng authority mới được chấp nhận risk.

## 22. Adoption metrics: đo tiến bộ và hiệu quả

### Leading indicators

- tỷ lệ service có owner/backup verified;
- critical failure modes có alert/runbook;
- on-call reachability;
- runbook drill pass rate;
- access readiness;
- incident role training coverage;
- recovery exercise coverage;
- action acceptance/verification rate;
- SLO/metric contract coverage.

### Lagging indicators

- customer-impact duration;
- repeat incident rate;
- change failure rate;
- MTTR/mitigation time theo definition;
- error-budget consumption;
- data integrity incidents;
- severity recurrence;
- business recovery time.

### Guardrail metrics

- on-call fatigue/page load;
- false-positive alert rate;
- change concurrency;
- action backlog/overdue P1;
- emergency access exceptions;
- unverified runbook usage;
- residual risk/waiver age.

Không tối ưu một metric đơn lẻ. Giảm MTTR bằng cách bỏ qua business verification có thể làm số liệu đẹp hơn nhưng tạo hậu quả lâu dài.

## 23. Readiness scorecard mẫu

| Dimension | Level | Evidence | Critical gap | Owner | Next action |
| --- | --- | --- | --- | --- | --- |
| Ownership | R3 | Roster drill pass | Backup coverage một timezone | Team Lead | Bổ sung secondary |
| Detection | R2 | SLI dashboard | Pool saturation chưa có alert | Observability | Thêm metric/alert |
| Command | R3 | Tabletop report | Interim IC chưa được test | Incident Lead | Succession drill |
| Access | R1 | JIT policy | On-call role chưa có scope | Access Owner | Access drill |
| Recovery | R2 | Rollback test | Business reconciliation thiếu | Business Owner | Recovery exercise |
| Learning | R2 | Postmortem template | Action verification thấp | Engineering Lead | Acceptance workflow |
| Change safety | R3 | Canary evidence | Cross-region change chưa drill | Release Owner | Staged exercise |

Scorecard chỉ minh họa. Mỗi level phải có rubric/evidence thống nhất; không so sánh service nếu definition khác nhau.

## 24. Ví dụ 1 — Service critical, readiness thấp, change cadence cao

### Bối cảnh

Payment service deploy nhiều lần mỗi ngày. Error budget burn tăng, on-call roster có nhưng chưa test, rollback database migration chưa được thực hành.

### Quyết định roadmap

- ưu tiên xác minh on-call/IC và access;
- giảm concurrent high-risk changes;
- giữ routine low-risk changes theo policy nếu guardrails đạt;
- bổ sung transaction correctness SLI;
- test rollback/reconciliation trong controlled environment;
- pilot runbook và Game Day trước khi mở rộng automation.

### Lý do

Change cadence cao cộng với recovery readiness thấp tạo exposure lớn. Mục tiêu không phải dừng mọi change, mà giảm blast radius và chứng minh recovery trước khi tăng tốc lại.

## 25. Ví dụ 2 — Service readiness cao, SLO ổn định

### Bối cảnh

Search service có owner rõ, alert tốt, runbook được test, on-call response ổn định và error budget healthy. Change volume tăng nhưng canary và rollback có evidence.

### Quyết định roadmap

- mở rộng staged rollout;
- tăng automation cho safe changes;
- theo dõi change failure rate và latency SLO;
- tiếp tục Game Day theo failure mode mới;
- review dependency khi thêm region.

### Lý do

Evidence cho thấy team có capacity và controls phù hợp. Có thể tăng tốc trong guardrails, không bỏ review/monitoring.

## 26. Ví dụ 3 — Availability SLO tốt nhưng business correctness kém

### Bối cảnh

API trả success 99,99%, nhưng một phần order bị duplicate hoặc trạng thái không đồng nhất. Dashboard availability không phản ánh customer harm.

### Quyết định roadmap

- không dùng availability để kết luận readiness;
- bổ sung correctness/duplicate transaction SLI;
- thêm reconciliation runbook;
- đặt business recovery gate;
- giới hạn rollout thay đổi transaction semantics cho tới khi test pass.

### Lý do

Reliability objective phải phản ánh kết quả business. SLO tốt trên một metric không bù cho integrity failure.

## 27. Ví dụ 4 — Team quá tải bởi incident và action backlog

### Bối cảnh

Team có postmortem tốt nhưng nhiều P1 actions overdue, on-call pages tăng và không có thời gian diễn tập.

### Quyết định roadmap

- hold wave adoption mới;
- ưu tiên action giảm recurrence/blast radius;
- bổ sung capacity/embedded support;
- giảm change concurrency nếu risk tăng;
- chạy exercise ngắn theo failure mode critical;
- review lại sau khi backlog/capacity đạt ngưỡng policy.

### Lý do

Adoption thêm capability trong lúc team quá tải có thể tạo thêm toil và làm response yếu đi.

## 28. Ví dụ 5 — Legacy service thiếu automation nhưng impact thấp

### Bối cảnh

Một internal service có release hiếm, owner rõ, impact giới hạn, nhưng monitoring và runbook còn thủ công.

### Quyết định roadmap

- triển khai minimum incident process;
- tạo health checks và contact/escalation;
- viết runbook ngắn cho failure modes phổ biến;
- dùng tabletop thay vì Game Day phức tạp lúc đầu;
- lên kế hoạch automation khi có business case.

### Lý do

Không cần ép service này theo cùng tốc độ automation với Tier 0. Tuy vậy, ownership, escalation và recovery tối thiểu vẫn cần rõ.

## 29. Kết nối roadmap với change calendar

Adoption work cũng là change. Cần tránh đè nhiều thay đổi tổ chức/vận hành lên cùng team trong một thời điểm.

### Lập calendar

- deployment/release windows;
- platform upgrades;
- migrations;
- peak business periods;
- on-call rotations/leave;
- Game Days/tabletops;
- training;
- policy deadlines;
- dependency/vendor changes;
- postmortem/action deadlines.

### Quy tắc

- không tổ chức critical exercise khi team không có safety coverage;
- tránh rollout incident tooling cùng lúc với IdP/chat migration nếu không có fallback;
- không đổi severity/approval policy giữa active incident nếu chưa có transition plan;
- dành thời gian cho postmortem/action work;
- có blackout/hold windows theo business risk, không theo thói quen.

## 30. Governance và review cadence

### Weekly/biweekly pilot review

- action blockers;
- incidents/near misses;
- change failures;
- readiness gate results;
- SLO/error-budget trends;
- capacity/on-call load;
- next wave readiness.

### Monthly service review

- scorecard theo dimensions;
- critical gap và waivers;
- customer impact/recovery;
- change risk/cadence;
- action effectiveness;
- resource needs.

### Quarterly portfolio review

- service tier coverage;
- cross-service dependencies;
- recurring failure patterns;
- adoption investment;
- policy effectiveness;
- roadmap sequencing;
- risk acceptance expiry.

Governance phải dẫn tới quyết định và nguồn lực. Không chỉ cập nhật màu xanh/vàng/đỏ.

## 31. Facilitating readiness review

### Agenda 45 phút

1. 5 phút: service criticality và business goal.
2. 10 phút: readiness evidence và critical blockers.
3. 10 phút: change cadence, risk và recent failure.
4. 10 phút: SLO/error budget và customer impact.
5. 5 phút: decision accelerate/continue/hold.
6. 5 phút: owner, due date, next review.

### Câu hỏi

- Evidence nào chứng minh capability hoạt động?
- Critical gap nào bị che bởi score trung bình?
- Change nào có blast radius lớn nhất?
- Error budget đang được tiêu thụ ra sao?
- Team có capacity để hấp thụ wave mới?
- Có recovery path đã test?
- Điều kiện nào khiến decision thay đổi?
- Ai có authority chấp nhận residual risk?

## 32. Template adoption plan

~~~yaml
adoption_plan:
  service: "checkout"
  service_tier: "tier-0"
  owner: "Checkout Service Owner"
  adoption_lead: "Incident Response Lead"
  business_journeys:
    - "create-order"
    - "payment-confirmation"
  reliability_objectives:
    - sli: "successful_checkout_completion"
      slo: "defined-by-service-contract"
      owner: "Business/Data Owner"
  readiness:
    ownership: "R3"
    detection: "R2"
    command: "R3"
    access: "R1"
    recovery: "R2"
    learning: "R2"
    change_safety: "R3"
  change_profile:
    cadence: "multiple deployments per day"
    high_risk_changes: "schema and payment configuration"
    rollback_readiness: "partial"
  current_error_budget_state: "elevated-burn"
  critical_gaps:
    - "On-call JIT scope not verified"
    - "Payment reconciliation drill missing"
  decision: "hold-expansion"
  compensating_controls:
    - "Canary rollout limited to one region"
    - "Payments Owner on-call for high-risk changes"
  waves:
    - name: "minimum-response"
      target_date: "2027-01-15"
      owner: "Incident Response Lead"
      acceptance: "IC, roster and manual log drill pass"
    - name: "recovery-readiness"
      target_date: "2027-02-15"
      owner: "Checkout Service Owner"
      acceptance: "Rollback and reconciliation Game Day pass"
  review:
    cadence: "biweekly"
    next_review: "2027-01-08"
    risk_approver: "Service Business Owner"
~~~

Schema và các giá trị chỉ minh họa. Trong kế hoạch thật, SLO target, error-budget state, dates, owner và acceptance phải lấy từ service contract và decision record đã được phê duyệt.

## 33. Template decision record

~~~text
ADOPTION DECISION RECORD

Service / tier:
Review date:
Participants:
Readiness profile:
Critical blockers:
Change cadence / risk:
SLO / error-budget state:
Incident load / team capacity:
Evidence reviewed:

Decision: ACCELERATE / CONTINUE / HOLD / ROLLBACK
Scope / wave:
Rationale:
Required guardrails:
Compensating controls:
Residual risk:
Risk approver:
Action owners / due dates:
Acceptance criteria:
Review / expiry date:
Conditions to change this decision:
~~~

## 34. Template readiness gate

~~~text
READINESS GATE

Gate:
Service / environment / scope:
Control required:
Why it matters:
Evidence required:
Test method:
Expected result:
Reviewer / approver:
Result: PASS / CONDITIONAL / HOLD / WAIVER
Critical gaps:
Compensating controls:
Owner:
Expiry / retest date:
Reference:
~~~

## 35. Game Day: quyết định rollout theo readiness và reliability state

### Setup

Phân vai Service Owner, Incident Response Lead, SRE/Observability, Release Manager, Business Owner, On-call Lead, Security/Access Owner, Scribe và Facilitator. Dùng service giả lập hoặc sandbox.

### Inject

1. **Phút 0:** Service Tier 0 có release plan mở rộng từ 1 region lên 3 regions.
2. **Phút 5:** Readiness score tổng là R3 nhưng access readiness R1 và recovery R0.
3. **Phút 10:** Error-budget burn rate tăng; availability SLI vẫn gần target nhưng transaction correctness chưa được đo.
4. **Phút 15:** Một incident nhỏ phát sinh; on-call đang xử lý, team capacity giảm.
5. **Phút 20:** Release Manager đề nghị tiếp tục vì deadline business.
6. **Phút 25:** Evidence cho thấy canary không cover payment reconciliation.
7. **Phút 30:** Business Owner hỏi liệu có thể tiếp tục một rollout hẹp để deploy fix.
8. **Phút 35:** Nhóm phải chọn accelerate/continue/hold/rollback và ghi rationale.
9. **Phút 40:** Facilitator cung cấp kết quả controlled recovery drill.
10. **Phút 45:** Nhóm cập nhật decision, owner, guardrails, due dates và review trigger.

### Tiêu chí đánh giá

- Có nhìn dimension-level readiness thay vì average?
- Có xác định SLI phản ánh business outcome?
- Có phân tích change blast radius và rollback?
- Có xét error-budget burn và incident load?
- Có phân biệt hold risky rollout với deploy recovery fix?
- Có authority/risk acceptance rõ?
- Có measurable acceptance criteria và review date?
- Có ghi evidence và residual risk?

## 36. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Rollout cùng checklist cho mọi service. | Không phù hợp criticality và capacity. | Tiered adoption theo service profile. |
| Dùng average readiness score. | Che giấu critical R0/R1. | Dimension profile và critical gates. |
| Chờ readiness hoàn hảo. | Adoption trì trệ, không học từ thực hành. | Pilot và progressive gates. |
| Tăng change cadence vì SLO hiện ổn. | Bỏ qua change risk và recovery gaps. | Xem cả readiness, blast radius và evidence. |
| Đóng băng mọi change khi budget burn. | Có thể ngăn cả recovery fix. | Policy phân biệt risky change và reliability fix. |
| Chỉ đo availability. | Bỏ qua correctness/durability/business impact. | SLI theo critical journey. |
| Đẩy adoption khi team quá tải. | Tăng toil và làm yếu response. | Capacity-aware pacing. |
| Gate chỉ là tài liệu. | Không chứng minh capability. | Walkthrough, drill và evidence. |
| Waiver không expiry. | Risk accepted trở thành vĩnh viễn. | Approver, compensating control và review date. |
| Chỉ đo completion. | Không biết risk đã giảm. | Effectiveness và leading/lagging metrics. |
| Chọn pilot quá dễ. | Không phát hiện dependency/risk thực. | Pilot đại diện nhưng có safety boundary. |
| Không có điều kiện resume. | Hold/freeze kéo dài vô hạn. | Exit criteria và review trigger. |
| Governance chỉ tô màu dashboard. | Không tạo quyết định/nguồn lực. | Owner, decision và funding. |

## 37. Checklist trước khi mở rộng adoption wave

### Service readiness

- [ ] Criticality và business journeys rõ.
- [ ] Owner/backup/on-call đã xác minh.
- [ ] Incident command và succession có.
- [ ] Detection/SLI/alert có coverage và owner.
- [ ] Runbook/access/approval đã test.
- [ ] Technical và business recovery criteria rõ.
- [ ] Communication/fallback đã thực hành.
- [ ] Postmortem/action governance hoạt động.

### Change and reliability

- [ ] Change cadence và complexity được đánh giá.
- [ ] Blast radius và dependency map rõ.
- [ ] Canary/feature flag/rollback phù hợp.
- [ ] SLO/SLI phản ánh user/business outcome.
- [ ] Error-budget policy và current burn state rõ.
- [ ] Incident load/team capacity được xem xét.
- [ ] High-risk changes có independent review.

### Adoption governance

- [ ] Critical gates đạt hoặc có waiver hợp lệ.
- [ ] Residual risk và compensating controls ghi rõ.
- [ ] Wave owner, target date và acceptance criteria.
- [ ] Metrics/baseline/next review.
- [ ] Exception expiry và risk approver.
- [ ] Conditions to accelerate/hold/resume.
- [ ] Funding và team capacity được xác nhận.

## 38. Đánh giá sau mỗi wave

Sau rollout, không chỉ hỏi “đã hoàn thành bao nhiêu task?”

### Review questions

1. Capability mới có được dùng trong incident/drill?
2. Response có nhanh và chính xác hơn?
3. Change failure rate hoặc blast radius có thay đổi?
4. Error-budget burn có cải thiện hay tăng?
5. On-call load/toil có tăng?
6. Runbook/alert/access gaps mới xuất hiện?
7. Team có đủ capacity cho wave kế?
8. SLO có phản ánh business impact thực?
9. Waiver/compensating controls còn hợp lệ?
10. Có action nào cần retest hoặc rollback?

### Điều chỉnh roadmap

- accelerate khi evidence tốt và capacity đủ;
- continue khi gap có kiểm soát;
- hold khi critical gate fail;
- rollback khi capability/change làm tăng risk;
- re-scope khi service architecture hoặc ownership thay đổi.

## 39. Ghi nhớ

**Lộ trình áp dụng Incident Management phải theo mức sẵn sàng của từng service, nhịp và rủi ro thay đổi, cùng mục tiêu tin cậy mà service cam kết.** Đánh giá readiness theo từng dimension và evidence, không để điểm trung bình che giấu critical gaps. Đo change cadence cùng complexity, blast radius, rollback và team capacity. Xác định SLI/SLO theo user/business journey; dùng error-budget policy để điều chỉnh risk-taking mà không máy móc đóng băng mọi change. Triển khai progressive waves, đặt readiness gates có pass/fail evidence, pilot trước khi mở rộng, ghi waiver có owner/expiry và quyết định accelerate/continue/hold/rollback theo review. Theo dõi leading/lagging metrics, incident load, customer impact và action effectiveness sau mỗi wave. **Chỉ tăng tốc khi control hoạt động và đội có thể hấp thụ thay đổi; chỉ mở rộng khi residual risk, owner và điều kiện nghiệm thu được làm rõ.**
