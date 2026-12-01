# Xác định ranh giới với hướng dẫn triển khai chuyên sâu từng công cụ

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt tài liệu lựa chọn giải pháp với tài liệu hướng dẫn triển khai một công cụ cụ thể.
2. Xác định câu hỏi, người đọc, quyết định và mức chi tiết phù hợp cho từng loại tài liệu trong chương trình Internal Developer Platform (IDP).
3. Tách vấn đề cần giải quyết, capability cần có, kiến trúc mục tiêu, lựa chọn sản phẩm và cấu hình triển khai thành các lớp quyết định có liên kết.
4. Chuyển yêu cầu developer/platform thành capability map và tiêu chí đánh giá có thể kiểm chứng.
5. So sánh build, buy, adopt và compose; tránh chọn công cụ trước khi hiểu problem statement.
6. Xây dựng scorecard có tiêu chí bắt buộc, trọng số, evidence, rủi ro và trade-off.
7. Thiết kế proof of concept (PoC) để giảm bất định kỹ thuật và vận hành trước khi cam kết.
8. Ghi quyết định bằng Architecture Decision Record (ADR), nêu alternatives, assumptions, consequences và review trigger.
9. Đánh giá total cost of ownership, integration, security, portability, lock-in, migration và exit strategy.
10. Tổ chức knowledge base thành solution-selection guide, reference architecture, tool-specific implementation guide và operational runbook.
11. Duy trì traceability từ nhu cầu, quyết định, công cụ, cấu hình, vận hành đến kết quả đo lường.
12. Nhận diện khi nào cần cập nhật quyết định hoặc chuyển một phần nội dung sang hướng dẫn triển khai chuyên sâu.

## 1. Bối cảnh: tài liệu chọn giải pháp biến thành tài liệu cài đặt công cụ

Một nhóm platform đang thiết kế IDP cho nhiều đội phát triển. Họ cần service catalog, template, self-service provisioning, deployment workflow, policy enforcement và observability. Tài liệu được đặt tên “Lựa chọn giải pháp IDP”, nhưng phần lớn nội dung lại là hướng dẫn cài một sản phẩm catalog: tạo namespace, cấu hình Helm values, khai báo plugin, thiết lập database và sửa file YAML.

Người đọc muốn biết nên chọn kiến trúc nào vẫn chưa có câu trả lời. Họ không biết:
- Vấn đề nào đang được ưu tiên giải quyết?
- Capability nào là bắt buộc và capability nào có thể để sau?
- Có nên dùng một nền tảng IDP tích hợp hay kết hợp nhiều công cụ?
- Công cụ catalog có phải là control plane hay chỉ là developer portal?
- Provisioning cần dùng IaC hiện có hay một orchestration layer mới?
- Những tiêu chí nào quyết định chọn sản phẩm?
- Nếu sản phẩm không phù hợp sau một năm, có thể thay thế phần nào?
- Tại sao phương án được chọn tốt hơn các alternatives?
- Quyết định có điều kiện nào và cần đánh giá lại khi nào?

Ngược lại, developer cần triển khai sản phẩm đã được chọn lại phải đọc một tài liệu dài về weighted scorecard, build-versus-buy và vendor lock-in trước khi tìm được cấu hình kết nối. Hai nhu cầu khác nhau đang bị trộn trong một tài liệu.

Một tài liệu lựa chọn giải pháp trả lời: **chúng ta cần giải quyết vấn đề nào, cần capability gì, có những phương án nào, chọn phương án nào và vì sao?** Một hướng dẫn triển khai công cụ trả lời: **với công cụ và phiên bản đã chọn, phải cấu hình, tích hợp, kiểm thử và vận hành ra sao?**

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, việc tách hai lớp này giúp tổ chức ra quyết định có căn cứ, tránh phụ thuộc vào tên sản phẩm hoặc tutorial, và giúp đội triển khai tìm đúng hướng dẫn kỹ thuật khi quyết định đã được thông qua.

> **Nguyên tắc:** tài liệu lựa chọn giải pháp mô tả vấn đề, capability, kiến trúc, alternatives, tiêu chí và rationale. Hướng dẫn từng công cụ mô tả các bước triển khai cụ thể, cấu hình, lệnh, manifests, troubleshooting và vận hành phiên bản đã chọn.

## 2. Hai loại tài liệu trả lời hai nhóm câu hỏi

### 2.1. Solution-selection guide

Tài liệu lựa chọn giải pháp giúp decision makers và technical stakeholders quyết định:
- Problem statement và outcome cần đạt.
- User/persona và workflow cần hỗ trợ.
- Functional/non-functional requirements.
- Capability map và boundary.
- Architecture options.
- Product/tool alternatives.
- Build/buy/adopt/compose trade-offs.
- Evaluation criteria và evidence.
- Recommendation, assumptions và risks.
- Migration, lifecycle và exit considerations.
- Decision owner, approval và review trigger.

Nội dung phải đủ chi tiết để người đọc hiểu logic quyết định và có thể thách thức giả định. Nó không cần chứa toàn bộ từng câu lệnh cài đặt.

### 2.2. Tool-specific implementation guide

Hướng dẫn triển khai công cụ dành cho engineer đã biết lựa chọn được phê duyệt và cần thực hiện:
- Prerequisites và supported version.
- Architecture/deployment topology cụ thể.
- Installation và configuration.
- Authentication, authorization và secrets setup.
- Integration với API, catalog, CI/CD, IaC, policy engine hoặc observability.
- Sample manifests/configuration.
- Test, validation và acceptance checks.
- Upgrade, backup, restore và rollback.
- Troubleshooting và known limitations.
- Ownership, support và operational runbook.

Tài liệu này phải nói rõ phiên bản, môi trường và giả định triển khai. Lệnh hoặc cấu hình cần có context để tránh bị sao chép sang môi trường không phù hợp.

### 2.3. So sánh trực tiếp

| Khía cạnh | Solution-selection guide | Tool-specific implementation guide |
|---|---|---|
| Câu hỏi | Chọn gì, vì sao? | Làm thế nào với lựa chọn đã duyệt? |
| Thời điểm | Trước hoặc trong quyết định | Sau khi có quyết định đủ ổn định |
| Người đọc | Architect, platform lead, security, procurement, engineering manager, technical stakeholders | Platform engineer, SRE, integrator, operator |
| Đơn vị phân tích | Problem, capability, architecture option, product alternative | Product/version, component, configuration, deployment |
| Nội dung chính | Requirements, options, scorecard, ADR, risks | Prerequisites, steps, config, tests, operations |
| Mức chi tiết | Đủ để đánh giá trade-off | Đủ để triển khai và vận hành |
| Evidence | Benchmark, PoC, reference, risk analysis | Test output, deployment evidence, validation |
| Cập nhật khi | Nhu cầu, constraints, architecture hoặc thị trường thay đổi | Version, config, API, procedure thay đổi |
| Kết quả | Quyết định và rationale | Hệ thống được triển khai đúng contract |
| Sai lầm phổ biến | Chọn sản phẩm trước khi định nghĩa vấn đề | Chỉ có lệnh mà thiếu version/assumption |

### 2.4. Một tài liệu không cần chứa tất cả

Một solution guide có thể liên kết tới:
- Reference architecture.
- ADR và decision log.
- Vendor/product evaluation.
- PoC report.
- Tool-specific installation guide.
- Integration guide.
- Security configuration guide.
- Operations/runbook.
- Migration/exit guide.

Liên kết là một phần của thiết kế tài liệu. Không cần sao chép nguyên văn toàn bộ hướng dẫn kỹ thuật vào solution guide; duplication khiến các bản nhanh chóng lệch nhau.

## 3. Ranh giới nội dung: từ vấn đề tới vận hành

Một quyết định IDP có nhiều lớp. Phân biệt lớp giúp biết nội dung nào thuộc solution-selection và nội dung nào cần tài liệu chuyên sâu riêng.

### 3.1. Problem layer

Mô tả pain point, người bị ảnh hưởng và kết quả mong muốn:
- Developer mất nhiều ngày để tạo service.
- Provisioning phụ thuộc ticket và thao tác thủ công.
- Mỗi team có pipeline và policy khác nhau.
- Ownership/resource metadata không nhất quán.
- Production deployment thiếu guardrails.
- Platform team phải hỗ trợ những thao tác lặp lại.

Problem statement không nên ghi sẵn tên công cụ hoặc giải pháp. Ví dụ, “cần triển khai Backstage” là một solution proposal; “developer không tìm được owner, runbook và dependency của service” mới là problem statement.

### 3.2. Capability layer

Xác định platform cần làm được gì, chưa cần quyết định sản phẩm:
- Discover service và owner.
- Bootstrap repository/service.
- Provision resource theo template.
- Expose self-service API.
- Enforce policy.
- Orchestrate deployment.
- Observe service health.
- Manage ownership/lifecycle.
- Measure developer experience.

Capability có thể được chia thành must-have, should-have, later và out-of-scope.

### 3.3. Architecture layer

Xác định các thành phần và tương tác:
- Developer portal/experience layer.
- Service catalog/metadata store.
- Template/scaffolding service.
- API gateway/self-service API.
- Workflow orchestration/control plane.
- IaC/provider adapters.
- Identity/policy/security services.
- CI/CD and deployment controllers.
- Observability and feedback loops.

Architecture layer mô tả responsibilities, boundaries, interfaces, trust zones và data flow. Có thể vẽ reference architecture mà chưa cam kết một product.

### 3.4. Product/tool layer

Đánh giá sản phẩm hoặc nhóm sản phẩm có thể đáp ứng capability và architecture:
- Open-source platform.
- Commercial SaaS/self-hosted product.
- Existing internal platform.
- Cloud-native managed service.
- Composable set of specialized tools.
- Custom implementation.

Ở lớp này mới so sánh vendor, ecosystem, license, support, roadmap, maturity, integration và TCO.

### 3.5. Implementation layer

Hướng dẫn cụ thể cho lựa chọn đã duyệt:
- Supported version và topology.
- Installation/deployment.
- Configuration schema.
- Integration credentials.
- API/plugin setup.
- Network, DNS, TLS và storage.
- Policy wiring.
- Test và rollout.
- Upgrade/backup/restore.

### 3.6. Operations layer

Runbook và operating guide mô tả:
- SLO, alert và dashboards.
- On-call/escalation.
- Backup/restore/DR.
- Capacity/cost.
- Upgrade/patch.
- Incident response.
- Access review.
- Lifecycle/deprecation.

### 3.7. Sơ đồ phân lớp

~~~mermaid
flowchart TD
    P["Problem and outcomes"] --> C["Required capabilities"]
    C --> A["Reference architecture and boundaries"]
    A --> S["Solution and product selection"]
    S --> D["Decision record and approval"]
    D --> I["Tool-specific implementation guides"]
    I --> O["Operations and runbooks"]
    O --> M["Measurements and feedback"]
    M --> P
~~~

Tài liệu lựa chọn giải pháp tập trung vào problem, capability, architecture options, alternatives và decision. Tài liệu công cụ đi sâu vào implementation/operations của từng thành phần.

## 4. Đặt câu hỏi trước khi chọn công cụ

### 4.1. Ai là người dùng và workflow nào cần cải thiện?

Liệt kê persona:
- Developer tạo service mới.
- Developer provision database hoặc workspace.
- Team maintainer quản lý component.
- SRE vận hành workload.
- Security engineer quản lý policy.
- Platform engineer duy trì control plane.
- Engineering manager theo dõi adoption/cost.

Với mỗi persona, mô tả trigger, input, steps, wait time, handoff, failure mode và outcome. Đừng lấy “portal đẹp” làm đại diện cho developer experience nếu workflow vẫn cần ticket hoặc thao tác thủ công.

### 4.2. Problem statement có đo được không?

Ví dụ:
- Hiện tại thời gian từ repository request đến service deployable là 3 ngày.
- 60% provisioning requests cần can thiệp thủ công.
- 25% service catalog entries thiếu owner hoặc runbook.
- Platform support dành 40% capacity xử lý routine requests.
- Production deployment có nhiều quy trình không nhất quán.

Các số liệu này chỉ minh họa. Baseline thật phải lấy từ telemetry, ticket, interview hoặc workflow observation.

### 4.3. Kết quả mong muốn

Outcome nên đo được:
- Giảm time-to-first-service.
- Tăng tỷ lệ self-service completion.
- Giảm manual handoff.
- Tăng catalog ownership coverage.
- Giảm provisioning failure/recovery time.
- Giảm policy drift.
- Tăng developer satisfaction.
- Giảm platform toil mà không tăng incident/security risk.

### 4.4. Constraints và non-goals

Ghi rõ:
- Cloud/provider và region được phép.
- Identity/SSO standards.
- Existing CI/CD and IaC.
- Data residency/classification.
- Regulatory/security requirements.
- Network restrictions.
- Skills/team capacity.
- Budget/licensing.
- Migration deadline.
- Availability/DR requirements.
- Existing contracts and platform dependencies.

Non-goals cũng quan trọng. Ví dụ MVP chỉ chuẩn hóa service creation và catalog discovery; chưa thay deployment controller hoặc chưa cung cấp multi-cloud abstraction.

## 5. Capability map trước product shortlist

### 5.1. Capability map ví dụ cho IDP

| Capability | User outcome | Requirement cần kiểm tra |
|---|---|---|
| Service discovery | Tìm service, owner, docs | Search, ownership, metadata freshness |
| Scaffolding | Tạo service theo chuẩn | Templates, parameters, repo integration |
| Provisioning | Cấp resource tự phục vụ | Workflow, provider support, idempotency |
| Deployment | Ship theo golden path | CI/CD integration, promotion, rollback |
| Policy | Guardrails nhất quán | RBAC/ABAC, policy-as-code, audit |
| Secrets | Workload truy cập credential an toàn | Identity, binding, rotation, access log |
| Observability | Hiểu health và troubleshoot | Logs, metrics, traces, SLO integration |
| Lifecycle | Transfer/decommission service | Ownership, inventory, cleanup |
| Measurement | Đo platform value | Adoption, lead time, success, satisfaction |

### 5.2. Capability maturity

Không phải capability nào cũng cần ngay từ ngày đầu:
- **Level 0 – Manual:** ticket, script rời rạc.
- **Level 1 – Repeatable:** quy trình có tài liệu và owner.
- **Level 2 – Self-service:** developer tự chạy workflow chuẩn.
- **Level 3 – Guarded automation:** policy, approval và audit tự động.
- **Level 4 – Measured optimization:** feedback, SLO, cost và adoption được tối ưu liên tục.

Maturity model là công cụ thảo luận, không phải thang điểm bắt buộc cho mọi tổ chức.

### 5.3. Phân loại requirement

- **Must-have:** thiếu thì phương án bị loại.
- **Should-have:** có giá trị lớn, nhưng có thể chấp nhận workaround có giới hạn.
- **Could-have:** hữu ích nếu chi phí hợp lý.
- **Out-of-scope:** không thuộc quyết định hiện tại.

Tránh gọi mọi mong muốn là must-have. Một danh sách không có ưu tiên sẽ khiến scorecard không phân biệt được trade-off.

### 5.4. Capability gap

Đánh dấu capability đã có trong hệ thống hiện tại, capability có thể mở rộng, capability cần sản phẩm mới và capability không cần xây. Việc reuse capability hiện hữu thường giảm chi phí và rủi ro migration.

## 6. Chọn giữa build, buy, adopt và compose

### 6.1. Build

Tự phát triển capability khi:
- Workflow hoặc domain differentiation thực sự đặc thù.
- Không có sản phẩm phù hợp với constraints trọng yếu.
- Tổ chức có năng lực duy trì lâu dài.
- Lợi ích kiểm soát/khác biệt vượt chi phí lifecycle.

Rủi ro là tự sở hữu security patching, upgrade, API compatibility, on-call, documentation và roadmap. Chi phí ban đầu thấp không có nghĩa TCO thấp.

### 6.2. Buy

Mua sản phẩm thương mại hoặc dịch vụ managed khi:
- Capability phổ biến và không tạo lợi thế riêng.
- Cần support, SLA, compliance evidence hoặc time-to-value.
- Tổ chức chấp nhận subscription và vendor dependency.
- Product đáp ứng integration và exit requirements.

Đánh giá licensing metric, user/seat/resource pricing, growth tiers, data export, support response, renewal, termination và price escalation.

### 6.3. Adopt

Adopt một dự án open-source hoặc giải pháp sẵn có:
- Kiểm tra maintainer/community activity.
- Release cadence và security response.
- License và dependency obligations.
- Compatibility với kiến trúc hiện tại.
- Enterprise support options.
- Upgrade/migration complexity.
- Operational burden của self-hosting.

Open source không đồng nghĩa miễn phí; chi phí vận hành và expertise vẫn tồn tại.

### 6.4. Compose

Kết hợp nhiều công cụ chuyên biệt khi mỗi capability đã có giải pháp tốt:
- Portal/catalog cho discovery.
- IaC engine cho provisioning.
- Workflow orchestrator cho multi-step process.
- CI/CD system cho build/release.
- Policy engine cho guardrails.
- Secrets platform cho credential lifecycle.
- Observability stack cho telemetry.

Compose linh hoạt nhưng tăng integration surface, ownership, data synchronization và incident boundaries. Cần xác định system of record và contract giữa các thành phần.

### 6.5. So sánh

| Cách tiếp cận | Time-to-value | Kiểm soát | TCO risk | Phù hợp |
|---|---|---|---|---|
| Build | Có thể chậm | Cao | Maintenance burden | Domain-specific capability |
| Buy | Thường nhanh | Theo product contract | License/vendor cost | Capability phổ biến cần support |
| Adopt | Phụ thuộc maturity | Cao nếu self-host | Upgrade/operations burden | Open ecosystem fit |
| Compose | Từng capability có thể nhanh | Phân tán | Integration/coordination cost | Toolchain hiện có đa dạng |

Không chọn theo nhãn “open source”, “enterprise” hoặc “all-in-one” một cách đơn lẻ. Chọn theo outcome, constraints, evidence và lifecycle responsibility.

## 7. Tạo shortlist sản phẩm đúng cấp độ

### 7.1. So sánh theo category trước

Nếu nhu cầu là service discovery, shortlist có thể gồm:
- Mở rộng catalog hiện tại.
- Dùng developer portal có catalog.
- Dùng internal service registry.
- Xây catalog domain-specific.

Nếu nhu cầu là resource provisioning:
- Mở rộng IaC workflow hiện tại.
- Dùng control plane/provider abstraction.
- Dùng provisioning product chuyên biệt.
- Xây orchestration layer có giới hạn.

Đây là các category/options, chưa phải khuyến nghị một vendor cụ thể.

### 7.2. Tránh so sánh sản phẩm không cùng vai trò

Một portal/catalog không tương đương provisioning engine. CI/CD tool không tự động thay thế policy engine. IaC tool không mặc định cung cấp developer experience hoặc service ownership registry. Workflow engine không mặc định là source of truth cho resource inventory.

Khi hai sản phẩm thuộc category khác nhau, hãy so sánh khả năng bổ sung trong kiến trúc thay vì xếp hạng trực tiếp như thể chúng thay thế nhau.

### 7.3. Capability fit matrix

| Capability | Option A | Option B | Existing system | Gap/Integration |
|---|---|---|---|---|
| Catalog | Native | Plugin | CMDB/repo | Sync owner/dependencies |
| Scaffolding | Template service | Portal plugin | Repo generator | Auth/repo permissions |
| Provisioning | Native workflow | IaC integration | Existing pipelines | State and idempotency |
| Deployment | Built-in | External controller | CI/CD | Promotion contract |
| Policy | Native | External policy engine | IAM controls | Decision enforcement |
| Observability | Built-in links | Telemetry integration | Existing stack | Context propagation |

Điền bằng evidence và version cụ thể. Không dùng “supported” chung chung nếu chưa biết giới hạn, edition hoặc plugin compatibility.
## 8. Xây dựng tiêu chí đánh giá và scorecard

### 8.1. Tiêu chí phải xuất phát từ requirement

Mỗi tiêu chí cần trả lời:
- Requirement nào đang được đánh giá?
- Tại sao nó quan trọng?
- Evidence nào chứng minh?
- Ngưỡng pass/fail là gì?
- Ai chịu trách nhiệm đánh giá?
- Có dependency hoặc assumption nào?

Ví dụ, “dễ dùng” quá mơ hồ. Có thể thay bằng “developer có thể tạo service từ template và nhận repository/pipeline trong dưới 15 phút mà không cần platform engineer can thiệp”. Ngưỡng cụ thể phải dựa trên baseline và mục tiêu của tổ chức.

### 8.2. Tiêu chí mẫu cho IDP

| Nhóm | Tiêu chí | Evidence cần thu |
|---|---|---|
| Developer experience | Workflow completion, UX, docs | Usability test, time-on-task |
| Capability fit | Catalog, template, provisioning, deployment | Feature test theo requirement |
| Architecture | Extensibility, API, boundaries | Architecture review, integration PoC |
| Security | Identity, RBAC, audit, secrets | Threat model, security test |
| Reliability | HA, backup, recovery, SLO | Failure test, vendor SLA |
| Integration | CI/CD, IaC, cloud, observability | End-to-end PoC |
| Operations | Upgrade, support, troubleshooting | Runbook review, ops exercise |
| Scale | Users, services, events, providers | Load/scale test |
| Governance | Policy, approval, data residency | Policy and compliance review |
| Economics | License, hosting, people, migration | TCO model |
| Ecosystem | Community, plugins, roadmap | Maintainer/vendor evidence |
| Exit/portability | Export, API, data migration | Exit scenario PoC |

### 8.3. Must-have gates trước weighted score

Một sản phẩm không đáp ứng security, data residency hoặc integration constraint bắt buộc không nên được “cứu” bằng điểm UX cao. Dùng gates:
- Must-have requirements pass.
- Legal/license approval.
- Security/privacy approval.
- Architecture compatibility.
- Minimum operational support.
- Budget ceiling.
- Exit/export feasibility ở mức chấp nhận được.

Chỉ chấm trọng số cho phương án vượt qua gates hoặc ghi rõ conditional approval.

### 8.4. Weighted score

Ví dụ công thức:

~~~text
Weighted score(option) =
  sum(weight_i * normalized_score(option, criterion_i))
  / sum(weight_i)
~~~

Có thể chấm mỗi tiêu chí từ 1 đến 5, trong đó:
- 1: không đáp ứng hoặc cần workaround lớn.
- 2: đáp ứng một phần, rủi ro cao.
- 3: đáp ứng requirement cơ bản.
- 4: đáp ứng tốt, evidence rõ.
- 5: đáp ứng vượt yêu cầu với evidence mạnh.

Điểm số là công cụ cấu trúc thảo luận, không phải phép đo khách quan tuyệt đối.

### 8.5. Ví dụ scorecard

Giả sử tổ chức đang chọn cách triển khai catalog capability. Trọng số và điểm dưới đây chỉ là minh họa:

| Tiêu chí | Weight | Option A | Option B | Existing system |
|---|---:|---:|---:|---:|
| Catalog fit | 20 | 5 | 4 | 3 |
| Integration | 20 | 4 | 3 | 5 |
| Operations | 15 | 3 | 4 | 5 |
| Security/governance | 15 | 4 | 4 | 3 |
| Developer experience | 15 | 4 | 5 | 3 |
| TCO | 10 | 3 | 4 | 5 |
| Exit/portability | 5 | 4 | 3 | 5 |

Điểm phải có evidence và confidence. Không chấm “5” chỉ vì vendor demo đẹp. Một phương án có điểm cao nhưng rủi ro nghiêm trọng hoặc assumption chưa xác minh vẫn cần điều kiện trước khi quyết định.

### 8.6. Sensitivity analysis

Thử thay đổi trọng số:
- Nếu security tăng từ 15% lên 25%, phương án nào đổi vị trí?
- Nếu integration cost cao gấp đôi, phương án nào còn hợp lý?
- Nếu số developer tăng gấp ba, license model có làm TCO đổi mạnh?
- Nếu organization phải self-host, operational burden thay đổi ra sao?

Nếu kết quả thay đổi mạnh khi chỉnh một trọng số nhỏ, quyết định nhạy với giả định. Cần thêm evidence hoặc ghi nhận decision risk.

### 8.7. Confidence không phải score

Bên cạnh score, ghi confidence:
- High: đã kiểm chứng bằng PoC hoặc reference có thể đối chiếu.
- Medium: tài liệu chính thức và stakeholder evidence nhất quán.
- Low: vendor claim, assumption hoặc demo chưa xác minh.

Phương án điểm cao nhưng confidence thấp cần PoC/validation trước khi commit.

## 9. Proof of concept để giảm bất định

### 9.1. PoC phải kiểm tra giả thuyết

PoC không phải bản cài thử để chứng minh công cụ có thể khởi động. Mỗi PoC cần:
- Hypothesis.
- Requirement/decision risk.
- Scenario.
- Test data/environment.
- Success criteria.
- Failure criteria.
- Timebox.
- Owner.
- Evidence.
- Decision consequence.

Ví dụ: “Workflow engine có thể provision database qua provider adapter, giữ operation idempotent khi response timeout và khôi phục sau worker restart”.

### 9.2. Chọn PoC theo risk

Ưu tiên kiểm tra:
- Integration với CI/CD và IaC hiện tại.
- Identity propagation và policy enforcement.
- Resource provisioning và cleanup.
- Failure/retry/idempotency.
- Scale và latency.
- Data export/portability.
- Upgrade/backup/restore.
- Developer workflow usability.

Không cần PoC mọi feature. Test những giả định có thể làm thay đổi quyết định.

### 9.3. PoC test matrix

| Scenario | Expected result | Evidence |
|---|---|---|
| Create service from template | Repo, pipeline và catalog entry đúng | Workflow trace |
| Provision resource | Resource đúng owner/scope | Provider inventory |
| Retry sau timeout | Không duplicate side effect | Operation/resource IDs |
| Unauthorized request | Deny và audit | Decision log |
| Provider unavailable | Retry bounded/recover | Attempt timeline |
| Worker restart | Resume từ durable state | State revision |
| Upgrade plugin/API | Contract vẫn tương thích | Regression suite |
| Export catalog data | Metadata dùng lại được | Export/import report |

### 9.4. PoC khác production pilot

PoC trả lời câu hỏi kỹ thuật trong phạm vi nhỏ. Pilot dùng workload thật có owner và support, kiểm tra usability, operating model, reliability và adoption trong điều kiện thực tế. Không coi PoC pass là production readiness.

### 9.5. Dừng PoC khi nào?

Dừng nếu:
- Must-have fail.
- Security boundary không thể đáp ứng.
- Integration cần rewrite lớn ngoài budget.
- TCO vượt ngưỡng.
- Critical assumption bị bác bỏ.
- PoC không có khả năng sinh evidence sau timebox.

Không kéo dài PoC vô hạn vì sunk cost hoặc vì đã đầu tư demo.

## 10. Architecture Decision Record (ADR)

### 10.1. Tại sao cần ADR?

ADR ghi lại decision và rationale để người khác hiểu:
- Context và problem.
- Decision drivers.
- Alternatives được xem xét.
- Decision đã chọn.
- Trade-offs và consequences.
- Assumptions/risks.
- Evidence.
- Owner và date.
- Review trigger.

Một ADR tốt giúp tránh tranh luận lại từ đầu khi team hoặc stakeholder thay đổi.

### 10.2. ADR template

~~~markdown
# ADR-012: Chọn cách cung cấp service catalog

- Status: Accepted
- Date: YYYY-MM-DD
- Decision owner: Platform Architecture Group

## Context
Developer cần tìm service, owner, dependencies và operational docs.
Catalog hiện tại phân tán trong repository và spreadsheet.

## Decision drivers
- Search và ownership metadata.
- Integration với repository và identity.
- Extensibility.
- Security and audit.
- Operating cost.

## Options considered
- Extend existing catalog.
- Adopt developer portal/catalog product.
- Build a focused internal catalog.

## Decision
[Option được chọn và phạm vi áp dụng]

## Evidence
[PoC report, scorecard, stakeholder feedback]

## Consequences
[Benefits, limitations, migration, ownership]

## Risks and assumptions
[Open risks và mitigation]

## Review trigger
[Điều kiện hoặc thời điểm đánh giá lại]
~~~

### 10.3. ADR không phải installation manual

ADR chỉ ghi quyết định và rationale. Hướng dẫn cài đặt, config và troubleshooting được liên kết tới tool-specific guides. Nếu ADR chứa hàng trăm dòng Helm values hoặc từng bước cài plugin, nội dung đã vượt khỏi mục đích của nó.

### 10.4. Decision status

Có thể dùng:
- Proposed: đang được thảo luận.
- Accepted: đã thông qua.
- Rejected: đã xem xét nhưng không chọn.
- Superseded: bị thay bởi decision khác.
- Deprecated: không còn khuyến nghị cho lựa chọn mới.

Status phải phản ánh trạng thái thực. Đừng xóa ADR cũ khi thay quyết định; giữ history và link tới ADR thay thế.

## 11. Total Cost of Ownership và lifecycle economics

### 11.1. TCO vượt xa license

TCO có thể gồm:
- Subscription/license.
- Compute, storage, network và managed services.
- Hosting/cluster capacity.
- Integration và customization.
- Migration và data conversion.
- Security review/compliance.
- Training/onboarding.
- Operations, on-call và incident.
- Upgrade/patch/compatibility.
- Support/vendor services.
- Exit/export và replacement.
- Opportunity cost của engineering capacity.

### 11.2. Cost model theo thời gian

Tách:
- One-time implementation cost.
- Recurring infrastructure/license.
- People cost.
- Variable cost theo developer/service/resource.
- Growth tiers và price escalation.
- Migration/exit cost.

Tính theo 3 năm hoặc khoảng phù hợp với contract/lifecycle. Dùng low/base/high scenario và nêu giả định.

### 11.3. Ví dụ TCO minh họa

| Cost category | Year 1 | Year 2 | Year 3 |
|---|---:|---:|---:|
| License/hosting | 100 | 120 | 145 |
| Integration/engineering | 180 | 60 | 50 |
| Operations/support | 70 | 85 | 95 |
| Migration/training | 50 | 15 | 15 |
| Exit reserve | 0 | 0 | 40 |
| **Total** | **400** | **280** | **345** |

Đơn vị giả định là nghìn USD. Đây là ví dụ số học, không phải báo giá hoặc estimate cho Rental App.

### 11.4. Cost per outcome

Nếu platform giảm thời gian onboarding hoặc manual provisioning, ước tính cost per service onboarded, cost per successful provision, cost per active developer hoặc cost per supported service. Chỉ số này hữu ích khi đi kèm quality, failure và support demand.

### 11.5. Hidden costs

- Plugin phải tự maintain.
- API changes gây integration break.
- Vendor support chỉ có ở tier đắt hơn.
- License metric tăng theo catalog entities, users hoặc executions.
- Self-hosting cần on-call và security patching.
- Data export khó hoặc format proprietary.
- Upgrade yêu cầu migration thủ công.
- Nhiều công cụ tạo thêm incident boundary.

Đưa hidden costs thành assumption/risk trong scorecard thay vì để tới sau khi ký hợp đồng.

## 12. Integration architecture và system of record

### 12.1. Xác định system of record

Với mỗi loại dữ liệu, chọn nguồn authoritative:
- Service ownership: team directory/catalog governance.
- Repository: source control system.
- Deployment state: deployment controller/CI/CD.
- Resource desired state: IaC/state store hoặc control plane.
- Actual resource state: provider inventory.
- Identity: identity provider.
- Policy: policy repository/engine.
- Cost: billing/FinOps source.

Portal có thể aggregate và present data nhưng không nhất thiết sở hữu toàn bộ state. Tránh hai hệ thống cùng cho phép sửa một field mà không có conflict/ownership rule.

### 12.2. Integration contract

Ghi:
- API/event/schema.
- Authentication và authorization.
- Data ownership.
- Sync direction.
- Freshness/consistency.
- Retry/idempotency.
- Rate limits.
- Version compatibility.
- Error handling.
- Observability/correlation.
- Decommission behavior.

### 12.3. Event-driven integration

Nếu catalog nhận event từ CI/CD hoặc provider:
- Xác định event owner và schema.
- Có version và stable identifier.
- Deduplicate và xử lý out-of-order.
- Có replay/reconciliation.
- Không biến event consumer thành source of truth ngoài ý muốn.
- Ghi rõ eventual consistency window.

### 12.4. Integration complexity là chi phí thực

Đánh giá số adapter, custom plugin, sync jobs, credentials, network paths, event contracts và owner teams cần thiết. Một sản phẩm có nhiều feature native nhưng không tích hợp được identity hoặc IaC hiện hữu có thể tạo chi phí cao hơn một giải pháp ít feature nhưng dùng được các contract sẵn có.

## 13. Security, privacy và compliance trong lựa chọn

### 13.1. Security gates

Đánh giá:
- Authentication federation và SSO.
- Authorization model và scoped permissions.
- Tenant/team isolation.
- Workload identity.
- Secrets management.
- Encryption at rest/in transit.
- Audit log integrity/retention.
- Vulnerability/patch process.
- Software supply chain/provenance.
- Backup/restore security.
- Data residency và data export.
- Admin access and support access.

### 13.2. Threat model theo boundary

Vẽ trust boundaries:
- Developer browser → portal.
- Portal → API/control plane.
- Control plane → provider adapters.
- CI identity → deployment controller.
- Workload → secret broker.
- Product/vendor control plane → customer data.
- Tenant/team boundaries.

Đánh giá privilege escalation, confused deputy, token leakage, cross-tenant access, supply-chain compromise và malicious/misconfigured plugin.

### 13.3. Compliance evidence

Nếu cần chứng minh compliance, yêu cầu evidence cụ thể:
- Audit capability.
- Access review.
- Data processing/location.
- Retention/deletion.
- Incident notification terms.
- Vendor assurance documents.
- Change management.
- Vulnerability disclosure and remediation.
- Backup/DR evidence.

Không chấp nhận checkbox “compliant” nếu không rõ phạm vi, edition, region và trách nhiệm shared controls.

### 13.4. Shared responsibility của vendor

Xác định vendor chịu trách nhiệm infrastructure, availability, patching và backup ở mức nào; customer chịu trách nhiệm configuration, identity, data, access, integrations và application behavior ra sao. Managed service không loại bỏ customer responsibility.

## 14. Portability, lock-in và exit strategy

### 14.1. Lock-in không chỉ nằm ở license

Lock-in có thể đến từ:
- Proprietary metadata schema.
- Workflow DSL.
- Plugin API.
- Resource state format.
- Vendor-specific identity model.
- Custom annotations và labels.
- Proprietary event format.
- SaaS-only data store.
- Contractual data export limits.
- Team skills chỉ dùng được với một tool.

### 14.2. Đánh giá khả năng thay thế theo boundary

Không nhất thiết thay toàn bộ IDP cùng lúc. Hãy xác định:
- Portal có thể đổi nhưng catalog data giữ nguyên?
- Workflow engine có thể thay nếu operation contract ổn định?
- Provider adapter có tách khỏi vendor control plane?
- Policy logic có được lưu trong source control?
- IaC state có thể export/recover?
- Service metadata có schema trung lập?
- CI/CD interface có contract rõ?

### 14.3. Exit test

Một exit scenario nên mô phỏng:
1. Export catalog/metadata.
2. Export policy/configuration.
3. Lưu repository, templates và workflow definitions.
4. Xác định resource state và ownership.
5. Chuyển secrets bằng rotation/rebinding an toàn.
6. Rebuild integration trên alternative.
7. Validate data completeness và behavior.
8. Decommission vendor resource.
9. Revoke credentials/access.
10. Xác minh không còn dependency ẩn.

### 14.4. Portability trade-off

## 15. Migration, rollout và decommission

### 15.1. Quyết định chọn giải pháp bao gồm đường chuyển đổi

Một lựa chọn tốt trên giấy có thể thất bại nếu không có migration path. Solution guide cần mô tả:
- Existing systems sẽ giữ lại, thay thế hay tích hợp.
- Migration scope và sequence.
- Data/metadata cần chuyển.
- Compatibility window.
- Parallel run hoặc dual-write nếu cần.
- Cutover criteria.
- Rollback/exit condition.
- Service/team owners.
- Operational support trong migration.

### 15.2. Incremental adoption

Với IDP, có thể triển khai theo capability:
1. Service catalog và ownership metadata.
2. Template/scaffolding.
3. Development workspace provisioning.
4. Standard CI/CD integration.
5. Policy enforcement và production promotion.
6. Observability/SLO integration.
7. Lifecycle, cost và decommission automation.

Thứ tự phụ thuộc pain point và dependency. Không nhất thiết thay toàn bộ toolchain trước khi developer nhận được giá trị.

### 15.3. Pilot và rollout gates

Pilot nên có domain/service owner tự nguyện, workload phù hợp và blast radius nhỏ, success/guardrail metrics, support coverage, rollback plan, feedback loop và exit criteria. Mở rộng khi workflow đạt reliability, support và security thresholds; không chỉ vì demo thành công.

### 15.4. Decommission legacy

Khi thay công cụ:
- Inventory integrations và consumers.
- Ngừng onboarding mới vào legacy.
- Chuyển dữ liệu và configuration.
- Reconcile state.
- Revoke credentials.
- Remove network access.
- Retire jobs/webhooks/plugins.
- Archive audit/evidence theo retention.
- Xác nhận cost/resource đã dừng.
- Cập nhật catalog, docs và ADR.

Không xóa legacy service trước khi xác minh không còn hidden dependency.

## 16. Taxonomy tài liệu cho chương trình IDP

### 16.1. Các loại tài liệu

| Loại tài liệu | Mục đích | Nội dung cốt lõi | Người sở hữu |
|---|---|---|---|
| Problem brief | Mô tả vấn đề | Persona, pain point, outcome, baseline | Product/engineering lead |
| Solution-selection guide | So sánh phương án | Requirements, capability, options, scorecard, recommendation | Solution/Platform architect |
| Reference architecture | Mô tả kiến trúc đích | Components, boundaries, flows, trust zones | Architecture owner |
| ADR | Ghi quyết định | Context, alternatives, decision, consequences | Decision owner |
| PoC report | Bằng chứng kỹ thuật | Hypothesis, test, result, limitation | PoC owner |
| Tool implementation guide | Hướng dẫn triển khai | Version, prerequisites, config, integration, validation | Tool/component owner |
| Integration guide | Kết nối hệ thống | API/event, identity, data flow, retries | Integration owner |
| Security guide | Cấu hình controls | Identity, policy, secrets, audit, threat mitigation | Security/platform owner |
| Operations runbook | Xử lý vận hành | SLO, alert, backup, restore, incident | Service owner |
| Migration/exit guide | Chuyển đổi hoặc rời công cụ | Export, mapping, cutover, rollback, decommission | Migration owner |

### 16.2. Một tài liệu có thể tham chiếu nhiều tài liệu khác

Solution-selection guide nên có link rõ tới ADR, PoC report, reference architecture và implementation guides. Link phải mô tả mục đích và version applicability; không chỉ đưa một danh sách URL không giải thích.

### 16.3. Document ownership

Mỗi tài liệu cần owner/team, audience, purpose, status, last reviewed, product/version/architecture applicability, source of truth, related ADR/guide và review trigger. Nếu không có owner, nội dung sẽ stale và không ai chịu trách nhiệm khi hướng dẫn sai.

### 16.4. Source of truth

Tránh copy cùng một cấu hình/version matrix ở nhiều nơi. Chọn nơi authoritative và link/derive từ đó. Nếu phải lặp lại để người đọc hiểu context, giữ phần summary ngắn và ghi rõ nguồn cập nhật.

## 17. Khi nào nội dung thuộc tool-specific implementation guide?

### 17.1. Dấu hiệu đã vượt khỏi solution-selection

Chuyển nội dung sang implementation guide khi phần đó chủ yếu trả lời:
- Cài phiên bản cụ thể ở đâu?
- Tạo namespace/service account nào?
- Helm chart hoặc Terraform module nào cần dùng?
- Environment variables/values cụ thể là gì?
- Cấu hình plugin hoặc provider adapter ra sao?
- Certificate, DNS, ingress và storage thiết lập thế nào?
- Chạy lệnh migration/upgrade nào?
- Troubleshoot lỗi cụ thể của sản phẩm ra sao?

### 17.2. Dấu hiệu vẫn thuộc solution-selection

Giữ nội dung trong solution guide nếu nó trả lời:
- Tại sao capability này cần thiết?
- Capability nên nằm ở boundary nào?
- Nên dùng existing platform hay sản phẩm mới?
- Hai kiến trúc khác nhau ở trade-off nào?
- Tiêu chí nào là must-have?
- Product có đáp ứng security/scale/operability không?
- Vì sao chọn option A thay vì B?
- Rủi ro và assumption nào cần được chấp nhận?
- Khi nào cần xem xét lại quyết định?

### 17.3. Một chủ đề có thể xuất hiện ở cả hai nơi với độ sâu khác nhau

Ví dụ identity integration:
- Solution guide: yêu cầu SSO, workload identity, scoped authorization, audit và trust boundary; so sánh cách đáp ứng của các options.
- Implementation guide: cấu hình OIDC issuer, client, audience, callback, group mapping, token refresh và test cases trên sản phẩm/version cụ thể.
- Operations runbook: xử lý certificate expiry, issuer outage, role sync lag và credential rotation.

Không cần loại bỏ hoàn toàn chủ đề chung khỏi implementation guide; cần tránh sao chép cùng một phần chi tiết và giữ đúng mục đích mỗi tài liệu.

### 17.4. Decision-to-implementation handoff

Khi solution được duyệt, tạo handoff package:
- Accepted ADR và scope.
- Selected product/component/version policy.
- Reference architecture.
- Capability-to-component mapping.
- Security and reliability requirements.
- Integration contracts.
- PoC evidence và known limitations.
- Rollout sequence.
- Open risks/assumptions.
- Owners cho từng implementation guide.
- Acceptance criteria.

Đây là điểm nối giữa architecture decision và engineering execution.

## 18. Traceability từ requirement tới vận hành

### 18.1. Traceability chain

Mỗi requirement quan trọng cần truy vết: Problem ID, user outcome, requirement/capability, architecture component, product/option, ADR decision, implementation guide, test/acceptance evidence, SLO/operational owner và KPI/outcome measurement.

### 18.2. Traceability matrix mẫu

| Requirement | Capability | Decision/ADR | Implementation guide | Evidence |
|---|---|---|---|---|
| Developer tìm service owner | Catalog discovery | ADR-012 | Catalog integration guide | Search/ownership test |
| Tạo workspace self-service | Provisioning | ADR-018 | Provisioning adapter guide | Provision/retry test |
| Production deploy có guardrail | Deployment policy | ADR-021 | Deployment policy guide | Deny/approval test |
| Workload đọc secret đúng scope | Secret binding | ADR-024 | Workload identity guide | Access boundary test |
| Theo dõi service reliability | Observability | ADR-027 | Telemetry integration guide | SLO/dashboard check |

ID và title chỉ minh họa. Tổ chức cần dùng identifiers nhất quán trong repository/knowledge base.

### 18.3. Kiểm tra coverage

Tìm requirement không có architecture component; component không có owner; product feature không trace tới requirement; ADR không có evidence; implementation guide không gắn version; production capability không có runbook/SLO; test không chứng minh must-have requirement; KPI không đo outcome đã nêu.

Traceability giúp phát hiện feature được thêm vì vendor có sẵn nhưng không giải quyết nhu cầu thực tế.

## 19. Review, versioning và decision governance

### 19.1. Review theo thay đổi có ý nghĩa

Solution guide cần review khi:
- Problem/outcome thay đổi.
- Requirement hoặc compliance constraint thay đổi.
- Product major version làm đổi capability/API.
- Vendor đổi pricing/support/roadmap.
- PoC hoặc production evidence bác bỏ assumption.
- Integration architecture thay đổi.
- Incident cho thấy một risk chưa được đánh giá.
- Contract/exit condition thay đổi.

Không cần sửa solution guide cho mỗi patch version nếu decision drivers không bị ảnh hưởng; cập nhật implementation guide tương ứng.

### 19.2. Versioning theo decision state

Lưu revision, status, decision date, owner và superseding ADR. Khi quyết định thay đổi, ghi điều gì thay đổi, evidence mới, alternatives mới, consequences/migration, services/teams bị ảnh hưởng và cách quyết định cũ được thay thế.

### 19.3. Review trigger có thể định lượng

Ví dụ:
- Active developer vượt ngưỡng license tier.
- Provisioning success xuống dưới target trong nhiều kỳ.
- Vendor support không còn đáp ứng severity.
- Product không hỗ trợ version/API bắt buộc.
- TCO vượt budget threshold.
- Security finding không thể khắc phục trong thời hạn.
- Exit/export test thất bại.
- Custom integration burden vượt ngưỡng bảo trì.

Threshold cần được tổ chức đặt dựa trên risk, không sao chép số mẫu.

### 19.4. Không để quyết định cũ trở thành luật bất biến

ADR là record của một quyết định trong context tại thời điểm đó. Khi context thay đổi, có thể cần supersede. Giữ rationale lịch sử để hiểu vì sao lựa chọn cũ hợp lý lúc đó.

## 20. Chất lượng nội dung và checklist biên tập

### 20.1. Checklist cho solution-selection guide

- [ ] Problem statement không gắn sẵn vendor.
- [ ] Persona và workflow có evidence.
- [ ] Outcomes có baseline/target.
- [ ] Requirements được ưu tiên.
- [ ] Constraints và non-goals được nêu.
- [ ] Capability map rõ.
- [ ] Architecture boundaries được giải thích.
- [ ] Alternatives đủ đa dạng và cùng scope.
- [ ] Must-have gates tách khỏi weighted scoring.
- [ ] Scorecard có evidence và confidence.
- [ ] Trade-offs, assumptions và risks rõ.
- [ ] TCO bao gồm people/operations/migration/exit.
- [ ] Security/compliance review có owner.
- [ ] PoC kiểm tra giả thuyết quan trọng.
- [ ] Recommendation có rationale.
- [ ] ADR/decision owner/review trigger được ghi.
- [ ] Migration/rollout/exit có phương án.
- [ ] Link tới implementation guides đúng component/version.
- [ ] Không biến tài liệu thành tutorial cài đặt.

### 20.2. Checklist cho tool-specific guide

- [ ] Nêu sản phẩm, version và support status.
- [ ] Nêu audience, scope và prerequisites.
- [ ] Nêu architecture/topology.
- [ ] Có installation/config steps tái tạo được.
- [ ] Có identity, secrets và network assumptions.
- [ ] Có sample config/manifests an toàn.
- [ ] Có test/validation và expected output.
- [ ] Có rollback/upgrade/backup/restore.
- [ ] Có troubleshooting và known limitations.
- [ ] Có owner, support và review date.
- [ ] Link tới ADR/solution decision.
- [ ] Không tự đưa ra quyết định kiến trúc trái ADR.

### 20.3. Checklist link và version applicability

Mỗi link phải cho biết:
- Tài liệu đích trả lời câu hỏi gì?
- Applies to product/version nào?
- Đang proposed hay accepted?
- Owner nào duy trì?
- Có superseded guide không?

Nếu product version thay đổi, xác định guide nào cần cập nhật và solution decision có bị ảnh hưởng hay không.
## 21. Anti-pattern khi chọn giải pháp và viết tài liệu

| Anti-pattern | Hậu quả | Cách khắc phục |
|---|---|---|
| Tài liệu lựa chọn bắt đầu bằng lệnh cài đặt | Chưa giải thích vì sao chọn | Problem/capability/options trước |
| Chọn vendor rồi mới viết requirement | Confirmation bias | Problem statement độc lập |
| So sánh sản phẩm khác category | Scorecard vô nghĩa | So sánh cùng layer hoặc theo integration |
| Chấm điểm không có evidence | False precision | Confidence và PoC |
| Tất cả requirement đều must-have | Không có trade-off | Prioritize must/should/could |
| Bỏ qua existing tools | Tăng chi phí và fragmentation | Inventory capability hiện hữu |
| Chỉ tính license | TCO thiếu | People, ops, integration, exit |
| PoC thành production project | Sunk cost và scope creep | Timebox và stop criteria |
| ADR ghi mỗi kết quả | Không có rationale | Context/options/consequences |
| Guide chứa config của nhiều version | Copy sai cấu hình | Version-specific guide |
| Sao chép tutorial vào nhiều file | Nội dung stale không đồng bộ | Link và source of truth |
| Không có owner/review date | Tài liệu lỗi thời | Document lifecycle |
| Không có exit strategy | Lock-in không được quản trị | Exit test và portability |
| Quyết định không được review | Giải pháp lỗi thời | Trigger và evidence review |

### 21.1. Dấu hiệu solution selection đã sai hướng

- Người đọc hỏi “tại sao dùng công cụ này?” nhưng chỉ thấy installation steps.
- Scorecard không liên kết requirement.
- PoC chỉ chứng minh happy path.
- TCO không tính vận hành.
- Không ai chịu trách nhiệm ADR.
- Không có criteria để đánh giá lại.
- Tool-specific guide trở thành nơi chứa architecture decisions không được phê duyệt.

## 22. KPI đánh giá chất lượng quyết định và tài liệu

| KPI | Định nghĩa gợi ý | Ý nghĩa |
|---|---|---|
| **Requirement traceability coverage** | Must-have requirements có decision/component/test evidence / tổng must-have | Decision completeness |
| **Decision lead time** | Từ problem brief được chấp nhận tới decision | Decision speed |
| **PoC hypothesis pass rate** | Hypotheses có evidence đạt / hypotheses được test | Evidence quality |
| **Decision reversal rate** | Decisions bị supersede do assumption/evidence sai trong kỳ | Decision quality signal |
| **Implementation rework due to unclear decision** | Work rework do thiếu rationale/scope | Handoff quality |
| **Guide freshness** | Guides còn đúng version/owner/review window / guides trong scope | Documentation health |
| **Broken reference rate** | Links/ADR references không resolve / references được kiểm tra | Knowledge integrity |
| **TCO forecast variance** | Actual lifecycle cost so với estimate | Economic model quality |
| **PoC-to-production conversion** | PoC được chọn và pilot/production / PoC completed | Validation relevance |
| **Must-have gate coverage** | Critical constraints có evidence pass/fail / critical constraints | Risk control |
| **Exit test coverage** | Critical data/config/resources có exit procedure được test / critical items | Portability readiness |
| **Duplicate content rate** | Nội dung hướng dẫn trùng lặp cần maintain / total guide content | Documentation maintainability |

Không tối ưu decision reversal rate bằng cách tránh thay đổi. Một quyết định được thay khi evidence mới xuất hiện có thể là dấu hiệu governance tốt. Đọc KPI cùng context, risk và learning.

## 23. Lộ trình xây dựng solution-selection practice

1. **Chuẩn hóa problem brief:** outcome, persona, baseline, constraints và non-goals.
2. **Lập capability map:** tách requirement khỏi product feature.
3. **Inventory hiện trạng:** toolchain, integrations, ownership và contracts.
4. **Xác định options:** build/buy/adopt/compose ở cùng scope.
5. **Đặt gates và criteria:** must-have, weights, evidence và confidence.
6. **Thực hiện PoC có timebox:** kiểm tra rủi ro quan trọng.
7. **Review architecture/security/operations:** xác nhận boundary và responsibility.
8. **Tính TCO/lifecycle:** include people, migration và exit.
9. **Ghi ADR:** decision, alternatives, consequences và trigger.
10. **Tạo handoff package:** reference architecture và implementation ownership.
11. **Viết tool-specific guides:** theo product/version đã duyệt.
12. **Pilot và đo outcome:** reliability, adoption, cost và developer feedback.
13. **Review định kỳ/theo trigger:** supersede decision khi context đổi.

### 23.1. MVP cho một capability

Bắt đầu với một capability như service catalog:
- Problem brief một trang.
- 5–8 requirements có ưu tiên.
- Inventory giải pháp hiện tại.
- 2–3 architecture/product options cùng scope.
- Must-have gates.
- Weighted scorecard có evidence.
- PoC cho identity, metadata sync và search.
- ADR có rationale và review trigger.
- Một reference architecture.
- Một implementation guide cho lựa chọn được duyệt.
- Một operational owner và review date.

MVP tốt phải giúp stakeholder đưa ra quyết định và giúp engineer bắt đầu triển khai mà không phải đoán rationale.

## 24. Bài tập tình huống: chọn cách xây dựng service catalog cho IDP

**Bối cảnh:** Rental App có nhiều đội phát triển và đang chuẩn hóa Internal Developer Platform. Developer cần tìm service, owner, repository, dependency, runbook và deployment status. Metadata hiện nằm trong repository, spreadsheet và một số hệ thống nội bộ. Tổ chức có SSO, CI/CD và observability hiện hữu. Một số đội muốn adopt developer portal có catalog; nhóm khác muốn mở rộng CMDB hiện tại; nhóm khác đề xuất tự xây service registry.

Hiện trạng:
- Catalog không có source of truth thống nhất.
- Owner metadata thiếu và stale.
- Team phải tự duy trì link dashboard/runbook.
- Identity/group mapping không nhất quán.
- CI/CD và repository không đồng bộ component metadata.
- Có nhu cầu plugin/custom entity cho domain đặc thù.
- Chưa xác định ai vận hành catalog và review data quality.
- Chưa có exit plan nếu đổi sản phẩm.
- Một proposal đã có tutorial cài portal nhưng chưa có decision record.

### Yêu cầu thực hành

1. **Problem statement:** viết problem không nhắc tên vendor.
2. **Personas/workflows:** xác định developer, service owner, SRE và platform engineer cần tra cứu gì.
3. **Outcomes:** chọn baseline/target cho ownership coverage, search success và metadata freshness.
4. **Capability map:** liệt kê catalog, ownership, discovery, integrations, lifecycle và audit.
5. **Options:** so sánh extend CMDB, adopt portal/catalog product và build focused registry.
6. **Must-have gates:** SSO, access control, API/export, metadata ownership và support.
7. **Scorecard:** đặt weights cho capability fit, integration, operations, security, DX, TCO và exit.
8. **PoC:** kiểm tra sync repository, team directory, CI/CD status và observability links.
9. **Architecture:** xác định system of record cho owner, repo, deployment và docs.
10. **Security:** test tenant/team visibility, admin role và audit.
11. **TCO:** tính hosting/license, integration, maintenance, migration và exit.
12. **ADR:** ghi option được chọn, alternatives, rationale, limitations và review trigger.
13. **Handoff:** xác định implementation guides cần tạo cho sản phẩm/version.
14. **Pilot:** onboard một domain và đo adoption/data quality.
15. **Exit:** mô phỏng export metadata và chuyển sang catalog khác.

### Gợi ý hướng giải

Problem statement nên tập trung vào việc developer không thể tìm được service ownership và operational context đáng tin cậy. Capability map cần tách discovery, metadata ownership, integration, lifecycle và governance. Không coi portal/catalog là nguồn dữ liệu authoritative cho mọi thuộc tính; xác định owner và source of truth cho team, repository, deployment và runtime.

Shortlist ba options cùng category và kiểm tra must-have trước khi score. PoC cần thử identity, group mapping, sync, stale data, plugin/API và export. Nếu product được chọn chỉ là portal, provisioning và deployment vẫn có thể nằm trong hệ thống hiện hữu; architecture cần thể hiện boundary đó.

ADR ghi rationale và known limitations. Sau khi quyết định được duyệt, implementation guide mới mô tả version, deployment topology, plugin/config, identity integration, validation và upgrade. Pilot với một domain, có service owners và feedback. Đánh giá exit bằng dữ liệu export có thể import lại và giữ được ownership relationships.

### Tiêu chí đánh giá

| Tiêu chí | Bài làm đạt khi |
|---|---|
| Problem | Không khóa vào một vendor trước khi phân tích |
| Capability | Tách discovery/ownership/integration/lifecycle |
| Options | So sánh alternatives cùng scope |
| Evidence | PoC kiểm tra các assumption quan trọng |
| Architecture | Source of truth và boundaries rõ |
| Security | Identity, authorization, audit có test |
| Economics | Có lifecycle TCO và exit cost |
| Decision | ADR có rationale và consequences |
| Handoff | Implementation guides được phân công rõ |
| Outcome | Pilot có baseline và success metrics |

## 25. Câu hỏi tự kiểm tra

1. Solution-selection guide trả lời câu hỏi gì?
2. Tool-specific implementation guide trả lời câu hỏi gì?
3. Vì sao không nên mở đầu solution guide bằng lệnh cài đặt?
4. Problem statement khác solution proposal như thế nào?
5. Problem, capability, architecture, product, implementation và operations layers khác nhau ra sao?
6. Vì sao capability map nên được xây trước product shortlist?
7. Must-have gate khác weighted score như thế nào?
8. Build, buy, adopt và compose có trade-off gì?
9. Vì sao sản phẩm cùng category dễ so sánh hơn?
10. Scorecard cần evidence và confidence ra sao?
11. Sensitivity analysis giúp phát hiện điều gì?
12. PoC nên kiểm tra hypothesis nào trước?
13. PoC khác production pilot như thế nào?
14. ADR cần ghi context, alternatives và consequences ra sao?
15. Vì sao ADR không nên chứa installation manual?
16. TCO cần tính những chi phí nào ngoài license?
17. System of record cần được xác định như thế nào?
18. Integration contract cần nêu những thuộc tính nào?
19. Security/compliance gates cần evidence gì?
20. Lock-in có thể nằm ở schema, workflow và operating model ra sao?
21. Exit test nên kiểm chứng điều gì?
22. Khi nào nội dung cần chuyển sang tool-specific guide?
23. Làm sao tránh duplicate content và broken references?
24. Traceability matrix giúp tìm requirement gap như thế nào?
25. Những trigger nào khiến ADR cần được review hoặc supersede?

## Thuật ngữ tham khảo

| Thuật ngữ | Nghĩa |
|---|---|
| **Solution selection** | Quy trình đánh giá và chọn phương án giải quyết một problem |
| **Implementation guide** | Tài liệu triển khai/configure một sản phẩm hoặc thành phần cụ thể |
| **Problem statement** | Mô tả vấn đề và người bị ảnh hưởng |
| **Capability map** | Bản đồ khả năng hệ thống cần cung cấp |
| **Reference architecture** | Kiến trúc tham chiếu mô tả components và boundaries |
| **Build vs buy** | So sánh tự phát triển với mua/thuê giải pháp |
| **Adopt** | Sử dụng một giải pháp sẵn có, thường là open source hoặc internal |
| **Compose** | Kết hợp nhiều công cụ thành một giải pháp |
| **Scorecard** | Bảng tiêu chí và điểm đánh giá alternatives |
| **Must-have gate** | Điều kiện bắt buộc để một option được xem xét tiếp |
| **PoC** | Proof of concept, thử nghiệm giả thuyết kỹ thuật |
| **Pilot** | Thử nghiệm giải pháp với người dùng/workload thật trong phạm vi giới hạn |
| **ADR** | Architecture Decision Record, hồ sơ quyết định kiến trúc |
| **TCO** | Total Cost of Ownership, tổng chi phí sở hữu theo lifecycle |
| **System of record** | Nguồn dữ liệu authoritative cho một loại thông tin |
| **Vendor lock-in** | Phụ thuộc vào sản phẩm/nhà cung cấp khiến thay thế khó hoặc tốn kém |
| **Portability** | Khả năng di chuyển dữ liệu/cấu hình/workload sang môi trường khác |
| **Exit strategy** | Kế hoạch rời sản phẩm và chuyển sang phương án khác |
| **Traceability** | Khả năng truy vết từ requirement tới decision, implementation và evidence |
| **Decision driver** | Tiêu chí có ảnh hưởng chính tới quyết định |
| **Review trigger** | Điều kiện khiến quyết định cần được đánh giá lại |
| **Deprecation** | Thông báo ngừng khuyến nghị hoặc hỗ trợ một phiên bản/capability |
| **Handoff package** | Bộ thông tin chuyển từ quyết định sang đội triển khai |
| **Documentation taxonomy** | Cách phân loại và tổ chức các loại tài liệu |

## Kết luận

**Xác định ranh giới với hướng dẫn triển khai chuyên sâu từng công cụ** giúp IDP ra quyết định dựa trên problem, capability, architecture, evidence và lifecycle. Solution-selection guide giải thích vì sao một phương án phù hợp, những alternatives đã cân nhắc và trade-off được chấp nhận. Tool-specific implementation guide hướng dẫn engineer triển khai, tích hợp, kiểm thử và vận hành sản phẩm/version đã được duyệt.

Hai loại tài liệu cần liên kết bằng ADR, reference architecture, PoC evidence và traceability matrix. Khi requirement hoặc architecture thay đổi, review decision; khi product version hoặc configuration thay đổi, cập nhật implementation guide. Với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, ranh giới rõ giúp tránh chọn công cụ theo tutorial, giảm nội dung trùng lặp, làm rõ ownership và bảo đảm developer có cả rationale để hiểu lựa chọn lẫn hướng dẫn cụ thể để triển khai đúng.






