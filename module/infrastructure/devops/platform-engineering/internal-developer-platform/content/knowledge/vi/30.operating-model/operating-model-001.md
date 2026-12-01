# Phân định trách nhiệm giữa nhóm nền tảng, nhóm hạ tầng và nhóm ứng dụng

> **Chương:** Tổ chức vận hành  
> **Ngữ cảnh module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — thiết kế Internal Developer Platform như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn; kết hợp service catalog, template, self-service API, guardrails, vận hành nền tảng và đo trải nghiệm nhà phát triển.  
> **Trọng tâm:** Xác định quyền quyết định, trách nhiệm thực thi, ranh giới dịch vụ và cơ chế phối hợp giữa platform team, infrastructure team và application team trong toàn bộ vòng đời sản phẩm, hạ tầng và workload.  
> **Quy ước:** Tên team, SLA/SLO, RACI, cấu trúc tổ chức và ví dụ trong bài là mô hình tham khảo. Mỗi tổ chức cần điều chỉnh theo quy mô, năng lực, quy định và hợp đồng vận hành thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vai trò của **platform team**, **infrastructure team** và **application team** trong một Internal Developer Platform.
2. Giải thích sự khác nhau giữa platform engineering, infrastructure engineering, application/service ownership và operations.
3. Xác định ai chịu trách nhiệm cuối cùng, ai thực thi, ai tư vấn và ai cần được thông báo cho từng loại quyết định.
4. Thiết kế service ownership model, RACI/decision matrix và responsibility boundaries có thể kiểm chứng.
5. Phân định trách nhiệm cho service catalog, templates, self-service APIs, cloud accounts, clusters, networks, databases, secrets và deployments.
6. Xây dựng paved roads/golden paths để developer tự phục vụ trong guardrails đã được thống nhất.
7. Thiết lập service contract, support tier, SLO, OLA, escalation và handoff giữa các nhóm.
8. Tổ chức incident response, change management, capacity planning, security, vulnerability remediation và disaster recovery theo trách nhiệm rõ ràng.
9. Tránh những khoảng trống và chồng lấn ownership khiến công việc bị đẩy qua lại.
10. Chọn mô hình tổ chức phù hợp: centralized platform, federated/platform-as-product, embedded enablement hoặc hybrid.
11. Thiết kế governance để platform không trở thành ticket queue và infrastructure không trở thành bottleneck.
12. Đo developer experience, platform adoption, reliability, operational toil, ownership coverage và hiệu quả phối hợp.
13. Áp dụng mô hình vào case study có nhiều team, shared services và production workload.
14. Lập checklist để khởi tạo hoặc cải thiện operating model cho IDP.

## 1. Vì sao phải phân định trách nhiệm?

Một developer tạo service qua portal. Template sinh repository, pipeline và deployment. Self-service API cấp database, secret và network binding. Ứng dụng được triển khai thành công. Nhưng khi production có sự cố, các câu hỏi bắt đầu xuất hiện:

- Platform team có chịu trách nhiệm sửa lỗi code của ứng dụng không?
- Infrastructure team có chịu trách nhiệm khôi phục database mà app team tạo không?
- App team có phải tự vá Kubernetes node hay managed database engine không?
- Ai xử lý certificate hết hạn?
- Ai quyết định quota, budget và capacity?
- Ai chịu trách nhiệm khi template tạo ra cấu hình bảo mật sai?
- Ai trực on-call cho service catalog hoặc provisioning API?
- Ai thông báo khi provider thay đổi API hoặc ngừng hỗ trợ một version?
- Ai xác nhận backup có thể restore và dữ liệu nghiệp vụ đúng?
- Ai có quyền approve production deployment hoặc emergency change?

Nếu không có operating model rõ, tổ chức thường gặp ba vấn đề:

1. **Ownership gap:** một nhiệm vụ quan trọng không có owner.
2. **Ownership overlap:** nhiều team cùng nghĩ team khác chịu trách nhiệm.
3. **Coordination bottleneck:** mọi thay đổi đều phải xin một team trung tâm, kể cả việc developer có thể tự thực hiện an toàn.

Operating model xác định cách tổ chức biến năng lực kỹ thuật thành dịch vụ có người sở hữu, có giao diện, có tiêu chuẩn và có cơ chế hỗ trợ.

### 1.1. Trách nhiệm không chỉ là danh sách công việc

Một responsibility boundary cần trả lời:

- Ai **accountable** cho kết quả?
- Ai có quyền **decide**?
- Ai **implements/operates**?
- Ai cung cấp dữ liệu hoặc chuyên môn?
- Ai nhận thông báo?
- Khi lỗi vượt ranh giới, ai điều phối?
- Bằng chứng nào xác nhận công việc đã hoàn tất?

Ví dụ, platform team có thể sở hữu workflow tạo database, infrastructure team vận hành managed database control plane, còn application team sở hữu schema và dữ liệu nghiệp vụ. Ba team cùng tham gia nhưng chịu trách nhiệm cho ba lớp khác nhau.

### 1.2. Một IDP là sản phẩm nội bộ có khách hàng

Platform team có developer và product teams làm khách hàng. Vì vậy platform team cần:
- Hiểu nhu cầu và friction trong developer journey.
- Công bố capabilities, support model và roadmap.
- Cung cấp self-service workflow có tài liệu.
- Đo adoption, lead time và satisfaction.
- Duy trì backward compatibility và deprecation policy.
- Hỗ trợ migration, onboarding và incident.
- Quản lý chi phí vận hành của chính platform.

Infrastructure team cung cấp những capabilities nền tảng để platform và application hoạt động. Application team chịu trách nhiệm về service behavior và business outcomes. Operating model phải kết nối ba nhóm như một chuỗi dịch vụ, không phải ba silo.

## 2. Ba nhóm và ba phạm vi trách nhiệm cốt lõi

### 2.1. Platform team: sở hữu trải nghiệm và năng lực developer platform

Platform team xây dựng và vận hành Internal Developer Platform như một sản phẩm nội bộ.

Phạm vi thường gồm:
- Developer portal và service catalog.
- Software templates và golden paths.
- Self-service APIs/workflows.
- Provisioning orchestration và resource abstractions.
- Developer identity/bindings integration.
- Policy guardrails và policy feedback.
- Documentation, onboarding và migration paths.
- Platform observability, SLO và support.
- Product discovery, roadmap và developer experience.
- Platform lifecycle/versioning và integration contracts.

Platform team quyết định cách developer tương tác với capabilities, cách các workflow được chuẩn hóa và những guardrails nào được thể hiện trong product experience. Platform team không mặc nhiên sở hữu mọi workload hoặc mọi hạ tầng mà portal có thể tạo ra.

### 2.2. Infrastructure team: sở hữu nền tảng hạ tầng và các shared capabilities

Infrastructure team xây dựng và vận hành hạ tầng nền tảng dùng chung.

Phạm vi có thể gồm:
- Cloud accounts/projects/subscriptions và landing zones.
- Network, routing, DNS, firewall, private connectivity.
- Kubernetes clusters, compute, storage và foundational runtime.
- Identity federation, IAM primitives và key management.
- Base images, node pools, patching và host lifecycle.
- Shared database/broker/cache/storage platforms nếu được giao.
- Infrastructure monitoring, capacity và resilience.
- Provider contracts, quotas và foundational cost controls.
- Backup/DR của các lớp hạ tầng mà team sở hữu.
- Infrastructure standards, automation và IaC modules.

Infrastructure team chịu trách nhiệm reliability và security của những components trong ownership boundary. Team có thể cung cấp managed capabilities cho platform team, nhưng không tự động nhận trách nhiệm với code, schema hoặc business data của mọi application.

### 2.3. Application team: sở hữu service và business outcomes

Application team sở hữu ứng dụng mà họ phát triển và vận hành.

Phạm vi thường gồm:
- Source code, API và business logic.
- Service architecture và dependency choices.
- Application configuration và feature flags.
- Schema, data model, migrations và data correctness.
- Application-level authentication/authorization behavior.
- Unit, integration, contract và end-to-end tests.
- Runtime configuration trong phạm vi được giao.
- Service dashboards, alerts và SLO.
- Release, deployment readiness và rollback strategy.
- Incident triage, remediation và customer communication.
- Dependency/library updates và vulnerability fixes.
- Business continuity và data recovery validation.

Application team sử dụng platform và infrastructure capabilities theo contract. Họ không cần tự vận hành mọi lớp hạ tầng, nhưng vẫn phải hiểu behavior, limits và failure modes của dependency mà service dùng.

### 2.4. So sánh nhanh

| Dimension | Platform team | Infrastructure team | Application team |
| --- | --- | --- | --- |
| Primary customer | Developers/product teams | Platform và application consumers | End users/business |
| Product | Developer platform capabilities | Foundational infrastructure services | Business application |
| Main outcome | Developer flow, safe self-service | Reliable, secure, scalable infrastructure | Correct business behavior |
| Typical artifacts | Portal, catalog, templates, APIs | Accounts, clusters, network, IaC modules | Code, schemas, service configs |
| Main SLO | Platform workflow availability/latency | Infrastructure service availability/capacity | Application SLO/user journey |
| Main on-call | Portal/provisioning/control plane | Infrastructure services | Application/service behavior |
| Decision scope | Platform UX/contracts/guardrails | Infrastructure standards and operations | App design/release/data behavior |
| Typical customer signal | Developer feedback and adoption | Capacity, reliability and support demand | User/customer outcomes |

Đây là phân định điển hình. Một tổ chức nhỏ có thể gộp platform và infrastructure; một tổ chức lớn có thể tách database operations, network, security platform, runtime và developer experience thành các nhóm chuyên trách.

## 3. Phân biệt platform engineering, infrastructure engineering và DevOps

Các thuật ngữ thường bị dùng thay thế nhau, nhưng mô tả những góc nhìn khác nhau.

| Khái niệm | Trọng tâm | Câu hỏi chính |
| --- | --- | --- |
| Infrastructure engineering | Nền tảng compute/network/storage/identity | Hạ tầng có an toàn, bền vững và đủ capacity? |
| Platform engineering | Năng lực self-service và developer workflows | Developer có thể hoàn thành công việc qua paved road? |
| Application engineering | Phần mềm và business behavior | Service có đáp ứng yêu cầu người dùng? |
| DevOps | Cách phối hợp delivery và operations | Team có feedback nhanh và chịu trách nhiệm xuyên vòng đời? |
| SRE | Reliability engineering và service operations | SLO, risk, toil và incident được quản lý ra sao? |
| Security engineering | Security controls và assurance | Rủi ro được ngăn chặn/phát hiện/khắc phục thế nào? |

### 3.1. Platform không chỉ là một Kubernetes cluster

Kubernetes có thể là một phần infrastructure hoặc một runtime platform. Nhưng IDP bao gồm cả:
- Catalog và discoverability.
- Templates và bootstrap.
- Service lifecycle.
- Provisioning APIs.
- Identity/binding.
- Policy feedback.
- Documentation và support.
- Developer analytics.

Nếu platform team chỉ cấp cluster mà developer vẫn phải tự tìm tài liệu, tự tạo pipeline, tự xin quyền và tự ghép dịch vụ, platform experience còn nhiều bước thủ công.

### 3.2. Infrastructure không chỉ là ticket fulfillment

Infrastructure team cần productize các năng lực của mình:
- Cung cấp service catalog cho network/database/compute.
- Có SLO và support contract.
- Tự động hóa provisioning và patching.
- Có capacity forecast.
- Có version/deprecation policy.
- Có incident communication.
- Có API hoặc workflow cho platform tích hợp.

Infrastructure team vận hành dịch vụ nền tảng; platform team tích hợp và trình bày những dịch vụ đó thành trải nghiệm self-service.

### 3.3. DevOps không có nghĩa mọi team làm mọi việc

DevOps thúc đẩy ownership xuyên development và operations, feedback loop và automation. Điều đó không loại bỏ chuyên môn hoặc ranh giới trách nhiệm. Application team có thể sở hữu service SLO trong khi infrastructure team sở hữu cluster SLO và platform team sở hữu provisioning SLO.

Các SLO phải liên kết để developer thấy trải nghiệm end-to-end và team biết phần nào nằm trong quyền kiểm soát của mình.

## 4. Responsibility boundaries theo các lớp của IDP

Một cách phân định hữu ích là nhìn theo layer và service boundary.

~~~mermaid
flowchart TB
    DEV["Developer / Product team"]
    APP["Application team<br/>Service code, data, API, SLO"]
    IDP["Platform team<br/>Portal, catalog, templates, workflows, guardrails"]
    INF["Infrastructure team<br/>Cloud, network, clusters, storage, identity"]
    EXT["Provider / external services"]
    DEV --> APP
    APP --> IDP
    IDP --> INF
    INF --> EXT
~~~

Developer tương tác với application team và platform experience. Platform team điều phối provisioning và policy. Infrastructure team cung cấp những nền tảng mà workflow sử dụng. Provider có thể vận hành một phần backend theo contract.

### 4.1. Application layer

Application team sở hữu:
- Code và runtime behavior.
- API contract.
- Data schema và business validation.
- App-level secrets/configuration use.
- Release readiness.
- Application SLO và user-facing incidents.

Platform team cung cấp:
- Template, CI/CD integration và deployment workflow.
- Standard health check/telemetry patterns.
- Policy validation.
- Service catalog metadata.

Infrastructure team cung cấp:
- Runtime capacity và network primitives.
- Cluster/node availability.
- Base platform patching và foundational observability.

### 4.2. Platform/control plane layer

Platform team sở hữu:
- Portal/API availability.
- Catalog metadata contract.
- Workflow state machine.
- Provisioning orchestration.
- Template lifecycle.
- Policy UX và developer-facing error messages.
- Audit correlation và operation status.

Infrastructure team sở hữu:
- Underlying control plane dependencies được giao.
- Cluster/network/identity availability.
- Provider quota/capacity interfaces.
- Shared infrastructure API/automation.

Application team:
- Khai báo yêu cầu workload.
- Cung cấp owner, criticality, data class và configuration đúng.
- Xác nhận application-specific constraints.
- Xử lý lỗi trong app config hoặc code.

### 4.3. Infrastructure/data layer

Infrastructure team có thể sở hữu backend database cluster, object storage account, network và key service. Platform team sở hữu self-service abstraction và integration. Application team sở hữu data semantics, schema, access pattern và recovery validation của business data.

Ví dụ:
- Infrastructure team vá engine hoặc cluster theo contract.
- Platform team cung cấp database offering, provisioning API và binding.
- Application team quản lý migration của bảng orders và xác nhận dữ liệu sau restore.

### 4.4. Một nhiệm vụ phải có một accountable owner

Nhiều team có thể cùng tham gia, nhưng mỗi quyết định quan trọng cần một accountable owner. Nếu cả ba nhóm cùng “chịu trách nhiệm chung” mà không có quyền quyết định cuối cùng, sự cố dễ bị trì hoãn.

## 5. Decision rights: ai có quyền quyết định điều gì?

RACI hữu ích nhưng chưa đủ. Operating model phải nêu rõ quyền quyết định và ranh giới authority.

### 5.1. Decision domains

| Domain | Default decision owner | Input cần có |
| --- | --- | --- |
| Portal UX và developer journey | Platform product owner | Developer research, app teams |
| Service catalog schema | Platform service owner | Infrastructure providers, app consumers |
| Template defaults | Platform team | App architecture/security |
| Golden path lifecycle | Platform product owner | Application teams, security |
| Cloud landing zone | Infrastructure/cloud owner | Security, platform |
| Network architecture | Network owner | Platform/app architecture |
| Cluster lifecycle | Runtime/infrastructure owner | Platform, workload owners |
| Database engine offering | Data infrastructure owner | Platform, data/app owners |
| Application schema | Application/data owner | DBA/platform guidance |
| Application release | Application owner | Change/reliability policy |
| Platform release | Platform owner | Infrastructure dependencies |
| Infrastructure maintenance | Infrastructure owner | Impacted consumers |
| Security baseline | Security authority | Platform, infrastructure, app owners |
| Exception/risk acceptance | Designated risk owner | Security, service owner |
| Business data retention | Data owner/governance | Application, legal/compliance |
| Service SLO | Service owner | Customers/dependencies |
| Shared platform SLO | Platform owner | Infrastructure and consumers |

### 5.2. Quyền quyết định không đồng nghĩa tự làm tất cả

Platform owner có thể quyết định offering contract nhưng infrastructure team thực hiện backend changes. Application owner có thể quyết định schema migration nhưng DBA/infrastructure hỗ trợ engine constraints. Security có thể đặt baseline nhưng từng service owner chịu trách nhiệm áp dụng control vào workload.

### 5.3. Decision record

Với quyết định ảnh hưởng nhiều team, ghi:
- Problem/context.
- Options considered.
- Decision owner.
- Consulted teams.
- Chosen option và rationale.
- Consequences/trade-offs.
- Effective date và review date.
- Exceptions và expiry.
- Affected services/contracts.

Decision record giảm tình trạng một quyết định chỉ tồn tại trong cuộc họp hoặc chat.

## 6. RACI: phân công trách nhiệm có thể vận hành

### 6.1. RACI là gì?

- **R — Responsible:** người/nhóm thực hiện công việc.
- **A — Accountable:** người/nhóm chịu trách nhiệm cuối cùng và quyết định kết quả.
- **C — Consulted:** được tham vấn trước khi quyết định.
- **I — Informed:** được thông báo.

Mỗi dòng nên có một A rõ ràng. Có thể có nhiều R/C/I. Tránh gán tất cả mọi team vào mọi dòng vì bảng sẽ không còn giá trị.

### 6.2. RACI tham chiếu

| Hoạt động | Platform | Infrastructure | Application | Security |
| --- | --- | --- | --- | --- |
| Developer portal | A/R | C | C | I |
| Service catalog UX/schema | A/R | C | C | C |
| Golden path/template | A/R | C | R/C | C |
| Cloud landing zone | C | A/R | I | C |
| Cluster/node lifecycle | C | A/R | I | C |
| Network primitives | C | A/R | C | C |
| Self-service provisioning workflow | A/R | R/C | C | C |
| Provider API integration | A/R | R/C | I | C |
| Application code | I | I | A/R | C |
| Application schema/data model | C | C | A/R | C |
| Application deployment readiness | C | C | A/R | C |
| Runtime platform patching | C | A/R | I | C |
| Application dependency patching | I/C | I | A/R | C |
| Platform control-plane incident | A/R | R/C | I | C |
| Infrastructure incident | C | A/R | C | C |
| Application incident | C | C | A/R | C |
| Security baseline | C | C | R | A |
| Application data restore validation | C | R/C | A/R | I/C |
| Infrastructure backup platform | C | A/R | I | C |
| Platform SLO | A/R | C | C | I |
| Infrastructure SLO | C | A/R | I | C |
| Application SLO | C | C | A/R | I |
| Capacity planning | C | A/R | R/C | I |
| Cost allocation/showback | A/R for platform | A/R for infra | A/R for app spend | I |
| Decommission app-owned resource | C | R/C | A | C |

Bảng này là mẫu khởi đầu. Cần thay tên team theo operating model thực tế, đặc biệt với database operations, SRE, FinOps và security engineering.

### 6.3. RACI không giải quyết mọi ambiguity

Nếu một dòng có nhiều A, hãy tách thành các quyết định nhỏ hơn. Ví dụ “Database reliability” quá rộng:
- Cluster availability: infrastructure/database platform owner.
- Provisioning workflow: platform owner.
- Schema correctness: application/data owner.
- Backup execution: owner của backup service.
- Restore request authorization: data owner.
- Application validation after restore: application owner.

## 7. Ownership theo service lifecycle

Trách nhiệm thay đổi theo giai đoạn, nhưng phải được handoff rõ.

~~~mermaid
flowchart LR
    DISC["Discover need"] --> DESIGN["Design contract"]
    DESIGN --> BUILD["Build offering"]
    BUILD --> ONBOARD["Onboard consumers"]
    ONBOARD --> OPERATE["Operate and support"]
    OPERATE --> IMPROVE["Measure and improve"]
    IMPROVE --> RETIRE["Deprecate / retire"]
    RETIRE --> DISC
~~~

### 7.1. Discover

- Platform team nghiên cứu developer journey và nhu cầu lặp lại.
- Infrastructure team xác nhận capabilities, constraints và capacity.
- Application team mô tả use cases, criticality và service requirements.
- Security tham gia sớm với controls và threat model.

### 7.2. Design

- Platform team thiết kế offering contract, UX và workflow.
- Infrastructure team thiết kế backend architecture và operational model.
- Application team xác nhận workload/data/runtime needs.
- Security xác định policy gates và evidence.
- Service owner được chỉ định trước khi build.

### 7.3. Build và validate

- Platform team triển khai portal/API/template.
- Infrastructure team triển khai hoặc expose backend capabilities.
- Application team thử golden path với workload đại diện.
- Security kiểm thử controls.
- Tất cả nhóm xác nhận support route và failure behavior.

### 7.4. Onboard và operate

- Platform team hỗ trợ discovery, onboarding và workflow issues.
- Infrastructure team hỗ trợ backend availability/capacity.
- Application team vận hành service và business behavior.
- Incident commander điều phối khi sự cố xuyên nhiều layer.
- Service catalog ghi owner, SLO, dependencies và escalation.

### 7.5. Improve và retire

- Platform team dùng feedback/metrics để cải tiến product.
- Infrastructure team cập nhật lifecycle và capacity.
- Application team nâng cấp workload/dependency theo deprecation plan.
- Owner thông báo và xử lý consumers trước khi retire.
- Không retire offering khi chưa có migration path và người chịu trách nhiệm.

## 8. Service ownership: mỗi dịch vụ có một owner nhìn xuyên vòng đời

### 8.1. Service owner là ai?

Service owner chịu trách nhiệm về:
- Outcome và service contract.
- Roadmap/lifecycle.
- SLO và support model.
- Risk/exception decisions trong quyền hạn.
- Dependency inventory.
- Incident coordination.
- Documentation và operational readiness.
- Handover/deprecation.

Service owner không nhất thiết là người viết mọi dòng code hoặc trực tiếp quản lý mọi hạ tầng. Họ bảo đảm các trách nhiệm được giao đúng người và kết quả có thể kiểm chứng.

### 8.2. Một service có thể có nhiều layer owners

Ví dụ PostgreSQL offering:
- Product owner: platform team.
- Provisioning workflow owner: platform engineering.
- Database backend owner: infrastructure/data platform.
- Backup service owner: backup platform team.
- Application schema/data owner: application team.
- Security/key owner: security/KMS team.
- Cost owner: team tiêu thụ hoặc cost center.

Catalog nên biểu diễn các role này riêng, thay vì chỉ có một trường teamOwner.

### 8.3. Ownership metadata mẫu

~~~yaml
apiVersion: platform.example.org/v1
kind: ServiceOwnership
metadata:
  serviceId: orders-api
spec:
  applicationOwner:
    team: team-orders
    contact: orders-oncall
  platformDependencies:
    - serviceId: developer-portal
      ownerTeam: platform-engineering
  infrastructureDependencies:
    - serviceId: postgres-production
      ownerTeam: data-infrastructure
  security:
    policyOwner: security-engineering
  serviceSlo:
    availabilityTarget: "99.9%"
  support:
    tier: production
    escalation: orders-oncall
  lifecycle:
    reviewDate: "2027-03-01"
~~~

Đây là metadata ví dụ. Không đưa email, secret hoặc dữ liệu cá nhân vào catalog nếu không cần thiết; contact có thể là group/on-call alias theo policy.

## 9. Platform team: trách nhiệm sản phẩm và vận hành

### 9.1. Product management

Platform team cần:
- Xác định personas và developer journeys.
- Ưu tiên friction dựa trên evidence.
- Quản lý roadmap và service lifecycle.
- Thu thập feedback và adoption metrics.
- Công bố changelog, deprecation và migration guides.
- Quản lý backward compatibility của portal/API/templates.
- Đo time-to-first-service và time-to-change.
- Cân bằng self-service, guardrails và assisted support.

### 9.2. Engineering

- Portal, catalog và search.
- API gateway/workflow orchestration.
- Template generation và repository integration.
- Identity/binding automation.
- Policy integration và feedback.
- Audit trail và operation status.
- Platform telemetry và SLO.
- Integration với cloud/provider/CI/CD.
- Upgrade path và compatibility tests.

### 9.3. Operations

Platform team trực tiếp vận hành control plane:
- Availability của portal/API.
- Queue/workflow health.
- Provisioning success và latency.
- Failed operation reconciliation.
- Catalog freshness.
- Template release health.
- Rate limits và tenant isolation.
- Incident communication.
- Backup/recovery của platform state theo contract.

Nếu portal down nhưng workload đang chạy bình thường, đây là platform incident. Nếu portal tạo ra cấu hình sai khiến workload fail, platform và application/infrastructure owners cần cùng triage theo layer.

### 9.4. Platform team không trở thành đội vận hành mọi application

Platform team cung cấp paved roads, tooling, policy và enablement. App team vẫn chịu trách nhiệm service behavior, application SLO và data correctness. Platform team có thể hỗ trợ incident nhưng không mặc nhiên nhận ownership của workload chỉ vì workload được tạo qua portal.

## 10. Infrastructure team: trách nhiệm nền tảng và shared services

### 10.1. Foundational services

Infrastructure team thường sở hữu:
- Cloud landing zones/accounts/projects.
- Network, DNS, routing và private connectivity.
- Compute, cluster, node pools và storage.
- Base OS/container images/runtime foundations.
- IAM federation, KMS và foundational secrets.
- Shared database, cache, broker hoặc object platforms nếu được giao.
- Infrastructure observability và capacity.
- Provider lifecycle, quotas và support relationships.

### 10.2. Operational contract

Mỗi infrastructure offering cần nêu:
- Scope và supported configurations.
- Availability/maintenance expectations.
- Provisioning/update/delete semantics.
- Capacity/quota/limits.
- Backup/restore responsibility.
- Security baseline.
- Version lifecycle.
- Incident/support route.
- Change notification.
- Consumer obligations.

### 10.3. Infrastructure team không chịu trách nhiệm business correctness

Ví dụ database team có thể đảm bảo:
- Cluster có HA theo tier.
- Engine được patch theo policy.
- Backup job chạy.
- Metrics/alerts hoạt động.
- Restore operation hoàn thành theo runbook.

Application/data owner phải xác minh:
- Bảng và schema đúng.
- Transaction/business invariant còn đúng.
- Dữ liệu sau restore phù hợp.
- App có thể kết nối và phục vụ business flow.

## 11. Application team: service ownership và production readiness

### 11.1. Trách nhiệm kỹ thuật

Application team chịu trách nhiệm:
- Source code và architecture.
- API/data contracts.
- Dependencies và libraries.
- Configuration/feature flags.
- Schema migration.
- Application-level security.
- Tests và release.
- Telemetry và service SLO.
- Runbook và incident response.
- Backup/restore validation cho business data.

### 11.2. Trách nhiệm khi dùng managed services

Managed service giảm gánh nặng vận hành hạ tầng, nhưng không loại bỏ trách nhiệm ứng dụng:
- Chọn tier/capacity phù hợp.
- Dùng connection pool/retry an toàn.
- Quản lý schema và indexes.
- Thiết kế idempotency cho async operations.
- Hiểu quotas và failure modes.
- Xác định retention/data classification.
- Test failover và restore behavior.
- Nâng client/driver theo compatibility matrix.

### 11.3. Application team cần khai báo metadata trung thực

Self-service chỉ hoạt động nếu consumer cung cấp:
- Owner/on-call.
- Environment và criticality.
- Data classification.
- Expected load/capacity.
- Dependencies.
- Backup/retention requirements.
- SLO và support tier.
- Deployment/runtime configuration.

Platform không thể tự suy ra business criticality hoặc data purpose chỉ từ tên repository.

## 12. Shared responsibility: nơi ba nhóm phải phối hợp

Một số domain không thể gán hoàn toàn cho một team.

| Domain | Platform | Infrastructure | Application |
| --- | --- | --- | --- |
| Provisioning | Own workflow/API | Own backend capability | Supply valid request/metadata |
| Security | Encode guardrails/UX | Secure infrastructure | Secure code/data/config |
| Reliability | Control-plane SLO | Infrastructure SLO | Application SLO |
| Observability | Platform telemetry standards | Infrastructure metrics | App logs/traces/business metrics |
| Capacity | Aggregate demand/product quotas | Backend capacity | Forecast workload |
| Backup/restore | Workflow/integration | Backup platform execution | Data owner authorization and validation |
| Incident | Coordinate platform failures | Restore infra layer | Restore business behavior |
| Change | Platform release/contract | Infrastructure maintenance | App release/schema |
| Cost | Platform cost visibility | Shared infrastructure cost | Workload consumption and optimization |
| Lifecycle | Offering deprecation | Backend/version retirement | Consumer migration |

### 12.1. Shared responsibility không phải trách nhiệm mơ hồ

Mỗi domain cần:
- Một owner cuối cùng cho mỗi quyết định.
- Các interfaces giữa team.
- Handoff conditions.
- Escalation route.
- Evidence/telemetry.
- Service contract.
- Review cadence.

### 12.2. Ví dụ: database restore

1. Application owner yêu cầu restore, xác định scope và business purpose.
2. Data owner phê duyệt point-in-time và data handling.
3. Platform workflow xác thực request và điều phối operation.
4. Infrastructure/database team thực hiện restore theo runbook.
5. Security xác minh access/keys nếu cần.
6. Application team kiểm tra schema, records và business behavior.
7. Platform cập nhật operation state/catalog.
8. Service owner quyết định mở traffic.

Một bước restore provider thành công không đồng nghĩa business service đã phục hồi.

## 13. Service contracts, OLAs và support boundaries

### 13.1. Service contract

Một service contract giữa platform/infrastructure và consumer nên nêu:
- Capabilities được cung cấp.
- Supported use cases và exclusions.
- Request/response và lifecycle semantics.
- Limits, quotas và rate limits.
- SLO/availability.
- Maintenance/deprecation.
- Security responsibilities.
- Consumer obligations.
- Support hours/severity/escalation.
- Data/backup/retention responsibilities.

### 13.2. SLA, SLO và OLA

- **SLO:** mục tiêu reliability/quality cho một service.
- **SLA:** cam kết chính thức với hậu quả hoặc remedy nếu vi phạm.
- **OLA:** thỏa thuận nội bộ giữa các nhóm để hỗ trợ service-level outcome.

Ví dụ:
- Portal SLO: 99.9% request availability.
- Provisioning workflow OLA: 95% standard database requests hoàn tất trong 15 phút, ngoại trừ provider outage.
- Infrastructure OLA: cluster API và network dependencies đạt mức availability đã thống nhất.
- Application SLO: 99.9% successful order requests.

Không cộng hoặc nhân các con số này một cách cơ học. End-to-end availability phụ thuộc topology, failure modes và dependency behavior.

### 13.3. Support tier

| Tier | Ví dụ workload | Support model |
| --- | --- | --- |
| Development | Có thể recreate, không có customer data | Business hours, best effort |
| Standard production | Có user traffic và backup | On-call theo team, defined escalation |
| Critical production | Business-critical, strict recovery | 24x7/on-call, tested DR, change controls |
| Regulated/high sensitivity | Data/security obligations cao | Controls và approvals bổ sung |

Tier phải gắn với capability thực tế. Không hứa 24x7 nếu không có người, runbook và provider support tương ứng.

## 14. Incident management xuyên ranh giới

### 14.1. Ai nhận incident?

- Portal/provisioning/API failure: platform on-call.
- Cluster/network/storage outage: infrastructure on-call.
- Application error/business flow: application on-call.
- Identity/security incident: security owner cùng affected service owners.
- Multi-layer outage: incident commander điều phối, từng team điều tra layer của mình.

### 14.2. Triage theo service boundary

~~~mermaid
flowchart TD
    ALERT["Alert / developer report"] --> IMPACT["Identify affected service and scope"]
    IMPACT --> LAYER{"Primary failing layer?"}
    LAYER -->|Portal / workflow| PLATFORM["Platform on-call"]
    LAYER -->|Network / cluster / storage| INFRA["Infrastructure on-call"]
    LAYER -->|Code / schema / business flow| APP["Application on-call"]
    LAYER -->|Identity / policy| SEC["Security + relevant owner"]
    PLATFORM --> IC["Incident commander if multi-team"]
    INFRA --> IC
    APP --> IC
    SEC --> IC
    IC --> RESTORE["Mitigate, verify, communicate"]
    RESTORE --> REVIEW["Post-incident review and actions"]
~~~

### 14.3. Handoff không được làm chậm mitigation

Nếu chưa biết root cause:
- Incident commander điều phối.
- Team nhận symptom trước tiên giữ incident ownership tạm thời.
- Platform/infrastructure/application teams cùng thu thập evidence.
- Không đóng incident bằng cách chuyển ticket.
- Handoff chỉ hoàn tất khi receiving team xác nhận và có context/evidence.

### 14.4. Incident communication

Một incident nhiều lớp cần một status page/channel hoặc update route thống nhất:
- Customer impact.
- Affected services/regions.
- Current mitigation.
- Owners investigating.
- Next update time.
- Recovery verification.
- Follow-up actions.

Mỗi team có thể cập nhật chuyên môn của mình, nhưng người dùng nội bộ cần một bức tranh end-to-end.

## 15. Change management và release coordination

### 15.1. Các loại change

- Platform product release.
- Infrastructure maintenance/patching.
- Provider engine/API upgrade.
- Template/CI pipeline change.
- Policy/security baseline change.
- Application release/schema migration.
- Network/DNS/certificate rotation.
- Shared service deprecation.

Mỗi loại change có owner, blast radius và approval model riêng.

### 15.2. Responsibility boundaries

| Change | Decision owner | Implementer | Consumer responsibility |
| --- | --- | --- | --- |
| Portal UX/API contract | Platform | Platform | App teams adopt changes |
| Template default | Platform | Platform | App owner review generated code |
| Cluster patch | Infrastructure | Infrastructure | App team validate workload behavior |
| DB engine upgrade | Database/infrastructure owner | Infrastructure/provider | App owners validate driver/schema/business |
| App schema migration | Application/data owner | Application | Platform/DBA advise |
| Security baseline | Security authority | Relevant platform/infra/app owners | App owner remediate workload |
| App release | Application owner | Application | Platform/infra support paved road |
| Offering deprecation | Platform product owner | Platform + infrastructure | Consumer teams migrate |

### 15.3. Change calendar và compatibility windows

Platform/infrastructure nên công bố:
- Maintenance windows.
- Deprecation dates.
- Supported version ranges.
- Migration guides.
- Breaking changes.
- Emergency change process.
- Consumer action deadlines.
- Contact/escalation.

Application teams phải đăng ký critical workloads và blackout periods nếu quy trình yêu cầu.

### 15.4. Emergency changes

Security incident hoặc provider emergency có thể cần rút ngắn notice. Khi đó:
- Authority quyết định emergency scope.
- Incident/change record được mở.
- Impacted owners được thông báo sớm nhất có thể.
- Compensating controls được ghi.
- Validation và post-change review bắt buộc.
- Exception có expiry.

## 16. Security ownership theo shared responsibility

### 16.1. Platform team

- Cung cấp secure defaults trong templates/workflows.
- Enforce policy-as-code ở provisioning/deployment boundaries.
- Không để secret lộ trong logs/outputs.
- Cung cấp identity/binding flows.
- Ghi audit và policy feedback.
- Quản lý security của portal/control plane.

### 16.2. Infrastructure team

- Bảo vệ cloud accounts, network, clusters, base images và foundational services.
- Patch node/host/runtime theo ownership.
- Quản lý KMS/identity primitives và security monitoring.
- Cấu hình segmentation, encryption và backup controls.
- Xử lý infrastructure vulnerabilities.
- Bảo đảm provider contracts/controls được hiểu.

### 16.3. Application team

- Secure coding, dependency updates và threat modeling.
- App authentication/authorization.
- Data classification và minimization.
- Secret usage đúng cách.
- Validate inputs và business permissions.
- Fix application vulnerabilities.
- Bảo vệ logs và customer data.
- Thực hiện incident response cho app.

### 16.4. Security team

Security team đặt standards, threat/risk review, assurance và escalation. Không thể trở thành owner vận hành mọi application control. Application/platform/infrastructure owners vẫn phải triển khai controls trong phạm vi của họ.

## 17. Reliability, backup và disaster recovery ownership

### 17.1. Tách reliability theo layer

| Layer | Owner chính | Ví dụ SLI |
| --- | --- | --- |
| Developer portal | Platform | Request availability/latency |
| Provisioning workflow | Platform | Success rate/time to provision |
| Cloud/network/cluster | Infrastructure | API availability, node/network health |
| Managed database backend | Database/infrastructure owner | Availability, failover, backup job |
| Application | Application | Successful user transactions |
| Business workflow | Business/application owner | Orders processed correctly |

### 17.2. Backup responsibility

Cần phân biệt:
- Backup infrastructure/cluster configuration.
- Backup database engine/data.
- Application-consistent backups.
- Data retention and legal hold.
- Restore operation execution.
- Application/data validation.
- Business recovery sign-off.

Platform team có thể cung cấp workflow yêu cầu restore. Infrastructure team có thể chạy backup/restore backend. Application/data owner quyết định dữ liệu cần phục hồi và xác nhận kết quả nghiệp vụ.

### 17.3. DR exercise

Một DR drill cần:
- Scenario và scope.
- Incident/DR commander.
- Infrastructure recovery owner.
- Platform control-plane recovery owner.
- Application validation owner.
- Data owner.
- Communications.
- RTO/RPO measurement.
- Evidence và follow-up.

Nếu chỉ khôi phục cluster mà không deploy app hoặc kiểm tra business flow, DR exercise chưa chứng minh service recovery end-to-end.

## 18. Capacity, performance và FinOps

### 18.1. Capacity responsibilities

- Infrastructure team dự báo backend capacity và provider limits.
- Platform team dự báo aggregate demand qua offerings và quotas.
- Application team dự báo traffic, storage growth và workload pattern.
- FinOps phối hợp cost allocation/optimization.
- Service owners xử lý capacity risks trong SLO.

### 18.2. Cost ownership

| Chi phí | Owner thường gặp |
| --- | --- |
| Portal/control plane | Platform |
| Shared clusters/network | Infrastructure |
| Dedicated workload resources | Application/cost center |
| Shared service base capacity | Infrastructure/service owner |
| Per-tenant usage | Consumer/application team |
| Logs/metrics/traces | Owner của telemetry service và consumer theo retention |
| Egress/transfer | Theo source/destination cost contract |
| Idle/orphaned resources | Resource owner; platform hỗ trợ discovery |

### 18.3. Quota và guardrails

Platform team thể hiện quota và budget feedback trong developer workflow. Infrastructure team quản lý hard limits/backend capacity. Application team chọn sizing phù hợp và chịu trách nhiệm khi workload tăng vượt forecast.

Không đặt quota chỉ theo khả năng kỹ thuật; cần tier, criticality, fairness và exception path.

## 19. Service catalog là nguồn ownership có thể tra cứu

### 19.1. Metadata tối thiểu

Mỗi service/resource nên có:
- Unique ID và type.
- Environment/tier/criticality.
- Product/service owner.
- Application/data owner nếu có.
- Infrastructure/platform owner.
- Support/on-call route.
- SLO/OLA.
- Dependencies và consumers.
- Data class/retention.
- Backup/restore responsibility.
- Cost center.
- Lifecycle state/version.
- Runbooks, dashboards và escalation.
- Review date.

### 19.2. Owner roles tách biệt

Một service có thể có các trường:
- `productOwner`
- `applicationOwner`
- `infrastructureOwner`
- `dataOwner`
- `securityContact`
- `supportGroup`
- `costCenter`

Đừng ép tất cả vào một trường `ownerTeam` nếu các quyết định cần nhiều authority khác nhau.

### 19.3. Catalog freshness

- Owner xác nhận định kỳ.
- Binding/deployment metadata cập nhật tự động.
- Dependency graph reconcile với telemetry.
- Stale owner được nhắc/escalate.
- Service orphaned chuyển trạng thái review.
- Decommission chỉ khi owner/dependencies rõ hoặc có governance decision.

## 20. Paved roads và self-service không xóa ownership

### 20.1. Platform chịu trách nhiệm paved road

Platform team đảm bảo:
- Template có defaults an toàn.
- Workflow có validation và clear errors.
- Provisioning idempotent và observable.
- Documentation và examples cập nhật.
- Upgrade/migration path có hướng dẫn.
- Consumer có thể xem operation state.
- Support route rõ.

### 20.2. Application chịu trách nhiệm sử dụng đúng

Application team:
- Cung cấp metadata chính xác.
- Review code/config sinh từ template.
- Chọn tier phù hợp.
- Bảo vệ dữ liệu và secrets.
- Kiểm tra application readiness.
- Theo dõi SLO và xử lý lỗi app.
- Nâng cấp khi offering deprecated.

### 20.3. Infrastructure chịu trách nhiệm backend contract

Infrastructure team:
- Công bố supported capabilities/limits.
- Vận hành backend và capacity.
- Cập nhật version/maintenance.
- Bảo đảm network/identity/storage contracts.
- Cung cấp metrics và incident signals.
- Phối hợp khi provider/backend failure.

### 20.4. Exception không phải bypass vô hạn

Một workload cần custom network, larger quota hoặc legacy engine phải có:
- Business reason.
- Risk owner.
- Compensating controls.
- Expiry/review date.
- Migration path.
- Approval.
- Audit.

## 21. Escalation và conflict resolution

### 21.1. Escalation path

1. Consumer/application owner mô tả impact và evidence.
2. Service owner xác định layer và priority.
3. Platform/infrastructure owner nhận action thuộc boundary.
4. Incident/change commander điều phối nếu nhiều team.
5. Domain owner/engineering manager giải quyết capacity/priority conflict.
6. Risk authority quyết định exception/security trade-off.
7. Product/technology leadership giải quyết xung đột roadmap dài hạn.

### 21.2. Khi hai team không thống nhất ownership

- Đưa symptom và service contract ra làm bằng chứng.
- Xác định resource/decision cụ thể, không tranh luận chung chung.
- Kiểm tra RACI và decision record.
- Chỉ định một interim owner để không bỏ trống incident.
- Escalate theo thời hạn.
- Cập nhật contract/catalog sau khi quyết định.

### 21.3. Không chuyển ticket qua lại

Ticket chỉ được chuyển khi:
- Receiving team xác nhận.
- Context/evidence đầy đủ.
- Customer impact và mitigation được giữ.
- Ownership mới rõ.
- Incident commander vẫn theo dõi end-to-end.

## 22. Mô hình tổ chức: chọn cấu trúc phù hợp

### 22.1. Centralized platform team

Một nhóm trung tâm sở hữu portal, templates và workflow.

**Phù hợp khi:**
- Tổ chức đang chuẩn hóa developer experience.
- Có nhiều nhu cầu lặp lại.
- Cần guardrails thống nhất.
- Đội app chưa đủ capacity xây tooling.

**Rủi ro:**
- Platform trở thành bottleneck.
- Roadmap xa nhu cầu domain.
- Central team bị kéo vào application support.

### 22.2. Federated/platform-as-product

Một platform core team sở hữu core experience và contracts; domain platform teams cung cấp capabilities chuyên biệt.

Ví dụ:
- Developer experience core.
- Data platform.
- Runtime platform.
- Network/connectivity platform.
- Security platform.

**Lợi ích:** chuyên môn sâu và ownership gần domain.  
**Rủi ro:** nhiều portal/API/policy khác nhau nếu thiếu contract chuẩn.

### 22.3. Embedded enablement

Platform engineers làm việc gần application teams để xây paved roads và cải thiện workflows.

**Lợi ích:** hiểu friction và domain constraints.  
**Rủi ro:** kiến thức bị phân tán, khó duy trì reusable capabilities.

### 22.4. Hybrid

Một core platform team sở hữu UX/API/catalog, infrastructure/domain teams sở hữu backend capabilities, application teams sở hữu workload. Đây thường là điểm khởi đầu thực dụng cho IDP có nhiều shared services.

### 22.5. Sơ đồ mô hình hybrid

~~~mermaid
flowchart TB
    CORE["Core platform product team"]
    DX["Developer experience / portal"]
    ORCH["Provisioning and policy orchestration"]
    INF["Infrastructure domain teams"]
    DATA["Data platform"]
    NET["Network / identity"]
    RUNTIME["Runtime / compute"]
    APP1["Application teams"]
    APP2["Product teams"]
    CORE --> DX
    CORE --> ORCH
    ORCH --> INF
    INF --> DATA
    INF --> NET
    INF --> RUNTIME
    APP1 --> DX
    APP2 --> DX
~~~

## 23. Cách khởi tạo operating model

### 23.1. Bắt đầu từ service inventory

Liệt kê:
- Platform products.
- Infrastructure offerings.
- Applications.
- Shared services.
- Critical dependencies.
- Owners/support groups.
- SLOs và contracts.
- Current operational gaps.

Không bắt đầu bằng cách vẽ sơ đồ tổ chức rồi ép mọi service vào các ô.

### 23.2. Chọn ownership boundaries

Với mỗi service, xác định:
- Product/service owner.
- Technical implementer.
- Operational owner.
- Data owner.
- Security authority.
- Consumer obligations.
- Escalation path.

### 23.3. Viết service contracts

Mô tả capabilities, limits, lifecycle, SLO, support, security, data responsibility và change notice.

### 23.4. Chạy thử bằng incident/change scenario

Kiểm tra model với:
- Portal down.
- Cluster outage.
- Database restore.
- Application vulnerability.
- Certificate expiry.
- Provider API deprecation.
- Quota exhaustion.
- Tenant decommission.
- Cross-team security incident.

Nếu scenario không chỉ ra ai quyết định và ai hành động, boundary chưa đủ rõ.

### 23.5. Review và cải tiến

- Đo handoff delays.
- Xem incident root causes.
- Thu thập developer feedback.
- Review orphaned services/owners.
- Điều chỉnh RACI.
- Cập nhật contracts.
- Tái đánh giá workload growth và team capacity.

## 24. Metrics cho operating model

### 24.1. Developer experience

| Metric | Ý nghĩa |
| --- | --- |
| Time to first service | Thời gian từ request đến service deploy được |
| Self-service completion | Tỷ lệ workflow hoàn tất không cần manual handoff |
| Developer satisfaction | Đánh giá trải nghiệm và usability |
| Platform adoption | Tỷ lệ team/workload dùng paved roads |
| Time waiting for ownership | Thời gian chờ team nhận trách nhiệm |
| Documentation success | Tỷ lệ task hoàn thành qua docs/workflow |

### 24.2. Operational effectiveness

- Incident MTTR theo layer và end-to-end.
- Handoff count và handoff delay.
- Change failure rate.
- Provisioning success/latency.
- Infrastructure availability.
- Platform workflow availability.
- Application SLO attainment.
- Capacity forecast accuracy.
- Vulnerability remediation time.
- Backup restore test success.
- Ownership metadata completeness.
- Orphaned service/resource count.

### 24.3. Collaboration quality

- Ticket reassignment rate.
- Incidents thiếu accountable owner.
- Thời gian xác định incident commander.
- Số exception quá hạn.
- Số dependency không có owner.
- Tỷ lệ change có impact assessment.
- Tỷ lệ action item post-incident được đóng.
- Tỷ lệ handover được receiving team chấp nhận.

### 24.4. Không tối ưu một metric riêng lẻ

Giảm ticket count có thể chỉ vì app team không biết nơi xin hỗ trợ. Tăng self-service rate có thể che workflow tự động nhưng tạo resource sai. MTTR giảm có thể do incident được đóng sớm mà chưa khôi phục business flow.

Kết hợp speed, quality, reliability, security và developer outcomes.

## 25. Anti-patterns trong phân định trách nhiệm

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Platform owns every application created by portal | Platform trở thành bottleneck | App team giữ service ownership |
| Infrastructure only accepts tickets | Provisioning chậm, thiếu product contract | API/service catalog và automation |
| App team phải tự quản mọi hạ tầng | Toil và security drift | Managed capabilities với clear shared responsibility |
| Không có accountable owner | Incident bị đẩy qua lại | Một A cho từng decision |
| Một ownerTeam cho mọi layer | Không rõ ai restore, patch, validate | Tách product/app/infra/data/security roles |
| RACI có quá nhiều A | Không ai quyết định cuối | Tách decision thành các hoạt động cụ thể |
| Platform là Kubernetes cluster | Bỏ qua developer journey và workflow | Productize catalog, templates, APIs, docs |
| SLO không liên kết | Mỗi team xanh nhưng user journey đỏ | End-to-end SLI và dependency contracts |
| Managed database nghĩa app không cần DBA thinking | Schema/query/recovery sai | App owner giữ data correctness |
| Security chỉ thuộc security team | App/platform không sửa lỗi | Shared responsibility theo layer |
| DevOps nghĩa mọi người làm mọi thứ | Ownership mơ hồ | Skill collaboration + explicit boundaries |
| Incident chuyển ticket không handoff | MTTR tăng | Incident commander và accepted handoff |
| Template không có owner/version | Generated projects stale | Template lifecycle và compatibility |
| Platform release không thông báo | Nhiều consumer bị break | Changelog/deprecation/migration path |
| Infrastructure change không consumer inventory | Outage bất ngờ | Change impact và maintenance contract |
| Không có support tier | Kỳ vọng không thực tế | Tier theo criticality và capability |
| App metadata không chính xác | Quota/backup/security sai | Server validation và owner attestation |
| Exception không expiry | Legacy risk tồn tại mãi | Time-bound exception |
| Cost không có owner | Chi phí shared không ai quản | Cost allocation và usage attribution |
| Handover chỉ đổi tag | Alerts/permissions còn sai | Operational acceptance |
| Central platform team nhận mọi custom request | Roadmap vỡ | Product principles và exception governance |
| Không đo developer friction | Platform xây feature không cần | Research, journey metrics và feedback |

## 26. Case study: vận hành IDP cho nhiều nhóm sản phẩm

**Bối cảnh giả định:** Công ty Mây Biển có 35 nhóm ứng dụng và một Internal Developer Platform. Cấu trúc hiện tại:

- Platform team: 8 engineers, sở hữu portal, service catalog, templates và provisioning workflows.
- Infrastructure team: 10 engineers, sở hữu cloud landing zones, Kubernetes, network, IAM và shared database/broker.
- Security team: 4 engineers, sở hữu baseline, policy authority và incident escalation.
- Application teams: mỗi team sở hữu service, code, schema, release và SLO.

Một incident xảy ra: portal tạo database production thành công, nhưng application không kết nối được do network policy mới. Developer mở ticket cho platform. Platform cho rằng provisioning đã thành công; infrastructure cho rằng network policy là default đúng; app team cho rằng golden path phải hoạt động end-to-end.

### 26.1. Phân tích boundary

- Platform team chịu trách nhiệm workflow và contract phải hiển thị network requirement, binding state và validation.
- Infrastructure team chịu trách nhiệm network capability, policy implementation và network telemetry.
- Application team chịu trách nhiệm khai báo workload identity/namespace/egress needs đúng và kiểm tra app connection.
- Security team chịu trách nhiệm baseline và exception authority.
- Incident commander phối hợp mitigation và communication.

### 26.2. Triage

1. Platform kiểm tra operation ID, provisioning state và binding output.
2. Infrastructure kiểm tra network policy, route, DNS và flow logs.
3. Application kiểm tra runtime identity, connection config và client errors.
4. Security xác minh policy intent và exception nếu cần.
5. Team xác định mismatch giữa template contract và backend network capability.
6. Mitigate bằng cấu hình đã được duyệt.
7. Cập nhật template/workflow validation và infrastructure documentation.
8. Thêm integration test từ representative workload tới database.
9. Ghi owner/action/deadline trong post-incident review.

### 26.3. Quyết định dài hạn

Platform team cập nhật service contract để provisioning completion bao gồm binding/network readiness checks. Infrastructure team công bố network profile và failure signals. Application team cập nhật readiness checks và metadata. Security review guardrail. Không chuyển toàn bộ trách nhiệm cho một team chỉ vì incident được phát hiện qua portal.

## 27. Bài tập thực hành: xây responsibility model cho một IDP

**Bối cảnh giả định:** Một tổ chức có 18 nhóm ứng dụng. Họ đang triển khai IDP với:
- Developer portal và service catalog.
- Templates cho Java/Node services.
- Self-service PostgreSQL, cache và queue.
- Kubernetes runtime.
- Central IAM, secrets và network.
- CI/CD và observability.
- Backup/restore workflows.

Ba nhóm chính:
- Platform team có 6 engineers.
- Infrastructure team có 9 engineers.
- Application teams có on-call riêng.
- Security là nhóm tư vấn và authority cho policy.

Các vấn đề hiện tại:
- App team chờ platform cấp quyền production.
- Platform team trực tiếp sửa application deployment khi lỗi.
- Infrastructure team chỉ nhận ticket, không có SLO công bố.
- Không rõ ai xác nhận database restore.
- Một certificate hết hạn làm 4 services gián đoạn.
- Shared broker có topic không owner.
- Developer feedback nói template thiếu migration guide.

### 27.1. Nhiệm vụ

1. Viết charter ngắn cho platform, infrastructure và application teams.
2. Xác định 10 decision domains và một accountable owner cho từng domain.
3. Lập RACI cho portal, cluster patch, DB restore, schema migration, secret rotation, app release, network change và decommission.
4. Phân biệt platform product SLO, infrastructure SLO và application SLO.
5. Thiết kế service catalog metadata với product/app/infra/data/security/support owners.
6. Định nghĩa self-service boundary cho dev/staging/production.
7. Xây support tiers và escalation route.
8. Thiết kế incident handoff khi lỗi liên quan portal, network và application.
9. Đề xuất OLA giữa platform và infrastructure cho provisioning.
10. Xác định ai thực hiện và ai xác nhận database restore.
11. Thiết kế certificate lifecycle/rotation responsibilities.
12. Đưa ra quy trình tìm owner cho shared broker topic orphaned.
13. Viết deprecation/change communication cho template có breaking update.
14. Đề xuất mô hình tổ chức centralized, federated hoặc hybrid và giải thích.
15. Chọn 8 metrics đo developer experience và collaboration.
16. Xây 90-day plan để cải thiện ownership model.

### 27.2. Gợi ý hướng giải

- Platform team sở hữu portal/workflow/template và developer-facing contracts.
- Infrastructure team sở hữu cluster/network/IAM primitives/shared backend theo charter.
- Application team sở hữu code, schema, business data correctness, release và service SLO.
- Security giữ policy authority; từng team triển khai controls trong layer mình quản lý.
- Database restore: data owner authorize, infrastructure/DBA thực hiện backend restore, app team validate business data, platform workflow ghi operation state.
- Certificate: infrastructure/security sở hữu issuance/rotation capability; service owner xác nhận hostname/consumer và rollout readiness.
- Topic không owner: block deletion/change, discovery producer/consumer, xác định accountable owner.
- Template breaking update: version, changelog, migration guide, deprecation window, compatibility test.
- OLA provisioning phải đo từ request accepted tới resource và binding usable, không chỉ provider create success.
- 90-day plan bắt đầu từ service inventory, ownership metadata, RACI, support contracts, incident drills và metric baseline.

## 28. Checklist thiết lập operating model

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Platform team có product charter? | Mission, customers, scope, roadmap |
| Infrastructure team có service catalog? | Capabilities, owners, SLO, support |
| Application team có service owner? | Team/on-call/criticality |
| Decision domains được phân định? | Decision matrix và decision records |
| Mỗi quyết định có accountable owner? | RACI/authority |
| RACI không có nhiều A mơ hồ? | Review từng dòng |
| Platform/API/template có owner/version? | Catalog/changelog |
| Infrastructure offerings có contract? | Limits, SLO, lifecycle |
| Application metadata đầy đủ? | Owner, data class, dependencies |
| Shared responsibility có rõ? | Layer boundary và handoff |
| Incident commander/escalation rõ? | Runbook và contact route |
| Incident handoff được xác nhận? | Accepted ownership/context |
| Platform/infrastructure/app SLO liên kết? | SLI map/dependency graph |
| Backup/restore responsibilities rõ? | Authorize/execute/validate |
| Security responsibilities theo layer? | Control ownership |
| Change/deprecation communication có quy trình? | Calendar, notice, migration guide |
| Capacity và quota có owner? | Forecast, limits, exception |
| Cost center và showback có owner? | Billing tags/report |
| Support tier khớp năng lực? | Hours/on-call/restore evidence |
| Exception có expiry? | Risk owner và review date |
| Service catalog freshness được duy trì? | Owner review automation |
| Developer feedback được thu thập? | Journey research/survey |
| Metrics cân bằng speed và reliability? | Scorecard |
| Có diễn tập cross-team? | Incident/restore/decommission drills |
| Post-incident action có owner/deadline? | Action tracking |
| Operating model được review định kỳ? | Governance cadence |

## 29. Ghi nhớ

- **Platform team sở hữu developer platform như một sản phẩm nội bộ:** portal, catalog, templates, self-service APIs, workflows, guardrails và developer experience.
- **Infrastructure team sở hữu foundational infrastructure và shared capabilities trong charter:** cloud, network, cluster, storage, identity, capacity và vận hành backend.
- **Application team sở hữu service và business outcomes:** code, API, schema, data correctness, release, application SLO và incident remediation.
- Một resource có thể có nhiều layer owners; catalog nên tách product owner, application owner, infrastructure owner, data owner, security contact và support group.
- Mỗi decision cần một accountable owner rõ. RACI hỗ trợ phân công nhưng phải đi cùng decision rights, service contracts và escalation.
- Self-service không loại bỏ ownership: platform tạo paved road, infrastructure bảo đảm backend contract, application khai báo và vận hành workload đúng cách.
- Security, reliability, backup, capacity, cost và incident là shared domains; cần chia theo layer và outcome.
- Khi sự cố xuyên nhiều team, incident commander điều phối end-to-end; không chuyển ticket qua lại để né ownership.
- Platform/infrastructure/application SLO cần liên kết thành developer và user journey; một layer xanh không bảo đảm toàn hệ thống khỏe.
- Operating model phù hợp có thể centralized, federated, embedded hoặc hybrid; lựa chọn theo quy mô và nhu cầu, không theo sơ đồ tổ chức có sẵn.
- Đo developer experience, reliability, handoff, ownership coverage, operational toil và cost; không tối ưu riêng ticket count hoặc self-service rate.
- Một IDP trưởng thành làm rõ **ai quyết định, ai thực hiện, ai vận hành, ai xác nhận và ai hỗ trợ** ở mọi giai đoạn của service lifecycle.

**Câu hỏi tự kiểm tra:** Một provisioning workflow tạo database thành công nhưng ứng dụng không kết nối được vì network policy; platform cho rằng resource đã sẵn sàng, infrastructure cho rằng policy đúng, application cho rằng golden path bị lỗi. Bạn sẽ xác định incident commander, accountable owner, các bằng chứng cần thu và thay đổi operating model nào để tránh lặp lại?
