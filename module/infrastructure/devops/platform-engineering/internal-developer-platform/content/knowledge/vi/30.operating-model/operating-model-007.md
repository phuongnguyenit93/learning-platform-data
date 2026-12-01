# Tổ chức review kiến trúc và thay đổi chính sách có đại diện người dùng

> **Chương:** Tổ chức vận hành  
> **Ngữ cảnh module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — thiết kế Internal Developer Platform như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. IDP kết hợp service catalog, templates, self-service APIs, guardrails, vận hành nền tảng và đo trải nghiệm nhà phát triển.  
> **Trọng tâm:** Thiết lập cơ chế review kiến trúc và thay đổi policy có sự tham gia thực chất của đại diện developer/consumer teams; làm rõ decision rights, quy trình đề xuất, đánh giá rủi ro, quyết định, triển khai, phản hồi và theo dõi tác động.  
> **Quy ước:** Hội đồng, vai trò, thời hạn, quorum và ví dụ trong bài là mô hình tham khảo. Tổ chức cần điều chỉnh theo quy mô, quyền hạn, mức độ rủi ro và yêu cầu pháp lý của mình.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao architecture review và policy governance cần đại diện người dùng nền tảng.
2. Phân biệt architecture review, design consultation, policy review, security approval và operational readiness review.
3. Xác định charter, scope, authority và decision rights của architecture/policy review forum.
4. Chọn đại diện developer/consumer có hiểu biết thực tế và tránh hình thức tham gia.
5. Xây dựng architecture principles cho Internal Developer Platform.
6. Xác định thay đổi nào cần review và mức review tương ứng với risk/blast radius.
7. Viết RFC, ADR, policy change proposal và impact assessment.
8. Tổ chức review bất đồng bộ, họp review, quorum, consensus và escalation.
9. Quản lý policy lifecycle từ đề xuất đến rollout, exception, review và retirement.
10. Đưa policy-as-code, test, simulation và staged rollout vào governance.
11. Cân bằng security, reliability, developer experience, operability và cost.
12. Ghi nhận ý kiến thiểu số, trade-offs, decision owner và điều kiện xem xét lại.
13. Thiết kế communication, migration support, appeal và feedback loops.
14. Đo chất lượng review qua decision latency, adoption, exception, policy friction và incident outcomes.
15. Áp dụng mô hình vào case study về thay đổi network policy ảnh hưởng nhiều application teams.
16. Lập checklist để đưa architecture/policy governance vào hoạt động thường xuyên.

## 1. Vì sao review cần đại diện người dùng?

Internal Developer Platform là sản phẩm nội bộ có nhiều nhóm tiêu thụ: application teams, service owners, platform engineers, infrastructure teams, security, data teams và operations. Một thay đổi kiến trúc hoặc policy có thể tác động tới tất cả, nhưng mức độ và cách tác động không giống nhau.

Ví dụ, platform team đề xuất bắt buộc mọi service dùng một network profile chuẩn để giảm rủi ro. Security team ủng hộ vì giảm bề mặt truy cập. Infrastructure team thích vì dễ vận hành. Nhưng một nhóm ứng dụng cần kết nối tới hệ thống legacy qua private route; một nhóm data cần luồng streaming cross-region; nhóm khác có workload cần egress tới đối tác bên ngoài. Nếu không có tiếng nói consumer, policy có thể được thông qua về mặt kỹ thuật nhưng không khả thi trong thực tế.

### 1.1. Đại diện người dùng giúp kiểm tra điều gì?

- Use case có thực và phổ biến không?
- Policy có chặn workflow hợp lệ không?
- Developer có hiểu được lý do bị deny không?
- Có paved road hoặc migration path để đáp ứng yêu cầu mới không?
- Chi phí chuyển đổi rơi vào team nào?
- Có workload legacy hoặc regulated cần xử lý riêng?
- Default có an toàn nhưng vẫn usable không?
- Tác động tới delivery lead time, on-call và support ra sao?

### 1.2. Review không phải cuộc bỏ phiếu phổ thông

Đại diện người dùng cung cấp evidence, phản biện và xác nhận usability. Họ không tự động có quyền phủ quyết mọi security control hoặc quyết định kiến trúc chỉ bằng đa số phiếu.

Authority phải được xác định theo domain:
- Security authority quyết định security baseline và risk acceptance trong phạm vi được giao.
- Platform product owner quyết định product direction và developer experience.
- Architecture decision owner quyết định technical direction trong domain.
- Service/data owner quyết định nghĩa vụ và rủi ro thuộc service/data của họ.
- Consumer representatives cung cấp use cases, impact và feedback có căn cứ.

### 1.3. Mục tiêu là quyết định tốt và có thể thực hiện

Một review tốt giúp:
- Phát hiện tác động trước khi rollout.
- Chọn phương án đáp ứng requirement với risk chấp nhận được.
- Xác định owner và migration cost.
- Tránh policy ngoại lệ không kiểm soát.
- Ghi lại lý do để người đến sau hiểu.
- Giảm thời gian tranh luận lặp lại.
- Giữ developer trust qua quyết định minh bạch.

## 2. Phân biệt các loại review và authority

Không gom mọi quyết định vào một architecture board duy nhất. Mỗi loại review có câu hỏi, người tham gia và quyền quyết định khác nhau.

| Review type | Câu hỏi chính | Output điển hình |
| --- | --- | --- |
| Architecture review | Thiết kế có phù hợp principles, boundaries và lifecycle? | ADR, design conditions |
| Product/design consultation | Developer journey và use case có phù hợp? | UX feedback, product decision |
| Policy review | Rule có cần thiết, rõ và enforce đúng? | Policy decision, test cases |
| Security/privacy review | Threat, data và access risk có được kiểm soát? | Security approval/conditions |
| Reliability review | Failure modes, SLO, recovery và operability có đủ? | Reliability actions |
| Operational readiness review | Có owner, runbook, alerts và support? | Go-live acceptance |
| Change review | Blast radius, compatibility và rollout có an toàn? | Change approval/plan |

### 2.1. Review forum không thay thế accountable owner

Forum có thể tư vấn, challenge và ghi nhận consensus. Nhưng mỗi quyết định phải có một accountable decision owner. Nếu hội đồng “cùng chịu trách nhiệm”, lúc xảy ra sự cố không ai biết ai có authority sửa hoặc rollback.

### 2.2. Review depth phải tương xứng risk

- Docs typo hoặc internal refactor không đổi contract: maintainer review.
- Thay template default cho nhiều consumer: capability review và representative feedback.
- Thay public API/schema: contract review và consumer impact.
- Thay network/IAM/security policy: domain authority và security review.
- Thay đổi có cross-region/data residency/privileged access: review chuyên sâu theo governance.

## 3. Thiết lập architecture and policy review charter

Charter xác định forum tồn tại để làm gì, quyền hạn đến đâu và cách forum hoạt động.

### 3.1. Charter tối thiểu

| Thành phần | Nội dung |
| --- | --- |
| Purpose | Chất lượng quyết định kiến trúc và policy cho IDP |
| Scope | Platform architecture, shared contracts, guardrails, cross-team changes |
| Non-scope | Implementation details rủi ro thấp thuộc quyền maintainer |
| Decision domains | Architecture, policy, security, product, operations |
| Decision owners | Vai trò có authority cuối cùng theo domain |
| Membership | Platform, infrastructure, security, app/data consumers |
| User representation | Cách chọn và luân phiên consumer representatives |
| Review triggers | Risk, blast radius, contract change |
| Process | RFC, async review, meeting, decision record |
| Quorum | Vai trò bắt buộc theo loại quyết định |
| SLA for review | Thời gian phản hồi mục tiêu |
| Escalation | Domain owner, engineering leadership, risk authority |
| Records | RFC, ADR, policy version, dissent, exception |
| Review cadence | Định kỳ xem charter và hiệu quả |

### 3.2. Scope của IDP architecture review

Có thể bao gồm:
- Product/capability boundaries.
- Service catalog schema và ownership model.
- Provisioning architecture và resource lifecycle.
- API/event contracts.
- Identity, secrets và network trust boundaries.
- Multi-tenancy và isolation.
- Deployment/runtime integration.
- Observability/audit.
- Resilience, backup/restore và disaster recovery.
- Provider dependencies và portability.
- Deprecation và migration của shared capabilities.

### 3.3. Scope của policy review

Có thể bao gồm:
- Resource naming/tagging/ownership.
- Quota và capacity guardrails.
- Network ingress/egress.
- Identity, role và privilege.
- Secrets/certificate lifecycle.
- Data classification/retention.
- Deployment approvals.
- Image/dependency/supply-chain controls.
- Audit evidence.
- Exception process và expiry.

### 3.4. Công bố charter

Charter phải được publish ở nơi consumer dễ tìm:
- Portal governance page.
- Engineering handbook.
- Service catalog link.
- Contribution/review guide.
- Meeting calendar và submission instructions.

Không để authority chỉ tồn tại trong sơ đồ tổ chức hoặc lời truyền miệng.

## 4. Thành phần review forum và đại diện người dùng

### 4.1. Vai trò thường gặp

| Vai trò | Đóng góp |
| --- | --- |
| Architecture chair/facilitator | Điều phối review, bảo đảm scope và decision record |
| Platform architect/lead | Platform boundaries, contracts, integration |
| Platform product owner | Product outcomes và developer journey |
| Infrastructure representative | Cloud, network, runtime, capacity, operations |
| Security representative | Threat, identity, policy, risk |
| Reliability/SRE representative | SLO, failure modes, recovery, on-call |
| Application consumer representative | Workload reality, adoption cost, developer friction |
| Data consumer representative | Data flow, residency, retention, schema |
| Service owner | Operational impact và support commitments |
| Decision owner | Authority cuối cùng cho domain đang review |
| Recorder | Ghi quyết định, conditions và actions |

Một người có thể giữ nhiều vai trò ở tổ chức nhỏ. Tuy nhiên, phải tách authority khỏi việc chỉ tham dự cuộc họp.

### 4.2. Đại diện người dùng là ai?

Consumer representative nên:
- Đang sử dụng IDP hoặc có use case chuẩn bị onboard.
- Hiểu developer journey và operational impact.
- Có thể mô tả nhu cầu bằng evidence.
- Có đủ thời gian đọc RFC và phản hồi.
- Có mandate để phản ánh quan điểm của nhóm.
- Sẵn sàng truyền đạt kết quả về team.
- Có khả năng nêu cả lợi ích và trade-offs.

Không chọn đại diện chỉ vì chức danh cao hoặc có nhiều thời gian họp.

### 4.3. Đại diện cần bao phủ sự đa dạng use case

Tùy quyết định, có thể cần:
- Team dùng runtime phổ biến.
- Team có legacy integration.
- Team có workload critical/24x7.
- Team có data-sensitive hoặc regulated workload.
- Team mới onboard.
- Team có mức trưởng thành platform khác nhau.
- Team ở nhiều khu vực/timezone.

Không cần tất cả nhóm tham gia mọi review. Chọn theo impact map và affected consumers.

### 4.4. Luân phiên và continuity

- Có primary và alternate representative.
- Luân phiên theo chu kỳ phù hợp.
- Có onboarding pack về charter và review process.
- Lưu feedback/decision history.
- Không để một team đại diện mãi cho mọi consumer.
- Có cách thu thập ý kiến của team không tham gia forum.

### 4.5. Đại diện không phải proxy cho mọi người dùng

Một representative không thể tự khẳng định mọi application team đều đồng ý. Họ cần nêu:
- Nhóm nào đã được hỏi.
- Evidence đến từ đâu.
- Use case nào chưa được đại diện.
- Mức độ chắc chắn.
- Những ý kiến khác biệt.

~~~mermaid
flowchart TD
    A["Define change scope and affected services"] --> B["Map consumers, criticality and dependencies"]
    B --> C["Group consumers by distinct use case"]
    C --> D["Select primary and alternate representatives"]
    D --> E["Collect evidence and feedback from represented teams"]
    E --> F["Record gaps and unrepresented constraints"]
    F --> G["Feed findings into impact assessment and decision"]
~~~

## 5. Decision rights và ranh giới authority

### 5.1. Phân chia authority theo domain

| Domain | Accountable decision owner | Vai trò của user representatives |
| --- | --- | --- |
| Product vision/roadmap | Platform product owner | Nêu nhu cầu, value và adoption impact |
| Platform architecture | Designated architecture owner | Kiểm tra usability và consumer impact |
| Security baseline | Security authority | Phản biện friction, false positives và migration |
| Network architecture | Network/infrastructure owner | Nêu connectivity use cases và disruption |
| Data policy | Data governance/risk owner | Nêu data lifecycle và workload requirements |
| Template defaults | Template/capability owner | Validate generated project behavior |
| API contract | API/system owner theo boundary | Consumer compatibility feedback |
| SLO/support tier | Service owner | Nêu business impact và expectations |
| Exception/risk acceptance | Designated risk authority | Cung cấp context, không tự nhận risk thay owner |
| Product prioritization | Product owner | Đánh giá shared value và urgency |

### 5.2. Một quyết định có thể cần nhiều approvals

Ví dụ thay đổi egress policy:
- Network owner quyết định implementation/network boundary.
- Security authority chấp thuận risk/control.
- Platform owner xác nhận developer workflow và policy feedback.
- Consumer representatives cung cấp affected use cases.
- Application owners lập migration plan cho workload.

Không đồng nghĩa mọi bên đều có veto ngang nhau. Charter phải nói rõ ai quyết định và điều kiện nào là mandatory approval.

### 5.3. Decision record cần thể hiện

- Decision ID và ngày.
- Proposal/RFC reference.
- Decision owner.
- Consulted/reviewed roles.
- User representatives và nhóm được hỏi.
- Options/trade-offs.
- Chosen option.
- Security/reliability/product impact.
- Conditions/actions.
- Dissent hoặc unresolved concerns.
- Effective date/version.
- Review trigger/date.

### 5.4. Dissent không làm decision record thất bại

Nếu có bất đồng:
- Ghi rõ quan điểm và evidence.
- Xác định risk owner.
- Nêu lý do chọn phương án.
- Có thể ghi condition/guardrail.
- Xác định trigger xem xét lại.
- Không xóa ý kiến thiểu số chỉ để thể hiện consensus giả.

## 6. Architecture principles cho Internal Developer Platform

Principles giúp review nhất quán, tránh tranh luận lại từ đầu cho từng proposal.

### 6.1. Developer experience as product

- Bắt đầu từ developer journey và job-to-be-done.
- API/UI/error messages cần có thể hiểu và hành động.
- Self-service phải giảm handoff, không chỉ chuyển ticket sang form.
- Có docs, examples và support route.

### 6.2. Secure defaults and explicit boundaries

- Least privilege.
- Tenant isolation.
- Secrets không xuất hiện trong logs/output.
- Policy deny có reason và remediation.
- Exceptions có owner và expiry.
- Privileged actions có audit.

### 6.3. Contract-first and backward compatibility

- Public API/schema có version.
- Breaking changes có migration/deprecation.
- Consumers được inventory.
- Error semantics ổn định.
- Integration failure có correlation ID.

### 6.4. Automate repeatable work

- Paved roads cho use cases phổ biến.
- Workflow idempotent và observable.
- Reconciliation cho partial failure.
- Manual intervention có reason và audit.
- Automation có owner và maintenance plan.

### 6.5. Operability and resilience by design

- SLO/SLI rõ.
- Failure mode và dependency được công bố.
- Runbook, alert và on-call sẵn sàng.
- Backup/restore được kiểm thử.
- Capacity/quota được quản lý.
- Decommission có kiểm tra dependency.

### 6.6. Prefer composable capabilities

- Capability có boundary và owner.
- Reuse qua published interfaces.
- Domain teams có thể đóng góp theo extension points.
- Không tạo coupling không cần thiết.
- Không ép mọi workload vào một abstraction nếu use case khác biệt có lý do.

### 6.7. Evidence over assumption

Review cần:
- User journey data.
- Incident/operational history.
- Threat model.
- Performance/capacity measurements.
- Consumer interviews.
- Prototype/pilot results.
- Cost estimate.
- Migration impact.

## 7. Khi nào cần architecture hoặc policy review?

### 7.1. Review triggers

| Trigger | Ví dụ | Review level |
| --- | --- | --- |
| New shared capability | Self-service database offering | Architecture + capability |
| Public contract change | Provisioning API schema | Contract/consumer review |
| Security boundary change | IAM trust, egress, secret access | Security/domain authority |
| Cross-team blast radius | Cluster-wide admission policy | Full impact review |
| Data flow change | New region/provider/retention | Data/security review |
| Runtime/platform upgrade | Kubernetes version change | Architecture/reliability |
| New provider integration | Cloud API adapter | Integration/security/operations |
| Breaking deprecation | Template v1 retirement | Product/consumer migration review |
| Low-risk internal refactor | No contract/behavior change | Maintainer review |
| Emergency mitigation | Active incident | Emergency authority + retrospective |

### 7.2. Review levels

- **Level 0 — Maintainer review:** low-risk change trong existing boundary.
- **Level 1 — Domain review:** capability/API/template change có consumer impact giới hạn.
- **Level 2 — Cross-functional review:** nhiều teams hoặc shared infrastructure bị ảnh hưởng.
- **Level 3 — Critical review:** security, data, privileged access, broad blast radius hoặc regulatory impact.

### 7.3. Không review mọi implementation detail

Review forum tập trung vào:
- Boundary.
- Contract.
- Risk.
- Reuse.
- Consumer impact.
- Lifecycle.
- Decision rights.

Implementation details thuộc maintainer/engineering team nếu không vượt principles hoặc risk threshold.

### 7.4. Khi cần review gấp

Có thể dùng expedited review nếu:
- Security risk đang diễn ra.
- Provider deprecation có deadline ngắn.
- Incident yêu cầu mitigation.
- Critical vulnerability cần fix.

Expedited review vẫn ghi decision owner, scope, evidence, affected consumers và retrospective.

## 8. Impact assessment và consumer mapping

### 8.1. Xác định ai bị ảnh hưởng

Dùng service catalog/dependency graph để tìm:
- Direct consumers.
- Transitive consumers.
- Environments/regions.
- Criticality/tier.
- Data class.
- Custom configuration.
- Version đang dùng.
- On-call/support owner.
- External integrations.

### 8.2. Consumer impact questions

- Workflow nào thay đổi?
- Có downtime hoặc behavior change không?
- Consumer cần làm hành động gì?
- Có migration effort?
- Có thể rollback không?
- Có compatibility window?
- Có workload không thể migrate ngay?
- Support volume có thể tăng?
- Có cost/capacity change?
- Có impact tới security/data controls?

### 8.3. Impact matrix

| Impact | Scope | Review expectation |
| --- | --- | --- |
| Low | Một consumer, non-production, reversible | Owner review |
| Medium | Nhiều consumer, có workaround | Domain + selected user reps |
| High | Production/shared capability hoặc breaking contract | Cross-functional review + affected consumer consultation |
| Critical | Security/data/tenant-wide/control-plane risk | Mandatory authority approvals và staged rollout |

### 8.4. Unknown consumers là một risk

Nếu registry không cho biết ai đang dùng capability:
- Không giả định không có consumer.
- Dùng telemetry/dependency discovery.
- Công bố notice rộng hơn.
- Tạo migration window.
- Ghi uncertainty trong decision.
- Cải thiện catalog ownership metadata.

## 9. RFC và design proposal

### 9.1. Khi nào viết RFC?

Dùng RFC cho:
- Architecture boundary mới.
- Capability mới dùng chung.
- API/schema breaking change.
- Policy thay đổi behavior.
- Provider/runtime migration.
- Security/network/data flow change.
- Significant cost hoặc operational model change.

### 9.2. RFC template

~~~markdown
# RFC: <proposal title>

## Summary
## Problem and evidence
## Goals and non-goals
## Affected consumers and journeys
## Current architecture / policy
## Proposed design
## Alternatives considered
## API / event / data contracts
## Security, privacy and compliance
## Reliability and failure modes
## Operational ownership and support
## Cost and capacity impact
## Migration and compatibility
## Rollout and rollback
## User representative feedback
## Open questions and dissent
## Decision owner and requested decision
~~~

### 9.3. RFC phải có owner và requested decision

Không gửi RFC chỉ với câu “xin review”. Ghi rõ:
- Ai chịu trách nhiệm proposal.
- Muốn forum quyết định điều gì.
- Deadline và lý do.
- Những phần nào đã được validate.
- Những câu hỏi còn mở.
- Những approval nào là bắt buộc.

### 9.4. RFC quality

- Dùng diagram để mô tả boundary.
- Link contract/current state.
- Đưa evidence thay vì giả định.
- Nêu rejected alternatives.
- Ước lượng migration/maintenance.
- Chỉ rõ consumer representative feedback.
- Nêu điều kiện success và rollback.

## 10. Quy trình review kiến trúc

~~~mermaid
flowchart TD
    A["Proposal submitted"] --> B["Validate scope and review trigger"]
    B --> C["Map owners, dependencies and consumers"]
    C --> D["Assign review level and decision owner"]
    D --> E["Async review and user representative feedback"]
    E --> F{"Material concerns remain?"}
    F -->|No| G["Record decision and conditions"]
    F -->|Yes| H["Design session / alternatives"]
    H --> I["Resolve, revise or escalate"]
    I --> E
    G --> J["Implement, validate and communicate"]
    J --> K["Observe outcome and review decision"]
~~~

### 10.1. Intake

- RFC có đủ context?
- Review trigger nào được kích hoạt?
- Có service/capability IDs?
- Decision owner đã được chỉ định?
- Consumers đã được inventory?
- Security/data impact có được đánh dấu?

### 10.2. Async review

Reviewer ghi:
- Blocking concern.
- Non-blocking suggestion.
- Question/request for evidence.
- Approval/conditional approval.
- Dissent.

Dùng một RFC/decision record làm nguồn chính; tránh phân tán quyết định trong chat.

### 10.3. Review meeting

Meeting nên tập trung vào:
- Vấn đề chưa giải quyết.
- Trade-offs.
- Impacted use cases.
- Risk acceptance.
- Decision options.
- Conditions/owner/deadline.

Không đọc lại toàn bộ RFC trong cuộc họp nếu mọi người đã có thời gian review.

### 10.4. Decision outcome

- APPROVED.
- APPROVED_WITH_CONDITIONS.
- NEEDS_REVISION.
- DEFERRED.
- REJECTED.
- ESCALATED.

Mỗi outcome cần decision owner, rationale và next action.

## 11. User representation trong review process

### 11.1. Tham gia từ đầu, không chỉ ở bước ký duyệt

Consumer representatives nên tham gia:
- Problem discovery.
- Requirement framing.
- Prototype/pilot.
- Impact assessment.
- RFC review.
- Rollout planning.
- Post-release feedback.

Nếu chỉ mời developer tới cuộc họp cuối cùng để “approve”, phần lớn design choices đã cố định và feedback khó thay đổi kết quả.

### 11.2. Chọn representatives theo impact

Ví dụ policy thay đổi egress:
- Team có workload chỉ gọi internal APIs.
- Team có external partner integration.
- Team vận hành production critical.
- Team mới onboard.
- Team có legacy constraints.

Chọn đại diện theo affected use cases, không theo số lượng team ngẫu nhiên.

### 11.3. Kênh lấy ý kiến ngoài forum

- RFC comments.
- Developer interviews.
- Short survey.
- Office hours.
- Pilot cohort.
- Support/incident trend.
- Usage telemetry.
- Product feedback channel.

Đại diện có trách nhiệm tổng hợp ý kiến, nhưng decision owner vẫn phải xem evidence trực tiếp khi risk cao.

### 11.4. Tránh token representation

Không chỉ ghi “một application representative đã tham dự”. Cần lưu:
- Team/domain represented.
- Use cases consulted.
- Feedback.
- Unrepresented groups.
- Response/decision.
- Follow-up.

### 11.5. Xung đột lợi ích

Một representative có thể đại diện workload có nhu cầu đặc biệt. Họ cần công bố:
- Constraint của team.
- Lợi ích riêng.
- Evidence cho use case chung.
- Phần nào là exception request.

Điều này giúp forum đánh giá công bằng và không biến yêu cầu riêng thành policy mặc định.

## 12. Policy lifecycle và policy-as-code

### 12.1. Policy lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> REVIEW
    REVIEW --> APPROVED
    REVIEW --> REVISED
    REVISED --> REVIEW
    APPROVED --> TESTED
    TESTED --> PILOT
    PILOT --> ACTIVE
    PILOT --> REVISED
    ACTIVE --> REVIEWED
    REVIEWED --> ACTIVE
    ACTIVE --> DEPRECATED
    DEPRECATED --> RETIRED
    ACTIVE --> ROLLED_BACK
    ROLLED_BACK --> REVIEW
~~~

### 12.2. Policy proposal cần gì?

- Problem/risk được giải quyết.
- Policy intent.
- Scope/resources/tenants/environments.
- Rule logic và enforcement point.
- Expected allow/deny examples.
- False positive/negative risks.
- Consumer impact.
- Exception path.
- Audit/evidence.
- Rollout/rollback.
- Owner và review date.

### 12.3. Policy-as-code

Policy nên:
- Version-controlled.
- Có unit/contract tests.
- Có test cases cho allow/deny.
- Có simulation/dry-run mode.
- Có policy decision logs.
- Có owner/reviewer.
- Có release và rollback.
- Có compatibility với metadata schema.
- Có exception expiry.

### 12.4. Policy decision phải giải thích được

Developer cần biết:
- Rule nào deny.
- Resource/request nào không đạt.
- Vì sao rule tồn tại.
- Cần sửa metadata/config gì.
- Có cách supported nào khác?
- Nếu policy evaluation sai, báo ở đâu?
- Exception cần ai phê duyệt và có thời hạn nào?

Không trả thông báo chung chung “policy violation” nếu có thể cung cấp remediation an toàn.

## 13. Review thay đổi policy

### 13.1. Policy change workflow

1. Policy owner mô tả risk/problem.
2. Xác định scope và affected consumers.
3. Đánh giá hiện trạng violations và false positives.
4. Consumer representatives phản hồi use cases.
5. Security/domain authority review.
6. Viết rule và test cases.
7. Chạy audit/simulation nếu có.
8. Pilot với cohort.
9. Publish notice và migration path.
10. Enforce theo rollout plan.
11. Theo dõi deny rate, support tickets và incidents.
12. Review hiệu quả và điều chỉnh.

### 13.2. Shadow/audit mode

Trước khi enforce một policy mới:
- Chạy ở audit-only mode nếu hệ thống hỗ trợ.
- Đếm affected resources.
- Phân loại true violation và false positive.
- Xác định consumers cần migration.
- Điều chỉnh message và remediation.
- Chỉ bật enforcement sau khi risk/impact được chấp nhận.

Không dùng shadow mode nếu policy đang cần containment khẩn cấp; khi đó dùng emergency authority và retrospective.

### 13.3. Staged rollout

Có thể rollout theo:
- Dev/sandbox.
- Pilot teams.
- Non-production rộng.
- Production low-criticality.
- Production critical theo migration plan.

Mỗi stage có success criteria, stop condition và rollback owner.

### 13.4. Policy rollback

Rollback phải:
- Có authority.
- Biết version cần phục hồi.
- Hiểu risk khi policy cũ quay lại.
- Ghi audit.
- Thông báo impacted consumers.
- Có điều kiện re-enable.
- Không xóa evidence của policy decision.

## 14. Security, privacy và risk review

### 14.1. Các câu hỏi bắt buộc khi thay policy/architecture

- Có mở thêm trust boundary?
- Có tăng privilege?
- Có thay data flow hoặc data residency?
- Có secrets/credentials mới?
- Có ảnh hưởng tenant isolation?
- Có thể bypass audit?
- Có external provider/subprocessor mới?
- Có log thêm personal/customer data?
- Có ảnh hưởng backup/retention?
- Có thay đổi incident response hoặc recovery?

### 14.2. Risk owner

Security reviewer có thể tư vấn hoặc approve theo charter. Risk acceptance phải thuộc role có authority tương ứng. Product owner không tự nhận security risk nếu charter không giao quyền đó.

### 14.3. Threat modeling proportionate

Với high-risk change, xem:
- Assets.
- Actors/trust boundaries.
- Entry points.
- Abuse cases.
- Privilege paths.
- Data flow.
- Detection/response.
- Mitigations.
- Residual risk.

Không bắt mọi docs change phải có threat model đầy đủ.

## 15. Quorum, consensus và cách xử lý bất đồng

### 15.1. Quorum theo domain

Quorum không nên chỉ là “đủ 5 người”. Cần có những vai trò bắt buộc theo quyết định:
- Architecture decision owner.
- Affected capability/service owner.
- Security authority nếu security boundary đổi.
- Data owner nếu data purpose/retention đổi.
- Infrastructure/network owner nếu boundary tương ứng đổi.
- Consumer representative(s) cho use case bị ảnh hưởng.

### 15.2. Consensus

Consensus nghĩa là nhóm hiểu và có thể hỗ trợ quyết định, không nhất thiết mọi người thích phương án đó. Nếu không đạt consensus:
- Nêu options.
- Ghi unresolved concern.
- Xác định authority quyết định.
- Ghi rationale.
- Có risk acceptance khi cần.
- Xác định review trigger.

### 15.3. Deadlock resolution

- Đưa tranh luận về evidence và principles.
- Tách quyết định kỹ thuật khỏi risk acceptance.
- Xác định interim safe option.
- Escalate tới domain authority/engineering leadership.
- Timebox decision.
- Ghi dissent.
- Đặt review date nếu chọn phương án tạm thời.

### 15.4. Không dùng majority vote cho security risk

Một đa số developer muốn bỏ guardrail không thay thế risk authority. Consumer feedback cần được dùng để cải thiện control, UX và exception path; quyền chấp nhận risk vẫn thuộc người được giao.

## 16. Exception và waiver governance

### 16.1. Khi nào cần exception?

- Legacy workload chưa migrate.
- External dependency có constraint.
- Critical business requirement.
- Provider limitation.
- Migration cần thời gian.
- Policy false positive chưa được sửa.

### 16.2. Exception record

- Requester/service owner.
- Policy/rule ID.
- Business justification.
- Affected resources.
- Risk assessment.
- Compensating controls.
- Risk acceptance owner.
- Start/expiry date.
- Review cadence.
- Migration/exit plan.
- Audit evidence.

### 16.3. Exception không phải đường mặc định

- Không cấp vô thời hạn.
- Không cấp chỉ vì thiếu effort.
- Không dùng một exception cho tenant/resource không liên quan.
- Không để requester tự approve risk.
- Không bỏ qua monitoring.
- Tự động nhắc trước expiry.
- Quá hạn phải re-approve hoặc enforcement theo policy.

## 17. Communication, migration và appeal

### 17.1. Change notice

Một policy/architecture change notice cần:
- Summary và reason.
- Decision ID/owner.
- Affected capabilities/services.
- Impacted consumer groups.
- Effective date.
- Required action.
- Migration guide.
- Compatibility window.
- Support route.
- Exception process.
- Rollback/status link.

### 17.2. Notice period theo impact

Thời gian thông báo tùy:
- Breaking vs non-breaking.
- Production impact.
- Security urgency.
- Number of consumers.
- Migration complexity.
- Provider deadline.
- Regulatory obligations.

Không dùng một notice period cố định cho mọi thay đổi. Emergency security change có thể cần hiệu lực nhanh hơn nhưng phải có communication và retrospective.

### 17.3. Appeal path

Consumer có thể:
- Yêu cầu giải thích policy decision.
- Gửi evidence về false positive.
- Đề xuất alternative control.
- Xin exception có scope/expiry.
- Yêu cầu review decision khi có facts mới.

Appeal không tự động suspend policy enforcement. Decision owner đánh giá risk và xác định safe interim behavior.

### 17.4. Communication phải hai chiều

- Publish decision và rationale.
- Thu feedback sau rollout.
- Theo dõi support/incident signals.
- Trả lời unresolved comments.
- Cập nhật docs/policy message.
- Thông báo khi thay đổi quyết định.

## 18. Operational readiness và post-decision follow-up

### 18.1. Trước khi triển khai

- Owner/maintainer được chỉ định.
- Tests và policy simulation đạt.
- Observability/alerts sẵn sàng.
- Runbook và support route cập nhật.
- Consumer inventory hoàn tất.
- Migration plan có capacity.
- Rollback/stop conditions rõ.
- Status/communication chuẩn bị.
- Exception process sẵn sàng.

### 18.2. Sau khi triển khai

- Theo dõi adoption và failure signals.
- Đếm policy denies và false positives.
- Kiểm tra support ticket volume.
- Đo developer journey impact.
- Theo dõi incidents và SLO.
- Review exception usage.
- Đóng action items.
- Cập nhật ADR/policy docs.

### 18.3. Review lại quyết định

Một decision cần review khi:
- Assumptions thay đổi.
- Provider/API lifecycle thay đổi.
- Consumer patterns thay đổi.
- Incident chứng minh risk khác dự kiến.
- Policy gây friction cao.
- Security threat thay đổi.
- Cost/capacity vượt forecast.
- Exception volume tăng.

## 19. Mô hình governance theo quy mô

### 19.1. Small organization

- Một architecture forum nhỏ.
- Review async là mặc định.
- Security/domain authority tham gia theo trigger.
- Một vài rotating consumer representatives.
- Decision record nhẹ.

### 19.2. Medium organization

- Core architecture/policy forum.
- Domain reviewers cho data, runtime, network, security.
- Consumer council hoặc rotating representatives.
- RFC templates và decision registry.
- Quarterly governance health review.

### 19.3. Large/federated organization

- Enterprise principles và guardrails.
- Domain architecture groups.
- Platform product council.
- Security/data risk authorities.
- Consumer advisory groups theo domain.
- Published APIs/contracts và conformance tests.
- Delegated decisions trong approved boundaries.

### 19.4. Không tạo hội đồng chỉ để thêm tầng phê duyệt

Governance có giá trị khi giảm rework, risk và surprise. Nếu review forum chỉ kéo dài lead time mà không cải thiện decision quality, cần thay charter, delegation hoặc review triggers.

## 20. Metrics đánh giá architecture/policy governance

### 20.1. Flow and decision metrics

- Time from proposal to decision.
- Async review turnaround.
- Number of review cycles.
- Percentage proposals with named decision owner.
- Deferred proposal age.
- Decision reversal rate.
- Emergency decision/retrospective completion.

### 20.2. User representation metrics

- Percentage high-impact changes with affected consumer feedback.
- Diversity of represented workloads/domains.
- Representative rotation/coverage.
- Unrepresented consumer impact.
- Feedback resolution rate.
- Developer understanding/satisfaction.

### 20.3. Policy outcome metrics

- Policy violation rate.
- False-positive rate.
- Exception count and age.
- Time to remediate.
- Policy bypass incidents.
- Deny-to-success conversion after remediation.
- Rollback rate.
- Adoption of approved paved road.

### 20.4. Architecture quality metrics

- Cross-team incident rate.
- Change failure rate.
- Contract breaking incidents.
- Dependency/ownership coverage.
- SLO impact after changes.
- Migration completion.
- Operational toil introduced/removed.
- Cost variance.

### 20.5. Tránh metric gaming

- Review speed không có nghĩa quyết định tốt.
- Ít exception có thể do appeal khó, không phải policy tốt.
- Nhiều consumer approvals không chứng minh đại diện thực chất.
- Ít policy violations có thể do teams ngừng dùng platform.
- Đo outcome, friction, risk và adoption cùng nhau.

## 21. Anti-patterns trong architecture/policy review

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Review forum không có charter | Scope và authority mơ hồ | Publish charter |
| Chỉ architect/security được nói | Bỏ sót developer reality | Consumer representatives |
| Mời user ở phút cuối | Feedback không thay đổi design | Tham gia từ discovery |
| Đại diện luôn là một team | Bias use case | Luân phiên theo impact |
| Majority vote quyết định security | Risk không có owner | Risk authority |
| Mọi thay đổi đều cần board | Bottleneck | Risk-based review levels |
| Không có decision owner | Quyết định treo | Named accountable role |
| Không ghi dissent | Consensus giả | Decision record |
| RFC chỉ mô tả solution | Không rõ problem/evidence | Problem/outcome first |
| Policy bật enforce ngay trên toàn bộ | False positives diện rộng | Simulation/pilot/staged rollout |
| Policy deny không giải thích | Developer workaround nguy hiểm | Actionable messages |
| Exception vô thời hạn | Policy drift | Expiry/compensating controls |
| Không inventory consumers | Migration surprise | Catalog/dependency graph |
| Không có rollback owner | Incident kéo dài | Stop/rollback plan |
| User representative không có mandate | Token participation | Selection/feedback responsibilities |
| Review chỉ qua chat | Mất decision history | Canonical RFC/ADR |
| Governance không review metrics | Process phình to | Quarterly effectiveness review |
| Emergency change không retrospective | Bỏ lỡ cải tiến | Post-change review |
| Policy owner tự approve risk | Conflict of authority | Separate risk acceptance |
| Không cập nhật docs/catalog | Consumer dùng rule cũ | Release and documentation gate |

## 22. Case study: thay đổi network egress policy cho IDP

**Bối cảnh giả định:** Công ty Sao Bắc có 30 application teams sử dụng IDP. Security đề xuất policy mới: production workloads chỉ được egress tới approved destinations qua central egress gateway. Mục tiêu là giảm data exfiltration risk và cải thiện audit.

Affected consumers:
- 18 teams chỉ gọi internal services.
- 5 teams gọi external payment/partner APIs.
- 3 teams dùng vendor-managed callbacks.
- 2 teams có legacy systems cần static IP allowlist.
- 2 teams có data pipelines cross-region.

### 22.1. Proposal

Security owner tạo RFC với:
- Threat/risk evidence.
- Proposed policy logic.
- Scope production.
- Expected deny behavior.
- Egress gateway design.
- Audit and telemetry.
- Exception criteria.
- Rollout/rollback.

### 22.2. User representation

Forum chọn:
- Một đại diện service team dùng internal-only traffic.
- Một đại diện payment/partner integration.
- Một đại diện data pipeline.
- Một đại diện legacy workload.
- Một service owner vận hành production critical.

Các đại diện xác nhận destinations, latency, failover, static IP và migration constraints. Họ cung cấp use case và evidence, không tự quyết định có bỏ security objective hay không.

### 22.3. Review decision

- Security authority giữ risk decision.
- Network owner sở hữu gateway architecture.
- Platform owner sở hữu developer workflow/policy feedback.
- Application owners sở hữu workload migration.
- Consumer representatives xác nhận usability và impact.
- Decision record ghi các điều kiện: inventory destinations, test DNS/TLS, staged rollout và time-bound exceptions.

### 22.4. Rollout

1. Inventory current egress flows.
2. Chạy audit-only policy.
3. Phân loại true/false positives.
4. Pilot với internal-only và một partner team.
5. Cập nhật portal guidance và self-service request.
6. Migrate non-production.
7. Rollout production theo cohort.
8. Theo dõi deny rate, latency, incidents và support tickets.
9. Mở rộng sau khi success criteria đạt.
10. Review exceptions và sunset legacy routes.

### 22.5. Kết quả và bài học

- Security objective được giữ.
- Consumer constraints được phát hiện trước enforcement.
- Migration có owner và timeline.
- False positives được xử lý trước rollout rộng.
- Policy trở thành paved road có workflow và feedback.
- Governance record giải thích được vì sao chọn phương án và khi nào review lại.

## 23. Bài tập thực hành: tổ chức review policy có đại diện người dùng

**Bối cảnh giả định:** IDP có 24 application teams, một platform team, infrastructure/network, security và data platform. Có ba đề xuất:
1. Bắt buộc mọi production service dùng workload identity.
2. Thay đổi template mặc định để bắt buộc health/readiness probes.
3. Giới hạn egress và yêu cầu mọi external destination phải đăng ký.

Hiện trạng:
- Architecture decisions lưu rải rác trong chat.
- Security thường tham gia sau khi implementation xong.
- Chỉ một application team thường được mời review.
- Consumer không biết ai quyết định exception.
- Policy rollout từng gây 403 cho nhiều production workloads.

### 23.1. Nhiệm vụ

1. Viết charter cho architecture/policy review forum.
2. Xác định decision rights theo product, architecture, security, network và data.
3. Chọn consumer representatives cho từng đề xuất.
4. Xác định review level và mandatory approvals.
5. Viết RFC cho workload identity và egress policy.
6. Lập impact map/dependency inventory.
7. Thiết kế policy-as-code tests và audit mode.
8. Xác định quorum và cách ghi dissent.
9. Định nghĩa exception/waiver record và expiry.
10. Viết rollout/rollback plan cho ba thay đổi.
11. Xây communication/migration notice.
12. Chọn 10 governance metrics.
13. Xây quarterly review để kiểm tra forum có tạo giá trị không.

### 23.2. Gợi ý hướng giải

- Workload identity và egress là high-risk/security boundary, cần security authority và system owners.
- Health/readiness defaults cần template/capability owner và representative app teams có nhiều runtime.
- Consumer representatives được chọn theo affected use cases, không chọn một team duy nhất cho tất cả.
- Audit/simulation giúp đo false positives trước enforcement nếu không có emergency threat.
- Exception phải có risk owner, compensating controls và expiry.
- Policy decision record ghi authority, feedback, dissent, conditions và review trigger.
- Review metrics cần đo cả decision latency, developer friction, false positives, incidents và migration completion.

## 24. Checklist tổ chức architecture/policy review

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Forum có charter và scope? | Published charter |
| Decision domains/authority rõ? | Decision matrix |
| Product, platform, infrastructure và security có đại diện? | Membership map |
| Consumer representatives được chọn theo impact? | Selection rationale |
| Có primary/alternate và rotation? | Representative roster |
| Feedback được thu từ nhóm không dự họp? | Survey/interviews/RFC comments |
| Review triggers theo risk? | Review-level policy |
| Consumer/dependency inventory có? | Catalog/graph |
| RFC có problem, evidence và alternatives? | Proposal template |
| Decision owner được chỉ định? | RFC metadata |
| Security/data/privacy review đúng scope? | Review evidence |
| Policy có allow/deny test cases? | Policy test suite |
| Simulation/audit mode có khi phù hợp? | Dry-run report |
| Staged rollout/rollback rõ? | Release plan |
| Quorum theo domain được định nghĩa? | Charter |
| Dissent được ghi? | Decision record |
| Exception có risk owner và expiry? | Waiver registry |
| Consumer notice có migration path? | Change communication |
| Docs/catalog/paved road được cập nhật? | Release checklist |
| On-call/support được handoff? | Runbook/support profile |
| Metrics theo dõi outcome và friction? | Governance dashboard |
| Emergency change có retrospective? | Post-change record |
| Decision được review khi assumptions đổi? | Review date/trigger |
| Forum có đo effectiveness định kỳ? | Quarterly governance review |

## 25. Ghi nhớ

- Architecture review và policy governance cần đại diện người dùng vì quyết định kỹ thuật có thể thay đổi trực tiếp developer journey, migration cost và operational burden.
- Đại diện người dùng cung cấp use cases, evidence và feedback; họ không thay thế decision authority hoặc risk acceptance owner.
- Charter phải công bố purpose, scope, non-scope, membership, decision rights, review triggers, quorum, escalation và records.
- Chọn consumer representatives theo affected workloads, criticality, legacy constraints và maturity; có primary/alternate, rotation và feedback từ nhóm vắng mặt.
- Dùng risk-based review levels để low-risk changes không bị chặn bởi hội đồng, còn security/data/network boundaries có authority phù hợp.
- RFC bắt đầu từ problem/evidence, nêu alternatives, impact, ownership, migration, rollout/rollback và requested decision.
- Policy-as-code cần version, tests, simulation/audit mode khi phù hợp, staged rollout, actionable deny message và rollback.
- Ghi decision owner, rationale, conditions, dissent, exception và review trigger trong ADR/policy record.
- Exception phải có risk owner, compensating controls, scope, expiry và exit plan.
- Communication là hai chiều: công bố quyết định và thu feedback sau rollout.
- Đo decision latency, representation quality, false positives, exception age, migration completion, incidents và developer friction.
- Governance tốt giúp đưa ra quyết định có evidence, bảo vệ risk cần thiết và giữ cho paved roads khả thi với những người sử dụng chúng.

**Câu hỏi tự kiểm tra:** Security đề xuất chặn toàn bộ production egress trừ destination đã đăng ký. Network team ủng hộ, nhưng một số application teams có partner APIs và legacy dependencies. Bạn sẽ chọn đại diện người dùng, xác định decision authority, tổ chức review/audit mode, xử lý exception và đo kết quả rollout như thế nào?
