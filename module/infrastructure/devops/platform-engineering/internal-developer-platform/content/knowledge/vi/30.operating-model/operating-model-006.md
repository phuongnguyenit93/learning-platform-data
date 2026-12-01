# Phân bổ nguồn lực cho phát triển mới, vận hành và giảm công việc lặp lại

> **Chương:** Tổ chức vận hành  
> **Ngữ cảnh module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — thiết kế Internal Developer Platform như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Nền tảng bao gồm service catalog, templates, self-service APIs, guardrails, shared infrastructure, vận hành và đo trải nghiệm nhà phát triển.  
> **Trọng tâm:** Xây dựng mô hình phân bổ người, thời gian, ngân sách và capacity giữa phát triển capability mới, vận hành dịch vụ hiện tại và giảm toil; biến nhu cầu thành danh mục công việc có thứ tự ưu tiên, giới hạn WIP, owner, outcome và cơ chế review.  
> **Quy ước:** Tỷ lệ capacity, số giờ và số liệu trong bài là ví dụ giả định. Không dùng chúng như benchmark phổ quát; mỗi tổ chức cần đo demand, on-call load, skill mix và operational obligations của chính mình.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt công việc phát triển mới, vận hành thường xuyên, giảm toil, reliability/security work và technical debt.
2. Xác định capacity thực tế sau khi trừ nghỉ phép, support, on-call, meetings và interrupt work.
3. Dự báo demand theo product roadmap, service lifecycle, incident history và consumer feedback.
4. Chọn mô hình phân bổ capacity: fixed allocation, capacity pools, quarterly bets hoặc dynamic allocation.
5. Ưu tiên công việc dựa trên developer impact, risk, toil, reliability, strategic fit và maintenance cost.
6. Định nghĩa toil, đo effort lặp lại và xác định cơ hội tự động hóa.
7. Tính lợi ích automation theo thời gian tiết kiệm, error reduction, frequency và lifecycle cost.
8. Cân bằng feature delivery, operational health và toil reduction mà không để một nhóm công việc lấn át hoàn toàn.
9. Quản lý interrupt budget, WIP limits, on-call rotations và protected engineering time.
10. Lập capacity plan theo team, capability, skill và support tier.
11. Kết nối resource allocation với budget, cloud cost, FinOps và funding model.
12. Thiết lập quarterly planning, mid-cycle review và cơ chế điều chỉnh khi incident hoặc demand thay đổi.
13. Đo hiệu quả qua delivery outcomes, service health, toil hours, automation adoption và developer experience.
14. Áp dụng mô hình vào case study về một platform team có backlog lớn và on-call load cao.
15. Xây checklist để đưa resource allocation thành hoạt động vận hành định kỳ.

## 1. Vì sao cần phân bổ nguồn lực có chủ đích?

Một platform team có thể cùng lúc nhận nhiều yêu cầu:
- Thêm template cho runtime mới.
- Sửa provisioning workflow đang lỗi.
- Nâng cấp Kubernetes/provider integration.
- Xử lý incident production.
- Tự động hóa việc cấp quyền vẫn làm thủ công.
- Cập nhật tài liệu và migration guide.
- Giảm thời gian xử lý ticket lặp lại.
- Vá lỗ hổng hoặc đáp ứng yêu cầu audit.
- Xây dashboard để đo developer experience.

Nếu không có mô hình capacity, công việc thường được quyết định bởi ai nhắn nhiều nhất, incident mới nhất hoặc deadline gần nhất. Kết quả là roadmap thay đổi liên tục, reliability work bị trì hoãn, toil tích tụ và engineer không có thời gian cải tiến.

Resource allocation trả lời:
- Team có bao nhiêu capacity thực tế?
- Capacity nào cần dành cho vận hành và support?
- Bao nhiêu nguồn lực đầu tư capability mới?
- Toil nào cần loại bỏ trước?
- Work nào bắt buộc do security/reliability/compliance?
- Ai quyết định trade-off?
- Khi incident tăng, phần việc nào được hoãn?
- Làm sao biết khoản đầu tư đã tạo ra outcome?

### 1.1. Ba dòng công việc chính

| Workstream | Mục đích | Ví dụ |
| --- | --- | --- |
| Build / develop | Tạo hoặc mở rộng giá trị sản phẩm | Template mới, self-service API, catalog capability |
| Run / operate | Giữ dịch vụ hiện tại ổn định và được hỗ trợ | On-call, incident, patching, provider upgrade |
| Improve / reduce toil | Giảm thao tác lặp lại và tăng khả năng tự phục vụ | Tự động hóa access request, reconcile resource, docs-as-code |

Ba nhóm không hoàn toàn độc lập. Một capability mới có thể làm giảm toil; một incident có thể tạo ra reliability improvement; một automation có thể cần vận hành và bảo trì sau khi phát hành.

### 1.2. Không phân bổ chỉ theo số ticket

Ticket volume không phản ánh đầy đủ:
- Mức độ criticality.
- Công sức xử lý mỗi yêu cầu.
- Số lần một thao tác lặp lại.
- Chi phí context switching.
- Risk nếu không làm.
- Giá trị dài hạn của automation.
- Work không được ghi ticket như manual coordination hoặc on-call follow-up.

Cần kết hợp demand data, service health, product strategy và engineering judgment.

## 2. Phân loại demand trước khi chia capacity

Một backlog tốt cần phân biệt các loại công việc để tránh so sánh những việc có bản chất khác nhau.

### 2.1. Build: phát triển capability mới

Ví dụ:
- Service catalog search và ownership view.
- Template cho service framework mới.
- Self-service database/queue provisioning.
- Deployment promotion workflow.
- Policy feedback trong portal.
- Developer onboarding journey.
- API cho resource lifecycle.

Build work thường có outcome product và có thể được chia thành discovery, design, implementation, validation và rollout.

### 2.2. Run: vận hành dịch vụ hiện tại

Ví dụ:
- On-call và incident response.
- Support ticket và developer assistance.
- Monitoring/alert tuning.
- Certificate rotation.
- Provider maintenance.
- Backup/restore drills.
- Capacity management.
- Access review.
- Routine upgrades và operational handoff.

Run work là nghĩa vụ liên tục của service owner. Không thể coi toàn bộ run work là phần dư sau khi hoàn thành roadmap.

### 2.3. Toil reduction: loại bỏ công việc lặp lại

Ví dụ:
- Tự động tạo namespace theo policy.
- Tự động reconcile catalog metadata.
- Tự động phát hiện orphaned resources.
- Tự động rotate certificate theo lifecycle.
- Tự động tạo support evidence bundle.
- Tự động kiểm tra template compatibility.
- Tự động phân loại và route request.

Toil reduction đầu tư hôm nay để giảm effort lặp lại trong tương lai. Cần đo cả effort triển khai lẫn chi phí duy trì automation.

### 2.4. Reliability, security và compliance

Một số công việc không trực tiếp tạo feature nhưng bảo vệ khả năng cung cấp dịch vụ:
- SLO/error budget remediation.
- Disaster recovery.
- Security vulnerability remediation.
- IAM/secret hardening.
- Tenant isolation.
- Audit evidence.
- Dependency upgrade.
- Capacity/resilience improvements.

Các việc có deadline pháp lý, security hoặc risk cao cần hard gate và không nên cạnh tranh như feature thông thường.

### 2.5. Technical debt và enablement

- Refactor để giảm change failure.
- Nâng cấp framework/platform runtime.
- Cải thiện test infrastructure.
- Documentation và training.
- Build tooling cho contributor teams.
- Chuẩn hóa interfaces và contracts.

Technical debt nên được mô tả bằng hậu quả hiện tại: delivery chậm, incident tăng, upgrade khó hoặc chi phí vận hành cao.

### 2.6. Taxonomy thống nhất

| Category | Mã gợi ý | Có thể hoãn? | Evidence |
| --- | --- | --- | --- |
| Product development | BUILD | Theo roadmap/impact | Product outcome |
| Operations/support | RUN | Chỉ trong giới hạn service risk | Ticket/on-call demand |
| Toil reduction | TOIL | Có thể xếp ưu tiên nhưng cần theo dõi toil growth | Time/frequency/error data |
| Reliability | RELIABILITY | Theo SLO/error budget/risk | SLI/incident |
| Security/compliance | SECURITY | Theo risk/deadline authority | Finding/control evidence |
| Technical debt | TECH_DEBT | Theo impact và risk | Change/maintenance cost |
| Enablement/docs | ENABLEMENT | Theo adoption/friction | Developer feedback |

Mỗi work item nên có một primary category và có thể liên kết nhiều outcome. Không gắn một việc vào nhiều category để làm đẹp báo cáo capacity.

## 3. Tính capacity thực tế

### 3.1. Headcount không bằng engineering capacity

Ví dụ team có 8 engineers không có nghĩa có 8 × 40 = 320 giờ mỗi tuần để làm roadmap.

Phải trừ:
- Nghỉ phép/ngày lễ.
- On-call và incident response.
- Support intake.
- Meetings/planning/reviews.
- Training/onboarding.
- Cross-team coordination.
- Operational maintenance.
- Context switching và handoff.

### 3.2. Capacity formula

Có thể dùng mô hình đơn giản:

\[
C_{\text{available}} =
C_{\text{gross}}
- C_{\text{leave}}
- C_{\text{support}}
- C_{\text{on-call}}
- C_{\text{meetings}}
- C_{\text{fixed operations}}
\]

Trong đó:
- Gross capacity là giờ làm việc lý thuyết.
- Leave là nghỉ phép/ngày lễ.
- Support/on-call là capacity dành cho interrupt demand.
- Meetings là thời gian cần thiết cho phối hợp.
- Fixed operations là các nghĩa vụ định kỳ đã biết.

Phần còn lại mới là capacity có thể cam kết cho roadmap, toil reduction và improvement.

### 3.3. Ví dụ tính capacity theo tuần

Giả sử team có 6 engineers, 40 giờ mỗi người mỗi tuần:

| Thành phần | Giờ/tuần |
| --- | ---: |
| Gross capacity | 240 |
| Leave/training buffer | 12 |
| Meetings/coordination | 30 |
| On-call và incident reserve | 36 |
| Routine operations/support | 42 |
| **Available for planned engineering** | **120** |

Team có 240 gross hours nhưng chỉ 120 giờ cho planned engineering trong ví dụ này. Nếu lập roadmap theo 240 giờ, cam kết sẽ thiếu thực tế.

### 3.4. Dùng dữ liệu lịch sử

Ước lượng support/on-call bằng:
- Incident hours theo severity.
- Page volume và after-hours load.
- Ticket effort, không chỉ ticket count.
- Routine maintenance hours.
- Provider/change windows.
- Time spent on handoffs.
- Unplanned work theo sprint/quarter.

Dùng rolling average và xem cả peak periods. Trung bình dài hạn có thể che một quý có incident lớn.

### 3.5. Capacity theo skill

Không phải mọi giờ đều thay thế được:
- Một engineer biết provider adapter không thể lập tức thay người quản lý IAM.
- Người trực Kubernetes có thể không đủ quyền xử lý database recovery.
- Product discovery cần người hiểu developer journey.
- Security review cần reviewer có chuyên môn và authority.

Lập capacity theo skill/role để tránh kế hoạch có tổng giờ đủ nhưng thiếu người thực hiện critical task.

## 4. Chọn mô hình phân bổ capacity

Không có một tỷ lệ cố định đúng cho mọi platform team. Mô hình phù hợp phụ thuộc maturity, incident load, product demand và service tier.

### 4.1. Fixed allocation

Chia trước capacity cho các workstreams.

Ví dụ minh họa:
- 40% Build.
- 35% Run.
- 25% Toil/reliability improvements.

Ưu điểm:
- Dễ lập kế hoạch.
- Bảo vệ một phần thời gian improvement.
- Tránh roadmap chiếm toàn bộ capacity.

Rủi ro:
- Cứng nhắc khi incident tăng.
- Tỷ lệ có thể không phản ánh demand thực.
- Các team có thể tối ưu theo quota thay vì outcome.

### 4.2. Capacity pools

Tạo các pool:
- Product delivery pool.
- Operations/on-call pool.
- Reliability/security pool.
- Toil automation pool.
- Interrupt reserve.

Mỗi pool có owner và mục tiêu. Có thể điều chỉnh theo quý hoặc khi trigger cụ thể xảy ra.

### 4.3. Quarterly bets

Thay vì cố định phần trăm cho từng feature:
1. Bảo đảm operational obligations.
2. Xác định reliability/security must-do.
3. Chọn 2–4 product bets.
4. Chọn một số toil reduction bets có ROI rõ.
5. Giữ buffer cho uncertainty.
6. Review giữa quý.

Phù hợp khi platform roadmap cần tập trung và có nhiều dependency.

### 4.4. Dynamic allocation

Điều chỉnh capacity dựa trên signals:
- Error budget burn cao → tăng reliability work.
- Incident volume tăng → tăng run capacity, giảm WIP build.
- Toil hours vượt threshold → ưu tiên automation.
- Adoption thấp → đầu tư discovery/onboarding thay vì thêm feature.
- Provider deprecation gần deadline → ưu tiên migration.

Dynamic allocation cần decision owner và trigger rõ, tránh thay đổi theo cảm tính.

### 4.5. Hybrid model

Một cách thực tế:
- Run obligations được bảo vệ theo support tier.
- Security/compliance work được reserve theo risk/deadline.
- Build và toil work cạnh tranh trong planned capacity.
- Một interrupt buffer hấp thụ demand bất ngờ.
- Quarterly review điều chỉnh phần trăm dựa trên evidence.

~~~mermaid
flowchart TD
    A["Calculate gross team capacity"] --> B["Subtract leave, meetings and fixed duties"]
    B --> C["Reserve on-call, support and interrupt capacity"]
    C --> D["Identify mandatory risk and reliability work"]
    D --> E["Allocate remaining planned capacity"]
    E --> F["Build product bets"]
    E --> G["Toil reduction bets"]
    E --> H["Enablement and technical improvements"]
    F --> I["Review actual demand and outcomes"]
    G --> I
    H --> I
    I --> B
~~~

## 5. Thiết kế capacity allocation policy

### 5.1. Policy cần công bố

- Capacity planning horizon.
- Work categories.
- How gross capacity is calculated.
- Support/on-call reserve.
- Interrupt budget.
- WIP limits.
- Prioritization criteria.
- Decision authority.
- Emergency reallocation rules.
- Review cadence.
- How deferred work is recorded.

### 5.2. Mẫu allocation policy

~~~yaml
apiVersion: platform.example.org/v1
kind: CapacityPolicy
metadata:
  team: platform-engineering
spec:
  planningHorizon: quarterly
  workstreams:
    - name: run
      intent: "Keep supported services healthy"
      reserveMode: historical-demand
    - name: build
      intent: "Deliver product roadmap outcomes"
      reserveMode: planned-capacity
    - name: toil
      intent: "Reduce repeated manual operational work"
      reserveMode: protected-investment
    - name: reliability-security
      intent: "Protect SLOs and reduce material risk"
      reserveMode: risk-based
  interruptBudget:
    reviewCadence: weekly
  wip:
    activeMajorBetsPerTeam: 3
  reallocation:
    authority: platform-engineering-manager
    reviewCadence: biweekly
~~~

Đây là ví dụ về cấu trúc policy, không phải cấu hình mặc định. Tỷ lệ, authority và trigger phải được xác định theo tổ chức.

### 5.3. Không dùng capacity policy để khóa mọi thay đổi

Policy cần cho phép emergency response và thay đổi có căn cứ. Nhưng mỗi lần reallocate nên ghi:
- Trigger/evidence.
- Work bị ảnh hưởng.
- Capacity được chuyển từ đâu sang đâu.
- Decision owner.
- Expected duration.
- Date review.
- Roadmap impact.

## 6. Demand forecasting và intake

### 6.1. Nguồn demand

- Product roadmap và discovery.
- Service catalog gaps.
- Support tickets.
- Incident/postmortem actions.
- SLO/error budget.
- Security findings.
- Provider deprecations.
- Capacity/cost forecasts.
- Developer interviews/surveys.
- Repeated manual operations.
- Technical debt reviews.

### 6.2. Phân biệt demand với solution

Ví dụ consumer yêu cầu “thêm nút restart database”. Demand thực có thể là:
- Developer không biết database health.
- Không có safe recovery workflow.
- Support response chậm.
- Runbook khó tìm.

Solution có thể là health view, guided diagnostics hoặc automated recovery. Intake cần hỏi outcome trước khi chấp nhận giải pháp được đề xuất.

### 6.3. Demand intake fields

- Requesting team/consumer.
- Service/capability affected.
- Problem and desired outcome.
- Number/frequency of affected users.
- Impact/severity.
- Evidence and workaround.
- Risk/security/data impact.
- Reuse potential.
- Effort/skills/dependencies.
- Deadline/trigger.
- Proposed category.
- Owner and decision date.

### 6.4. Demand classification flow

~~~mermaid
flowchart TD
    A["New demand arrives"] --> B["Identify user problem and service scope"]
    B --> C{"Incident or security emergency?"}
    C -->|Yes| D["Incident/security process"]
    C -->|No| E["Classify BUILD / RUN / TOIL / RISK / DEBT"]
    E --> F["Estimate impact, frequency, effort and risk"]
    F --> G["Check owner, dependency and capacity"]
    G --> H{"Mandatory or high-risk work?"}
    H -->|Yes| I["Reserve capacity and schedule"]
    H -->|No| J["Prioritize against planned portfolio"]
    I --> K["Assign owner and review date"]
    J --> K
~~~

## 7. Prioritization giữa build, run và toil

### 7.1. Ưu tiên theo nhiều chiều

| Dimension | Câu hỏi |
| --- | --- |
| User/developer impact | Có bao nhiêu người bị ảnh hưởng và mức độ nào? |
| Business criticality | Có ảnh hưởng production/revenue/operations? |
| Risk reduction | Có giảm security/reliability/compliance risk? |
| Frequency | Vấn đề lặp lại bao nhiêu lần? |
| Toil saved | Có bao nhiêu giờ thủ công được loại bỏ? |
| Reuse | Có bao nhiêu capability/teams dùng chung? |
| Strategic fit | Có phục vụ product goals? |
| Effort | Cần bao nhiêu capacity và skill? |
| Maintenance | Chi phí vận hành sau release? |
| Time sensitivity | Có deadline/provider change? |

### 7.2. Hard gates trước scoring

Một số việc phải được xử lý theo authority riêng:
- Active security incident.
- Critical vulnerability theo risk policy.
- Data integrity threat.
- Imminent provider end-of-life.
- SLO breach/error budget policy yêu cầu remediation.
- Regulatory deadline.
- Critical recovery gap.

Hard gate không có nghĩa bỏ qua planning; cần ghi capacity và trade-off.

### 7.3. Weighted scoring hỗ trợ quyết định

Ví dụ công thức:

\[
Score =
\frac{
Impact \times 0.25 +
RiskReduction \times 0.25 +
Frequency \times 0.15 +
Reuse \times 0.15 +
StrategicFit \times 0.10 +
TimeSensitivity \times 0.10
}{
EffortFactor
}
\]

Các điểm phải dùng thang đo nhất quán. Score chỉ giúp so sánh candidates cùng loại; không thay thế hard gates, product judgment hoặc service ownership.

### 7.4. So sánh feature với toil reduction

Feature mới có thể mở capability cho nhiều developer. Automation toil có thể giải phóng hàng trăm giờ mỗi quý và giảm lỗi. Cần so sánh theo:
- Value over time.
- Number of consumers.
- Risk.
- Implementation effort.
- Maintenance cost.
- Time to benefit.
- Opportunity cost.

Không mặc định feature luôn có giá trị hơn automation vì feature dễ demo hơn.

## 8. Định nghĩa và đo toil

### 8.1. Toil là gì?

Toil là công việc vận hành:
- Thủ công.
- Lặp lại.
- Có thể được tự động hóa.
- Mang lại ít giá trị lâu dài mỗi lần thực hiện.
- Tăng theo quy mô dịch vụ/consumer nếu không được xử lý.

Ví dụ:
- Copy/paste resource metadata.
- Tạo quyền lặp đi lặp lại.
- Restart job theo runbook mỗi tuần.
- Tổng hợp logs cho support bằng tay.
- Kiểm tra certificate expiry thủ công.
- Dọn orphaned resources bằng spreadsheet.
- Tạo release notes từ nhiều nguồn.
- Thực hiện cùng một validation trên mọi request.

Không phải mọi hoạt động vận hành đều là toil. Incident response phức tạp, architecture review hoặc threat modeling có thể cần judgment và không nên tự động hóa hoàn toàn.

### 8.2. Toil signals

- Một task được lặp lại theo lịch.
- Nhiều ticket có cùng nguyên nhân.
- Engineer copy/paste dữ liệu.
- Một bước luôn cần manual approval dù policy rõ.
- Operation thất bại cần người reconcile.
- Support queue chứa câu hỏi đã có thể trả lời trong portal.
- Một thao tác chỉ một người biết thực hiện.
- Thời gian chờ/handoff lớn hơn thời gian xử lý kỹ thuật.

### 8.3. Toil inventory

| Field | Ví dụ |
| --- | --- |
| Task | Cấp quyền đọc database |
| Frequency | 45 requests/tháng |
| Average effort | 18 phút/request |
| People involved | Platform + data team |
| Error/rework rate | 8% |
| Current workflow | Ticket, manual validation, SQL grant |
| Risk | Over-privilege và audit gap |
| Automation candidate | Policy-based access workflow |
| Owner | Database access capability owner |
| Baseline date | 2026-12-01 |

### 8.4. Toil hours formula

\[
H_{\text{toil}} =
N_{\text{runs}} \times
T_{\text{average}} \times
N_{\text{people}}
\]

Nếu một thao tác mất 18 phút, có 45 lần/tháng và trung bình 1.3 người tham gia:

\[
45 \times 0.3 \times 1.3 = 17.55
\]

Tổ chức đang dùng khoảng 17.55 person-hours mỗi tháng cho một loại việc.

Đo thêm waiting time và rework; không cộng waiting time vào labor hours nếu không có người thực sự bị giữ lại.

## 9. Chọn việc cần tự động hóa

### 9.1. Automation candidate assessment

Một công việc phù hợp để tự động hóa khi:
- Pattern ổn định.
- Inputs có thể xác thực.
- Decision rules rõ.
- Failure mode có thể xử lý an toàn.
- Có volume đủ lớn hoặc risk reduction đáng kể.
- Có owner vận hành automation.
- Có telemetry và rollback/reconciliation.

### 9.2. Không tự động hóa quy trình chưa rõ

Trước khi tự động hóa:
1. Quan sát task thực tế.
2. Loại bỏ bước không cần thiết.
3. Chuẩn hóa input và policy.
4. Xác định exceptions.
5. Xác định rollback.
6. Thử nghiệm với nhóm nhỏ.
7. Đo error rate và time saved.
8. Mở rộng khi evidence đạt.

~~~mermaid
flowchart LR
    A["Observe repeated manual task"] --> B["Measure frequency, effort and errors"]
    B --> C["Simplify and standardize process"]
    C --> D["Design safe automation and ownership"]
    D --> E["Pilot with limited consumers"]
    E --> F{"Benefit and reliability proven?"}
    F -->|No| C
    F -->|Yes| G["Roll out and measure adoption"]
    G --> H["Track maintenance cost and toil saved"]
~~~

Nếu chỉ tự động hóa một quy trình tồi, tổ chức có thể tạo ra toil nhanh hơn.

### 9.3. Automation ROI

Có thể ước tính:

\[
NetBenefit =
HoursSaved \times CostPerHour
+ RiskReductionValue
- BuildCost
- AnnualMaintenanceCost
\]

Không phải mọi lợi ích đều cần quy đổi thành tiền. Có thể dùng developer time, incident reduction hoặc audit quality làm outcome. Cần nêu rõ giả định khi tính.

### 9.4. Ví dụ break-even

Giả sử:
- Build automation: 80 engineering hours.
- Maintenance: 12 hours/năm.
- Manual task: 20 hours/tháng.
- Automation giữ lại 80% phần effort này.

Annual saved hours:

\[
20 \times 12 \times 0.8 = 192
\]

Net time benefit năm đầu:

\[
192 - 80 - 12 = 100 \text{ hours}
\]

Đây là ước lượng đơn giản; cần tính adoption ramp, failure/rework và operating cost thực tế.

## 10. Xây dựng toil reduction backlog

### 10.1. Backlog fields

- Toil task.
- Frequency/volume.
- Manual effort.
- Waiting/rework.
- Error rate.
- Risk.
- Affected teams.
- Automation idea.
- Required capability/integration.
- Build effort.
- Maintenance estimate.
- Expected benefit.
- Owner.
- Baseline and target.
- Review date.

### 10.2. Prioritize toil

Ưu tiên thường cao khi:
- Volume lớn và lặp lại.
- Error rate cao.
- Security risk rõ.
- Nhiều team bị ảnh hưởng.
- Manual steps chặn developer journey.
- Automation có thể dùng chung.
- Owner và maintenance capacity sẵn sàng.

### 10.3. Ví dụ backlog

| Toil | Frequency | Manual effort/month | Candidate |
| --- | ---: | ---: | --- |
| Database access grants | 45 | 17.6 h | Policy-based self-service |
| Orphaned resource review | 30 | 12 h | Automated owner/TTL reconciliation |
| Certificate expiry checks | 80 | 10 h | Expiry discovery and rotation workflow |
| Support evidence bundle | 25 | 8 h | One-click sanitized diagnostics |
| Template compatibility checks | 12 | 6 h | Automated compatibility matrix |

Số liệu chỉ là ví dụ. Xác minh bằng time sampling hoặc workflow telemetry trước khi lập business case.

## 11. Giữ cân bằng giữa build, run và toil

### 11.1. Không để run work ăn hết planned capacity

Nếu mọi engineer đều bị interrupt, roadmap không tiến triển và toil không giảm. Cần:
- On-call rotation.
- Dedicated support triage.
- Interrupt budget.
- Protected focus blocks.
- WIP limits.
- Automation cho request lặp lại.
- Post-incident improvement time.

### 11.2. Không để build work lấn át reliability

Nếu chỉ đo feature delivery:
- Alert noise tăng.
- Backlog incident actions tích tụ.
- Upgrade bị trì hoãn.
- On-call fatigue tăng.
- Consumer trust giảm.
- Toil tiếp tục lớn.

Run/reliability cần được phản ánh trong planning và product scorecard.

### 11.3. Không để toil reduction trở thành dự án vô hạn

Automation phải có:
- Baseline.
- Target.
- Owner.
- Scope.
- Release criteria.
- Adoption plan.
- Maintenance budget.
- Review date.

Dừng hoặc thu hẹp automation nếu cost/complexity vượt benefit.

### 11.4. Ví dụ allocation model

Với 120 planned engineering hours/tuần trong ví dụ ở phần capacity:
- 55 giờ build.
- 25 giờ toil reduction.
- 25 giờ reliability/security/technical debt.
- 15 giờ planned enablement/documentation.

Run/on-call/support đã được reserve trước khi tính planned hours. Nếu support demand vượt reserve, team dùng interrupt policy và replan; không âm thầm lấy giờ từ mọi workstream.

## 12. Interrupt budget và WIP management

### 12.1. Interrupt budget

Interrupt budget là capacity dành cho công việc không dự báo chính xác:
- Incident.
- Provider issue.
- Emergency security fix.
- Urgent support.
- Unexpected migration.

Nếu budget thường xuyên bị vượt, đó là tín hiệu staffing, service quality hoặc automation cần thay đổi.

### 12.2. Trigger khi vượt budget

Ví dụ:
- Hai tuần liên tiếp vượt reserve.
- P1/P2 hours tăng đột biến.
- Planned work bị carry-over liên tục.
- On-call engineer không có focus time.
- Queue age vượt support target.

Khi trigger xảy ra:
1. Triage work mới.
2. Xác định nguyên nhân tăng.
3. Reassign hoặc defer planned work.
4. Bổ sung capacity hoặc giảm scope.
5. Ưu tiên toil/root-cause fix.
6. Review lại reserve ở planning cycle.

### 12.3. WIP limits

Giới hạn số major bets đang triển khai để giảm context switching.

Ví dụ:
- Mỗi squad có tối đa 2–3 major initiatives.
- Mỗi engineer có một primary focus.
- Review work blocked lâu hơn một ngưỡng.
- Không bắt đầu feature mới khi critical reliability work chưa có owner.

WIP limit phải phù hợp team size; con số ví dụ không phải tiêu chuẩn cứng.

### 12.4. Flow efficiency

Theo dõi:
- Active work time.
- Queue/waiting time.
- Review delay.
- Cross-team dependency wait.
- Rework.
- Blocked time.

Nếu cycle time dài chủ yếu do chờ review hoặc approval, thêm engineer vào implementation có thể không giải quyết bottleneck.

## 13. On-call và vận hành như một phần capacity plan

### 13.1. On-call capacity

Tính:
- Primary/secondary rotation.
- Pages theo severity.
- Time to acknowledge.
- Investigation and mitigation hours.
- Handoff/follow-up.
- Recovery drills.
- Alert tuning.
- Rest/recovery time theo policy.

### 13.2. Giảm operational load

- Loại alert không actionable.
- Tăng runbook automation.
- Sửa recurring failure.
- Cải thiện dashboards và correlation IDs.
- Cải thiện self-service diagnostics.
- Tự động hóa routine remediation có guardrails.
- Chuyển support questions thành docs/portal guidance.
- Thiết kế product để giảm need for tickets.

### 13.3. Không đo on-call bằng page count đơn thuần

Một page P1 có thể cần nhiều giờ hơn 20 alerts noise. Phân tích severity, actionability, effort, after-hours disruption và recovery burden.

### 13.4. Service ownership và team capacity

Nếu một capability có support tier 24x7 nhưng không có primary/secondary rotation hoặc provider escalation, capacity plan đang thiếu. Không công bố support commitments vượt quá khả năng vận hành.

## 14. Staffing và skill allocation

### 14.1. Skill matrix

| Capability area | Skills cần thiết | Backup coverage |
| --- | --- | --- |
| Portal/catalog | Frontend/API, metadata, search | Ít nhất một backup |
| Provisioning | Workflow/orchestration, IaC, provider APIs | Primary + secondary |
| Runtime | Kubernetes, networking, Linux | On-call rotation |
| Identity/secrets | IAM, OIDC, KMS, secret lifecycle | Restricted specialist |
| Reliability | SLO, observability, incident response | Shared SRE capability |
| Product discovery | Developer research, prioritization | Product owner/PM |
| Automation | Scripting, APIs, workflow design | Maintainer + reviewer |

### 14.2. Bus factor và single points of knowledge

Không phân bổ tất cả work của một capability cho một chuyên gia duy nhất. Bảo đảm:
- Pairing/knowledge sharing.
- Runbooks.
- Code review.
- Backup maintainer.
- Rotation hoặc cross-training.
- Access được quản lý theo role.
- Succession/handover.

### 14.3. Capacity không chỉ là số người

Có thể cần:
- Thay đổi skill mix.
- Giảm service scope.
- Tăng automation.
- Outsource/provider support theo contract.
- Đầu tư training.
- Tách product/capability teams.
- Chuyển một capability sang managed service.

Tăng headcount không phải giải pháp duy nhất cho capacity shortage.

## 15. Budget và FinOps trong resource allocation

### 15.1. Các loại chi phí

- Engineering labor.
- Cloud/provider consumption.
- Tooling/license.
- On-call/support.
- Security/compliance.
- Training.
- Migration/deprecation.
- Observability/log retention.
- Backup/DR.
- Automation maintenance.

### 15.2. Funding model

Có thể dùng:
- Product funding cho core IDP.
- Shared platform funding cho capabilities dùng chung.
- Domain funding cho specialized capabilities.
- Consumer chargeback/showback cho usage.
- Project funding cho migration/one-off work.

Phải tránh để shared capability không có budget owner chỉ vì nhiều team cùng dùng.

### 15.3. FinOps signals

- Cost per active developer/team.
- Cost per provisioned resource.
- Cost per successful workflow.
- Idle/orphaned resource spend.
- Shared service utilization.
- Observability cost.
- Cost of support/toil.
- Automation maintenance cost.
- Savings after decommission/optimization.

### 15.4. Cost saving không tự động đồng nghĩa capacity released

Nếu automation tiết kiệm 100 giờ mỗi quý, team chỉ thực sự có thêm capacity nếu:
- Công việc cũ biến mất.
- Workflow mới không tạo support burden tương đương.
- Engineer time được tái phân bổ có chủ đích.
- Adoption đủ lớn.
- Maintenance cost được tính.

Ghi rõ capacity released được dùng vào outcome nào tiếp theo.

## 16. Quarterly planning và mid-cycle review

### 16.1. Quarterly planning inputs

- Product strategy/outcomes.
- Current SLO and error budget.
- Incident/postmortem actions.
- Support/on-call demand.
- Toil inventory.
- Security/compliance deadlines.
- Provider lifecycle.
- Consumer roadmap and feedback.
- Capacity by skill.
- Budget/cost forecast.
- Carry-over and WIP.

### 16.2. Planning sequence

1. Tính available capacity.
2. Reserve run/support obligations.
3. Xác định mandatory risk/security work.
4. Xem toil backlog và chọn automation bets.
5. Chọn product development bets.
6. Kiểm tra dependency/skill/capacity.
7. Giới hạn WIP.
8. Ghi deferred work và risk acceptance.
9. Publish commitments.
10. Đặt mid-cycle review.

### 16.3. Mid-cycle review

Review:
- Actual vs planned capacity.
- Incident/interrupt hours.
- Toil reduction realized.
- Delivery outcomes.
- Blocked dependencies.
- SLO/error budget.
- Budget/cost variance.
- New provider/security deadlines.
- WIP and carry-over.

Điều chỉnh dựa trên evidence và ghi decision record.

### 16.4. Reallocation rules

Một reallocation cần ghi:
- Trigger.
- Capacity change.
- Work deferred/cancelled.
- Decision owner.
- Consumer impact.
- Duration.
- Review date.
- New expected outcome.

Không âm thầm giảm quality hoặc bỏ security work để giữ nguyên feature roadmap.

## 17. Governance và decision rights

### 17.1. Ai quyết định?

| Decision | Accountable owner | Input |
| --- | --- | --- |
| Product portfolio priorities | Platform product owner | Consumers, capability owners |
| Capacity allocation | Engineering manager/platform lead | Product, SRE, infrastructure |
| On-call reserve | Service/operations owner | Incident history, support tier |
| Security mandatory work | Security authority/risk owner | Platform/infrastructure/app owners |
| Toil automation investment | Capability owner | Consumers, operations data |
| Cloud budget/quota | Infrastructure/FinOps owner | Platform and consumers |
| Scope reduction | Product owner | Engineering lead, service owners |
| Emergency reallocation | Incident commander/engineering authority | Relevant team leads |

### 17.2. Governance cadence

- Weekly: support demand, interrupts, WIP, blockers.
- Biweekly: roadmap/capacity checkpoint.
- Monthly: toil inventory, SLO, cost and staffing.
- Quarterly: product portfolio and capacity allocation.
- Semiannual: skill coverage, operating model and service tier review.

Cadence phải đủ nhẹ để không tạo thêm meeting toil.

### 17.3. Escalation

Khi capacity không đủ:
1. Xác định nghĩa vụ không thể hoãn.
2. Đo demand và risk.
3. Đề xuất scope/sequence trade-off.
4. Nêu work bị trì hoãn và hậu quả.
5. Escalate tới decision owner.
6. Ghi decision/risk acceptance.
7. Thông báo affected consumers.

Không yêu cầu engineer âm thầm làm thêm giờ để che capacity gap.

## 18. Operating model cho các nhóm khác nhau

### 18.1. Centralized platform team

Một team trung tâm quản lý portal, templates, provisioning và support. Cần reserve capacity cho:
- Product roadmap.
- Platform on-call.
- Integration maintenance.
- Consumer enablement.
- Toil reduction.

Rủi ro là mọi request dồn về một nhóm; cần published boundaries và federated contribution.

### 18.2. Federated platform

Core team sở hữu product contracts; domain teams sở hữu data/runtime/network capabilities. Capacity planning cần:
- Shared roadmap dependencies.
- Cross-team capacity commitments.
- OLA.
- Joint incident drills.
- Funding model.
- Dependency-aware sequencing.

### 18.3. Embedded platform engineers

Engineer làm gần product teams. Cần giữ thời gian cho:
- Local developer friction.
- Reusable upstream improvements.
- Core platform alignment.
- Knowledge sharing.
- Cross-team support.

Không để mọi automation chỉ tồn tại trong một team và không được upstream.

### 18.4. Hybrid

Core team bảo vệ shared platform; domain teams cung cấp capabilities; app teams đóng góp và dùng paved roads. Capacity plan cần phân biệt:
- Core product work.
- Domain capability work.
- Shared operational work.
- Consumer contribution/maintenance.

## 19. Ví dụ capacity plan theo quý

**Bối cảnh giả định:** Team Platform có 7 engineers. Sau khi trừ nghỉ phép, meetings, on-call, support và routine operations, team có 420 planned engineering hours mỗi tháng cho một quý.

### 19.1. Phân bổ minh họa

| Workstream | Capacity/tháng | Tỷ lệ |
| --- | ---: | ---: |
| Build product capabilities | 189 h | 45% |
| Toil reduction/automation | 84 h | 20% |
| Reliability/security/tech debt | 105 h | 25% |
| Docs/enablement/experiments | 42 h | 10% |
| **Total planned capacity** | **420 h** | **100%** |

Run/on-call/support đã được tính và reserve trước khi có 420 planned hours.

### 19.2. Các bets

**Build**
- Service catalog ownership view.
- Template upgrade workflow.
- Self-service queue provisioning.

**Toil**
- Automated resource owner/TTL reconciliation.
- Support evidence bundle.
- Certificate expiry checks.

**Reliability/security**
- Workflow idempotency.
- Policy evaluation observability.
- Recovery drill cho portal state.

**Enablement**
- Migration guide.
- Contributor office hours.
- Developer journey research.

### 19.3. Điều chỉnh giữa quý

Sau tháng đầu:
- Incident hours vượt reserve 30%.
- Một provider API deprecation được công bố.
- Certificate automation giảm manual checks.
- Catalog adoption tăng nhưng template migration còn blocked.

Quyết định:
1. Dùng interrupt reserve cho incident.
2. Chuyển một phần planned build sang provider migration.
3. Giữ security/reliability commitment.
4. Hoãn một feature ít consumer.
5. Tăng support diagnostics automation.
6. Review lại capacity sau hai tuần.

### 19.4. Đánh giá kết quả

Không chỉ báo cáo số feature shipped. Cần xem:
- Provisioning success và lead time.
- Toil hours giảm thực tế.
- Incident/interrupt hours.
- Error budget/SLO.
- Template adoption.
- Provider migration completion.
- Developer satisfaction.
- Maintenance burden của automation mới.

## 20. Metrics cho resource allocation

### 20.1. Capacity metrics

- Planned vs actual hours theo workstream.
- Interrupt percentage.
- On-call/incident effort.
- WIP and carry-over.
- Forecast accuracy.
- Capacity by skill.
- Unplanned work ratio.
- Blocked/waiting time.

### 20.2. Build metrics

- Outcome attainment.
- Lead time.
- Adoption.
- Deployment success.
- Time to first service.
- Consumer reach.
- Change failure rate.

### 20.3. Run metrics

- Service SLO.
- Incident count/severity.
- MTTA/MTTR.
- Support backlog age.
- On-call pages/actionability.
- Maintenance completion.
- Recovery test success.

### 20.4. Toil metrics

- Manual hours per month.
- Repeated task frequency.
- Rework/error rate.
- Automation adoption.
- Hours saved realized.
- Automation failure/maintenance hours.
- Toil per active service/team.
- Time returned to engineering.

### 20.5. Financial metrics

- Engineering cost by workstream.
- Cloud cost and unit cost.
- Cost per successful provisioning.
- Shared capability cost allocation.
- Automation payback.
- Residual/idle resource cost.

### 20.6. Không tối ưu utilization 100%

Nếu mọi engineer đều được phân công 100% planned work:
- Không còn buffer cho incident.
- Queue và wait time tăng.
- Context switching tăng.
- Review delay tăng.
- Work bị carry-over.
- On-call fatigue tăng.

Một lượng slack có chủ đích giúp hệ thống hấp thụ biến động và giữ flow ổn định.

## 21. Anti-patterns trong phân bổ nguồn lực

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng headcount làm planned capacity | Roadmap quá cam kết | Trừ run, leave, meetings và interrupts |
| 100% capacity dành cho feature | Reliability/toil tích tụ | Reserve operational và improvement work |
| Run work là phần dư | On-call overload | Support demand được dự báo |
| Toil không được đo | Automation không được ưu tiên | Inventory frequency/effort/risk |
| Tự động hóa quy trình chưa ổn định | Tạo toil mới | Simplify/standardize trước |
| Tỷ lệ capacity cứng cho mọi quý | Không thích ứng demand | Review theo signals |
| Mọi request đều urgent | Roadmap bị phân mảnh | Severity/priority taxonomy |
| Không có interrupt budget | Focus work bị phá vỡ | Reserve và reallocation rules |
| Không có WIP limit | Context switching cao | Giới hạn active bets |
| Chỉ tính build cost | Automation không được maintain | Lifecycle cost |
| Không có skill matrix | Capacity đủ trên giấy nhưng thiếu skill | Skill-based planning |
| Một người giữ mọi kiến thức | Single point of failure | Backup/rotation/docs |
| Tăng headcount để chữa toil | Chi phí tăng mà root cause còn | Root-cause automation |
| Đo ticket count thay effort | Ước lượng sai demand | Effort/frequency/severity |
| Không ghi work bị hoãn | Risk bị che giấu | Decision/risk register |
| Không đo realized savings | Business case không được kiểm chứng | Baseline và post-release measurement |
| Automation không có owner | Workflow orphaned | Named maintainer |
| Dùng overtime làm buffer | Burnout và chất lượng giảm | Staffing/scope adjustment |
| Capacity plan không liên kết budget | Không có nguồn lực thực thi | FinOps/funding alignment |
| Không review giữa quý | Forecast sai kéo dài | Mid-cycle checkpoint |

## 22. Case study: platform team bị quá tải bởi support và toil

**Bối cảnh giả định:** Công ty Đại Dương có 32 application teams dùng IDP. Platform team có 8 engineers. Trong hai quý gần đây:
- 45% effort dành cho support/on-call.
- 35% dành cho feature roadmap.
- 20% dành cho maintenance.
- Toil reduction gần như không có capacity.
- Nhiều request database access và orphaned resource cleanup vẫn xử lý thủ công.
- Engineer thường bị interrupt trong lúc làm feature.
- Roadmap carry-over tăng.
- Một số alert lặp lại nhiều lần.

### 22.1. Baseline

Trong một tháng, team đo:
- 70 database access requests × 15 phút = 17.5 giờ.
- 40 orphaned resource reviews × 20 phút = 13.3 giờ.
- 25 support evidence bundles × 12 phút = 5 giờ.
- 60 certificate checks × 5 phút = 5 giờ.
- Tổng khoảng 40.8 person-hours/tháng, chưa tính coordination/rework.

### 22.2. Phân tích

- Support demand cao một phần vì self-service diagnostics yếu.
- Resource ownership metadata stale khiến cleanup cần người tra cứu.
- Certificate checks có pattern ổn định và có thể tự động.
- Alert noise chiếm on-call effort.
- Roadmap chưa tính actual support reserve.

### 22.3. Kế hoạch

1. Reserve run/on-call capacity theo historical demand.
2. Dành một phần planned capacity cho ba automation bets.
3. Chuẩn hóa database access policy và inputs.
4. Tạo owner/TTL reconciliation cho resource catalog.
5. Tự động expiry checks và rotation reminders cho certificates.
6. Tạo sanitized support evidence bundle.
7. Tune alerts và tạo runbooks.
8. Giới hạn WIP feature roadmap còn hai major bets.
9. Review actual capacity mỗi hai tuần.

### 22.4. Kết quả giả định sau hai quý

- Manual access effort giảm 70%.
- Orphaned resource review effort giảm 60%.
- Certificate checking effort giảm 80%.
- Support evidence collection giảm 50%.
- Toil hours được chuyển sang template migration và reliability improvements.
- Incident page noise giảm.
- Roadmap predictability tăng.

Đây là kết quả minh họa. Khi áp dụng cần đo baseline và realized savings, đồng thời tính maintenance cost của automation.

## 23. Bài tập thực hành: lập kế hoạch capacity cho IDP

**Bối cảnh giả định:** Platform team có 6 engineers, mỗi người làm việc 40 giờ/tuần. Một quý có 13 tuần. Ước lượng:
- Nghỉ phép/ngày lễ: 6% gross capacity.
- Meetings/coordination: 12%.
- On-call/incident reserve: 15%.
- Routine support/operations: 17%.
- Remaining time là planned engineering capacity.

Demand trong quý:
- Build: service catalog ownership view và template upgrade.
- Run: provider upgrades, incident response, routine maintenance.
- Toil: access requests, certificate checks, orphaned resources.
- Reliability/security: workflow idempotency và IAM review.
- Enablement: docs và consumer training.

### 23.1. Nhiệm vụ

1. Tính gross và available planned capacity.
2. Phân loại demand theo BUILD/RUN/TOIL/RELIABILITY/SECURITY/ENABLEMENT.
3. Tạo capacity pools và đề xuất tỷ lệ.
4. Ước lượng toil hours theo frequency × average effort × people.
5. Chọn ba automation bets theo value/effort/risk.
6. Xác định work bắt buộc và hard deadlines.
7. Lập WIP limit và interrupt budget.
8. Chọn skill owners/backup cho từng capability.
9. Đưa cloud cost và automation maintenance vào budget.
10. Viết quarterly commitments và deferred work.
11. Định nghĩa trigger reallocation khi incident vượt reserve.
12. Thiết kế mid-cycle review.
13. Chọn 10 metrics và baseline.
14. Viết 90-day plan triển khai.

### 23.2. Gợi ý hướng giải

Gross capacity:

\[
6 \times 40 \times 13 = 3{,}120 \text{ hours}
\]

Tổng deductions theo giả định:

\[
6\% + 12\% + 15\% + 17\% = 50\%
\]

Planned engineering capacity:

\[
3{,}120 \times 50\% = 1{,}560 \text{ hours}
\]

Một phương án có thể reserve phần planned capacity cho:
- Build 45%.
- Toil 20%.
- Reliability/security/tech debt 25%.
- Enablement 10%.

Tỷ lệ cần điều chỉnh theo incident history, skill availability, deadlines và product priorities. Không dùng tỷ lệ mẫu để thay thế evidence.

## 24. Checklist phân bổ nguồn lực

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Work taxonomy thống nhất? | BUILD/RUN/TOIL/RISK/DEBT |
| Gross và available capacity phân biệt? | Capacity calculation |
| Leave/meetings/support/on-call đã trừ? | Historical effort |
| Capacity theo skill được xem xét? | Skill matrix/backup |
| Demand có source và evidence? | Intake/backlog |
| Incident/security hard gates rõ? | Severity/risk policy |
| Support reserve có căn cứ? | Incident/ticket history |
| Toil được inventory? | Frequency/effort/error data |
| Automation có owner? | Maintainer/support route |
| Automation ROI có lifecycle cost? | Build + maintenance estimate |
| Shared value/reuse được xem xét? | Consumer evidence |
| Prioritization có minh bạch? | Scoring/decision record |
| Interrupt budget có trigger? | Reallocation policy |
| WIP limit được áp dụng? | Active bets |
| On-call có backup và runbook? | Rotation/readiness |
| Funding/FinOps được liên kết? | Budget/cost forecast |
| Deferred work có owner/review date? | Backlog metadata |
| Quarterly plan có outcome? | Product scorecard |
| Mid-cycle review có cadence? | Planning calendar |
| Reallocation có decision owner? | Decision record |
| Work bị hoãn và risk được công bố? | Consumer communication |
| Realized toil savings được đo? | Before/after baseline |
| Maintenance cost được theo dõi? | Automation operating hours |
| Developer experience được đo? | Journey/satisfaction metrics |
| Capacity plan được review sau incident? | Post-incident actions |

## 25. Ghi nhớ

- **Phân bổ nguồn lực phải bắt đầu từ capacity thực tế**, sau khi trừ nghỉ phép, meetings, support, on-call và nghĩa vụ vận hành.
- Phân biệt build, run, toil reduction, reliability/security, technical debt và enablement để nhìn đúng demand.
- Run work là nghĩa vụ liên tục của service owner; không để roadmap chiếm hết capacity.
- Toil là công việc lặp lại, thủ công, có thể tự động hóa và tạo ít giá trị lâu dài. Đo frequency, effort, rework và risk trước khi đầu tư.
- Tự động hóa cần tính cả build cost, adoption, failure handling và maintenance cost; chuẩn hóa quy trình trước khi tự động hóa.
- Chọn fixed allocation, capacity pools, quarterly bets hoặc dynamic allocation theo maturity và demand; tỷ lệ ví dụ không phải benchmark chung.
- Bảo vệ interrupt budget, WIP limits và focus time để giảm context switching và on-call fatigue.
- Capacity cần tính theo skill, backup coverage và service support tier, không chỉ tổng số engineer hours.
- Kết nối product planning với security/reliability obligations, cloud cost, FinOps và funding.
- Khi reallocate, ghi trigger, work bị hoãn, decision owner, consumer impact và review date.
- Đo build outcomes, service health, toil hours saved, automation maintenance, forecast accuracy và developer experience.
- Mục tiêu là tạo capacity bền vững cho đổi mới bằng cách vận hành ổn định và loại bỏ công việc lặp lại, không phải tối đa hóa utilization của từng engineer.

**Câu hỏi tự kiểm tra:** Một platform team dành gần hết capacity cho feature roadmap, trong khi on-call và support liên tục interrupt, các thao tác access/resource cleanup vẫn làm thủ công và incident lặp lại. Bạn sẽ tính lại capacity, phân loại demand, chọn toil automation nào trước và thiết lập trigger reallocation ra sao?
