# Quản lý yêu cầu đóng góp từ nhóm dùng nền tảng

> **Chương:** Tổ chức vận hành  
> **Ngữ cảnh module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — thiết kế Internal Developer Platform như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Nền tảng kết hợp service catalog, software templates, self-service APIs, guardrails, vận hành shared services và đo trải nghiệm nhà phát triển.  
> **Trọng tâm:** Thiết kế quy trình tiếp nhận, đánh giá, ưu tiên, phát triển, review, phát hành và duy trì các đóng góp từ application teams/consumer teams cho platform capabilities, templates, plugins, integrations, documentation và paved roads.  
> **Quy ước:** Tên team, repository, trạng thái, thời hạn và ví dụ trong bài là giả định để học tập. Mỗi tổ chức cần điều chỉnh theo governance, security policy và năng lực maintainers thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao consumer contributions là một phần của platform operating model.
2. Phân biệt bug report, support request, feature request, contribution proposal và incident.
3. Phân loại các loại đóng góp: template, plugin, integration, documentation, policy, automation và capability extension.
4. Xác định contribution boundary và những thay đổi không được consumer tự thực hiện.
5. Thiết kế một intake channel và request template đủ thông tin.
6. Triage, đánh giá impact, shared value, reuse potential, risk, effort và maintenance cost.
7. Phân biệt nhu cầu chung với custom one-off request.
8. Thiết lập product/capability/integration owner, maintainer và decision rights.
9. Viết RFC/proposal và yêu cầu design/security/reliability review theo risk.
10. Thiết kế contribution lifecycle từ proposal đến acceptance, release và maintenance.
11. Định nghĩa quality gates, testing, code review, documentation và compatibility.
12. Quản lý ownership, support, funding và lifecycle sau khi merge.
13. Xử lý contribution bị từ chối, hoãn, thử nghiệm hoặc chuyển thành self-service extension.
14. Xây dựng governance cho community contribution và federated platform.
15. Đo lead time, acceptance, adoption, quality, maintenance burden và developer experience.
16. Áp dụng quy trình vào case study có nhiều application teams cùng đóng góp.
17. Lập checklist để mở và duy trì contribution program an toàn.

## 1. Vì sao cần quản lý đóng góp từ consumer teams?

Một Internal Developer Platform được sử dụng bởi nhiều application teams. Trong quá trình dùng portal, templates, provisioning APIs và deployment workflows, các nhóm sẽ phát hiện:
- Thiếu một trường trong template.
- Paved road chưa hỗ trợ runtime hoặc framework mới.
- API chưa có thao tác cần thiết.
- Integration chưa kết nối được một provider.
- Documentation không mô tả một failure mode.
- Policy feedback khó hiểu.
- Workflow cần thêm readiness check.
- Một capability có thể tái sử dụng cho nhiều nhóm.

Consumer teams hiểu domain và friction trong công việc hàng ngày. Họ có thể đóng góp code, tests, documentation, examples, plugins hoặc đề xuất thay đổi. Nếu được tổ chức tốt, contributions giúp platform mở rộng nhanh, phản ánh nhu cầu thật và phân tán chuyên môn.

Nếu không có quy trình, platform team dễ rơi vào hai thái cực:
- Mọi request đều thành ticket chờ central team, làm chậm roadmap.
- Mọi consumer tự thay đổi platform, gây drift, security gaps và không ai duy trì.

### 1.1. Contribution là một phần của product strategy

Platform-as-a-product không có nghĩa platform team phải tự viết mọi thứ. Platform team giữ product direction, contracts, guardrails và quality bar; consumer teams có thể tham gia discovery, prototype, implementation và documentation.

Contribution program cần trả lời:
- Ai được đề xuất hoặc gửi thay đổi?
- Những gì consumer có thể sửa?
- Ai quyết định contribution có phù hợp roadmap?
- Ai review security/reliability?
- Ai duy trì sau khi merge?
- Consumer có được quyền release không?
- Ai hỗ trợ khi contribution gây incident?
- Chi phí maintenance được phân bổ thế nào?

### 1.2. Merge không đồng nghĩa ownership đã hoàn tất

Một pull request có thể được merge nhưng capability vẫn chưa có maintainer, support route hoặc release plan. Contribution chỉ hoàn tất khi:
- Có owner chấp nhận trách nhiệm.
- Contract và documentation được cập nhật.
- Tests và quality gates đạt.
- Version/release được công bố.
- Consumer biết cách sử dụng.
- Maintenance/support được xác định.

## 2. Phân biệt các loại yêu cầu

Không phải mọi yêu cầu từ consumer đều là contribution.

| Loại yêu cầu | Mục tiêu | Cách xử lý |
| --- | --- | --- |
| Incident | Khôi phục service đang bị ảnh hưởng | Incident process/on-call |
| Bug report | Báo behavior sai so với contract | Triage defect, reproduce, fix |
| Support question | Cần hướng dẫn sử dụng | Knowledge base/service desk |
| Feature request | Đề xuất capability hoặc behavior mới | Product discovery/backlog |
| Contribution proposal | Consumer đề xuất và có thể thực hiện thay đổi | Contribution workflow |
| Extension/plugin | Bổ sung integration hoặc capability có boundary rõ | Plugin/extension governance |
| Policy exception | Xin ngoại lệ có thời hạn | Risk/approval process |
| Security report | Báo lỗ hổng hoặc exposure | Restricted security process |
| Documentation correction | Sửa hướng dẫn hoặc example | Docs contribution flow |

### 2.1. Incident không đi vào backlog contribution

Nếu production workflow đang fail, consumer cần incident route. Sau khi khôi phục, post-incident action có thể tạo bug/feature/contribution proposal.

Không yêu cầu consumer mở pull request để xử lý P1. Incident commander giữ coordination; contribution program xử lý cải tiến sau đó.

### 2.2. Bug và feature request

- Bug: platform behavior không đúng contract đã công bố.
- Feature: consumer cần behavior mới hoặc supported use case mới.
- Contribution: consumer đề xuất cung cấp implementation/test/docs cho bug hoặc feature đã được chấp nhận.

Việc consumer sẵn sàng code không tự động biến request thành priority cao hơn.

### 2.3. Security report cần kênh riêng

Không gửi vulnerability details, credentials hoặc exploit steps vào issue công khai nội bộ nếu kênh đó không có access control. Dùng security reporting route và để security owner quyết định disclosure/triage.

## 3. Phạm vi contribution trong Internal Developer Platform

### 3.1. Các loại đóng góp thường gặp

| Contribution area | Ví dụ | Owner cần tham gia |
| --- | --- | --- |
| Software templates | Java/Node/Python starter, service skeleton | Template capability owner |
| Documentation | Setup guide, troubleshooting, examples | Docs/service owner |
| CI/CD extensions | Pipeline action, reusable workflow | Build/deploy capability owner |
| Provider adapters | Cloud database, queue, object storage plugin | Integration owner |
| Portal plugins | Catalog card, action, resource view | Portal/plugin owner |
| Self-service workflows | Provisioning, binding, decommission step | Capability owner |
| Policy rules | Validation rule, policy message | Policy/security owner |
| Observability packs | Dashboard, alert, instrumentation | Observability owner |
| Tests/fixtures | Contract tests, sample projects | Maintainer/test owner |
| Migration tools | Template upgrade, config conversion | Capability and consumer owners |

### 3.2. Contribution types theo mức ảnh hưởng

- **Low risk:** typo/docs, examples, test fixture.
- **Moderate risk:** template default, plugin metadata, non-production workflow.
- **High risk:** provisioning behavior, identity, network, production policy, shared provider integration.
- **Restricted:** security baseline, trust policy, secrets handling, privileged control-plane code.

Risk tier quyết định review, approval, test coverage và release strategy. Không áp dụng cùng một quy trình nặng cho mọi thay đổi, nhưng mọi thay đổi đều phải có owner.

### 3.3. Contribution boundary

Consumer teams có thể:
- Đề xuất use case và requirement.
- Gửi docs/tests/examples.
- Sửa extension/plugin trong published interface.
- Gửi pull request theo contribution guide.
- Prototype trong sandbox.
- Đề xuất template hoặc integration mới.

Consumer teams không mặc nhiên được:
- Thay đổi production policy hoặc trust boundary.
- Cấp quyền rộng cho chính mình.
- Sửa shared provider credentials.
- Release core platform component không qua maintainer.
- Thay đổi public contract mà không có compatibility review.
- Vận hành production capability nếu chưa nhận ownership/on-call.
- Bỏ qua security/data governance.

## 4. Contribution model và nguyên tắc thiết kế

### 4.1. Contribution model

Một contribution model tốt gồm:
- **Open intake:** nơi consumer gửi nhu cầu.
- **Transparent triage:** lý do accept/defer/reject.
- **Published boundaries:** phạm vi có thể đóng góp.
- **Named maintainers:** người review và duy trì.
- **Risk-based controls:** review theo blast radius.
- **Predictable workflow:** trạng thái và next step.
- **Recognition:** ghi nhận đóng góp.
- **Sustainable maintenance:** funding/capacity sau merge.

### 4.2. Nguyên tắc

1. **Consumer proximity:** ưu tiên người hiểu use case tham gia discovery và implementation.
2. **One accountable maintainer:** mỗi contribution có một owner cuối cùng.
3. **Contract first:** public interface được thống nhất trước implementation.
4. **Security by design:** identity, secrets, data và trust được review sớm.
5. **Small changes:** chia contribution thành phần có thể review và rollback.
6. **No owner, no merge:** không merge thay đổi cần vận hành nếu chưa có maintainer.
7. **Upstream reusable improvements:** ưu tiên cải tiến chung thay vì giữ fork riêng.
8. **Explicit lifecycle:** preview, supported, deprecated và retired phải rõ.
9. **Feedback transparency:** contributor biết kết quả và lý do.
10. **Measure maintenance:** tính cả chi phí sau release.

### 4.3. Contribution không phải outsourcing miễn phí

Consumer có thể cung cấp implementation, nhưng platform owner vẫn chịu trách nhiệm về acceptance, architecture, quality và product outcome trong phạm vi sản phẩm. Không đẩy maintenance vô thời hạn cho contributor sau khi merge nếu không có thỏa thuận.

## 5. Intake channel và request template

### 5.1. Một entry point có thể định tuyến

Dùng một contribution portal hoặc issue template liên kết service catalog. Intake cần phân biệt:
- Product feedback.
- Bug.
- Feature proposal.
- Code contribution.
- Docs contribution.
- Security report.
- Incident.

Không buộc consumer điền một biểu mẫu dài cho mọi loại yêu cầu. Thu thập thông tin tối thiểu trước, sau đó yêu cầu chi tiết tùy risk và contribution type.

### 5.2. Request fields

| Field | Câu hỏi |
| --- | --- |
| Title | Muốn thay đổi điều gì? |
| Request type | Bug, feature, docs hay contribution? |
| Consumer/team | Ai gặp nhu cầu? |
| Service/capability | Phần platform nào liên quan? |
| Current behavior | Hiện tại điều gì xảy ra? |
| Desired outcome | Kết quả mong muốn là gì? |
| Evidence | Logs, screenshots, examples đã sanitize? |
| Affected users | Một team hay nhiều consumer? |
| Workaround | Có cách tạm thời không? |
| Proposed solution | Có đề xuất implementation không? |
| Contributor | Ai có thể tham gia? |
| Risk/data | Có production, identity, data hoặc security impact? |
| Reuse potential | Team khác có dùng được không? |
| Deadline/context | Có business event hoặc dependency nào? |

### 5.3. Request template mẫu

~~~text
Title:
Request type:
Requesting team:
Service / capability:
Current behavior:
Desired outcome:
Who is affected:
Evidence / reproduction:
Workaround:
Proposed contribution:
Potential maintainers:
Dependencies:
Security / data impact:
Target environment:
Urgency / business context:
Related issue or incident:
~~~

Không yêu cầu token, secret, production dump hoặc customer data trong form.

### 5.4. Intake validation

Tự động kiểm tra:
- Service/capability ID có tồn tại?
- Request type có hợp lệ?
- Có duplicate issue?
- Có incident đang mở liên quan?
- Consumer có quyền xem resource?
- Sensitive information có bị đính kèm?
- Owner/support route có sẵn?

Nếu request thiếu thông tin, trả về câu hỏi cụ thể và giữ trạng thái NEEDS_INFORMATION.

## 6. Triage và phân loại yêu cầu

### 6.1. Triage flow

~~~mermaid
flowchart TD
    A["Consumer submits request"] --> B["Validate type, scope and evidence"]
    B --> C{"Incident or security report?"}
    C -->|Incident| I["Route to incident process"]
    C -->|Security| S["Restricted security intake"]
    C -->|No| D{"Bug, feature, docs or contribution?"}
    D --> E["Resolve product/capability owner"]
    E --> F["Assess impact, reuse, risk and effort"]
    F --> G{"In scope and viable?"}
    G -->|No| R["Reject with reason or redirect"]
    G -->|Defer| H["Backlog / needs discovery"]
    G -->|Yes| J["Accept proposal and assign maintainer"]
~~~

### 6.2. Triage checklist

- Request thuộc product scope không?
- Có phải incident hoặc security report?
- Contract hiện tại có bị vi phạm?
- Có thể reproduce?
- Bao nhiêu consumer bị ảnh hưởng?
- Có workaround?
- Có duplicate hoặc existing roadmap item?
- Có shared value?
- Có owner/maintainer?
- Risk/security/data boundary nào bị ảnh hưởng?
- Dependencies và external approvals?
- Ongoing maintenance cost?
- Consumer có thể đóng góp theo published extension point?

### 6.3. Trạng thái intake

| State | Ý nghĩa | Next action |
| --- | --- | --- |
| SUBMITTED | Request đã nhận | Validate |
| NEEDS_INFORMATION | Thiếu thông tin | Hỏi contributor |
| TRIAGED | Đã phân loại | Product/capability assessment |
| DISCOVERY | Cần xác thực use case | Phỏng vấn/pilot |
| ACCEPTED | Được chấp nhận | Assign owner/plan |
| DEFERRED | Có giá trị nhưng chưa ưu tiên | Backlog/review date |
| REJECTED | Không phù hợp/không khả thi | Gửi lý do/alternative |
| IN_PROGRESS | Đang triển khai | Review/progress |
| IN_REVIEW | Đang review | Resolve comments |
| READY_TO_RELEASE | Đạt acceptance | Release |
| RELEASED | Đã publish | Observe/adoption |
| CLOSED | Đã hoàn tất | Feedback/recognition |

## 7. Đánh giá giá trị: nhu cầu chung hay custom one-off?

### 7.1. Shared value signals

Một contribution có giá trị chung khi:
- Nhiều teams gặp cùng friction.
- Use case lặp lại.
- Giảm thao tác thủ công hoặc incident risk.
- Tăng security/reliability.
- Có thể hỗ trợ qua interface ổn định.
- Không gắn chặt vào một business domain.
- Có maintainer và capacity.
- Phù hợp product direction.

### 7.2. One-off request signals

- Chỉ một workload dùng.
- Yêu cầu phụ thuộc business logic riêng.
- Không có use case tái sử dụng.
- Tạo branch/fork khó maintain.
- Cần bypass shared policy.
- Chi phí hỗ trợ cao hơn giá trị.
- Không có owner sau delivery.

One-off không tự động bị từ chối. Có thể xử lý qua application-owned extension, plugin riêng hoặc assisted service nếu boundary và support rõ.

### 7.3. Shared value matrix

| Dimension | Câu hỏi | Evidence |
| --- | --- | --- |
| Reach | Có bao nhiêu team bị ảnh hưởng? | Request count, interviews |
| Frequency | Nhu cầu xuất hiện thường xuyên? | Workflow/ticket data |
| Impact | Tiết kiệm thời gian/giảm risk bao nhiêu? | Before/after baseline |
| Reuse | Có thể chuẩn hóa? | Common interface |
| Strategic fit | Có phục vụ product mission? | Product charter |
| Maintenance | Ai duy trì? | Named owner/capacity |
| Risk | Có mở rộng attack/failure surface? | Threat/impact review |
| Cost | Ongoing cost có hợp lý? | Estimate/funding |

### 7.4. Đừng dùng số lượng vote làm quyết định duy nhất

Một yêu cầu từ một consumer critical có thể quan trọng hơn feature được nhiều người vote. Kết hợp reach, severity, strategic fit, risk, cost và commitments.

## 8. Prioritization và product backlog

### 8.1. Các tiêu chí

- Customer/developer impact.
- Severity của defect.
- Shared reuse potential.
- Security/compliance risk reduction.
- Reliability/operability.
- Strategic alignment.
- Number of consumers.
- Time sensitivity.
- Implementation effort.
- Maintenance burden.
- Dependencies/readiness.
- Opportunity cost.

### 8.2. Ví dụ scoring hỗ trợ

| Tiêu chí | Weight ví dụ | Điểm 1–5 |
| --- | ---: | --- |
| Developer impact | 25% | 1 thấp – 5 rất cao |
| Reuse potential | 20% | 1 riêng lẻ – 5 dùng chung |
| Risk reduction | 20% | 1 thấp – 5 cao |
| Strategic fit | 15% | 1 thấp – 5 cao |
| Time sensitivity | 10% | 1 có thể chờ – 5 khẩn |
| Effort/maintenance | 10% | 1 thấp – 5 rất cao |

Scoring chỉ hỗ trợ so sánh, không thay thế hard security gates hoặc product judgment. Có thể đảo chiều effort score khi tính tổng để effort cao không tự động tăng ưu tiên.

### 8.3. Backlog classes

- Expedite: critical security/reliability issue hoặc incident corrective action.
- Fixed date: regulatory/provider/deprecation deadline.
- Standard: feature/bug có value và effort rõ.
- Discovery: cần xác thực use case.
- Maintenance: upgrade, docs, tests, debt.
- Deferred: có lý do và review date.

### 8.4. Công bố lý do ưu tiên

Consumer cần thấy:
- Accepted / deferred / rejected.
- Decision owner.
- Rationale.
- Dependencies.
- Next review date.
- Alternative/workaround.
- Whether contribution is welcome.
- Expected release window nếu đã cam kết.

Không hứa ngày release trước khi capacity và dependencies được xác nhận.

## 9. Ownership và maintainer model

### 9.1. Các vai trò

| Role | Trách nhiệm |
| --- | --- |
| Product owner | Scope, outcome, roadmap priority |
| Capability owner | Contract, quality, lifecycle và consumer experience |
| Integration owner | Adapter/API/event boundary |
| Maintainer | Review, merge, release và maintenance |
| Contributor | Đề xuất, code/docs/tests và evidence |
| Consumer representative | Xác thực use case và acceptance |
| Security reviewer | Security/data/trust assessment |
| Release owner | Version, rollout và release communication |

Một người có thể giữ nhiều role ở team nhỏ, nhưng cần ghi rõ authority.

### 9.2. Maintainer acceptance

Trước khi chấp nhận contribution:
- Có maintainer chính và backup.
- Có support route.
- Có quyền merge/release rõ.
- Có capacity cho maintenance.
- Có trách nhiệm security patch.
- Có lifecycle/review date.
- Có ownership nếu contributor rời team.

### 9.3. Không phụ thuộc một contributor duy nhất

Nếu chỉ contributor biết cách vận hành:
- Yêu cầu docs/runbook.
- Pair review với maintainer.
- Chuyển knowledge vào repository.
- Có backup maintainer.
- Test handoff.
- Tránh merge code không có support path.

## 10. Contribution proposal và RFC

### 10.1. Khi nào cần RFC?

Dùng RFC/design proposal khi thay đổi:
- Public API/contract.
- Shared template defaults.
- Provisioning behavior.
- Identity/security/network boundary.
- Event schema.
- Data flow.
- Multiple capabilities.
- Breaking change.
- Significant maintenance/cost commitment.

Docs typo hoặc test-only change thường không cần RFC đầy đủ.

### 10.2. RFC structure

~~~markdown
# Proposal: <change title>

## Problem and context
## Consumers and use cases
## Current behavior and evidence
## Desired outcome
## Scope and non-goals
## Proposed design
## API / schema / contract changes
## Security and data impact
## Reliability and failure modes
## Compatibility and migration
## Alternatives considered
## Ownership and maintenance
## Rollout and rollback
## Metrics and acceptance criteria
## Open questions
~~~

### 10.3. RFC review

- Product owner: scope, value, roadmap.
- Capability owner: contract and lifecycle.
- Integration/system owners: boundary compatibility.
- Security/data/network: risk review.
- Consumer representatives: usability and use case.
- Maintainers: implementation and ongoing cost.

Review cần có deadline hợp lý và decision owner. Không biến RFC thành vòng phê duyệt vô hạn.

## 11. Quality gates và acceptance criteria

### 11.1. Functional quality

- Reproducible test hoặc use case.
- Behavior phù hợp contract.
- Error handling rõ.
- Idempotency/retry nếu workflow cần.
- Backward compatibility.
- Multi-tenant isolation.
- Supported configuration.
- Failure/recovery behavior.

### 11.2. Engineering quality

- Code review.
- Unit/integration/contract tests.
- Static analysis/lint.
- Dependency/license checks theo policy.
- Secrets scanning.
- SBOM/supply-chain checks nếu áp dụng.
- Performance/load test theo risk.
- Documentation/examples.
- Runbook/observability.
- Version/changelog.

### 11.3. Security and reliability gates

High-risk contributions cần xem xét:
- Authentication/authorization.
- Least privilege.
- Secret lifecycle.
- Data classification/retention.
- Network exposure.
- Tenant isolation.
- Auditability.
- Rate limits/abuse.
- Failure domain.
- Rollback/recovery.
- Alert ownership.

### 11.4. Acceptance checklist

- Problem/use case được xác nhận.
- Product/capability scope đúng.
- Maintainer chấp nhận ownership.
- Contract/documentation cập nhật.
- Tests đạt.
- Security/reliability review đạt.
- Telemetry/runbook sẵn sàng.
- Compatibility/migration rõ.
- Release plan được duyệt.
- Support route được công bố.

## 12. Contribution implementation workflow

~~~mermaid
flowchart TD
    A["Proposal accepted"] --> B["Assign maintainer and reviewers"]
    B --> C["Agree contract and acceptance criteria"]
    C --> D["Contributor implements in branch/fork"]
    D --> E["Automated tests and security checks"]
    E --> F["Maintainer and domain review"]
    F --> G{"All gates pass?"}
    G -->|No| D
    G -->|Yes| H["Merge and prepare release"]
    H --> I["Canary / preview rollout"]
    I --> J{"Healthy and accepted?"}
    J -->|No| K["Rollback or fix forward"]
    J -->|Yes| L["Publish, document and observe"]
    L --> M["Transfer to ongoing maintenance"]
~~~

### 12.1. Before implementation

- Confirm proposal state ACCEPTED.
- Assign maintainer.
- Agree contract and acceptance criteria.
- Identify reviewers.
- Create branch/fork/sandbox.
- Confirm test environment and credentials.
- Record risk and rollout plan.

### 12.2. During implementation

- Keep change small and scoped.
- Follow repository contribution guide.
- Add tests and docs alongside code.
- Do not commit secrets.
- Use sandbox/non-production resources.
- Preserve compatibility.
- Update RFC if scope changes.
- Ask for review early on high-risk design.

### 12.3. Review and merge

- Automated gates pass.
- Maintainer reviews implementation.
- Domain owners approve boundary changes.
- Security review completes where required.
- Required approvals are recorded.
- Merge permissions follow branch policy.
- Contributor receives review feedback.

### 12.4. Release and observe

- Release notes/changelog.
- Version/tag.
- Preview/canary if appropriate.
- Monitor errors, adoption and SLO.
- Rollback/forward plan.
- Consumer communication.
- Ownership registry update.
- Maintenance acceptance.

## 13. Documentation, examples và developer experience

### 13.1. Documentation là deliverable

Contribution cần cập nhật tài liệu liên quan:
- What it does / supported use cases.
- Prerequisites and permissions.
- How to use.
- Configuration/options.
- Error messages and troubleshooting.
- Limits/quotas.
- Security/data handling.
- Support route.
- Version compatibility.
- Migration/deprecation.

### 13.2. Examples cần được kiểm thử

Ví dụ có thể copy/paste thường trở thành production config. Vì vậy:
- Dùng placeholder an toàn.
- Không chứa secret thật.
- CI kiểm tra syntax.
- Version pinning rõ.
- Có expected output.
- Ghi supported version.
- Xác minh examples theo release.

### 13.3. Docs contribution path

Cho phép consumer gửi docs PR đơn giản với review nhẹ. Nếu docs chứa security advice, recovery steps hoặc policy instructions, cần owner chuyên môn review.

## 14. Plugin và extension governance

### 14.1. Extension points

Platform có thể cung cấp:
- Template catalog.
- Plugin interface.
- Provider adapter interface.
- Policy pack interface.
- CI/CD reusable actions.
- Catalog annotations.
- Observability integration hooks.

Extension point cần contract và compatibility policy. Không khuyến khích consumer sửa trực tiếp core code nếu plugin interface đáp ứng use case.

### 14.2. Plugin admission

Trước khi publish:
- Plugin owner/maintainer.
- Source/repository.
- Permissions requested.
- Data flow.
- Supported versions.
- Dependencies.
- Security scan.
- Runtime/resource limits.
- Support and lifecycle.
- Compatibility tests.

### 14.3. Isolate plugin failures

- Least privilege.
- Timeout/resource limits.
- API boundaries.
- Version pinning.
- Audit.
- Kill switch/disable path.
- Rollback.
- Tenant isolation.

Một plugin lỗi không nên làm sập portal hoặc compromise toàn bộ control plane.

## 15. Policy và security review cho contributions

### 15.1. Risk-based review

| Risk | Ví dụ | Review |
| --- | --- | --- |
| Low | Docs typo, isolated example | Maintainer/docs review |
| Medium | Template, plugin metadata, non-prod workflow | Capability owner + automated checks |
| High | Provisioning, provider adapter, production deployment | Capability/integration owner + security/reliability |
| Critical/restricted | IAM trust, secret handling, policy bypass, privileged control plane | Security authority + designated platform/infrastructure approvers |

### 15.2. Security questions

- Contribution có mở quyền mới?
- Có đọc/ghi data nhạy cảm?
- Có xử lý secret/token/certificate?
- Có thay đổi network exposure?
- Có thể cross tenant?
- Có external dependency?
- Có nguy cơ command/code injection?
- Có logging sensitive values?
- Có supply-chain/dependency risk?
- Có audit trail và revocation?

### 15.3. Policy exceptions

Contribution không được dùng để âm thầm bypass guardrails. Exception cần:
- Business justification.
- Risk owner.
- Compensating controls.
- Scope.
- Expiry/review date.
- Audit record.
- Migration/exit plan.

## 16. Versioning, compatibility và release management

### 16.1. Version policy

Version hóa phù hợp với artifact:
- Template version.
- Plugin/API version.
- Provider adapter version.
- Policy pack version.
- Workflow schema/version.
- Documentation version.

Không nhất thiết toàn IDP dùng một version nếu components có lifecycle độc lập.

### 16.2. Breaking changes

Breaking change cần:
- Impacted consumer inventory.
- Deprecation notice.
- Migration guide.
- Compatibility window.
- Test matrix.
- Rollout plan.
- Rollback/forward strategy.
- Sunset date và support route.

### 16.3. Release ownership

- Product owner quyết định release scope/priorities.
- Capability owner chấp nhận capability readiness.
- Integration owner xác nhận boundary compatibility.
- Release owner điều phối rollout.
- Consumer owners kiểm thử workload-specific behavior.
- Support/on-call nhận handoff và release notes.

## 17. Maintenance, funding và support sau merge

### 17.1. Ongoing maintenance

Contribution có chi phí sau khi merge:
- Dependency updates.
- Security patches.
- API/provider changes.
- Compatibility tests.
- Support tickets.
- Documentation.
- On-call.
- Capacity/performance.
- Deprecation/migration.

### 17.2. Ownership options

- Platform team nhận maintenance nếu thuộc core product.
- Domain capability team nhận nếu thuộc domain offering.
- Consumer team giữ ownership nếu là extension riêng.
- Shared maintenance với một accountable maintainer và contribution agreement.

### 17.3. Maintenance agreement

Ghi:
- Maintainer/backup.
- Support tier.
- SLO/expectations.
- Patch responsibility.
- Compatibility window.
- Funding/capacity.
- Review date.
- End-of-life criteria.
- Escalation.

### 17.4. Nếu maintainer không còn khả năng duy trì

- Tìm receiving owner.
- Giảm support tier hoặc chuyển preview.
- Freeze new features.
- Công bố deprecation.
- Transfer repository/runbook/access.
- Retire extension nếu không có owner.
- Không để production capability orphaned.

## 18. Consumer participation và community governance

### 18.1. Contribution community

Có thể tổ chức:
- Office hours.
- Design clinics.
- Community backlog review.
- Contributor guide.
- Demo days.
- Release notes.
- Maintainer rotation.
- Working groups theo capability domain.

### 18.2. Transparent decisions

Mỗi proposal nên có:
- Status.
- Decision owner.
- Rationale.
- Reviewers.
- Dependencies.
- Expected next step.
- Target review date.
- Release link khi hoàn tất.

### 18.3. Recognition

Ghi nhận:
- Contributor/team.
- Problem solved.
- Consumer adoption.
- Docs/test quality.
- Maintenance ownership.
- Follow-up impact.

Recognition không thay thế funding hoặc maintainer commitment.

### 18.4. Avoid contribution gatekeeping

Review phải dựa trên contract, quality và risk. Cung cấp docs, examples và sandbox để consumer có thể đóng góp. Giải thích rõ khi từ chối; không để tiêu chuẩn review thay đổi tùy contributor.

## 19. Từ chối, defer và redirect một contribution

### 19.1. Lý do từ chối có thể gồm

- Ngoài product scope.
- Chỉ phục vụ một use case không phù hợp extension model.
- Có giải pháp hiện tại.
- Trùng proposal khác.
- Security/risk không thể chấp nhận.
- Không có maintainer hoặc capacity.
- Maintenance cost vượt value.
- Thay đổi phá contract không có migration.
- Consumer cần application-owned customization.

### 19.2. Một quyết định từ chối tốt

Thông báo cần:
- Trạng thái và decision owner.
- Lý do cụ thể.
- Evidence/risk nếu có thể chia sẻ.
- Alternative/workaround.
- Cách điều chỉnh proposal.
- Review date nếu deferred.
- Link tới docs/extension point.

### 19.3. Không giữ request ở trạng thái chờ vô hạn

Deferred request cần:
- Backlog owner.
- Revisit date hoặc trigger.
- Priority context.
- Dependency.
- Consumer update.

Nếu không còn phù hợp, close với rationale.

## 20. Contribution metrics và program health

### 20.1. Intake and flow

- Request volume by type.
- Time to first triage.
- Time in NEEDS_INFORMATION.
- Acceptance/defer/rejection rate.
- Time from accepted to first review.
- Contribution lead time.
- Review wait time.
- Queue age.

### 20.2. Quality and sustainability

- Change failure rate.
- Revert/rollback rate.
- Security findings.
- Defects after release.
- Documentation completeness.
- Maintainer coverage.
- Orphaned contribution count.
- Maintenance hours.
- Dependency update lag.
- Support tickets per contribution.

### 20.3. Adoption and value

- Number of consuming teams.
- Active consumers.
- Adoption after release.
- Reuse across domains.
- Developer time saved.
- Manual steps removed.
- Incident reduction.
- Satisfaction of contributors/consumers.

### 20.4. Fairness and community health

- Contributor diversity across teams.
- First-time contributor success.
- Review response time by team.
- Proposal outcomes transparency.
- Contribution abandonment rate.
- Recognition and repeat contributions.

### 20.5. Không tối ưu số lượng PR

Nhiều PR không chứng minh platform tốt hơn. Đo giá trị, adoption, quality, maintenance cost và developer outcomes. Một contribution lớn có thể có impact cao hơn nhiều docs-only changes.

## 21. Anti-patterns trong quản lý contributions

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Mọi request đều thành ticket cho platform team | Bottleneck | Contribution paths và extension points |
| Merge vì consumer đã viết code | Nợ maintenance/security | Product fit và quality gates |
| Không có maintainer sau merge | Capability orphaned | No owner, no merge |
| Custom one-off được đưa vào core | Platform complexity tăng | Extension hoặc app-owned solution |
| Contributor tự release production | Risk và compatibility issues | Maintainer/release authority |
| RFC cho mọi typo | Process quá nặng | Risk-based governance |
| Không có RFC cho breaking API | Consumer bị break | Contract review |
| Review không có SLA/queue visibility | Contributor bỏ cuộc | Review ownership/cadence |
| Security review đến cuối | Rework và risk | Early threat/data review |
| Docs tách khỏi code | Hướng dẫn stale | Docs acceptance gate |
| Không có sandbox | Consumer thử trên production | Safe test environment |
| Plugin chạy quyền rộng | Blast radius lớn | Least privilege/isolation |
| PR merge là kết thúc | Không ai vận hành | Release/maintenance handoff |
| Không tính maintenance funding | Core team quá tải | Lifecycle cost model |
| Không công bố lý do reject | Mất trust | Transparent decision |
| Backlog không có review date | Request bị quên | Named backlog owner |
| Fork riêng không upstream | Drift và duplicated work | Contribution upstream path |
| Một maintainer duy nhất | Bus factor | Primary/backup maintainers |
| Recognition thay funding | Volunteer burnout | Capacity commitment |
| Chỉ đo PR count | Không thấy value | Outcome/adoption/quality metrics |

## 22. Case study: consumer team đóng góp database template

**Bối cảnh giả định:** Công ty An Phú có 22 application teams dùng IDP. Team-payments cần database template hỗ trợ PostgreSQL extension và migration check. Họ gửi request và đề xuất tự triển khai template.

Các facts ban đầu:
- 5 teams khác cũng cần migration check.
- Template hiện tại chỉ tạo database và secret binding.
- Cloud DB adapter đã hỗ trợ extension đó.
- Migration check có thể chạy trong CI, không cần quyền production.
- Team-payments sẵn sàng viết code nhưng không có capacity on-call lâu dài.
- Platform template owner có thể duy trì nếu contract chuẩn hóa được.

### 22.1. Triage

- Request type: feature + contribution proposal.
- Shared value: 6 teams.
- Risk: medium; CI validation, không thay production DB engine.
- Scope: template and CI workflow.
- Dependencies: database offering contract và CI runner.
- Maintainer candidate: platform template owner.
- Contributor: team-payments.

### 22.2. Proposal

RFC xác định:
- Input: database engine/version, migration directory.
- Output: CI migration validation result.
- No production credentials.
- Test DB ephemeral.
- Timeout/resource limit.
- Error report không chứa data nhạy cảm.
- Supported framework/version matrix.
- Rollback/disable flag.
- Maintainer và support route.

### 22.3. Delivery

1. Platform owner chấp nhận proposal.
2. Team-payments implement trong branch.
3. Maintainer review contract và code.
4. Security review xác nhận CI không dùng production secret.
5. Contract tests chạy với representative repositories.
6. Docs và examples được cập nhật.
7. Preview cho 2 teams.
8. Theo dõi failure/latency và feedback.
9. Publish template version mới.
10. Platform owner nhận maintenance; team-payments được ghi nhận contributor.

### 22.4. Kết quả

- 6 teams có migration validation theo cùng contract.
- Developer phát hiện schema issues trước deployment.
- Không tạo thêm production permission.
- Platform giữ ownership và release control.
- Contribution có maintainer, docs và lifecycle.

### 22.5. Nếu chỉ team-payments cần

Có thể giữ migration check trong repository của payments như application-owned extension. Không nhất thiết đưa mọi use case vào core platform.

## 23. Bài tập thực hành: mở contribution program

**Bối cảnh giả định:** IDP có 40 consumer teams và 5 platform capabilities. Consumer teams gửi 60 requests trong một quý:
- 15 docs/template issues.
- 12 provider integration requests.
- 10 feature requests.
- 8 bug reports.
- 5 security reports.
- 6 custom one-off requests.
- 4 requests chưa rõ loại.

Hiện trạng:
- Không có intake taxonomy.
- Platform team có 2 maintainers.
- Một plugin được merge nhưng không có owner.
- Nhiều request trùng nhau.
- Security reports gửi vào public issue tracker.
- Consumer muốn tự release template.
- Backlog không có review date.

### 23.1. Nhiệm vụ

1. Phân loại 60 requests theo intake route.
2. Thiết kế contribution request template.
3. Xác định incident, bug, feature, security và contribution flows.
4. Xây scoring/prioritization model.
5. Chọn shared requests để discovery.
6. Xác định extension points cho custom needs.
7. Chỉ định product/capability/integration owners.
8. Thiết kế maintainer/backup coverage.
9. Viết RFC cho provider integration có thay đổi IAM.
10. Định nghĩa low/medium/high/critical review gates.
11. Xây acceptance checklist và release workflow.
12. Xác định ai có quyền merge và release.
13. Tạo maintenance/funding model.
14. Thiết kế deferred/rejected response.
15. Đưa security report sang restricted channel.
16. Xây dashboard contribution metrics.
17. Lập 90-day rollout plan.

### 23.2. Gợi ý hướng giải

- 5 security reports phải chuyển ngay sang restricted security process; nếu đang có exploit/impact thì incident response.
- 8 bug reports cần reproduce và kiểm tra contract.
- Docs/template issues có thể đi theo lightweight review.
- Provider integrations cần integration owner và system/security review theo risk.
- Feature requests được gom duplicate, đánh giá shared value và đưa discovery.
- Custom one-off chuyển sang extension/app-owned path nếu không phù hợp core.
- Plugin không owner phải dừng promotion hoặc tìm maintainer.
- Consumer không tự release core template; họ có thể đề xuất hoặc publish extension theo governance.
- Backlog cần owner, state, rationale và revisit date.
- 90-day rollout nên bắt đầu bằng intake taxonomy, maintainer coverage, contribution guide, security route và pilot.

## 24. Checklist quản lý consumer contributions

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Request type được phân biệt? | Intake taxonomy |
| Incident/security có route riêng? | Incident/security channels |
| Consumer biết entry point? | Portal/contribution guide |
| Request template có đủ context? | Required fields |
| Sensitive evidence được bảo vệ? | Upload/data policy |
| Duplicate được phát hiện? | Search/linked issues |
| Product/capability owner rõ? | Ownership registry |
| Shared value được đánh giá? | Consumer evidence |
| One-off có alternative? | Extension/custom path |
| Prioritization minh bạch? | Decision rationale |
| Accepted request có maintainer? | Named owner/backup |
| RFC cần thiết theo risk? | Review policy |
| Security/data/network review đúng scope? | Review evidence |
| Contract/compatibility được ghi? | API/template/schema docs |
| Tests và quality gates đạt? | CI/check results |
| Documentation được cập nhật? | Docs PR/examples |
| Merge/release authority rõ? | Branch/release policy |
| Rollout/rollback có kế hoạch? | Release record |
| Consumer pilot/acceptance có? | Pilot feedback |
| Support route được công bố? | Catalog/runbook |
| Maintenance funding/capacity có? | Capacity/budget plan |
| Contribution lifecycle rõ? | Version/deprecation |
| Rejected/deferred request có rationale? | Decision record |
| Backlog có review date? | Backlog ownership |
| Maintainer backup có? | Maintainer roster |
| Metrics được theo dõi? | Contribution dashboard |
| Recognition có? | Release notes/community |
| Post-release review có? | Adoption/quality evidence |

## 25. Ghi nhớ

- Consumer teams là nguồn discovery và contribution quan trọng vì họ hiểu developer friction trong công việc thật.
- Phân biệt incident, bug, support question, feature request, contribution proposal, security report và policy exception; mỗi loại cần intake route riêng.
- Contribution có thể là template, plugin, integration, workflow, policy, docs, tests hoặc migration tool.
- Product owner giữ product direction; capability/integration owners giữ contract và operational quality; contributor không tự có quyền merge/release.
- Đánh giá shared value, reuse, strategic fit, risk, effort và maintenance cost. Custom one-off có thể đi theo extension hoặc application-owned path.
- Mỗi contribution cần maintainer/backup, support route, acceptance criteria, version và lifecycle; **no owner, no merge** cho thay đổi cần vận hành.
- RFC và review depth phải theo blast radius. Identity, secrets, network, data và production policy cần security/domain review.
- Quality gates bao gồm tests, compatibility, security scanning, documentation, observability, runbook và rollout/rollback.
- Merge chỉ là một bước; release, adoption, maintenance và support handoff mới hoàn tất contribution lifecycle.
- Công bố lý do accept/defer/reject, decision owner và review date để giữ niềm tin consumer.
- Funding phải tính maintenance, support, security patches và provider changes, không chỉ effort viết code.
- Đo lead time, adoption, quality, maintenance burden và developer outcomes; không tối ưu số lượng pull requests.
- Contribution program bền vững giúp consumer tham gia xây platform trong các boundary rõ, trong khi platform vẫn giữ chất lượng, consistency và product accountability.

**Câu hỏi tự kiểm tra:** Một consumer team gửi pull request thêm custom database workflow mà chỉ họ dùng, workflow yêu cầu quyền production rộng và không có maintainer sau merge. Bạn sẽ phân loại, triage, quyết định core hay extension, yêu cầu review nào và điều kiện nào phải đạt trước khi chấp nhận?
