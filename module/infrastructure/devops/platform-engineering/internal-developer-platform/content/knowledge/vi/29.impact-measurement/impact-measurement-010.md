# Điều chỉnh ưu tiên sản phẩm theo kết quả và chi phí duy trì

Một Internal Developer Platform (IDP) đã triển khai nhiều capabilities: service catalog, template tạo service, self-service database, preview environments, deployment workflows, policy checks và dashboard chi phí. Mỗi nhóm đều có yêu cầu mới. Developer muốn thêm template và tích hợp; SRE muốn cải thiện reliability; Security muốn nâng cấp scanner; Platform team phải cập nhật Kubernetes, workflow engine và các phiên bản provider APIs. Trong khi đó, một số tính năng ít được dùng nhưng vẫn tốn công trực, bảo trì và hỗ trợ. Roadmap vẫn tiếp tục nhận feature requests theo mức độ ồn ào của stakeholder, còn chi phí duy trì ngày càng chiếm thời gian của đội platform.

Đây là bài toán **điều chỉnh ưu tiên sản phẩm theo kết quả và chi phí duy trì**. Một roadmap tốt cần liên tục xem lại tính năng nào tạo ra outcome có giá trị, tính năng nào không còn phù hợp, khoản đầu tư nào làm giảm toil/risk và khoản nào tạo thêm gánh nặng vận hành lâu dài.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những golden paths. Điều chỉnh ưu tiên cần dựa trên kết quả developer nhận được: thời gian đưa service vào trạng thái sẵn sàng, tỷ lệ self-service thành công, reliability, security posture, mức sử dụng capabilities và chi phí vận hành để duy trì chúng.

Nguyên tắc cốt lõi:

> **Ưu tiên outcome thay vì số lượng feature đã giao. Đánh giá toàn bộ vòng đời của mỗi capability: giá trị sử dụng, chi phí xây dựng, chi phí duy trì, rủi ro và chi phí cơ hội. Giữ lại, cải tiến, thay thế hoặc ngừng tính năng dựa trên bằng chứng và review định kỳ.**

## 1. Vì sao roadmap phải thay đổi theo kết quả?

Khi IDP mới ra mắt, roadmap thường tập trung vào việc tạo capabilities cơ bản. Sau khi có người dùng, câu hỏi thay đổi:

- Developer có hoàn thành công việc nhanh hơn không?
- Tỷ lệ self-service thành công có tăng không?
- Ticket và manual intervention có giảm không?
- Platform có đáp ứng SLO và security requirements không?
- Capability có được dùng thường xuyên và đúng mục đích không?
- Chi phí support, on-call, upgrades và incident response có tăng không?
- Có feature nào tạo ít giá trị nhưng vẫn giữ nhiều operational burden?

Một feature được release không đồng nghĩa nó tạo outcome. Số lượng templates, API endpoints hoặc integrations là output. Thời gian provisioning giảm, first-time success tăng, developer tự phục vụ được nhiều hơn và incidents giảm mới là outcomes.

Roadmap cần phản ánh kết quả quan sát được và thay đổi theo dữ liệu mới. Việc ưu tiên không kết thúc khi feature được launch.

## 2. Phân biệt output, outcome và impact

| Khái niệm | Câu hỏi | Ví dụ trong IDP |
| --- | --- | --- |
| **Output** | Đội đã xây hoặc phát hành gì? | Thêm 5 service templates. |
| **Outcome** | Hành vi hoặc hiệu quả nào thay đổi? | Tỷ lệ service bootstrap thành công ngay lần đầu tăng. |
| **Impact** | Kết quả có ý nghĩa gì với tổ chức? | Team đưa sản phẩm ra thị trường nhanh hơn, giảm vận hành thủ công. |
| **Maintenance burden** | Cần bỏ ra gì để giữ kết quả đó? | Upgrade templates, xử lý compatibility và hỗ trợ người dùng. |

Output vẫn cần để theo dõi delivery, nhưng không nên dùng số lượng output làm đại diện duy nhất cho thành công sản phẩm.

### Ví dụ

Feature: tạo preview environment tự động.

- Output: workflow và API đã được triển khai.
- Outcome: developer tạo preview mà không cần ticket; median time-to-ready giảm.
- Impact: feedback vòng lặp nhanh hơn, giảm thời gian chờ review.
- Maintenance burden: cleanup controllers, provider API changes, storage retention, support và incident response.

Đánh giá đầy đủ phải nhìn cả bốn mặt.

## 3. Bắt đầu từ mục tiêu sản phẩm và người dùng nội bộ

IDP có nhiều nhóm khách hàng:

- Application developers.
- Service owners và engineering leads.
- SRE/platform operators.
- Security/compliance teams.
- Finance/FinOps.
- Release managers và incident responders.

Mỗi persona có nhu cầu khác nhau. Một capability giảm thời gian tạo database có thể có giá trị cao với developer nhưng tạo thêm burden cho DBA nếu thiếu policy và lifecycle automation.

Vì vậy, mỗi initiative cần nêu:

1. Persona nào đang gặp vấn đề?
2. Công việc cụ thể nào bị cản trở?
3. Baseline hiện tại là gì?
4. Outcome mong muốn và thời hạn đo?
5. Nhóm nào hưởng lợi và nhóm nào phải vận hành?
6. Chi phí duy trì và rủi ro phát sinh là gì?

Không ưu tiên một feature chỉ vì có nhiều người yêu cầu. Cần hiểu vấn đề và quy mô người dùng thực sự gặp nó.

## 4. Xây outcome tree cho Internal Developer Platform

Outcome tree nối mục tiêu tổ chức với hành vi và capabilities:

~~~mermaid
flowchart TD
    IMPACT["Developer delivery faster and safer"]
    DX["Developer experience"]
    REL["Reliability and security"]
    EFF["Platform efficiency"]
    DX1["Shorter time to ready"]
    DX2["Higher self-service success"]
    REL1["Fewer failed deployments"]
    REL2["Policy coverage and recovery"]
    EFF1["Lower manual toil"]
    EFF2["Lower cost per successful journey"]
    CAP["Templates, APIs, workflows, guardrails"]
    IMPACT --> DX
    IMPACT --> REL
    IMPACT --> EFF
    DX --> DX1
    DX --> DX2
    REL --> REL1
    REL --> REL2
    EFF --> EFF1
    EFF --> EFF2
    DX1 --> CAP
    DX2 --> CAP
    REL1 --> CAP
    REL2 --> CAP
    EFF1 --> CAP
    EFF2 --> CAP
~~~

Một capability có thể ảnh hưởng nhiều outcomes. Cần chọn outcome chính để đánh giá thành công và ghi nhận các tác động phụ, tránh gán mọi cải thiện cho cùng một feature.

## 5. Chọn outcome metrics có thể hành động

Một metric hữu ích phải:

- Gắn với một quyết định hoặc hành vi cụ thể.
- Có định nghĩa, owner và nguồn dữ liệu.
- Có baseline và target.
- Có phân đoạn theo journey/persona/service.
- Có thể thay đổi khi team thực hiện hành động.
- Không khuyến khích hành vi gây hại khi tối ưu metric.

Ví dụ:

| Outcome | Metric | Guardrail đi kèm |
| --- | --- | --- |
| Tạo service nhanh hơn | Time-to-first-ready | First-pass success, security coverage |
| Self-service tốt hơn | Successful self-service rate | Rejection quality, incident rate |
| Giảm toil | Manual intervention minutes/journey | Review quality, policy compliance |
| Deploy tin cậy hơn | Deployment success rate | Change failure rate, rollback time |
| Catalog hữu ích hơn | Active services with verified ownership | Metadata freshness |
| Platform hiệu quả hơn | Cost per successful journey | SLO, utilization, developer satisfaction |

Không dùng một metric đơn lẻ để quyết định. Tốc độ có thể tăng nhưng reliability giảm; automation có thể giảm ticket nhưng tạo nhiều exception không được kiểm soát.

## 6. Baseline, target và measurement window

Trước khi triển khai initiative, xác định:

- Baseline value và thời gian đo.
- Population/cohort được tính.
- Inclusion/exclusion rules.
- Target và mức thay đổi có ý nghĩa.
- Measurement window sau launch.
- Seasonality và các thay đổi đồng thời.
- Data source và owner.

Ví dụ, mục tiêu giảm median time-to-ready từ 20 phút xuống 12 phút trong nhóm service mới tạo qua golden path, đo trong 8 tuần. Cần giữ cùng định nghĩa start/end events và tách các services có provisioning dependency khác biệt.

Nếu không có baseline, team chỉ có thể nói feature đã launch, chưa chứng minh được kết quả.

## 7. Đo adoption mà không nhầm với value

Adoption metrics:

- Eligible teams/services.
- Activated teams.
- Monthly active developers.
- Active services using a capability.
- Repeat usage.
- Template adoption.
- API/portal usage.
- Retention theo cohort.

Nhưng adoption cao không luôn đồng nghĩa value cao. Một feature có thể được dùng vì policy bắt buộc hoặc không có alternative, dù trải nghiệm kém.

Kết hợp adoption với:

- Task success.
- Time-to-complete.
- Error/retry rate.
- Support tickets.
- Developer feedback.
- Outcome của service sau khi dùng capability.

### Funnel ví dụ

~~~mermaid
flowchart LR
    ELIGIBLE["Eligible teams"]
    DISCOVER["Discovered capability"]
    START["Started journey"]
    SUCCESS["Completed successfully"]
    REPEAT["Repeated use"]
    ELIGIBLE --> DISCOVER --> START --> SUCCESS --> REPEAT
~~~

Mỗi bước có thể có drop-off khác nhau. Cần tìm lý do: thiếu discoverability, policy denial, queue wait, documentation hay capability không phù hợp.

## 8. Maintenance cost là gì?

Maintenance cost là chi phí cần thiết để capability tiếp tục hoạt động an toàn, tương thích và hữu ích sau khi launch.

Bao gồm:

- Dependency upgrades và compatibility fixes.
- Security patches và vulnerability remediation.
- On-call, incident response và recovery.
- Monitoring, alerting và capacity operations.
- Support tickets và user assistance.
- Template/API version management.
- Documentation và training.
- Data migrations và deprecation support.
- Compliance evidence và audit work.
- Cloud/runtime resources của chính capability.

Maintenance cost không chỉ là tiền cloud. Một integration rẻ về compute nhưng thường xuyên hỏng do provider API thay đổi có thể tiêu tốn nhiều engineer-hours.

## 9. Phân loại chi phí vòng đời

| Giai đoạn | Chi phí |
| --- | --- |
| Discover/design | Research, product discovery, architecture, security review |
| Build | Engineering, testing, integration, documentation |
| Launch | Migration, onboarding, communications, support |
| Run | Compute, storage, licenses, observability |
| Maintain | Upgrades, patches, compatibility, support, on-call |
| Change | Feature improvements, schema/data migrations |
| Retire | Decommission, user migration, data retention, cleanup |

Một feature có build cost thấp vẫn có thể có lifecycle cost cao nếu cần duy trì nhiều compatibility branches hoặc hỗ trợ nhiều providers.

## 10. Đo operational burden theo hoạt động

Ghi nhận effort theo activity:

- Support/debugging.
- Incident response.
- Upgrade/patch.
- Manual provisioning.
- Policy exception review.
- Compatibility testing.
- Documentation maintenance.
- Data cleanup.
- Capacity tuning.

Mỗi record có thể gồm:

- Capability ID/version.
- Activity category và reason code.
- Role/team.
- Active effort minutes.
- Incident/ticket/change reference.
- Planned/unplanned classification.
- Measurement method.

Đo theo capability giúp phát hiện feature nào đang tạo toil. Không dùng số giờ này để xếp hạng cá nhân; mục tiêu là cải thiện sản phẩm và quy trình.

## 11. Fixed, variable và marginal maintenance cost

Phân biệt:

- **Fixed cost:** baseline team/on-call, platform subscriptions và minimum runtime.
- **Variable cost:** support volume, runner minutes, API usage, storage.
- **Marginal cost:** chi phí tăng thêm khi có thêm một consumer hoặc workload.
- **Avoidable cost:** phần có thể loại bỏ nếu retire hoặc thay thế capability.
- **Stranded cost:** khoản chưa giảm ngay dù capability đã ngừng dùng, ví dụ commitment hoặc contract chưa hết hạn.

Khi đánh giá retire một feature, không giả định toàn bộ allocated baseline biến mất. Chỉ tính savings có thể thực sự tránh được và thời điểm khoản chi có thể giảm.

## 12. Tính maintenance cost theo capability

Một mô hình đơn giản:

\[
\text{Annual maintenance cost}=
\text{Run cost}
+\text{Labor cost}
+\text{Support cost}
+\text{Risk/remediation cost}
\]

Labor cost có thể ước lượng:

\[
\text{Labor cost}=\sum_r
\text{Hours}_r\times\text{Loaded rate}_r
\]

Ví dụ một template engine có:

| Thành phần | Chi phí năm |
| --- | ---: |
| Runtime, storage và observability | 2.400 USD |
| Upgrade/compatibility: 80 giờ × 70 USD | 5.600 USD |
| Support: 30 giờ × 50 USD | 1.500 USD |
| Security remediation: 12 giờ × 80 USD | 960 USD |
| **Tổng** | **10.460 USD** |

Đây là estimate minh họa. Risk/remediation cost chỉ nên cộng riêng nếu chưa nằm trong labor/support trên. Không cộng một incident labor lần thứ hai qua cả support và risk bucket.

## 13. Chi phí cơ hội và capacity của đội platform

Maintenance không chỉ tiêu tiền mà còn chiếm engineering capacity:

- Một tuần upgrade có thể làm chậm roadmap feature.
- On-call load cao làm giảm thời gian thiết kế.
- Nhiều API versions kéo dài compatibility testing.
- Provider integrations cần theo dõi release cadence.
- Một feature ít dùng vẫn cần security patch và ownership.

Có thể đo:

- Maintenance hours / total engineering capacity.
- Unplanned work ratio.
- On-call pages theo capability.
- Upgrade frequency và time-to-patch.
- Support tickets per active consumer.
- Time spent maintaining deprecated versions.

Chi phí cơ hội phải được thể hiện riêng với cash cost. Không tự động quy đổi mọi giờ kỹ sư thành tiền mặt có thể tiết kiệm được; một số capacity có thể được tái phân bổ thay vì giảm ngân sách.

## 14. Total cost of ownership và horizon

TCO cần có time horizon:

- 12 tháng để xem chi phí vận hành gần hạn.
- 24–36 tháng để xem compatibility, upgrades và lifecycle.
- Contract/commitment term nếu có.

Một mô hình:

\[
\text{TCO}_{H}=
\text{Build}
+\sum_{t=1}^{H}\text{Run and maintain}_t
+\text{Change}
+\text{Retire}
\]

Nếu so sánh build internally với buy/managed service, dùng cùng scope, reliability, security, support và time horizon. Không so sánh giá license của vendor với toàn bộ internal cost mà bỏ qua migration hoặc operational work.

## 15. Tránh double counting trong maintenance model

Các nguồn chi phí có thể overlap:

- On-call salary đã nằm trong platform team baseline.
- Incident hours đã nằm trong maintenance labor.
- Shared observability allocation đã bao gồm log storage.
- License cost đã nằm trong central platform budget.
- Upgrade work được ghi trong ticket và timesheet.
- Build cost đã được phân bổ qua capital/project accounting.

Đặt accounting rules:

1. Mỗi source cost có treatment và owner.
2. Tách actual cash spend khỏi analytical allocation.
3. Gắn labor với activity và measurement method.
4. Không cộng lại shared costs đã phân bổ.
5. Ghi rõ khoản nào avoidable khi retire.
6. Lưu assumptions và cost basis.

Một model ước lượng có thể hữu ích cho roadmap nhưng phải ghi rõ phần nào là cash cost, allocated cost và opportunity cost.

## 16. Giá trị và maintenance burden phải cùng một scorecard

Mỗi capability có thể được đánh giá theo:

### Value dimensions

- Số teams/developers được hưởng lợi.
- Tần suất và criticality của workflow.
- Time saved và task success.
- Reliability/security/compliance outcomes.
- Strategic enablement và platform adoption.
- Developer satisfaction.

### Cost/burden dimensions

- Build/change investment.
- Annual run and maintenance cost.
- Support/on-call burden.
- Upgrade/compatibility complexity.
- Operational risk và blast radius.
- Opportunity cost và capacity consumed.

Không nên chỉ lấy adoption trừ maintenance cost. Một capability security có thể ít được gọi trực tiếp nhưng tạo risk reduction bắt buộc; một control plane feature có thể không có UI usage nhưng bảo vệ toàn platform.

## 17. Evidence confidence và mức độ chắc chắn

Ưu tiên cần xét chất lượng bằng chứng:

| Confidence | Bằng chứng |
| --- | --- |
| High | Telemetry đầy đủ, cohort rõ, baseline ổn định, outcome lặp lại. |
| Medium | Có usage và feedback nhưng attribution/coverage còn hạn chế. |
| Low | Chủ yếu là ý kiến, estimate sơ bộ hoặc sample nhỏ. |

Một initiative value cao nhưng confidence thấp có thể phù hợp với discovery hoặc pilot nhỏ trước khi đầu tư lớn. Một maintenance burden đã được đo rõ có thể cần hành động ngay dù value khó quy đổi thành tiền.

## 18. Đánh giá tác động: correlation không phải causation

Nếu time-to-ready giảm sau khi phát hành template mới, chưa chắc template là nguyên nhân duy nhất. Có thể đồng thời:

- Provider API cải thiện.
- Cluster capacity tăng.
- Team chuyển sang workload đơn giản hơn.
- Build cache được làm nóng.
- Policy thay đổi.
- Traffic thấp hơn trong measurement window.

Để tăng confidence:

- So sánh cohort tương đương.
- Dùng before/after với cùng định nghĩa và seasonality.
- Thử nghiệm rollout theo nhóm khi phù hợp.
- Phân tích stage-level metrics.
- Ghi nhận các thay đổi đồng thời.
- Dùng qualitative feedback để giải thích số liệu.

Không tuyên bố causal impact mạnh hơn thiết kế đo lường cho phép.

## 19. Prioritization framework: value, cost, risk và confidence

Một scorecard có thể gồm:

| Tiêu chí | Câu hỏi |
| --- | --- |
| Outcome impact | Mức cải thiện outcome mục tiêu là bao nhiêu? |
| Reach | Có bao nhiêu teams/journeys được hưởng lợi? |
| Strategic fit | Có hỗ trợ mục tiêu platform và business không? |
| Maintenance reduction | Có giảm toil, support hoặc operational risk không? |
| Delivery effort | Cần bao nhiêu engineering capacity để làm? |
| Ongoing cost | Chi phí duy trì sau launch là bao nhiêu? |
| Risk | Nếu trì hoãn hoặc triển khai sai thì tác động gì? |
| Confidence | Bằng chứng mạnh tới đâu? |

Score chỉ giúp thảo luận có cấu trúc. Không nên biến một công thức thành quyết định tự động nếu có security, compliance, reliability hoặc contractual constraints.

## 20. RICE và cách áp dụng cho platform initiatives

RICE thường gồm:

- Reach: số người/teams/journeys bị ảnh hưởng trong một kỳ.
- Impact: mức ảnh hưởng tới outcome.
- Confidence: độ tin cậy của estimate.
- Effort: công sức delivery.

\[
\text{RICE}=\frac{\text{Reach}\times\text{Impact}\times\text{Confidence}}{\text{Effort}}
\]

Ví dụ, cải thiện template validation có reach 80 teams, impact 2, confidence 0,8 và effort 4 person-weeks:

\[
\text{RICE}=\frac{80\times2\times0.8}{4}=32
\]

Điểm này chỉ để so sánh tương đối trong cùng cách chấm. RICE không tự phản ánh ongoing maintenance cost, risk bắt buộc hoặc cost of delay. Bổ sung maintenance forecast và guardrails riêng.

## 21. WSJF và cost of delay

Weighted Shortest Job First (WSJF) ưu tiên công việc theo cost of delay so với job size:

\[
\text{WSJF}=\frac{\text{Cost of Delay}}{\text{Job Size}}
\]

Cost of Delay có thể xét:

- User/business value bị trì hoãn.
- Time criticality.
- Risk reduction hoặc opportunity enablement.

Ví dụ security patch có deadline và risk exposure cao có thể được ưu tiên dù reach thấp. Một dashboard polish có reach cao nhưng không ảnh hưởng outcome critical có thể xếp sau.

WSJF phù hợp khi có dependency/time-critical work. Không dùng score thay thế security policy, incident priority hoặc regulatory deadlines.

## 22. Value-to-cost và maintenance-adjusted view

Một tỷ lệ đơn giản:

\[
\text{Value-to-cost ratio}
=\frac{\text{Expected outcome value over horizon}}
{\text{Build cost}+\text{Maintenance TCO}}
\]

Tuy nhiên, numerator thường không thể quy đổi chính xác thành tiền. Có thể dùng outcome units hoặc weighted score, miễn là công bố cách chấm.

Một cách khác là so sánh **net capacity impact**:

\[
\text{Net engineering capacity released}
=\text{Toil removed}
-\text{New maintenance effort}
\]

Ví dụ automation tiết kiệm 120 giờ/năm nhưng tạo 30 giờ upgrade/support, net capacity release là 90 giờ/năm. Đây là capacity estimate; không đồng nghĩa payroll giảm 90 giờ.

## 23. Guardrails trước khi xếp hạng

Một số công việc không nên bị đẩy xuống chỉ vì score thấp:

- Security vulnerability remediation theo deadline.
- Compliance/legal obligations.
- Critical reliability fixes.
- End-of-life dependencies.
- Data protection và backup gaps.
- Incident follow-up có risk cao.
- Contractual commitments.

Đặt mandatory work lane riêng, có owner và deadline. Phần roadmap còn lại mới so sánh theo outcome, cost, confidence và capacity.

## 24. Cân bằng portfolio: run, improve và innovate

Một roadmap bền vững cần nhiều loại đầu tư:

- **Run:** reliability, patches, upgrades, on-call, capacity.
- **Improve:** giảm toil, sửa friction, cải thiện existing journeys.
- **Innovate:** capability mới, integration mới, platform expansion.
- **Retire:** bỏ feature/versions không còn tạo giá trị.

Không có tỷ lệ cố định phù hợp mọi tổ chức. Tỷ lệ nên phản ánh operational maturity, incident load, technical debt và strategic priorities.

Nếu maintenance luôn bị dồn lại để ship features mới, burden sẽ tích lũy và cuối cùng làm giảm tốc độ delivery của toàn platform.

## 25. Phân loại quyết định cho từng capability

Mỗi review nên dẫn tới một quyết định:

| Quyết định | Khi phù hợp | Việc cần làm |
| --- | --- | --- |
| Scale | Outcome tốt, demand tăng, burden kiểm soát được | Tăng adoption/capacity và theo dõi SLO |
| Improve | Có value nhưng friction hoặc cost cao | Giảm toil, sửa UX, tối ưu architecture |
| Maintain | Value ổn định, chi phí hợp lý | Giữ SLO, patch và support |
| Consolidate | Nhiều capabilities chồng lặp | Hợp nhất API/template/workflows |
| Replace | Công nghệ/approach không còn phù hợp | Migration plan và compatibility |
| Sunset | Value thấp, burden cao, có alternative | Deprecation, migration và retire |
| Investigate | Evidence chưa đủ | Instrument, interview hoặc pilot |

Không nên xem sunset là thất bại. Ngừng một feature không còn giá trị có thể giải phóng capacity cho outcomes quan trọng hơn.

## 26. Lifecycle review cho feature và platform API

Một capability nên có:

- Product owner và technical owner.
- Target personas/outcomes.
- Adoption/usage metrics.
- SLO/security requirements.
- Maintenance cost baseline.
- Dependencies và compatibility policy.
- Review date.
- Deprecation/retirement path.

Review cadence có thể theo quý cho portfolio, hàng tháng cho operational burden và sau mỗi incident lớn cho reliability/security risks. Feature critical có thể cần review thường xuyên hơn.

## 27. Khi nào nên cải tiến, thay thế hoặc retire?

### Improve khi

- Outcome vẫn quan trọng.
- Adoption tốt hoặc có nhu cầu rõ.
- Maintenance burden đến từ vấn đề có thể sửa.
- Có thể giảm support, retry hoặc complexity bằng investment hợp lý.

### Replace khi

- Dependency đã end-of-life.
- API/architecture không đáp ứng scale/security.
- Vendor/provider support thay đổi.
- Có platform standard tốt hơn.
- Migration có lợi ích dài hạn và có đường chuyển đổi.

### Sunset khi

- Usage thấp và không có strategic requirement.
- Có alternative đáp ứng cùng use case.
- Maintenance/on-call burden cao.
- Không còn owner hoặc support contract.
- Risk/complexity vượt giá trị nhận được.

Sunset phải dựa trên evidence và consultation với consumers. Usage thấp không đủ nếu feature là control bắt buộc hoặc disaster recovery path.

## 28. Deprecation và migration plan

Một quy trình an toàn:

1. Công bố lý do và timeline.
2. Xác định consumers, versions và dependencies.
3. Cung cấp alternative và migration guide.
4. Đo adoption của alternative.
5. Gửi reminders và hỗ trợ nhóm bị ảnh hưởng.
6. Chuyển API/template sang deprecated/read-only nếu phù hợp.
7. Chặn tạo mới sau mốc đã công bố.
8. Migrate hoặc export state/data.
9. Retire runtime/resource và credentials.
10. Xác minh consumer count bằng zero và close audit.

Không xóa API hoặc template ngay khi announcement được gửi. Cần grace period, exception path và owner xác nhận cho consumers critical.

## 29. Opportunity cost của việc không làm

Mỗi initiative bị trì hoãn đều có cost of delay:

- Security exposure tiếp tục tồn tại.
- Manual toil tiếp tục tiêu tốn capacity.
- Developer onboarding chậm.
- Platform API cũ tăng compatibility burden.
- Capacity shortage gây queue wait và missed release windows.
- Một vendor contract hoặc dependency có thể hết hạn.

Roadmap cần ghi cả cost of doing và cost of not doing. Không phải mọi feature mới đều quan trọng hơn việc giảm một operational risk đang tích lũy.

## 30. Roadmap review: quy trình ra quyết định

Một cadence tham khảo:

1. Thu thập outcome và maintenance metrics.
2. Review thay đổi so với baseline/target.
3. Phân tích cohort và feedback.
4. Cập nhật TCO và operational burden.
5. Xác định mandatory work và constraints.
6. So sánh initiatives theo value, reach, confidence, effort và cost of delay.
7. Quyết định scale/improve/maintain/replace/sunset/investigate.
8. Phân bổ capacity và owner.
9. Công bố rationale, success metrics và review date.
10. Theo dõi outcome sau khi giao.

Quyết định phải có rationale để teams hiểu vì sao một yêu cầu được ưu tiên hoặc trì hoãn.

## 31. Ví dụ scorecard so sánh ba initiatives

Giả sử platform team cân nhắc:

- A: tự động cleanup preview environments.
- B: thêm một dashboard tùy chỉnh ít team yêu cầu.
- C: nâng cấp workflow engine đang gần end-of-support.

| Tiêu chí | A: Cleanup automation | B: Dashboard | C: Workflow upgrade |
| --- | ---: | ---: | ---: |
| Reach (teams) | 40 | 8 | 40 |
| Outcome impact (1–5) | 4 | 2 | 4 |
| Confidence (0–1) | 0,85 | 0,70 | 0,95 |
| Delivery effort (person-weeks) | 5 | 3 | 8 |
| Annual maintenance change | -120 giờ | +40 giờ | -80 giờ |
| Risk if delayed | Trung bình | Thấp | Cao |

RICE minh họa:

- A: \(40\times4\times0.85/5=27.2\)
- B: \(8\times2\times0.70/3\approx3.7\)
- C: \(40\times4\times0.95/8=19\)

Nếu chỉ nhìn RICE, A đứng đầu. Nhưng C có end-of-support risk cao và có thể là mandatory work; do đó nên xếp C vào lane bắt buộc hoặc deadline-driven. A có thể là ưu tiên cải thiện tiếp theo. B có thể chờ hoặc được thay bằng dashboard dùng chung nếu nhu cầu được xác nhận.

Số liệu minh họa. Annual maintenance change âm nghĩa là effort dự kiến giảm; cần xác minh bằng baseline và không coi estimate là savings đã đạt.

## 32. Tính net maintenance capacity sau initiative

Một initiative có thể tăng capability nhưng giảm toil:

| Hoạt động | Trước | Sau | Thay đổi |
| --- | ---: | ---: | ---: |
| Manual provisioning support | 180 giờ/năm | 60 giờ/năm | -120 |
| Template upgrade | 40 giờ/năm | 50 giờ/năm | +10 |
| Incident/retry handling | 70 giờ/năm | 35 giờ/năm | -35 |
| **Tổng effort** | **290** | **145** | **-145 giờ/năm** |

Net capacity released là 145 giờ/năm theo assumptions. Tuy nhiên, cần kiểm tra liệu workload có chuyển sang team khác hoặc chỉ giảm ticket count mà không giảm effort thực tế.

## 33. Portfolio dashboard

Dashboard cần trả lời:

### Outcome

- Time-to-ready và task success.
- Adoption/activation/retention.
- Deployment reliability và security coverage.
- Developer satisfaction.

### Maintenance

- Run/upgrade/support/on-call hours.
- Incident and vulnerability backlog.
- Deprecated versions và compatibility branches.
- Cost per active consumer/journey.

### Portfolio

- Initiatives theo outcome/strategic theme.
- Mandatory vs discretionary work.
- Build/maintenance effort.
- Decision: scale/improve/maintain/replace/sunset.
- Owner, target, confidence và review date.

Không xếp hạng teams bằng raw cost hoặc số tickets. Dashboard dùng để hiểu sản phẩm và phân bổ đầu tư, không tạo động cơ giấu incidents hoặc tránh hỗ trợ người dùng.

## 34. Governance và quyền quyết định

Phân định trách nhiệm:

| Vai trò | Trách nhiệm |
| --- | --- |
| Product owner | Outcome, roadmap, discovery và prioritization rationale. |
| Engineering owner | Architecture, delivery effort, maintenance và technical risk. |
| SRE/platform operations | SLO, on-call burden, capacity và operational readiness. |
| Security/compliance | Mandatory controls, risk acceptance và deadlines. |
| Finance/FinOps | Cost basis, budget, TCO và allocation methodology. |
| Developer representatives | Workflow pain points, adoption barriers và feedback. |
| Leadership/portfolio forum | Strategic trade-offs và capacity allocation. |

Một feature owner không nên tự quyết định chấp nhận security risk hoặc xóa capability đang phục vụ critical consumers ngoài authority của mình.

## 35. Communication và minh bạch quyết định

Mỗi roadmap decision nên ghi:

- Problem và evidence.
- Outcome target.
- Alternatives considered.
- Maintenance/TCO impact.
- Risks and dependencies.
- Decision và rationale.
- Owner/capacity allocation.
- Measurement window.
- Review date và exit criteria.

Khi trì hoãn request, giải thích điều kiện để nó được xem xét lại: có thêm evidence, consumer count, risk deadline hoặc funding. Điều này giúp stakeholder hiểu trade-off và tránh lặp lại các cuộc thảo luận không có dữ liệu mới.

## 36. Tình huống thực tế: roadmap có nhiều feature nhưng maintenance tăng

Một IDP phục vụ 60 application teams. Trong hai quý:

- 4 service templates mới được phát hành.
- Self-service adoption tăng từ 55% lên 68%.
- Median time-to-ready giảm từ 24 xuống 17 phút.
- Support tickets tăng 25%.
- Platform on-call dành 30% thời gian cho compatibility issues.
- Hai workflow integrations dùng API versions sắp end-of-support.
- Một preview cleanup capability chỉ được 12% teams dùng, nhưng tạo 40% cleanup-related pages do lỗi.
- Dashboard mới được 3 teams yêu cầu, chưa có baseline outcome.
- Security cần nâng scanner trước deadline compliance 10 tuần.
- Platform team có 24 person-weeks capacity trong quý tới.

### Nhiệm vụ

1. Xác định outcomes đã cải thiện và những guardrails đang xấu đi.
2. Phân biệt adoption increase với task success và developer value.
3. Tính maintenance burden theo capability.
4. Xác định mandatory work và deadline.
5. So sánh upgrade integrations, sửa cleanup, dashboard và template expansion.
6. Ước lượng net maintenance capacity sau từng initiative.
7. Quyết định capability nào scale, improve, replace, sunset hoặc investigate.
8. Xây measurement plan và review cadence.
9. Phân bổ 24 person-weeks có dự phòng cho run work.
10. Truyền đạt rationale và điều kiện xem xét lại dashboard request.

### Một hướng giải quyết tham khảo

Không nên kết luận IDP thành công chỉ từ adoption và time-to-ready. Support tickets và compatibility on-call tăng cho thấy maintenance burden đang làm suy giảm trải nghiệm. Scanner upgrade có deadline compliance 10 tuần nên được đưa vào mandatory lane với capacity rõ. Hai integrations gần end-of-support cần upgrade hoặc replace trước deadline provider; không trì hoãn chỉ vì RICE thấp. Preview cleanup có adoption thấp nhưng page burden rất cao: trước tiên điều tra reliability, sửa hoặc thay thế workflow và đánh giá lại nhu cầu; nếu có alternative an toàn, lên kế hoạch sunset. Dashboard chưa có baseline và chỉ ba teams yêu cầu nên đưa vào discovery, không cam kết build ngay. Template expansion chỉ tiếp tục nếu có evidence về use cases còn thiếu và maintenance impact được kiểm soát. Trong 24 person-weeks, dành capacity cho mandatory security/compatibility, reliability fix, run/on-call reserve và một phần improvement; không phân bổ toàn bộ cho feature mới. Đo lại ticket rate, on-call hours, cleanup success, first-pass success và time-to-ready theo cohort sau mỗi release.

## 37. Lộ trình triển khai outcome-and-maintenance prioritization

### Giai đoạn 1 — Outcome framework

- Xác định personas, jobs-to-be-done và outcome tree.
- Chọn metrics, baselines, targets và cohorts.
- Tách output, outcome và impact.

### Giai đoạn 2 — Maintenance visibility

- Gắn capability IDs vào tickets/incidents/upgrades.
- Đo labor, run costs, support và compatibility burden.
- Xác định fixed, variable, marginal và avoidable costs.
- Kiểm tra double counting.

### Giai đoạn 3 — Portfolio scorecard

- Mandatory work và risk deadlines.
- Value, reach, confidence, effort và cost of delay.
- Maintenance TCO và opportunity cost.
- Quyết định theo capability lifecycle.

### Giai đoạn 4 — Roadmap governance

- Review cadence và owners.
- Decision log và rationale.
- Sunset/deprecation/migration policy.
- Capacity allocation giữa run/improve/innovate/retire.

### Giai đoạn 5 — Measure and adapt

- Theo dõi outcome sau launch.
- So sánh cohort và guardrails.
- Xác minh maintenance reduction.
- Điều chỉnh priorities theo bằng chứng mới.

~~~mermaid
flowchart LR
    OUT["Outcome and baseline"]
    EVID["Adoption, quality and impact evidence"]
    COST["Maintenance TCO and operational burden"]
    SCORE["Value, risk, confidence and cost of delay"]
    DECIDE["Scale / improve / maintain / replace / sunset"]
    ROADMAP["Capacity and roadmap allocation"]
    REVIEW["Measure outcomes and review"]
    OUT --> EVID --> SCORE
    COST --> SCORE
    SCORE --> DECIDE --> ROADMAP --> REVIEW
    REVIEW -. "update evidence and priorities" .-> EVID
~~~

## 38. Những sai lầm thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| **Đo thành công bằng số feature shipped.** | Output tăng nhưng outcome không đổi. | Gắn feature với baseline/target. |
| **Adoption = value.** | Capability bị dùng vì policy hoặc thiếu alternative. | Đo task success, time và quality. |
| **Bỏ maintenance khỏi business case.** | Roadmap tích lũy toil và technical debt. | Tính lifecycle TCO. |
| **Chỉ tính cloud bill.** | Bỏ sót support, on-call và upgrades. | Đo operational effort theo capability. |
| **Cộng labor baseline nhiều lần.** | Maintenance cost bị thổi phồng. | Accounting rules và double-counting checks. |
| **Quy mọi giờ chờ thành labor cost.** | Nhầm developer wait với operator effort. | Đo active work và elapsed time riêng. |
| **Dùng RICE làm quyết định tự động.** | Bỏ qua compliance, security và cost of delay. | Mandatory lanes và human review. |
| **Không ghi confidence.** | Estimates yếu được coi như facts. | Evidence levels và pilot. |
| **Không có baseline/cohort.** | Không chứng minh được tác động. | Versioned measurement plan. |
| **Không bao giờ retire feature.** | Compatibility và support burden tăng mãi. | Lifecycle review và sunset policy. |
| **Retire chỉ vì usage thấp.** | Có thể bỏ control hoặc DR capability quan trọng. | Kiểm tra criticality và obligations. |
| **Chỉ đo cost reduction.** | Reliability/DX có thể suy giảm. | Guardrail metrics và outcome balance. |
| **Không dành capacity cho run work.** | Incident và upgrades phá roadmap. | Portfolio capacity allocation. |

## 39. Checklist vận hành

### Outcomes và evidence

- [ ] Mỗi initiative có persona, problem, baseline và target.
- [ ] Output/outcome/impact được phân biệt.
- [ ] Adoption đi cùng task success, reliability và developer feedback.
- [ ] Measurement cohort, window và data source được công bố.
- [ ] Attribution không vượt quá bằng chứng có được.

### Maintenance và TCO

- [ ] Capability có product/technical owner.
- [ ] Run, upgrade, security, support, on-call và retire costs được đo.
- [ ] Measured/estimated labor được phân biệt.
- [ ] Fixed, variable, marginal và avoidable costs được tách.
- [ ] Double counting giữa baseline, shared allocation và labor được kiểm tra.
- [ ] Maintenance burden và opportunity cost được đưa vào scorecard.

### Prioritization và lifecycle

- [ ] Mandatory security/compliance/reliability work có lane riêng.
- [ ] Value, reach, confidence, effort và cost of delay có rationale.
- [ ] Capability có quyết định scale/improve/maintain/replace/sunset/investigate.
- [ ] Deprecation có migration, grace period và consumer communication.
- [ ] Roadmap có capacity cho run/improve/innovate/retire.
- [ ] Outcome và maintenance được review sau launch.

## 40. Ghi nhớ

- **Ưu tiên sản phẩm theo outcome, không theo số lượng feature được phát hành.**
- **Output, outcome và impact là các lớp khác nhau.** Mỗi initiative cần nêu persona, problem, baseline, target và measurement window.
- **Adoption không đồng nghĩa value.** Cần xem task success, time-to-complete, reliability, security và developer feedback.
- **Maintenance cost bao gồm run, upgrades, patches, support, on-call, compatibility, compliance và retirement.**
- **Tách fixed, variable, marginal, avoidable và stranded costs.** Không giả định toàn bộ baseline sẽ biến mất khi retire feature.
- **Operational effort cần gắn với capability và activity.** Không biến developer wait time thành operator labor.
- **RICE, WSJF và value-to-cost là công cụ hỗ trợ thảo luận**, không thay thế mandatory security, compliance, reliability và human judgment.
- **Đánh giá cả cost of doing và cost of delay.** Việc trì hoãn upgrade hoặc giảm toil cũng có chi phí.
- **Mỗi capability cần lifecycle decision:** scale, improve, maintain, consolidate, replace, sunset hoặc investigate.
- **Sunset cần migration, communication, grace period và verification.**
- **Cân bằng run, improve, innovate và retire** để maintenance không ăn hết capacity roadmap.
- **IDP là sản phẩm nội bộ:** roadmap tốt phải làm developer hoàn thành công việc nhanh và an toàn hơn trong khi giữ chi phí vận hành ở mức có thể duy trì.

**Câu hỏi tự ôn tập:** Một IDP tăng adoption và giảm time-to-ready nhưng support tickets, compatibility work và on-call burden cũng tăng; một số features ít dùng, một dependency sắp end-of-support và security có deadline. Hãy thiết kế **outcome tree, baseline/guardrail metrics, maintenance TCO, evidence confidence, prioritization scorecard, mandatory work lane, run/improve/innovate/retire allocation, feature lifecycle decisions và post-launch review**. Làm thế nào điều chỉnh roadmap để tăng giá trị developer mà không tích lũy chi phí duy trì vượt khả năng của platform team?
